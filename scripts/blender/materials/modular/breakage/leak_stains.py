"""Dirt that grows out of the damage: water leaves every crack and hole, runs down the glaze, crosses the joints and leaves grime, lime and rust.

Each stained panel gets its own small map (channels grime, lime, rust), all packed in one image; panel coordinates as in crack_pattern (metres)."""
from dataclasses import dataclass

import bpy
import numpy as np

GRIME, LIME, RUST = 0, 1, 2
SAME_CORNER_M = .02
UPRIGHT = .95               # rise per length above which water runs down a panel instead of dripping off
GAP_PX = 8                  # clean strip between the maps: the cement patch reaches a joint's width beyond its panel


@dataclass(frozen=True)
class Leakage:
    """How much runs out of the damage and how far. `amount` 0 switches all of it off."""
    amount: float = 1.
    pixel_m: float = .0012
    dry_share: float = .4               # of the cracks: no water comes out
    streams_per_m: float = 30.          # along a wet crack, seen in plan
    reach_m: float = .10                # typical length of a run; a few go five times as far
    unevenness: float = .8              # spread of strength and length: few strong runs among many faint ones
    margin_m: float = .005              # grime drawn into the glaze beside a crack
    kinds: tuple = (.64, .20, .16)      # share of runs that leave grime, lime, rust


class Courses:
    """Finds the panel that water drips on when it leaves another one at its lower edge, also where the courses are staggered."""

    def __init__(self, panels):
        self.panels = panels
        self.upright = panels.v_axis[:, 2] / panels.height > UPRIGHT
        self.starts, self.along = panels.quads[:, 3], panels.quads[:, 2] - panels.quads[:, 3]        # upper edges

    def below(self, i, a):
        """(panel under the point `a` along the lower edge of panel i, the same point along that panel), or (-1, a)."""
        half = self.panels.fit.joint / 2
        point = self.panels.quads[i, 0] + self.panels.u_axis[i] * (a + half) / self.panels.width[i]
        length = np.linalg.norm(self.along, axis=1)
        share = np.einsum("ij,ij->i", point - self.starts, self.along) / length ** 2
        away = np.linalg.norm(self.starts + share[:, None] * self.along - point, axis=1)
        past = np.maximum(-share, share - 1) * length           # beyond the end of the edge: over an opening it drips off
        away[~self.upright | (np.arange(len(away)) == i) | (past > 1e-6)] = np.inf
        nearest = int(np.argmin(away))
        if away[nearest] > SAME_CORNER_M:
            return -1, a
        return nearest, share[nearest] * self.panels.width[nearest] - half


