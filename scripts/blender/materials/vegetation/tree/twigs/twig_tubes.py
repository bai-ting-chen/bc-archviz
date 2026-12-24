"""Grow round shoots along the vendor's thin branches: bent between their knots, swollen where a leaf leaves, set into the wood they come
from, closed by a bud. A new shoot may touch no leaf; where it would, the vendor's own stays."""
import numpy as np
from mathutils.kdtree import KDTree

from materials.vegetation.leaf_blades import unit
from materials.vegetation.tree.mesh_objects import packed
from materials.vegetation.tree.twigs import twig_joints, twig_tips
from materials.vegetation.tree.twigs.twig_contacts import close_view, intersections
from materials.vegetation.tree.twigs.twig_sections import cross_sections

THINNEST_M = .00148                     # radius of a shoot at its tip
THINNER_TO_TIP, OPEN_STRIP = .22, .81   # part of the radius a shoot loses to its tip; radius of the vendor's flat strips against a tube
NODE_SWELL, NODE_WIDTH_M = .32, .0035   # how far the wood swells where a leaf leaves, and over what length
BEND, LARGEST_BEND_M = .78, .003        # sway of a shoot between its knots, in radii, and its limit
BEND_AT_LEAF_M = 8e-05                  # limit beside a leaf on the vendor's flat strips
SPAN_M, DETAILED_SPAN_M = .038, .0024   # length of a section, and near a camera


def length(vectors):
    """Length of every vector."""
    return np.linalg.norm(vectors, axis=-1)


def interpolate(values, left, fraction):
    """Values between a station and the next."""
    weight = fraction if values.ndim == 1 else fraction[:, None]
    return values[left]+weight*(values[left+1]-values[left])


