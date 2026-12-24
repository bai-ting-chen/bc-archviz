# Snow on buildings and ground

## 1. Overview
Lying snow in a still picture: on roofs, ledges and open ground, where it meets walls and eaves, shaped by one wind, with a trodden trail.

**Use when:** the snow is on the building or the ground. Frost and snow on trees: `references/materials/vegetation/tree-snow.md`.

**Proved so far:** one study, user-approved, at about 7 mm per pixel on the house, in overcast fog; the general tools of §3 also on a plain hut in their control.
**Not proved:** sun, close-ups under 4 mm per pixel, slides off a whole roof, car tracks, icicles, falling snow. Snow on a stump failed three
times (inflated balloon, sheet over a frame, pile of clumps): start from a scan.

## 2. Procedure diagram
```
 ┌─ SNOW — PROCEDURE DIAGRAM ───────────────────────────────────────────────┐
 │ 1 look      photographs and reference: what kind of snow, which wind     │
 │   ▼                                                                      │
 │ 2 lists     every upward surface: gets snow / already snow / bare + why  │
 │   ▼                                                                      │
 │ 3 depth     snowfall × sky share × slope ─► metres on each surface       │
 │   ▼                                                                      │
 │ 4 wind      transport on roof and ground ─► drifts, hollows, soft hips   │
 │   ▼                                                                      │
 │ 5 edges     solid bodies at walls and eaves, uneven by events            │
 │   ▼                                                                      │
 │ 6 trail     churned trough ─► a few prints on top                        │
 │   ▼                                                                      │
 │ 7 material  matte white; light and fog give the colour                   │
 │   ▼                                                                      │
 │ 8 judge     native crops beside photographs, then the measures           │
 └──────────────────────────────────────────────────────────────────────────┘
```
Order matters: wind before edges. Random roughness on edges over clean planes was rejected by the user as "too mechanical", twice; the same
edges on wind-shaped surfaces were accepted.

## 3. Code
`scripts/blender/scene/environment/snow/`; lengths in metres, run in Blender.

| Module | Use |
|---|---|
| `exposure.py` | `fall_directions()`, `sky_share()`, `snow_depth_m()`: step 3 |
| `wind_drift.py` | `Wind`, `LooseSnow`, `DriftGrid`: `transport()` moves the snow, `broken_runs()` turns it into drifts, `read()` samples it: step 4 |
| `solid_edge.py` | `wall_bank()`, `eave_lip()`: closed bodies along a straight run; `closed_mesh()`, `crumble()`, `rounded_max()` for your own: step 5 |
| `edge_line.py` | `crest_m()`, `wander()`: uneven lines; `roughness_bands()`, `calm_share()`, `longest_straight_run()`: step 8 |

Control and example: `scripts/controls/environment/snow_check.py` (half a minute): known answers for each tool, then a hut with and without snow.
Steps 2 and 6 and the shaping of a hipped roof have no builder yet; §4 has the method.

## 4. Instructions and parameters

### Step 1. Look
Photographs of the same situation first (RULES RES_03): roof snow at an eave, snow at a timber wall, a track over open snow. Decide one wind for the
whole scene; it also frosts the trees. Trace the reference's own snow edges in native crops: they are the target of step 8.

### Step 2. List the surfaces
- Go through **every** upward surface, thin ones too: sills, rails, steps, the ground. A forgotten one shows at once.
- The modelled ground is often already the snow's top. Mark it so and add nothing, or it snows twice.
- A bare spot needs a written reason (warm flue, cleared step). Keep it with the scene, not in the tool, and check that snow returns without it.
- Protect what must stay clear: panes, door swings, hardware.

### Step 3. Depth
`sky_share()` of each point against everything that stands above it, times snowfall, times a slope hold.
- Trees let part of the snow through; as full blockers they leave bare shadows on the ground.
- Narrow ledges carry less: the cap is no higher than about its width, rounded, broken in two or three places.
- Check that half the snowfall and another seed change every surface. A width limit can silently override both.

| Parameter | Value |
|---|---|
| Fall directions, `spread` | 384 rays (96 for a preview); 0.68 m sideways per metre fallen |
| Roof, 44° slope, after 0.35 m snowfall | 0.20 m vertical |
| Sill / rail cap | 15–25 mm / 8–15 mm |
| Mesh cell | about 2.5 px; at an edge about 0.5 px |

### Step 4. Wind
`DriftGrid(wind, centre, half_size)`, a few metres larger than the site; `solid` marks house, step and trunks. `transport()`, then `broken_runs()`; add the
result to the ground where nothing is protected (trail, trunk foot).
- **Ground:** quiet. Raw transport leaves parallel ripples like corduroy; `broken_runs()` lets them end, fork and merge and keeps half the ground smooth.
  Fade the relief towards the walls, where step 5 takes over.
- **Roof:** stronger than the ground. The same transport over the roof planes, then: round the hips and the peak and let them wander; thinner on
  the windward face, loaded behind the hip; the skyline softly uneven. A ruled hip or skyline is the first thing the eye finds.