class StainMaps:
    """The maps of the stained panels, made when the first water reaches them."""

    def __init__(self, panels, leakage=Leakage(), seed=0):
        self.panels, self.leakage, self.seed = panels, leakage, seed
        self.courses, self.maps = Courses(panels), {}

    def map_of(self, i):
        if i not in self.maps:
            width, height = self.panels.face_size(i)
            self.maps[i] = np.zeros((int(np.ceil(height / self.leakage.pixel_m)), int(np.ceil(width / self.leakage.pixel_m)), 3), np.float32)
        return self.maps[i]

    def stain(self, i, damage):
        """All that the damage of panel i leaves on it and on the panels under it."""
        rng = np.random.default_rng([self.seed, i, 3])
        self._draw_margins(i, damage, rng)
        if not self.courses.upright[i]:
            return
        for source, strength in _sources(damage, self.leakage, rng):
            kind = rng.choice(3, p=self.leakage.kinds)
            self._run_down(i, source, strength, kind, rng)
            for _ in range(rng.poisson(1.6 * min(strength, 2.))):       # thinner threads beside a strong one
                self._run_down(i, source + [rng.normal(0, .005), 0], strength * rng.uniform(.15, .55), kind if rng.random() < .6 else GRIME, rng)

    def _draw_margins(self, i, damage, rng):
        """Beside the cracks: grime and rust that crept into the surface, widest round the flakes and below them, and here and there a crust of lime."""
        field, pixel, amount = self.map_of(i), self.leakage.pixel_m, self.leakage.amount
        for crack in damage.cracks:
            count, flake = len(crack.line), crack.flake_m.max(1)
            patchy, wide = (np.clip(.45 + .6 * _slow_noise(count, wave, rng), 0, 1) for wave in (9, 5))
            crusted = np.clip(_slow_noise(count, 14, rng) - .9, 0, 1) * (crack.opening_m > .0004)
            for number in range(0, count, 2):
                a, b = crack.line[number] / pixel
                radius = (flake[number] + self.leakage.margin_m * (.4 + 1.2 * wide[number])) / pixel
                _blot(field[..., GRIME if rng.random() < .75 else RUST], a, b - .4 * radius, radius, .55 * patchy[number] * amount)
                if crusted[number]:
                    _blot(field[..., LIME], a, b - 1.5, .0022 / pixel * (.6 + crusted[number]), 1.1 * crusted[number] * amount)
        for outline in damage.crushed + damage.holes:
            for a, b in outline / pixel:
                _blot(field[..., rng.choice([GRIME, RUST])], a, b - 2, rng.uniform(.003, .010) / pixel, rng.uniform(.15, .6) * amount)

    def _run_down(self, i, start, strength, kind, rng):
        """One thread of water on smooth glaze: nearly plumb, joins older tracks, its two edges waver each for itself, and it drips over the joint on
        to the next panel. Lime dries with a brown edge; a strong leak also spreads a wide thin film of grime."""
        pixel = self.leakage.pixel_m
        whole = left = self.leakage.reach_m * strength ** .5 * rng.lognormal(0, self.leakage.unevenness)
        half_width = np.clip(.0015 * strength ** .5 * rng.lognormal(0, .4), .0008, .005)
        layers = [(kind, 1., .75)]              # deposit, times wider than the run, strength
        if kind == LIME:
            layers.append((RUST, 1.9, .28))
        if strength > 1.1:
            layers.append((GRIME, 7., .08))
        steps = int(whole / pixel) + 2
        edges = [np.exp(.28 * _slow_noise(steps, 45, rng) + .13 * _slow_noise(steps, 9, rng) + .07 * _slow_noise(steps, 2, rng)) for _ in range(2)]
        present = np.clip(.85 + .32 * _slow_noise(steps, 60, rng) + .14 * _slow_noise(steps, 11, rng), .1, 1.2)
        a, b = start
        drift = 0.
        while left > 0 and i >= 0:
            field = self.map_of(i)
            width, height = self.panels.face_size(i)
            while b > 0 and left > 0:
                step = int((whole - left) / pixel)
                drift = .90 * drift + rng.normal(0, .00003)
                a = np.clip(a + drift + self._pull(field, a, b, kind), 0, width)
                fade = min(1., left / whole * 1.8) * present[step]
                spread = min(1., (whole - left) / .035)
                for layer, wider, share in layers:
                    wider = 1 + (wider - 1) * spread            # films and margins widen on the way down
                    _streak(field[..., layer], a / pixel, b / pixel, wider * half_width / pixel * edges[0][step], wider * half_width / pixel * edges[1][step], share * min(strength, 2.) * fade * self.leakage.amount)
                b -= pixel
                left -= pixel
            if left <= 0 or rng.random() < .25:        # a quarter of the water runs away inside the joint
                return
            (i, a), left = self.courses.below(i, a), left * rng.uniform(.5, 1.)
            if i >= 0:
                a = np.clip(a + rng.normal(0, .004), 0, self.panels.face_size(i)[0])
                b = self.panels.face_size(i)[1]

    def _pull(self, field, a, b, kind):
        """Towards a track that is already wet, a few millimetres to either side."""
        pixel = self.leakage.pixel_m
        row, column, reach = int(min(b / pixel, len(field) - 1)), int(a / pixel), 4
        near = field[row, max(column - reach, 0):column + reach + 1, kind]
        return .06 * (near @ (np.arange(len(near)) + max(column - reach, 0) + .5 - a / pixel)) * pixel / (near.sum() + 1.)

    def packed(self):
        """All maps in one image (rows from below, 4 channels) and for each stained panel its place: (left, lower, width, height) as shares."""
        names = sorted(self.maps, key=lambda i: -len(self.maps[i]))
        side = int(np.sqrt(sum((len(self.maps[i]) + GAP_PX) * (self.maps[i].shape[1] + GAP_PX) for i in names)) * 1.15) + 256
        side = max([side] + [self.maps[i].shape[1] + 2 * GAP_PX for i in names])
        corners, x, y, shelf = {}, GAP_PX, GAP_PX, 0
        for i in names:
            rows, columns, _ = self.maps[i].shape
            if x + columns + GAP_PX > side:
                x, y, shelf = GAP_PX, y + shelf + GAP_PX, 0
            corners[i], shelf = (x, y), max(shelf, rows)
            x += columns + GAP_PX
        image = np.zeros((y + shelf + GAP_PX, side, 4), np.float32)
        image[..., 3] = 1
        places = {}
        for i, (x, y) in corners.items():
            rows, columns, _ = self.maps[i].shape
            image[y:y + rows, x:x + columns, :3] = 1 - np.exp(-self.maps[i])         # layers of dirt add up but never pass 1
            size = np.array(self.panels.face_size(i)) / self.leakage.pixel_m
            places[i] = np.array([x, y, *size]) / np.tile([image.shape[1], image.shape[0]], 2)
        return image, places


