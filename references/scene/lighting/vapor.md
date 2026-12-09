# Vapor over water

## 1. Overview
Low, drifting vapor over warm water: a bath, a hot pool, dry-ice style ground fog.

**Use when:** the vapor has visible shape. Even site fog and mist by visibility distance: `references/scene/lighting/fog.md`.

## 2. Layers and node-editor diagram
```
                         VAPOR OVER WATER — LAYER DIAGRAM
 ┌───────────────────────────────────────────────────────────────────────────┐
 │ SPECIFIC (§4)                              GENERIC (own reference)        │
 │ 1 Layer         → density (height field)   Volume bounces → fog.md step 5 │
 │ 2 Room patches  → density × 0..1           Light, exposure → lighting     │
 │ 3 Cores and gaps→ density × 0..1                                          │
 │ 4 Grid          → cubic voxels, "density"                                 │
 │ 5 Flow          → swirls and tails (advection)                            │
 │ 6 Clumps        → density, laid over after the flow                       │
 │ 7 Material      → Mie scatter, fine erosion                               │
 └───────────────────────────────────────────────────────────────────────────┘
   order of evaluation                         node-editor output it drives
   layer (1) × patches (2) × cores (3) ─► Volume Cube (4) ─► Grid Voxelize ─► Grid Advect × steps (5)
   ─► max with clumps where vapor is (6) ─► grid "density" ─► Volume Info ─► erosion ─► Volume Scatter (7)
```
- The density is a real grid made in Geometry Nodes, not a noise evaluated in the volume shader: the shape
  terms stay separate and editable, and the grid can be carried through a flow, which is what makes tails.
- One field, not objects. Separate puffs read as lumps however they are shaped; clumps (6) only thicken a
  field that is already there.

## 3. Code
- `scripts/blender/scene/lighting/vapor_field.py` (`scene.lighting.vapor_field`): `FieldParams(bounds_min_m,
  bounds_max_m, ...)` and `build(params)`. Layers switch off by value: `clump_density=0`, `flow_steps=0`
  (which also leaves out the clumps), `fine_erosion=0`, `face_margin_m=0`, `empty_threshold=(0, 0.01)` (vapor
  everywhere). The node group and material carry the object's name: give a second field its own.
- `scripts/blender/scene/lighting/vapor_grid.py`: the grid, the flow and the material shared by every vapor
  shape (`VaporGridParams`, `density_volume`, `flow_through_eddies`, `vapor_material`).
- `scripts/blender/scene/lighting/density_slice.py`: `save(path, vapor, corner_m, across_m, up_m)` writes a slice
  of the grid as a grey image with no render; `sample(...)` returns the values. It costs one grid build
  (§4.4), so place the field at a coarse voxel size.
