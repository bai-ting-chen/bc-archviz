"""Snowfall on a voxel scene: clumps of flakes fly in on a gusty wind, stick or bounce where they hit, and slide off what is too steep.

Cells: 0 air, 1 wall, 2 snow. Axes x, y, z with z up. One cell is one clump, about 5 mm. The clumps fall in parallel into one grid:
two runs with one seed agree in amounts and shapes and differ in single clumps."""
from dataclasses import dataclass

import numpy as np
from numba import njit, prange
from scipy import ndimage

AIR, WALL, SNOW = 0, 1, 2
CELL_M = .005
COARSE = 4          # the wind near walls is kept at a quarter of the resolution
REACHES = (1, 2, 3, 4, 5, 6, 8, 10, 14, 20, 28, 40)      # cells sideways at which a slope is checked
SEAT = 4            # cells under a clump that carry it, of nine
PILE_CELLS = 6      # snow hangs over a rim only from a pile so deep
RIM_DROP_CELLS = 30 # a rim has so much air under it; less is a step in the pile
SKIP = 8            # empty boxes of so many cells are crossed in one step
NARROW_CELLS = 5    # faces up to so many cells wide count as narrow
FILLING = .97       # cells filled in a pile on open ground


@dataclass(frozen=True)
class Weather:
    depth_m: float = .20            # on open ground, before settling
    wind_m_s: tuple = (0., 0.)      # mean wind, x and y
    gust: float = .45               # swing of the wind that all clumps share, m/s
    scatter: float = .25            # sideways speed of single clumps, m/s
    fall_m_s: float = 1.1           # clumps of flakes
    cohesion_pa: float = 4.5        # bond of fresh sticky snow at its surface
    sintered_run_m: float = .05     # over a run of so much a slip plane cuts snow old enough to hold twice that; deeper planes hold more
    friction_deg: float = 40.       # slope that it keeps without any bond
    wall_catch: float = .004        # share of the clumps that stay on an upright wall where they hit it; glaze low, brick higher
    joint_catch: float = .07        # the same on a joint
    snow_catch: float = .05         # the same on an upright face of snow
    narrow_catch: float = .10     # the same on a narrow face, as the edge of a bar: the air does not turn aside before it
    rim_catch: float = .35          # the same on the rim of a pile, where three cells carry a clump and it hangs over by half
    density: float = 110.           # kg/m3 of the fresh pile
    adhesion_pa: float = 28.        # shear that a wall carries; calibrated: sheets in photographs are 15 to 35 mm thick
    settled_share: float = .15      # height the pile loses in the hours after the fall


def standing_heights(weather, cell_m):
    """Culmann's law for a slope of cohesive ground: how high it stands (cells) over each run of REACHES."""
    friction = np.radians(weather.friction_deg)
    slope = np.radians(np.linspace(weather.friction_deg + .5, 90, 400))
    highest = 4 * weather.cohesion_pa / (weather.density * 9.81) * np.sin(slope) * np.cos(friction) / (1 - np.cos(slope - friction))
    older = [1 + (reach * cell_m / weather.sintered_run_m) ** 2 for reach in REACHES]
    return np.array([np.max(np.minimum(highest * bond, np.tan(slope) * reach * cell_m)) / cell_m for reach, bond in zip(REACHES, older)])


@njit(cache=True)
def into_pit(cells, i, j, k):
    """A clump beside a pit rolls into it, so level snow stays even."""
    nx, ny, _ = cells.shape
    if k < 1:
        return i, j, k
    for a in range(max(i - 1, 1), min(i + 2, nx - 1)):
        for b in range(max(j - 1, 1), min(j + 2, ny - 1)):
            if cells[a, b, k] == AIR and cells[a, b, k - 1] == AIR:
                walls_round = 0
                for p in range(a - 1, a + 2):
                    for q in range(b - 1, b + 2):
                        walls_round += cells[p, q, k - 1] != AIR
                if walls_round >= 5:
                    return a, b, k - 1
    return i, j, k


