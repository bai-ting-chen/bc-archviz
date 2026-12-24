"""A flat lawn that exists only where one camera sees it, dense nearby and thinning out with distance: the ground of a trial scene.

Points are drawn in Python, so it needs no terrain object and no asset file of Blender's. For grass on modelled ground: meadow_graph.py."""
import math
from pathlib import Path

import bpy
import numpy as np

from materials.shared.node_graph import set_modifier_input
from materials.vegetation.blade_build import blade_from_maps
from materials.vegetation.leaf_blades import clump_noise


def clump_collection(library, name, kinds, look):
    """A collection of grass clumps from Poly Haven models; kinds are named model/object."""
    group = bpy.data.collections.new(name)
    for number, item_name in enumerate(kinds):
        model = item_name.split("/")[0]
        with bpy.data.libraries.load(str(Path(library)/model/f"{model}.blend"), link=False) as (_, target):
            target.objects = [item_name.split("/")[1]]
        item = target.objects[0]
        item.name = f"{number:02d}-{item.name}"         # instances are picked in name order
        item.location, item.rotation_euler = (0, 0, 0), (0, 0, 0)
        group.objects.link(item)
        folder = Path(library)/model/"textures"
        pictures = {kind: next(folder.glob(f"{model}_{kind}_*")) for kind in ("diff", "rough", "nor_gl", "alpha")}
        item.data.materials[0] = bpy.data.materials.get(f"{model}-blade") or blade_from_maps(f"{model}-blade", pictures, look)
    return group


def instance_group():
    """Geometry nodes: one clump per point, with the point's own kind, turn and size."""
    tree = bpy.data.node_groups.new("meadow-instances", "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Clumps", in_out="INPUT", socket_type="NodeSocketCollection")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nodes, link = tree.nodes, tree.links.new
    entry, leave = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")
    clumps = nodes.new("GeometryNodeCollectionInfo")
    clumps.inputs["Separate Children"].default_value = True
    clumps.inputs["Reset Children"].default_value = True
    place = nodes.new("GeometryNodeInstanceOnPoints")
    place.inputs["Pick Instance"].default_value = True
    link(entry.outputs["Geometry"], place.inputs["Points"])
    link(entry.outputs["Clumps"], clumps.inputs["Collection"])
    link(clumps.outputs[0], place.inputs["Instance"])
    for name, kind, socket in (("kind", "INT", "Instance Index"), ("turn", "FLOAT_VECTOR", "Rotation"), ("size", "FLOAT", "Scale")):
        value = nodes.new("GeometryNodeInputNamedAttribute")
        value.data_type = kind
        value.inputs["Name"].default_value = name
        link(value.outputs["Attribute"], place.inputs[socket])
    link(place.outputs[0], leave.inputs[0])
    return tree


def points_in_view(camera, look, random):
    """Random ground points the camera can see, thinning out with distance."""
    half_angle = math.atan(.5*36/camera.data.lens)*1.15
    forward = -camera.matrix_world.to_3x3().col[2]
    heading = math.atan2(forward.y, forward.x)
    far = look["far_m"]
    count = int(half_angle*far**2*look["per_m2"])
    distance = far*np.sqrt(random.random(count))
    keep = random.random(count) < np.minimum(1, (look["full_to_m"]/np.maximum(distance, .1))**1.2)
    distance = distance[keep]
    angle = heading+random.uniform(-half_angle, half_angle, len(distance))
    eye = camera.location
    return np.c_[eye.x+distance*np.cos(angle), eye.y+distance*np.sin(angle), np.zeros(len(distance))], distance


def grass(name, camera, library, look, trunk_radius_m):
    """One meadow object for one camera."""
    random = np.random.default_rng(look["seed"])
    points, distance = points_in_view(camera, look, random)
    clear = np.linalg.norm(points[:, :2], axis=1) > trunk_radius_m*random.uniform(.8, 1.25, len(points))
    points, distance = points[clear], distance[clear]
    shares = np.array(list(look["clumps"].values()), float)
    patch = clump_noise(points, look["patch_m"], random)
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set("co", points.astype(np.float32).ravel())
    size = np.clip(random.normal(1, .2, len(points))*(1+.22*patch), .45, 1.7)*look["size"]
    size *= np.maximum(1, (distance/look["full_to_m"])**.5)                  # sparser far clumps still close the sward
    turn = np.c_[random.normal(0, .1, (len(points), 2)), random.uniform(0, 2*np.pi, len(points))]
    for key, kind, values in (("kind", "INT", random.choice(len(shares), len(points), p=shares/shares.sum()).astype(np.int32)),
                              ("turn", "FLOAT_VECTOR", turn.astype(np.float32)), ("size", "FLOAT", size.astype(np.float32))):
        mesh.attributes.new(key, kind, "POINT").data.foreach_set("vector" if kind == "FLOAT_VECTOR" else "value", values.ravel())
    item = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(item)
    modifier = item.modifiers.new("instances", "NODES")
    modifier.node_group = bpy.data.node_groups.get("meadow-instances") or instance_group()
    clumps = bpy.data.collections.get("grass-clumps") or clump_collection(library, "grass-clumps", look["clumps"], look["blade"])
    set_modifier_input(modifier, "Clumps", clumps)
    print("GRASS", len(points), "clumps", flush=True)
    return item
