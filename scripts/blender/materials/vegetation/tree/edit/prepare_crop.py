"""The two pictures the model gets: the trunk enlarged, and one sheet of the same size with photographs at exactly the scale its bark must have.

    uv run --no-project --with numpy --with opencv-python python prepare_crop.py <edit.json> <crop.jpg> <photos.jpg>

One sheet and not several photographs, because the model may resize every picture it gets; two of one size are resized alike."""
import sys

import numpy as np

from edit_facts import picture_of, read_edit, scaled, window, write_picture

EMPTY_GREY = 128


def photo_sheet(photos, shape):
    """The photographs' parts at their scale and places on a grey sheet."""
    sheet = np.full(shape, EMPTY_GREY, np.uint8)
    for photo in photos:
        part, (x, y) = scaled(picture_of(photo["file"])[window(photo["part_px"])], photo["scale"]), photo["at_px"]
        room = sheet[y:y+part.shape[0], x:x+part.shape[1]]
        if room.shape != part.shape:
            print(f"{photo['file'].name} is cut: it needs {part.shape[1]} x {part.shape[0]} px at {x}, {y}")
        room[:] = part[:room.shape[0], :room.shape[1]]
    return sheet


def main():
    """Write both pictures."""
    facts = read_edit(sys.argv[1])
    crop = scaled(picture_of(facts["render"])[window(facts["crop_px"])], facts["enlarged"])
    write_picture(sys.argv[2], crop)
    write_picture(sys.argv[3], photo_sheet(facts["photos"], crop.shape))
    print(f"CROP {crop.shape[1]} x {crop.shape[0]} px")


main()
