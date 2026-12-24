"""The size of the bark on every part of a tree, laid into its picture coordinates: ridges as wide as the girth asks, and one turn of
the picture closed round each limb.

Written on the tree, for the steps after this one: "bark-swellings", "maxtree-uv", "bark-bases", "bark-scale", "bark-island", "bark-piece",
"bark-added", "trunk-girth-m", "bark-trunk", "uv-scale"."""
import numpy as np
from mathutils.bvhtree import BVHTree

from materials.vegetation.tree import tree_facts
from materials.vegetation.tree.bark.scan_facts import full_size_pixels_per_m, wood_pixels_per_m
from materials.vegetation.tree.mesh_objects import packed
from materials.vegetation.tree.wood import limb_pieces, mesh_mends
from materials.vegetation.tree.wood.branch_bases import inherit_bark, ringed_branches, separate_bases

PIXELS_PER_M, GIRTH_EXPONENT, GIRTH_CAP_M = 1020, .35, 1.2       # density of the vendor's picture on thin wood, by girth, up to a girth
SCAN_FROM_GIRTH_M = .08                 # thicker stems count in tiles of the scan, whether displaced or not
WINDS_ROUND = .9                        # a picture that covers this share of a turn goes round the limb
LIMB_PICTURE_SEED, TURN_PICTURE_SEED = 1980, 261221              # places of the picture on limbs, partial and full turns


def local_girth(tree, density, chosen):
    """Length of one UV turn across each limb, averaged over neighbours to suppress pinches."""
    faces = tree["triangles"][chosen]
    points = tree["vertices"][faces]
    uv = tree["uv"][chosen]
    first, second = (points[:, i]-points[:, 0] for i in (1, 2))
    step, other = (uv[:, i]-uv[:, 0] for i in (1, 2))
    determinant = step[:, 0]*other[:, 1]-step[:, 1]*other[:, 0]
    across = first*other[:, 1:]-second*step[:, 1:]
    turn_m = np.linalg.norm(across, axis=1)/np.maximum(abs(determinant), 1e-9)
    island_m = density[chosen, 4]
    girth_m = np.clip(turn_m, .35*island_m, 1.5*island_m)
    _, corners = np.unique(np.round(points.reshape(-1, 3), 4), axis=0, return_inverse=True)
    corners = corners.ravel()
    degree = np.bincount(corners)
    for _ in range(8):
        per_vertex = np.bincount(corners, np.repeat(girth_m, 3))/degree
        girth_m = per_vertex[corners].reshape(-1, 3).mean(axis=1)
    return per_vertex[corners].reshape(-1, 3).astype(np.float32)


def metres_per_v(tree, chosen):
    """Length of wood along the limb that one unit of vendor V covers, per face."""
    points, uv = tree["vertices"][tree["triangles"][chosen]], tree["uv"][chosen]
    first, second = (points[:, i]-points[:, 0] for i in (1, 2))
    step, other = (uv[:, i, 1:]-uv[:, 0, 1:] for i in (1, 2))
    normal = np.cross(first, second)
    slope = np.linalg.norm(np.cross(normal, second)*step+np.cross(first, normal)*other, axis=1)
    return np.sum(normal*normal, axis=1)/np.maximum(slope, 1e-12)


def taper_along(raw_v, stretch, island):
    """Stretch V along each island so the ridges shorten as the wood thins, as the closed U already narrows them.

    raw_v and the wanted stretch are per face corner. A lookup by V alone keeps both sides of the winding seam equal."""
    result = raw_v.copy()
    for name in np.unique(island):
        chosen = island == name
        v = raw_v[chosen]
        edges = np.linspace(min(v.min(), 0), v.max(), 33)
        middle = (edges[1:]+edges[:-1])/2
        place = np.clip(np.digitize(v, edges)-1, 0, 31)
        count = np.bincount(place.ravel(), minlength=32)
        mean = np.bincount(place.ravel(), stretch[chosen].ravel(), 32)/np.maximum(count, 1)
        profile = np.interp(middle, middle[count > 0], mean[count > 0])
        profile = np.convolve(np.pad(profile, 2, mode="edge"), np.full(5, .2), mode="valid")
        travelled = np.r_[0, np.cumsum(np.diff(edges)*profile)]
        result[chosen] = np.interp(v, edges, travelled-np.interp(0, edges, travelled))
    return result


def offset_pictures(uv, shift):
    """Stagger repeated Maxtree limb pictures without changing winding or the trunk reference."""
    repeats, island, counts = np.unique(shift, return_inverse=True, return_counts=True)
    # Separate phase sequences for partial turns and full-width islands.
    offsets = np.random.default_rng(TURN_PICTURE_SEED).uniform(-.48, .48, (len(repeats), 2))
    partial = repeats < 1
    offsets[partial] = np.random.default_rng(LIMB_PICTURE_SEED).uniform(-.48, .48, (partial.sum(), 2))
    offsets[np.argmax(counts)] = 0
    uv += offsets[island, None, :]


def swellings_on_limbs(tree, density, thick):
    """Mask of the faces the vendor laid over a limb."""
    return limb_pieces.on_limbs(tree, density, thick, lambda points, faces: BVHTree.FromPolygons(
        *(part.tolist() for part in packed(points, faces)), all_triangles=True))


