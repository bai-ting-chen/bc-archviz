# Water edge drips

## 1. Overview
Rain dripping off a roof edge, parapet or any edge in a still image: trickles on the surface, the cone
where water gathers, the thread below it and the drops it sheds, and the wet areas around them. By
default the slender-jet solver gives each visible thread its thinning, breakup, drop sizes and spacing
from the flow.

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
  head=None, solutions=None)` returns `(objects, sites, stats)`. `objects` contains `streams`, `drops`,
  `trickles`, `material` and `threads` (the signed `ThreadSolve` for solved mode). Supply a `ThreadSolve`
  as `solutions=` to reuse it. `sites` supplies a design's own drip points and `head` replaces the cone
  (§4.5).
- `drip_params.EdgeDripParams` takes keyword arguments. `streams='solved'` selects solved threads (§4.5),
  `streams='drawn'` selects drawn ropes (§4.5b), and any other value raises an error.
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
  - `blender -b --python-exit-code 1 --python scripts/controls/water/edge_drips_check.py -- <output-folder>`
    checks the emitted water triangles on kinked, smooth and thin-sheet fixtures. The results identify
    roof crossings by part and give the worst measured collar gap, its ray and the sample count.

Typical call:
```
params = EdgeDripParams()
detach = drip_detachment.detachment([band], outward_xy, world_matrices=[matrix], wrap=params.wrap)
projector = surface_contact.SurfaceProjector.from_object(band, matrix)
objects, sites, stats = edge_drips.edge_drips(detach, ground_z, projector, params)
layout = flow_chart.add_flow_chart(band, matrix, detach)
chart, mask, beads = wet_areas.add_wet_areas(band, matrix, layout, objects['trickles'], objects['material'],
                                             camera_location, params.render_scale)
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
- Pass `wrap=params.wrap` to `drip_detachment.detachment` when computing the region shares.

| Parameter | Value |
|---|---|
| Kink | convex arris between a downward and an outward face, ≥ 30° |
| Smooth shares (tip, belly, bottom) | (1 − wrap, wrap·5/6, wrap/6) |
| `wrap` | 0.3 (gentle curve or light rain: up to ~0.5; tight curve or downpour: ~0.1) |
| `tip_band_m` | 0.015 m of profile below the tip line |

