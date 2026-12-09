"""Vapor over water as one continuous field: a layer of uneven thickness, torn open in places, carried through eddies.

See references/scene/lighting/vapor.md. The layer's top is a height field (thick banks, thin stretches), its
inside is fractal (dense cores, open gaps), room-scale patches leave some areas empty, and crisp clumps
stand where the vapor is. Heights are measured from the floor of the vapor box (the water surface).
"""
from dataclasses import dataclass

import bpy

from materials.shared.node_graph import NodeGraph, geometry_node_group
from scene.lighting.vapor_grid import VaporGridParams, billows, density_volume, vapor_material, warp


@dataclass
class FieldParams(VaporGridParams):
    """Shape of the vapor field, on top of the grid, flow and optics of VaporGridParams; lengths in metres."""
    # layer
    thickness_m: tuple = (0.04, 0.60)              # thinnest and thickest layer
    banks_per_m: float = 0.5                       # thick banks per metre across the surface
    top_fade_m: float = 0.12                       # height over which the layer top fades out
    bend_amplitude_m: float = 0.10                 # slow bend of the whole layer before the flow
    bend_per_m: float = 1.2
    billow_amplitude_m: float = 0.08               # bumps on the layer top
    billow_per_m: float = 5.0
    small_billow_amplitude_m: float = 0.03
    small_billow_per_m: float = 14.0
    # across the room: dense areas and areas with no vapor at all
    room_patches_per_m: float = 0.28
    room_patch_shift_m: tuple = (0.0, 0.0, 0.0)    # slides the patch pattern to choose where the vapor gathers
    empty_threshold: tuple = (0.33, 0.55)          # room noise below the first value has no vapor, above the second all of it
    # inside
    cores_per_m: float = 1.6                       # dense cores per metre
    gap_threshold: tuple = (0.47, 0.57)            # core noise below the first value is open air, above the second full
    # clumps: crisp, billowed bodies standing in the field, not carried by the flow
    clumps_per_m: float = 1.4
    clump_threshold: float = 0.52                  # clump noise above this is inside a clump
    clump_height_m: float = 0.65                   # clumps taper out towards this height above the box floor
    clump_taper: float = 0.20                      # how much the threshold rises from the floor to clump_height_m
    clump_billows: tuple = (0.10, 0.045)           # edge push of the large and small billows, in noise units
    clump_edge: float = 0.04                       # edge fade, in noise units (0.01 is about 3 cm)
    clump_density: float = 2.2                     # against 1 for a dense core of the field; 0 = no clumps


def _layer(graph, position, params):
    """0..1 below the layer top: a height field of banks, with billows on it, fading out over top_fade_m."""
    flat = graph.vector_math("MULTIPLY", position, (1.0, 1.0, 0.0), (-1500, 300))
    banks = graph.noise_texture(flat, params.banks_per_m, (-1300, 300), detail=3.0, roughness=0.55, label="banks")
    top = graph.map_range(banks, 0.3, 0.7, (-1100, 300), params.thickness_m[0], params.thickness_m[1], smooth=True, label="layer top")
    bumps = graph.math("ADD", billows(graph, position, params.billow_per_m, params.billow_amplitude_m, 0),
                       billows(graph, position, params.small_billow_per_m, params.small_billow_amplitude_m, -200), (300, 0))
    height = graph.node("ShaderNodeSeparateXYZ", (-1300, 100))
    graph.link(position, height.inputs[0])
    above_floor = graph.math("SUBTRACT", height.outputs["Z"], params.bounds_min_m[2], (300, 300))
    below_top = graph.math("SUBTRACT", graph.math("ADD", top, bumps, (500, 200)), above_floor, (700, 200))
    return graph.map_range(below_top, 0.0, params.top_fade_m, (900, 200), smooth=True, label="top fade")


