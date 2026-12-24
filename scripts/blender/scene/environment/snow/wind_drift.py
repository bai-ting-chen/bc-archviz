"""Wind moves loose snow over a height grid: it is lifted, hops downwind, and settles in shelter (saltation).

The grid lies along the wind and repeats at its borders: make it a few metres larger than the site and use the
inside only. Method: Rescal-snow (Kochanski 2019), Benes and Roa 2004."""
from dataclasses import dataclass

import numpy as np

HOPS = 9                # after so many hops the rest of a gust's snow lies down
CARRIED_OVER = .5       # share of the snow meeting an obstacle that passes over it
FLANK_M = .35           # reach of the faster flow beside an obstacle
SLOPE_GAIN = .45        # speed gained per metre of rise into the wind, lost behind a crest


@dataclass(frozen=True)
class Wind:
    """One wind for the whole scene, the same that frosts the trees."""
    toward_deg: float               # plan direction the snow travels to, counterclockwise from +X
    strength: float = .6            # 0 still, .35 quiet, .6 clear marks, 1 rough
    gusts: int = 14                 # passes over the site
    gust_spread_deg: float = 14.    # each gust turns by up to this
    seed: int = 1


@dataclass(frozen=True)
class LooseSnow:
    """The mobile layer on top of the bed."""
    depth_m: float = .14            # snow that can move, a number or an array on the grid: never more than lies there
    repose_deg: float = 38.         # steeper than this it slides; about 50 for packed snow on a roof
    lift_m: float = .012            # most that one gust lifts, at strength 1
    hop_m: tuple = (.14, .265)      # shortest and longest hop


def blur(field, passes):
    """`passes` rounds of a 1-2-1 filter in both directions, on a repeating grid."""
    response = [np.cos(np.pi * frequency(size)) ** (2 * passes) for size, frequency in
                zip(field.shape, (np.fft.fftfreq, np.fft.rfftfreq))]
    return np.fft.irfft2(np.fft.rfft2(field) * response[0][:, None] * response[1], field.shape)


def shift(field, steps, tangent):
    """Move a grid `steps` cells downwind, turned sideways by `tangent`."""
    return np.roll(field, (steps, round(steps * tangent)), (0, 1))


def _smooth(value):
    value = np.clip(value, 0, 1)
    return value * value * (3 - 2 * value)


