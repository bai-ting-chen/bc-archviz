"""Renders what snow_fall_check.py wrote: blender -b --factory-startup --python snow_fall_render.py -- <folder with snow.npz>

Writes snow.png there: look at the cap, the ledge, the bars and the clinging grains."""
import os
import sys

import bpy
from mathutils import Vector
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "blender")]
import snow_fall_scene as solids  # noqa: E402
from materials.shared.array_mesh import mesh_object  # noqa: E402
from materials.shared.flat_color_materials import flat_color_material  # noqa: E402
from scene.environment.snow import snow_flakes, snow_grains  # noqa: E402


def main(folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("sky")
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (.75, .82, .95, 1)
    scene.render.engine, scene.cycles.samples = "CYCLES", 64
    scene.render.resolution_x, scene.render.resolution_y = 1400, 1000
    scene.view_settings.view_transform = "Standard"
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.location, camera.data.lens = (1.5, -3.2, 1.5), 60
    camera.rotation_euler = (Vector((1.0, .5, .72)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(camera)
    scene.camera = camera
    bpy.context.view_layer.update()
    stone, snow = flat_color_material("stone", (.16, .15, .14), .8), flat_color_material("snow", (.90, .92, .95), 1.)
    building = [mesh_object(name, points, faces, [stone], smooth=False) for name, (points, faces) in solids.solids().items()]
    blocker = snow_flakes.sight_blocker(building)
    with np.load(os.path.join(folder, "snow.npz")) as made:
        for name in ("", "ridge_"):
            points, faces = made[name + "points"], made[name + "faces"]
            mesh_object(name + "snow", points, faces, [snow])
            print("flakes", snow_flakes.add_flakes(points, faces, blocker, -.25))
        print("grains, clots", snow_grains.add_clinging_snow(made["places"], made["turns"], made["sizes"], made["solid"], snow))
    scene.render.filepath = os.path.join(os.path.abspath(folder), "snow.png")
    bpy.ops.render.render(write_still=True)


main(sys.argv[sys.argv.index("--") + 1])
