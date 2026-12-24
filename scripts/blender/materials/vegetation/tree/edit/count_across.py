"""Compare the scale of the bark at the places "count_at" of edit.json: in the render, and in results laid into it.

    uv run --no-project --with numpy --with scipy --with opencv-python python count_across.py <edit.json> <strips.jpg> [<result.png> ...]

Writes the bark at every place as a straight strip, enlarged, the pictures below one another, to count by eye what "counted" names: strands,
patches, threads. For dark furrows it also prints the number counted by itself. A photograph is no picture of the same camera: it is measured at the
"count_at" of its own entry in "photos", brought to the render's scale."""
from pathlib import Path
import sys

import cv2
import numpy as np
from scipy.signal import find_peaks

from edit_facts import blurred, lab_of, picture_of, read_edit, scaled, write_picture

FURROWS = "dark furrows"                # the one feature that can be counted by lightness alone
SMOOTHING_PX, LEAST_DEPTH = .7, 5.      # a furrow is this much darker than the ridges on both sides, in steps of lightness of 100
STRIP_WIDTH_PX, GAP_PX, TITLE_PX = 1200, 6, 26


def strip_across(picture, place, step=1.):
    """The band across the wood, straightened: one row for each line across. place: both edges, and how far the band runs along the wood."""
    start, end, along_px = np.float32(place[0]), np.float32(place[1]), place[2]
    length = np.linalg.norm(end-start)
    across = (end-start)/length
    steps, offsets = np.meshgrid(np.arange(0, int(length), step, np.float32), np.arange(-along_px/2, along_px/2, step, np.float32))
    return cv2.remap(picture, start[0]+steps*across[0]-offsets*across[1], start[1]+steps*across[1]+offsets*across[0], cv2.INTER_CUBIC)


def furrows(picture, place):
    """Mean number of dark furrows on the lines across."""
    strip = strip_across(blurred(lab_of(picture)[..., 0], SMOOTHING_PX), place)
    return np.mean([len(find_peaks(-row, prominence=LEAST_DEPTH)[0]) for row in strip[::2]])


def titled(picture, text):
    """A strip at the width of the sheet with its title above."""
    height = round(picture.shape[0]*STRIP_WIDTH_PX/picture.shape[1])
    title = np.full((TITLE_PX, STRIP_WIDTH_PX, 3), 255, np.uint8)
    cv2.putText(title, text, (4, TITLE_PX-7), cv2.FONT_HERSHEY_SIMPLEX, .6, (0, 0, 0), 1, cv2.LINE_AA)
    return cv2.vconcat([title, cv2.resize(picture, (STRIP_WIDTH_PX, height), interpolation=cv2.INTER_CUBIC), np.full((GAP_PX, STRIP_WIDTH_PX, 3), 255, np.uint8)])


def main():
    """Write the strips and print what can be counted."""
    facts = read_edit(sys.argv[1])
    if not facts["count_at"]:
        raise SystemExit("count_at in edit.json names no place")
    pictures = [("render", picture_of(facts["render"])), *(("/".join(Path(path).parts[-2:]), picture_of(path)) for path in sys.argv[3:])]
    if len({picture.shape for _, picture in pictures}) > 1:
        raise SystemExit("only pictures laid into this render can be compared at its places; photographs have a count_at of their own")
    wood = [(name, title, picture, place) for name, place in facts["count_at"].items() for title, picture in pictures]
    for photo in (photo for photo in facts["photos"] if "count_at" in photo):
        times, place = photo["scale"]/facts["enlarged"], photo["count_at"]
        wood.append(("photograph", photo["file"].name, scaled(picture_of(photo["file"]), times), [np.multiply(end, times) for end in place[:2]]+[place[2]*times]))
    for name, title, picture, place in wood:
        found = f", {furrows(picture, place):.0f} {FURROWS}" if facts["counted"] == FURROWS else ""
        print(f"COUNT {name}, {title}: {np.hypot(*np.subtract(place[1], place[0])):.0f} px wide{found}")
    write_picture(sys.argv[2], cv2.vconcat([titled(strip_across(picture, place), f"{name}: {title}") for name, title, picture, place in wood]))


main()
