"""photos.csv, the honest list of a visual field study: one row for each image, who it is for, and what became of it."""
from collections import Counter
import csv
from pathlib import Path

FIELDS = ["number", "looker", "search", "source", "page", "preview_url", "large_url", "title", "author", "licence", "place", "date",
          "fingerprint", "sheet", "outcome", "large", "light", "view", "kept"]
USABLE, USELESS, REPEAT = "usable", "useless", "repeat of "           # "outcome"; empty until somebody has looked
UNAVAILABLE, TAKEN_BACK = "unavailable", "taken back"                   # never looked at
MOST_OF_ONE_AUTHOR = 3                  # in one search: ten views by one photographer show one thing ten times


def read_list(study, new=False):
    """All rows, as dictionaries of text. Only a new study may have no list yet: any other folder without one is the wrong folder."""
    path = Path(study)/"photos.csv"
    if not path.exists():
        if new:
            return []
        raise SystemExit(f"{study} holds no visual field study: there is no photos.csv")
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != FIELDS:
            raise SystemExit(f"{path} is no list of these scripts: its columns are not {', '.join(FIELDS)}")
        return list(reader)


def write_list(study, rows):
    """Write the rows; the old list stays until the new one is complete."""
    path = Path(study)/"photos.csv"
    partial = path.with_suffix(".part")
    with partial.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    partial.replace(path)


def with_new(rows, photos, looker, search, count):
    """The rows and up to count more. An image that is on the list, for whichever looker, is not given again; nor is another image of a
    page that belongs to somebody else, so the two looks share no subject that the sources tell apart."""
    known, owner = {row["large_url"] for row in rows}, {row["page"]: row["looker"] for row in rows}
    result, by_author = list(rows), Counter()
    number = max((int(row["number"]) for row in rows), default=0)
    for photo in photos:
        if photo.large_url in known or owner.get(photo.page, looker) != looker or (photo.author and by_author[photo.author] == MOST_OF_ONE_AUTHOR):
            continue
        by_author[photo.author] += 1
        number += 1
        known.add(photo.large_url)
        owner[photo.page] = looker
        result.append(dict.fromkeys(FIELDS, "") | photo._asdict() | {"number": str(number), "looker": looker, "search": search})
        if len(result)-len(rows) == count:
            break
    return result


def numbered(rows, numbers):
    """The rows with these numbers; a number that is not on the list stops."""
    wanted = set(numbers)
    found = [row for row in rows if row["number"] in wanted]
    if len(found) < len(wanted):
        raise SystemExit(f"not on the list: {', '.join(sorted(wanted-{row['number'] for row in found}))}")
    return found


def counts(rows, looker):
    """True counts of one looker, as text. Photographs and subjects are different things: one page often shows a subject several times."""
    mine = [row for row in rows if row["looker"] == looker]
    seen = [row for row in mine if row["outcome"] in (USABLE, USELESS)]
    usable = [row for row in seen if row["outcome"] == USABLE]
    return (f"{looker}: {len(seen)} photographs seen, {len(usable)} usable, of at most {len({row['page'] for row in usable})} subjects; "
            f"{sum(row['large'] == 'opened' for row in seen)} opened large; {sum(row['outcome'].startswith(REPEAT) for row in mine)} repeats not counted; "
            f"{sum(row['outcome'] == UNAVAILABLE for row in mine)} could not be had, {sum(row['outcome'] == TAKEN_BACK for row in mine)} taken back; "
            f"{sum(not row['outcome'] for row in mine)} not looked at yet")
