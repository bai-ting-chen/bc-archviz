"""One bark edit, described in edit.json. Every script of the edit reads it here; what each needs is in its own docstring.

Paths lie beside edit.json. Places count in pixels of the render:
- "render", "bark_mask": the picture, and the share of bark in each of its pixels (bark_mask.py)
- "crop_px": [left, top, width, height] of the trunk in the render; "enlarged": how many times it is enlarged for the model
- "runs_on_at": the sides of the crop where the tree goes on, of "top", "left", "right"
- "photos": photographs of the species' bark. Each {"file", "part_px": [left, top, width, height] in the photograph, "scale": what makes its bark
  as wide in pixels as that of the enlarged crop, "at_px": [x, y] on the sheet; "count_at": a place to count, in pixels of the photograph}
- "flat_pattern": true for smooth bark whose pattern is tone and not depth
- "leaf_green_over_red" (.13; more for green bark) and "palest_bark" (170; less for dark bark): what the model drew over our bark and is none
- "counted": what is counted across the wood, in words; "count_at": {name: place}, a place being [[x, y] on one edge of the wood, [x, y] on the
  other, how far the band runs along the wood]
- lists of places to mend: "take_from_px": [[x, y, half width, half height], ...]; "take_out_px", "never_copy_px": [[left, top, right, bottom], ...]

Only "render" is needed to begin with; the rest comes step by step."""
import json
from pathlib import Path

import cv2
import numpy as np

USUAL = {"photos": [], "counted": "", "enlarged": 1, "runs_on_at": [], "flat_pattern": False, "leaf_green_over_red": .13, "palest_bark": 170, "count_at": {}, "take_from_px": [], "take_out_px": [],
         "never_copy_px": []}


def read_edit(path):
    """The description of an edit, complete, with whole paths."""
    path = Path(path)
    facts = USUAL | json.loads(path.read_text(encoding="utf-8"))
    for name in {"render", "bark_mask"} & facts.keys():
        facts[name] = path.parent/facts[name]
    for photo in facts["photos"]:
        photo["file"] = path.parent/photo["file"]
    return facts


def picture_of(path):
    """An 8 bit BGR picture."""
    picture = cv2.imread(str(path))
    if picture is None:
        raise SystemExit(f"{path} is no picture that can be read")
    return picture


def bark_share(facts, picture):
    """The share of bark in every pixel of the render, 0 to 1."""
    mask = cv2.imread(str(facts["bark_mask"]), 0)
    if mask is None or mask.shape != picture.shape[:2]:
        raise SystemExit(f"{facts['bark_mask']} is missing or differs in size: mask and render come from one view")
    return mask.astype(np.float32)/255


def report_changes(render, result, share):
    """Say how much of the bark differs from the render, and that nothing else does."""
    changed = (result != render).any(2)
    print(f"CHANGED against the render: {(changed & (share > .5)).sum()/(share > .5).sum():.0%} of the bark; pixels where there is no bark:",
          int((changed & (share == 0)).sum()))


def write_picture(path, picture):
    """Write a picture, or say that it could not be written."""
    quality = [cv2.IMWRITE_JPEG_QUALITY, 93] if str(path).endswith(".jpg") else []
    if not cv2.imwrite(str(path), picture, quality):
        raise SystemExit(f"{path} could not be written")


def lab_of(picture):
    """L, a and b of a BGR picture of 0 to 255."""
    return cv2.cvtColor(picture.astype(np.float32)/255, cv2.COLOR_BGR2LAB)


def bgr_of(lab):
    """The way back, 0 to 255."""
    return np.clip(cv2.cvtColor(lab.astype(np.float32), cv2.COLOR_LAB2BGR)*255, 0, 255)


def scaled(picture, times):
    """A picture larger or smaller."""
    return cv2.resize(picture, None, fx=times, fy=times, interpolation=cv2.INTER_AREA if times < 1 else cv2.INTER_LANCZOS4)


def blurred(values, size_px):
    """Values smoothed over a distance."""
    return cv2.GaussianBlur(values.astype(np.float32), (0, 0), size_px)


def broad_of(lab, where, size_px):
    """Broad light and hue inside a mask, without what lies beside it."""
    weight = where.astype(np.float32)
    return blurred(lab*weight[..., None], size_px)/(blurred(weight, size_px)[..., None]+1e-4)


def window(box):
    """The part of a picture in a box of left, top, width, height."""
    left, top, width, height = box
    return np.s_[top:top+height, left:left+width]
