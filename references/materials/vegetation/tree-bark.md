# Tree bark

## 1. Overview
Bark of any tree that is seen near enough to read: cracked, smooth, peeling, or changing from one to the other with age.

## 2. Layers and node-editor diagram
```
                               TREE BARK — LAYER DIAGRAM
 ┌──────────────────────────────────────────────────────────────────────────────┐
 │ SPECIFIC (§4)                                GENERIC (own reference)         │
 │ 1  Source: scan, photographed skin, both     Photo to skin →                 │
 │ 2  Size by ridge count                         tree-photo-skin.md            │
 │ 3  Age: smooth, first cracks, ridged         Displacement → displacement.md  │
 │ 4  Depth: grooves, plates, breaks            Physical ranges →               │
 │ 5  Colour: species, causes, relief             physical-ranges.md            │
 │ 6  Wear and growth                                                           │
 │ 7  Marks that grow with age                                                  │
 │ 8  Knots and joints                                                          │
 │ 9  Thin wood                                                                 │
 └──────────────────────────────────────────────────────────────────────────────┘
   places on the wood (attributes) ─┐
   scan: grooves ─► plates ─► breaks (1, 2, 4) ─► cut by age (3) ─┐
   skin: photograph, marks (1, 7) ────────────────────────────────┴► Displacement + Normal
   species colour ─► causes, relief colour (5) ─► wear, growth (6) ─► Base Color, Roughness
   vendor pictures on thin wood (9), mixed in by girth
```
- The wood says **where** something is and why (below a limb, on the damp side, in a crotch); the shader decides what it looks like. So every
  dark or worn place has a cause. The places and their names: `wood/bark_places.py`.
- **A trend, never a formula.** Thicker wood has coarser and deeper bark; single grooves, plates and limbs differ round that trend at full
  strength. Two limbs of one thickness may differ.
- Nothing changes at one height all round the trunk. Only the soil line is level by nature.

## 3. Code
`$T` is `scripts/blender/materials/vegetation/tree/`.

- `scripts/blender/materials/vegetation/tree/bark/`: `bark_materials.py` puts it together, one module per layer.
- `$T/wood/`: size, joints, places, foot; `$T/prepare/prepare_scan.py`: plates and grooves of a scan.
- Values: group `bark` of the variant's record. Each value that differs between species is also the layer's strength; for controls
  `layers_off` takes names out (`LAYERS` in `bark_materials.py`).

## 4. Instructions and parameters, per layer

### 4.1 Source: scan, skin or both
Look at photographs of the species **at your trunk's thickness**, then choose:

| The trunk shows | Source | Set |
|---|---|---|
| ridges, plates or scales with real cracks | a scan of that structure, with displacement | `scan` |
| smooth skin with lines, dots, dashes or patches | one photograph, sewn into a skin | `skin_folder`, `scan` "none" |
| smooth above, cracked at the foot | both: the skin on the whole tree, the scan where it is old | both, with `foot_climbs` |
| cracked trunk, smooth young limbs | both: any plain smooth bark serves as the skin of thin limbs | both |

- Choose a scan for its **structure** (ridge pattern, plate shape, crack width). Colour can be corrected, structure cannot. It needs a
  displacement map.
- **The vendor's own trunk picture is a fallback.** Vendors share one picture between species; hold it beside photographs first. For smooth
  bark it seldom looked like the species; a skin from a real photograph was the largest gain there.
- Bark drawn by a shader (dashes, lines, noise) reads as drawn. Nothing here is drawn; layers only move, cut and tint pictures.

Kinds of bark, to know which one a species has before choosing:

