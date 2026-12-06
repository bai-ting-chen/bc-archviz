"""The stream (rope) below a cone, and the drop forming at its end
(references/materials/water/water-edge-drips.md §4.5).

What separates running water from an icicle at a still frame:
- No long taper: a dripping-edge rope is a short-lived thread pulled down by the drop forming at its
  end, about as thick along its length, continuing at the cone's neck width. A steady jet's thinning
  (r ~ v^-1/2) gives the icicle cone.
- No point at the end: surface tension pulls a free thread end into a rounded bulb (the next drop,
  ~1.9x the thread width) with a slight neck above. A sharp cone only exists for ms at pinch-off.
- Irregular lumps: each wave is smooth random noise along the stream (spacing drifts, strength drifts),
  never a sine: sines repeat, and a wave whose phase turns with depth traces a helix (swirls).
  Mode 0 swells and necks, mode 2 flattens into a ribbon, mode 3 makes lopsided lumps.
- Sway in one plane per stream (a circular sway is a corkscrew).
- Variety: lumpiness per stream from nearly smooth to lumpy; some ropes break off early; the end of
  some breaks into 1-3 joined round beads at random gaps around the Plateau-Rayleigh spacing (~9 thread
  radii); some divide into two thinner strands that part and rejoin.
- Lumps start below the cone's collar: the collar clings to the surface.
Motion blur along a stream's own axis changes nothing (a steady stream has the same shape at every
instant), so a longer shutter does not make streams read as water.
"""
from dataclasses import dataclass

import numpy as np

from materials.water import seeded_noise
from materials.water.drip_cones import circle

RING_SPACING_M = 0.0008

WAVE_SPACING_IN_RADII = (0.5, 2.5)        # typical half-length of a lump, per wave
ENVELOPE_SPACING_IN_RADII = 10.0
SWAY_SPACING_IN_RADII = (2.5, 7.0)
FADE_IN_M = 0.015                         # lumps grow over this length below the contact
MINIMUM_RADIUS_SHARE = 0.45               # a neck never pinches below this (except chains)
NECK_SHARE = 0.75                         # thread narrows to this above the end bulb
CHAIN_WAVELENGTH_IN_RADII = (7.0, 11.0)
CHAIN_BEAD_SHARE = 1.6
CHAIN_NECK_SHARE = 0.04
CHAIN_BEAD_SIZE_RANGE = (0.75, 1.25)      # each bead's size, of CHAIN_BEAD_SHARE
STRAND_RADIUS_SHARE = 0.7                 # each of two strands, of the undivided rope's radius


@dataclass
class Rope:
    """What hangs below one site's cone (drawn_drips.site_rope)."""
    rope: bool              # a rope; otherwise a single forming drop
    neck_radius_m: float    # stream radius where the cone narrows into it (drawn size, x render_scale)
    thread_m: float         # radius of the thread below the neck
    length_m: float         # 0 for a hanging drop


def rope_rings(neck_centre, radius_m, length_m, params):
    """Rings below the neck at the neck's radius, at most `rope_remaining_taper` thinner at the end."""
    depths_m = np.arange(RING_SPACING_M, max(length_m, RING_SPACING_M) + 1e-9, RING_SPACING_M)
    radii_m = radius_m * (1 - params.rope_remaining_taper * depths_m / max(length_m, 1e-9))
    return np.stack([circle(neck_centre - [0, 0, depth], radius) for depth, radius in zip(depths_m, radii_m)])


def ring_profile(rings):
    centres = rings.mean(axis=1)
    return centres, np.linalg.norm(rings - centres[:, None], axis=2).mean(axis=1)


def scale_ring(rings, index, centre, radius_m, target_m):
    rings[index] = centre + (rings[index] - centre) * (target_m / max(radius_m, 1e-12))


def stream_character(rng, params):
    """One stream's own lumpiness, wave seeds and sway."""
    low, high = params.rope_strength_range
    return dict(strength=float(np.clip(rng.lognormal(np.log(params.rope_strength_median), .5), low, high)),
                spacings=rng.uniform(*WAVE_SPACING_IN_RADII, len(params.rope_wave_modes)) * rng.uniform(.6, 1.5),
                seeds=rng.integers(0, 2 ** 31, 2 * len(params.rope_wave_modes) + 1),
                orientations=rng.uniform(0, 2 * np.pi, len(params.rope_wave_modes)),
                sway_direction=rng.uniform(0, 2 * np.pi), sway_scale=rng.uniform(.2, 1.6),
                sway_spacing=rng.uniform(*SWAY_SPACING_IN_RADII))


def ripple(rings, contact_z, reference_radius_m, character, params):
    """Irregular lumps and a planar sway, fading in below contact_z."""
    centres, _ = ring_profile(rings)
    along = (contact_z - centres[:, 2]) / reference_radius_m
    fade = np.clip((contact_z - centres[:, 2]) / FADE_IN_M, 0, 1)
    offsets = rings - centres[:, None]
    around = np.arctan2(offsets[..., 1], offsets[..., 0])
    count = len(params.rope_wave_modes)
    swell = np.zeros(around.shape)
    for index, (mode, amplitude) in enumerate(zip(params.rope_wave_modes, params.rope_wave_amplitudes)):
        spacing = character['spacings'][index]
        wave = seeded_noise.clustered_noise(along, character['seeds'][index], .4 * spacing, 1.6 * spacing)
        envelope = .75 + .55 * seeded_noise.clustered_noise(along, character['seeds'][count + index],
                                                           .5 * ENVELOPE_SPACING_IN_RADII, 1.5 * ENVELOPE_SPACING_IN_RADII)
        swell += (amplitude * wave * envelope)[:, None] * np.cos(mode * (around - character['orientations'][index]))
    offsets[..., :2] *= np.maximum(1 + (fade * character['strength'])[:, None] * swell, MINIMUM_RADIUS_SHARE)[..., None]
    sway = fade * character['sway_scale'] * params.rope_sway_in_radii * reference_radius_m * seeded_noise.clustered_noise(
        along, character['seeds'][-1], .4 * character['sway_spacing'], 1.6 * character['sway_spacing'])
    direction = np.array([np.cos(character['sway_direction']), np.sin(character['sway_direction']), 0])
    return centres[:, None] + offsets + (sway[:, None] * direction)[:, None, :]


