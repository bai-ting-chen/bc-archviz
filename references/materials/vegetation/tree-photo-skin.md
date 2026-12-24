# Tree bark from a photograph

## 1. Overview
From one photograph of a real trunk to a seamless picture that goes once round the stem, with its normal map; and to a second picture of the
same place for marks that grow with age.

**Use when:** tree-bark.md §4.1 says a photographed skin. For cracked bark take a scan: a photograph has no true depth.

## 2. Layers and node-editor diagram
```
                     BARK FROM A PHOTOGRAPH — PROCEDURE DIAGRAM
 ┌──────────────────────────────────────────────────────────────────────┐
 │ 1 find the photograph ─► 2 folder ─► 3 read it off ─► 4 sew          │
 │ ─► 5 look ─► 6 set the record ─► 7 marks by age (some species)       │
 └──────────────────────────────────────────────────────────────────────┘
   4 gives albedo and normal ─► skin colour, normal, height
   7 gives the marked albedo, with the age in alpha ─► the same outputs, by age
```

## 3. Code
`$T` is `scripts/blender/materials/vegetation/tree/`.
`$T/prepare/photo_skin.py`. It sews patches of the photograph so that they lean by `PICTURE_LEAN` (`bark/bark_patterns.py`), because the shader
turns every skin by it; change that value and every skin has to be made again. No script for step 7: the result is described there.

## 4. Instructions and parameters

### Step 1. Find the photograph
- One trunk, sharp, from the front, in even overcast light, both edges visible, at least 450 px wide and about four times as tall as wide. It may
  lean or bend a little. **One tree only**: patches of two trees look like patchwork.
- iNaturalist and Wikimedia Commons have the most trunks. Check the species by the other photographs of the record (leaves, buds).
- A trunk near the thickness of yours: marks keep their size against the stem.
- Look at it at full size first. Marks that look like holes or stand too large show only there.

### Step 2. Folder
`library/local/photo-bark-<species>/` with the photograph as `source-photo.jpg` and its page and author in `meta.json`.

### Step 3. Read it off
`photo.json`, measured on the upright photograph:
```
{"name": "tilia-photo", "edges_px": [[62, 388, 846], [1024, 481, 921], [1986, 666, 1100]], "arc_deg": 100, "girths_high": 2, "left_out": []}
```
- `edges_px`: row, left edge, right edge; two rows for a straight trunk, more for a bent one.
- `left_out`: places not to use, as `[left, top, right, foot]` in shares of the unrolled photograph: twigs, labels, a scar that would repeat. The
  first run saves that picture as `unrolled.jpg`; read the shares off there and sew again.
- `girths_high`: 2; 4 for a stem much thinner than the one in the photograph (step 6, `skin_turns`).

### Step 4. Sew
```
uv run --no-project --with numpy --with pillow --with scipy python $T/prepare/photo_skin.py library/local/photo-bark-<species>
```
One to two minutes. It writes `<name>_Trunk_01_albedo.jpg` and `_normal.jpg`, 2048 px round the stem.

### Step 5. Look
At full size and small. The same scar must not catch the eye twice, and no patch may show its border. Lay it beside the photograph.
A streak that comes back or a dark patch with straight borders: put its place into `left_out` and sew again. Two or three runs are usual.

**When sewing is not enough,** work on the picture by hand or with a small script of the study, and keep to the format of step 4:
- **Wide scars or level bands** come out cut into dashes or bent into V shapes: lay whole ones in again from the photograph.
- **A tileable scan as skin** (peeling bark): arrange pieces of it over the whole trunk so that large patches do not come back; a tile's height
  apart is what the eye finds.
- After any change make the normal map again from the new picture; an old one shows the old marks.

### Step 6. Set the record
| Value | Set |
|---|---|
| `skin_folder` | the folder's name |
| `bark_colour` | the mean colour the bark should have; the picture gives only the differences |
| `crack_warmth` | 0 |
| `skin_places` | 1 |
| `skin_turns` | 1; 2 if your stem is much thinner than the one in the photograph, with `girths_high` 4. Render both on a thin stem: thin dark cords mean one turn, with less relief |
| `skin_relief` | 1; about .33 where the relief looks like driftwood on a thin stem |
| `skin_contrast` | 1; .75 weakens lichen and stains that belong to the other tree |
| `marks_raised` | .005 for corky dots and bands; 0 where the normal map shows them |

### Step 7. Marks that grow with age
The shader needs a second folder, `marks_folder`, with pictures of **the same place, size and exposure** as the clean skin:
- `*Trunk_01_albedo.png`: the bark fully marked. Its alpha channel is the age at which each pixel turns, 0 first, 1 last; as many pixels for each
  step of age, so that the share of marked bark equals the age.
- `*Trunk_01_normal.png`: its normal map.

Make them from photographs of several trees: a clean piece sewn as skin, closed cork sewn as the marked one, and real marks set in as cores with
an age that rises from the core outward, faster up and down than sideways, with a frayed edge. **Check:** cut the alpha at .1, .5 and .9 and look:
few small marks, joined diamonds, closed cork with last islands.

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Marks lean on the tree | the picture was not sewn by this script, or `PICTURE_LEAN` changed | sew again |
| Streaks at the foot | the wood is stretched there | build check, `pulled into streaks` (trees.md §5) |
| Patchwork | two trees, or light that changes across the photograph | one tree, even light |
| Pattern too coarse for a thin stem | photograph of a thicker tree | `skin_turns` 2 with `girths_high` 4 |

Generic problems that show up here are in troubleshooting.md.