| type | examples | what differs |
|---|---|---|
| ridges and furrows | oaks, ash, linden, black poplar, walnut, chestnut | §4.3 to §4.5; chestnut and old linden often spiral |
| plates and scales | pines, spruce, pear, horse chestnut, sycamore | few large plates or many small ones; limbs keep small scales |
| smooth for life | beech, hornbeam, Firmiana, many figs | relief comes from the wood; cross marks, lichen discs |
| white skin with dark foot | birch, white poplar, aspen | dark diamonds or bands grow and join; dark brows at scars |
| peeling | plane, lacebark elm, eucalyptus, river birch, shagbark hickory | sharp patch edges, two or three colours by age |
| strips and fibres | redwood, cypress, yew, juniper | long loose strips, on limbs too |
| cork | cork oak | thick, pale, layered walls; on its own, not a kind of ridge |
| palms | palms | rings or leaf bases; no ageing bark, no taper rule |

Seen on many trunks of some species (oak's and linden's ridge counts are in §4.3, their diameters in §4.4):

|  | crack / ridge | plate length / width | its own marks |
|---|---|---|---|
| sessile oak | 1/8 to 1/3 | 1 to 10, mostly 1.5 to 4 | grey-brown; lichen on tops; brown crack floors |
| European linden | 1/10 to 1/5, shallow; large-leaved up to 1/3 | 1 to 3, hairline cross cracks closer than a ridge width | diamond lenticels in rows; knobbly foot with shoots; plain smooth limbs |
| hornbeam | no cracks as a pattern; now and then a dark split, short or long | none | smooth everywhere, with 8 to 14 soft raised strands across old trunks; fluted, slightly twisted wood; pale upright lines; algae in the hollows |
| Firmiana simplex | none | none | grey skin over green, split by a fine upright net; level rings and oval scars; no relief |
| white poplar | about 1/3, deep | 3 to 6 | bare below about 10 cm, diamonds above; 3 to 4 ridges in the middle half of the width (worked out from whole-width counts) on old rough parts, mostly the foot, also as rough islands higher up; white skin; diamonds in level rows that join as they age; black moustache at joints |

### 4.2 Prepare a scan
```
uv run --no-project --with numpy --with pillow --with scipy python $T/prepare/prepare_scan.py <scan folder> [shortest longest]
```
- Once for each scan. It numbers the plates, breaks long ridges into blocks and traces the grooves from plate to plate, so that every plate can
  have its own tone and every furrow its own depth. The two numbers are the block's length against the plate's width.

| Bark | shortest, longest |
|---|---|
| ridges that break often (oak) | 1.5, 5 (default) |
| long ridges cut by hairlines (linden) | 3, 8 |

### 4.3 Size by ridge count
- **A scan's recorded size is not the bark size of the species.** Laid at its recorded 2 m, a scan gave ridges of 14 cm where real ones have 4.
- Count the ridges by eye in the **middle half** of the trunk's width, on several photographs, and on the render. That half shows a third of
  the visible side: `ridge_spacing_m` = .52 x trunk diameter / count. An automatic count of dark bands reads twice as many.
- Thicker trunks keep the ridge size and show more ridges. Limbs have narrower and fewer ones: width goes with diameter to the power of about
  .45 to .5 (21 limbs measured by two lookers; single limbs from below 0 to 1), so a limb half as thick has ridges about .7 times as wide
  (.5 to .8). Loss of depth shows more than the exact width. Marks of a skin that belong to the stem's width, as on birch, shrink fully: 1.
- Without a scan the size of the skin counts (`skin_turns`). `ridge_spacing_m` then only decides which part of the photograph each limb shows and how
  fine the streaks of the wear are; .03 serves.
- `null` keeps the scan's real size: right for small scales that the scan shows at true size, usually a little coarse.
- Exceptions to the count: thick-plated pines show 3 to 4; single oaks with broad slabs 4, but those slabs are cut by many cross cracks; a giant
  oak about 40 on its visible side.

| Parameter | Value |
|---|---|
| Ridges in the middle half | oak 5 to 11, middle 8; linden 4 to 10, middle 6 to 7; scales of a plane's foot about 14 |
| `ridge_shrink_exponent` | .45; 1 for marks that keep their share of the stem |

### 4.4 Age: from smooth to ridged
- Thin wood is another kind of bark, not the same made smaller. A **diameter set by the species** decides, with a range about twice as wide as
  its start; a share of the trunk's thickness would put ridges on a young stem.
