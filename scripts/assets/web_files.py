"""Web requests and safe downloads shared by the asset scripts."""
import hashlib
import json
import os
import string
import urllib.parse
import urllib.request

REQUEST_HEADERS = {"User-Agent": "ArchvizBlenderPipeline/0.1"}
TIMEOUT_S = 60


def open_url(url, form=None, headers=REQUEST_HEADERS):
    """Open a url (spaces and non-ASCII letters quoted); a form is sent as POST."""
    data = urllib.parse.urlencode(form).encode() if form else None
    quoted = urllib.parse.quote(url, safe=string.punctuation)
    return urllib.request.urlopen(urllib.request.Request(quoted, data, headers), timeout=TIMEOUT_S)


def read_json(url):
    """The JSON document at url."""
    with open_url(url) as response:
        return json.load(response)


def read_page(url):
    """The text of the web page at url."""
    with open_url(url) as response:
        return response.read().decode("utf-8", "replace")


def file_md5(path):
    """MD5 of a file on disk."""
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def download(url, destination, md5=None, form=None):
    """Save url to destination; an existing file is replaced only by a complete, checked download."""
    if md5 and os.path.exists(destination) and file_md5(destination) == md5:
        return
    os.makedirs(os.path.dirname(destination), exist_ok=True)
    partial = destination + ".part"
    try:
        with open_url(url, form) as response, open(partial, "wb") as f:
            if "text/html" in response.headers.get("Content-Type", ""):
                raise RuntimeError(f"{url}: got a web page, not a file")
            while chunk := response.read(1 << 20):
                f.write(chunk)
        if md5 and file_md5(partial) != md5:
            raise RuntimeError("md5 mismatch: " + url)
        os.replace(partial, destination)
    finally:
        if os.path.exists(partial):
            os.remove(partial)
