"""Condensation in a hot, humid room: beads, runs and damp patches on walls; fog, beads and run tracks on glass.

See references/effects/condensation.md. Lengths in metres. Heights are world z: set top_height_m, lowest_m,
zone_bottom_m and zone_full_m from the scene (the defaults fit a 6 m room with its floor at z = 0).
"""
from dataclasses import dataclass

import bpy

from materials.shared.dielectric import GLASS_IOR, WATER_IOR
from materials.shared.node_graph import NodeGraph


@dataclass
class RunParams:
    """Vertical water runs; lengths in metres."""
    lane_width_m: float = 0.07                     # the wall is cut into lanes this wide; each lane holds at most one run
    share_of_lanes: float = 0.32                   # lanes that carry a run, before clustering
    cluster_per_m: float = 0.5                     # runs gather in groups along the wall
    width_m: tuple = (0.004, 0.010)                # run width, about the rivulet width of the sources
    length_m: tuple = (0.6, 4.5)
    # a run starts where beads have merged: high on the wall, most of them close to the ceiling
    top_height_m: tuple = (3.3, 5.97)              # world z; keep it inside the bead zone, or the runs have no source
    top_bias: float = 2.5                          # above 1 pushes the starts towards the upper height
    head_length_m: float = 0.025                   # the merged bead the run starts from
    head_widening: float = 1.8
    meander_m: float = 0.012                       # sideways wander
    meander_per_m: float = 9.0
    tip_length_m: float = 0.018                    # the swollen tip at the lower end
    tip_widening: float = 1.9
    lowest_m: float = 0.03                         # world z at which runs stop (just above the floor or water level)


@dataclass
class DampParams:
    """Broad damp areas where a porous wall has soaked up condensate."""
    patches_per_m: float = 0.5
    threshold: tuple = (0.42, 0.62)
    strength: float = 0.5                          # share of the full wet darkening


def _along_wall(graph, position, y):
    """Horizontal coordinate along a vertical face, the height, an id of the face's plane, and whether the face is
    vertical, from the true normal. Walls must run along the world x or y axis."""
    geometry = graph.node("ShaderNodeNewGeometry", (-2600, y), "condensation")
    normal = graph.node("ShaderNodeSeparateXYZ", (-2400, y), "condensation")
    graph.link(geometry.outputs["True Normal"], normal.inputs[0])
    axes = graph.node("ShaderNodeSeparateXYZ", (-2400, y - 200), "condensation")
    graph.link(position, axes.inputs[0])
    faces_x = graph.math("ABSOLUTE", normal.outputs["X"], 0.0, (-2200, y), "condensation")
    faces_y = graph.math("ABSOLUTE", normal.outputs["Y"], 0.0, (-2200, y - 100), "condensation")
    along = graph.math("ADD", graph.math("MULTIPLY", axes.outputs["Y"], faces_x, (-2000, y), "condensation"),
                       graph.math("MULTIPLY", axes.outputs["X"], faces_y, (-2000, y - 100), "condensation"), (-1800, y), "condensation")
    # the wall's own plane (its position along its normal, in decimetres) and its facing: constant over one wall,
    # different on the opposite wall and on walls that face the other axis
    plane = graph.math("ADD", graph.math("MULTIPLY", axes.outputs["X"], faces_x, (-2200, y - 300), "condensation"),
                       graph.math("MULTIPLY", axes.outputs["Y"], faces_y, (-2200, y - 350), "condensation"), (-2000, y - 300), "condensation")
    wall_id = graph.math("ADD", graph.math("ROUND", graph.math("MULTIPLY", plane, 10.0, (-1900, y - 300), "condensation"), 0.0, (-1800, y - 300), "condensation"),
                         graph.math("MULTIPLY", faces_x, 1000.0, (-2000, y - 200), "condensation"), (-1600, y - 200), "condensation")
    vertical = graph.math("LESS_THAN", graph.math("ABSOLUTE", normal.outputs["Z"], 0.0, (-2200, y - 400), "condensation"), 0.3, (-2000, y - 400), "condensation")
    return along, axes.outputs["Z"], wall_id, vertical


