"""Develop the four exposed segments of a Flemish wall with an end pier."""
from dataclasses import replace
from itertools import chain, cycle

from .brick import Brick
from .records import Layout, Unit, exact_mm


def _from_quoin(brick, header_first):
    """Alternate to the free end after any quoin header and queen closer."""
    lead = (brick.header, brick.closer) if header_first else ()
    return chain(lead, cycle((brick.stretcher, brick.header)))


def _pier_span(brick, header_first):
    """Close a two-and-a-half brick face symmetrically at both quoins."""
    if header_first:
        return brick.header, brick.closer, brick.stretcher, brick.closer, brick.header
    return brick.stretcher, brick.header, brick.stretcher


def _segments(brick, front_mm, side_mm, stub_mm, course):
    """Set out the front backwards from the first fold, then walk the pier."""
    front_header = course % 2 == 0
    front = brick.row(_from_quoin(brick, front_header), front_mm, course,
                      protected_start=2 if front_header else 1)
    yield [replace(face, left_mm=front_mm-face.right_mm, right_mm=front_mm-face.left_mm)
           for face in reversed(list(front))]
    for index, (stock, length_mm) in enumerate((
        (_pier_span(brick, not front_header), side_mm),
        (_pier_span(brick, front_header), side_mm),
        (_from_quoin(brick, not front_header), stub_mm),
    )):
        origin_mm = front_mm + index*side_mm
        if index < 2:
            faces = brick.row(stock, length_mm, course, protected_start=1, protected_end=1)
        else:
            faces = brick.row(stock, length_mm, course, protected_start=1 if front_header else 2)
        yield [replace(face, left_mm=origin_mm+face.left_mm, right_mm=origin_mm+face.right_mm)
               for face in faces]


def pier_wall(front_mm, courses, brick=Brick()):
    """Return a straight run with a square end pier and a short inner return."""
    front_mm = exact_mm(front_mm)
    side_mm = 2*brick.length_mm + brick.depth_mm + 2*brick.joint_mm
    stub_mm = side_mm - brick.length_mm - brick.joint_mm
    if front_mm < side_mm:
        raise ValueError("The front must span the end pier")
    units = []
    for course in range(courses):
        for segment, faces in enumerate(_segments(brick, front_mm, side_mm, stub_mm, course)):
            if segment:
                previous = units.pop()
                units.append(replace(previous, faces=previous.faces + (faces[0],)))
                faces = faces[1:]
            for index, face in enumerate(faces):
                slot = len(faces)-1-index if segment == 0 else index
                units.append(Unit(f"wall-{course}-{segment}-{slot}", course, (face,)))
    folds_mm = tuple(front_mm + index*side_mm for index in range(3))
    return Layout(tuple(units), folds_mm[-1]+stub_mm, courses*brick.rise_mm-brick.bed_mm,
                  brick.joint_mm, brick.bed_mm, profile="weathered", folds_mm=folds_mm)
