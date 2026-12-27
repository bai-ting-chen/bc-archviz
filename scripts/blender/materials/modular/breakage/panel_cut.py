"""Cuts the plan of one panel along its cracks: triangles, the piece each belongs to, and where the glaze has flaked off."""
from dataclasses import dataclass

from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
import numpy as np

from materials.modular.panels.hung_panels import sample_lines

SAME_POINT_M = 2e-6
CRUMB_M2, LOOSE_M2 = 1.2e-5, 3e-4        # smaller pieces have fallen out: any, and those that touch no edge of the panel


@dataclass
class Cut:
    """A panel's plan in pieces. `piece`: number of the piece of each triangle, -1 where nothing is left."""
    points: np.ndarray          # (n, 2), metres
    triangles: np.ndarray       # (m, 3)
    piece: np.ndarray           # (m,)
    is_flaked: np.ndarray       # (m,)
    gone: np.ndarray            # (k, 2) points of what has fallen off, empty if nothing has


def cut_panel(size, damage, rim_radius):
    """The plan of a panel of `size` (width, height) with `damage` (crack_pattern) in it."""
    size = np.asarray(size, float)
    points, triangles, is_open, is_flaked = _triangulated(size, damage, rim_radius)
    piece = _standing(points, triangles, ~is_open, damage, size)
    fallen = points[triangles[~is_open & (piece < 0)]].reshape(-1, 2)
    return Cut(points, triangles, piece, is_flaked, np.concatenate([fallen, *damage.holes]))


def _strips(damage):
    """Triangles in the panel plane that are open crack, and triangles that are flaked."""
    opened, flaked = [], []
    for crack in damage.cracks:
        along = np.gradient(crack.line, axis=0)
        left = np.stack([-along[:, 1], along[:, 0]], 1) / np.linalg.norm(along, axis=1)[:, None]
        half = crack.opening_m[:, None] / 2
        opened.append(_ribbon(crack.line + left * half, crack.line - left * half))
        for side, sign in enumerate((1, -1)):
            for share in (0., .5):          # two rows, so that the flake can dish
                rows = [crack.line + sign * left * (half + crack.flake_m[:, side:side + 1] * part) for part in (share, share + .5)]
                flaked.append(_ribbon(*rows))
    for outline in damage.crushed:
        rings = [outline.mean(0) + share * (np.vstack([outline, outline[:1]]) - outline.mean(0)) for share in (1., .7, .4, 0.)]
        flaked += [_ribbon(outer, inner) for outer, inner in zip(rings, rings[1:])]
    for outline in damage.holes:
        opened.append(np.stack([np.broadcast_to(outline.mean(0), outline.shape), outline, np.roll(outline, -1, axis=0)], 1))
    return _proper(opened), _proper(flaked)


def _ribbon(first, second):
    return np.concatenate([np.stack([first[:-1], first[1:], second[:-1]], 1), np.stack([first[1:], second[1:], second[:-1]], 1)])


def doubled_area(triangles):
    a, b = triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    return a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]


def _proper(groups):
    """All triangles counter-clockwise, without the empty ones."""
    triangles = np.concatenate([np.zeros((0, 3, 2)), *groups])
    area = doubled_area(triangles)
    triangles[area < 0] = triangles[area < 0][:, ::-1]
    return triangles[np.abs(area) > 1e-10]


def _triangulated(size, damage, rim_radius):
    """Triangulate the panel with all lines in it. Returns points, triangles and for each triangle whether it is open or flaked."""
    opened, flaked = _strips(damage)
    lines = [sample_lines(length, rim_radius) for length in size]
    ends = [[(x, 0.), (x, size[1])] for x in lines[0]] + [[(0., y), (size[0], y)] for y in lines[1]]
    corners = np.concatenate([np.concatenate([opened, flaked]).reshape(-1, 2), np.array(ends).reshape(-1, 2)])
    count = len(opened) + len(flaked)
    outlines = np.arange(3 * count).reshape(-1, 3)
    edges = np.concatenate([outlines[:, [0, 1]], outlines[:, [1, 2]], outlines[:, [2, 0]], 3 * count + np.arange(2 * len(ends)).reshape(-1, 2)])
    points, _, triangles, _, _, _ = delaunay_2d_cdt([Vector(point) for point in corners.tolist()], edges.tolist(), [], 0, SAME_POINT_M, False)
    points, triangles = np.array([tuple(point) for point in points]), np.array(triangles)
    middle = points[triangles].mean(1)
    keep = ((middle > 0) & (middle < size)).all(1) & (np.abs(doubled_area(points[triangles])) > 1e-13)
    triangles, middle = triangles[keep], middle[keep]
    is_open = inside_any(middle, opened)
    return points, triangles, is_open, inside_any(middle, flaked) & ~is_open


def inside_any(places, outlines):
    """Whether each place lies in at least one of the counter-clockwise triangles."""
    inside = np.zeros(len(places), bool)
    for start in range(0, len(outlines), 256):
        some = outlines[start:start + 256]
        within = np.ones((len(places), len(some)), bool)
        for corner in range(3):
            a, b = some[:, corner], some[:, (corner + 1) % 3]
            within &= (b[:, 0] - a[:, 0]) * (places[:, None, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (places[:, None, 0] - a[:, 0]) >= 0
        inside |= within.any(1)
    return inside


def _pieces(triangles, solid):
    """Number of the connected piece of each solid triangle, -1 for the open ones."""
    piece = np.where(solid, np.arange(len(triangles)), -1)
    edges = np.sort(triangles[:, [[0, 1], [1, 2], [2, 0]]], axis=2).reshape(-1, 2)
    owner = np.repeat(np.arange(len(triangles)), 3)
    keep = solid[owner]
    order = np.lexsort(edges[keep].T)
    edges, owner = edges[keep][order], owner[keep][order]
    same = (edges[1:] == edges[:-1]).all(1)
    first, second = owner[:-1][same], owner[1:][same]
    while True:                             # the smallest number spreads through each piece
        smaller = np.minimum(piece[first], piece[second])
        before = piece.copy()
        np.minimum.at(piece, first, smaller)
        np.minimum.at(piece, second, smaller)
        piece[solid] = piece[piece[solid]]
        if np.array_equal(before, piece):
            return piece


def _standing(points, triangles, solid, damage, size):
    """Pieces that still hang: not the crumbs, not small ones in the middle and not the ones at the places that fell off."""
    piece = _pieces(triangles, solid)
    area = np.abs(doubled_area(points[triangles])) / 2
    middle = points[triangles].mean(1)
    gone = []
    for number in np.unique(piece[solid]):
        corners = points[triangles[piece == number]].reshape(-1, 2)
        at_edge = (corners < 1e-5).any() or (corners > size - 1e-5).any()
        if area[piece == number].sum() < (CRUMB_M2 if at_edge else LOOSE_M2):
            gone.append(number)
    for place in damage.lost_at:
        nearest = piece[solid][np.argmin(np.linalg.norm(middle[solid] - place, axis=1))]
        if area[piece == nearest].sum() < .5 * area.sum():
            gone.append(nearest)
    piece[np.isin(piece, gone)] = -1
    return piece
