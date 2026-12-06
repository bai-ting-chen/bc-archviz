"""Water reaching each drip site from the rain on the roof behind it
(references/materials/water/water-edge-drips.md §4.2).

A site carries the rain that falls on its catchment: the strip of edge it drains (half-way to the next site
on either side) times the run of roof that drains over the edge there,

    flow = rain rate x strip width x run x unevenness.

`unevenness` is a lognormal multiplier with median 1: no roof sheds evenly (dents, dirt, laps and the
meander of the rivulets gathering on it move water from one site to the next). It is the look control.

Along an edge, water runs at most `gather_reach_m` to a drip point: a longer stretch without a drawn site
grows small drips of its own (not drawn), so a lone site does not gather half a metre of edge.
"""
import numpy as np


def strip_widths_m(distances_m, gather_reach_m=None, *, edge_length_m=None):
    """The edge length each site drains: half-way to its neighbours (at most gather_reach_m either side); an
    end site as far again outward. A lone site drains the edge width capped by twice the gathering reach."""
    if len(distances_m) <= 1:
        width_m = edge_length_m if edge_length_m is not None else 2 * (gather_reach_m or 0.0)
        if gather_reach_m:
            width_m = min(width_m, 2 * gather_reach_m)
        return np.full(len(distances_m), width_m)
    gaps = np.diff(distances_m)
    if gather_reach_m:
        gaps = np.minimum(gaps, 2 * gather_reach_m)
    return (np.r_[gaps[0], gaps] + np.r_[gaps, gaps[-1]]) / 2


def unevenness(count, log_sigma, clip, rng):
    """Each site's share of its catchment's rain: lognormal about 1, clipped."""
    return np.clip(rng.lognormal(0, log_sigma, count), *clip)


def site_flows_m3_s(distances_m, run_m, rain_mm_h, shares, gather_reach_m=None, *, edge_length_m=None):
    """Rain on each site's catchment, times its unevenness share. `run_m`: one run for the whole edge or one
    per site."""
    widths_m = strip_widths_m(distances_m, gather_reach_m, edge_length_m=edge_length_m)
    return rain_mm_h / 1000 / 3600 * widths_m * run_m * shares
