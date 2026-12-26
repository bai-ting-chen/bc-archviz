# Metal

## 1. Overview
Metal, polished or brushed. Both are one material; only roughness and anisotropy change (§4.2). Weathering steel: what its surface shows (§4.3).

## 2. Layers and node-editor diagram
```
 +-- METAL — LAYER DIAGRAM ------------------------------------------------+
 | SPECIFIC                                                               |
 | 4.1 Base clean metal       → metallic response, colour, roughness       |
 | 4.2 Brush streaks          → anisotropy, roughness                       |
 | 4.3 Weathering steel       → colour, roughness; no builder yet          |
 | GENERIC                                                                |
 | wear/wear.md               → rounded normal/geometry, edge line, dust  |
 | wear/wear.md            → grunge, scratches, marks: colour, roughness |
 | variation-macro-tone.md → macro tone: colour                         |
 +------------------------------------------------------------------------+
```
Clean mesh → edge fields → rounding geometry/normal → BSDF Normal.
Base (§4.1) → surface marks and edge masks → BSDF Base Color / Roughness.
Directional UV and streak noise (§4.2) → BSDF Tangent / Anisotropy / Roughness → Surface.

- Compose the terms at those inputs (RULES MAT_05); geometry-field order follows [wear-locations.md](../../effects/wear/wear-locations.md) § 2.

## 3. Code
- `scripts/blender/materials/metal/metal.py`: `materials.metal.metal.polished_steel(name="metal")`
  builds the base; smooth shading is set on the object separately.
- Brush and generic layers are applied separately through their linked effect references; the base
  builder exposes no switches for them. No complete metal control scene is named here.

## 4. Instructions and parameters, per layer

### 4.1 Base clean metal
- Use the builder in §3; polished-steel colour numbers live in
  [physical-ranges.md](../physical-ranges.md).

| Parameter | Value |
|---|---|
| BSDF | Metallic, F82 |
| Roughness | low for polished; increase for a brushed finish |
| Shading | smooth |
| Edge tint | brighter, warmer than the base |

### 4.2 Brush streaks
- Method: [anisotropy.md](../../effects/anisotropy.md).

| Parameter | Metal starting value |
|---|---|
| Anisotropy | ~0.75 for brushed; 0 for polished |
| Tangent | directional UV along the part's length |
| Rotation | 0.25 turn, so highlights stretch across the brushing |
| Streak noise stretch | ~400:1, driving roughness |

### 4.3 Weathering steel (Cor-Ten)
What the rusted surface shows; no builder yet. First rules, from about 70 photographs of some 50 objects: good for a first look round, not
for a claim about what never happens. Colours are sRGB medians in overcast light or shade.

1. **Decide first which steel it is;** there is no single Cor-Ten colour. *Check:* a patch in shade against the table.

   | State | Looks like | Measured |
   |---|---|---|
   | bare or half rusted | blue-grey to grey-brown skin, rust in dots and streaks | none in shade; grey between the dots nearly neutral |
   | orange | even orange-brown; comes within weeks | hue 21 to 24, saturation 0.54 to 0.60 |
   | dark | red-brown to plum, quiet; age unknown | hue 345 to 26, saturation 0.2 to 0.56, much darker than the orange |
2. **Each face has its own brightness.** A face turned to the sky is much lighter than the wall below it and takes the sky's colour; in one measured case about three times as bright.
3. **Outline clean, faces flat, corners sharp.** No flakes, no clear buckling; panels lying flat sag a little and hold puddles.
4. **How lively a plate is and how much plates differ are two choices.** An even plate is not a mistake: some are nearly uniform.
   Choose both numbers, then measure them on the render.
5. **Runs are vertical and start at an edge that sheds water** (top edge, beam, sill, opening), break up and widen; darker, paler or more orange than the
   face. Many walls show none. *Check:* every run has a start one can point to.
6. **Seams are thin lines,** about 1 % of a plate's width, dark or pale; fasteners show or not. Take both from the construction that is meant.
7. **Matt, with a broad soft sheen at a grazing angle;** no mirror image when dry. Standing water mirrors and leaves brown rims.
8. **Near by a fine grain of two tones, drawn out vertically;** going away, grain is lost first, then runs, last the difference between plates and faces.
9. **Bright edges are narrow faces in the light, not paint.** No even orange line round every plate.
10. **The foot needs no mark.** Clean paving is usual; brown stains only under running water.

Give-aways to look for: mottling that repeats from plate to plate, all plates equally lively, runs that start nowhere, faces of equal brightness.
Not known: rain on a plain wall, sea air, moss and lime, distances in metres.

| Parameter | Value |
|---|---|
| State | bare or half rusted, orange, or dark: by the table in rule 1 |
| Spread inside a plate, spread between plates | two separate choices (rule 4); measure both on the render |
| Share of the width under runs, and their tone | from none to many; each run starts at an edge that sheds water (rule 5) |
| Plate proportions, seams, fasteners | from the construction that is meant (rule 6) |

### Generic layers, metal settings
| Layer | Reference | Note for this material |
|---|---|---|
| Wear family | [wear.md](../../effects/wear/wear.md) | grunge, scratches, dried marks and chipping coatings |
| Rounding, edge line, joint dust | [wear.md](../../effects/wear/wear.md) | keep the clean metal base beneath the wear |
| Macro tone | [variation-macro-tone.md](../../effects/variation-macro-tone.md) | vary base colour and roughness |

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Metal looks faceted | flat object shading | shade smooth (§4.1) |
| Brush lines run across the part | tangent not along its length | align the directional UV (§4.2) |
| Brushed finish has no directional blur | roughness or anisotropy is zero | check both settings (§4.1, §4.2) |

Wear problems are in the effect references above; generic render problems in troubleshooting.md.
