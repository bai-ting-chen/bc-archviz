"""The cone where water gathers before it falls (references/materials/water/water-edge-drips.md §4.4).

- Wetted back: water spreads from the drip point over the surface by the cone's top radius, measured
  along the surface (surface_walk), so it wraps an arris with points on it. The cone's back is that patch
  of the roof itself, lifted: it follows every face under it, so the cone is glued to the roof and no face
  of it cuts into the roof. It does not climb onto upward faces.
- Vertical axis through the detachment point: once water leaves the surface only gravity moves it, so
  the cone and the stream below share one plumb line. A cone that travels sideways reads as an S-bend.
- Concave flank from the contact line to the stream's neck: r = neck + (top - neck)(1 - d/H)^p. A slowly
  fed hanging cone is quasi-static (Young-Laplace with gravity); the free-fall thinning law r ~ v^-1/2
  would narrow it within millimetres into a disc on a stem. The collar leaves the surface along its
  tangent planes; below it, where the cone meets a face, it rests against it with a flat back.
- The neck equals the stream's thread (neck_radius_m), so the stream below continues at the cone's width.
"""
import numpy as np

from materials.water import surface_contact

SIDES = 24
RING_SPACING_M = 0.0008
REGION_TOP_SCALE = {'tip': 1.0, 'belly': 0.65, 'bottom': 0.3}  # less water reaches belly and bottom sites
COLLAR_SHARE = 0.37            # top share of the cone height that clings to the surface (no lumps there)
BACK_FLOOR_M = 0.0003          # water below the collar keeps this far off the surface
UPWARD_NORMAL_Z = 0.5          # water hanging under a roof does not wet faces turned up more than this
CHORD_PASSES = 3               # rounds of raising the wetted back where its faces dip toward the surface


def neck_radius_m(site, params):
    """Radius where the cone meets its stream: the rope's thread, or the forming drop's neck."""
    return site.neck_radius_m * (params.rope_thread_share if site.rope else 1.0)


def cone_size(site, params, rng):
    """Top radius and height for a site's cone."""
    low, high = params.cone_top_width_ratio
    ratio = low + (rng.uniform(low, high) - low) * REGION_TOP_SCALE[site.region]
    top_radius_m = neck_radius_m(site, params) * ratio
    height_ratio = params.cone_height_width_ratio if site.rope else params.pendant_cone_height_width_ratio
    return top_radius_m, 2 * top_radius_m * rng.uniform(*height_ratio)


def circle(centre, radius_m):
    """Horizontal ring of SIDES vertices."""
    angles = np.arange(SIDES) * 2 * np.pi / SIDES
    return centre + radius_m * np.c_[np.cos(angles), np.sin(angles), np.zeros(SIDES)]


def cone_rings(site, params, rng):
    """Reference rings (n, SIDES, 3): a flat wetted disc at the drip point (rings of growing radius, the
    cap), then the flank rings down to the neck. Returns the rings and their info; hang_cone lays them on
    the surface."""
    top_radius_m, height_m = cone_size(site, params, rng)
    neck_m = neck_radius_m(site, params)
    cap_shares = np.linspace(0, 1, max(3, int(np.ceil(top_radius_m / RING_SPACING_M))) + 1)[:-1]
    depths_m = np.linspace(0, height_m, max(2, int(height_m / RING_SPACING_M) + 1))
    radii_m = neck_m + (top_radius_m - neck_m) * (1 - depths_m / height_m) ** params.cone_flank_power
    radii_m = np.r_[cap_shares * top_radius_m, radii_m]
    depths_m = np.r_[np.zeros(len(cap_shares)), depths_m]
    centres = np.repeat(np.asarray(site.point, dtype=float)[None], len(depths_m), axis=0)
    centres[:, 2] -= depths_m
    rings = np.stack([circle(centre, radius_m) for centre, radius_m in zip(centres, radii_m)])
    return rings, dict(reference=rings, cap_rings=len(cap_shares), top_radius_m=top_radius_m, height_m=height_m,
                       flank_power=params.cone_flank_power, neck_centre=centres[-1],
                       collar_depth_m=COLLAR_SHARE * height_m)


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
    _clear_chords(cap, lift_directions, walker.projector)
    return cap, lift_directions[-1]


