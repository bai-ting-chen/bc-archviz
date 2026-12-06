"""Drawn drips (references/materials/water/water-edge-drips.md §4.5b): per site a cone, a rope or a single
forming drop, and a column of drops below, all sized from ranges (EdgeDripParams.drawn) rather than solved.

Use them where the solved threads (slender_jet) cannot give the look: a smooth band fed a little water per
site gives the solver nothing but drips, while long ropes need flows that read as too much water.
- The wettest `rope_fraction` of the sites carry a rope, its length a clipped lognormal; the rest a
  single forming drop.
- Cone: concave flank from the wetted top to the neck, r = neck + (top - neck)(1 - d/H)^2, laid on the
  surface by drip_cones.hang_cone; ropes shaped by drip_streams.
- Column: drops leave at irregular (gamma-distributed) intervals and accelerate, v = sqrt(v0^2 + 2 g d);
  small satellites sit between the main drops.
"""
import numpy as np

from materials.water import ballistic_sheet, drip_cones, drip_drops, drip_line, drip_streams, motion_blur
from materials.water.drip_streams import RING_SPACING_M, Rope

REGION_TOP_SCALE = {'tip': 1.0, 'belly': 0.65, 'bottom': 0.3}  # less water reaches belly and bottom sites
TERMINAL_DROP_GAP_SHARE = 0.9    # the terminal drop hangs this many of its diameters below the rope end


def site_ropes(sites, params, rng):
    """What hangs at each site: the wettest carry ropes, sized by their flow."""
    drawn = params.drawn
    flows = np.array([site.flow for site in sites])
    threshold = np.quantile(flows, 1 - drawn.rope_fraction) if len(flows) else np.inf
    ropes = []
    for flow in flows:
        if flow >= threshold:
            neck_m = np.interp(flow / (1 + flow), [0, 1], drawn.rope_radius_m) * params.render_scale
            length_m = float(np.clip(rng.lognormal(np.log(drawn.rope_length_median_m), drawn.rope_length_log_sigma),
                                     *drawn.rope_length_m))
            ropes.append(Rope(True, float(neck_m), float(neck_m * drawn.rope_thread_share), length_m))
        else:
            neck_m = rng.uniform(*drawn.pendant_diameter_m) * params.render_scale / (2 * drawn.drop_rope_diameter_ratio)
            ropes.append(Rope(False, float(neck_m), float(neck_m), 0.0))
    return ropes


def cone(site, rope, params, rng):
    """The site's cone rings and info (drip_cones.cone_rings), from the wetted top down to the neck."""
    drawn = params.drawn
    low, high = drawn.cone_top_width_ratio
    top_radius_m = rope.thread_m * (low + (rng.uniform(low, high) - low) * REGION_TOP_SCALE[site.region])
    height_ratio = drawn.cone_height_width_ratio if rope.rope else drawn.pendant_cone_height_width_ratio
    height_m = 2 * top_radius_m * rng.uniform(*height_ratio)
    depths_m = np.linspace(0, height_m, max(2, int(height_m / RING_SPACING_M) + 1))
    radii_m = rope.thread_m + (top_radius_m - rope.thread_m) * (1 - depths_m / height_m) ** drip_cones.FLANK_BLEND_POWER
    return drip_cones.cone_rings(site.point, top_radius_m, depths_m, radii_m, height_m)


def launch_speed_m_s(rope, params):
    return params.drawn.rope_launch_speed_m_s if rope.rope else 0.0


def ring_velocities(rings, site, rope, first_rope_ring, cone_height_m, params):
    """Downward velocity per ring: free fall below the neck, easing in through the cone."""
    centres_z = rings.mean(axis=1)[:, 2]
    speed = motion_blur.fall_speed(launch_speed_m_s(rope, params), site.point[2], centres_z)
    depth_share = np.clip((site.point[2] - centres_z) / max(cone_height_m, 1e-6), 0, 1)
    speed = np.where(np.arange(len(rings)) < first_rope_ring, speed * depth_share, speed)
    return np.c_[np.zeros((len(rings), 2)), -speed]


