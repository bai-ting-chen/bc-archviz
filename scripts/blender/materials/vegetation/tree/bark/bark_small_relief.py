"""The small relief of a scan as a layer of its own: grain, crumbs and checks on the faces of the plates.

bark_relief.py and bark_grooves.py shape plates and grooves; they work on the scan without this relief, so that a plate stays
rough however shallow the groove beside it is. What the height map can
hold is real displacement; what is finer comes from the scan's normal map as shading, and nothing is counted twice. All sizes
count in ridge widths.
"""
from functools import cache

import numpy as np

from materials.vegetation.tree.bark.picture_arrays import averaged
from materials.vegetation.tree.bark import scan_facts

FULL_PX = 4096
FACE_WITHIN, FACE_EVENED = .7, .2       # plate tops: the highest place this near, evened over the second distance
FACE_ENDS = .25, .6                     # shares of a deep valley where a face starts to be a groove, and is one
LARGEST = .16                           # relief wider than about four times this belongs to the plate, not to its face
ELSEWHERE = .37, .41                    # shift to that other part, in tiles
FINEST = .012                           # relief narrower than about four times this is shaded and not displaced


def highest_near(height, distance_px):
    """For every pixel the highest value within a distance. The picture tiles."""
    for axis in (0, 1):
        result, reach = height, 1
        while reach <= distance_px//2:              # doubling steps: every place within the distance is seen
            result = np.maximum(result, np.maximum(np.roll(result, reach, axis), np.roll(result, -reach, axis)))
            reach *= 2
        height = result
    return height


@cache
def split(folder):
    """The scan's height without its small relief, and the small relief, 0 in the grooves."""
    height = scan_facts.data_picture(scan_facts.scan_facts(folder)["maps"]["Displacement"], FULL_PX)[..., 0].astype(np.float32)
    ridge_px = height.shape[1]/scan_facts.ridges_per_tile(folder)

    def average(picture, size):
        return averaged(picture[..., None], size*ridge_px)[..., 0].astype(np.float32)

    valley = np.maximum(average(highest_near(height, FACE_WITHIN*ridge_px), FACE_EVENED)-height, 0)
    start, end = (share*np.quantile(valley, .95) for share in FACE_ENDS)
    face = np.clip((end-valley)/(end-start), 0, 1)
    around = average(height*face, LARGEST)/np.maximum(average(face, LARGEST), .05)
    small = (height-around)*face
    return height-small, average(small, FINEST)


def small_relief(folder):
    """Small relief as a picture, in units of the scan's height: in red as it lies on the faces, in green from another part of the
    scan where there is no face, so that floors and walls of grooves are as rough as the plates."""
    small = split(folder)[1]
    elsewhere = np.roll(small, tuple(round(share*size) for share, size in zip(ELSEWHERE, small.shape)), (0, 1))
    strength = averaged((small**2)[..., None], small.shape[1]/scan_facts.ridges_per_tile(folder)*LARGEST)[..., 0]
    bare = 1-np.clip(strength/np.quantile(strength, .5), 0, 1)
    return np.dstack([small, elsewhere*bare, np.zeros_like(small)])


def finest_normal(folder):
    """The scan's normal map with only what is too fine for the height map."""
    normal = scan_facts.data_picture(scan_facts.scan_facts(folder)["maps"]["Normal"], FULL_PX)*2-1
    fine = normal-averaged(normal, FINEST*normal.shape[1]/scan_facts.ridges_per_tile(folder))
    fine[..., 2] = np.sqrt(np.clip(1-fine[..., 0]**2-fine[..., 1]**2, .05, 1))
    return fine/2+.5
