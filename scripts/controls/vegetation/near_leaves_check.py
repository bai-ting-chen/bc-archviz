"""Control for laying near leaves into a finished picture (near_leaves/lay_in_leaves.py), without Blender: a leaf before a bright sky moves and gets
darker; it goes back towards its old lightness, and the sky behind and beside it stays as it is.

    uv run --no-project --with numpy --with scipy --with opencv-python --with openexr python scripts/controls/vegetation/near_leaves_check.py"""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"blender"))
from materials.vegetation.tree.near_leaves.lay_in_leaves import laid_in, lightness_matched

SKY, OLD_LEAF, NEW_LEAF, MOVED_PX, LEAF_M = 1., .2, .1, 10, 5.
SIDE_PX, LEAF_PX = 200, 80


def pictured(first_column, lightness):
    """A square leaf before the sky, its columns at the sides covering half a pixel: light, coverage and distance."""
    covered = np.zeros((SIDE_PX, SIDE_PX), np.float32)
    rows = np.s_[60:60+LEAF_PX]
    covered[rows, first_column:first_column+LEAF_PX] = 1
    covered[rows, [first_column, first_column+LEAF_PX-1]] = .5
    light = np.repeat((covered*lightness+(1-covered)*SKY)[..., None], 3, 2).astype(np.float32)
    return light, covered, np.where(covered > 0, LEAF_M, 1e4)


old, before, depth_before = pictured(60, OLD_LEAF)
new, after, depth_after = pictured(60+MOVED_PX, NEW_LEAF)
result, share = laid_in(old, {"light": new, "before": before, "after": after, "depth-before": depth_before, "depth-after": depth_after}, (True,)*4)
result = result[..., 0]
sky = after == 0
assert (share[(before == 1) & sky] > .99).all(), "the old leaf still shows where it stood"
assert np.abs(result[sky]-SKY).max() < .01, f"the sky changed to {result[sky].min():.2f} to {result[sky].max():.2f}"
assert result.max() < SKY+.01, f"the rim of the leaf is lighter than the sky behind it: {result.max():.2f}"
assert np.allclose(result[after == 1], NEW_LEAF*(OLD_LEAF/NEW_LEAF)**.8, atol=.01), "the leaf did not go back towards its old lightness"
lighter, _, _ = pictured(60, .4)
place = {"before": before, "after": after}
matched = lightness_matched(new, lighter, place, *[np.zeros(after.shape, bool)]*2)[..., 0]
wanted = after*NEW_LEAF*(.4/NEW_LEAF)**.8+(1-after)*SKY
assert np.allclose(matched, wanted, atol=.01), f"half covered pixels are {matched[after == .5].max():.2f}, not {wanted[after == .5].max():.2f}"
print("ok: near leaves laid in")