def _lane_random(graph, lane, wall_id, seed, y):
    """One random number 0..1 per lane and wall."""
    key = graph.combine_xyz(lane, wall_id, seed, (-1000, y), "condensation")
    noise = graph.node("ShaderNodeTexWhiteNoise", (-800, y), "condensation")
    noise.noise_dimensions = "3D"
    graph.link(key, noise.inputs["Vector"])
    return noise.outputs["Value"]


def runs_mask(graph, position, params=None, y=-2000):
    """0..1 mask of vertical water runs on vertical faces: one run per lane at most, each with its own
    start height, length and width, a sideways wander and a swollen tip."""
    params = params or RunParams()
    if "condensation" not in graph.frames:
        graph.frame("condensation")
    along, height, wall_id, vertical = _along_wall(graph, position, y)
    wander_noise = graph.node("ShaderNodeTexNoise", (-1600, y - 600), "condensation", label="meander", Scale=params.meander_per_m, Detail=1.0)
    graph.link(position, wander_noise.inputs["Vector"])
    wander = graph.math("MULTIPLY", graph.math("SUBTRACT", wander_noise.outputs[0], 0.5, (-1400, y - 600), "condensation"), 2.0 * params.meander_m, (-1200, y - 600), "condensation")
    wandered = graph.math("ADD", along, wander, (-1400, y), "condensation")
    lanes = graph.math("DIVIDE", wandered, params.lane_width_m, (-1200, y), "condensation")
    lane = graph.math("FLOOR", lanes, 0.0, (-1000, y + 150), "condensation")
    across = graph.math("SUBTRACT", graph.math("FRACT", lanes, 0.0, (-1000, y + 300), "condensation"), 0.5, (-800, y + 300), "condensation")

    def random_between(seed, low, high, row):
        return graph.map_range(_lane_random(graph, lane, wall_id, seed, y - 200 * row), 0.0, 1.0, (-600, y - 200 * row), low, high, "condensation")

    centre = random_between(1.0, -0.3, 0.3, 1)
    width_lanes = random_between(2.0, params.width_m[0] / params.lane_width_m, params.width_m[1] / params.lane_width_m, 2)
    towards_top = graph.math("POWER", _lane_random(graph, lane, wall_id, 3.0, y - 600), params.top_bias, (-600, y - 600), "condensation")
    top = graph.map_range(towards_top, 0.0, 1.0, (-400, y - 600), params.top_height_m[1], params.top_height_m[0], "condensation")
    length = random_between(4.0, params.length_m[0], params.length_m[1], 4)
    present_random = _lane_random(graph, lane, wall_id, 5.0, y - 1000)
    cluster = graph.noise_texture(graph.combine_xyz(along, wall_id, 0.0, (-1000, y - 1200), "condensation"), params.cluster_per_m, (-800, y - 1200), "condensation", detail=2.0, roughness=0.5, label="run clusters")
    share_here = graph.map_range(cluster, 0.35, 0.65, (-600, y - 1200), 0.0, 2.0 * params.share_of_lanes, "condensation")
    present = graph.math("LESS_THAN", present_random, share_here, (-400, y - 1100), "condensation")

    bottom = graph.math("MAXIMUM", graph.math("SUBTRACT", top, length, (-400, y - 700), "condensation"), params.lowest_m, (-200, y - 700), "condensation")
    above_bottom = graph.math("SUBTRACT", height, bottom, (0, y - 700), "condensation")
    below_top = graph.math("SUBTRACT", top, height, (0, y - 500), "condensation")
    # the run starts from a merged bead (wider head) and swells into a bead again at its tip
    head = graph.map_range(below_top, 0.0, params.head_length_m, (200, y - 500), params.head_widening, 1.0, "condensation", smooth=True)
    bead = graph.map_range(above_bottom, 0.0, params.tip_length_m, (200, y - 700), params.tip_widening, 1.0, "condensation", smooth=True)
    half_width = graph.math("MULTIPLY", graph.math("MULTIPLY", width_lanes, 0.5, (200, y - 300), "condensation"),
                            graph.math("MULTIPLY", bead, head, (700, y - 600), "condensation"), (900, y - 400), "condensation")
    off_centre = graph.math("ABSOLUTE", graph.math("SUBTRACT", across, centre, (200, y), "condensation"), 0.0, (400, y), "condensation")
    core = graph.map_range(graph.math("DIVIDE", off_centre, half_width, (1100, y), "condensation"), 0.7, 1.0, (1300, y), 1.0, 0.0, "condensation", smooth=True, label="run profile")
    in_height = graph.math("MULTIPLY", graph.math("GREATER_THAN", above_bottom, 0.0, (1100, y - 700), "condensation"), graph.math("GREATER_THAN", below_top, 0.0, (1100, y - 500), "condensation"), (1300, y - 600), "condensation")
    run = graph.math("MULTIPLY", graph.math("MULTIPLY", core, in_height, (1500, y - 200), "condensation"), graph.math("MULTIPLY", present, vertical, (1500, y - 900), "condensation"), (1700, y - 400), "condensation")
    return run