class ShootPaths:
    """The vendor's thin branches as middle lines: stations with centre, radius and V, and which branch each belongs to."""

    def __init__(self, tree, chosen):
        vertices, local, along, starts, roots, ends = cross_sections(tree["triangles"][chosen], tree["maxtree-uv"][chosen, :, 1])
        sizes = np.diff(np.r_[starts, len(vertices)])
        ring = np.repeat(np.arange(len(starts)), sizes)
        self.owner = np.repeat(np.arange(len(roots)), ends-roots+1)
        self.roots, self.ends = roots, ends
        self.continued = np.zeros(len(ends), bool)
        self.lines = np.flatnonzero(np.diff(self.owner) == 0)
        self.chosen = chosen
        self.face_line = ring[local].min(1)
        self.source = np.zeros(len(starts), np.int32)
        self.source[self.face_line] = chosen
        self.source[ends] = self.source[ends-1]
        points = tree["vertices"][vertices]
        self.center = np.add.reduceat(points.astype(float), starts, axis=0)/sizes[:, None]
        self.spoke = points[starts]-self.center
        self.radius_m = np.maximum.reduceat(length(points-self.center[ring]), starts)
        self.along = along[starts]
        self.open_strip = length(self.spoke) < .6*self.radius_m
        boundary = vertices[starts[:, None]+np.arange(6)*sizes[:, None]//6]
        self.original = tree["vertices"][boundary]
        step_m = length(np.diff(self.center, axis=0))
        distance_m = np.r_[0., np.cumsum(step_m)]
        self.distance_m = distance_m-distance_m[roots[self.owner]]
        self.total_m = self.distance_m[ends]
        self.step_m = np.r_[step_m, 0.]
        self.step_m[ends] = 0.


def nodes(feet, paths):
    """A search for the nearest leaf foot, and how far every station is from one."""
    search = KDTree(len(feet))
    for i, point in enumerate(feet):
        search.insert(point, i)
    search.balance()
    gaps_m = np.fromiter((search.find(point)[2] for point in paths.center), float, len(paths.center))
    return search, gaps_m


def round_corners(paths, center, axis, left, fraction, gap_m, detailed):
    """Cut a quadratic across free elbows, retaining the two approach directions."""
    length_m = paths.step_m[left]
    corner = left+(fraction > .5)
    reach_m = np.minimum(.48*np.minimum(paths.step_m[corner-1], paths.step_m[corner]),
                         np.minimum(.013, gap_m[corner]-.002))
    offset_m = (fraction-(corner-left))*length_m
    selected = np.flatnonzero(detailed[corner] & (np.abs(offset_m) < reach_m))
    station = corner[selected]
    incoming = unit(paths.center[station]-paths.center[station-1])
    outgoing = unit(paths.center[station+1]-paths.center[station])
    turn = length(outgoing-incoming) > .36
    rows = selected[turn]
    t = .5*(1+offset_m[rows]/reach_m[rows])[:, None]
    start, end = incoming[turn], outgoing[turn]
    rounded = paths.center[corner[rows]]+reach_m[rows, None]*(end*t*t-start*(1-t)**2)
    center[rows] = rounded
    axis[rows] = unit((1-t)*start+t*end)
    print("TWIG eased elbows", np.unique(corner[rows]).size, flush=True)


def swell_nodes(center, spokes, radius_m, visible, search, directions):
    """Add an asymmetric shoulder on the petiole side over a few millimetres."""
    rows = np.flatnonzero(visible)
    nearest = [search.find(point) for point in center[rows]]
    gap_m = np.array([hit[2] for hit in nearest])
    outward = directions[[hit[1] for hit in nearest]]
    side = (spokes[rows]*outward[:, None]).sum(2)
    swell = NODE_SWELL*np.exp(-(gap_m/NODE_WIDTH_M)**2)
    spokes[rows] *= (1+swell[:, None]*(.9+.32*side))[..., None]
    print("TWIG node rows above 0.4 mm", (swell*radius_m[rows] > .0004).sum(), flush=True)


def profile(paths):
    """Direction and radius at every station."""
    # A cubic Hermite span follows the two incident directions at each node.
    centers = paths.center
    direction = unit(np.diff(centers, axis=0))
    before = np.vstack((direction[:1], direction))
    after = np.vstack((direction, direction[-1:]))
    before[paths.roots] = after[paths.roots]
    after[paths.ends] = before[paths.ends]
    tangent = unit(before+after)
    fraction = paths.distance_m/paths.total_m[paths.owner]
    radius_m = paths.radius_m.copy()
    radius_m *= np.where(paths.open_strip, OPEN_STRIP, 1.03)
    radius_m *= 1-THINNER_TO_TIP*fraction**3
    radius_m = np.maximum(radius_m, THINNEST_M)
    return tangent, radius_m


def sweep(paths, tangent, radius_m, node_gap_m, views, joint, search, directions):
    """The skin of all shoots: first section of every station, station of every section, six points per section, V per section."""
    # Long spans get extra sections. Leave the last section for the bud.
    steps = np.clip(np.ceil(paths.step_m/SPAN_M).astype(int), 1, 4)
    detailed = close_view(paths.center, views)
    steps[detailed] = np.maximum(1, np.ceil(paths.step_m[detailed]/DETAILED_SPAN_M).astype(int))
    steps[joint[0]] = 4
    index = np.repeat(np.arange(len(steps)), steps)
    station = np.cumsum(steps)-steps
    fraction = (np.arange(len(index))-station[index])/steps[index]
    left = np.minimum(index, len(steps)-2)
    fraction[index != left] = 1
    shoulder = twig_joints.shoulder_sections(station, fraction, paths, joint)
    offset = fraction*(1-fraction)
    center = interpolate(paths.center, left, fraction)
    axis = unit(interpolate(tangent, left, fraction))
    radial = unit(interpolate(unit(paths.spoke), left, fraction))
    across = unit(np.cross(axis, radial))
    radial = np.cross(across, axis)
    direction = unit(paths.center[left+1]-paths.center[left])
    bow = ((tangent[left]-direction)*(1-fraction[:, None])-
           (tangent[left+1]-direction)*fraction[:, None])
    radius = interpolate(radius_m, left, fraction)
    twig_joints.flare(radius, shoulder, joint)
    phase = np.sin(2.17*paths.owner[index]+paths.distance_m[index]*77)
    bend = bow*paths.step_m[left, None]+across*(phase*radius*BEND)[:, None]
    room_m = np.clip(node_gap_m[index]-.003, 0., .015)
    # A foot on this span is at most half a span plus its offset from
    # one endpoint. The V-shaped shoots have up to 1.17 mm of offset.
    nearby = np.minimum(node_gap_m[left], node_gap_m[left+1]) < .5*paths.step_m[left]+.002
    allowance_m = np.minimum(LARGEST_BEND_M, .22*room_m)
    protected = paths.open_strip[left] & nearby
    allowance_m[protected] = np.minimum(allowance_m[protected], BEND_AT_LEAF_M)
    scale = np.minimum(offset, allowance_m/np.maximum(length(bend), 1e-10))
    center += bend*scale[:, None]
    round_corners(paths, center, axis, left, fraction, node_gap_m, detailed)
    across = unit(np.cross(axis, radial))
    radial = np.cross(across, axis)
    angle = np.arange(6)*np.pi/3
    spokes = radial[:, None]*np.cos(angle)[None, :, None]+across[:, None]*np.sin(angle)[None, :, None]
    visible = detailed[index] & ~np.isin(index, paths.roots)
    swell_nodes(center, spokes, radius, visible, search, directions)
    points = (center[:, None]+spokes*radius[:, None, None]).astype(np.float32)
    along = interpolate(paths.along, left, fraction)
    return station, index, points, along


def bands(rows):
    """Triangles between sections and the ones after them."""
    side = np.arange(6)
    pair = np.stack((side, (side+1) % 6), 1)
    strip = np.c_[pair, pair+6][:, [0, 1, 3, 0, 3, 2]].reshape(12, 3)
    return (rows[:, None, None]*6+strip).reshape(-1, 3).astype(np.int32)


def clear_skin(paths, station, index, points, blades):
    """Pin only the boundaries of rejected spans, then check the transitions."""
    rows = np.flatnonzero(np.diff(paths.owner[index]) == 0)
    active = np.ones(len(paths.center), bool)
    active[paths.ends] = False
    pending = rows
    while len(pending):
        triangles = bands(pending)
        vertices, faces = packed(points.reshape(-1, 3), triangles)
        hits = intersections(vertices, faces, blades)[0]
        blocked = np.unique(index[pending[hits//12]])
        if not len(blocked):
            break
        active[blocked] = False
        locked = np.union1d(blocked, blocked+1)
        points[station[locked]] = paths.original[locked]
        changed = np.union1d(blocked-1, blocked+1)
        pending = rows[active[index[rows]] & np.isin(index[rows], changed)]
    return active, rows[active[index[rows]]]


def shoot_arrays(tree, paths, active, points, on_bud, faces, source_ring, along, wrap, collar_normals):
    """The new skin as plain arrays: which vendor faces it replaces, which one gives each new face its bark, and which points are of a bud."""
    triangles = points[faces]
    nonzero = length(np.cross(triangles[:, 1]-triangles[:, 0], triangles[:, 2]-triangles[:, 0])) > 1e-12
    faces, source_ring, wrap = faces[nonzero], source_ring[nonzero], wrap[nonzero]
    vertex = np.arange(len(points), dtype=np.int32)+len(tree["vertices"])
    normals = np.zeros(points.shape, tree["normals"].dtype)
    rows, directions = collar_normals
    normals[rows[..., None]*6+np.arange(6)] = directions
    return {"replaced": paths.chosen[active[paths.face_line]], "points": points, "normals": normals, "vertex": vertex, "bud": on_bud.astype(np.float32),
            "along": along, "faces": faces, "wrap": wrap, "source": paths.source[source_ring]}


def grow(tree, chosen, blades, feet, directions, views, clustered_end_buds):
    """New shoots as arrays, without changing the tree. chosen: faces of the vendor's (thin_shoots). blades: BVH tree of the
    leaves. feet, directions: where leaves sit on the twigs, and which way they leave."""
    paths = ShootPaths(tree, chosen)
    search, gaps = nodes(feet, paths)
    tangent, radius_m = profile(paths)
    joint = twig_joints.collars(tree, paths, tangent, radius_m)
    station, index, points, along = sweep(paths, tangent, radius_m, gaps, views, joint, search, directions)
    active, rows = clear_skin(paths, station, index, points, blades)
    collar_normals = twig_joints.blend_normals(paths, station, active, points, joint)
    print("TWIG clear collars", active[joint[0]].sum(), "of", len(paths.roots), flush=True)
    extra, caps, terminal, tip_v = twig_tips.buds(paths, station, points, tangent, radius_m, blades, bands, views if clustered_end_buds else None)
    skin = bands(rows)
    faces = np.vstack((skin, caps))
    source = np.r_[np.repeat(index[rows], 12), terminal]
    print("TWIG spans", active.sum(), "of", len(paths.lines), "buds including lateral", len(terminal)//30, "faces", len(faces), flush=True)
    wrap = (skin % 6).astype(np.float32)/6
    wrap[(wrap == 0) & (wrap.max(1)[:, None] > .8)] = 1
    sides = np.arange(6, dtype=np.float32)/6
    tip_wrap = np.c_[sides, sides+1/6, sides+1/12]
    cap_wrap = np.tile(np.vstack((wrap[:12], wrap[:12], tip_wrap)), (len(terminal)//30, 1))
    skin_points = points.reshape(-1, 3)
    shoots = shoot_arrays(tree, paths, active, np.vstack((skin_points, extra)), np.arange(len(skin_points)+len(extra)) >= len(skin_points), faces, source,
                          np.r_[np.repeat(along, 6), tip_v], np.vstack((wrap, cap_wrap)), collar_normals)
    return shoots
