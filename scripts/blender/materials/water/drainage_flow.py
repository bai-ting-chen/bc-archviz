"""Water reaching each drip site from the rain on the roof behind it
(references/materials/water/water-edge-drips.md §4.2).

A site carries the rain that falls on its catchment: the strip of edge it drains (half-way to a neighbour
or to the edge end on either side) times the horizontal run of roof that drains over the edge there,

    flow = rain rate x strip width x run x unevenness.

`unevenness` is a lognormal multiplier with median 1: no roof sheds evenly (dents, dirt, laps and the
meander of the rivulets gathering on it move water from one site to the next). It is the look control.

Along an edge, water runs at most `gather_reach_m` to a drip point: a longer stretch without a drawn site
grows small drips of its own (not drawn), so a lone site does not gather half a metre of edge.
"""
import numpy as np


def strip_widths_m(distances_m, gather_reach_m=None, *, edge_bounds_m):
    """Length drained by each ordered site, to the midpoint with a neighbour or to the edge end."""
    distances_m = np.asarray(distances_m)
    if not len(distances_m):
        return np.empty(0)
    start_m, end_m = edge_bounds_m
    half_gaps_m = np.diff(distances_m) / 2
    left_m = np.r_[distances_m[0] - start_m, half_gaps_m]
    right_m = np.r_[half_gaps_m, end_m - distances_m[-1]]
    if gather_reach_m:
        left_m = np.minimum(left_m, gather_reach_m)
        right_m = np.minimum(right_m, gather_reach_m)
    return left_m + right_m


def unevenness(count, log_sigma, clip, rng):
    """Each site's share of its catchment's rain: lognormal about 1, clipped."""
    return np.clip(rng.lognormal(0, log_sigma, count), *clip)


def site_flows_m3_s(distances_m, run_m, rain_mm_h, shares, gather_reach_m=None, *, edge_bounds_m):
    """Rain on each site's catchment, using a single horizontal run or one per site."""
    widths_m = strip_widths_m(distances_m, gather_reach_m, edge_bounds_m=edge_bounds_m)
    return rain_mm_h / 1000 / 3600 * widths_m * run_m * shares
