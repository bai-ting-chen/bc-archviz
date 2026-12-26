# Mask passes: which pixels are which class, rendered beside a picture

Use when: a finished still is to be edited in part only (an AI edit by mask, a grade on one material, a cutout laid behind something), and the
parts are spread over the picture so that nobody can draw their outline. The edit itself: the bc-image-roaster skill, if installed.

`scripts/blender/renderer/mask_passes.py` (in Blender), control `scripts/controls/renderer/mask_passes_check.py`. Every mask is a 16-bit grey PNG
of the render's size, white = the class, as soft at its edges as the picture.

## Which way
| Way | Gives | Use for |
|---|---|---|
| **Material output (AOV)**, `classes` | the material's own weight in each pixel: soft edges, a mix inside a shader (frost in a needle material), a gradual change (untouched to trodden snow) | every class of a surface. The default: render it with every picture |
| **Object coverage (Cryptomatte)**, `objects` | the share of whole objects in each pixel, with what stands in front taken off; the cleanest geometric edge | one mask per thing that is edited whole: a tree with its snow bodies, a person, a building |
| Index passes | — | not used: one index per pixel gives hard, speckled edges, and holes in fog |

Compared once on a snow scene at 2301 x 3200: only the material output caught snow mixed in a shader on far trees (28 % coverage there against 0.1 %)
and the gradual trail; object coverage missed both; index passes missed 7 % of loose crumbs.

## Steps
1. **Decide the classes** by what an edit will treat alike, and name them as the files are to be called (`snow-ground`, `snow-trail`,
   `snow-building`, `snow-trees`; `sum_name="snow-all"`). For each class list its materials with a weight: a number for a material that is the
   class everywhere, or the 0..1 socket that mixes the class in. Where one material holds two classes, give each its share (trodden × cover,
   untrodden × cover): the classes of a pixel then add up to the sum mask exactly.
2. **Whole objects:** a name and the objects that make it up. A tree is its mesh, its roots and the snow bodies built on it, which are objects of
   their own. Groups may share objects: each tree, and all near trees together.
3. **Write the picture first, then** `render_masks(folder, classes, objects, sum_name, hidden)`. It adds the outputs, renders the active view layer
   once and takes them out again, so the picture is never rendered with them in its shaders.
4. **`hidden`: every fog or other volume.** A mask rendered through fog fades with distance: 40 % on a distant roof whose snow was whole.
5. **Look at each mask by itself and over the picture** before it is used: white where the class is, black on sky, glass, people and wood.

| Parameter | Start |
|---|---|
| `samples` | 32 at full size, 16 at half: edges as soft as the picture's; coverage still moved by 0.7 % between 64 and 128 |
| `device` | `"CPU"`. After a full-size picture the GPU still holds the compositor's buffers: masks on the GPU peaked at 7.7 GB on an 8 GB card beside a picture that needed 6.2 GB |
| Masks beside the picture | a folder named as the picture, in the same place |

## What a mask counts
- **A class counts on the first surface a camera ray meets that is at least half opaque** (checked by the control; `render_masks` sets the view
  layer's alpha threshold to 0.5 for its render). A leaf card's holes let the ray through, so cut-out foliage works. For a class that lies on
  cut-out cards, multiply its weight by the card's opacity, or soft texels count whole. Object coverage is weighted by opacity by Cycles itself.
- **Not through glass and not in reflections** (seen in one study, not in the control): snow seen through a pane was black in every mask.
- **Displacement and loose pieces were followed** there, as far as it was counted: of the 2,296 pixels that loose crumbs covered by more than 65 %,
  none was missed. Thinner crumb edges were not counted.
- **Not beyond the outline.** A mask cannot allow new snow outside the old one. An edit that redraws an object's rim needs room: the roaster skill
  cuts a redrawn object against the sky by its own drawing, not by this mask.

## Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Masks pale in the distance | fog in the mask render | `hidden` (step 4) |
| A whole object missing from its mask | objects built on it were left out | step 2. About one object name in 128 has a number that Cycles writes with one bit flipped; `bark_mask.pixel_code` covers it, and the control fails if a Blender upgrade changes that |
| Far trees black in an object mask | their snow is a mix in the shader, not an object | a class (step 1) |
| A dark rim when the mask is multiplied onto the picture | edge pixels are a mix | use the mask as a share when laying in, not as a cut |
| Out of GPU memory | masks after a large picture on the GPU | `device="CPU"` |
| A picture rendered again for its masks differs in single pixels at foliage edges | not found. One study saw up to 86 of 255 between two renders in one session and up to 92 (0.3 on average) between two builds, both with no output installed; whether an installed output adds to that is unproved | first render twice without outputs to know the scene's own difference; lay the masks over the first picture and judge the fit there; do not replace the picture |
