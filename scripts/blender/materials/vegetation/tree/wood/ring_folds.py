"""Folds in the vendor's trunks and limbs. A tube is built from rings of points, and where two stretches of it meet, a ring may lie partly behind
the one before it: the surface folds back, and the bark breaks off along a level line. Such rings are laid anew between their neighbours.
Rings also lie behind each other where nothing is wrong: on the rounded end of a trunk, where they get smaller, and where thin limbs share one tube."""
import numpy as np

from materials.vegetation.tree.wood.mesh_mends import tubes

SAME_STATION = 4                        # decimals of the picture coordinate that all points of a ring share
LEAST_POINTS = 8                        # of a ring
LEAST_ADVANCE = 0.                      # of a ring over the last one, at every place round it: less is a fold; rings that lie close, as inside a bend, are none
LIKE_SIZE = .02                         # the two rings of a fold differ by no more than this in radius: at a rounded end each is smaller than the last
MOST_MOVED = .5                         # of the radius of its ring that a point may move: what asks for more is no fold but another shape
SAMPLES = 24                            # places round a ring
MOST_REACH = 6                          # rings on either side of a fold that may be laid anew with it


class Ring:
    """Points of one ring by their place round the limb, 0 to 1."""

    def __init__(self, members, around, along):
        order = np.argsort(around)
        self.members, self.around, self.along = members[order], around[order], along

    def at(self, vertices, around):
        """Places on the ring."""
        known = vertices[self.members]
        return np.stack([np.interp(around, self.around, known[:, axis], period=1.) for axis in range(3)], 1)


def goes_round(turns):
    """Whether points lie all round a limb: their picture coordinates span a turn, or, where the seam is welded, all but the step that closes it."""
    open_part = 1-np.ptp(turns)
    return open_part < .1 or open_part < 1.5*np.median(np.diff(np.unique(turns)))


def rings_of(ids, around, along):
    """The rings of a tube in runs without anything irregular between them. ids: its vertices; around, along: their picture coordinates."""
    span = np.round(np.ptp(around))
    if span < 1:
        return []
    stations, ring = np.unique(np.round(along, SAME_STATION), return_inverse=True)
    order = np.argsort(ring, kind="stable")
    runs, run = [], []
    for station, members in zip(stations, np.split(order, np.flatnonzero(np.diff(ring[order]))+1)):
        if len(members) >= LEAST_POINTS and goes_round(around[members]/span):
            run.append(Ring(ids[members], (around[members]-around.min())/span % 1, station))
        elif run:
            runs.append(run)
            run = []
    return [run for run in runs+[run] if len(run) > 3]


def measured(vertices, run):
    """Of every ring but the last how far the next one lies over it where that is least, along the limb; of every ring its radius and its middle."""
    around = np.arange(SAMPLES)/SAMPLES
    places = np.array([ring.at(vertices, around) for ring in run])
    centres = places.mean(1)
    axis = np.gradient(centres, axis=0)
    axis = axis[:-1]+axis[1:]
    axis /= np.linalg.norm(axis, axis=1, keepdims=True)
    advance_m = np.einsum("rsi,ri->rs", np.diff(places, axis=0), axis).min(1)
    return advance_m, np.linalg.norm(places-centres[:, None], axis=2).mean(1), centres


def folds(vertices, run):
    """Numbers of the rings in a run behind which part of the next one lies, though both belong to one limb of steady thickness."""
    advance_m, radius_m, centres = measured(vertices, run)
    alike = np.abs(np.diff(np.log(radius_m))) < LIKE_SIZE
    step_m = np.linalg.norm(np.diff(centres, axis=0), axis=1)
    return np.flatnonzero((advance_m < LEAST_ADVANCE) & alike & (step_m < radius_m[:-1]))


def laid_between(vertices, run, first, last):
    """The rings between two others spread evenly from one to the other, as their picture coordinates say: their points and new places. None if a ring would
    have to move too far."""
    low, high = run[first], run[last]
    points, places = [], []
    for ring in run[first+1:last]:
        share = (ring.along-low.along)/(high.along-low.along)
        laid, own = (1-share)*low.at(vertices, ring.around)+share*high.at(vertices, ring.around), vertices[ring.members]
        radius_m = np.linalg.norm(own-own.mean(0), axis=1).mean()
        if np.linalg.norm(laid-own, axis=1).max() > MOST_MOVED*radius_m:
            return None
        points.append(ring.members)
        places.append(laid)
    return np.concatenate(points), np.concatenate(places)


def mend(vertices, run, index):
    """Take one fold out with as few rings as it needs. Changes vertices only if no ring there lies behind another any more, of whatever size, and none
    elsewhere came to do so. Returns whether it did."""
    behind = measured(vertices, run)[0] < LEAST_ADVANCE
    for reach in range(1, MOST_REACH+1):
        first, last = index-reach, index+1+reach
        if first < 0 or last >= len(run):
            return False
        laid = laid_between(vertices, run, first, last)
        if laid is None:
            continue
        points, places = laid
        before = vertices[points].copy()
        vertices[points] = places
        allowed = behind.copy()
        allowed[first:last] = False
        if not ((measured(vertices, run)[0] < LEAST_ADVANCE) & ~allowed).any():
            return True
        vertices[points] = before
    return False


def smoothed(vertices, triangles, uv, windings):
    """The vertices without folds. What cannot be mended stays as the vendor made it: a fold at the end of a run, or one that asks for another shape."""
    result, mended, left = vertices.astype(float), 0, 0
    tube = tubes(triangles, windings)
    order = np.argsort(tube, kind="stable")
    for faces in np.split(order, np.flatnonzero(np.diff(tube[order]))+1):
        ids, first = np.unique(triangles[faces], return_index=True)
        for run in rings_of(ids, *uv[faces].reshape(-1, 2)[first].T.astype(float)):
            found = folds(result, run)
            for index in found:
                if index in folds(result, run):         # it may be gone with the last one
                    mended += mend(result, run, index)
            left += len(folds(result, run)) if len(found) else 0
    carry_twins(vertices, result)
    print("BARK folds between rings smoothed", mended, *(["left as they are", left] if left else []), flush=True)
    return result.astype(vertices.dtype)


def carry_twins(before, after):
    """Points that lay on a moved one, on the seam of the picture or in a welded limb, go with it. Changes after."""
    moved = np.flatnonzero((before != after.astype(before.dtype)).any(1))
    if not len(moved):
        return
    near = np.flatnonzero(((before >= before[moved].min(0)-1e-3) & (before <= before[moved].max(0)+1e-3)).all(1))
    _, name = np.unique(np.round(before[near], 4), axis=0, return_inverse=True)
    name, is_moved = name.ravel(), np.isin(near, moved)
    place = np.full((name.max()+1, 3), np.nan)
    place[name[is_moved]] = after[near[is_moved]]
    known = ~np.isnan(place[name, 0])
    after[near[known]] = place[name[known]]
