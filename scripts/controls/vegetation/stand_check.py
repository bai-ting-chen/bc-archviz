"""Close trunks, masks, roots, scars and loading of a stand, as far as they can be checked without Blender:

    uv run --no-project --with numpy python scripts/controls/vegetation/stand_check.py"""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"blender"))
sys.modules |= {name: mock.MagicMock() for name in ("bpy", "mathutils", "mathutils.bvhtree", "mathutils.kdtree", "OpenImageIO", "PIL", "scipy", "scipy.ndimage")}
from materials.vegetation.tree.prepare import prepare_scars
from materials.vegetation.tree.stand import close_trunks, fresh_bark, planted_stand, root_shape, stand_trees, tree_masks


def check_boxes_of_close_trunks():
    """Boxes that overlap become one, also those that only a grown box reaches; a box is laid in whole in its middle and not at all at its edge."""
    joined = close_trunks.joined({1: [0, 0, 10, 10], 2: [18, 0, 30, 10], 3: [8, 0, 20, 10], 4: [50, 0, 60, 10]})
    assert sorted(joined) == [([0, 0, 30, 10], [1, 2, 3]), ([50, 0, 60, 10], [4])]
    whole = np.zeros((400, 600, 3), np.float32)
    close_trunks.laid_in(whole, np.ones((200, 100, 3), np.float32), [100, 200, 200, 400])
    assert whole[399, 150, 0] == 1 and whole[300, 150, 0] == 1 and whole[200:, 100].max() == 0 and whole[200].max() == 0 and whole[:, :100].max() == 0


def check_masks_of_boxes():
    """A share of the picture without depth gives way to that of the box, and a tree seen only in the box gets its share there."""
    whole = {"both": np.ones((400, 600), np.float32)}
    box = {"both": np.zeros((200, 100), np.float32), "box alone": np.ones((200, 100), np.float32)}
    share_of = close_trunks.laid_in_shares(lambda name: whole.get(name, 0.), [([100, 200, 200, 400], lambda name: box.get(name, 0.))], [600, 400])
    both, alone = share_of("both"), share_of("box alone")
    assert both[300, 150] == 0 and both[300, 300] == 1 and alone[300, 150] == 1 and alone[300, 300] == 0 and share_of("nowhere") == 0
    assert np.allclose(both+alone, 1) and whole["both"].min() == 1


def check_depth_comes_back():
    """Only modifiers of planted trees are switched, and a failure leaves them as they were."""
    def item(*shown):
        return SimpleNamespace(modifiers=[SimpleNamespace(type="SUBSURF", show_render=is_shown) for is_shown in shown])
    planted = {1: [item(True), item()], 2: [item(False, True)]}
    shown = lambda: [modifier.show_render for items in planted.values() for one in items for modifier in one.modifiers]
    try:
        with close_trunks.depth_by_turns(planted) as real_depth_on:
            real_depth_on([2])
            assert shown() == [False, True, True]
            raise InterruptedError
    except InterruptedError:
        assert shown() == [True, False, True]


def check_numbers_above_255():
    """Every tree keeps its number, on its thin wood too; the bark mask and the measured trunks know the thick wood only."""
    trunk, twigs = np.zeros((2, 40, 60), np.float32)
    trunk[:, 10:20], twigs[:5, 30:50] = 1, 1
    shares = {planted_stand.object_name(300, "trunk-and-limbs"): trunk, planted_stand.object_name(300, "twigs-and-branches"): twigs}
    written, trees = {}, [{"kind": "some-tree/variant-01-light", "at_m": [0, 0]}]*300
    planted = {planted_stand.object_name(300, "trunk-and-limbs"): {"bark-values": "{}"}}
    with (tempfile.TemporaryDirectory() as folder, mock.patch.object(tree_masks.bpy.data, "objects", planted),
          mock.patch.object(tree_masks.bark_mask, "write_grey", lambda path, values, depth=np.uint8: written.update({path.name: values.astype(depth)}))):
        tree_masks.write(Path(folder)/"row.png", trees, [0, -5, 1.6], lambda name: shares.get(name, 0.), 50)
        facts = json.loads((Path(folder)/"row-trees.json").read_text())
    numbers = written["row-trees.png"]
    assert numbers.dtype == np.uint16 and numbers[20, 15] == numbers[2, 40] == 300 and numbers[39, 59] == 0
    assert written["row-bark-mask.png"][2, 40] == 0 and written["row-limbs-mask.png"][2, 40] == 255
    assert [(one["number"], one["width_px"], one["bark_px"]) for one in facts] == [(300, 10, 400)]


