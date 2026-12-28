"""Where the leaves of one tree are thick, and every leaf as a flat mesh cut along its outline. Without Blender, half a minute:

    uv run --no-project --with numpy --with pillow --with scipy --with opencv-python python leaf_thickness.py <tree folder> <variant>

Writes into derived/<variant>-near-leaves/: <picture>_thickness.png, red the veins, green the rim, blue how far the fields between the veins bulge;
and flat-leaves.npz for near_leaves/modelled_leaves.py. Look at the pictures: the veins must be those of the leaves, not their spots."""
from pathlib import Path
import sys

import cv2
import numpy as np
from scipy.ndimage import distance_transform_edt, maximum_filter
from scipy.spatial import Delaunay

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from materials.vegetation.tree.near_leaves.leaf_files import near_folder
from materials.vegetation.tree.prepare.leaf_pictures import SIZE_PX, shown_leaves
from materials.vegetation.tree.tree_facts import map_stem

# All sizes against the length of a leaf.
VEIN_WIDTH, VEIN_REACH = .0035, .02     # of the line looked for: a vein goes on over this length, a spot does not
ROUND_VEIN = .03                        # what lies round a vein
LEAST_VEIN = .2                         # shorter ones are speckles
RIM = .011                              # width of the pale rim
FIELD, DOME = .123, .0173               # a field between veins, and how soft its dome is
OUTLINE_STEP, GRID_STEP = .012, .035    # between points on the outline and inside
DIRECTIONS = 16
STANDS_OUT = 3                          # times the usual difference: a hole or a dark spot counts no more than that
FAINTEST = .45                          # of a strong vein's response; what is fainter is no vein


def line_filter(angle, width_px, reach_px):
    """A picture of one short straight vein, with nothing left on an even ground."""
    half = int(np.ceil(3*reach_px))
    y, x = np.mgrid[-half:half+1, -half:half+1].astype(np.float32)
    across, along = x*np.cos(angle)+y*np.sin(angle), y*np.cos(angle)-x*np.sin(angle)
    line = (1-(across/width_px)**2)*np.exp(-(across/width_px)**2/2-(along/reach_px)**2/2)
    line -= line.mean()
    return line/np.abs(line).sum()


def veins_of(passing, leaves, from_rim_px, length_px):
    """The veins, 0 to 1: long dark lines where light passes the leaf. In that picture veins are dark on every species, for they are thick; against
    the sky they may be lighter or darker than the leaf. passing: the translucency, grey."""
    weight = leaves.astype(np.float32)
    stops = np.log2(passing+.01)
    around = [cv2.GaussianBlur(values, (0, 0), ROUND_VEIN*length_px) for values in (stops*weight, weight)]
    darker = np.where(leaves, around[0]/(around[1]+1e-4)-stops, 0)
    most = STANDS_OUT*np.abs(darker[from_rim_px > ROUND_VEIN*length_px]).mean()
    darker = np.clip(darker, -most, most).astype(np.float32)
    width_px = max(VEIN_WIDTH*length_px, 1.2)            # a finer line falls between the pixels
    found = np.stack([cv2.filter2D(darker, -1, line_filter(np.pi*turn/DIRECTIONS, width_px, VEIN_REACH*length_px)) for turn in range(DIRECTIONS)])
    found = found.max(0)-np.abs(found.mean(0))           # a spot answers in every direction, a line in one
    found *= np.clip(from_rim_px/(RIM*length_px)-1, 0, 1)
    veins = np.clip((found/np.percentile(found[leaves], 97)-FAINTEST)/(1-FAINTEST), 0, 1).astype(np.float32)
    both_sides_px = 2*round(1.5*VEIN_WIDTH*length_px)+1  # a thick vein shows as two lines with light between them
    veins = cv2.morphologyEx(veins, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (both_sides_px,)*2))
    return without_speckles(veins, LEAST_VEIN*length_px)


def without_speckles(veins, least_px):
    """The veins that are long enough."""
    _, labels, facts, _ = cv2.connectedComponentsWithStats((veins > .2).astype(np.uint8), connectivity=8)
    long_enough = np.hypot(facts[:, cv2.CC_STAT_WIDTH], facts[:, cv2.CC_STAT_HEIGHT]) > least_px
    long_enough[0] = False
    return veins*long_enough[labels]


def bulge_of(veins, leaves, length_px):
    """How far the fields between the veins bulge, 0 to 1: a dome over every field, wide or narrow."""
    to_vein = distance_transform_edt(leaves & (veins < .35)).astype(np.float32)
    small = cv2.resize(to_vein, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA)
    widest = cv2.GaussianBlur(maximum_filter(small, round(FIELD*length_px/4)), (0, 0), FIELD*length_px/8)
    widest = cv2.resize(widest, leaves.shape[::-1], interpolation=cv2.INTER_LINEAR)
    dome, weight = np.sin(np.clip(to_vein/(widest+.2), 0, 1)*np.pi/2)*leaves, leaves.astype(np.float32)
    dome, share = (cv2.GaussianBlur(values.astype(np.float32), (0, 0), DOME*length_px) for values in (dome, weight))
    return dome/(share+1e-4)*weight


