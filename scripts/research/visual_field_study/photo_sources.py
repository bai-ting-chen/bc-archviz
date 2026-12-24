"""Photographs of a subject from published interfaces, with page, author and licence: Wikimedia Commons, GBIF, iNaturalist, Openverse.

Every request waits first, and longer when a service asks for it. When a service refuses, the search ends with what it has given so far: use another
source or another day, never a way round."""
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import re
import sys
import time
from typing import NamedTuple
import urllib.error
import urllib.parse

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"assets"))
from web_files import open_url

PAUSE_S = 1.5                           # before every request
REFUSALS_BEFORE_STOP, USUAL_WAIT_S, LONGEST_WAIT_S = 5, 60, 600
BUSY = {"cirrussearch-too-busy-error", "maxlag", "ratelimited"}         # Commons says so inside a normal answer
PREVIEW_PX, LARGE_PX = 500, 1920        # Commons serves only certain widths, these among them


class Refused(Exception):
    """A service wants no more requests for now. blocked: it denies access altogether."""

    def __init__(self, message, blocked=False):
        super().__init__(message)
        self.blocked = blocked


class Photo(NamedTuple):
    """One image. page: where it can be seen with its licence; all images of one page count as one subject."""
    source: str
    page: str
    preview_url: str
    large_url: str
    title: str
    author: str
    licence: str
    place: str
    date: str


def seconds_asked(header):
    """How long a Retry-After header asks to wait: it holds seconds or a date."""
    if not header:
        return USUAL_WAIT_S
    if header.isdigit():
        return int(header)
    try:
        return max(parsedate_to_datetime(header).timestamp()-time.time(), USUAL_WAIT_S)
    except ValueError:
        return USUAL_WAIT_S


def patient(url, read):
    """What read(response) makes of a url. read: gives bytes or the contents of a JSON answer."""
    service = urllib.parse.urlparse(url).netloc
    for _ in range(REFUSALS_BEFORE_STOP):
        time.sleep(PAUSE_S)
        wait_s = USUAL_WAIT_S
        try:
            with open_url(url) as response:
                result = read(response)
            if not (isinstance(result, dict) and result.get("error", {}).get("code") in BUSY):
                return result
        except urllib.error.HTTPError as error:
            if error.code in (401, 403, 451):
                raise Refused(f"{service} denies access ({error.code}): use another source", blocked=True) from error
            if error.code not in (429, 503):
                raise
            wait_s = seconds_asked(error.headers.get("Retry-After"))
        if wait_s > LONGEST_WAIT_S:
            raise Refused(f"{service} asks to wait {wait_s/3600:.1f} hours: use another source, or come back then")
        print(f"{service} asks to wait {wait_s:.0f} s", flush=True)
        time.sleep(wait_s)
    raise Refused(f"{service} keeps refusing: use another source, or try again another day")


def bytes_of(url):
    """A picture file."""
    return patient(url, lambda response: response.read())


def answer(address, **query):
    """The JSON answer of an interface."""
    return patient(address+"?"+urllib.parse.urlencode(query), json.load)


def plain(text):
    """Text without markup, on one line."""
    return " ".join(re.sub("<[^>]+>", " ", str(text or "")).split())


