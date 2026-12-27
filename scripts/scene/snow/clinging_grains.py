"""Snow that clings to a jointed wall: clots of grains, densest at the windward arris and just above the joints.

Grains are rows of station, height, size (along, up, thick), lift off the wall, and 1 for the solid body of a larger clot."""
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Callable

import numpy as np

from .clinging_dials import covered, smooth_noise

CEILING = 9.                # highest density that is tried for, times the usual one


@dataclass(frozen=True)
class Front:
    """An upright wall in its own coordinates: s along it (to the right seen from outside), d outward, z up. `world(s, d, z)` -> points."""
    span_m: tuple                       # first and last station
    heights_m: tuple                    # bottom and top
    world: Callable
    bed_joints_m: tuple = ()            # heights of the level joints
    ledges_m: tuple = ()                # heights of projecting ledges: bare just under them
    windward: int = -1                  # -1: the wind comes over the first arris, 1: over the last one, 0: square on
    share: float = 1.                   # of the clinging snow, against a front in the wind; about .12 where the wind only passes along
    seed: int = field(default=0)        # another one for every front: equal seeds repeat the pattern


def flat_front(origin, along, width_m, heights_m, **more):
    """Front of a flat wall: `origin` (x, y) of its lower left end seen from outside, `along` a horizontal direction (x, y)."""
    origin, along = np.asarray(origin, float), np.asarray(along, float) / np.linalg.norm(along)
    outward = np.array([along[1], -along[0]])

    def world(s, d, z):
        s, d, z = np.broadcast_arrays(*(np.asarray(value, float) for value in (s, d, z)))
        return np.stack([*(origin[:, None] + along[:, None] * s.ravel() + outward[:, None] * d.ravel()), z.ravel()], -1).reshape(*s.shape, 3)
    return Front((0., width_m), heights_m, world, **more)


def texture(s, z, look, seed):
    """Uneven load of a front: stretches up and down, crumbled in small groups; about 1 where it is dense."""
    stretch = np.clip(.34 + 1.35 * smooth_noise(np.stack([z / look.stretch_m, s / 2.], 1), seed), .0, 1)
    groups = np.exp(.9 * smooth_noise(np.stack([s / .07, z / .09], 1), seed + 1) + .5 * smooth_noise(np.stack([s / .025, z / .03], 1), seed + 2))
    return (stretch * groups) ** look.contrast


@lru_cache(maxsize=None)
def usual_texture(look):
    """Mean of `texture` over many fronts: one measure for all, so some fronts stay nearly clean and others carry more."""
    rng = np.random.default_rng(1)
    return np.mean([texture(rng.uniform(0, .7, 4000), rng.uniform(-12, .5, 4000), look, seed).mean() for seed in range(1000, 1040)])


def loaded(front, s, z, look):
    """Density over a front, full at the windward arris and thinning across."""
    first, last = front.span_m
    away = {-1: s - first, 1: last - s, 0: 0. * s}[front.windward]
    return np.exp(-(np.clip(away, 0, None) / look.fade_m) ** 1.4) * texture(s, z, look, 40 + 10 * front.seed) * .55 / usual_texture(look)


def sheltered(front, z):
    """0..1: bare just under the projecting ledges, which keep the flakes off."""
    if not front.ledges_m:
        return np.ones(len(z))
    under = np.min([np.where(z < ledge, ledge - z, np.inf) for ledge in front.ledges_m], axis=0)
    return np.clip(under / .12, .15, 1)


def anchored(front, z, look):
    """Snow finds its hold on the bed joints: densest just above one, thin on the open middle of a unit; about 1 on average."""
    if len(front.bed_joints_m) < 2:
        return np.ones(len(z))
    lines = np.sort(front.bed_joints_m)
    above = z - lines[np.clip(np.searchsorted(lines, z, side="right") - 1, 0, len(lines) - 1)]
    share = look.open_tile + (1 - look.open_tile) * np.exp(-(np.clip(above, 0, None) / look.anchor_m) ** 1.3)
    return share / (look.open_tile + (1 - look.open_tile) * min(.92 * look.anchor_m / np.diff(lines).mean(), 1))


