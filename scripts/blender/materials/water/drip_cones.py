"""The cone where water gathers before it falls (references/materials/water/water-edge-drips.md §4.4).

- Vertical axis through the detachment point: once water leaves the surface only gravity moves it, so
  the cone and the stream below share one plumb line. A cone that travels sideways reads as an S-bend.
- Concave flank from the wetted top to the stream's neck: r = neck + (top - neck)(1 - d/H)^p. A slowly fed
  hanging cone is quasi-static (Young-Laplace with gravity); the free-fall thinning law r ~ v^-1/2 would
  narrow it within millimetres into a disc on a stem.
- Rings are horizontal circles centred on that axis. Where they cut into the surface they are pushed out
  onto it (settle_on_surface): on a face the cone becomes a half-cone with a flat back on the surface.
  The back stays full water: no clear underside on cones.
- The top ring lies on the surface (0 deg contact on a prewetted surface); the rings below blend from
  that footprint into circles within TOP_BLEND_M.
- The neck equals the stream's thread (neck_radius_m), so the stream below continues at the cone's width.
"""
import numpy as np

from materials.water import surface_contact
from materials.water.seeded_noise import smoothstep

SIDES = 24
RING_SPACING_M = 0.0008
REGION_TOP_SCALE = {'tip': 1.0, 'belly': 0.65, 'bottom': 0.3}  # less water reaches belly and bottom sites
COLLAR_SHARE = 0.37            # top share of the cone height that clings to the surface (no lumps there)
BACK_FLOOR_M = 0.0003          # a cone's back lies this far off the surface
TOP_BLEND_M = 0.002            # the top rings blend from the surface footprint into circles over this depth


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
    """Horizontal rings (n, SIDES, 3) from the contact down to the neck, before settling on the surface."""
    top_radius_m, height_m = cone_size(site, params, rng)
    neck_m = neck_radius_m(site, params)
    depths_m = np.arange(0, height_m + 1e-9, RING_SPACING_M)
    radii_m = neck_m + (top_radius_m - neck_m) * (1 - depths_m / height_m) ** params.cone_flank_power
    centres = np.repeat(np.asarray(site.point, dtype=float)[None], len(depths_m), axis=0)
    centres[:, 2] -= depths_m
    rings = np.stack([circle(centre, radius_m) for centre, radius_m in zip(centres, radii_m)])
    return rings, dict(top_radius_m=top_radius_m, height_m=height_m, neck_centre=centres[-1],
                       collar_depth_m=COLLAR_SHARE * height_m)


def settle_on_surface(rings, projector, lay_top_ring=True):
    """Blend a cone's top rings from the surface into circles, then push rings that cut into the surface
    out onto it. A second strand starts at the neck and only gets pushed out."""
    if lay_top_ring:
        depths_m = rings[0, :, 2].mean() - rings[:, :, 2].mean(axis=1)
        on_surface = 1 - smoothstep(depths_m / TOP_BLEND_M)
        blended = on_surface > 0
        hits, normals, _ = projector.nearest(rings[blended].reshape(-1, 3))
        laid = (hits + normals * surface_contact.LIFT_M).reshape(rings[blended].shape)
        rings = rings.copy()
        rings[blended] += on_surface[blended, None, None] * (laid - rings[blended])
    moved, _ = surface_contact.keep_outside(rings.reshape(-1, 3), projector, floor_m=BACK_FLOOR_M)
    return moved.reshape(rings.shape)
