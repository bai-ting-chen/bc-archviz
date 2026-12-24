"""Faults of the bark's picture on the trunk: heights where it breaks off along a level line, and places where it is pulled into long streaks.
On cracked bark a second set of coordinates covers a break; bark that shows its picture in one piece shows it openly."""
import numpy as np

from materials.vegetation.tree.wood.joint_turns import gradients

MOST_CUT = .15                              # share of the way round that may break at one height: in the crotch of a limb it does
JUMP = 1e-3                             # of the picture's height
LEVEL = .3                              # rise against length up to which an edge counts as level
BAND = .1                               # height within which breaks add up, in widths of the trunk
MOST_STRETCHED = .1                               # share of the wood in one band that may be stretched: good trees have .04 at most
STRETCHED = 1/3                         # of the usual rate at which the picture runs up the trunk
STRETCH_BAND = .25                              # height of a band in widths of the trunk


def largest_cut(points, faces, along, girth_m, fold):
    """The largest share of the way round at which the picture jumps at one height, and that height. faces are those of the trunk,
    along is the picture's V per corner. fold is above 0 per point where a limb presses bark on bark: a jump belongs there."""
    ends = np.concatenate([faces[:, [i, (i+1) % 3]] for i in range(3)])
    value = np.concatenate([along[:, [i, (i+1) % 3]] for i in range(3)]).astype(float)
    turned = ends[:, 0] > ends[:, 1]
    ends[turned], value[turned] = ends[turned][:, ::-1], value[turned][:, ::-1]
    order = np.lexsort((ends[:, 1], ends[:, 0]))
    ends, value = ends[order], value[order]
    twice = np.flatnonzero((ends[1:] == ends[:-1]).all(1))
    breaks = twice[abs(value[twice+1]-value[twice]).max(1) > JUMP]
    edge = points[ends[breaks, 1]]-points[ends[breaks, 0]]
    length_m = np.linalg.norm(edge, axis=1)
    level = (abs(edge[:, 2]) < LEVEL*length_m) & (fold[ends[breaks]].min(1) <= 0)
    if not level.any():
        return 0., 0.
    height_m, band_m = points[ends[breaks[level], 0], 2], BAND*girth_m/np.pi
    band = np.round((height_m-height_m.min())/band_m).astype(int)
    total_m = np.bincount(band, length_m[level])
    return float(total_m.max()/girth_m), float(np.argmax(total_m)*band_m+height_m.min())


def largest_stretch(points, faces, picture, girth_m):
    """The largest share of a band round the trunk that is stretched, and its height. faces are those of the trunk, picture holds U and V
    per corner. Wood in the soil does not count."""
    _, size, (_, upward) = gradients(points, faces, picture)
    height_m, rate = points[faces].mean(1)[:, 2], np.linalg.norm(upward, axis=1)
    shows = height_m > 0
    height_m, rate, size = height_m[shows], rate[shows], size[shows]
    order = np.argsort(rate)
    covered = np.cumsum(size[order])
    usual = rate[order][np.searchsorted(covered, covered[-1]/2)]
    band_m = STRETCH_BAND*girth_m/np.pi
    band = (height_m/band_m).astype(int)
    share = np.bincount(band, size*(rate < STRETCHED*usual))/np.maximum(np.bincount(band, size), 1e-12)
    return float(share.max()), float((share.argmax()+.5)*band_m)
