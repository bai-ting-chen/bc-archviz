"""Write the source and physical metadata for one downloaded Poly Haven asset."""
from polyhaven_config import API_BASE_URL
from study_library import write_meta
from web_files import read_json


def write_polyhaven_meta(folder, asset_id, extra):
    """Write meta.json from the asset's Poly Haven record plus the fetch's own facts."""
    info = read_json(f"{API_BASE_URL}/info/{asset_id}")
    meta = {
        "id": asset_id, "name": info.get("name"), "categories": info.get("categories"),
        "tags": info.get("tags"), "authors": info.get("authors"), "license": "CC0",
        "source": f"https://polyhaven.com/a/{asset_id}", **extra,
    }
    if "dimensions" in info:  # textures: real-world size in mm, used for UV scale
        meta["dimensions_mm"] = info["dimensions"]
    if "whitebalance" in info:
        meta["whitebalance"] = info["whitebalance"]
    write_meta(folder, meta)
