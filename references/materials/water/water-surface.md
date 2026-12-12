# Water surface (pools, still water)

## 1. Overview
The pool body: water coloured by its depth, the water surface, wind ripples, and where the water meets its walls.

**Use when:** the pool itself, or ripples with no cause. Ripples from a landing, impact or plunge:
[water-ripple.md](water-ripple.md).

## 2. Layers and node-editor diagram
Specific layers are described in §4. The impact ripples are written once, in their own reference,
and used here with pool settings.

```
                  WATER SURFACE (POOL BODY) — LAYER DIAGRAM
 ┌──────────────────────────────────────────────────────────────────────────┐
 │ SPECIFIC (§4)                                                            │
 │   §4.1 Pool water shading (depth tint)  → shader                         │
 │   §4.2 Pool geometry (top face, diced)  → mesh                           │
 │   §4.3 Rippled sunlit pool (Ocean)      → geometry waves, micro bump     │
 │   §4.4 Opaque pool look (stylised)      → shader, only when asked        │
 │   §4.5 Thin-wall water                  → shader for open shells         │
 │   §4.6 Pool edge (meniscus, wet mark)   → mesh at the walls, wall shader │
 │ GENERIC (own reference)                                                  │
 │   Impact ripples, choppy plunge pools   → water-ripple.md                │
 └──────────────────────────────────────────────────────────────────────────┘
```

Flow:
```
   §4.2 top face of the basin (diced, smooth) ──► §4.3 Ocean waves on the same plane (short waves = caustics)
   §4.1 shader on that mesh: absorption by depth, IOR 1.333, shallow ripple bump
   §4.4 replaces the clear body only when asked; §4.5 is the same water for open shells (crowns, bubbles)
   §4.6 grid fine at the walls ──► meniscus on the mesh; rings mirrored by the walls; wet mark ──► wall damp
```

- Colour comes from depth (§4.1), not from a gradient map.
- The geometry carries the ripples (§4.3); the shader keeps only a millimetre-scale micro bump.

## 3. Code
`scripts/blender/materials/water/`:
- `pool_material.py`: `pool_water()` (§4.1), `thin_wall_copy(material, name)` (§4.5).
- `water_mesh.py`: `water_surface(obj, …)` (§4.2).
- `pool_edge.py` (numpy): `edge_refined_grid_lines`, `add_meniscus(water)`, `meniscus_rise_m`, `pool_bounds_m(water)`,
  `with_wall_reflections(falls, bounds_m)` (§4.6).
- `pool_wet_mark.py`: `wet_mark(graph, position, pool_z_m)` (§4.6), a damp mask for the wall's wet look.

No control scene for the pool body yet; `scripts/controls/water/mnee_water.py` renders a water plane for caustics.
`scripts/controls/effects/condensation_check.py` checks the meniscus rise, the mirrored rings and the wet mark's nodes.

## 4. Instructions and parameters, per layer

### 4.1 Pool water shading
- `pool_water()`: Principled transmission 1, IOR 1.333, a shallow ripple bump, and **Volume
  Absorption** for the tint — depth does the colour work, so a pool reads green in the deep end and
  clear at the step without any gradient map.
- **The floor sets the pool's tone.** Water reflects little until the view grazes (Fresnel at IOR
  1.333: ~4 % at 55°, ~9 % at 65°, ~13 % at 70° incidence), so the pool's colour is mostly the floor
  seen through the body. Judge and choose the floor first.
- **To try (manual-confirmed):** **Volume Coefficients** node (absorption per channel in 1/m, from
  measured water absorption) + Volume Scatter phase **Fournier-Forand** (IOR 1.0–1.2,
  backscatter) for haze and light shafts; noise → roughness for wind patches; Gabor texture for
  directional ripples.

