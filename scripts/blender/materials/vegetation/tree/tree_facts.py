"""Facts about a stored tree that hold for any species: the order of its parts and which wood is its trunk."""
import numpy as np

from materials.vegetation.tree.wood import bark_knots

CHEST_M, BELOW_CHEST_M = (1., 1.51), (.6, 1.)
FORKED = .8                             # much narrower at chest height than below it: the trunk has forked between
SIDES = 24
KNOWN_PARTS = ("Trunk", "Branch", "Leaf")


def map_stem(asset):
    """What the vendor's maps of a tree begin with: MT_<pack>_<species>_01_ in MT_<pack>_<species>_01_Trunk_01_albedo.jpg."""
    found = sorted({path.name[:-len("Trunk_01_albedo.jpg")] for path in (asset/"maps").glob("*Trunk_01_albedo.jpg")})
    if len(found) != 1:
        raise SystemExit(f"{asset/'maps'} should hold the maps of one tree, found {found or 'none'}")
    return found[0]


def with_parts_in_order(tree):
    """Trunk parts first, then stalks, then leaves, as the builders expect. Packs list their materials in any order.
    Bark knots stay beside the tree (bark_knots.py)."""
    tree = bark_knots.apart(tree)
    parts = [str(p) for p in tree["parts"]]
    unknown = [p for p in parts if not p.startswith(KNOWN_PARTS)]
    if unknown:
        raise ValueError(f"no rule for these parts: {unknown}. Rename them to {KNOWN_PARTS} or leave them out in extract_tree.py")
    order = sorted(range(len(parts)), key=lambda i: ([parts[i].startswith(k) for k in KNOWN_PARTS].index(True), parts[i]))
    rank = np.empty(len(parts), np.int8)
    rank[order] = np.arange(len(parts))
    return tree | {"parts": np.array(parts)[order], "slot": rank[tree["slot"]]}


def trunk_faces(tree, density):
    """The stem island with the largest surface at chest height, each counted up to one upright stem of its girth: a long limb can lie
    nearly level just there. The thickest island alone can be a small patch at a fork or a broken sliver."""
    stem = np.char.startswith(tree["parts"], "Trunk")[tree["slot"]] & np.isfinite(density[:, 4])
    corner = tree["vertices"][tree["triangles"][stem]].astype(np.float64)
    area = np.linalg.norm(np.cross(corner[:, 1]-corner[:, 0], corner[:, 2]-corner[:, 0]), axis=1)/2
    _, island = np.unique(np.round(density[stem], 5), axis=0, return_inverse=True)
    island = island.ravel()
    lowest, highest = corner[..., 2].min(1), corner[..., 2].max(1)
    inside_m = np.minimum(highest, CHEST_M[1])-np.maximum(lowest, CHEST_M[0])
    area *= np.clip(inside_m/np.maximum(highest-lowest, 1e-9), 0, 1)        # only the part of each face in that stretch
    upright = np.zeros(island.max()+1)
    upright[island] = density[stem, 4]*(CHEST_M[1]-CHEST_M[0])
    mask = np.zeros(len(stem), bool)
    mask[np.flatnonzero(stem)[island == np.argmax(np.minimum(np.bincount(island, area), upright))]] = True
    return mask


def outline_width_m(points, faces, height_m):
    """Mean width of the outline of a trunk at one height, seen from all sides."""
    ends = np.concatenate([points[faces[:, [i, (i+1) % 3]]] for i in range(3)])
    low, high = ends[:, 0], ends[:, 1]
    cut = (low[:, 2]-height_m)*(high[:, 2]-height_m) < 0
    if not cut.any():
        return np.nan
    share = (height_m-low[cut, 2])/(high[cut, 2]-low[cut, 2])
    place = (low[cut]+(high[cut]-low[cut])*share[:, None])[:, :2]
    turn = np.linspace(0, np.pi, SIDES, endpoint=False)
    return np.ptp(place@np.array([np.cos(turn), np.sin(turn)]), axis=0).mean()


def chest_girth_m(tree, density, thick):
    """Girth of the trunk as foresters take it: at the narrowest place between 1.0 and 1.5 m, which keeps clear of swellings and
    stubs. Where the trunk forks in that stretch it is taken below the fork. Of several stems the largest counts."""
    wood = {"vertices": tree["vertices"], "parts": tree["parts"], "triangles": tree["triangles"][thick], "slot": tree["slot"][thick]}
    faces = wood["triangles"][trunk_faces(wood, density[thick])]
    points = tree["vertices"].astype(np.float64)
    chest_m, below_m = (np.nanmin([outline_width_m(points, faces, height_m) for height_m in np.arange(*stretch, .05)])
                        for stretch in (CHEST_M, BELOW_CHEST_M))
    width_m = below_m if chest_m < FORKED*below_m else chest_m
    print("BARK trunk at chest height cm", round(width_m*100, 1), "(below a fork)" if chest_m < FORKED*below_m else "", flush=True)
    return float(np.pi*width_m)


def in_one_picture_size(tree, density, sizes_px):
    """The trunk parts of a tree may have pictures of different size. The wood's coordinates count in the first one, so the measured
    density of the others is brought to it. sizes_px: width and height of each trunk part's picture."""
    first = next(iter(sizes_px.values()))
    result = density.copy()
    for part, size in sizes_px.items():
        here = tree["slot"] == list(tree["parts"]).index(part)
        result[here, :2] *= np.array(first)/np.array(size)
    return result


def limited_to_trunk_girth(tree, density):
    """No wood is thicker than the trunk: cap the measured girths and keep the picture density that belongs to them."""
    trunk_girth_m = density[trunk_faces(tree, density), 4][0]
    result = density.copy()
    over = result[:, 4] > trunk_girth_m
    result[over, 0] *= result[over, 4]/trunk_girth_m
    result[over, 4] = trunk_girth_m
    return result
