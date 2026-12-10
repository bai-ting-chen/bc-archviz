# Condensation

## 1. Overview
Water condensed out of warm, humid air onto glass, sealed walls and ceilings: the field of drops, the streams
that start from merged drops, the fogged pane, the damp wall under the drops, and drops falling from a ceiling
into a pool.

**Use when:** the water comes out of the air. Water that lands or flows from a source: `references/effects/wet-surfaces.md`;
dried deposits: `references/effects/wear/water-marks.md`.

## 2. Layers and node-editor diagram
```
 ┌─ CONDENSATION — PROCEDURE DIAGRAM ───────────────────────────────────────────────┐
 │ 1 Simulate (host)    one run per surface ─► .npz (drops, tracks, falls)          │
 │   ▼                                                                              │
 │ 2 Flat preview       .png: judge the pattern before any render                   │
 │   ▼                                                                              │
 │ 3 Surface frame      empty at the lower left corner, z out of the wet side       │
 │   ▼                                                                              │
 │ 4 Drops and masks    caps ─► geometry;  mask image R cover, G fog, B stream      │
 │   ▼                                                                              │
 │ 5 Materials          glass: fog ─► Roughness, under a drop ─► IOR                │
 │                      wall: stream ─► film, cover ─► damp ─► wet look             │
 │   ▼                                                                              │
 │ 6 Ceiling drips      falls ─► drops in the air; rings ─► pool mesh heights       │
 │   ▼                                                                              │
 │ 7 Drops-only lights  linked to the drops, hidden from the camera                 │
 │   ▼                                                                              │
 │ 8 Size for the view  picture scale ─► back to 1 for a view from across a room    │
 └──────────────────────────────────────────────────────────────────────────────────┘
```
- One model makes both the drops and the streams: a stream is a merged drop that slid, so it always has a
  source, and its track holds a younger, finer generation of drops.
- Switches (RULES MAT_05): drops (skip `build_drops`), fog (`fogged_glass(fog=False)`), stream masks (fog
  channel to 1 and stream channel to 0 before `mask_image`; the swept gaps stay, they are geometry), the
  water-to-glass interface (`drop_interface=False`), drips and lights (skip steps 6 and 7).

## 3. Code
- `scripts/blender/effects/condensation_simulation.py` (`effects.condensation_simulation`, numpy only, host or
  Blender): `CondensationParams`, `simulate(params, report=print)`, `enlarged(params, picture_scale)`,
  `save(result, path)`, `load(path)`, `cap_volume_factor(contact_angle_deg)`.
- `scripts/scene/condensation_simulate.py <output-folder> <name> [key=value ...]` (MCP venv python): runs one
  surface, writes `<name>.npz` and the flat preview `<name>.png`; `picture_scale=` enlarges the water.
- `scripts/blender/effects/condensation_surface.py` (`effects.condensation_surface`): `surface_frame`,
  `bake_masks`, `mask_image`, `build_drops`, `fogged_glass`, `wall_wet_mask`, `wet_look`, `drop_highlights`.
- `scripts/blender/effects/condensation_drips.py` (`effects.condensation_drips`): `DripParams`, `recent_falls`,
  `add_rings`, `build_falling_drops`.
- Control: `scripts/controls/effects/condensation_check.py`. Plain python checks the model's rules (footprints,
  tracks, elongation, `enlarged`, ceiling falls, a slider held below its stop radius); in Blender it also builds
  drops, mask and both materials for a 1 x 1 m surface and counts objects, attributes and nodes.
- Feature-off renders (RULES VAL_01): one switch of §2 at a time against a repeat render. The stream masks
  change only the tracks: judge their 99th percentile difference, not the mean.

## 4. Instructions and parameters
Values are starting points; size them from the shot (RULES MAT_02).

Conditions: drops and runs need a surface below the dew point (a bath at 35 °C and 90 % humidity: about 33 °C,
nearly every surface) that does not absorb the water. Bare lime plaster takes up about 0.3 kg m⁻² s⁻⁰·⁵
(Melada), far more than condenses: it stays matt and only darkens. A wall with drops and runs is painted,
sealed or saturated.

