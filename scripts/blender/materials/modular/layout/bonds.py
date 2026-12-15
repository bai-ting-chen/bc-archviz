"""Course grammars for brickwork, timber flooring and formwork impressions."""
from itertools import cycle, repeat
from random import Random

from .brick import Brick
from .courses import Stock, course_faces, units_for_row
from .records import Layout, variation


def _brick_row(bond, course, brick):
    """Return the first stock position and repeating role sequence."""
    if bond == "flemish":
        repeat_mm = brick.length_mm + brick.depth_mm + 2*brick.joint_mm
        return (-repeat_mm/2 if course % 2 else 0), (brick.stretcher, brick.header)
    if bond == "english" and course % 2:
        return -brick.half_pitch_mm/2, (brick.header,)
    if bond == "stretcher" and course % 2:
        return -brick.half_pitch_mm, (brick.stretcher,)
    if bond in ("stack", "english", "stretcher"):
        return 0, (brick.stretcher,)
    raise ValueError(bond)


def brick_panel(bond, width_mm, courses, brick=Brick()):
    """Make a flat brick elevation with an independently clipped end per row."""
    units = []
    for course in range(courses):
        start_mm, roles = _brick_row(bond, course, brick)
        faces = brick.row(cycle(roles), width_mm, course, start_mm)
        units.extend(units_for_row(bond, course, faces))
    return Layout(tuple(units), width_mm, courses*brick.rise_mm-brick.bed_mm,
                  brick.joint_mm, brick.bed_mm, profile="weathered")


def _plank_stock(seed, course):
    """Choose stock sizes per course without consuming the appearance seed."""
    generator = Random(variation(f"course-{course}", seed))
    while True:
        yield Stock("plank", (generator.choice((410, 580, 730, 960)), 145, 18))


def planks(width_mm, courses, seed):
    """Lay random lengths with open two millimetre seams."""
    units = []
    for course in range(courses):
        faces = course_faces(_plank_stock(seed, course), width_mm, course*147, 2)
        units.extend(units_for_row("plank", course, faces))
    return Layout(tuple(units), width_mm, courses*147-2, 2, 2, treatment="open")


def board_impressions(width_mm, courses):
    """Record horizontal formwork bands on one continuous cast surface."""
    units = []
    for course in range(courses):
        stock = repeat(Stock("board", (width_mm, 150, 0)))
        faces = course_faces(stock, width_mm, course*153, 3)
        units.extend(units_for_row("board", course, faces))
    return Layout(tuple(units), width_mm, courses*153-3, 3, 3, treatment="impression")
