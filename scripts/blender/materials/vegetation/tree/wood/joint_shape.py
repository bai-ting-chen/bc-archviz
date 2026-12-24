"""Shape the wood where a limb leaves its parent. The size of the limb decides: a small branch sits in a low ring, a middle
one gets a fillet that starts well below it and a tight upper corner. Equal forks stay as they are: the vendor's already swell."""
import numpy as np

from materials.vegetation.tree.wood.picture_fitting import smoothstep

# Lift of the corner and how far it reaches along the wood, both as shares of the limb's width.
RING = .05, .3                          # all round a branch below about a fifth of its parent
FILLET_BELOW, FILLET_ABOVE = (.2, 1.25), (.07, .4)
SMALL_LIMB, EQUAL_FORK = (.15, .28), (.5, .7)       # limb against parent width: from ring to fillet, from fillet to nothing
STRENGTH = .25, 1.15                    # joints differ; some show almost nothing


def outward_normals(points, faces):
    """Normal of every point, from the faces round it by their size."""
    first, second = points[faces[:, 1]]-points[faces[:, 0]], points[faces[:, 2]]-points[faces[:, 0]]
    normal = np.zeros_like(points)
    np.add.at(normal, faces, np.cross(first, second)[:, None])
    return normal/np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)


def rims(faces, islands, girth_m):
    """For every welded limb: the points it shares with a thicker parent, its width, its width against the
    parent's, and the names of both."""
    found = []
    for name in np.unique(islands):
        limb = islands == name
        own = np.zeros(faces.max()+1, bool)
        own[faces[limb]] = True
        beside = own[faces].any(1) & (islands > 1.08*name)
        if not beside.any():
            continue
        names, counts = np.unique(islands[beside], return_counts=True)
        parent_name = names[np.argmax(counts)]
        parent = islands == parent_name
        rim = np.unique(faces[beside & parent][own[faces[beside & parent]]])
        if len(rim) >= 5:
            width_m = np.median(girth_m[limb])/np.pi
            found.append((rim, width_m, width_m/(np.median(girth_m[beside & parent])/np.pi), name, parent_name))
    return found


def lift(points, faces, islands, girth_m):
    """How far each point moves out along its normal, and how deep it lies in the upper corner of a joint (0 to 1)."""
    distance_m, owner, side = np.full(len(points), np.inf), np.full(len(points), -1), np.zeros(len(points))
    joints = rims(faces, islands, girth_m)
    for number, (rim, *_) in enumerate(joints):
        height_m = points[rim, 2]
        distance_m[rim], owner[rim] = 0, number
        side[rim] = 2*(height_m-height_m.min())/max(np.ptp(height_m), 1e-6)-1       # 1 in the upper corner, -1 below
    edges = np.vstack((faces[:, :2], faces[:, 1:], faces[:, ::2]))
    start, end = np.vstack((edges, edges[:, ::-1])).T
    length_m = np.linalg.norm(points[end]-points[start], axis=1)
    longest_m = max(FILLET_BELOW[1], FILLET_ABOVE[1], RING[1])*max((width_m for _, width_m, *_ in joints), default=0)
    while True:                                 # from point to point, until no fillet can reach further
        candidate_m = distance_m[start]+length_m
        nearer = (candidate_m < distance_m[end]) & (candidate_m < longest_m)
        if not nearer.any():
            break
        np.minimum.at(distance_m, end[nearer], candidate_m[nearer])
        chosen = nearer & (distance_m[end] == candidate_m)
        owner[end[chosen]], side[end[chosen]] = owner[start[chosen]], side[start[chosen]]
    if not joints:
        return np.zeros(len(points)), np.zeros(len(points))
    strength = np.random.default_rng(261222).uniform(*STRENGTH, len(joints))
    width_m, ratio = (np.array([joint[i] for joint in joints])[owner] for i in (1, 2))
    away = np.where(owner >= 0, distance_m/width_m, np.inf)

    def corner(shape):
        return shape[0]*np.clip(1-away/shape[1], 0, 1)**2

    above, below = smoothstep(side, -.2, .8), smoothstep(-side, -.2, .8)
    middle, fork = smoothstep(ratio, *SMALL_LIMB), smoothstep(ratio, *EQUAL_FORK)
    fillet = below*corner(FILLET_BELOW)+above*corner(FILLET_ABOVE)
    shape = (1-middle)*corner(RING)+middle*(1-fork)*fillet
    print("BARK joints shaped", len(joints), "rings", int(sum(j[2] < SMALL_LIMB[0] for j in joints)), "forks",
          int(sum(j[2] > EQUAL_FORK[1] for j in joints)), "largest lift mm", round(float((shape*width_m*strength[owner])[owner >= 0].max()*1000)), flush=True)
    moved_m = np.where(owner >= 0, shape*width_m*strength[owner], 0)
    return moved_m, np.where(owner >= 0, above*np.clip(1-away/.2, 0, 1), 0)


def shape(points, faces, islands, girth_m, contacts, separate):
    """Move the points in place. contacts are the separate branches: where each leaves its parent, its axis and its radius.
    Returns how deep every point lies in the fold of a joint, 0 to 1."""
    moved_m, fold = lift(points, faces, islands, girth_m)
    normals = outward_normals(points, faces)
    for origin, axis, radius_m in contacts:
        offset_m = points-origin
        near = np.flatnonzero(~separate & (np.sum(offset_m**2, axis=1) < (2.5*radius_m)**2))
        from_axis = np.linalg.norm(np.cross(offset_m[near], axis), axis=1)/radius_m
        moved_m[near] += 2*RING[0]*radius_m*np.exp(-((from_axis-1)/.3)**2)
        fold[near] = np.maximum(fold[near], np.exp(-((from_axis-1)/.25)**2))
    points += normals*moved_m[:, None]
    return fold.astype(np.float32)
