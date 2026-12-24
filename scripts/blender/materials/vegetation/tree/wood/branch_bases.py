"""Branches that Maxtree pushes into their parent instead of welding them: where each starts, how thick the wood is that carries it,
and how the parent's bark runs up onto it."""
import numpy as np
from mathutils.bvhtree import BVHTree

from materials.vegetation.tree.bark.scan_facts import wood_pixels_per_m
from materials.vegetation.tree.mesh_objects import packed
from materials.vegetation.tree.twigs.twig_sections import cross_sections
from materials.vegetation.tree.wood.picture_fitting import picture_size_px, smoothstep, tangent_frame, unit

LARGE_BRANCH_GIRTH_M = .16
SEEN_BRANCH_GIRTH_M = .08               # a thinner one shows no joint of its own
CARRIED_GIRTH = 0, .32                  # over this distance, in girths of the branch, it loses the girth of its parent


def ringed_branches(tree, density):
    """Stem faces of branches built as Maxtree builds them: whole turns in ordered rings from an insertion to a tip.
    A tree modelled as one connected skin has none, and then needs no inserted joints."""
    stems = np.char.startswith(tree["parts"], "Trunk")[tree["slot"]]
    return stems & (density[:, 3] == 1) & (density[:, 2] == 0)


def branch_bases(tree, attached):
    """Group Maxtree's ordered rings from each insertion to its tip. A new branch begins with a new connected piece, and inside a piece where V
    starts again at 0. Returns the centre of each base, and a face there; per point its branch and the distance from the base; and the points of
    each face."""
    vertices, corners, along, starts, pieces, _ = cross_sections(tree["triangles"][attached], tree["uv"][attached, :, 1])
    first = np.unique(corners, return_index=True)[1]
    sizes = np.diff(np.r_[starts, len(vertices)])
    roots = np.union1d(pieces, np.flatnonzero(along[starts] == 0))
    ring = np.repeat(np.arange(len(starts)), sizes)
    branch = np.searchsorted(roots, ring, side="right")-1
    center = np.add.reduceat(tree["vertices"][vertices], starts, axis=0)/sizes[:, None]
    distance_m = np.r_[0., np.cumsum(np.linalg.norm(np.diff(center, axis=0), axis=1))]
    offset_m = distance_m[ring]-distance_m[roots[branch]]
    return center[roots], branch, offset_m, first[starts[roots]]//3, corners


def supporting_girth(tree, density, thick, attached, girth_m, centers, base_m):
    """Look for the nearest larger wood surface within reach of a branch base."""
    parent_m = np.zeros(len(centers))
    # Separate size classes keep a shoot from finding itself. All thick faces are potential hosts.
    upper_m = np.inf
    for lower_m in (LARGE_BRANCH_GIRTH_M, .08, .038, .018, 0.):
        children = np.flatnonzero((base_m > lower_m) & (base_m <= upper_m))
        if len(children):
            hosts = thick | (attached & (density[:, 4] > upper_m))
            points, faces = packed(tree["vertices"], tree["triangles"][hosts])
            surface = BVHTree.FromPolygons(points, faces, all_triangles=True)
            host_m = girth_m[hosts].mean(1)
            for i in children:
                hit, normal, face, gap_m = surface.find_nearest(centers[i], base_m[i]*1.5)
                if face is None:
                    continue
                if gap_m <= base_m[i]*.32 or np.dot(normal, centers[i]-np.asarray(hit)) < 0:
                    parent_m[i] = min(host_m[face], 5*base_m[i])
        upper_m = lower_m
    return parent_m


def inherit_bark(tree, density, thick, girth_m):
    """Carry the parent girth onto the first rings. It fades along the shoot."""
    stems = np.char.startswith(tree["parts"], "Trunk")[tree["slot"]]
    attached = stems & ~thick
    if not attached.any():
        return
    centers, branch, distance_m, source, corners = branch_bases(tree, attached)
    base_m = density[attached, 4][source]
    parent_m = supporting_girth(tree, density, thick, attached, girth_m, centers, base_m)
    weight = 1-smoothstep(distance_m/base_m[branch], *CARRIED_GIRTH)
    own_m = girth_m[attached]
    inherited_m = parent_m[branch][corners]
    girth_m[attached] = own_m+weight[corners]*np.maximum(0, inherited_m-own_m)
    print("BARK insertions", int(np.sum(parent_m > base_m)), "of", len(base_m), flush=True)


def begins_at_insertion(tree, chosen):
    """The chosen faces whose branch begins at V = 0, where Maxtree pushes it into its parent. A piece that begins elsewhere is a cut of a limb and
    shows no joint of its own."""
    if not chosen.any():
        return chosen
    _, branch, distance_m, source, corners = branch_bases(tree, chosen)
    corner = np.flatnonzero(distance_m[corners] == 0)
    furthest = np.zeros(len(source))
    np.maximum.at(furthest, branch[corners.ravel()[corner]], abs(tree["uv"][chosen, :, 1].ravel()[corner]))
    result = chosen.copy()
    result[np.flatnonzero(chosen)] = furthest[branch[corners[:, 0]]] == 0
    return result


