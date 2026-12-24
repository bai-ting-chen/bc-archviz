# Tree surroundings

## 1. Overview
What stands round a tree so that it is taken for a photograph: neighbours, an end of the view, and light and exposure for shade.

**Use when:** a tree is judged or shown by itself. Terrain, meadow and planting of a project: `vegetation.md` and `references/scene/environment/terrain.md`.

## 2. Layers and node-editor diagram
```
                        TREE SURROUNDINGS — LAYER DIAGRAM
 ┌─────────────────────────────────────────────────────────────────────────────┐
 │ SPECIFIC (§4)                          GENERIC (own reference)              │
 │ 1 Neighbours      → shared meshes      HDRI, lux → lighting/hdri.md         │
 │ 2 Horizon         → ground, belt       Samples, denoising →                 │
 │ 3 Haze            → materials            render-settings.md                 │
 │ 4 Light, exposure → sky, camera        Physical exposure → camera.md        │
 └─────────────────────────────────────────────────────────────────────────────┘
   places by seed (1) ─► risen ground with a belt of trees (2) ─► haze on all of
   them (3) ─► sky ─► exposure metered on the trunk (4)
```

## 3. Code
`$T` is `scripts/blender/materials/vegetation/tree/`.

- `$T/trial/`: `trial_scene.py`, `planted_trees.py` (`neighbours`, `belt`), `grove_places.py`, `find_grove_seed.py`; values in
  `trial_defaults.json`, changed in `trial.json`.
- For any scene: `scene/environment/horizon.py` (`ground`, `height_at`, `haze`), `scene/camera/light_meter.py` (`exposure_offset`),
  `archviz.denoise_finely`.

## 4. Instructions and parameters, per layer

### 4.1 Neighbours
- A tree on a lawn is taken for a model, "pasted onto the grass", whatever its bark. Close neighbours give shade, dark leaves behind pale stems,
  and depth.
- They share the main tree's meshes, so 300 to 400 cost little. **Small ones matter most:** crowns begin above eye height, so big trees alone show
  the bare horizon between their stems; saplings bring leaves down.
- One model repeated is the first thing a neutral judge names. Name one to three stored variants or species in `kinds` (light ones, trees.md step 10);
  the main tree is always among the neighbours, too.
- The seed decides whether a neighbour stands in the way. Let the script search, about a minute:
```
uv run --no-project --with numpy python $T/trial/find_grove_seed.py library/local/<tree> <trial folder> <view>
```
- A grove lies along +Y, the way the cameras of the record look. For light from another side turn the sky, not the camera.

| Parameter (`neighbours`, of the trial or one view) | Value |
|---|---|
| `count`, `span_m`, `distance_m` for slim trees | 300, 60, [-4, 45] |
| the same for a big tree | 420, 90, [-38, 60] |
| `size` | [.35, 1.2]; big trees [.07, .85] |
| `lean_deg` | 3 |

### 4.2 Horizon
- Flat ground ends in a dead straight line, and that line was named first in nearly every neutral check. Let the ground rise beyond the grass and
  close the view with a belt of trees.
- The lawn lies flat, so the rise begins with its last metres: at its end (`far_m` 130) the ground has risen by 3 cm.

| Parameter (`horizon`) | Value |
|---|---|
| `rise_m`, `rise_between_m` | 12, [120, 450] |
| `layers`, `belt_m`, `belt_size` | 7, [126, 270], [.2, 1.05] |

### 4.3 Haze
- It has the colour of the sky behind it and only the camera sees it, so light on the tree does not change. .6 per km from 130 m on; 1.5 turned the
  end of the meadow into a pale level line.
- **It mixes an emission into every material it touches.** `haze()` therefore takes them out of the lamps (`emission_sampling`): without that Cycles
  counted every triangle as a lamp and needed 15 times as long. Belt and haze together cost about half a minute.

### 4.4 Light and exposure
- **Overcast** (12,000 lux) shows structure and flatters cracked bark. **Sun** (80,000 lux) from the side gives pale smooth trunks the dark side they
  need: under an overcast sky the dark side of a white stem had .34 to .76 of the bright one, in the sun .13 to .18. Turn the HDRI so that the sun
  comes from the side or the side back.
- A grove takes up to two stops. **Meter on the trunk,** not on the picture: `meter` holds a box on its middle, in shares left, top, right, bottom,
  and the `mean` its values from 0 to 255 shall have. Read the box off a first picture of the view with few `samples`; keep it on bark, clear of
  leaves. A nearer view takes the result with `exposure_as`.

| Trunk | `mean` |
|---|---|
| dark cracked bark (oak) | 70 |
| mid-toned bark (linden, plane, hornbeam) | 100 to 110 |
| pale smooth bark (Firmiana) | 140 |
| white bark in the sun (birch) | 130 |

### 4.5 A whole `trial.json`
A metered view of a grove with a second, light variant among the neighbours, and a near view at the same exposure. `grove` and `near` are free
names; the camera and picture values a view leaves out come from the `trunk` view of this trial. Render with `grove-overcast,near-overcast`.
```json
{
  "tree": "<tree>", "variant": "variant-03",
  "neighbours": {"seed": 360, "count": 300, "span_m": 60, "distance_m": [-4, 45], "size": [0.35, 1.2], "lean_deg": 3, "kinds": ["variant-05-light"]},
  "views": {
    "grove": {"meter": {"box": [0.46, 0.44, 0.50, 0.68], "mean": 90}},
    "near": {"eye_m": [0.1, -2.4, 1.5], "target_m": [0, 0, 1.2], "relief_px": 1, "exposure_as": "grove"}
  }
}
```
| In a view | Meaning |
|---|---|
| `eye_m`, `target_m`, `lens_mm`, `size_px`, `level`, `blur` | the camera; `level` keeps trunks upright, `blur` is depth of field |
| `relief_px`, `samples` | trees.md › Memory; render-settings.md |
| `exposure_offset`, `meter`, `exposure_as` | stops set by hand, measured, or taken from another view |
| `neighbours` | what differs from the trial's own |
| `grain` | `true` leaves the denoiser out, to judge fine relief |
| `bark_mask` | `true` also renders the mask for tree-bark-ai-edit.md |

### Generic layers, tree settings
| Layer | Reference | Note |
|---|---|---|
| Sky | [hdri.md](../../scene/lighting/hdri.md) | |
| Samples and denoising | [render-settings.md](../../renderer/render-settings.md) | 200 to 320 samples with `denoise_finely()`: three to five minutes at 1200 x 1600. To judge fine relief set `grain`: a denoiser can take it for noise |

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Trunk looks cut out and set into the grass | no neighbours, flat light | §4.1, §4.4 |
| Strip of sky between the stems | no small trees, or no horizon | §4.1 `size`, §4.2 |
| Background trees look copied | one model | `kinds` (§4.1) |
| 15 times the render time with haze | hazed materials count as lamps | use `horizon.haze()` (§4.3) |
| Trunk nearly black | exposure of open ground in a grove | meter on the trunk (§4.4) |
| Fine grain over leaves and grass | samples without denoising | `denoise_finely()`; judges name it first |

Generic problems that show up here are in troubleshooting.md.