- Control: `scripts/controls/lighting/vapor_field_check.py` (the flow changes the grid; carried vapor does not
  sit on the grid's storage blocks).

## 4. Instructions and parameters, per layer
Values are starting points from one interior shot (a 5 × 9 m pool seen from 0.7 m above the water); size them
from the shot (RULES MAT_02).

### 4.1 Layer
- A height field of thick banks and thin stretches sets the layer top; billows of two sizes sit on it and it
  fades out over a short height. Heights are measured from the floor of the vapor box, so put the box floor
  on the water.
- Keep it low: the look is a layer you see across, with the room clear above it.

| Parameter | Value |
|---|---|
| `thickness_m` | 0.04–0.60 m |
| `banks_per_m` | 0.5 |
| `top_fade_m` | 0.12 m |
| `billow_per_m`, `small_billow_per_m` | 5, 14 |

### 4.2 Room patches
- A slow noise across the plan decides where vapor gathers and where there is none. Without it the field is
  even from wall to wall, which reads as a blanket.
- `room_patch_shift_m` slides the pattern to choose where the dense area falls; look at a slice (§3) instead
  of rendering to place it.

| Parameter | Value |
|---|---|
| `room_patches_per_m` | 0.28 (patches of about 3.5 m) |
| `empty_threshold` | 0.33–0.55 |

### 4.3 Cores and gaps
- A fractal noise inside the layer, thresholded narrowly: dense cores and open gaps through which the water
  shows.

| Parameter | Value |
|---|---|
| `cores_per_m` | 1.6 |
| `gap_threshold` | 0.47–0.57 |

### 4.4 Grid
- **Cubic voxels and a tiny density everywhere.** `density_volume` snaps the box top to whole voxels and keeps
  1e-4 in every voxel; without either the flow silently fails (the grid traps in
  `references/scene/blender-api-traps.md` say why).
- **Box faces out of view.** The flow draws from outside the box as a smear of its edge values. Put the side
  faces inside walls, keep the top above the highest wisp, and let `face_margin_m` fade the density to nothing
  before the sides.
- Voxel size sets how developed the wisps are. Voxels, memory and build time grow 8× per halving: in a
  6 × 10 × 1.8 m box on a laptop with 40 GB of memory, 2 cm is 14 million voxels and about a minute of grid build,
  1.25 cm is 57 million and about five minutes.

| Parameter | Value |
|---|---|
| `voxel_size_m`, look rounds | 0.02 |
| `voxel_size_m`, final | 0.0125 or finer |
| `face_margin_m` | 0.5 m |

### 4.5 Flow
- The grid is carried through a steady, divergence-free velocity field: Grid Curl of a noise potential, then
  Grid Advect in steps. Three sizes of eddy give three sizes of swirl. The distance an eddy carries the vapor
  should be near the eddy's own size; several times that mixes the field into haze.
- **Grid Voxelize before the flow**, or thin vapor lands on a lattice of bars and boxes 8 voxels apart (the
  grid traps in `references/scene/blender-api-traps.md`).
- BFECC keeps filaments sharp through many steps and is clean once the grid is voxelized.
- `vertical_flow_share` below 1 keeps the vapor low; at 1 it climbs the walls as smoke.
- A noise potential of amplitude A at k cells per metre gives a speed of about 1.5·A·k (metres per second).

| Parameter | Value |
|---|---|
| `eddies` (per metre, drift) | (1.0, 0.7 m), (3.5, 0.3 m), (9.0, 0.10 m) |
| `flow_steps` | 16 |
| `vertical_flow_share` | 0.6 |

### 4.6 Clumps
- Crisp, billowed, denser bodies laid over the grid after the flow, so the eddies do not smear their edges.
- They appear only where carried vapor is present. Placed as bodies of their own they read as solid blobs.

| Parameter | Value |
|---|---|
| `clump_density` | 2.2 × the field's core density |
| `clumps_per_m`, `clump_height_m` | 1.4, 0.65 m |

### 4.7 Material
- White Volume Scatter with the Mie phase (droplets of about 10 µm): water droplets do not absorb, so the
  vapor is bright only through many scattering orders. Call `atmosphere.volume_render_settings(bounces=32,
  max_bounces=32)`: the total bounce limit caps the volume bounces, and its default leaves them at 16.
- **Thin enough to see through.** Swirls and tails only read when the density is low (about 6 /m). A dense
  field (15 /m) hides its own structure and reads as solid.
- Density this high is stage-fog density, about a hundred times the densest natural fog: an artistic choice,
  to be declared (RULES REN_01).
- Fine erosion in the shader eats detail smaller than a voxel into the thin parts. Erosion and room patches
  both remove vapor: add one, then rebalance the mass.

| Parameter | Value |
|---|---|
| `extinction_per_m` | 6 |
| `fine_erosion`, `fine_detail_per_m` | 0.22, 28 |
| Volume bounces, total bounces | 32, 32 |

### Generic layers
| Layer | Reference | Note for this material |
|---|---|---|
| Volume bounces, sunless HDRI | `references/scene/lighting/fog.md` step 5 | 32 volume and 32 total bounces, not 8 (§4.7) |
| Light and exposure | `references/scene/lighting/index.md` | vapor lit from behind reads darker in the body and bright at the rim |

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| The flow changes nothing | voxels not exact cubes | snap the box to whole voxels (§4.4); run the control |
| Bars, spikes or box outlines on wisp tops, 8 voxels apart | flow writing into block-stored empty regions | Grid Voxelize before the flow (§4.5); look at a slice |
| Streaks or a cut line at the box faces | flow drawing from the faces | faces out of view, face margin (§4.4) |
| Vapor reads as lumps | separate puff objects | one continuous field: layer, patches, cores (§4.1–§4.3) |
| Vapor reads as solid or rigid | density too high | about 6 /m (§4.7) |
| Haze up to the ceiling | drift several times the eddy size, or full vertical flow | drift near the eddy size, vertical share 0.6 (§4.5) |
| The room is bare | room patches and erosion both at full strength | add one, rebalance (§4.7) |
| Clumps read as solid blobs | clumps placed as their own bodies | only where carried vapor is (§4.6) |
| Edges soft at full size | voxels too coarse | halve the voxel size (§4.4); the denoiser is not the cause |

- Renders that outlast the MCP connection, and other generic problems: troubleshooting.md.