### 4.2 Sites
- Clustered along the edge (wet and dry stretches), never closer than the Rayleigh–Taylor spacing of
  drips hanging from a film, 2π√2·ℓc ≈ 24 mm (ℓc = 2.7 mm, water's capillary length).
- **Flow from the rain** (`drainage_flow`, used when `catchment_run_m` > 0): each site carries rain rate ×
  drained edge width × horizontal roof run × an unevenness multiplier (lognormal about 1, σ
  `flow_log_sigma`, clipped to `flow_unevenness_clip`). The boundaries are midpoints between neighbours
  and the physical ends of the edge; `gather_reach_m` caps each side's reach, and water beyond it is left
  to diffuse drainage. Cut a section, follow the roof's fall and measure the
  horizontal run that drains over the edge. `rain_mm_h` sets the roof water independently of the airborne
  rain (§4.10). Zero rain gives a dry edge in catchment mode.
- **Regions by flow on a smooth nose:** thin flows wrap further round a curve (Duez et al. 2010), so the
  sites with the least water leave from the bottom edge and the belly, in the detachment's shares
  (`drip_sites.regions_by_flow`). Without a catchment, flows are drawn about `flow_median_m3_s` (belly sites
  0.4 and bottom sites 0.15 of a tip site's) and regions at random. A design's own drip points: `sites=`.
- A wetted contact radius grows with the flow (relative to the median).
- **Flow per site sets the regime.** A low flow drips. More water through the same contact can sustain
  a continuous thread (§4.5). Use the solved lengths to judge whether the catchment supports ropes.
  Check the shed count in the build stats before a full render (§4.6).

| Parameter | Value |
|---|---|
| `sites_per_m` | 7.2 per metre |
| `min_spacing_m` | 0.024 m |
| `cluster_length_m` | 0.65 m |
| `rain_mm_h`, `catchment_run_m` | 80 mm/h, 0 m (use `flow_median_m3_s`) |
| `flow_log_sigma`, `flow_unevenness_clip` | 0.65, (0.4, 2.5) |
| `gather_reach_m` | 0.07 m (0 lets a site gather to its strip boundaries) |
| `flow_median_m3_s` | 2.5 mL/s (without a catchment) |
| `contact_radius_m` | 2.5–4.5 mm, by flow |

### 4.2b Profiled sheets: one site per valley
Rain on a corrugated or trapezoidal sheet gathers in the valleys and leaves the cut low end at each valley's
lowest point, on the end's bottom arris (a kinked edge). `valley_drips.valley_edge_drips(sheets,
ground_height_m, params, downhill_xy)` builds every sheet's drips (closed solids falling towards the plan
direction `downhill_xy`) and solves all their threads in one pool. It returns per-sheet stats, each drip
column (site and ground point, for `airborne_drops`) and the water material.
- `sheet_valleys`: the end's lower outline, its valley bottoms (at least 20 mm below the crests either
  side) and side laps (valleys of two sheets within 30 mm: the lower sheet's arris keeps the drip).
- Each valley carries the rain that falls on the horizontal footprint of its strip. Measure its run in
  plan along `downhill_xy` and use the sheet's actual across-coordinate bounds for the outer strips (§4.2).
- The valley's rivulet follows the sloping surface and forms the head of its thread (§4.4b).

| Parameter | Value |
|---|---|
| `flow_log_sigma`, `flow_unevenness_clip` | per §4.2 |
| Contact radius | the rivulet's own section, √(A/π) |

### 4.3 Surface trickles
- Each trickle follows the fall line from `roof_backrun_m` over the top, round the nose, to its drip point,
  laid onto the actual surface. Width necks and pools (0.3–2×), meander a few mm, and about a third of
  the long ones have a dry gap.
- Thin closed water shells with a lens cross-section, thinnest at the edges. Full water along the crown,
  fading to clear towards the edges. The underside is clear (§4.7).
- **Wound inward** for highlights. Cycles treats the roof side as water and the trickle as air. The
  reversed optical interface gives the crown and edges highlights through total internal reflection.
- **Width** follows the rivulet flow and scales with `render_scale`. **Height** comes from the contact
  angle, h = w/2 · tan(θ/2). Choose the angle for the wet surface. `trickle_edge_fade_power` above 1
  (picture-only) keeps full water nearer the edges.
- **Start on the surface:** the path starts `roof_backrun_m` back over the top; where the top is narrower,
  the trickle starts where the path first lies within 2 mm of the surface. This avoids collapsed rings
  where several off-surface points snap to one spot.
- **Wet bridges:** about two thirds of neighbouring tip drips 24–85 mm apart are joined along the edge by a
  thin lens (0.8 × 0.3 mm) hanging from one cone shoulder to the next, sagging like a 2-D wall meniscus
  (x/lc = acosh(2 lc/h) − √(4 − h²/lc²), lc = 2.7 mm × `render_scale`).

| Parameter | Value |
|---|---|
| `roof_backrun_m` | 0.30 (out of view) |
| `trickle_meander_m` | 0.006 |
| `trickle_width_factors` | 0.3–2.0 × the mean width |
| `trickle_width_m` | 1.5–3 mm by flow (× `render_scale`) |
| `trickle_contact_angle_deg` | 28° (glazed ceramic) |
| `trickle_edge_fade_power` | 1 (picture-only) |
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
The solver gives the attached thread its thinning, free end and breakup. It also supplies the volume
and release time of each detached drop.
- **Model:** the slender-jet equations (Eggers & Dupont 1994) with full curvature, on Lagrangian elements
  of fixed volume: inertia, gravity, viscosity and surface tension. The thread leaves the contact at the
  contact radius with the site's flow; a small random disturbance there (`jet_disturbance`, 24 modes of
  8–250 Hz) seeds the capillary breakup. Necks below 0.06 mm pinch; tips that close in on each other
  merge; free ends are sphere caps; a drop of one or two elements is held round.
- **Each thread its own flow history:** the flow at the contact surges slowly (`jet_pulse`, `jet_pulse_hz`:
  roll waves in the rivulet that feeds it), so a thread swells and thins along its length and no two
  threads look alike. The sites have their own flows too (catchment and unevenness, §4.2). Choose
  `jet_disturbance` from the contact conditions. A stronger disturbance breaks the thread sooner.
- **Wind per column** (`drip_wind`): each column draws its own wind from `wind_m_s` (0: sheltered, plumb).
  Water at depth d left the contact t = √(2d/g) ago and has been dragged towards the wind since,
  drift = w (t − τ(1 − e^(−t/τ))), τ ≈ 0.6 s; each parcel feels the gust of the middle of its fall, so a
  column bends where the gusts changed. The cone on the surface stays put; drops carry the sideways speed
  in their blur.
- **Throw per column:** water leaves the edge with a little sideways speed of its own (the gathering
  flow's run, mostly lost in the wrap), drawn from `throw_m_s` about the edge's outward direction
  (± `throw_spread_deg`). Drift = u t, a parabola bent most near the edge. Choose the throw from the
  sideways displacement visible over the fall.
- **Remeshing keeps each piece's momentum.** Merging, splitting and capping move water between nodes; after
  each change a piece's speeds are shifted evenly back to the momentum it had, on the solver's own node
  masses (a cap rides on its base node). A thread that catches a drop keeps their combined momentum.
  Shed pieces retain their centre and volume if remeshing has left any element backwards.
- **Solver checks.** `slender_jet_check.py` compares thinning with Bernoulli including capillary pressure,
  breakup diameter with Rayleigh's 1.89 jet diameters, and slow-drip diameter with Tate's law using the
  Harkins–Brown correction. The one-dimensional approximation overpredicts slow-drip diameter.
- **Shown moment:** each site is solved from a start-up column for `warm_up_s` plus the fall time of its
  drops to the ground, each to its own moment (up to 80 ms apart), so no two threads share a phase. Pieces
  within `solved_depth_m` are shown as solved (rings by their profile, the ends rounded to at least a
  hemisphere by the volume above them). The ground clips the displayed profiles on short falls. Below
  the solved depth the pieces fall on as drops (§4.6).
- **Solve mask:** test each site's column segment against the camera frame. An off-view site borrows the
  solution of the in-view site with the closest flow. With no camera or no in-view sites, solve them all.
  For several edges, snap each edge's sites (`edge_drips.snap_sites`), get each mask with
  `edge_drips.sites_in_view`, and pass the sets to `drip_threads.solve_thread_sets` for one worker pool.
  Supply each returned `ThreadSolve` to `edge_drips(..., solutions=...)` on its edge, with the same snapped
  sites: `edge_drips` does not snap supplied sites again, since a second snap can move a site to a
  neighbouring face.
- **Reuse:** `drip_threads.solve_signature(sites, ground_height_m, params, in_view)` takes the ordered
  snapped sites, solver jobs, effective solve mask and solver revision. It excludes picture controls.
  Persist the entire `ThreadSolve` including its signature. `edge_drips` verifies the signature against
  the current inputs and asks for a fresh solve if it is missing or different. To show a subset, pass the
  kept sites in their original order with `solve.select(kept)`; the selection keeps the full solve's
  signature, so donors outside the subset still count. See validation.md › One round.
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
| `thread_width_scale` | 1 (above 1 widens the braid, below 1 thins it) |
| `jet_disturbance` | 0.01–0.06 of the contact speed, log-uniform |
| `jet_pulse`, `jet_pulse_hz` | 0.2–0.4 of the flow, 0.5–3 Hz log-uniform, per thread |
| `wind_m_s`, `wind_direction_deg`, `wind_direction_spread_deg`, `wind_gust` | (0, 0) m/s (off), 0°, 25°, 0.5 |
| `throw_m_s`, `throw_spread_deg` | (0, 0) m/s (off), 45° |
| `warm_up_s` | 0.35 s |
| `solved_depth_m` | 0.3 m |
| `solve_workers` | 0 (all cores but one) |

### 4.5b Drawn ropes
`streams='drawn'` (`drawn_drips`, `drip_streams`): per site a cone, a rope or a single forming drop, and a
column of drops sized from ranges (`EdgeDripParams.drawn`). Use drawn ropes for a look outside the
solver's range. For physically fed threads, use the rain and measured catchment (§4.2).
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
- For blur from Cycles alone, set `smear_s=0` and set `shutter_s` to the camera exposure (§4.9).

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
  shown moment (`drip_drops.dragged_fall`: dv/dt = g(1 − v²/vt²), vt from `terminal_speed_m_s`); their sizes and
  shed times are the solver's. Drops released above terminal speed slow towards it. Their current drag
  speed drives flattening, breakup, exposure smear and velocity. Small drops lag, so the spacing becomes
  less regular lower down. Wind fans out each column as it falls. A sparse scatter falls between columns.
- **Shown share:** a rope carrying several mL/s sheds a dense curtain of drops; `shed_drop_share`
  (picture-only, like `render_scale`) shows a random share of them, for long ropes with sparse drops
  between. `heavy_flow_m3_s` (picture-only, `drip_threads.tamed_params`) evens out the ropes: a site wetter
  than it scales the shown drop count by the cutoff divided by the site's flow, and the thread width
  by the square root of that ratio. Choose the cutoff from the flow of a column with the desired weight.
  Each shed drop keeps its random shape and placement as the share
  changes. Frame culling tests each drop's centre after drift, against the frame plus `shed_frame_margin`.
  Scatter count follows the retained sheds. Disable `cull_shed_drops` to include off-frame drops in
  reflections and shadows.
- **Shape by the speed a drop has:** flattening scales with the Weber number, so with v². The Beard–Chuang
  axis ratio b/a = 1.075 − 0.075 D[mm] holds at terminal speed (≈ 9 m/s). A drop 0–3 m below an edge moves
  at 2–7 m/s, so it is nearly round in the mean, but it leaves the thread far from round and swings
  prolate–oblate (Becker, Hiller & Kowalewski 1991: nonlinear, prolate swings larger) with τ = R²/5ν
  ≈ 0.3–0.5 s for 2.5–3.5 mm, ≈ 1 s for 4.4 mm: it still wobbles when it reaches the ground.
  Using the terminal ratio makes squat discs, and blurred discs read as boxes.
- Ordinary drops below 1 mm in diameter are spheres before exposure smear. Larger drops deform the
  sphere with its two lowest oscillation modes,
  r = 1 + e2 P2 + e3 P3 (`drip_drops.mode_profile`). e2 sets the axis ratio, e3 the pear: a falling drop's
  flatter base, a fresh drop's tail pointing up towards its pinch-off (`fresh_pear`). A solved piece that has
  gathered into a drop is drawn the same way in a random phase of its post-pinch-off wobble. Keep the
  pear small (e3 under about 0.1) and the axis ratio above 0.85:
  a stronger pear reads as a bell or onion dome, and a flatter drop seen from below as a disc. The wobble
  is drawn in its stretched half only (axis ratio up to 1.7), so drops read as upright ovals and teardrops
  as in photographs. The rest of the stretch a photograph shows is the exposure, drawn into the drop (§4.9).
  A drop breaks up in air only above the bag-breakup Weber number,
  ρ_air v² D / γ > 12 (Pilch & Erdman 1987): then it is shown in a stage (disc, bowl, bag, burst). Drips of
  4–5 mm falling a few metres stay far below it. Velocity is a per-vertex attribute
  (water-free-falling-film.md §4.9).

| Parameter | Value |
|---|---|
| `shed_drop_share` | 1 (picture-only, lower it to thin dense columns) |
| `heavy_flow_m3_s` | 0 m³/s (off, picture-only) |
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
- `render_scale` defaults to 1 and enlarges water widths while keeping fall lengths physical. Measure
  mm per pixel on the edge, then choose the smallest enlargement that resolves the intended details in
  native pixels (RULES MAT_02).

### 4.9 Shutter, bounces and highlights
- **Exposure smear** elongates each drop along its velocity by the distance travelled in
  `smear_s` (`motion_blur.exposure_smear`). For shed drops, vertical velocity keeps its drag-solved fall
  speed and horizontal velocity adds the drift. Cycles' own blur (`shutter_s`) gives a soft edge.
  Test on a border crop of the saved .blend before a full build (reshape the drop islands in place).
- **Bounce limits:** light scattered by a light surface under water is totally reflected at the free
  surface and escapes only after several bounces; Cycles' 4 diffuse / 4 glossy turn wet white grey.
  `edge_water.set_water_bounces` (called by the builder) sets them.
- **Highlights:** `water_highlights.water_highlights(scene, water_objects, subject_distance_m)` adds
  two lights hidden from the camera and linked to the given streams and drops in Cycles. One puts a glint
  on the front of each drop and a core line down each thread. The other rims them from behind. The
  default `contrast=True` also applies AgX High Contrast to the entire scene. Pass `contrast=False` to
  keep the current view look. Link the falling water only so the light does not turn rain or trickles
  into bright specks or wires.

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
  with the breeze, drawn smeared over `smear_s` (§4.9). Set `rain_mm_h=0` for a field of floating droplets.
  `rain_size_scale` sets their display widths. Raise it when the rain should resolve at the scale of the
  columns' smaller drops.
- **Floating droplets:** spray and drizzle of 0.05–0.3 mm. Settling uses the same terminal-speed model
  as shed drops, with the breeze and gusts in every direction added to the velocity. Most are below a pixel.
- **Only open air:** none under a shelter (a ray up meets it), none within `column_clearance_m` of a drip
  column, none in front of a column within `screen_clearance_px` of it in the picture. The field must not
  cross the threads.
- **Apart from the roof water:** choose the rain rate in the air for the weather in the shot (§4.2).
- **Very subtle:** over a dark underside the full rain reads as a shower. Show a share of its drops
  (`rain_share`) when the brief wants the field barely there; keep the size spectrum.
- The field uses Blender's camera frame with sensor fit, pixel aspect, shift and perspective or orthographic
  projection. It fills the depth between `near_m` and `far_m` within the camera's clip range. Nearer drops read as large blurred blobs,
  while farther ones fall below a pixel.

| Parameter | Value |
|---|---|
| `rain_mm_h`, `rain_diameter_mm` | 80 mm/h, 0.3–2 mm |
| `rain_share` | 1 (lower for a subtler field) |
| `rain_size_scale` | 1 (raise to bring drops nearer to the columns' drop size) |
| `floating_per_m3`, `floating_diameter_mm` | 2000/m³, 0.05–0.3 mm log-uniform |
| `breeze_m_s`, `gust_m_s` | (0.5, 0) m/s, 0.6 m/s |
| `near_m`, `far_m` | 1.5 m, 6 m |
| `column_clearance_m`, `screen_clearance_px` | 0.05 m, 14 px |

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
