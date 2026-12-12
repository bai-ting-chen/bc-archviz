"""The damp mark a pool leaves on its wall, as a shader mask with no top edge (RULES MAT_03).

Method and numbers: references/materials/water/water-surface.md § 4.6. The water's own edge is materials.water.pool_edge.
"""
from effects.wear import wear_locations


def wet_mark(graph, position, pool_z_m, reach_m=(0.02, 0.16), reach_per_m=1.6, ragged_m=0.035, ragged_per_m=9.0,
             fade_share=0.8, patch_scale_m=0.5, always_wet_m=0.015, location=(-1200, 2600)):
    """The damp mark on the wall above the water at world height pool_z_m, as a 0..1 socket of the wall's NodeGraph:
      - its reach above the water changes slowly along the wall between reach_m[0] and reach_m[1], with a finer
        ragged term on top;
      - it has no top edge: the dampness falls off over fade_share of the local reach;
      - a patch mask breaks it, so in places it is missing altogether;
      - only a low strip where the ripples lap is wet everywhere: always_wet_m on average, 0.4-1.6 times that
        along the wall with the fine ragged noise, so no level band stays where the patches remove the mark.
    Below the pool level the wall is wet. position is a world position socket."""
    x, y = location
    height = graph.node("ShaderNodeSeparateXYZ", (x, y))
    graph.link(position, height.inputs[0])
    above_water = graph.math("SUBTRACT", height.outputs["Z"], pool_z_m, (x + 200, y))
    slow = graph.noise_texture(position, reach_per_m, (x, y - 250), detail=2.0, roughness=0.5)
    reach = graph.map_range(slow, 0.3, 0.7, (x + 200, y - 250), reach_m[0], reach_m[1], smooth=True, label="mark reach")
    fine = graph.noise_texture(position, ragged_per_m, (x, y - 500), detail=4.0, roughness=0.6)
    reach = graph.math("ADD", reach, graph.math("MULTIPLY", graph.math("SUBTRACT", fine, 0.5, (x + 200, y - 500)), ragged_m, (x + 400, y - 500)), (x + 600, y - 350))
    fade_from = graph.math("MULTIPLY", reach, 1.0 - fade_share, (x + 800, y - 250))
    falling = graph.node("ShaderNodeMapRange", (x + 1000, y), label="no top edge")
    falling.interpolation_type = "SMOOTHERSTEP"
    falling.inputs["To Min"].default_value, falling.inputs["To Max"].default_value = 1.0, 0.0
    graph.link(above_water, falling.inputs["Value"])
    graph.link(fade_from, falling.inputs["From Min"])
    graph.link(reach, falling.inputs["From Max"])
    patches = wear_locations.patch_extent(graph, position, patch_scale_m, black=0.40, white=0.62)
    broken = graph.math("MULTIPLY", falling.outputs["Result"], patches, (x + 1200, y))
    lapped_m = graph.map_range(fine, 0.3, 0.7, (x + 800, y - 600), 0.4 * always_wet_m, 1.6 * always_wet_m, label="lapped strip height")
    lapped = graph.map_range(above_water, lapped_m, graph.math("MULTIPLY", lapped_m, 2.5, (x + 900, y - 750)), (x + 1000, y - 600),
                             1.0, 0.0, smooth=True, label="lapped by ripples")
    return graph.math("MAXIMUM", broken, lapped, (x + 1400, y))
