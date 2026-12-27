# Sticky snow on a building: what lies is simulated, what clings is drawn

## 1. Overview
One light, sticky snowfall on a facade, a railing or a garden wall seen at a few millimetres per pixel: caps on rails, posts and ledges, banks behind
bars, crumbs under them, clots on tiles and joints, ridges on bars.

**Use when:** edges, rails and walls carry the picture. Roofs, open ground and trails: snow.md. Several weathers in one scene: snow-weather-model.md
(both plain text).
**State:** used in one study (glazed facade, overcast, 4 mm per pixel) and proved on a small garden scene. The user approved amounts and places; the
finished look came from an AI edit of the snow (step 6). Not tried: sun, deep or old snow, melting.

## 2. Procedure diagram
```
 ┌─ STICKY SNOW — PROCEDURE DIAGRAM ────────────────────────────────────────┐
 │ 1 look      photographs: wind, amount, caps, what clings where           │
 │   ▼                                                                      │
 │ 2 cells     closed meshes ─► 5 mm cells, thin bars kept                  │
 │   ▼                                                                      │
 │ 3 fall      clumps on one gusty wind ─► stick, slide, break off          │
 │   ▼                                                                      │
 │ 4 surface   settle, round the crown, keep the crumbs ─► mesh             │
 │   ▼                                                                      │
 │ 5 cling     clots on walls, ridges on bars, crumbs under caps            │
 │   ▼                                                                      │
 │ 6 finish    material, flakes, judge; then the AI edit                    │
 └──────────────────────────────────────────────────────────────────────────┘
```
**Why two ways.** Formulas with noise never know why snow lies where it lies, and look it. A simulation with 5 mm clumps gives true caps, shoulders and ledges,
but only lumps or nothing on bars and walls, where real clots are hardly thicker than a clump.

## 3. Code
Outside Blender, `scripts/scene/snow/`, metres; needs numba, scipy and scikit-image: `python -m venv <study>/_wip/snow-venv`, then
`pip install numba scipy scikit-image` in it.

| Module | Use |
|---|---|
| `scene_cells.py` | `axes()`, `add_mesh()`: closed meshes to cells |
| `snowfall.py`, `snow_strength.py` | `Weather`, `snowfall(cells, CELL_M, weather, shaded, break_off, joints)` |
| `snow_surface.py` | `surface(cells, CELL_M, weather)`: points and triangles; call it under `if __name__ == "__main__"` |
| `clinging_dials.py`, `clinging_grains.py` | `Clinging` dials; `Front` or `flat_front()`, `clinging_grains(fronts, look, crumbs=...)` |
| `bar_ridges.py` | `Bar`, `all_ridges()` |

In Blender, `scripts/blender/scene/environment/snow/`: `snow_flakes.add_flakes()` (skin of the lying snow), `snow_grains.add_clinging_snow()`.
**Control and example:** `scripts/controls/environment/snow_fall_check.py` (about two minutes), then `snow_fall_render.py` in Blender with the same folder.
**Switches:** `Weather(depth_m=0)`; `Clinging(amount=0)`, or one factor of it.

## 4. Instructions and parameters

### Step 1. Look
- **One wind.** At a corner one face is loaded and the next is nearly bare but for its joints; the change is a straight cut on the arris.
- **Most wall is bare.** Snow holds first in inner angles, on joints, bands and frames, then under caps, last on the open middle of smooth panels.
- Rail cap 1 to 1.5 rail widths high, domed, running on round corners; post cap 1.2 to 1.5 widths. Overhang up to a third of the depth, to windward.
- Bars carry a wavy ridge on the windward edge only, about as wide as the bar, bare just under the rail, flaring at the foot.
- Snow on a wall is darker than lying snow, by light alone, never by a tint.

### Step 2. Cells
- Give closed meshes. A pane counts as a massive wall: without that the wind blows into the room.
- Split a large building into regions, one storey or roof edge each, with the same gusts for all; keep every cell's snow in one region only.
- `axes(low, high, CELL_M)` gives the middles of the cells along x, y and z, `cells` is a `uint8` array of that shape, and `add_mesh` marks one closed solid at a
  time: every bar by itself, or bars are lost.
- `shaded`: a boolean array of the plan (x, y), true under something that ends above the region.

- **Border.** Snow heaps up by a few centimetres along the edge of the cells. Run every region about 10 cm larger all round than what you keep, and cut that
  strip off. Let snow outside the regions start at the height the trimmed pile has, or a line shows around it.

### Step 3. Fall
`snowfall(cells, CELL_M, weather, shaded, break_off)` writes the snow into `cells` and returns how many clumps broke off; `break_off` comes from
`snow_strength.py`. Runs with one seed differ in single clumps.

