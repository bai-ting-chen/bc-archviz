# Water edge drips

## 1. Overview
Rain dripping off a roof edge, parapet or any edge in a still image: trickles on the surface, the cone
where water gathers, the thread below it and the drops it sheds, and the wet areas around them. Every
thread is solved (a slender-jet simulation per drip point), not drawn: its thinning, breakup, drop sizes
and spacing come from the flow.

**Use when:** water leaves an edge at separate drip points. A continuous sheet off a lip:
water-free-falling-film.md. Motion: stills (each thread is shown at one solved moment).

## 2. Layers and node-editor diagram
Specific layers are described in §4. Generic layers are written once, in their own reference.

```
                        WATER EDGE DRIPS — LAYER DIAGRAM
 ┌───────────────────────────────────────────────────────────────────────────┐
 │ SPECIFIC (§4)                              GENERIC (own reference)        │
 │ 1 Detachment       → drip lines, shares    Wet areas, beads               │
 │ 2 Sites            → points, flow, size              → wet-surfaces.md §4.3│
 │ 3 Surface trickles → shells on the surface Leak streaks, dirt (off)       │
 │ 4 Cones            → hanging rings                   → wear/water-marks.md │
 │ 5 Threads, solved  → profile rings, pieces Clear dielectric               │
 │ 6 Falling drops    → drop meshes, velocity           → shared/dielectric   │
 │ 7 Water on surfaces, one material          Velocity blur                  │
 │ 8 Scale            → render_scale                    → water-free-falling- │
 │ 9 Shutter, bounces → scene                             film.md §4.9        │
 │ 10 Water in the air → rain, floating droplets                             │
 └───────────────────────────────────────────────────────────────────────────┘
 edge meshes ─► detachment (1) ─► sites (2) ─► per site: solved thread (5) ─► cone (4) + thread on its
             plumb axis + falling pieces ─► shed drops + scatter (6) ─► velocity attribute ─► blur (9)
 sites ─► trickles (3) ─► wet mask ─► thin water layer + beads + faint darkening (wet-surfaces.md §4.3)
```

- Every water mesh shares one material (§4.7); meshes that lie on a surface carry `water-clearness`.
- Dirt is off by default; add leak streaks with wear/water-marks.md when the brief asks for them.

