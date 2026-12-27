"""From cells to a surface: the pile settles, the crown rounds, the crumbs stay."""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from numba import njit, prange, set_num_threads
from scipy import ndimage
from scipy.spatial import cKDTree
from skimage import measure

from .snow_strength import blocks, carried_cells, chance
from .snowfall import SNOW, WALL

GRAIN = 1.2          # spread of the weight of single clumps
SETTLED_M, CROWN_M = .007, .020      # reach of the smoothing in lying snow, in its body and on its crown
FLANK_SETTLED_M = .0044              # the same on its flanks, where the lumps it fell in still show
FLANK_M, RIM_M = .055, .018          # how far a cap reaches beyond what carries it; loose skin that sinters into it
EVENED_M, FLANK_EVENED_M = .028, .006   # the same lengthwise, along a rail or ledge, on the crown and on the flanks
CRUMB_M = .012                       # height of the crumbly fringe where a pile meets what carries it
SPECK_CELLS = 700                    # clots of so many cells (90 cm3) all stay, smaller ones less and less
SKIN_CELLS = 12                      # farthest that smoothing carries the surface beyond the last cell of snow
HANGING_CELLS = .8                   # the same for clots, in cells of the mesh grid


def blurred(snow, wall, sigma):
    """Share of snow in the open space around a cell; walls count for neither side, so snow meets them flush."""
    return ndimage.gaussian_filter(snow, sigma) / np.maximum(ndimage.gaussian_filter(1 - wall, sigma), .02)


@njit(parallel=True, cache=True)
def sintered(cells, carried, rounds=5):
    """Lying snow after some hours: points and thin spikes waste away, narrow pits fill. Clots that hang on a wall keep their form."""
    nx, ny, nz = cells.shape
    now = cells.copy()
    for _ in range(rounds):
        after = now.copy()
        for i in prange(1, nx - 1):
            for j in range(1, ny - 1):
                for k in range(1, nz - 1):
                    if now[i, j, k] == WALL or not (carried[i, j, k] or carried[i, j, k - 1]):
                        continue
                    full = 0
                    for a in range(i - 1, i + 2):
                        for b in range(j - 1, j + 2):
                            for c in range(k - 1, k + 2):
                                full += now[a, b, c] != 0
                    if now[i, j, k] == SNOW and full <= 11:
                        after[i, j, k] = 0
                    elif now[i, j, k] == 0 and full >= 17:
                        after[i, j, k] = SNOW
        now = after
    return now


@njit(parallel=True, cache=True)
def depth_below(cells, carried):
    """For carried cells the number of snow cells under them down to their base, else 0."""
    nx, ny, nz = cells.shape
    below = np.zeros(cells.shape, np.uint16)
    for i in prange(nx):
        for j in range(ny):
            count = 0
            for k in range(nz):
                if cells[i, j, k] == WALL:
                    count = 0
                elif carried[i, j, k]:
                    count += 1
                    below[i, j, k] = count
    return below


def sinking_cells(below, settled_share):
    """How far each cell sinks: carried snow by its height over its base, a lip or crumb with the carried snow beside it."""
    distance, index = ndimage.distance_transform_edt(below == 0, sampling=(1, 1, 3), return_indices=True)
    return ndimage.gaussian_filter(below[tuple(index)].astype(np.float32) * settled_share * np.exp(-distance / 8).astype(np.float32), 1.5)


