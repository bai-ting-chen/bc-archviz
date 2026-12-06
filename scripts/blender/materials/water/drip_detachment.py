"""Where water leaves an edge profile (references/materials/water/water-edge-drips.md §4.1).

- Kinked profile (a sharp outward arris): the contact line stays pinned at a sharp edge until the drop
  angle passes the Gibbs limit, so every drip starts on the kink.
- Smooth convex profile: water follows the curve (teapot effect) and lets go mostly where the tangent
  turns vertical (the outermost line, normal horizontal), with a tail onto the belly and a few drips
  from the bottom edge. `wrap` is that tail's share: larger for gentle curves and thin flow, smaller for
  tight curves and heavy flow.
- A smooth nose ending in a sharp arris counts as kinked: the arris wins wherever water reaches it.
"""
from dataclasses import dataclass

import numpy as np

from materials.water import drip_line

TOP_ANGLES_DEG = (-85, -70, -55, -40, -25, -10)  # normal elevation contours over the top, for trickle paths
REGIONS = ('tip', 'belly', 'bottom')


@dataclass
class Detachment:
    kind: str           # 'kink' or 'smooth'
    contours: dict      # normal angle below horizontal (deg; negative = over the top) -> world polyline
    tip: np.ndarray     # the outermost (vertical tangent) or kink line
    shares: tuple       # share of drip sites per region (tip, belly, bottom)
    outward: np.ndarray  # unit plan direction away from the building


def smooth_shares(wrap):
    """Region shares on a smooth nose: 1 - wrap at the vertical tangent, the rest mostly on the belly."""
    return (1 - wrap, wrap * 5 / 6, wrap / 6)


def detachment(objects, outward_xy, *, wrap, world_matrices=None, tip_line=None):
    """Analyse where water leaves the edge meshes, with a smooth nose's share past the tip from wrap."""
    contours = drip_line.nosing_profile(objects, outward_xy, world_matrices=world_matrices, tip_line=tip_line,
                                        top_angles_deg=TOP_ANGLES_DEG)
    kinked = set(contours) == {0.0, 90.0} and np.array_equal(contours[0.0], contours[90.0])
    outward = np.asarray(outward_xy[:2], dtype=float)
    return Detachment(kind='kink' if kinked else 'smooth', contours=contours, tip=np.asarray(contours[0.0]),
                      shares=(1.0, 0.0, 0.0) if kinked else smooth_shares(wrap),
                      outward=outward / np.linalg.norm(outward))


def assign_regions(detach, count, rng):
    """Shuffle tip / belly / bottom labels over `count` sites in the detachment shares."""
    counts = np.rint(np.asarray(detach.shares) * count).astype(int)
    counts[0] += count - counts.sum()
    labels = np.repeat(REGIONS, counts)
    rng.shuffle(labels)
    return labels.tolist()


def lower_section(detach, tip_point):
    """The profile from the tip line down to the bottom edge, at the cross-section through tip_point."""
    lower = {angle: line for angle, line in detach.contours.items() if angle >= 0}
    return drip_line.profile_section(lower, tip_point)


def detachment_point(detach, tip_point, region, rng, tip_band_m):
    """A point on the profile for a site: near the tip line, on the belly, or on the bottom edge."""
    if detach.kind == 'kink':
        return np.asarray(tip_point, dtype=float), 0.0
    section = lower_section(detach, tip_point)
    total_m = drip_line.arc_lengths(section)[-1]
    band_m = min(tip_band_m, total_m)
    offset_m = {'tip': lambda: rng.uniform(0, band_m), 'belly': lambda: rng.uniform(band_m, total_m),
                'bottom': lambda: total_m}[region]()
    return drip_line.sample_polyline(section, [offset_m])[0], float(offset_m)


def flow_path(detach, tip_point, point, backrun_m, step_m=0.0015):
    """The fall line a site's water takes: from backrun_m over the top, round the nose, to `point`.

    Sampled every step_m; still to be laid onto the actual surface (surface_trickles).
    """
    upper = {angle: line for angle, line in detach.contours.items() if angle < 0}
    lower = lower_section(detach, tip_point)
    if upper:
        over_top = drip_line.profile_section(dict(sorted(upper.items())), tip_point)
        inward = over_top[0, :2] - tip_point[:2]
        if np.linalg.norm(inward) < 1e-9:
            inward = -detach.outward
        start = over_top[0].copy()
        start[:2] += inward / np.linalg.norm(inward) * backrun_m
    else:
        # Kinked edge: the water runs down the outer face to the arris; start straight above it and let
        # surface_trickles lay the path onto the face.
        over_top = np.asarray([tip_point], dtype=float)
        start = tip_point + [0, 0, backrun_m]
    section = np.r_[[start], over_top, lower[1:]]
    lengths_m = drip_line.arc_lengths(section)
    projected = drip_line.sample_polyline(section, np.linspace(0, lengths_m[-1], 4 * len(section) + 50))
    end_m = drip_line.arc_lengths(projected)[np.argmin(np.linalg.norm(projected - point, axis=1))]
    samples_m = np.linspace(0, end_m, max(12, int(end_m / step_m) + 1))
    path = drip_line.sample_polyline(section, samples_m)
    path[-1] = point
    return path
