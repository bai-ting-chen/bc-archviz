"""Find branches that hang in the air and tubes that end open. Every piece of wood is held by at least one of its open rims: it
lies inside other wood, where a branch is pushed into its parent, or in the soil. A rim with no other wood in it is an open end
or a hole."""
import numpy as np

from materials.vegetation.tree.connected import joined_points

SMALLEST_M = .01                        # radius of the thinnest open end that shows from the trunk camera
BRANCH_M2 = .03                         # surface of a piece of wood that is seen as a branch, about 2 cm thick and half a metre long
ROUND = .2                              # second against first extent of a rim; less is the edge of a flat strip, such as a leaf stalk
FARTHEST_M = .4                         # but never deeper than this
SOIL_M = .05                            # height below which an open end is out of sight


def open_rims(points, faces):
    """For every open rim of a tube: its points as rows of (place, piece of wood), centre and radius. Points at one place count as one."""
    places, place = np.unique(np.round(points, 5), axis=0, return_inverse=True)
    corner = place.ravel()[faces]
    corner = corner[(corner[:, 0] != corner[:, 1]) & (corner[:, 1] != corner[:, 2]) & (corner[:, 2] != corner[:, 0])]
    edges = np.sort(np.stack([corner, np.roll(corner, -1, axis=1)], 2).reshape(-1, 2), axis=1)
    unique, count = np.unique(edges, axis=0, return_counts=True)
    single = unique[count == 1]
    piece, rim = joined_points(len(places), unique), joined_points(len(places), single)
    on = np.unique(single)
    names, group = np.unique(rim[on], return_inverse=True)
    size = np.bincount(group)
    centre = np.stack([np.bincount(group, places[on, i])/size for i in range(3)], 1)
    radius_m = np.bincount(group, np.linalg.norm(places[on]-centre[group], axis=1))/size
    away = places[on]-centre[group]
    spread = np.zeros((len(names), 3, 3))
    np.add.at(spread, group, away[:, :, None]*away[:, None])
    _, second, first = np.sqrt(np.maximum(np.linalg.eigvalsh(spread), 0)).T
    round_rim = second > ROUND*first
    keep = round_rim[group]
    return places, piece, on[keep], (np.cumsum(round_rim)-1)[group[keep]], centre[round_rim], radius_m[round_rim], corner


def faults(points, faces, tree_of):
    """Pieces that nothing holds and open rims that show: (kind, centre, radius), the thickest first. tree_of(points, faces) gives
    a BVH tree of triangles."""
    places, piece, on, group, centre, radius_m, corner = open_rims(points, faces)
    owner = piece[corner[:, 0]]
    area_m2 = np.linalg.norm(np.cross(places[corner[:, 1]]-places[corner[:, 0]], places[corner[:, 2]]-places[corner[:, 0]]), axis=1)/2
    is_branch = np.bincount(owner, area_m2, minlength=len(places)) > BRANCH_M2
    searches = [(tree_of(places, corner[chosen]), owner[chosen]) for chosen in (np.ones(len(corner), bool), is_branch[owner])]
    first = np.zeros(len(radius_m), int)
    first[group[::-1]] = on[::-1]
    of_piece = piece[first]
    held = set(of_piece[centre[:, 2] < SOIL_M])
    showing = []
    for rim in np.flatnonzero((radius_m > SMALLEST_M) & (centre[:, 2] > SOIL_M) & is_branch[of_piece]):
        mine = of_piece[rim]

        def outside(place):
            """How far a place lies from the nearest other wood, or 0 inside any. Bases of several limbs may meet in one trunk."""
            gaps_m = [FARTHEST_M]
            for (wood, names), reach_m in zip(searches, (2*radius_m[rim], FARTHEST_M)):
                nearest = {}
                for hit, normal, face, gap_m in wood.find_nearest_range(place, reach_m):
                    if names[face] != mine and gap_m < nearest.get(names[face], (np.inf,))[0]:
                        nearest[names[face]] = gap_m, np.dot(np.subtract(place, hit), normal) <= 0
                if any(inside for _, inside in nearest.values()):
                    return 0.
                gaps_m += [gap_m for gap_m, _ in nearest.values()]
            return min(gaps_m)

        if outside(centre[rim]) <= radius_m[rim]:       # pushed into its parent, or the next branches start in it
            held.add(mine)
        else:
            showing.append(rim)
    found = [("open end" if of_piece[rim] in held else "loose branch", centre[rim], radius_m[rim]) for rim in showing]
    return sorted(found, key=lambda fault: -fault[2])
