# Trees in a group

## 1. Overview
The bark of many trees that share a few built models: what each tree has for itself, what its species gives, and how trunks meet the ground.

**Use when:** a group, an avenue or a wood shows more trunks than models. One tree and its bark: [tree-bark.md](tree-bark.md); the light and the end of
the view: [tree-grove.md](tree-grove.md).

## 2. Layers and node-editor diagram
```
                        TREES IN A GROUP — LAYER DIAGRAM
 ┌──────────────────────────────────────────────────────────────────────────────┐
 │ SPECIFIC (§4)                             GENERIC (own reference)            │
 │ 1 Values of each tree → bark material     Bark of the model → tree-bark.md   │
 │ 2 Species record      → values, body      Light, exposure → tree-grove.md    │
 │ 3 Near trunks         → mesh, own         AI edit → tree-bark-ai-edit.md     │
 │                         materials, depth                                     │
 │ 4 Roots and soil      → mesh                                                 │
 │ 5 Thinning, memory    → stored trees                                         │
 └──────────────────────────────────────────────────────────────────────────────┘
   record of the species (2) ─► usual values ─► random draw round them (1)
   ─► values on the object ─► one shared material: Base Color, Roughness, Displacement
   near trunks (3): a mesh and materials of their own ─► marks, flutes, colour
```
- **One method for every species; only the record changes.** A value bent for one tree points at a wrong record or a wrong rule. Mend that, so
  that the next tree is right too. A species in the code is a fault; the control finds it.
- Three kinds of value stay apart: facts of the species (its record), how strongly a rule acts (`stand_defaults.json`), and what the picture
  wants: from one tree (its `"bark"`, which stands as it is) or from one species (`"species"`, §4.2).
- A value of 0 is the model's own bark. The material reads the size of the object by itself: a tree scaled up gets older bark and more ridges.

## 3. Code
`$T` is `scripts/blender/materials/vegetation/tree/`.

| File | Job |
|---|---|
| `$T/stand/planted_stand.py` | `plant(trees, kinds, look)`: a list of trees into the open scene, whose own trees and pictures stay as they are; its docstring has the calls and the keys of a tree. `kinds` is `stand_trees.StandKinds`; trees from another loader are refused |
| `$T/stand/bark_values.py`, `stand_defaults.json` | the draw of every tree; how far it goes |
| `$T/stand/species.py`, `$T/species/<latin-name>.json` | the records, and the rules that turn them into values |
| `$T/stand/trunk_body.py`, `slim_stem_marks.py`, `close_trunks.py` | flutes and colour of near trunks; marks of slim stems; real depth a few trunks at a time |
| `$T/stand/root_feet.py`, `foot_soil.py` | roots, and uneven soil round every trunk |
| `$T/stand/stand_trees.py`, `thin_out.py` | stored trees made ready for a group; fewer triangles in twigs |
| `$T/stand/tree_masks.py` | masks and numbers of all trees beside a view with `bark_mask` |
| `$T/stand/stand_scene.py` | a neutral place to judge a group in, from one `stand.json` |

- **Switch:** `"by_species": true` in the group `bark` of the stand. Without it every tree keeps the bark of its model, with the draw round it.
- Trees come from the store, as `<tree>/<variant>-light` (trees.md, step 10).
- **Scars** need a picture once for each library: any bark picture with some healed branches or holes, with its normal map. `scars.json` in `library/local/bark-scars/`
  names it and where 1 to 8 scars lie in it (keys: docstring of `$T/prepare/prepare_scars.py`); the script makes `scars.png` from it. Without it the
  trees have no scars, and the log says so once.
- Controls, without Blender: `uv run --no-project --with numpy python scripts/controls/vegetation/species_rules_check.py`, and `stand_check.py` beside it.

```
blender -b --python-exit-code 1 -P $T/stand/stand_scene.py -- <project> <folder with stand.json> row-overcast
```
```json
{"trees": [{"kind": "<tree>/<variant>-light", "at_m": [0, 6], "turn_deg": 40, "size": 1.1, "relief": true}],
 "bark": {"seed": 3, "by_species": true},
 "views": {"row": {"eye_m": [0, 0, 1.6], "target_m": [0, 10, 1.6], "lens_mm": 28}}}
```

## 4. Instructions and parameters, per layer

### 4.1 Values each tree draws
- Every kind of difference has draws of its own by the tree's `id`: one more tree, or more moss, changes nothing else.
- With a record the draw scatters round the species' values. Keep `age` small then, .2 instead of .35: draws up to .7 doublings made plates
  too big for their trunk.
- Real groups measured: trunks of one species at like distance spread L\* 4.5, a\* 1.2, b\* 2.1. Timid differences look copied.

