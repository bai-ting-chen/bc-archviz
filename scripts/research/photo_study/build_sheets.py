"""Numbered contact sheets of the photographs a looker has not seen yet.

    python build_sheets.py <study folder> <looker> [how many sheets, 1] [photographs on a sheet, 24]

24 are right for a texture or a detail; 6 to 12 for whole subjects whose parts must stay readable. An image that looks the same as an earlier one is
marked as its repeat and left out. Previews are kept in previews/ until record_looks.py finish."""
import io
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageOps

from photo_list import REPEAT, UNAVAILABLE, read_list, write_list
from photo_sources import Refused, bytes_of

SHEET_PX = 2520, 1800
SAME_BITS = 5                           # of 64: two previews that differ in fewer show the same image
TITLE_PX = 34


def fingerprint_of(picture):
    """64 bits that say where the picture gets brighter from left to right; nearly the same for copies of any size."""
    small = ImageOps.grayscale(picture).resize((9, 8), Image.LANCZOS).tobytes()
    return f"{sum(1 << i for i in range(64) if small[i+i//8] < small[i+i//8+1]):016x}"


def earlier_copy(fingerprint, rows):
    """The number of a row whose image looks the same, or None."""
    return next((row["number"] for row in rows if row["fingerprint"] and (int(row["fingerprint"], 16) ^ int(fingerprint, 16)).bit_count() < SAME_BITS), None)


def preview_of(study, row):
    """The preview as an upright picture, from the disk or its source."""
    path = study/"previews"/f"{row['number']}.jpg"
    if not path.exists():
        picture = ImageOps.exif_transpose(Image.open(io.BytesIO(bytes_of(row["preview_url"])))).convert("RGB")
        picture.thumbnail((1000, 1000))
        path.parent.mkdir(exist_ok=True)
        picture.save(path, quality=88)
    return Image.open(path)


def cell_size(on_a_sheet, across):
    """Width and height of a cell when so many stand side by side."""
    return SHEET_PX[0]//across, SHEET_PX[1]//-(-on_a_sheet//across)


def sheet(cells, on_a_sheet):
    """The pictures with their numbers in the grid that shows upright and level ones largest."""
    across = max(range(1, on_a_sheet+1), key=lambda n: min(cell_size(on_a_sheet, n)))
    size = cell_size(on_a_sheet, across)
    result = Image.new("RGB", SHEET_PX, "white")
    draw = ImageDraw.Draw(result)
    for place, (number, picture) in enumerate(cells):
        x, y = place % across*size[0], place//across*size[1]
        picture = ImageOps.contain(picture, (size[0]-6, size[1]-6))
        result.paste(picture, (x+3, y+3))
        draw.text((x+10, y+6), number, fill="red", stroke_fill="white", stroke_width=4, font_size=TITLE_PX)
    return result


def fill(study, name, waiting, rows, on_a_sheet):
    """Take photographs from those that wait until a sheet is full. Returns its cells, and the reason if a service refused on the way."""
    cells = []
    while waiting and len(cells) < on_a_sheet:
        row = waiting[0]
        try:
            picture = preview_of(study, row)
        except Refused as reason:
            if reason.blocked:                          # after a limit it waits for another day
                row["outcome"] = UNAVAILABLE
                waiting.pop(0)
            return cells, reason
        except (OSError, ValueError) as error:
            print(row["number"], "cannot be had:", error)
            row["outcome"] = UNAVAILABLE
            waiting.pop(0)
            continue
        waiting.pop(0)
        fingerprint = fingerprint_of(picture)
        copy = earlier_copy(fingerprint, rows)
        row["fingerprint"] = fingerprint
        if copy:
            row["outcome"] = REPEAT+copy
            continue
        row["sheet"] = name
        cells.append((row["number"], picture))
    return cells, None


def main():
    """Build the next sheets."""
    study, looker = Path(sys.argv[1]), sys.argv[2]
    sheets, on_a_sheet = (int(value) for value in [*sys.argv[3:5], *("1", "24")[len(sys.argv[3:5]):]])
    rows, refused = read_list(study), None
    waiting = [row for row in rows if row["looker"] == looker and not row["sheet"] and not row["outcome"]]
    number = len({row["sheet"] for row in rows if row["looker"] == looker and row["sheet"]})
    (study/"sheets").mkdir(exist_ok=True)
    while sheets and waiting and not refused:
        name = f"{looker}-{number+1:03d}"
        cells, refused = fill(study, name, waiting, rows, on_a_sheet)
        if cells:
            sheet(cells, on_a_sheet).save(study/"sheets"/f"{name}.jpg", quality=88)
            print(f"SHEET {study/'sheets'/name}.jpg: {len(cells)} photographs, {cells[0][0]} to {cells[-1][0]}", flush=True)
        write_list(study, rows)
        number, sheets = number+1, sheets-1
    print(len(waiting), "more on the list for", looker)
    if refused:
        raise SystemExit(f"STOPPED: {refused}")


main()
