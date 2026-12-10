"""Dropwise condensation on a vertical surface: one model that grows the drop field and the streams.

Runs on numpy alone (host python or Blender's). The rules, with their sources in
references/effects/condensation.md:
  1. New drops of the smallest radius appear at random points every step (re-nucleation on bare surface).
  2. Every drop's contact radius grows by a fixed amount per step (constant flux on its footprint), more on
     the colder patches of the surface.
  3. Drops whose footprints overlap merge: volume is kept, the new drop sits at the centre of mass. Its
     footprint is not a circle at first: the contact line is pinned, so it keeps the spread of the drops it
     came from (elongation and long axis), and rounds off as it grows.
  4. A drop wider than the slide radius of its spot slides straight down, swallows every drop it touches
     (which also pushes it sideways, to the new centre of mass), sheds what it cannot hold, leaves a swept
     track with a few beads in it, and stops when it has shrunk below the stop radius or reaches the bottom.
  5. The swept track is bare again, so rule 1 refills it with a younger, finer generation of drops.

On a ceiling (params.hanging) rule 4 is replaced: a drop wider than the slide radius falls off, leaves a small
drop behind, and the fall is recorded; there are no tracks.

Coordinates: x along the surface, y up, both in metres from the lower left corner of the surface.
"""
import json
import math
from dataclasses import asdict, dataclass, field

import numpy as np


@dataclass
class CondensationParams:
    """One surface. Lengths in metres, angles in degrees, time in steps."""
    width_m: float = 0.30
    height_m: float = 0.45
    seed: int = 1
    steps: int = 400                           # longest run; the run ends earlier once streams_per_m is reached
    streams_per_m: float = 36.0                # swept tracks per metre of width at the end: the look's main control
    hanging: bool = False                      # a ceiling: drops fall off at the slide radius instead of sliding
    falls_per_m2: float = 1.5                  # on a ceiling the run ends at this many fallen drops per square metre
    left_behind_radius_share: float = 0.35     # contact radius of the drop a fallen drop leaves, as a share of its own
    contact_angle_deg: float = 60.0            # handled window glass 40-90, acrylic wall paint about 50
    smallest_radius_m: float = 0.00015         # smallest drop kept as a drop; finer ones are the fog (aggregate)
    growth_per_step_m: float = 0.00001         # contact-radius growth of a drop per step, on average
    growth_unevenness: float = 0.35            # log spread of the growth rate over the surface (colder and warmer patches)
    growth_patch_m: float = 0.08               # size of those patches
    growth_fall_to_bottom: float = 0.0         # log drop of the growth rate from the top edge to the bottom (humid air
                                               # gathers under a ceiling: 0.6 makes the bottom grow about half as fast)
    new_drop_cover_per_step: float = 0.007     # area share sprinkled with new smallest drops per step
    slide_radius_m: float = 0.0034             # contact radius at which a drop starts to slide (glass, set by eye; acrylic: 1.0-1.8 mm measured)
    slide_radius_spread: float = 0.18          # log-normal spread of that radius from spot to spot (dirt, roughness)
    largest_elongation: float = 0.6            # (long^2 - short^2) / (long^2 + short^2) of a fresh merge; 0.6 is 2 : 1
    rounding_per_radius: float = 5.0           # how fast a merged footprint rounds off, per radius of growth
    stop_radius_share: float = 0.55            # a slider stops below this share of its slide radius or of the largest slider radius
    largest_slider_radius_m: float = 0.0027    # about one capillary length; a slider sheds anything above it
    track_film_m: float = 0.000004             # water left on the swept track, as a film thickness
    bead_spacing_radii: tuple = (3.0, 9.0)     # distance between beads left in the track, in slider radii
    bead_radius_share: tuple = (0.10, 0.28)    # bead radius as a share of the slider radius
    wander_angle_deg: float = 7.0              # typical lean of a slider's path off vertical (set from photos, not measured)
    wander_length_m: float = 0.012             # distance over which the lean changes
    band_half_width_m: float = 0.03            # width of the strip searched under a slider


# every length of the model except the surface's own size and the size of its growth patches
_LENGTHS_OF_THE_WATER = ("smallest_radius_m", "growth_per_step_m", "slide_radius_m", "largest_slider_radius_m",
                         "track_film_m", "wander_length_m", "band_half_width_m")


