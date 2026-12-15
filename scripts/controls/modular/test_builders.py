"""Independently check chart folds, clean geometry and deterministic break shapes."""
from collections import Counter
from itertools import combinations

import numpy as np
import pytest

from wall_fixtures import fixtures
from materials.modular.build.closures import core_mesh
from materials.modular.build.mortar import mortar_mesh
from materials.modular.build.units import prototype, unit_mesh
from materials.modular.layout.coverage import measure
from materials.modular.layout.joints import network


def edge_counts(faces):
    return Counter(tuple(sorted((a, b))) for face in faces
                   for a, b in zip(face, face[1:]+face[:1]))


def test_physical_corner():
    charts = fixtures("corner")
    assert charts == fixtures("corner")
    base, wall, coping = charts
    assert base.point_mm(0, base.layout.height_mm)[1] == pytest.approx(0)
    assert wall.layout.folds_mm == (1550, 2054, 2558)
    assert wall.origin_mm[2]-base.point_mm(0, base.layout.height_mm)[2] == pytest.approx(12)
    assert coping.origin_mm[2]-wall.origin_mm[2]-wall.layout.height_mm == pytest.approx(12)
    for chart in charts:
        clearance = measure(chart.layout)
        assert max(clearance.excess_mm, clearance.shortfall_mm, clearance.overlap_mm) < 1e-8
        assert len(set(unit.key for unit in chart.layout.units)) == len(chart.layout.units)
        slots = {}
        for unit in chart.layout.units:
            boxes = {chart.layout.plan_bounds_mm(face) for face in unit.faces}
            assert len(boxes) == 1
            slots.setdefault(unit.course, []).append(boxes.pop())
        for boxes in slots.values():
            for first, second in combinations(boxes, 2):
                assert any(first[i+2] <= second[i] or second[i+2] <= first[i] for i in (0, 1))


@pytest.mark.parametrize("fixture", ["panel", "corner"])
def test_clean_fields_and_closed_units(fixture):
    keys = {prototype(unit, True, 42)
            for chart in fixtures(fixture) for unit in chart.layout.units}
    changed = 0
    for key in keys:
        clean, masks, shape, faces = unit_mesh(key, 2.5)
        original, fields, intact, _ = unit_mesh(key, 2.5, chips=False)
        assert np.array_equal(original, clean)
        assert all(np.array_equal(value, fields[name]) for name, value in masks.items())
        assert set(edge_counts(faces).values()) == {2}
        assert np.array_equal(shape, unit_mesh(key, 2.5)[2])
        affected = np.any(shape != intact, axis=1)
        assert (fields["unit-edge-mm"][affected] <= 8).all()
        changed += affected.any()
    assert 0 < changed < len(keys)


def test_joint_spans_meet_at_t_and_fold():
    for chart in [fixtures("panel")[0], fixtures("corner")[1]]:
        vertices, faces = mortar_mesh(chart, network(chart.layout), 1.25)
        counts = edge_counts(faces)
        assert max(counts.values()) <= 2
        assert all(len(face) == len(set(face)) for face in faces)
        for fold_mm in chart.layout.folds_mm:
            start = chart.point_mm(fold_mm, 63)
            center = vertices.index(start)
            assert sum(1 for edge, count in counts.items() if center in edge and count == 2) >= 2


def test_core_stays_inside_the_unit_ends():
    for chart in (fixtures("panel")[0], fixtures("corner")[1]):
        levels = {float(z)-chart.origin_mm[2] for _, _, z in core_mesh(chart)[0]}
        assert 0 < min(levels) and max(levels) < chart.layout.height_mm
