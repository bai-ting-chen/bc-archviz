"""Cracks of one glazed panel as lines with changing width and flakes, in panel coordinates (a across, b up, metres; numpy only).

`broken(kind, size, rng)` is the way in.

Rules: a hairline that opens at intervals into slim flakes, most at edges and junctions; gentle bows with a few kinks; no shape twice."""
from dataclasses import dataclass, field

import numpy as np

BEYOND_EDGE_M = .003        # lines start and end outside the panel, so that they cut it clean
SPACING_M = .002            # points along a line


@dataclass
class Crack:
    """A line with the opening and the flaked strip on either side at every point."""
    line: np.ndarray        # (n, 2)
    opening_m: np.ndarray
    flake_m: np.ndarray     # (n, 2), left and right of the walking direction


@dataclass
class Damage:
    """All that happened to one panel."""
    cracks: list = field(default_factory=list)
    crushed: list = field(default_factory=list)         # outlines (n, 2) where glaze and some clay are gone
    holes: list = field(default_factory=list)           # outlines (n, 2) of splinters that are gone through the whole thickness
    lost_at: list = field(default_factory=list)         # points whose piece has fallen off


def wander(length_m, wave_m, rng, count):
    """Smooth random values, sigma about 1, that change over `wave_m`."""
    knots = max(int(np.ceil(length_m / wave_m)) + 3, 4)
    places = (np.arange(knots) - rng.random()) * wave_m
    return np.interp(np.linspace(0, length_m, count), places, rng.normal(0, 1, knots))


def bowed_line(start, end, rng, bow=.05):
    """From start to end with one soft bow, a few kinks and fine roughness."""
    start, end = np.asarray(start, float), np.asarray(end, float)
    length = np.linalg.norm(end - start)
    count = max(int(length / SPACING_M), 6)
    t = np.linspace(0, 1, count)
    across = np.array([start[1] - end[1], end[0] - start[0]]) / length
    ends_fixed = np.minimum(1, np.minimum(t, 1 - t) * length / .012)
    offset = rng.normal(0, bow) * length * np.sin(np.pi * t ** np.exp(rng.normal(0, .35)))
    offset += ends_fixed * (.0022 * wander(length, .045, rng, count) + .0005 * wander(length, .010, rng, count) + .00022 * wander(length, .003, rng, count))
    return start + t[:, None] * (end - start) + offset[:, None] * across


def flaked_strip(length_m, rng, count, busy_ends):
    """Width of the flaked strip along one side: nothing, then a slim flake, then nothing. `busy_ends`: (start, end) weights of flakes there."""
    along = np.linspace(0, length_m, count)
    strip = np.zeros(count)
    places = list(rng.uniform(0, length_m, rng.poisson(length_m / .16)))
    if rng.random() < busy_ends[0]:
        places.append(abs(rng.normal(0, .012)))
    if rng.random() < busy_ends[1]:
        places.append(length_m - abs(rng.normal(0, .012)))
    for place in places:
        reach = np.clip(rng.lognormal(np.log(.016), .55), .005, .06)
        widest = np.clip(reach * rng.uniform(.12, .34), .0012, .011)
        t = (along - place) / reach + .5
        inside = (t > 0) & (t < 1)
        rise, fall = 10 ** rng.uniform(-1.1, .1, 2)          # blunt to pointed ends
        shape = np.zeros(count)
        shape[inside] = t[inside] ** rise * (1 - t[inside]) ** fall
        if shape.max() > 0:
            scallops = np.clip(1 + .32 * wander(length_m, .009, rng, count) + .10 * wander(length_m, .003, rng, count), .35, 1.7)
            strip = np.maximum(strip, widest * shape / shape.max() * scallops)
    return strip


