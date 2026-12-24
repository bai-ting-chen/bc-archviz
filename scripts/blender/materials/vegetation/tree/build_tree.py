"""Build one prepared tree into the open scene. Nothing else in the scene is read, changed or removed.

    asset, variant = Path(archviz.library("local", "<tree>")), "variant-03"
    settings, views = tree_settings(asset, variant), record_of(asset, variant)["views"]
    built = build_tree(asset, variant, settings, views)
    if not check(built, settings["known_open_ends"]):       # check/build_check.py prints what is wrong
        raise SystemExit(1)

The tree stands with its foot at the origin; now built.objects can be moved, linked elsewhere or stored (stored_trees.py)."""
import hashlib
import json
import math
from pathlib import Path
from typing import NamedTuple

import bpy
import numpy as np

from materials.vegetation import leaf_blades, leaf_contacts, leaf_material
from materials.vegetation.tree import tree_facts
from materials.vegetation.tree.bark.bark_materials import LAYERS
from materials.vegetation.tree.bark.scan_facts import NO_SCAN
from materials.vegetation.tree.mesh_objects import mesh_object
from materials.vegetation.tree.twigs import leaf_stalks, stalk_strips, twig_geometry
from materials.vegetation.tree.wood.bark_texture import lay_bark
from materials.vegetation.tree.wood.branch_bases import ringed_branches
from materials.vegetation.tree.wood.joint_pictures import pinched
from materials.vegetation.tree.wood.wood_meshes import build_wood

STALK_DIAMETER_M = .00194


class BuiltTree(NamedTuple):
    """The objects of a tree, and what the build check compares them with."""
    objects: list
    leaves: bpy.types.Object
    wood: list                          # thin wood, displaced wood and knots, as far as the tree has them
    leaf_places: np.ndarray             # feet of the vendor's leaves
    leaf_feet: np.ndarray               # feet of the built leaves
    one_picture: bool                   # the bark shows its picture in one piece, without ridge sets


def scan_folder(asset, name):
    """Path of a bark scan: in library/local or among the Poly Haven textures. "none" stays."""
    if name == NO_SCAN:
        return name
    shelves = asset.parent, asset.parents[1]/"polyhaven/textures"
    found = [shelf/name for shelf in shelves if (shelf/name).is_dir()]
    if not found:
        raise FileNotFoundError(f"no folder {name} in {' or '.join(map(str, shelves))}")
    return str(found[0])


def raised(points, height_m):
    """The same places, higher above the ground."""
    return points+np.array((0, 0, height_m), points.dtype)


def untangled(leaves, flat, shape, derived):
    """Leaves turned apart until none cross; kept beside the tree, since it takes minutes. The key covers what shapes them: settings in their
    own order, which decides the draw of the pictures, the vendor's leaves and the code."""
    digest = hashlib.sha1(json.dumps(shape).encode()+leaves["vertices"].tobytes())
    for module in (leaf_blades, leaf_contacts):
        digest.update(Path(module.__file__).read_bytes())
    stored = derived/f"untangled-leaves-{digest.hexdigest()[:12]}.npz"
    if stored.exists():
        print("CROSSING reused", stored.name, flush=True)
        return leaves | dict(np.load(stored))
    leaves = leaf_contacts.untangle(leaves, flat())
    np.savez(stored, **{name: leaves[name] for name in ("vertices", "uv", "quads", "part", "start", "tone", "clump", "base", "rolled", "second")})
    return leaves


