"""Control for the condensation simulation and its Blender build (references/effects/condensation.md).

Part A, plain python (MCP venv python), no render:
    python scripts/controls/effects/condensation_check.py
simulates a wall patch, a ceiling patch and a slider case with fixed seeds, checks the model's rules, the
choice of drops for a camera (one-pixel rule, thinning towards an edge), the veil's mean cover and the pool
edge (meniscus rise, rings mirrored by the walls), and prints the numbers as JSON. Part B runs too when bpy
imports, without rendering:
    blender -b --python-exit-code 1 --python scripts/controls/effects/condensation_check.py
builds the drops, the mask image, the fogged glass, a wet wall material with its veil and light spots, and the
pool's wet mark for a 1 x 1 m surface and checks objects, attributes and nodes. Fails on the first broken
check list.
"""
import dataclasses
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "blender"))
from effects import condensation_masks as masks  # noqa: E402
from effects import condensation_simulation as simulation  # noqa: E402
from effects import condensation_visible_drops as visible_drops  # noqa: E402
from materials.water import pool_edge  # noqa: E402

# real-size sealed wall (references/effects/condensation.md step 2), small enough to run in seconds
WALL = simulation.CondensationParams(width_m=0.10, height_m=0.15, seed=7, streams_per_m=40.0, contact_angle_deg=50.0,
                                     smallest_radius_m=0.00015, slide_radius_m=0.0036)
# falls_per_m2 high, so a small patch ends after a few falls
CEILING = dataclasses.replace(WALL, width_m=0.15, height_m=0.15, seed=21, hanging=True, falls_per_m2=200.0, slide_radius_m=0.0045)
# the slider holds at most 1 mm while drops start to slide at 3.6 mm: its stop radius must follow the 1 mm
SMALL_SLIDER = dataclasses.replace(WALL, seed=9, largest_slider_radius_m=0.001)
SCALE = 3.0
SCALE_TOLERANCE = 0.02                  # share
PERCENTILES = [5, 50, 95, 99.9, 100]
# a synthetic camera 0.6 m in front of the wall patch: 36 mm sensor, 50 mm lens, 3000 px frame (a pixel about
# 0.14 mm on the patch); drops at least 4 px wide stay geometry
CAMERA_POSITION_M = (0.05, 0.075, 0.6)
SENSOR_WIDTH_MM, FOCAL_LENGTH_MM, FRAME_WIDTH_PX, LEAST_PX = 36.0, 50.0, 3000, 4.0
THINNING_FADE_M = 0.05                  # the wall patch's drops thin out towards x = 0 over this distance
VEIL_PIXEL_M, VEIL_MEAN_COVER = 0.012, 0.55
MEAN_TOLERANCE = 0.01                   # share
MENISCUS_RISE_AT_40_DEG_M = 0.0023      # sqrt(2 (1 - sin 40 deg)) x 2.7 mm capillary length
MENISCUS_TOLERANCE = 0.05               # share


def overlap_depths(result):
    """How far each overlapping pair of footprints (circles of the contact radius) reaches into each other, m,
    and whether one of the pair was made in the last step (merged, a slider's head or bead)."""
    smaller, larger = simulation.overlapping_pairs(result.x_m, result.y_m, result.radius_m, result.params.smallest_radius_m)
    distance = np.hypot(result.x_m[smaller] - result.x_m[larger], result.y_m[smaller] - result.y_m[larger])
    last_step = result.history[-1][0]
    made_last = (result.born_step[smaller] == last_step) | (result.born_step[larger] == last_step)
    return result.radius_m[smaller] + result.radius_m[larger] - distance, made_last


def track_problems(result):
    """Tracks that do not start at the top of their own samples or do not run downward all the way."""
    problems = []
    for track in np.unique(result.track_id):
        y_m = result.track_y_m[result.track_id == track]
        if y_m[0] != y_m.max() or np.any(np.diff(y_m) >= 0.0):
            problems.append(int(track))
    return problems