- Below `smooth_below_diameter_m` nothing of the scan shows; above `ridged_above_diameter_m` nothing is cut. Between them the relief is cut
  flat at a level that sinks with age: first single short cracks, then a net, then ridges. Patches, sides and single limbs run ahead or
  behind, so no line forms.
- The foot is oldest: `foot_climbs`, in trunk diameters, lets its bark climb. One side ages ahead of the other: `older_side` is a direction, and
  its length says how far (2.5 times the usual on the plane, whose scales climb one flank).
- **Smooth is never bare.** Grain, lenticels, scars and folds stay on thin limbs. Judge a crop of a thin branch every round. On smooth bark
  most marks run across the stem (lenticels, scars, stretch wrinkles), on cracked bark along it; beech and hornbeam often carry fine upright
  lines under the cross marks. Exceptions: hackberry has narrow raised cork rails on smooth skin; hornbeam, and beech beside dead bark, show
  single long splits.
- The usual stages, side by side on one trunk: satin skin with lenticels; single short cracks, 3 to 8 across the stem and far apart; a loose
  net; ridges. Cracks are often furthest on at the foot, under branch scars and, on linden, along rows of lenticels, but not at every scar. One flank can
  be ridged and the other smooth. Stems of equal size can be at
  different stages. Peeling bark and white poplar, whose dark foot can end in a ragged edge, are exceptions.
- Measured on 339 trunks of known girth (five American species): red oak is smooth or only lined below 15 cm, about half are ridged at
  20 cm, nearly all at 30; white ash and American elm were ridged already on the thinnest trunks of the set, 15 to 17 cm, so their start lies below that; red and sugar maple change between about 15 and 25 cm.
  Within one species the change spreads over about twice the diameter: three white spruces of 29 cm were smooth, half scaled and fully scaled,
  and smooth panels last on single oaks up to 56 cm. Give a species a range and let each tree draw its own value, never one cutoff.
  On mature trees seen without a scale, bark is smooth below about 1/5 of the trunk's thickness and ridged above 1/3: use that to check a
  picture, not to build.
- For limbs the diameter is a guess: expect cracks at a somewhat smaller diameter than on a trunk, since an old limb is older than a trunk of
  its thickness. Corky twigs (field elm, field maple, sweetgum, bur oak) and the small scales of pines, spruce and yew are on thin wood too.

| Parameter | Value |
|---|---|
| Smooth below, ridged above | oak 6, 22 cm (seen: fully ridged from 20 to 25 cm); linden: seen smooth below about 15 cm, some stems to 30, and fully ridged from 35 to 40 cm (one built tree of 28 cm stayed a skin with 30, 70 cm). Diameters read from photographs are guesses; `ridged_above_diameter_m` `null` for species that never crack |
| `foot_climbs` | 1.5 on plane; birch marks climb 5 (§4.8) |

### 4.5 Depth
- Real displacement, not only a normal map: cracks need shadow, and the outline needs their teeth.
- **Most grooves are hairlines, some middling, a few deep and black.** Grooves of one depth look like cement; all of them black look like a
  drawn net. The depth of each runs on along its line for several plates, swells and fades.
- Depth falls faster with thickness than width does, and thin wood has fewer deep grooves.
- Plates have thickness: they lean a little and some edges stand up. `ridge_rounding` makes ridges round across, for old deep bark.
- Measured on ridged bark: a crack is 1/10 to 1/3 of the ridge's width, mostly about 1/6, shadow included; some places open to nearly 1/2,
  and neighbouring cracks differ up to 3 times. Ridges are chains of plates that lean, split and join; cross cracks are finer than the long
  ones, and some run across several ridges; on plated bark (pear, sycamore maple) they are as strong as the long ones, on oak only in places.
  Cork oak has broad pale layered walls instead of cracks. Two trees of one species differ: plates 1 to 2 widths long on one oak, 5 to 10 on another.
