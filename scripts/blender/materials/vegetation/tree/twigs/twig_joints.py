"""Seat a shoot inside the supporting cylinder and flare the exposed shoulder."""
import numpy as np
from mathutils.kdtree import KDTree

from materials.vegetation.leaf_blades import unit
from materials.vegetation.tree.twigs.twig_sections import cross_sections

JOIN_RATIO = .83                        # a shoot is at most this thick against the wood it leaves
COLLAR_SCALE = 1.12                     # lip of the collar against the shaft
THINNEST_M = .00148
JOIN_TURN = .5                          # how far a shoot first follows its parent


def branch_segments(tree, paths, radii):
    """Straight pieces of all shoots and of the next size up that may carry one: start, step, both radii, and the shoot they are of."""
    larger = np.char.startswith(tree["parts"], "Trunk")[tree["slot"]]
    larger[paths.chosen] = False
    if not larger.any():
        raise ValueError("this tree has shoots and no thicker wood that carries them")
    ids, _, along, starts, _, ends = cross_sections(tree["triangles"][larger], tree["maxtree-uv"][larger, :, 1])
    sizes = np.diff(np.r_[starts, len(ids)])
    points = tree["vertices"][ids]
    centers = np.add.reduceat(points, starts, axis=0)/sizes[:, None]
    spokes = points-np.repeat(centers, sizes, axis=0)
    radius_m = np.maximum.reduceat(np.linalg.norm(spokes, axis=1), starts)
    straight = (sizes[:-1] >= 3) & (np.diff(sizes) == 0) & (np.diff(along[starts]) > 0)
    straight[ends[:-1]] = False                 # from the last section of a piece to the first of the next there is no wood
    lines = np.flatnonzero(straight)
    start = np.vstack((paths.center[paths.lines], centers[lines]))
    end = np.vstack((paths.center[paths.lines+1], centers[lines+1]))
    radii_m = np.concatenate((radii, radius_m))
    left = np.r_[paths.lines, len(radii)+lines]
    owner = np.r_[paths.owner[paths.lines], np.full(len(lines), -1)]
    return start, end-start, radii_m[left], radii_m[left+1], owner


def supports(tree, paths, radii):
    """The wood that carries every shoot, at the point nearest to its start."""
    start, step, low, high, owner = branch_segments(tree, paths, radii)
    count = np.maximum(1, np.ceil(np.linalg.norm(step, axis=1)/.014).astype(int))
    segment = np.repeat(np.arange(len(start)), count)
    fraction = (np.arange(len(segment))+.5-np.repeat(np.cumsum(count)-count, count))/count[segment]
    samples = start[segment]+step[segment]*fraction[:, None]
    search = KDTree(len(samples))
    for i, point in enumerate(samples):
        search.insert(point, int(segment[i]))
    search.balance()
    roots = paths.center[paths.roots]
    nearest = np.array([[match[1] for match in search.find_n(point, 10)] for point in roots])
    offset = roots[:, None]-start[nearest]
    line = step[nearest]
    at = np.clip((offset*line).sum(2)/np.maximum((line*line).sum(2), 1e-12), 0, 1)
    gap = np.linalg.norm(offset-line*at[..., None], axis=2)
    # Shoots can start at the same point. A sibling's own start is not
    # the supporting limb and would create a cycle in taper propagation.
    ring_index = np.r_[paths.lines, np.full(len(start)-len(paths.lines), -1)]
    sibling = (at < 1e-4) & (ring_index[nearest] == paths.roots[owner[nearest]])
    gap[sibling | (owner[nearest] == np.arange(len(roots))[:, None])] = np.inf
    pick = np.arange(len(roots)), gap.argmin(1)
    chosen = nearest[pick]
    center = start[chosen]+step[chosen]*at[pick][:, None]
    radius_m = low[chosen]+(high[chosen]-low[chosen])*at[pick]
    found = gap[pick] < radius_m*.83
    return found, center, unit(step[chosen]), radius_m, chosen, at[pick]


