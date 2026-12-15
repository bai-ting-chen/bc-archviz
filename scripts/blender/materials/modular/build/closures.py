"""Closed backing and full-depth bearing beds at declared chart interfaces."""
from itertools import pairwise
from math import cos, radians, tan

CORE_END_INSET_MM = 1      # level with the unit ends it would flicker through them


def _plan(chart, inset_mm=0):
    layout = chart.layout
    if layout.folds_mm:
        path = [layout.plan_point_mm(x) for x in (0, *layout.folds_mm, layout.width_mm)]
        path.append((0, path[-1][1]))
    else:
        depth_mm = min(face.depth_mm for unit in layout.units for face in unit.faces)
        path = [(0, 0), (layout.width_mm, 0), (layout.width_mm, depth_mm), (0, depth_mm)]
    for i, (x, y) in enumerate(path):
        previous = path[i-1]
        following = path[(i+1) % len(path)]
        yield (x+inset_mm*(1 if following[1] < previous[1] else -1),
               y+inset_mm*(1 if following[0] > previous[0] else -1))


def _solid(lower, upper):
    count = len(lower)
    faces = [list(reversed(range(count))), list(range(count, count*2))]
    for i in range(count):
        following = (i+1) % count
        faces.append([i, following, following+count, i+count])
    return lower+upper, faces


def core_mesh(chart):
    """Bury a closed core under the arrises and the joint returns, clear of the units' exposed ends."""
    plan = list(_plan(chart, 5))
    return _solid(*[[chart.plan_to_world_mm(x, y, z) for x, y in plan]
                    for z in (CORE_END_INSET_MM, chart.layout.height_mm-CORE_END_INSET_MM)])


def _split_at_depth(plan, depth_mm):
    result = []
    for start, end in pairwise(plan+[plan[0]]):
        result.append(start)
        if min(start[1], end[1]) < depth_mm < max(start[1], end[1]):
            result.append((start[0], depth_mm))
    return result


def closures(charts):
    by_name = {chart.name: chart for chart in charts}
    for upper in charts:
        if upper.below is None:
            continue
        lower = by_name[upper.below]
        if any(chart.layout.treatment != "filled" for chart in (upper, lower)):
            continue
        bearing = lower if lower.layout.folds_mm else upper
        origin_x, origin_y, _ = bearing.origin_mm
        plan = [(origin_x+x, origin_y+y) for x, y in _plan(bearing)]
        _, end_y, end_z = lower.point_mm(0, lower.layout.height_mm)
        angle = radians(lower.slope_deg)
        end_depth_mm = end_y+lower.layout.units[0].faces[0].depth_mm*cos(angle)
        if angle:
            plan = _split_at_depth(plan, end_depth_mm)
        bottom = [(x, y, end_z-(min(y, end_depth_mm)-end_y)*tan(angle)) for x, y in plan]
        top = [(x, y, upper.origin_mm[2]-(y-upper.origin_mm[1])*tan(radians(upper.slope_deg)))
               for x, y in plan]
        vertices, faces = _solid(bottom, top)
        if angle and any(y > end_depth_mm for x, y in plan):
            # The underside is level beyond the rear of the tilted support.
            underside = faces.pop(0)
            for sign in (-1, 1):
                faces.append([i for i in underside if sign*(plan[i][1]-end_depth_mm) >= 0])
        yield vertices, faces
