"""Get a Fab asset that ships only as an Unreal pack: install it through Unreal MCP, export its maps.

Usage (MCP venv python; env ARCHVIZ_PROJECT=<study>; an Unreal Editor open with Unreal MCP running):
    python unreal_fab.py library <words>            # the user's Fab library (owned listings)
    python unreal_fab.py search <words>             # all of Fab (free listings install without owning)
    python unreal_fab.py install <listing_id>       # first install option of that listing
    python unreal_fab.py export-maps <content_path> <name> <fab_url>
        # e.g. /Game/Megaplant_Library/Tree_Norway_Maple tree_norway_maple_01_ue <fab url>
install only starts the download; the pack appears under the project's Content folder when the editor
finishes (the editor log says "Fab workflow completed"). export-maps writes every texture under
<content_path> as TGA to library/local/<name>/textures/, the material instances' parameters to
material-values.json, and meta.json. Procedure: sources.md › Unreal packs.
"""
import json
import os
import sys

from fab_fetch import LICENSE
from polyhaven_config import PROJECT_ROOT
from unreal_mcp import UnrealMcp

FAB_TOOLSET = "FabToolset.FabToolset"

# Runs in the editor (asynchronous; the value of the last expression is returned as JSON).
EXPORT_SOURCE = r'''
import os
content_path, out_dir = {content_path!r}, {out_dir!r}
library = unreal.EditorAssetLibrary
os.makedirs(out_dir + "/textures", exist_ok=True)
maps, materials = [], {{}}
for path in library.list_assets(content_path, recursive=True):
    await asyncio.sleep(0)  # keep the editor responsive between assets
    asset = library.load_asset(path)
    if isinstance(asset, unreal.Texture2D):
        task = unreal.AssetExportTask()
        task.object, task.automated, task.prompt, task.replace_identical = asset, True, False, True
        task.filename = f"{{out_dir}}/textures/{{asset.get_name()}}.tga"
        maps.append({{"name": asset.get_name(), "exported": unreal.Exporter.run_asset_export_task(task),
                     "srgb": asset.srgb, "compression": str(asset.compression_settings)}})
    elif isinstance(asset, unreal.MaterialInstanceConstant):
        materials[asset.get_name()] = {{
            "parent": asset.parent.get_path_name() if asset.parent else None,
            "scalars": {{str(p.parameter_info.name): p.parameter_value for p in asset.scalar_parameter_values}},
            "vectors": {{str(p.parameter_info.name): [p.parameter_value.r, p.parameter_value.g, p.parameter_value.b, p.parameter_value.a]
                        for p in asset.vector_parameter_values}},
            "textures": {{str(p.parameter_info.name): p.parameter_value.get_name() if p.parameter_value else None
                         for p in asset.texture_parameter_values}}}}
{{"maps": maps, "materials": materials}}
'''


def print_listings(reply):
    """One line per listing: title, seller, id, owned, install options."""
    for listing in reply.get("results", []):
        print(f"{listing['title']} | {listing.get('seller')} | {listing['listingId']} | owned={listing.get('owned')} | "
              f"{listing.get('fabUrl')} | {listing.get('installOptions')}")


def install(unreal, listing_id):
    """Install a listing's first install option, from the library if owned, else from Fab search."""
    for tool in ("SearchFabMyLibrary", "SearchFabListings"):
        reply = unreal.call(FAB_TOOLSET, tool, {"keywords": listing_id, "count": 24})
        listing = next((x for x in reply.get("results", []) if x["listingId"] == listing_id), None)
        if listing and listing.get("installOptions"):
            option = listing["installOptions"][0]
            return unreal.call(FAB_TOOLSET, "InstallFabListing",
                               dict(option, listingId=listing_id, title=listing["title"]))
    raise SystemExit(f"{listing_id}: not found or not installable (owned, or free, listings only)")


def export_maps(unreal, content_path, name, fab_url):
    """Export the pack's textures and material values to library/local/<name>/, with meta.json."""
    out_dir = os.path.join(PROJECT_ROOT, "library", "local", name).replace("\\", "/")
    values = unreal.run_python(EXPORT_SOURCE.format(content_path=content_path, out_dir=out_dir))
    json.dump(values, open(os.path.join(out_dir, "material-values.json"), "w"), indent=1)
    meta = {"source": "Fab Unreal pack via Unreal MCP", "link": fab_url, "unreal_path": content_path,
            "license": LICENSE, "maps": [m["name"] for m in values["maps"] if m["exported"]]}
    json.dump(meta, open(os.path.join(out_dir, "meta.json"), "w"), indent=1)
    for item in values["maps"]:
        print(("exported " if item["exported"] else "NOT EXPORTED ") + item["name"])
    print(f"{len(values['materials'])} material instances -> {out_dir}/material-values.json")


def main(argv):
    unreal = UnrealMcp()
    command, rest = argv[0], argv[1:]
    if command == "library":
        print_listings(unreal.call(FAB_TOOLSET, "SearchFabMyLibrary", {"keywords": " ".join(rest), "count": 24}))
    elif command == "search":
        print_listings(unreal.call(FAB_TOOLSET, "SearchFabListings", {"keywords": " ".join(rest), "count": 24}))
    elif command == "install":
        print(install(unreal, rest[0]))
    elif command == "export-maps":
        export_maps(unreal, *rest)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:] or ["help"])
