"""Mends of the vendor's mesh, before anything counts on it: pictures that do not go once round a limb, scraps of texture in the middle of
the trunk, and tubes that turn by up to a right angle between two rings, which pinches the wood like a wrapped sweet."""
import numpy as np

from materials.vegetation.tree.connected import joined_points

WHOLE = .03                             # a step this close to 1 is a whole turn
EVEN = .02                              # how far the step may vary along a seam
SEAM_POINTS = 3                         # fewer do not make a seam
LEAST = .05                             # a smaller step is no seam
MOST_FACES = 12                         # a larger piece without a full turn is a real part, such as the base of a stub
SUDDEN_DEG = 15                         # between two neighbouring rings; a slow spiral is natural and stays


def seam_steps(faces, across, piece):
    """How much of the picture lies round each piece: the step of u at the points on its seam. 0 for a piece without an even seam."""
    count = faces.max()+1
    point = np.repeat(piece, 3).astype(np.int64)*count+faces.ravel()
    order = np.lexsort((across.ravel(), point))
    point, value = point[order], across.ravel()[order].astype(float)
    first = np.flatnonzero(np.r_[True, np.diff(point) != 0])
    last = np.r_[first[1:], len(point)]-1
    step, owner = value[last]-value[first], point[first]//count
    on_seam = step > LEAST
    step, owner = step[on_seam], owner[on_seam]
    order = np.lexsort((step, owner))
    step, owner = step[order], owner[order]
    names, start, number = np.unique(owner, return_index=True, return_counts=True)
    at = lambda share: step[start+(share*(number-1)).astype(int)]
    found = np.zeros(piece.max()+1)
    even = (number >= SEAM_POINTS) & (at(.9)-at(.1) < EVEN)
    found[names[even]] = at(.5)[even]
    return found


def close_pictures(tree, density, thick):
    """Make the picture go round every limb exactly once: some cover a fixed share of a turn, such as .75, and the bark would break off at
    the seam. Change u in tree["uv"] and what density says about it in place, for the thick wood."""
    chosen = np.flatnonzero(thick)
    piece = np.unique(density[chosen].round(5), axis=0, return_inverse=True)[1].ravel()
    step = seam_steps(tree["triangles"][chosen], tree["uv"][chosen, :, 0], piece)
    partial = (step > 0) & (abs(step-1) > WHOLE)
    changed = chosen[partial[piece]]
    factor = 1/step[piece[partial[piece]]]
    tree["uv"][changed, :, 0] *= factor[:, None]
    density[changed, 0] *= factor               # pixels per metre round
    density[changed, 2:4] *= factor[:, None]    # lowest u and span; the girth stays
    print("BARK pictures that did not go round once", int(partial.sum()), "of", len(step), "steps", np.unique(step[partial].round(2)).tolist(), flush=True)


def continued(vertices, faces, uv, near, inside):
    """The picture of the faces near a scrap carried on, as a plane, to the points inside it."""
    around = uv[near].astype(float).reshape(-1, 2)
    around[:, 0] -= np.round(around[:, 0]-np.median(around[:, 0]))
    centre = vertices[inside].mean(0)
    offset = np.c_[vertices[faces[near]].reshape(-1, 3)-centre, np.ones(len(around))]
    slope = np.linalg.lstsq(offset, around, rcond=None)[0]
    return np.c_[vertices[inside]-centre, np.ones(len(inside))]@slope


