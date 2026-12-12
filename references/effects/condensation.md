# Condensation

## 1. Overview
Water condensed out of warm, humid air onto glass, sealed walls and ceilings: the field of drops, the streams
that start from merged drops and the traces they leave, the fogged pane, the veil a wall seen from a distance
shows, and drops falling from a ceiling into a pool.

**Use when:** the water comes out of the air. Water that lands or flows from a source: `references/effects/wet-surfaces.md`;
dried deposits: `references/effects/wear/water-marks.md`; the pool's own edge and the wet mark above it:
`references/materials/water/water-surface.md` §4.6.

## 2. Layers and node-editor diagram
```
 ┌─ CONDENSATION — PROCEDURE DIAGRAM ───────────────────────────────────────────────┐
 │ 1 Treatment          per surface: px per drop ─► drops, veil or both; lens check │
 │   ▼                                                                              │
 │ 2 Simulate (host)    one run per surface or zone ─► .npz (drops, tracks, falls)  │
 │   ▼                                                                              │
 │ 3 Flat preview       .png: judge the pattern before any render                   │
 │   ▼                                                                              │
 │ 4 Surface frame      empty at the lower left corner, z out of the wet side       │
 │   ▼                                                                              │
 │ 5 Masks and drops    mask image R cover, G fog, B stream; veil; light spots      │
 │                      drops ≥ 1 px ─► caps (glass: all drops)                     │
 │   ▼                                                                              │
 │ 6 Materials          glass: fog ─► Roughness, under a drop ─► IOR                │
 │                      wall: traces ─► damp; veil ─► colour, roughness;            │
 │                      light spots ─► colour; damp, film ─► wet look               │
 │   ▼                                                                              │
 │ 7 Ceiling drips      falls ─► drops in the air; rings ─► pool mesh heights       │
 │   ▼                                                                              │
 │ 8 Drops-only lights  only for drops several px wide against a dark ground        │
 └──────────────────────────────────────────────────────────────────────────────────┘
```
- One model makes both the drops and the streams: a stream is a merged drop that slid, so it always has a
  source, and its track holds a younger, finer generation of drops.
- A swept track is a trace, not a stream: the drop that made it has gone. Water stands only in a short patchy
  stretch behind a head still running.
- Switches (RULES MAT_05): drops (skip `build_drops`), fog (`fogged_glass(fog=False)`), stream masks (fog
  channel to 1 and stream channel to 0 before `mask_image`; the swept gaps stay, they are geometry), the
  water-to-glass interface (`drop_interface=False`), veil and light spots (skip `veil`, `light_spots`), drips
  and lights (skip steps 7 and 8).

## 3. Code
`scripts/blender/effects/`, one module per job:
- `condensation_simulation.py` (numpy, host or Blender): `CondensationParams`, `simulate(params, report=print)`,
  `enlarged(params, picture_scale)`, `save(result, path)`, `load(path)`, `cap_volume_factor(contact_angle_deg)`.
- `condensation_masks.py` (numpy): `bake_masks`, `veil_rasters`, `averaged`, `light_spot_raster`, `footprint_axes`.
- `condensation_visible_drops.py` (numpy): `drops_wider_than_pixels`, `thin_towards_edge`, `keep_drops`.
- `condensation_surface.py`: `surface_frame`, `mask_image`, `masks_in_frame`.
- `condensation_drops.py`: `build_drops(..., cast_shadow=True)`, `cap_mesh`, `drop_highlights`, `remove_objects_with_data`.
- `condensation_glass.py`: `fogged_glass`.
- `condensation_wall.py`: `wall_wet_mask`, `wet_look`, `veil`, `light_spots`.
- `condensation_drips.py`: `DripParams`, `recent_falls`, `add_rings`, `build_falling_drops`.
- Host tool: `scripts/scene/condensation_simulate.py <output-folder> <name> [key=value ...]` (MCP venv python) runs
  one surface, writes `<name>.npz` and the flat preview `<name>.png`; `picture_scale=` enlarges the water.
