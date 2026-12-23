"""List and download the 3D files on a furniture, lamp or prop maker's product page, signed out.

Usage (MCP venv python; env ARCHVIZ_PROJECT=<study>):
    python maker_sites.py list  <product page url>
    python maker_sites.py fetch <name> <product page url> <file name> [<file name> ...]
`fetch` takes file names as `list` prints them, saves to <project>/library/local/<name>/, unzips archives and
writes meta.json.
"""
import html
import os
import re
import sys
import urllib.parse

from study_library import local_folder, unzip_inside, write_meta
from web_files import download, open_url

# A quoted link to a 3D file. It must hold a slash: some pages also print bare labels such as "Chair.obj".
FILE_LINK = re.compile(r"""["'(]([^"'()<>]*/[^"'()<>]*?\.(?:zip|fbx|obj|3dm|skp|3ds|dwg|step|stp|max)(?:\?[^"'()<>]*)?)["')]""",
                       re.IGNORECASE)
LOUIS_POULSEN_DOWNLOAD = "https://commerce.louispoulsen.com/api/downloadcenter/MultiDownload"
LOUIS_POULSEN_FILE = re.compile(r'"id":"([^"]+:\d+)","displayName":"([^"]+\.(?:fbx|obj|dwg|3ds|zip))"', re.IGNORECASE)


def unused_name(name, taken):
    """The name, or name-2, name-3 ... when another file already has it."""
    stem, extension = os.path.splitext(name)
    number = 1
    while name in taken:
        number += 1
        name = f"{stem}-{number}{extension}"
    return name


def page_files(page_url):
    """{file name: (url, form)} for every 3D file linked on the page; form is None for a plain link."""
    with open_url(page_url) as response:
        final_url = response.geturl()
        text = response.read().decode("utf-8", "replace")
    text = html.unescape(text.replace("\\u002F", "/").replace("\\/", "/").replace('\\"', '"'))
    base = re.search(r'<base href="([^"]+)"', text)
    base_url = urllib.parse.urljoin(final_url, base[1]) if base else final_url
    files = {}
    for url in dict.fromkeys(urllib.parse.urljoin(base_url, link) for link in FILE_LINK.findall(text)):
        name = os.path.basename(urllib.parse.unquote(urllib.parse.urlsplit(url).path))
        files[unused_name(name, files)] = (url, None)
    for file_id, name in dict.fromkeys(LOUIS_POULSEN_FILE.findall(text)):
        form = {"Files3D": file_id, "variantId": file_id.split(":")[0]}
        files[unused_name(os.path.basename(name), files)] = (LOUIS_POULSEN_DOWNLOAD, form)
    return files


def fetch(name, page_url, file_names):
    """Download the named files of one product page, unzip archives, write meta.json; return the folder."""
    files = page_files(page_url)
    folder = local_folder(name)
    for file_name in file_names:
        path = os.path.join(folder, file_name)
        url, form = files[file_name]
        download(url, path, form=form)
        if file_name.lower().endswith(".zip"):
            unzip_inside(path, folder)
    write_meta(folder, {"source": page_url, "files": file_names})
    return folder


def main():
    """Command line: list a page's files, or fetch some of them."""
    command, *arguments = sys.argv[1:]
    if command == "list":
        print("\n".join(sorted(page_files(arguments[0]))) or "no 3D file links on this page")
    elif command == "fetch":
        print(fetch(arguments[0], arguments[1], arguments[2:]))


if __name__ == "__main__":
    main()