- **House corner to windward:** a scoured dip, and one smooth drift from it along the wall in the lee, thinning out. No round balls.
- Under an overcast sky, relief hardly shows: slope makes the tone, not depth.

| Parameter | Value |
|---|---|
| Ground, `strength` | 0.35 quiet, 0.6 clear marks (12 mm RMS) |
| Roof, relief RMS | about 28 mm, broad waves of 0.5–2.5 m |
| Hip rounding radius | 0.25–0.4 m, varying |
| Corner drift | 0.14 m high, 1–1.5 m long; dip 35 mm |

### Step 5. Edges
Height fields cannot overhang and look cut out, so edges are solid bodies.
- **Events, not noise.** A real edge has calm stretches, then a group of teeth, a sag, a gap, each of another size. Even noise reads as
  a ruffle, equal bumps as beads, straight-sided bumps as paper, round ones as popcorn. `crest_m()` makes hollow wedges, steep to
  windward, trailing to lee.
- **Wall foot:** `wall_bank()` on the drift of step 4 (`ground_m`). Put a few thin films up real board joints, 0.05–0.4 m high and as wide as the joint.
- **Eave:** `eave_lip()`. The snow curls over the rim as one body with the roof snow; no crease, no second slab. Short dark gaps behind the rim may be
  cut in where the reference has them; the snow around a gap stays joined.
- **The curl decides the eave.** The tone darkens gradually towards the rim over about 0.3 m. Built as a groove with an upper edge it
  matched one averaged number and looked like a hat brim.
- Corners slump: radius 0.10–0.25 m, varying.
- Tuck every piece under its neighbour and let its grain fade out before the seam.

| Parameter | Value |
|---|---|
| Voxel | 3.5–5 mm at 7 mm per pixel |
| Grain | 4, 3, 2 mm at 33, 15, 7 mm wavelength, only near the edge |
| Wall teeth | up to 60 mm, single ones more; 50–65 % of the line calm |
| Eave | rim wanders ± 15 mm, lip height ± 20 % over 1–2 m |

### Step 6. Trail
1. Trace the outline of the trodden band in the reference and project it through the camera onto the ground. Without a reference: a band 0.5–0.7 m wide
   along the path, its outline broken at 0.4, 0.16 and 0.06 m.
2. Press a trough 60–100 mm deep with pits, raise a broken rim, add clods of 30–100 mm along it.
3. Only then stamp prints, and let few survive: step 0.65 m, 0.07–0.15 m either side of the line, 50–80 mm, turned and shifted at random. A row of clean prints reads as a stamp.
4. Fresh broken snow is a little brighter, pressed floors about 13 % darker; store both as mesh attributes for the material.
5. A person stands in the trail, not on it: `references/scene/people.md`, the figure sunk by the depth of the print, the shoe behind a small broken rim.

Refine one ground mesh locally by splitting shared edges. Separate patches show their borders.

### Step 7. Material and light
- Matte: base (0.93, 0.95, 0.97), roughness 1, low specular, 8 diffuse bounces. No subsurface, no sparkle: grains are smaller than a pixel.
- The blue of dusk snow comes from light and grade. Do not paint it into the base.
- For bright snow or fog try the *Standard* view transform first; Khronos PBR Neutral compresses above about 0.8.

### Step 8. Judge
Native crops beside the photographs at 100, 200 and 300 %, the eye first, then the numbers. Each number was passed by something ugly; use them together.

| Measure | Reference seen | It misses |
|---|---|---|
| `roughness_bands()` at 4–15, 15–50, 50–200 px | wall 0.5 / 1.0 / 1.5 px; eave 0.15 / 0.2–0.4 / 0.4 px | an even ruffle |
| `calm_share()` | wall 0.52 | a smooth wave |
| `longest_straight_run()` | wall 43 px, receding eave 41 px, front eave 137 px | beads |
| Tone profile across the eave, every 3 px | falls evenly over 45 px | — |
| Ground relief along / across the wind | ratio 1.5–2.5 | corduroy; look for a peak across the wind |

Render the same crop with a second seed to know the noise, and with the snow layers hidden to know what they do (RULES VAL_01).

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Everything rough and still mechanical | roughness without a cause over clean planes | wind first (§4 step 4) |
| Snow looks low-poly though the mesh is fine | tents, or guide points joined by straight lines | curves through the points; `crest_m()` (step 5) |
| A line parallel to the eave | lip and roof snow are two bodies, or the hollow has an upper edge | one curl (step 5) |
| Round balls at a corner or wall | clumps placed on top | one drift, wedges against the boards (steps 4, 5) |
| Parallel stripes on the ground | raw transport | `broken_runs()`, lower `strength` |
| The lee side of a house is empty | drift grid too small, or no snow carried over | larger grid; `CARRIED_OVER` in `wind_drift.py` |
| Ground snow doubled, contact line too high | surface was already snow | step 2 |
| Doubled outline at an edge | shoulders of two bodies overlap | cast camera rays, find the first hits, tuck one under |
| A support or depth check never fails | the check tests nothing | break the real snow on purpose and see it fail |

Generic problems that show up here are in troubleshooting.md.
