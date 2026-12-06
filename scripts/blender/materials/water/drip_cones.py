"""The cone where water gathers before it falls (references/materials/water/water-edge-drips.md §4.4).

- Wetted back: water spreads from the drip point over the surface by the contact radius, measured along the
  surface (surface_walk), so it wraps an arris with points on it. The cone's back is that patch of the roof
  itself, lifted: it follows every face under it, so the cone is glued to the roof and no face of it cuts
  into the roof. It does not climb onto upward faces.
- Vertical axis through the detachment point: once water leaves the surface only gravity moves it, so
  the cone and the thread below share one plumb line. A cone that travels sideways reads as an S-bend.
- Flank: the solved thread's own profile (slender_jet) from the contact down; the cone is its top
  `cone_height_in_contact_radii` contact radii. The collar leaves the surface along its tangent planes;
  below it, where the cone meets a face, it rests against it with a flat back.
"""
import numpy as np
from mathutils.bvhtree import BVHTree

from materials.water import surface_contact

SIDES = 32
CAP_RING_SPACING_M = 0.0008    # rings of the wetted disc
COLLAR_SHARE = 0.37            # top share of the cone height that clings to the surface
BACK_FLOOR_M = 0.0003          # water below the collar keeps this far off the surface
UPWARD_NORMAL_Z = 0.5          # water hanging under a roof does not wet faces turned up more than this
CHORD_PASSES = 3               # rounds of raising the wetted back where its faces dip toward the surface
FLANK_PASSES = 8               # and the flank, which meets a tight curve at a steeper angle
FLANK_BLEND_POWER = 2.0        # how fast the flank leaves the contact line's offset and height
NEAR_SURFACE_M = 0.005         # flank and thread rings this close to the surface get their faces cleared
MAX_FACE_RAISE_M = 0.002       # limit local repairs on a cone wedged against the solid


def circle(centre, radius_m):
    """Horizontal ring of SIDES vertices."""
    angles = np.arange(SIDES) * 2 * np.pi / SIDES
    return centre + radius_m * np.c_[np.cos(angles), np.sin(angles), np.zeros(SIDES)]


def cone_rings(site_point, contact_radius_m, depths_m, radii_m, cone_height_m, axis_point=None):
    """Reference rings (n, SIDES, 3) for a thread hanging at site_point: a flat wetted disc about the site
    (rings of growing radius, the cap), then one ring per profile depth (depths_m below the contact, radii_m)
    on the thread's plumb axis through axis_point (default the site). Returns the rings and their info;
    hang_cone lays the cone part of them on the surface."""
    cap_shares = np.linspace(0, 1, max(3, int(np.ceil(contact_radius_m / CAP_RING_SPACING_M))) + 1)[:-1]
    radii_m = np.r_[cap_shares * contact_radius_m, radii_m]
    depths_m = np.r_[np.zeros(len(cap_shares)), depths_m]
    centres = np.repeat(np.asarray(site_point, dtype=float)[None], len(depths_m), axis=0)
    if axis_point is not None:
        centres[len(cap_shares):, :2] = np.asarray(axis_point, dtype=float)[:2]
    centres[:, 2] -= depths_m
    rings = np.stack([circle(centre, radius_m) for centre, radius_m in zip(centres, radii_m)])
    cone_end = len(cap_shares) + int(np.searchsorted(depths_m[len(cap_shares):], cone_height_m, side='right'))
    return rings, dict(reference=rings[:cone_end], cap_rings=len(cap_shares), top_radius_m=contact_radius_m,
                       height_m=cone_height_m, neck_centre=centres[cone_end - 1],
                       collar_depth_m=COLLAR_SHARE * cone_height_m)


def settle_on_surface(rings, projector):
    """Clear rings from the solid, each vertex on its own (a stream, a split rope's second strand)."""
    moved, _ = surface_contact.keep_outside(rings.reshape(-1, 3), projector, floor_m=BACK_FLOOR_M)
    return moved.reshape(rings.shape)


def _wetted_back(walker, site_point, top_radius_m, shares):
    """Cap rings on the surface (len(shares), SIDES, 3), lifted, and the outward normal at each contact point.

    Every column walks top_radius_m over the surface from the drip point; it stops at an upward face
    (water hangs under the roof, it does not climb onto its top)."""
    blocked = walker.normals[:, 2] > UPWARD_NORMAL_Z
    cap = np.empty((len(shares), SIDES, 3))
    lift_directions = np.empty((len(shares), SIDES, 3))
    for column, pick in enumerate(walker.start_directions(site_point, SIDES)):
        path, segment_lifts = walker.walk_column(site_point, pick, top_radius_m, blocked)
        reach_m = np.linalg.norm(np.diff(path, axis=0), axis=1).sum()
        points, lifts = walker.along_path(path, segment_lifts, shares * reach_m)
        cap[:, column] = points + lifts * surface_contact.LIFT_M
        lift_directions[:, column] = lifts / np.maximum(np.linalg.norm(lifts, axis=1), 1e-30)[:, None]
    clear_faces(cap, lift_directions, walker.projector, triangles=False)
    return cap, lift_directions[-1]


