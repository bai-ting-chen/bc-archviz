"""Lay near leaves that were rendered again (near_places.py) into the linear picture of the finished scene. Only pixels that they cover change.

    uv run --no-project --with numpy --with scipy --with opencv-python --with openexr python lay_in_leaves.py <picture.exr> <folder of the places> <result.exr>

picture: linear light, before any grade, as rendered. The lightness of the leaves goes back towards that of the picture, their colour is their own, and
what stands behind and beside them stays as rendered.
<result>-share.png tells how much of each pixel is new, so that whatever is laid in later can stay behind the leaves."""
import json
from pathlib import Path
import sys

import cv2
import numpy as np
import OpenEXR
from scipy.ndimage import gaussian_filter, maximum_filter

RIM_PX, SOFT_PX = 3, 1.2                # how far past a leaf the new picture reaches, for the old one was blurred, and how soft
EDGE_PX, EDGE_FAR_PX, FAR_M = 12, 220, 9         # over which it runs out at a place's sides, for near leaves and for those farther than this
UNLIKE_STOPS = 1                        # where the renders differ this much a leaf has moved: there nothing is mixed, or old sky shines through it
LIGHTNESS_KEPT = .8                     # how far the middle lightness of the leaves goes back to that of the picture
ALL_LEAF = .9                           # share of a pixel from which it shows a leaf and nothing else
NEAR_BY_PX = 2                          # within which a leaf at the rim of another pixel takes its light
LEAST_PX = 2000                         # of leaves to measure a lightness on
LUMA = np.array([.2126, .7152, .0722], np.float32)


def read_channels(path, names):
    """Channels of an EXR side by side."""
    with OpenEXR.File(str(path), separate_channels=True) as file:
        found = file.channels()
        return np.dstack([found[name].pixels for name in names]).astype(np.float32)


def light_of_leaves(new, covered):
    """What the leaves alone add to every pixel. At a rim, where sky or wood shows too, a leaf has the light of the whole leaf pixels beside it."""
    whole = (covered > ALL_LEAF).astype(np.float32)
    if not whole.any():
        return new*covered[..., None]
    soft = lambda values: gaussian_filter(values, NEAR_BY_PX)
    weight = soft(whole)[..., None]
    beside = np.dstack([soft(new[..., channel]*whole) for channel in range(3)])/np.maximum(weight, 1e-6)
    leaf = np.where(weight > 1e-3, beside, np.median(new[whole > 0], 0))
    return np.where(whole[..., None] > 0, new, np.minimum(leaf*covered[..., None], new))


def lightness_matched(new, old, place, far_before, far_after):
    """The new leaves at the lightness of the old, those close by and those farther back each by their own median, measured where both pictures show such
    a leaf. Only the light of the leaves changes, so sky and wood beside and between them stay as rendered."""
    gains = np.ones(far_after.shape, np.float32)
    leaf_in_both = (place["before"] > ALL_LEAF) & (place["after"] > ALL_LEAF)
    for back in (True, False):
        measured = leaf_in_both & (far_before == back) & (far_after == back)
        if measured.sum() > LEAST_PX:
            gain = (np.median(old[measured]@LUMA)/np.median(new[measured]@LUMA))**LIGHTNESS_KEPT
            gains[far_after == back] = gain
            print(f"   lightness of the {'far' if back else 'near'} leaves times {gain:.2f}")
    return new+(gains-1)[..., None]*light_of_leaves(new, place["after"])


def share_of_new(covered, moved, far, open_sides):
    """How much of every pixel is new: the leaves with a soft rim, running out at those sides where the picture goes on. Leaves farther back go on
    outside the place, so they run out slowly."""
    share = np.clip(gaussian_filter(maximum_filter(np.minimum(covered*1.5, 1), 2*RIM_PX+1), SOFT_PX), 0, 1)
    edge_px = np.where(far & ~moved, EDGE_FAR_PX, EDGE_PX)
    height, width = share.shape
    y, x = np.mgrid[:height, :width]
    for away, is_open in zip((x, y, width-1-x, height-1-y), open_sides):
        if is_open:
            share = share*np.clip(away/edge_px, 0, 1)
    return share


def stops(first, second):
    """How far two pictures lie apart in every pixel, in doublings of light."""
    return np.abs(np.log2((first.mean(2)+1e-3)/(second.mean(2)+1e-3)))


def laid_in(old, place, open_sides):
    """One place with its new leaves, and how much of every pixel is new. old: the picture there. place: "light", "before", "after", "depth-before" and
    "depth-after" (near_places.py). open_sides: whether the picture goes on at the left, top, right and bottom."""
    far_before, far_after = ((place[f"depth-{when}"] > FAR_M) & (place[when] > .5) for when in ("before", "after"))
    covered = np.maximum(place["before"], place["after"])
    new = lightness_matched(place["light"], old, place, far_before, far_after)
    moved = maximum_filter(stops(new, old), 5) >= UNLIKE_STOPS
    share = share_of_new(covered, moved, far_before | far_after, open_sides)
    result = old+(new-old)*share[..., None]
    beside = (covered == 0) & (share > 0)
    if beside.any():
        apart = np.percentile(stops(result, old)[beside], [50, 95])
        print(f"   beside the leaves the result differs from the picture by {apart[0]:.2f} stops, 95% of it by less than {apart[1]:.2f}")
    return result, share


def main():
    """Lay in every place."""
    source, folder, out = (Path(argument) for argument in sys.argv[1:])
    picture, places = read_channels(source, "RGB"), json.loads((folder/"places.json").read_text())
    height, width = picture.shape[:2]
    if [width, height] != places["size_px"]:
        raise SystemExit(f"{source} is {width} x {height}, the places belong to a picture of {places['size_px']}")
    laid = np.zeros((height, width), np.float32)
    for number, (left, top, right, bottom) in enumerate(places["boxes_px"], 1):
        print("place", number)
        file, here = folder/f"{number}.exr", np.s_[top:bottom, left:right]
        place = {"light": read_channels(file, "RGB")} | {name: read_channels(file, [name])[..., 0] for name in ("before", "after", "depth-before", "depth-after")}
        picture[here], share = laid_in(picture[here], place, (left > 0, top > 0, right < width, bottom < height))
        laid[here] = np.maximum(laid[here], share)
    OpenEXR.File({"compression": OpenEXR.ZIP_COMPRESSION, "type": OpenEXR.scanlineimage}, {"RGB": picture.astype(np.float16)}).write(str(out))
    cv2.imwrite(str(out.with_name(f"{out.stem}-share.png")), np.rint(laid*65535).astype(np.uint16))
    print(f"laid in on {(laid > .5).mean():.1%} of the picture")


if __name__ == "__main__":
    main()
