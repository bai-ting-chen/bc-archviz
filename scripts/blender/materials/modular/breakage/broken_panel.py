"""Builds a panel broken by its cracks as real pieces: glaze, bare clay where it has flaked, clay on the broken edges, cement behind what is gone."""
import numpy as np

from materials.modular.breakage.broken_piece import Breakage, CEMENT, CLAY, GLAZE, flake_depths, piece_borders, piece_moves
from materials.modular.breakage.panel_cut import cut_panel

UNDER_CERAMIC_M = .004          # the cement patch reaches so far under the ceramic that still stands
PATCH_CORNERS = np.array([[0., 0.], [1., 0.], [1., 1.], [0., 1.]])


class _Parts:
    """Collects the points, faces and fields of one broken panel."""

    def __init__(self, panels, i):
        self.panels, self.i, self.count = panels, i, 0
        self.points, self.faces, self.materials, self.uv, self.edge = [], [], [], [], []

    def add(self, points, faces, material, uv, edge):
        """`points` in the world, `uv` on the panel, `edge`: distance to the panel's edge."""
        self.points.append(points)
        self.faces.append(faces + self.count)
        self.materials.append(np.full(len(faces), material))
        self.uv.append(uv)
        self.edge.append(edge)
        self.count += len(points)

    def add_on_piece(self, at, below, move, faces, material):
        """Points `at` of the flat panel, `below` its face, moved with their piece."""
        panels, i = self.panels, self.i
        face, edge = panels.points(i, at[:, 0], at[:, 1])
        slide = move.slide[0] * panels.u_axis[i] / panels.width[i] + move.slide[1] * panels.v_axis[i] / panels.height[i]
        raised = move.lift + (at - move.middle) @ move.tilt - below
        self.add(face + slide + raised[:, None] * panels.normal[i], faces, material, at, edge)

    def arrays(self):
        panels, i, uv = self.panels, self.i, np.concatenate(self.uv)
        attributes = {"tile-uv": uv, "stain-uv": panels.stain_uv(i, *uv.T), "tile-random": np.tile(panels.random[i], (self.count, 1)),
                      "edge-m": np.concatenate(self.edge), "exposure": np.full(self.count, panels.exposure[i])}
        return np.concatenate(self.points), np.concatenate(self.faces), np.concatenate(self.materials), attributes


def _add_glaze(parts, cut, chosen, move, rim, thickness):
    """Standing glaze with the panel's own rim. Both share their points, as on whole panels, so the light rolls over the edge."""
    used, local = np.unique(cut.triangles[chosen], return_inverse=True)
    start, end = np.searchsorted(used, rim).T
    back_start, back_end = start + len(used), end + len(used)
    walls = np.concatenate([np.stack([back_start, back_end, end], 1), np.stack([back_start, end, start], 1)])
    parts.add_on_piece(cut.points[np.tile(used, 2)], np.repeat([0., thickness], len(used)), move, np.concatenate([local.reshape(-1, 3), walls]), GLAZE)


def _add_piece(parts, cut, number, move, size, thickness, breakage, rng):
    of_piece = cut.piece == number
    depths = flake_depths(cut, of_piece, breakage, rng)
    borders = list(piece_borders(cut, of_piece, size))
    rim = np.array([edge for edge, top_is_clay, kind in borders if kind == "rim" and not top_is_clay], int).reshape(-1, 2)
    if (of_piece & ~cut.is_flaked).any():
        _add_glaze(parts, cut, of_piece & ~cut.is_flaked, move, rim, thickness)
    if (of_piece & cut.is_flaked).any():
        used, local = np.unique(cut.triangles[of_piece & cut.is_flaked], return_inverse=True)
        parts.add_on_piece(cut.points[used], depths[used], move, local.reshape(-1, 3), CLAY)
    for edge, top_is_clay, kind in borders:
        if kind == "rim" and not top_is_clay:
            continue
        start, end = edge
        top = depths[[start, end]] if top_is_clay else np.zeros(2)
        bottom = depths[[start, end]] if kind == "lip" else np.full(2, thickness)
        parts.add_on_piece(cut.points[[start, end, end, start]], np.concatenate([bottom, top[::-1]]), move, np.array([[0, 1, 2], [0, 2, 3]]), CLAY)


def _cement_corners(size, gone, joint):
    """Corners on the panel of the cement behind its lost part: under the ceramic that still stands, and across the joint where the edge is gone."""
    lower = np.where(gone.min(0) < 1e-4, -joint, gone.min(0) - UNDER_CERAMIC_M)
    upper = np.where(gone.max(0) > size - 1e-4, size + joint, gone.max(0) + UNDER_CERAMIC_M)
    return lower + PATCH_CORNERS * (upper - lower)


def broken_panel(panels, i, damage, breakage=Breakage(), seed=0):
    """Points, triangles, material of each triangle and point attributes of panel i of a HungPanels, broken by `damage`."""
    rng = np.random.default_rng([seed, i])
    size, fit = np.array(panels.face_size(i)), panels.fit
    cut = cut_panel(size, damage, fit.rim_radius)
    parts = _Parts(panels, i)
    for number, move in piece_moves(cut, breakage, rng).items():
        _add_piece(parts, cut, number, move, size, fit.thickness, breakage, rng)
    if len(cut.gone):
        at = _cement_corners(size, cut.gone, fit.joint)
        parts.add(panels.wall_points(i, *at.T, breakage.cement_share * fit.thickness), np.array([[0, 1, 2], [0, 2, 3]]), CEMENT, at, np.zeros(4))
    return parts.arrays()


def broken_panels(panels, damages, breakage=Breakage(), seed=0):
    """All broken panels as one set of arrays; `damages`: panel number -> Damage."""
    parts = [broken_panel(panels, i, damage, breakage, seed) for i, damage in damages.items()]
    starts = np.cumsum([0] + [len(part[0]) for part in parts])
    return (np.concatenate([part[0] for part in parts]), np.concatenate([part[1] + start for part, start in zip(parts, starts)]),
            np.concatenate([part[2] for part in parts]), {key: np.concatenate([part[3][key] for part in parts]) for key in parts[0][3]})
