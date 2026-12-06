"""Thin trickles on the surface, from over the top down to each drip site
(references/materials/water/water-edge-drips.md §4.3).

- Each trickle follows the fall line (drip_detachment.flow_path), laid onto the actual surface, with a
  slight meander, a width that necks and pools (0.3-2x) and an occasional dry gap.
- Width: a rivulet's (trickle_width_m, more with more flow), not the drip's contact or rope, which are
  2-3x wider. Height from the contact angle, h = w/2 tan(angle/2), so it grows with the width. A fixed
  thickness on a wide trickle (261116 v39-v40, height/width 0.04) reads as a flat, faint film; v33's
  trickles, 0.12, have body.
- Cross-section is a lens, thinnest at the edges, so it meets the surface tangentially.
- Water material: full water along the crown, fading to clear towards the edges (`trickle_edge_fade_power`
  above 1 keeps full water nearer the edges: a crisper trickle, picture-only); the underside lies on the
  surface and is fully clear (surface_contact). A lens 0.5 mm high capped at THIN_WATER_SHARE water, like
  the flat wet layer, does not read at all (261116 v35 against v33's visible trickles).
- Faces wound inward, into the water, as 261116 v33's trickles were: Cycles then takes the band side as
  water and the trickle as air, and total internal reflection gives the crown and edges the glints the
  falling drops have. Wound outward (optically correct, clear underside) a trickle reads as a faint flat
  line under this light at any contact angle up to 55 deg (v40 crop tests). A look choice, not optics.
- Wet bridges: between neighbouring tip drips, a thin lens hangs along the edge from one cone shoulder to
  the next, sagging like a meniscus (the 2-D wall meniscus x/lc = acosh(2 lc/h) - sqrt(4 - h^2/lc^2)).
"""
import numpy as np

from materials.water import drip_detachment, drip_line, mesh_builders, seeded_noise, surface_contact

LENS_SIDES = 10
GAP_SHARE = 0.38          # trickles longer than GAP_MIN_LENGTH_M with one dry interruption
GAP_MIN_LENGTH_M = 0.12
CAPILLARY_LENGTH_M = 0.0027          # water: sqrt(surface tension / (density g))
BRIDGE_SHARE = 0.65                  # neighbouring tip drips joined by a wet bridge
BRIDGE_GAP_M = (0.024, 0.085)        # drips farther apart stay separate
BRIDGE_RINGS = 32
BRIDGE_LENS_M = (0.0004, 0.00015)    # half width and half height of a bridge's section
SHOULDER_DEPTH_M = 0.0016            # bridges meet the cones this far below the contact
ON_SURFACE_M = 0.002                 # a trickle starts where its path lies this close to the surface: points
                                     # beyond a narrow top all snap to one spot on its back face, and those
                                     # collapsed rings turned half of 261116's trickles inside out (v39-v40)


def trickle_width_m(site, params):
    """Mean drawn width of the trickle feeding a site: wider with more flow."""
    return float(np.interp(site.flow / (1 + site.flow), [0, 1], params.trickle_width_m)) * params.render_scale


def trickle_rings(site, detach, projector, params, rng):
    """Lens rings along one trickle and the per-vertex clearness."""
    path = drip_detachment.flow_path(detach, site.tip_point, site.point, params.roof_backrun_m)
    lengths_m = drip_line.arc_lengths(path)
    across = drip_line.along_edge(detach.tip, site.distance_m)
    seed = int(rng.integers(0, 2 ** 31))
    meander = seeded_noise.clustered_noise(lengths_m, seed, .035, .12)
    meander -= np.linspace(meander[0], meander[-1], len(meander))
    path = path + (meander * params.trickle_meander_m * rng.uniform(.7, 1.5))[:, None] * across
    path, normals, off_surface_m = projector.nearest(path)
    first = np.argmax(off_surface_m < ON_SURFACE_M)           # the back-run can start beyond a narrow top
    path, normals, lengths_m = path[first:], normals[first:], lengths_m[first:]
    across_frame = across - normals * (normals @ across)[:, None]
    across_frame /= np.linalg.norm(across_frame, axis=1, keepdims=True)
    variation = np.exp(-.15 + .68 * seeded_noise.clustered_noise(lengths_m, seed + 1, .035, .12))
    variation += .35 * np.exp(-((lengths_m - rng.uniform(0, lengths_m[-1])) / .018) ** 2)
    width_m = trickle_width_m(site, params) * np.clip(variation, *params.trickle_width_factors)
    thickness_m = width_m / 2 * np.tan(np.radians(params.trickle_contact_angle_deg) / 2)
    angles = np.arange(LENS_SIDES) * 2 * np.pi / LENS_SIDES
    lateral, upper = np.cos(angles), np.sin(angles) >= 0
    lens = np.where(upper, (1 - lateral ** 2) ** 2, 0)
    rings = (path[:, None] + lateral[None, :, None] * across_frame[:, None] * width_m[:, None, None] / 2
             + normals[:, None] * (surface_contact.LIFT_M + lens[None, :, None] * thickness_m[:, None, None]))
    moved, on_surface = surface_contact.keep_outside(rings.reshape(-1, 3), projector)
    fade = (1 - np.abs(np.sin(angles))) ** params.trickle_edge_fade_power
    clearness = np.tile(np.where(upper, fade, 1.0), len(path))
    clearness[on_surface & ~np.tile(upper, len(path))] = 1.0
    return moved.reshape(rings.shape), clearness, lengths_m


