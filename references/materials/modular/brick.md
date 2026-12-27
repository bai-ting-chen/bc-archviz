# Brick

## 1. Overview
Brick walls, piers and paving with real mortar joints. Set-out, units and joints in general: `references/materials/modular/modular.md`.

## 2. Layers and node-editor diagram
```
                              BRICK — LAYER DIAGRAM
 ┌───────────────────────────────────────────────────────────────────────────┐
 │ SPECIFIC (§4)                                                             │
 │ 1 Set-out   → bond, cuts and quoins in exact mm                           │
 │ 2 Bricks    → instanced 3D pieces: rounded edges, chips                   │
 │ 3 Mortar    → one continuous surface with a real section                  │
 │ 4 Shading   → fired clay and mortar                                       │
 │ GENERIC     → modular.md, end of §4                                       │
 └───────────────────────────────────────────────────────────────────────────┘
   set-out (1) ─► joint graph ─► mortar mesh (3) ─► mortar material (4)
   set-out (1) ─► brick instances (2) ─► brick material (4)
```
**Switches:** `chips=False`; profile `flush` removes the joint relief.

## 3. Code
`scripts/blender/materials/modular/`:
- `layout/` (runs outside Blender): `brick.Brick` (sizes), `bonds.brick_panel`, `wall.pier_wall`, `paving.paving`, `coverage.measure(layout)` (gap and overlap
  check); `courses.sloped_course` gives the units of a leaning course, but `Chart` lays them level: place them by their own angle.
- `build/assemble.py`: `build_modular(charts, unit_material, joint_material, ...)`; `build/placement.py`: `Chart` puts a layout in the world.
- Controls in `scripts/controls/modular/`: `uv run --no-project --with pytest --with numpy python -m pytest .` for the set-out and mesh rules;
  `modular_sheet.py` renders all joint profiles, a pier and paving.

## 4. Instructions and parameters, per layer

### 4.1 Set-out
- Give the measured brick and both joint widths to `Brick`. Pick a layout, wrap it in a `Chart` (`origin_mm` at its lower left, `slope_deg` 90 for
  a floor, `below` for the chart it stands on), then run `coverage.measure` on the layout: excess, shortfall and overlap must all be 0.
- A pattern the helpers do not have: write its own `Unit` and `Face` records and hand them to the same builder.
- Keys (`unit.key`) stay the same across rebuilds: seed tone and wear from them with `records.variation`.
- Not covered: walls surveyed from a photo, with uneven courses and out-of-square piers.

| Parameter | Value |
|---|---|
| Bonds | stretcher, flemish, english, stack; paving: herringbone, basket-weave |
| Minimum cut | 1/4 unit length (`minimum_cut_mm`) |
| Treatment | `filled`; `open` (gap, no joint mesh) |

### 4.2 Bricks
- Each brick is a linked copy of one of 16 seeded shapes per size. Fewer than 500 per chart stay separate objects that can be edited by hand; from
  500 on they are instanced.
- **A chip must open onto the brick's own body.** Keep the mortar mesh behind it, or the broken corner shows mortar.
- Give a chip a broken, uneven edge and a slightly different tone from the weathered face.

| Parameter | Value |
|---|---|
| Edge radius | 2.5 mm |
| Chip depth / reach | 3-5 mm / 7-13 mm |

### 4.3 Mortar
- The section (`Layout.profile`, set with `dataclasses.replace`) is what reads in raking light: `flush`, `weathered`, `struck`, `concave`, `v`,
  `raked`, `beaded`, `tuckpointed` (pass `fillet_material`). Relief is 3 mm; the fillet of `tuckpointed` stands 2 mm proud.

### 4.4 Shading
- Mesh attributes for masks: `unit-edge-mm` (distance to the edge), `arris`, `mortar`, `rest-pos` (position before rounding and chips, in metres).
- **Mortar is sand, not paint.** Grains of 0.15-2.36 mm: real geometry where a grain is larger than about 2 px, a Voronoi grain pattern below that.
  Paste slightly darker than the grains.
- **Clay:** a scanned face detail per brick, each with its own crop and the colours from the brick's key; darker, harder-fired bricks are a separate
  group (often headers), not a random tint.

Generic layers: the table at the end of modular.md §4.

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| "unit is too thin" error | the field size leaves a sliver | change the field by a few cm (§4.1) |
| Broken corners show mortar | mortar mesh level with the brick face | mortar behind the chip (§4.2) |
| Joints look drawn on | flush section, or no raking light | pick the real section (§4.3) |
| Mortar looks like plaster | no grain at view scale | graded sand (§4.4) |

Generic problems: troubleshooting.md.