def track_lengths_m(result):
    """Drop in height from the first to the last sample of every track."""
    return [float(np.ptp(result.track_y_m[result.track_id == track])) for track in np.unique(result.track_id)]


def check_without_blender(problems):
    """Part A: the model's rules on small real-size patches. Returns the numbers."""
    wall = simulation.simulate(WALL)
    numbers = {"wall": {"drops": int(wall.x_m.size), "tracks": int(np.unique(wall.track_id).size), "steps": len(wall.history),
                        "radius_mm_percentiles": np.round(1000.0 * np.percentile(wall.radius_m, PERCENTILES), 3).tolist()}}

    # merging leaves no two footprints overlapping by more than one step's growth. A drop made in the last step
    # (a merge, a slider's head or bead) may reach a neighbour: that cascade merges in the next step (rule 3)
    depths, made_last = overlap_depths(wall)
    largest_growth_m = WALL.growth_per_step_m * np.exp(3.5 * WALL.growth_unevenness)   # the growth pattern peaks below 3.5 spreads
    settled = depths[~made_last]
    numbers["wall"]["overlaps_settled_drops"] = int(settled.size)
    numbers["wall"]["deepest_settled_overlap_mm"] = round(1000.0 * float(settled.max(initial=0.0)), 4)
    numbers["wall"]["overlaps_made_in_last_step"] = int(made_last.sum())
    if settled.max(initial=0.0) > largest_growth_m:
        problems.append("settled footprints overlap by %.4f mm, more than one step's growth" % (1000.0 * settled.max()))
    if not numbers["wall"]["tracks"]:
        problems.append("the wall patch made no tracks")
    upward = track_problems(wall)
    if upward:
        problems.append("tracks %s do not start at their top or run upward" % upward)
    if wall.elongation.min() < 0.0 or wall.elongation.max() > WALL.largest_elongation + 1e-9:
        problems.append("elongation %.3f..%.3f outside 0..%.2f" % (wall.elongation.min(), wall.elongation.max(), WALL.largest_elongation))
    numbers["wall"]["largest_elongation"] = round(float(wall.elongation.max()), 4)

    # the same surface three times larger with its water enlarged three times is the same picture, three times
    # larger; sizes rounded so that streams_per_m x width_m stays the same whole number of tracks
    larger_surface = dataclasses.replace(WALL, width_m=round(SCALE * WALL.width_m, 9), height_m=round(SCALE * WALL.height_m, 9),
                                         growth_patch_m=round(SCALE * WALL.growth_patch_m, 9), streams_per_m=WALL.streams_per_m / SCALE)
    enlarged = simulation.simulate(simulation.enlarged(larger_surface, SCALE))
    ratio = np.percentile(enlarged.radius_m, PERCENTILES) / np.percentile(wall.radius_m, PERCENTILES) / SCALE
    numbers["enlarged"] = {"drops": int(enlarged.x_m.size), "steps": len(enlarged.history), "radius_ratio_over_scale": np.round(ratio, 4).tolist()}
    if np.any(np.abs(ratio - 1.0) > SCALE_TOLERANCE):
        problems.append("enlarged(params, 3) radii are %s times 3x the unscaled run" % np.round(ratio, 3).tolist())

    ceiling = simulation.simulate(CEILING)
    numbers["ceiling"] = {"drops": int(ceiling.x_m.size), "falls": int(ceiling.fall_x_m.size), "tracks": int(ceiling.track_id.size)}
    if not ceiling.fall_x_m.size or ceiling.track_id.size:
        problems.append("ceiling: %d falls and %d track samples (want falls and no tracks)" % (ceiling.fall_x_m.size, ceiling.track_id.size))

    slider = simulation.simulate(SMALL_SLIDER)
    lengths = track_lengths_m(slider)
    numbers["small_slider"] = {"tracks": len(lengths), "longest_track_mm": round(1000.0 * max(lengths, default=0.0), 2)}
    if max(lengths, default=0.0) < 10.0 * SMALL_SLIDER.largest_slider_radius_m:
        problems.append("a slider held below its stop radius does not travel (longest track %.1f mm)" % (1000.0 * max(lengths, default=0.0)))

    check_drop_choice(problems, numbers, wall)
    check_veil(problems, numbers, wall)
    check_pool_edge(problems, numbers)
    return numbers


