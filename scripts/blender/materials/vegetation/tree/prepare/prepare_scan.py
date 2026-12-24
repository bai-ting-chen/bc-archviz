"""Number the plates of a ridged bark scan, join some neighbours into wide plates and break the long ones into blocks, so that the
shader can give every block its own tone, height and roughness.

    uv run --no-project --with numpy --with pillow --with scipy python prepare_scan.py <scan folder> [shortest longest]

The two numbers are the length of a block against the width of its plate: 1.5 and 5 where ridges break often, 3 and 8 where they run on.
Writes three pictures in <scan folder>/derived:
- wide-blocks.png: red and green hold one random number per block. Blue tells in which tile the middle of the block lies, as
  40*(3*row+column) with 0, 1, 2 for the tile before, the same and the next, so a block that crosses the edge of the picture
  keeps one number. Alpha is 1 on the breaks across the plates, which scans show too faintly.
- wide-outlines.png: red is 1 on the outline of the plates, green is 1 on grooves inside a wide plate, which the shader closes.
  Blue tells how deep a groove would like to be, from -3 to 3 deviations as 0 to 255. It follows lines that run on from plate to
  plate, so that a deep furrow swells and fades slowly over many plates instead of ending at one. Alpha is the cross section of
  a furrow along these lines, 1 at its floor.
- block-centres.png: how far the middle of the block lies to the right (red and green) and up (blue and alpha), in tiles from
  -.5 to .5, each as a high and a low byte. Colour that is read at the middle of a block belongs to the whole block.
"""
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from materials.vegetation.tree.bark.scan_files import RIDGE_COUNT_SHARE, scan_maps

WIDTH_PX = 2048
SMOOTHING = .07, .045                   # along and across the grain, in ridge widths, before plates are told apart
SHALLOW_DIP = .5                        # two tops with a shallower dip between them, in spreads of the height, are one plate

OUTLINE_RIDGES = .07                    # half width of the cracks round the plates
WIDE_SHARE, THIRD_SHARE = .3, .4        # share of the bark in plates two or three ridges wide, and how many of them take a third ridge
SIDE_BY_SIDE = .45                      # neighbours join when they lie beside each other over this share of the shorter one
CLOSED_RIDGES = .22, .42                # a groove inside a wide plate is closed up to here, and untouched from here
LINE_OFF_GROOVE, LINE_SIDEWAYS = 3., .5   # what a groove line pays for leaving the borders of the plates, and for each step aside
LINE_KEEPS_OFF = .45                    # lines stay this far apart
LINE_FADES_OFF, LINE_FADES_OVER = 2.5, 1.1  # deviations a line loses where it crosses a plate, so that no furrow cuts through one, and over
                                        # which length: a furrow runs out, it does not end like a slot
LINE_SWELL = 10., .75                    # length over which the depth along a line changes, and its part; the rest is the line's own
FURROW_HALF_WIDTH = .22                 # of a furrow, from its floor to its edge
FURROW_CHANGES = .4, (.9, .15)          # how much that width changes, and over which lengths
BREAK_RIDGES = .13                      # half width of the breaks across a plate, so that they show at the distance of a whole tree
BREAK_OPENS = .45, (.12, .03)           # how much that width changes along a break, and the lengths of the changes, in ridge widths
BLOCK_WIDTHS = 1.5, 5.                  # length of a block against the width of its plate, shortest and longest
WHOLE_PLATES = .3                       # share of the plates that stay whole
FAINT_CRACK_WEIGHT = 1.                 # pull of the scan's own faint cross cracks on a break, against pure chance
LONG_BREAKS = .5, 3., 6., 3.            # breaks that run over several plates: how many per 100 square ridges, shortest and longest
                                        # in ridge widths, and their pull
RAGGED_RIDGES = (.12, .45), (.05, .12), (.025, .035)  # how far a break strays from a straight line, and the length of the strays
TILT = .18                              # steepest rise of a break across its plate
HAIRLINES, HAIRLINE_STRENGTH = .8,  (.2, .45)            # share of the breaks that are hairlines, and their strength against a full one
BREAK_COST = 1.4                         # a break must pull more than this, so that blocks are not all as short as they may be


