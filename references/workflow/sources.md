# Sources
Use when: looking for an asset or a research source, downloading an asset, or adding a new source.

Where every outside input comes from, one row each. A new source gets a row here and, once used, a
procedure in its topic reference.

## Assets
| Source | Gives | Access | Licence / cost | Who downloads | Procedure |
|---|---|---|---|---|---|
| Quixel Megascans (Fab) | materials (first choice, [texture-selection.md](../materials/texture-selection.md)), 3D models, plants, decals, brushes | plain HTTP, no sign-in (`fab_search.py`, `fab_fetch.py`), RULES AST_04 | free, Fab Standard License (since Nov 2026) | agent, after the user's picks | *Quixel on Fab* below |
| Quixel Megaplants (Fab) | procedural trees; Blender only via USD | plain HTTP, no sign-in (`fab_search.py`, `fab_fetch.py`), RULES AST_04 | free, Fab Standard License | agent, after the user's picks | *Quixel on Fab* below |
| Poly Haven | materials, HDRIs | public API (`polyhaven_fetch.py`) | CC0 | agent | *Poly Haven* below |
| Maxtree | plant models (single models and volumes) | public Store API (`maxtree_search.py`), RULES AST_04 | paid per model or volume | user | *Maxtree* below |
| 3ds Max files | models from the user's own libraries | local files | per file | user | [max-import.md](../scene/max-import.md) |
| IES files | measured light distributions | manufacturer sites | per manufacturer | user or agent | [ies-profiles.md](../scene/lighting/ies-profiles.md) |

Candidate lists: RULES AST_04. "Agent" is whoever builds in the current work mode ([study-stages.md](study-stages.md)).

## Research
| Source | Gives | Access | Procedure |
|---|---|---|---|
| Render Reference Library | tagged reference images for look decisions | per-machine folder | [reference-library.md](../research/reference-library.md) |
| Blender manual and API docs | Blender facts | Blender MCP doc search | [machine-setup.md](machine-setup.md) › MCP tools |
| GitHub | real API usage, known bugs, workarounds | `gh search code/repos/issues` | [research-loop.md](../research/research-loop.md) |
| Papers (arXiv and others), measured data | physics, numbers, methods | web search | [research-loop.md](../research/research-loop.md) |
| Forums | workflows, fixes | web search | [research-loop.md](../research/research-loop.md) |
| YouTube | technique walkthroughs | `learning_from_video.py` (captions first) | [learning-from-video.md](../research/learning-from-video.md) |

When to stop for the user: RULES GAT_01.

## Where assets go (RULES AST_01)
Each study owns its assets, so it moves, archives or hands over self-contained: HDRIs, textures,
edited HDRIs, generated maps and their `meta.json` live in the study's own `library/`, downloaded
again even when another study has the same file. Never repoint a study at another study's or a
shared copy.
- Host scripts take `ARCHVIZ_PROJECT=<study>`; Blender takes `archviz.set_project(<study>)`. Run from
  inside a study, both find it without the setting. A shared `library/` above is read only by studies
  listed in its `legacy_studies.txt`; `polyhaven_fetch` prints a NOTE when it downloads anywhere
  but a study.
- Anything not from Poly Haven goes in `library/local/<name>/` with a `meta.json` stating the
  source (IES files, Quixel, Maxtree, edited HDRIs, baked maps and the script that made them).
  Ask before using any asset. Choosing a texture: [texture-selection.md](../materials/texture-selection.md).

## Poly Haven
`polyhaven_fetch.py search textures <cat>`, `tex <id> --resolution 2k`, `hdri <id> --resolution 4k`;
maps diff, arm, nor_gl, disp; `meta.json` has `dimensions_mm`. `search` matches categories only: for
names and tags, query `api.polyhaven.com/assets?t=textures|hdris` and judge a thumbnail contact sheet.
HTTP 520–525 is Cloudflare: retry the same call. Credit "Powered by Poly Haven" if the live API is
used in published work.

## Quixel on Fab (RULES AST_04)
Two sellers: `Quixel Megascans` (Blender takes the texture-set zip, FBX or glTF) and
`Quixel Megaplants` (only listings with `usd` import into Blender). Both are free. Fab's website
endpoints answer plain HTTP and give free listings' download links without sign-in, so no browser
is used. They are undocumented: if they stop answering, ask the user before falling back to a browser.
Scripts in `scripts/scene/assets/` (MCP venv python); options are in each file's docstring.
1. `python fab_search.py <study>/_wip/fab/<topic>.json --query <words> [--type material]
   [--category <slug>] [--seller "Quixel Megaplants"] [--max-results 48]`. Each row holds the
   Megascans id, title, category, tags, formats, scan size, texel density, maps, plant species, Fab
   link, thumbnail, download file and size. Category slugs come from a row's `category` path (`a/b` → `a--b`).
2. `python asset_sheet.py <topic>.json <topic>-sheet.png` and judge the sheet.
3. Send the fits as the candidate list (RULES AST_04) with each Fab link, download file and size
   (`file`, `size_mb`; the row names the largest file, so name a smaller one when 2K is enough:
   `_8k` → `_2k`). Megaplants have no id: give the USD file name and check it names the listed species.
4. After the user's picks, save the picked rows with `file` set to `<study>/_wip/fab/<topic>-picks.json`
   and run `python fab_fetch.py <topic>-picks.json` (`ARCHVIZ_PROJECT=<study>`). It checks each
   listing is free at the professional licence, gets a fresh signed link, saves the pick to
   `library/local/<id>/`, checks the size, unzips, writes `meta.json` (row, licence, source) and
   deletes the zip. Check the map names carry the id.

**Library entry.** A signed-out download does not add the listing to the user's Fab library. The user
adds listings there, if they want the entry, in the Epic Games Launcher's Fab tab, which stays
signed in. Never ask for their password or sign-in codes.

## Maxtree (RULES AST_04)
Plant models read over plain HTTP from the shop's public Store API; its own search knows Latin names only.
1. `python scripts/scene/assets/maxtree_search.py <study>/_wip/maxtree search <words>
   [--category Conifers] [--min-height-cm 300 --max-height-cm 800] [--out <topic>.json]`. The first
   run fetches the catalog (about 2 min; refetched after 7 days). Words match model, Latin and common
   names and categories; heights are per variant.
2. `asset_sheet.py <topic>.json <topic>-sheet.png`, then send the candidate list with each id
   (e.g. `V113_Olea_europaea_03`), its volume (the user may own the whole volume), height range and link.
3. The user downloads the chosen models into the study's `library/local/`; check the file names
   against the ids.
