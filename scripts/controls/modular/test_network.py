"""Coverage, identity and joint topology checks shared by every fixture."""
from collections import Counter, defaultdict
from dataclasses import replace

import pytest

from layout_fixtures import fixtures
from materials.modular.layout.bonds import brick_panel
from materials.modular.layout.coverage import measure
from materials.modular.layout.joints import network
from materials.modular.layout.paving import paving
from materials.modular.layout.records import variation


@pytest.mark.parametrize("name", list(fixtures()))
def test_partition_and_keys(name):
    layout = fixtures()[name]
    assert layout == fixtures()[name]
    keys = [unit.key for unit in layout.units]
    assert len(keys) == len(set(keys)) > 1
    assert len({variation(key, 4) for key in keys}) == len(keys)
    assert all(variation(key, 4) == variation(key, 4) != variation(key, 5) for key in keys)
    for unit in layout.units:
        for face in unit.faces:
            assert 0 <= face.left_mm < face.right_mm <= layout.width_mm
            assert 0 <= face.bottom_mm < face.top_mm <= layout.height_mm
            assert face.cut == (face.actual_mm != face.nominal_mm)
            assert face.width_mm <= face.nominal_mm[0]
            assert face.height_mm <= face.nominal_mm[1]
    result = measure(layout)
    assert result.overlap_mm == result.excess_mm == result.shortfall_mm == 0
    assert result.gap_mm == max(layout.head_mm, layout.bed_mm)


def test_errors_are_measured():
    panel = fixtures()["stack"]
    first, *others = panel.units
    face = first.faces[0]
    for change_mm, field, expected_mm in ((-5, "excess_mm", 5), (4, "shortfall_mm", 4),
                                         (12, "overlap_mm", 2)):
        changed = replace(face, right_mm=face.right_mm + change_mm)
        broken = replace(panel, units=(replace(first, faces=(changed,)), *others))
        assert getattr(measure(broken), field) == expected_mm
    assert measure(replace(panel, units=tuple(others))).excess_mm > 0


def test_edges_that_land_in_a_joint():
    panel = brick_panel("stretcher", 670, 2)
    assert any(unit.faces[0].role == "bat" for unit in panel.units)
    for layout in (panel, paving("herringbone", 900, 780)):
        result = measure(layout)
        assert result.overlap_mm == result.excess_mm == result.shortfall_mm == 0
        assert max(edge.end_mm[0] for edge in network(layout)) == layout.width_mm


def _meets_edge(face, layout, joint, point, sign):
    """Check the actual opposing edge at a point on a centreline."""
    x, y = point
    offset_mm = sign*joint.width_mm/2
    if joint.across == (1, 0):
        edge_mm = face.right_mm if sign < 0 else face.left_mm
        return (x+offset_mm == edge_mm and
                face.bottom_mm-layout.bed_mm/2 <= y <= face.top_mm+layout.bed_mm/2)
    edge_mm = face.top_mm if sign < 0 else face.bottom_mm
    return (y+offset_mm == edge_mm and
            face.left_mm-layout.head_mm/2 <= x <= face.right_mm+layout.head_mm/2)


@pytest.mark.parametrize("name", list(fixtures()))
def test_continuous_graph(name):
    layout = fixtures()[name]
    joints = network(layout)
    assert joints == network(replace(layout, units=layout.units[::-1]))
    faces = {unit.key: unit.faces for unit in layout.units}
    keys = set(faces)
    links = defaultdict(set)
    degree = Counter()
    seen = set()
    for joint in joints:
        start, end = joint.start_mm, joint.end_mm
        assert start < end and (start, end) not in seen
        seen.add((start, end))
        degree.update((start, end))
        links[start].add(end)
        links[end].add(start)
        assert joint.profile == layout.profile
        vertical = start[0] == end[0]
        assert joint.across == ((1, 0) if vertical else (0, 1))
        assert joint.negative != joint.positive
        assert {joint.negative, joint.positive} - {None} <= keys
        if None in (joint.negative, joint.positive):
            assert joint.width_mm == 0
            assert start[0] in (0, layout.width_mm) if vertical else start[1] in (0, layout.height_mm)
        else:
            assert joint.width_mm == (layout.head_mm if vertical else layout.bed_mm)
            for fraction in (0.1, 0.5, 0.9):
                x, y = (a + fraction*(b-a) for a, b in zip(start, end))
                for key, sign in ((joint.negative, -1), (joint.positive, 1)):
                    assert any(_meets_edge(face, layout, joint, (x, y), sign) for face in faces[key])
    visited = set()
    pending = [(0, 0)]
    while pending:
        node = pending.pop()
        if node not in visited:
            visited.add(node)
            pending.extend(links[node])
    assert visited == set(degree)
    # Euler's formula includes one exterior region and one per physical piece.
    assert len(degree) - len(joints) + len(layout.units) == 1
    assert set(keys) == {key for edge in joints for key in (edge.negative, edge.positive) if key}
    for joint in joints:
        for (x, y), kind in zip((joint.start_mm, joint.end_mm), joint.ends):
            if x in (0, layout.width_mm) or y in (0, layout.height_mm):
                assert kind == "boundary" and degree[x, y] in (2, 3)
            elif x in layout.folds_mm:
                assert kind == "corner" and degree[x, y] == 2
            else:
                assert kind == {3: "T", 4: "cross"}[degree[x, y]]


def test_complete_stack_and_flemish_beds():
    for name, kind in (("stack", "cross"), ("flemish", "T"), ("pier", "corner")):
        layout = fixtures()[name]
        joints = network(layout)
        assert any(kind in joint.ends for joint in joints)
        for course in range(1, 4):
            height_mm = 75*course - 5
            assert sum(edge.end_mm[0] - edge.start_mm[0] for edge in joints
                       if edge.start_mm[1] == edge.end_mm[1] == height_mm) == layout.width_mm


def test_treatments():
    layouts = fixtures()
    assert layouts["boards"].treatment == "impression"
    assert layouts["random-planks"].treatment == "open"
    assert layouts["pier"].treatment == "filled"