def height_map(folder):
    """The height of a scan at the working width, from 0 to 1."""
    with Image.open(scan_maps(folder)["Displacement"]) as picture:
        size = WIDTH_PX, round(picture.height*WIDTH_PX/picture.width)
        values = np.asarray(picture)
        values = values[..., 0] if values.ndim == 3 else values
        values = values.astype(np.float32)/(255 if values.dtype == np.uint8 else 65535)
        return np.asarray(Image.fromarray(values).resize(size, Image.BOX))


def ridge_width_px(height):
    """Mean distance from one ridge to the next, counted across the scan."""
    level = height-ndimage.gaussian_filter1d(height, height.shape[1]/8, axis=1, mode="wrap")
    limit = RIDGE_COUNT_SHARE*level.std()
    counts = []
    for row in level[::8]:
        side = np.where(row > limit, 1, np.where(row < -limit, -1, 0))
        settled = side[side != 0]
        counts.append(np.sum((settled[1:] == 1) & (settled[:-1] == -1)))
    return height.shape[1]/np.mean(counts)


def climbed_tops(height):
    """For every pixel the number of the top it reaches by always climbing to the highest neighbour. The picture tiles."""
    rows, columns = height.shape
    index = np.arange(height.size).reshape(height.shape)
    best, target = height.copy(), index.copy()
    for down in (-1, 0, 1):
        for right in (-1, 0, 1):
            other = np.roll(height, (down, right), (0, 1))
            higher = other > best
            best[higher] = other[higher]
            target[higher] = np.roll(index, (down, right), (0, 1))[higher]
    target = target.ravel()
    while True:
        further = target[target]
        if np.array_equal(further, target):
            break
        target = further
    tops, labels = np.unique(target, return_inverse=True)
    return labels.reshape(height.shape), height.ravel()[tops]


def joined_plates(labels, tops, height, dip):
    """Join plates across the highest passes first, as long as the dip below the lower top is shallow."""
    passes = []
    for axis in (0, 1):
        other, beside = np.roll(labels, -1, axis), np.roll(height, -1, axis)
        border = labels != other
        low, high = np.minimum(labels, other)[border], np.maximum(labels, other)[border]
        passes.append(np.stack([low, high, np.minimum(height, beside)[border]], 1))
    passes = np.concatenate(passes)
    parent, top = np.arange(len(tops)), tops.copy()

    def root(plate):
        while parent[plate] != plate:
            parent[plate] = parent[parent[plate]]
            plate = parent[plate]
        return plate

    for low, high, level in passes[np.argsort(-passes[:, 2])]:
        a, b = root(int(low)), root(int(high))
        if a != b and min(top[a], top[b])-level < dip:
            if top[a] < top[b]:
                a, b = b, a
            parent[b] = a
    _, joined = np.unique([root(plate) for plate in range(len(tops))], return_inverse=True)
    return joined[labels]


def middles(labels):
    """Middle of every plate, also of those that cross the edge of the picture, in pixels."""
    found = []
    count = np.bincount(labels.ravel())
    for axis, size in enumerate(labels.shape):
        turn = np.arange(size)*2*np.pi/size
        turn = np.broadcast_to(turn[:, None] if axis == 0 else turn, labels.shape).ravel()
        angle = np.arctan2(np.bincount(labels.ravel(), np.sin(turn))/count, np.bincount(labels.ravel(), np.cos(turn))/count)
        found.append(angle % (2*np.pi)*size/(2*np.pi))
    return np.stack(found, 1)


def outlines(labels, width_px):
    """1 on the borders between plates, falling to 0 within the given distance."""
    border = np.zeros(labels.shape, bool)
    for axis in (0, 1):
        border |= labels != np.roll(labels, 1, axis)
    return np.clip(1-distance_to(border, 4*width_px)/width_px, 0, 1)


def joined_neighbours(labels):
    """Join plates that lie side by side into wide ones. Returns the new numbers."""
    random = np.random.default_rng(4)
    count, area = labels.max()+1, np.bincount(labels.ravel())
    beside = np.roll(labels, -1, 1)
    border = labels != beside
    pairs, rows_beside = np.unique(np.sort(np.stack([labels[border], beside[border]], 1), 1), axis=0, return_counts=True)
    neighbours = [[] for _ in range(count)]
    for (a, b), rows in zip(pairs, rows_beside):
        neighbours[a].append((rows, b))
        neighbours[b].append((rows, a))
    length = np.array([len(rows) for rows in np.split(*rows_of(labels))])
    group, joined_area = np.arange(count), 0
    for plate in random.permutation(count):
        if joined_area > WIDE_SHARE*labels.size:
            break
        if group[plate] != plate or np.sum(group == plate) > 1:
            continue
        members = [plate]
        for _ in range(1+(random.random() < THIRD_SHARE)):
            free = [(rows, other) for member in members for rows, other in neighbours[member]
                    if other not in members and group[other] == other and np.sum(group == other) == 1
                    and rows > SIDE_BY_SIDE*min(length[member], length[other])]
            if free:
                members.append(max(free)[1])
        if len(members) > 1:
            group[members] = plate
            joined_area += area[members].sum()
    return np.unique(group, return_inverse=True)[1].ravel()[labels]


