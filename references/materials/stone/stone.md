# Stone

## 1. Overview
Natural stone and its finish: polished granite, honed limestone and marble.

**Use when:** the look of the stone itself, also on a counter, a table or a solid block. Pavers, stone tiles and slab floors:
`references/materials/modular/stone-units.md`.

## 2. Layers and node-editor diagram
No stack: each entry (§4) is one material with its own inputs, and they are not combined.

## 3. Code
- `scripts/blender/materials/stone/granite.py`: `polished_granite(name, grain_m=, roughness=, base=, flecks=)`.
- Honed stone has no builder: a PBR map with the roughness of §4.2.
- Control: `scripts/controls/material_graph_check.py` topic `stone` (node-graph baseline).

## 4. Instructions and parameters, per layer

### 4.1 Polished speckled granite
- World-space Voronoi crystals sized to the real grain; the cell value drives a CONSTANT ramp of 3–4 stone tints. Cut faces and edges agree.
- Edges by a Bevel modifier.
- Polished dark granite measures far darker than intuition suggests. Take the albedo off a reference, not from memory.

| Parameter | Value |
|---|---|
| Tints | 3–4, on a CONSTANT ramp |
| IOR | 1.55 |
| Roughness | low |
| Coat | none |
| Edges | Bevel modifier |

### 4.2 Honed limestone and marble
- Honed stone shows soft, blurred reflections of walls and people.
- A roughness exported from another renderer (for example 0.9) is not a Cycles value. Set it against the reference.

| Parameter | Value |
|---|---|
| Roughness | ~0.3–0.5, modulated by the map |

Generic layers: none with settings of its own for stone.

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Granite reads too light | albedo set from memory | take the albedo off a reference (§4.1) |
| Honed stone roughness 0.9 | another renderer's value used as is | set it against the reference, ~0.3–0.5 (§4.2) |

Generic problems that show up in any material are in troubleshooting.md.