def enlarged(params, picture_scale):
    """The same surface with all its water picture_scale times larger than life, so drops that are under a
    pixel at real size read from across a room. A declared exaggeration: say the factor with the image."""
    values = dict(vars(params))
    for name in _LENGTHS_OF_THE_WATER:
        values[name] = values[name] * picture_scale
    return CondensationParams(**values)


@dataclass
class CondensationResult:
    """The surface at the last step."""
    params: CondensationParams
    x_m: np.ndarray                            # drop centres
    y_m: np.ndarray
    radius_m: np.ndarray                       # contact radius of the circle with the footprint's area
    elongation: np.ndarray                     # 0 round .. largest_elongation; see CondensationParams
    long_axis_rad: np.ndarray                  # direction of the footprint's long axis, from x towards y
    kind: np.ndarray                           # 0 grown drop, 1 bead left in a track, 2 head of a running stream
    born_step: np.ndarray                      # step at which the drop appeared, merged or stopped
    track_x_m: np.ndarray                      # samples along every swept track
    track_y_m: np.ndarray
    track_half_width_m: np.ndarray             # swept half-width at the sample
    track_step: np.ndarray                     # step at which the sample was swept
    track_id: np.ndarray
    track_running: np.ndarray                  # True where the track belongs to a stream still running at the end
    fall_x_m: np.ndarray = None                # where drops fell from a ceiling, in the order they fell
    fall_y_m: np.ndarray = None
    fall_radius_m: np.ndarray = None           # contact radius at the moment of the fall
    history: list = field(default_factory=list)


def cap_volume_factor(contact_angle_deg):
    """Volume of a spherical cap divided by its contact radius cubed."""
    half_angle_tangent = math.tan(math.radians(contact_angle_deg) / 2.0)
    return math.pi * half_angle_tangent * (3.0 + half_angle_tangent ** 2) / 6.0


# --- overlap search ---------------------------------------------------------------------------------------

def _ragged_ranges(starts, counts):
    """For every (start, count) the indices start .. start+count-1, with the row each index belongs to."""
    total = int(counts.sum())
    rows = np.repeat(np.arange(counts.size), counts)
    first_of_row = np.repeat(np.cumsum(counts) - counts, counts)
    return rows, np.repeat(starts, counts) + (np.arange(total) - first_of_row)


def overlapping_pairs(x, y, radius, smallest_radius):
    """Index pairs (smaller, larger) of drops whose footprints overlap.

    Drops are sorted into size classes that double in radius; every drop looks up the grid of its own class
    and of each larger class, whose cells are as wide as two of that class's largest radii.
    """
    size_class = np.floor(np.log2(np.maximum(radius / smallest_radius, 1.0))).astype(np.int64)
    smaller_list, larger_list = [], []
    for level in range(int(size_class.max()) + 1):
        members = np.flatnonzero(size_class == level)
        if members.size == 0:
            continue
        cell = 2.0 * float(radius[members].max())
        columns = int(x.max() / cell) + 3
        rows = int(y.max() / cell) + 3
        member_key = (np.floor(x[members] / cell).astype(np.int64) + 1) + (np.floor(y[members] / cell).astype(np.int64) + 1) * columns
        order = np.argsort(member_key, kind="stable")
        members = members[order]
        per_cell = np.bincount(member_key, minlength=columns * rows)
        cell_start = np.cumsum(per_cell) - per_cell
        seekers = np.flatnonzero(size_class <= level)
        seeker_column = np.floor(x[seekers] / cell).astype(np.int64) + 1
        seeker_row = np.floor(y[seekers] / cell).astype(np.int64) + 1
        for row_shift in (-1, 0, 1):
            for column_shift in (-1, 0, 1):
                key = (seeker_column + column_shift) + (seeker_row + row_shift) * columns
                found = per_cell[key]
                which, slot = _ragged_ranges(cell_start[key], found)
                first = seekers[which]
                second = members[slot]
                reach = radius[first] + radius[second]
                touching = (x[first] - x[second]) ** 2 + (y[first] - y[second]) ** 2 < reach * reach
                # same class: keep each pair once; a drop is never its own partner
                touching &= (size_class[first] < level) | (first < second)
                smaller_list.append(first[touching])
                larger_list.append(second[touching])
    if not smaller_list:
        return np.zeros(0, np.int64), np.zeros(0, np.int64)
    first = np.concatenate(smaller_list)
    second = np.concatenate(larger_list)
    swap = radius[first] > radius[second]
    return np.where(swap, second, first), np.where(swap, first, second)


