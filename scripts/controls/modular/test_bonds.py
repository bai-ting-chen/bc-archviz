"""Independent set-out checks on the exposed faces and physical returns."""
from itertools import combinations
from math import dist

import pytest

from layout_fixtures import fixtures
from materials.modular.layout.bonds import brick_panel, planks
from materials.modular.layout.wall import pier_wall


def row(layout, course, start_mm=0, end_mm=float("inf")):
    """Read one course from left to right in developed coordinates."""
    return sorted((face for unit in layout.units if unit.course == course
                   for face in unit.faces if start_mm <= face.left_mm < end_mm),
                  key=lambda face: face.left_mm)


def test_flemish_lap():
    layout = brick_panel("flemish", 1410, 4)
    for course in range(1, 4):
        lower = row(layout, course - 1)
        upper = row(layout, course)
        full = [face for face in upper if not face.cut]
        assert len(full) >= 6
        assert all({first.role, second.role} == {"header", "stretcher"}
                   for first, second in zip(full, full[1:]))
        for face in full:
            if face.role == "header":
                assert face.width_mm == 102.5
                supports = [base for base in lower if base.left_mm <= face.center_mm[0] <= base.right_mm]
                assert (any(base.role == "stretcher" and base.center_mm[0] == face.center_mm[0]
                            for base in supports) or
                        all(base.role == "bat" for base in lower[-2:]) and face == full[-1])
            else:
                assert face.width_mm == 215


@pytest.mark.parametrize("bond,second_width_mm,second_start_mm", [
    ("stack", 215, 0), ("stretcher", 215, 112.5), ("english", 102.5, 168.75)
])
def test_course_shift(bond, second_width_mm, second_start_mm):
    layout = brick_panel(bond, 1010, 3)
    assert row(layout, 0) == row(brick_panel("stack", 1010, 1), 0)
    first_full = next(face for face in row(layout, 1) if not face.cut)
    assert (first_full.width_mm, first_full.left_mm) == (second_width_mm, second_start_mm)


def test_return_set_out():
    wall = pier_wall(1550, 4)
    assert wall.folds_mm == (1550, 2102.5, 2655)
    for course in range(4):
        side = row(wall, course, 1550, 2102.5)
        expected = [("stretcher", 215), ("header", 102.5), ("stretcher", 215)]
        alternate = [("header", 102.5), ("closer", 46.25), ("stretcher", 215),
                     ("closer", 46.25), ("header", 102.5)]
        assert [(face.role, face.width_mm) for face in side] == (
            expected if course % 2 == 0 else alternate)
        for fold_mm in wall.folds_mm:
            left = row(wall, course, end_mm=fold_mm)[::-1]
            right = row(wall, course, start_mm=fold_mm)
            assert left[0].right_mm == right[0].left_mm == fold_mm
            assert {left[0].role, right[0].role} == {"stretcher", "header"}
            header_side = left if left[0].role == "header" else right
            assert header_side[1].role == "closer"
            assert header_side[1].cut and header_side[1].width_mm == 46.25
            assert sum(set(unit.faces) == {left[0], right[0]} for unit in wall.units) == 1
        end = row(wall, course)[0]
        assert end.left_mm == 0 and end.cut and end.role == ("bat" if course % 2 == 0 else "cut")
        assert end.width_mm == (143.75 if course % 2 == 0 else 200)


def test_folded_pier_has_no_duplicate_or_intersecting_bricks():
    wall = pier_wall(1550, 4)
    for course in range(4):
        footprints = []
        for unit in wall.units:
            if unit.course == course:
                boxes = [wall.plan_bounds_mm(face) for face in unit.faces]
                assert all(box == boxes[0] for box in boxes)
                footprints.append(boxes[0])
        for first, second in combinations(footprints, 2):
            assert any(first[i+2] <= second[i] or second[i+2] <= first[i] for i in (0, 1))


def test_plank_lengths_and_seed():
    first = planks(2600, 5, seed=4)
    widths = [face.width_mm for unit in first.units for face in unit.faces if not face.cut]
    assert len(set(widths)) >= 3
    assert first == planks(2600, 5, seed=4)
    assert first != planks(2600, 5, seed=9)
    assert all(row(first, course)[-1].right_mm == 2600 for course in range(5))


@pytest.mark.parametrize("pattern", ["herringbone", "basket-weave"])
def test_paving_pattern(pattern):
    layout = fixtures()[pattern]
    faces = [unit.faces[0] for unit in layout.units]
    assert any(face.cut for face in faces)
    assert {face.rotation_deg for face in faces} == {0, 90}
    horizontal = [face for face in faces if not face.cut and face.rotation_deg == 0]
    assert len(horizontal) >= 6
    for face in horizontal:
        mates = [other for other in horizontal if other.left_mm == face.left_mm and
                 abs(other.bottom_mm - face.bottom_mm) == 112.5]
        if 112.5 <= face.bottom_mm < layout.height_mm - 225:
            assert len(mates) == (1 if pattern == "basket-weave" else 0)


@pytest.mark.parametrize("role,height_mm,depth_mm", [
    ("soldier", 215, 102.5), ("rowlock", 102.5, 215)
])
def test_course_follows_sloping_line(role, height_mm, depth_mm):
    layout = fixtures()[role]
    faces = row(layout, 0)
    assert layout.point_mm(0, 0) == (0, 0)
    assert layout.point_mm(layout.width_mm, 0) == pytest.approx((960, 280))
    assert faces[-1].cut and faces[-1].width_mm == 55
    for face in faces[:-4]:
        assert (face.role, face.width_mm, face.height_mm, face.depth_mm) == (
            role, 65, height_mm, depth_mm)
        assert dist(layout.point_mm(face.left_mm, 0),
                    layout.point_mm(face.right_mm, 0)) == pytest.approx(65)