def build_leaves(name, places, pictures, stem, look, shape, derived=None, light=False):
    """Leaves at the given places as one object. derived: folder that keeps them untangled; without it they may cross, as litter does.
    Returns the object and the arrays of its blades."""
    places = leaf_blades.with_second_leaves(places, shape)
    leaves = leaf_blades.blades(places, pictures, shape)
    if derived:
        leaves = untangled(leaves, lambda: leaf_blades.blades(places, pictures, shape, unrolled=True), shape, derived)
    if light:
        leaves = leaf_blades.simplified(leaves)
    parts, repeat = sorted(set(leaves["part"])), leaves["quads_per_leaf"]
    item = mesh_object(name, leaves["vertices"], leaves["quads"], leaves["uv"], [leaf_material.leaf(stem, part, look) for part in parts],
                       np.repeat(np.searchsorted(parts, leaves["part"]), repeat))
    for field in ("tone", "clump"):
        item.data.attributes.new(f"leaf-{field}", "FLOAT", "FACE").data.foreach_set("value", np.repeat(leaves[field], repeat))
    return item, leaves


def bark_look(asset, tree, bark, stem):
    """The bark's settings with what the shader needs to know of this tree's pictures. Returns them and the picture size of each trunk part."""
    unknown = set(bark["layers_off"])-set(LAYERS)
    if unknown:
        raise KeyError(f"layers_off names layers that do not exist: {sorted(unknown)}; there are {', '.join(LAYERS)}")
    trunk_parts = [str(part) for part in tree["parts"] if part.startswith("Trunk")]
    sizes_px = {part: tuple(bpy.data.images.load(f"{stem}{part}_albedo.jpg", check_existing=True).size) for part in trunk_parts}
    if "knot-folds" in bark["layers_off"]:          # they lie on the knot and on the bark round it
        bark = bark | {"knot_folds": 0}
    return bark | {"scan": scan_folder(asset, bark["scan"]), "trunk_parts": trunk_parts, "trunk_picture_px": sizes_px[trunk_parts[0]]}, sizes_px


def build_tree(asset, variant, settings, views, light=False):
    """asset: library/local/<tree>. variant: a prepared one. settings: tree_settings(). views: the "leaf" and "trunk" cameras of its record;
    wood near them gets its full detail. light: a tree for the background, with a third of the leaf faces and the vendor's own thin branches."""
    asset = Path(asset)
    derived, stem = asset/"derived", str(asset/"maps"/tree_facts.map_stem(asset))
    tree = tree_facts.with_parts_in_order(dict(np.load(asset/f"{variant}.npz")))
    places = dict(np.load(derived/f"{variant}-leaves.npz"))
    if settings["raised_m"]:
        for holder, name in ((tree, "vertices"), (places, "base"), *([(tree["knots"], "vertices")] if "knots" in tree else [])):
            holder[name] = raised(holder[name], settings["raised_m"])
    pictures = json.loads((derived/f"{variant}-leaf-pictures.json").read_text())
    leaves, blades = build_leaves("leaves", places, pictures, stem, settings["leaf"], settings["leaf-shape"], derived, light)
    strips, strip_boxes = stalk_strips.find(tree, pictures, places["base"]) if settings["stalks_from_strips"] else ((), {})

    look, sizes_px = bark_look(asset, tree, settings["bark"], stem)
    thick = np.load(derived/f"{variant}-thick-bark.npy")
    density = tree_facts.in_one_picture_size(tree, np.load(derived/f"{variant}-bark-density.npy"), sizes_px)
    density = tree_facts.limited_to_trunk_girth(tree, density)
    corner_fields = {"pinched": pinched(tree, np.load(derived/f"{variant}-bark-distortion.npy"))}
    face_fields, laid = lay_bark(tree, density, look, thick)
    corner_fields |= laid
    look["trunk_diameter_m"] = tree["trunk-girth-m"]/math.pi
    if not light and ringed_branches(tree, density).any():
        thick = twig_geometry.rebuild(tree, density, leaves, blades, thick, face_fields, corner_fields, views, settings["clustered_end_buds"], derived)
    wood = build_wood(tree, thick, face_fields, corner_fields, stem, derived, look)
    feet = leaf_blades.feet_and_directions(blades)[0]
    stalks = [leaf_stalks.build(strips, strip_boxes, stem, STALK_DIAMETER_M, feet, wood[:2])] if len(strips) else []
    return BuiltTree([leaves, *wood, *stalks], leaves, wood, places["base"], feet, look["scan"] == NO_SCAN)
