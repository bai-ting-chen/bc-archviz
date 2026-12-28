"""Which pixels of a picture are bark, and of which tree of a stand: to measure trunks, and to edit each by itself.

Beside <view>.png come
- <view>-bark-mask.png, the share of trunk and knots in every pixel: of the tree that has the pixel, or of all where none has it
- <view>-limbs-mask.png, the same for the part the vendor calls twigs, which holds limbs too
- <view>-trees.png, 16 bits: the number of the tree on pixels that are mostly its wood, thick or thin, 0 elsewhere
- <view>-trees.json: of every tree whose trunk is seen its number, kind, distance, pixels, box, width of the trunk in pixels, the rows of its shaft
  below the limbs, and values. All of them count the trunk and its knots only."""
import json
import math
from pathlib import Path
import tempfile

import bpy
import numpy as np

from materials.vegetation.tree.edit import bark_mask
from materials.vegetation.tree.stand.planted_stand import BARK, THIN_WOOD, object_name

SHAFT_M = .5, 2.2                       # heights over the lowest bark in sight between which a trunk is measured, below its limbs
SEEN = .6                               # a row counts where so much of the usual width is not hidden


def longest_run(row):
    """Start and end of the longest unbroken stretch of a row of pixels."""
    edges = np.flatnonzero(np.diff(np.r_[0, row.astype(np.int8), 0]))
    starts, ends = edges[::2], edges[1::2]
    widest = np.argmax(ends-starts)
    return starts[widest], ends[widest]


def shaft(own, px_per_m):
    """The trunk below its limbs: [row, first column, end] of every row in which it is seen whole. own: 1 on the bark of the tree."""
    foot = np.flatnonzero(own.any(1)).max()
    top, low = (max(0, round(foot-height_m*px_per_m)) for height_m in SHAFT_M[::-1])
    runs = [(row, *longest_run(own[row])) for row in range(top, low) if own[row].any()]
    if not runs:
        return []
    usual = np.percentile([end-start for _, start, end in runs], 75)
    return [[int(value) for value in run] for run in runs if run[2]-run[1] > SEEN*usual]


def seen(share, distance_m, px_per_m_at_1m):
    """What a picture shows of one trunk. share: of its bark in every pixel."""
    rows, columns = np.nonzero(share > .5)
    trunk = shaft(share > .5, px_per_m_at_1m/distance_m)
    return {"bark_px": len(rows), "box_px": box(rows, columns), "width_px": round(float(np.median([end-start for _, start, end in trunk])), 1) if trunk else 0., "shaft_px": trunk}


def box(rows, columns):
    """Left, top, right and bottom of these pixels."""
    return [int(value) for value in (columns.min(), rows.min(), columns.max()+1, rows.max()+1)]


def px_per_m_at_1m():
    """Pixels of a metre that is one metre in front of the active camera."""
    lens, render = bpy.context.scene.camera.data, bpy.context.scene.render
    return max(render.resolution_x, render.resolution_y)*lens.lens/lens.sensor_width


def seen_now():
    """A function from an object's name to its share of every pixel, through the active camera."""
    with tempfile.TemporaryDirectory() as folder:
        return bark_mask.coverages(folder)


def write(picture, trees, eye_m, share_of, px_per_m):
    """picture: path of the view. trees: the planted ones, in order. share_of: seen_now(). px_per_m: px_per_m_at_1m()."""
    numbers, best, trunks, limbs, visible = 0, .5, 0., 0., []
    for number, tree in enumerate(trees, 1):
        trunk, thin = (sum(share_of(object_name(number, part)) for part in parts) for parts in (BARK, THIN_WOOD))
        wood = trunk+thin
        if np.ndim(wood) == 0:              # nowhere in the picture
            continue
        has_it = wood > best
        # A pixel that belongs to a tree tells nothing of the others: an edit of this tree would draw over their twigs.
        trunks, limbs = (np.where(has_it, own, np.where(numbers > 0, before, before+own)) for before, own in ((trunks, trunk), (limbs, thin)))
        numbers, best = np.where(has_it, number, numbers), np.maximum(best, wood)
        if np.ndim(trunk) and (trunk > .5).any():
            distance_m = math.dist(tree["at_m"], eye_m[:2])
            visible.append({"number": number, "kind": tree["kind"], "distance_m": round(distance_m, 1)} | seen(trunk, distance_m, px_per_m)
                           | {"values": bpy.data.objects[object_name(number, BARK[0])].get("bark-values", "")})
    if not visible:
        raise ValueError(f"no trunk is visible in {picture}")
    beside = lambda end: Path(picture).with_name(f"{Path(picture).stem}-{end}")
    for end, share in (("bark-mask.png", trunks), ("limbs-mask.png", limbs)):
        bark_mask.write_grey(beside(end), np.rint(255*np.clip(share+np.zeros(numbers.shape), 0, 1)))
    bark_mask.write_grey(beside("trees.png"), numbers, np.uint16)
    beside("trees.json").write_text(json.dumps(sorted(visible, key=lambda tree: -tree["bark_px"]), indent=1))
    print("TREE MASKS", len(visible), "trees show bark", flush=True)
