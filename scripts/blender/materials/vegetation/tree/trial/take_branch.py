"""Take the near leaves and twigs of one crop out of any scene, with the light round them as a panorama, so that leaves can be tried alone and fast
(try_branch.py). In your own script, with the scene open, its resolution and exposure set:

    take_branch.take([leaves, *wood], camera, (380, 60, 1080, 560), asset, "variant-03", out_folder)

or on a saved scene, through its active camera:

    blender -b <scene.blend> --python-exit-code 1 -P take_branch.py -- <tree folder> <variant> <objects of the tree, leaves first, with commas> <left,top,right,bottom in px> <out folder>

Writes branch.blend (leaves as planted, twigs, camera), panorama.exr and trial.json. The scene is as before afterwards, also when a render fails."""
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np

SCRIPTS = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(SCRIPTS))
from materials.vegetation.tree.check.build_check import stored_values
from materials.vegetation.tree.edit.bark_mask import set_for_now
from materials.vegetation.tree.near_leaves import linear_render
from materials.vegetation.tree.near_leaves.leaf_layout import layout_of
from materials.vegetation.tree.near_leaves.near_leaves import NEAR_M, on_picture
from renderer.mask_passes import hidden_from_render

BESIDE_PX = 100                         # leaves a little outside the crop throw light and shadow into it
PANORAMA_PX, PANORAMA_SAMPLES = (2048, 1024), 512
LIGHT_PATHS = "max_bounces", "diffuse_bounces", "transmission_bounces", "transparent_max_bounces", "sample_clamp_direct", "sample_clamp_indirect"


def in_box(seen, places, box_px, size_px, near_m):
    """Which places in the world the crop shows from near, with some room round it. seen: of near_leaves.on_picture()."""
    on_it, away_m = seen(places)
    x, y = (on_it[:, 0]+1)/2*size_px[0], (1-on_it[:, 1])/2*size_px[1]
    left, top, right, bottom = box_px
    return (away_m > 0) & (away_m < near_m) & (x > left-BESIDE_PX) & (x < right+BESIDE_PX) & (y > top-BESIDE_PX) & (y < bottom+BESIDE_PX)


def in_world(item, points):
    """Points of an object in the world."""
    matrix = np.array(item.matrix_world)
    return points@matrix[:3, :3].T+matrix[:3, 3]


def part_of(item, wanted, name):
    """These points of an object, and the faces between them, as an object of its own."""
    part, matrix = item.copy(), item.matrix_world.copy()
    mesh = bmesh.new()
    mesh.from_mesh(item.data)
    mesh.verts.ensure_lookup_table()
    bmesh.ops.delete(mesh, geom=[mesh.verts[index] for index in np.flatnonzero(~wanted)], context="VERTS")
    part.data = item.data.copy()
    mesh.to_mesh(part.data)
    mesh.free()
    part.name, part.parent, part.matrix_world = name, None, matrix
    bpy.context.scene.collection.objects.link(part)
    return part


def removed(items):
    """Take objects out of the file together with their meshes and cameras."""
    bpy.data.batch_remove([*(item.data for item in items), *items])


def panorama_from(place, path):
    """What stands round a place, as linear light, turned as a world picture wants it."""
    scene = bpy.context.scene
    around = bpy.data.objects.new("panorama", bpy.data.cameras.new("panorama"))
    try:
        around.data.type, around.data.panorama_type = "PANO", "EQUIRECTANGULAR"
        around.location, around.rotation_euler = place, (math.pi/2, 0, -math.pi/2)
        scene.collection.objects.link(around)
        with (set_for_now(scene, camera=around),
              set_for_now(scene.render, use_border=False, use_crop_to_border=False, resolution_x=PANORAMA_PX[0], resolution_y=PANORAMA_PX[1], resolution_percentage=100)):
            linear_render.write_exr(path, linear_render.taken(PANORAMA_SAMPLES, raw_share=0))
    finally:
        removed([around])


def points_in_crop(tree_objects, camera, box_px, size_px, near_m):
    """Of every object that is rendered which of its points the crop shows, whole leaves only, and the middle of these leaves in the world."""
    seen, leaves, wanted = on_picture(camera, size_px), tree_objects[0], {}
    for item in (item for item in tree_objects if not item.hide_render):
        points = in_world(item, stored_values(item.data.vertices, "co", 3))
        if item is leaves:
            layout = layout_of(item.data)
            wanted[item] = np.repeat(in_box(seen, points.reshape(layout.leaves, -1, 3).mean(1), box_px, size_px, near_m), layout.points)
            middle = points[wanted[item]].mean(0) if wanted[item].any() else None
            print("BRANCH", wanted[item].sum()//layout.points, "leaves, middle", middle, flush=True)
        else:
            wanted[item] = in_box(seen, points, box_px, size_px, near_m)
    if leaves not in wanted or not wanted[leaves].any():
        raise ValueError(f"the crop shows no leaf of {leaves.name} within {near_m} m")
    return {item: points for item, points in wanted.items() if points.any()}, middle


def take(tree_objects, camera, box_px, asset, variant, out, near_m=NEAR_M):
    """tree_objects: of one planted tree, the leaf object first. box_px: of the picture as the scene renders it. asset, variant: which tree it is."""
    scene, out, size_px = bpy.context.scene, Path(out), linear_render.picture_size()
    out.mkdir(parents=True, exist_ok=True)
    wanted, middle = points_in_crop(tree_objects, camera, box_px, size_px, near_m)
    inside, outside = [], []
    try:
        for item, points in wanted.items():
            inside.append(part_of(item, points, f"branch-{item.name}"))
            outside.append(part_of(item, ~points, f"rest-{item.name}"))
        with hidden_from_render([*inside, *wanted]):
            panorama_from(middle, out/"panorama.exr")
        bpy.data.libraries.write(str(out/"branch.blend"), {camera, *inside}, path_remap="ABSOLUTE", fake_user=True)
        (out/"trial.json").write_text(json.dumps({
            "tree_folder": str(asset), "variant": variant, "leaves": inside[0].name, "camera": camera.name, "size_px": size_px, "box_px": list(box_px),
            "exposure": scene.view_settings.exposure, "view_look": scene.view_settings.look,
            "light_paths": {name: getattr(scene.cycles, name) for name in LIGHT_PATHS}}, indent=1)+"\n")
    finally:
        removed([*inside, *outside])
    print("BRANCH written", out, flush=True)


def main():
    """Take a branch out of the scene that is open."""
    asset, variant, names, box, out = sys.argv[sys.argv.index("--")+1:]
    take([bpy.data.objects[name] for name in names.split(",")], bpy.context.scene.camera, [int(edge) for edge in box.split(",")], Path(asset), variant, out)


if __name__ == "__main__":
    main()
