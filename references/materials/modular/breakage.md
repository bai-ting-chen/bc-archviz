# Breakage: cracked and broken tiles, and what leaks out of them (first rules)

## 1. Overview
Cracks through ceramic units, flaked glaze, fallen pieces with cement behind them, and the grime, lime and rust that water carries out of the damage.

**State:** used in one study (a glazed facade in overcast light, user-approved) and proved on two other walls. Built and tested for ceramic panels
and tiles only; the rules for brick would be others.
**Use when:** glazed units break. Chipped brick: `references/materials/modular/brick.md`. Cracks in plaster or concrete: `references/effects/wear/cracks.md`.

## 2. Layers and node-editor diagram
```
 ┌─ BREAKAGE — PROCEDURE DIAGRAM ───────────────────────────────────────────┐
 │ 1 look      photographs: which kinds, how much, what follows             │
 │   ▼                                                                      │
 │ 2 choose    groups with a cause ─► kind of damage per panel              │
 │   ▼                                                                      │
 │ 3 crack     lines with changing width and flakes, in panel metres        │
 │   ▼                                                                      │
 │ 4 break     cut the plan ─► pieces: glaze, clay, cement behind           │
 │   ▼                                                                      │
 │ 5 leak      water walks down from the damage ─► stain image              │
 │   ▼                                                                      │
 │ 6 view      does the camera see it? ─► another seed                      │
 │   ▼                                                                      │
 │ 7 judge     near and at the size of the final picture                    │
 └──────────────────────────────────────────────────────────────────────────┘
```
Pieces are geometry, not a pattern in the shader: right at every distance, and each piece mirrors its own bit of sky. About 2,000 faces a panel.

## 3. Code
`scripts/blender/materials/modular/breakage/` (in Blender), used through `panels.panel_wall.hang_wall(panels, tones, damages)`:

| Module | Use |
|---|---|
| `damage_groups.py` | `damaged_panels(panels, share, seed, odds)`; `liability(panels)` to change before |
| `crack_pattern.py` | `broken(kind, size, rng)`: `across`, `corner`, `star`; `Damage`, `Crack` |
| `panel_cut.py`, `broken_piece.py`, `broken_panel.py` | cutting, moving and building the pieces; `Breakage` holds how far they move |
| `clay_material.py`, `cement_material.py` | bare body and what lies behind |
| `leak_stains.py`, `stain_layer.py` | `Leakage` dials, the stain image, its layer in glaze and cement |
| `damage_in_view.py` | `panels_in_view(panels, scene, covered)` |

Control: `scripts/controls/modular/broken_panels_check.py`; with a folder it renders two walls whole, broken and dry, and leaking.
**Switches:** `damages=None` (nothing broken), `Leakage(amount=0)` (dry), the glaze layer `stains`.

## 4. Instructions and parameters

### Step 1. Look
From about a hundred usable photographs read by two lookers (first rules: none showed large hung panels with open joints):
- **Most tiles are whole.** Damage sits in groups with a cause: a blow, the edge of an opening, under a balcony, the foot.
- **One crack shows two contrasts:** pale on dark glaze, dark on light glaze. What is pale is bare clay where glaze has flaked off.
- **Hairline, flake, hairline.** Flakes are slim, lie along the crack, 2 to 6 % of the tile's width, at intervals; most and widest at the joint
  and where cracks meet. Never an even border.
- **Path:** gentle bows with a few kinks, edge to edge; some fade out inside. Three arms at a branch. In long tiles breaks mostly run the short way.
- **Four things that must not be mixed into one pattern:** breaks through the body; the net of crazing in the glaze only (cells of 1 to 2 cm, seen
  near by only); glaze lost without a crack, with clay and no hole; a star from a blow, with unequal arms and often a crushed middle. One cell
  pattern for all of them reads as none of them.
- **At the joint** a crack in bedded tiles goes on, shifts or stops. Hung panels do not touch; that each breaks alone is an assumption.

