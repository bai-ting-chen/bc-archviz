"""Acquire the supported PBR maps for one texture asset."""
import os
from polyhaven_config import API_BASE_URL, LIBRARY_DIR, TEXTURE_MAP_FORMATS
from polyhaven_metadata import write_polyhaven_meta
from web_files import download, read_json


def fetch_texture(asset_id, resolution):
    """Download the available PBR maps and save their real-scale metadata."""
    files = read_json(f"{API_BASE_URL}/files/{asset_id}")
    folder = os.path.join(LIBRARY_DIR, "textures", asset_id)
    maps = {}
    for key, (suffix, fmts) in TEXTURE_MAP_FORMATS.items():
        entry = files.get(key, {}).get(resolution, {})
        fmt = next((f for f in fmts if f in entry), None)
        if not fmt:
            continue
        maps[suffix] = f"{asset_id}_{suffix}_{resolution}.{fmt}"
        download(entry[fmt]["url"], os.path.join(folder, maps[suffix]), entry[fmt].get("md5"))
    if not maps:
        raise ValueError(f"no maps at {resolution}")
    write_polyhaven_meta(folder, asset_id, {"resolution": resolution, "maps": maps})
    print(f"tex  {asset_id} {resolution}: {sorted(maps)}")
