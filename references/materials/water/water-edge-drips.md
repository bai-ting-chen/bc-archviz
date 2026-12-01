# Water edge drips

## 1. Overview
Rain dripping off a roof edge, parapet or any edge in a still image: trickles on the surface, the cone
where water gathers, short streams and drop chains below, and the wet areas around them.

**Use when:** water leaves an edge at separate drip points. A continuous sheet off a lip:
water-free-falling-film.md. Motion: these are stills only (no simulation).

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
 │ 5 Streams          → rope rings, bulb      Clear dielectric               │
 │ 6 Falling drops    → drop meshes, velocity           → shared/dielectric   │
 │ 7 Water on surfaces, one material          Velocity blur                  │
 │ 8 Scale            → render_scale                    → water-free-falling- │
 │ 9 Shutter, bounces → scene                             film.md §4.9        │
 └───────────────────────────────────────────────────────────────────────────┘
 edge meshes ─► detachment (1) ─► sites (2) ─► per site: cone (4) + stream (5), settled on the surface (7)
             ─► drop columns + scatter (6) ─► velocity attribute ─► Cycles deformation blur (9)
 sites ─► trickles (3) ─► wet mask ─► thin water layer + beads + faint darkening (wet-surfaces.md §4.3)
```

- Every water mesh shares one material (§4.7); meshes that lie on a surface carry `water-clearness`.
- Dirt is off by default; add leak streaks with wear/water-marks.md when the brief asks for them.

## 3. Code
- Builder: `scripts/blender/materials/water/edge_drips.py`,
  `edge_drips(detach, ground_height_m, projector, params=None, collection=None, name='edge-drips')`
  returns `(objects, sites, stats)`; objects: `streams`, `drops`, `trickles`, `material`.
- Parameters: `drip_params.EdgeDripParams` (every number in §4, physical sizes, `render_scale`).
- Layers, one module each in `scripts/blender/materials/water/`: `drip_detachment.py` (§4.1),
  `drip_sites.py` (§4.2), `surface_trickles.py` (§4.3), `drip_cones.py` and `surface_walk.py` (§4.4), `drip_streams.py` (§4.5),
  `drip_drops.py` (§4.6), `surface_contact.py` and `edge_water.py` (§4.7). Profile contours:
  `drip_line.py`.
- Surface: `surface_contact.SurfaceProjector.from_object(surface, matrix)` of the closed surface the water
  hangs from (a solid or closed polysurface).
- Wet areas: `scripts/blender/effects/flow_chart.py` (`add_flow_chart`), `effects/wet_areas.py`
  (`add_wet_areas`), `effects/wet_water_layer.py` (`add_wet_water_layer`) (wet-surfaces.md §4.3).
- Control: `scripts/controls/water/edge_drips_check.py`; headless
  `blender -b --python-exit-code 1 --python edge_drips_check.py -- <output-folder>`. It sweeps a kinked
  and a smooth profile around a rounded L and checks every rule of §4 (no render).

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
- The wettest share carries a stream (rope); the others carry a single forming drop.

| Parameter | Value |
|---|---|
| `sites_per_m` | 7.2 |
| `min_spacing_m` | 0.024 |
| `cluster_length_m` | 0.65 |
| `rope_fraction` | 0.6 |
| `rope_radius_m` (neck, physical) | 1.7–3.4 mm, by flow |

### 4.3 Surface trickles
- Each trickle follows the fall line from `roof_backrun_m` over the top, round the nose, to its drip point,
  laid onto the actual surface. Width necks and pools (0.3–2×), meander a few mm, and about a third of
  the long ones have a dry gap.
- Thin closed water shells with a lens cross-section, thinnest at the edges. The top is at most 63 % water,
  fading to clear towards the edges, and the underside is clear (§4.7): full water over a light surface
  reads as dark lines. A coat on the surface material instead is a reflection, not water, and reads as no
  water at all.
- **Wet bridges:** about two thirds of neighbouring tip drips 24–85 mm apart are joined along the edge by a
  thin lens (0.8 × 0.3 mm) hanging from one cone shoulder to the next, sagging like a 2-D wall meniscus
  (x/lc = acosh(2 lc/h) − √(4 − h²/lc²), lc = 2.7 mm × `render_scale`).

| Parameter | Value |
|---|---|
| `roof_backrun_m` | 0.30 (out of view) |
| `trickle_meander_m` | 0.006 |
| `trickle_width_factors` | 0.3–2.0 × the neck width |
| `trickle_thickness_m` | 0.0006 (0.3–1 mm, thinner where steep) |
| Water share of a trickle's top | 0.63 at the crown (`surface_contact.THIN_WATER_SHARE`) |
| Wet bridges | 65 % of tip pairs 24–85 mm apart; sag up to 1.4 lc |

### 4.4 Cones
- The cone hangs on a **vertical axis** through the drip point: once water leaves the surface only gravity
  moves it. A cone that travels sideways to its stream reads as an S-bend.
- **Wetted back from the roof itself.** Water spreads from the drip point over the surface by the top
  radius, measured along the surface: 24 straightest walks over the mesh (`surface_walk`), each turning
  over an edge as if the faces were unfolded. A walk that starts along an arris follows the arris. The
  cone's back is the roof inside that contact line, lifted 0.1 mm (§4.7). It follows every face and arris
  under it, so the cone is glued on all round and no face of it cuts into the roof. Faces of the back
  that dip toward the surface over a crease are raised to the lift.
- **Contact line:** where the walks end. It crosses an arris with points on it. Water does not climb onto
  faces turned up (normal z > 0.5), so on a thin sheet it wets the end face up to the top arris and stops.
  The cone keeps its full top width; never shrink it to clear the roof.
- **Concave flank:** each column descends from its contact point to the neck. Its horizontal offset from
  the neck vertex falls as (1 − d/H)^p, and it turns from where it leaves the surface to the neck
  vertex's angle. This is the quasi-static profile (Young–Laplace with gravity, Bashforth–Adams).
- **Collar and back:** the collar stays outside the tangent plane at each column's contact point (water
  leaves a surface along it; near a convex edge nothing outside that plane is solid). Below the collar,
  where the cone or stream meets a face, it rests against it 0.3 mm off, a flat, full-water back.
- **Drips leave from the surface itself.** A drawn tip line can sit off the mesh; each drip point is
  snapped onto the surface, or the cone hangs in the air and its top ring reaches back as a flag.
- The cone's neck equals the stream's thread, so the stream continues at the cone's width.
- Belly and bottom sites get smaller cones: less water reaches them.

| Parameter | Value |
|---|---|
| `cone_top_width_ratio` | 2.5–4.5 × the neck (× 0.65 belly, × 0.3 bottom, between the limits) |
| `cone_height_width_ratio` | 1.6–2.1 × the top width (rope sites) |
| `pendant_cone_height_width_ratio` | 0.8–1.2 × the top width (single forming drops) |
| `cone_flank_power` | 2 |
| Wetted-back lift, back floor below the collar | 0.1 mm, 0.3 mm |
| Collar (no lumps) | top 37 % of the cone |

Typical tip rope cone, measured at `render_scale` 2.67: top ≈ 36 mm wide, neck ≈ 10–11 mm, height ≈ 67 mm.

### 4.5 Streams
What separates running water from an icicle in a still frame:
- **No long taper.** A dripping-edge rope is a short-lived thread pulled down by the drop forming at its
  end, about equally thick along its length: it continues at the cone's neck width and is at most 15 %
  thinner at its end. A steady jet's thinning gives the icicle cone.
- **No point at the end.** Surface tension pulls a free thread end into a rounded bulb (the next drop) with
  a slight neck above it (Taylor–Culick retraction; Plateau: drop ≈ 1.9 × thread width). A sharp cone
  exists only for milliseconds at pinch-off (18° pinch-off cone, Castrejón-Pita et al. 2012).
- **Irregular lumps.** Each wave is smooth random noise along the stream (`seeded_noise`), never a sine:
  sines repeat, and a wave whose phase turns with depth traces a helix (swirls). Mode 0 swells and necks,
  mode 2 flattens into a ribbon, mode 3 makes lopsided lumps; each has a fixed orientation round the stream.
  Lumps are short (half-length 0.5–2.5 thread radii) and start below the cone's collar, which clings to
  the surface.
- **Sway in one vertical plane** per stream; a circular sway is a corkscrew.
- **Variety:** lumpiness per stream from nearly smooth to lumpy; some ropes break off early; the end of
  some breaks into 1–3 joined round beads, each its own size (0.75–1.25×), at random gaps around the
  Plateau–Rayleigh spacing (≈ 9 thread radii, 7–11 per gap). Only the forming beads hang together:
  above them the thread is whole, below them the drops have separated (§4.6). One rope in five divides into two strands (0.7 × the radius) that part sideways along the edge and rejoin.
- A longer shutter does not make streams read as water: a steady stream has the same shape at every
  instant, so blur along its axis changes nothing.

| Parameter | Value |
|---|---|
| `rope_length_m` | lognormal around 0.16 m, 0.025–0.55 |
| `rope_thread_share` | 0.7 (thread and cone neck radius / `rope_radius_m`) |
| `rope_remaining_taper` | 0.15 |
| `rope_wave_amplitudes` (modes 0, 0, 2, 3) | 0.22, 0.12, 0.12, 0.07 × radius |
| `rope_strength_median`, range | 0.7, 0.15–1.2 |
| `rope_sway_in_radii` | 0.6 |
| `shortened_rope_share`, kept | 0.4, 30–85 % of the length |
| `chain_rope_share`, `chain_bead_count` | 0.45, 1–3 joined beads at the rope end |
| `bulb_radius_range` | 1.5–2.1 × the thread radius |
| `split_rope_share` | 0.2 |

### 4.6 Falling drops
- Columns leave each stream end at irregular (gamma) intervals and accelerate, v = √(v0² + 2gd); satellites
  sit between the main drops; a sparse scatter of rain falls between the columns.
- **Terminal drop:** every rope has the drop that just pinched off its full length hanging 0.9 of a
  diameter below it, also under a shortened rope.
- **Shape by the speed a drop has:** flattening scales with the Weber number, so with v². The Beard–Chuang
  axis ratio b/a = 1.075 − 0.075 D[mm] holds at terminal speed (≈ 9 m/s). A drop 0–3 m below an edge moves
  at 2–7 m/s, so it is nearly round and wobbles after pinch-off; the wobble decays with τ = R²/5ν ≈ 1 s for a 4.4 mm drop.
  Using the terminal ratio makes squat discs, and blurred discs read as boxes.
- Every drop is a smooth closed body (an oblate drop with a softly flattened base, a prolate one narrowing
  towards its pinch-off side). The largest, deepest drops show bag-breakup stages: disc, bowl, bag, burst.
- Drop size: 1.9 × the thread width at the stream end, thinned by the fall (r ∝ v^−½). Velocity is a
  per-vertex attribute (water-free-falling-film.md §4.9).

| Parameter | Value |
|---|---|
| `pendant_diameter_m` (single drops, physical) | 3.9–5.1 mm |
| `drop_rope_diameter_ratio` | 1.9 |
| `column_period_s` | 0.035–0.075 |
| `breakup_share` | 2.5 % of drops |
| Wobble amplitude | 0.35 of the axis ratio, just after pinch-off |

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

### 4.9 Shutter and bounces
- **1/500 s:** drops read as short ovals and teardrops with a highlight. At 1/250 s a drop at 5.5 m/s moves
  22 mm while the shutter is open and its bright rim smears into two lines with flat ends (boxes); at
  1/1000 s drops freeze into still beads. `edge_drips` sets the scene's shutter from `params.shutter_s`.
- **Bounce limits:** light scattered by a light surface under water is totally reflected at the free
  surface and escapes only after several bounces; Cycles' 4 diffuse / 4 glossy turn wet white grey.
  `edge_water.set_water_bounces` (called by the builder) sets them.

| Parameter | Value |
|---|---|
| `shutter_s` | 1/500 |
| Bounces | max 32, diffuse 12, glossy 16, transmission 24 |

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
| Stream bends sideways (S-bend) | cone travels to a stream not below it | vertical axis through the drip point (§4.4) |
| Thin flags at the top of each cone, long faces across the surface | drip points off the mesh (a drawn tip line) | snap drips onto the surface (§4.4) |
| Air under a cone's collar or contact points on top of a thin sheet | horizontal rings miss the underside or snap to the upper face | wetted back walked over the surface, no walk onto upward faces (§4.4) |
| Bright polygon loop or dark notch at a cone top on an arris | straight faces between contact points on two faces cut the corner | contact line and back from walks over the surface, a walk along the arris on it (§4.4) |
| Cones shrink to a bare thread at a sheet end | the cone top was shrunk until it cleared the roof | keep the full top width; build the back from the roof (§4.4) |
| Cone tops too big, cone on a thin thread | neck at the rope radius, thread pinched below it | neck = thread (`rope_thread_share`), smaller top ratio (§4.4) |
| Disc on a stem at the cone top | free-fall thinning law in the cone | concave quasi-static flank (§4.4) |
| Streams read as icicles | long taper, pointed ends, long unbroken ropes | no taper, bulb end, shortened ropes, chains, split strands (§4.5) |
| Repeating rhythm down a stream | sine waves | random-noise waves (§4.5) |
| Drop chain reads as a twisted cord | a long chain of joined beads (not seen in nature), evenly spaced by a sine | 1–3 round beads at the rope end, random gaps, a size per bead (§4.5) |
| Swirls, corkscrews | phase turning with depth, circular sway | fixed wave orientation, planar sway (§4.5) |
| Falling drops read as boxes | 1/250 s blur, terminal-speed discs | 1/500 s (§4.9), speed-based shape (§4.6) |
| Black trickles or film | absorbing volume, water inside the surface | no volume, lift (§4.7) |
| Trickles read as dark heavy lines | full water at the crown | top at most 63 % water (§4.3) |
| Dark or grey patches under water | water-to-air underside, low bounce limits | clear underside (§4.7), bounces (§4.9) |
| Water pushed into the roof top | normals turned to the camera | outward normals from the solid (§4.7) |
| Surface under drops near black | shadow rays stopped by refraction | shadow-transparent water (§4.7) |
| Drops sub-pixel, nothing visible | physical size at a few mm per pixel | `render_scale` (§4.8) |

Generic problems that often show up with this material, in troubleshooting.md.
