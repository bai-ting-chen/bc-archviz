# Trees

## 1. Overview
One Maxtree tree from its download to a finished picture: which tree to take, the steps in order, what each step hands to the
next, and how a failed check is mended.

**How real bark looks,** and twelve questions for judging a render: [tree-bark.md](tree-bark.md) §4.13.

**Use when:** a tree stands near enough that its bark, twigs or leaves read in the picture. Litter, grass and ground: `vegetation.md`.
Trees for far views only: `references/assets/index.md` › Tiers.

## 2. Layers and node-editor diagram
```
                              TREES — PROCEDURE DIAGRAM
 ┌──────────────────────────────────────────────────────────────────────────────┐
 │ 1 choose ─► 2 files ─► 3 extract ─► 4 prepare ─► 5 bark source ─► 6 record   │
 │ ─► 7 trial and build check ─► 8 look rounds ─► 9 grove picture               │
 │ ─► 10 into the scene (or stored for other scenes) ─► 11 a group or a wood    │
 │ ─► 12 leaves near the camera ─► 13 AI edit, if wanted                        │
 └──────────────────────────────────────────────────────────────────────────────┘
   3-4 give arrays of the tree; 5 gives the bark's pictures; 6 gives the variant's
   record, which holds every choice; 7-9 judge it; 10 uses it, 11-13 where the picture asks for them
```

- Maxtree gives the shape, twigs and leaves; the bark comes from a scan, a photograph or both ([tree-bark.md](tree-bark.md)).
- **Everything of the tree stays** except flowers and fruit: knots, stubs and stalks are part of why it reads as real.
- Every value of a tree lies in its own record. A value that has to be bent for one tree only points at a wrong rule: mend the
  rule. Any seed must give a natural tree too; do not search for a better one.

## 3. Code
`scripts/blender/materials/vegetation/tree/`, called `$T` below.

| Folder | Holds |
|---|---|
| `prepare/` | the scripts of steps 3 to 6 |
| `build_tree.py` | `build_tree()`: one tree into the open scene, and nothing else touched |
| `wood/`, `twigs/`, `bark/` | what it is built from |
| `check/build_check.py` | `check()`: run it on every built tree |
| `stored_trees.py` | a built tree as a .blend for other scenes, full or light |
| `trial/` | the scene of steps 7 to 9, its defaults, and the search for a grove |
| `stand/`, `species/` | bark of many trees that share meshes, and a record for each species (step 11) |
| `near_leaves/` | leaves close to the camera (step 12) |
| `edit/` | bark mask, sheets of trunks and lay-in for an AI edit |

Settings: `tree_defaults.json`, over it the variant's record, over it the scene's changes. An unknown name stops the build.
The scripts of steps 4 to 6 need no Blender; `uv run` fetches what they import. Blender runs in the background, one at a time;
its path: `references/workflow/machine-setup.md`.

## 4. Instructions and parameters

### Step 1. Choose the tree
Look at the vendor's preview of **every variant** beside photographs of the species, before any download is spent. With the file at hand, step 3
lists height, stem width and leaf density of each. A species that
[tree-bark.md](tree-bark.md) §4.12 does not list, or a new kind of bark, needs a visual field study first (RULES RES_03).
- The season is right: a variant without summer leaves cannot be mended.
- The crown is dense enough, against photographs. Young, light variants are often half as dense. As the list of
  step 3 counts, good summer crowns had 3 to 6 (birch, plane, hornbeam, Firmiana), 12 (oak) and 14 (linden) times their ground; below 2 they were bare.
- The trunk is as thick as the bark you want: smooth or cracked goes with thickness (tree-bark.md §4.1).
- Up to about 1 million triangles for 8 GB of video memory; a heavy oak of 1.8 million fills 10 GB and renders ten times slower.

### Step 2. Files
Download and unpack: `references/assets/maxtree.md`. In the project's `library/local/<tree>/`: the FBX, the maps of this model with
their own names in `maps/`, and `meta.json`.

