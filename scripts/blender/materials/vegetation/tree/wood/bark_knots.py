"""Bark knots of the vendor: domes laid on the closed bark where a limb was lost, a part of their own (`Scar_01`). They are taken
out of the tree before anything else looks at it, so they count for no girth, fork, place or leaf, and are put back unchanged."""
import numpy as np

from materials.vegetation.tree.connected import joined_points
from materials.vegetation.tree.wood.joint_shape import outward_normals

PART = "Scar"
REACH = .25                             # bark-knot changes by .5 over this share of the knot's width
FAR = -1.                               # the value of wood away from every knot


def apart(tree):
    """The tree without its knots, which stay beside it under "knots", if it has any."""
    parts = np.array([str(part) for part in tree["parts"]])
    is_knot = np.char.startswith(parts, PART)
    if not is_knot.any():
        return tree
    kept_slot, on_knot = np.cumsum(~is_knot)-1, is_knot[tree["slot"]]
    used, faces = np.unique(tree["triangles"][on_knot], return_inverse=True)
    knots = {"vertices": tree["vertices"][used], "triangles": faces.reshape(-1, 3), "uv": tree["uv"][on_knot],
             "slot": (np.cumsum(is_knot)-1)[tree["slot"][on_knot]], "parts": parts[is_knot]}
    rest = {key: tree[key][~on_knot] for key in ("triangles", "uv", "normals")}
    return tree | rest | {"slot": kept_slot[tree["slot"][~on_knot]].astype(tree["slot"].dtype), "parts": parts[~is_knot], "knots": knots}


def visible_edge(points, faces, above_m):
    """Where a knot comes out of the bark: the points on its mesh edges at which its height over the wood is 0."""
    ends = np.unique(np.sort(np.concatenate([faces[:, [i, (i+1) % 3]] for i in range(3)]), axis=1), axis=0)
    low, high = above_m[ends].T
    crossing = low*high < 0
    share = (low/np.where(crossing, low-high, 1))[crossing, None]
    return points[ends[crossing, 0]]+(points[ends[crossing, 1]]-points[ends[crossing, 0]])*share


def closeness(place, edge, over, width_m):
    """bark-knot: .5 at the visible edge, more where over is true and less elsewhere, by the distance to the edge."""
    away_m = np.array([np.sqrt(np.min(np.sum((edge-point)**2, axis=1))) for point in place])
    return np.clip(.5+np.where(over, 1, -1)*away_m/(2*REACH*width_m), FAR, 1-FAR)


def fields(knots, wood_points, wood_faces, tree_of):
    """bark-knot for the points of the knots and of the wood they sit on, and the face of the wood nearest to each point of the
    knots. tree_of(points, faces) gives a BVH tree of triangles."""
    points, faces, wood_points = knots["vertices"].astype(float), knots["triangles"], np.asarray(wood_points, float)
    wood, straight_out = tree_of(wood_points, wood_faces), outward_normals(wood_points, wood_faces)

    nearest = [wood.find_nearest(point) for point in points]
    above_m = np.array([np.dot(np.subtract(point, hit), normal) for point, (hit, normal, _, _) in zip(points, nearest)])
    label = joined_points(len(points), faces)
    on_knots, on_wood, loose = np.full(len(points), 1-FAR), np.full(len(wood_points), FAR), 0
    for name in np.unique(label):
        mine = label == name
        own = faces[mine[faces[:, 0]]]
        edge, width_m = visible_edge(points, own, above_m), np.median(np.ptp(points[mine], axis=0))
        if not len(edge):                   # it touches no thick wood
            loose += 1
            continue
        on_knots[mine] = closeness(points[mine], edge, above_m[mine] > 0, width_m)
        surface = tree_of(points, own)

        def covered(place, direction):      # straight out of the bark one meets the knot, from its inner side
            hit, normal, _, _ = surface.ray_cast(place, direction, 2*width_m)
            return hit is not None and np.dot(normal, direction) > 0

        middle, radius_m = edge.mean(0), np.linalg.norm(edge-edge.mean(0), axis=1).max()
        near = np.flatnonzero(np.linalg.norm(wood_points-middle, axis=1) < radius_m+2*REACH*(.5-FAR)*width_m)
        under = np.array([covered(wood_points[i], straight_out[i]) for i in near], bool)
        on_wood[near] = np.maximum(on_wood[near], closeness(wood_points[near], edge, under, width_m))
    print("BARK knots", len(np.unique(label)), "on no thick wood", loose, "| points of the wood under one", int((on_wood > .5).sum()),
          "beside one", int(((on_wood > 0) & (on_wood <= .5)).sum()), flush=True)
    return on_knots.astype(np.float32), on_wood.astype(np.float32), np.array([face for _, _, face, _ in nearest])
