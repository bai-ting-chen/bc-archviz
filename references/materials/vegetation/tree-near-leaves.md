# Near leaves with thickness

## 1. Overview
Leaves of a vendor tree within about 10 m of the camera that look like plastic films: modelled shape and signs of thickness, tried on one branch in
seconds and laid into the finished render.

**Use when:** a check of the finished picture at full zoom shows single leaves, and they look flat. Leaves farther away, and how every leaf is
built and shaded: `tree-leaves.md`.

## 2. Layers and node-editor diagram
```
                         NEAR LEAVES — LAYER DIAGRAM
 ┌─────────────────────────────────────────────────────────────────────────┐
 │ SPECIFIC (§4), recipe group            GENERIC (own reference)          │
 │ 4.1 Prepared pictures  → veins, fields Leaf sheet → tree-leaves.md §4.3 │
 │ 4.2 "detail"           → colour, gloss                                  │
 │ 4.3 "material"         → light, bump                                    │
 │ 4.4 "shape"            → geometry                                       │
 └─────────────────────────────────────────────────────────────────────────┘
   planted blade ─► exchanged for a modelled leaf (4.4) ─► normal map x relief (4.2) ─► bump of the fields (4.3) ─► Normal
   strong veins, margins (4.2) ─► differences, veins and rim (4.3) ─► Base Color of both sheets;   gloss (4.2) ─► Roughness
```
```
                         NEAR LEAVES — PROCEDURE DIAGRAM
 ┌─────────────────────────────────────────────────────────────────────────┐
 │ 1 prepare ─► 2 take a branch ─► 3 try recipes ─► 4 render the places    │
 │ ─► 5 lay in ─► 6 grade and check          (steps: §4.5)                 │
 └─────────────────────────────────────────────────────────────────────────┘
   1 gives pictures and flat leaves; 2 a small scene; 3 the recipe; 4 linear crops; 5 the linear picture; 6 the final
```
- Each group of the recipe can be left out by itself (`null`), as a control or for speed.
- A leaf blade is .2 to .4 mm thick, less than a pixel from 2 m on. Thickness is seen by its signs, not by itself.
- The modelled leaves are few meshes, used many times: the memory holds the store, not the leaves.

## 3. Code
`$T` is `scripts/blender/materials/vegetation/tree/`.

| File | Holds |
|---|---|
| `$T/prepare/leaf_pictures.py`, `$T/prepare/leaf_thickness.py` | step 1, without Blender |
| `$T/trial/take_branch.py`, `$T/trial/try_branch.py` | steps 2 and 3 |
| `$T/near_leaves/near_leaves.py` | `give()`: a recipe on one planted leaf object; `seen_near()`: which leaves the camera sees from near |
| `$T/near_leaves/near_leaf_recipe.json` | the recipe; a trial gives only what differs, `recipe_with()` |
| `$T/near_leaves/leaf_detail.py`, `thickness_look.py`, `modelled_leaves.py` | the three groups of the recipe |
| `$T/near_leaves/near_places.py`, `lay_in_leaves.py` | steps 4 and 5 |

Works on full and light trees, built or stored. In a scene that is not rendered yet, `give()` before the render is enough; steps 4 and 5 save
rendering a finished picture again.
Controls: a recipe with all three groups `null` must render as the planted leaves do; `scripts/controls/vegetation/near_leaves_check.py` for step 5, without Blender.

## 4. Instructions and parameters, per layer

### 4.1 Prepared pictures
- What photographs of near leaves show: a thin pale rim on nearly every leaf, about a hundredth of its length wide, the strongest sign; a pale fine
  midrib and faint side veins, no dark grooves; large steps in lightness from leaf to leaf; gentle waves and lobes at slightly different angles, no strong curls.
- The veins are read from the translucency map, as long dark lines: veins are thick, so they are dark there on every species. In the albedo they are
  light on oak and dark on linden, and pale spots pass for veins.
- Every size is measured against the length of a leaf. One vendor draws a leaf over half its map, another over a fifth.
- Only pictures with a weight in the record (`leaf-shape.pictures`) are used. The map may hold rulers, twigs and eaten leaves too.

### 4.2 Detail
- Veins twice as strong in the albedo. In the translucency they stay as they are, for `veins` (§4.3) darkens them there; both together make grooves. Where
  the vendor's two pictures disagree, the pattern of the albedo goes into the translucency, or light and dark veins cancel each other in a leaf lit from both sides.
- Vendors make normal maps flat or steep, the steepest nearly three times the flattest of four species. `relief` is therefore a slope to reach, not a factor.
- Every leaf draws its own yellower margin and gloss. It does not change the strength of colour from leaf to leaf: that takes leaves off their own hue.

| `detail` | Value |
|---|---|
| `relief`, mean slope the normal map is brought to | .45 |
| `yellower_margins`, at most | 1.06 |
| `gloss_differs`, spread of the roughness | .4 |

### 4.3 Material
- Alone, without modelled leaves, it gives most of the look: fields bulge, veins sink in, halves arch. The outline stays, so masks and edits
  made for the old picture still fit. Above 1.8 times all signs it looks stamped.
- An even rim looks drawn, so it comes and goes. `between_leaves` helps most after the rim.

