"""What snow can carry: every piece that hangs is weighed against the sections that hold it."""
import itertools

import numpy as np
from numba import njit, prange
from scipy import ndimage

from .snowfall import AIR, SNOW, WALL

GRAVITY = 9.81
WEAK_PLANES_M = .16         # hanging snow parts along planes about so far apart


def tensile_strength_pa(density):
    """Dry snow by density: power law fitted to field tests (Jamieson and Johnston 1990); 502 Pa at 110 kg/m3."""
    return 79700. * (density / 917.) ** 2.39


@njit(parallel=True, cache=True)
def carried_cells(cells, gap):
    """Snow standing on an upward wall face or on snow that does, over air gaps of at most `gap` cells."""
    nx, ny, nz = cells.shape
    carried = np.zeros(cells.shape, np.bool_)
    for i in prange(nx):
        for j in range(ny):
            base, empty = False, 0
            for k in range(nz):
                kind = cells[i, j, k]
                if kind == WALL:
                    base, empty = True, 0
                elif kind == SNOW:
                    if base:
                        carried[i, j, k], empty = True, 0
                else:
                    empty += 1
                    if empty > gap:
                        base = False
    return carried


@njit(cache=True)
def chance(a, b, c, salt):
    """0..1 from three whole numbers, always the same."""
    n = (a * 73856093) ^ (b * 19349663) ^ (c * 83492791) ^ (salt * 2654435761)
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 16)) * 1103515245) & 0xFFFFFFFF
    return ((n ^ (n >> 15)) & 0xFFFFFF) / 16777216.


@njit(parallel=True, cache=True)
def pieces_by_weak_planes(where, start, spacing):
    """For each cell the nearest of scattered seeds, as three whole numbers packed in one; the same in every block and at every check."""
    names = np.zeros(len(where), np.int64)
    for n in prange(len(where)):
        p = (where[n, 0] + start[0], where[n, 1] + start[1], where[n, 2] + start[2])
        box = (p[0] // spacing, p[1] // spacing, p[2] // spacing)
        nearest = 1e18
        for a in range(box[0] - 1, box[0] + 2):
            for b in range(box[1] - 1, box[1] + 2):
                for c in range(box[2] - 1, box[2] + 2):
                    away = ((a + chance(a, b, c, 3)) * spacing - p[0]) ** 2 + ((b + chance(a, b, c, 4)) * spacing - p[1]) ** 2 \
                        + ((c + chance(a, b, c, 5)) * spacing - p[2]) ** 2
                    if away < nearest:
                        nearest, names[n] = away, ((a + 64) << 40) + ((b + 64) << 20) + c + 64
    return names


def neighbours(mask):
    """For every cell how many of its six faces touch the mask."""
    count = np.zeros(mask.shape, np.uint8)
    for axis in range(3):
        ahead = [slice(None)] * 3
        behind = [slice(None)] * 3
        ahead[axis], behind[axis] = slice(1, None), slice(None, -1)
        count[tuple(ahead)] += mask[tuple(behind)]
        count[tuple(behind)] += mask[tuple(ahead)]
    return count


@njit(parallel=True, cache=True)
def distance_to(held, where, farthest=40):
    """Cells sideways, at the same height, from each cell in `where` to the nearest one of the mask; searched ring by ring."""
    nx, ny, _ = held.shape
    away = np.full(len(where), float(farthest))
    for n in prange(len(where)):
        i, j, k = where[n]
        for ring in range(1, farthest):
            if ring > away[n]:
                break
            for t in range(-ring, ring + 1):
                for a, b in ((i + ring, j + t), (i - ring, j + t), (i + t, j + ring), (i + t, j - ring)):
                    if 0 <= a < nx and 0 <= b < ny and held[a, b, k]:
                        away[n] = min(away[n], ((a - i) ** 2 + (b - j) ** 2) ** .5)
    return away


def failing(cells, carried, start, cell_m, weather):
    """Mask of the snow cells that cannot hold."""
    snow = cells == SNOW
    hanging = snow & ~carried
    failed = np.zeros(cells.shape, bool)
    where = np.argwhere(hanging)
    if not len(where):
        return failed
    names = pieces_by_weak_planes(where, start, int(WEAK_PLANES_M / cell_m))
    index = tuple(where.T)
    clots, count = ndimage.label(hanging, structure=np.ones((3, 3, 3)))         # clots that do not touch stand or fall alone
    clots = clots[tuple(where.T)].astype(np.int64)
    places, place = np.unique(names, return_inverse=True)
    kinds, group = np.unique(place * (count + 1) + clots, return_inverse=True)
    kinds = places[kinds // (count + 1)]
    weight_n = np.bincount(group) * weather.density * GRAVITY * cell_m ** 3
    root = neighbours(carried)[index]
    wall = neighbours(cells == WALL)[index]
    face = cell_m ** 2
    root_area, wall_area = np.bincount(group, root) * face, np.bincount(group, wall) * face
    # Bending at the root: weight times lever against the section that joins the piece to carried snow.
    lever = distance_to(carried | (cells == WALL), where) * cell_m
    lever = np.bincount(group, np.minimum(lever, 1.)) / np.bincount(group)
    height = np.where(root > 0, where[:, 2], np.nan)
    low, high = np.full(len(weight_n), np.inf), np.full(len(weight_n), -np.inf)
    np.fmin.at(low, group, height)
    np.fmax.at(high, group, height)
    root_height = np.where(np.isfinite(low), (high - low + 1) * cell_m, 0)
    strength = tensile_strength_pa(weather.density)
    grip = weather.adhesion_pa * np.exp(1.5 * (np.array([chance(int(n >> 40), int(n >> 20 & 0xFFFFF), int(n & 0xFFFFF), 6) for n in kinds]) - .5))
    shear = weight_n / (grip * wall_area + .5 * strength * root_area + 1e-9)
    bending = weight_n * lever / (strength * root_area * root_height / 6 + grip * wall_area * .05 + 1e-9)
    failed[index] = (np.maximum(shear, bending) > 1)[group]
    # Whatever no longer touches wall or carried snow falls as well.
    labels, _ = ndimage.label((snow & ~failed) | (cells == WALL), structure=np.ones((3, 3, 3)))
    held = np.zeros(labels.max() + 1, bool)
    held[np.unique(labels[(cells == WALL) | carried])] = True
    return failed | (snow & ~failed & ~held[labels])


def blocks(shape, size, margin):
    """Boxes that tile a grid: (inner slices, slices with margin, inner slices within those)."""
    for corner in itertools.product(*(range(0, n, size) for n in shape)):
        inner = tuple(slice(a, min(a + size, n)) for a, n in zip(corner, shape))
        outer = tuple(slice(max(p.start - margin, 0), min(p.stop + margin, n)) for p, n in zip(inner, shape))
        yield inner, outer, tuple(slice(p.start - q.start, p.stop - q.start) for p, q in zip(inner, outer))


def break_off(cells, cell_m, weather):
    """Take away what cannot hold, block by block, and return its cells (n, 3) so that it can fall."""
    carried = carried_cells(cells, 2)
    pieces = [np.zeros((0, 3), int)]
    for inner, outer, within in blocks(cells.shape, 240, 40):
        if ((cells[inner] == SNOW) & ~carried[inner]).any():
            start = np.array([part.start for part in outer])
            failed = failing(cells[outer], carried[outer], start, cell_m, weather)[within]
            pieces.append(np.argwhere(failed) + [part.start for part in inner])
    pieces = np.concatenate(pieces)
    cells[tuple(pieces.T)] = AIR
    return pieces
