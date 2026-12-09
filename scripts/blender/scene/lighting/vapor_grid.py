"""Vapor as a density grid: evaluate a density field on cubic voxels, carry it through an eddy flow, shade it as Mie scatter.

See references/scene/lighting/vapor.md. A shape module (scene.lighting.vapor_field) supplies the density
field; this module owns the grid, the flow and the material, so every vapor shape shares them.
"""
from dataclasses import dataclass

import bpy

from materials.shared.node_graph import NodeGraph


@dataclass
class VaporGridParams:
    """Box, voxels, flow and optics shared by every vapor shape; lengths in metres."""
    bounds_min_m: tuple                            # low corner of the vapor box, at the surface the vapor lies on
    bounds_max_m: tuple                            # opposite corner; keep the side faces out of view
    voxel_size_m: float = 0.02                     # 2 cm for look rounds, about 1 cm for finals (8x the voxels per halving)
    face_margin_m: float = 0.5                     # 0 = off; density fades out this far before the four side faces
    # flow: the density is carried through a steady curl-noise velocity field (0 steps = no flow)
    flow_steps: int = 16
    eddies: tuple = ((1.0, 0.7), (3.5, 0.3), (9.0, 0.10))  # (eddies per metre, distance they carry the vapor over all steps)
    vertical_flow_share: float = 0.6               # vertical speed of the eddies against their horizontal speed
    # optics
    extinction_per_m: float = 6.0                  # extinction coefficient where the grid density is 1
    droplet_diameter_um: float = 10.0
    fine_erosion: float = 0.22                     # 0 = off; see vapor_material
    fine_detail_per_m: float = 28.0


def vapor_material(name, params):
    """White Mie scatter whose density is the grid value times the core extinction.

    fine_erosion eats detail smaller than a voxel into the thin parts: grid density below
    fine_erosion x noise becomes clear air, dense cores stay whole."""
    material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    graph = NodeGraph(material)
    density = graph.node("ShaderNodeVolumeInfo", (-1100, 0)).outputs["Density"]
    if params.fine_erosion:
        position = graph.node("ShaderNodeNewGeometry", (-1100, -300)).outputs["Position"]
        fine = graph.noise_texture(position, params.fine_detail_per_m, (-900, -300), detail=4.0, roughness=0.6, label="fine detail")
        eroded = graph.map_range(density, graph.math("MULTIPLY", fine, params.fine_erosion, (-700, -300)), 1.0, (-500, 0), label="fine erosion")
        # unclamped, so densities above 1 (clumps) keep their value; only the negative side is cut
        eroded.node.clamp = False
        density = graph.math("MAXIMUM", eroded, 0.0, (-350, 0))
    extinction = graph.math("MULTIPLY", density, params.extinction_per_m, (-250, 0))
    scatter = graph.node_with_props("ShaderNodeVolumeScatter", (0, 0), phase="MIE")
    scatter.inputs["Diameter"].default_value = params.droplet_diameter_um
    scatter.inputs["Color"].default_value = (1, 1, 1, 1)
    graph.link(extinction, scatter.inputs["Density"])
    output = graph.node("ShaderNodeOutputMaterial", (250, 0))
    graph.link(scatter.outputs[0], output.inputs["Volume"])
    return material


def warp(graph, position, cells_per_m, amplitude_m, detail, y, label):
    """Position moved by a noise vector of the given size: bends straight features into swirls."""
    noise = graph.node("ShaderNodeTexNoise", (-2600, y), label=label, Scale=cells_per_m, Detail=detail)
    graph.link(position, noise.inputs["Vector"])
    centred = graph.vector_math("SUBTRACT", noise.outputs["Color"], (0.5, 0.5, 0.5), (-2400, y))
    return graph.vector_math("ADD", position, graph.vector_math("SCALE", centred, 2.0 * amplitude_m, (-2200, y)), (-2000, y))


