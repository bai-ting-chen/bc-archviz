# Vegetation

## 1. Overview
Leaf litter, vendor trees, grass and meadow. The bare soil between them is the ground shader,
`materials.ground.ground`.

## 2. Layers and node-editor diagram
Specific layers are described in §4. Generic layers are written once, in their own reference, and
used here with vegetation settings.

```
                           VEGETATION — LAYER DIAGRAM
 ┌─────────────────────────────────────────────────────────────────────────────┐
 │ SPECIFIC (§4)                          GENERIC (own reference)              │
 │ 1 Leaf-litter scatter → instances      Tone → variation-per-unit-shading.md │
 │ 2 Meadow scatter      → instances      Bare soil → materials.ground.ground  │
 │ 3 Blade material      → grass shading                                       │
 │ 4 Vendor tree         → rebuilt thin-sheet leaves, bark relief              │
 └─────────────────────────────────────────────────────────────────────────────┘
   node-editor flow, what each step drives
   leaf litter:  faces ─► Z < limit AND patch noise ─► Instance on Points (1)
                 ─► Object Info › Random tone (generic)
   meadow:       terrain ─► species patch × shared bare-soil × pad clearance
                 × camera frustum + distance ─► instances (2)
   blades:       instanced blade geometry ─► blade material (3)
```

- **Leaf litter and grass are separate setups.** Each one is a scatter; the grass blades take the
  blade material (3), and per-instance tone comes from the generic layer.
- **One object per species** for the meadow (§4.2).

## 3. Code
- `scripts/blender/materials/vegetation/`: `vegetation.py` (entry point `blade_material`, imported
  from `blade_build.py`; config in `blade_config.py`, wet film in `blade_wet.py`).
- Vendor tree leaves (§4.4), in that order: `leaf_prepare.py` in plain Python with scipy (`leaf_outlines`,
  `attachment_points`, `vendor_leaves`), then in Blender `leaf_blades.py` (`with_second_leaves`, `blades`),
  `leaf_contacts.py` (`untangle`) and `leaf_material.py` (`leaf`, `leaf_sheet`). Starting values:
  `leaf_settings.json` (oak, with the linden changes).
- `scripts/blender/scene/environment/`: `scatter.py` is the import point for leaf litter and meadow.
  Leaf litter uses `scatter_objects.py` (`scatter`); the meadow uses `scatter_node_asset.py`
  (`load_scatter_on_surface`), `meadow_graph.py` (`meadow_layer_group`) and `meadow_objects.py`
  (`meadow_layer`, `frustum_tangents`).
- Per-instance tone: `scripts/blender/effects/variation_per_unit_shading.py` (`random_tone_material`).
- Control: `scripts/controls/material_graph_check.py` topic `vegetation` (deterministic graph and geometry
  baseline).

## 4. Instructions and parameters, per layer

### 4.1 Leaf-litter scatter (instances)
- One GN group: Distribute Points on Faces, with selection = Z below a limit AND a noise patch
  threshold, then Instance on Points with random rotation and scale.
- Per-instance tone via Object Info › Random, from the generic layer (variation-per-unit-shading.md).
- **The patch threshold is knife-edge.** A hair too low blankets the surface; a hair too high clears
  it. Bisect it against a render rather than reasoning about it.

| Parameter | Value |
|---|---|
| Patch threshold | knife-edge: bisect against a render |
| Selection | Z below a limit AND the noise patch |
| Instance transform | random rotation and scale |

### 4.2 Grass and meadow scatter (instances)
- Use `scatter.meadow_layer_group(scatter.load_scatter_on_surface())`: Blender's own *Scatter on
  Surface* (native, Poisson or random, collection + Pick Instance), wrapped with mask fields:
  - species patch noise;
  - a **shared** bare-soil noise, the same 4D noise the ground shader uses (`terrain.BARE_SOIL_NOISE_W`), so
    bare spots show earth;
  - clearance from the pad;
  - the **camera frustum + distance**: only what the camera can see; the crest hides the rest.
