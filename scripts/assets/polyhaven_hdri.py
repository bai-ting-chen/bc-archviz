"""Acquire one HDRI into the current project library."""
import os
from polyhaven_config import API_BASE_URL, LIBRARY_DIR
from polyhaven_metadata import write_polyhaven_meta
from web_files import download, read_json


def fetch_hdri(asset_id, resolution):
    """Download an HDRI at the requested resolution and save its metadata."""
    entry = read_json(f"{API_BASE_URL}/files/{asset_id}")["hdri"][resolution]["hdr"]
    folder = os.path.join(LIBRARY_DIR, "hdris", asset_id)
    file_name = f"{asset_id}_{resolution}.hdr"
    download(entry["url"], os.path.join(folder, file_name), entry.get("md5"))
    write_polyhaven_meta(folder, asset_id, {"resolution": resolution, "file": file_name})
    print(f"hdri {asset_id} {resolution}: {file_name}")
