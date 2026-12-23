"""Search SketchUp's 3D Warehouse and download a model as GLB, signed out.

Usage (MCP venv python; `fetch` takes env ARCHVIZ_PROJECT=<study> as for polyhaven_fetch.py):
    python sketchup_warehouse.py search <rows.json> <words> [--top 24]
    python sketchup_warehouse.py fetch  <name> <model id>
`search` writes rows for asset_sheet.py: uploads by verified makers first, then by download count. `fetch` saves
<name>.glb and meta.json to <project>/library/local/<name>/. These are the site's own endpoints (undocumented, so
they can change); its SketchUp files need a sign-in, its GLB files do not.
"""
import argparse
import os
import urllib.parse

from study_library import local_folder, write_meta, write_rows
from web_files import download, read_json

SITE_URL = "https://3dwarehouse.sketchup.com"
MODELS_API_URL = SITE_URL + "/warehouse/v1.0/entities"
RECORD_FIELDS = {"showBinaryMetadata": "true", "showAttributes": "true"}
SEARCH_SIZE = 100  # models read per search, before sorting


def model_row(model):
    """One candidate row: who uploaded it, real size, polygon count, preview and GLB link."""
    sketchup = {key: field["value"] for key, field in model.get("attributes", {}).get("skp", {}).items()}
    # the site's "Depth" is the vertical size and its "Height" the horizontal depth
    width_mm, depth_mm, height_mm = (round(sketchup.get(f"model{side}mm", 0)) for side in ("Width", "Height", "Depth"))
    return {
        "id": model["id"], "title": model["title"], "uploader": model["creator"]["displayName"],
        "verified": model["creator"]["isVerified"], "downloads": model["downloads"],
        "size": f"{width_mm} x {depth_mm} x {height_mm} mm", "polygons": sketchup.get("polygons"),
        "link": f"{SITE_URL}/model/{model['id']}",
        "thumb": model["binaries"].get("bot_lt", {}).get("contentUrl"),
        "glb": model["binaries"].get("glb", {}).get("contentUrl"),
    }


def search(words, top):
    """The best rows for the words that have a GLB."""
    query = urllib.parse.urlencode({"q": words, "count": SEARCH_SIZE, "offset": 0, "contentType": "3dw", **RECORD_FIELDS})
    rows = [model_row(model) for model in read_json(f"{MODELS_API_URL}?{query}")["entries"]]
    rows = [row for row in rows if row["glb"]]
    return sorted(rows, key=lambda row: (not row["verified"], -row["downloads"]))[:top]


def fetch(name, model_id):
    """Download one model's GLB and write its meta.json; return the folder."""
    row = model_row(read_json(f"{MODELS_API_URL}/{model_id}?{urllib.parse.urlencode(RECORD_FIELDS)}"))
    folder = local_folder(name)
    download(row["glb"], os.path.join(folder, name + ".glb"))
    meta = {key: value for key, value in row.items() if key not in ("thumb", "glb")}
    write_meta(folder, {**meta, "source": "3D Warehouse"})
    return folder


def main():
    """Command line: search to a rows file, or fetch one model."""
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    search_command = commands.add_parser("search")
    search_command.add_argument("out")
    search_command.add_argument("words")
    search_command.add_argument("--top", type=int, default=24)
    fetch_command = commands.add_parser("fetch")
    fetch_command.add_argument("name")
    fetch_command.add_argument("model_id")
    arguments = parser.parse_args()
    if arguments.command == "fetch":
        print(fetch(arguments.name, arguments.model_id))
        return
    write_rows(arguments.out, search(arguments.words, arguments.top))


if __name__ == "__main__":
    main()