Photographs found under "cracked tile" are often glass, concrete paving or collages: check the material before counting.

### Step 2. Choose
- `share` counts all panels, `damaged_panels` places them in groups with whole ones between. Set `liability` to 0 where nothing presses or hits: a top
  course that breaks looks like a building fault and opens a gap at the coping.
- One seed for each facade: mirrored ones show mirrored blows.

| Share broken | Reads as |
|---|---|
| about 1 in 60 | well kept |
| about 1 in 25 | aged; first noticed as weathering, then as cracks |
| about 1 in 10 | neglected |

### Step 3. Crack
Draw a sheet of twenty flat patterns first, on tiles of the real size with their joints and the real crack widths: shapes are judged there in seconds, and
damage at an edge only shows beside its joint. Sizes follow the tile's short side.

### Step 4. Break
- Some pieces stand askew by half a degree or a millimetre, others have not moved. Pieces only ever move apart. Limit the travel, not the angle, or a
  long piece dives into the wall.
- **Clay** is matt, warm buff to grey, rusty or dirty in the corner under the standing glaze. Pale on dark glaze it needs clear contrast; near snow
  it must stay warm, or it is taken for snow.
- **Behind a lost piece lies grey cement** (user), sandy, with pits and damp patches, dirty under the overhanging edge, and it fills the joint beside the
  hole. Fine horizontal trowel lines make it read as weathered wood.
- The edge that stays is bitten in a few places, not cut.
- Check that the cement lies in front of the core or backing everywhere; at a narrow corner column the core stood closer than elsewhere.

### Step 5. Leak
Cracks never come alone (user): dirt, leakage and wear belong to them.
- **Few strong runs, many short ones, some cracks dry.** Strong leaks are bundles of threads. They cross the joint on to the panel below.
- Grime, lime and rust; lime dries with a brown edge. A strong leak also spreads a wide thin film.
- **Dirt gathers at the source:** round the bare clay, on the lower lip, at the joint. Runs without it look drawn.
- Runs are nearly plumb on glaze, and each of their two edges wavers for itself. Dirt takes the gloss off.

| `Leakage` | Start |
|---|---|
| `dry_share` | 0.4 |
| `reach_m`, `unevenness` | 0.10, 0.8: a few runs go five times as far |
| `kinds` (grime, lime, rust) | 0.64, 0.20, 0.16 |

### Step 6. View
A share says little about a picture: balconies hide panels and snow covers them. Rate about a hundred seeds with `panels_in_view` (give `covered` a
mask of what lies on the wall), count fallen corners in the open (`Damage.lost_at`), throw out arrangements with mirrored stars or everything on one side, and take the best.

### Step 7. Judge
Near, and at the final picture's pixel size (RULES MAT_02). At 5 mm per pixel a hairline is invisible, an open crack a line weaker than the joints, a flake one or two
pixels, a lost corner of a hand's size plain. No line may be stronger than the joints.
1. Are most units whole, and has the damage a cause? 2. Is any shape repeated? 3. Do flakes come at intervals? 4. Do some pieces sit askew and
others not? 5. Is the clay matt, and as thick as the unit at the break? 6. Do the runs start at the damage? 7. Could clay or lime be taken for snow?

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Cracks read as a stamped pattern | one cell pattern for breaks and crazing | real pieces, one kind per panel (steps 1, 3) |
| Flakes look like stickers | no depth at the lip, one tone | flake depth, rust in the corner (step 4) |
| Runs look like strings of beads | both edges swell together | an own waver for each edge (step 5) |
| Runs look like charcoal | round noise breaks them up | noise stretched upright (step 5) |
| Runs look drawn | long, even, clean at the source | shorter, some dry, dirt at the source (step 5) |
| A hole shows the dark core | cement behind the core | `cement_share` (step 4) |
| Damage not noticed in the whole picture | hidden, or all small | another seed; a few larger corners (step 6) |

Generic problems: troubleshooting.md.
