# Tree leaves and twigs

## 1. Overview
Leaves, leaf stalks and thin shoots of a vendor tree: summer leaves, dry or in rain.

**Leaves within about 10 m of the camera** that look like film: `tree-near-leaves.md`.

## 2. Layers and node-editor diagram
```
                       TREE LEAVES AND TWIGS — LAYER DIAGRAM
 ┌─────────────────────────────────────────────────────────────────────────────┐
 │ SPECIFIC (§4)                          GENERIC (own reference)              │
 │ 1 Vendor leaves read → places          Water film → wet-surfaces.md         │
 │ 2 Leaves rebuilt     → curved blades   Bark of thin wood → tree-bark.md     │
 │ 3 Thin-sheet leaf    → surface                                              │
 │ 4 Rain on leaves     → coat                                                 │
 │ 5 Shoots and stalks  → geometry                                             │
 └─────────────────────────────────────────────────────────────────────────────┘
   vendor cards ─► attachment, midrib, picture (1) ─► blades that cross nothing (2)
   ─► thin sheet, rain (3, 4) ─► Surface;   vendor shoots ─► round shoots (5)
```
- Leaves are built first and never move again: new wood gives way to them.

## 3. Code
`$T` is `scripts/blender/materials/vegetation/tree/`.

- `leaf_prepare.py` (plain Python: `card_points`, `leaf_outlines`, `vendor_leaves`), `leaf_blades.py` (`with_second_leaves`, `blades`,
  `feet_and_directions`, `simplified`), `leaf_contacts.py` (`untangle`), `leaf_material.py` (`leaf`, `leaf_sheet`), all in
  `scripts/blender/materials/vegetation/`.
- `$T/twigs/`: `twig_geometry.py` (`rebuild`), `stalk_strips.py`, `leaf_stalks.py`. `build_tree()` calls all of it.
- Values: groups `leaf-shape` and `leaf` in `$T/tree_defaults.json`; a species changes them in its record.

## 4. Instructions and parameters, per layer

### 4.1 Read the vendor's leaves
- Leaf pictures come from the opacity map (touching leaves split apart), each with its stalk end and tip; then every vendor leaf as a
  connected piece: attachment point, midrib, normal, picture. A bent leaf starts where its own stalk ends.
- A stalk may be painted in the leaf picture, modelled, or a flat card of its own. The last kind is no leaf; it becomes a round stalk (§4.5).
- The leaf count must equal the vendor's.

### 4.2 Rebuild every leaf as a curved blade
- The largest single gain. The vendor's cards mostly face up (median slope 28 degrees on the oak) and the crown reads as shelves. Each blade keeps its
  attachment, its direction and about its length, and gets its own pitch, roll, yaw, bend, fold, edge curl, wave and twist; neighbours share a tilt through smooth
  noise, so sprays read as clumps.
- **Its picture is drawn anew** from the leaf map: `pictures` in the record gives every picture a weight, 0 leaves it out. Green pictures only in a
  summer crown. A second leaf on part of the buds fills the crown when leaves are made smaller; 0 where the
  vendor's leaves already sit in two flat rows. A few leaves roll into tubes: mostly upward on oak, edges curling down on linden.
- **What the method adds may cross nothing** (`untangle`). Vendor leaves already cross each other; leave those. A rolled leaf that crosses
  takes its unrolled shape; an added leaf turns up or down like shingles and is left out if it still crosses. Turning every crossing leaf
  does not converge and empties the crown.