## 3. Code
- Builder: `scripts/blender/materials/water/edge_drips.py`,
  `edge_drips(detach, ground_height_m, projector, params=None, collection=None, name='edge-drips', sites=None,
  head=None)` returns `(objects, sites, stats)`; objects: `streams`, `drops`, `trickles`, `material`,
  `threads` (the solutions). `sites` replaces the random sites (a design's own drip points); `head` replaces
  the cone (§4.4), see §4.5. `params.streams` picks solved threads ('solved', §4.5) or drawn ropes
  ('drawn', §4.5b).
- Parameters: `drip_params.EdgeDripParams` (every number in §4, physical sizes, `render_scale`).
- Layers, one module each in `scripts/blender/materials/water/`: `drip_detachment.py` (§4.1),
  `drip_sites.py` and `drainage_flow.py` (§4.2), `sheet_valleys.py` and `valley_drips.py` (§4.2b),
  `surface_trickles.py` (§4.3), `valley_rivulet.py` (§4.4b), `drip_cones.py` and `surface_walk.py` (§4.4),
  `slender_jet.py`, `drip_threads.py` and `drip_wind.py` (§4.5), `drawn_drips.py` and `drip_streams.py`
  (§4.5b), `drip_drops.py` (§4.6), `surface_contact.py` and
  `edge_water.py` (§4.7), `water_highlights.py` (§4.9) and `airborne_drops.py` (§4.10), both called by the
  scene after the drips. Profile contours: `drip_line.py`.
- Surface: `surface_contact.SurfaceProjector.from_object(surface, matrix)` of the closed surface the water
  hangs from (a solid or closed polysurface).
- Wet areas: `scripts/blender/effects/flow_chart.py` (`add_flow_chart`), `effects/wet_areas.py`
  (`add_wet_areas`), `effects/wet_water_layer.py` (`add_wet_water_layer`) (wet-surfaces.md §4.3).
- Controls (headless):
  - `scripts/controls/water/slender_jet_check.py <output-folder>` with Blender's Python: the solver against
    Bernoulli thinning, Rayleigh breakup and Tate's law (§4.5).
  - `blender -b --python-exit-code 1 --python edge_drips_check.py -- <output-folder>`: sweeps a kinked and a
    smooth profile around a rounded L and checks every rule of §4 (no render).

Typical call:
```
detach = drip_detachment.detachment([band], outward_xy, world_matrices=[matrix])
projector = surface_contact.SurfaceProjector.from_object(band, matrix)
objects, sites, stats = edge_drips.edge_drips(detach, ground_z, projector, EdgeDripParams(render_scale=2.7))
layout = flow_chart.add_flow_chart(band, matrix, detach)
chart, mask, beads = wet_areas.add_wet_areas(band, matrix, layout, objects['trickles'], objects['material'],
                                             camera_location, 2.7)
wet_water_layer.add_wet_water_layer(chart, mask, objects['material'], collection)
```

## 4. Instructions and parameters, per layer

### 4.1 Detachment: where water leaves the profile
- **Kinked profile** (a sharp outward arris): the contact line stays pinned at a sharp edge until the drop
  angle passes the Gibbs limit (equilibrium angle + 180° − edge angle), so every drip starts on the kink.
- **Smooth convex profile:** water follows the curve (teapot effect) and lets go mostly where the tangent
  turns vertical, the outermost line where the surface normal is horizontal. A tail wraps onto the belly
  and a few drips leave the bottom edge. Wrap grows on gentle curves and with thin flow, and shrinks on
  tight curves and with heavy flow (Duez et al., Phys. Rev. Lett. 2010).
- **A smooth nose ending in a sharp arris** counts as kinked: the arris wins wherever water reaches it.
- `drip_line.nosing_profile` traces normal-angle contours (0° at the tip, the bottom edge at 90°, negative
  angles over the top). A supplied `tip_line` replaces the 0° contour (a design line, a flat plateau).
  Choose only the edge meshes; outward means away from the building, not towards the lowest point.

| Parameter | Value |
|---|---|
| Kink | convex arris between a downward and an outward face, ≥ 30° |
| Smooth shares (tip, belly, bottom) | (1 − wrap, wrap·5/6, wrap/6) |
| `wrap` | 0.3 (gentle curve or light rain: up to ~0.5; tight curve or downpour: ~0.1) |
| `tip_band_m` | 0.015 m of profile below the tip line |

### 4.2 Sites
- Clustered along the edge (wet and dry stretches), never closer than the Rayleigh–Taylor spacing of
  drips hanging from a film, 2π√2·ℓc ≈ 24 mm (ℓc = 2.7 mm, water's capillary length).
- **Flow from the rain** (`drainage_flow`, used when `catchment_run_m` > 0): each site carries the rain on
  its catchment, rain rate × the edge it drains (half-way to the next site either side) × the run of roof
  that drains over the edge there, times an **unevenness** share (lognormal about 1, σ `flow_log_sigma`,
  clipped to `flow_unevenness_clip`): no roof sheds evenly. The run is what really drains over the edge in
  the model: cut a section and follow the roof's fall (261116: the membrane falls away from the edge, so
  only the 0.24 m band top drains outward). For more water at the edge, raise `rain_mm_h` (it feeds only
  this drainage; `AirborneParams.rain_mm_h`, the rain in the air, stays as it is); never lengthen the run past
  the real drainage or draw ropes in for that first, physical round; later rounds thin or hide streams in the
  picture (validation.md › One round). 261116 v45: 640 mm/h on the 0.24 m run gives 2.7 mL/s median and ropes
  5–15 cm, with 9× the shed drops (131 600 drops, 7.2 of 8 GB on the GPU, render 45 min). The unevenness is
  the other look control. Sites crowded on a wet stretch each carry less. Water runs at most
  `gather_reach_m` along the edge to a site: a longer stretch grows small drips of its own (not drawn).
  Without that limit a lone site gathers half a metre of edge and runs as a jet to the ground (261116 v41:
  0.6–23 mL/s).
- **Regions by flow on a smooth nose:** thin flows wrap further round a curve (Duez et al. 2010), so the
  sites with the least water leave from the bottom edge and the belly, in the detachment's shares
  (`drip_sites.regions_by_flow`). Without a catchment, flows are drawn about `flow_median_m3_s` (belly sites
  0.4 and bottom sites 0.15 of a tip site's) and regions at random. A design's own drip points: `sites=`.
- A wetted contact radius grows with the flow (relative to the median).
- **Flow per site sets the regime.** Solved threads (§4.5) from a 3–4.5 mm contact hold a thread before
  it breaks into drops: 4–8 cm at 2 mL/s, 6–15 cm at 4, 10–24 cm at 6, 17–31 cm at 8, 23–54 cm at
  12–16 mL/s; below about 1 mL/s a site only drips. Ropes along an edge need a catchment that brings
  several mL/s per site: about 40 mL/s per metre of edge, 80 mm/h over a 1.6 m run (falling films turn
  from drops to columns near there, Hu & Jacobi 1996). A band catching only its own 0.2 m top gives
  about 0.6 mL/s per site: drips and bead columns, no ropes (261116 v36–v38). The drop count follows the
  total flow (a rope sheds 200–500 pieces a second): check the shed drops in the stats before a full
  render (`shed_drop_share`, §4.6).

| Parameter | Value |
|---|---|
| `sites_per_m` | 7.2 |
| `min_spacing_m` | 0.024 |
| `cluster_length_m` | 0.65 |
| `rain_mm_h`, `catchment_run_m` | 80 (a downpour), 0 (off: `flow_median_m3_s`); the roof's run, e.g. 1.6 |
| `flow_log_sigma`, `flow_unevenness_clip` | 0.65, (0.4, 2.5); ropes all along an edge: 0.5, (0.5, 2) |
| `gather_reach_m` | 0.07 |
| `flow_median_m3_s` | 2.5 mL/s (without a catchment) |
| `contact_radius_m` | 2.5–4.5 mm, by flow |

### 4.2b Profiled sheets: one site per valley
Rain on a corrugated or trapezoidal sheet gathers in the valleys and leaves the cut low end at each valley's
lowest point, on the end's bottom arris (a kinked edge). `valley_drips.valley_edge_drips(sheets,
ground_height_m, params, downhill_xy)` builds every sheet's drips (closed solids falling towards the plan
direction `downhill_xy`) and solves all their threads in one pool; it returns per-sheet stats, each drip
column (site and ground point, for `airborne_drops`) and the water material.
- `sheet_valleys`: the end's lower outline, its valley bottoms (at least 20 mm below the crests either
  side) and side laps (valleys of two sheets within 30 mm: the lower sheet's arris keeps the drip).
- Each valley carries the rain off its strip of the sheet (§4.2, run = the sheet's length down the slope).
- The valley's rivulet is the head of its thread (§4.4b); surface trickles are left out.

| Parameter | Value |
|---|---|
| `flow_log_sigma`, `flow_unevenness_clip` | 0.4, (0.4, 2.5) on sheets |
| Contact radius | the rivulet's own section, √(A/π): 2.0–2.9 mm at 4–20 mL/s |

### 4.3 Surface trickles
- Each trickle follows the fall line from `roof_backrun_m` over the top, round the nose, to its drip point,
  laid onto the actual surface. Width necks and pools (0.3–2×), meander a few mm, and about a third of
  the long ones have a dry gap.
- Thin closed water shells with a lens cross-section, thinnest at the edges. Full water along the crown,
  fading to clear towards the edges, and the underside is clear (§4.7). A crown capped at 63 % water, as
  the flat wet layer, does not read at all (261116 v35), and neither does a coat on the surface material.
- **Wound inward** (faces into the water), as v33's trickles were: Cycles takes the band side as water and
  the trickle as air, and total internal reflection gives crown and edges the glints of the falling
  drops. Wound outward a trickle reads as a faint flat line, at any contact angle up to 55° (v40 crop
  tests). A look choice, not optics.
- **Width: a rivulet's**, 1.5–3 mm (physical, more with more flow) × `render_scale`; not the drip's contact
  or rope, 2–3× wider. **Height from the contact angle**, h = w/2 · tan(θ/2), θ by the surface: 28°
  on glazed ceramic (v33's measured height/width 0.12), about 65° on solid surface or painted metal
  (261116 v45). A fixed 0.6 mm on 15–22 mm wide trickles (v39–v40, 0.04) reads as a flat, faint film.
  `trickle_edge_fade_power` above 1 (picture-only) keeps full water nearer the edges; at 1:500 neither
  change shows much on 1.5–3 mm trickles (v45 against v44).
- **Start on the surface:** the path starts `roof_backrun_m` back over the top; where the top is narrower,
  the trickle starts where the path first lies within 2 mm of the surface. The off-surface points all
  snapped to one spot on the band's back face, and those collapsed rings turned half of v39's trickles
  inside out.
- **Wet bridges:** about two thirds of neighbouring tip drips 24–85 mm apart are joined along the edge by a
  thin lens (0.8 × 0.3 mm) hanging from one cone shoulder to the next, sagging like a 2-D wall meniscus
  (x/lc = acosh(2 lc/h) − √(4 − h²/lc²), lc = 2.7 mm × `render_scale`).

| Parameter | Value |
|---|---|
| `roof_backrun_m` | 0.30 (out of view) |
| `trickle_meander_m` | 0.006 |
| `trickle_width_factors` | 0.3–2.0 × the mean width |
| `trickle_width_m` | 1.5–3 mm by flow (× `render_scale`) |
| `trickle_contact_angle_deg` | 28 glazed ceramic, 65 solid surface (height = width / 2 × tan(angle / 2)) |
| `trickle_edge_fade_power` | 1 (picture-only; 261116 v45: 3) |
| Water share of a trickle's top | 1 at the crown, 0 at the edges |
| Wet bridges | 65 % of tip pairs 24–85 mm apart; sag up to 1.4 lc |

### 4.4 Cones
- The cone is the top of the solved thread (§4.5), `cone_height_in_contact_radii` contact radii high,
  laid on the surface. Its rings keep the solved radius; only their offset and angle change.
- **Plumb axis just outside the surface.** Once water leaves the surface only gravity moves it, so the
  thread hangs on a vertical axis. The axis passes through the drip point, or is moved straight out from
  the surface (the mean normal of the faces round the point) just far enough that the thread below the
  cone clears the solid (`drip_threads.hanging_axis`). If clearance fails within 50 mm, the search warns
  and keeps the least obstructed axis it tested.
- **Wetted back from the roof itself.** Water spreads from the drip point over the surface by the contact
  radius, measured along the surface: 32 straightest walks over the mesh (`surface_walk`), each turning
  over an edge as if the faces were unfolded. A walk that starts along an arris follows the arris. The
  cone's back is the roof inside that contact line, lifted 0.1 mm (§4.7). It follows every face and arris
  under it, so the cone is glued on all round and no face of it cuts into the roof. Faces of the back
  that dip toward the surface over a crease are raised to the lift.
- **Contact line:** where the walks end. It crosses an arris with points on it. Water does not climb onto
  faces turned up (normal z > 0.5), so on a thin sheet it wets the end face up to the top arris and stops.
  The cone keeps its full top width; never shrink it to clear the roof.
- **Flank:** each ring's offset from the axis falls from the contact line's as (1 − d/H)², and each column
  turns from where it leaves the surface to its own angle.
- **Collar and back:** the collar stays outside the tangent plane at each column's contact point (water
  leaves a surface along it; near a convex edge nothing outside that plane is solid). Below the collar,
  where the cone or thread meets a face, it rests against it 0.3 mm off, a flat, full-water back.
- **Drips leave from the surface itself.** A drawn tip line can sit off the mesh; each drip point is
  snapped onto the surface, or the cone hangs in the air and its top ring reaches back as a flag.

| Parameter | Value |
|---|---|
| `cone_height_in_contact_radii` | 2 |
| Flank power | 2 |
| Wetted-back lift, back floor below the collar | 0.1 mm, 0.3 mm |
| Collar | top 37 % of the cone |

### 4.4b Valley rivulet head
`valley_rivulet.tongue_head(tongues, projector)`: where a valley brings the water, the head of its thread
is the valley's rivulet, every shape from the flow.
- **Rivulet:** a steady laminar film down the valley, its free surface level across the valley; per unit
  width it carries g sin(a) h³ / 3ν (lubrication), so the flow fixes the level: Q = g sin(a)/(3ν) ∫ h³ dx.
  The flow grows with the run above; it is built `rivulet_shown_m` up the valley.
- **Lip:** at the cut end the film's Weber number ρu²h/γ is near 1, far too slow to jump clear, so it wraps
  the end (teapot effect) and leaves from the lower arris; over the end its back flattens against the face.
- **Tongue:** below the arris the film's free edges retract at the Taylor–Culick speed √(2γ/ρt) while its
  area follows the solved thread; once as narrow as a circle of that area it is the round thread, plumb.
- The thread leaves with the rivulet's own area and is solved from there (§4.5).

| Parameter | Value |
|---|---|
| `rivulet_shown_m` | 0.3 |

### 4.5 Threads, solved
Each drip point's thread is solved, so what separates running water from an icicle (no long taper, a
rounded end, irregular breakup, drops about twice the thread's width with satellites between) comes from
the physics instead of rules.
- **Model:** the slender-jet equations (Eggers & Dupont 1994) with full curvature, on Lagrangian elements
  of fixed volume: inertia, gravity, viscosity and surface tension. The thread leaves the contact at the
  contact radius with the site's flow; a small random disturbance there (`jet_disturbance`, 24 modes of
  8–250 Hz) seeds the capillary breakup. Necks below 0.06 mm pinch; tips that close in on each other
  merge; free ends are sphere caps; a drop of one or two elements is held round.
- **Each thread its own flow history:** the flow at the contact surges slowly (`jet_pulse`, `jet_pulse_hz`:
  roll waves in the rivulet that feeds it), so a thread swells and thins along its length and no two
  threads look alike. The sites have their own flows too (catchment and unevenness, §4.2). For
  streams clearly unlike each other, spread both widely: flows over a factor of 50 (dry valleys drip,
  gathering ones run), `jet_disturbance` 0.003–0.2 (quiet contacts keep a thread whole far down, rough ones
  break it at once into a string of drops).
- **Wind per column** (`drip_wind`): each column draws its own wind from `wind_m_s` (0: sheltered, plumb).
  Water at depth d left the contact t = √(2d/g) ago and has been dragged towards the wind since,
  drift = w (t − τ(1 − e^(−t/τ))), τ ≈ 0.6 s; each parcel feels the gust of the middle of its fall, so a
  column bends where the gusts changed. The cone on the surface stays put; drops carry the sideways speed
  in their blur.
- **Throw per column:** water leaves the edge with a little sideways speed of its own (the gathering
  flow's run, mostly lost in the wrap), drawn from `throw_m_s` about the edge's outward direction
  (± `throw_spread_deg`): drift = u t, a parabola bent most near the edge. Columns ruled plumb read as
  stiff; 0–0.12 m/s (0–4 cm over 2 m) breaks that without looking blown.
- **Remeshing keeps each piece's momentum.** Merging, splitting and capping move water between nodes; after
  each change a piece's speeds are shifted evenly back to the momentum it had, on the solver's own node
  masses (a cap rides on its base node). A thread that catches a drop keeps their combined momentum.
  Shed pieces retain their centre and volume if remeshing has left any element backwards.
- **Validated** (`slender_jet_check.py`): thinning against Bernoulli with capillary pressure within 0.3 %;
  Rayleigh breakup drops (1.89 d) within 0.1 %; slow drips against Tate's law with the Harkins–Brown
  factor 12 % large in diameter (a slow drip's hanging drop is not slender: the 1D model's known limit;
  edges in heavy rain run threads, where it is exact). A free piece's centre of mass falls at exactly g t.
- **Shown moment:** each site is solved from a start-up column for `warm_up_s` plus the fall time of its
  drops to the ground, each to its own moment (up to 80 ms apart), so no two threads share a phase. Pieces
  within `solved_depth_m` are shown as solved (rings by their profile, the ends rounded to at least a
  hemisphere by the volume above them); below it they fall on as drops (§4.6).
- **Time:** one thread about 20–60 s per simulated second; sites are solved in parallel worker processes
  (`solve_workers`, 0: all cores but one), longest first. Sites the camera cannot see reuse the solution of
  a seen site with the closest flow. A scene with several edges (sheets, bays) solves them in one pool:
  snap each edge's sites (`edge_drips.snap_sites`), pass all edges to `drip_threads.solve_thread_sets`,
  then hand each edge its share as `edge_drips(..., solutions=...)`. Edge by edge, the last few threads of
  each edge leave most workers idle; pooled, every thread keeps its own edge's job, so the water is the same.
- **A head of its own:** where water reaches a drip point in a way the cone does not describe (a valley's
  rivulet over a sheet end), pass `head(site, solution, params)` returning the tube(s) from the surface
  down the solved thread with their velocities, and the thread's axis point; the pieces and drops follow
  that axis, and the surface trickles are left out (the head brings the water that feeds the site).
- A longer shutter does not make threads read as water: a steady thread has the same shape at every
  instant, so blur along its axis changes nothing.
- **Thicker or thinner threads, same drops:** `thread_width_scale` (picture-only) widens (above 1) or thins
  (below 1: a rope fed enough flow to hold, drawn as less water) the continuous thread between
  its cone or head and its free end (`drip_threads.thread_widths`), for contrast between braid and drops.
  Every ring takes the same factor, so necks and bulbs keep their proportions: keeping the bulbs at their
  solved size and widening only the thin parts flattens the braid into an even rope. The factor eases in
  over 3 cm below the cone (no bulge past the contact) and back out over the last 5 cm above the free end,
  so drops leave at their solved size. A head of its own passes its rings through `thread_widths` with
  the depth where its thread turns round.

| Parameter | Value |
|---|---|
| `thread_width_scale` | 1 (bold braids against the drops: about 1.8; less water on a rope: below 1) |
| `jet_disturbance` | 0.01–0.06 of the contact speed, log-uniform |
| `jet_pulse`, `jet_pulse_hz` | 0.2–0.4 of the flow, 0.5–3 Hz log-uniform, per thread |
| `wind_m_s`, `wind_direction_deg`, `wind_direction_spread_deg`, `wind_gust` | (0, 0) off; open edge (0, 1.6); 0; 25; 0.5 |
| `throw_m_s`, `throw_spread_deg` | (0, 0) off; a slight curve (0, 0.12); 45 |
| `warm_up_s` | 0.35 |
| `solved_depth_m` | 0.3 |
| `solve_workers` | 0 (all cores but one) |

### 4.5b Drawn ropes
`streams='drawn'` (`drawn_drips`, `drip_streams`): per site a cone, a rope or a single forming drop, and a
column of drops, all sized from ranges (`EdgeDripParams.drawn`) rather than solved. Prefer solved threads fed
from the rain (§4.2): sites carrying 4 mL/s or more solve to ropes 6–50 cm long on their own (261116 v42).
Drawn ropes stay only for a look the solver cannot reach, and to rebuild earlier approved versions
(261116 v35–v40).
- The wettest `rope_fraction` of the sites carry a rope, its length a clipped lognormal; some ropes break
  off early (`shortened_rope_share`). The rest hold a single forming drop.
- **Cone:** top width a multiple of the neck (smaller on belly and bottom sites), concave flank
  r = neck + (top − neck)(1 − d/H)², laid on the surface as §4.4.
- **Rope:** continues at the cone's neck width, at most 15 % thinner at the end; irregular lumps from
  smooth noise (swell and neck, ribbon, lopsided lump; never a sine, which repeats and reads as a helix),
  a sway in one plane, lumps only below the collar. Some ends break into 1–3 joined beads near the
  Plateau–Rayleigh spacing; some ropes split into two strands that part and rejoin. A rounded bulb (the
  next drop, about 1.9× the thread) ends every rope.
- **Column:** drops leave at gamma-distributed intervals and accelerate in free fall; small satellites sit
  between the main drops; drops below a thrown rope are thinned with the fall (r ~ v^−1/2).
- Shutter as v35: no smear drawn into the drops (`smear_s` 0) and Cycles' own blur at the camera's
  exposure (`shutter_s` 1/500).

| Parameter | Value |
|---|---|
| `rope_fraction` | 0.6 |
| `rope_radius_m`, `rope_thread_share` | 1.7–3.4 mm by flow, 0.7 |
| `rope_length_median_m`, `rope_length_log_sigma`, `rope_length_m` | 0.16, 0.75, clipped 0.025–0.55 |
| `cone_top_width_ratio`, `cone_height_width_ratio`, `pendant_cone_height_width_ratio` | 2.5–4.5, 1.6–2.1, 0.8–1.2 |
| `pendant_diameter_m`, `drop_rope_diameter_ratio` | 3.9–5.1 mm, 1.9 |
| `column_period_s`, `spacing_gamma_shape`, `satellite_fraction` | 35–75 ms, 0.45, 0.8 |

### 4.6 Falling drops
- **Columns:** the drops each thread shed after the start-up, carried on under quadratic air drag to the
  shown moment (`drip_drops.dragged_fall`: dv/dt = g(1 − v²/vt²), vt by Gunn–Kinzer); their sizes and
  shed times are the solver's. Drops released above terminal speed slow towards it. Their current drag
  speed drives flattening, breakup, exposure smear and velocity. A 2 mm drop lags a 3 mm one by ~4 cm
  after 0.3 s (about one gap), and satellites fall well behind. The spacing becomes less regular lower
  down. Wind fans out each column as it falls. A sparse scatter of rain falls between the columns.
- **Shown share:** a rope carrying several mL/s sheds a dense curtain of drops; `shed_drop_share`
  (picture-only, like `render_scale`) shows a random share of them, for long ropes with sparse drops
  between. `heavy_flow_m3_s` (picture-only, `drip_threads.tamed_params`) evens out the ropes: a site wetter
  than it shows its drops and thread width as if it carried that flow, drops in proportion and width by the
  square root (flows spread about 14x, 1-14.5 mL/s in 261116 v49, and above 2-3 mL/s a drip turns into a
  rope and its dense curtain). By default, only columns in the camera view emit shed drops. A shed drop's centre must fall
  inside the frame plus a 5 % margin after wind drift. The threads remain, and the scatter follows the
  retained sheds. Disable `cull_shed_drops` when off-frame drops need to contribute reflections or shadows.
  261116 v46: drops 131,600 → 26,900, render 43 → 2.5 min, scene 1.85 → 0.94 GB, no pop at the frame edge.
- **Shape by the speed a drop has:** flattening scales with the Weber number, so with v². The Beard–Chuang
  axis ratio b/a = 1.075 − 0.075 D[mm] holds at terminal speed (≈ 9 m/s). A drop 0–3 m below an edge moves
  at 2–7 m/s, so it is nearly round in the mean, but it leaves the thread far from round and swings
  prolate–oblate (Becker, Hiller & Kowalewski 1991: nonlinear, prolate swings larger) with τ = R²/5ν
  ≈ 0.3–0.5 s for 2.5–3.5 mm, ≈ 1 s for 4.4 mm: it still wobbles when it reaches the ground.
  Using the terminal ratio makes squat discs, and blurred discs read as boxes.
- Every drop is a smooth closed body: a sphere deformed by its two lowest oscillation modes,
  r = 1 + e2 P2 + e3 P3 (`drip_drops.mode_profile`). e2 sets the axis ratio, e3 the pear: a falling drop's
  flatter base, a fresh drop's tail pointing up towards its pinch-off (`fresh_pear`). A solved piece that has
  gathered into a drop is drawn the same way in a random phase of its post-pinch-off wobble. Never a perfect
  sphere: it reads as a glass bead. Keep the pear small (e3 under about 0.1) and the axis ratio above 0.85:
  a stronger pear reads as a bell or onion dome, and a flatter drop seen from below as a disc. The wobble
  is drawn in its stretched half only (axis ratio up to 1.7), so drops read as upright ovals and teardrops
  as in photographs. The rest of the stretch a photograph shows is the exposure, drawn into the drop (§4.9).
  A drop breaks up in air only above the bag-breakup Weber number,
  ρ_air v² D / γ > 12 (Pilch & Erdman 1987): then it is shown in a stage (disc, bowl, bag, burst). Drips of
  4–5 mm falling a few metres stay far below it. Velocity is a per-vertex attribute
  (water-free-falling-film.md §4.9).

| Parameter | Value |
|---|---|
| `shed_drop_share` | 1 (picture-only; sparse drops under long ropes: about 0.25) |
| `heavy_flow_m3_s` | 0, off (picture-only; 261116 v51: 4e-6) |
| `cull_shed_drops`, `shed_frame_margin` | True, 0.05 of the frame width and height beyond each edge |
| `scatter_diameter_m` | 0.4–2.6 mm, log-uniform |
| `scatter_fraction` | 0.7 of the shed drops |
| Bag-breakup Weber number | 12 |
| Wobble amplitude | 0.6 of the axis ratio, just after pinch-off |

### 4.7 Water on surfaces, one material
Rules for every water mesh that touches a surface (drips, trickles, wet layer, beads):
- **Never inside or flush.** Lift the water `LIFT_M` (0.1 mm) off the surface along its outward normal
  (cone backs 0.3 mm). A thin water body touching or inside an opaque surface traps rays and renders black.
- **Clear underside** on thin water (trickles, bridges, wet layer). The vertices on the surface get
  `water-clearness` = 1, so the water refracts only at its free surface, as real water on a wetted surface
  does. A water-to-air underside meets light near water's critical angle (48.6°) at grazing views and
  traps it: dark or grey patches. Cones are thick enough to keep a full-water back.
- **Outward normals from the solid**, by ray parity on the closed surface (`SurfaceProjector`). Imported
  Rhino surfaces are not wound alike. Turning normals towards the camera fails on faces the camera cannot
  see (a roof top above a street-level camera) and puts water inside them.
- **One material** (`edge_water.edge_water`): clear water, IOR 1.333, roughness 0.012, no absorbing volume
  (thin bodies on a surface render black with one; a 0.3–1 mm film absorbs under 1 % anyway). Shadow rays
  see it as clear glass (Light Path ▸ Is Shadow Ray ▸ Transparent 0.92): Cycles shadow rays stop at
  refracting surfaces and leave the surface under every drop in shadow (caustics.md).

| Parameter | Value |
|---|---|
| `LIFT_M` | 0.0001 m |
| Water | Principled, IOR 1.333, roughness 0.012, tint 0.99, transmission 1 |
| Shadow transparency | 0.92 |

### 4.8 Scale
- Real drips are 4–5 mm. At a few mm per pixel they vanish, so `render_scale` enlarges every water width
  at once (lengths along the fall stay physical). Size it from the shot's mm per pixel on the edge
  (RULES MAT_02): a factor of about 2.7 at 3.3 mm per pixel reads like a close photograph.

### 4.9 Shutter, bounces and highlights
- **The exposure is drawn into the drop:** at 1/1000 s a 3 mm drop at 4 m/s moves 4 mm, more than its own
  size, so a photograph shows it about 2:1 tall, as a crisp capsule with a bright rim. Cycles cannot make
  that: its box-shutter blur of a refractive drop over a bright sky averages the body away, only the middle
  stays opaque and the drop reads as a bar with flat ends (1/750 s already; a box at 1/250 s). So each drop
  and rain drop is split at its centre and pulled apart along its velocity by the distance it falls in
  `smear_s` (`motion_blur.exposure_smear`), picture-only like `render_scale`, and Cycles' own blur is kept
  short (`shutter_s` 1/2500 s) for a soft edge. Rain then reads as short capsules, not dots or bars.
  Test on a border crop of the saved .blend before a full build (reshape the drop islands in place).
- **Bounce limits:** light scattered by a light surface under water is totally reflected at the free
  surface and escapes only after several bounces; Cycles' 4 diffuse / 4 glossy turn wet white grey.
  `edge_water.set_water_bounces` (called by the builder) sets them.
- **Highlights:** under an even overcast sky every drop mirrors the same dull grey; drops and threads read
  grey on grey (brightest drop pixels ~65 % white) where a photograph shows white glints. Water roughness
  0 and a contrast look alone change almost nothing. `water_highlights.water_highlights(scene,
  water_objects, subject_distance_m)`, given edge_drips' streams and drops only (lit rain over a bright sky
  reads as snow, lit surface trickles as bright wires), adds two 8 m disc lights that light only them
  (Cycles light linking) and stay hidden from the camera: one above and behind the camera (a glint on the
  front of each drop, a core line down each thread: most of the effect) and one beyond the drops (a rim),
  plus AgX High Contrast. Building, ground and sky stay as they were. It is a photographer's light, not the
  sky's: use it for the sparkle of a rain photograph (mir's), and leave it off for a soft overcast look.

| Parameter | Value |
|---|---|
| Highlight lights | 8 m discs, 80 kW each (radiance sets the glint: keep power with size); front 3 m behind and 4 m above the camera, back 8 m beyond the drops and 3 m up |
| `smear_s` | 1/1000 (drops and rain) |
| `shutter_s` | 1/2500 |
| Bounces | max 32, diffuse 12, glossy 16, transmission 24 |

### 4.10 Water in the air
A faint field of water between the camera and the edge, for a shot in rain
(`airborne_drops.airborne_drops(scene, shelters, columns, ground_height_m, material, params)`, after the
drips; `columns` are each drip column's top and bottom point).
- **Rain:** 0.3–2 mm drops from the Marshall–Palmer spectrum of the rain rate, each at its terminal speed
  with the breeze, drawn smeared over `smear_s` (§4.9). 80 mm/h holds about 2,800 such drops per m³.
  At 0.3–2 mm they are far smaller than a column's drops and vanish over a bright sky; `rain_size_scale`
  (picture-only, about 1.8) brings the larger ones up to the columns' small drops, so the field blends
  into the columns as in a photograph.
- **Floating droplets:** spray and drizzle of 0.05–0.3 mm that settle at their Stokes speed (cm/s), so they
  move with the air, breeze plus gusts in every direction. Mostly below a pixel: a sparkle, not a shape.
- **Only open air:** none under a shelter (a ray up meets it), none within `column_clearance_m` of a drip
  column, none in front of a column within `screen_clearance_px` of it in the picture. The field must not
  cross the threads.
- **Apart from the roof water:** the field keeps its real rain rate when `EdgeDripParams.rain_mm_h` is raised
  for ropes (§4.2). 261116 v46: 80 mm/h at the defaults beside 640 mm/h roof water, about 29,000 rain and
  20,000 floating drops; over the bright overcast sky, unlit by highlights, they read as fine grey streaks.
- **Very subtle:** over a dark underside the full rain reads as a shower. Show a share of its drops
  (`rain_share`) when the brief wants the field barely there; keep the size spectrum.
- Between `near_m` and `far_m` from the camera: nearer drops are large blurred blobs, farther ones are
  below a pixel.

| Parameter | Value |
|---|---|
| `rain_mm_h`, `rain_diameter_mm` | 80, 0.3–2 |
| `rain_share` | 1 (very subtle: about 0.35) |
| `rain_size_scale` | 1 (blending into the columns: about 1.8) |
| `floating_per_m3`, `floating_diameter_mm` | 2000, 0.05–0.3 log-uniform |
| `breeze_m_s`, `gust_m_s` | (0.5, 0), 0.6 |
| `near_m`, `far_m` | 1.5, 6 |
| `column_clearance_m`, `screen_clearance_px` | 0.05, 14 |

### Generic layers
| Layer | Reference | Note for this material |
|---|---|---|
| Wet areas, beads, thin water layer | wet-surfaces.md §4.3 | grow from the tip and the trickles |
| Leak streaks, dirt | wear/water-marks.md | off by default |
| Clear dielectric | `materials.shared.dielectric` | built once by `edge_water` |
| Velocity blur | water-free-falling-film.md §4.9 | per-vertex `velocity` |

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| All drips on one line along the tip | detachment shares ignored | smooth shares, `wrap` (§4.1) |
| Drips on a smooth nose's inner edge | lowest point taken for the drip line | outward normal-angle contours (§4.1) |
| Drips spread over a kinked edge | kink not found | check the arris angle and the mesh choice (§4.1) |
| Thread bends sideways (S-bend) | cone travels to a thread not below it | plumb axis (§4.4) |
| Thin flags at the top of each cone, long faces across the surface | drip points off the mesh (a drawn tip line) | snap drips onto the surface (§4.4) |
| Air under a cone's collar or contact points on top of a thin sheet | horizontal rings miss the underside or snap to the upper face | wetted back walked over the surface, no walk onto upward faces (§4.4) |
| Bright polygon loop or dark notch at a cone top on an arris | straight faces between contact points on two faces cut the corner | contact line and back from walks over the surface, a walk along the arris on it (§4.4) |
| Cones shrink to a bare thread at a sheet end | the cone top was shrunk until it cleared the roof | keep the full top width; build the back from the roof (§4.4) |
| Thread cuts into the roof below the drip point | axis through the surface point | axis moved out until the thread clears (§4.4) |
| Streams read as icicles, drop chains as cords, rhythm down a stream | drawn streams: tapers, sines, beads by rule | solved threads (§4.5) |
| Flat discs or short cylinders among the drops | a free end drawn from a thin solver cap, or a two-element drop collapsed | ends rounded to a hemisphere, two-element drops held round (§4.5) |
| Drops read as glass beads | perfect spheres | mode shapes, fresh drops in a wobble phase (§4.6) |
| Columns ruled straight down | no wind | wind per column (§4.5) |
| Falling drops read as boxes or flat-ended bars | Cycles blur longer than the drop (1/250–1/750 s), terminal-speed discs | exposure drawn as a smear, short Cycles shutter (§4.9), speed-based shape (§4.6) |
| Drops all round, unlike photographs | no exposure stretch, small wobble | `smear_s` 1/1000, wobble 0.6 (§4.6, §4.9) |
| Drops read as bells or onion domes | pear e3 above about 0.1, flattened drops with a pear | small tail-up pear, axis ratio ≥ 0.85 (§4.6) |
| Small drops far below their thread, gaps that grow too fast | remeshing hands pieces momentum | momentum kept per piece (§4.5) |
| Every stream alike | one flow, steady contact | site flows, slow surges (§4.5) |
| Rain crosses the threads or reads as a shower | field not kept clear, full rain share | column and picture clearance, `rain_share` (§4.10) |
| Black trickles or film | absorbing volume, water inside the surface | no volume, lift (§4.7) |
| Trickles faint and flat, no glints | wound outward; wide with a fixed thickness; start collapsed off a narrow top | inward winding, rivulet width, contact-angle height, start on the surface (§4.3) |
| Dark or grey patches under water | water-to-air underside, low bounce limits | clear underside (§4.7), bounces (§4.9) |
| Water pushed into the roof top | normals turned to the camera | outward normals from the solid (§4.7) |
| Surface under drops near black | shadow rays stopped by refraction | shadow-transparent water (§4.7) |
| Drops sub-pixel, nothing visible | physical size at a few mm per pixel | `render_scale` (§4.8) |

Generic problems that often show up with this material, in troubleshooting.md.