def ring_of(leaf, step_px):
    """Points along the outline of one leaf at even steps."""
    outline = max(cv2.findContours(leaf.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=len)[:, 0].astype(float)
    walked = np.r_[0, np.cumsum(np.linalg.norm(np.diff(outline, axis=0, append=outline[:1]), axis=1))]
    places = np.linspace(0, walked[-1], round(walked[-1]/step_px), endpoint=False)
    return np.stack([np.interp(places, walked, np.r_[outline[:, axis], outline[0, axis]]) for axis in range(2)], 1)


def separate_leaves(opacity, outlines):
    """Every shown leaf of a map by its number, as a picture of true and false. A stalk painted on the map is cut off: the tree has modelled ones."""
    size = opacity.shape[0]
    _, labels = cv2.connectedComponents((opacity > .5).astype(np.uint8))
    rows, columns = np.mgrid[:size, :size]
    found = {}
    for number, outline in outlines.items():
        foot, tip = foot_of(outline), np.array(outline["tip"])
        (u, v), along = (foot+tip)/2, tip-foot
        ahead = (columns/size-foot[0])*along[0]+(1-rows/size-foot[1])*along[1] >= 0
        found[number] = (labels == labels[int((1-v)*size), int(u*size)]) & ahead
    return found


def foot_of(outline):
    """Where the rebuilt blade begins on the map: lobes reach back behind the stalk."""
    base, tip = np.array(outline["base"]), np.array(outline["tip"])
    return base+(tip-base)*outline["start"]


def flat_leaf(outline, leaf, bulge):
    """One leaf as "local", its points across and along it (0 at its foot, 1 at its tip), "uv", their places in the picture, "bulge", "triangles",
    the "ring" of points round its rim, and "foot" and "tip" in the picture. leaf: its picture from separate_leaves()."""
    size = leaf.shape[0]
    foot, tip = foot_of(outline), np.array(outline["tip"])
    length = np.linalg.norm(tip-foot)
    along = (tip-foot)/length
    across = np.array([along[1], -along[0]])
    ring = ring_of(leaf, OUTLINE_STEP*length*size)
    x, y = np.meshgrid(np.arange(-.6, .6, GRID_STEP), np.arange(-.1, 1.1, GRID_STEP))
    grid = foot+(x.ravel()[:, None]*across+y.ravel()[:, None]*along)*length
    grid = np.c_[grid[:, 0]*size, (1-grid[:, 1])*size]
    shape = ring.astype(np.float32)[:, None]
    depth_px = lambda points: np.array([cv2.pointPolygonTest(shape, tuple(map(float, point)), True) for point in points])
    points = np.r_[ring, grid[depth_px(grid) > .45*GRID_STEP*length*size]]
    triangles = Delaunay(points).simplices
    triangles = triangles[depth_px(points[triangles].mean(1)) > 0]
    uv = np.c_[points[:, 0]/size, 1-points[:, 1]/size]
    local = np.c_[(uv-foot)@across, (uv-foot)@along]/length
    first, second = (np.diff(local[triangles][:, [0, corner]], axis=1)[:, 0] for corner in (1, 2))
    turned = first[:, 0]*second[:, 1]-first[:, 1]*second[:, 0] < 0
    triangles[turned] = triangles[turned][:, ::-1]
    ring_ids = np.arange(len(ring))
    rim_x, rim_y = local[ring_ids].T
    if np.sum(rim_x*np.roll(rim_y, -1)-np.roll(rim_x, -1)*rim_y) < 0:
        ring_ids = ring_ids[::-1]
    columns, rows = np.clip(points.round().astype(int), 0, size-1).T
    return {"local": local, "uv": uv, "bulge": bulge[rows, columns], "triangles": triangles, "ring": ring_ids, "foot": foot, "tip": tip}


def main():
    """The thickness of every leaf map a variant shows, and its leaves."""
    asset, variant = Path(sys.argv[1]), sys.argv[2]
    folder, leaves = near_folder(asset, variant), {}
    folder.mkdir(parents=True, exist_ok=True)
    for part, (outlines, length) in shown_leaves(asset, variant).items():
        stem = f"{map_stem(asset)}{part}"
        opacity, passing = (cv2.resize(cv2.imread(str(asset/"maps"/f"{stem}_{name}.jpg"), cv2.IMREAD_GRAYSCALE), (SIZE_PX, SIZE_PX), interpolation=cv2.INTER_AREA)/255
                            for name in ("opacity", "translucency"))
        separate, length_px = separate_leaves(opacity, outlines), length*SIZE_PX
        shown = np.any(list(separate.values()), axis=0)
        from_rim_px = distance_transform_edt(shown)
        veins = veins_of(passing, shown, from_rim_px, length_px)
        rim = np.clip(1-from_rim_px/(RIM*length_px), 0, 1)*shown
        bulge = bulge_of(veins, shown, length_px)
        cv2.imwrite(str(folder/f"{stem}_thickness.png"), np.rint(np.dstack([bulge, rim, veins])*255).astype(np.uint8))         # OpenCV writes blue first
        print(f"LEAF THICKNESS {stem}: veins on {(veins > .5)[shown].mean():.0%} of the leaves")
        for number, outline in outlines.items():
            leaf = flat_leaf(outline, separate[number], bulge)
            leaves |= {f"{part}/{number}/{name}": value for name, value in leaf.items()}
            width = np.ptp(leaf["local"][:, 0])
            print(f"   {part}/{number}: {len(leaf['local'])} points, {len(leaf['triangles'])} triangles, {width:.2f} as wide as long")
    np.savez_compressed(folder/"flat-leaves.npz", **leaves)


if __name__ == "__main__":
    main()
