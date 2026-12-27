"""An uneven snow edge as a line of heights, and the measures that tell it from a drawn one (numpy only)."""
import numpy as np


def wander(along_m, scale_m, seed):
    """Smooth noise within -1..1 along a line, with bends about `scale_m` long.

    The values belong to the whole array: a slab of the line asked for by itself gets others, which leaves steps between slabs. Compute the line
    once and interpolate."""
    position = along_m / scale_m
    low = np.floor(position).astype(int)
    knots = np.random.default_rng(seed).uniform(-.8, .8, low.max() - low.min() + 4)       # the curve overshoots by 1/4
    index = low - low.min() + 1
    t = position - low
    before, start, end, after = (knots[index + offset] for offset in (-1, 0, 1, 2))
    # Catmull-Rom: no straight pieces and no corner at a knot.
    return .5 * (2 * start + (end - before) * t + (2 * before - 5 * start + 4 * end - after) * t ** 2
                 + (3 * start - before - 3 * end + after) * t ** 3)


def crest_m(along_m, tallest_m, calm_share=.5, downwind=1, seed=1):
    """Heights of snow teeth against a wall, up to `tallest_m`: groups of very different size between calm stretches.

    `downwind` is +1 when the wind blows towards the end of the line, -1 the other way: tails trail that way."""
    rng = np.random.default_rng(seed)
    height_m = np.zeros_like(along_m)
    start_m, end_m = along_m[0], along_m[-1]
    while start_m < end_m:
        group_m = rng.uniform(.10, .55)
        for _ in range(rng.integers(1, 6)):
            centre_m = start_m + rng.uniform(0, group_m)
            width_m = np.clip(rng.lognormal(np.log(.05), .6), .015, .22)
            size_m = tallest_m * (.12 + .88 * rng.random() ** 2.5)
            offset_m = (along_m - centre_m) * downwind
            reach_m = np.where(offset_m < 0, .3 * width_m, 1.4 * width_m)      # steep to windward, long to lee
            wedge = np.clip(1 - abs(offset_m) / reach_m, 0, 1) ** 1.7          # hollow flanks: neither tent nor dome
            height_m = np.maximum(height_m, size_m * wedge)
        start_m += group_m + group_m * calm_share / (1 - calm_share) * rng.uniform(.3, 1.7)
    # Calm stretches are a thin film that still wanders, so no piece of the line is ruled.
    film = .30 + .42 * wander(along_m, .19, seed + 3) + .075 * wander(along_m, .07, seed + 4)
    height_m += tallest_m * np.maximum(film, 0)
    ragged = 1 + .22 * wander(along_m, .021, seed + 1) + .12 * wander(along_m, .009, seed + 2)
    height_m *= ragged
    return height_m / (1 + (height_m / tallest_m) ** 6) ** (1 / 6)         # only teeth near the limit are held back


def roughness_bands(line, limits=(4, 15, 50, 200)):
    """RMS of an evenly sampled line in the wavelength bands between `limits`, in samples."""
    index = np.arange(len(line))
    residual = line - np.polyval(np.polyfit(index, line, 1), index)
    layers = []
    for wavelength in limits:
        sigma = wavelength / (2 * np.pi)
        radius = int(np.ceil(4 * sigma))
        kernel = np.exp(-.5 * (np.arange(-radius, radius + 1) / sigma) ** 2)
        layers.append(np.convolve(np.pad(residual, radius, mode="reflect"), kernel / kernel.sum(), "valid"))
    return np.sqrt(np.mean(np.diff(layers, axis=0) ** 2, axis=1))


def calm_share(line, window=13, limit=.4):
    """Share of windows whose RMS around their own slope stays below `limit`, in the unit of `line`."""
    views = np.lib.stride_tricks.sliding_window_view(line, window)
    x = np.arange(window) - (window - 1) / 2
    slope = views @ x / (x @ x)
    return float(np.mean(np.std(views - slope[:, None] * x, axis=1) < limit))


def longest_straight_run(line, tolerance=.5):
    """Most samples in a row that one straight line passes within `tolerance`."""
    low, high = np.full(len(line), -np.inf), np.full(len(line), np.inf)
    best = 1
    for end in range(1, len(line)):
        rise, span = line[end] - line[:end], end - np.arange(end)
        # A line fits a run when the slopes allowed by all its pairs still overlap.
        lower = np.maximum.accumulate(((rise - 2 * tolerance) / span)[::-1])[::-1]
        upper = np.minimum.accumulate(((rise + 2 * tolerance) / span)[::-1])[::-1]
        low[:end], high[:end] = np.maximum(low[:end], lower), np.minimum(high[:end], upper)
        best = max(best, end - int(np.argmax(np.append(low[:end] <= high[:end], True))) + 1)
    return best