def stain_image(panels, damages, leakage=Leakage(), seed=0):
    """Image of all stains from `damages` (panel number -> Damage); tells the panels where they lie in it."""
    stains = StainMaps(panels, leakage, seed)
    for i, damage in damages.items():
        stains.stain(i, damage)
    pixels, places = stains.packed()
    panels.stain_place[:] = 0
    for i, place in places.items():
        panels.stain_place[i] = place
    image = bpy.data.images.new("leak-stains", pixels.shape[1], pixels.shape[0], alpha=False)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    return image


def _sources(damage, leakage, rng):
    """Places where water comes out, with their strength: more from wide openings, most from holes and fallen corners."""
    for crack in damage.cracks:
        if rng.random() < leakage.dry_share:
            continue
        steps = np.abs(np.gradient(crack.line[:, 0]))
        weight = .35 + np.clip(crack.opening_m / .0016, 0, 1) + np.clip(crack.flake_m.max(1) / .006, 0, 1)
        expected = leakage.streams_per_m * steps.sum()
        for number in rng.choice(len(crack.line), rng.poisson(expected), p=(steps * weight + 1e-9) / (steps * weight + 1e-9).sum()):
            yield crack.line[number], .45 * weight[number] * rng.lognormal(0, leakage.unevenness)
    for _ in damage.lost_at:
        line = damage.cracks[0].line                    # the break that let the piece go
        for part in rng.random(rng.poisson(7)):
            yield line[int(part * len(line))], 1.3 * rng.lognormal(0, leakage.unevenness)
    for outline in damage.holes + damage.crushed:
        low = outline[outline[:, 1] < outline[:, 1].mean()]
        for _ in range(rng.poisson(5)):
            yield low[rng.integers(len(low))], rng.lognormal(0, leakage.unevenness)


def _slow_noise(count, wave, rng):
    knots = rng.normal(0, 1, count // wave + 3)
    return np.interp(np.arange(count) / wave, np.arange(len(knots)), knots)


def _streak(layer, column, row, left_px, right_px, strength):
    """One row of a run: even inside, with a darker rim where the water dried last, and short soft sides."""
    row = int(row)
    if 0 <= row < len(layer):
        first, last = max(int(column - 2.2 * left_px), 0), min(int(column + 2.2 * right_px) + 2, layer.shape[1])
        offset = np.arange(first, last) + .5 - column
        across = np.where(offset < 0, -offset / left_px, offset / right_px)
        layer[row, first:last] += strength * (.6 * np.exp(-(across / 1.1) ** 4) + .4 * np.exp(-((across - .95) / .35) ** 2))


def _blot(layer, column, row, radius, strength):
    """A soft round spot; does not add up beyond its own strength."""
    reach = int(2.5 * radius) + 1
    rows = slice(max(int(row) - reach, 0), max(int(row) + reach + 1, 0))
    columns = slice(max(int(column) - reach, 0), max(int(column) + reach + 1, 0))
    part = layer[rows, columns]
    if part.size:
        y, x = np.arange(rows.start, rows.start + part.shape[0]) + .5 - row, np.arange(columns.start, columns.start + part.shape[1]) + .5 - column
        np.maximum(part, strength * np.exp(-(y[:, None] ** 2 + x ** 2) / radius ** 2), out=part)