def absorb_scraps(tree, density, thick):
    """One to a few faces with a squashed piece of the texture of their own take over the picture of the piece around them. Change tree["uv"] and density in place for the scraps in the thick wood."""
    chosen = np.flatnonzero(thick)
    faces, uv = tree["triangles"][chosen], tree["uv"][chosen]
    _, piece, count = np.unique(density[chosen].round(5), axis=0, return_inverse=True, return_counts=True)
    piece, absorbed = piece.ravel(), 0
    for scrap in np.argsort(-count):                                    # larger ones first: they may border the smaller
        mine = np.flatnonzero(piece == scrap)
        if len(mine) > MOST_FACES or density[chosen[mine[0]], 3] > .9:
            continue
        beside = np.isin(faces, faces[mine]) & (piece != scrap)[:, None]
        if not beside.any():
            continue
        host = np.bincount(piece[np.nonzero(beside)[0]]).argmax()
        beside &= (piece == host)[:, None]
        place, point = uv[beside].astype(float), faces[beside]
        place[:, 0] -= np.round(place[:, 0]-np.median(place[:, 0]))     # all on one side of the winding seam
        known = {vertex: place[point == vertex].mean(0) for vertex in np.unique(point)}
        inside = np.setdiff1d(faces[mine], point)
        if len(inside):
            known |= zip(inside, continued(tree["vertices"], faces, uv, beside.any(1), inside))
        uv[mine] = [[known[vertex] for vertex in face] for face in faces[mine]]
        density[chosen[mine]] = density[chosen[np.flatnonzero(piece == host)[0]]]
        piece[mine] = host
        absorbed += 1
    tree["uv"][chosen] = uv
    print("BARK scraps of texture absorbed", absorbed, flush=True)


def tubes(triangles, windings):
    """Number of the connected tube each face belongs to. A limb welded to its parent is a tube of its own."""
    _, winding = np.unique(windings, return_inverse=True)
    points, local = np.unique(triangles.astype(np.int64)*(winding.max()+1)+winding[:, None], return_inverse=True)
    local = local.reshape(-1, 3)
    return joined_points(len(points), local)[local[:, 0]]


def turned(points, centre, axis, angle):
    """Points turned about an axis through the centre."""
    offset = points-centre
    return centre+offset*np.cos(angle)+np.cross(axis, offset)*np.sin(angle)+axis*(offset@axis)[:, None]*(1-np.cos(angle))


def untwisted(vertices, triangles, uv, windings):
    """The vertices with sudden twists taken out of every limb built from rings: all points of a ring share one V."""
    result, repaired = vertices.copy(), []
    tube = tubes(triangles, windings)
    order = np.argsort(tube, kind="stable")
    for faces in np.split(order, np.flatnonzero(np.diff(tube[order]))+1):
        ids, first = np.unique(triangles[faces], return_index=True)
        around, along = uv[faces].reshape(-1, 2)[first].T
        stations, ring, count = np.unique(np.round(along, 4), return_inverse=True, return_counts=True)
        usual = np.bincount(count).argmax() if count.max() < 5 else np.bincount(count[count >= 5]).argmax()
        rings = np.flatnonzero(count == usual)
        irregular = np.flatnonzero(count[:-1] != usual)     # the last station may be a cap
        if len(irregular):
            rings = rings[rings > irregular[-1]]            # a welded limb is irregular near its parent, regular from there to its tip
        if usual < 5 or len(rings) < 3:
            continue                                        # a trunk or a skin without rings
        before, correction, jumps = None, 0., 0
        for i in rings:
            members = np.flatnonzero(ring == i)
            members = ids[members[np.argsort(around[members])]]
            points = vertices[members].astype(float)
            centre = points.mean(0)
            axis = np.linalg.svd(points-centre)[2][2]
            if before is None:
                spoke = points[0]-centre
            else:
                axis *= np.sign(axis@(centre-before[0])) or 1
                spoke = before[1]-axis*(before[1]@axis)         # carry the last first point over to this ring
                own = points[0]-centre
                jump = np.arctan2(np.cross(spoke, own)@axis, spoke@own)
                if abs(jump) > np.radians(SUDDEN_DEG):
                    correction -= jump
                    jumps += 1
                spoke = own
            if correction:
                result[members] = turned(points, centre, axis, correction)
            before = centre, spoke
        if jumps:
            repaired.append((jumps, np.degrees(abs(correction))))
    print("BARK limbs with sudden twists taken out", len(repaired), "turned back by deg", [round(float(d)) for _, d in repaired], flush=True)
    return result