- Control: `scripts/controls/effects/condensation_check.py`. Plain python checks the model's rules (footprints,
  tracks, elongation, `enlarged`, ceiling falls, a slider held below its stop radius), the one-pixel rule, the
  thinning, the veil's mean and the pool edge; in Blender it also builds drops, masks, both materials, the veil,
  the light spots and the pool's wet mark for a 1 x 1 m surface and counts objects, attributes and nodes.
- Feature-off renders (RULES VAL_01): one switch of §2 at a time against a repeat render. The stream masks
  change only the tracks: judge their 99th percentile difference, not the mean.

## 4. Instructions and parameters
Values are starting points; size them from the shot (RULES MAT_02).

Conditions: drops and runs need a surface below the dew point (a bath at 35 °C and 90 % humidity: about 33 °C,
nearly every surface) that does not absorb the water. Bare lime plaster takes up about 0.3 kg m⁻² s⁻⁰·⁵
(Melada), far more than condenses: it stays matt and only darkens. A wall with drops and runs is painted,
sealed or saturated.

1. **Choose the treatment per surface.** Work out how wide a drop is in the final frame: pixel size = distance
   × sensor width / (focal length × frame width in px). A highlight needs room: on glass a drop is a lens with
   a scene behind it and reads at any size that shows; on an opaque wall or ceiling a drop under about 3 px
   cannot carry a highlight and turns into a white dot, glitter or cells. From across a room such a wall shows
   a change of sheen and the traces through it, not drops (RULES MAT_02). "Px wide" in the table is a typical
   merged drop, about the 95th percentile contact diameter of the run, not the median.

   | Surface | Drop in the final frame | Treatment |
   |---|---|---|
   | Glass, any distance | shows at all | drops as geometry, fog, tracks (steps 5–6) |
   | Opaque wall or ceiling, close view | about 3 px or more at real size | drops as geometry at real size with damp under them (`damp_under_drops`) |
   | Opaque wall, the stretch nearest the camera | 1–3 px at real size | a near zone (2 m of wall was used, thinning over its last 1.2 m): enlarged drops as geometry by the one-pixel rule, no shadow casting, light spots, faint damp; the veil under them |
   | Opaque wall or ceiling, from across a room | under about 1 px | veil and traces only; no drop geometry, no drops-only lights |

   Tried on a wall from across a room and failed, one change at a time:
   - pin lights (drops-only discs of 0.5 m, 60 W): a white dot on every drop;
   - soft lights (1 m discs, 20–45 W): faint, then flat white drops; 2 m at 60 W gave grey domes;
   - one side light from where the room's light comes from: a dark body and a small highlight per drop, the
     wall read as glitter;
   - dark plaster under every drop (damp 0.55–0.9): a field of cells;
   - drops enlarged 5.5–7x: white dots, too big; 4.5x was still 1–5 px per drop;
   - a higher IOR on the wall drops (1.7): crisper reflections, the field reads as points of light; dropped.

   Lens check before placing a near zone: find where the wall enters the frame. For a side wall parallel to the
   view, that is its sideways distance from the camera ÷ tan(half the horizontal angle of view) ahead of the
   camera; with a turned or shifted camera read it off the camera view. A wide lens puts it metres ahead. A zone
   that starts before that is out of view and leaves a seam where it meets the veil; start the zone there.
   Check: every surface has a row of the table; each near zone starts where its wall enters the frame.

