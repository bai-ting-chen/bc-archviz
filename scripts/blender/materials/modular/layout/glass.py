"""Paired developed elevations of a curved glass-block panel."""
from itertools import repeat

from .courses import Stock, course_faces, units_for_row
from .records import Layout, exact_mm


def joint_widths_mm(length_mm, inner_mm, depth_mm, radius_mm):
    """Return concave and convex widths for constant angular pitch."""
    length_mm, inner_mm, depth_mm, radius_mm = map(
        exact_mm, (length_mm, inner_mm, depth_mm, radius_mm))
    if radius_mm <= 0:
        raise ValueError("Inner radius must be positive")
    return inner_mm, (length_mm + inner_mm)*(1 + depth_mm/radius_mm) - length_mm


def glass_panels(columns, courses, radius_mm):
    """Use the same keys in both charts, expanding only the vertical seams."""
    block = Stock("block", (190, 190, 80))
    length_mm, height_mm, depth_mm = block.nominal_mm
    gap_mm = 10
    panels = []
    for head_mm in joint_widths_mm(length_mm, gap_mm, depth_mm, radius_mm):
        width_mm = columns*length_mm + (columns-1)*head_mm
        units = []
        for course in range(courses):
            faces = course_faces(repeat(block), width_mm, course*(height_mm+gap_mm), head_mm)
            units.extend(units_for_row("glass", course, faces))
        panels.append(Layout(tuple(units), width_mm, courses*(height_mm+gap_mm)-gap_mm,
                             head_mm, gap_mm))
    return tuple(panels)
