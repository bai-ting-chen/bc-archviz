"""Give a stored light tree fewer triangles in the wood that no picture of a stand shows: twigs and leaf stalks. Trunk, limbs and leaves stay.

    blender -b --python-exit-code 1 -P thin_out.py -- <project> <tree>/<variant>-light [...]

Replaces derived/built-<variant>-light.blend and keeps the full one beside it as built-<variant>-light-full.blend. Run once, after store-light.
A tree is never thinned below LEAST_SHARE: beyond that, twigs fold flat and turn their faces inward, and points join across limbs. Measured on
linden V87 03 (2.8 million): at .22 of its triangles 24 % of the surface was turned and .14 % of the triangles stood off the wood, at .43 less than 3 % and none. Linden V100
at two thirds still had 4 to 6 % turned corners, so trees up to MOST_TRIANGLES stay whole."""
import shutil
import sys
from pathlib import Path

import bpy

SCRIPTS = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(SCRIPTS))
import core.archviz as archviz
from materials.vegetation.tree import stored_trees
from materials.vegetation.tree.stand import thin_wood_mend

MOST_TRIANGLES = {"twigs-and-branches": 1_200_000, "leaf-stalks": 500_000}       # a twig keeps three sides, a stalk is under a pixel from 5 m on
LEAST_SHARE = {"twigs-and-branches": .5}      # of the triangles of the full tree; stalks may lose more, each is a strip by itself


def triangles(item):
    """Triangles of a mesh object."""
    return sum(len(face.vertices)-2 for face in item.data.polygons)


def thinned(item, most):
    """The same object with at most so many triangles, its attributes kept."""
    now = triangles(item)
    if now <= most:
        return
    if item.name not in bpy.context.scene.objects:
        bpy.context.scene.collection.objects.link(item)
    fewer = item.modifiers.new("fewer", "DECIMATE")
    fewer.ratio = max(most/now, LEAST_SHARE.get(item.name.split(".")[0], 0))
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(item.evaluated_get(bpy.context.evaluated_depsgraph_get()), preserve_all_data_layers=True, depsgraph=bpy.context.evaluated_depsgraph_get())
    name = item.data.name
    item.modifiers.remove(fewer)
    item.data.name = f"{name}-full"
    item.data, mesh.name = mesh, name
    if "bark-girth" in mesh.attributes:         # stalks have no wood below them
        print("SAILS", name, thin_wood_mend.mend(mesh), flush=True)
    print("THINNED", name, now, "to", triangles(item), "attributes", len(mesh.attributes), flush=True)


def main():
    project, *kinds = sys.argv[sys.argv.index("--")+1:]
    archviz.set_project(project)
    for item in list(bpy.data.objects):
        bpy.data.objects.remove(item)
    local = Path(archviz.library("local"))
    for kind in kinds:
        path = stored_trees.stored_path(local/"any", kind)
        full = path.with_stem(f"{path.stem}-full")
        if full.exists():
            raise FileExistsError(f"{path.name} is thinned already; the full tree is {full.name}")
        shutil.copy2(path, full)
        with bpy.data.libraries.load(str(path)) as (there, here):
            here.objects = there.objects
        for item in here.objects:
            thinned(item, MOST_TRIANGLES.get(item.name.split(".")[0], 1e12))
        bpy.data.libraries.write(str(path), set(here.objects), path_remap="RELATIVE_ALL", compress=True)
        print("STORED", path.name, round(path.stat().st_size/1e6), "MB", flush=True)
        for item in here.objects:
            bpy.data.objects.remove(item)


if __name__ == "__main__":
    main()