def billows(graph, position, cells_per_m, amplitude, y):
    """Round bumps around 0: cell noise that pushes the edge out (cell centres) and in (cell walls)."""
    cells = graph.node("ShaderNodeTexVoronoi", (-300, y), label="billow cells %.0f/m" % cells_per_m, Scale=cells_per_m)
    graph.link(position, cells.inputs["Vector"])
    bumps = graph.math("SUBTRACT", 0.5, cells.outputs["Distance"], (-100, y))
    return graph.math("MULTIPLY", bumps, amplitude, (100, y))


NOISE_GRADIENT = 1.5        # typical slope of Noise Texture per unit of its scaled coordinate
FLOW_SCHEME = "BFECC"       # keeps filaments sharp through many steps (clean once the grid is voxelized)
ALWAYS_ACTIVE_DENSITY = 1e-4  # keeps every voxel active, so empty air can receive vapor carried into it


def _eddy_potential(graph, position, eddies_per_m, drift_m, vertical_flow_share, y):
    """Vector potential whose curl has a speed of about drift_m per unit time."""
    noise = graph.node("ShaderNodeTexNoise", (2100, y), label="eddies %.1f/m" % eddies_per_m, Scale=eddies_per_m, Detail=1.0)
    graph.link(position, noise.inputs["Vector"])
    centred = graph.vector_math("SUBTRACT", noise.outputs["Color"], (0.5, 0.5, 0.5), (2300, y))
    # the x and y parts of the potential drive every vertical motion: scaling them keeps the vapor low
    levelled = graph.vector_math("MULTIPLY", centred, (vertical_flow_share, vertical_flow_share, 1.0), (2400, y))
    return graph.vector_math("SCALE", levelled, drift_m / (eddies_per_m * NOISE_GRADIENT), (2500, y))


def flow_through_eddies(graph, volume, params, still_density=None):
    """Carry the density grid through a divergence-free eddy field in flow_steps steps: swirls and tails.

    still_density is a density field the flow does not touch; it is laid over the carried density afterwards,
    and only where carried vapor is present, so it reads as denser cores of the same field."""
    get_density = graph.node_with_props("GeometryNodeGetNamedGrid", (2100, 0), data_type="FLOAT")
    get_density.inputs["Name"].default_value = "density"
    get_density.inputs["Remove"].default_value = True
    graph.link(volume, get_density.inputs["Volume"])
    # A grid stores a uniform region (empty air) as one value per 8-voxel block. The flow can write into such a
    # block only along its faces, which prints a lattice 8 voxels wide into thin vapor. Voxelize gives every voxel its own value.
    voxelize = graph.node_with_props("GeometryNodeGridVoxelize", (2100, -200), data_type="FLOAT")
    graph.link(get_density.outputs["Grid"], voxelize.inputs["Grid"])
    density = voxelize.outputs["Grid"]

    position = graph.node("GeometryNodeInputPosition", (1900, 500)).outputs[0]
    potential = (0.0, 0.0, 0.0)
    for index, (eddies_per_m, drift_m) in enumerate(params.eddies):
        eddy = _eddy_potential(graph, position, eddies_per_m, drift_m, params.vertical_flow_share, 600 + 200 * index)
        potential = graph.vector_math("ADD", eddy, potential, (2700, 600 + 200 * index))
    to_grid = graph.node_with_props("GeometryNodeFieldToGrid", (2900, 500), data_type="FLOAT")
    to_grid.grid_items.new("VECTOR", "Potential")
    graph.link(density, to_grid.inputs["Topology"])
    graph.link(potential, to_grid.inputs["Potential"])
    curl = graph.node("GeometryNodeGridCurl", (3100, 500))
    graph.link(to_grid.outputs["Potential"], curl.inputs["Grid"])

    for step in range(params.flow_steps):
        advect = graph.node_with_props("GeometryNodeGridAdvect", (3300 + 200 * step, 0), data_type="FLOAT")
        advect.inputs["Time Step"].default_value = 1.0 / params.flow_steps
        advect.inputs["Integration Scheme"].default_value = FLOW_SCHEME
        graph.link(density, advect.inputs["Grid"])
        graph.link(curl.outputs["Curl"], advect.inputs["Velocity"])
        density = advect.outputs["Grid"]

    if still_density is not None:
        x = 3400 + 200 * params.flow_steps
        carried = graph.node_with_props("GeometryNodeSampleGrid", (x, -300), data_type="FLOAT")
        graph.link(density, carried.inputs["Grid"])
        graph.link(position, carried.inputs["Position"])
        combined = graph.node_with_props("GeometryNodeFieldToGrid", (x + 400, -300), data_type="FLOAT")
        combined.grid_items.new("FLOAT", "Density")
        graph.link(density, combined.inputs["Topology"])
        in_vapor = graph.map_range(carried.outputs["Value"], 0.02, 0.15, (x + 100, -500), smooth=True, label="where vapor is")
        cores = graph.math("MULTIPLY", still_density, in_vapor, (x + 200, -500))
        graph.link(graph.math("MAXIMUM", carried.outputs["Value"], cores, (x + 300, -300)), combined.inputs["Density"])
        density = combined.outputs["Density"]

    store = graph.node_with_props("GeometryNodeStoreNamedGrid", (4200 + 200 * params.flow_steps, 0), data_type="FLOAT")
    store.inputs["Name"].default_value = "density"
    graph.link(get_density.outputs["Volume"], store.inputs["Volume"])
    graph.link(density, store.inputs["Grid"])
    return store.outputs["Volume"]


