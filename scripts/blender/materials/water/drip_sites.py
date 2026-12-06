"""Drip sites along the edge: where, how much water leaves, and from how wide a contact
(references/materials/water/water-edge-drips.md §4.2)."""
from dataclasses import dataclass

import numpy as np

from materials.water import drainage_flow, drip_detachment, drip_line, seeded_noise


@dataclass
class Site:
    distance_m: float       # along the tip line
    tip_point: np.ndarray   # on the tip line
    point: np.ndarray       # where the water leaves the surface
    region: str             # 'tip', 'belly' or 'bottom'
    flow: float             # relative flow, about 1
    flow_m3_s: float        # water leaving here
    contact_radius_m: float # wetted contact it leaves from (physical)


REGION_FLOW_SHARE = {'tip': 1.0, 'belly': 0.4, 'bottom': 0.15}   # less water reaches belly and bottom sites


def site_rng(seed, site, purpose):
    """A reproducible random stream for one snapped site and purpose, independent of display order."""
    site_words = np.array([site.distance_m, *site.point], dtype='<f8').view('<u4')
    return np.random.default_rng(np.random.SeedSequence([seed, purpose, *site_words]))


def site_distances(tip, params):
    """A fixed density of sites, favouring wet stretches, never closer than min_spacing_m; and each site's
    unevenness (lognormal about 1)."""
    length_m = drip_line.arc_lengths(tip)[-1]
    if length_m == 0:
        return np.empty(0), np.empty(0)
    rng = np.random.default_rng(params.seed)
    candidates_m = np.arange(params.min_spacing_m / 2, length_m, params.min_spacing_m / 3)
    if not len(candidates_m):
        candidates_m = np.array([length_m / 2])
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


def regions_by_flow(detach, flows):
    """Thin flows wrap round a smooth nose (Duez et al. 2010), so the sites with the least water leave from
    the bottom edge and the belly, in the detachment's shares; the rest from the tip."""
    counts = np.rint(np.asarray(detach.shares) * len(flows)).astype(int)
    counts[0] += len(flows) - counts.sum()
    labels = np.empty(len(flows), dtype=object)
    labels[np.argsort(flows, kind='stable')] = np.repeat(drip_detachment.REGIONS[::-1], counts[::-1])
    return labels.tolist()


def drip_sites(detach, params):
    """Sites with their detachment point, region, flow and contact size.

    With params.catchment_run_m each site carries the rain on its catchment (drainage_flow) and its region
    follows its flow; otherwise flows are drawn about flow_median_m3_s and regions at random."""
    use_catchment = params.catchment_run_m > 0
    if (params.rain_mm_h if use_catchment else params.flow_median_m3_s) == 0:
        return []
    distances_m, shares = site_distances(detach.tip, params)
    if not len(distances_m):
        return []
    rng = np.random.default_rng(params.seed + 1)
    if use_catchment:
        flows_m3_s = drainage_flow.site_flows_m3_s(distances_m, params.catchment_run_m, params.rain_mm_h,
                                                   np.clip(shares, *params.flow_unevenness_clip),
                                                   params.gather_reach_m,
                                                   edge_bounds_m=(0, drip_line.arc_lengths(detach.tip)[-1]))
        regions = regions_by_flow(detach, flows_m3_s)
        relative = flows_m3_s / np.median(flows_m3_s)
    else:
        regions = drip_detachment.assign_regions(detach, len(distances_m), rng)
        relative = shares
        flows_m3_s = [params.flow_median_m3_s * share * REGION_FLOW_SHARE[region]
                      for share, region in zip(shares, regions)]
    sites = []
    for distance_m, tip_point, region, flow, flow_m3_s in zip(
            distances_m, drip_line.sample_polyline(detach.tip, distances_m), regions, relative, flows_m3_s):
        point, _ = drip_detachment.detachment_point(detach, tip_point, region, rng, params.tip_band_m)
        sites.append(Site(float(distance_m), tip_point, point, region, float(flow), float(flow_m3_s),
                          contact_radius_m(flow, params)))
    return sites


def contact_radius_m(flow, params):
    """More water wets a wider contact: the radius grows over its range with the relative flow."""
    return float(np.interp(flow / (1 + flow), [0, 1], params.contact_radius_m))