- Where bark sits tight the outline is nearly clean: only a fine tooth shows, and big lumps come from the wood. Loose strips, cork and spines
  do stick out. Detail dies with distance (a guess): at 5 m plates and cracks, at 10 m a fine upright grain, at 25 m only tone, large scars
  and the foot.

| Parameter | Value |
|---|---|
| `thickest_bark_m` | .02 on oak and linden; .008 for thin scales |
| `cross_breaks` | .4 to .5 |
| `ridge_rounding` | .8 on old oak, 0 on flat plates |
| `crack_brightness` | .07; .3 for shallow scales |

### 4.6 Colour
- `bark_colour` is the mean of the whole bark, marks included. Take the hue from photographs in **overcast** light; photographs in low sun are
  warm and serve for structure only. Judge brightness in the render's own grove light, not on a flat sample.
- Vary more than seems right at first. Timid variation was the most frequent fault: overshoot, look, then step back.
- Hue changes little from place to place (a tenth to a fifth), brightness from half to twice. The large tones follow causes: damp side, runs of
  water, the ground. The relief carries colours of its own: grey tops, brown walls, pale rubbed edges.
- `limb_darkening` 1 where limbs are darker than the trunk, 0 where they are paler (plane, Firmiana).
- `brow_brightness` is the dark under limbs: .55 on most, .15 with `brow_on_smooth_bark` 1 for the black brows of a birch.
- `crack_warmth` 1 for scans (crack floors are browner than tops); **0 for a photographed skin**, or every deep place turns brown.
- `colour_strength` .85; about .3 where the picture brings strong hues of its own.
- `crust`: share of ridge tops under pale crusts, part of old bark. .3 on old oak.
- Fresh crack floors are orange to rust brown, old ones dark. Only smooth skin shows a soft highlight.

### 4.7 Wear and growth
- `wear` names the layers and the share of the trunk each covers. A real tree carries none, one or two, never all. Counted on 185 trunks:

| Layer | Trees with it: open, park, wood | Cover where present: small, middle, large |
|---|---|---|
| `film` (green algae) | 32, 50, 64 % | 4, 15, 80 % |
| `lichen` | 30, 44, 56 % | 2, 10, 50 % |
| `moss` | 14, 21, 33 % | 2, 8, 50 % |
| `runs` (water) | 9, 5, 10 % | `true`: crotches and scars decide where |
| `fresh-cracks` (rust) | 8, 8, 25 % | 2, 6, 25 % |

- Film of .22 to .33 is safe on any trunk. **Lichen and moss are flat here:** from under about 5 m they read as stickers. Keep them at .05 or
  below, or out. Soil and dust come by themselves.
- These layers do not make bark look alive. They make a trunk that already reads as bark belong to its place.
- Each picks a side: lichen on ridge tops and smooth skin, as discs or crusts; algae in upright streaks on one flank; moss on the foot, the
  upper side of leaning wood and in crotches. Not on every side, not in a level band, mostly not in deep cracks, though moss can fill cracks or flutes. Some lichen hangs in small
  tufts. No compass rule held. Limbs differ in tone from the trunk.

### 4.8 Marks that grow with age
- For bark whose dark marks are few and small high up and join at the foot, such as birch. Two pictures of the same place, clean and fully
  marked, and an age at which each point turns ([tree-photo-skin.md](tree-photo-skin.md) §4, step 7). So marks grow from their own cores and are never cut.

| Parameter | Value (birch) |
|---|---|
| `marks_by_width_m` | .05, 1 |
| `marks_climb` | 5 trunk widths |
| `marks_under_limbs` | .35 |

### 4.9 Knots and joints
- The vendor's knots stay. A knot takes the bark's colour at its edge and a darker one inside. `knot_folds` 1 on a photographed skin: the skin
  climbs onto the rim, with dark folds below.
- At a joint the ridges of the trunk run on into the limb and turn. A small branch sits in a low ring, a middle one gets a fillet below it and a
  tight upper corner, equal forks stay as they are. A heavy collar at every joint looks false.
