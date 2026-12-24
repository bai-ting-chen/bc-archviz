"""Seamless bark picture of a smooth trunk, sewn together from patches of one real photograph, with its normal map.

    uv run --no-project --with numpy --with pillow --with scipy python photo_skin.py <library/local/photo-bark-species>

The folder holds source-photo.jpg, its source in meta.json, and photo.json with what was read off the upright photo:
- "name": of the two pictures, <name>_Trunk_01_albedo.jpg and _normal.jpg, as bark_skin.py reads them
- "edges_px": [row, left edge, right edge] of the trunk, from top to foot; two rows for a straight trunk, more for a bent one
- "arc_deg": how much of the trunk, seen from its middle, is sharp enough to use, usually 100
- "girths_high": height of the picture in girths of the stem, usually 2; twice as much for skin_turns 2, or the same place comes back too soon
- "left_out": [left, top, right, foot] of places that must not be used, in shares of the unrolled photo, which the first run writes as unrolled.jpg
One tree only: patches of two trees side by side look like patchwork, even with matched tones and hue.
Nothing is drawn: every pixel comes from the photo, only its light is evened out. The picture goes once round the stem.
"""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageOps
from scipy.fft import irfft2, next_fast_len, rfft2
from scipy.ndimage import gaussian_filter, map_coordinates, minimum_filter1d

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from materials.vegetation.tree.bark.bark_patterns import PICTURE_LEAN       # the shader turns every skin by this; sewn in the other way, marks stand upright

WIDTH_PX = 2048                                 # once round the stem
EVEN_LIGHT, EVEN_HUE = .15, .12                 # of the girth: light and hue that change more slowly than this are taken out
HUE_KEPT = .25                                  # share of the slow change of hue that stays
PATCH_PX, OVERLAP_PX = (320, 720), (120, 240)   # width and height
COARSE = 4                                      # the search for the next patch works on a picture this many times smaller
CHOICES, USED_AGAIN = 4, .2                     # how many of the best patches are drawn from; cost of using a place again
SCAR_SHARE, SCAR_COST, SCAR_RARE = .02, 6, .5   # darkest share of the photo, taken as scars; what they cost more when repeated, and from the start
SEAM_SOFT_PX = 3
STRAND_PX, WRINKLE_PX = (5, 60), (1, 5)         # sizes that count as strands and as fine wrinkles
STRAND_SLOPE, WRINKLE_SLOPE = .055, .045        # spread of the slopes in the normal map; twice as much looked like driftwood on a 14 cm stem
MEAN_COLOUR = .18, .17, .145                    # of the finished picture; the shader brings it to the tree's "bark_colour"
LUMINANCE = np.array([.2126, .7152, .0722])


def unrolled(pixels, edges_px, arc_deg):
    """The front of a round trunk as a flat sheet, in girth pixels."""
    rows = np.arange(pixels.shape[0])
    at_row, *sides = np.transpose(edges_px)
    left, right = (np.interp(rows, at_row, side) for side in sides)
    middle, radius = (left+right)/2, (right-left)/2
    half = np.radians(arc_deg/2)
    angle = np.linspace(-half, half, int(2*half*radius.mean()))
    columns = middle[:, None]+radius[:, None]*np.sin(angle)
    at = np.broadcast_to(rows[:, None], columns.shape), columns
    return np.dstack([map_coordinates(pixels[..., k], at, order=1) for k in range(3)]), arc_deg/360


def sheet(path, facts):
    """The photograph as logarithmic colour with even light, at the size of the final picture."""
    pixels = np.asarray(ImageOps.exif_transpose(Image.open(path)).convert("RGB"), np.float32)
    pixels, turn = unrolled(pixels, facts["edges_px"], facts["arc_deg"])
    scale = WIDTH_PX*turn/pixels.shape[1]
    size = int(pixels.shape[1]*scale), int(pixels.shape[0]*scale)
    small = Image.fromarray(pixels.clip(0, 255).astype(np.uint8)).resize(size, Image.LANCZOS)
    small.save(path.with_name("unrolled.jpg"), quality=92)
    small = np.asarray(small, np.float32)
    colour = np.log(np.maximum((small/255)**2.2, .002))
    light = colour@LUMINANCE
    hue = colour-light[..., None]
    light = light-gaussian_filter(light, EVEN_LIGHT*WIDTH_PX, mode="nearest")
    slow = gaussian_filter(hue, (EVEN_HUE*WIDTH_PX, EVEN_HUE*WIDTH_PX, 0), mode="nearest")
    print(path.name, "covers", round(turn, 2), "of the girth, sheet", size, "light spread", round(float(light.std()), 2), flush=True)
    return light[..., None]+hue-(1-HUE_KEPT)*(slow-slow.mean((0, 1)))


