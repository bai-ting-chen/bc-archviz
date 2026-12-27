"""The pieces of a broken panel: how each has moved, how deep it has flaked, where it needs a wall."""
from dataclasses import dataclass

import numpy as np

from materials.modular.breakage.panel_cut import doubled_area

GLAZE, CLAY, CEMENT = 0, 1, 2           # order of the materials on the mesh
ASKEW = 4 / 3, 20 / 9                   # tilt of the second largest piece, in sigmas: it always shows


@dataclass(frozen=True)
class Breakage:
    """How far the pieces have moved (one sigma, metres and degrees), how the glaze comes off, and what lies behind."""
    tilt_deg: float = .45
    lift: float = .0005
    parting: float = .0005
    most_travel: float = .0022      # of any point by the tilt, so that long pieces do not dive into the wall
    glaze_thickness: float = .0008
    flake_slope: float = .5         # depth for each metre away from the standing glaze
    flake_depth: float = .0045
    cement_share: float = .7        # how far behind the set-out the cement lies, as a share of the panel's thickness


@dataclass(frozen=True)
class Move:
    """What has happened to one piece: `tilt` in radians about its `middle`, `lift` off the wall, `slide` in the panel's plane."""
    middle: np.ndarray
    tilt: np.ndarray
    lift: float
    slide: np.ndarray


def piece_moves(cut, breakage, rng):
    """For each piece: middle, tilt about two axes, lift and slide. The largest stays as it was hung, the next one always sits askew. All pieces
    move apart as in one even stretch, so no two run into each other."""
    points, triangles, piece = cut.points, cut.triangles, cut.piece
    numbers = np.unique(piece[piece >= 0])
    area = {number: np.abs(doubled_area(points[triangles[piece == number]])).sum() for number in numbers}
    home, *others = sorted(numbers, key=area.get, reverse=True)
    middles = {number: points[triangles[piece == number]].mean((0, 1)) for number in numbers}
    farthest = max([np.linalg.norm(middles[number] - middles[home]) for number in others], default=1.)
    stretch = min(abs(rng.normal(0, breakage.parting)), .0015) / farthest
    moves = {home: Move(middles[home], np.zeros(2), 0., np.zeros(2))}
    for number in others:
        tilt, lift = rng.normal(0, breakage.tilt_deg, 2), rng.normal(0, breakage.lift)
        if number == others[0] and breakage.tilt_deg > 0:
            tilt *= rng.uniform(*ASKEW) * breakage.tilt_deg / np.linalg.norm(tilt)
        travel = 1e-9 + np.abs((points[triangles[piece == number]] - middles[number]) @ np.radians(tilt)).max()
        moves[number] = Move(middles[number], np.radians(tilt) * min(1., breakage.most_travel / travel), lift, stretch * (middles[number] - middles[home]))
    return moves


def flake_depths(cut, of_piece, breakage, rng):
    """Depth below the glazed face of every point of one piece as part of a flake: deeper the farther from its own standing glaze."""
    points, triangles, is_flaked = cut.points, cut.triangles, cut.is_flaked
    glazed = np.zeros(len(points), bool)
    glazed[triangles[of_piece & ~is_flaked]] = True
    of_flake = np.zeros(len(points), bool)
    of_flake[triangles[of_piece & is_flaked]] = True
    depth = np.zeros(len(points))
    lip = points[glazed & of_flake]
    if len(lip):
        for number in np.flatnonzero(of_flake):
            depth[number] = np.sqrt(((lip - points[number]) ** 2).sum(1).min())
    depth = breakage.glaze_thickness + np.minimum(depth * breakage.flake_slope, breakage.flake_depth)
    return depth * rng.uniform(.65, 1.35, len(points))          # splintered, not dished smooth


def piece_borders(cut, of_piece, size):
    """Edges of a piece that need a wall: its rim, its break, and the lip between standing glaze and flake."""
    owners = {}
    for number in np.flatnonzero(of_piece):
        a, b, c = cut.triangles[number]
        for edge in ((a, b), (b, c), (c, a)):
            owners.setdefault(frozenset(edge), []).append((edge, cut.is_flaked[number]))
    for sides in owners.values():
        edge, clay = sides[0]
        if len(sides) == 1:
            ends = cut.points[list(edge)]
            on_rim = any((np.abs(ends[:, axis] - line) < 1e-5).all() for axis in (0, 1) for line in (0., size[axis]))
            yield edge, clay, "rim" if on_rim else "break"
        elif clay != sides[1][1]:
            yield (sides[1] if clay else sides[0])[0], False, "lip"
