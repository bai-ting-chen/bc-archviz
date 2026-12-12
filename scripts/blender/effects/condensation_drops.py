"""Condensation drops as geometry in Blender: one spherical cap per simulated drop, and lights that reach only the drops.

Method and numbers: references/effects/condensation.md. Drops are placed in the surface frame
(effects.condensation_surface.surface_frame); which drops to build is chosen by effects.condensation_visible_drops.
"""
import math

import bpy
import numpy as np
from mathutils import Vector

from effects.condensation_masks import footprint_axes
from materials.shared.dielectric import WATER_IOR, dielectric

# footprint elongation from which a drop gets a slightly uneven, then a clearly uneven outline, with the
# outline's unevenness; below the first level a drop has grown round again since its last merge
OUTLINE_LEVELS = ((0.15, 0.09), (0.35, 0.20))
OUTLINES_PER_LEVEL = 3


def remove_objects_with_data(objects):
    """Remove objects from an earlier build, with their mesh or light when nothing else uses it, so a rebuild
    keeps the same names."""
    for scene_object in list(objects):
        data = scene_object.data
        bpy.data.objects.remove(scene_object)
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Light):
                bpy.data.lights.remove(data)


def cap_mesh(name, contact_angle_deg, outline_seed=None, outline_unevenness=0.22, segments=28, rings=7):
    """Spherical cap with contact radius 1 on the z = 0 plane, open underneath. With outline_seed the contact
    line is uneven (a pinned, merged drop): a few random waves round the outline."""
    waves = []
    if outline_seed is not None:
        random = np.random.default_rng(outline_seed)
        waves = [(order, outline_unevenness / order * random.uniform(0.5, 1.0), random.uniform(0.0, 2.0 * math.pi)) for order in (2, 3, 4, 5)]
    angle = math.radians(contact_angle_deg)
    sphere_radius = 1.0 / math.sin(angle)
    centre_z = -sphere_radius * math.cos(angle)
    vertices = [(0.0, 0.0, centre_z + sphere_radius)]
    for ring in range(1, rings + 1):
        polar = angle * ring / rings
        for segment in range(segments):
            turn = 2.0 * math.pi * segment / segments
            reach = sphere_radius * math.sin(polar) * (1.0 + sum(size * math.cos(order * turn + phase) for order, size, phase in waves))
            vertices.append((reach * math.cos(turn), reach * math.sin(turn), centre_z + sphere_radius * math.cos(polar)))
    faces = [(0, 1 + segment, 1 + (segment + 1) % segments) for segment in range(segments)]
    for ring in range(rings - 1):
        first, second = 1 + ring * segments, 1 + (ring + 1) * segments
        for segment in range(segments):
            following = (segment + 1) % segments
            faces.append((first + segment, second + segment, second + following, first + following))
    mesh = bpy.data.meshes.get(name)
    if mesh is not None:
        bpy.data.meshes.remove(mesh)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    return mesh


