"""Give the leaves close to the camera modelled shape and signs of thickness, in the open scene:

    recipe = near_leaves.recipe_with({})                                   # near_leaf_recipe.json; or {"material": {"rim": 2}} to differ from it
    near_leaves.give(leaves, asset, "variant-03", recipe, near_leaves.seen_near(camera, (4800, 3200)))

leaves: the leaf object of one planted tree. asset: library/local/<tree>, prepared by prepare/leaf_pictures.py and prepare/leaf_thickness.py. The object
gets its own mesh and materials; other trees that shared them and the stored tree stay as they are."""
import json
from pathlib import Path

import bpy
import numpy as np

from materials.vegetation.tree.near_leaves import leaf_detail, modelled_leaves, thickness_look
from materials.vegetation.tree.near_leaves.leaf_files import prepared
from materials.vegetation.tree.near_leaves.leaf_layout import lay_out, usual_length_m
from materials.vegetation.tree.tree_settings import laid_over

NEAR_M = 10                             # farther away thickness is far below a pixel
BESIDE_PICTURE = 1.15                   # leaves a little outside the picture throw light and shadow into it


def recipe_with(change):
    """The recipe with other values. A group set to null is left out: "detail", "material" or "shape"."""
    return laid_over(json.loads(Path(__file__).with_name("near_leaf_recipe.json").read_text(encoding="utf-8")), change, "the recipe")


def give(leaves, asset, variant, recipe, is_wanted):
    """Apply a recipe to one planted leaf object. is_wanted: tells from the middles of all leaves in the world which are modelled; the material changes on
    all leaves of the object. Returns the objects of the modelled leaves."""
    folder = prepared(asset, variant)
    bpy.context.view_layer.update()         # a tree that was just linked or moved does not know its place yet
    leaves.data = leaves.data.copy()
    for slot, material in enumerate(leaves.data.materials):
        leaves.data.materials[slot] = material.copy()
    lay_out(leaves.data)
    if recipe["detail"]:
        leaf_detail.give(leaves.data.materials, folder, recipe["detail"])
    if recipe["material"]:
        thickness_look.give(leaves.data.materials, folder, recipe["material"] | ({"arch": 0} if recipe["shape"] else {}), usual_length_m(leaves))
    return modelled_leaves.exchange(leaves, folder, is_wanted, recipe["shape"]) if recipe["shape"] else []


def on_picture(camera, size_px):
    """A function from places in the world to their place in the picture (-1 to 1 from left to right and from bottom to top) and their distance
    from the camera, below 0 behind it."""
    bpy.context.view_layer.update()
    to_camera = np.array(camera.matrix_world.inverted())
    lens = np.array(camera.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=size_px[0], y=size_px[1]))

    def seen(places):
        local = places@to_camera[:3, :3].T+to_camera[:3, 3]
        shown = np.c_[local, np.ones(len(local))]@lens.T
        return shown[:, :2]/np.maximum(np.abs(shown[:, 3:]), 1e-9), np.linalg.norm(local, axis=1)*np.where(local[:, 2] < 0, 1, -1)
    return seen


def seen_near(camera, size_px, near_m=NEAR_M):
    """The usual is_wanted of give(): what this camera sees from near."""
    seen = on_picture(camera, size_px)

    def is_wanted(places):
        place, away_m = seen(places)
        return (away_m > 0) & (away_m < near_m) & (np.abs(place) < BESIDE_PICTURE).all(1)
    return is_wanted