| Value on the object | Means | Usual draw |
|---|---|---|
| `tree-own` | which piece of the pictures and random fields it shows | three numbers, 0 to 1 |
| `tree-tone` | lightness, in doublings | ±.44, and a slow run over the group; 1 tree in 10 darker by .6 to 1.1 |
| `tree-warmth` | hue, -1 cold to 1 warm | ±.7 |
| `tree-age` | how far the bark is ahead of its thickness, in doublings of the diameter | ±.7 |
| `tree-ridges` | width of the ridges, in doublings; no effect on bark without a scan | ±.36 |
| `tree-film`, `tree-lichen`, `tree-moss` | share of the trunk covered, on top of the model's own `wear` | on 60, 35 and 50 % of the trees; `damp` of a tree sets its chance of moss |
| `tree-scar-a`, `-b` | height, side, width and picture of a scar | on 90 and 60 % of the trees |

### 4.2 Species record
**A new species gets its record before its first render;** without one the scene stops and names the missing file. The name comes from the vendor's id in
`meta.json`. Every value has its source beside it. First give the model its bark as for a single tree (tree-bark.md §4.1 to §4.4): cracked bark needs a
`scan`, `ridge_spacing_m` and `ridged_above_diameter_m` there.

| Field of `bark` | Means | How to measure it |
|---|---|---|
| `ridge_width_on_metre_trunk_m` | width of a ridge on a trunk 1 m thick; it grows with the diameter to the power .3. `null` for bark that never cracks: there `skin_turns` sets the scale | count the ridges in the middle half of the trunk (tree-bark.md §4.3) on several photographs of trunks of known width: .52 x width^.7 / count, width in metres |
| `cracks_from_diameter_m`, `ridged_from_diameter_m` | trunk widths at which bark begins to crack, and is ridged all over; `null` for never | sort photographs by trunk width; take the first with cracks and the first without smooth skin. Keep the ratio of the model's two limits: the shader shifts both by the second |
| `ridged_look` | on near trunks, as far as they are ridged: `saturation` and `tint` of the bark's colour, `lightness` for what deep grooves swallow; `null` for smooth bark | last, by eye: a near trunk beside photographs in like light. Start at 1.2, [1.06, 1, .9], 1.25 |
| `tone` | lightness against the model's `bark_colour`, in doublings | as below |
| `warmth` | hue against it, -1 to 1; 1 is red x 1.1 and blue x .86 | red and blue against green, as below |
| `marks` | dark marks and a dark foot for slim stems of pale bark, or `null` | §4.3 |

**Lightness, hue and shine first.** They decide whether the trunk is taken for the species, and vendor pictures cannot be trusted with them: trunk
pictures ran from .04 to .47 in lightness.
1. On at least ten photographs in overcast light or open shade, read the median of the bark and of something beside it whose lightness you know, such as
   dry leaf litter, in linear light. The ratio of the two is the measurement; it holds under any exposure.
2. Render the tree with `tone` 0 in the same kind of light and read the same ratio. `tone` = log2(ratio on photographs / ratio in the render).
   The cherry's .9 was not found so but by eye, in renders of one model; it holds for that model's `bark_colour` only.
3. Shine is a value of the model: `skin_roughness` in its record. Most bark is matt; .6 is right, and .42 made a cherry look wet.

All models of one species need the same `bark_colour`, or one `tone` cannot serve them.

**The record holds what is true anywhere; the picture may want something else.** `"species"` in the `bark` of the stand lays another `tone` or `warmth` over a record for
this picture alone, with `by_species`; the draw scatters round it, so the trees still differ. White birches among dark trunks, for example, can
glow out of the wood; about -.75 doublings brought them in: `"species": {"betula-pendula": {"tone": -0.75}}`. An unknown species or field stops with a message.

### 4.3 Near trunks and slim stems
- `"relief": true` gives a tree a trunk of its own with real depth. It is needed from about 140 px of trunk width on (tested on one oak); below that the
  shared mesh with shaded depth looks the same.
- With `by_species` such a trunk also gets long shallow **flutes** and, as far as it is ridged, its own brown instead of grey, and no shine. Without them bark of
  the right pattern reads as plaster. The outline of a trunk tapers evenly: waves as long as the trunk is wide give it a waist.
- **Never double the depth** to gain volume: plates stand out like bricks and the outline turns jagged. Volume comes from ridge width, flutes and colour.
- When the card cannot hold the depth of all near trunks: `"close-trunks-up-to-m": 6` in `stand.json` renders the picture without depth and
  then each group of neighbouring trunks in a box of its own; masks are put together the same way. For a scene of your own, `picture()` in `stand_scene.py` shows the order.
- **Slim stems of pale bark** have hardly any of the photographed marks, since those shrink with the stem, and look like pale pipes from afar. `marks`
  adds them on trunks below a width.

