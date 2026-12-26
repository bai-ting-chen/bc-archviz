# Makers' and retailers' sites
Use when: a piece of furniture, a lamp or a prop is needed. Shared steps: index.md › From search to file.

Every maker is tier 1 with equal weight: choose by the piece, not by how easy the download is. A named designer piece
comes from its own maker. One that is not listed here (street furniture, bins, bollards) counts too: find its site by web
search, and add it below once step 2 works.

| Access | Makers |
|---|---|
| script | Flos (`professional.flos.com`, the product page, not the family page), Louis Poulsen, Knoll, Herman Miller (lounge and office chairs, Aeron included; start from `hermanmiller.com/resources/3d-models-and-planning-tools/product-models/`; some links are dead, so on a 404 take the other format), Carl Hansen & Søn, Fredericia, Artek, ClassiCon (`/en/2d-3d-data.html`), Tecta (`/en/downloads-en/`), Blu Dot, Walter Knoll, Lammhults; lamps: Foscarini, Vibia (one 5.6 GB library, `/en/int/downloads`) |
| the maker's own uploads on 3D Warehouse ([sketchup-warehouse.md](sketchup-warehouse.md)) | office furniture: Steelcase (the `%ID%` files its pages list are templates, not files), Haworth, Humanscale, Teknion (mostly whole rooms), Knoll's Generation chair |
| user clicks once | Fritz Hansen: search `downloads.fritzhansen.com/assetbank-fritzhansen/action/search?newSearch=true&quickSearch=true&keywords=<model>%203D`; titles name the format (`OBJ - PK22`). Send the user the item link (`viewAsset?id=<ID>`); its download asks them to accept terms |
| user signs in or opens the page | Vitra (bot check), UniFor (registration), Muuto, Vipp, Marset, Astep (sign-up), HAY and Audo (online showroom), Gubi and USM (BIMobject) |
| not tested further | Finn Juhl (the office firewall blocks it), Cassina, Plank, Arper, Santa & Cole, Montana, String, Nikari, Zanotta, De Padova, &Tradition, Wilkhahn (`/en/service/mediacenter-cad-files/`), Interstuhl, Okamura, Sedus; retailers: Design Within Reach, Finnish Design Shop (bot check) |

1. **Find** the product page: web search `<maker> <piece>`, or the site's own list.
2. **List** its 3D files: `python scripts/assets/maker_sites.py list <page>`. With "no 3D file links":
   - the page offers a file behind a login or a click: give the user the link;
   - the page offers none: go on to the next maker, then to the next tier. A piece the user named: tell them first.
3. **Fetch** after the user's picks: `python scripts/assets/maker_sites.py fetch <maker>-<piece> <page> "<file>"`. Take the
   first format there is: FBX or OBJ (straight into Blender); 3DM, SKP, DWG, 3DS or STEP (open in Rhino, save as 3DM, then
   `references/scene/pipeline.md`); MAX ([max-import.md](../scene/max-import.md)).
4. **Check** the size against the maker's stated dimensions; files come in mm, cm, inches or metres.
5. **Materials** (RULES AST_05). The Rhino import drops every material: before it, note which part has which of the
   maker's maps, and give them back in Blender. Parts without maps get scanned materials.
