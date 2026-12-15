"""Intersect opposing edge intervals to build a continuous joint graph."""
from collections import Counter, defaultdict
from dataclasses import dataclass, replace

from .records import Point


@dataclass(frozen=True)
class Joint:
    """One straight span between two junctions, with ordered adjacent keys."""
    start_mm: Point
    end_mm: Point
    negative: str | None
    positive: str | None
    across: Point
    width_mm: float
    profile: str
    ends: tuple[str, str]


def _cells(layout):
    for unit in layout.units:
        for face in unit.faces:
            left_mm = face.left_mm
            right_mm = face.right_mm
            if left_mm != 0 and left_mm not in layout.folds_mm:
                left_mm -= layout.head_mm/2
            if right_mm != layout.width_mm and right_mm not in layout.folds_mm:
                right_mm += layout.head_mm/2
            bottom_mm = max(0, face.bottom_mm-layout.bed_mm/2)
            top_mm = min(layout.height_mm, face.top_mm+layout.bed_mm/2)
            yield unit.key, left_mm, bottom_mm, right_mm, top_mm


def _lines(layout, vertical):
    """Group opposing edges by their shared line."""
    lines = defaultdict(lambda: ([], []))
    extent_mm = layout.width_mm if vertical else layout.height_mm
    for key, left_mm, bottom_mm, right_mm, top_mm in _cells(layout):
        if vertical:
            low_mm, high_mm = left_mm, right_mm
            interval = (bottom_mm, top_mm, key)
        else:
            low_mm, high_mm = bottom_mm, top_mm
            interval = (left_mm, right_mm, key)
        lines[low_mm][1].append(interval)
        lines[high_mm][0].append(interval)
    span_mm = layout.height_mm if vertical else layout.width_mm
    lines[0][0].append((0, span_mm, None))
    lines[extent_mm][1].append((0, span_mm, None))
    return lines


def _spans(layout, vertical):
    """Split beds at all head joints and suppress seams within a single brick."""
    across = (1, 0) if vertical else (0, 1)
    gap_mm = layout.head_mm if vertical else layout.bed_mm
    for offset_mm, (negative, positive) in sorted(_lines(layout, vertical).items()):
        ordered = sorted(positive)
        cursor = 0
        for low_mm, high_mm, first in sorted(negative):
            while cursor < len(ordered) and ordered[cursor][1] <= low_mm:
                cursor += 1
            for index in range(cursor, len(ordered)):
                start_mm, end_mm, second = ordered[index]
                if start_mm >= high_mm:
                    break
                lower_mm = max(low_mm, start_mm)
                upper_mm = min(high_mm, end_mm)
                if lower_mm >= upper_mm or first == second:
                    continue
                start = (offset_mm, lower_mm) if vertical else (lower_mm, offset_mm)
                end = (offset_mm, upper_mm) if vertical else (upper_mm, offset_mm)
                width_mm = 0 if None in (first, second) else gap_mm
                yield Joint(start, end, first, second, across, width_mm, layout.profile, ())


def network(layout):
    """Classify each endpoint from its actual incident spans."""
    spans = [edge for vertical in (False, True) for edge in _spans(layout, vertical)]
    degree = Counter(point for edge in spans for point in (edge.start_mm, edge.end_mm))

    def junction(point):
        x, y = point
        if x in (0, layout.width_mm) or y in (0, layout.height_mm):
            return "boundary"
        if x in layout.folds_mm:
            return "corner"
        return {3: "T", 4: "cross"}[degree[point]]

    return tuple(replace(edge, ends=(junction(edge.start_mm), junction(edge.end_mm)))
                 for edge in spans)

