"""Every number of the edge-drip builder, in one place (references/materials/water/water-edge-drips.md §4).

Water sizes are physical; `render_scale` enlarges every water width at once so the water stays legible at
the shot's mm per pixel (RULES MAT_02). Lengths along the fall (rope lengths, drop spacing) stay physical.
"""
from dataclasses import dataclass


@dataclass
class EdgeDripParams:
    seed: int = 17
    render_scale: float = 1.0                # water widths x this; size it from mm per pixel (§4.8)
    # §4.1 detachment
    wrap: float = 0.3                        # smooth noses: share of sites past the vertical-tangent line
    tip_band_m: float = 0.015                # 'tip' sites lie within this arc length below the tip line
    # §4.2 sites
    sites_per_m: float = 7.2
    min_spacing_m: float = 0.024             # Rayleigh-Taylor spacing of drips under a film: 2 pi sqrt(2) l_c
    cluster_length_m: float = 0.65           # wet and dry stretches along the edge
    flow_log_sigma: float = 0.65
    rope_fraction: float = 0.60              # wettest sites carry a rope; the rest a hanging drop
    # §4.3 surface trickles
    roof_backrun_m: float = 0.30             # trickles start this far back over the top (out of view)
    trickle_meander_m: float = 0.006
    trickle_width_factors: tuple = (0.3, 2.0)
    trickle_thickness_m: float = 0.0006
    # §4.4 cones
    cone_top_width_ratio: tuple = (2.5, 4.5)  # top width / neck width; smaller on belly and bottom sites
    cone_height_width_ratio: tuple = (1.6, 2.1)          # rope sites
    pendant_cone_height_width_ratio: tuple = (0.8, 1.2)  # sites with a single forming drop
    cone_flank_power: float = 2.0            # > 1: concave flank of a hanging cone
    # §4.5 streams
    rope_radius_m: tuple = (0.0017, 0.0034)  # neck radius, by flow
    rope_length_m: tuple = (0.025, 0.55)     # clip of the lognormal below
    rope_length_median_m: float = 0.16
    rope_length_log_sigma: float = 0.75
    rope_launch_speed_m_s: float = 0.3
    rope_thread_share: float = 0.7           # thread (and cone neck) radius / rope_radius_m
    rope_remaining_taper: float = 0.15
    rope_wave_amplitudes: tuple = (0.22, 0.12, 0.12, 0.07)
    rope_wave_modes: tuple = (0, 0, 2, 3)    # around the ring: swell/neck, ribbon, lopsided lump
    rope_strength_median: float = 0.7
    rope_strength_range: tuple = (0.15, 1.2)
    rope_sway_in_radii: float = 0.6
    shortened_rope_share: float = 0.4
    shortened_kept_range: tuple = (0.3, 0.85)
    chain_rope_share: float = 0.45
    chain_bead_count: tuple = (1, 3)        # joined beads forming at the rope end; drops below are separate
    bulb_radius_range: tuple = (1.5, 2.1)    # end bulb radius / thread radius (Plateau: drop ~1.9 thread)
    split_rope_share: float = 0.2            # ropes that divide into two strands
    # §4.6 falling drops
    pendant_diameter_m: tuple = (0.0039, 0.0051)
    drop_rope_diameter_ratio: float = 1.9
    drop_size_log_sigma: float = 0.32
    drop_tilt_deg: float = 8.0
    column_period_s: tuple = (0.035, 0.075)
    column_reach_fraction: tuple = (0.90, 1.0)
    column_max_gap_m: float = 0.18
    spacing_gamma_shape: float = 0.45
    satellite_fraction: float = 0.80
    scatter_fraction: float = 0.70
    column_drift_m_per_m: float = 0.003
    column_spread_m_per_m: float = 0.004
    breakup_share: float = 0.025             # largest deep drops shown in bag-breakup stages
    # §4.9 camera
    shutter_s: float = 1 / 500
