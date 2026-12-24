"""Vendor leaf facts read once, outside Blender (needs scipy): the leaf pictures on the atlas and every vendor
leaf's attachment point, midrib, normal and picture, for leaf_blades.blades.

pictures = {part: leaf_outlines(<opacity map of the part>, *card_points(tree, part))} for every leaf part, then
vendor_leaves(tree, pictures). tree is a dict of arrays: vertices, triangles, uv (per corner), slot, parts.
A leaf may bend, and its stalk may be painted in its picture, modelled, or a card of its own.
"""
import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from materials.vegetation.leaf_blades import angles, unit

MASK_PX = 1024
BLADE_SEGMENTS = 5
MARGIN_UV = .003
SPLIT_PX = 8                 # at MASK_PX: wider than a stalk, narrower than a blade
WHOLE_LEAF_SHARE = .3        # a piece shorter than this share of the median leaf is not a whole leaf
LARGE_PICTURE_PX = 4000      # at MASK_PX: always kept; a smaller one only where a vendor card shows it
TOUCHES_M = .008             # a card point this close to the wood is attached to it
ATTACHMENT_REACH_UV = .08    # a wood contact further from the blade's foot is another leaf's


def cards_in(triangles):
    """The card each triangle belongs to: a connected piece of a leaf material."""
    used, local = np.unique(triangles, return_inverse=True)
    local = local.reshape(-1, 3)
    edges = np.r_[local[:, :2], local[:, 1:]]
    _, piece = connected_components(coo_matrix((np.ones(len(edges), bool), edges.T), shape=(len(used),)*2), False)
    return piece[local[:, 0]]


def card_boxes(uv, piece):
    """Lowest and highest UV corner of every card."""
    low, high = np.full((piece.max()+1, 2), np.inf), np.full((piece.max()+1, 2), -np.inf)
    np.minimum.at(low, piece, uv.min(1))
    np.maximum.at(high, piece, uv.max(1))
    return low, high


def card_points(tree, part):
    """Every UV point of the vendor's cards of one leaf material, the UV middle of its card, and its usual distance to the wood."""
    mine = tree["slot"] == list(tree["parts"]).index(part)
    faces, uv = tree["triangles"][mine], tree["uv"][mine]
    piece = cards_in(faces)
    middles = np.mean(card_boxes(uv, piece), axis=0).round(2)[piece]
    wood = np.unique(tree["triangles"][~np.char.startswith(tree["parts"], "Leaf")[tree["slot"]]])
    gap_m, _ = cKDTree(tree["vertices"][wood]).query(tree["vertices"][faces[:30000]].reshape(-1, 3))
    corner = np.c_[uv[:30000].reshape(-1, 2).round(3), np.repeat(middles[:30000], 3, 0)]
    points, which = np.unique(corner, axis=0, return_inverse=True)
    typical_m = np.array([np.median(gap_m[which.ravel() == i]) for i in range(len(points))])
    return points[:, :2], points[:, 2:], typical_m


def flood(label, region, grow_only=False):
    """Every pixel of the region takes the highest label it can reach inside the region (0 stays where none reaches).

    With grow_only, labelled pixels keep their label and labels only spread into unlabelled ones."""
    while True:
        spread = label.copy()
        for axis in (0, 1):
            for step in (1, -1):
                spread = np.maximum(spread, np.roll(spread, step, axis))
        spread[~region] = 0
        if grow_only:
            spread = np.where(label > 0, label, spread)
        if np.array_equal(spread, label):
            return label
        label = spread


def leaf_outlines(opacity_path, points, cards, gaps_m):
    """Per leaf picture: attachment and tip in UV, where the blade starts (0 at the attachment, below 0 for lobes
    behind it), and the half width left and right at stations from there to the tip.

    A picture stands upright with its stalk down, unless the vendor made the stalk a card of its own. Then no point of the
    blade touches the wood and the picture may lie any way round: its point nearest to the wood is the foot, and the pixel
    furthest from there the tip. points, cards, gaps_m: card_points()."""
    attachments = points[gaps_m < TOUCHES_M]
    mask = np.asarray(Image.open(opacity_path).convert("L").resize((MASK_PX, MASK_PX))) > 127
    mask[[0, -1]] = mask[:, [0, -1]] = False        # the shifts below wrap around; a clear border stops that
    core = mask.copy()                              # shrink first, so leaves touching by a stalk count apart
    for _ in range(SPLIT_PX):
        for axis in (0, 1):
            for step in (1, -1):
                core &= np.roll(core, step, axis)
    label = flood(flood(np.where(core, np.arange(mask.size).reshape(mask.shape)+1, 0), core), mask, grow_only=True)
    outlines, sizes = [], np.bincount(label.ravel())
    picture_of = label[((1-cards[:, 1])*MASK_PX).astype(int) % MASK_PX, (cards[:, 0]*MASK_PX).astype(int) % MASK_PX]
    shown = set(picture_of)
    numbers = np.unique(label[label > 0])
    small = [n for n in numbers if sizes[n] < LARGE_PICTURE_PX and n in shown]
    for number in [n for n in numbers if sizes[n] >= LARGE_PICTURE_PX]+small:      # small ones last: the others keep their numbers
        row, column = np.nonzero(label == number)
        widths = np.bincount(row)
        blade_row = np.flatnonzero(widths > .16*widths.max()).max()
        u, v = (column+.5)/MASK_PX, 1-(row+.5)/MASK_PX
        base = np.array([u[row == blade_row].mean(), 1-blade_row/MASK_PX])
        inside = [a for a in attachments if u.min() < a[0] < u.max() and v.min()-.03 < a[1] < v.mean()
                  and np.linalg.norm(np.subtract(a, base)) < ATTACHMENT_REACH_UV]
        if inside:
            base = np.array(inside[0], float)
        tip = np.array([u[row == row.min()].mean(), v.max()])
        own = np.flatnonzero(picture_of == number)
        stalk_apart = len(own) > 0 and gaps_m[own].min() >= TOUCHES_M
        if stalk_apart:
            base = points[own[gaps_m[own].argmin()]]
            furthest = np.hypot(u-base[0], v-base[1]).argmax()
            tip = np.array([u[furthest], v[furthest]])
        length = np.linalg.norm(tip-base)
        along = (tip-base)/length
        across = np.array([along[1], -along[0]])
        t = ((u-base[0])*along[0]+(v-base[1])*along[1])/length
        w = (u-base[0])*across[0]+(v-base[1])*across[1]
        start = min(0., float(t[(row <= blade_row) | stalk_apart].min()))
        stations = np.linspace(start, 1, BLADE_SEGMENTS+1)
        reach = (1-start)/BLADE_SEGMENTS
        near = [(t >= s-reach) & (t <= s+reach) & (t >= start) for s in stations]
        outlines.append({"base": base.tolist(), "tip": tip.tolist(), "start": start,
                         "left": [float(-w[n].min()+MARGIN_UV) for n in near],
                         "right": [float(w[n].max()+MARGIN_UV) for n in near]})
    return outlines