@njit(cache=True)
def too_steep(cells, i, j, k, stands):
    """A direction (dx, dy) in which the snow under this cell falls away more steeply than it can stand, or (0, 0).

    `stands[n]`: height in cells that stands over a run of REACHES[n] cells."""
    nx, ny, nz = cells.shape
    start = np.random.randint(8)
    for turn in range(8):
        dx, dy = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))[(start + turn) % 8]
        length = 1. if dx * dy == 0 else 1.414
        for n in range(len(REACHES)):
            reach = REACHES[n]
            a, b = i + dx * reach, j + dy * reach
            if not (0 <= a < nx and 0 <= b < ny):
                break
            limit = int(stands[n] * (1. if length == 1. else 1.25))
            drop = 0
            while drop <= limit and k - drop >= 0 and cells[a, b, k - drop] == AIR:
                drop += 1
            if drop <= limit:
                continue
            # Only snow can slide: a wall within this height under the clump carries it.
            based = False
            for down in range(1, limit + 1):
                if k - down < 0 or cells[i, j, k - down] == WALL:
                    based = True
                    break
            if not based:
                return dx, dy
    return 0, 0


@njit(cache=True)
def come_to_rest(cells, i, j, k, stands):
    """Follow a clump down from (i, j, k) until it lies on something that is not too steep; k is -1 when it leaves the scene."""
    nx, ny, nz = cells.shape
    for _ in range(4 * nz):
        while k > 0 and cells[i, j, k - 1] == AIR:
            k -= 1
        if k == 0:
            return i, j, -1
        dx, dy = too_steep(cells, i, j, k, stands)
        if dx == 0 and dy == 0:
            return into_pit(cells, i, j, k)
        i, j = i + dx, j + dy
        if cells[i, j, k] != AIR:
            return i - dx, j - dy, k
    return i, j, -1


@njit(cache=True)
def seats(cells, i, j, k):
    """How many of the nine cells under a clump can carry it; SEAT of them hold it for sure."""
    under = 0
    for a in range(max(i - 1, 0), min(i + 2, cells.shape[0])):
        for b in range(max(j - 1, 0), min(j + 2, cells.shape[1])):
            under += cells[a, b, k - 1] != AIR and cells[a, b, k] != WALL       # a wall that goes on upwards is no seat
    return under


@njit(cache=True)
def narrow_face(cells, a, b, c, hit_along_x):
    """Whether the wall face hit at this cell is at most NARROW_CELLS wide."""
    nx, ny, _ = cells.shape
    wide = 1
    for way in (-1, 1):
        for step in range(1, NARROW_CELLS + 1):
            p, q = (a, b + way * step) if hit_along_x else (a + way * step, b)
            if not (0 <= p < nx and 0 <= q < ny) or cells[p, q, c] != WALL:
                break
            wide += 1
    return wide <= NARROW_CELLS


@njit(cache=True)
def on_rim(cells, i, j, k):
    """Whether the place hangs in free air beside a column of snow PILE_CELLS deep: the rim of a pile, not a step in it or a bump on a bar."""
    for down in range(1, min(RIM_DROP_CELLS, k) + 1):
        if cells[i, j, k - down] != AIR:
            return False
    for a, b in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)):
        if 0 <= a < cells.shape[0] and 0 <= b < cells.shape[1] and k >= PILE_CELLS:
            deep = 0
            while deep < PILE_CELLS and cells[a, b, k - 1 - deep] == SNOW:
                deep += 1
            if deep == PILE_CELLS:
                return True
    return False