# plane waves summed into the growth-rate pattern: enough for irregular patches, few enough to stay cheap
GROWTH_WAVES = 6


# --- the drop field ---------------------------------------------------------------------------------------

class _Drops:
    """The live drops as parallel arrays."""

    def __init__(self, params, random):
        self.params = params
        self.random = random
        self.volume_factor = cap_volume_factor(params.contact_angle_deg)
        self.x = np.zeros(0)
        self.y = np.zeros(0)
        self.radius = np.zeros(0)
        self.slide_radius = np.zeros(0)
        # footprint elongation as a vector: elongation * (cos, sin) of twice the long-axis angle
        self.stretch_x = np.zeros(0)
        self.stretch_y = np.zeros(0)
        self.kind = np.zeros(0, np.int8)
        self.born_step = np.zeros(0, np.int32)
        # smooth growth-rate pattern: a few random plane waves
        direction = random.uniform(0.0, 2.0 * math.pi, GROWTH_WAVES)
        wave_number = 2.0 * math.pi / (params.growth_patch_m * random.uniform(0.7, 2.0, GROWTH_WAVES))
        self.wave_x, self.wave_y = wave_number * np.cos(direction), wave_number * np.sin(direction)
        self.wave_phase = random.uniform(0.0, 2.0 * math.pi, GROWTH_WAVES)

    def add(self, x, y, radius, kind, step):
        x, y, radius = np.atleast_1d(x), np.atleast_1d(y), np.atleast_1d(radius)
        spread = self.params.slide_radius_spread
        self.x = np.concatenate([self.x, x])
        self.y = np.concatenate([self.y, y])
        self.radius = np.concatenate([self.radius, radius])
        self.slide_radius = np.concatenate([self.slide_radius, self.params.slide_radius_m * np.exp(self.random.normal(0.0, spread, x.size))])
        self.stretch_x = np.concatenate([self.stretch_x, np.zeros(x.size)])
        self.stretch_y = np.concatenate([self.stretch_y, np.zeros(x.size)])
        self.kind = np.concatenate([self.kind, np.full(x.size, kind, np.int8)])
        self.born_step = np.concatenate([self.born_step, np.full(x.size, step, np.int32)])

    def keep(self, mask):
        for name in ("x", "y", "radius", "slide_radius", "stretch_x", "stretch_y", "kind", "born_step"):
            setattr(self, name, getattr(self, name)[mask])

    def nucleate(self, step):
        """Rule 1: sprinkle new smallest drops; those landing on a drop are swallowed by the merge."""
        params = self.params
        smallest = params.smallest_radius_m
        new_count = self.random.poisson(params.new_drop_cover_per_step * params.width_m * params.height_m / (math.pi * smallest ** 2))
        self.add(self.random.uniform(0.0, params.width_m, new_count), self.random.uniform(0.0, params.height_m, new_count),
                 np.full(new_count, smallest), 0, step)

    def grow(self):
        """Rule 2, faster on the colder patches of the surface."""
        pattern = np.zeros(self.x.size)
        for wave_x, wave_y, phase in zip(self.wave_x, self.wave_y, self.wave_phase):
            pattern += np.cos(wave_x * self.x + wave_y * self.y + phase)
        pattern *= math.sqrt(2.0 / self.wave_x.size)             # unit spread
        towards_bottom = 1.0 - self.y / self.params.height_m
        growth = self.params.growth_per_step_m * np.exp(self.params.growth_unevenness * pattern - self.params.growth_fall_to_bottom * towards_bottom)
        rounding = np.exp(-self.params.rounding_per_radius * growth / self.radius)
        self.stretch_x, self.stretch_y = self.stretch_x * rounding, self.stretch_y * rounding
        self.radius = self.radius + growth

    def merge(self, step):
        """Rule 3: every drop joins the largest drop it overlaps; groups collapse to their centre of mass."""
        smaller, larger = overlapping_pairs(self.x, self.y, self.radius, self.params.smallest_radius_m)
        if smaller.size == 0:
            return
        count = self.x.size
        largest_partner = np.zeros(count)
        np.maximum.at(largest_partner, smaller, self.radius[larger])
        chosen = self.radius[larger] == largest_partner[smaller]
        joins = np.arange(count)
        joins[smaller[chosen]] = larger[chosen]
        while True:
            onward = joins[joins]
            if np.array_equal(onward, joins):
                break
            joins = onward
        volume = self.radius ** 3
        group_volume = np.bincount(joins, volume, count)
        survivors = joins == np.arange(count)
        grown = survivors & (group_volume > volume * (1.0 + 1e-12))
        centre_x = np.bincount(joins, volume * self.x, count) / np.maximum(group_volume, 1e-30)
        centre_y = np.bincount(joins, volume * self.y, count) / np.maximum(group_volume, 1e-30)
        # spread of the group's water about its centre: each member's offset plus its own footprint
        offset_x, offset_y = self.x - centre_x[joins], self.y - centre_y[joins]
        own = self.radius ** 2 / 4.0
        spread_xx = np.bincount(joins, volume * (offset_x ** 2 + own * (1.0 + self.stretch_x)), count)
        spread_yy = np.bincount(joins, volume * (offset_y ** 2 + own * (1.0 - self.stretch_x)), count)
        spread_xy = np.bincount(joins, volume * (offset_x * offset_y + own * self.stretch_y), count)
        total = np.maximum(spread_xx + spread_yy, 1e-30)
        stretch_x, stretch_y = (spread_xx - spread_yy) / total, 2.0 * spread_xy / total
        limit = np.minimum(1.0, self.params.largest_elongation / np.maximum(np.hypot(stretch_x, stretch_y), 1e-30))
        self.stretch_x = np.where(grown, stretch_x * limit, self.stretch_x)
        self.stretch_y = np.where(grown, stretch_y * limit, self.stretch_y)
        self.x = np.where(grown, centre_x, self.x)
        self.y = np.where(grown, centre_y, self.y)
        self.radius = np.where(grown, np.cbrt(group_volume), self.radius)
        self.born_step = np.where(grown, step, self.born_step)
        self.keep(survivors)