def crack_along(line, rng, busy_ends=(.8, .8), fades=False, widest_m=.0016):
    """Opening and flakes for a line. `fades`: the far end closes inside the panel."""
    count, length = len(line), np.linalg.norm(np.diff(line, axis=0), axis=1).sum()
    t = np.linspace(0, 1, count)
    opening = .00055 * np.exp(.35 * wander(length, .02, rng, count))
    wedge = t if rng.random() < .5 else 1 - t
    opening += rng.random() ** 1.5 * widest_m * wedge
    flakes = np.stack([flaked_strip(length, rng, count, np.array(busy_ends) * share) for share in rng.permutation([1., .35])], 1)
    if fades:
        closing = np.clip((1 - t) / .45, 0, 1)
        opening, flakes = opening * closing, flakes * np.clip((.75 - t) / .3, 0, 1)[:, None]
    return Crack(line, opening, flakes)


def splintered_outline(centre, radius_m, rng, corners=9):
    """An angular, uneven outline round a point."""
    around = np.sort((np.arange(corners) + rng.uniform(-.35, .35, corners)) * 2 * np.pi / corners) + rng.uniform(0, 2 * np.pi)
    return centre + (radius_m * np.exp(rng.normal(0, .30, corners)))[:, None] * np.stack([np.cos(around), np.sin(around)], 1)


def _until_edge(start, direction, size):
    """Where a ray leaves the panel, a little beyond its edge."""
    with np.errstate(divide="ignore"):
        ways = np.where(direction > 0, (size - start) / direction, np.where(direction < 0, -start / direction, np.inf))
    return start + direction * (ways.min() + BEYOND_EDGE_M)


def _across(size, rng):
    """One break the short way, sometimes with an arm, a second break or short starts from the joints."""
    width, height = size
    damage = Damage()
    level = rng.uniform(.14, .86) * height
    slope = np.tan(np.clip(rng.normal(0, .38), -.75, .75))
    levels = [level]
    second = level + rng.choice([-1, 1]) * rng.uniform(.07, .2)
    if rng.random() < .3 and .06 < second < height - .06:
        levels.append(second)
    for number, middle in enumerate(levels):
        rise = np.clip(slope + number * rng.normal(0, .3), -.9, .9) * width / 2
        ends = [(-BEYOND_EDGE_M, middle - rise), (width + BEYOND_EDGE_M, middle + rise)]
        line = bowed_line(*(ends if rng.random() < .5 else ends[::-1]), rng)
        damage.cracks.append(crack_along(line, rng))
    if rng.random() < .45:
        damage.cracks.append(_arm(damage.cracks[0].line, size, rng))
    for _ in range(rng.binomial(2, .22)):
        damage.cracks.append(_start_from_joint(size, rng))
    for _ in range(rng.binomial(2, .22)):           # chipped edge without a crack
        damage.crushed.append(splintered_outline(np.array([rng.integers(2) * width, rng.uniform(.03, .97) * height]), rng.uniform(.0035, .009), rng, 11))
    return damage


def _arm(line, size, rng):
    """A branch that leaves an existing line and reaches the edge or fades."""
    root = int(rng.uniform(.25, .75) * len(line))
    along = line[min(root + 4, len(line) - 1)] - line[max(root - 4, 0)]
    turn = rng.choice([-1, 1]) * rng.uniform(.9, 2.2)
    direction = np.array([np.cos(turn) * along[0] - np.sin(turn) * along[1], np.sin(turn) * along[0] + np.cos(turn) * along[1]])
    direction /= np.linalg.norm(direction)
    end, fades = _until_edge(line[root], direction, np.asarray(size)), False
    reach = np.linalg.norm(end - line[root])
    if reach > .16 or rng.random() < .35:
        end, fades = line[root] + direction * min(reach * .8, rng.uniform(.04, .13)), True
    return crack_along(bowed_line(line[root], end, rng, .08), rng, (.9, .6), fades)


def _start_from_joint(size, rng):
    """A short crack from a long edge that fades out, hardly more than its flake."""
    side = rng.integers(2)
    start = np.array([-BEYOND_EDGE_M if side == 0 else size[0] + BEYOND_EDGE_M, rng.uniform(.05, .95) * size[1]])
    end = start + np.array([(1 - 2 * side) * rng.uniform(.018, .06), rng.normal(0, .025)])
    return crack_along(bowed_line(start, end, rng), rng, (1., 0.), True, .0008)


