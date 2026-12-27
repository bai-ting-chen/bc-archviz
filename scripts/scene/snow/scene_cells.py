"""Closed meshes as cells for the snowfall: solids by counting crossings along each plan cell, thin parts by their skin."""
import numpy as np

from .snowfall import WALL


def axes(low, high, cell_m):
    """Middles of the cells along x, y and z between two corners of a box (metres)."""
    return tuple(np.arange(int(round((b - a) / cell_m))) * cell_m + a + cell_m / 2 for a, b in zip(low, high))


def add_mesh(cells, corners, cell_m, points, triangles):
    """Mark one closed solid as wall; give every bar of a railing by itself. `corners`: the axes of the cells (see `axes`). A solid thinner than
    two cells keeps its skin, so that bars and sheets do not vanish."""
    points = np.asarray(points, float)
    if min(np.ptp(points, axis=0)) < 2 * cell_m:
        _mark_skin(cells, corners, cell_m, points[triangles])
    _fill(cells, corners, points[triangles])


def _fill(cells, corners, faces):
    """Cells between the first and second, third and fourth ... surface that an upright line through their middle crosses."""
    x, y, z = corners
    found = []
    for a, b, c in faces:
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(area) < 1e-14:
            continue
        i = np.arange(*np.searchsorted(x, (min(a[0], b[0], c[0]), max(a[0], b[0], c[0]))))
        j = np.arange(*np.searchsorted(y, (min(a[1], b[1], c[1]), max(a[1], b[1], c[1]))))
        if not len(i) or not len(j):
            continue
        # A hair off the middle, so that no line runs exactly along an edge shared by two faces.
        p, q = x[i][:, None] + 1.7e-7, y[j][None] + 3.1e-7
        v = ((p - a[0]) * (c[1] - a[1]) - (q - a[1]) * (c[0] - a[0])) / area
        w = ((b[0] - a[0]) * (q - a[1]) - (b[1] - a[1]) * (p - a[0])) / area
        m, n = np.nonzero((v >= 0) & (w >= 0) & (v + w <= 1))
        height = a[2] + v[m, n] * (b[2] - a[2]) + w[m, n] * (c[2] - a[2])
        found.append(np.stack([i[m] * len(y) + j[n], height], 1))
    if not found:
        return
    crossings = np.concatenate(found)
    crossings = crossings[np.lexsort((crossings[:, 1], crossings[:, 0]))]
    columns, first, count = np.unique(crossings[:, 0].astype(np.int64), return_index=True, return_counts=True)
    for column, start, number in zip(columns, first, count):
        heights = crossings[start:start + number - number % 2, 1]
        for bottom, top in zip(heights[::2], heights[1::2]):
            cells[column // len(y), column % len(y), slice(*np.searchsorted(z, (bottom, top)))] = WALL


def _mark_skin(cells, corners, cell_m, faces):
    """Cells that the faces themselves pass through."""
    low = np.array([axis[0] - cell_m / 2 for axis in corners])
    for a, b, c in faces:
        count = int(np.ceil(max(np.linalg.norm(b - a), np.linalg.norm(c - a), np.linalg.norm(c - b)) / cell_m * 1.5)) + 1
        v, w = (values.ravel() for values in np.meshgrid(*(np.linspace(0, 1, count),) * 2))
        inside = v + w <= 1
        places = np.floor((a + v[inside, None] * (b - a) + w[inside, None] * (c - a) - low) / cell_m + 1e-6).astype(int)
        places = places[((places >= 0) & (places < cells.shape)).all(1)]
        cells[tuple(places.T)] = WALL
