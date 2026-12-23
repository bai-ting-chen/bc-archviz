# Sources
Use when: looking for an asset or a research source, downloading an asset, or adding a new source.

Where every outside input comes from, one row each. A new source gets a row here and, once used, a
procedure in its topic reference.

## Assets
| Source | Gives | Access | Licence / cost | Who downloads | Procedure |
|---|---|---|---|---|---|
| Quixel Megascans (Fab) | materials (first choice, [texture-selection.md](../materials/texture-selection.md)), 3D models, plants, decals, brushes | plain HTTP, no sign-in (`fab_search.py`, `fab_fetch.py`), RULES AST_04 | free, Fab Standard License (since Nov 2026) | agent, after the user's picks | *Quixel on Fab* below |
| Quixel Megaplants (Fab) | procedural trees: USD geometry with **no textures**, maps only in the Unreal pack (RULES AST_05) | USD: plain HTTP, no sign-in (`fab_search.py`, `fab_fetch.py`); maps: Unreal MCP (`unreal_fab.py`), RULES AST_04 | free, Fab Standard License | agent, after the user's picks | *Quixel on Fab*, *Unreal packs* below |
| Fab Unreal-only listings | assets whose textures or models Fab ships only as an Unreal pack (Megaplants maps, Megascans 3D trees) | Unreal MCP in an open UE 5.9 editor, the user's Fab sign-in (`unreal_fab.py`) | free or owned listings, Fab Standard License | agent, after the user's picks | *Unreal packs* below |
| Poly Haven | materials, HDRIs | public API (`polyhaven_fetch.py`) | CC0 | agent | *Poly Haven* below |
| Maxtree | plant models (single models and volumes) | public Store API to find (`maxtree_search.py`), the user's cloud library to download (MCP `baidu-netdisk`), RULES AST_04 | paid per model or volume; before client or published work, ask the user to confirm the licence | agent, after the user's picks; user when the library lacks it | *Maxtree* below |
| Nonscandinavia | photographed people cutouts (PNG with alpha), varied people | plain download, no sign-in | free; its photographed "Originals" carry an educational, personal and non-commercial notice. For client or published work the user's pick is not clearance: it needs permission from the rights holder and the person shown, or a commercially cleared photograph from another source. Say so with the candidate list | agent, after the user's picks | [people.md](../scene/people.md) |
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

5. Check the maps (RULES AST_05): Fab lists `texturesCount` per format (`/i/listings/<uid>/asset-formats/<code>`
   → `techDetails.threeDModel`). Every Megaplants USD lists 0: its two materials (`Tileable_Material` bark,
   `TwoSided_Material` leaves) are empty shaders. Take its maps from the Unreal pack (*Unreal packs* below).

**Library entry** (RULES AST_04). A signed-out download does not add the listing to the user's Fab
library. The claim below adds every free Quixel listing there; rerun it to pick up listings added
since the last run. It is unofficial (it signs in as the Epic Games Launcher and uses Fab's private
`/p/authenticate`), so run it only when the user asks.
1. Login: `python epic_login.py status`. "No Epic login stored" or a refresh expiry in the past → the
   user runs `python epic_login.py login` in their own terminal. Epic's page shows a JSON reply; they
   paste only its `authorizationCode` into the hidden prompt. The renewable login lands in Windows
   Credential Manager and lasts about a year from each run.
2. `python fab_claim_all.py --dry-run` (signed out) checks the catalog counts.
3. Run `pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/scene/assets/fab-claim-loop.ps1` in a
   Terminal-panel tab, not through a Codex run (the launcher stops what a run leaves behind). It skips
   what is owned or done, claims at about 1,800 listings an hour, reruns after errors, and ends with
   `claimed, already owned, not free, failed` in `~/.bc-archviz/fab-claim/claim-run.log`.
Single listings can also be added by hand in the Epic Games Launcher's Fab tab.

## Unreal packs (RULES AST_04, AST_05)
For a listing whose maps or models Fab ships only in `unreal-engine` format. Needs Unreal Engine 5.9 with
Epic's Unreal MCP running in an open editor ([machine-setup.md](machine-setup.md) › Unreal Engine).
Scripts in `scripts/scene/assets/` (MCP venv python, `ARCHVIZ_PROJECT=<study>`); run them from PowerShell,
because Git Bash rewrites `/Game/...` into a Windows path (or set `MSYS_NO_PATHCONV=1`).
1. Find the listing: `python unreal_fab.py library <words>` (what the user owns) or `search <words>`
   (all of Fab). If it says nobody is signed in, the user signs in once on the page that
   `FabToolset.FabSignIn` opens in their default browser.
