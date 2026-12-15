"""Build a continuous strike from joint sections or welded joint lips."""
from bisect import bisect_left, bisect_right
from collections import defaultdict

from ..layout.records import exact_mm
from ..layout.profiles import section
from .sweeps import impressions, sweep


def border(layout, face):
    left = 0 if face.left_mm in (0, *layout.folds_mm) else layout.head_mm/2
    right = 0 if face.right_mm in (layout.width_mm, *layout.folds_mm) else layout.head_mm/2
    bottom = 0 if face.bottom_mm == 0 else layout.bed_mm/2
    top = 0 if face.top_mm == layout.height_mm else layout.bed_mm/2
    return left, bottom, right, top


def cell(face, margins_mm, inset_mm=0):
    left, bottom, right, top = margins_mm
    x0 = face.left_mm + (inset_mm if left and inset_mm else -left)
    x1 = face.right_mm - (inset_mm if right and inset_mm else -right)
    z0 = face.bottom_mm + (inset_mm if bottom and inset_mm else -bottom)
    z1 = face.top_mm - (inset_mm if top and inset_mm else -top)
    return ((x0, z0), (x1, z0), (x1, z1), (x0, z1))


def strike_depth_mm(layout):
    if layout.profile not in ("flush", "raked"):
        raise ValueError("Variable depth needs a section sweep")
    return -section(layout.profile, layout.bed_mm).surface_mm[0][1]


def mortar_mesh(chart, spans, lip_mm):
    """Weld shared graph spans including T splits, with a buried return inside the brick."""
    layout = chart.layout
    if layout.treatment == "open":
        return [], []
    if layout.treatment == "impression":
        return impressions(chart)
    if layout.treatment != "filled":
        raise ValueError(layout.treatment)
    if layout.profile not in ("flush", "raked") or (layout.folds_mm and layout.profile == "raked"):
        return sweep(chart, spans)
    lip_mm = exact_mm(lip_mm)
    splits = defaultdict(set)
    for span in spans:
        if span.width_mm:
            axis = span.across[0]
            for point in (span.start_mm, span.end_mm):
                splits[axis, point[1-axis]].add(point[axis])
    lines = {key: sorted(values) for key, values in splits.items()}
    depth_mm = strike_depth_mm(layout)
    vertices = {}
    faces = []

    def index(point, depth):
        # Always fold the shared edge itself on the outer surface.
        position = chart.point_mm(*point, depth)
        return vertices.setdefault(position, len(vertices))

    for unit in layout.units:
        for face in unit.faces:
            margins = border(layout, face)
            outer = cell(face, margins)
            inner = cell(face, margins, lip_mm)
            for side, margin in enumerate((margins[1], margins[2], margins[3], margins[0])):
                if not margin:
                    continue
                following = (side+1) % 4
                start, end = outer[side], outer[following]
                points = [start]
                axis = side % 2
                fixed_mm = start[1-axis]
                line = lines[axis, fixed_mm]
                low, high = sorted((start[axis], end[axis]))
                cuts = line[bisect_right(line, low):bisect_left(line, high)]
                if start[axis] > end[axis]:
                    cuts.reverse()
                points.extend((fixed_mm, value) if axis else (value, fixed_mm) for value in cuts)
                points.append(end)
                first, last = inner[side], inner[following]
                rim = [index(point, depth_mm) for point in points]
                front = [index(point, depth_mm) for point in (last, first)]
                faces.append(rim+front)
                faces.append([*front[::-1], index(last, 7), index(first, 7)])
    return list(vertices), faces


def fillet_mesh(chart, spans):
    if chart.layout.profile != "tuckpointed" or chart.layout.treatment != "filled":
        return [], []
    return sweep(chart, spans, fillet=True)
