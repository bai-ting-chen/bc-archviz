# Laid stone

## 1. Overview
Stone that is laid with joints: long pavers, large stone tiles and slab floors. How the stone itself looks, polished or honed:
[stone.md](../stone/stone.md).

**Use when:** natural stone in units. Glazed tile: tiles.md. Set-out, units and joints in general: `references/materials/modular/modular.md`.

## 2. Layers and node-editor diagram
```
                          LAID STONE — LAYER DIAGRAM
 ┌───────────────────────────────────────────────────────────────────────────┐
 │ SPECIFIC (§4), one of three                                               │
 │ 1 Long pavers   → running bond drawn over a stone map                     │
 │ 2 Large tiles   → stack bond drawn with its own stone                     │
 │ 3 Slab floor    → one object per slab, any stone material                 │
 │ GENERIC         → tone per unit; modular.md, end of §4                    │
 └───────────────────────────────────────────────────────────────────────────┘
   1, 2: brick pattern ─► tone per unit, joint ─► Base Color; joint ─► Bump
   3:    slab objects ─► stone material × tone per object ─► Base Color
```
**Switches:** none of their own; equal tones and a joint of 0 leave the bare stone.

## 3. Code
`scripts/blender/materials/modular/drawn_stone/`:

| Module | Use |
|---|---|
| `pavers.py` | `long_pavers(tex_id, name, target, row=, length=, mortar=, long_axis="Y")` |
| `stone_tiles.py` | `stone_tiles(name, tile=(1.2, .6), grout=, albedo=, roughness=, coat=)` |

Slab floors have no code of their own. Control: `scripts/controls/material_graph_check.py` topic `laid_stone` (node-graph baseline).

**Not proved:** real stone units with depth in the joints. Pavers and tiles here are drawn, so their joints stay flat at a grazing angle; when that shows
(modular.md §4.1), the builders for brick (`build/`) and ceramic pieces (`panels/`) are the place to start.

## 4. Instructions and parameters, per layer

### 4.1 Long pavers
- The brick pattern runs on (y, x), so that the long axis lies across the façade. Read the direction from which vanishing point the long joints run to.
- **Mortar has to stay legible at frame scale.** Too thin, or too close in tone, and the joints vanish. Give it real width and a clearly darker grey, then
  set the tone per paver.

| Parameter | Value |
|---|---|
| `long_axis` | world axis of the long side, from the vanishing point |
| `mortar` | at least 8 mm |
| `mortar_color` | clearly darker grey |
| `tone` | two multipliers on the map; every paver lies between them |

### 4.2 Large tiles
- Stack bond on `BoxUV`; tone per tile, clouds and specks in the stone, recessed joints.
- Floors are glossier than walls and carry a coat.

| Parameter | Value |
|---|---|
| `tile`, `grout` | the real size; joint about 2 mm |
| `tone_variation` | ±0.05 |
| `roughness` | [stone.md](../stone/stone.md) §4.2 |
| `coat` | floors only |

### 4.3 Slab floors
- Model each slab or band as its own object, with any stone material. Variation per object (RULES MAT_04) makes neighbours differ, as laid stone does.
- Joints are a material hairline, slightly darker, not a gap.

| Parameter | Value |
|---|---|
| Unit | one object per slab or band |
| Joint | hairline, ≤ 1 mm, slightly darker |

### Generic layers, laid-stone settings
| Layer | Reference | Note for this material |
|---|---|---|
| Tone per unit | [variation-per-unit-shading.md](../../effects/variation-per-unit-shading.md) | slab floors: key on the object; pavers and tiles bring their own |

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Mortar invisible at frame scale | joints too thin, or too close in tone | real width, clearly darker grey (§4.1) |
| Joints read as gaps | joint built as a gap | hairline, ≤ 1 mm, slightly darker (§4.3) |
| Neighbouring slabs look identical | one object, or no variation per object | separate slabs with variation (§4.3) |

Generic problems: troubleshooting.md.