- One object per species. Align Rotation off (grass grows up, gravitropism), with a small random lean.
- **Check the units of each vendor volume against a known plant height before anything else.** One
  grass volume was in mm where its tree volume was cm; read in cm, clover came out 1 m tall.
- **Density is set by clump size.** A few-blade lawn clump needs ~200 /m² to close the sward (30 /m²
  left mostly soil).
- **Memory:** ~0.5–1 M instances render fine on 8 GB. Unique meshes cost memory; instances barely do.
- **Species mix reads as pasture:** a dense low carpet, tuft drifts, broad-leaf (clover) patches, and
  sparse seed heads and flowers.

| Parameter | Value |
|---|---|
| Density, lawn clump | ~200 /m² (30 /m² left mostly soil) |
| Instance count | ~0.5–1 M renders fine on 8 GB |
| Align Rotation | off |
| Lean | small, random |
| Object count | one per species |

### 4.3 Blade material (grass shading)
- `materials.vegetation.vegetation.blade_material`: Principled plus Translucent. Green leaf transmits
  a little light at the 550 nm peak and less across the rest of the visible range.
- Per-instance value and a patchy straw or dry mix on the instance location (RULES MAT_03, MAT_04).
- **Canopy albedo is low.** A grass canopy's visible albedo is only ~0.05–0.1, and under a
  high-contrast AgX look it sinks. Choose a softer look rather than brightening the albedo.

| Parameter | Value |
|---|---|
| Leaf reflectance R (green) | ~0.10–0.15 |
| Leaf transmission T (green) | ~0.05–0.10 at 550 nm, lower across the rest of the visible |
| Roughness | ~0.45 (waxy cuticle) |
| Per-instance value | 0.8–1.15 |
| Visible canopy albedo | ~0.05–0.1 |

### 4.4 Vendor trees
Proven on two species (sessile oak, European linden) to read as photographs near and far, dry and in rain.
Importing: `references/assets/maxtree.md`. Which source for which view: `references/assets/index.md` › Tiers;
leaves rebuilt here, the vendor's materials replaced by the ones below, from the asset's own maps (RULES AST_05).

1. **Prove the import.** Polygon count equals the vendor's catalogue for the variant; UVs and custom normals present;
   no map missing. Store the variant as arrays (vertices, triangles, per-corner UV and normals, material slot, part names).
2. **Read the vendor leaves** (`leaf_prepare`). Leaf pictures from the opacity map (touching leaves split apart, the
   stalk at the blade's foot or at the point where the vendor's leaves touch the wood), then every vendor leaf as a
   connected piece: attachment point, midrib, normal, picture. Check that the count equals the vendor's leaves.
3. **Rebuild every leaf as a curved blade** (`leaf_blades.blades`), the largest single gain. The vendor's cards all face
   up (median tilt ~16°) and the crown reads as shelves. Each blade keeps its attachment point and picture and gets its
   own pitch, roll, yaw, bend along the midrib, fold, edge curl, edge wave and twist; neighbours share a tilt through
   smooth noise, so sprays read as clumps. Green pictures only (no yellow or rust leaves in a summer crown). A second
   leaf on part of the buds fills the crown when the leaves are made smaller. A few leaves roll into tubes: young-leaf
   behaviour, oak ~8 % mostly upward, linden edges curling down.
