# Frost and snow on trees

## 1. Overview
Conifers and broadleaf crowns in winter, 15 m and more from the camera: rime in the foliage material, and snow bodies on laden boughs.

**Use when:** the trees carry frost or snow. Snow on buildings and ground: `references/scene/environment/snow.md`. The tree itself: `trees.md`.

**Proved so far:** one study, user-approved: red spruce (Maxtree Vol. 67) at 17–125 m, frosted; two laden spruces at 33 m; a frosted oak thicket at 20–30 m.
**Not proved:** a snowy tree nearer than 11 m; snow lumps on broadleaf crowns (they looked like mushrooms and were left out).

## 2. Layers and node-editor diagram
```
 ┌─ FROST AND SNOW ON TREES — LAYER DIAGRAM ────────────────────────────────┐
 │ Winter foliage  darker, greyer leaf colour                 (§4.1)        │
 │ Frosted maps    needles thickened by rime, tip mask        (§4.2)        │
 │ Frost           sky access × patches × tip ─► white diffuse (§4.3)       │
 │ Wood frost      upper sides of thin branches only          (§4.4)        │
 │ Snow bodies     one connected body per laden bough         (§4.5)        │
 ├─ generic ────────────────────────────────────────────────────────────────┤
 │ Leaf material   thin sheet (tree-leaves.md)                              │
 │ Haze            fog, depth                                               │
 └──────────────────────────────────────────────────────────────────────────┘
   opacity map ─► grown opacity ─► cut-out
   sky access (per shoot) ─┐
   patch noise (world) ────┼─► frost weight ─► mix leaf / rime
   tip mask (map) ─────────┘
```
- Three states, often in one picture: a coat on every needle (freezing fog), pads that bend the boughs (heavy snowfall), clumps on leafy crowns. Decide per tree from the
  photographs.
- Coverage (how much of the card the rime fills) and whiteness (how white it is) are separate controls. Multiplying both by sky access left the tree green.

## 3. Code
No code yet (RULES GOV_01): the study's builders were tied to one vendor's cards. Sky access can use `sky_share()` of
`scripts/blender/scene/environment/snow/exposure.py` with an even bundle of rays; the leaf material is in `tree-leaves.md`.

## 4. Instructions and parameters

### 4.1 Winter foliage
- Darken and grey the leaf colour first. Frost reads by the dark gaps between white shoots; on fresh green it reads as paint.
- Judge tree tone only in the final fog. A change of fog moved the dark share more than any material change.
- A cold, slightly teal multiplier on needles is enough; a stronger tint turns navy or violet. The rest belongs to the grade.

| Parameter | Value |
|---|---|
| Needle tint (linear multiplier) | 0.40, 1.04, 1.60 |

### 4.2 Frosted maps
- Grow each needle in the opacity map by the rime's thickness, more at the tip, uneven along it; stop where neighbours would merge into a slab. Alpha stays inside the
  card: growth that meets the card's edge shows as a cut line.
- Store a tip mask. On finger-shaped shoots the shoot's axis must end **before** its tip, or the end needles stay bare and the crown shows zebra stripes.

| Parameter | Value |
|---|---|
| Growth per side, foot / tip | 0.3 / 1.0 mm |
| Unevenness | ± 28 % at 0.4 mm |

### 4.3 Frost by sky access
- Cast rays from every shoot into the half-space above **and** to windward, average over about 0.25 m, and let that place the frost. Inner and lower shoots stay dark.
- Multiply by world-space patches that reach zero, and by the tip mask. Frost on every branch was rejected as fake: "too white".
- Rime is a matte white: base 0.9, roughness 1.

| Parameter | Value |
|---|---|
| Rays per shoot | 16 while trying; 1,024 samples per pixel to judge the crop |
| Averaging radius, foliage / wood | 0.25 / 0.15 m |
| Patch size | 0.26–0.33 m, stretched upright |
| Check | share of bright and of dark pixels in the crown against the reference, not the mean alone |

### 4.4 Wood
Frost lies on the upper side of limbs thinner than about 4 cm and fades out within 0.4 m of the trunk. Trunks and thick limbs stay dark.

### 4.5 Snow bodies on laden boughs
- **Both layers are needed.** Material alone reads as frosted grey, bodies alone as cloth or cushions.
- Bend the boughs down first (30–50° at the tip), then build **in each bough's own frame**: its axis, and the normal turned to the sky. Straight-down support breaks into
  buttons on boughs that hang 30–60°.
- One connected body per bough along its ridge, about two thirds of the bough's width, with fingers following real outer shoots at the lower edge.
- Keep about 0.35 of the frost on the needles beneath: the dark gaps make the snow read. At 0.02 the needles became flat slabs.
- Leave 0.1 m between the bodies of neighbouring boughs.
- A narrow tree at the frame's edge: move the trunk out of the frame. Shortened boughs look stubby.

| Parameter | Value |
|---|---|
| Body height at the ridge | 0.09–0.12 m |
| Fingers | 0.08–0.25 m long, every 0.07–0.17 m |
| Lumps | 31 mm at 0.19 m, 14 mm at 0.08 m |

### Generic layers
| Layer | Reference | Note |
|---|---|---|
| Leaf surface | [tree-leaves.md](tree-leaves.md) | the rime mixes over it, inside the cut-out |
| Depth | `references/scene/lighting/fog.md` | haze lifts far trees; no tree gets paler than the haze's own colour |

### Memory
Put the frosted material on the shared mesh. One material override per object on repeated trees stops Cycles from sharing them (7.4 instead of 5.5 GB).

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Frost looks fake, whole branches white | no sky access, patches never reach zero | §4.3 |
| Zebra stripes on the shoots | tip mask runs to the end of the shoot | §4.2 |
| Crown stays green | one factor drives both coverage and whiteness | §2 |
| Caps look like buttons or an umbrella | built straight down, or one body with even waves | §4.5 |
| Lumps on a leafy crown look like mushrooms | loose lobes on thin twigs | leave them out; frost on the leaves carries it |
| Speckle or slabs in the crown | 8–16 samples, then the denoiser | 64 for a whole view, 1,024 for a crop that decides |

Generic problems that show up here are in troubleshooting.md.
