"""Which pieces of wood belong together: swellings the vendor lays over a limb count as part of it, and separate pieces that share a
texture repeat count get names of their own."""
import numpy as np

from materials.vegetation.tree.twigs.twig_sections import cross_sections
from materials.vegetation.tree.wood.mesh_mends import tubes

LEAST_GIRTH_M = .03
REACH = 1.5                             # how far its middle line may leave the limb, in its own radii; a twig goes further at once
STEP = 1e-6                             # between the names of two such pieces, as a share: far less than between two limbs


def on_limbs(tree, density, thick, tree_of):
    """Mask of the faces of tubes that stay on the limb over their whole length and show one picture. A stub stays close, too, but its
    cap has a picture of its own. tree_of(points, faces) gives a BVH tree of triangles."""
    found = np.zeros(len(thick), bool)
    stem = np.char.startswith(tree["parts"], "Trunk")[tree["slot"]]
    thin = stem & ~thick & (density[:, 4] > LEAST_GIRTH_M)
    if not thin.any():
        return found
    points, corner, _, starts, roots, ends = cross_sections(tree["triangles"][thin], tree["uv"][thin, :, 1])
    place = tree["vertices"][points].astype(float)
    count = np.diff(np.r_[starts, len(points)])
    centre = np.add.reduceat(place, starts, axis=0)/count[:, None]
    radius_m = np.maximum.reduceat(np.linalg.norm(place-np.repeat(centre, count, axis=0), axis=1), starts)
    tube_of_point = np.searchsorted(starts[roots], np.arange(len(points)), side="right")-1
    tube = tube_of_point[corner[:, 0]]
    least, most = np.full(len(roots), np.inf), np.zeros(len(roots))
    np.minimum.at(least, tube, density[thin, 0])
    np.maximum.at(most, tube, density[thin, 0])
    one_picture = most == least
    wood = tree_of(tree["vertices"], tree["triangles"][thick])

    def stays(section, reach_m):
        hit, normal, _, away_m = wood.find_nearest(centre[section])
        return away_m <= reach_m or np.dot(centre[section]-np.asarray(hit), normal) < 0

    # The far end tells most, so twigs drop out after one look.
    swellings = [i for i, (root, end) in enumerate(zip(roots, ends)) if end > root and one_picture[i] and
                 all(stays(section, REACH*radius_m[root:end+1].max()) for section in range(end, root-1, -1))]
    found[thin] = np.isin(tube, swellings)
    print("BARK swellings on limbs", len(swellings), "of", len(roots), "pieces of thin wood", flush=True)
    return found


def own_names(points, triangles, names):
    """The names by face, a little larger for every further piece of the same name. A name is the repeat count of a limb, but rounded to a
    whole number where the picture does not go once round, so all swellings on one tree could be one limb."""
    _, welded = np.unique(np.round(points[triangles].reshape(-1, 3), 4), axis=0, return_inverse=True)
    piece = np.unique(tubes(welded.reshape(-1, 3), names), return_inverse=True)[1]
    first = np.unique(piece, return_index=True)[1]
    order = np.lexsort((first, names[first]))
    starts = np.r_[0, np.flatnonzero(np.diff(names[first][order]))+1]
    number = np.empty(len(first), int)
    number[order] = np.arange(len(first))-np.repeat(starts, np.diff(np.r_[starts, len(first)]))
    return (names*(1+STEP*number[piece])).astype(names.dtype)