### Step 3. Extract one variant
```
blender -b --python-exit-code 1 -P $T/prepare/extract_tree.py -- <file.fbx>
blender -b --python-exit-code 1 -P $T/prepare/extract_tree.py -- <file.fbx> <object name> library/local/<tree>/variant-03.npz
```
The first line lists the variants. **Check:** height and faces against the vendor's catalogue, if you have its row (it counts from the tips of the
roots, as `STORED` does); there are parts `Trunk` and `Leaf`, on some trees also `Branch` (leaf stalks) and `Scar` (knots); what was left out is
flowers or fruit only.

### Step 4. Prepare leaves and wood
```
uv run --no-project --with numpy --with pillow --with scipy --with scikit-image python $T/prepare/prepare_tree.py library/local/<tree> variant-03
```
Half a minute to two. It reads every vendor map and stops when one is missing or broken or the leaves miss their map. **Check:** `LEAF PICTURES`: open
the numbered leaf map it names; every whole leaf has one number.

### Step 5. Bark source
Choose by [tree-bark.md](tree-bark.md) §4.1. A scan goes to `library/local/<id>/` or `library/polyhaven/textures/<id>/` and is prepared once
(tree-bark.md §4.2); a skin is sewn from a photograph ([tree-photo-skin.md](tree-photo-skin.md)).

### Step 6. Write the record
```
uv run --no-project --with numpy --with pillow python $T/prepare/describe_tree.py library/local/<tree> variant-03 <scan folder, or none>
```
It measures sizes, cameras and leaf pictures into `variant-03.json`; for the look of its bark it only proposes a colour. Running it again keeps what you changed. Then set by hand:
- `leaf-shape.pictures`: the numbers are those on the numbered leaf map. 1 where the vendor uses the picture; set 0 for leaves with holes or autumn
  colour. Leave the vendor's 0: such a picture may lack its stalk;
- the way the leaves hang, from the printed `midrib` angle ([tree-leaves.md](tree-leaves.md) §4.2);
- the bark values the species needs, from tree-bark.md §4.3 on, starting from §4.12;
- `clustered_end_buds`: `true` where several buds sit at a shoot's tip, as on oak;
- `raised_m`: lifts the tree when the vendor sank its roots; never higher than the mesh has roots below, and by a few centimetres only on a thin
  stem: the lowest wood is badly stretched and fails the check.

### Step 7. Trial and build check
A folder with `trial.json`, e.g. `{"tree": "<tree>", "variant": "variant-03"}`:
```
blender -b --python-exit-code 1 -P $T/trial/trial_scene.py -- <project> <trial folder> check
```
The first build grows the twigs: under a minute on a slim tree, a quarter of an hour on a heavy oak; later ones take one to four. It needs the trial's own assets once:
Poly Haven HDRIs `overcast_soil_puresky` and `kloofendal_48d_partly_cloudy_puresky`, texture `forrest_ground_01` (2K), models
`grass_medium_01` and `dandelion_01` (`references/assets/poly-haven.md`). It must print `CHECK passed`; otherwise §5. To look at a
fault, ask for a view all the same: `anyway,trunk-overcast`; the picture goes into `failed-check/`.

**Then look, because the check cannot see everything:** forks and the undersides of low limbs (a jump in the vendor's picture shows
there as a hard seam, above all under a photographed skin), stubs, leaf outlines, and stalks from near.

### Step 8. Look rounds
`... <trial folder> trunk-overcast`, then `whole-overcast` and `leaf-overcast`. Judge as `references/review/neutral-check.md` says: photographs of
the species first, the whole trunk before any patch, then crops at full size of trunk, a joint, **a thin branch** and the foot.
Rounds may render at 96 samples; what is wrong with bark shows by then. Fine relief is judged with `"grain": true` in the view. A control: `"tree-settings": {"bark": {"layers_off": ["breaks"]}}` in
`trial.json`; the names are `LAYERS` in `bark/bark_materials.py`.

### Step 9. Grove picture
Neighbours, horizon, haze and an exposure measured on the trunk: [tree-grove.md](tree-grove.md). A tree alone on a lawn is taken for a
model, however good its bark is.

