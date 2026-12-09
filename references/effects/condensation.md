# Condensation

## 1. Overview
Water condensed out of hot, humid air onto walls, ceilings and glass: beads, the runs that start from them,
damp patches, and a fogged pane with run tracks.

**Use when:** the water comes out of the air. Water that lands or flows from a source: `references/effects/wet-surfaces.md`;
dried deposits: `references/effects/wear/water-marks.md`.

## 2. Layers and node-editor diagram
```
                            CONDENSATION — LAYER DIAGRAM
 ┌───────────────────────────────────────────────────────────────────────────┐
 │ SPECIFIC (§4)                              GENERIC (own reference)        │
 │ 1 Bead zone   → where condensate stands    Wet look → wet-surfaces.md 4.1 │
 │ 2 Beads       → film mask (dots)           Flat pane → glass.md           │
 │ 3 Runs        → film mask (vertical lanes)                                │
 │ 4 Damp        → damp mask (patches, zone)                                 │
 │ 5 Fogged glass→ roughness, cleared tracks, bead bump                      │
 └───────────────────────────────────────────────────────────────────────────┘
   order of evaluation                         node-editor output it drives
   bead zone (1) ─► beads (2) ─┐
                    runs (3) ──┴─► film ─► darker, smooth, water coat ─► Principled
   zone (1), patches (4) ───────► damp ─► darker, hardly smoother, no coat
   glass: fog × (1 − tracks) ─► Roughness;  beads ─► Bump ─► Normal
```
- Two masks, two looks: a **film** is water standing on the surface, **damp** is water soaked into it. A damp
  patch given a water coat turns into a mirror.
- **A run needs a source.** Runs drawn alone appear from nowhere. The source is the bead zone: the runs start
  inside it, most of them near its top.

## 3. Code
- `scripts/blender/effects/condensation.py` (`effects.condensation`):
  - `wall_wet_mask(run_params, damp_params, bead_params, runs=True, damp=True, beads=True)` returns
    `mask(graph, position) -> (film, damp)`; each layer has its switch.
  - `wet_look(graph, shader, colour, roughness, film, damp)` applies both masks to a Principled shader and
    returns the new colour and roughness.
  - `fogged_glass(name, params, fog=True, tracks=True, beads=True)` builds the pane material.
  - Parameters: `RunParams`, `BeadParams`, `DampParams`, `FoggedGlassParams`.
- Heights are world z. The defaults fit a 6 m room with its floor at z = 0: set `top_height_m` and `lowest_m`
  (runs, beads, and the default glass tracks inside `fogged_glass`), `zone_bottom_m` and `zone_full_m` from the scene.
- Walls must run along the world x or y axis: the lanes are measured along those axes.
- Control: `scripts/controls/effects/condensation_graph_check.py` (every builder and switch).

## 4. Instructions and parameters, per layer
Values are starting points from one interior shot; size them from the shot (RULES MAT_02).

Conditions first: in a pool hall at 30 °C and 55 % humidity the dew point is about 20 °C, so glass, frames and
cold bridges get wet first; in a bath at 35 °C and 90 % it is about 33 °C, so nearly every surface is below it.

### 4.1 Bead zone
- Condensate gathers on the coldest surfaces: the ceiling, and the top of the walls. The zone covers every
  face that looks down and the walls from a height up, with a ragged lower edge.

| Parameter | Value |
|---|---|
| `zone_bottom_m`, `zone_full_m` | 2.4 m, 4.8 m in a 6 m room |
| `ragged_edge_m` | 0.7 m |
| `zone_damp` | 0.35 |

### 4.2 Beads
- Drops on a surface below the dew point range from 15 µm to about 2.5 mm; one that grows to roughly 2.5–5 mm
  slides. Two sizes of dot stand for them: small beads everywhere in the zone, larger merged ones among them.
- Sub-pixel from across a room: they read as a sparkle where a light source reflects, which is right.

| Parameter | Value |
|---|---|
| `small_per_m`, `small_share` | 170 (about 3 mm), 0.55 |
| `large_per_m`, `large_share` | 60 (about 8 mm), 0.22 |

### 4.3 Runs
- The wall is cut into vertical lanes; a lane holds at most one run with its own start height, length, width
  and sideways wander. Runs gather in groups along the wall.
- A run starts from a merged bead (a wider head) and ends in a swollen tip. A fed rivulet is about 4 mm wide and
  wanders with radii of 1–6 cm.
- The runs and the bead zone have their own heights: keep `top_height_m` inside the zone, or the runs lose
  their source.
- A film reflects the brightest thing in the room: against a dark wall the runs render as bright lines.

| Parameter | Value |
|---|---|
| `width_m` | 4–10 mm |
| `length_m` | 0.6–4.5 m |
| `top_height_m`, `top_bias` | 3.3–5.97 m, 2.5 (most starts near the ceiling) |
| `lane_width_m`, `share_of_lanes` | 0.07 m, 0.32 |
| `meander_m` | 0.012 m |

### 4.4 Damp
- A porous wall soaks up condensate before any of it runs: under the bead zone and in broad ragged patches.
  Damp darkens (`wet = dry ^ gamma`) and barely smooths; it has no water coat.
- No measured wet/dry ratio for plaster or concrete was found; wet sand reflects about half of dry.

| Parameter | Value |
|---|---|
| `patches_per_m`, `threshold` | 0.5, 0.42–0.62 |
| `strength` | 0.5 of the full darkening |
| `damp_roughness_gain` (in `wet_look`) | 0.8 |

### 4.5 Fogged glass
- A fogged pane is covered by drops of tens of micrometres; how milky it looks depends on their contact angle
  and cover, not their size. It is modelled as transmission roughness.
- A sliding drop sweeps a clear track that takes time to fog over again: the run mask clears the roughness.
- Real tracks are 4–10 mm wide. From across a room they fall under a pixel; the default tracks are widened to
  read from about 10 m, which is a declared exaggeration (RULES REN_01). Pass real sizes for a close pane.
- Condensation forms on the warm, humid side of the pane.

| Parameter | Value |
|---|---|
| `fog_roughness` | 0.22 (0.45 reads as frosted glass) |
| `clear_roughness` | 0.02 |
| Default tracks | 3–7 cm wide, 1–5 m long, lanes of 0.13 m |
| `bead_per_m`, `bead_height_m` | 260 (about 4 mm), 1.2 mm |

### Generic layers
| Layer | Reference | Note for this material |
|---|---|---|
| Wet look (gamma, water coat) | [wet-surfaces.md](wet-surfaces.md) §4.1 | `wet_look` applies it by the film and damp masks |
| Flat pane | [glass.md](../materials/glass/glass.md) | the fogged pane replaces the clear material |

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Runs appear from nowhere | no source drawn, or starts outside the zone | bead zone above them; `top_height_m` inside it (§4.1, §4.3) |
| Damp patches mirror the room | damp given the water coat | film and damp are separate masks (§4.4) |
| Pane reads as frosted glass | fog roughness too high | about 0.22 (§4.5) |
| Run tracks invisible on a far pane | real width is under a pixel | default widened tracks, declared (§4.5) |
| Runs read as rain | too many lanes carry a run, all starting mid-wall | lower `share_of_lanes`; starts in the bead zone (§4.3) |
| Beads or runs at the wrong height, or missing | defaults are for a 6 m room at z = 0 | set the heights from the scene (§4.1, §4.3) |

- Generic render problems: troubleshooting.md.
