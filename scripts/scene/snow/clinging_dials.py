"""The dials of the snow that clings to walls and bars, and the noise that makes it uneven."""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Clinging:
    amount: float = .5              # the main dial: 0 bare, .25 sparse, .5 medium, .85 heavy
    bars: float = 1.                # factors on it, one for each element
    speckles: float = 1.
    joints: float = 1.
    crumbs: float = 1.
    solid_grains: int = 16          # a clot of so many grains has a solid body, with the loose ones around it
    open_tile: float = .14          # density on the open middle of a unit, against just above a joint
    anchor_m: float = .11           # height above a joint to which its hold reaches
    contrast: float = 2.4           # above 1: denser groups and cleaner wall between them, at the same mean
    fade_m: float = .32             # over which the speckles thin out from the windward arris
    stretch_m: float = 1.2          # height of loaded and bare stretches
    grain_m: tuple = (.0036, .45)   # median width of a grain and its spread (lognormal); clots are ragged clusters of grains
    grain_range_m: tuple = (.0015, .010)
    clot_grains: tuple = (1.42, 260)    # clots of n grains are n to the power of minus the first as frequent, up to the second
    bare_bars: float = .31          # share of the bars, in groups of neighbours, that the wind left clean
    ridge_reach_m: float = .013     # how far a bar's ridge stands out, at medium
    ridge_width_m: float = .010
    bare_under_rail_m: float = .014
    fallen_share: float = .40       # of a ridge's length, at medium


def smooth_noise(points, seed):
    """-1..1, smooth, about one swing per unit; `points` (n, dimensions). The same place always gives the same value."""
    low = np.floor(points).astype(np.int64)
    part = points - low
    part = part * part * (3 - 2 * part)
    total = np.zeros(len(points))
    for corner in np.ndindex(*(2,) * points.shape[1]):
        key = np.full(len(points), seed, np.uint64)
        for axis, step in enumerate(corner):
            key = (key ^ (low[:, axis] + step + 100000).astype(np.uint64)) * np.uint64(0x9E3779B97F4A7C15)
            key ^= key >> np.uint64(31)
        value = (key >> np.uint64(40)).astype(float) / (1 << 24) * 2 - 1
        total += value * np.prod([part[:, axis] if step else 1 - part[:, axis] for axis, step in enumerate(corner)], axis=0)
    return total


def covered(amount):
    """Share of the wall that speckles cover where they are densest."""
    return float(np.clip(1.15 * amount ** 1.35, 0, .94))