### Step 10. Into the scene
- In your own scene: `build_tree()`, then `check()`, then move `built.objects`. The docstring of `build_tree.py` has the calls.
- For several scenes, or as a neighbour: `store` instead of a view keeps the tree as `derived/built-<variant>.blend`; `store-light`
  keeps a light one, with a third of the leaf faces and the vendor's own thin branches, for the background only. A neighbour of another variant
  goes through steps 3 to 7 like the main tree, with its own record and a trial folder of its own to store it from.

### Step 11. A group or a wood
Trees that share meshes, each with bark of its own, by rules from one record for each species: [tree-stand.md](tree-stand.md).

### Step 12. Leaves near the camera
Look at every tree within about 10 m of the camera **at full zoom**. A light tree wears leaves made for the background, two flat halves on a fold; from near they
look like plastic film. [tree-near-leaves.md](tree-near-leaves.md) gives them body, tried on one branch first.

### What is laid in after the render
Near leaves (12), the grade, new bark (13): each is a step of its own, in this order, and a new render needs **all of them again**. List them in the study notes beside
the final; a step that is only remembered gets lost with the next version.

### Step 13. AI edit of the bark
Only for a still, only the bark: [tree-bark-ai-edit.md](tree-bark-ai-edit.md).

### Memory on 8 GB
| What | About |
|---|---|
| Tree of 0.7 million triangles, whole view | 5.7 GB |
| Its trunk view, `relief_px` 1 | 7.4 GB |
| A further variant, light | a third of a full one |
| Copies that share the meshes | almost nothing; 400 are fine |

Over the limit nothing fails; Blender keeps part of the scene in main memory and renders ten times slower. Then: `relief_px` 2 or 3 in the
view, a light variant as neighbour, a crop. Settle bark on the trunk view, not on the whole tree.

### Known limits
- Written for the way Maxtree builds wood: tubes of rings whose picture runs along each limb. Another vendor's tree stops the build.
- Vendor stalks may end a few millimetres short of their leaves. It shows from under about 2 m.
- Where a thick low limb leaves the trunk, the vendor's picture can jump by half its width. Cracked bark hides it, a skin does not: choose
  the camera, another variant, or mend the picture afterwards.
- Pruned stubs end closed and round. A long limb can end in a blunt step where thin shoots take over. Leaf outlines can take in a sliver of the neighbouring leaf on the map.
- Rain on this bark is not worked out; leaves have it ([tree-leaves.md](tree-leaves.md) §4.4).

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| `no rule for these parts` | the FBX has a part that is none of Trunk, Branch, Leaf, Scar, Flower, Fruit | look at it; give it a rule in `tree_facts.py` or leave it out in `extract_tree.py` |
| `picture coordinates do not go once round it` | the trunk is not built as Maxtree builds it | another tree |
| `of the bark has no size, largest …` | the vendor's coordinates are badly stretched somewhere, or `ridge_spacing_m` is wrong | check the value first, then look at the place |
| `changes by … all round the trunk` | a mark forms a level ring | a fault of the rule in `wood/bark_places.py`, not of the tree |
| `breaks off on … of the way round` | the picture ends along a level line on smooth bark | same: `wood/` lays the picture wrongly on this tree |
| `pulled into streaks` | the picture is stretched up the trunk, mostly at the foot | at 0 m: lower `raised_m`, until the wood the vendor meant to lie in the soil is there again; elsewhere: same |
| `leaves are missing` | leaves of another variant, or files of an older preparation | delete `derived/<variant>-*` and prepare again (step 4) |
| `branches hang in the air` | the lower end of a branch lies in no other wood | look; a fault of the vendor's mesh means another variant |
| A level line breaks the bark of a thick trunk, from one side of it to the other | rings of the vendor's mesh lie partly behind each other and fold | mended at every build (`wood/ring_folds.py`, the log says `BARK folds between rings smoothed`); trees stored before that are stored again |
| `shows its open end` | an open tube end over 5 cm | look at it; if it may stay, put its place in `known_open_ends` in the record |
| `names settings that do not exist` | a misspelled or retired name in the record or trial, also in `wear` or a view | the message lists them |
| The picture takes ten times as long | video memory is full, or haze without `emission_sampling` | Memory above; `blender-api-traps.md` |

Generic problems that show up here are in troubleshooting.md.