def leaning(flat, shut, height_px):
    """A sheet whose upright marks lean as the shader will turn them back, and the places in it that must not be used."""
    rows = np.arange(flat.shape[0])
    shift = (PICTURE_LEAN*WIDTH_PX/height_px*rows[::-1]).round().astype(int)
    columns = np.arange(flat.shape[1]+shift.max())-shift[:, None]
    outside = (columns < 0) | (columns >= flat.shape[1])
    columns = columns.clip(0, flat.shape[1]-1)
    return flat[rows[:, None], columns], outside | shut[rows[:, None], columns]


def seam(cost):
    """For every row the column where the cheapest path from top to foot runs."""
    total = cost.copy()
    for row in range(1, len(total)):
        total[row] += minimum_filter1d(total[row-1], 3, mode="nearest")
    path = [int(total[-1].argmin())]
    for row in range(len(total)-2, -1, -1):
        low = max(path[-1]-1, 0)
        path.append(low+int(total[row, low:path[-1]+2].argmin()))
    return np.array(path[::-1])


def side_mask(difference, overlap):
    """1 where the new patch shows, for an overlap along its left side."""
    mask = np.ones(difference.shape, np.float32)
    mask[:, :overlap] = np.arange(overlap) > seam(difference[:, :overlap])[:, None]
    return mask


class PatchSearch:
    """How well every place of every sheet fits the known part of a patch, all sheets at once."""
    def __init__(self, sheets, patch):
        self.patch = patch
        self.places = [tuple(size-side+1 for size, side in zip(s.shape, patch)) for s in sheets]
        self.frame = [next_fast_len(max(s.shape[axis] for s in sheets)+patch[axis], True) for axis in (0, 1)]
        self.colour = [rfft2(s, self.frame, axes=(0, 1)) for s in sheets]
        self.power = [rfft2((s**2).sum(2), self.frame) for s in sheets]

    def errors(self, old, known):
        mask, wanted = np.conj(rfft2(known, self.frame)), np.conj(rfft2(known[..., None]*old, self.frame, axes=(0, 1)))
        for power, colour, (rows, columns) in zip(self.power, self.colour, self.places):
            fit = irfft2(power*mask-2*(colour*wanted).sum(2), self.frame)[:rows, :columns]
            yield (fit+(known[..., None]*old**2).sum())/max(known.sum(), 1)