def _instancing_tree(name, cap_objects, material):
    """Geometry Nodes: one cap per point. The point's `outline` picks the cap (0 round, 1.. uneven); the cap is
    scaled to the footprint's long and short half-axes and turned to its long axis."""
    tree = bpy.data.node_groups.get(name)
    if tree is not None:
        bpy.data.node_groups.remove(tree)
    tree = bpy.data.node_groups.new(name, "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nodes, links = tree.nodes, tree.links
    group_in, group_out = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")

    def point_value(attribute_name):
        node = nodes.new("GeometryNodeInputNamedAttribute")
        node.data_type = "FLOAT"
        node.inputs["Name"].default_value = attribute_name
        return node.outputs["Attribute"]

    scale = nodes.new("ShaderNodeCombineXYZ")
    links.new(point_value("long_m"), scale.inputs["X"])
    links.new(point_value("short_m"), scale.inputs["Y"])
    links.new(point_value("height_scale_m"), scale.inputs["Z"])
    rotation = nodes.new("ShaderNodeCombineXYZ")
    links.new(point_value("long_axis_rad"), rotation.inputs["Z"])
    outline = point_value("outline")
    join = nodes.new("GeometryNodeJoinGeometry")
    for outline_index, cap_object in enumerate(cap_objects):
        cap = nodes.new("GeometryNodeObjectInfo")
        cap.inputs["Object"].default_value = cap_object
        chosen = nodes.new("ShaderNodeMath")
        chosen.operation = "COMPARE"
        chosen.inputs[1].default_value = float(outline_index)
        chosen.inputs[2].default_value = 0.5
        links.new(outline, chosen.inputs[0])
        instance = nodes.new("GeometryNodeInstanceOnPoints")
        links.new(group_in.outputs[0], instance.inputs["Points"])
        links.new(chosen.outputs[0], instance.inputs["Selection"])
        links.new(cap.outputs["Geometry"], instance.inputs["Instance"])
        links.new(rotation.outputs[0], instance.inputs["Rotation"])
        links.new(scale.outputs[0], instance.inputs["Scale"])
        links.new(instance.outputs[0], join.inputs[0])
    set_material = nodes.new("GeometryNodeSetMaterial")
    set_material.inputs["Material"].default_value = material
    links.new(join.outputs[0], set_material.inputs["Geometry"])
    links.new(set_material.outputs[0], group_out.inputs[0])
    for index, node in enumerate(nodes):
        node.location = (220 * (index % 8), -220 * (index // 8))
    return tree


def build_drops(name, result, frame, seed=0, cast_shadow=True):
    """One cap per simulated drop, as instances on a point mesh parented to the surface frame. The more
    elongated a footprint still is (the fresher its last merge), the more uneven its outline.

    Pass cast_shadow=False for drops on an opaque wall or ceiling: a clear cap casts a shadow in Cycles and no
    caustic comes back through it, so the wall under every drop sits in shade and the wall steps in brightness
    where the drop geometry ends. On glass keep it on."""
    remove_objects_with_data([scene_object for scene_object in bpy.data.objects
                              if scene_object.name == name or scene_object.name.startswith(name + "-cap")])
    cap_objects = []
    unevenness_of_cap = [None] + [unevenness for _elongation, unevenness in OUTLINE_LEVELS for _copy in range(OUTLINES_PER_LEVEL)]
    for outline_index, unevenness in enumerate(unevenness_of_cap):
        cap_name = "%s-cap-%d" % (name, outline_index)
        cap_object = bpy.data.objects.new(cap_name, cap_mesh(cap_name, result.params.contact_angle_deg,
                                                             outline_seed=outline_index or None, outline_unevenness=unevenness or 0.0))
        bpy.context.scene.collection.objects.link(cap_object)
        cap_object.hide_render = cap_object.hide_viewport = True
        cap_objects.append(cap_object)
    water = dielectric("condensation-water", WATER_IOR)

    count = result.x_m.size
    long_m, short_m, angle = footprint_axes(result)
    outline_level = np.zeros(count, np.int64)                # 0 round, 1 slightly uneven, 2 clearly uneven
    for from_elongation, _unevenness in OUTLINE_LEVELS:
        outline_level += result.elongation >= from_elongation
    outline_level[result.kind == 2] = 0
    which = np.random.default_rng(seed).integers(0, OUTLINES_PER_LEVEL, count)
    outline = np.where(outline_level > 0, 1 + (outline_level - 1) * OUTLINES_PER_LEVEL + which, 0)
    points = bpy.data.meshes.new(name)
    points.vertices.add(count)
    coordinates = np.zeros((count, 3), np.float32)
    coordinates[:, 0], coordinates[:, 1] = result.x_m, result.y_m
    points.vertices.foreach_set("co", coordinates.ravel())
    for attribute_name, values in (("long_m", long_m), ("short_m", short_m), ("height_scale_m", short_m),
                                   ("long_axis_rad", angle), ("outline", outline)):
        points.attributes.new(attribute_name, "FLOAT", "POINT").data.foreach_set("value", np.asarray(values, np.float32))
    drops = bpy.data.objects.new(name, points)
    bpy.context.scene.collection.objects.link(drops)
    drops.parent = frame
    drops.visible_shadow = cast_shadow
    modifier = drops.modifiers.new("condensation drops", "NODES")
    modifier.node_group = _instancing_tree(name + "-instancing", cap_objects, water)
    return drops


def drop_highlights(drop_objects, lights, name="condensation-highlight"):
    """Disc lights that reach only the drops and are hidden from the camera; returns the lights.

    Of use for drops several pixels wide (close views, drops falling or hanging against a dark ground); on a
    wall seen from across a room they turn each drop into a white dot (references/effects/condensation.md).
    lights maps a name to (position, aim point, disc diameter m, power W), placed by the caller for its room:
    a small disc gives a small, sharp glint. materials.water.water_highlights does the same for falling water
    in the open and places its large lights from the camera; inside a room those positions land behind walls,
    so here the caller places them.
    """
    remove_objects_with_data([scene_object for scene_object in bpy.data.objects if scene_object.name.startswith(name + "-")])
    stale_receivers = bpy.data.collections.get(name + "-receivers")
    if stale_receivers is not None:
        bpy.data.collections.remove(stale_receivers)
    receivers = bpy.data.collections.new(name + "-receivers")
    for drops in drop_objects:
        receivers.objects.link(drops)
    built = []
    for side, (position, aim, diameter_m, power_w) in lights.items():
        data = bpy.data.lights.new("%s-%s" % (name, side), "AREA")
        data.shape, data.size, data.energy = "DISK", diameter_m, power_w
        light = bpy.data.objects.new("%s-%s" % (name, side), data)
        bpy.context.scene.collection.objects.link(light)
        light.location = position
        light.rotation_euler = (Vector(aim) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
        light.visible_camera = False
        light.light_linking.receiver_collection = receivers
        built.append(light)
    return built
