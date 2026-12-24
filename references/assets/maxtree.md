# Maxtree
Use when: a plant comes from Maxtree. Shared steps: index.md › From search to file. Next, making the tree read as real:
`references/materials/vegetation/trees.md`.

The shop's public Store API finds the plants over plain HTTP (its own search knows Latin names only). The files come from
the user's cloud library through the MCP `baidu-netdisk` ([machine-setup.md](../workflow/machine-setup.md) › Stack), one volume per
folder. Volumes run to several GB, so download only what the study needs and keep only what it uses.
1. `python scripts/assets/maxtree_search.py <study>/_wip/maxtree search <words>
   [--category Conifers] [--min-height-cm 300 --max-height-cm 800] --out <rows>`. The first
   run fetches the catalog (about 2 min; refetched after 7 days). Words match model, Latin and common
   names and categories; heights are per variant.
2. Look each volume up in the library: `file_search {"query": "113"}` finds its folders, then
   `file_search {"query": ".", "folder": <path>}` lists that folder's archives with their sizes. A volume can have two
   folders: prefer the one with separate archives over a single zip that must be downloaded whole. Needed are
   `*_FBX` and `*_Maps`; the Forest Pack, Corona and V-Ray archives are 3ds Max scenes. Some volumes have no FBX archive.
3. Make the sheet and propose the plants whose volume has both archives, each with its id (`V113_Olea_europaea_03`),
   volume, height range, link and download size. The others are not available (index.md › Tiers).
4. After the picks, check that the disk holds the archives and the unpacked plants, then `file_download` the two archives
   with `local` set to `<study>-v113/<archive name>`. Files land in the connector's own `downloads/` (the result gives the
   path). Expect about 5 min per GB.
5. Unpack only the picked plants, straight from the archive, into the study's `library/local/<plant>-v113/`:
   `C:\Windows\System32\tar.exe -tf <archive>` lists it, `-xf <archive> -C <folder> "*Olea_europaea_03*"` extracts the
   FBX, and the same pattern into `maps/` the textures (file names carry the volume number only in some volumes). Use the
   full path: Git Bash's own `tar` cannot read 7z. Proven on 7z; if a rar fails, ask the user before installing an
   unpacker. Write `meta.json`.
6. Import the FBX (`bpy.ops.wm.fbx_import`). Most volumes are drawn in centimetres, some in inches: the importer turns the
   file's unit into the object's scale (0.01 or 0.0254), so read sizes with that scale. It
   carries geometry, UVs and material names but no maps: the vendor says FBX materials are set up by hand. Each variant is
   one object at one level of detail; its polygon count and height must match the catalog row.
7. Maps, for every part: `_albedo`, `_normal`, `_glossiness`; for leaves also `_opacity` and `_translucency`. `*_normal.jpg` is OpenGL (wire it directly), `*_normal_directx.jpg` is not for Blender; glossiness, opacity and
   normal are Non-Color; albedo and translucency are sRGB.
8. Once the counts match and the maps pass RULES AST_05, delete this download's folder in `downloads/`, archives and
   leftovers, and nothing else there: other sessions share it. The cloud copy stays, so a plant dropped by mistake can be
   fetched again.
