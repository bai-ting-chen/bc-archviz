# Planks

## 1. Overview
Plank, herringbone and parquet floors as real boards with open joints. This page lays them; how the wood looks is `references/materials/wood/wood.md`.
Set-out, units and joints in general: `references/materials/modular/modular.md`.

## 2. Layers and node-editor diagram
```
                             PLANKS — LAYER DIAGRAM
 ┌───────────────────────────────────────────────────────────────────────────┐
 │ SPECIFIC (§4)                                                             │
 │ 1 Set-out   → board widths, random lengths, seams                         │
 │ 2 Boards    → 3D pieces with a small edge radius                          │
 │ 3 Seams     → open, with a dark subfloor below                            │
 │ GENERIC     → the wood material; modular.md, end of §4                    │
 └───────────────────────────────────────────────────────────────────────────┘
   set-out (1) ─► boards (2) ─► wood material
   set-out (1) ─► gaps (3) ─► subfloor below
```
**Switch:** `chips=False`.

## 3. Code
The builder of `scripts/blender/materials/modular/build/assemble.py` (`build_modular`) with `layout/bonds.planks` (random lengths, open 2 mm seams).
Controls: `test_bonds.py` and `test_network.py` in `scripts/controls/modular/` check the layout; no render of a plank floor yet.

## 4. Instructions and parameters, per layer

### 4.1 Set-out
- `bonds.planks(width_mm, courses, seed)` for straight boards of 145 mm. Its rows are drawn apart from each other, so two may end at one line: look at
  neighbouring seams and take another seed.
- Herringbone and parquet: write their own `Unit` and `Face` records with the real sizes and `treatment="open"`. `paving.paving` lays pavers of brick size in
  filled 10 mm joints; only its pattern is of use here.
- Wrap the layout in a `Chart` with `slope_deg` 90, then run `coverage.measure` on the layout: excess, shortfall and overlap must all be 0.
- Which way the boards run is the project's decision.

### 4.2 Boards
- Orient the grain along each board, and give every board its own part of the map (key: the unit).

| Parameter | Value |
|---|---|
| Edge radius | about 1 mm |

### 4.3 Seams
- Treatment `open`. The gap needs a dark subfloor below it, or light comes through.

Generic layers: the table at the end of modular.md §4.

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Light shows through the seams | nothing below the open joint | a dark subfloor (§4.3) |
| Neighbouring boards show one figure | one crop of the map | a crop per unit (§4.2) |
| Dark floor reads grey at a low angle | glossy coat | wood.md |

Generic problems: troubleshooting.md.
