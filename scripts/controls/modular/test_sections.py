"""Check physical section coordinates independently of the plotting code."""
import pytest

from layout_fixtures import fixtures
from materials.modular.layout.glass import glass_panels, joint_widths_mm
from materials.modular.layout.joints import network
from materials.modular.layout.profiles import section


@pytest.mark.parametrize("profile,low_mm,high_mm,depth_mm", [
    ("flush", 0, 0, 0), ("weathered", 0, -3, 3), ("struck", -3, 0, 3),
    ("concave", 0, 0, 3), ("v", 0, 0, 3), ("raked", -3, -3, 3),
    ("beaded", 0, 0, -3), ("tuckpointed", 0, 0, -2)
])
def test_profiles(profile, low_mm, high_mm, depth_mm):
    shape = section(profile, width_mm=12)
    assert shape.surface_mm[0] == (-6, low_mm)
    assert shape.surface_mm[-1] == (6, high_mm)
    assert bool(shape.fillet_mm) == (profile == "tuckpointed")
    heights_mm = [y for x, y in shape.surface_mm + shape.fillet_mm]
    assert (min(heights_mm) if depth_mm >= 0 else max(heights_mm)) == -depth_mm
    for loop in (shape.backing_mm, shape.fillet_mm):
        if loop:
            assert loop[0] == loop[-1]
            assert len(set(loop)) >= 3
            assert sum(x*v - y*u for (x, y), (u, v) in zip(loop, loop[1:])) != 0
    assert min(y for x, y in shape.backing_mm) == -12
    if profile == "v":
        assert shape.surface_mm[1] == (0, -3)
    if profile in ("concave", "beaded"):
        assert len(shape.surface_mm) > 5


@pytest.mark.parametrize("length_mm,radius_mm,outer_mm", [
    (190, 1600, 20), (240, 2000, 20), (190, 1000, 26)
])
def test_curved_width(length_mm, radius_mm, outer_mm):
    assert joint_widths_mm(length_mm, 10, 80, radius_mm) == pytest.approx((10, outer_mm))


def test_glass_uses_both_widths():
    panels = fixtures()
    for side, width_mm in (("inner", 10), ("outer", 20)):
        layout = panels["glass-" + side]
        assert layout.width_mm == 190 * 6 + 5 * width_mm
        assert all(face.width_mm == 190 for unit in layout.units for face in unit.faces)
    assert [unit.key for unit in panels["glass-inner"].units] == [
        unit.key for unit in panels["glass-outer"].units]


def test_fractional_opening_preserves_adjacency():
    inner, outer = glass_panels(6, 4, 1500)
    assert outer.head_mm == pytest.approx(20 + 2/3)
    assert len(network(inner)) == len(network(outer)) == 58