def drop_diameter_m(rope, depth_m, launch_m_s, params):
    """Drops pinch off a thread thinned by the fall to its end (r ~ v^-1/2): about 1.9x that thread's width.
    The rope mesh itself is not thinned; the drops still are, so they stay small."""
    ratio = params.drawn.drop_rope_diameter_ratio
    if not rope.rope:
        return 2 * rope.neck_radius_m * ratio
    end_speed = ballistic_sheet.speed_after_drop_m_s(launch_m_s, depth_m)
    return 2 * rope.neck_radius_m * np.sqrt(launch_m_s / end_speed) * ratio


def column(point, start_depth_m, diameter_m, launch_m_s, ground_height_m, params, rng, single):
    """Drops falling from one rope end (or a single forming drop's site) down to near the ground."""
    drawn = params.drawn
    available_m = point[2] - ground_height_m
    stop_m = max(start_depth_m, available_m * rng.uniform(*drawn.column_reach_fraction))
    period_s = rng.uniform(*drawn.column_period_s)
    time_s = drip_drops.fall_time_s(launch_m_s, start_depth_m) + rng.uniform(.4, 1.0) * period_s
    end_s = drip_drops.fall_time_s(launch_m_s, stop_m)
    limit = rng.integers(1, 5) if single else np.inf
    times_s = []
    while time_s < end_s and len(times_s) < limit:
        times_s.append(time_s)
        next_depth_m = drip_drops.fall_depth_m(launch_m_s, time_s) + drawn.column_max_gap_m
        gap_s = drip_drops.fall_time_s(launch_m_s, next_depth_m) - time_s
        time_s += min(period_s * rng.gamma(drawn.spacing_gamma_shape, 1 / drawn.spacing_gamma_shape), gap_s)
    depths_m = drip_drops.fall_depth_m(launch_m_s, np.asarray(times_s))
    drift = rng.normal(0, params.column_drift_m_per_m, 2)
    drops = [drip_drops.drop_record(point, depth, diameter_m * rng.lognormal(0, drawn.drop_size_log_sigma),
                                    launch_m_s, params, rng, 'body', drift) for depth in depths_m]
    for upper_m, lower_m in zip(depths_m[:-1], depths_m[1:]):
        if rng.random() < drawn.satellite_fraction:
            drops.append(drip_drops.drop_record(point, rng.uniform(upper_m, lower_m), diameter_m * rng.uniform(.18, .45),
                                                launch_m_s, params, rng, 'satellite', drift))
    return drops


def site_water(sites, ropes, detach, walker, ground_height_m, params, rng):
    """Every site's cone and rope (ring sets with per-ring velocities) and its drop column."""
    ring_sets, velocities, drops = [], [], []
    for site, rope in zip(sites, ropes):
        cone_rings, cone_info = cone(site, rope, params, rng)
        across = drip_line.along_edge(detach.tip, site.distance_m)
        character = drip_streams.stream_character(rng, params.drawn)
        site_rings, first_rope_ring = drip_streams.hanging_stream(cone_rings, cone_info, rope, site.point, across,
                                                                  character, rng, params.drawn)
        for index, rings in enumerate(site_rings):
            rings = (drip_cones.hang_cone(rings, walker, cone_info) if index == 0
                     else drip_cones.settle_on_surface(rings, walker.projector))
            ring_sets.append(rings)
            velocities.append(ring_velocities(rings, site, rope, first_rope_ring if index == 0 else 0,
                                              cone_info['height_m'], params))
        start_depth_m = cone_info['height_m'] + rope.length_m
        launch_m_s = launch_speed_m_s(rope, params)
        diameter_m = drop_diameter_m(rope, start_depth_m, launch_m_s, params)
        origin = np.r_[cone_info['neck_centre'][:2], site.point[2]]
        drops += column(origin, start_depth_m, diameter_m, launch_m_s, ground_height_m, params, rng, single=not rope.rope)
        if rope.rope:        # the drop just pinched off the full-length rope, kept under a shortened one too
            drops.append(drip_drops.drop_record(origin, start_depth_m + TERMINAL_DROP_GAP_SHARE * diameter_m, diameter_m,
                                                launch_m_s, params, rng, 'terminal', np.zeros(2)))
    return ring_sets, velocities, drops