# --- sliding ----------------------------------------------------------------------------------------------

class _Tracks:
    """Samples along every swept track."""

    def __init__(self):
        self.x, self.y, self.half_width, self.step, self.track_id, self.running = [], [], [], [], [], []
        self.next_id = 0

    def add(self, x, y, half_width, step, running):
        samples = len(x)
        self.x.append(np.asarray(x))
        self.y.append(np.asarray(y))
        self.half_width.append(np.asarray(half_width))
        self.step.append(np.full(samples, step, np.int32))
        self.track_id.append(np.full(samples, self.next_id, np.int32))
        self.running.append(np.full(samples, running, bool))
        self.next_id += 1

    def joined(self, values, dtype):
        return np.concatenate(values).astype(dtype) if values else np.zeros(0, dtype)


def _slide(drops, slider, alive, tracks, step, in_transit):
    """Rule 4 for one drop. Returns the beads it left, its head (x, y, radius) or None, and its end state."""
    params = drops.params
    random = drops.random
    x, y, radius = drops.x, drops.y, drops.radius
    position_x, position_y = float(x[slider]), float(y[slider])
    volume = float(radius[slider]) ** 3                      # in units of the cap volume factor
    largest_volume = params.largest_slider_radius_m ** 3
    # a slider never holds more than the largest slider radius, so the stop radius is a share of whichever is smaller
    stop_radius = params.stop_radius_share * min(float(drops.slide_radius[slider]), params.largest_slider_radius_m)
    start_y = position_y
    halt_y = position_y * (1.0 - random.uniform(0.25, 0.9)) if in_transit else -1.0
    alive[slider] = False
    beads = []
    samples_x, samples_y, samples_half_width = [], [], []
    next_bead_y = position_y - random.uniform(*params.bead_spacing_radii) * radius[slider]
    band_centre = None
    lean = 0.0                                               # tangent of the path's angle off vertical
    lean_spread = math.tan(math.radians(params.wander_angle_deg))
    while True:
        slider_radius = volume ** (1.0 / 3.0)
        # the strip under the slider holds every live drop it can touch while it stays within the strip's margin
        if band_centre is None or abs(position_x - band_centre) > params.band_half_width_m - (slider_radius + band_largest):
            band_centre = position_x
            largest_live = float(radius[alive].max(initial=0.0))
            band = np.flatnonzero(alive & (np.abs(x - band_centre) < params.band_half_width_m + largest_live) & (y < position_y + slider_radius))
            band = band[np.argsort(-y[band])]
            band_y_down = -y[band]
            band_largest = float(radius[band].max()) if band.size else 0.0
        low = np.searchsorted(band_y_down, -(position_y + slider_radius + band_largest))
        high = np.searchsorted(band_y_down, -(position_y - slider_radius - band_largest))
        near = band[low:high]
        near = near[alive[near]]
        swept_half_width = slider_radius
        if near.size:
            reach = slider_radius + radius[near]
            eaten = near[(x[near] - position_x) ** 2 + (y[near] - position_y) ** 2 < reach * reach]
            if eaten.size:
                swept_half_width = max(slider_radius, min(1.6 * slider_radius, float((np.abs(x[eaten] - position_x) + radius[eaten]).max())))
                eaten_volume = radius[eaten] ** 3
                total = volume + float(eaten_volume.sum())
                position_x = (position_x * volume + float((x[eaten] * eaten_volume).sum())) / total
                volume = total
                alive[eaten] = False
        volume = min(volume, largest_volume)                 # sheds what it cannot hold
        slider_radius = volume ** (1.0 / 3.0)
        samples_x.append(position_x)
        samples_y.append(position_y)
        samples_half_width.append(swept_half_width)
        advance = 0.4 * slider_radius
        # the lean is a random walk that keeps returning to vertical (pinning on dirt and roughness)
        memory = math.exp(-advance / params.wander_length_m)
        lean = lean * memory + random.normal(0.0, lean_spread * math.sqrt(1.0 - memory * memory))
        position_x += lean * advance
        volume -= params.track_film_m * 2.0 * slider_radius * advance / drops.volume_factor
        if position_y < next_bead_y and position_y < start_y - 2.0 * slider_radius:
            bead_radius = slider_radius * random.uniform(*params.bead_radius_share)
            beads.append((position_x + random.normal(0.0, 0.15 * slider_radius), position_y + 1.2 * slider_radius, bead_radius))
            volume -= bead_radius ** 3
            next_bead_y = position_y - random.uniform(*params.bead_spacing_radii) * slider_radius
        position_y -= advance
        if volume <= 0.0 or volume ** (1.0 / 3.0) < stop_radius:
            end_state = "stopped"
            break
        if position_y < halt_y:
            end_state = "running"
            break
        if position_y < 0.0:
            end_state = "left"
            break
    tracks.add(samples_x, samples_y, samples_half_width, step, end_state == "running")
    head = None if end_state == "left" or volume <= 0.0 else (position_x, max(position_y, 0.0), volume ** (1.0 / 3.0))
    return beads, head, end_state


