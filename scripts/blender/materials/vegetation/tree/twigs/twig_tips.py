"""Buds that close the shoots: a pointed one at the tip and, for some species, two smaller ones beside it."""
import numpy as np

from materials.vegetation.leaf_blades import unit
from materials.vegetation.tree.twigs.twig_contacts import close_view, intersections

LONGEST_BUD_M = .0068


def clear_buds(trial, pattern, blades):
    """True for buds that touch no leaf."""
    faces = (np.arange(len(trial))[:, None, None]*19+pattern).reshape(-1, 3).astype(np.int32)
    hit = intersections(trial.reshape(-1, 3), faces, blades)[0]
    clear = np.ones(len(trial), bool)
    clear[hit//len(pattern)] = False
    return clear


def ovoid(base, origin, height, offset, belly, crown):
    """Three rings and an apex."""
    middle = origin[:, None]+.34*height[:, None]+belly*offset
    upper = origin[:, None]+.69*height[:, None]+crown*offset
    apex = origin+height
    return np.concatenate((base, middle, upper, apex[:, None]), axis=1).astype(np.float32)


def lateral_buds(ids, origin, axis, radial, rise_m, pattern, blades):
    """Two staggered buds on opposite sides, starting inside the stem."""
    outward = unit(radial[ids, 0])
    side = np.repeat(outward, 2, axis=0)*np.tile([[1.], [-1.]], (len(ids), 1))
    ids = np.repeat(ids, 2)
    length_m = rise_m[ids, None]
    stagger = np.tile([.14, .23], len(ids)//2)[:, None]
    base = origin[ids]+(.086*side-stagger*axis[ids])*length_m
    height = (.73*axis[ids]+.50*side)*length_m
    direction = unit(height)
    cross = unit(np.cross(direction, side))
    angle = np.arange(6)[:, None]*np.pi/3
    spokes = cross[:, None]*np.cos(angle)+np.cross(direction, cross)[:, None]*np.sin(angle)
    radius_m = .187*length_m[:, None]
    trial = ovoid(base[:, None]+.51*radius_m*spokes, base, height, radius_m*spokes, 1.12, .72)
    clear = clear_buds(trial, pattern, blades)
    return ids[clear], trial[clear]


def buds(paths, station, points, tangent, radius_m, blades, bands, cluster_views):
    """A bud on every tip. cluster_views: cameras near which a tip also gets a pair of side buds, None for a species with one end bud."""
    ends = paths.ends
    base = points[station[ends]]
    origin = paths.center[ends]
    axis = unit(tangent[ends]+.16*unit(paths.spoke[ends]))
    rise_m = np.clip(radius_m[ends]*3.85, .005, LONGEST_BUD_M)
    rise_m[paths.continued] *= .12
    side = np.arange(6)
    tip = np.c_[side+12, (side+1) % 6+12, np.full(6, 18)]
    pattern = np.vstack((bands(np.array([0, 1])), tip))
    keep = np.zeros(len(ends), bool)
    vertices = np.empty((len(ends), 13, 3), np.float32)
    radial = base-origin[:, None]
    for scale, belly, crown in ((1., 1.40, .81), (.48, .98, .60), (.09, .77, .40)):
        pending = np.flatnonzero(~keep)
        if not len(pending):
            break
        height = axis[pending]*rise_m[pending, None]*scale
        taper = np.where(paths.continued[pending], .56, 1.)[:, None, None]
        trial = ovoid(base[pending], origin[pending], height, taper*radial[pending], belly, crown)
        clear = clear_buds(trial, pattern, blades)
        keep[pending] = clear
        vertices[pending] = trial[:, 6:]
        rise_m[pending[clear]] *= scale
        print("TWIG end scale", scale, "added", clear.sum(), "blocked", (~keep).sum(), flush=True)
    indices = np.arange(keep.sum()*13).reshape(-1, 13)+len(points)*6
    numbering = np.c_[station[ends[keep], None]*6+side, indices]
    caps = numbering[:, pattern].reshape(-1, 3)
    slope = (paths.along[ends]-paths.along[ends-1])/np.maximum(paths.step_m[ends-1], 1e-6)
    end_v = paths.along[ends, None]+(slope*rise_m)[:, None]*np.array([.34]*6+[.69]*6+[1.])
    result = vertices[keep].reshape(-1, 3)
    along = end_v[keep].ravel()
    owners = ends[keep]
    print("TWIG closed shoot ends", len(owners), "of", len(ends), flush=True)
    if cluster_views:
        full = np.flatnonzero(keep & (rise_m >= .005) & close_view(origin, cluster_views))
        if len(full):
            ids, extra = lateral_buds(full, origin, axis, radial, rise_m, pattern, blades)
            start = len(points)*6+len(result)
            faces = start+pattern+19*np.arange(len(ids))[:, None, None]
            caps = np.vstack((caps, faces.reshape(-1, 3)))
            result = np.vstack((result, extra.reshape(-1, 3)))
            distance_m = ((extra-origin[ids, None])*axis[ids, None]).sum(-1)
            along = np.r_[along, (paths.along[ends[ids], None]+slope[ids, None]*distance_m).ravel()]
            owners = np.r_[owners, ends[ids]]
            print("TWIG lateral buds", len(ids), "on", len(np.unique(ids)), "tips", flush=True)
    return result, caps, np.repeat(owners, len(pattern)), along