- The bark changes at a joint only if the branch is too thin for the trunk's bark, and then within about one branch diameter. A limb still
  thick enough carries ridges or plates past the collar and loses them further out. Two equal forks mostly both keep the trunk's bark; one or
  both can also be smoother above the fork. Young smooth forks show almost nothing. The crotch often holds a rough dark seam that runs down
  the trunk, often mossy, with fine folds under the branch.
- **Something breaks the pattern, unevenly:** several events close together, then a quiet stretch of 1 to 5 trunk widths: a closed scar with
  a drooping brow, a swelling, a burl. Ridges flow round it and break into small blocks. Only trees that branch in tiers repeat their scars
  in tiers.
- Look at every fork by eye: `trees.md` › Known limits.

### 4.10 Foot
- The foot is wood, not a skirt: low flutes widen into a few unequal roots, and the bark follows them unstretched and gets finer. Bark on
  roots counts by their own thickness. On beech, moss sometimes stops above a bare dark strip at the soil. Exceptions: tall thin buttresses in
  the tropics, roots over a rock.
- If the trunk goes into the ground like a pole, `raised_m` shows the vendor's roots. Has the vendor drawn none, as on the oak, `root_toes` pulls the
  ridges of the foot out into roots of your own, set by hand for this one tree (`wood/root_toes.py`). Without them the old oak lost its foot, and it
  was the first thing missed. Six to nine toes, no two alike:

| Parameter (`root_toes`, a list) | Value on the oak |
|---|---|
| `direction_deg` | uneven steps of 25 to 50 degrees all round |
| `width_deg` | 11 to 16 |
| `length_m` | .22 to .46 |
| `height_m` | .82 to 1.22 |

### 4.11 Thin wood
- Below about 3 cm the vendor's own pictures show, in the species' colour, with fine grain, pale lenticels and darker tips: `twig_colour`,
  `lenticel_colour`, `twig_roughness`.
- Bark is porous: the specular level is .2, or limbs mirror a bright sky and read pale.

### 4.12 Starting values of six species
Judged beside photographs in grove light, on trees of the given trunk width. — or not listed: the default. A trunk of another thickness needs its own
look at §4.1 and §4.4.

| | Oak, 95 cm | Linden, 28 cm | Birch, 14 cm | Firmiana, 47 cm | Hornbeam, 14 cm | Plane, 83 cm |
|---|---|---|---|---|---|---|
| source | ridged oak scan; plain smooth bark on limbs | photo skin; ridged scan for older wood | photo skin with marks | photo skin | photo skin | skin from a patchy scan; scaly scan at the foot |
| `bark_colour` | .119, .107, .09 | .222, .215, .194 | .27, .253, .239 | .135, .17, .105 | .1, .1, .078 | .215, .16, .108 |
| `skin_colour` | — | — | — | — | — | .289, .223, .116 (a little yellow) |
| `ridge_spacing_m` | .04 | .015 | .0111 | .03 | .03 | null |
| smooth below, ridged above (m) | .06, .22 | .3, .7 | 1, null | 1, null | 1, null | 1, 2 |
| `skin_turns`, `_places`, `_contrast`, `_relief` | 3, 2, .35, 1 | 1, 1, .75, .33 | 1, 1, 1, 1 | 1, 1, 1, 1 | 2, 1, 1, 1 | 1, 1, 1, 1 |
| `crack_warmth` | 1 | 1 | 0 | 0 | 0 | 0 |
| `twig_colour` | — | — | .075, .045, .032 | .16, .2, .105; `twig_roughness` .5 | — | .14, .12, .09 |
| `lenticel_colour` | — | — | .38, .35, .29 | — | — | .35, .32, .27 |
| `wear` | none | film .33, lichen .05 | film .25 | film .22, lichen .07 | film .25 | film .25, lichen .05, moss .03 |
| else | `ridge_rounding` .8, `crust` .3, `cross_breaks` .4, `root_toes` (§4.10) | `cross_breaks` .4, `limb_darkening` .5 | §4.8; `brow_brightness` .15, `brow_on_smooth_bark` 1, `ridge_shrink_exponent` 1, `colour_strength` .8 | `marks_raised` .005, `knot_folds` 1, `foot_colour` .17, .175, .15, `limb_darkening` 0 | — | `foot_climbs` 1.5, `thickest_bark_m` .008, `cross_breaks` .5, `crack_brightness` .3, `colour_strength` .3, `limb_darkening` 0, `older_side` -1.825, -1.3, .25 |