| `Weather` | Light sticky fall | Effect |
|---|---|---|
| `depth_m` | 0.3 | on open ground, before settling |
| `wind_m_s` (x, y), `gust` | (0, 0.5), 0.3 | lean of the caps, shelter behind walls |
| `adhesion_pa` | 28 masonry, 14 glaze and painted steel | thickness of what hangs on a wall; one value a region, so take that of its largest wall. Wood: not measured; 20 looked right once |

- Snow bonds with age: a slope stands the steeper the longer it is. One bond for all sizes cannot give rail, post and roof shoulder together.
- What the simulation does not do and the cells need afterwards, where a rail or a railing is near: narrow rail caps settle and blow off more than wide ones
  (compare their height with step 1) and even out along the rail; a bank at a railing lies **behind** the bars. Bulging between them it reads as a row of teeth.

### Step 4. Surface
- `surface(cells, CELL_M, weather)` counts from the region's lower corner: **add that corner** to the points, or every region lands at the origin. It also lets
  the pile settle (`settled_share`, 15 %).
- **Real caps are nearly smooth:** at 4 mm per pixel their outline wanders by a tenth of a millimetre to a millimetre around its large form. Bumps of 1 to 2 cm all over read
  as shaving foam. Measure the outline before adding roughness; crumbs belong to the foot of the cap.
- Keep the large variation: every bay with its own swell.
- The mesh is fine and grows fast (a two metre garden scene has 2.5 million triangles): mesh region by region, only what the camera sees, and keep the
  results in files.

### Step 5. Cling
- One `Front` for each wall face, with its bed joints, ledges, windward arris and an **own seed**: equal seeds on mirrored facades repeat the pattern.
- Clots first at joints and arrises. Spread evenly over the face they read as a texture, to every judge.
- Larger clots need a solid body in the caps' own material; loose grains alone read as paint or lichen. Grains must not shade each other, or they turn grey
  (`snow_grains` switches that off).
- Crumbs under a cap grow with its depth: one entry `(front, edge_m, stations, cap_m, projection_m)` for each cap, with the height of its underside, places along
  the front, the cap's depth at each place, and how far it stands out.
- Bars: one `Bar` each, all in one call. The foot is the top of the pile there, read from the cells. Set `ridge_width_m` to about the width of the bar; 10 mm
  is for bars of about 12 mm.
- The simulation leaves single lumps on bars. Set the snow cells around them, from the pile to just under the rail, to `AIR` before step 4, or they show under
  the drawn ridges.

```python
look = Clinging(amount=.5, ridge_width_m=.020)                              # pickets of 24 mm
front = flat_front((x0, face_y), (1, 0), width_m, (foot_m, top_m), bed_joints_m=joints, ledges_m=(top_m,), seed=3)
grains = clinging_grains([front], look, crumbs=[(front, top_m, stations, cap_m, .03)])
bars = [Bar((x, windward_y), (0, -1), pile_top_m(x), rail_underside_m, x) for x in bar_places]
points, faces = all_ridges(bars, look)
```

| `Clinging.amount` | |
|---|---|
| 0.25 / 0.5 / 0.85 | sparse / medium / heavy; show the user all three |

### Step 6. Finish
- Material: snow.md step 7. Light wandering about 6 mm inside keeps the lumps; more reads as foam.
- Flakes and grains are placed where the camera sees them: set the camera and the picture's size before. Flakes seen edge-on along a roof line stack up
  to a glowing veil against the sky: there let only faces turned to the camera carry them (`facing` about 0.3; elsewhere -0.25,
  which lets the rounded edges carry some too).
- **The AI edit** (the bc-image-roaster skill, "Picture by elements", on the user's word): the model copies the drawn forms it is shown. Give it the ground
  rendered **without** the clinging snow, with a soft veil and a few solid cores where snow lies. Two more renders, without the clinging and without all snow,
  give that ground and the masks in minutes; a difference of renders also holds the snow's reflections, so keep those out of the mask.
- When the building changes afterwards, the approved snow is carried over, not drawn again (same page, step 9).
- Judge with `references/review/neutral-check.md`.

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Shaving foam | bumps all over, deep scattering | smooth caps, crumbs at the foot, 6 mm (steps 4, 6) |
| Patterns repeat, edges too clear | shapes from formulas | simulate what lies (step 3) |
| Lumps or nothing on bars and walls | clumps as large as the clots | draw what clings (step 5) |
| Row of teeth at a railing | the bank bulges between the bars | bank behind them (step 3) |
| Wall snow reads as paint, lichen or a texture | grains without bodies, or spread evenly | solid clots, joints first (step 5) |
| Grey specks | grains or flakes shade each other | no shadows from them (step 5) |
| Bright veil along a roof edge | flakes seen edge-on | `facing` (step 6) |
| Bars vanish in the cells | thinner than two cells and not closed | closed meshes; `add_mesh` keeps their skin (step 2) |

Generic problems that show up with snow, in troubleshooting.md: memory running out; a render on the CPU because no device is set.
