"""Vendor leaf facts read once, outside Blender (needs scipy): the leaf pictures on the atlas and every vendor
leaf's attachment point, midrib, normal and picture, for leaf_blades.blades.

Usage in plain Python: outlines = leaf_outlines(opacity_path, attachment_points(tree, part)) per leaf part, then
vendor_leaves(tree, {part: outlines}). tree is a dict of arrays: vertices, triangles, uv (per corner), slot, parts.
Pass [] as attachments for packs whose leaves do not reach the twigs.
"""
import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

MASK_PX = 1024
BLADE_SEGMENTS = 5
MARGIN_UV = .003
SPLIT_PX = 8                 # at MASK_PX: wider than a stalk, narrower than a blade
WHOLE_LEAF_SHARE = .3        # a piece shorter than this share of the median leaf is not a whole leaf
ATTACHMENT_REACH_UV = .08    # a wood contact further from the blade's foot is another leaf's


def unit(vectors):
    return vectors/np.maximum(np.linalg.norm(vectors, axis=-1, keepdims=True), 1e-9)


def attachment_points(tree, part):
    """UV points where the vendor's cards of one leaf material touch the wood, one per leaf picture."""
    slot = list(tree["parts"]).index(part)
    faces, uv = tree["triangles"][tree["slot"] == slot], tree["uv"][tree["slot"] == slot]
    wood = np.unique(tree["triangles"][~np.char.startswith(tree["parts"], "Leaf")[tree["slot"]]])
    corner = tree["vertices"][faces[:30000]].reshape(-1, 3)
    gap_m, _ = cKDTree(tree["vertices"][wood]).query(corner)
    points, which = np.unique(uv[:30000].reshape(-1, 2).round(3), axis=0, return_inverse=True)
    typical_m = np.array([np.median(gap_m[which.ravel() == i]) for i in range(len(points))])
    return points[typical_m < .008]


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


def leaf_outlines(opacity_path, attachments):
    """Per leaf picture: attachment and tip in UV, where the blade starts (0 at the attachment, below 0 for lobes
    behind it), and the half width left and right at stations from there to the tip."""
    mask = np.asarray(Image.open(opacity_path).convert("L").resize((MASK_PX, MASK_PX))) > 127
    mask[[0, -1]] = mask[:, [0, -1]] = False        # the shifts below wrap around; a clear border stops that
    core = mask.copy()                              # shrink first, so leaves touching by a stalk count apart
    for _ in range(SPLIT_PX):
        for axis in (0, 1):
            for step in (1, -1):
                core &= np.roll(core, step, axis)
    label = flood(flood(np.where(core, np.arange(mask.size).reshape(mask.shape)+1, 0), core), mask, grow_only=True)
    outlines = []
    for number in np.unique(label[label > 0]):
        row, column = np.nonzero(label == number)
        if len(row) < 4000:
            continue
        widths = np.bincount(row)
        blade_row = np.flatnonzero(widths > .16*widths.max()).max()
        u, v = (column+.5)/MASK_PX, 1-(row+.5)/MASK_PX
        base = np.array([u[row == blade_row].mean(), 1-blade_row/MASK_PX])
        inside = [a for a in attachments if u.min() < a[0] < u.max() and v.min()-.03 < a[1] < v.mean()
                  and np.linalg.norm(np.subtract(a, base)) < ATTACHMENT_REACH_UV]
        if inside:
            base = np.array(inside[0], float)
        tip = np.array([u[row == row.min()].mean(), v.max()])
        length = np.linalg.norm(tip-base)
        along = (tip-base)/length
        across = np.array([along[1], -along[0]])
        t = ((u-base[0])*along[0]+(v-base[1])*along[1])/length
        w = (u-base[0])*across[0]+(v-base[1])*across[1]
        start = min(0., float(t[row <= blade_row].min()))
        stations = np.linspace(start, 1, BLADE_SEGMENTS+1)
        reach = (1-start)/BLADE_SEGMENTS
        near = [(t >= s-reach) & (t <= s+reach) & (t >= start) for s in stations]
        outlines.append({"base": base.tolist(), "tip": tip.tolist(), "start": start,
                         "left": [float(-w[n].min()+MARGIN_UV) for n in near],
                         "right": [float(w[n].max()+MARGIN_UV) for n in near]})
    return outlines


def vendor_leaves(tree, pictures):
    """Attachment point, midrib, up-facing normal and picture of every vendor leaf.

    A leaf is a connected piece of a leaf material (a Maxtree card or a Megaplants leaf polygon). Its largest triangle
    gives the plane that carries the leaf picture into space, so any picture point has a place on the leaf."""
    found = []
    for slot, part in enumerate(tree["parts"]):
        if not part.startswith("Leaf"):
            continue
        mine = tree["slot"] == slot
        triangles, uv = tree["triangles"][mine], tree["uv"][mine].astype(np.float64)
        used, local = np.unique(triangles, return_inverse=True)
        local = local.reshape(-1, 3)
        edges = np.r_[local[:, :2], local[:, 1:]]
        _, piece = connected_components(coo_matrix((np.ones(len(edges), bool), edges.T), shape=(len(used),)*2), False)
        piece = piece[local[:, 0]]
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
        point = lambda end: np.einsum("ni,nix->nx", np.c_[np.array([outlines[c][end] for c in chosen]), np.ones(len(chosen))], to_space)
        base, tip = point("base"), point("tip")
        normal = unit(np.cross(to_space[:, 0], to_space[:, 1]))
        length = np.linalg.norm(tip-base, axis=1)
        keep = ~flat & (length > WHOLE_LEAF_SHARE*np.median(length[~flat]))      # buds and slivers are not leaves
        found.append({"base": base[keep], "midrib": (tip-base)[keep], "normal": (normal*np.where(normal[:, 2:] < 0, -1, 1))[keep],
                      "picture": np.char.add(f"{part}/", chosen.astype(str))[keep]})
    print("VENDOR LEAVES", sum(len(f["base"]) for f in found), flush=True)
    return {key: np.concatenate([f[key] for f in found]) for key in found[0]}
