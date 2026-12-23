"""Download the user's Quixel picks from Fab into <project>/library/local/<id>/, signed out.

Usage (MCP venv python; env ARCHVIZ_PROJECT=<study> as for polyhaven_fetch.py):
    python fab_fetch.py <picks.json>
picks.json holds fab_search.py rows, each with `file` set to the chosen download. Fab gives a
signed link (valid a few minutes) for free listings without sign-in; paid ones answer 403. Each pick
is unzipped into its own folder with a meta.json (the search row and licence); the zip is deleted.
"""
import json
import os
import sys

from fab_search import fab_json
from study_library import local_folder, unzip_inside, write_meta
from web_files import download

LICENSE = "Fab Standard License (professional)"


def folder_name(pick):
    """The Megascans id, else the download file name without .zip (Megaplants have no id)."""
    return pick.get("id") or os.path.splitext(pick["file"])[0]


def signed_link(pick):
    """A fresh signed link and the size in bytes of pick['file']; refuses a listing that is not free."""
    uid = pick["link"].rsplit("/listings/", 1)[1]
    listing = fab_json(f"/i/listings/{uid}")
    if not any(offer["slug"] == "professional" and offer["priceTier"]["price"] == 0 for offer in listing["licenses"]):
        raise RuntimeError(f"{pick['title']}: the professional licence is not free")
    for code in [f["assetFormatType"]["code"] for f in listing["assetFormats"]]:
        listing_format = fab_json(f"/i/listings/{uid}/asset-formats/{code}") or {}
        file = next((f for f in listing_format.get("files", []) if f["name"] == pick["file"]), None)
        if file:
            info = fab_json(f"/i/listings/{uid}/asset-formats/{code}/files/{file['uid']}/download-info")
            return info["downloadInfo"][0]["downloadUrl"], file["size"]
    raise RuntimeError(f"{uid}: no file named {pick['file']}")


def fetch(pick):
    """Download one pick, check its size, unzip it and write its meta.json; return the folder."""
    url, size = signed_link(pick)
    folder = local_folder(folder_name(pick))
    zip_path = os.path.join(folder, pick["file"])
    download(url, zip_path)
    if os.path.getsize(zip_path) != size:
        raise RuntimeError(f"{pick['file']}: size {os.path.getsize(zip_path)} != {size}")
    unzip_inside(zip_path, folder)
    meta = {k: v for k, v in pick.items() if k not in ("thumb", "size_mb")}
    meta.update(size=size, license=LICENSE, source="Quixel on Fab")
    write_meta(folder, meta)
    return folder


def main():
    """Fetch every pick of the JSON file named on the command line."""
    with open(sys.argv[1], encoding="utf-8") as f:
        picks = json.load(f)
    for pick in picks:
        print(fetch(pick))


if __name__ == "__main__":
    main()
