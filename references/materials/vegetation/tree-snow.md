# Frost and snow on trees

## 1. Overview
Conifers and broadleaf crowns in winter, seen as whole trees: rime in the foliage material, and snow bodies on laden boughs.

**Use when:** the trees carry frost or snow. Snow on buildings and ground: `references/scene/environment/snow.md`. The tree itself: `trees.md`.

**State:** method from one study, in fog, trees from the middle ground to the horizon; the user closed it with this look. No builder and no control yet. Weak points left there: the
big spruce looked slightly ribbed at 100 % and had no hanging curtains of shoots; the laden pair had too little dark; the broadleaf crowns carried frost
only.
**A snowy conifer near the camera does not pass as geometry.** A second study built its snow five ways, and a critic beside photographs refused each
(§4.6). Such a tree is rendered with the loads of §4.5 for amount and place, then redrawn whole by an AI edit. Far trees keep §4.1 to §4.4 and stay as
rendered.

## 2. Layers and node-editor diagram
```
 ┌─ FROST AND SNOW ON TREES — LAYER DIAGRAM ────────────────────────────────┐
 │ Winter foliage  darker, greyer leaf colour                 (§4.1)        │
 │ Frosted maps    needles thickened by rime, tip mask        (§4.2)        │
 │ Frost           sky access × patches × tip ─► white diffuse (§4.3)       │
 │ Wood frost      upper sides of thin branches               (§4.4)        │
 │ Snow bodies     one connected body per laden bough         (§4.5)        │
 │ Near the camera amount and place only, then an AI edit     (§4.6)        │
 ├─ generic ────────────────────────────────────────────────────────────────┤
 │ Leaf material   thin sheet (tree-leaves.md)                              │
 │ Haze            fog, depth                                               │
 └──────────────────────────────────────────────────────────────────────────┘
   sky access (per shoot) ─► response curve ─► × patch noise (world) ─► exposure
   needles:    exposure × tip mask ─► whiteness ─► mix leaf / rime ─► surface
               ring = distance from the needle < permitted growth × exposure
               opacity = larger of (needle, ring) ─► cut-out;  the ring itself is white
   broadleaf:  exposure ─► whiteness on the upper leaf sides, no tip mask, no ring
```
What photographs of many trees show, for any weather:
- **Conifers.** Thin or dry snow: tops of boughs whitened, undersides and trunk dark. Sticky: one pad per bough, 2 to 4 bough thicknesses, joined
  across the tops; underneath, notches, hanging fingers and needle tips stay open and dark; boughs bend with the load. Loads differ within a
  tree, and shed boughs leave dark gaps.
- **Broadleaf trees.** Sticky: a ridge on every twig, 1.5 to 4 times the wood, widening in forks, missing on steep fine tips. Light wind during
  the fall: trunks stippled on one side. Dry or after wind: strips on main limbs only.
- **Trunk foot.** Straight contact or a slight cone is the common case; a scoop on one side needs wind. In thin snow the bare patch is as wide
  as the crown.

Choose per tree from photographs:

| Look | Weather | Layers |
|---|---|---|
| White coat on every shoot | freezing fog | §4.1–4.4 |
| Pads that bend the boughs | heavy snowfall | §4.1–4.5, frost weaker beneath |
| Broadleaf crown | either | §4.1, 4.3, 4.4; thin out the leaves. Separate lumps looked like mushrooms and were left out |

## 3. Code
No tree builder yet (RULES GOV_01). For sky access use `world_surface()` and `sky_share(..., foliage=, opaque_share=)` of
`scripts/blender/scene/environment/snow/exposure.py`; for snow bodies its `solid_edge.py` (`closed_mesh()`, `crumble()`). Leaf material: `tree-leaves.md`.

## 4. Instructions and parameters

### 4.1 Winter foliage
- Darken and grey the leaf colour first. Frost reads by the dark gaps between white shoots; on fresh green it reads as paint.
- Judge tree tone only in the final fog: changing the fog moves the dark share more than any material change.
- A slightly cold multiplier on conifer needles is enough; a strong one turns navy or violet. The rest belongs to the grade.

| Parameter | Start |
|---|---|
| Colour | multiplier derived from this tree's own map and the reference, with the frost switched off |

### 4.2 Frosted maps (needles)
- Work per picture on the map (UV island) and measure its millimetres per pixel from the mesh; one vendor map holds several scales.
- **Thicken each needle** by the rime, more at the tip than at the foot, uneven along it. Stop where neighbours would merge into a slab.
- **Extend every other map into the new ring:** colour, normal, translucency and tip mask from the nearest needle pixel. Without that the ring shows the map's
  dark padding.
- Keep the growth inside the card, or its edge shows as a cut line.
- Store a **distance map**: 0 at the needle's edge, rising outwards to 1 at the largest growth. The material shows the ring where that distance is **smaller** than growth × exposure, and joins it to the
  needle by the larger of the two; multiplying or adding them gives a halo that floats around the needle. Store a tip mask as well. On finger-shaped shoots the axis must end **before** the tip, or the end
  needles stay bare and the crown shows zebra stripes.

| Parameter | Start |
|---|---|
| Growth per side | 0.3 mm at the foot, 1 mm at the tip, ± 30 % |

### 4.3 Frost by sky access
- **Leaf cards are mostly holes.** Count each card a ray meets by the opaque share of its picture. As solid cards the crown comes out black inside and nearly bare outside.
- Rays into the half-space above **and** to windward, from every shoot; average the result over neighbouring shoots so single cards do not flicker.
- **Remap the result.** Inside a dense conifer even well-placed shoots see only a small part of the sky. Look at the crown's own distribution (5th to 95th percentile to begin with) and set where
  frost starts and is full by eye against the photograph; raw values leave the tree green.