1. **Simulate on the host.** One run per surface, x along it and y up, lengths in metres. Run surfaces side by
   side as separate processes. The model's rules:
   - New drops of the smallest radius appear on bare surface every step; merging frees surface, so every size
     is present at once, n(R) ~ R^-2.7 (Beysens 2006; Stevens et al. 2019).
   - Every drop's contact radius grows by a fixed step, more on colder patches; with merging the mean radius
     grows linearly in time (Beysens 2006). The patch pattern stands for uneven cooling (declared, RULES REN_01).
   - Overlapping footprints merge: volume kept, the new drop at the centre of mass (Stevens 2019; Mirafiori et
     al. 2024; Bouillant et al. 2025). A merge that reaches a third drop merges in the next step. The merged
     footprint keeps the spread of its parents, at most 2 : 1, and rounds off as it grows (pinned contact
     line, set by eye).
   - Past its slide radius a drop slides down, swallows what it touches, grows to about one capillary length,
     sheds the rest, leaves beads and a nearly dry track about 5.3 mm wide, and stops when it has shrunk
     (Leonard and Vandewalle 2025; Le Grand et al. 2005 for the beads; Kaneda et al. 1993 for the stop).
   - The swept track is bare again and refills with a finer generation (Leonard and Vandewalle 2025).
   - On a ceiling (`hanging=True`) a drop past its slide radius falls instead, leaves a small drop behind and
     the fall is recorded; there are no tracks.
   - Streams start high: drops lower down are swept before they grow large (Leonard 2025; Mirafiori 2024), and
     humid air gathers under the ceiling. `growth_fall_to_bottom` lowers growth towards the bottom edge (set by eye).

   | Parameter | Glass | Sealed wall | Based on |
   |---|---|---|---|
   | `contact_angle_deg` | 60 | 50 | handled glass 40–90 (Beysens 2006); matt acrylic paint 50, measured (Nikulina et al. 2024) |
   | `smallest_radius_m` | 0.12 mm | 0.15 mm | the finest drop kept as geometry; finer ones are the fog (MAT_02, set by cost) |
   | `slide_radius_m`, `slide_radius_spread` | 3.4 mm, 0.18 | 3.6 mm, 0.18 | set by eye so merged drops reach 6–7 mm across as in macro photos; measured 1.0–1.8 mm on acrylic (Leonard 2025), derived 2.5 mm for hydrophilic glass |
   | `largest_slider_radius_m` | 2.7 mm | 2.7 mm | capillary length 2.67 mm, track 5.3 ± 0.9 mm measured (Leonard 2025) |
   | `stop_radius_share` | 0.55 | 0.55 | set by eye; a stream stops below a dynamic weight smaller than the static one (Kaneda 1993) |
   | `growth_per_step_m`, `new_drop_cover_per_step` | 0.01 mm, 0.007 | same | the model's time step, set by cost |
   | `growth_unevenness`, `growth_patch_m` | 0.35, 0.08 m | same | set by eye; 0.22 and 0.5–0.6 m for whole walls |
   | `growth_fall_to_bottom` | 0 on a patch, 0.4–0.6 full height | same | set by eye (0.6 halves growth at the bottom) |
   | `largest_elongation`, `rounding_per_radius` | 0.6, 5 | same | set by eye against macro photos |
   | `track_film_m` | 4 µm | same | set by eye |
   | `bead_spacing_radii`, `bead_radius_share` | 3–9, 0.10–0.28 | same | pearling tail (Le Grand 2005), sizes set by eye |
   | `wander_angle_deg`, `wander_length_m` | 7°, 12 mm | same | set by eye from photos; no measurement found |
   | `streams_per_m` | 36 (close-up) | 20 (close-up) | the look's main control, set by eye; no measured run spacing; 2–4 for whole walls and panes |

   The glass column is the `CondensationParams` default; pass the wall's values for a wall.
   | Ceiling: `slide_radius_m`, `left_behind_radius_share`, `falls_per_m2` | — | 4.5 mm, 0.35, 1.5 | set by eye |

   Check: the printed largest radius is near the slide radius (the ceiling's near its fall radius); tracks
   about `streams_per_m` × width; the radius percentiles span from the smallest radius up without a gap.
2. **Look at the flat preview** (`<name>.png`: fog grey, tracks darker the younger, running tracks blue; drops
   light, beads amber, stream heads blue). Check: drops over the whole surface; sizes continuous to the stream
   heads; every track starts at a large drop and holds finer drops than its surroundings; most tracks start
   in the upper part. Undo: change parameters, run step 1 again.
3. **Place the surface frame.** `surface_frame(name, corner, along, up)`: an empty at the surface's lower left
   corner, x along, y up, z out of the wet side; everything is placed in it, no UV map. On a ceiling seen from
   below, `up` runs along the ceiling and z points down into the room. Check: the empty's z axis points into the
   room, x and y span the surface.
4. **Build the drops and the mask.** `load(path)`; mask pixel = 2 smallest radii;
   `bake_masks(result, pixel_m, refog_steps)` → cover, fog, stream; `mask_image(name, cover, fog, stream)`
   (packed, 8 bit); `build_drops(name, result, frame)`: one open spherical cap per drop, instanced by Geometry
   Nodes, scaled to the footprint's long and short half-axes. A merged drop gets one of six uneven outlines by
   how fresh its merge is; a running stream's head is drawn out down the fall line.
   Check: the drop object's point count equals the simulated drops; caps sit on the wet side.

   | Parameter | Value | Based on |
   |---|---|---|
   | mask pixel | 2 × `smallest_radius_m` | a drop under a pixel adds its area share |
   | `refog_steps` | 12 | set by eye; no measured refog time |
   | `swept_track_film`, `STREAM_FILM_SHARE` | 0.45, 0.70 | film of a just-swept track; a running stream's film width as a share of its track |
   | `stream_gather_m` | 0.5 m | a stream fades in over its first half metre (it holds one drop's water at its start); on a patch under about 1 m tall, shorten it in proportion |
   | Outline levels (`OUTLINE_LEVELS`) | elongation 0.15 → 0.09, 0.35 → 0.20 | set by eye: mid-size drops stay round |
5. **Materials.** Glass: `fogged_glass(name, image, frame, size_m)` on the pane that carries the drops only:
   fog as roughness between the drops, cleared in the tracks; under a drop the pane's IOR is 1.52 / 1.333 = 1.14
   (glass to water); the wet face is found from the face's own normal, so it holds from either side of the pane.
   Wall: `wall_wet_mask(graph, [(image, frame, size_m), ...])` gives film (stream channel) and damp
   (0.9 × cover); `wet_look` applies them to the wall's Principled. Set Cycles transmission and total bounces
   to 16 for the caps. Check: the mask shows on the surface only, not on a parallel surface behind; tracks read
   clear on the glass and as glossy lines on the wall.

   | Parameter | Value |
   |---|---|
   | `fog_roughness`, `clear_roughness` | 0.38, 0.0 |
   | Glass, water IOR | 1.52, 1.333 |
   | `damp_under_drops` | 0.9 of the full wet darkening |
   | `SURFACE_REACH_M` | 0.02 m from the surface plane |
6. **Ceiling drips and rings.** From a `hanging` run: `recent_falls(result, frame, DripParams(), pool_z_m)` gives
   the latest falls an age (the fall height is the ceiling's z minus the pool's); `add_rings(pool, falls, params)`
   adds ring heights to a diced pool mesh without object transform. Heights add up: the pool mesh must be flat
   before rings are added, so re-dice or reset it before a rebuild.
   `build_falling_drops(name, falls, ceiling_z_m, pool_z_m, cap_volume_factor(angle), left_behind_radius_share)`
   places the drops in the air, never below the pool. Ring physics: water waves travel no slower than about 0.18 m/s as a group, so a
   calm disc opens at the centre, long waves trail and short ones lead. Check: rings land inside the pool and
   the drops in the air hang under the falls.

   | Parameter | Value | Based on |
   |---|---|---|
   | `rings_shown`, `ring_life_s`, `in_air` | 26, 4.5 s, 5 | set by eye |
   | `inner_speed_m_s`, `front_speed_m_s` | 0.18, 0.42 m/s | slowest group speed of water waves; front set by eye |
   | `inner_wavelength_m`, `front_wavelength_m` | 0.10, 0.045 m | larger than life, to read from across a room (declared) |
   | `ring_height_m`, `ring_fade_s` | 2.2 mm, 2.2 s | set by eye |
   | `crater_s`, `crater_depth_m`, `crater_radius_m` | 0.25 s, 8 mm, 35 mm | set by eye |
7. **Drops-only lights.** `drop_highlights(drop_objects, lights)` with lights placed for the room: one above
   and ahead of the camera for a glint on each drop, one beyond the surface towards the camera for rims. Check:
   drops gain small glints, the walls and glass do not change, the wall does not turn white.

   | Parameter | Value |
   |---|---|
   | Disc diameter, power | two discs of 0.5 m, 60 W each, at f/4, 1/20 s, ISO 100; scale the power with the exposure |
   | Too strong | discs of 1.2 m at 1500 W turned the walls white: every drop carried a large glint |
8. **Size for the view.** Build and approve the look at real size in a close-up beside the reference photos
   first. For a view from across a room, run step 1 again with `picture_scale`: `enlarged` multiplies every
   length of the water (drops, growth step, slide radius, slider, film, wander) and keeps the surface and its
   growth patches. Raise the factor until the drops just read at native resolution and declare it with the
   image (RULES REN_01). 4.5–7 was the range tried for a view at 2.5–4.5 mm per pixel; at 4.5 the drops read as a
   fine grain. Set the slider apart from the drops before scaling: `largest_slider_radius_m` about 7 mm divided by
   the picture scale, so a swept track stays about 14 mm wide in the picture. Check: native crops of the final view show the grain,
   and the streams as thin lines that start high.

What is modelled at real size and what by aggregate (RULES MAT_02):
- Drops from the smallest radius up: geometry, one cap each, at real size in a close-up.
- Finer drops (the fog): aggregate, as roughness of the glass between the caps; on a wall, the damp under them.
- Tracks: gaps in the drop geometry, the fog cleared and the stream film from the mask.
- From across a room every real drop is under a pixel: only the aggregate and the tracks show, unless the
  water is enlarged (step 8).

Cost (numpy on the host, Cycles GPU):

| Case | Drops | Time |
|---|---|---|
| Real-size patch 0.5 × 0.8 m | 0.2–0.33 million | 47–63 s simulation; build 2 s; close-up 1500 × 1000, 128 samples, 17–19 s (drops off: about 60 %) |
| Whole surfaces at picture scale 4.5–5.5 | | 4–9 min simulation per 50 m² surface in numpy; run surfaces side by side |
| Two long walls, a pane and a ceiling at picture scale 4.5–5.5 | about 2.3 million caps | build about 20 s; 1963 × 1500 px at 128 samples about 45 s, against 22 s dry |

The mask is the surface's size over 2 smallest radii in pixels per side; the scene file grows by the packed masks.

Declared approximations (RULES REN_01):
- Growth is a fixed radius step per step with a smooth random gain over the surface, standing in for uneven cooling.
- A slider runs its whole track within one step.
- The last step's merges leave some overlapping drops in the result (a few percent of the drops), by design:
  repeating the merge would change the look.
- Caps are open underneath; under a drop the pane's IOR is the glass-to-water ratio.
- Falling drops are still, not motion-blurred; ring ages are random draws, not simulated times.
- Picture scale (step 8) and the larger-than-life ring wavelengths (step 6).

### Generic layers
| Layer | Reference | Note for this material |
|---|---|---|
| Wet look (gamma, water coat) | [wet-surfaces.md](wet-surfaces.md) §4.1 | `wet_look` applies it by the film and damp masks |
| Flat pane | [glass.md](../materials/glass/glass.md) | the fogged pane replaces the clear material on the wet pane only |

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Drops, fog or tracks also on the opposite wall or the second leaf | an object-space mask lookup has no depth | keep `SURFACE_REACH_M`; one frame per surface (step 3, step 5) |
| Tracks on the glass do not read | a fogged pane behind the wet one | fog only the pane that carries the drops (step 5) |
| Drops on glass invisible | an even sky or wall behind the pane, no contrast | dark and bright shapes behind the glass; drops-only lights (step 7) |
| Streams look like leaks, starting anywhere | even growth over the height; full film at the start | `growth_fall_to_bottom`; `stream_gather_m` fade-in (step 1, step 4) |
| Rings grow taller with every rebuild | ring heights added to an already rippled pool mesh | reset or re-dice the pool before `add_rings` (step 6) |
| Drops invisible on a dark matt wall | no damp under them; no glint | `damp_under_drops`, drops-only lights, a grazing view to a light (step 5, step 7) |
| Drops invisible from across the room | real drops are under a pixel | picture scale, declared (step 8) |
| Streams too wide and too many at picture scale | slider and stream count scaled with the drops | set `largest_slider_radius_m` apart and lower `streams_per_m` (step 1, step 8) |
| Every drop looks merged and ragged | outlines not tied to merge freshness | `OUTLINE_LEVELS`, `rounding_per_radius` (step 4) |
| Plain plaster with drops and runs looks wrong | bare lime plaster absorbs condensate | seal or paint the wall, or show only damp (§4 conditions) |

- Generic render problems: troubleshooting.md.