2. **Simulate on the host.** One run per surface, x along it and y up, lengths in metres; a near zone is its own
   run. Run surfaces side by side as separate processes. The model's rules:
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
   - `enlarged(params, picture_scale)` (or `picture_scale=` on the host tool) multiplies every length of the
     water (drops, growth step, slide radius, slider, film, wander) and keeps the surface and its growth
     patches. A declared exaggeration (RULES REN_01): say the factor with the image.

   | Parameter | Glass | Sealed wall | Based on |
   |---|---|---|---|
   | `contact_angle_deg` | 60 | 50 | handled glass 40–90 (Beysens 2006); matt acrylic paint 50, measured (Nikulina et al. 2024) |
   | `smallest_radius_m` | 0.12 mm | 0.15 mm; 0.3 mm for a real-size near zone | the finest drop kept as geometry; finer ones are the fog (MAT_02, set by cost) |
   | `slide_radius_m`, `slide_radius_spread` | 3.4 mm, 0.18 | 3.6 mm, 0.18 | set by eye so merged drops reach 6–7 mm across as in macro photos; measured 1.0–1.8 mm on acrylic (Leonard 2025), derived 2.5 mm for hydrophilic glass |
   | `largest_slider_radius_m` | 2.7 mm | 2.7 mm; whole walls: about 3.5 mm ÷ picture scale | capillary length 2.67 mm, track 5.3 ± 0.9 mm measured (Leonard 2025); a whole wall's track stays about 7 mm wide in the picture |
   | `stop_radius_share` | 0.55 | 0.55 | set by eye; a stream stops below a dynamic weight smaller than the static one (Kaneda 1993) |
   | `growth_per_step_m`, `new_drop_cover_per_step` | 0.01 mm, 0.007 | same | the model's time step, set by cost |
   | `growth_unevenness`, `growth_patch_m` | 0.35, 0.08 m | same; whole walls 0.15, 0.5–0.6 m | set by eye; 0.22 on a whole wall left coarse pebble patches |
   | `growth_fall_to_bottom` | 0 on a patch, 0.4 full height | same | set by eye; 0.6 left the lower wall faint |
   | `largest_elongation`, `rounding_per_radius` | 0.6, 5 | same | set by eye against macro photos |
   | `track_film_m` | 4 µm | same | set by eye |
   | `bead_spacing_radii`, `bead_radius_share` | 3–9, 0.10–0.28 | same | pearling tail (Le Grand 2005), sizes set by eye |
   | `wander_angle_deg`, `wander_length_m` | 7°, 12 mm | same | set by eye from photos; no measurement found |
   | `streams_per_m` | 36 (close-up); 4 whole pane | 20 (close-up); 2 whole wall | the look's main control, set by eye; no measured run spacing |
   | `picture_scale` | 4–5 for a pane from across a room | 4.5 on a veil-only wall (by cost: the veil averages the cover over 12 mm, so the scale hardly shows); near zone until a typical drop is 3–4 px (4.5 at 2–3 mm per pixel) | set by eye, declared |
   | Ceiling: `slide_radius_m`, `left_behind_radius_share`, `falls_per_m2` | — | 4.5 mm, 0.35, 1.5 | set by eye |

   The glass column is the `CondensationParams` default; pass the wall's values for a wall.
   Check: the printed largest radius is near the slide radius (the ceiling's near its fall radius); tracks
   about `streams_per_m` × width; the radius percentiles span from the smallest radius up without a gap.

3. **Look at the flat preview** (`<name>.png`: fog grey, tracks darker the younger, running tracks blue; drops
   light, beads amber, stream heads blue). Check: drops over the whole surface; sizes continuous to the stream
   heads; every track starts at a large drop and holds finer drops than its surroundings; most tracks start
   in the upper part. Undo: change parameters, run step 2 again.

4. **Place the surface frame.** `surface_frame(name, corner, along, up)`: an empty at the surface's lower left
   corner, x along, y up, z out of the wet side; everything is placed in it, no UV map. On a ceiling seen from
   below, `up` runs along the ceiling and z points down into the room. Check: the empty's z axis points into the
   room, x and y span the surface.

5. **Bake the masks and build the drops.** `load(path)`; mask pixel = 2 smallest radii;
   `bake_masks(result, pixel_m, refog_steps)` → cover, fog, stream; `mask_image(name, cover, fog, stream)`
   (packed, 8 bit).
   - Wall veil: `mask_image(name, *veil_rasters(cover, fog, stream, pixel_m, veil_pixel_m, mean_cover))`, one
     per wall surface, every surface at the same mean cover so two simulations side by side meet without a line.
   - Drops: `build_drops(name, result, frame, cast_shadow=...)`: one open spherical cap per drop, instanced by
     Geometry Nodes, scaled to the footprint's long and short half-axes. A merged drop gets one of six uneven
     outlines by how fresh its merge is; a running stream's head is drawn out down the fall line. On glass keep
     every drop. On an opaque wall pass `cast_shadow=False`: a clear cap casts a shadow in Cycles and no
     caustic comes back through it, so the wall under every drop sits in shade and steps in brightness where
     the drop geometry ends.
   - Near zone on a wall: `drops_wider_than_pixels(result, frame.matrix_world, camera position, sensor width,
     focal length, frame width px, least_px=1)` keeps the drops at least a pixel wide (a smaller drop only feeds
     the veil); `thin_towards_edge(result, distance to the zone's far edge, fade_m, seed)` lets
     them end gradually; bake the cover of the kept drops again for the damp under them, and
     `light_spot_raster(kept, pixel_m, light_xy_m, spot_offset_radii, spot_radius_radii)` with the room's main light in the frame's coordinates.
   Check: the drop object's point count equals the drops passed; caps sit on the wet side. A near zone whose
   drops do not show: swap the drop material for an emitter; if the field shows to the zone's edge, the drops
   are there and too small or too low in contrast (real-size drops at 2–3 mm per pixel were on the wall and
   invisible), so enlarge them.

   | Parameter | Value | Based on |
   |---|---|---|
   | mask pixel | 2 × `smallest_radius_m` | a drop under a pixel adds its area share |
   | `refog_steps` | 12 | set by eye; no measured refog time |
   | `wet_tail_m`, `wet_tail_cover` | 0.3 m, 0.55 | water only behind a running head, in patches over 0.55 of that stretch, thinning upwards (set by eye) |
   | `STREAM_FILM_SHARE` | 0.70 | a running stream's film width as a share of its track |
   | `veil_pixel_m`, `mean_cover` | 12 mm, 0.55 | set by eye |
   | `least_px` | 1 | taste: geometry from one pixel wide, so no drop that shows is missing |
   | `fade_m` | about 1 m (1.2 m used) | set by eye; without it the zone ended in a hard bright edge |
   | `spot_offset_radii`, `spot_radius_radii` | 0.45, 0.4 | set by eye: the spot on the drop's side away from the light |
   | Outline levels (`OUTLINE_LEVELS`) | elongation 0.15 → 0.09, 0.35 → 0.20 | set by eye: mid-size drops stay round |

6. **Materials.** Glass: `fogged_glass(name, image, frame, size_m)` on the pane that carries the drops only:
   fog as roughness between the drops, cleared in the tracks; under a drop the pane's IOR is 1.52 / 1.333 = 1.14
   (glass to water); the wet face is found from the face's own normal, so it holds from either side of the pane.
   Wall, in this order:
   - `wall_wet_mask(graph, [(image, frame, size_m), ...], damp_under_drops, damp_in_traces)` gives film (stream
     channel) and damp. On the whole wall: no damp under drops, full damp in the traces. For a near zone, a second
     call with the kept drops' mask: damp under them only, no traces; take the larger damp.
   - `wet_look(graph, shader, colour, roughness, film, damp)` applies them to the wall's Principled.
   - `veil(material, veil_masks, colour, amount, roughness_gain, patch_per_m, grows_in_z_m)` on the finished
     material: pale and satin where fine drops cover the wall, uneven over the wall. Above a pool, grow it in
     over the first 0.3 m above the water so it starts above the pool's wet mark.
   - `light_spots(material, spot_masks, gain)` for a near zone: the light a real drop focuses onto the wall.
   Set Cycles transmission and total bounces to 16 for the caps. Check: the masks show on the surface only, not on
   a parallel surface behind; tracks read clear on the glass and as thin dark traces on the wall; from across the
   room the wall reads damp and satin with an uneven sheen, with no dots.

   | Parameter | Value |
   |---|---|
   | `fog_roughness`, `clear_roughness` | 0.38, 0.0 |
   | Glass, water IOR | 1.52, 1.333 |
   | `damp_in_traces` | 1.0 on walls seen from a distance (0.5 default) |
   | `damp_under_drops` | 0.4 (default) under drops that are geometry; 0 on a veil-only wall. 0.55–0.9 made cells from a distance; a close view may go higher |
   | Veil `colour`, `amount` | a pale tint of the room's light (0.50, 0.55, 0.62 under cool daylight), 0.38; 0.16 was invisible |
   | Veil `roughness_gain`, `patch_per_m` | 0.5 (0.72 was invisible), 1.3 per m |
   | Light spot `gain` | 1.5: the wall 2.5 times as bright in the spot |
   | `SURFACE_REACH_M` | 0.02 m from the surface plane |

7. **Ceiling drips and rings.** From a `hanging` run: `recent_falls(result, frame, DripParams(), pool_z_m)` gives
   the latest falls an age (the fall height is the ceiling's z minus the pool's); `add_rings(pool, falls, params)`
   adds ring heights to a diced pool mesh without object transform. Heights add up: the pool mesh must be flat
   before rings are added, so re-dice or reset it before a rebuild. The walls send the rings back: pass the falls
   through `materials.water.pool_edge.with_wall_reflections` first (water-surface.md §4.6).
   `build_falling_drops(name, falls, ceiling_z_m, pool_z_m, cap_volume_factor(angle), left_behind_radius_share)`
   places the drops in the air, never below the pool; `size_scale` brings drops from a ceiling simulated at a
   picture scale back towards life size (used: 2 / 4.5, twice life size from a ceiling at 4.5x), and
   `clear_of=(camera position, distance in m)` leaves out drops nearer the lens than that distance (used: 3 m).
   Ring physics: water waves travel no slower than about 0.18 m/s as a group, so a
   calm disc opens at the centre, long waves trail and short ones lead. Check: rings land inside the pool and
   the drops in the air hang under the falls.

   | Parameter | Value | Based on |
   |---|---|---|
   | `rings_shown`, `ring_life_s`, `in_air` | 26–34, 4.5 s, 5 | set by eye |
   | `inner_speed_m_s`, `front_speed_m_s` | 0.18, 0.42 m/s | slowest group speed of water waves; front set by eye |
   | `inner_wavelength_m`, `front_wavelength_m` | 0.10, 0.045 m | larger than life, to read from across a room (declared) |
   | `ring_height_m`, `ring_fade_s` | 2.2 mm; 6 mm used from across a room with falling drops shown at twice life size from a ceiling simulated at 4.5x; 2.2 s | set by eye, a picture term |
   | `crater_s`, `crater_depth_m`, `crater_radius_m` | 0.25 s, 8 mm, 35 mm | set by eye |

8. **Drops-only lights, only where they help.** `drop_highlights(drop_objects, lights)` lights only the drops and
   is hidden from the camera. Of use for drops several pixels wide: a close view, drops falling or hanging against
   a dark ground. Never on a wall seen from a distance (step 1). Place a small disc above and ahead of the camera
   for a glint on each drop, or one beyond the surface towards the camera for rims. Check: drops gain small
   glints, the walls and glass do not change, the wall does not turn white.

   | Parameter | Value |
   |---|---|
   | Disc diameter, power | 0.5 m, 60 W at f/4, 1/20 s, ISO 100; scale the power with the exposure |
   | Too strong | discs of 1.2 m at 1500 W turned the walls white: every drop carried a large glint |

What is modelled at real size and what by aggregate (RULES MAT_02):
- Drops from the smallest radius up: geometry, one cap each, at real size in a close-up; enlarged in a near
  zone, and there only those at least a pixel wide.
- Finer drops (the fog): aggregate, as roughness of the glass between the caps; on a wall, the veil.
- Tracks: gaps in the drop geometry, the fog cleared on glass, damp traces on a wall, water only behind a
  running head.
- From across a room every wall drop is under a pixel: only the veil and the traces show.

Cost (numpy on the host, Cycles GPU):

| Case | Drops | Time |
|---|---|---|
| Real-size patch 0.5 × 0.8 m | 0.2–0.33 million | 47–63 s simulation; build 2 s; close-up 1500 × 1000, 128 samples, 17–19 s (drops off: about 60 %) |
| Whole surfaces at picture scale 4.5 | about 0.5–0.9 million per 50 m² wall | 4–10 min simulation per wall in numpy; run surfaces side by side |
| Near zone 2 × 6 m at real size, smallest radius 0.3 mm | about 2.5 million | 13.5 min; the one-pixel rule kept about 10 % |
| Near zone 2 × 6 m at picture scale 3.5–4.5 | about 0.35 million | 3 min; the one-pixel rule kept 0.1–0.16 million |
| Room: veil on two walls and a ceiling, two near zones, a pane with drops | | build about 35 s; 1963 × 1500 px at 128 samples about 30 s, against 22 s dry |

The mask is the surface's size over 2 smallest radii in pixels per side; the scene file grows by the packed masks.

Declared approximations (RULES REN_01):
- Growth is a fixed radius step per step with a smooth random gain over the surface, standing in for uneven cooling.
- A slider runs its whole track within one step.
- The last step's merges leave some overlapping drops in the result (a few percent of the drops), by design:
  repeating the merge would change the look.
- Caps are open underneath; under a drop the pane's IOR is the glass-to-water ratio.
- Wall drops cast no shadow, and a light spot in the wall's colour stands in for the light a drop focuses.
- The veil's colour and gloss stand in for the fine drops' scattering; its unevenness is noise.
- Falling drops are still, not motion-blurred; ring ages are random draws, not simulated times.
- Picture scale (steps 1–2) and the larger-than-life ring wavelengths and heights (step 7).

### Generic layers
| Layer | Reference | Note for this material |
|---|---|---|
| Wet look (gamma, water coat) | [wet-surfaces.md](wet-surfaces.md) §4.1 | `wet_look` applies it by the film and damp masks |
| Flat pane | [glass.md](../materials/glass/glass.md) | the fogged pane replaces the clear material on the wet pane only |
| Pool edge and wet mark | [water-surface.md](../materials/water/water-surface.md) §4.6 | the rings' wall reflections, the mark the veil starts above |

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Drops, fog or tracks also on the opposite wall or the second leaf | an object-space mask lookup has no depth | keep `SURFACE_REACH_M`; one frame per surface (step 4, step 6) |
| Tracks on the glass do not read | a fogged pane behind the wet one | fog only the pane that carries the drops (step 6) |
| Drops on glass invisible | an even sky or wall behind the pane, no contrast | dark and bright shapes behind the glass; drops-only lights (step 8) |
| Wall from across a room reads as white dots, glitter or cells | drops of 1–5 px carry a glint, or dark plaster under each | veil and traces only; no drops-only lights, no damp under far drops (step 1, step 6) |
| Streams read as running water | a film painted along every swept track | tracks are damp traces; water only in `wet_tail_m` behind a running head (step 5) |
| Streams look like leaks, starting anywhere | even growth over the height | `growth_fall_to_bottom` (step 2) |
| Wall darker under every drop; a brightness step where the drops end | clear caps cast shadows, no caustic comes back | `build_drops(cast_shadow=False)` and light spots (step 5, step 6) |
| Hard bright edge where a near zone ends | the caps pick up light up to the zone's edge | `thin_towards_edge` over about 1 m (step 5) |
| A line where two simulations meet | each surface's veil at its own mean cover | `veil_rasters` with one `mean_cover` for all (step 5) |
| Near-zone drops invisible | real-size drops 1–2 px wide, clear on a dark wall | emitter check, then enlarge until a typical drop is 3–4 px (step 5, step 2) |
| A dark seam where a near zone starts | the zone starts before the wall enters the frame | lens check (step 1) |
| A bright ball tens of pixels wide in the foreground | a falling drop at picture scale close to the lens (used: 4.5x, 1.45 m away, 26 px wide) | `build_falling_drops(size_scale=..., clear_of=(camera position, distance in m))` (step 7) |
| Rings grow taller with every rebuild | ring heights added to an already rippled pool mesh | reset or re-dice the pool before `add_rings` (step 7) |
| Streams too wide and too many at picture scale | slider and stream count scaled with the drops | set `largest_slider_radius_m` apart and lower `streams_per_m` (step 2) |
| Every drop looks merged and ragged | outlines not tied to merge freshness | `OUTLINE_LEVELS`, `rounding_per_radius` (step 5) |
| Plain plaster with drops and runs looks wrong | bare lime plaster absorbs condensate | seal or paint the wall, or show only damp (§4 conditions) |

- Generic render problems: troubleshooting.md.