def at_arrises(front, s):
    """Extra density in the centimetres along the arrises, where the air turns sharply and drops its flakes; more on the windward one."""
    first, last = (np.abs(s - end) for end in front.span_m)
    near, far = (first, last) if front.windward <= 0 else (last, first)
    return 1.6 * np.exp(-near / .014) + .5 * np.exp(-far / .010)


def grain_counts(count, look, rng):
    """Grains in each of `count` clots: most have one or two, a few have many."""
    power, most = look.clot_grains
    n = np.arange(1, most + 1)
    return rng.choice(n, count, p=n ** -power / (n ** -power).sum())


def grain_sizes(count, look, rng):
    median, spread = look.grain_m
    return np.clip(median * np.exp(spread * rng.normal(size=count)), *look.grain_range_m)


@lru_cache(maxsize=None)
def clot_area_m2(look):
    """Mean wall area that one clot covers; its grains overlap by about a third."""
    rng = np.random.default_rng(0)
    return grain_counts(20000, look, rng).mean() * np.mean(np.pi / 4 * grain_sizes(20000, look, rng) ** 2) * .7


def clusters(s, z, counts, look, rng, spread=(1., 1.35)):
    """Rows of the grains of clots around (s, z), and of the solid bodies of the larger ones. `spread`: reach along and up."""
    clot = np.repeat(np.arange(len(s)), counts)
    size = grain_sizes(len(clot), look, rng)
    reach = .42 * look.grain_m[0] * np.sqrt(counts[clot])
    away = rng.normal(size=(len(clot), 2)) * np.where(counts[clot] > 1, 1, 0)[:, None]
    lift = np.clip(1 - (away ** 2).sum(1) / 3, 0, 1) * reach * rng.uniform(.1, .5, len(clot))
    grains = np.stack([s[clot] + away[:, 0] * reach * spread[0], z[clot] + away[:, 1] * reach * spread[1], size * rng.uniform(.8, 1.5, len(clot)),
                       size * rng.uniform(.8, 1.5, len(clot)), size * rng.uniform(.5, .9, len(clot)), lift, 0 * lift], 1)
    large = counts >= look.solid_grains
    wide = 2 * .42 * look.grain_m[0] * np.sqrt(counts[large]) * rng.uniform(.75, 1.15, large.sum())
    bodies = np.stack([s[large], z[large], wide * min(spread[0], 1.5), wide * max(spread[1], .75) * rng.uniform(.8, 1.2, len(wide)),
                       wide * rng.uniform(.35, .6, len(wide)), 0 * wide, 0 * wide + 1], 1)
    return np.concatenate([grains, bodies])


def on_front(grains, front, low=None, high=None):
    """Only the grains that touch the front they belong to; a solid body must lie on it with most of its width."""
    s, z, inside = grains[:, 0], grains[:, 1], np.where(grains[:, 6] == 1, .4 * grains[:, 2], -.002)
    low, high = front.heights_m[0] if low is None else low, front.heights_m[1] if high is None else high
    return grains[(s > front.span_m[0] + inside) & (s < front.span_m[1] - inside) & (z > low + .004) & (z < high)]


def speckles(front, look, rng):
    """Grains over the face of a front."""
    (first, last), (low, high) = front.span_m, front.heights_m
    peak = -np.log(1 - covered(look.amount)) * look.speckles * front.share
    tries = rng.poisson(peak * CEILING / clot_area_m2(look) * (last - first) * (high - low))
    s, z = rng.uniform(first, last, tries), rng.uniform(low, high, tries)
    density = loaded(front, s, z, look) * (.6 + at_arrises(front, s)) * sheltered(front, z) * anchored(front, z, look)
    keep = rng.random(tries) * CEILING < density
    return on_front(clusters(s[keep], z[keep], grain_counts(int(keep.sum()), look, rng), look, rng), front)


