"""A neutral place to judge many trunks in: planted trees that share their meshes, a forest floor, more trees behind, one sky.

    blender -b --python-exit-code 1 -P stand_scene.py -- <project> <stand folder> <views>

The stand folder holds stand.json: "trees" (planted_stand.py), "bark" (changes to stand_defaults.json), "floor-leaves" (a tree whose leaves lie on
the ground, {"tree": ..., "variant": ...}; how many and where: "fallen-leaves"), "close-trunks-up-to-m" (a height: up to it trunks with "relief" are rendered a few at a time, close_trunks.py), and any value of
trial/trial_defaults.json but its neighbours. Trees are stored ones (stored_trees.py);
stand_trees.py makes their bark ready.
views, with commas: "<view>-<light>". This script empties the scene it runs in, so it runs only in a background Blender."""
import json
from pathlib import Path
import sys
import tempfile

import bpy
from mathutils.kdtree import KDTree
import numpy as np

SCRIPTS = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(SCRIPTS))
import core.archviz as archviz
from materials.vegetation.leaf_blades import clump_noise
from materials.vegetation.tree.build_tree import build_leaves
from materials.vegetation.tree.stand import close_trunks, foot_soil, planted_stand, species, stand_trees, tree_masks
from materials.vegetation.tree.tree_facts import map_stem
from materials.vegetation.tree.tree_settings import laid_over, tree_settings
from materials.vegetation.tree.trial import planted_trees
from materials.vegetation.tree.trial.trial_scene import Trial, build_ground, fallen_leaves, pictures_in
from materials.vegetation.tree.trial.trial_settings import trial_settings

DEFAULTS = json.loads(Path(__file__).with_name("stand_defaults.json").read_text(encoding="utf-8"))
ONLY_HERE = "trees", "bark", "floor-leaves", "close-trunks-up-to-m"
THROWN, LEAVES_SEED = 5, 8                # so many leaves are thrown for one that stays
HOLLOW_M, HOLLOWS = 1.1, 2.2             # width of a heap, and how much fuller it is, in powers of e
AT_FEET, FOOT_REACH_M = 14., .55
NO_CAMERA = {"eye_m": [0, 0, 1.6], "target_m": [0, 1, 1.6], "lens_mm": 35}     # every view of a stand brings its own


def gathered_leaves(look, feet_m, radii_m):
    """Places for fallen leaves: the wind heaps them at feet and in hollows and leaves other places almost bare. In the form of leaf_blades.
    look: group "fallen-leaves"; they lie within "radius_m" of a place that far in front of the camera. feet_m, radii_m: places and trunks of the trees."""
    loose = fallen_leaves(look | {"count": look["count"]*THROWN}, (0, look["radius_m"]))
    places, random = loose["base"], np.random.default_rng(LEAVES_SEED)
    to_foot_m = KDTree(len(feet_m))
    for number, (x, y) in enumerate(feet_m):
        to_foot_m.insert((x, y, 0), number)
    to_foot_m.balance()
    number, away_m = (np.array(found) for found in zip(*(to_foot_m.find((x, y, 0))[1:] for x, y, _ in places)))
    places[:, 2] += foot_soil.usual_height_m(away_m, np.array(radii_m)[number])
    hollows = clump_noise(np.c_[places[:, :2], np.zeros(len(places))], HOLLOW_M, random)
    wish = np.exp(HOLLOWS*hollows)+AT_FEET*np.exp(-(away_m/FOOT_REACH_M)**2)
    kept = np.argsort(random.random(len(wish))**(1/wish))[-look["count"]:]
    return {name: values[kept] for name, values in loose.items()}