| Parameter | Value |
|---|---|
| Transmission | 1 |
| IOR | 1.333 |
| Tint | Volume Absorption (depth), no gradient map |
| Fresnel reflection | ~4 % at 55°, ~9 % at 65°, ~13 % at 70° incidence |
| Ripple bump | shallow |
| To try: scatter phase | Fournier-Forand, IOR 1.0–1.2 |

### 4.2 Pool geometry
- `water_surface(obj, …)`: top face only, diced, smooth (MNEE-ready; the volume still works over an
  opaque basin). Keep the waterline just under the coping.

| Parameter | Value |
|---|---|
| Faces | top face only, diced, smooth |
| Waterline | just under the coping |

### 4.3 Rippled sunlit pool (Ocean geometry, wind ripples)
- Ocean modifier on a diced plane, `wave_scale_min` >= 5 × grid spacing or the waves alias. Short
  wavelengths give the tight caustic networks; long swell does not.
- Wind ripples that carry caustics or read as shapes are geometry (the choice:
  [water-ripple.md](water-ripple.md) › Bump or geometry). Dice the surface finer, sized from the
  ripples visible in the shot, and keep only a millimetre-scale micro bump in the shader.
- **Never stretch** the ripples "because they look flat": perspective already does that.
- **A little choppiness** for crisp crests, never enough to fold the surface: check for downward faces.
- Size the swell by RMS slope, not just amplitude.

| Parameter | Value |
|---|---|
| `wave_scale_min` | >= 5 × grid spacing (cell) |
| Choppiness | a little, for crisp crests |
| Downward faces | check for them; downward faces = folds |
| Shader micro bump | millimetre scale only |
| Swell sizing | by RMS slope, not amplitude |
| Stretch | never |

### 4.4 Opaque pool look (stylisation, only when asked)
- Opaque diffuse body under an exact IOR 1.333 surface. Declare it. Near-field sky reflection is
  small (§4.1), so a reference that is near-white there is showing a pale floor through clear water.

| Parameter | Value |
|---|---|
| Surface IOR | 1.333 |

### 4.5 Thin-wall water (open shells)
- `thin_wall_copy(material, name)`: a copy of a water material with Principled Thin Wall on. It gives
  glints and rims with straight transmission, no bending.
- Use it for small open shells standing on or above the water: splash crowns, floating bubbles. A
  solid water material on an open shell traps light and glows white.
- Never as a second skin over the pool for ripples: it adds its own reflection
  ([water-ripple.md](water-ripple.md) §2).

| Parameter | Value |
|---|---|
| Thin Wall | on |
| IOR | 1.333 (from the source material) |

### 4.6 Pool edge: meniscus, rings at the walls, wet mark
Steps, in order:
1. **Grid fine at the walls.** No skill builder dices a pool on it yet: the caller builds the grid from
   `edge_refined_grid_lines(start_m, end_m, cell_m)` along x and y (cells of 2.5 mm in a 4 cm strip at each wall,
   the ripple cell between) and replaces the water face with it. The mesh carries no object transform (its
   vertices are read as world coordinates). Check: the first and last cells are 2.5 mm.
2. **Meniscus at real size.** `add_meniscus(water, contact_angle_deg)`: water wets a mineral wall and climbs it;
   static rise = capillary length × √(2 (1 − sin θ)), 2.3 mm at θ = 40° with the capillary length 2.7 mm, dying
   away over one capillary length; the rise changes 0.65–1.35 along the wall where the contact line catches on
   rough plaster. It is under a pixel from across a room and stays at real size: enlarged 2–3x it caught the
   room's light along the whole wall and read as a straight white line (at 3x with 0.4–1.6 pinning, a lumpy
   bright rope). Heights add up, as the rings' do: start each build from a freshly diced flat mesh. Check: the
   returned rise is under 1.35 × the formula.