def clear_faces(rings, directions, projector, triangles=True, passes=CHORD_PASSES):
    """Raise ring vertices (along their own directions) where a face between them dips closer to the surface
    than the lift: a straight face across a convex crease or a tight curve cuts below the surface its corners
    sit on. Samples each quad's edges and centre, and with `triangles` its diagonal (tubes are split into
    triangles along it) and both triangles' centres. The wetted back keeps to the quad samples: lifting it
    for every triangle raises it up to 0.4 mm off a crease."""
    raised_m = np.zeros(rings.shape[:2])
    for _ in range(passes):
        following = np.roll(rings, -1, axis=1)
        corners = (rings[:-1], following[:-1], following[1:], rings[1:])     # one quad's corners, in face order
        groups = [(rings + following) / 2,                                    # along each ring
                  (rings[:-1] + rings[1:]) / 2,                               # down each column
                  sum(corners) / 4]                                           # the quad's centre
        if triangles:
            groups += [(corners[0] + corners[2]) / 2,                         # the quad's diagonal
                       (corners[0] + corners[1] + corners[2]) / 3,            # its two triangles
                       (corners[0] + corners[2] + corners[3]) / 3]
        samples = np.concatenate([group.reshape(-1, 3) for group in groups])
        hits, normals, distances_m = projector.nearest(samples)
        # Near an arris the closest point lies on the edge, so a point outside can sit behind the found
        # face's plane: those few are tested for inside directly.
        signed_m = distances_m.copy()
        behind = np.flatnonzero(np.sum((samples - hits) * normals, axis=1) < 0)
        signed_m[behind[projector.inside(samples[behind])]] *= -1
        deficit_m = np.maximum(surface_contact.LIFT_M - signed_m, 0)
        if not np.any(deficit_m > 1e-7):
            return
        ring_deficit, column_deficit, *quad_deficits = (part.reshape(group.shape[:2]) for part, group in zip(
            np.split(deficit_m, np.cumsum([group[..., 0].size for group in groups])[:-1]), groups))
        quad_deficit = np.maximum.reduce(quad_deficits)
        raise_m = np.maximum(ring_deficit, np.roll(ring_deficit, 1, axis=1))
        between_rings = np.maximum(column_deficit, np.maximum(quad_deficit, np.roll(quad_deficit, 1, axis=1)))
        raise_m[:-1] = np.maximum(raise_m[:-1], between_rings)
        raise_m[1:] = np.maximum(raise_m[1:], between_rings)
        raise_m = np.minimum(raise_m, MAX_FACE_RAISE_M - raised_m)
        raised_m += raise_m
        rings += raise_m[..., None] * directions


def _column_angles(cap, contact_normals, site_point, top_radius_m):
    """Order the columns like circle() (anticlockwise from +x) and give each the horizontal angle at which it
    leaves the surface: towards its contact point, pushed out along the surface normal."""
    def angles(cap_rings, normals):
        offset = cap_rings[-1, :, :2] - site_point[:2] + normals[:, :2] * top_radius_m
        return np.arctan2(offset[:, 1], offset[:, 0])

    first = angles(cap, contact_normals)
    if np.angle(np.exp(1j * np.diff(np.r_[first, first[:1]]))).sum() < 0:
        cap, contact_normals = cap[:, ::-1], contact_normals[::-1]
    leave_angles = angles(cap, contact_normals)
    circle_angles = np.arange(SIDES) * 2 * np.pi / SIDES
    misfit = [np.sum(np.angle(np.exp(1j * (np.roll(leave_angles, -shift) - circle_angles))) ** 2)
              for shift in range(SIDES)]
    shift = int(np.argmin(misfit))
    cap, contact_normals = np.roll(cap, -shift, axis=1), np.roll(contact_normals, -shift, axis=0)
    leave_angles = np.roll(leave_angles, -shift)
    leave_angles = circle_angles + np.angle(np.exp(1j * (leave_angles - circle_angles)))
    return cap, contact_normals, np.maximum.accumulate(leave_angles)


def _radius_at(ring, centre, angles):
    """A ring's radius at given angles about its centre, read off its vertices."""
    offsets = ring[:, :2] - centre[:2]
    around = np.arctan2(offsets[:, 1], offsets[:, 0])
    return np.interp(angles, around, np.linalg.norm(offsets, axis=1), period=2 * np.pi)


