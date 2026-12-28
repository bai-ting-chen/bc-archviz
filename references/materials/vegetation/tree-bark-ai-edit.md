# AI edit of tree bark

## 1. Overview
A last step for one finished still: an image model draws new bark on the trunks; outline, leaves, ground and background stay the render's.

**Use when:** the user asks for it, on a still that is otherwise finished. Not for animation. Calls, models and general prompt craft: the
bc-image-roaster skill, if installed.

| Way | Take it when |
|---|---|
| **A. Drawn freely** (§4.1) | many trunks, a group or a wood; also one trunk whose bark may become another. The start for every new picture |
| **B. By count** (§4.2) | one trunk close to the camera whose bark has to keep its scale, step by step and measured |

## 2. Layers and node-editor diagram
```
                       AI EDIT OF TREE BARK — PROCEDURE DIAGRAM
 ┌──────────────────────────────────────────────────────────────────────────┐
 │ A (§4.1)  1 view and masks ─► 2 sheets ─► 3 prompt ─► 4 price ─►         │
 │           5 both models ─► 6 lay in, tree by tree ─► 7 check             │
 │ B (§4.2)  1 shape first ─► 2 render and mask ─► 3 count ─►               │
 │           4 crop and photos ─► 5 price ─► 6 one image ─► 7 lay in ─►     │
 │           8 mend ─► 9 check                                              │
 └──────────────────────────────────────────────────────────────────────────┘
   A: sheets.json holds crops, masks and trees ─► 2, 6
   B: the count gives the scale for the photo sheet (4) and the prompt (6); edit.json ─► 4, 7, 8, 9
```

## 3. Code
`$T` is `scripts/blender/materials/vegetation/tree/`. All of `$T/edit/` but `bark_mask.py` runs without Blender:
`uv run --no-project --with numpy --with scipy --with opencv-python python $T/edit/<script>`.

| Way | Code |
|---|---|
| both | `bark_mask.py` (Blender): share of bark in every pixel |
| A | `trunk_sheets.py`: `suggest`, `pack`, `lay`; its docstring has the keys of `sheets.json`. Tree numbers: `$T/stand/tree_masks.py` |
| B | `prepare_crop.py`, `lay_in_bark.py`, `mend_bark.py`, `count_across.py`; `edit_facts.py` has the keys of `edit.json` |

## 4. Instructions and parameters

### What the user decided
- **Bark only.** Never ground, background, leaves or outline.
- **Give the model freedom.** Two rounds in different pictures were turned down with the same words: before and after look the same. Timid prompts and a
  careful lay-in only sharpen what is there. New burrs, scars, moss and tone are welcome.
- **Not its scale:** on a real tree the bark gets smaller and calmer on the way up; a model draws one size from foot to limb. Say it in the prompt, look
  for it in the result.
- Dry and matt. An oily look, or curled bright flakes at every edge, is the sign of an image model.
- One mask for each tree, from the renderer, never one mask for all and never one drawn by an AI.
- A result of the model never goes back into the model.

### 4.1 Way A. Drawn freely, many trunks
1. **View and masks.** The finished, graded picture, best at double size; beside it the bark mask, the picture of tree numbers and the limbs mask,
   which a stand writes together. The limbs mask holds the limbs above the fork that the vendor counts as twigs; without it they keep the render's bark.
2. **Sheets.** `suggest`, look, change by hand, `pack`. **The widest trunks first:** in a whole picture they carry the change; new bark on stems 25 to
   45 px wide is not seen. Trunks from about 160 px go two to a sheet, pixel for pixel and with their limbs, slim ones six to a sheet.
3. **Prompt,** the same for both models, no sheet of photographs: what is on a photograph gets copied, and it holds the model back. In this order:
   - what the sheet shows, trunk by trunk with its species, and that the bark "looks like a computer model";
   - "Replace it completely with the bark of real ..., as in a masterful photograph. Be bold: the difference must be obvious at first glance, even when
     the picture is small. Forget the bark that is there now and invent new bark";
   - the character of the species in rich words: depth and course of the furrows, colour of ridge and crack, how the skin tears; events (burr, healed
     branch scar, a strip of lost bark, moss at the foot and on top of limbs, lichen); on several trees another character for each, "no rows of equal marks";
   - trunks in shade "must be readable"; "boldest at the foot, steadily finer and calmer up the trunk and along the limbs"; "dry and matte, never oily or shiny";
   - what stays: outline and place of every trunk and limb, direction of the light, everything that is not bark, the grey bars. No people, no text.
4. **Price.** Say the number of images and the most they can cost; send after the user's yes, or inside a budget they gave.
5. **Both models,** each sheet once: GPT Image, high quality, automatic size, and Nano Banana at 2K. Which is better changes from picture to picture:
   GPT Image uses the freedom more, Nano Banana holds on to the pattern that is there. Judge after laying in, then take the better one for each tree:
   `lay <folder> laid.png slim-1=gpt.png@4,9 slim-1=nano.png@12`. Without `@` a sheet gives all its trees.
6. **Lay in** with `lay`. Its defaults keep the edit visible: a third of the render's broad light, one factor for each channel against the model's colour
   cast. A pale trunk that goes on far above its crop needs `"fade_top": .3`. A 16-bit view gives a 16-bit result.
7. **Check:** 0 pixels changed where there is no bark (printed). Render and result beside each other at the size of the **whole picture** first: if the
   difference must be searched for, the edit was too timid. Then at full size: scale, an oily look, a scar that looks like an eye, spots of sun that were lost.

| Constant in `trunk_sheets.py` | Value | Why |
|---|---|---|
| `LIGHT_OF_RENDER` | .35 | at .8 the edit can hardly be seen |
| `CAST_OUT` | .85 | without it dark trunks turn reddish |
| `RIM_PX` | 1 to 4 | no edge of the model shows |
| `LARGE_FROM_PX`, `TRUNK_SHARE` | 160, .35 | step 2 |

