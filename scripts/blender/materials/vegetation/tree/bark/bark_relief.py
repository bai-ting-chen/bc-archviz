"""The relief of a scan as the grooves need it: height without the swells of the wood, the narrow cracks, and the plate tops beside
every place. All sizes count in ridge widths. The small relief on the plates is kept apart (bark_small_relief.py).
"""
from functools import cache

import numpy as np

from materials.vegetation.tree.bark import bark_small_relief
from materials.vegetation.tree.bark.picture_arrays import averaged
from materials.vegetation.tree.bark import scan_facts

RIDGE_PX = 60                           # a ridge gets at least this many pixels, as far as the scan has them
SWELL_SIZE = 2.5                        # relief wider than this is the shape of the wood, not bark
NARROW_SIZE = .22                       # a valley narrower than this is a crack and dark; a wider one is just lower bark
TOPS_WITHIN, TOPS_EVENED = .7, .2        # a groove is measured from the highest place this near
DEEPEST_SHARE = .95                     # share of the scan that lies below full crack darkness


def widened(picture, distance_px, pick):
    """The largest or smallest value within a square of the given width; the picture tiles."""
    for axis in (0, 1):
        result = picture
        for step in range(1, distance_px//2+1):
            result = pick(result, pick(np.roll(picture, step, axis), np.roll(picture, -step, axis)))
        picture = result
    return picture


def narrow_valleys(height, width_px):
    """Depth of the valleys narrower than the given width: what is left when they are filled."""
    filled = widened(widened(height, width_px, np.maximum), width_px, np.minimum)
    return filled-height


def level_relief(height, ridge_px):
    """Height without the swells of the wood, a mask of the narrow cracks, and the level of the plate tops beside every place. height: 0 to 1."""
    def average(picture, size):
        return averaged(picture[..., None], size*ridge_px)[..., 0]

    shape = height-average(height, SWELL_SIZE)
    valley = narrow_valleys(height, round(NARROW_SIZE*ridge_px))
    tops = np.maximum(shape, average(widened(shape, round(TOPS_WITHIN*ridge_px), np.maximum), TOPS_EVENED))
    return shape+.5, np.clip(valley/np.quantile(valley, DEEPEST_SHARE), 0, 1)**1.2, tops+.5


@cache
def relief_picture(folder):
    """Level height in red, crack mask in green and plate tops in blue for one scan."""
    ridges = scan_facts.ridges_per_tile(folder)
    width_px = 2048 if ridges*RIDGE_PX <= 2048 else 4096
    height = bark_small_relief.split(folder)[0]         # the small relief is added again after the grooves are shaped
    step = max(1, height.shape[1]//width_px)
    height = height[:height.shape[0]//step*step].reshape(height.shape[0]//step, step, -1, step).mean((1, 3))
    shape, crack, tops = level_relief(height, height.shape[1]/ridges)
    return np.dstack([shape, crack, tops]).astype(np.float32)