def _flank(rings, cone_info, contact, contact_normals, leave_angles):
    """Shape the cone's flank rings in place, from the contact line down to the cone's end: each ring keeps its
    solved radius; the contact line's offset from the axis fades as (1 - d/H)^p, and each column's angle
    turns from where it leaves the surface to its own angle. Returns the index of the first ring below the
    collar."""
    reference, cap_rings = cone_info['reference'], cone_info['cap_rings']
    top_radius_m, height_m = cone_info['top_radius_m'], cone_info['height_m']
    site_point, axis_point = reference[0].mean(axis=0), reference[cap_rings].mean(axis=0)
    circle_angles = np.arange(SIDES) * 2 * np.pi / SIDES
    top_offset = contact[:, :2] - axis_point[:2] - top_radius_m * np.c_[np.cos(leave_angles), np.sin(leave_angles)]
    collar_end = len(reference)
    for index in range(cap_rings, len(reference)):
        progress = min((site_point[2] - reference[index, 0, 2]) / height_m, 1.0)
        weight = (1 - progress) ** FLANK_BLEND_POWER
        angles = leave_angles + (circle_angles - leave_angles) * progress ** 2 * (3 - 2 * progress)
        centre = rings[index].mean(axis=0)
        radius_m = _radius_at(rings[index], centre, angles)
        rings[index, :, :2] = (centre[:2] + radius_m[:, None] * np.c_[np.cos(angles), np.sin(angles)]
                               + weight * top_offset)
        rings[index, :, 2] += (1 - progress) * (contact[:, 2] - site_point[2])
        if progress <= COLLAR_SHARE:
            # The collar stays outside the tangent plane at each column's contact point: water leaves a
            # surface along it, and near a convex edge (a nose, an arris, a sheet end) nothing outside it is solid.
            below_m = np.sum((rings[index] - contact) * contact_normals, axis=1)
            rings[index] -= np.minimum(below_m, 0)[:, None] * contact_normals
        else:
            collar_end = min(collar_end, index)
    rings[cap_rings] = contact
    return collar_end


def hang_cone(rings, walker, cone_info):
    """Lay a thread's rings (cone_rings) on the surface: the wetted back from the roof itself, the flank from
    its contact line down the solved profile. Below the collar, where the lower
    cone or the stream meets a face, it rests against it with a flat back."""
    reference, cap_rings, top_radius_m = cone_info['reference'], cone_info['cap_rings'], cone_info['top_radius_m']
    site_point = reference[0].mean(axis=0)
    shares = np.r_[np.linalg.norm(reference[:cap_rings, 0] - site_point, axis=1) / top_radius_m, 1.0]
    cap, contact_normals = _wetted_back(walker, site_point, top_radius_m, shares)
    cap, contact_normals, leave_angles = _column_angles(cap, contact_normals, site_point, top_radius_m)
    shaped = np.array(rings)
    shaped[:cap_rings] = cap[:-1]
    collar_end = _flank(shaped, cone_info, cap[-1], contact_normals, leave_angles)
    shaped[collar_end:] = settle_on_surface(shaped[collar_end:], walker.projector)
    _clear_flank(shaped, cap_rings, walker.projector)
    return shaped


def _clear_flank(shaped, cap_rings, projector):
    """clear_faces for the flank and the thread while they are near the surface, from the contact line down,
    each vertex raised along the surface's outward normal."""
    _, normals, distances_m = projector.nearest(shaped[cap_rings - 1:].reshape(-1, 3))
    near = (distances_m.reshape(-1, SIDES) < NEAR_SURFACE_M).any(axis=1)
    last = cap_rings - 1 + (len(near) - int(np.argmax(near[::-1])))
    flank = shaped[cap_rings - 1:last]
    directions = normals.reshape(-1, SIDES, 3)[:len(flank)].copy()
    directions[:2] = 0                       # the wetted back's edge and the contact line stay where they are
    clear_faces(flank, directions, projector, passes=FLANK_PASSES)
    shaped[cap_rings:last] = flank[1:]
    _clear_intersections(shaped[:last], projector)


def _clear_intersections(rings, projector):
    """Move a crossing facet's corners onto the nearest exterior face plane of the roof it crosses.

    At a convex arris this puts its seam on the offset arris. A nonplanar quad may be tessellated
    either way, so both diagonals must clear. All other vertices retain their existing clearance.
    """
    points = rings.reshape(-1, 3)
    index = np.arange(len(points)).reshape(-1, SIDES)
    following = np.roll(index, -1, axis=1)
    quads = np.stack((index[:-1], following[:-1], following[1:], index[1:]), axis=-1).reshape(-1, 4)
    triangles = quads[:, [[0, 1, 2], [0, 2, 3], [0, 1, 3], [1, 2, 3]]].reshape(-1, 3)
    original = points.copy()
    for _ in range(FLANK_PASSES):
        tree = BVHTree.FromPolygons((points - projector.origin).tolist(), triangles.tolist(), all_triangles=True)
        overlaps = tree.overlap(projector.tree)
        if not overlaps:
            return
        faces_by_quad = {}
        for triangle, face in overlaps:
            faces_by_quad.setdefault(triangle // 4, set()).add(face)
        for quad, faces in faces_by_quad.items():
            corners = quads[quad]
            best = None
            for face in sorted(faces):
                a, b, c = projector.triangles[face, 0]
                normal = np.cross(b - a, c - a)
                normal *= projector.face_signs[face] / max(np.linalg.norm(normal), 1e-30)
                lift_m = np.maximum(surface_contact.LIFT_M - (points[corners] - a) @ normal, 0)
                cost_m = lift_m.max()
                if best is None or cost_m < best[0]:
                    best = cost_m, points[corners] + lift_m[:, None] * normal
            _, moved = best
            if np.linalg.norm(moved - original[corners], axis=1).max() <= MAX_FACE_RAISE_M:
                points[corners] = moved
