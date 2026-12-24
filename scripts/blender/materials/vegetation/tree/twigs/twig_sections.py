"""Read the vendor's thin tubes and strips as runs of cross sections: twigs and leaf stalks alike."""
import numpy as np

from materials.vegetation.tree.connected import joined_points


SHOOT_GIRTH_M = .06


def cross_sections(triangles, along):
    """The points of some thin wood in file order, where each cross section starts among them, and the first and last section of
    every tube. All points of a section share one V, and a tube is a connected piece: its V need not start at 0.
    along is V per corner of the triangles. Also returns the points' index per corner and V per point."""
    points, first, corner = np.unique(triangles, return_index=True, return_inverse=True)
    corner = corner.reshape(-1, 3)
    v = along.ravel()[first]
    new_piece = np.diff(joined_points(len(points), corner)) != 0
    starts = np.r_[0, np.flatnonzero((np.diff(v) != 0) | new_piece)+1]
    roots = np.r_[0, np.flatnonzero(new_piece[starts[1:]-1])+1]
    return points, corner, v, starts, roots, np.r_[roots[1:], len(starts)]-1


def thin_shoots(tree, density, thick):
    """Faces of the stem wood that counts as shoots. A cap that closes a cut limb shows the whole picture on a few
    centimetres, so its girth reads as that of a twig. It is none: a fan of faces round one point, on thicker wood."""
    stem = np.char.startswith(tree["parts"], "Trunk")[tree["slot"]]
    swelling = np.isin(tree["triangles"][:, 0], tree["bark-swellings"])       # part of a limb, however thin
    chosen = np.flatnonzero(stem & ~thick & ~swelling & (density[:, 4] < SHOOT_GIRTH_M))
    points, corner = np.unique(tree["triangles"][chosen], return_inverse=True)
    corner = corner.reshape(-1, 3)
    piece = joined_points(len(points), corner)[corner[:, 0]]
    faces_of_piece = np.bincount(piece, minlength=len(points))
    most_round_a_point = np.zeros(len(points), int)
    np.maximum.at(most_round_a_point, piece, np.bincount(corner.ravel())[corner].max(1))
    fan = most_round_a_point[piece] == faces_of_piece[piece]
    thicker = stem.copy()
    thicker[chosen] = False
    on_thicker = np.bincount(piece, np.isin(points[corner], tree["triangles"][thicker]).any(1), len(points)) > 0
    return chosen[~(fan & on_thicker[piece])]
