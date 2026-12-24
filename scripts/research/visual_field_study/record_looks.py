"""Record what was really looked at in a visual field study, and count it. One command at a time: all of them rewrite photos.csv.

    python record_looks.py <study folder> seen <sheet> [numbers that show nothing of the subject ...]
    ... verdict <usable|useless> <number> ...    changes the judgement of single photographs
    ... drop <looker> <source> "<search>"        takes back what a bad search brought, but for what is on a sheet
    ... large <number> ...              fetch these at full size into large/; open each one there
    ... opened <number> ...             after opening them
    ... light <words> <number> ...      such as overcast, shade, sun, warm, indoors, night, "overcast wet": before anything is said about colour
    ... view <words> <number> ...       what they show: whole, part, joint, detail
    ... keep <number> ...               into the clean set kept/, with page, author and licence in meta.json
    ... counts
    ... finish                          at the very end: removes this study's previews, sheets and large photographs that were not kept"""
import io
import json
from pathlib import Path
import shutil
import sys

from PIL import Image, ImageOps

from photo_list import TAKEN_BACK, USABLE, USELESS, counts, numbered, read_list, write_list
from photo_sources import Refused, bytes_of

SOURCE_FIELDS = "page", "title", "author", "licence", "place", "date", "light", "view", "looker"


def seen(study, rows, sheet, *useless):
    """A sheet was looked at: all of it usable, but for the numbers named."""
    on_it = [row for row in rows if row["sheet"] == sheet]
    if not on_it:
        raise SystemExit(f"no sheet {sheet}")
    without = {row["number"] for row in numbered(on_it, useless)}
    for row in on_it:
        row["outcome"] = USELESS if row["number"] in without else USABLE


def verdict(study, rows, outcome, *numbers):
    """Judge photographs anew that were on a sheet."""
    if outcome not in (USABLE, USELESS):
        raise SystemExit(f"a verdict is {USABLE} or {USELESS}")
    for row in numbered(rows, numbers):
        if row["outcome"] not in (USABLE, USELESS):
            raise SystemExit(f"{row['number']} was not looked at yet")
        row["outcome"] = outcome


def drop(study, rows, looker, source, search):
    """Take back what a search brought, but for what is on a sheet already. The rows stay, so that no number is given twice and nothing comes again."""
    bad = [row for row in rows if (row["looker"], row["source"], row["search"]) == (looker, source, search) and not row["sheet"] and not row["outcome"]]
    for row in bad:
        row["outcome"] = TAKEN_BACK
    print(len(bad), "taken back")


def large(study, rows, *numbers):
    """Fetch photographs at full size, upright: some are stored lying on their side."""
    (study/"large").mkdir(exist_ok=True)
    for row in numbered(rows, numbers):
        path = study/"large"/f"{row['number']}.jpg"
        if not path.exists():
            with Image.open(io.BytesIO(bytes_of(row["large_url"]))) as picture:
                ImageOps.exif_transpose(picture).convert("RGB").save(path, quality=95)
        row["large"] = row["large"] or "fetched"
        print(path)


def opened(study, rows, *numbers):
    """These were opened at full size."""
    for row in numbered(rows, numbers):
        if not row["large"]:
            raise SystemExit(f"{row['number']} was never fetched at full size")
        row["large"] = "opened"


def light(study, rows, words, *numbers):
    """The light these were taken in."""
    for row in numbered(rows, numbers):
        row["light"] = words


def view(study, rows, words, *numbers):
    """What these show of the subject."""
    for row in numbered(rows, numbers):
        row["view"] = words


def keep(study, rows, *numbers):
    """Put photographs that were opened large into the clean set."""
    (study/"kept").mkdir(exist_ok=True)
    record = study/"kept"/"meta.json"
    sources = json.loads(record.read_text(encoding="utf-8")) if record.exists() else {}
    for row in numbered(rows, numbers):
        if row["large"] != "opened" or row["outcome"] != USABLE:
            raise SystemExit(f"{row['number']} is not usable or was not opened large: only what was really judged goes into the clean set")
        shutil.copy(study/"large"/f"{row['number']}.jpg", study/"kept"/f"{row['number']}.jpg")
        row["kept"] = "yes"
        sources[f"{row['number']}.jpg"] = {field: row[field] for field in SOURCE_FIELDS}
    record.write_text(json.dumps(sources, indent=1, ensure_ascii=False)+"\n", encoding="utf-8")


def print_counts(study, rows):
    """True counts, looker by looker."""
    for looker in sorted({row["looker"] for row in rows}):
        print(counts(rows, looker))


def finish(study, rows):
    """Remove the files of this study that were only for looking, and nothing else."""
    files = {study/"sheets"/f"{row['sheet']}.jpg" for row in rows if row["sheet"]}
    files |= {study/folder/f"{row['number']}.jpg" for row in rows for folder in ("previews", "large")}
    for path in files:
        path.unlink(missing_ok=True)
    for folder in ("previews", "sheets", "large"):
        if (study/folder).is_dir() and not any((study/folder).iterdir()):
            (study/folder).rmdir()
    print_counts(study, rows)


COMMANDS = {"seen": seen, "verdict": verdict, "drop": drop, "large": large, "opened": opened, "light": light, "view": view, "keep": keep, "counts": print_counts, "finish": finish}


def main():
    """Do one command and write the list."""
    study, command, *values = sys.argv[1:]
    if command not in COMMANDS:
        raise SystemExit(f"no command {command}; there are {', '.join(COMMANDS)}")
    rows = read_list(study)
    try:
        COMMANDS[command](Path(study), rows, *values)
    except Refused as reason:
        write_list(study, rows)
        raise SystemExit(f"STOPPED: {reason}") from reason
    write_list(study, rows)


main()