def check_twig_before_a_trunk():
    """Where a twig of one tree covers part of another tree's trunk, the masks give the trunk's share only."""
    trunk, twig = np.zeros((2, 40, 60), np.float32)
    trunk[:, 10:30], twig[10:12, 5:35] = 1, .4
    trunk[10:12, 10:30] = .6
    for trunk_of, twig_of in ((1, 2), (2, 1)):
        shares = {planted_stand.object_name(trunk_of, "trunk-and-limbs"): trunk, planted_stand.object_name(twig_of, "twigs-and-branches"): twig}
        written, trees = {}, [{"kind": "some-tree/variant-01-light", "at_m": [0, 0]}]*2
        planted = {planted_stand.object_name(trunk_of, "trunk-and-limbs"): {"bark-values": "{}"}}
        with (tempfile.TemporaryDirectory() as folder, mock.patch.object(tree_masks.bpy.data, "objects", planted),
              mock.patch.object(tree_masks.bark_mask, "write_grey", lambda path, values, depth=np.uint8: written.update({path.name: values.astype(depth)}))):
            tree_masks.write(Path(folder)/"row.png", trees, [0, -5, 1.6], lambda name: shares.get(name, 0.), 50)
        assert written["row-bark-mask.png"][10, 15] == 153 and written["row-limbs-mask.png"][10, 15] == 0


def check_stem_of_two_rings():
    """A straight stem without points near the ground is measured at the ring nearest to it."""
    points, _ = tube(-.2, 1.5, 0., rings=2)
    assert np.allclose(root_shape.outline(points)[0], .12) and not root_shape.has_roots(points)


def tube(low_m, high_m, x_m, radius_m=.12, sides=12, rings=30):
    """An upright piece of wood: points and triangles."""
    turn, height = np.meshgrid(np.arange(sides)*2*np.pi/sides, np.linspace(low_m, high_m, rings))
    points = np.stack([x_m+radius_m*np.cos(turn), radius_m*np.sin(turn), height], -1).reshape(-1, 3)
    low = (np.arange(rings-1)[:, None]*sides+np.arange(sides)).ravel()
    after = low-low % sides+(low+1) % sides
    return points, np.r_[np.c_[low, after, low+sides], np.c_[after, after+sides, low+sides]]


def check_roots_only_in_the_soil():
    """A stem that goes into the ground gets roots; a limb that begins above it, and a stub that ends low, stay as they are and stop nothing."""
    pieces = [tube(-.1, 2, 0), tube(.32, 2, 2), tube(-.1, .3, 4)]
    start = np.cumsum([0, *(len(points) for points, _ in pieces)])
    points, faces = np.concatenate([points for points, _ in pieces]), np.concatenate([own+first for first, (_, own) in zip(start, pieces)])
    moved, _ = root_shape.rooted(points, root_shape.stems(points, faces), 1., 1., np.random.default_rng(1))
    changed = [bool((moved[first:end] != points[first:end]).any()) for first, end in zip(start, start[1:])]
    assert changed == [True, False, False], changed


def check_order_of_parts():
    """Fresh bark numbers the trunk parts as the build does, in whatever order the vendor lists them."""
    parts = ["Leaf_01", "Trunk_02", "Scar_01", "Trunk_01"]
    arrays = {"parts": np.array(parts), "slot": np.arange(4), "triangles": np.arange(12).reshape(4, 3), "vertices": np.zeros((12, 3)),
              "uv": np.zeros((4, 3, 2)), "normals": np.zeros((4, 3, 3))}
    assert fresh_bark.parts_in_order(arrays) == ["Trunk_01", "Trunk_02", "Leaf_01", "Scar_01"]


def check_scars():
    """A cell is cut by the width and the height of its picture, and a stand without a picture of scars asks for none."""
    across, down = np.meshgrid(np.arange(400), np.arange(100))
    cell = prepare_scars.cut(np.dstack([across, down]), .5, .5, .1, .1)
    assert abs(np.ptp(cell, axis=(0, 1))-(100, 25)).max() <= 1
    with tempfile.TemporaryDirectory() as folder:
        assert stand_trees.bark_change(Path(folder)) == {"in_a_stand": True, "scars_folder": None}


def check_loader():
    """plant() refuses trees whose bark knows no values of its own."""
    try:
        planted_stand.plant([], SimpleNamespace(asset=Path("any")), {})
    except TypeError as error:
        assert "StandKinds" in str(error)
    else:
        raise AssertionError("another loader went through")


if __name__ == "__main__":
    for name, check in list(globals().items()):
        if name.startswith("check_"):
            check()
            print("ok", name.removeprefix("check_").replace("_", " "))
