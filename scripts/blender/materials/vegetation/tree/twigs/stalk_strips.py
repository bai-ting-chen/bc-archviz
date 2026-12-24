"""Find the leaf stalks that a vendor laid as flat strips into the leaf material: pieces that show no leaf of the leaf picture."""
import numpy as np

from materials.vegetation.tree.connected import joined_points, near_any

STATIONS = 7                            # points along a stalk, however few the vendor gave it
TOUCHES_M = .003                        # the leaf end of a strip lies this close to the foot of its leaf


def curved(path):
    """Paths with STATIONS points through the vendor's, which are few: three become a smooth bend."""
    count = path.shape[1]
    at = np.linspace(0, count-1, STATIONS)
    if count == 3:
        weights = np.stack(((at-1)*(at-2)/2, at*(2-at), at*(at-1)/2), 1)
    else:
        weights = np.stack([np.interp(at, np.arange(count), unit) for unit in np.eye(count)], 1)
    return np.einsum("sc,ncx->nsx", weights, path)


def in_part(vertices, triangles, uv, outlines):
    """The strips of one leaf material as paths, and the box of the leaf picture that they show."""
    points, corner = np.unique(triangles, return_inverse=True)
    corner = corner.reshape(-1, 3)
    piece = np.unique(joined_points(len(points), corner), return_inverse=True)[1]
    picture = np.empty((len(points), 2))
    picture[corner.ravel()] = uv.reshape(-1, 2)
    low, high = np.full((piece.max()+1, 2), np.inf), np.full((piece.max()+1, 2), -np.inf)
    np.minimum.at(low, piece, picture)
    np.maximum.at(high, piece, picture)
    middle = np.array([np.add(outline["base"], outline["tip"])/2 for outline in outlines])
    strip = ~((middle[None] > low[:, None]) & (middle[None] < high[:, None])).all(2).any(1) & ((high-low).max(1) > 0)
    if not strip.any():
        return [], None
    mine = strip[piece]
    owner, place, along = piece[mine], vertices[points[mine]].astype(float), np.round(picture[mine, 1], 4)
    rows, station = np.unique(np.column_stack((owner, along)), axis=0, return_inverse=True)     # points of one V are one cross section
    station = station.ravel()
    centre = np.stack([np.bincount(station, place[:, axis])/np.bincount(station) for axis in range(3)], 1)
    _, first, count = np.unique(rows[:, 0], return_index=True, return_counts=True)
    paths = [curved(centre[first[count == number][:, None]+np.arange(number)]) for number in np.unique(count) if number > 1]
    return paths, np.r_[np.median(low[strip], axis=0), np.median(high[strip], axis=0)]


def find(tree, pictures, feet):
    """All stalks from the twig to the leaf, and per leaf material with strips the box of its picture that shows them."""
    found, boxes = [], {}
    for number, part in enumerate(str(name) for name in tree["parts"]):
        if part.startswith("Leaf"):
            chosen = tree["slot"] == number
            paths, box = in_part(tree["vertices"], tree["triangles"][chosen], tree["uv"][chosen], pictures[part])
            if paths:
                found += paths
                boxes[part] = box
    if not found:
        return np.zeros((0, STATIONS, 3)), boxes
    paths = np.concatenate(found)
    starts_at_leaf = near_any(paths[:, 0], feet, TOUCHES_M) & ~near_any(paths[:, -1], feet, TOUCHES_M)
    paths[starts_at_leaf] = paths[starts_at_leaf, ::-1]
    held = near_any(paths[:, -1], feet, TOUCHES_M)
    print("STALK strips", len(paths), "of", len(feet), "leaves, at a leaf", int(held.sum()), flush=True)
    return paths, boxes
