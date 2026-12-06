"""Every number of the edge-drip builder, in one place (references/materials/water/water-edge-drips.md §4).

Water sizes are physical; `render_scale` enlarges every water width at once so the water stays legible at
the shot's mm per pixel (RULES MAT_02). Everything along the fall (thread lengths, drop spacing) stays at
physical size: solved for solved threads, drawn from the ranges below for drawn ropes.
"""
from dataclasses import dataclass, field


@dataclass
class DrawnRopeParams:
    """§4.5b drawn ropes (drawn_drips): sizes and shapes picked from ranges, not solved."""
    rope_fraction: float = 0.60              # wettest sites carry a rope; the rest a hanging drop
    cone_top_width_ratio: tuple = (2.5, 4.5)  # top width / neck width; smaller on belly and bottom sites
    cone_height_width_ratio: tuple = (1.6, 2.1)          # rope sites
    pendant_cone_height_width_ratio: tuple = (0.8, 1.2)  # sites with a single forming drop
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
    pendant_diameter_m: tuple = (0.0039, 0.0051)
    drop_rope_diameter_ratio: float = 1.9
    drop_size_log_sigma: float = 0.32
    column_period_s: tuple = (0.035, 0.075)
    column_reach_fraction: tuple = (0.90, 1.0)
    column_max_gap_m: float = 0.18
    spacing_gamma_shape: float = 0.45
    satellite_fraction: float = 0.80


@dataclass(kw_only=True)
class EdgeDripParams:
    """Physical and picture controls for one edge-drip build."""

    seed: int = 17
    render_scale: float = 1.0                # water widths x this; size it from mm per pixel (§4.8)
    streams: str = 'solved'                  # 'solved' threads (slender_jet) or 'drawn' ropes (drawn_drips, §4.5b)
    drawn: DrawnRopeParams = field(default_factory=DrawnRopeParams)
    # §4.1 detachment
    wrap: float = 0.3                        # smooth noses: share of sites past the vertical-tangent line
    tip_band_m: float = 0.015                # 'tip' sites lie within this arc length below the tip line
    # §4.2 sites
    sites_per_m: float = 7.2
    min_spacing_m: float = 0.024             # Rayleigh-Taylor spacing of drips under a film: 2 pi sqrt(2) l_c
    cluster_length_m: float = 0.65           # wet and dry stretches along the edge
    flow_log_sigma: float = 0.65             # unevenness of the sites' flows (lognormal about 1)
    flow_median_m3_s: float = 2.5e-6         # water reaching one tip site; belly and bottom sites get less
    contact_radius_m: tuple = (0.0025, 0.0045)  # wetted contact the water leaves from, by flow
    # §4.2 flow from the rain (drainage_flow): used when catchment_run_m > 0, and by valley drips
    rain_mm_h: float = 80.0                  # a downpour
    catchment_run_m: float = 0.0             # run of roof draining over the edge; 0: flow_median_m3_s instead
    flow_unevenness_clip: tuple = (0.4, 2.5)  # a site's unevenness share stays in this range
    gather_reach_m: float = 0.07             # water runs at most this far along the edge to a site; 0: no limit
    # §4.4b valley rivulets (valley_rivulet)
    rivulet_shown_m: float = 0.3             # the rivulet is built this far up the valley
    # §4.3 surface trickles
    roof_backrun_m: float = 0.30             # trickles start this far back over the top (out of view)
    trickle_meander_m: float = 0.006
    trickle_width_m: tuple = (0.0015, 0.003)   # rivulet width (physical), by flow
    trickle_width_factors: tuple = (0.3, 2.0)
    trickle_contact_angle_deg: float = 28.0    # water on glazed ceramic: height = width / 2 x tan(angle / 2)
    trickle_edge_fade_power: float = 1.0       # picture-only: >1 keeps full water nearer the edges (crisper)
    # §4.4 cones
    cone_height_in_contact_radii: float = 2.0  # the cone: the top of the solved thread, clinging to the surface
    # §4.5 threads, solved (slender_jet)
    thread_width_scale: float = 1.0          # picture-only: the continuous thread's widths x this; drops keep theirs
    jet_disturbance: tuple = (0.01, 0.06)   # relative speed noise at the contact, log-uniform: sets the breakup length
    jet_pulse: tuple = (0.2, 0.4)           # slow surges of each thread's flow, relative amplitude, uniform
    jet_pulse_hz: tuple = (0.5, 3.0)        # their frequency, log-uniform (roll waves in the gathering rivulet)
    wind_m_s: tuple = (0.0, 0.0)            # each column's wind, uniform: 0 sheltered and plumb (drip_wind)
    wind_direction_deg: float = 0.0         # mean wind direction in plan, from +x
    wind_direction_spread_deg: float = 25.0
    wind_gust: float = 0.5                  # gusts, relative to each column's wind
    throw_m_s: tuple = (0.0, 0.0)           # each column's sideways speed off the edge, uniform: a parabola (drip_wind)
    throw_spread_deg: float = 45.0          # its direction, up to this either side of the edge's outward
    warm_up_s: float = 0.35                 # solved time before the shown moment starts to count
    solved_depth_m: float = 0.3             # below this depth pieces fall on as rigid drops
    solve_workers: int = 0                  # parallel solver processes; 0: all cores but one
    # §4.6 falling drops
    shed_drop_share: float = 1.0            # picture-only: share of the shed drops shown, picked at random
    heavy_flow_m3_s: float = 0.0            # picture-only: a wetter site shows drops and width as at this flow; 0: off
    cull_shed_drops: bool = True            # skip shed drops outside the camera's view
    shed_frame_margin: float = 0.05         # share of the frame kept beyond each edge
    scatter_diameter_m: tuple = (0.0004, 0.0026)  # rain and splash-off between the columns, log-uniform
    drop_tilt_deg: float = 8.0
    scatter_fraction: float = 0.70
    column_drift_m_per_m: float = 0.003
    column_spread_m_per_m: float = 0.004
    # §4.9 camera
    smear_s: float = 1 / 1000               # the camera's exposure, drawn into each drop (motion_blur.exposure_smear)
    shutter_s: float = 1 / 2500             # Cycles' own blur on top; longer turns drops into flat-ended bars

    def __post_init__(self):
        if self.streams not in ('solved', 'drawn'):
            raise ValueError(f"Unknown edge-drip streams mode: {self.streams!r}; use 'solved' or 'drawn'.")