def wet_bridges(sites, projector, params, rng):
    """Lens rings and clearness for the bridges between neighbouring tip drips."""
    capillary_m = CAPILLARY_LENGTH_M * params.render_scale
    heights_m = np.linspace(1e-5, 1.4 * capillary_m, 500)
    positions_m = capillary_m * (np.arccosh(2 * capillary_m / heights_m) - np.sqrt(4 - (heights_m / capillary_m) ** 2))
    angles = np.arange(LENS_SIDES) * 2 * np.pi / LENS_SIDES
    bridges = []
    for first, second in zip(sites[:-1], sites[1:]):
        gap_m = second.distance_m - first.distance_m
        if not (first.region == second.region == 'tip' and BRIDGE_GAP_M[0] - 1e-9 <= gap_m < BRIDGE_GAP_M[1]
                and rng.random() < BRIDGE_SHARE):
            continue
        start, end = (np.asarray(site.point) - [0, 0, SHOULDER_DEPTH_M] for site in (first, second))
        tangent = (end - start) / np.linalg.norm(end - start)
        across = np.cross(tangent, [0, 0, 1.0])
        across /= np.linalg.norm(across)
        shares = np.linspace(0, 1, BRIDGE_RINGS)
        from_end_m = np.minimum(shares, 1 - shares) * np.linalg.norm(end - start)
        sag_m = heights_m[-1] - np.interp(from_end_m, positions_m[::-1] - positions_m[-1], heights_m[::-1])
        centres = start + shares[:, None] * (end - start) - sag_m[:, None] * [0, 0, 1.0]
        section = (np.cos(angles)[:, None] * BRIDGE_LENS_M[0] * across
                   + np.sin(angles)[:, None] * BRIDGE_LENS_M[1] * np.array([0, 0, 1.0]))
        rings = centres[:, None] + section[None]
        moved, underside = surface_contact.keep_outside(rings.reshape(-1, 3), projector)
        clearness = np.tile(1 - surface_contact.THIN_WATER_SHARE * np.abs(np.sin(angles)), BRIDGE_RINGS)
        clearness[underside] = 1.0
        bridges.append((moved.reshape(rings.shape), clearness))
    return bridges


def surface_trickles(sites, detach, projector, material, params, name='edge-drips-trickles', collection=None):
    """One mesh of closed trickle shells for all sites, with the wet bridges along the tip."""
    rng = np.random.default_rng(params.seed + 31)
    shells = []
    for site in sites:
        rings, ring_clearness, lengths_m = trickle_rings(site, detach, projector, params, rng)
        gap = np.zeros(len(rings) - 1, dtype=bool)
        if lengths_m[-1] - params.roof_backrun_m > GAP_MIN_LENGTH_M and rng.random() < GAP_SHARE:
            centre_m = rng.uniform(params.roof_backrun_m + .035, lengths_m[-1] - .055)
            gap = abs(lengths_m[:-1] - centre_m) < rng.uniform(.004, .012)
        shells.append((rings, ring_clearness, gap))
    shells += [(rings, ring_clearness, np.zeros(len(rings) - 1, dtype=bool))
               for rings, ring_clearness in wet_bridges(sites, projector, params, rng)]
    vertices, faces, clearness, offset = [], [], [], 0
    for rings, ring_clearness, gap in shells:
        vertices.append(rings.reshape(-1, 3))
        clearness.append(ring_clearness)
        def ring(i, offset=offset):
            return list(range(offset + i * LENS_SIDES, offset + (i + 1) * LENS_SIDES))
        faces.append(ring(0)[::-1])
        for i in range(len(rings) - 1):
            if gap[i]:
                if i == 0 or not gap[i - 1]:
                    faces.append(ring(i))
                continue
            if i and gap[i - 1]:
                faces.append(ring(i)[::-1])
            first, second = ring(i), ring(i + 1)
            faces.extend([first[j], first[(j + 1) % LENS_SIDES], second[(j + 1) % LENS_SIDES], second[j]]
                         for j in range(LENS_SIDES))
        faces.append(ring(len(rings) - 1))
        offset += len(rings) * LENS_SIDES
    obj = mesh_builders.from_arrays(name, np.concatenate(vertices), faces, material, collection, outward=True)
    obj.data.flip_normals()          # inward: see the module notes
    attribute = obj.data.attributes.new(surface_contact.CLEARNESS_ATTRIBUTE, 'FLOAT', 'POINT')
    attribute.data.foreach_set('value', np.concatenate(clearness).astype(np.float32))
    return obj
