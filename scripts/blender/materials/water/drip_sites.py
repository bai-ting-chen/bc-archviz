"""Drip sites along the edge: where, how much water, and what hangs there
(references/materials/water/water-edge-drips.md §4.2)."""
from dataclasses import dataclass

import numpy as np

from materials.water import drip_detachment, drip_line, seeded_noise


@dataclass
class Site:
    distance_m: float       # along the tip line
    tip_point: np.ndarray   # on the tip line
    point: np.ndarray       # where the water leaves the surface
    region: str             # 'tip', 'belly' or 'bottom'
    flow: float             # relative flow, lognormal around 1
    rope: bool              # a stream (rope) hangs here; otherwise a single forming drop
    neck_radius_m: float    # stream radius where the cone narrows into it
    rope_length_m: float    # 0 for a hanging drop


def site_distances(tip, params):
    """A fixed density of sites, favouring wet stretches, never closer than min_spacing_m."""
    length_m = drip_line.arc_lengths(tip)[-1]
    rng = np.random.default_rng(params.seed)
    candidates_m = np.arange(params.min_spacing_m / 2, length_m, params.min_spacing_m / 3)
    noise = seeded_noise.clustered_noise(candidates_m, params.seed, params.cluster_length_m,
                                         params.cluster_length_m * 2.3)
    # Exponential-race ordering samples without replacement, favouring wet stretches.
    priority = -np.log(rng.uniform(1e-12, 1.0, len(candidates_m))) / np.exp(3.0 * noise)
    target = max(1, round(length_m * params.sites_per_m))
    chosen_m = []
    for index in np.argsort(priority):
        if all(abs(candidates_m[index] - other) >= params.min_spacing_m - 1e-10 for other in chosen_m):
            chosen_m.append(candidates_m[index])
            if len(chosen_m) == target:
                break
    return np.sort(chosen_m), rng.lognormal(0, params.flow_log_sigma, len(chosen_m))


def drip_sites(detach, params):
    """Sites with their detachment point, region and stream size."""
    distances_m, flows = site_distances(detach.tip, params)
    rng = np.random.default_rng(params.seed + 1)
    regions = drip_detachment.assign_regions(detach, len(distances_m), rng)
    rope_threshold = np.quantile(flows, 1 - params.rope_fraction) if len(flows) else np.inf
    sites = []
    for distance_m, tip_point, region, flow in zip(distances_m, drip_line.sample_polyline(detach.tip, distances_m),
                                                   regions, flows):
        point, _ = drip_detachment.detachment_point(detach, tip_point, region, rng, params.tip_band_m)
        rope = bool(flow >= rope_threshold)
        radius_m = np.interp(flow / (1 + flow), [0, 1], params.rope_radius_m) * params.render_scale
        length_m = float(np.clip(rng.lognormal(np.log(params.rope_length_median_m), params.rope_length_log_sigma), *params.rope_length_m)) if rope else 0.0
        if not rope:
            radius_m = rng.uniform(*params.pendant_diameter_m) * params.render_scale / (2 * params.drop_rope_diameter_ratio)
        sites.append(Site(float(distance_m), tip_point, point, region, float(flow), rope, float(radius_m), length_m))
    return sites