def check_drop_choice(problems, numbers, wall):
    """The one-pixel rule keeps exactly the drops at least LEAST_PX wide; thinning keeps a share that falls to 0
    at the edge and is whole beyond the fade."""
    frame_matrix = np.identity(4)                                    # the patch in the world's x-y plane
    shown = visible_drops.drops_wider_than_pixels(wall, frame_matrix, CAMERA_POSITION_M, SENSOR_WIDTH_MM, FOCAL_LENGTH_MM,
                                                  FRAME_WIDTH_PX, LEAST_PX)
    distance_m = np.hypot(np.hypot(wall.x_m - CAMERA_POSITION_M[0], wall.y_m - CAMERA_POSITION_M[1]), CAMERA_POSITION_M[2])
    width_px = 2.0 * wall.radius_m * FOCAL_LENGTH_MM * FRAME_WIDTH_PX / (distance_m * SENSOR_WIDTH_MM)
    wide_enough = width_px >= LEAST_PX
    numbers["pixel_rule"] = {"drops": int(wall.x_m.size), "kept": int(shown.x_m.size), "narrowest_kept_px": round(float(width_px[wide_enough].min()), 3)}
    if shown.x_m.size != int(wide_enough.sum()) or not np.array_equal(shown.x_m, wall.x_m[wide_enough]):
        problems.append("the one-pixel rule kept %d drops, %d are at least %.0f px wide" % (shown.x_m.size, wide_enough.sum(), LEAST_PX))
    if not 0 < shown.x_m.size < wall.x_m.size:
        problems.append("the one-pixel rule case keeps all or none of the drops: not a test")

    thinned = visible_drops.thin_towards_edge(wall, wall.x_m, THINNING_FADE_M, seed=7)
    kept_share = []
    for low_m, high_m in ((0.0, 0.1 * THINNING_FADE_M), (0.45 * THINNING_FADE_M, 0.55 * THINNING_FADE_M), (THINNING_FADE_M, wall.params.width_m)):
        before = int(((wall.x_m >= low_m) & (wall.x_m < high_m)).sum())
        after = int(((thinned.x_m >= low_m) & (thinned.x_m < high_m)).sum())
        kept_share.append(round(after / max(before, 1), 3))
    numbers["thinning"] = {"kept_share_at_edge_middle_beyond": kept_share}
    if not (kept_share[0] < 0.15 and abs(kept_share[1] - 0.5) < 0.1 and kept_share[2] == 1.0):
        problems.append("thinning keeps %s of the drops at the edge, mid-fade and beyond (want <0.15, about 0.5, 1)" % kept_share)


def check_veil(problems, numbers, wall):
    """The veil raster's mean cover is the asked mean."""
    pixel_m = wall.params.smallest_radius_m / 0.5
    cover, fog, stream = masks.bake_masks(wall, pixel_m, refog_steps=12)
    veil_cover, _veil_fog, _veil_stream = masks.veil_rasters(cover, fog, stream, pixel_m, VEIL_PIXEL_M, VEIL_MEAN_COVER)
    numbers["veil"] = {"raster_px": list(veil_cover.shape), "mean_cover": round(float(veil_cover.mean()), 4), "asked": VEIL_MEAN_COVER}
    if abs(float(veil_cover.mean()) / VEIL_MEAN_COVER - 1.0) > MEAN_TOLERANCE:
        problems.append("veil mean cover %.4f, asked %.2f" % (veil_cover.mean(), VEIL_MEAN_COVER))


