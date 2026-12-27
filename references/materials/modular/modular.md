# Modular materials: units laid with joints

## 1. Overview
What brick, planks, tiles and laid stone have in common: how units are set out, built and jointed. Read this page, then the unit's own.

| Units | Page |
|---|---|
| Brick walls and piers, brick paving | [brick.md](brick.md) |
| Plank and herringbone floors, parquet | [planks.md](planks.md) |
| Ceramic tiles and hung ceramic panels | [tiles.md](tiles.md) |
| Stone pavers, large stone tiles, slab floors | [stone-units.md](stone-units.md) |
| Cracks, broken units, what leaks out of them | [breakage.md](breakage.md) |

**Not here:** glass block (glass-block.md), the look of the stone itself (stone.md), board marks in cast concrete (board-formed-concrete.md). The band layout
for those marks comes from `layout/bonds.board_impressions`.

## 2. Layers and node-editor diagram
```
                       MODULAR MATERIALS — LAYER DIAGRAM
 ┌───────────────────────────────────────────────────────────────────────────┐
 │ SPECIFIC (§4)                                                             │
 │ 1 Way       → real units, or a drawn pattern                              │
 │ 2 Set-out   → units and joints from the Rhino massing                     │
 │ 3 Units     → 3D pieces with rounded edges, each a little off             │
 │ 4 Joints    → a surface or backing of their own                           │
 │ 5 Shading   → unit and joint as separate materials                        │
 │ GENERIC     → tone per unit, dirt, wetness (end of §4)                    │
 └───────────────────────────────────────────────────────────────────────────┘
   way (1) ─► set-out (2) ─► unit meshes (3) ─► unit material (5)
                         └─► joint mesh (4)  ─► joint material (5)
```
**Switches (RULES MAT_05):** each page names its own; every one can turn off relief, tone and damage by itself.

## 3. Code
`scripts/blender/materials/modular/`:

Brick and planks share one builder; ceramics have their own, because thin pieces on curved walls and solid units in exact millimetres are made
differently.

| Package | Builds | For |
|---|---|---|
| `layout/` (runs outside Blender), `build/` | solid units with a mortar or joint surface, from set-out records in exact millimetres | brick, planks, paving |
| `panels/` | thin pieces from quads in world metres, also on a curved plan | tiles, hung panels |
| `drawn_tiles/` | a shader pattern on a flat surface | plain tiled walls far from the camera |
| `drawn_stone/` | the same for stone | pavers, large stone tiles |
| `breakage/` | cracks, pieces, cement, leaks | panels |

Controls: `scripts/controls/modular/`, `scripts/controls/drawn_tiles/`.

## 4. Instructions and parameters, per layer

### 4.1 Real units or a drawn pattern
Bump and displacement on one flat wall miss the true outline at a grazing angle, and every joint keeps one plane of reflection. Real units cost
memory and nothing else.

| Shows in the shot | Way |
|---|---|
| joint depth or shadow, a wall end, a corner, a curved plan, glossy units that must each reflect differently, damage | real units |
| none of these: a plain flat wall or floor whose joints are a pixel or two | drawn pattern (tiles.md §4.6, stone-units.md) |

### 4.2 Set-out
- Rhino keeps the massing and the set-out dimensions; Blender makes the units.
- Measure the real unit and both joint widths first (the bed is often wider than the head).
- Joints must line up with corners, openings and course lines of the building, and run round a corner at one height.

### 4.3 Units
- **Nothing is laid perfectly.** Each unit gets a small tilt and step of its own; on glossy units that alone breaks the reflection from piece to piece.
- Round the edge. The mesh needs a line where the rounding ends, or the curve shades the whole face.
- **A field stored on points, such as the distance to the edge, needs a mesh line where it stops mattering.** One large face stretches the edge's
  value over the corner: pale triangles in every corner of every unit.

### 4.4 Joints
- A joint is a place, not a line: seen square on it has a depth, from the side it closes.
- No two joints read alike: some dark, some filled with pale dirt.

### 4.5 Shading
- Tone and gloss vary per unit; slow drift of tone and dirt runs across the joints without noticing them.

### Generic layers, modular settings
| Layer | Reference | Note for this material |
|---|---|---|
| Tone, roughness per unit | [variation-per-unit-shading.md](../../effects/variation-per-unit-shading.md) | key: instance, object, or `tile-random` on panels |
| Units that tilt or step | [variation-per-unit-geometry.md](../../effects/variation-per-unit-geometry.md) | in the build for panels; move brick units after the build |
| Dirt and water marks | [wear.md](../../effects/wear/wear.md) | joints carry more than faces |
| Rain | [wet-surfaces.md](../../effects/wet-surfaces.md) | porous masonry values |

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Pale or dark triangles in the corners of units | a point field stretched over one large face | a mesh line where the field ends (§4.3) |
| A whole wall mirrors as one sheet | all units in one plane | tilt and step (§4.3) |
| The same wear on two mirrored facades | one random seed for both | a seed for each side |
| Joints look drawn on | flush, one tone, no raking light | depth and uneven filling (§4.4) |

Generic problems: troubleshooting.md.
