"""Try recipes for near leaves side by side on one branch in the light of its scene (take_branch.py), and print the time of each.

    blender -b --python-exit-code 1 -P try_branch.py -- <branch folder> <samples> <recipes.json> <out folder>

recipes.json: by name what differs from near_leaves/near_leaf_recipe.json; a group set to null is left out:
{"plain": {"detail": null, "material": null, "shape": null}, "recipe": {}, "thicker-rim": {"material": {"rim": 4}}}
Writes <name>.png and <name>.exr, linear light. This script empties the scene it runs in, so it runs only in a background Blender."""
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import time

import bpy
import numpy as np

SCRIPTS = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(SCRIPTS))
import core.archviz as archviz
from materials.vegetation.tree.near_leaves import linear_render, near_leaves
from materials.vegetation.tree.stand.close_trunks import only_box
from renderer.finals.final_images import png_from_exr

KINDS = "objects", "collections", "meshes", "cameras", "materials", "images", "worlds", "node_groups", "libraries"         # that a trial brings into the file


@contextmanager
def nothing_left_behind():
    """What a with block brings into the file leaves it again. Never read_factory_settings(): it takes the extensions of Blender apart."""
    before = {item for kind in KINDS for item in getattr(bpy.data, kind)}
    try:
        yield
    finally:
        bpy.data.batch_remove([item for kind in KINDS for item in getattr(bpy.data, kind) if item not in before])


def light_of(picture):
    """A world that shines as this panorama."""
    world = bpy.data.worlds.new("round-the-branch")
    world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()
    around, background, output = (tree.nodes.new(kind) for kind in ("ShaderNodeTexEnvironment", "ShaderNodeBackground", "ShaderNodeOutputWorld"))
    around.image = bpy.data.images.load(str(picture))
    tree.links.new(around.outputs[0], background.inputs[0])
    tree.links.new(background.outputs[0], output.inputs[0])
    return world


def opened(folder, trial):
    """The branch in its light, as it was taken. Returns its leaves."""
    with bpy.data.libraries.load(str(folder/"branch.blend")) as (stored, wanted):
        wanted.objects = stored.objects
    items, scene = {item.name: item for item in wanted.objects}, bpy.context.scene
    for item in items.values():
        scene.collection.objects.link(item)
    archviz.render_setup(*trial["size_px"], look=trial["view_look"], exposure=trial["exposure"])
    for name, value in trial["light_paths"].items():
        setattr(scene.cycles, name, value)
    scene.camera, scene.world = items[trial["camera"]], light_of(folder/"panorama.exr")
    return items[trial["leaves"]]


def main():
    """Every recipe on a fresh branch."""
    if not bpy.app.background:
        raise SystemExit("try_branch.py empties the scene: run it with blender -b")
    folder, samples, recipes, out = sys.argv[sys.argv.index("--")+1:]
    folder, out = Path(folder), Path(out)
    trial, recipes = json.loads((folder/"trial.json").read_text()), json.loads(Path(recipes).read_text())
    recipes = {name: near_leaves.recipe_with(change) for name, change in recipes.items()}
    out.mkdir(parents=True, exist_ok=True)
    bpy.data.batch_remove(list(bpy.data.objects))            # of the start file
    for name, recipe in recipes.items():
        with nothing_left_behind():
            leaves, began = opened(folder, trial), time.time()
            near_leaves.give(leaves, trial["tree_folder"], trial["variant"], recipe, lambda middles: np.ones(len(middles), bool))
            built = time.time()
            with only_box(trial["box_px"], trial["size_px"]):
                linear_render.write_exr(out/f"{name}.exr", linear_render.taken(int(samples)))
            png_from_exr(str(out/f"{name}.exr"), str(out/name))
            print("TRIED", name, "built in", round(built-began, 1), "s, rendered in", round(time.time()-built, 1), "s", flush=True)


if __name__ == "__main__":
    main()
