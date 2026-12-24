"""Snow lying on a roof of straight slopes (shed, gable, hipped) as one closed body with soft ridges and hips."""
import numpy as np

from scene.environment.snow.solid_edge import free_end, smooth_object

TUCK_M = .01        # how far a side with an eave lip dips under the lip
FINER = 4           # steps per cell in which the roof is searched for a ridge between two rows


def deck_height(planes, x, y):
    """Height of the roof surface: the lowest of the slopes (a, b, c), each z = a x + b y + c. A flat roof is one plane."""
    return np.min([a * x + b * y + c for a, b, c in planes], axis=0)


def rounding_radius(depth_m, radius_m):
    """Rounding of ridges and hips in height difference: it takes at most half the snow away."""
    return np.minimum(radius_m, 2 * np.asarray(depth_m, float))


def snow_top(planes, x, y, depth_m, radius_m=.3):
    """World height of the snow over the roof; `depth_m` is vertical, an array or a number, wind load included."""
    radius = np.maximum(rounding_radius(depth_m, radius_m), 1e-9)
    height = planes[0][0] * x + planes[0][1] * y + planes[0][2]
    for index, (a, b, c) in enumerate(planes[1:], 1):
        other = a * x + b * y + c
        if any(np.allclose((a, b), plane[:2]) for plane in planes[:index]):
            height = np.minimum(height, other)              # parallel slopes meet in no ridge
        else:
            height = np.minimum(height, other) - np.maximum(radius - abs(height - other), 0) ** 2 / (4 * radius)
    return np.maximum(height + depth_m, deck_height(planes, x, y))


def _ridge_lift(planes, x, y):
    """How far the true roof rises above the straight lines between grid points, per point, over the cells around it."""
    rows, columns = (np.arange((size - 1) * FINER + 1) / FINER for size in x.shape)
    across = np.interp(rows, np.arange(x.shape[0]), x[:, 0])[:, None]
    along = np.interp(columns, np.arange(x.shape[1]), y[0])[None, :]
    deck = deck_height(planes, x, y)
    i, j = np.minimum(rows.astype(int), x.shape[0] - 2), np.minimum(columns.astype(int), x.shape[1] - 2)
    u, v = (rows - i)[:, None], (columns - j)[None, :]
    straight = ((1 - u) * ((1 - v) * deck[np.ix_(i, j)] + v * deck[np.ix_(i, j + 1)])
                + u * ((1 - v) * deck[np.ix_(i + 1, j)] + v * deck[np.ix_(i + 1, j + 1)]))
    missing = np.pad(np.maximum(deck_height(planes, across, along) - straight, 0), FINER)
    lift = np.zeros(x.shape)
    for down in range(-FINER, FINER + 1):
        for side in range(-FINER, FINER + 1):
            lift = np.maximum(lift, missing[FINER + down::FINER, FINER + side::FINER][:x.shape[0], :x.shape[1]])
    return lift


def _without_pinches(cells):
    """Fill cells that touch only at a corner, so every edge of the body keeps two faces."""
    while True:
        a, b, c, d = cells[:-1, :-1], cells[1:, 1:], cells[1:, :-1], cells[:-1, 1:]
        pinch = (a & b & ~c & ~d) | (c & d & ~a & ~b)
        if not pinch.any():
            return cells
        cells = cells.copy()
        cells[1:, :-1] |= pinch
        cells[1:, 1:] |= pinch


def roof_cap(name, planes, outline_m, depth_at, lip_sides="", radius_m=.3, pitch_m=.04):
    """Closed snow body on `planes` inside `outline_m` (left, front, right, back), with holes where the depth is 0.

    `depth_at(x, y)` gives the vertical depth. Free sides (rakes) thin out round; the sides named in `lip_sides`,
    any of "left front right back", stay full and tuck under an eave lip: set the outline back by the lip's `join_m`."""
    left, front, right, back = outline_m
    x, y = np.meshgrid(np.linspace(left, right, max(3, round((right - left) / pitch_m))),
                       np.linspace(front, back, max(3, round((back - front) / pitch_m))), indexing="ij")
    deck = deck_height(planes, x, y)
    thickness = np.where(depth_at(x, y) > 0, snow_top(planes, x, y, depth_at(x, y), radius_m) - deck, 0)
    # A ridge between two rows stands above the straight mesh: thin snow is raised over it, deep snow covers it anyway.
    thickness += np.maximum(_ridge_lift(planes, x, y) - .5 * thickness, 0) * (thickness > 0)
    to_lip_m = np.full(x.shape, np.inf)
    for side, inset_m in (("left", x - left), ("front", y - front), ("right", right - x), ("back", back - y)):
        if side in lip_sides.split():
            to_lip_m = np.minimum(to_lip_m, inset_m)
        else:
            thickness = thickness * free_end(inset_m, thickness)
    thickness = np.maximum(thickness - TUCK_M * np.clip(1 - to_lip_m / .05, 0, 1), 0)
    return _shell(name, x, y, deck, thickness)


def _shell(name, x, y, deck, thickness):
    """Closed body between the deck and the deck plus thickness, only over cells that carry snow."""
    snowy = thickness > 0
    cells = _without_pinches(snowy[:-1, :-1] | snowy[1:, :-1] | snowy[1:, 1:] | snowy[:-1, 1:])
    if not cells.any():
        return None
    count = x.size
    index = np.arange(count).reshape(x.shape)
    corners = [index[:-1, :-1], index[1:, :-1], index[1:, 1:], index[:-1, 1:]]
    upper = np.stack(corners, -1)[cells]
    padded = np.pad(cells, 1)
    faces = [upper, upper[:, ::-1] + count]
    beyond = (padded[1:-1, :-2], padded[2:, 1:-1], padded[1:-1, 2:], padded[:-2, 1:-1])
    for side, neighbour in enumerate(beyond):
        rim = cells & ~neighbour
        a, b = corners[side][rim], corners[(side + 1) % 4][rim]
        faces.append(np.column_stack([b, a, a + count, b + count]))
    faces = np.vstack(faces)
    points = np.column_stack([np.tile(x.ravel(), 2), np.tile(y.ravel(), 2), np.concatenate([(deck + thickness).ravel(), deck.ravel()])])
    used = np.zeros(2 * count, bool)
    used[faces] = True
    return smooth_object(name, points[used], (used.cumsum() - 1)[faces])