@dataclass
class BeadParams:
    """The source of the runs: a field of beads on the ceiling and high on the walls, where the surfaces are coldest."""
    zone_bottom_m: float = 2.4                     # no beads below this height on a wall
    zone_full_m: float = 4.8                       # full bead cover above this height
    ragged_edge_m: float = 0.7                     # how far the lower edge of the zone wanders
    small_per_m: float = 170.0                     # beads about 3 mm across
    small_share: float = 0.55                      # share of cells that hold a bead, where the cover is full
    large_per_m: float = 60.0                      # merged beads about 8 mm across, the ones that start to run
    large_share: float = 0.22
    lowest_m: float = 0.05                         # world z below which nothing condenses (the floor or water level)
    zone_damp: float = 0.35                        # the wall under the beads is damp


def bead_zone(graph, position, params=None, y=-6000):
    """0..1 cover of the bead field: the whole ceiling, and the walls from zone_bottom_m up, with a ragged lower edge."""
    params = params or BeadParams()
    if "condensation" not in graph.frames:
        graph.frame("condensation")
    geometry = graph.node("ShaderNodeNewGeometry", (-2600, y), "condensation")
    normal = graph.node("ShaderNodeSeparateXYZ", (-2400, y), "condensation")
    graph.link(geometry.outputs["True Normal"], normal.inputs[0])
    axes = graph.node("ShaderNodeSeparateXYZ", (-2400, y - 200), "condensation")
    graph.link(position, axes.inputs[0])
    edge = graph.noise_texture(position, 0.7, (-2200, y - 400), "condensation", detail=4.0, roughness=0.65, label="zone edge")
    wandering = graph.math("ADD", axes.outputs["Z"], graph.math("MULTIPLY", graph.math("SUBTRACT", edge, 0.5, (-2000, y - 400), "condensation"), 2.0 * params.ragged_edge_m, (-1800, y - 400), "condensation"), (-1600, y - 300), "condensation")
    on_wall = graph.map_range(wandering, params.zone_bottom_m, params.zone_full_m, (-1400, y - 300), 0.0, 1.0, "condensation", smooth=True, label="wall zone")
    faces_down = graph.math("LESS_THAN", normal.outputs["Z"], -0.5, (-2200, y), "condensation")
    above_water = graph.math("GREATER_THAN", axes.outputs["Z"], params.lowest_m, (-2200, y - 100), "condensation")
    return graph.math("MULTIPLY", graph.math("MAXIMUM", on_wall, faces_down, (-1200, y - 150), "condensation"), above_water, (-1000, y - 150), "condensation")


