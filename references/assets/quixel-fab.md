# Quixel and Unreal packs on Fab
Use when: an asset comes from Quixel Megascans, Megaplants or another Fab listing. Shared steps: index.md › From search to
file. Next: `references/materials/texture-selection.md` for a material, `references/materials/vegetation/vegetation.md`
§4.4 for a tree.

## Quixel on Fab
Two sellers, both free: `Quixel Megascans` and `Quixel Megaplants`. Fab's website endpoints answer plain HTTP without
sign-in, so no browser is used. They are undocumented: if they stop answering, ask the user before falling back to one.
1. **Search:** `python scripts/assets/fab_search.py <rows> --query <words> [--type material] [--category <slug>]
   [--seller "Quixel Megaplants"] [--max-results 48]`. Category slugs come from a row's `category` path (`a/b` → `a--b`).
   `file` is the largest download: to take a smaller one, edit it in the pick (`_8k` → `_2k`; wear masks need `_4k`).
2. **Check the row's `format`.** Empty: the listing ships only as an Unreal pack, so go to *Unreal packs*. `usd`
   (Megaplants): geometry without maps, so take both this file and the same listing's Unreal pack. Megaplants have no id:
   give the USD file name and check it names the listed species.
3. **Fetch:** `python scripts/assets/fab_fetch.py <picks>`. It unzips into `library/local/<id>/`. Check that the map names
   carry the id, and count a model's maps against Fab's own (`/i/listings/<uid>/asset-formats/<code>`, `texturesCount`).

**Library entry** (RULES AST_04). A signed-out download does not add the listing to the user's Fab
library. The claim below adds every free Quixel listing there; rerun it to pick up listings added
since the last run. It is unofficial (it signs in as the Epic Games Launcher and uses Fab's private
`/p/authenticate`), so run it only when the user asks.
1. Login: `python scripts/assets/epic_login.py status`. "No Epic login stored" or a refresh expiry in the past → the
   user runs `python scripts/assets/epic_login.py login` in their own terminal. Epic's page shows a JSON reply; they
   paste only its `authorizationCode` into the hidden prompt. The renewable login lands in Windows
   Credential Manager and lasts about a year from each run.
2. `python scripts/assets/fab_claim_all.py --dry-run` (signed out) checks the catalog counts.
3. Run `pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/assets/fab-claim-loop.ps1` in a
   Terminal-panel tab, not through a Codex run (the launcher stops what a run leaves behind). It skips
   what is owned or done, claims at about 1,800 listings an hour, reruns after errors, and ends with
   `claimed, already owned, not free, failed` in `~/.bc-archviz/fab-claim/claim-run.log`.
Single listings can also be added by hand in the Epic Games Launcher's Fab tab.

## Unreal packs (RULES AST_05)
For a listing whose maps or models Fab ships only in `unreal-engine` format. Every Megaplants tree is one: its USD has two
empty shaders, `Tileable_Material` (bark) and `TwoSided_Material` (leaves). Needs Unreal Engine 5.9 with
Epic's Unreal MCP running in an open editor ([machine-setup.md](../workflow/machine-setup.md) › Unreal Engine).
Run the scripts from PowerShell, because Git Bash rewrites `/Game/...` into a Windows path (or set `MSYS_NO_PATHCONV=1`).
1. Find the listing: `python scripts/assets/unreal_fab.py library <words>` (what the user owns) or `search <words>`
   (all of Fab). If it says nobody is signed in, the user signs in once on the page that
   `FabToolset.FabSignIn` opens in their default browser.
2. After the user's pick: `python scripts/assets/unreal_fab.py install <listing_id>`. It only starts the download.
   The pack lands in the project's `Content/` when the editor log says "Fab workflow completed".
3. `python scripts/assets/unreal_fab.py export-maps /Game/<pack folder> <name>-ue <fab_url>`: every texture as TGA to
   `library/local/<name>-ue/textures/`, the material instances' values (tints, roughness, translucency,
   season colours) to `material-values.json`, and `meta.json`. Build the Blender material from these
   values. Megaplants maps are packed: `_CA` colour plus alpha, `_NT` normal (RG) plus translucency,
   `_C` bark colour, `_NAH` bark normal (RG) plus AO and height; check each channel before wiring.
4. Geometry: the Megaplants USD from *Quixel on Fab* fits the pack's maps, but its branches are reduced, baked
   cards. For a fuller tree export the Unreal assembly: with the Procedural Vegetation Editor export the tree as a
   StaticMesh with Nanite foliage kept, read `NaniteAssemblyData` from the mesh's Nanite settings (parts and their
   placements), export the trunk and each part as FBX and rebuild the placements as instances in Blender. Merging
   every leaf into one mesh instead runs out of memory at 32 GB.
   Judge a tree in Unreal only with the settings in [machine-setup.md](../workflow/machine-setup.md) › Unreal Engine step 6.
5. Prove the fit: `python scripts/assets/uv_texture_fit.py <model> <map.tga> <out.png> [--material TwoSided]` draws the
   UVs in red over the map; leaf outlines must sit on the scanned leaves.
