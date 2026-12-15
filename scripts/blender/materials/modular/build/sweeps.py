"""Sweep joint sections in the local chart, mitring each ring at a fold."""
from collections import defaultdict
from itertools import pairwise

from ..layout.profiles import section
from .strike_shell import shell


def _stops(spans, fillet):
    """At a T the through pair owns the intersection. Beds own crosses."""
    incident = defaultdict(list)
    for span in spans:
        if span.width_mm:
            for point in (span.start_mm, span.end_mm):
                incident[point].append(span)
    stops = {}
    for point, edges in incident.items():
        for edge in edges:
            crossing = [other for other in edges if other.across != edge.across]
            if len(crossing) == 2 and (len(edges) == 3 or edge.across == (1, 0)):
                width_mm = min(other.width_mm for other in crossing)
                if fillet:
                    width_mm = 2*section(edge.profile, width_mm).fillet_mm[2][0]
                stops[point, edge] = width_mm/2
    return stops


def _position(chart, x, z, depth_mm):
    if x in chart.layout.folds_mm:
        # The inside corner lies one recess back on both adjoining planes.
        return tuple(a+depth_mm*(b-c) for a, b, c in zip(
            chart.point_mm(x, z, depth_mm), chart.point_mm(x+1, z), chart.point_mm(x, z)))
    return chart.point_mm(x, z, depth_mm)


def _patches(spans, fillet):
    stops = _stops(spans, fillet)
    for edge in spans:
        if not edge.width_mm:
            continue
        profile = section(edge.profile, edge.width_mm)
        trace = profile.fillet_mm[1:3] if fillet else profile.surface_mm
        head = edge.across == (1, 0)
        axis = int(head)
        start = edge.start_mm[axis]+stops.get((edge.start_mm, edge), 0)
        end = edge.end_mm[axis]-stops.get((edge.end_mm, edge), 0)
        center = edge.start_mm[1-axis]
        for (low, first), (high, last) in pairwise(trace):
            if head:
                yield ((center+low, start, first), (center+high, start, last),
                       (center+high, end, last), (center+low, end, first))
            else:
                yield ((start, center+low, first), (end, center+low, first),
                       (end, center+high, last), (start, center+high, last))


def sweep(chart, spans, fillet=False):
    return shell(_patches(spans, fillet), 0 if fillet else -12, lambda x, z, depth: _position(chart, x, z, depth))


def impressions(chart):
    """One cast solid with recessed V scores at the form-board seams."""
    layout = chart.layout
    if len({unit.course for unit in layout.units}) != len(layout.units):
        raise ValueError("Impressions require one board per course")
    levels = [(0, 0)]
    for unit in sorted(layout.units, key=lambda unit: unit.course)[:-1]:
        top_mm = unit.faces[0].top_mm
        levels.extend([(top_mm, 0), (top_mm+layout.bed_mm/2, layout.bed_mm/2),
                       (top_mm+layout.bed_mm, 0)])
    levels.append((layout.height_mm, 0))
    vertices, faces = [], []
    for z, depth_mm in levels:
        start = len(vertices)
        vertices.extend(chart.point_mm(x, z, y) for x, y in (
            (0, depth_mm), (layout.width_mm, depth_mm), (layout.width_mm, 12), (0, 12)))
        if start:
            for i in range(4):
                first, second = start+i, start+(i+1)%4
                faces.append([first-4, second-4, second, first])
    return vertices, faces+[[3, 2, 1, 0], list(range(start, start+4))]
