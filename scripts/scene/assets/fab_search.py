"""Search Quixel assets on Fab over plain HTTP and write candidate rows with their Megascans id.

No browser and no sign-in: these are Fab's own website endpoints (undocumented, so they can change).
Fab answers any request that names a User-Agent; Python's default one gets a Cloudflare 403.

Usage (MCP venv python):
    python fab_search.py <out.json> [--query plaster] [--type material] [--category a--b]
                         [--seller "Quixel Megascans"] [--max-results 24]
Options:
    --seller       "Quixel Megascans" (default) or "Quixel Megaplants"
    --type         material | 3d-model | decal | brush (Fab listing type); omit for all
    --category     Fab category slug, e.g. nature-plants--plants (a row's `category` path a/b → a--b)
    --query        keywords
    --max-results  rows to write (Fab pages hold 24; pages are followed until max-results)
Each row holds title, type, category, tags, formats, Fab link, thumbnail, scan size, texel density,
maps, plant species, Megascans id, download format, file (the largest) and size_mb.
"""
import argparse
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

FAB_BASE_URL = "https://www.fab.com"
REQUEST_HEADERS = {"User-Agent": "ArchvizBlenderPipeline/0.1", "Accept": "application/json"}
PAGE_SIZE = 24          # fixed by Fab: larger counts are ignored
PAUSE_S = 0.25          # between requests, to stay gentle on the API
ID_FORMATS = ["texture-set", "fbx", "image", "gltf", "usd"]  # where download names carry the id


def fab_json(path):
    """GET a Fab JSON endpoint; None on 404."""
    time.sleep(PAUSE_S)
    request = urllib.request.Request(FAB_BASE_URL + path, headers=REQUEST_HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise RuntimeError(f"{path}: HTTP {error.code} {error.read()[:200]!r}") from None


def title_slug(title):
    return re.sub(r"^_|_$", "", re.sub(r"[^a-z0-9]+", "_", title.lower()))


def megascans_id(file_name, title):
    """Download names are "<title slug>_<id>_<res or variant>.zip"; Megaplants have no id."""
    stem = file_name.lower()
    prefix = title_slug(title) + "_"
    if stem.startswith(prefix):
        token = re.split(r"[_.]", stem[len(prefix):])[0]
        if re.fullmatch(r"[a-z0-9]{5,10}", token):
            return token
    match = re.search(r"_([a-z0-9]{5,10})_(?:\d+k|raw|high|mid|low|exr|gltf|ue)\b", stem)
    return match.group(1) if match else None


def description_facts(html):
    """Scan area, texel density, maps and species are written in the listing description."""
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or ""))

    def pick(pattern, flags=0):
        match = re.search(pattern, text, flags)
        return match.group(1).strip() if match else None

    return {
        "scan": pick(r"Scan Area:\s*([0-9.,]+\s*x\s*[0-9.,]+\s*c?m)", re.I),
        "texel": pick(r"Texel density:\s*([0-9]+\s*px/m)", re.I),
        "maps": pick(r"Maps:\s*([A-Za-z ]+?)(?= Create | Plant | Quixel |$)"),
        "species": pick(r"Plant species:\s*([A-Z][a-z]+ [a-z]+)"),
    }


def download_files(uid, formats):
    """(format, files) of the first id-carrying format that has files, largest first."""
    for code in [c for c in ID_FORMATS if c in formats]:
        listing_format = fab_json(f"/i/listings/{uid}/asset-formats/{code}")
        if listing_format and listing_format.get("files"):
            return code, listing_format["files"]
    return None, []


def search_hits(seller, listing_type, category, query, max_results):
    params = {"seller": seller, "count": PAGE_SIZE}
    params.update({k: v for k, v in (("listing_types", listing_type), ("categories", category), ("q", query)) if v})
    hits, cursor = [], None
    while len(hits) < max_results:
        page = fab_json("/i/listings/search?" + urllib.parse.urlencode({**params, **({"cursor": cursor} if cursor else {})}))
        if not page:
            break
        hits += page["results"]
        cursor = (page.get("cursors") or {}).get("next")
        if not cursor:
            break
    return hits[:max_results]


def candidate_row(hit):
    formats = [f["assetFormatType"]["code"] for f in hit["assetFormats"]]
    images = hit["thumbnails"][0]["images"] if hit.get("thumbnails") else []
    thumb = next((i for i in images if i["width"] == 640), images[-1] if images else None)
    listing = fab_json(f"/i/listings/{hit['uid']}") or {}
    code, files = download_files(hit["uid"], formats)
    return {
        "title": hit["title"],
        "type": hit["listingType"],
        "category": (hit.get("category") or {}).get("path"),
        "tags": ",".join(t["slug"] for t in hit.get("tags", [])),
        "formats": ",".join(formats),
        "link": f"{FAB_BASE_URL}/listings/{hit['uid']}",
        "thumb": thumb["url"] if thumb else None,
        **description_facts(listing.get("description")),
        "id": next(filter(None, (megascans_id(f["name"], hit["title"]) for f in files)), None),
        "format": code,
        "file": files[0]["name"] if files else None,
        "size_mb": round(files[0]["size"] / 1e6) if files else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out")
    parser.add_argument("--query")
    parser.add_argument("--type", dest="listing_type")
    parser.add_argument("--category")
    parser.add_argument("--seller", default="Quixel Megascans")
    parser.add_argument("--max-results", type=int, default=24)
    args = parser.parse_args()
    rows = [candidate_row(hit) for hit in search_hits(args.seller, args.listing_type, args.category, args.query, args.max_results)]
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2)
    print(f"{len(rows)} rows -> {args.out}")


if __name__ == "__main__":
    main()