def check_pool_edge(problems, numbers):
    """Meniscus rise at 40 degrees; the walls' mirror images of the falls; the grid's fine edge cells."""
    rise_m = pool_edge.meniscus_rise_m(40.0)
    falls = (np.array([1.0, 2.5]), np.array([0.5, 3.0]), np.array([0.4, 1.2]), np.array([0.002, 0.003]))
    bounds_m = (0.0, 4.0, 0.0, 6.0)
    mirrored = pool_edge.with_wall_reflections(falls, bounds_m)
    want_x = np.concatenate([falls[0], -falls[0], 8.0 - falls[0], falls[0], falls[0]])
    want_y = np.concatenate([falls[1], falls[1], falls[1], -falls[1], 12.0 - falls[1]])
    lines_m = pool_edge.edge_refined_grid_lines(0.0, 1.0, 0.01)
    cells_m = np.diff(lines_m)
    numbers["pool_edge"] = {"meniscus_rise_mm": round(1000.0 * rise_m, 3), "falls_with_images": int(mirrored[0].size),
                            "edge_cell_mm": round(1000.0 * float(cells_m[0]), 3), "middle_cell_mm": round(1000.0 * float(np.median(cells_m)), 3)}
    if abs(rise_m / MENISCUS_RISE_AT_40_DEG_M - 1.0) > MENISCUS_TOLERANCE:
        problems.append("meniscus rise %.3f mm at 40 deg, want 2.3 mm" % (1000.0 * rise_m))
    if not (np.allclose(mirrored[0], want_x) and np.allclose(mirrored[1], want_y)
            and np.array_equal(mirrored[2], np.tile(falls[2], 5)) and np.array_equal(mirrored[3], np.tile(falls[3], 5))):
        problems.append("with_wall_reflections does not give the falls and their four mirror images")
    if not (math.isclose(lines_m[0], 0.0) and math.isclose(lines_m[-1], 1.0) and np.all(cells_m > 0.0)):
        problems.append("edge_refined_grid_lines does not run from start to end in increasing steps")