### 4.13 Twelve questions for a render
What gives a computer tree away: trunk relief on every limb, one tone all over, ridges as endless cords, limbs joined like pipes, no scars,
a foot like claws.

1. On a grown oak, do 5 to 11 ridges fit in the middle half of the trunk, by eye? (4 only as broad slabs with many cross cracks; a giant has more)
2. Has every branch below the species' first-crack diameter lost the trunk's furrows? (small scales or cork only where the species has them)
3. Do ridged limbs show fewer and somewhat narrower ridges, not the same number made smaller?
4. Is the change patchy, with cracks reaching further on one flank, and no level line?
5. Are cracks thin, dark and unequal, mostly about a sixth of a ridge, some wider?
6. Do neighbouring ridges run side by side for long without splitting, joining or breaking, like combed hair or bare wood? On oak most ridges break fully every 1.5 to 4 widths; on linden long ridges are normal, cut only by hairlines.
7. Do ridges bend into limbs and round scars, and does each joint look different?
8. Are scars, swellings and burls unevenly spaced, with quiet stretches between?
9. Is the outline of tight bark nearly clean at 10 m?
10. Do lichen, algae and moss pick sides, and differ between trunk and limbs?
11. Does the foot run into unequal roots, with bark that follows them unstretched?
12. Would you find the same patch of bark twice?

### Generic layers, bark settings
| Layer | Reference | Note |
|---|---|---|
| Skin from a photograph | [tree-photo-skin.md](tree-photo-skin.md) | §4.1 decides whether one is needed |
| Displacement | [displacement.md](../displacement/displacement.md) | adaptive, method Both: what the mesh is too coarse for is shaded |

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Ridges far too big, trunk like a toy | the scan's recorded size was trusted | count ridges (§4.3) |
| Deep ridges on thin branches | bark only made smaller, not younger | §4.4 |
| Even mosaic, cement, dried mud | all grooves one depth, all plates one tone | §4.5; check `prepare_scan.py` ran on this scan |
| Combed hair, endless cords | ridges never break | `cross_breaks`, block lengths (§4.2) |
| Close crops natural, whole trunk artificial | nothing changes along the trunk | judge the whole first; causes and age (§4.4, §4.6) |
| Black lines on an even surface, like drawn | every crack black | §4.5 `crack_brightness`; §4.6 more tone between plates |
| Smooth trunk like cement or a painted pole | no real photograph under it, or light without direction | §4.1; sun or a darker side (tree-grove.md §4.4) |
| Same mark twice up the trunk | the picture repeats | skin with more height, `skin_places` 2 (not for few large marks) |
| Large dark marks cut to pieces | two positions of the photograph take turns | `skin_places` 1 |
| Every deep place brown on smooth bark | `crack_warmth` made for scans | 0 (§4.6) |
| Patches like camouflage paint | layered bark without lifted edges | known limit of a skin; keep the camera back, or tree-bark-ai-edit.md |
| Shingles at the foot | scan at its recorded size, too pale | smaller `ridge_spacing_m`, darker `bark_colour` |
| Pale blue discs on yellow bark | lichen has one grey for every tree | leave lichen out (§4.7) |
| Outline too smooth for the bark | low `skin_relief` flattens it | raise it; look at the edge, not the face |
| Limbs pale against the sky | specular too high | §4.11 |

Generic problems that show up here are in troubleshooting.md.