def stalk_ends(corners, uv, piece, wanted):
    """Where the wanted UV point of every leaf lies in space, on the triangle of the leaf that holds it or comes closest to it."""
    one, two, offset = uv[:, 1]-uv[:, 0], uv[:, 2]-uv[:, 0], wanted[piece]-uv[:, 0]
    area = one[:, 0]*two[:, 1]-one[:, 1]*two[:, 0]
    flat = abs(area) < 1e-12
    area = np.where(flat, 1, area)
    second = (offset[:, 0]*two[:, 1]-offset[:, 1]*two[:, 0])/area
    third = (one[:, 0]*offset[:, 1]-one[:, 1]*offset[:, 0])/area
    share = np.stack([1-second-third, second, third], 1)
    order = np.lexsort((-np.where(flat, -np.inf, share.min(1)), piece))
    best = order[np.r_[0, np.flatnonzero(np.diff(piece[order]))+1]]
    return np.einsum("ni,nix->nx", share[best], corners[best])


def vendor_leaves(tree, pictures):
    """Attachment point, midrib, up-facing normal and picture of every vendor leaf.

    A leaf is a connected piece of a leaf material. Its largest triangle
    gives the plane that carries the leaf picture into space, so any picture point has a place on the leaf."""
    found = []
    for slot, part in enumerate(tree["parts"]):
        if not part.startswith("Leaf"):
            continue
        mine = tree["slot"] == slot
        triangles, uv = tree["triangles"][mine], tree["uv"][mine].astype(np.float64)
        piece = cards_in(triangles)
        one, two = uv[:, 1]-uv[:, 0], uv[:, 2]-uv[:, 0]
        uv_area = np.abs(one[:, 0]*two[:, 1]-one[:, 1]*two[:, 0])
        order = np.lexsort((-uv_area, piece))
        largest = order[np.r_[0, np.flatnonzero(np.diff(piece[order]))+1]]
        flat = uv_area[largest] < 1e-9                                  # slivers without a picture area: not leaves
        largest[flat] = largest[~flat][0]
        design = np.c_[uv[largest].reshape(-1, 2), np.ones(3*len(largest))].reshape(-1, 3, 3)
        to_space = np.linalg.solve(design, tree["vertices"][triangles[largest]].astype(np.float64))   # rows: per u, per v, origin
        centre = np.array([np.bincount(piece, uv[:, :, axis].mean(1))/np.bincount(piece) for axis in (0, 1)]).T
        outlines = pictures[str(part)]
        middle = np.array([np.add(o["base"], o["tip"])/2 for o in outlines])
        chosen = np.linalg.norm(centre[:, None]-middle[None], axis=2).argmin(1)
        low, high = card_boxes(uv, piece)
        shows_leaf = ((middle[chosen] > low) & (middle[chosen] < high)).all(1)      # a stalk on a card of its own is no leaf
        point = lambda end: np.einsum("ni,nix->nx", np.c_[np.array([outlines[c][end] for c in chosen]), np.ones(len(chosen))], to_space)
        base, tip = point("base"), point("tip")
        foot = stalk_ends(tree["vertices"][triangles].astype(np.float64), uv, piece, np.array([o["base"] for o in outlines])[chosen])
        base, tip = foot, tip+foot-base             # a bent leaf starts where its own stalk ends, not where its plane would
        normal = unit(np.cross(to_space[:, 0], to_space[:, 1]))
        length = np.linalg.norm(tip-base, axis=1)
        keep = ~flat & (length > WHOLE_LEAF_SHARE*np.median(length[~flat])) & shows_leaf      # buds and slivers are not leaves
        found.append({"base": base[keep], "midrib": (tip-base)[keep], "normal": (normal*np.where(normal[:, 2:] < 0, -1, 1))[keep],
                      "picture": np.char.add(f"{part}/", chosen.astype(str))[keep]})
    leaves = {key: np.concatenate([f[key] for f in found]) for key in found[0]}
    print("VENDOR LEAVES", len(leaves["base"]), angles(leaves["normal"], leaves["midrib"]), flush=True)
    return leaves