def bead_chain(rings, first_rope_ring, rng, params):
    """Break the rope's end into a few joined beads (Plateau-Rayleigh breakup), each round and its own size.

    Only the last `chain_bead_count` beads hang together: above them the thread is whole, below them
    the drops have separated (drip_drops). A long chain of joined beads is not seen in nature and reads
    as a twisted cord; even (sine) spacing adds a repeating rhythm.
    """
    centres, radii = ring_profile(rings)
    rope = np.arange(first_rope_ring, len(rings))
    if len(rope) < 20:
        return rings
    thread_m = np.median(radii[rope])
    low, high = params.chain_bead_count
    gaps_m = thread_m * rng.uniform(*CHAIN_WAVELENGTH_IN_RADII, rng.integers(low, high + 1))
    halfway_m = .5 * (centres[first_rope_ring, 2] + centres[-1, 2])
    chain_top_m = min(centres[-1, 2] + gaps_m.sum(), halfway_m)       # at most the lower half of the rope
    necks_m = np.r_[0.0, np.cumsum(gaps_m)]
    bead_shares = CHAIN_BEAD_SHARE * rng.uniform(*CHAIN_BEAD_SIZE_RANGE, len(gaps_m))
    for index in rope:
        distance_m = chain_top_m - centres[index, 2]
        if distance_m < 0:
            continue
        bead = min(int(np.searchsorted(necks_m, distance_m, side='right')) - 1, len(gaps_m) - 1)
        within = min((distance_m - necks_m[bead]) / gaps_m[bead], 1.0)
        crest = (4 * within * (1 - within)) ** 0.6           # 0 at each neck, 1 mid-bead
        ramp = min(distance_m / gaps_m[0], 1.0)
        share = (1 - ramp) + ramp * (CHAIN_NECK_SHARE + (bead_shares[bead] - CHAIN_NECK_SHARE) * crest)
        rings[index] = (1 - ramp) * rings[index] + ramp * circle(centres[index], thread_m * share)
    return rings


def bulb_end(rings, rng, params):
    """End the stream in the drop forming there: a rounded bulb with a slight neck above it."""
    centres, radii = ring_profile(rings)
    end = len(rings) - 1
    bulb_m = np.median(radii[max(0, end - 6):]) * rng.uniform(*params.bulb_radius_range)
    for index in range(end, -1, -1):
        height_m = centres[index, 2] - centres[end, 2]
        if height_m > 3 * bulb_m:
            break
        sphere = np.sqrt(max(bulb_m ** 2 - (height_m - bulb_m) ** 2, 0))
        target = sphere if height_m <= bulb_m else max(sphere, NECK_SHARE * radii[index])
        if height_m > 2 * bulb_m:
            share = (height_m - 2 * bulb_m) / bulb_m
            target = target * (1 - share) + radii[index] * share
        scale_ring(rings, index, centres[index], radii[index], target)
    return rings


def split_strands(rings, first_rope_ring, across):
    """Divide the rope below the neck into two thinner strands that part and rejoin (two ring sets)."""
    centres, _ = ring_profile(rings)
    rope = rings[first_rope_ring:]
    radius_m = ring_profile(rope)[1].max()
    separation = np.sin(np.linspace(0, np.pi, len(rope))) * radius_m
    strands = []
    for sign in (-1, 1):
        strand = centres[first_rope_ring:, None] + (rope - centres[first_rope_ring:, None]) * STRAND_RADIUS_SHARE
        strands.append(strand + (sign * separation)[:, None, None] * across)
    return [np.concatenate([rings[:first_rope_ring], strands[0]]), strands[1]]


def hanging_stream(cone, cone_info, rope, site_point, across, character, rng, params):
    """Ring sets for one site (cone with its stream, plus a second strand on a split rope), shaped;
    returns the ring sets and the first rope ring index of the first set."""
    neck_centre = cone[-1].mean(axis=0)
    if rope.rope:
        length_m = rope.length_m
        if rng.random() < params.shortened_rope_share:
            length_m *= rng.uniform(*params.shortened_kept_range)
    else:
        length_m = 2 * rope.thread_m * np.mean(params.bulb_radius_range)          # just the forming drop
    rings = np.concatenate([cone, rope_rings(neck_centre, rope.thread_m, length_m, params)])
    first_rope_ring = len(cone)
    if not rope.rope:
        return [bulb_end(rings, rng, params)], first_rope_ring
    rings = ripple(rings, site_point[2] - cone_info['collar_depth_m'], rope.thread_m, character, params)
    if rng.random() < params.chain_rope_share:
        rings = bead_chain(rings, first_rope_ring, rng, params)
    ring_sets = split_strands(rings, first_rope_ring, across) if rng.random() < params.split_rope_share else [rings]
    return [bulb_end(ring_set, rng, params) for ring_set in ring_sets], first_rope_ring