def _corner(size, rng):
    """A corner broken off, fallen or still hanging, sometimes with a second crack through it."""
    width, height = size
    legs = np.array([rng.uniform(.28, .95) * width, min(.045 * np.exp(rng.uniform(0, 1.7)), .6 * height)])      # many small, a few of two hands
    at = np.array([rng.integers(2) * width, rng.integers(2) * height])
    inward = np.where(at == 0, 1, -1)
    ends = np.array([[at[0] + inward[0] * legs[0], at[1] - inward[1] * BEYOND_EDGE_M], [at[0] - inward[0] * BEYOND_EDGE_M, at[1] + inward[1] * legs[1]]])
    damage = Damage([crack_along(bowed_line(*ends[::rng.choice([-1, 1])], rng, .10), rng, (1., 1.))])
    if rng.random() < .55:
        damage.lost_at.append(at + inward * .004)
        line = damage.cracks[0].line
        for radius in rng.uniform(.004, .012, rng.integers(2, 5)):      # shallow bites in the edge that stays
            on_break = line[int(rng.uniform(.08, .92) * len(line))]
            towards_loss = (at - on_break) / np.linalg.norm(at - on_break)
            damage.holes.append(splintered_outline(on_break + .6 * radius * towards_loss, radius, rng, 12))
    if rng.random() < .4:
        damage.cracks.append(_arm(damage.cracks[0].line, size, rng))
    return damage


def _star(size, rng):
    """A blow: unequal arms from an off-centre point, here and there joined by a piece of a ring; the middle may be crushed."""
    size = np.asarray(size)
    centre = np.array([rng.uniform(.25, .75), rng.uniform(.15, .85)]) * size
    count = rng.integers(5, 9)
    angles = np.cumsum(rng.dirichlet(np.full(count, 3.))) * (2 * np.pi - .22 * count) + .22 * np.arange(count) + rng.uniform(0, 2 * np.pi)
    damage, lines = Damage(), []
    for angle in angles:
        direction = np.array([np.cos(angle), np.sin(angle)])
        end = _until_edge(centre, direction, size)
        reach = np.linalg.norm(end - centre)
        fades = reach > .17 or rng.random() < .25
        if fades:
            end = centre + direction * min(reach * .85, rng.uniform(.05, .17))
        lines.append(bowed_line(centre, end, rng, .06))
        damage.cracks.append(crack_along(lines[-1], rng, (.45, .5), fades))
    ring = rng.uniform(.025, .05)
    for number in rng.choice(count, rng.integers(1, 3), replace=False):
        line, following = lines[number], lines[(number + 1) % count]
        places = [int(np.clip(ring * rng.uniform(.75, 1.3) / SPACING_M, 3, len(points) - 2)) for points in (line, following)]
        damage.cracks.append(crack_along(bowed_line(line[places[0]], following[places[1]], rng, .05), rng, (.6, .6)))
    if rng.random() < .8:
        radius = rng.uniform(.009, .015)
        damage.crushed += [splintered_outline(centre + rng.normal(0, .45 * radius, 2), radius * share, rng, 13) for share in (1., .7)]
        damage.holes.append(splintered_outline(centre + rng.normal(0, .35 * radius, 2), .4 * radius, rng, 7))
    return damage


KINDS = {"across": _across, "corner": _corner, "star": _star}
DRAWN_FOR_M = .2            # short side of the tile whose sizes the numbers above describe


def broken(kind, size, rng):
    """Damage of one kind ("across", "corner", "star") for a tile of `size` (width, height). Drawn upright and turned for wide tiles, so that breaks
    run the short way; flakes, openings and distances follow the short side."""
    size = np.asarray(size, float)
    lying = size[0] > size[1]
    scale = min(size) / DRAWN_FOR_M
    damage = KINDS[kind]((size[::-1] if lying else size) / scale, rng)
    for crack in damage.cracks:
        crack.line, crack.opening_m, crack.flake_m = crack.line * scale, crack.opening_m * scale, crack.flake_m * scale
        if lying:
            crack.line, crack.flake_m = crack.line[:, ::-1], crack.flake_m[:, ::-1]
    for outlines in (damage.crushed, damage.holes, damage.lost_at):
        outlines[:] = [(outline[..., ::-1] if lying else outline) * scale for outline in outlines]
    return damage