def _room_patches(graph, position, params):
    """0 where the room has no vapor, 1 where it gathers: slow noise across the floor plan."""
    shifted = graph.vector_math("ADD", position, params.room_patch_shift_m, (-1700, -700))
    flat = graph.vector_math("MULTIPLY", shifted, (1.0, 1.0, 0.0), (-1500, -700))
    patches = graph.noise_texture(flat, params.room_patches_per_m, (-1300, -700), detail=2.0, roughness=0.5, label="room patches")
    return graph.map_range(patches, params.empty_threshold[0], params.empty_threshold[1], (-1100, -700), smooth=True, label="empty to full")


def _clumps(graph, position, params):
    """0..1 inside crisp billowed bodies: a noise threshold that rises with height, its edge pushed by billows."""
    body = graph.noise_texture(position, params.clumps_per_m, (300, -1100), detail=2.0, roughness=0.5, label="clumps")
    height = graph.node("ShaderNodeSeparateXYZ", (300, -1300))
    graph.link(position, height.inputs[0])
    above_floor = graph.math("SUBTRACT", height.outputs["Z"], params.bounds_min_m[2], (400, -1400))
    threshold = graph.math("ADD", graph.math("MULTIPLY", above_floor, params.clump_taper / params.clump_height_m, (500, -1300)),
                           params.clump_threshold, (700, -1300))
    bumps = graph.math("ADD", billows(graph, position, params.billow_per_m, params.clump_billows[0], -1500),
                       billows(graph, position, params.small_billow_per_m, params.clump_billows[1], -1700), (300, -1500))
    inside = graph.math("ADD", graph.math("SUBTRACT", body, threshold, (900, -1200)), bumps, (1100, -1200))
    return graph.map_range(inside, 0.0, params.clump_edge, (1300, -1200), smooth=True, label="clump edge")


def _cores(graph, position, params):
    """Fractal inside of the layer: 1 in dense cores, 0 in open gaps."""
    cores = graph.noise_texture(position, params.cores_per_m, (300, -400), detail=5.0, roughness=0.65, label="cores and gaps")
    return graph.map_range(cores, params.gap_threshold[0], params.gap_threshold[1], (700, -400), smooth=True, label="gap threshold")


def density_group(name, params):
    """Geometry Nodes group: a volume with a "density" grid (0..1) and the vapor material."""
    group, _ = geometry_node_group(name, reuse=False, is_modifier=True)
    graph = NodeGraph(group)
    group_output = graph.node("NodeGroupOutput", (7000, 0))
    voxel_position = graph.node("GeometryNodeInputPosition", (-3000, 300)).outputs[0]
    position = warp(graph, voxel_position, params.bend_per_m, params.bend_amplitude_m, 2.0, 300, "layer bend")
    density = graph.math("MULTIPLY", _layer(graph, position, params), _cores(graph, position, params), (1100, 0))
    room_patches = _room_patches(graph, position, params)
    density = graph.math("MULTIPLY", density, room_patches, (1300, 0))
    clumps = None
    if params.clump_density:
        clumps = graph.math("MULTIPLY", graph.math("MULTIPLY", _clumps(graph, position, params), room_patches, (1500, -1200)),
                            params.clump_density, (1700, -1200))
    set_material = graph.node("GeometryNodeSetMaterial", (6800, 0))
    set_material.inputs["Material"].default_value = vapor_material(name + "-material", params)
    graph.link(density_volume(graph, density, params, still_density=clumps), set_material.inputs["Geometry"])
    graph.link(set_material.outputs["Geometry"], group_output.inputs["Geometry"])
    return group


def build(params, name="vapor-field"):
    """Create the vapor object from FieldParams(bounds_min_m, bounds_max_m, ...): an empty mesh whose modifier
    generates the density volume. The node group and material carry the name: give a second field its own name."""
    vapor = bpy.data.objects.new(name, bpy.data.meshes.new(name))
    bpy.context.scene.collection.objects.link(vapor)
    modifier = vapor.modifiers.new("vapor density", "NODES")
    modifier.node_group = density_group(name + "-density", params)
    return vapor
