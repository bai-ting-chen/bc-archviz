"""Cover a rectangular paving field with two-cell orthogonal tiles."""
from math import ceil

from .courses import DEPTH_MM, HALF_PITCH_MM, HEIGHT_MM, JOINT_MM, LENGTH_MM
from .records import Face, Layout, Unit, exact_mm


def _direction(pattern, column, row):
    """Return an angle only at the lower-left cell of each domino."""
    if pattern == "herringbone":
        return {0: 0, 3: 90}.get((column-row) % 4)
    if pattern == "basket-weave":
        if (column//2 + row//2) % 2:
            return 90 if row % 2 == 0 else None
        return 0 if column % 2 == 0 else None
    raise ValueError(pattern)


def _grid(extent_mm):
    """Shift the crop half a cell if the far edge would run through mortar."""
    pitch_mm = exact_mm(HALF_PITCH_MM)
    remainder_mm = extent_mm % pitch_mm
    shift_mm = pitch_mm/2 if remainder_mm == 0 or remainder_mm > DEPTH_MM else 0
    return [(index, index*pitch_mm-shift_mm)
            for index in range(-1, ceil((extent_mm+shift_mm)/pitch_mm))]


def paving(pattern, width_mm, height_mm):
    """Crop a periodic paving pattern to a solid-edged field."""
    width_mm, height_mm = map(exact_mm, (width_mm, height_mm))
    units = []
    columns = _grid(width_mm)
    for row, y in _grid(height_mm):
        for column, x in columns:
            angle = _direction(pattern, column, row)
            if angle is None:
                continue
            size_mm = ((DEPTH_MM, LENGTH_MM, HEIGHT_MM) if angle else
                       (LENGTH_MM, DEPTH_MM, HEIGHT_MM))
            left_mm, bottom_mm = max(0, x), max(0, y)
            right_mm = min(width_mm, x+size_mm[0])
            top_mm = min(height_mm, y+size_mm[1])
            if left_mm >= right_mm or bottom_mm >= top_mm:
                continue
            role = "upright" if angle else "flat"
            if (right_mm-left_mm, top_mm-bottom_mm) != size_mm[:2]:
                role = "cut"
            face = Face(role, left_mm, bottom_mm, right_mm, top_mm, size_mm, angle)
            units.append(Unit(f"{pattern}-{row}-{column}", row, (face,)))
    return Layout(tuple(units), width_mm, height_mm, JOINT_MM, JOINT_MM)