| `material` | Value |
|---|---|
| `veins`, how much light they take | .6 |
| `bulge` of the fields; its height goes with the length of the leaf | 2.5 |
| `rim`, lightness | 2.6; 5 looks drawn |
| `light_through` | 1.4 |
| `between_leaves`, in the light that passes; half of it in reflected light | .55 |
| `patches`, soft ones inside a leaf | .2 |
| `arch`, only on leaves that are not modelled | 1 |

### 4.4 Shape
- Each planted leaf within 10 m that the camera sees is exchanged for the stored one with the same picture and the nearest fold and bend. The store
  holds hanging edges too, as on linden. Rolled leaves stay planted; they keep the material.
- No picture cuts the outline any more, and haze on the material stays: it renders a little faster than the planted leaves. Holes in eaten leaves close; set such pictures to 0 in the record.
- Leaves shift a little against masks made before.
- Proven from 8 m on lobed leaves. Nearer than about 2 m, on leaves with a smooth outline, the bends look slightly crumpled: try `wave` and `arch` lower there.

| `shape` | Value |
|---|---|
| `arch`, `wave`, `bulge`, `rim_thickness` | 1.6; above 2 single leaves curl too much |
| `sag` of the midrib, against the planted leaf | 1 |

**What does not help:** more curl, arch, waves or sag; darker veins, which read as stamped grooves; sheen on the underside; a thicker rim without a paler one.

### 4.5 Order of work
1. **Prepare the variant that is planted,** not another one: stalks begin at other points in each.
   ```
   uv run --no-project --with numpy --with pillow --with scipy python $T/prepare/leaf_pictures.py library/local/<tree> variant-03
   uv run --no-project --with numpy --with pillow --with scipy --with opencv-python python $T/prepare/leaf_thickness.py library/local/<tree> variant-03
   ```
   **Check:** open `derived/variant-03-near-leaves/*_thickness.png`: red lies on the veins of the leaf, not on spots.
2. **Take a branch** where the leaves look worst: `take_branch.take()` in the script of the scene, or the script on a saved scene (its docstring has
   both). The light round the branch comes along as a panorama. **Check:** the recipe `plain` of step 3 against the same crop of the finished picture.
3. **Try recipes** on it with `try_branch.py`, plain always among them, one change at a time, then mixes. Take a second branch before you decide.
   **Check:** at full zoom, beside photographs of the species (RULES VAL_02).
4. **Render the places:** `near_places.render()` in the scene as it was rendered, camera and resolution the same, for all near trees. A small aperture
   (f/16) keeps the leaves sharp. Displacement of bark costs most of the time and is not laid in: turn it off. **Check:** `NEAR PLACES` lists boxes round all near leaves.
5. **Lay in,** on linear pictures, before any grade:
   ```
   uv run --no-project --with numpy --with scipy --with opencv-python --with openexr python $T/near_leaves/lay_in_leaves.py <picture.exr> <places> <result.exr>
   ```
   Only the lightness of the leaves is matched, by medians of near and of far ones; what stands behind and beside them stays as rendered, and nothing is
   mixed where a leaf moved. **Check:** beside the leaves the result differs from the picture by a few hundredths of a stop in the middle; more means that
   camera, light or exposure is not the same.
6. **Grade and check** at full zoom: rims, borders of the places, and colour. An edit of the bark is laid in after the leaves, behind `<result>-share.png`.

**Colour.** Near leaves keep their own hue.
- Never match their colour to the old leaves: matched, they come out too yellow and all alike.
- A grade that pulls all greens to one hue is held back on them, to about a third, by the mask `<result>-share.png`.

**Times,** 8 GB card:

| Step | Time |
|---|---|
| Prepare one variant | 20 seconds |
| Take a branch | 4 minutes in the trial scene, 14 in a wood; once |
| One recipe on a branch, 700 x 500 px, 512 samples | 10 to 25 seconds, with the number of leaves |
| Two places in a wood at 4800 px, 768 samples | 34 minutes, against hours for the whole picture |

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| `holds no …: run prepare/…` | the variant is not prepared | step 1 (§4.5) |
| `should have one mix that cuts by opacity` | the leaf material is not the one of `leaf_material.py`, or was given a second transparent shader | use the tree's own material |
| `do not lie on the pictures` | another variant was prepared than the one planted | step 1 with the planted one |
| Fields bulge round spots; side veins missing | veins read wrongly from the map | look at the thickness picture (§4.1); set that leaf's weight to 0 |
| Leaves still like film | rim missing or too faint, all leaves equally light | `rim`, `between_leaves` (§4.3) |
| Leaves look stamped, wrinkled or drawn | `veins`, `bulge`, `relief` or `rim` too strong; an even rim | §4.2, §4.3 |
| Single leaves curl like chips | `shape` above 2 | §4.4 |
| Near leaves too yellow and all alike | colour matched to the old picture, or a grade that pulls all greens to one | Colour (§4.5) |
| Laid-in leaves too light or too dark | the picture was graded, or is not in linear light | step 5 with the picture as rendered |
| Sky shines through a leaf at the border of a place | old and new mixed where a leaf moved | `lay_in_leaves.py` mixes nothing there; no other mask over the border |
| A straight edge at the border of a place | leaves farther back go on outside it | they run out slowly from 9 m on; choose `near_m` larger |
| Bark or masks laid in later do not fit | modelled leaves moved the outlines | lay leaves in first, use `<result>-share.png`; or `"shape": null` |

Generic problems that show up here are in troubleshooting.md.
