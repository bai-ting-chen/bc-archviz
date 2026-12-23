"""Search the free photographed people cutouts on five sites and download the picks, signed out.

Usage (MCP venv python with psd-tools; `fetch` takes env ARCHVIZ_PROJECT=<study> as for polyhaven_fetch.py):
    python people_cutouts.py search <rows.json> [words] [--site skalgubbar]
    python people_cutouts.py fetch  <picks.json>
`search` writes rows for asset_sheet.py; all words must be in the site's own title, so no words lists everything.
`fetch` saves each pick to <project>/library/local/<id>/ with meta.json and prints the person's height in pixels.
Layered files (PSD) become one PNG per layer.
"""
import argparse
import html
import json
import os
import re
import urllib.parse

from PIL import Image

from psd_layers import export_layers
from remote_zip import open_remote_zip
from study_library import local_folder, write_meta, write_rows
from web_files import download, open_url, read_page

SKALGUBBAR_API_URL = "https://skalgubbar.se/wp-json/wp/v2/media?search=skalgubbar&per_page=100&page={}"
CUTOUTPEOPLE_PAGE_URL = "https://www.cutoutpeople.com/info/free-cutout-people"
AFRIKUT_URL = "https://afrikut.com"
NONSCANDINAVIA_PAGE_URL = "https://www.nonscandinavia.com/originals"  # its "cutouts" page is posterised
XOIO_ARCHIVE_URLS = {
    "multilight": "https://xoio-air.de/wp-content/uploads/2018/08/Multlight_People_xoio_V1_PSD.zip",
    "winter": "https://xoio.de/public/air/xoio_Winter_People_001.zip",
    "ski": "https://xoio-air.de/wp-content/uploads/2021/11/Ski-People_Collection_by_xoio.zip",
}
VISIBLE_ALPHA = 30  # of 255; fainter pixels are not counted as the person


def row(site, name, download, thumb=None, **extra):
    """One candidate row; its title is the site's file name in plain words."""
    title = re.sub(r"[^A-Za-z0-9]+", " ", html.unescape(name)).strip()
    return {"id": f"{site}-{title.lower().replace(' ', '-')}", "title": title, "site": site,
            "download": download, "thumb": thumb, **extra}


def skalgubbar_rows():
    """Every image of the site's public media list."""
    rows, page_number, page_count = [], 1, 1
    while page_number <= page_count:
        with open_url(SKALGUBBAR_API_URL.format(page_number)) as response:
            page_count = int(response.headers["X-WP-TotalPages"])
            images = json.load(response)
        for image in images:
            details, url = image["media_details"], image["source_url"]
            thumb = details["sizes"].get("medium", {}).get("source_url", url)
            name = os.path.splitext(os.path.basename(url))[0].replace("skalgubbar_", "")
            rows.append(row("skalgubbar", name, url, thumb, size=f"{details['width']} x {details['height']} px"))
        page_number += 1
    return rows


def cutoutpeople_rows():
    """The free page's files; a PNG is its own thumbnail (the site's previews sit on a host some networks block)."""
    files = dict(re.findall(r'href="([^"]+/CGI_Free/([^"/]+)\.(?:png|psd))"', read_page(CUTOUTPEOPLE_PAGE_URL)))
    return [row("cutoutpeople", re.sub(r"(?i)cut-?out_?|_large", "", name), url, url if url.endswith(".png") else None)
            for url, name in files.items()]


def afrikut_rows():
    """The photographed people only: cards the site marks as generated put their class before the link."""
    rows = []
    for group in ("men", "women", "children"):
        # the first real image path after an item's link is its thumbnail; `src` itself is a lazy-loading placeholder
        cards = re.findall(r'<a href="(/downloads/([^/"]+)/)"[^>]*>\s*<img.*?(/wp-content/uploads/[^"\s]+)',
                           read_page(f"{AFRIKUT_URL}/african-{group}/"), re.DOTALL)
        rows += [row("afrikut", name, AFRIKUT_URL + link, urllib.parse.urljoin(AFRIKUT_URL, thumb)) for link, name, thumb in cards]
    return rows


def nonscandinavia_rows():
    """The photographs of the originals page; their names are numbers."""
    urls = dict.fromkeys(re.findall(r'href="(https://images\.squarespace-cdn\.com/[^"]+\.png)"', read_page(NONSCANDINAVIA_PAGE_URL)))
    return [row("nonscandinavia", os.path.splitext(os.path.basename(url))[0], url + "?format=original", url + "?format=300w") for url in urls]


def xoio_rows():
    """Every figure in the three archives, read from their tables of contents; no thumbnails."""
    rows = []
    for set_name, url in XOIO_ARCHIVE_URLS.items():
        for member in open_remote_zip(url).namelist():
            if member.endswith(".psd") and "__MACOSX" not in member:
                name = re.sub(r"_+(by_)?xoio.*", "", os.path.basename(member))
                rows.append(row("xoio", f"{set_name} {name}", url, member=member))
    return rows


SITES = {"cutoutpeople": cutoutpeople_rows, "skalgubbar": skalgubbar_rows, "xoio": xoio_rows,
         "afrikut": afrikut_rows, "nonscandinavia": nonscandinavia_rows}


def search(words, sites):
    """Rows of the sites whose title holds every word, each id once; a site that fails is reported and left out."""
    rows = {}
    for site in sites:
        try:
            rows.update({found["id"]: found for found in SITES[site]()})
        except OSError as error:
            print(f"INCOMPLETE: {site} not searched ({error})")
    return [found for found in rows.values() if all(word in found["title"].lower() for word in words.lower().split())]


def person_height_px(path):
    """Height of the visible pixels in a transparent PNG."""
    alpha = Image.open(path).convert("RGBA").getchannel("A")
    box = alpha.point(lambda value: 255 if value > VISIBLE_ALPHA else 0).getbbox()
    return box[3] - box[1]


def fetch(pick):
    """Download one pick, split a PSD into layers, write meta.json; return the folder and its PNG names."""
    folder = local_folder(pick["id"])
    source = pick["download"]
    if pick["site"] == "afrikut":  # the search knows only the item page
        source = AFRIKUT_URL + re.search(r'href="(/free-downloads/[^"]+)"', read_page(source))[1]
    if "member" in pick:
        names = export_layers(open_remote_zip(source).read(pick["member"]), folder)
    elif source.endswith(".psd"):
        with open_url(source) as response:
            names = export_layers(response.read(), folder)
    else:
        names = [pick["id"] + ".png"]
        download(source, os.path.join(folder, names[0]))
    write_meta(folder, {"id": pick["id"], "title": pick["title"], "source": source, "member": pick.get("member"),
                        "files": names})
    return folder, names


def main():
    """Command line: search to a rows file, or fetch the picks."""
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    search_command = commands.add_parser("search")
    search_command.add_argument("out")
    search_command.add_argument("words", nargs="?", default="")
    search_command.add_argument("--site", choices=SITES)
    commands.add_parser("fetch").add_argument("picks")
    arguments = parser.parse_args()
    if arguments.command == "search":
        write_rows(arguments.out, search(arguments.words, [arguments.site] if arguments.site else SITES))
        return
    with open(arguments.picks, encoding="utf-8") as f:
        picks = json.load(f)
    for pick in picks:
        folder, names = fetch(pick)
        person = next(name for name in names if not name.startswith("shadow"))  # a multilight figure starts with ambient
        print(f"{folder}: {', '.join(names)}; person {person_height_px(os.path.join(folder, person))} px")


if __name__ == "__main__":
    main()