def _clear_chords(cap, lift_directions, projector):
    """Raise cap vertices where a face between them dips closer to the surface than the lift: a straight
    face across a convex crease or a tight curve cuts below the surface its corners sit on."""
    for _ in range(CHORD_PASSES):
        following = np.roll(cap, -1, axis=1)
        ring_edges = (cap + following) / 2
        column_edges = (cap[:-1] + cap[1:]) / 2
        centres = (cap[:-1] + following[:-1] + cap[1:] + following[1:]) / 4
        samples = np.concatenate([ring_edges.reshape(-1, 3), column_edges.reshape(-1, 3), centres.reshape(-1, 3)])
        hits, normals, distances_m = projector.nearest(samples)
        # Near an arris the closest point lies on the edge, so a point outside can sit behind the found
        # face's plane: those few are tested for inside directly.
        signed_m = distances_m.copy()
        behind = np.flatnonzero(np.sum((samples - hits) * normals, axis=1) < 0)
        signed_m[behind[projector.inside(samples[behind])]] *= -1
        deficit_m = np.maximum(surface_contact.LIFT_M - signed_m, 0)
        if not np.any(deficit_m > 1e-7):
            return
        ring_deficit, rest = np.split(deficit_m, [ring_edges[..., 0].size])
        column_deficit, centre_deficit = np.split(rest, [column_edges[..., 0].size])
        ring_deficit = ring_deficit.reshape(ring_edges.shape[:2])
        column_deficit = column_deficit.reshape(column_edges.shape[:2])
        centre_deficit = centre_deficit.reshape(centres.shape[:2])
        raise_m = np.maximum(ring_deficit, np.roll(ring_deficit, 1, axis=1))
        between_rings = np.maximum(column_deficit, np.maximum(centre_deficit, np.roll(centre_deficit, 1, axis=1)))
        raise_m[:-1] = np.maximum(raise_m[:-1], between_rings)
        raise_m[1:] = np.maximum(raise_m[1:], between_rings)
        cap += raise_m[..., None] * lift_directions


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
    """Shape the cone's flank rings in place, from the contact line down to the neck: each column's
    horizontal offset from the neck falls as (1 - d/H)^p, and its angle turns from where it leaves the
    surface to the neck vertex's own angle. Returns the index of the first ring below the collar."""
    reference, cap_rings = cone_info['reference'], cone_info['cap_rings']
    top_radius_m, height_m = cone_info['top_radius_m'], cone_info['height_m']
    site_point = reference[0].mean(axis=0)
    circle_angles = np.arange(SIDES) * 2 * np.pi / SIDES
    neck_m = np.linalg.norm(reference[-1, 0] - reference[-1].mean(axis=0))
    top_offset = contact[:, :2] - site_point[:2] - top_radius_m * np.c_[np.cos(leave_angles), np.sin(leave_angles)]
    collar_end = len(reference)
    for index in range(cap_rings, len(reference)):
        progress = (site_point[2] - reference[index, 0, 2]) / height_m
        weight = (1 - progress) ** cone_info['flank_power']
        angles = leave_angles + (circle_angles - leave_angles) * progress ** 2 * (3 - 2 * progress)
        centre = rings[index].mean(axis=0)
        reference_radius_m = np.linalg.norm(reference[index, 0] - reference[index].mean(axis=0))
        lumps = _radius_at(rings[index], centre, angles) / max(reference_radius_m, 1e-12)
        radius_m = (neck_m + (top_radius_m - neck_m) * weight) * lumps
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
    """Lay a site's first ring set (cone_rings, shaped by drip_streams) on the surface: the wetted back
    from the roof itself, the flank from its contact line to the neck. Below the collar, where the lower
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
    return shaped
