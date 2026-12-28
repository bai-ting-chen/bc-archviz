"""Real depth for trunks seen close when the card cannot hold it for all of them at once: the picture is rendered without, then each group of
neighbouring trunks once more in a box of its own with real depth, and the boxes are laid into the picture and its masks. stand_scene.py shows the order."""
from contextlib import contextmanager

import bpy
import numpy as np
import OpenImageIO as oiio

from materials.vegetation.tree.edit.bark_mask import set_for_now
from materials.vegetation.tree.stand.trunk_body import girth_of_points

STEM_SHARE = .3                         # of the largest girth: thinner wood is a limb, and a box may cut it
UNDER_FOOT_M = .35                      # so far below the foot a box goes on, for roots and the soil on them
BESIDE_STEM = .1                        # of the width of its trunk a box is wider on each side, for the relief that stands out
SIDE_FADE, TOP_FADE = .005, .04         # over which a box runs out, in widths and heights of the picture; a trunk goes on over the top


def box_of(trunk, camera, size_px, up_to_m):
    """Left, top, right and bottom in pixels of a trunk up to a height over its foot, or None if it is not in the picture."""
    points = np.empty((len(trunk.data.vertices), 3), np.float32)
    trunk.data.vertices.foreach_get("co", points.ravel())
    girth_m, whole = girth_of_points(trunk.data), np.array(trunk.matrix_world)
    placed = np.c_[points, np.ones(len(points))]@whole.T
    height_m = placed[:, 2]-whole[2, 3]
    stem = placed[(height_m > -UNDER_FOOT_M) & (height_m < up_to_m) & (girth_m > STEM_SHARE*girth_m.max())]
    lens = np.array(camera.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=size_px[0], y=size_px[1]))
    seen = stem@np.array(camera.matrix_world.inverted()).T@lens.T
    seen = seen[seen[:, 3] > camera.data.clip_start]
    if not len(seen):
        return None
    across, up = ((1+side*seen[:, axis]/seen[:, 3])/2*size for axis, side, size in ((0, 1, size_px[0]), (1, -1, size_px[1])))
    beside_px = BESIDE_STEM*np.ptp(across)+SIDE_FADE*size_px[0]
    left, right = max(across.min()-beside_px, 0), min(across.max()+beside_px, size_px[0])
    top, bottom = max(up.min(), 0), min(up.max()+SIDE_FADE*size_px[0], size_px[1])
    return [round(float(side)) for side in (left, top, right, bottom)] if right-left >= 1 and bottom-top >= 1 else None


def joined(boxes):
    """Boxes with the numbers of their trees, {number: box}; those that overlap become one, until none do."""
    found = []
    for number, box in boxes.items():
        numbers, touching = [number], True
        while touching:
            touching = [other for other in found if box[0] < other[0][2] and box[2] > other[0][0] and box[1] < other[0][3] and box[3] > other[0][1]]
            for other in touching:
                found.remove(other)
                box = [*(min(pair) for pair in zip(box[:2], other[0][:2])), *(max(pair) for pair in zip(box[2:], other[0][2:]))]
                numbers += other[1]
        found.append((box, sorted(numbers)))
    return found


@contextmanager
def depth_by_turns(planted):
    """Inside a with block: a function that puts real depth on the trees with these numbers and on no other of the planted ones. Afterwards, also after
    a failure, all are as they were. planted: from planted_stand.plant()."""
    depth_of = {number: [modifier for item in items for modifier in item.modifiers if modifier.type == "SUBSURF"] for number, items in planted.items()}
    before = [(modifier, modifier.show_render) for modifiers in depth_of.values() for modifier in modifiers]

    def only_on(numbers):
        for number, modifiers in depth_of.items():
            for modifier in modifiers:
                modifier.show_render = number in numbers
    try:
        yield only_on
    finally:
        for modifier, was_shown in before:
            modifier.show_render = was_shown


def only_box(box, size_px):
    """A with block in which pictures show only this box, cut to its size."""
    left, top, right, bottom = box
    # A quarter pixel up and to the right: Blender cuts off the part of a pixel, and an edge a hair too low would cost a row.
    return set_for_now(bpy.context.scene.render, use_border=True, use_crop_to_border=True,
                       border_min_x=(left+.25)/size_px[0], border_max_x=min((right+.25)/size_px[0], 1),
                       border_min_y=(size_px[1]-bottom+.25)/size_px[1], border_max_y=min((size_px[1]-top+.25)/size_px[1], 1))


def laid_in(whole, part, box):
    """Put the picture of a box over the whole one, soft towards every side that is not the edge of the picture."""
    left, top, right, bottom = box
    height, width = whole.shape[:2]
    y, x = np.mgrid[:bottom-top, :right-left]
    share = np.ones(x.shape, np.float32)
    for away, is_inside, over_px in ((x, left > 0, SIDE_FADE*width), (right-left-1-x, right < width, SIDE_FADE*width),
                                     (y, top > 0, TOP_FADE*height), (bottom-top-1-y, bottom < height, SIDE_FADE*width)):
        if is_inside:
            share *= np.clip(away/over_px, 0, 1)
    here = whole[top:bottom, left:right]
    here += (part-here)*(share[..., None] if whole.ndim == 3 else share)


def laid_in_shares(whole_of, boxes, size_px):
    """As bark_mask.coverage(): a function from an object's name to its share of every pixel, with the boxes laid in as they are into the picture.
    whole_of: the function of the whole picture. boxes: each with its own function."""
    def share_of(name):
        parts = [(box, share_in(name)) for box, share_in in boxes]
        share = whole_of(name)
        if np.ndim(share) == 0 and all(np.ndim(part) == 0 for _, part in parts):
            return 0.                       # the object is nowhere in sight
        share = np.zeros(size_px[::-1], np.float32)+share
        for box, part in parts:
            laid_in(share, part, box)
        return share
    return share_of


def read(path):
    """Red, green and blue of a picture, 0 to 1."""
    source = oiio.ImageInput.open(str(path))
    pixels = source.read_image(0, 0, 0, 3, oiio.FLOAT)
    source.close()
    return pixels


def write(path, pixels):
    """A picture of 8 bits a channel."""
    file = oiio.ImageOutput.create(str(path))
    file.open(str(path), oiio.ImageSpec(pixels.shape[1], pixels.shape[0], 3, oiio.UINT8))
    file.write_image(np.ascontiguousarray(pixels, np.float32))
    file.close()