def separate_bases(tree, density, thick, no_branch, look):
    """Keep the ordered Maxtree rings of branches large enough to show a distinct insertion, and choose those with real relief.
    A trunk or a swelling can be such a tube too, but leaves no other wood: no_branch."""
    separate = begins_at_insertion(tree, ringed_branches(tree, density) & (density[:, 4] > SEEN_BRANCH_GIRTH_M) & ~no_branch)
    if not separate.any():
        none = np.zeros(0, int)
        return none, np.zeros((0, 3)), none, np.zeros(0), np.zeros(0), np.zeros(0), np.zeros(0, bool)
    vertices = np.unique(tree["triangles"][separate])
    centers, branch, distance_m, source, _ = branch_bases(tree, separate)
    size_m = density[separate, 4][source]
    roots = np.flatnonzero(distance_m == 0)
    points = tree["vertices"][vertices]
    radius_m = np.linalg.norm(points[roots]-centers[branch[roots]], axis=1)
    radius_m = np.bincount(branch[roots], radius_m)/np.bincount(branch[roots])
    # Whole branches only, never part of a tube. Adaptive subdivision gives a distant one few faces.
    # Smooth wood has no ridges to raise, and some species never crack.
    raised = (size_m > np.pi*look["smooth_below_diameter_m"]) & (look["ridged_above_diameter_m"] is not None)
    print("BARK separate branches with relief", int(raised.sum()), "of", len(raised), flush=True)
    return vertices, centers, branch, distance_m, size_m, radius_m, (raised | thick[separate][source])[branch]


def inserted_bark(tree, thick, shift, wrap, girth_m, look):
    """Continue the host face across separate branches. Measure the band from the surface exit."""
    vertices, centers, branch, distance_m, size_m, radius_m, relief = tree.pop("bark-bases")
    if not len(vertices):
        return vertices, np.zeros((0, 3)), np.zeros((0, 3)), relief, [], thick | np.isin(tree["triangles"][:, 0], tree["bark-swellings"])
    points = tree["vertices"][vertices]
    starts = np.r_[0, np.flatnonzero(np.diff(branch))+1, len(branch)]
    joint = np.zeros((len(vertices), 3), np.float32)
    turn = np.zeros_like(joint)
    contacts = []
    size_px = picture_size_px(look)
    larger = size_m > LARGE_BRANCH_GIRTH_M
    host_relief = thick | np.isin(tree["triangles"][:, 0], np.r_[tree["bark-swellings"], vertices[relief]])
    host_density = np.zeros(len(thick), np.float32)
    host_density[host_relief] = tree["bark-scale"]
    for large in (True, False):
        if not np.any(larger == large):
            continue
        hosts = thick.copy()
        if not large:
            parent_vertices = vertices[larger[branch]]
            hosts |= np.isin(tree["triangles"][:, 0], parent_vertices)
        if relief.any():
            hosts[np.isin(tree["triangles"][:, 0], vertices[relief & (larger[branch] == large)])] = False
        host_faces = np.flatnonzero(hosts)
        positions, faces = packed(tree["vertices"], tree["triangles"][hosts])
        surface = BVHTree.FromPolygons(positions, faces, all_triangles=True)
        for i in np.flatnonzero(larger == large):
            section = slice(starts[i], starts[i+1])
            rings = points[section]
            base_radius_m = radius_m[i]
            along_m = distance_m[section]
            station_m = min(along_m.max(), 4*base_radius_m)
            axis = unit(rings[along_m == along_m[np.argmin(abs(along_m-station_m))]].mean(0)-centers[i])
            hit, _, face, _ = surface.find_nearest(centers[i], 5*base_radius_m)
            if face is None:
                continue
            # Find the exposed ring even when the root starts deep inside a limb.
            exit_hit = surface.ray_cast(centers[i], axis, 6*base_radius_m)
            if exit_hit[2] is not None and np.dot(axis, exit_hit[1]) > 0:
                hit, _, face, _ = exit_hit
            index = host_faces[face]
            triangle = positions[faces[face]]
            coords = tree["uv"][index]
            across, along, _ = tangent_frame(triangle[None], coords[None])
            origin = np.asarray(hit)
            offset_m = rings-origin
            weights = np.linalg.lstsq((triangle[1:]-triangle[0]).T, origin-triangle[0], rcond=None)[0]
            anchor = coords[0]+weights@(coords[1:]-coords[0])
            scale = host_density[index] or wood_pixels_per_m(girth_m[index].mean(), girth_m.max(), look)
            # Open the tangent plane along the outgoing branch as the bark rounds the collar.
            normal_m = offset_m@unit(np.cross(across[0], along[0]))
            frame = np.stack((across[0], along[0])).T
            plane_m = offset_m@frame
            sweep = unit(axis@frame)
            plane_m += np.maximum(0, normal_m[:, None])*sweep*.65
            from_exit_m = along_m-np.dot(origin-centers[i], axis)
            # Rotate toward the closest signed V axis as the child leaves the host.
            angle = (np.arctan2(sweep[0], sweep[1])+np.pi/2) % np.pi-np.pi/2
            angle *= smoothstep(from_exit_m/base_radius_m, .05, 2.5)
            x, y = plane_m.T
            plane_m = np.column_stack((x*np.cos(angle)-y*np.sin(angle),
                                       x*np.sin(angle)+y*np.cos(angle)))
            joint[section, :2] = anchor+plane_m*scale/size_px
            joint[section, 2] = 1-smoothstep(from_exit_m/base_radius_m, .3, 2.7)
            turn[section, 0] = wrap[index, 0]+(joint[section, 0]-coords[0, 0])/shift[index]
            turn[section, 1] = shift[index]
            turn[section, 2] = tree["slot"][index]
            if thick[index]:
                contacts.append((origin, axis, base_radius_m))
    print("BARK surface transfers", int(np.sum(joint[starts[:-1], 2] > 0)), "of", len(size_m), flush=True)
    return vertices, joint, turn, relief, contacts, host_relief
