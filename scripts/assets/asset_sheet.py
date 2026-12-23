"""Tile asset thumbnails into one labelled contact sheet.

Rows come from fab_search.py (Quixel on Fab), maxtree_search.py --out (Maxtree),
sketchup_warehouse.py (3D Warehouse) or people_cutouts.py (people).
Usage (MCP venv python, it has Pillow):
    python asset_sheet.py <rows.json> <sheet.png> [--columns 4]
Thumbnails are cached next to the sheet in thumbs/. Each tile is labelled with the asset id
(or the download file for Megaplants), the title and the real size.
"""
import argparse
import hashlib
import json
import os
from PIL import Image, ImageDraw, ImageFont, ImageOps

from web_files import open_url

THUMB_HOSTS = ("https://media.fab.com/", "https://maxtree.org/wp-content/uploads/",
               "https://download-warehouse.sketchup.com/", "https://skalgubbar.se/", "https://afrikut.com/",
               "https://images.squarespace-cdn.com/", "https://storage.de.cloud.ovh.net/")  # the only hosts fetched from
TILE_WIDTH_PX, TILE_HEIGHT_PX = 320, 180              # px, 16:9; other shapes are fitted inside
LABEL_HEIGHT_PX = 34                           # px, two text lines under each tile
CUTOUT_BACKDROP = (150, 150, 150, 255)         # mid grey behind transparent thumbnails
LABEL_LENGTH = 50                              # characters that fit one tile


def tile_key(row, index):
    """Name a row by its asset id, else its download file, else its position."""
    return row.get("id") or os.path.splitext(row.get("file") or "")[0] or f"row{index:03d}"


def cache_name(url):
    """Cache a thumbnail under a name made from its whole url: file names repeat across assets."""
    return hashlib.md5(url.encode()).hexdigest()


def fetch_thumbnail(url, destination):
    """Download one thumbnail into the cache unless it is already there."""
    if os.path.exists(destination):
        return
    if not url.startswith(THUMB_HOSTS):
        raise ValueError(f"not a known thumbnail host: {url}")
    os.makedirs(os.path.dirname(destination), exist_ok=True)
    with open_url(url) as r:
        data = r.read()
    with open(destination, "wb") as f:
        f.write(data)


def draw_tile(sheet, draw, font, row, key, path, x, y):
    """Paste one thumbnail at (x, y) with its two label lines below."""
    try:
        img = ImageOps.contain(Image.open(path).convert("RGBA"), (TILE_WIDTH_PX, TILE_HEIGHT_PX))
        backdrop = Image.new("RGBA", img.size, CUTOUT_BACKDROP)
        img = Image.alpha_composite(backdrop, img).convert("RGB")
        sheet.paste(img, (x + (TILE_WIDTH_PX - img.width) // 2, y + (TILE_HEIGHT_PX - img.height) // 2))
    except (OSError, ValueError):
        draw.text((x + 8, y + 8), "no thumbnail", fill="white", font=font)
    scan = row.get("scan") or row.get("size") or row.get("species") or ""
    draw.text((x + 4, y + TILE_HEIGHT_PX + 2), key[:LABEL_LENGTH], fill="yellow", font=font)
    draw.text((x + 4, y + TILE_HEIGHT_PX + 17), f"{row['title'][:34]}  {scan}", fill="white", font=font)


def build_sheet(rows, out, columns):
    """Fetch every row's thumbnail and write the tiled sheet to out; rows without one are only counted."""
    without_thumbnail = sum(not row.get("thumb") for row in rows)
    rows = [row for row in rows if row.get("thumb")]
    if without_thumbnail:
        print(f"{without_thumbnail} rows have no thumbnail and are not on the sheet")
    if not rows:
        print("no sheet written: no row to show")
        return
    thumbs = os.path.join(os.path.dirname(os.path.abspath(out)), "thumbs")
    lines = -(-len(rows) // columns)  # ceiling division
    sheet = Image.new("RGB", (columns * TILE_WIDTH_PX, lines * (TILE_HEIGHT_PX + LABEL_HEIGHT_PX)), "black")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for i, row in enumerate(rows):
        key = tile_key(row, i)
        path = os.path.join(thumbs, cache_name(row["thumb"]))
        try:
            fetch_thumbnail(row["thumb"], path)
        except Exception as ex:
            print(f"thumbnail failed for {key}: {ex}")
        draw_tile(sheet, draw, font, row, key, path, (i % columns) * TILE_WIDTH_PX, (i // columns) * (TILE_HEIGHT_PX + LABEL_HEIGHT_PX))
    sheet.save(out)
    print(f"{len(rows)} tiles -> {out}")


def main():
    """Command line: rows JSON in, contact sheet PNG out."""
    p =argparse.ArgumentParser()
    p.add_argument("rows")
    p.add_argument("out")
    p.add_argument("--columns", type=int, default=4, dest='columns')
    a = p.parse_args()
    with open(a.rows, encoding="utf-8") as f:
        build_sheet(json.load(f), a.out, a.columns)


if __name__ == "__main__":
    main()