def collars(tree, paths, tangent, radii):
    """Set every shoot into the wood it leaves, and thin it to that. Changes paths, tangent and radii. Returns the shoots with a parent: first
    station, radius and axis of the parent, and how steeply they leave."""
    found, parent, rise, parent_m, chosen, at = supports(tree, paths, radii)
    roots = paths.roots[found]
    axis = rise[found]
    # When the parent is itself a tapered shoot, propagate its reduced
    # radius to the next fork before sizing that child's collar.
    nested = found & (chosen < len(paths.lines))
    left = paths.lines[chosen[nested]]
    continued = left[(at[nested] > .98) & (left+1 == paths.ends[paths.owner[left]])]
    paths.continued[paths.owner[continued]] = True
    limit_m = np.full(len(paths.roots), np.inf)
    while True:
        limit_m[found] = parent_m[found]*JOIN_RATIO
        radii[:] = np.minimum(radii, np.maximum(limit_m[paths.owner], THINNEST_M))
        revised = radii[left]+(radii[left+1]-radii[left])*at[nested]
        if np.all(revised >= parent_m[nested]-1e-8):
            break
        parent_m[nested] = np.minimum(parent_m[nested], revised)
    shoulder_m = parent_m[found]
    # Tuck the open end into the parent. The departing section follows the
    # parent briefly, then eases back onto the untouched first internode.
    departure = unit(paths.center[roots+1]-parent[found])
    steepness = np.linalg.norm(np.cross(axis, departure), axis=1)
    paths.center[roots] = parent[found]-axis*(.40*steepness*shoulder_m)[:, None]
    tangent[roots] = unit(departure+(JOIN_TURN*(1+steepness))[:, None]*axis)
    radii[roots] = np.minimum(.71*shoulder_m, radii[roots])
    paths.step_m[roots] = np.linalg.norm(paths.center[roots+1]-paths.center[roots], axis=1)
    return roots, shoulder_m, axis, steepness


def shoulder_sections(station, fraction, paths, joint):
    """Move three sections close to the parent, for the collar. Returns their rows."""
    roots, parent_m, _, steepness = joint
    depth = np.minimum(.29, (1+.27*steepness)*parent_m/np.maximum(paths.step_m[roots], 1e-8))
    rows = station[roots, None]+np.arange(1, 4)
    fraction[rows] = depth[:, None]*np.array([.85, 1.78, 3.12])
    return rows


def flare(radius_m, rows, joint):
    """Widen the first sections to a collar."""
    roots, parent_m = joint[:2]
    shaft_m = radius_m[rows[:, 2]]
    lip_m = np.minimum(.79*parent_m, shaft_m*COLLAR_SCALE)
    radius_m[rows] = shaft_m[:, None]+(lip_m-shaft_m)[:, None]*np.array([1., .47, 0.])
    print("TWIG collars", len(roots), "largest lip ratio", np.max(lip_m/parent_m, initial=0), flush=True)


def blend_normals(paths, station, active, points, joint):
    """Transfer the support's radial normal where the two skins emerge together."""
    roots, parent_m, axis, _ = joint
    valid = active[roots]
    rows = station[roots[valid], None]+np.arange(4)
    origin = paths.center[roots[valid], None, None]
    rise = axis[valid, None, None]
    offset = points[rows]-origin
    radial = offset-rise*(offset*rise).sum(-1, keepdims=True)
    distance = np.linalg.norm(radial, axis=-1)/parent_m[valid, None, None]
    blend = np.clip((1.68-distance)/.68, 0, 1)*np.array([1., 1., .7, .16])[None, :, None]
    outward = points[rows]-points[rows].mean(axis=2, keepdims=True)
    normals = unit(unit(outward)*(1-blend[..., None])+unit(radial)*blend[..., None])
    return rows, normals