@njit(cache=True)
def fly(cells, calm, crowded, joints, x, y, z, drift_x, drift_y, stands, catches):
    """One clump from (x, y, z). `joints`: marks along x, y and z; a wall cell is a joint where y is marked and x or z. `drift`: cells sideways per cell fallen; `calm` 0..1 slows it in the still air before big walls."""
    nx, ny, nz = cells.shape
    wall_catch, joint_catch, snow_catch, narrow_catch, rim_catch = catches
    for _ in range(20 * nz):
        i, j, k = int(np.floor(x)), int(np.floor(y)), int(z)
        inside = 0 <= i < nx and 0 <= j < ny
        slow = calm[i // COARSE, j // COARSE, k // COARSE] if inside else 1.
        dx, dy = drift_x * slow, drift_y * slow
        length = (dx * dx + dy * dy + 1.) ** .5
        step = .7 if inside and crowded[i // SKIP, j // SKIP, k // SKIP] else 4.
        u, v, w = x + dx / length * step, y + dy / length * step, z - step / length
        if w < 0:
            return
        a, b, c = int(np.floor(u)), int(np.floor(v)), int(w)
        if inside and 0 <= a < nx and 0 <= b < ny:
            # The air holds as many clumps everywhere: what it no longer carries towards the wall it takes along round it.
            ahead = calm[a // COARSE, b // COARSE, k // COARSE]
            if ahead < slow and np.random.random() > ahead / slow:
                return
        if not (0 <= a < nx and 0 <= b < ny) or cells[a, b, c] == AIR:
            x, y, z = u, v, w
            continue
        if not inside or cells[i, j, k] != AIR:
            return
        if cells[a, b, c] == WALL and c == k and (a == i) != (b == j):
            # A curved wall is a stair of cells here, not in life: a clump glides over a tread of one or two cells.
            side = 0
            if a != i:
                for shift in (-2, 2):
                    if 0 <= b + shift < ny and cells[a, b + shift, c] == AIR and cells[i, b + shift, c] == AIR:
                        side = shift
                if side:
                    y += side
                    continue
            else:
                for shift in (-2, 2):
                    if 0 <= a + shift < nx and cells[a + shift, b, c] == AIR and cells[a + shift, j, c] == AIR:
                        side = shift
                if side:
                    x += side
                    continue
        under = seats(cells, i, j, k) if k > 0 else 9
        if under < SEAT:                                    # an upright face, an edge or a small clot
            catch = rim_catch if under == SEAT - 1 and on_rim(cells, i, j, k) else snow_catch
            if cells[a, b, c] == WALL:
                on_y_face = b != j and not (a != i and cells[a, j, c] == WALL)
                catch = joint_catch if on_y_face and joints[1][b] and (joints[0][i] or joints[2][k]) else narrow_catch if narrow_face(cells, a, b, c, a != i) else wall_catch
            if np.random.random() < catch:
                cells[i, j, k] = SNOW
                return
            # It bounces off the face it hit, and the air that streams back from the wall carries it off, more or less far.
            if a != i:
                drift_x = -(a - i) * (.10 + .40 * np.random.random())
            if b != j:
                drift_y = -(b - j) * (.10 + .40 * np.random.random())
            x, y, z = x - 2.5 * (a - i), y - 2.5 * (b - j), max(z - .5, 0.)       # clear of the rough face
            continue
        i, j, k = come_to_rest(cells, i, j, k, stands)
        if k >= 0 and cells[i, j, k] == AIR:
            cells[i, j, k] = SNOW
        return


@njit(parallel=True, cache=True)
def crowded_boxes(cells):
    """Boxes of SKIP cells that hold something, and their neighbours."""
    size = ((cells.shape[0] - 1) // SKIP + 1, (cells.shape[1] - 1) // SKIP + 1, (cells.shape[2] - 1) // SKIP + 1)
    full = np.zeros(size, np.bool_)
    for i in prange(size[0]):
        for j in range(size[1]):
            for k in range(size[2]):
                full[i, j, k] = cells[i * SKIP:(i + 1) * SKIP, j * SKIP:(j + 1) * SKIP, k * SKIP:(k + 1) * SKIP].any()
    near = np.zeros(size, np.bool_)
    for i in prange(size[0]):
        for j in range(size[1]):
            for k in range(size[2]):
                near[i, j, k] = full[max(i - 1, 0):i + 2, max(j - 1, 0):j + 2, max(k - 1, 0):k + 2].any()
    return near


@njit(parallel=True, cache=True)
def fall(cells, calm, crowded, joints, shaded, clumps, drift, scatter, stands, catches, seeds):
    """`clumps` tries over the scene's plan and the strip upwind of it (`launch_area`), launched at the height of its top.

    `shaded`: plan cells of the top where something above keeps the snow off."""
    nx, ny, nz = cells.shape
    # A clump may enter from the side: it is launched over the scene's plan, stretched upwind by its own drift.
    reach_x, reach_y = (abs(drift[0]) + 3 * scatter) * nz, (abs(drift[1]) + 3 * scatter) * nz
    for part in prange(len(seeds)):
        np.random.seed(seeds[part])
        for _ in range(clumps // len(seeds) + (part < clumps % len(seeds))):
            dx, dy = drift[0] + scatter * np.random.normal(), drift[1] + scatter * np.random.normal()
            wide, deep = nx + abs(dx) * nz, ny + abs(dy) * nz
            if np.random.random() > wide * deep / ((nx + reach_x) * (ny + reach_y)):
                continue
            x, y = np.random.random() * wide - max(dx, 0.) * nz, np.random.random() * deep - max(dy, 0.) * nz
            i, j = int(np.floor(x)), int(np.floor(y))
            if 0 <= i < nx and 0 <= j < ny and shaded[i, j]:
                continue
            fly(cells, calm, crowded, joints, x, y, nz - 1., dx, dy, stands, catches)


@njit(cache=True)
def fall_again(cells, calm, crowded, joints, pieces, stands, catches, seed):
    """Drop broken-off cells straight down from where they were, lowest first."""
    np.random.seed(seed)
    for n in range(len(pieces)):
        i, j, k = pieces[n]
        fly(cells, calm, crowded, joints, i + .5, j + .5, k + .5, .10 * np.random.normal(), .10 * np.random.normal(), stands, catches)


def still_air(cells, cell_m, reach_m=.30):
    """0..1 share of the wind left near walls thicker than about 6 cm, at a quarter of the resolution: air turns aside before them."""
    walls = cells[::COARSE, ::COARSE, ::COARSE] == WALL
    massive = ndimage.binary_erosion(walls, iterations=max(int(round(.03 / cell_m / COARSE)), 1), border_value=1)
    if not massive.any():
        return np.ones(walls.shape, np.float32)
    distance = ndimage.distance_transform_edt(~massive).astype(np.float32) * COARSE * cell_m - .03
    return np.clip(distance / reach_m, .12, 1).astype(np.float32)


def launch_area(shape, drift, scatter):
    """Plan cells from which clumps can reach the scene: its own plan, stretched upwind by their drift."""
    nx, ny, nz = shape
    return (nx + (abs(drift[0]) + 3 * scatter) * nz) * (ny + (abs(drift[1]) + 3 * scatter) * nz)


def gusts(weather, spells=36, seed=1):
    """What the wind adds in each spell (m/s, x and y); every spell keeps something of the one before."""
    rng, swing, series = np.random.default_rng(seed), np.zeros(2), []
    for _ in range(spells):
        swing = .8 * swing + .6 * weather.gust * rng.normal(size=2)
        series.append(swing)
    return np.array(series)


def snowfall(cells, cell_m, weather, shaded, break_off, joints=None, seed=1, swings=None, checks=4):
    """`weather.depth_m` of snow on the scene, in one spell for each of the `swings` of the wind; `break_off` takes away what cannot hold.

    `joints`: marks along x, y and z of the joints of walls that face y; lay the scene out so that the jointed walls do."""
    swings = gusts(weather, seed=seed) if swings is None else swings
    spells = len(swings)
    rng = np.random.default_rng(seed)
    calm = still_air(cells, cell_m)
    joints = joints or (*(np.zeros(n, bool) for n in cells.shape),)
    catches = weather.wall_catch, weather.joint_catch, weather.snow_catch, weather.narrow_catch, weather.rim_catch
    halved = tuple(.5 * catch for catch in catches)             # broken pieces fall fast and stick less
    stands = standing_heights(weather, cell_m)
    per_column = weather.depth_m / cell_m * FILLING / spells
    lost, wanted, launched, check_every = 0, 0., 0, max(spells // checks, 1)
    for spell in range(1, spells + 1):
        drift = (np.array(weather.wind_m_s) + swings[spell - 1]) / weather.fall_m_s
        crowded = crowded_boxes(cells)
        scatter = weather.scatter / weather.fall_m_s
        wanted += per_column * launch_area(cells.shape, drift, scatter)         # what does not fill a clump waits for the next spell
        fall(cells, calm, crowded, joints, shaded, int(wanted) - launched, drift, scatter, stands, catches, rng.integers(1 << 30, size=48))
        launched = int(wanted)
        if spell % check_every == 0:
            pieces = break_off(cells, cell_m, weather)
            lost += len(pieces)
            fall_again(cells, calm, crowded, joints, pieces[np.argsort(pieces[:, 2])], stands, halved, seed + spell)
    break_off(cells, cell_m, weather)               # what cannot hold now has fallen past the scene
    return int(lost)