def _fall_all(drops, falls, step):
    """Ceiling rule: every drop past its slide radius falls and leaves a small round drop behind."""
    falling = drops.radius > drops.slide_radius
    count = int(falling.sum())
    if count:
        falls.append((drops.x[falling].copy(), drops.y[falling].copy(), drops.radius[falling].copy()))
        drops.radius[falling] *= drops.params.left_behind_radius_share
        drops.stretch_x[falling] = 0.0
        drops.stretch_y[falling] = 0.0
        drops.born_step[falling] = step
    return count


def _slide_all(drops, tracks, step, in_transit):
    """Rule 4 for every drop past its slide radius, highest first."""
    sliders = np.flatnonzero(drops.radius > drops.slide_radius)
    if sliders.size == 0:
        return 0
    sliders = sliders[np.argsort(-drops.y[sliders])]
    alive = np.ones(drops.x.size, bool)
    new_x, new_y, new_radius, new_kind = [], [], [], []
    slides = 0
    for slider in sliders:
        if not alive[slider]:
            continue                                         # swallowed by a slider from above
        beads, head, end_state = _slide(drops, slider, alive, tracks, step, in_transit)
        slides += 1
        for bead_x, bead_y, bead_radius in beads:
            new_x.append(bead_x); new_y.append(bead_y); new_radius.append(bead_radius); new_kind.append(1)
        if head is not None:
            new_x.append(head[0]); new_y.append(head[1]); new_radius.append(head[2]); new_kind.append(2 if end_state == "running" else 0)
    drops.keep(alive)
    if new_x:
        new_x, new_y, new_radius, new_kind = np.array(new_x), np.array(new_y), np.array(new_radius), np.array(new_kind, np.int8)
        inside = (new_x > 0.0) & (new_x < drops.params.width_m)
        first_new = drops.x.size
        drops.add(new_x[inside], new_y[inside], new_radius[inside], 0, step)
        drops.kind[first_new:] = new_kind[inside]
        # a head that has just stopped or is running holds until it has grown again
        drops.slide_radius[first_new:] = np.maximum(drops.slide_radius[first_new:], 1.3 * drops.radius[first_new:])
    return slides


