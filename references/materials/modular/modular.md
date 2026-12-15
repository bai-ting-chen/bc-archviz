# Modular materials with joints

## 1. Overview
Units laid with real joints: brick walls and piers, plank and herringbone floors, brick paving, cast board bands.

**Use when:** the joint's depth, shadow or outline shows (a photo view or closer, a grazing view, a wall end). Far
away, or for glazed tile and large stone, the shader layouts are enough: tiles.md, stone.md (plain text). Glass
block: glass-block.md.

## 2. Layers and node-editor diagram
```
                       MODULAR MATERIALS — LAYER DIAGRAM
 ┌───────────────────────────────────────────────────────────────────────────┐
 │ SPECIFIC (§4)                                                             │
 │ 1 Set-out   → units and joints in exact mm, from the Rhino massing        │
 │ 2 Units     → instanced 3D pieces: rounded edges, chips                   │
 │ 3 Joints    → one continuous surface with a real section                  │
 │ 4 Shading   → unit body and joint as two separate materials               │
 │ GENERIC     → tone per unit, dirt, wetness (end of §4)                    │
 └───────────────────────────────────────────────────────────────────────────┘
   set-out (1) ─► joint graph ─► joint mesh (3) ─► joint material (4)
   set-out (1) ─► unit instances (2) ─► unit material (4)
```
- **Why geometry:** bump and adaptive displacement on a flat wall miss the true outline at a grazing angle, and a
  bake flattens the chips. Maps carry only what is smaller than about 2 px (pores, fine sand).
- **Switches (RULES MAT_05):** `chips=False`; profile `flush` removes the joint relief; each shading layer its own.

## 3. Code
`scripts/blender/materials/modular/`:
- `layout/` (runs outside Blender): `bonds.brick_panel`, `bonds.planks`, `bonds.board_impressions`, `wall.pier_wall`,
  `courses.sloped_course`, `paving.paving`, `brick.Brick` (sizes), `coverage.measure` (gap and overlap check).
- `build/assemble.py`: `build_modular(charts, unit_material, joint_material, ...)`; `build/placement.py`: `Chart`
  puts a layout in the world.
- Controls in `scripts/controls/modular/`: `uv run --no-project --with pytest --with numpy python -m pytest .` for the
  set-out and mesh rules; `modular_sheet.py` renders all joint profiles, a pier and paving.

## 4. Instructions and parameters, per layer

### 4.1 Set-out
- Rhino keeps the massing and the set-out dimensions; Blender generates the units. Measure the real unit and both joint
  widths first (the bed is often wider than the head), and give them to `Brick`.
- Pick a layout, wrap it in a `Chart` (`origin_mm` at its lower left, `slope_deg` 90 for a floor, `below` for the chart
  it stands on), then run `coverage.measure`: excess, shortfall and overlap must all be 0.
- A pattern the helpers do not have: write its own `Unit` and `Face` records and hand them to the same builder.
  Example: long narrow parquet, because `paving` assumes units of two square cells.
- Keys (`unit.key`) stay the same across rebuilds: seed tone and wear from them with `records.variation`.
- Not covered: walls surveyed from a photo, with uneven courses and out-of-square piers.

| Parameter | Value |
|---|---|
| Bonds | stretcher, flemish, english, stack; herringbone, basket-weave |
| Minimum cut | 1/4 unit length (`minimum_cut_mm`) |
| Treatment | `filled`; `open` (gap, no joint mesh); `impression` (cast board bands) |

### 4.2 Units
- Each unit is a linked copy of one of 16 seeded shapes per size. Up to 500 units per chart stay separate objects that
  can be edited by hand; above that they are instanced.
- **A chip must open onto the unit's own body.** Keep the joint mesh behind it, or the broken corner shows mortar.
- Give a chip a broken, uneven edge and a slightly different tone from the weathered face.

| Parameter | Value |
|---|---|
| Edge radius | 2.5 mm clay; ~1 mm timber |
| Chip depth / reach | 3-5 mm / 7-13 mm |

### 4.3 Joints
- The section (`Layout.profile`, set with `dataclasses.replace`) is what reads in raking light: `flush`, `weathered`,
  `struck`, `concave`, `v`, `raked`, `beaded`, `tuckpointed` (pass `fillet_material`). Relief is 3 mm.
- An open floor joint needs a dark subfloor below it.

### 4.4 Shading
- **Two materials.** Mesh attributes for masks: `unit-edge-mm` (distance to the edge), `arris`, `mortar`, `rest-pos`
  (position before rounding and chips, in metres).
- **Mortar is sand, not paint.** Grains of 0.15-2.36 mm: real geometry where a grain is larger than about 2 px,
  a Voronoi grain pattern below that. Paste slightly darker than the grains.
- **Brick:** a scanned face detail per unit, each with its own crop and the colours from the unit's key; darker,
  harder-fired units are a separate group (often headers), not a random tint.

### Generic layers, modular settings
| Layer | Reference | Note for this material |
|---|---|---|
| Tone, roughness per unit | [variation-per-unit-shading.md](../../effects/variation-per-unit-shading.md) | key: instance or object |
| Units that tilt or step | [variation-per-unit-geometry.md](../../effects/variation-per-unit-geometry.md) | move the units after the build |
| Dirt and water marks | [wear.md](../../effects/wear/wear.md) | joints carry more than faces |
| Rain | [wet-surfaces.md](../../effects/wet-surfaces.md) | porous masonry values |

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| "unit is too thin" error | the field size leaves a sliver | change the field by a few cm (§4.1) |
| Broken corners show mortar | joint mesh level with the unit face | joint behind the chip (§4.2) |
| Joints look drawn on | flush section, or no raking light | pick the real section (§4.3) |
| Mortar looks like plaster | no grain at view scale | graded sand (§4.4) |

Generic problems: troubleshooting.md.