def _inside_box(graph, params, margins_m, y, label):
    """0 on the box faces, rising smoothly to 1 one margin inside. margins_m holds, per axis x, y, z, the
    margin at the low and at the high face; None leaves that face out."""
    axes = graph.node("ShaderNodeSeparateXYZ", (900, y))
    graph.link(graph.node("GeometryNodeInputPosition", (700, y)).outputs[0], axes.inputs[0])
    nearest = None
    for index, axis in enumerate("XYZ"):
        faces = ((params.bounds_min_m[index], 1.0, margins_m[index][0]), (params.bounds_max_m[index], -1.0, margins_m[index][1]))
        for face, sign, margin_m in faces:
            if margin_m is None:
                continue
            margins_inside = graph.math("MULTIPLY", graph.math("SUBTRACT", axes.outputs[axis], face, (1100, y)), sign / margin_m, (1250, y))
            nearest = margins_inside if nearest is None else graph.math("MINIMUM", nearest, margins_inside, (1400, y))
    return graph.map_range(nearest, 0.0, 1.0, (1500, y), smooth=True, label=label)


def density_volume(graph, density, params, still_density=None):
    """Evaluate a density field on the voxel grid of the vapor box and carry it through the eddy flow; returns the volume.

    still_density is a second field laid over the result without being carried. It needs the flow on:
    with flow_steps = 0 it is left out."""
    if params.face_margin_m:
        side = (params.face_margin_m, params.face_margin_m)
        density = graph.math("MULTIPLY", density, _inside_box(graph, params, (side, side, (None, None)), -900, "clear of side faces"), (1550, 0))
    density = graph.math("MAXIMUM", density, ALWAYS_ACTIVE_DENSITY, (1600, 0))
    # Volume Cube spaces its samples (resolution - 1) apart. Grid Advect does nothing, without a warning, unless
    # the voxels are exact cubes, so the box top corner is snapped to whole voxels from the bottom corner.
    voxel_counts = [round((high - low) / params.voxel_size_m) for low, high in zip(params.bounds_min_m, params.bounds_max_m)]
    cube = graph.node("GeometryNodeVolumeCube", (1700, 0))
    cube.inputs["Min"].default_value = params.bounds_min_m
    cube.inputs["Max"].default_value = [low + count * params.voxel_size_m for low, count in zip(params.bounds_min_m, voxel_counts)]
    for axis, count in zip("XYZ", voxel_counts):
        cube.inputs["Resolution " + axis].default_value = count + 1
    graph.link(density, cube.inputs["Density"])
    return flow_through_eddies(graph, cube.outputs["Volume"], params, still_density) if params.flow_steps else cube.outputs["Volume"]
