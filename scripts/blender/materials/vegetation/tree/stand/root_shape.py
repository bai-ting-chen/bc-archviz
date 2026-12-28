"""The foot of a trunk that spreads a little into the ground: an uneven outward sweep and a few low roots, told as the toes of wood/root_toes.py.
For trees the vendor lets go into the ground like a post, or with roots so low that soil and grass hide them. Plain arrays, no Blender. All lengths are those of the mesh."""
import numpy as np

from materials.vegetation.tree.connected import joined_points
from materials.vegetation.tree.wood import finer_mesh, root_toes
from materials.vegetation.tree.wood.picture_fitting import smoothstep

GROUND_M = .06                          # height on the mesh where a planted tree leaves the soil; below it the roots run on
TOP_M = .55                             # above this the trunk stays as it is
SIDE_M = .02                            # length of the cut triangles
MOST_CUTS = 10
SWEEP = {"length": .41, "width_deg": 75, "height_m": (.28, .42)}                 # the whole side of the trunk; lengths in trunk radii
FIRST_ROOT, OTHER_ROOTS = (.63, .92), (.21, .55)                                 # reach of the root in the sweep, and of the others
ROOTS, ROOT_WIDTH_DEG, ROOT_HEIGHT_M = (2, 4), (15, 25), (.16, .32)
TRUNK_M = .48                           # height at which a trunk is measured, above the flare it has already
THICKEST_M = .25                        # radius from which on roots grow no longer, since they do not begin higher either
QUIET, STRONG = .55, 1.35               # factor on every length, from the foot of a slender young tree to that of an old one
SEEN_AT_M, ROOT_SEEN_M = .15, .1        # so far outside the trunk, at a height that soil and grass leave free, a root of the vendor's is seen
DIVE = .3                               # how far a root sinks for each metre it runs out, so that it ends in the soil and not in a lip
UNEVEN = .3                             # spread of the radii at the ground, against their middle, from which the vendor's foot leans to one side
POCKET_DEEP = .12                       # so far behind its neighbours, in trunk radii, the bark lies in a full pocket


def drawn_toes(radius_m, strength, reach, random, bulge_deg=None):
    """One foot: a sweep on one side, a root in it, one to three weaker ones elsewhere. reach: how much farther than usual they run; long roots
    begin higher. bulge_deg: where the vendor's foot stands out most, if anywhere; there the sweep goes on."""
    side_deg = random.uniform(0, 360)
    side_deg = side_deg if bulge_deg is None else bulge_deg
    toes = [{"direction_deg": side_deg, "width_deg": SWEEP["width_deg"], "length_m": SWEEP["length"]*radius_m*strength, "height_m": random.uniform(*SWEEP["height_m"])}]
    others = random.integers(ROOTS[0], ROOTS[1]+1)-1
    away_deg = 360/(others+1)*(np.arange(1, others+1)+random.uniform(-.28, .28, others))
    for number, direction in enumerate([random.uniform(-25, 25), *away_deg]):
        length = random.uniform(*(OTHER_ROOTS if number else FIRST_ROOT))
        toes.append({"direction_deg": side_deg+direction, "width_deg": random.uniform(*ROOT_WIDTH_DEG), "length_m": length*radius_m*strength,
                     "height_m": random.uniform(*ROOT_HEIGHT_M)})
    return [toe | {"length_m": toe["length_m"]*reach, "height_m": min(toe["height_m"]*reach**.5, TOP_M-GROUND_M)} for toe in toes]


def stems(points, faces):
    """A number for every point: which stem it belongs to. Stems that touch only under the ground count as several."""
    return joined_points(len(points), faces[(points[faces][..., 2] < TOP_M).any(1)])


def outline(points, height_m=GROUND_M):
    """Of one stem at a height, or at its ring nearest to it: distance from its middle and direction of every point. Some trunks end round under the
    ground."""
    away_m = abs(points[:, 2]-height_m)
    x, y = (points[away_m < max(.06, away_m.min()+.01)][:, :2]-middle(points)).T
    return np.hypot(x, y), np.arctan2(y, x)


def middle(points):
    """Of one stem at its foot."""
    return points[points[:, 2] < TOP_M][:, :2].mean(0)


def stands_in_the_soil(points):
    """Whether this is a stem that goes into the ground, and not a limb that hangs low or a stub that ends below the height it is measured at."""
    return points[:, 2].min() <= GROUND_M and points[:, 2].max() >= TRUNK_M


def has_roots(points):
    """Whether the vendor drew roots on this stem that are seen above the soil."""
    radii_m, _ = outline(points, SEEN_AT_M)
    return np.quantile(radii_m, .98)-np.median(radii_m) > ROOT_SEEN_M


def bulge(points):
    """Direction in which the vendor's foot stands out most, or None if it is even all round."""
    radii_m, angle = outline(points)
    if np.ptp(np.quantile(radii_m, (.05, .95))) <= UNEVEN*np.median(radii_m):
        return None
    out = radii_m >= np.quantile(radii_m, .95)
    return float(np.degrees(np.arctan2(np.sin(angle[out]).mean(), np.cos(angle[out]).mean())))


def rooted(points, stem, strength, reach, random):
    """The points with roots on every stem in the soil that shows none, and 0 to 1 for the pockets between them. stem: from stems()."""
    result, pocket = points.copy(), np.zeros(len(points))
    for number in np.unique(stem[points[:, 2] < TOP_M]):
        mine = np.flatnonzero(stem == number)
        if not stands_in_the_soil(points[mine]) or has_roots(points[mine]):
            continue
        centre = np.array([*middle(points[mine]), GROUND_M])
        radius_m = min(float(np.median(outline(points[mine], TRUNK_M)[0])), THICKEST_M)
        local = points[mine]-centre
        moved = root_toes.pulled_out(local, drawn_toes(radius_m, strength, reach, random, bulge(points[mine])))
        moved[:, 2] -= DIVE*np.linalg.norm(moved-local, axis=1)
        result[mine], pocket[mine] = moved+centre, pockets(local, moved, radius_m)
    return result, pocket


def pockets(before, points, radius_m):
    """0 to 1 between the roots of one stem, by how far the wood lies behind what stands to its left and right. Heights count from the ground."""
    angles = np.linspace(-np.pi, np.pi, 72, endpoint=False)
    reach_m, angle = np.linalg.norm(points-before, axis=1), np.arctan2(points[:, 1], points[:, 0])
    low = points[:, 2] < .03
    number = np.round((angle[low]+np.pi)/(2*np.pi)*len(angles)).astype(int) % len(angles)
    at_ground = np.zeros(len(angles))
    np.maximum.at(at_ground, number, reach_m[low])
    around = np.mean([np.roll(at_ground, shift) for shift in range(-7, 8)], axis=0)
    behind = smoothstep(around-at_ground, 0, POCKET_DEEP*radius_m)
    return np.interp(angle, angles, behind, period=2*np.pi)*(1-smoothstep(points[:, 2], .02, .14))


def finer_foot(points, faces, normals):
    """The trunk with its foot cut fine enough for roots, and its points."""
    foot = (points[faces][..., 2] < TOP_M).any(1)
    edges_m = np.linalg.norm(points[faces[foot]]-points[np.roll(faces[foot], -1, 1)], axis=2)
    cut = finer_mesh.cut_finer(faces, foot, int(np.clip(np.ceil(np.quantile(edges_m, .8)/SIDE_M), 1, MOST_CUTS)))
    return cut, finer_mesh.rounded(cut, points, normals, faces)