class StandScene(Trial):
    """The trial's ground, sky and cameras round a stand of trees instead of one tree."""

    def __init__(self, folder, settings, local, stand):
        self.folder, self.settings, self.lit, self.offsets = folder, settings, None, {}
        self.kinds = stand_trees.StandKinds(local)
        self.shown_kinds = list(dict.fromkeys(tree["kind"] for tree in stand["trees"]))
        self.trees = stand["trees"]
        self.radii_m = [species.trunk_width_m(local, tree)/2 for tree in self.trees]
        self.close_up_to_m, self.boxes = stand.get("close-trunks-up-to-m"), []
        self.shares, self.px_per_m = [], None
        self.ground = build_ground(settings["ground"], settings["horizon"])
        look = laid_over(DEFAULTS["bark"], stand.get("bark", {}), folder/"stand.json")
        self.parts_of_trees = planted_stand.plant(stand["trees"], self.kinds, look)
        foot_soil.heap(self.trees, self.radii_m, self.ground.data.materials[0], look["seed"])
        if settings["horizon"]["layers"]:
            planted_trees.belt([self.kinds.stored(kind) for kind in self.shown_kinds], settings["horizon"])
        if "floor-leaves" in stand:
            self.floor_leaves(local/stand["floor-leaves"]["tree"], stand["floor-leaves"]["variant"])
        archviz.render_setup(100, 100, settings["samples"], settings["view_look"])
        bpy.context.scene.cycles.transparent_max_bounces = settings["transparent_bounces"]

    def floor_leaves(self, asset, variant):
        """Leaves of one of these trees on the ground, where "fallen-leaves" says; its "pictures" are the tree's own if it names none."""
        fallen, look = self.settings["fallen-leaves"], tree_settings(asset, variant)
        if not fallen["count"]:
            return
        outlines = json.loads((asset/f"derived/{variant}-leaf-pictures.json").read_text())
        build_leaves("fallen-leaves", gathered_leaves(fallen, [tree["at_m"] for tree in self.trees], self.radii_m), outlines, str(asset/"maps"/map_stem(asset)),
                     look["leaf"] | fallen["leaf"], look["leaf-shape"] | fallen["leaf-shape"] | {"pictures": fallen["pictures"] or look["leaf-shape"]["pictures"]})

    def plant(self, neighbours):
        """The stand is planted already."""

    def camera(self, name, view, light):
        """The camera of a view, and the boxes of the trunks it sees close."""
        camera, lawn = super().camera(name, view, light)
        if self.close_up_to_m:
            trunks = {number: bpy.data.objects[planted_stand.object_name(number, planted_stand.BARK[0])] for number, tree in enumerate(self.trees, 1) if tree.get("relief")}
            boxes = {number: close_trunks.box_of(trunk, camera, view["size_px"], self.close_up_to_m) for number, trunk in trunks.items()}
            self.boxes = close_trunks.joined({number: box for number, box in boxes.items() if box})
        return camera, lawn

    def picture(self, path, name, view, light):
        """One view; with "close-trunks-up-to-m" first without real depth, then box by box with it."""
        if not self.close_up_to_m:
            super().picture(path, name, view, light)
            return
        self.shares = []
        with close_trunks.depth_by_turns(self.parts_of_trees) as real_depth_on, tempfile.TemporaryDirectory() as folder:
            real_depth_on([])
            super().picture(path, name, view, light)
            if name == "meter":
                return
            whole, boxes, part = close_trunks.read(path), self.boxes, Path(folder)/"box.png"
            for box, numbers in boxes:
                print("CLOSE TRUNKS", numbers, box, flush=True)
                real_depth_on(numbers)
                with close_trunks.only_box(box, view["size_px"]):
                    super().picture(part, name, view, light)
                close_trunks.laid_in(whole, close_trunks.read(part), box)
        close_trunks.write(path, whole)
        if view["bark_mask"]:
            of_whole, *of_boxes = self.shares
            shares = close_trunks.laid_in_shares(of_whole, list(zip((box for box, _ in boxes), of_boxes)), view["size_px"])
            tree_masks.write(path, self.trees, view["eye_m"], shares, self.px_per_m)

    def write_masks(self, path, view):
        """The bark, the limbs and the number of every tree. With close trunks they are kept until all boxes are there (picture())."""
        shares, self.px_per_m = tree_masks.seen_now(), tree_masks.px_per_m_at_1m()
        if self.close_up_to_m:
            self.shares.append(shares)
        else:
            tree_masks.write(path, self.trees, view["eye_m"], shares, self.px_per_m)


def main():
    """Plant and render what was asked."""
    if not bpy.app.background:
        raise SystemExit("stand_scene.py empties the scene: run it with blender -b")
    project, folder, requests = sys.argv[sys.argv.index("--")+1:]
    folder = Path(folder)
    archviz.set_project(project)
    stand = json.loads((folder/"stand.json").read_text(encoding="utf-8"))
    fallen = {"fallen-leaves": DEFAULTS["fallen-leaves"] | stand.get("fallen-leaves", {})}
    settings = trial_settings({name: value for name, value in stand.items() if name not in ONLY_HERE} | fallen,
                              {"trunk_clear_m": 0., "views": dict.fromkeys(("whole", "trunk", "leaf"), NO_CAMERA)}, folder/"stand.json")
    pictures = pictures_in(requests.split(","), settings)
    for item in list(bpy.data.objects):
        bpy.data.objects.remove(item)
    scene = StandScene(folder, settings, Path(archviz.library("local")), stand)
    for name, light in pictures:
        scene.render(name, light)


if __name__ == "__main__":
    main()
