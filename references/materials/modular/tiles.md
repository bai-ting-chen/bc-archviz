# Tiles and ceramic panels

## 1. Overview
Glazed ceramic: small tiles bedded in grout, and large panels hung with open joints; whole. Broken ones, and what leaks out of them:
[breakage.md](breakage.md).

**Use when:** glazed units. Stone slabs, pavers or large stone tiles: stone.md (plain text). Units and joints in general:
`references/materials/modular/modular.md`.

## 2. Layers and node-editor diagram
```
                            TILES — LAYER DIAGRAM
 ┌───────────────────────────────────────────────────────────────────────────┐
 │ SPECIFIC (§4)                                                             │
 │ 1 Way        → real pieces, or a drawn pattern                            │
 │ 2 Set-out    → one quad per tile, in world metres                         │
 │ 3 Pieces     → rounded rim, own tilt and step; tile-uv, edge-m ...        │
 │ 4 Glaze      → tone, streaks, blotches, rim, clouds, grime, runoff        │
 │ 5 Joints     → dark backing, or grout                                     │
 │ 6 Drawn      → layout, glaze and grout in one shader                      │
 │ GENERIC      → modular.md, end of §4                                      │
 └───────────────────────────────────────────────────────────────────────────┘
   real:   set-out (2) ─► pieces (3) ─► mesh attributes ─► glaze (4)
                                     └► backing or grout (5)
   drawn:  mapping ─► layout ─► surface ─► one material (6)
```
**Switches (RULES MAT_05):** each glaze layer is a named Value node, set by `layers` (0 switches it off); the drawn pattern has `toggle` and
`disabled_features`.

## 3. Code
Real pieces, `scripts/blender/materials/modular/panels/`:

| Module | Use |
|---|---|
| `hung_panels.py` | `HungPanels(quads, exposure, PanelFit(...), seed)`: all pieces with their tilt, step and random numbers |
| `glazed_panel.py` | `glaze_material(tones, layers=..., stain_image=...)`; `LAYERS` names the layers |
| `panel_joints.py` | `joint_material()`, backing and grout |
| `panel_wall.py` | `hang_wall(panels, tones, damages, ...)`: the whole wall as objects |

Control: `scripts/controls/modular/broken_panels_check.py` (small grouted square tiles, wide slabs on a curved wall); with a folder it renders both.

Drawn pattern, `scripts/blender/materials/modular/drawn_tiles/`: `tile_mapping.py`, `tile_layout.py`, and `tile_surface.py` as the one import point
(`tile_material`, `set_param`, `toggle`, `use_bump`, `use_displacement`). Controls in `scripts/controls/drawn_tiles/`: `tile_mapping_check.py`,
`tile_layout_check.py`, `tile_surface_check.py`, `tile_graph_check.py`.

**Shortest use**, a wall in running bond with nothing broken:
```python
quads, exposure = [], []                       # quads: (n, 4, 3) world metres
for row in range(rows):
    edges = np.arange(columns + 1) * tile_width_m - (row % 2) * tile_width_m / 2
    edges = np.unique(np.clip(np.append(edges, wall_width_m), 0, wall_width_m))      # half tiles at the ends
    for x0, x1 in zip(edges[:-1], edges[1:]):
        z0, z1 = row * tile_height_m, (row + 1) * tile_height_m
        quads.append([(x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1)]); exposure.append(1.)
panels = HungPanels(np.array(quads), np.array(exposure), PanelFit(joint=.003, thickness=.008, rim_radius=.0012))
hang_wall(panels, tones, layers={"runoff": .25}, grout=joint_material((.34, .33, .30), (.42, .41, .38), "grout"))
```
Broken tiles: `damages=damaged_panels(...)` ([breakage.md](breakage.md)).

## 4. Instructions and parameters, per layer

### 4.1 Real or drawn
modular.md §4.1 decides. Glazed tile leans to real pieces: what tells a tiled wall from a printed one is that every tile mirrors a slightly other
piece of its surroundings.
- **Which way joints run on returns, soffits and rings is a per-project decision of the user.** Keep it a switch.

### 4.2 Set-out
- One quad per tile, counter-clockwise from its lower left corner seen from outside, joint included: neighbouring quads share their edges. Curved
  plans need nothing more than quads that follow them.
- Run course lines round corners at one height. Leave corners as two pieces that meet, not as one bent one.
- `exposure` per tile: 1 on the open front, 0.7 to 0.8 on upper reveals and soffits of open frames, about 0.5 to 0.6 deep in loggias. Rain never
  washes sheltered faces, so they carry a film of grime; without it reveals and soffits come out almost as pale as the front.

### 4.3 Pieces
`PanelFit` takes metres; the table gives millimetres.

