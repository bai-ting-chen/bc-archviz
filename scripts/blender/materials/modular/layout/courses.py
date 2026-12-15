"""Lay out a sequence of stock faces along one course."""
from dataclasses import dataclass, replace
from itertools import repeat
from math import dist

from .records import Dimensions, Face, Layout, Unit, exact_mm


@dataclass(frozen=True)
class Stock:
    """Face stock in width, height and inward depth order, optionally pre-cut."""
    role: str
    nominal_mm: Dimensions
    prepared_width_mm: float | None = None


JOINT_MM = 10
LENGTH_MM, HEIGHT_MM, DEPTH_MM = 215, 65, 102.5
HALF_PITCH_MM = DEPTH_MM + JOINT_MM


def course_faces(stock, length_mm, bottom_mm, joint_mm, start_mm=0):
    """Clip successive faces to the run, splitting a tail that ends in mortar."""
    length_mm, bottom_mm, joint_mm, start_mm = map(exact_mm, (length_mm, bottom_mm, joint_mm, start_mm))
    for piece in stock:
        width_mm, height_mm, _ = map(exact_mm, piece.nominal_mm)
        stop_mm = start_mm + (exact_mm(piece.prepared_width_mm) if piece.prepared_width_mm is not None else width_mm)
        left_mm = max(start_mm, 0)
        top_mm = bottom_mm + height_mm
        if stop_mm < length_mm <= stop_mm + joint_mm:
            # Two shorter pieces keep a full joint and a solid end face.
            split_mm = (left_mm + length_mm - joint_mm)/2
            yield Face("cut", left_mm, bottom_mm, split_mm, top_mm, piece.nominal_mm)
            yield Face("cut", split_mm + joint_mm, bottom_mm, length_mm, top_mm, piece.nominal_mm)
            return
        role = piece.role if start_mm >= 0 and stop_mm <= length_mm else "cut"
        if piece.role == "stretcher" and min(stop_mm, length_mm)-left_mm == piece.nominal_mm[2]:
            role = "bat"
        yield Face(role, left_mm, bottom_mm, min(stop_mm, length_mm), top_mm, piece.nominal_mm)
        if stop_mm >= length_mm:
            return
        start_mm = stop_mm + joint_mm


def units_for_row(name, course, faces):
    """Give each single-face piece an address within its course."""
    for index, face in enumerate(faces):
        yield Unit(f"{name}-{course}-{index}", course, (face,))


def sloped_course(role, start_mm, end_mm, joint_mm=None, *, brick=None):
    """Place upright soldiers or edge-laid rowlocks normal to a sloped baseline."""
    from .brick import Brick
    brick = brick or Brick()
    if joint_mm is not None:
        brick = replace(brick, joint_mm=joint_mm)
    joint_mm = brick.joint_mm
    dimensions_mm = {"soldier": (brick.height_mm, brick.length_mm, brick.depth_mm),
                     "rowlock": (brick.height_mm, brick.depth_mm, brick.length_mm)}[role]
    length_mm = dist(start_mm, end_mm)
    if not length_mm:
        raise ValueError("The slope needs distinct endpoints")
    tangent = tuple((b-a)/length_mm for a, b in zip(start_mm, end_mm))
    faces = brick.row(repeat(Stock(role, dimensions_mm)), length_mm, 0, upright=True)
    upright = (replace(face, rotation_deg=90) for face in faces)
    return Layout(tuple(units_for_row(role, 0, upright)), length_mm, dimensions_mm[1],
                  joint_mm, joint_mm, origin_mm=start_mm, tangent=tangent)