2. After the user's pick: `python unreal_fab.py install <listing_id>`. It only starts the download.
   The pack lands in the project's `Content/` when the editor log says "Fab workflow completed".
3. `python unreal_fab.py export-maps /Game/<pack folder> <name> <fab_url>`: every texture as TGA to
   `library/local/<name>/textures/`, the material instances' values (tints, roughness, translucency,
   season colours) to `material-values.json`, and `meta.json`. Build the Blender material from these
   values. Megaplants maps are packed: `_CA` colour plus alpha, `_NT` normal (RG) plus translucency,
   `_C` bark colour, `_NAH` bark normal (RG) plus AO and height; check each channel before wiring.
4. Geometry: the Megaplants USD from *Quixel on Fab* fits the pack's maps, but its branches are reduced, baked
   cards. For a fuller tree export the Unreal assembly: with the Procedural Vegetation Editor export the tree as a
   StaticMesh with Nanite foliage kept, read `NaniteAssemblyData` from the mesh's Nanite settings (parts and their
   placements), export the trunk and each part as FBX and rebuild the placements as instances in Blender. Merging
   every leaf into one mesh instead runs out of memory at 32 GB.
   Judge a tree in Unreal only with the settings in [machine-setup.md](machine-setup.md) › Unreal Engine step 6.
5. Prove the fit: `python uv_texture_fit.py <model> <map.tga> <out.png> [--material TwoSided]` draws the
   UVs in red over the map; leaf outlines must sit on the scanned leaves.

## Maxtree (RULES AST_04)
The shop's public Store API finds the plants over plain HTTP (its own search knows Latin names only). The files come from
the user's cloud library through the MCP `baidu-netdisk` ([machine-setup.md](machine-setup.md) › Stack), one volume per
folder. Volumes run to several GB, so download only what the study needs and keep only what it uses.
1. `python scripts/scene/assets/maxtree_search.py <study>/_wip/maxtree search <words>
   [--category Conifers] [--min-height-cm 300 --max-height-cm 800] [--out <topic>.json]`. The first
   run fetches the catalog (about 2 min; refetched after 7 days). Words match model, Latin and common
   names and categories; heights are per variant.
2. Look each volume up in the library: `file_search {"query": "113"}` finds its folders, then
   `file_search {"query": ".", "folder": <path>}` lists that folder's archives with their sizes. A volume can have two
   folders: prefer the one with separate archives over a single zip that must be downloaded whole. Needed are
   `*_FBX` and `*_Maps`; the Forest Pack, Corona and V-Ray archives are 3ds Max scenes. Some volumes have no FBX archive.
3. `asset_sheet.py <topic>.json <topic>-sheet.png`, then send the candidate list with each id
   (e.g. `V113_Olea_europaea_03`), its volume, height range, link and download size, and say when the library lacks
   the volume or its FBX.
4. After the picks, check that the disk holds the archives and the unpacked plants, then `file_download` the two archives
   with `local` set to `<study>-v113/<archive name>`. Files land in the connector's own `downloads/` (the result gives the
   path). Expect about 5 min per GB.
5. Unpack only the picked plants, straight from the archive, into the study's `library/local/<plant>-v113/`:
   `C:\Windows\System32\tar.exe -tf <archive>` lists it, `-xf <archive> -C <folder> "*Olea_europaea_03*"` extracts the
   FBX, and the same pattern into `maps/` the textures (file names carry the volume number only in some volumes). Use the
   full path: Git Bash's own `tar` cannot read 7z. Proven on 7z; if a rar fails, ask the user before installing an
   unpacker. Write `meta.json`.
6. Import the FBX (`bpy.ops.wm.fbx_import`; units are cm, and the importer sets the object scale to 0.01 itself). It
   carries geometry, UVs and material names but no maps: the vendor says FBX materials are set up by hand. Each variant is
   one object at one level of detail; its polygon count and height must match the catalog row.
7. Maps: `*_normal.jpg` is OpenGL (wire it directly), `*_normal_directx.jpg` is not for Blender; glossiness, opacity and
   normal are Non-Color; albedo and translucency are sRGB. Build the materials as in
   [vegetation.md](../materials/vegetation/vegetation.md) §4.4.
8. Once the counts match and the maps pass RULES AST_05, delete this download's folder in `downloads/`, archives and
   leftovers, and nothing else there: other sessions share it. The cloud copy stays, so a plant dropped by mistake can be
   fetched again.