| `PanelFit` | Hung panel, about 0.2 × 0.55 m | Bedded tile, about 0.15 m |
|---|---|---|
| `joint` / `thickness` / `rim_radius` | 7 / 12 / 1.8 mm | 3 / 8 / 1.2 mm |
| `corner_offset`, `step`, `shift` (one sigma) | about 1 mm | about 0.3 mm |
| `camber` | 0.4 mm | 0.1 mm |

### 4.4 Glaze
- **In order of importance:** low roughness, so that sky and neighbours show in it; tone per piece; then very weak streaks. Streaks of 15 to 20 %
  read as wood veneer.
- `tones`: three linear albedos of the glaze, dark to pale; every piece takes its own place between them.
- Grime, slow clouds of tone and old drip marks run over the joints; streaks and blotches start anew on every piece.

| Layer | Strength |
|---|---|
| roughness | 0.09 to 0.20 per piece, a little more in blotches |
| tone per piece | 0.86 to 1.13 |
| streaks / blotches | ±4 % / ±9 % |
| thin glaze at the rim | 16 % paler within 1 mm, gone at 7 mm |
| `runoff`, old drip marks | 1 for a tall weathered facade, about 0.25 for a small or new wall |

### 4.5 Joints
- Open joints: `hang_wall` closes the wall behind them with a dark backing; `backing` takes another material.
- Bedded tiles: `grout=joint_material(two close tones)`, `grout_recess_m` about 2 mm. Grout stays standing where a tile has broken away.

### 4.6 Drawn pattern
One shader on a flat, unbroken surface: cheap, for plain walls whose joints are a pixel or two. It cannot break, and at a grazing angle it stays flat.
- Every surface knob sits on the `TileLayout` and `TileFinish` group nodes, set with `set_param` or `toggle`.
- The displacement mode and its objects are stored in the material, so a structural `set_param` applies them again. `use_bump` undoes the shader side but
  leaves the subdivision modifiers and their cost on the objects: remove them by hand.
- `use_displacement` moves the full relief, for a near view on objects in frame. On a whole room it pulls the walls' boundary edges inward along
  the joint recess and opens bright slits to the sky at floor and ceiling, and dicing every wall can exhaust the graphics memory
  ([render-settings.md](../../renderer/render-settings.md) › Memory).

#### Mapping (metre UVs)
- `tile_mapping.planar_uv`, `cylinder_uv` and `annulus_uv` write metre UVs on Rhino
  meshes. Cylinder UVs use arc length on curved walls. `annulus_uv(ring, center_xy, radius, origin, like=wall)`
  continues a wall's columns onto a ring; centre, radius and origin are those of the wall.
- Which way joints run on returns and soffits is a per-project decision. Keep it a switch.

| Parameter | Value |
|---|---|
| Planar | `planar_uv` |
| Curved wall | `cylinder_uv` (arc length) |
| Ring | `annulus_uv(ring, center_xy, radius, origin, like=wall)` |
| Joint direction on returns and soffits | per-project switch |

#### Layout (Tile ID, Tile UV, joints)
- `tile_layout.add_layout` turns the metre coordinate into Tile ID, Tile UV, signed
  Edge (m), Joint, Cell and Tile Size.
- Set the bond, rotation, origin, corner radius and per-tile jitter on the layout.

| Parameter | Value |
|---|---|
| Bond | stack or running |
| Rotation, origin | set on the layout |
| Corner radius | set on the layout |
| Per-tile jitter | set on the layout |
| Outputs | Tile ID, Tile UV, Edge (m), Joint, Cell, Tile Size |

#### Surface (glaze, grout, finish)
- `tile_surface.tile_material(...)` is the material. It is either a glaze coat over any
  PBR face (albedo normalised, each tile its own patch of the map) or a procedural glaze.
- Rounded shoulder and recess are metre height. Grout and patchy joint dust sit at the joints.
- Per-tile tint, gloss and tilt, waviness and specks are all on the finish.

| Parameter | Value |
|---|---|
| Glaze source | PBR face (albedo normalised) or procedural |
| Edge profile | rounded shoulder and recess, metre height |
| Joints | grout and patchy joint dust |
| Per tile | tint, gloss, tilt, waviness, specks |

Generic layers: the table at the end of modular.md §4.

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Glaze looks like stained wood | streaks too strong | ±4 % (§4.4) |
| Tiles look like paint or plastic | gloss alike on all pieces, or too rough to mirror | roughness and tilt per piece (§4.3, §4.4) |
| Reveals and soffits as pale as the front | no exposure value | `exposure` per tile (§4.2) |
| Sky shines through the joints | no backing | `hang_wall` with its backing (§4.5) |
| Bright slits to the sky at floor and ceiling (drawn) | full relief displaced on a whole room | bump, or displace only near objects (§4.6) |

Generic problems: troubleshooting.md.
