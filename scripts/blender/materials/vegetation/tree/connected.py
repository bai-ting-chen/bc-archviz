"""Which points of a mesh hang together, and which points lie near others. Used with and without Blender."""
import numpy as np


def joined_points(count, groups):
    """One number per point: the lowest point it is joined to. groups: rows of points that belong together, such as faces or edges."""
    label = np.arange(count)
    while True:
        lowest = label[groups].min(1)
        fresh = label.copy()
        for column in groups.T:
            np.minimum.at(fresh, column, lowest)
        fresh = fresh[fresh]
        if np.array_equal(fresh, label):
            return label
        label = fresh


def near_any(points, others, reach_m):
    """True for every point with one of the others within reach. Compares only points in neighbouring cells of that size."""
    origin = np.minimum(points.min(0), others.min(0))-2*reach_m
    cell, other_cell = (np.floor((items-origin)/reach_m).astype(np.int64) for items in (points, others))
    size = np.maximum(cell.max(0), other_cell.max(0))+2
    key, other_key = (items[:, 0]*size[1]*size[2]+items[:, 1]*size[2]+items[:, 2] for items in (cell, other_cell))
    order = np.argsort(other_key)
    other_key, others = other_key[order], others[order]
    near = np.zeros(len(points), bool)
    for x, y, z in np.ndindex(3, 3, 3):
        wanted = key+(x-1)*size[1]*size[2]+(y-1)*size[2]+z-1
        first, end = np.searchsorted(other_key, wanted), np.searchsorted(other_key, wanted, "right")
        for step in range(int((end-first).max(initial=0))):
            open_ones = np.flatnonzero(~near & (first+step < end))
            distance_m = np.linalg.norm(points[open_ones]-others[first[open_ones]+step], axis=1)
            near[open_ones[distance_m <= reach_m]] = True
    return near
