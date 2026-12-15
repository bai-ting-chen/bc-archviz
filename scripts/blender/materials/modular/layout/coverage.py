"""Measure clearances independently from joint extraction by sweeping each axis."""
from dataclasses import dataclass
from itertools import combinations


@dataclass(frozen=True)
class Clearance:
    """Worst measured internal opening, excess, under-width and penetration."""
    gap_mm: float
    excess_mm: float
    shortfall_mm: float
    overlap_mm: float


def _strips(layout, vertical):
    """Slice at projected half-joint boundaries, independently of the graph."""
    rectangles = []
    extent_mm = layout.height_mm if vertical else layout.width_mm
    across_mm = layout.width_mm if vertical else layout.height_mm
    gap_mm = layout.bed_mm if vertical else layout.head_mm
    margin_mm = (layout.head_mm if vertical else layout.bed_mm)/2
    events_mm = {0, across_mm}
    for unit in layout.units:
        for face in unit.faces:
            horizontal = face.left_mm, face.right_mm
            upright = face.bottom_mm, face.top_mm
            interval, span = (upright, horizontal) if vertical else (horizontal, upright)
            folds = layout.folds_mm if vertical else ()
            low_mm = span[0] if span[0] in folds else max(0, span[0]-margin_mm)
            high_mm = span[1] if span[1] in folds else min(across_mm, span[1]+margin_mm)
            events_mm.update((low_mm, high_mm))
            rectangles.append((low_mm, high_mm, *interval, unit.key))
    events_mm = sorted(events_mm)
    for lower_mm, upper_mm in zip(events_mm, events_mm[1:]):
        probe_mm = (lower_mm+upper_mm)/2
        intervals = sorted((start, end, key) for low, high, start, end, key in rectangles
                           if low < probe_mm < high)
        yield intervals, upper_mm-lower_mm, extent_mm, gap_mm


def _clearances(intervals, extent_mm, gap_mm):
    """Compare neighbours, including zero clearance at folds and boundaries."""
    previous = None
    cursor_mm = 0
    for start_mm, end_mm, key in intervals:
        yield start_mm-cursor_mm, 0 if previous is None or key == previous else gap_mm
        cursor_mm = max(cursor_mm, end_mm)
        previous = key
    yield extent_mm-cursor_mm, 0


def _overlap_mm(layout):
    """Measure the narrow dimension of actual face intersections."""
    overlap_mm = 0
    faces = [face for unit in layout.units for face in unit.faces]
    for first, second in combinations(faces, 2):
        width_mm = min(first.right_mm, second.right_mm) - max(first.left_mm, second.left_mm)
        height_mm = min(first.top_mm, second.top_mm) - max(first.bottom_mm, second.bottom_mm)
        overlap_mm = max(overlap_mm, min(width_mm, height_mm))
    return overlap_mm


def measure(layout):
    """Report maximum gap and deviations along both developed axes."""
    gap_mm = excess_mm = shortfall_mm = 0
    for vertical in (False, True):
        for intervals, strip_mm, extent_mm, pitch_gap_mm in _strips(layout, vertical):
            for actual_mm, required_mm in _clearances(intervals, extent_mm, pitch_gap_mm):
                # A sweep along a slit sees its length. Measure the narrow side.
                error_mm = min(actual_mm-required_mm, strip_mm)
                gap_mm = max(gap_mm, required_mm+error_mm)
                excess_mm = max(excess_mm, error_mm)
                if actual_mm >= 0:
                    shortfall_mm = max(shortfall_mm, -error_mm)
    return Clearance(gap_mm, excess_mm, shortfall_mm, _overlap_mm(layout))
