"""Control for materials.vegetation.tree.wood.ring_folds, without Blender: a folded ring is laid between its neighbours; rings that only lie
close, a rounded end and a ring that would have to move far stay as the vendor made them; no mend leaves or makes a fold elsewhere.

    uv run --no-project --with numpy python scripts/controls/vegetation/ring_folds_check.py"""
from pathlib import Path
import sys
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"blender"))
sys.modules |= {name: mock.MagicMock() for name in ("bpy", "mathutils", "mathutils.bvhtree")}         # imported beside what is tested
from materials.vegetation.tree.wood import ring_folds

RADIUS_M, RING_APART_M, POINTS = .4, .2, 12


def tube(tilts_m, radii_m, aside_m):
    """A trunk of rings, each with its own tilt, radius and shift to the side: vertices, triangles, picture coordinates."""
    around, along = np.meshgrid(np.arange(POINTS+1)/POINTS, np.arange(len(tilts_m)))
    angle, height = 2*np.pi*around, RING_APART_M*along+np.array(tilts_m)[:, None]*np.cos(2*np.pi*around)
    radius_m = np.array(radii_m)[:, None]
    vertices = np.stack([radius_m*np.cos(angle)+np.array(aside_m)[:, None], radius_m*np.sin(angle), height], -1).reshape(-1, 3)
    low = (np.arange(len(tilts_m)-1)[:, None]*(POINTS+1)+np.arange(POINTS)).ravel()
    triangles = np.r_[np.c_[low, low+1, low+POINTS+1], np.c_[low+1, low+POINTS+2, low+POINTS+1]]
    return vertices, triangles, np.stack([around, along/10], -1).reshape(-1, 2)[triangles]


def smoothed(tilts_m, radii_m=None, aside_m=None):
    """The trunk before and after."""
    vertices, triangles, uv = tube(tilts_m, radii_m or [RADIUS_M]*len(tilts_m), aside_m or [0]*len(tilts_m))
    return vertices, ring_folds.smoothed(vertices, triangles, uv, np.zeros(len(triangles)))


def rises(vertices):
    """How far each ring lies over the last one, at every place round it."""
    return np.diff(vertices[:, 2].reshape(-1, POINTS+1), axis=0)


folded, mended = smoothed([0, 0, 0, .11, -.11, 0, 0, 0])
assert (rises(folded) < 0).any(), "the test trunk has no fold"
assert (rises(mended) > .1).all(), rises(mended)
assert np.allclose(np.hypot(*mended[:, :2].T), RADIUS_M, atol=.02), "the trunk changed its width"
for case, tilts_m, radii_m in (("sound", [0, .02, .04, .06, .04, .02, 0, 0], None), ("rings that only lie close", [0, 0, 0, .095, -.095, 0, 0, 0], None),
                               ("a rounded end", [0, 0, 0, 0, .11, -.11, .11, -.11], [.4, .4, .4, .38, .34, .28, .2, .1]), ("a ring far out of place", [0, 0, 0, .3, -.3, 0, 0, 0], None)):
    before, after = smoothed(tilts_m, radii_m)
    assert (before == after).all(), f"{case}: the trunk was changed"
for case, tilts_m, radii_m, aside_m in (("a fold on a trunk that gets thinner", [.31, .31, .31, .12, -.12, -.31, -.31, -.31], [.43, .43, .43, .4, .4, .37, .37, .37], None),
                                        ("a fold beside a tight bend", [-.0995, -.0995, .0995, .11, -.11, -.0995, -.0995, -.0995], None, [.11, -.08, 0, .07, .07, 0, 0, 0])):
    before, after = smoothed(tilts_m, radii_m, aside_m)
    run = ring_folds.rings_of(np.arange(len(before)), *np.stack(np.meshgrid(np.arange(POINTS+1)/POINTS, np.arange(len(tilts_m))/10), -1).reshape(-1, 2).T)[0]
    behind = [ring_folds.measured(vertices, run)[0] < 0 for vertices in (before, after)]
    assert (before == after).all() or not (behind[1] & ~behind[0]).any() and behind[1].sum() < behind[0].sum(), f"{case}: the mend left or made a fold"
_, wider = smoothed([0, 0, -.04, .15, -.15, -.18, 0, 0])
assert (rises(wider) > 0).all(), "a fold that asks for a wider mend was left"
assert all(ring_folds.goes_round(np.arange(sides)/sides) for sides in (8, 9, 10)) and not ring_folds.goes_round(np.arange(9)/12), "a welded ring is not known, or half a ring taken for one"
print("ok: ring folds")