def commons(search):
    """Wikimedia Commons: words, or 'deepcat:"Name"' for the files of a category and its subcategories, alone or with words. With words the best
    fit comes first; a category alone comes in random order, else it would begin with fifty views of one thing."""
    category_alone = re.fullmatch(r'(deepcat|incategory):"[^"]+"', search)
    where = {"generator": "search", "gsrsearch": search+" filetype:bitmap", "gsrnamespace": 6, "gsrlimit": 50,
             "gsrsort": "random" if category_alone else "relevance"}
    follow = {}
    while True:
        found = answer("https://commons.wikimedia.org/w/api.php", action="query", format="json", prop="imageinfo", iiprop="url|size|extmetadata",
                       iiurlwidth=PREVIEW_PX, **where, **follow)
        for page in sorted(found.get("query", {}).get("pages", {}).values(), key=lambda page: page["index"]):
            info = page.get("imageinfo", [{}])[0]
            if not info.get("thumburl"):
                continue
            facts = {name: plain(field["value"]) for name, field in info["extmetadata"].items()}
            large = info["thumburl"].replace(f"/{PREVIEW_PX}px-", f"/{LARGE_PX}px-") if info["width"] > LARGE_PX else info["url"]
            yield Photo("commons", info["descriptionurl"], info["thumburl"], large, page["title"][5:], facts.get("Artist", ""),
                        facts.get("LicenseShortName", ""), "", facts.get("DateTimeOriginal", "")[:10])
        if "continue" not in found:
            return
        follow = found["continue"]


def commons_categories(words):
    """Categories on Commons that these words find, those with the words in their name first: name, files of its own, subcategories."""
    found = answer("https://commons.wikimedia.org/w/api.php", action="query", format="json", generator="search", gsrsearch=words, gsrnamespace=14,
                   gsrlimit=20, prop="categoryinfo")
    in_name = lambda page: sum(word in page["title"].lower() for word in words.lower().split())
    pages = sorted(found.get("query", {}).get("pages", {}).values(), key=lambda page: (-in_name(page), page["index"]))
    return [(page["title"].removeprefix("Category:"), page.get("categoryinfo", {}).get("files", 0), page.get("categoryinfo", {}).get("subcats", 0))
            for page in pages]


def gbif(search):
    """GBIF: observations of living things from many collections, by scientific name."""
    for start in range(0, 100000, 50):
        found = answer("https://api.gbif.org/v1/occurrence/search", scientificName=search, mediaType="StillImage", basisOfRecord="HUMAN_OBSERVATION",
                       limit=50, offset=start)
        for seen in found["results"]:
            key = f"https://www.gbif.org/occurrence/{seen['key']}"
            for media in seen["media"]:
                if media.get("identifier"):
                    yield Photo("gbif", seen.get("references") or key, media["identifier"], media["identifier"], seen.get("species", search),
                                media.get("creator") or media.get("rightsHolder", ""), media.get("license", ""), seen.get("country", ""),
                                seen.get("eventDate", "")[:10])
        if found["endOfRecords"]:
            return


def inaturalist(search):
    """iNaturalist: observations of living things by name, with an open licence."""
    for number in range(1, 200):
        found = answer("https://api.inaturalist.org/v1/observations", taxon_name=search, photos="true", photo_licensed="true", per_page=50, page=number)
        for seen in found["results"]:
            for photo in seen["photos"]:
                yield Photo("inaturalist", seen["uri"], photo["url"].replace("/square.", "/medium."), photo["url"].replace("/square.", "/large."),
                            seen.get("species_guess") or search, photo["attribution"], photo["license_code"] or "", seen.get("place_guess") or "",
                            seen.get("observed_on") or "")
        if len(found["results"]) < 50:
            return


def openverse(search):
    """Openverse: openly licensed pictures of any subject, many from Flickr. Without a key it allows ten searches a day, 20 pictures each."""
    for number in range(1, 11):
        found = answer("https://api.openverse.org/v1/images/", q=search, page=number, page_size=20)
        for seen in found["results"]:
            yield Photo("openverse", seen["foreign_landing_url"], seen["thumbnail"], seen["url"], plain(seen["title"]),
                        seen.get("creator") or "", f"{seen['license']} {seen.get('license_version') or ''}".strip(), "", "")
        if number >= found["page_count"]:
            return


SOURCES = {"commons": commons, "gbif": gbif, "inaturalist": inaturalist, "openverse": openverse}


def until_refused(photos):
    """The same photographs, up to the point where the service refuses; what it gave before is kept."""
    try:
        yield from photos
    except Refused as reason:
        print("STOPPED:", reason, flush=True)