4. **What the method adds may cross nothing** (`leaf_contacts.untangle`). Vendor leaves already cross each other (most
   of them, at the vendor's own poses); leave those. A rolled leaf that crosses another goes back to its unrolled shape;
   an added second leaf turns up or down, like shingles, and is left out if it still crosses. Re-posing or turning every
   crossing leaf does not converge and empties the crown. Cache the result: it takes minutes.
5. **Leaf material: a thin sheet** (`leaf_material.leaf_sheet`). Two Principled BSDFs with Thin Wall on, Subsurface
   Weight 1, mixed half and half at twice their colour: anisotropy -1 reflects (upper face, or the paler, matt
   underside via Backfacing), +1 transmits the translucency map. Light is shared, not added, so leaves stop reading as
   milky plastic; Principled + Translucent added together gives more light than came in. Read one-value maps from the
   red channel (Megascans packs them there). Light through the leaf stronger and slightly yellow: backlit leaves are
   2-3x brighter and lime-yellow in photographs.
6. **Rain (wetness 1):** a patchy water coat on upper faces, undersides mostly dry, colour hardly darker (wet leaves
   mirror the sky and read paler, not darker). No water beads: they read as too much, and a bumped coat never shows a
   bead in flat rain light anyway. Wet grass and ground: wet-surfaces.md.
7. **Bark (under revision).** A vendor trunk is a smooth tube: subdivide trunk and main limbs to ~5 mm and displace by a
   height recovered from the normal map. Square the texture's pixels per UV island and let its scale follow girth
   gently (girth^-0.35); keep twigs on smooth young bark. Bark is porous: Specular IOR Level ~0.2, or limbs seen near
   grazing mirror a bright sky and read pale. The look is still being revised; treat these as a starting point.
8. **Light and check.** Expose for the tree, not the open ground (the ground-metered triple leaves leaves nearly black);
   sun at side-back so leaves glow. Render whole, trunk and leaf views in overcast and sun beside photographs, and check
   joints, twig tips and leaf clusters at native size before showing anyone.

| Parameter | Value |
|---|---|
| Leaf inclination after rebuild | median ~35-55° (vendor ~16°) |
| Blade grid | 6 stations x 7 columns per leaf |
| Rolled leaves | oak ~8 %, linden ~4 % |
| Leaf reflect / transmit mix | 0.5 / 0.5, each lobe at 2x its colour |
| Light through the leaf | x1.75 of the translucency map, hue -0.02 (oak) |
| Leaf specular level, upper / underside | 0.5 / 0.3 |
| Rain on leaves | coat weight 0.6 x film, coat roughness 0.03, IOR 1.333, gamma ~1.08 |
| Bark Specular IOR Level | ~0.2 |
| Bark relief, mature trunk | ~16-40 mm crack to ridge |

### Generic layers, vegetation settings
| Layer | Reference | Vegetation note |
|---|---|---|
| Per-instance tone | [variation-per-unit-shading.md](../../effects/variation-per-unit-shading.md) | `random_tone_material` on the leaf-litter instances (§4.1) |
| Bare soil under the grass | `materials.ground.ground` | the same 4D noise as the meadow mask (§4.2) |

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Leaf litter blankets the whole surface | patch threshold a hair too low | bisect the threshold against a render (§4.1) |
| Leaf litter clears the surface | patch threshold a hair too high | bisect the threshold against a render (§4.1) |
| Clover about 1 m tall next to the grass | one vendor volume in mm, another in cm | check every volume's units against a known plant height (§4.2) |
| Lawn sward shows mostly soil | ~30 /m² instead of a clump density that closes the sward | ~200 /m² for a few-blade lawn clump (§4.2) |
| Grass costs too much memory | unique meshes per instance | use instances; they cost little (§4.2) |
| Tree leaves read as plastic or milky | Principled + Translucent added; flat cards | thin-sheet lobes mixed half and half; rebuilt blades (§4.4) |
| Crown reads as flat shelves | vendor cards all face up | rebuild the leaves (§4.4 step 3) |
| Crown thins after a collision pass | crossing vendor leaves turned or dropped | only added or rolled leaves give way (§4.4 step 4) |
| Leaves nearly black | exposure metered for open ground | expose for the tree (§4.4 step 8) |
| Upper limbs read pale against the sky | default specular on porous bark | Specular IOR Level ~0.2 (§4.4 step 7) |
| Bark looks flat or painted on | normal map on a coarse smooth tube | relief geometry on trunk and limbs (§4.4) |
| Bark scale jumps at forks | each piece wraps the picture once around its own girth | scale by girth, square pixels (§4.4 step 7) |
| Grass canopy sinks dark under AgX | visible albedo only ~0.05–0.1 | choose a softer look; do not brighten the albedo (§4.3) |

Generic problems that show up in any material are in troubleshooting.md.
