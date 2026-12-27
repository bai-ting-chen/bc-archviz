"""Snow that clings to upright bars: a wavy ridge on the windward edge of each, as one mesh."""
from dataclasses import dataclass

import numpy as np

from .clinging_dials import smooth_noise

RING_POINTS, RING_STEP_M = 18, .0025
LEAST_M = .0004                 # thinner than this the ridge has fallen off


@dataclass(frozen=True)
class Bar:
    """One bar of a railing or fence. `edge`: x, y of the middle of its windward edge; `into_wind`: horizontal direction (x, y) out of that edge."""
    edge: tuple
    into_wind: tuple
    foot_m: float                   # height of the pile at its foot, or of the bar's own foot
    top_m: float                    # underside of the rail
    station_m: float                # place along the railing: gusts load groups of neighbours
    share: float = 1.               # about .35 where the wind only passes along


def _strength(bar, look, rng, gust_seed):
    """Load of a bar: some groups of neighbours full, others bare."""
    gusts = smooth_noise(np.array([[bar.station_m / .34, bar.top_m]]), gust_seed)[0]
    uneven = np.clip((gusts + 1) / 2 - look.bare_bars + .12 * rng.normal(), 0, .5) / .32
    return (look.amount / .5) ** .5 * look.bars * bar.share * min(uneven, 1.35) if look.amount > 0 else 0.


def ridge(bar, look, seed, gust_seed=9):
    """Points and triangles of the snow on one bar, from the pile at its foot to just under the rail; None if the wind left it bare."""
    rng = np.random.default_rng(seed)
    strength = _strength(bar, look, rng, gust_seed)
    if strength <= .08:
        return None
    z = np.arange(bar.foot_m - .012, bar.top_m - look.bare_under_rail_m * rng.uniform(.6, 1.8), RING_STEP_M)
    if len(z) < 8:
        return None
    wave = lambda length, salt: smooth_noise(np.stack([z / length, z * 0 + seed], 1), salt)
    body = 1 + .38 * wave(.05, 1) + .22 * wave(.018, 2)
    to_top = np.clip((z[-1] - z) / .045, 0, 1) ** .6
    flare = np.exp(-np.clip(z - bar.foot_m, 0, None) / rng.uniform(.015, .055)) * rng.uniform(.15, 1.1) * to_top
    holds = np.clip((wave(.13, 3) + 1) / 2 - look.fallen_share / np.clip(strength, .2, .6) ** .5 * .75, -.2, .2) / .2      # where pieces fell out: below 0
    holds = np.clip(np.maximum(holds, 2 * flare), 0, 1) ** .5
    reach = look.ridge_reach_m * strength * body * to_top * holds + .020 * strength * flare
    wide = look.ridge_width_m * min(strength, 1.4) ** .5 * (1 + .20 * wave(.03, 4)) * to_top ** .5 * holds ** .5 + .024 * flare
    return _pieces(*_rings(bar, z, reach, wide, seed), (reach > LEAST_M) & (wide > LEAST_M))


def _rings(bar, z, reach, wide, seed):
    """World points (heights, points round, 3) of one uneven ring for each height, and the point (heights, 3) each ring is drawn round."""
    angle = np.linspace(0, 2 * np.pi, RING_POINTS, endpoint=False)
    grid_z, grid_angle = np.meshgrid(z, angle, indexing="ij")
    around = np.stack([grid_z.ravel() / .009, np.cos(grid_angle).ravel() * 1.6, np.sin(grid_angle).ravel() * 1.6 + seed], 1)
    knobs = 1 + .30 * smooth_noise(around, 5).reshape(grid_z.shape)
    across = np.cos(grid_angle) * wide[:, None] / 2 * knobs
    outward = np.where(np.sin(grid_angle) > 0, np.sin(grid_angle) * reach[:, None] * knobs, np.sin(grid_angle) * .004 * np.clip(reach / .003, 0, 1)[:, None])
    closed = np.clip((z - z[0]) / .03, .02, 1)[:, None] ** .5        # the ridge ends round inside the pile
    into = np.asarray(bar.into_wind, float) / np.linalg.norm(bar.into_wind)
    side = np.array([-into[1], into[0]])
    plan = np.asarray(bar.edge, float) + (across * closed)[..., None] * side + (outward * closed - .001)[..., None] * into
    middle = np.asarray(bar.edge, float) - .001 * into
    return np.concatenate([plan, grid_z[..., None]], -1), np.column_stack([np.tile(middle, (len(z), 1)), z])


def _pieces(rings, middles, there):
    """Points and outward triangles: one closed body for every run of rings that are `there`; between them a piece has fallen out."""
    edges = np.flatnonzero(np.diff(np.r_[0, there.astype(int), 0]))
    points, faces, count = [np.zeros((0, 3))], [np.zeros((0, 3), int)], 0
    for first, last in zip(edges[::2], edges[1::2]):
        if last - first < 3:
            continue
        body = rings[first:last]
        ends = middles[[first, last - 1]]                           # a point closes each end
        row, column = np.meshgrid(np.arange(len(body) - 1), np.arange(RING_POINTS), indexing="ij")
        after = (column + 1) % RING_POINTS
        a, b, c, d = (r * RING_POINTS + q for r, q in ((row, column), (row, after), (row + 1, after), (row + 1, column)))
        around, following = np.arange(RING_POINTS), (np.arange(RING_POINTS) + 1) % RING_POINTS
        low, high, top = body.size // 3, body.size // 3 + 1, (len(body) - 1) * RING_POINTS
        faces.append(count + np.concatenate([np.stack([a, c, b], -1).reshape(-1, 3), np.stack([a, d, c], -1).reshape(-1, 3),
                                             np.stack([around, following, 0 * around + low], -1), np.stack([top + around, 0 * around + high, top + following], -1)]))
        points += [body.reshape(-1, 3), ends]
        count += body.size // 3 + 2
    return np.concatenate(points), np.concatenate(faces)


def all_ridges(bars, look, seed=5, gust_seed=9):
    """Points and triangles of the snow on all `bars`; another `gust_seed` for every railing."""
    points, faces, count = [np.zeros((0, 3))], [np.zeros((0, 3), int)], 0
    for number, bar in enumerate(bars):
        made = ridge(bar, look, seed * 1000 + number, gust_seed)
        if made and len(made[1]):
            points.append(made[0])
            faces.append(made[1] + count)
            count += len(made[0])
    return np.concatenate(points), np.concatenate(faces)
