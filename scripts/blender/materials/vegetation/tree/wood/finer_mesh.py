"""Cut some triangles of a mesh finer, without gaps to the others, and round them by their normals. Plain arrays, no Blender.

A new corner is known by the triangle it lies on and three weights, so every value of the old mesh can be read there."""
from typing import NamedTuple

import numpy as np

ROUNDING = .55                          # 0 leaves the cut triangles flat; at .55 eight sides come out as a circle


class Cut(NamedTuple):
    """The new mesh, told in terms of the old one."""
    parent: np.ndarray                  # old triangle of each new one
    weights: np.ndarray                 # new triangles x 3 corners x weight of the 3 corners of the parent
    faces: np.ndarray                   # new triangles, numbering new points
    first: np.ndarray                   # for every new point one new corner (triangle * 3 + corner) that lies on it

    def at_corners(self, values):
        """Values given at the corners of the old triangles (n x 3 x ...), at the corners of the new ones."""
        return np.einsum("fck,fk...->fc...", self.weights, values[self.parent])

    def at_points(self, values, old_faces):
        """Values given at the old points, at the new ones."""
        face, corner = np.divmod(self.first, 3)
        return np.einsum("pk,pk...->p...", self.weights[face, corner], values[old_faces[self.parent[face]]])


def edge_keys(faces, count):
    """One number for the edge that starts at each corner, the same from both sides."""
    after = np.roll(faces, -1, axis=1)
    return np.minimum(faces, after).astype(np.int64)*count+np.maximum(faces, after)


def grid(cuts):
    """Weights, in steps of 1/cuts, of the corners of all small triangles in one."""
    at = lambda i, j: (cuts-i-j, i, j)
    upright = [(at(i, j), at(i+1, j), at(i, j+1)) for i in range(cuts) for j in range(cuts-i)]
    between = [(at(i+1, j), at(i+1, j+1), at(i, j+1)) for i in range(cuts-1) for j in range(cuts-1-i)]
    return np.array(upright+between)


def cut_finer(faces, chosen, cuts):
    """Every chosen triangle becomes cuts x cuts; a neighbour with one cut edge becomes a fan, one with more is cut as well."""
    keys, chosen = edge_keys(faces, faces.max()+1), chosen.copy()
    while True:
        split = np.isin(keys, np.unique(keys[chosen]))
        more = ~chosen & (split.sum(1) > 1)
        if not more.any():
            break
        chosen |= more
    fan, whole = np.flatnonzero(~chosen & split.any(1)), np.flatnonzero(~chosen & ~split.any(1))
    small, inside, step = grid(cuts), np.flatnonzero(chosen), np.arange(cuts)
    fans = np.zeros((len(fan), cuts, 3, 3), int)
    row, start = np.arange(len(fan))[:, None], split[fan].argmax(1)[:, None]
    after = (start+1) % 3
    fans[row, step, 0, start], fans[row, step, 0, after] = cuts-step, step
    fans[row, step, 1, start], fans[row, step, 1, after] = cuts-step-1, step+1
    fans[row, step, 2, (start+2) % 3] = cuts
    parent = np.r_[whole, np.repeat(inside, len(small)), np.repeat(fan, cuts)]
    weights = np.concatenate([np.broadcast_to(np.eye(3, dtype=int)*cuts, (len(whole), 3, 3)), np.tile(small, (len(inside), 1, 1)), fans.reshape(-1, 3, 3)])
    # A point is the same wherever the same old points have the same weights.
    owners, shares = np.repeat(faces[parent], 3, axis=0), weights.reshape(-1, 3)
    owners = np.where(shares > 0, owners, -1)
    order = np.argsort(owners, axis=1)
    _, first, numbers = np.unique(np.c_[np.take_along_axis(owners, order, 1), np.take_along_axis(shares, order, 1)], axis=0, return_index=True, return_inverse=True)
    return Cut(parent, weights/cuts, numbers.reshape(-1, 3), first)


def rounded(cut, points, normals, faces):
    """The new points, moved towards the planes that lie on the old points (Phong tessellation): an edge lands at the same place from both sides."""
    face, corner = np.divmod(cut.first, 3)
    weights, around = cut.weights[face, corner], faces[cut.parent[face]]
    flat = np.einsum("pk,pkc->pc", weights, points[around])
    off = np.einsum("pkc,pkc->pk", points[around]-flat[:, None], normals[around])
    return flat+ROUNDING*np.einsum("pk,pk,pkc->pc", weights, off, normals[around])