# --- the run ----------------------------------------------------------------------------------------------

def simulate(params, report=None):
    """Grow the surface for params.steps steps and return its last state."""
    random = np.random.default_rng(params.seed)
    drops = _Drops(params, random)
    tracks = _Tracks()
    history = []
    falls = []
    fallen = 0
    for step in range(params.steps):
        drops.nucleate(step)
        drops.grow()
        drops.merge(step)
        if params.hanging:
            fallen += _fall_all(drops, falls, step)
            cover = float((math.pi * drops.radius ** 2).sum() / (params.width_m * params.height_m))
            history.append((step, drops.x.size, 0, cover, float(drops.radius.max())))
            last_step = step == params.steps - 1 or fallen >= params.falls_per_m2 * params.width_m * params.height_m
            if report and (step % 20 == 0 or last_step):
                report("step %4d  drops %8d  fallen %4d  cover %.2f" % (step, drops.x.size, fallen, cover))
            if last_step:
                break
            continue
        # the last step is the one that reaches the asked number of streams; its sliders are frozen part-way down
        last_step = step == params.steps - 1 or tracks.next_id + int((drops.radius > drops.slide_radius).sum()) >= params.streams_per_m * params.width_m
        slides = _slide_all(drops, tracks, step, in_transit=last_step)
        cover = float((math.pi * drops.radius ** 2).sum() / (params.width_m * params.height_m))
        history.append((step, drops.x.size, slides, cover, float(drops.radius.max())))
        if report and (step % 20 == 0 or last_step):
            report("step %4d  drops %8d  slides %3d  cover %.2f  largest %.2f mm" % (step, drops.x.size, slides, cover, 1000.0 * drops.radius.max()))
        if last_step:
            break
    return CondensationResult(
        params=params, x_m=drops.x, y_m=drops.y, radius_m=drops.radius,
        elongation=np.hypot(drops.stretch_x, drops.stretch_y), long_axis_rad=0.5 * np.arctan2(drops.stretch_y, drops.stretch_x),
        kind=drops.kind, born_step=drops.born_step,
        track_x_m=tracks.joined(tracks.x, np.float64), track_y_m=tracks.joined(tracks.y, np.float64),
        track_half_width_m=tracks.joined(tracks.half_width, np.float64), track_step=tracks.joined(tracks.step, np.int32),
        track_id=tracks.joined(tracks.track_id, np.int32), track_running=tracks.joined(tracks.running, bool),
        fall_x_m=np.concatenate([fall[0] for fall in falls]) if falls else np.zeros(0),
        fall_y_m=np.concatenate([fall[1] for fall in falls]) if falls else np.zeros(0),
        fall_radius_m=np.concatenate([fall[2] for fall in falls]) if falls else np.zeros(0),
        history=history)


# the result's arrays, as save writes them and load reads them
_SAVED_ARRAYS = ("x_m", "y_m", "radius_m", "elongation", "long_axis_rad", "kind", "born_step", "track_x_m", "track_y_m",
                 "track_half_width_m", "track_step", "track_id", "track_running", "fall_x_m", "fall_y_m", "fall_radius_m")
_TUPLE_PARAMS = ("bead_spacing_radii", "bead_radius_share")      # JSON gives them back as lists


def save(result, path):
    """Write the result as a compressed .npz."""
    arrays = {name: getattr(result, name) for name in _SAVED_ARRAYS}
    np.savez_compressed(path, params=np.array(json.dumps(asdict(result.params))), history=np.array(result.history), **arrays)


def load(path):
    """Read a result written by save back into a CondensationResult."""
    saved = np.load(path, allow_pickle=False)
    values = json.loads(str(saved["params"]))
    for name in _TUPLE_PARAMS:
        values[name] = tuple(values[name])
    arrays = {name: saved[name] for name in _SAVED_ARRAYS}
    return CondensationResult(params=CondensationParams(**values), history=saved["history"].tolist(), **arrays)
