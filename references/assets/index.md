# Assets
Use when: looking for an asset, downloading one, or adding a new source.

Choose the source here, then read only its page. Getting an asset is described in this folder; using it in a scene, in
its topic reference.

## Tiers
Which source to search for a need, in order (RULES AST_04).

| Need | Tier 1 | Tier 2 | Tier 3 |
|---|---|---|---|
| Vegetation | [Maxtree](maxtree.md) | [Quixel](quixel-fab.md) Megascans small plants; Quixel trees (Megaplants, Megascans) for **far views only** | [Poly Haven](poly-haven.md) models (grass, small plants) |
| Materials | [Quixel Megascans](quixel-fab.md) | [Poly Haven](poly-haven.md) | |
| Wear masks, decals | [Quixel Megascans](quixel-fab.md) | procedural patterns ([wear.md](../effects/wear/wear.md)) | |
| Furniture, lamps, props | [makers' and retailers' sites](maker-sites.md), all equal | [3D Warehouse](sketchup-warehouse.md) | [Quixel Megascans](quixel-fab.md) 3D models, then [Poly Haven](poly-haven.md) models |
| HDRIs | [Poly Haven](poly-haven.md) | | |
| Light fixtures (IES) | the manufacturer's site ([ies-profiles.md](../scene/lighting/ies-profiles.md) §4 step 1) | luminaires.dialux.com, ieslibrary.com | |
| People | [Cutoutpeople, Skalgubbar, xoio, Afrikut, Nonscandinavia](people-cutouts.md), all equal | | |

A 3ds Max file the user supplies: [max-import.md](../scene/max-import.md).

- **Suitable:** the right thing (species, material, type), enough detail at its size in the frame, and usable maps
  (RULES AST_05). A merely better-looking entry in a lower tier is no reason to go down.
- **Far view:** single leaves and branches do not read in a crop at the final resolution. A nearer tree has Maxtree only.
- **Right but not available** (a Maxtree plant the user's library lacks, or without its FBX or Maps archive): name it
  beside the candidate list, so the user can buy or supply it. Go down a tier only for a far view or a small plant; for
  a nearer tree, ask.
- **Nothing suitable in any tier:** tell the user what was searched and ask; do not settle for a poor fit.

## From search to file
Run from the skill root with the MCP venv python and `ARCHVIZ_PROJECT=<study>` set. `<rows>`, `<sheet>` and `<picks>` are
full paths: `<study>/_wip/assets/<topic>.json`, `<topic>.png` and `<topic>-picks.json`.
1. **Search** with the source page's command; it writes `<rows>`.
2. **Look:** `python scripts/assets/asset_sheet.py <rows> <sheet>`. It counts the rows that have no thumbnail.
3. **Propose** the fits (RULES AST_04), one row each. Size is the real size, the pixel height for people, the resolution
   for HDRIs. Under the table: which tiers were passed over, how many entries were seen and why none is suitable.

   | Pick | Source | Id | Asset | Size | Download | Why it fits |
   |---|---|---|---|---|---|---|
   | 1 | Quixel | `pjefk0` | Smooth Concrete | 1 × 1 m | `smooth_concrete_pjefk0_4k.zip`, 36 MB | pale, even, no tie holes |
4. **Fetch** the user's picks with the source page's command. Where it takes `<picks>`, that file is a JSON list of the
   picked rows, copied whole from `<rows>`.

## Where assets go (RULES AST_01)
Each study's own `library/`: `library/polyhaven/` for Poly Haven, `library/local/<name>/` for everything else, each asset
with a `meta.json` stating its source (for edited or baked maps, also the script that made them). Another study's copy is
never reused. Blender finds the study with `archviz.set_project(<study>)`. A shared `library/` above is read only by the
studies listed in its `legacy_studies.txt`.

## Adding a source
Give it a tier, a page in this folder and, when it can be searched, a script in `scripts/assets/` whose rows hold `id`,
`title`, `size` and `thumb`; add its thumbnail host to `THUMB_HOSTS` in `asset_sheet.py`.
