"""Render every joint profile, a pier on a sloped plinth and herringbone paving in raking light.

blender -b --python-exit-code 1 --python modular_sheet.py -- <output.png>
Also asserts that every unit of the layouts reaches the render.
"""
from dataclasses import replace
from pathlib import Path
import sys

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1]/"blender")]
from wall_fixtures import fixtures
from materials.modular.build.assemble import build_modular
from materials.modular.build.placement import Chart
from materials.modular.layout.bonds import brick_panel
from materials.modular.layout.brick import Brick
from materials.modular.layout.paving import paving

PROFILES = ("flush", "weathered", "struck", "concave", "v", "raked", "beaded", "tuckpointed")
BRICK = Brick(240, 115, 71, 10)
PANEL_WIDTH_MM, PANEL_GAP_MM = 620, 80


def plain(name, rgb):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*rgb, 1)
    shader.inputs["Roughness"].default_value = .85
    return material


def charts():
    for index, profile in enumerate(PROFILES):
        panel = replace(brick_panel("flemish", PANEL_WIDTH_MM, 8, BRICK), profile=profile)
        yield Chart(profile, panel, (index*(PANEL_WIDTH_MM+PANEL_GAP_MM), 0, 1750))
    for chart in fixtures("corner", BRICK):
        x, y, z = chart.origin_mm
        yield replace(chart, origin_mm=(x, y, z+20))
    yield Chart("paving", paving("herringbone", 2525, 1500), (2900, -1300, 60), slope_deg=90)


def light_and_camera():
    bpy.context.scene.world = world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (.35, .42, .5, 1)
    sun = bpy.data.objects.new("raking-sun", bpy.data.lights.new("raking-sun", "SUN"))
    sun.data.energy, sun.data.angle = 4, .01
    sun.rotation_euler = Vector((.75, .35, -.55)).to_track_quat("-Z", "Y").to_euler()
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.location, camera.data.lens = (2.75, -6.5, 2.3), 38
    camera.rotation_euler = (Vector((2.75, 0, 1.1))-camera.location).to_track_quat("-Z", "Y").to_euler()
    for obj in (sun, camera):
        bpy.context.scene.collection.objects.link(obj)
    bpy.context.scene.camera = camera


def rendered_units():
    """Count unit copies, whether separate objects or instances."""
    graph = bpy.context.evaluated_depsgraph_get()
    return sum(1 for item in graph.object_instances
               if item.show_self and item.object.type == "MESH" and "rest-pos" in item.object.data.attributes)


def main(output):
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    count = build_modular(list(charts()), plain("brick", (.36, .13, .07)), plain("mortar", (.45, .42, .37)),
                          fillet_material=plain("fillet", (.8, .78, .72)))
    light_and_camera()
    bpy.context.view_layer.update()
    assert rendered_units() == count, (rendered_units(), count)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.use_denoising = 96, True
    scene.render.resolution_x, scene.render.resolution_y = 2400, 1500
    scene.render.filepath = str(Path(output).resolve())
    bpy.ops.render.render(write_still=True)
    print("units rendered:", count)


main(sys.argv[sys.argv.index("--")+1])