- Multiply by upright world-space patches that reach zero. Frost on every branch was rejected as fake and too white.
- **Render samples are another matter than these rays.** Fine cut-outs need many: judge a native crop at 1,024 samples per pixel, a whole view at 64 or more (the study's settings). At 8–16 the denoiser turns speckle into slabs.
- **Coverage and whiteness are two controls**, both driven by the exposure: how much ring appears, and how white the needle is. One product for both left the tree green.

| Parameter | Start |
|---|---|
| Rays per shoot | 16, averaged over neighbours; more for a single near bough |
| Averaging radius | foliage 0.25 m, wood 0.15 m |
| Patches | about 0.3 m, stretched upright |
| Rime | base 0.9, roughness 1 |
| Check | share of bright **and** of dark pixels in the crown against the reference, not the mean |

### 4.4 Wood
Frost sits on the upper side of thin limbs and thins out with thickness and towards the trunk. Nothing stops at a hard limit: thick limbs keep a faint trace, the trunk stays dark.

| Parameter | Start |
|---|---|
| Limb width at which it has mostly faded | 4 cm |
| Fade towards the trunk | over 0.4 m |

### 4.5 Snow bodies on laden boughs
- **Both layers are needed.** Material alone reads as frosted grey, bodies alone as cloth or cushions.
- Bend the boughs down first, then build **in each bough's own frame**: its axis from the shoots' spread, the normal turned to the sky. Straight-down support breaks into buttons
  on hanging boughs.
- One connected body along the bough's upper envelope, narrower than the bough, with fingers at the lower edge that follow real outer shoots.
- Work from the camera backwards and trim each body where it comes near one already placed; drop those that lose half their length.
- On broadleaf crowns leave separate bodies out: loose lobes on thin twigs look like mushrooms. Frost on the leaves carries it.
- Keep part of the frost on the needles beneath: the dark gaps make the snow read. With almost none they turned into flat slabs.
- To narrow a tree at the frame's edge move its trunk out of the frame. Shortened boughs look stubby.

| Parameter | Start |
|---|---|
| Bend at the tip | 30–50° |
| Body | two thirds of the bough's width, about 0.1 m high at the ridge |
| Fingers | 0.08–0.25 m |
| Clearance between boughs | 0.1 m |
| Frost left beneath | about a third |

### 4.6 Near the camera
What was built, each judged in neutral overcast light beside photographs of loaded spruce:

| Built as | Read as |
|---|---|
| pads hung on the boughs | fingers and pebbles |
| snow draped over the boughs on a volume grid | melted wax: smooth lobes, no needles through the edge |
| many small pads, one per spray | roof tiles or mushrooms, and far less snow than the same volume joined |
| pads joined into one load per bough | shingles: pointed lozenges combed along one diagonal |
| one depth field and one closed body per bough | bell caps with clean rims and hollow undersides, strung like beads |

- **Why each failed:** every version built the snow on a stand-in for the bough (a run of sprays, sampled sections), never on the needles, and the
  stand-in's shape showed. In photographs the load is one irregular mass along the bough, from scraps to bough-long pillows, its underside ragged with
  twigs, needle tips through every edge, fine snow on inner twigs.
- **What the geometry is still for:** the amount on each bough, which boughs are bare, the bend, the well under the crown, and the masks. Give the
  tree's snow bodies to the whole-tree mask ([mask-passes.md](../../renderer/mask-passes.md)).
- **The edit** redraws snow, needles and bark of the tree together through that mask: the bc-image-roaster skill's way "Picture by elements". Snow
  alone redrawn on the render's needles left the joint inside the tree.
- **Bare shrubs and thickets:** leaf cards taken off for winter left shards; rebuilt as rooted stems with a ridge on each, they read as wire with even
  piping. Photographs show uneven loads, clogged forks and bent stems: these went to the edit too.
- In deep snow the trunk must not end like a post cut off at the surface: the contact is soft and a little uneven (§2), and under a wide crown
  the snow lies lower, where the tree kept it off.

### Generic layers
| Layer | Reference | Note |
|---|---|---|
| Leaf surface | [tree-leaves.md](tree-leaves.md) | the rime mixes over it, inside the cut-out |
| Depth | `references/scene/lighting/fog.md` | no tree gets paler than the haze's own colour |

Put the frosted material on the shared mesh. One material override per object on repeated trees stops Cycles from sharing them and costs memory.

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Crown stays green or black | cards counted as solid, raw sky access, or one factor for coverage and whiteness | §4.3 |
| Frost looks fake, whole branches white | patches never reach zero | §4.3 |
| A halo floats around the needles | distance map multiplied into the opacity | §4.2 |
| Zebra stripes on the shoots | tip mask runs to the end of the shoot | §4.2 |
| Dark rims around the needles | maps not extended into the ring | §4.2 |
| Caps look like buttons or an umbrella | built straight down, or one body with even waves | §4.5 |
| Lumps on a leafy crown look like mushrooms | loose lobes on thin twigs | leave them out (§4.5) |
| Speckle or slabs in the crown | few render samples, then the denoiser | §4.3 |
| A near conifer's snow reads as wax, tiles, shingles or caps | built on a stand-in for the bough | amount and place only, then the edit (§4.6) |
| Grey flat patches in a crown | a compositor mask adding sky colour over the tree | take the mask off the tree; measure the tone in the rendered picture |
| A redrawn tree looks cut out, with a glow | laid in by the render's mask | the edit cuts it by its own drawing against the sky (§4.6) |

Generic problems that show up with frosted trees, in troubleshooting.md:
- black or dark cut-outs from too few transparent bounces
- memory running out with many foliage meshes