| Parameter | Value |
|---|---|
| `size` (mean, spread; against the vendor's leaf) | `[0.84, 0.13]`; large leaves `[1.0, 0.13]` |
| `second_leaf_share` | .35 to .45; 0 for two-ranked twigs |
| `pitch_deg` (mean, spread) | -14, 20; -21, 18 on linden |
| `rolled_share` | .04 to .08 |
| `curl_deg` (mean, spread) | -8, 9; edges that curl down -16, 9 |

**How far leaves hang.** The logs print it before (`VENDOR LEAVES`, preparation) and after (`LEAVES`, build): `midrib` is the angle of the leaf's
middle line, above 0 it rises, below 0 it hangs; `inclination` is only the slope of the blade and is the same for both. The mean of `pitch_deg` is
added to the vendor's midrib: below 0 lowers the leaf, above 0 lifts it. Compare with photographs of a spray from the side. Medians in degrees:

| | Oak | Linden | Birch | Firmiana | Hornbeam | Plane |
|---|---|---|---|---|---|---|
| midrib, vendor's | 4 | -17 | -66 | -18 | -33 | -36 |
| midrib, rebuilt | -9 | -33 | -55 | -26 | -45 | -36 |
| inclination, rebuilt | 39 | 53 | 72 | 46 | 55 | 57 |

Values of six species that differ from `tree_defaults.json`:

| Species | `leaf-shape` | `leaf` |
|---|---|---|
| Oak | — | — |
| Linden | `size` .95, .15; `second_leaf_share` .35; `pitch_deg` -21, 18; `bend_deg` 24, 20; `fold_deg` 12, 9; `wave` .03; `curl_deg` -16, 9; `rolled_share` .04; `rolled_up_share` .3 | `under_gain` 1, `under_saturation` .95, `transmit_hue_shift` -.01 |
| Birch | — | both hue shifts 0 |
| Firmiana | — | both hue shifts .01 |
| Hornbeam | `second_leaf_share` 0 (two flat rows) | — |
| Plane | `size` 1, .13 | both hue shifts 0 |

### 4.3 Leaf material: a thin sheet
- Two Principled BSDFs with Thin Wall on and Subsurface Weight 1, mixed half and half at twice their colour: anisotropy -1 reflects (upper
  face, or the paler, matt underside via Backfacing), +1 transmits the translucency map. Light is shared, not added; Principled plus
  Translucent gives more light than came in and reads as milky plastic.
- Light through a leaf is stronger and slightly yellow: backlit leaves are two to three times brighter and lime in photographs. From afar
  that can turn a whole crown yellow; for species with cool green set both hue shifts to 0 or above.

| Parameter | Value |
|---|---|
| `transmit_gain`, on the translucency map | 1.75 |
| `hue_shift`, `transmit_hue_shift` | -.012, -.02 for warm greens; 0 to .01 for cool ones |
| Specular level, upper and underside | .5, .3 |

### 4.4 Rain on leaves
- `wetness` 1: a patchy water coat on upper faces, undersides mostly dry, colour hardly darker: wet leaves mirror the sky and read paler.
- No water beads: they read as too much, and a bumped coat never shows a bead in flat rain light.

| Parameter | Value |
|---|---|
| Coat weight, roughness, IOR | .6 x film, .03, 1.333 |
| Wet gamma on the colour | 1.08 |

### 4.5 Shoots and stalks
- The vendor's thin branches are straight tubes and flat strips. Round shoots are grown along them: bent between their knots, swollen where a
  leaf leaves, set into a collar on the wood that carries them, closed by a bud. Where a new shoot would touch a leaf, the vendor's stays.
- Thin shoots stay as thin as the vendor drew them. On thick-shooted species they are too thin; that is a limit of the model.
- Growing takes minutes and is stored in `derived/grown-twigs-*.npz`; the key covers tree, leaves, cameras and code.

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Leaves read as plastic or milky | Principled and Translucent added; flat cards | thin sheet (§4.3), rebuilt blades (§4.2) |
| Crown reads as flat shelves | vendor cards all face up | §4.2 |
| Crown thins after a collision pass | crossing vendor leaves turned or dropped | only added or rolled leaves give way (§4.2) |
| Crown too yellow from afar | light through the leaves too warm | hue shifts to 0 (§4.3) |
| Leaves nearly black | exposure metered for open ground | expose for the tree (tree-grove.md §4.4) |
| Leaves hover beside the twigs, seen close | stalks were flat cards | `stalks_from_strips` in the record (measured) |
| Loose slivers in the air | an outline takes in part of the next leaf on the map | set that picture to 0, or keep the camera away |

Generic problems that show up here are in troubleshooting.md.
