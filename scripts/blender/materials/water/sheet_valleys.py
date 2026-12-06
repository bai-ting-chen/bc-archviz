"""Where a corrugated or profiled sheet drips: the lowest point of each valley on its cut low end
(references/materials/water/water-edge-drips.md §4.2b).

Rain on a profiled sheet gathers in the valleys and leaves the low end at each valley's lowest point, a
kinked edge (the end's bottom arris). A valley covered by the next sheet at a side lap drips from the lower
sheet only. Sheets are closed solids; `downhill_xy` is the plan direction the sheets fall towards.
"""
from dataclasses import dataclass

import numpy as np

from materials.water import drip_detachment

END_DEPTH_M = 0.004            # vertices this close to the sheet's low end belong to its end face
PROFILE_BIN_M = 0.004          # bin width along the edge for the end's lower outline
VALLEY_DEPTH_M = 0.02          # a valley sits this far below the crests on both sides
LAP_TOLERANCE_M = 0.03         # valleys of two sheets this close are one lapped valley
VALLEY_SEPARATION = 5          # outline samples between two valleys at least


@dataclass
class SheetFrame:
    """Plan directions of a sheet: `downhill` (towards its low end) and `across` (along the low end)."""
    downhill_xy: tuple

    @property
    def downhill(self):
        return np.array([self.downhill_xy[0], self.downhill_xy[1], 0.0])

    @property
    def across(self):
        return np.array([-self.downhill_xy[1], self.downhill_xy[0], 0.0])


def coordinate(points, direction):
    """Points' coordinates along a direction, in the points' own precision (bins and laps depend on it)."""
    return (points @ direction).astype(points.dtype)


def world_vertices(obj):
    matrix = np.array(obj.matrix_world)
    vertices = np.array([vertex.co for vertex in obj.data.vertices])
    return vertices @ matrix[:3, :3].T + matrix[:3, 3]


def end_arris(obj, frame):
    """The lower outline of the sheet's low end, ordered across: the line water leaves from."""
    vertices = world_vertices(obj)
    along = coordinate(vertices, frame.downhill)
    end = vertices[along > along.max() - END_DEPTH_M]
    across = coordinate(end, frame.across)
    bins = np.floor((across - across.min()) / PROFILE_BIN_M).astype(int)
    return np.array([end[bins == index][np.argmin(end[bins == index][:, 2])] for index in np.unique(bins)])


def valleys(arris):
    """Indices of the valley bottoms on an end arris."""
    z = arris[:, 2]
    found = []
    for index in range(1, len(z) - 1):
        if z[index] > z[index - 1] or z[index] > z[index + 1]:
            continue
        left, right = z[:index].max(), z[index + 1:].max()
        if (min(left, right) - z[index] >= VALLEY_DEPTH_M
                and not any(abs(index - other) < VALLEY_SEPARATION for other in found)):
            found.append(index)
    return found


def valley_points(sheets, frame):
    """(sheet index, across position) of every dripping valley; at a lap the lower sheet's arris keeps it."""
    candidates = []
    for sheet_index, obj in enumerate(sheets):
        arris = end_arris(obj, frame)
        candidates += [(arris[index, 2], coordinate(arris[index], frame.across), sheet_index)
                       for index in valleys(arris)]
    kept = []
    for z, across_m, sheet_index in sorted(candidates):
        if all(abs(across_m - other) > LAP_TOLERANCE_M for _, other, _ in kept):
            kept.append((z, across_m, sheet_index))
    return sorted((sheet_index, across_m) for _, across_m, sheet_index in kept)


def roof_slope(obj, frame):
    """Rise per metre of run up the sheet, from its bottom face."""
    vertices = world_vertices(obj)
    along = coordinate(vertices, frame.downhill)
    low = vertices[along > along.max() - END_DEPTH_M][:, 2].min()
    high = vertices[along < along.min() + END_DEPTH_M][:, 2].min()
    return (high - low) / (along.max() - along.min())


def sheet_detachment(obj, frame):
    """A kinked detachment on the end arris."""
    arris = end_arris(obj, frame)
    return drip_detachment.Detachment(kind='kink', contours={0.0: arris, 90.0: arris}, tip=arris,
                                      shares=(1.0, 0.0, 0.0), outward=frame.downhill[:2].copy())