def check_in_blender(problems, numbers):
    """Part B: drops, mask image, both materials, the wall's veil and light spots and the pool's wet mark for a
    1 x 1 m surface, counted."""
    import bpy
    from effects import condensation_drops, condensation_glass, condensation_wall
    from effects import condensation_surface as surface
    from materials.shared.node_graph import NodeGraph
    from materials.water import pool_wet_mark

    result = simulation.simulate(simulation.enlarged(dataclasses.replace(WALL, width_m=1.0, height_m=1.0, growth_patch_m=0.5, streams_per_m=4.0), 8.0))
    frame = surface.surface_frame("condensation-check-frame", (0.0, 0.0, 0.0), (1, 0, 0), (0, 0, 1))
    pixel_m = result.params.smallest_radius_m / 0.5
    cover, fog, stream = masks.bake_masks(result, pixel_m, refog_steps=12)
    image = surface.mask_image("condensation-check-mask", cover, fog, stream)
    drops = condensation_drops.build_drops("condensation-check-drops", result, frame, cast_shadow=False)
    caps = [scene_object for scene_object in bpy.data.objects if scene_object.name.startswith("condensation-check-drops-cap-")]
    attributes = {attribute.name for attribute in drops.data.attributes}
    instancing = drops.modifiers[0].node_group
    size_m = (1.0, 1.0)
    glass = condensation_glass.fogged_glass("condensation-check-glass", image, frame, size_m)
    bare_glass = condensation_glass.fogged_glass("condensation-check-glass-bare", image, frame, size_m, fog=False, drop_interface=False)

    wall = bpy.data.materials.new("condensation-check-wall")
    graph = NodeGraph(wall)
    shader = graph.node("ShaderNodeBsdfPrincipled", (1500, 200))
    film, damp = condensation_wall.wall_wet_mask(graph, [(image, frame, size_m)])
    position = graph.node("ShaderNodeNewGeometry", (-1400, 2600)).outputs["Position"]
    nodes_before_mark = len(wall.node_tree.nodes)
    damp = graph.math("MAXIMUM", damp, pool_wet_mark.wet_mark(graph, position, pool_z_m=0.0), (1000, 1200))
    wet_mark_nodes = len(wall.node_tree.nodes) - nodes_before_mark - 1
    dry_colour = graph.node("ShaderNodeRGB", (0, 400)).outputs[0]
    dry_roughness = graph.node("ShaderNodeValue", (0, 0)).outputs[0]
    colour, roughness = condensation_wall.wet_look(graph, shader, dry_colour, dry_roughness, film, damp)
    graph.link(colour, shader.inputs["Base Color"])
    graph.link(roughness, shader.inputs["Roughness"])
    graph.link(shader.outputs[0], graph.node("ShaderNodeOutputMaterial", (1800, 200)).inputs["Surface"])

    veil_image = surface.mask_image("condensation-check-veil", *masks.veil_rasters(cover, fog, stream, pixel_m, VEIL_PIXEL_M, VEIL_MEAN_COVER))
    nodes_before_veil = len(wall.node_tree.nodes)
    condensation_wall.veil(wall, [(veil_image, frame, size_m)], colour=(0.5, 0.55, 0.62), amount=0.38, roughness_gain=0.5,
                           patch_per_m=1.3, grows_in_z_m=(0.0, 0.3))
    veil_nodes = len(wall.node_tree.nodes) - nodes_before_veil
    spot_image = surface.mask_image("condensation-check-spots", masks.light_spot_raster(result, pixel_m, (0.5, 2.0)), fog, stream)
    nodes_before_spots = len(wall.node_tree.nodes)
    condensation_wall.light_spots(wall, [(spot_image, frame, size_m)])
    spot_nodes = len(wall.node_tree.nodes) - nodes_before_spots

    def count(tree, kind):
        return sum(1 for node in tree.nodes if node.bl_idname == kind)

    numbers["blender"] = {"points": len(drops.data.vertices), "caps": len(caps), "mask_px": list(image.size),
                          "glass_nodes": len(glass.node_tree.nodes), "bare_glass_nodes": len(bare_glass.node_tree.nodes),
                          "wall_image_lookups": count(wall.node_tree, "ShaderNodeTexImage"),
                          "wet_mark_nodes": wet_mark_nodes, "veil_nodes": veil_nodes, "light_spot_nodes": spot_nodes,
                          "drops_cast_shadow": drops.visible_shadow}
    # a mask lookup is 10 nodes; the veil adds 8 to it (11 growing in with height), the light spots 2; the wet mark is 17
    expected = {"points": int(result.x_m.size), "caps": 7, "mask_px": [int(round(1.0 / pixel_m))] * 2,
                "glass_nodes": 23, "bare_glass_nodes": 17, "wall_image_lookups": 3,
                "wet_mark_nodes": 17, "veil_nodes": 21, "light_spot_nodes": 12, "drops_cast_shadow": False}
    for key, value in expected.items():
        if numbers["blender"][key] != value:
            problems.append("blender %s is %s, expected %s" % (key, numbers["blender"][key], value))
    if drops.parent != frame:
        problems.append("drops are not parented to the surface frame")
    missing = {"long_m", "short_m", "height_scale_m", "long_axis_rad", "outline"} - attributes
    if missing:
        problems.append("drop points lack %s" % sorted(missing))
    if count(instancing, "GeometryNodeInstanceOnPoints") != len(caps):
        problems.append("instancing tree has %d Instance on Points for %d caps" % (count(instancing, "GeometryNodeInstanceOnPoints"), len(caps)))
    for material in (glass, bare_glass, wall):
        invalid = [(link.from_node.name, link.to_node.name) for link in material.node_tree.links if not link.is_valid]
        if invalid:
            problems.append("%s has invalid links %s" % (material.name, invalid))
    if not shader.inputs["Coat Weight"].is_linked:
        problems.append("wet wall: the stream film does not drive the water coat")


def main():
    problems = []
    numbers = check_without_blender(problems)
    try:
        import bpy  # noqa: F401
    except ImportError:
        numbers["blender"] = "skipped: bpy does not import"
    else:
        check_in_blender(problems, numbers)
    print(json.dumps(numbers, indent=1))
    if problems:
        raise SystemExit("condensation_check FAILED: " + "; ".join(problems))
    print("condensation_check passed")


if __name__ == "__main__":
    main()
