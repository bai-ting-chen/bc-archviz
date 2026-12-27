"""Ceramic panels and tiles as separate pieces of one mesh: each a quad with a joint round it, a rounded rim, its own small tilt and step.

Set out with quads in world metres, also on curved plans; the mesh carries what the glaze reads: tile-uv (metres), stain-uv, tile-random,
edge-m, exposure (numpy only)."""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class PanelFit:
    """How the pieces are made and how carefully they were hung, in metres. The defaults suit large open-jointed facade panels."""
    joint: float = .007
    thickness: float = .012
    rim_radius: float = .0018       # at most a sixth of the thickness
    corner_offset: float = .0011    # each corner off the plane, one sigma
    step: float = .0009             # whole piece in or out, one sigma
    shift: float = .0007            # in the plane, one sigma
    camber: float = .0004           # bow of the face over its length


# Positions across a panel: rim points in rim radii from each edge, then even shares of the face. The last two lie on the flat:
# they end the curve of the rim, and beyond them (11 mm) the glaze no longer asks how far the edge is.
RIM_SHARES = np.array([0., .3, 1., 1.6, 6.])
FACE_SHARES = np.linspace(0, 1, 6)[1:-1]


def sample_lines(length_m, rim_radius_m):
    """Positions of the mesh lines across a face, from edge to edge."""
    rim = RIM_SHARES * np.clip(rim_radius_m, 1e-5, length_m * FACE_SHARES[0] / RIM_SHARES[-1] / 1.1)       # the rim's lines stay outside the first line of the face
    return np.concatenate([rim, FACE_SHARES * length_m, length_m - rim[::-1]])


def _rim_drop(distance_m, radius_m):
    """How far the rounded rim lies behind the face at a distance from the edge."""
    if radius_m <= 0:
        return np.zeros_like(distance_m)
    inside = np.clip(distance_m / radius_m, 0, 1)
    return radius_m * (1 - np.sqrt(1 - (1 - inside) ** 2))


class HungPanels:
    """All panels as they hang: each with its own tilt, step, shift, bow and random numbers. `quads`: (n, 4, 3), counter-clockwise seen
    from outside, from the lower left. `exposure`: (n,) 1 on open faces, less where grime stays."""

    def __init__(self, quads, exposure, fit=PanelFit(), seed=7):
        rng = np.random.default_rng(seed)
        self.quads, self.exposure, self.fit = np.asarray(quads, float), np.asarray(exposure, float), fit
        count = len(self.quads)
        self.u_axis, self.v_axis = self.quads[:, 1] - self.quads[:, 0], self.quads[:, 3] - self.quads[:, 0]
        self.width, self.height = np.linalg.norm(self.u_axis, axis=1), np.linalg.norm(self.v_axis, axis=1)
        self.normal = np.cross(self.u_axis, self.v_axis)
        self.normal /= np.linalg.norm(self.normal, axis=1)[:, None]
        self.off = rng.normal(0, fit.corner_offset, (count, 4))
        self.step = rng.normal(0, fit.step, count)
        self.shift = rng.normal(0, fit.shift, (count, 2))
        self.camber = rng.normal(0, fit.camber, (count, 2))
        self.random = rng.random((count, 3))
        self.stain_place = np.zeros((count, 4))         # where the panel lies in the stain image (left, lower, width, height as shares); none: a clean spot

    def stain_uv(self, i, a, b):
        """Coordinates in the stain image of points on panel i."""
        size = np.array(self.face_size(i))
        return self.stain_place[i, :2] + np.stack([a, b], -1) / size * self.stain_place[i, 2:]

    def face_size(self, i):
        """Width and height of the ceramic itself, without the joint."""
        return self.width[i] - self.fit.joint, self.height[i] - self.fit.joint

    def _corner_weights(self, i, a, b):
        p, q = (a + self.fit.joint / 2) / self.width[i], (b + self.fit.joint / 2) / self.height[i]
        return p, q, np.stack([(1 - p) * (1 - q), p * (1 - q), p * q, (1 - p) * q], -1)

    def wall_points(self, i, a, b, behind_m):
        """World points of the wall `behind_m` behind the set-out of panel i; it does not share the panel's tilt. Also beyond the panel's edge."""
        return self._corner_weights(i, a, b)[2] @ self.quads[i] - behind_m * self.normal[i]

    def points(self, i, a, b):
        """World points of the face of panel i at `a` along and `b` up from its lower left corner, and their distance to its edge."""
        fit, (along, up) = self.fit, self.face_size(i)
        p, q, weights = self._corner_weights(i, a, b)
        near_a, near_b = np.minimum(a, along - a), np.minimum(b, up - b)
        drop = _rim_drop(near_a, fit.rim_radius) + _rim_drop(near_b, fit.rim_radius)
        rise = weights @ self.off[i] + self.step[i] - drop + self.camber[i, 0] * (1 - (2 * p - 1) ** 2) + self.camber[i, 1] * (1 - (2 * q - 1) ** 2)
        shift = self.shift[i, 0] * self.u_axis[i] / self.width[i] + self.shift[i, 1] * self.v_axis[i] / self.height[i]
        return weights @ self.quads[i] + rise[..., None] * self.normal[i] + shift, np.minimum(near_a, near_b)


def panel_arrays(panels, chosen):
    """Vertices, quad faces and point attributes of the whole panels numbered in `chosen`."""
    fit, side = panels.fit, 2 * len(RIM_SHARES) + len(FACE_SHARES)
    border, per_panel = _border(side), side * side + 4 * side
    points, edge = np.empty((len(chosen), per_panel, 3)), np.empty((len(chosen), per_panel))
    uv, stain_uv = np.empty((len(chosen), per_panel, 2)), np.empty((len(chosen), per_panel, 2))
    for row, i in enumerate(chosen):
        a, b = np.meshgrid(*(sample_lines(length, fit.rim_radius) for length in panels.face_size(i)), indexing="ij")
        face, near = panels.points(i, a, b)
        face, near, flat = face.reshape(-1, 3), near.ravel(), np.stack([a, b], -1).reshape(-1, 2)
        points[row] = np.vstack([face, face[border] - fit.thickness * panels.normal[i]])
        uv[row] = np.vstack([flat, flat[border]])
        stain_uv[row] = panels.stain_uv(i, *uv[row].T)
        edge[row] = np.concatenate([near, near[border]])
    faces = (_panel_faces(side, border)[None] + np.arange(len(chosen))[:, None, None] * per_panel).reshape(-1, 4)
    return points.reshape(-1, 3), faces, {"tile-uv": uv.reshape(-1, 2), "stain-uv": stain_uv.reshape(-1, 2), "tile-random": np.repeat(panels.random[chosen], per_panel, axis=0),
                                          "edge-m": edge.ravel(), "exposure": np.repeat(panels.exposure[chosen], per_panel)}


def _border(side):
    """Indices round the edge of a side x side grid, counter-clockwise."""
    index = np.arange(side * side).reshape(side, side)
    return np.concatenate([index[:, 0], index[-1, :], index[::-1, -1], index[0, ::-1]])


def _panel_faces(side, border):
    index = np.arange(side * side).reshape(side, side)
    front = np.stack([index[:-1, :-1], index[1:, :-1], index[1:, 1:], index[:-1, 1:]], -1).reshape(-1, 4)
    back = side * side + np.arange(len(border))
    following = np.roll(np.arange(len(border)), -1)
    walls = np.stack([border, back, back[following], border[following]], -1)
    walls = walls[border != border[following]]
    return np.vstack([front, walls])