class DriftGrid:
    """Grid over a site: `x`, `y` are the world positions of its cells, axis 0 runs downwind.

    Masks have the grid's shape. `solid`: house, trunk; takes no snow, part of the snow that meets it passes over.
    `air`: beyond a roof's edge; snow that gets there is gone."""

    @classmethod
    def over(cls, wind, left_m, front_m, right_m, back_m, margin_m=3., pitch_m=.04):
        """Grid that holds a world rectangle and a margin for every wind direction."""
        half_size_m = np.hypot(right_m - left_m, back_m - front_m) / 2 + margin_m
        return cls(wind, ((left_m + right_m) / 2, (front_m + back_m) / 2), half_size_m, pitch_m)

    def __init__(self, wind, centre_m, half_size_m, pitch_m=.04):
        self.wind, self.pitch_m, self.half_size_m = wind, pitch_m, half_size_m
        self.centre_m = np.asarray(centre_m, float)
        angle = np.deg2rad(wind.toward_deg)
        self.east, self.north = np.cos(angle), np.sin(angle)
        axis = np.arange(-half_size_m, half_size_m, pitch_m)
        along, across = np.meshgrid(axis, axis, indexing="ij")
        self.x = self.centre_m[0] + self.east * along - self.north * across
        self.y = self.centre_m[1] + self.north * along + self.east * across

    def read(self, field, x, y):
        """Bilinear value of a grid at world positions inside the grid."""
        dx, dy = x - self.centre_m[0], y - self.centre_m[1]
        last = len(field) - 1
        cells = [(distance + self.half_size_m) / self.pitch_m
                 for distance in (self.east * dx + self.north * dy, self.east * dy - self.north * dx)]
        assert all((cell > -1e-6).all() and (cell < last + 1e-6).all() for cell in cells), "position outside the grid"
        cells = [np.clip(cell, 0, last) for cell in cells]
        i, j = (np.minimum(cell.astype(int), last - 1) for cell in cells)
        u, v = cells[0] - i, cells[1] - j
        return ((1 - u) * ((1 - v) * field[i, j] + v * field[i, j + 1])
                + u * ((1 - v) * field[i + 1, j] + v * field[i + 1, j + 1]))

    def wind_speed(self, bed_m, solid, air, wake_m):
        """Relative speed: slower in the lee of `solid` and behind crests, faster past flanks and up slopes."""
        tangents = self._gust_tangents()[::3]
        wake = np.zeros_like(self.x)
        for tangent in tangents:
            shadow = np.zeros_like(self.x)
            for step in range(1, round(wake_m / self.pitch_m), 3):
                shadow = np.maximum(shadow, shift(solid, step, tangent) * (1 - step * self.pitch_m / wake_m))
            wake += shadow / len(tangents)
        # The gradient beside a long wall is 1 after this scaling; a thin trunk gives less, whatever else stands there.
        softened = blur(solid.astype(float), round(2 * (FLANK_M / self.pitch_m) ** 2))
        flank = abs(np.gradient(softened, self.pitch_m, axis=1)) * FLANK_M * np.sqrt(2 * np.pi)
        reach = max(1, round(.3 / self.pitch_m))
        known = ~(air | solid)
        rise = (bed_m - shift(bed_m, reach, 0)) / (reach * self.pitch_m) * (known & shift(known, reach, 0))
        return 1 - .5 * blur(wake, 10) + .55 * np.minimum(flank, 1) + SLOPE_GAIN * np.clip(rise, -.8, .8)

    def transport(self, bed_m, solid, snow=LooseSnow(), air=None, wake_m=4.):
        """Change of snow height in metres after all gusts; nowhere below -`snow.depth_m`. `bed_m` is the surface under the snow."""
        rng = np.random.default_rng(self.wind.seed)
        air = np.zeros_like(solid) if air is None else air
        open_cells = ~(solid | air)
        bed_m = np.broadcast_to(np.asarray(bed_m, float), solid.shape)
        speed = self.wind_speed(bed_m, solid, air, wake_m)
        crust = .66 + .25 * self._patches(rng, .088) + .17 * self._patches(rng, .045) + .08 * self._patches(rng, .248)
        depth_m = np.where(open_cells, snow.depth_m, 0.)
        start_m = depth_m.copy()
        for tangent in self._gust_tangents():
            hop = max(1, round(rng.uniform(*snow.hop_m) / self.pitch_m))
            fetch = range(0, 6 * hop, max(1, hop // 2))      # crust breaks in runs along the wind
            hold = sum(shift(crust, step, tangent) for step in fetch) / len(fetch)
            climb = (depth_m - shift(depth_m, hop, tangent)) / (hop * self.pitch_m)
            shear = speed + .48 * climb
            lifted_m = np.clip(shear - hold, 0, 1) * snow.lift_m * self.wind.strength * open_cells
            lifted_m = np.minimum(depth_m * .29, lifted_m)
            capture = np.clip(.32 + .65 * (1 - shear) + .38 * (hold - .66), .12, .93)
            depth_m += self._settle(lifted_m, capture, solid, air, hop, tangent) - lifted_m
            self._slide(depth_m, bed_m, snow.repose_deg, open_cells)
        return depth_m - start_m

    def broken_runs(self, change_m, covered, snow=LooseSnow(), calm_share=.5, run_m=1.):
        """Picture step: raw transport becomes long drifts that end and merge, with `calm_share` of the site left smooth.

        It redraws the marks, so the amount of snow is no longer kept. `covered` marks the cells that carry snow;
        elsewhere the result is 0, and nowhere is it below -`snow.depth_m`."""
        length = max(1, round(run_m / self.pitch_m / 2))
        runs_m = change_m
        for _ in range(3):
            runs_m = sum(np.roll(runs_m, step, 0) for step in range(-length, length + 1)) / (2 * length + 1)
        # Two copies pushed apart sideways and mixed by broad pressure: lines fork instead of running parallel.
        pressure = blur(change_m, round(2 * (.4 / self.pitch_m) ** 2))
        pressure /= max(pressure.std(), 1e-9)
        near, far = (np.roll(runs_m, offset, (0, 1)) for offset in ((0, 2), (6, -3)))
        weight = _smooth(.5 + .6 * pressure)
        activity = blur(abs(change_m), round(2 * (.5 / self.pitch_m) ** 2))
        threshold = np.quantile(activity[covered], calm_share)
        moving = _smooth((activity - threshold) / max(np.quantile(activity[covered], .95) - threshold, 1e-9))
        mixed_m = moving * (weight * near + (1 - weight) * far) * covered
        mixed_m *= change_m[covered].std() / max(mixed_m[covered].std(), 1e-9)      # smearing flattens; give the relief back
        limit_m = np.maximum(.9 * snow.depth_m, 1e-9)
        return np.where(mixed_m < 0, -limit_m * np.tanh(-mixed_m / limit_m), mixed_m)

    def under_walls(self, change_m, covered):
        """The change continued a little way under walls and eaves, so a surface read beside them has no step."""
        weight = blur(covered.astype(float), 12)
        return np.where(covered, change_m, blur(change_m * covered, 12) / np.maximum(weight, 1e-6) * (weight > 1e-3))

    def _gust_tangents(self):
        spread = self.wind.gust_spread_deg
        return np.tan(np.deg2rad(np.random.default_rng(self.wind.seed).uniform(-spread, spread, self.wind.gusts)))

    def _patches(self, rng, radius_m):
        patches = blur(rng.standard_normal(self.x.shape), max(1, round(2 * (radius_m / self.pitch_m) ** 2)))
        return patches / patches.std()

    def _settle(self, airborne_m, capture, solid, air, hop, tangent):
        """Each hop drops the capture share. At an obstacle part falls in front, the rest passes over it into the lee."""
        settled_m = np.zeros_like(airborne_m)
        landing = ~(solid | air)
        # The whole path of the hop counts, or a trunk thinner than a hop would be jumped.
        arriving = np.logical_or.reduce([shift(solid, -step, tangent) for step in range(1, hop + 1)]) & ~solid
        capture = capture * landing
        for number in range(1, len(airborne_m)):
            fallen_m = airborne_m * (arriving & landing) * (1 - CARRIED_OVER)
            settled_m += fallen_m
            airborne_m = shift(airborne_m - fallen_m, hop, tangent) * ~air
            caught_m = airborne_m * (capture if number < HOPS else landing)
            settled_m += caught_m
            airborne_m = airborne_m - caught_m
            if number >= HOPS and not airborne_m.any():
                break
        return settled_m

    def _slide(self, depth_m, bed_m, repose_deg, open_cells):
        """Loose snow slips down the true slope where that is above the angle of repose, in place."""
        limit = np.tan(np.deg2rad(repose_deg))
        for _ in range(4):
            surface_m = bed_m + depth_m
            slopes = []
            for axis in (0, 1):
                near = open_cells & np.roll(open_cells, 1, axis)
                slopes.append(np.where(near, (surface_m - np.roll(surface_m, 1, axis)) / self.pitch_m, 0.))
            flows = []
            for axis in (0, 1):
                # Slope across this cell border, averaged from the four borders around it, so the grid's turn does not matter.
                other = slopes[1 - axis] + np.roll(slopes[1 - axis], -1, 1 - axis)
                other = (other + np.roll(other, 1, axis)) / 4
                steepness = np.hypot(slopes[axis], other)
                excess = np.maximum(steepness - limit, 0) / np.maximum(steepness, 1e-9)
                flow_m = .19 * slopes[axis] * self.pitch_m * excess
                flows.append(np.clip(flow_m, -.24 * np.roll(depth_m, 1, axis), .24 * depth_m))
            for axis, flow_m in enumerate(flows):
                depth_m += np.roll(flow_m, -1, axis) - flow_m