def trunk_of(tree, density, thick):
    """Mask of the trunk among all faces of the tree."""
    welded = {"vertices": tree["vertices"], "parts": tree["parts"], "triangles": tree["triangles"][thick], "slot": tree["slot"][thick]}
    mask = np.zeros(len(thick), bool)
    mask[np.flatnonzero(thick)[tree_facts.trunk_faces(welded, density[thick])]] = True
    return mask


def lay_bark(tree, density, look, thick):
    """Keep the Maxtree maps in their original islands and compute a separate shared girth.

    Wrap and shift close the picture after one UV turn. The local girth in metres
    controls relief, plate spacing and young bark independently of the island size.
    """
    swellings = swellings_on_limbs(tree, density, thick)                    # part of the limb they sit on, and no twigs
    tree["bark-swellings"] = np.unique(tree["triangles"][swellings])        # as points: faces change when twigs are grown
    mesh_mends.close_pictures(tree, density, thick | swellings)
    mesh_mends.absorb_scraps(tree, density, thick)
    tree["maxtree-uv"] = tree["uv"].copy()
    wood = ~np.isnan(density[:, 0]) & (density[:, 0] > 0) & (density[:, 1] > 0)      # faces without UV size keep theirs
    around, along, _, span, girth = density[wood].T
    stem = np.char.startswith(tree["parts"], "Trunk")[tree["slot"][wood]]
    mature = stem & ((girth > SCAN_FROM_GIRTH_M) | thick[wood])             # displaced wood shows the scan at any girth
    stem_girth_m = girth[mature]
    trunk_girth_m = tree_facts.chest_girth_m(tree, density, thick)
    girth = np.minimum(girth, GIRTH_CAP_M)
    wraps = span > WINDS_ROUND
    target = PIXELS_PER_M*np.maximum(girth, .01)**-GIRTH_EXPONENT
    repeats = np.where(wraps, target/around, np.maximum(1, np.round(target/around)))
    # Keep the existing island order, welded rims and offsets independent of tiling.
    islands = np.zeros(len(density), np.float32)
    islands[wood] = repeats
    target[mature] = wood_pixels_per_m(stem_girth_m, trunk_girth_m, look)
    repeats[mature] = target[mature]/around[mature]
    scale = np.c_[repeats, repeats*around/along].astype(np.float32)
    raw_u = tree["uv"][wood][..., 0].copy()
    wrap = np.zeros(tree["uv"].shape[:2], np.float32)
    wrap[wood] = np.where(wraps[:, None], raw_u, 0)
    shift = np.zeros(len(density), np.float32)
    # Paired UVs differ by 1 even when the winding seam pushes the island past [0, 1].
    shift[wood] = repeats
    girth_m = np.ones(tree["triangles"].shape, np.float32)
    girth_m[wood] = girth[:, None]
    girth_m[thick] = local_girth(tree, density, thick)
    branches = wood & ~thick & (density[:, 4] > .03)
    girth_m[branches] = local_girth(tree, density, branches)
    taper = np.ones(len(density), np.float32)
    tapering = np.flatnonzero(wood)[mature]
    taper[tapering] = density[tapering, 4]/girth_m[tapering].mean(1)
    island = np.unique(np.round(density[tapering], 5), axis=0, return_inverse=True)[1].ravel()
    length_m = metres_per_v(tree, tapering)
    length_m /= np.array([np.median(length_m[island == i]) for i in range(island.max()+1)])[island]
    stretch = np.repeat((taper[tapering]*np.clip(length_m, .3, 3.))[:, None], 3, axis=1)
    warped = taper_along(tree["uv"][tapering, :, 1], stretch, island)
    if ringed_branches(tree, density).any():
        inherit_bark(tree, density, thick, girth_m)
    # Ridge size at each corner, 1 at the scan's real size. The relief depth follows it.
    size = np.zeros(girth_m.shape, np.float32)
    full_size = full_size_pixels_per_m(look["scan"], look["trunk_picture_px"][0])
    size[tapering] = (full_size/target[mature]/density[tapering, 4])[:, None]*girth_m[tapering]
    trunk = trunk_of(tree, density, thick)
    tree["bark-bases"] = separate_bases(tree, density, thick, trunk | swellings, look)
    vertices, _, _, _, _, _, raised = tree["bark-bases"]
    displaced = thick | swellings | np.isin(tree["triangles"][:, 0], vertices[raised])
    tree["bark-scale"] = shift[displaced]*density[displaced, 0]*taper[displaced]
    tree["bark-island"] = islands[displaced]
    # Names of their own for pieces that share a count, only where ridges are laid: elsewhere a root plate would count as a limb.
    tree["bark-piece"] = limb_pieces.own_names(tree["vertices"], tree["triangles"][displaced], islands[displaced])
    # Pieces that only our own rules tell apart: they are counted last, so that no limb shows another place of the picture because of them.
    tree["bark-added"] = swellings[displaced] | (tree["bark-piece"] != islands[displaced])
    tree["trunk-girth-m"] = float(trunk_girth_m)
    tree["bark-trunk"] = trunk[displaced]
    tree["uv"][tapering, :, 1] = warped
    tree["uv"][wood] *= scale[:, None, :]
    tree["uv-scale"] = np.ones((len(density), 2), np.float32)       # new twigs scale their maxtree-uv by it
    tree["uv-scale"][wood] = scale
    coordinates = tree["uv"][thick]
    offset_pictures(coordinates, islands[thick])
    tree["uv"][thick] = coordinates
    return {"bark-shift": shift}, {"bark-wrap": wrap, "bark-girth": girth_m, "bark-size": size}
