"""Acquire one Poly Haven model as a .blend with the texture files it links to."""
import os
from polyhaven_config import API_BASE_URL, LIBRARY_DIR
from polyhaven_metadata import write_polyhaven_meta
from web_files import download, read_json


def fetch_model(asset_id, resolution):
    """Download the model's .blend and its textures, keeping their relative paths."""
    blend = read_json(f"{API_BASE_URL}/files/{asset_id}")["blend"][resolution]["blend"]
    folder = os.path.join(LIBRARY_DIR, "models", asset_id)
    blend_name = f"{asset_id}_{resolution}.blend"
    download(blend["url"], os.path.join(folder, blend_name), blend.get("md5"))
    for relative_path, entry in blend["include"].items():
        download(entry["url"], os.path.join(folder, relative_path), entry.get("md5"))
    write_polyhaven_meta(folder, asset_id, {"resolution": resolution, "file": blend_name})
    print(f"model {asset_id} {resolution}: {blend_name} + {len(blend['include'])} textures")