| `marks` | Value (birch) |
|---|---|
| `below_diameter_m` | .24; thinner stems get marks |
| `across_per_m`, `up_per_m` | 5, 26: marks lie across the stem |
| `noise_from`, `noise_full` | .6, .68: higher is fewer |
| `left_of_light` | .13 |
| `foot_height_m` | .75 for the dark patches at the foot of the thickest of them, less for thinner ones |

### 4.4 Roots and soil
- A trunk that goes into the ground like a post was the first fault named. Trees stand .06 m deep, every trunk has uneven soil round it and
  splashed on its foot, and `root_feet` 4 gives each model four feet with real roots, quiet to strong.
- A stem keeps the vendor's roots where they stand 10 cm or more outside the trunk at 15 cm height. A limb that begins above the soil gets none.
- Roots are measured in trunk widths, so those of slim stems drown in grass: raise `root_reach`.
- Fallen leaves gather at feet and in hollows; without them the soil round the trunks reads as a ring. In `stand.json`: `"floor-leaves": {"tree": "<tree>", "variant":
  "variant-03"}`. That gives 26,000 on 28 m of ground in front of the origin, towards +Y, in the leaf pictures of that tree's record; `"fallen-leaves"` changes `count`, `radius_m`, `pictures`, `leaf`.

| Parameter (`bark` of the stand) | Value |
|---|---|
| `root_feet` | 0 as delivered, 4 to use it |
| `root_reach` | 1 in a wood, 2 on a lawn, up to 3.5 for slim stems there; or by a part of the model's name, with `usual` for the rest |
| `damp` | share of the feet with moss: .35 in an open park, .85 in a wood |

### 4.5 Thinning and memory
- Copies cost almost nothing; what fills the card is **the triangles of twigs and stalks**, then real depth. Nine oaks took 4.0 GB and 43 s with shared bark, 7.9 GB
  and 869 s with depth on every one.
- `blender -b -P $T/stand/thin_out.py -- <project> <tree>/<variant>-light` once after `store-light`. It leaves twigs up to 1.2 million triangles whole and never
  goes below half; below that they fold flat and tear, which shows in sun as black wedges. The full tree stays beside it.
- Pictures are brought to 2048 px and 16 bits by themselves when a group first loads a tree. That takes minutes, is kept beside the tree as
  `derived/stand-<variant>-light.blend`, and is made again when the tree, its record or the bark code changes.
- Three or four shapes of a species are enough for ten near trunks; one shape still shows by its outline, however different its bark is.

### 4.6 What is proved, and what is not
| Case | State |
|---|---|
| Cracked bark on species the rules were made with (two oaks, linden), 14 to 105 cm | works; in a blind test of 13 pairs as good as values set by hand for each trunk |
| Smooth bark on a new species, with the code frozen (wild cherry) | a judge beside photographs: "perhaps cherry". Marks and shine hold; it needed lightness, hue and shine measured first |
| **Cracked bark on a new species** | not proved. Try one near trunk beside photographs before a whole group |
| Peeling bark and thick plates (plane, pine) | no fields for them yet: use single values and tree-bark.md |
| Slim lindens, 15 to 25 cm | set by eye to be ridged early, with 2 to 4 ridges in the middle half, fewer than the 4 to 10 counted on photographs; many photographs show smooth bark at that size |

### Generic layers, settings for a group
| Layer | Reference | Note |
|---|---|---|
| Bark of the model | [tree-bark.md](tree-bark.md) | the model's record stays as it was judged alone |
| Light, exposure, horizon | [tree-grove.md](tree-grove.md) | meter on a trunk |
| New bark by an image model | [tree-bark-ai-edit.md](tree-bark-ai-edit.md) | `bark_mask` in a view gives the masks of trunks and limbs and the number of every tree |

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| `… .json is missing: a new species needs its record first` | `by_species` without a record | §4.2 |
| Trunk far too dark, too pale or too cold among the others | `tone` and `warmth` taken over from the vendor's picture | §4.2, measure |
| A pale species glows among dark trunks | its true lightness is too much for this picture | `"species"` in the stand's `bark` (§4.2) |
| Bark looks wet | roughness of the vendor's skin | §4.2, `skin_roughness` |
| Bark like plaster or cement | ridges too narrow, one grey, an even cylinder | `ridge_width_on_metre_trunk_m`, `ridged_look`, `relief` (§4.3) |
| Plates too big for one trunk | the random draw on top of the record | smaller `age` and `ridges` in the stand's `bark` (§4.1) |
| Slim trunks smooth where they should be cracked | the two diameters are too large | §4.2 |
| Pale pipes in the distance | marks shrink with the stem | `marks` (§4.3) |
| Trunks stand like posts | no roots | §4.4 |
| Ten times the render time | video memory is full | §4.5; `close-trunks-up-to-m` (§4.3) |
| Black wedges in crowns in the sun | twigs thinned too far | store the tree again, then thin once (§4.5) |

Generic problems that show up here are in troubleshooting.md.