def beads_mask(graph, position, zone, params=None, y=-7000):
    """0..1 dots of standing water: small beads everywhere in the zone, larger merged beads among them."""
    params = params or BeadParams()
    if "condensation" not in graph.frames:
        graph.frame("condensation")

    def dots(cells_per_m, share, row):
        cells = graph.node("ShaderNodeTexVoronoi", (-800, y - 300 * row), "condensation", label="beads %.0f/m" % cells_per_m, Scale=cells_per_m)
        graph.link(position, cells.inputs["Vector"])
        dot = graph.map_range(cells.outputs["Distance"], 0.22, 0.34, (-600, y - 300 * row), 1.0, 0.0, "condensation", smooth=True)
        chance = graph.node("ShaderNodeSeparateColor", (-600, y - 300 * row - 150), "condensation")
        graph.link(cells.outputs["Color"], chance.inputs["Color"])
        held = graph.math("LESS_THAN", chance.outputs["Red"], graph.math("MULTIPLY", zone, share, (-400, y - 300 * row - 150), "condensation"), (-200, y - 300 * row - 150), "condensation")
        return graph.math("MULTIPLY", dot, held, (0, y - 300 * row), "condensation")

    return graph.math("MAXIMUM", dots(params.small_per_m, params.small_share, 0), dots(params.large_per_m, params.large_share, 1), (200, y - 150), "condensation")


def damp_mask(graph, position, params=None, y=-4000):
    """0..strength ragged patches where the plaster is damp through."""
    params = params or DampParams()
    if "condensation" not in graph.frames:
        graph.frame("condensation")
    patches = graph.node("ShaderNodeTexNoise", (-1600, y), "condensation", label="damp patches", Scale=params.patches_per_m, Detail=4.0, Roughness=0.65, Distortion=0.6)
    graph.link(position, patches.inputs["Vector"])
    return graph.map_range(patches.outputs[0], params.threshold[0], params.threshold[1], (-1300, y), 0.0, params.strength, "condensation", smooth=True)


def wall_wet_mask(run_params=None, damp_params=None, bead_params=None, runs=True, damp=True, beads=True):
    """Returns mask(graph, position) -> (film, damp) for wet_look. Water film: the bead field on the ceiling and upper walls, and the runs
    that start in it. Damp plaster: under the beads, and in broad patches. Each layer can be switched off."""
    def mask(graph, position):
        film = runs_mask(graph, position, run_params) if runs else 0.0
        soaked = damp_mask(graph, position, damp_params) if damp else 0.0
        if beads:
            zone = bead_zone(graph, position, bead_params)
            film = graph.math("MAXIMUM", beads_mask(graph, position, zone, bead_params), film, (2200, -2400), "condensation")
            soaked = graph.math("MAXIMUM", graph.math("MULTIPLY", zone, (bead_params or BeadParams()).zone_damp, (2000, -4200), "condensation"), soaked, (2200, -4200), "condensation")
        return film, soaked
    return mask


@dataclass
class FoggedGlassParams:
    """Condensation on a pane; lengths in metres."""
    fog_roughness: float = 0.22                    # milky blur of the fogged pane
    clear_roughness: float = 0.02                  # inside a run track, where the drops were swept away
    # None: tracks wider than life, sized to read from about 10 m on a pane up to 6 m high: a declared exaggeration
    # (RULES REN_01). Pass RunParams with real widths and the pane's own heights for any other pane.
    tracks: RunParams = None
    bead_per_m: float = 260.0                      # drops about 4 mm across
    bead_height_m: float = 0.0012