def rows_of(labels):
    """The rows each plate touches, one after another, and where to split them."""
    rows = np.unique(labels*labels.shape[0]+np.arange(labels.shape[0])[:, None])
    return rows, np.cumsum(np.bincount(rows//labels.shape[0]))[:-1]


def distance_to(border, reach_px):
    """Distance to the nearest marked pixel, right up to the given reach across the edges of the tile."""
    margin = round(reach_px)+1
    return ndimage.distance_transform_edt(~np.pad(border, margin, mode="wrap"))[margin:-margin, margin:-margin]


def closed_grooves(labels, wide, ridge):
    """1 on the borders between plates that are now one."""
    border = np.zeros(labels.shape, bool)
    for axis in (0, 1):
        border |= (labels != np.roll(labels, 1, axis)) & (wide == np.roll(wide, 1, axis))
    inside, outside = (size*ridge for size in CLOSED_RIDGES)
    return np.clip((outside-distance_to(border, 2*outside))/(outside-inside), 0, 1)


def groove_lines(border, valley, ridge):
    """Lines from the top of the tile to the bottom, about one per ridge, that follow the grooves from plate to plate.
    Returns the number of the line at its pixels, -1 elsewhere, and where the borders are."""
    random = np.random.default_rng(5)
    rows, columns = border.shape
    on_groove = np.clip(1-distance_to(border, .3*ridge)/(.12*ridge), 0, 1)
    cost = LINE_OFF_GROOVE*(1-on_groove)+1-.8*valley/valley.max()+.1*random.random(border.shape)
    lines, apart_px = np.full(border.shape, -1), round(LINE_KEEPS_OFF*ridge)
    near = np.arange(-apart_px, apart_px+1)
    for number in range(round(columns/ridge)):
        total, came = cost[0].copy(), np.zeros(border.shape, np.int8)
        for row in range(1, rows):
            choice = np.stack([np.roll(total, 1)+LINE_SIDEWAYS, total, np.roll(total, -1)+LINE_SIDEWAYS])
            came[row] = choice.argmin(0)-1
            total = choice.min(0)+cost[row]
        column = int(total.argmin())
        for row in range(rows-1, -1, -1):
            lines[row, column] = number
            cost[row, (column+near) % columns] += 4*LINE_OFF_GROOVE
            column = (column+int(came[row, column])) % columns
    return lines, on_groove


def furrows(lines, on_groove, ridge):
    """How deep each place's nearest line would like to be, in deviations, and the cross section of a furrow along the lines."""
    random = np.random.default_rng(6)
    rows, columns = lines.shape
    length, part = LINE_SWELL
    swell = ndimage.gaussian_filter1d(random.standard_normal((rows, lines.max()+1)), .5*length*ridge, axis=0, mode="wrap")
    wish = part*swell/swell.std()+(1-part**2)**.5*random.standard_normal(lines.max()+1)
    crossing = np.zeros(wish.shape)
    row, column = np.nonzero(lines >= 0)
    crossing[row, lines[row, column]] = 1-on_groove[row, column]
    wish -= LINE_FADES_OFF*np.clip(4*ndimage.gaussian_filter1d(crossing, LINE_FADES_OVER*ridge, axis=0, mode="wrap"), 0, 1)
    margin = round(1.5*ridge)
    padded = np.pad(lines, margin, mode="wrap")
    distance, (row, column) = ndimage.distance_transform_edt(padded < 0, return_indices=True)
    inner = np.s_[margin:-margin, margin:-margin]
    wish = ndimage.gaussian_filter(wish[(row[inner]-margin) % rows, padded[row[inner], column[inner]]], (.5*ridge, .06*ridge), mode="wrap")
    change, lengths = FURROW_CHANGES
    width_px = FURROW_HALF_WIDTH*ridge*np.clip(1+change*sum(wavy(random, lines.shape, size*ridge) for size in lengths)/len(lengths)**.5, .35, 2)
    section = np.clip(1-distance[inner]/width_px, 0, 1)
    return wish, section*section*(3-2*section)


def wavy(random, shape, size_px):
    """Smooth noise of deviation 1 that tiles."""
    noise = ndimage.gaussian_filter(random.standard_normal(shape), size_px, mode="wrap")
    return noise/noise.std()


def long_breaks(random, shape, ridge):
    """Pull towards lines that cross several plates."""
    per_area, shortest, longest, pull = LONG_BREAKS
    rows, columns = shape
    found = np.zeros(shape, np.float32)
    for _ in range(round(per_area*rows*columns/ridge**2/100)):
        row, start = random.integers(rows), random.integers(columns)
        found[row, np.arange(start, start+round(random.uniform(shortest, longest)*ridge)) % columns] = 1
    # A plate may break a little above or below the line.
    near = ndimage.gaussian_filter1d(found, .12*ridge, axis=0, mode="wrap")
    return pull*near/max(near.max(), 1e-9)


def break_rows(wanted, shortest, longest):
    """Rows where a plate breaks: the best sum of pulls with every block between the shortest and the longest length."""
    best, before = np.full(len(wanted), -np.inf), np.full(len(wanted), -1)
    for row in range(shortest, len(wanted)):
        reach = best[max(row-longest, 0):row-shortest+1]
        if row <= longest:
            best[row] = 0
        if len(reach) and reach.max() > best[row]:
            before[row] = max(row-longest, 0)+int(reach.argmax())
            best[row] = reach.max()
        best[row] += wanted[row]
    ends = best[max(len(wanted)-longest, 0):max(len(wanted)-shortest+1, 1)]
    if not np.isfinite(ends).any():
        return []
    row, rows = max(len(wanted)-longest, 0)+int(ends.argmax()), []
    while row >= 0:
        rows.append(row)
        row = before[row]
    return rows[::-1]


def broken_plates(labels, height, ridge, block_widths):
    """Number the blocks between the breaks across each plate, and give the strength of the break at every block's start."""
    random = np.random.default_rng(2)
    rows = height.shape[0]
    count = labels.max()+1
    straight = (np.arange(rows)[:, None]-middles(labels)[labels, 0]+rows/2) % rows
    line = straight+sum(reach*ridge*wavy(random, height.shape, size*ridge) for reach, size in RAGGED_RIDGES)
    across = np.arange(height.shape[1])-middles(labels)[labels, 1]
    across = (across+height.shape[1]/2) % height.shape[1]-height.shape[1]/2
    line = np.clip(line+random.uniform(-TILT, TILT, count)[labels]*across, 0, rows-1)
    faint = ndimage.gaussian_filter1d(height, .25*ridge, axis=0, mode="wrap")-ndimage.gaussian_filter(height, .03*ridge, mode="wrap")
    pull = FAINT_CRACK_WEIGHT*np.maximum(faint, 0)/faint.std()+long_breaks(random, height.shape, ridge)
    place = labels.ravel()*rows+line.astype(int).ravel()
    pixels = np.bincount(place, minlength=count*rows).reshape(count, rows)
    pulls = np.bincount(place, pull.ravel(), count*rows).reshape(count, rows)/np.maximum(pixels, 1)
    first_block, breaks = np.zeros((count, rows), int), 0
    for plate in range(count):
        filled = np.flatnonzero(pixels[plate] > .1*ridge)
        if not len(filled):
            continue
        start, stop = filled[0], filled[-1]+1
        width = pixels[plate].sum()/(stop-start)
        if random.random() < WHOLE_PLATES:
            continue
        # Every plate has a usual length of its own, or all blocks together would look like one mesh.
        low, high = block_widths
        usual = low*(high/low)**random.random()
        shortest, longest = (max(round(share*width), 2) for share in (max(low, .7*usual), min(high, 1.6*usual)))
        chance = random.uniform(0, 1, stop-start)
        for row in break_rows(ndimage.gaussian_filter1d(pulls[plate, start:stop], .04*ridge)+chance-BREAK_COST, shortest, longest):
            first_block[plate, start+row] = 1
            breaks += 1
    first_block[:, 0] = 1
    numbers = np.cumsum(first_block.ravel()).reshape(count, rows)-1
    return numbers[labels, line.astype(int)], breaks


def crossing_breaks(labels, blocks, ridge):
    """1 along the breaks across the plates, each with its own strength; the borders between plates stay 0."""
    random = np.random.default_rng(3)
    count = blocks.max()+1
    strength = np.where(random.random(count) < HAIRLINES, random.uniform(*HAIRLINE_STRENGTH, count), random.uniform(.8, 1, count))
    border = np.zeros(labels.shape, bool)
    for axis in (0, 1):
        for step in (1, -1):
            border |= (labels == np.roll(labels, step, axis)) & (blocks != np.roll(blocks, step, axis))
    width_px = BREAK_RIDGES*ridge
    distance = distance_to(border, 4*width_px)
    change, lengths = BREAK_OPENS
    strength = ndimage.uniform_filter(strength[blocks], round(width_px), mode="wrap")
    width_px = width_px*(.35+.65*strength)*np.clip(1+change*sum(wavy(random, labels.shape, size*ridge) for size in lengths)/len(lengths)**.5, .2, 2)
    # Level floor, steep walls.
    return np.clip((1-distance/width_px)*2, 0, 1)*strength


def numbered(labels, alpha):
    """Random numbers of every plate, the tile its middle lies in, and a fourth channel, as an 8 bit picture."""
    count = labels.max()+1
    numbers = np.random.default_rng(1).integers(0, 256, (count, 2), dtype=np.uint8)[labels]
    middle = middles(labels)
    rows, columns = labels.shape
    down = np.round((np.arange(rows)[:, None]-middle[labels, 0])/rows).astype(int)         # 1: the middle lies in the tile below
    right = np.round((np.arange(columns)-middle[labels, 1])/columns).astype(int)
    # Picture rows run down, the shader's tiles run up.
    step = 40*(3*np.clip(1-down, 0, 2)+np.clip(right+1, 0, 2))
    return np.dstack([numbers, step.astype(np.uint8), (255*alpha).round().astype(np.uint8)])


def block_centres(blocks):
    """Way from every pixel to the middle of its block, in tiles, as two bytes each."""
    middle = middles(blocks)
    channels = []
    for axis, size in ((1, blocks.shape[1]), (0, blocks.shape[0])):
        here = np.arange(size) if axis else np.arange(size)[:, None]
        away = ((middle[blocks, axis]-here)/size+.5) % 1-.5
        value = np.round(((away if axis else -away)+.5)*65535).astype(np.uint16)        # picture rows run down, the shader's tiles run up
        channels += [value >> 8, value & 255]
    return np.dstack(channels).astype(np.uint8)


def prepared_pictures(height, block_widths=BLOCK_WIDTHS):
    """All pictures the shader needs of a scan, by name."""
    ridge = ridge_width_px(height)
    smooth = ndimage.gaussian_filter(height, [size*ridge for size in SMOOTHING], mode="wrap")
    labels = joined_plates(*climbed_tops(smooth), smooth, SHALLOW_DIP*smooth.std())
    wide = joined_neighbours(labels)
    blocks, breaks = broken_plates(wide, height, ridge, block_widths)
    _, blocks = np.unique(blocks, return_inverse=True)
    blocks = blocks.reshape(labels.shape)
    print(f"{labels.max()+1} plates, {wide.max()+1} after joining, {breaks} breaks across them, {blocks.max()+1} blocks, ridges {ridge:.0f} pixels wide")
    border = (wide != np.roll(wide, 1, 0)) | (wide != np.roll(wide, 1, 1))
    top = ndimage.gaussian_filter(ndimage.maximum_filter(height, round(.7*ridge), mode="wrap"), .2*ridge, mode="wrap")
    wish, section = furrows(*groove_lines(border, np.maximum(top-height, 0), ridge), ridge)
    edges = np.dstack([outlines(wide, OUTLINE_RIDGES*ridge), closed_grooves(labels, wide, ridge), np.clip(wish/6+.5, 0, 1), section])
    return {"wide-blocks": numbered(blocks, crossing_breaks(wide, blocks, ridge)), "wide-outlines": (255*edges).round().astype(np.uint8),
            "block-centres": block_centres(blocks)}


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    block_widths = tuple(float(value) for value in sys.argv[2:4]) or BLOCK_WIDTHS
    (folder/"derived").mkdir(exist_ok=True)
    for name, picture in prepared_pictures(height_map(folder), block_widths).items():
        Image.fromarray(picture).save(folder/f"derived/{name}.png")