def joint_clots(front, look, rng):
    """Clots that sit on the bed joints, drawn out along them: they come first and stay longest."""
    first, last = front.span_m
    found = [np.zeros((0, 7))]
    for line in front.bed_joints_m:
        if not front.heights_m[0] < line < front.heights_m[1]:
            continue
        tries = rng.poisson(110 * look.amount * look.joints * front.share ** .5 * (last - first))
        s = rng.uniform(first, last, tries)
        s = s[rng.random(tries) < .10 + loaded(front, s, np.full(tries, line), look)]
        found.append(on_front(clusters(s, np.full(len(s), line + .002), 4 + 2 * grain_counts(len(s), look, rng), look, rng, (2.6, .45)), front, line - .05, line + .05))
    return np.concatenate(found)


def crumbs_under_cap(front, edge_m, stations, cap_m, look, rng, projection_m=0.):
    """Crumbs of a cap on the ledge or roof edge at height `edge_m`: on the edge, where the cap bulges over it, and stuck in the first centimetres
    below. `cap_m`: depth of the snow behind the edge at each of `stations`; `projection_m`: how far the edge stands out."""
    tries = rng.poisson(620 * look.amount * look.crumbs * (stations[-1] - stations[0]))
    s = rng.uniform(stations[0], stations[-1], tries)
    groups = .12 + 1.9 * smooth_noise(np.stack([s / .24, s * 0 + edge_m], 1), 77 + front.seed)
    stays = rng.random(tries) < np.clip(groups, .10, 1) * np.clip(np.interp(s, stations, cap_m) / .10, 0, 1)
    s, groups = s[stays], groups[stays]
    hangs = rng.random(len(s)) < .50                                        # on the edge, joined to the cap
    below = np.where(hangs, rng.uniform(-.032, -.002, len(s)), rng.exponential(.026, len(s)))
    deep = np.clip(np.interp(s, stations, cap_m) / .15, .1, 1)              # a thin cap has no large lumps to lose
    counts = 1 + (np.where(hangs, 9 * deep, 3) * grain_counts(len(s), look, rng) * np.exp(-np.abs(below) / .05)).astype(int)
    counts = np.minimum(counts, (700 * deep ** 2).astype(int) + 3)
    counts = np.where(groups < .10, np.minimum(counts, 12), counts)         # between the dense groups only small ones
    grains = clusters(s, edge_m - .004 - below, counts, look, rng)
    grains[:, 5] += np.where(grains[:, 1] > edge_m, projection_m, 0)
    return on_front(grains, front, edge_m - .55, edge_m + .045)


def placed(front, grains, rng):
    """(places in the world, turns as Euler angles, sizes, solid) of grains on a front, for snow_grains.add_clinging_snow."""
    s, z, lift = grains[:, 0], grains[:, 1], grains[:, 5]
    on_wall = front.world(s, 0 * s, z)
    normal = front.world(s, 0 * s + .001, z) - on_wall
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    up = np.tile([0., 0., 1.], (len(s), 1))
    spin = np.where(grains[:, 6] == 1, rng.normal(0, .3, len(s)), rng.uniform(0, 2 * np.pi, len(s)))[:, None]
    along = np.cross(up, normal)
    x, y = np.cos(spin) * along + np.sin(spin) * up, np.cos(spin) * up - np.sin(spin) * along
    turns = np.stack([np.arctan2(y[:, 2], normal[:, 2]), -np.arcsin(np.clip(x[:, 2], -1, 1)), np.arctan2(x[:, 1], x[:, 0])], 1)
    return on_wall + lift[:, None] * normal, turns, grains[:, 2:5], grains[:, 6] == 1


def clinging_grains(fronts, look, seed=5, crumbs=()):
    """All clinging snow of the `fronts`, placed: (places, turns, sizes, solid). `crumbs`: (front, edge_m, stations, cap_m, projection_m) of
    every loaded edge."""
    rng = np.random.default_rng(seed)
    parts = [placed(front, np.concatenate([speckles(front, look, rng), joint_clots(front, look, rng)]), rng) for front in fronts]
    parts += [placed(front, crumbs_under_cap(front, edge_m, stations, cap_m, look, rng, projection_m), rng) for front, edge_m, stations, cap_m, projection_m in crumbs]
    parts.append((np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0, bool)))
    return tuple(np.concatenate(rows) for rows in zip(*parts))