3. **Rings reflected by the walls.** Rings from drops falling into the pool (`effects.condensation_drips`, see
   `references/effects/condensation.md` step 7) run into the walls and come back. Pass the falls through
   `with_wall_reflections(falls, pool_bounds_m(water))`: each wall adds the rings of the impact's mirror image, so
   the reflected waves appear and the height doubles at the wall, and the waterline bends with them. Ring height
   and count are picture terms, sized so the waterline visibly moves from the camera: a 6 mm crest 5 cm from an
   impact and 34 impacts shown were used from across a room, with falling drops shown at twice life size from a
   ceiling simulated at 4.5x (2.2 mm and 26 did not read). Check: the waterline along the wall is no longer
   straight in a native crop.
4. **Wet mark, built by RULES MAT_03.** `wet_mark(graph, position, pool_z_m)` gives a 0..1 damp mask for the wall's
   wet look (`effects.condensation_wall.wet_look`, or the wall's own): wet below the water; above it the reach
   changes slowly along the wall (2–16 cm, 1.6 per metre) with a finer ragged term (3.5 cm, 9 per metre); the
   dampness falls off over 80 % of the local reach, so there is no top edge; a patch mask
   (`effects.wear.wear_locations.patch_extent`, 0.5 m) removes it in places; only a low strip where the ripples
   lap is wet everywhere, 1.5 cm on average and 0.4–1.6 times that along the wall with the fine noise, so no
   level band stays where the patch mask removes the mark. A condensation veil on the same wall grows in over
   about 0.3 m above the water, so it starts above the mark. Check: a native crop shows no line at the top of the
   mark or along the water, and gaps in it.

Note: no gloss strip at the water. A water film on the wall along the waterline mirrors the light source as one
straight bright line; the wall gets damp only (step 4).

| Parameter | Value |
|---|---|
| Edge strip, edge cell | 4 cm, 2.5 mm (`edge_strip_m`, `edge_cell_m`) |
| Capillary length, contact angle | 2.7 mm, 40° on mineral plaster; rise 2.3 mm |
| Pinning spread, length | 0.65–1.35, about 9 cm along the wall (irregular, `materials.water.seeded_noise`) |
| Ring crest, impacts shown | 6 mm at 5 cm, 34 (picture terms; used with falling drops at twice life size) |
| Wet mark reach, ragged term | 2–16 cm at 1.6 per m; 3.5 cm at 9 per m |
| Fall-off, always wet | 80 % of the local reach; 1.5 cm on average, 0.4–1.6 × along the wall |
| Patch mask | 0.5 m, black 0.40, white 0.62 |

Generic layers, pool settings:

| Layer | Reference | Note for this material |
|---|---|---|
| Impact ripples, choppy plunge pools, bump or geometry | [water-ripple.md](water-ripple.md) | the choice between bump and geometry is made there |

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Wind ripples read artificial | a noise bump faking short ripples | dice finer, Ocean geometry carries the ripples (§4.3) |
| Ripples look over-stretched | stretching doubles what perspective already does | never stretch (§4.3) |
| Waves alias | `wave_scale_min` below 5 × grid spacing | `wave_scale_min` >= 5 × cell (§4.3) |
| Folds in the surface | downward faces | check for downward faces; a little choppiness only (§4.3) |
| Caustics too soft | long swell only | short wavelengths give the tight caustic networks (§4.3) |
| A straight white line along the waterline | meniscus enlarged, or a glossy strip at the water mirroring the light | meniscus at real size; damp only at the water (§4.6) |
| Waterline straight against the wall | ripples of a few mm, no reflected rings | `with_wall_reflections`, ring height as a picture term (§4.6) |
| Wet mark with a hard top edge | one ragged line with a short fade | slow reach, fall-off over 80 %, patch mask (§4.6, RULES MAT_03) |
| Near field too pale through clear water | a pale floor seen through the clear body | judge the floor; opaque look only as a declared stylisation (§4.1, §4.4) |

Generic problems: `references/workflow/troubleshooting.md` (not linked from this file: a link here
would close a reference loop).