def sewn(flat, left_out, height_px, random):
    """A picture without borders, sewn from patches along their least visible lines."""
    canvas, filled = np.zeros((height_px, WIDTH_PX, 3), np.float32), np.zeros((height_px, WIDTH_PX), bool)
    shut = np.zeros(flat.shape[:2], bool)
    for left, top, right, foot in left_out:
        shut[int(top*len(shut)):int(foot*len(shut)), int(left*shut.shape[1]):int(right*shut.shape[1])] = True
    sheets, shuts = zip(leaning(flat, shut, height_px), leaning(flat[:, ::-1], shut[:, ::-1], height_px))
    coarse = [s[:s.shape[0]//COARSE*COARSE, :s.shape[1]//COARSE*COARSE].reshape(s.shape[0]//COARSE, COARSE, -1, COARSE, 3).mean((1, 3)) for s in sheets]
    marks = [gaussian_filter((c@LUMINANCE < np.quantile(c@LUMINANCE, SCAR_SHARE)).astype(np.float32), 8) for c in coarse]
    known_again = [1+SCAR_COST*m/m.max() for m in marks]                       # the eye finds scars again first
    used = [SCAR_RARE*(again-1) for again in known_again]
    for places, closed in zip(used, shuts):
        places[closed[::COARSE, ::COARSE][:places.shape[0], :places.shape[1]]] = 50
    counts = [0]*len(sheets)
    (wide, tall), (over_x, over_y) = PATCH_PX, OVERLAP_PX
    search = PatchSearch(coarse, (tall//COARSE, wide//COARSE))
    columns, rows = -(-WIDTH_PX//(wide-over_x)), -(-height_px//(tall-over_y))
    for number in range(columns*rows):
        left = number % columns*WIDTH_PX//columns//COARSE*COARSE
        top = (number//columns*height_px//rows+(number % columns*tall*2//5) % (height_px//rows))//COARSE*COARSE    # shifted columns
        place = np.ix_(np.arange(top, top+tall) % height_px, np.arange(left, left+wide) % WIDTH_PX)
        old, known = canvas[place], filled[place]
        old_small, known_small = old[::COARSE, ::COARSE], known[::COARSE, ::COARSE].astype(np.float32)
        found = []
        for k, error in enumerate(search.errors(old_small, known_small)):
            sums = np.pad(used[k], ((1, 0), (1, 0))).cumsum(0).cumsum(1)
            high, broad = search.patch
            again = (sums[high:, broad:]-sums[:-high, broad:]-sums[high:, :-broad]+sums[:-high, :-broad])/(high*broad)
            error = error+USED_AGAIN*again
            best = np.argpartition(error, 200, axis=None)[:200]
            for at in best[np.argsort(error.flat[best])][::20]:                 # neighbours are nearly the same patch
                found.append((float(error.flat[at]), k, *np.unravel_index(at, error.shape)))
        found.sort()
        _, k, row, column = found[random.integers(min(CHOICES, len(found)))] if number else found[random.integers(len(found))]
        used[k][row:row+tall//COARSE, column:column+wide//COARSE] += known_again[k][row:row+tall//COARSE, column:column+wide//COARSE]
        counts[k] += 1
        new = sheets[k][row*COARSE:row*COARSE+tall, column*COARSE:column*COARSE+wide]
        difference = np.where(known, ((new-old)**2).sum(2), 0.)
        mask = np.ones((tall, wide), np.float32)
        if known[:, :over_x//2].mean() > .5:
            mask = np.minimum(mask, side_mask(difference, over_x))
        if known[:, -over_x//2:].mean() > .5:
            mask = np.minimum(mask, side_mask(difference[:, ::-1], over_x)[:, ::-1])
        if known[:over_y//2].mean() > .5:
            mask = np.minimum(mask, side_mask(difference.T, over_y).T)
        if known[-over_y//2:].mean() > .5:
            mask = np.minimum(mask, side_mask(difference[::-1].T, over_y).T[::-1])
        mask = np.where(known, gaussian_filter(mask, SEAM_SOFT_PX), 1.)[..., None]
        canvas[place], filled[place] = old+(new-old)*mask, True
    print("patches", columns*rows, "from the photo and its mirror", counts, "all filled", bool(filled.all()), flush=True)
    return canvas


def slopes(light):
    """Slopes of a height in which pale strands stand out and dark gaps and wrinkles lie deeper."""
    def band(low_px, high_px):
        return gaussian_filter(light, low_px, mode="wrap")-gaussian_filter(light, high_px, mode="wrap")
    result = 0
    for sizes_px, spread in ((STRAND_PX, STRAND_SLOPE), (WRINKLE_PX, WRINKLE_SLOPE)):
        height = np.tanh(band(*sizes_px)/(2*band(*sizes_px).std()))             # a scar is not a pit
        slope = np.stack([(np.roll(height, -1, axis)-np.roll(height, 1, axis))/2 for axis in (1, 0)], 2)
        result = result+slope/slope.std()*spread
    return result


def main():
    """Sew the picture of one folder and write it with its normal map."""
    folder = Path(sys.argv[1])
    facts = json.loads((folder/"photo.json").read_text("utf8"))
    flat = sheet(folder/"source-photo.jpg", facts)
    picture = sewn(flat, facts["left_out"], facts.get("girths_high", 2)*WIDTH_PX, np.random.default_rng(4))
    picture *= (flat@LUMINANCE).std()/(picture@LUMINANCE).std()                 # the search prefers calm places; the photo's contrast comes back
    across, down = np.moveaxis(slopes(picture@LUMINANCE), 2, 0)
    normal = np.dstack([-across, down, np.ones_like(across)])                   # green points up, as in Maxtree's maps
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    albedo = np.exp(picture-picture.mean((0, 1))+np.log(MEAN_COLOUR))
    for kind, values in (("albedo", albedo.clip(0, 1)**(1/2.2)*255+.5), ("normal", (normal*127.5+128).clip(0, 255))):
        Image.fromarray(values.astype(np.uint8)).save(folder/f"{facts['name']}_Trunk_01_{kind}.jpg", quality=95, subsampling=0)


if __name__ == "__main__":
    main()