def fogged_glass(name="glass-fogged", params=None, fog=True, tracks=True, beads=True):
    """Glass with condensation on it: a milky fog of small drops, clear run tracks, and beads as a bump."""
    params = params or FoggedGlassParams()
    track_params = params.tracks or RunParams(lane_width_m=0.13, share_of_lanes=0.8, width_m=(0.03, 0.07), length_m=(1.0, 5.0),
                                              top_height_m=(1.5, 5.7), meander_m=0.02, meander_per_m=6.0, lowest_m=0.25)
    material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    graph = NodeGraph(material)
    graph.frame("condensation")
    position = graph.node("ShaderNodeNewGeometry", (-3000, 0)).outputs["Position"]
    shader = graph.node("ShaderNodeBsdfPrincipled", (2600, 0))
    shader.inputs["Base Color"].default_value = (1, 1, 1, 1)
    shader.inputs["IOR"].default_value = GLASS_IOR
    shader.inputs["Transmission Weight"].default_value = 1.0
    roughness = params.clear_roughness
    if fog:
        cleared = runs_mask(graph, position, track_params) if tracks else 0.0
        # the fog is uneven: thinner in soft patches where the pane is a little warmer
        patches = graph.map_range(graph.noise_texture(position, 0.8, (1600, 600), "condensation", detail=3.0, roughness=0.6, label="fog patches"),
                                  0.3, 0.7, (1800, 600), 0.7, 1.0, "condensation")
        fogged = graph.math("MULTIPLY", graph.math("SUBTRACT", 1.0, cleared, (2000, 300), "condensation"), patches, (2200, 400), "condensation")
        roughness = graph.mix(params.clear_roughness, params.fog_roughness, fogged, (2400, 300), "condensation", data_type="FLOAT", label="fog roughness")
    graph.link_or_set(shader.inputs["Roughness"], roughness)
    if beads:
        drops = graph.node("ShaderNodeTexVoronoi", (1800, -400), "condensation", label="beads", Scale=params.bead_per_m)
        graph.link(position, drops.inputs["Vector"])
        dome = graph.map_range(drops.outputs["Distance"], 0.0, 0.35, (2000, -400), 1.0, 0.0, "condensation", smooth=True)
        bump = graph.node("ShaderNodeBump", (2300, -400), "condensation")
        bump.inputs["Distance"].default_value = params.bead_height_m
        graph.link(dome, bump.inputs["Height"])
        graph.link(bump.outputs["Normal"], shader.inputs["Normal"])
    output = graph.node("ShaderNodeOutputMaterial", (2900, 0))
    graph.link(shader.outputs[0], output.inputs["Surface"])
    return material


def wet_look(graph, shader, colour, roughness, film, damp, wet_gamma=1.4, film_roughness=0.12, coat_roughness=0.03, damp_roughness_gain=0.8):
    """Apply the two wet masks to a Principled shader's inputs and return the new (colour, roughness) sockets.
    film: water standing on the surface (darker, smooth, water coat). damp: soaked surface (darker, hardly
    smoother, no coat). Values from wet-surfaces.md 4.1."""
    if "wet look" not in graph.frames:
        graph.frame("wet look")
    darker = graph.node("ShaderNodeGamma", (900, 600), "wet look", label="wet = dry ^ gamma", Gamma=wet_gamma)
    graph.link(colour, darker.inputs["Color"])
    colour = graph.mix(colour, darker.outputs["Color"], graph.math("MAXIMUM", film, damp, (900, 300), "wet look"), (1100, 400), "wet look", label="wet colour")
    damp_roughness = graph.math("MULTIPLY", roughness, graph.math("SUBTRACT", 1.0, graph.math("MULTIPLY", damp, 1.0 - damp_roughness_gain, (700, -100), "wet look"), (900, -100), "wet look"), (1000, 0), "wet look")
    roughness = graph.mix(damp_roughness, film_roughness, film, (1200, 0), "wet look", data_type="FLOAT", label="film roughness")
    shader.inputs["Coat IOR"].default_value = WATER_IOR
    shader.inputs["Coat Roughness"].default_value = coat_roughness
    graph.link_or_set(shader.inputs["Coat Weight"], film)
    return colour, roughness

