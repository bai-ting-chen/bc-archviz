"""The cone where water gathers before it falls (references/materials/water/water-edge-drips.md §4.4).

- Vertical axis through the detachment point: once water leaves the surface only gravity moves it, so
  the cone and the stream below share one plumb line. A cone that travels sideways reads as an S-bend.
- Concave flank from the wetted top to the stream's neck: r = neck + (top - neck)(1 - d/H)^p. A slowly fed
  hanging cone is quasi-static (Young-Laplace with gravity); the free-fall thinning law r ~ v^-1/2 would
  narrow it within millimetres into a disc on a stem.
- Each flank column starts at a lifted contact point on the roof and narrows toward the circular neck.
  The collar follows the roof. Where the cone cuts across a face it has a flat, full-water back.
- The neck equals the stream's thread (neck_radius_m), so the stream below continues at the cone's width.
"""
import numpy as np

from materials.water import surface_contact

SIDES = 24
RING_SPACING_M = 0.0008
REGION_TOP_SCALE = {'tip': 1.0, 'belly': 0.65, 'bottom': 0.3}  # less water reaches belly and bottom sites
COLLAR_SHARE = 0.37            # top share of the cone height that clings to the surface (no lumps there)
BACK_FLOOR_M = 0.0003          # a cone's back lies this far off the surface
_UP = (0, 0, 1)


def _upward_hits(points, projector, reach_m, normals=None):
    """Return first roof heights above world-space points, with infinity at the open edge."""
    heights_m = np.full(len(points), np.inf)
    for index, point in enumerate((points - projector.origin).tolist()):
        location, normal, face, _ = projector.tree.ray_cast(point, _UP, reach_m)
        if location is not None:
            heights_m[index] = location.z + projector.origin[2]
            if normals is not None:
                normals[index] = np.asarray(normal) * projector.face_signs[face]
    return heights_m


def _contact_footprint(circle_points, projector, height_m, radius_m):
    """Find the underside vertically and the exposed face by proximity beyond the edge."""
    starts = circle_points.copy()
    starts[:, 2] -= min(radius_m, height_m / 2)
    hits, normals, _ = projector.nearest(circle_points)
    on_top = normals[:, 2] > 0
    if np.any(on_top):
        hits[on_top], normals[on_top], _ = projector.nearest(starts[on_top])
    ray_normals = np.zeros_like(normals)
    heights_m = _upward_hits(starts, projector, height_m, ray_normals)
    overhung = np.isfinite(heights_m) & (ray_normals[:, 2] < 0)
    hits[overhung, :2] = starts[overhung, :2]
    hits[overhung, 2] = heights_m[overhung]
    normals[overhung] = ray_normals[overhung]
    footprint = hits + normals * surface_contact.LIFT_M
    # Near a curved silhouette, the normal lift can put the point under a much higher part of the
    # same face. Follow that face toward its exposed edge until the lifted point clears it.
    for _ in range(24):
        heights_m = _upward_hits(footprint, projector, height_m, ray_normals)
        recessed = np.isfinite(heights_m) & (heights_m > footprint[:, 2] + 3 * surface_contact.LIFT_M)
        if not np.any(recessed):
            break
        footprint[recessed, 2] = heights_m[recessed]
        footprint[recessed] += ray_normals[recessed] * surface_contact.LIFT_M
    return footprint


def _follow_collar(rings, projector, height_m):
    """Keep each collar column below its contact height as the flank narrows."""
    flank = rings[1:-1]
    collar_depth_m = COLLAR_SHARE * height_m
    depths_m = rings[0, :, 2] - flank[..., 2]
    near_collar = depths_m < 2 * collar_depth_m
    points = flank[near_collar]
    footprint = np.broadcast_to(rings[0], flank.shape)[near_collar]
    maximum_z = footprint[:, 2] + 3 * surface_contact.LIFT_M
    maximum_z += np.maximum(depths_m[near_collar] - collar_depth_m, 0)
    heights_m = _upward_hits(points, projector, height_m)
    excess = np.isfinite(heights_m) & (heights_m > maximum_z)
    if np.any(excess):
        # Shorten the horizontal move where narrowing would pass below higher roof.
        start_xy = footprint[excess, :2]
        direction_xy = points[excess, :2] - start_xy
        candidates = points[excess].copy()
        near = np.zeros(len(candidates))
        far = np.ones(len(candidates))
        for _ in range(8):
            fraction = (near + far) / 2
            candidates[:, :2] = start_xy + direction_xy * fraction[:, None]
            heights_m = _upward_hits(candidates, projector, height_m)
            blocked = np.isfinite(heights_m) & (heights_m > maximum_z[excess])
            far[blocked] = fraction[blocked]
            near[~blocked] = fraction[~blocked]
        points[excess, :2] = start_xy + direction_xy * np.maximum(near - .02, 0)[:, None]
    flank[near_collar] = points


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
    """Reference rings (n, SIDES, 3) and their profile for surface settling."""
    top_radius_m, height_m = cone_size(site, params, rng)
    neck_m = neck_radius_m(site, params)
    depths_m = np.linspace(0, height_m, max(2, int(height_m / RING_SPACING_M) + 1))
    radii_m = neck_m + (top_radius_m - neck_m) * (1 - depths_m / height_m) ** params.cone_flank_power
    centres = np.repeat(np.asarray(site.point, dtype=float)[None], len(depths_m), axis=0)
    centres[:, 2] -= depths_m
    rings = np.stack([circle(centre, radius_m) for centre, radius_m in zip(centres, radii_m)])
    return rings, dict(top_radius_m=top_radius_m, height_m=height_m, neck_centre=centres[-1],
                       collar_depth_m=COLLAR_SHARE * height_m,
                       profile=(rings, height_m, top_radius_m, params.cone_flank_power))


def settle_on_surface(rings, projector, cone_profile=None):
    """Lay a supplied cone profile on its footprint and clear the rings from the solid."""
    if cone_profile is None:
        moved, _ = surface_contact.keep_outside(rings.reshape(-1, 3), projector, floor_m=BACK_FLOOR_M)
        return moved.reshape(rings.shape)
    reference, height_m, radius_m, power = cone_profile
    footprint = _contact_footprint(reference[0], projector, height_m, radius_m)
    progress = (reference[0, 0, 2] - reference[:, 0, 2]) / (reference[0, 0, 2] - reference[-1, 0, 2])
    shaped = np.array(rings)
    weights = (1 - progress)[:, None, None] ** [power, power, 1]
    shaped[:len(reference)] += weights * (footprint - reference[0])
    moved, _ = surface_contact.keep_outside(shaped[1:].reshape(-1, 3), projector, floor_m=BACK_FLOOR_M)
    shaped[1:] = moved.reshape(shaped[1:].shape)
    _follow_collar(shaped[:len(reference)], projector, height_m)
    return shaped
