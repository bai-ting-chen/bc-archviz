"""Mend single places of a finished edit without a new image.

    uv run --no-project --with numpy --with scipy --with opencv-python python mend_bark.py <edit.json> <picture.png> <result.png> [<picture to take from.png>]

"take_from_px" of edit.json: places filled from another picture of the same tree and camera, such as the render or an earlier edit; the borders run
along dark furrows, light and hue stay those of the surroundings. "take_out_px": marks replaced by the bark just above or below, where its lines
fit best; "never_copy_px": flecks that would be seen twice. As in lay_in_bark.py every pixel changes by its share of bark."""
import sys

import cv2
import numpy as np
from scipy.ndimage import watershed_ift

from edit_facts import bark_share, bgr_of, blurred, broad_of, lab_of, picture_of, read_edit, report_changes, write_picture

STRIP = 1.5                             # the border is looked for between a place and this many times its size
TONE_PX, BORDER_SOFT_PX = 30, 1.
RING_PX = 6                             # round a mark, where the lines of both pieces are compared
UP_OR_DOWN_PX, SIDEWAYS_PX = range(18, 150), range(-5, 6)
MARK_TONE_PX, MARK_SOFT_PX = 14, 2.


def taken_from(picture, other, share, places):
    """The picture, Lab, with these places from another one. share: of bark in every pixel."""
    bark = share > .5
    y, x = np.mgrid[:bark.shape[0], :bark.shape[1]]
    away = np.min([np.hypot((x-cx)/half_width, (y-cy)/half_height) for cx, cy, half_width, half_height in places], axis=0)
    darkness = np.clip(200-3*np.minimum(*(blurred(i[..., 0], .8) for i in (picture, other))), 0, 255).astype(np.uint8)
    markers = np.where(away < 1, 2, np.where((away > STRIP) | ~bark, 1, 0)).astype(np.int16)
    place, around = (watershed_ift(darkness, markers) == 2) & bark, bark & (away > STRIP)
    other = other+broad_of(picture, around, TONE_PX)-broad_of(other, around, TONE_PX)
    taken = (blurred(place, BORDER_SOFT_PX)*share)[..., None]
    print(f"TAKEN from the other picture {place.sum()/bark.sum():.1%} of the bark")
    return picture*(1-taken)+other*taken


def crosses(box, others):
    """Whether a box touches one of the others."""
    return any(box[0] < o[2] and o[0] < box[2] and box[1] < o[3] and o[1] < box[3] for o in others)


def best_piece(relief, bark, box, avoided):
    """The way (right, down) to the piece of bark whose surroundings are most like those of the mark; None if there is none."""
    rows, columns = relief.shape
    left, top, right, bottom = max(box[0]-RING_PX, 0), max(box[1]-RING_PX, 0), min(box[2]+RING_PX, columns), min(box[3]+RING_PX, rows)
    ring = np.ones((bottom-top, right-left), bool)
    ring[box[1]-top:box[3]-top, box[0]-left:box[2]-left] = False
    here, on_bark = relief[top:bottom, left:right], bark[top:bottom, left:right]
    found = []
    for down in [sign*step for step in UP_OR_DOWN_PX for sign in (-1, 1)]:
        for across in SIDEWAYS_PX:
            piece = left+across, top+down, right+across, bottom+down
            inside = min(piece) >= 0 and piece[2] <= columns and piece[3] <= rows
            if not inside or crosses(piece, avoided):
                continue
            there = np.s_[piece[1]:piece[3], piece[0]:piece[2]]
            if (ring & on_bark).any() and not (on_bark & ~bark[there]).any():
                found.append((abs(relief[there]-here)[ring & on_bark].mean(), (across, down)))
    return min(found)[1] if found else None


def marks_taken_out(picture, share, marks, never_copied):
    """The picture, Lab, without these marks. share: of bark in every pixel."""
    bark = share > .5
    broad = blurred(picture, MARK_TONE_PX)
    result = picture.copy()
    for box in marks:
        way = best_piece(picture[..., 0]-broad[..., 0], bark, box, marks+never_copied)
        if way is None:
            print("MARK", box, "stays: no bark above or below fits")
            continue
        shift = np.float32([[1, 0, -way[0]], [0, 1, -way[1]]])
        piece = cv2.warpAffine(picture-broad, shift, bark.shape[::-1], borderMode=cv2.BORDER_REFLECT)+broad
        place = np.zeros(bark.shape, np.float32)
        place[box[1]:box[3], box[0]:box[2]] = 1
        filled = (np.clip(blurred(place, MARK_SOFT_PX), 0, 1)*share)[..., None]
        result = result*(1-filled)+piece*filled
        print("MARK", box, "filled from", way)
    return result


def main():
    """Mend the places that edit.json names."""
    facts, picture = read_edit(sys.argv[1]), picture_of(sys.argv[2])
    share, lab = bark_share(facts, picture), lab_of(picture)
    mended = lab
    if facts["take_from_px"]:
        if len(sys.argv) < 5:
            raise SystemExit("take_from_px needs the picture to take from as the last argument")
        mended = taken_from(mended, lab_of(picture_of(sys.argv[4])), share, facts["take_from_px"])
    mended = marks_taken_out(mended, share, facts["take_out_px"], facts["never_copy_px"])
    changed = (mended != lab).any(2)
    result = np.where(changed[..., None], np.rint(bgr_of(mended)), picture).astype(np.uint8)
    write_picture(sys.argv[3], result)
    report_changes(picture_of(facts["render"]), result, share)


main()