@njit(parallel=True, cache=True)
def clumps(cells, start):
    """Snow at half the cell size, every clump and every eighth of it with its own weight. The weights depend on the place in the whole
    scene (`start`: first cell of this block), so neighbouring blocks agree."""
    nx, ny, nz = cells.shape
    fine = np.zeros((2 * nx, 2 * ny, 2 * nz), np.float32)
    for i in prange(2 * nx):
        for j in range(2 * ny):
            for k in range(2 * nz):
                if cells[i // 2, j // 2, k // 2] == SNOW:
                    a, b, c = i + 2 * start[0], j + 2 * start[1], k + 2 * start[2]
                    fine[i, j, k] = (1 + GRAIN * (chance(a // 2, b // 2, c // 2, 1) - .5)) * (1 + GRAIN * (chance(a, b, c, 2) - .5))
    return fine


def pile_and_rim(snow, wall, below, cell_m):
    """Mask of the piles: dense snow on or close to snow that stands on something, with its overhanging flanks and the loose clumps on its skin."""
    carried = np.repeat(np.repeat(np.repeat(below > 0, 2, 0), 2, 1), 2, 2)
    close = ndimage.distance_transform_edt(~carried).astype(np.float32) * cell_m / 2 < FLANK_M
    body = (blurred(snow, wall, SETTLED_M / cell_m * 2) > .45) & close
    return ndimage.distance_transform_edt(~body).astype(np.float32) * cell_m / 2 < RIM_M


def near_base(below, cell_m):
    """1 at the lowest snow of a pile, fading to 0 at CRUMB_M from it."""
    distance_m = ndimage.distance_transform_edt(below != 1).astype(np.float32) * cell_m
    return ndimage.zoom(np.clip(1 - distance_m / CRUMB_M, 0, 1), 2, order=1, grid_mode=True, mode="nearest")


def along_arm(snow, wall, turned, sigma):
    """Even out the snow along the rail or ledge that carries it: a gust fills hollows and clips heaps lengthwise first.

    `turned`: per plan cell 0 where the ledge runs along the first axis, 1 where along the second, between them at a corner."""
    evened = np.zeros_like(snow)
    for axis, share in enumerate((1 - turned, turned)):
        if share.any():
            evened += share[:, :, None] * ndimage.gaussian_filter1d(snow, sigma, axis=axis) / np.maximum(ndimage.gaussian_filter1d(1 - wall, sigma, axis=axis), .02)
    return evened * (1 - wall)


def without_specks(cells, carried):
    """Drop the clots on walls and bars (clinging_grains and bar_ridges draw those) and, the smaller the likelier, the crumbs on lying snow."""
    labels, count = ndimage.label((cells == SNOW) & ~carried, structure=np.ones((3, 3, 3)))
    size = np.bincount(labels.ravel(), minlength=count + 1)
    luck = np.random.default_rng(8).random(count + 1)
    on_pile = np.zeros(count + 1, bool)
    on_pile[np.unique(labels[ndimage.binary_dilation(carried)])] = True
    gone = (luck > (size / SPECK_CELLS) ** 1.5) | ~on_pile
    gone[0] = False
    cells = cells.copy()
    cells[gone[labels]] = 0
    return cells


def block_surface(cells, below, start, cell_m, settled_share, turned):
    """Points (fine cells of this block) and triangles."""
    wall = np.repeat(np.repeat(np.repeat((cells == WALL).astype(np.float32), 2, 0), 2, 1), 2, 2)
    sink = 2 * ndimage.zoom(sinking_cells(below, settled_share), 2, order=1, grid_mode=True, mode="nearest")
    snow = sunk(clumps(cells, start), sink) * (1 - wall)
    lying = snow * pile_and_rim(snow, wall, below, cell_m)
    # Lying snow settles and sinters: its surface keeps no bump much shorter than SETTLED_M, its crown even less (measured on outlines of real
    # caps). Clots and crumbs that hang on something keep the form they grew with.
    hanging = snow - lying
    evened = along_arm(lying, wall, turned, EVENED_M / cell_m * 2)
    settled = blurred(evened, wall, SETTLED_M / cell_m * 2)
    flank = blurred(along_arm(lying, wall, turned, FLANK_EVENED_M / cell_m * 2), wall, FLANK_SETTLED_M / cell_m * 2)
    crown = blurred(evened, wall, CROWN_M / cell_m * 2)
    slope = np.gradient(settled)      # of the calm body: lumps on a flank do not count as crown
    upward = np.clip(-slope[2] / (np.sqrt(sum(part ** 2 for part in slope)) + 1e-4), 0, 1)
    fringe = near_base(below, cell_m) * (1 - upward)
    lying = flank + (crown - flank) * np.sqrt(upward)       # the crown rounds over the shoulder
    lying += (blurred(snow, wall, HANGING_CELLS) - lying) * fringe
    lying += np.clip((settled - .62) / .15, 0, 1)           # pores inside the pile are no surface
    field = np.maximum(lying, blurred(hanging, wall, HANGING_CELLS))
    if field.max() < .5:
        return np.zeros((0, 3), np.float32), np.zeros((0, 3), np.int64)
    points, faces, *_ = measure.marching_cubes(np.pad(field, 1), .5)
    return points - .5, faces               # field values sit at the centres of the fine cells


def around_snow(cells, place, margin=36):
    """The part of a block that holds its snow, with a margin beyond the reach of every filter; the rest is empty air or solid wall."""
    snow = cells[place] == SNOW
    tight = []
    for axis, part in enumerate(place):
        filled = np.flatnonzero(snow.any(tuple(other for other in range(3) if other != axis)))
        tight.append(slice(max(part.start, part.start + int(filled[0]) - margin), min(part.stop, part.start + int(filled[-1]) + 1 + margin)))
    return tuple(tight)


def visible_part(job):
    """One block's points (cells of the whole scene) and the faces that belong to it."""
    cells, below, inner, start, shape, cell_m, settled_share, turned = job
    points, faces = block_surface(cells, below, start, cell_m, settled_share, turned)
    if not len(faces):
        return points, faces
    middle = points[faces].mean(1) / 2 + start
    # At the ends of the scene the cut faces belong to the last block.
    low = [part.start if part.start else -9 for part in inner]
    high = [part.stop if part.stop < n else n + 9 for part, n in zip(inner, shape)]
    faces = faces[np.all((middle >= low) & (middle < high), 1)]
    used, faces = np.unique(faces, return_inverse=True)
    return points[used] / 2 + start, faces.reshape(-1, 3)


def _grown(place, shape, cells=SKIN_CELLS):
    """The box `place` with a rim of `cells` on every side."""
    return tuple(slice(max(part.start - cells, 0), min(part.stop + cells, n)) for part, n in zip(place, shape))


def stitched(points, faces, reach=.4):
    """New number for every point: along the seams between blocks, open edges that nearly meet become one (`reach` in cells)."""
    edges = np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), 1).astype(np.int64)
    edge, uses = np.unique((edges[:, 0] << 32) + edges[:, 1], return_counts=True)
    open_edges = edge[uses == 1]
    loose = np.unique(np.concatenate([open_edges >> 32, open_edges & 0xFFFFFFFF]))
    number = np.arange(len(points))
    for a, b in sorted(cKDTree(points[loose]).query_pairs(reach)) if len(loose) else ():
        number[loose[b]] = number[loose[a]]
    return number


def surface(cells, cell_m, weather, turned=None, workers=6):
    """Points (m, from the scene's first corner) and outward triangles of all snow, block by block and welded. `turned`: see `along_arm`."""
    turned = np.zeros(cells.shape[:2], np.float32) if turned is None else turned
    cells = without_specks(cells, carried_cells(cells, 2))
    cells = sintered(cells, carried_cells(cells, 2))
    below = depth_below(cells, carried_cells(cells, 2))
    # Smoothing carries snow a few cells on: a block without any still holds the skin of its neighbour's.
    places = ((inner, around_snow(cells, outer)) for inner, outer, _ in blocks(cells.shape, 130, 36) if (cells[_grown(inner, cells.shape)] == SNOW).any())
    jobs = ((cells[outer].copy(), below[outer].copy(), inner, np.array([part.start for part in outer]), cells.shape, cell_m, weather.settled_share,
             np.repeat(np.repeat(turned[outer[:2]], 2, 0), 2, 1)) for inner, outer in places)
    all_points, all_faces, count = [], [], 0
    with ProcessPoolExecutor(workers, initializer=set_num_threads, initargs=(2,)) as pool:
        for points, faces in pool.map(visible_part, jobs):
            all_points.append(points)
            all_faces.append(faces + count)
            count += len(points)
    if not count:
        return np.zeros((0, 3)), np.zeros((0, 3), np.int64)
    points, faces = np.concatenate(all_points), np.concatenate(all_faces)
    keys = np.round(points * 512).astype(np.int64) + 8192
    _, first, place = np.unique((keys[:, 0] << 42) + (keys[:, 1] << 21) + keys[:, 2], return_index=True, return_inverse=True)
    points, faces = points[first], place[faces]
    faces = stitched(points, faces)[faces]
    faces = faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])]
    return points * cell_m, faces[:, ::-1]


@njit(parallel=True, cache=True)
def sunk(field, sink):
    """The field after every cell has moved down by `sink` cells (linear between two)."""
    out = np.zeros_like(field)
    nx, ny, nz = field.shape
    for i in prange(nx):
        for j in range(ny):
            for k in range(nz):
                source = k + sink[i, j, k]
                low = int(source)
                if low + 1 < nz:
                    out[i, j, k] = field[i, j, low] * (low + 1 - source) + field[i, j, low + 1] * (source - low)
    return out