**Fallen wood** goes the same way through a mask of its own, on Nano Banana: "real dead wood that has lain here for years", drying cracks along the grain,
torn remains of bark, a splintered end.

### 4.2 Way B. By count, one trunk
#### Step 1. Shape first
Kinks in a stem, hard seams, a gap in a fork: mend them in Blender or choose another tree. New bark cannot hide them.

#### Step 2. Render and mask
The view with `"bark_mask": true`. **Look at the mask by itself:** every blade and leaf before the trunk is cut out. It holds the share of bark in
each pixel, and the new bark is laid in by that share.

#### Step 3. Count
In the render, place by place from the foot to the limbs: how many ridges, threads, strands or patches lie side by side across the wood. Name in
`"counted"` what you count, and the places in `"count_at"`; `render` and these two are all `edit.json` needs so far:
```
count_across.py edit.json strips.jpg
```
Count by eye on the strips; `dark furrows` are counted by the script too.

#### Step 4. Crop and photographs
- `crop_px`: from the foot to above the fork, the whole tree up to 1 : 3; `enlarged` two to three times. The trunk must be wide in the picture.
- `photos`: two to four, the trunk alone, each at the `scale` at which its bark is as wide in pixels as yours in the crop.
  **Whatever is on a photograph is copied:** a burr, mossy roots, relief. For smooth bark take flat ones only.
```
prepare_crop.py edit.json crop.jpg photos.jpg
```
**Check:** give every photograph a `count_at` of its own, in its own pixels, and run `count_across.py` again: it brings them to the render's scale. The
same width must hold about the same number. If the render is far off all of them, its bark is wrong: back to tree-bark.md §4.3.

#### Step 5. Price
Say the number of images and the most they can cost, and wait for a yes. One image a tree; GPT Image 2.6 at high quality is quoted at up to 0.55
dollars. The true charge stands only in the account.

#### Step 6. One image
GPT Image 2.6, high quality, automatic size: the crop, then the photo sheet, then the prompt. **One** image, not bc-image-roaster's ladder of six. The prompt says, in this
order:
1. what the two pictures are: the render, and the sheet "at exactly the scale the bark must have in the result";
2. "Be free with the pattern. The scale is what matters most", then the counts place by place;
3. what this bark is, and how it gets calmer up the tree. For smooth bark: "painted, not carved, a difference of tone, not of depth";
4. the faults of the render that must go, each with its place;
5. at most two events, each with a cause, described in words only;
6. dry, dull, matte; cracks darker than the ridges beside them, no light edges, no curled flakes; no ivy, moss cushions, holes or new roots;
7. everything else stays exactly as it is: outline, leaves, grass, trees behind, sky, light, camera, framing. No people, no text.

What the model does not follow:
- A calm place given as a box in per cent comes out as a box. Say "calmer towards the right side".
- "At uneven distances" comes out even: take marks out afterwards.
- A scar called "a lens" or "an eye" comes out as an eye.
- Counts are met within about a fifth; thin limbs come out too fine, flat strands too few.

#### Step 7. Lay in
```
lay_in_bark.py edit.json edited.png laid.png
```
It fits place and exposure, takes hue and light half way back to the render, and lets relief and hue run out into the render's limbs at the sides of the crop
named in `runs_on_at`; the last border runs along dark furrows. `flat_pattern` weakens thin light lines and adds dry grain, for smooth bark only.

#### Step 8. Mend without a new image
```
mend_bark.py edit.json laid.png mended.png [other.png]
```
- `take_from_px`: a failed place taken from another picture of the same view: the render, or an earlier edit.
- `take_out_px`: a mark too many, filled with the bark above or below; name in `never_copy_px` the flecks that would be seen twice.

#### Step 9. Check
- The printed line, also after mending: 0 pixels changed where there is no bark.
- `count_across.py edit.json strips.jpg mended.png`: render, result and photographs, the same feature.
- At full size beside a photograph, foot and grass too. Then `references/review/neutral-check.md`, the trunk alone and the whole picture.
  A trunk can pass alone while the picture fails: then horizon and copied trees decide, not the bark.

### 4.3 Known limits
- Limbs beyond a crop keep the render's bark; so do trunks that are on no sheet.
- The edit belongs to one picture. After a new render the same edited sheets can be laid in again (way A) if the trunks stand where they stood.

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Before and after look the same | timid prompt, the render's light laid back, wide trunks left out | way A, steps 2, 3 and 6 |
| Row of equal marks on birch, combed ridges on oak | the model fell into a pattern | "no rows of equal marks", or the other model for this tree |
| New bark turns reddish in the shade | colour cast of the model | `CAST_OUT` (§4.1) |
| Bark lies over leaves laid in later | masks older than the picture | `in_front_mask` in `sheets.json` |
| Bark too large, the same on trunk and limb | whole picture sent, nothing said of scale | crop; scale in the prompt; way B, steps 3 to 6 |
| Smooth bark looks carved | a photograph with relief on the sheet | flat photographs, "painted, not carved", `flat_pattern` |
| A burr or roots from a photograph on your tree | they were on the sheet | cut the photograph closer |
| Render's bark on the model's trunk, in spots at the edge | the model moved the outline; there our bark stays | `palest_bark` or `leaf_green_over_red` higher, if bark was taken for sky or leaf |
| Old bark strip at the foot | mask cut at grass cards, from another tool | the mask of `bark_mask.py` |
| The whole picture still fails the neutral check | horizon, copied trees, even grass | Blender: tree-grove.md |

Generic problems that show up here are in troubleshooting.md.
