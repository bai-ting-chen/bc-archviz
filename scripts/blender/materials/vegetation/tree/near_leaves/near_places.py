"""Render only the places of near leaves in a finished scene again, with a recipe, to lay them into the finished picture (lay_in_leaves.py).

    near_places.render({leaf_object: (asset, "variant-03"), ...}, out_folder, samples=768)

In the scene as it was rendered, with its camera active and its resolution set. For every place <out>/<number>.exr: linear light, "before" and
"after", how much of a pixel the planted leaves covered and the new ones cover, "depth-before" and "depth-after", the distance; and <out>/places.json."""
import json
from pathlib import Path
import tempfile
import time

import bpy
import numpy as np

from materials.vegetation.tree.connected import joined_points
from materials.vegetation.tree.edit import bark_mask
from materials.vegetation.tree.near_leaves import linear_render, near_leaves
from materials.vegetation.tree.stand.close_trunks import only_box

CELL_PX, GAP_CELLS, MARGIN_PX = 8, 8, 24         # places are looked for in cells; closer than twice the gap they are one; room round each
LEAST_CELLS = 56                        # smaller clusters stay as they are
FARTHEST_M = 1e4                        # the sky; 16 bits hold no more than six times that
FULL_CELL = .08                         # share of near leaves from which a cell counts


def widened(cells, steps):
    """True cells with their neighbours, several times."""
    for _ in range(steps):
        padded = np.pad(cells, 1)
        cells = padded[1:-1, 1:-1] | padded[:-2, 1:-1] | padded[2:, 1:-1] | padded[1:-1, :-2] | padded[1:-1, 2:]
    return cells


def boxes_round(near):
    """Boxes in pixels (left, top, right, bottom) round the clusters of a picture of true and false."""
    height, width = near.shape
    rows, columns = height//CELL_PX, width//CELL_PX
    cells = near[:rows*CELL_PX, :columns*CELL_PX].reshape(rows, CELL_PX, columns, CELL_PX).mean((1, 3)) > FULL_CELL
    joined, number = widened(cells, GAP_CELLS), np.arange(rows*columns).reshape(rows, columns)
    pairs = [np.c_[one[both], other[both]] for one, other, both in ((number[1:], number[:-1], joined[1:] & joined[:-1]), (number[:, 1:], number[:, :-1], joined[:, 1:] & joined[:, :-1]))]
    cluster = joined_points(rows*columns, np.concatenate(pairs)).reshape(rows, columns)
    boxes = []
    for one in np.unique(cluster[cells]):
        y, x = np.nonzero(cells & (cluster == one))
        if len(y) >= LEAST_CELLS:
            boxes.append([max(int(x.min())*CELL_PX-MARGIN_PX, 0), max(int(y.min())*CELL_PX-MARGIN_PX, 0),
                          min(int(x.max()+1)*CELL_PX+MARGIN_PX, width), min(int(y.max()+1)*CELL_PX+MARGIN_PX, height)])
    return sorted(boxes, key=lambda box: (box[2]-box[0])*(box[3]-box[1]))


def covered(names):
    """How much of every pixel inside the border these objects cover, and the distance."""
    with tempfile.TemporaryDirectory() as folder, linear_render.active_layer_alone(), bark_mask.set_for_now(bpy.context.view_layer, use_pass_z=True):
        bark_mask.coverages(folder)
        raw = Path(folder)/"coverage.exr"
        (codes, pairs), depth = bark_mask.coverage_pairs(raw), linear_render.of_pass(raw, "Depth", "Z")[..., 0]
    wanted = [codes[name] for name in names if name in codes]
    return np.clip(sum(np.where(np.isin(which, wanted), share, 0) for which, share in pairs), 0, 1), np.minimum(depth, FARTHEST_M)


def render(planted, out, samples, recipe=None, near_m=near_leaves.NEAR_M):
    """planted: leaf objects with the tree folder and variant of each. The leaves of the scene stay changed. Returns the boxes, the smallest first: its
    time tells how long the others take."""
    out, camera, settings = Path(out), bpy.context.scene.camera, bpy.context.scene.render
    out.mkdir(parents=True, exist_ok=True)
    names, recipe = {item.name for item in planted}, recipe or near_leaves.recipe_with({})
    with bark_mask.set_for_now(settings, use_border=False, use_crop_to_border=False):
        before, depth = covered(names)
        size_px = before.shape[::-1]        # as rendered, whatever the percentage of the resolution is
        boxes = boxes_round((before > .5) & (depth < near_m))
        print("NEAR PLACES", boxes, f"{sum((right-left)*(bottom-top) for left, top, right, bottom in boxes)/before.size:.0%} of the picture", flush=True)
        for item, (asset, variant) in planted.items():
            names |= {leaf.name for leaf in near_leaves.give(item, asset, variant, recipe, near_leaves.seen_near(camera, size_px, near_m))}
        for number, box in enumerate(boxes, 1):
            began, (left, top, right, bottom) = time.time(), box
            with only_box(box, size_px):
                light, (after, depth_after), here = linear_render.taken(samples), covered(names), np.s_[top:bottom, left:right]
            linear_render.write_exr(out/f"{number}.exr", light, **{"before": before[here], "after": after, "depth-before": depth[here], "depth-after": depth_after})
            print("PLACE", number, "of", len(boxes), round(time.time()-began), "s", flush=True)
    (out/"places.json").write_text(json.dumps({"size_px": size_px, "boxes_px": boxes}, indent=1)+"\n")
    return boxes
