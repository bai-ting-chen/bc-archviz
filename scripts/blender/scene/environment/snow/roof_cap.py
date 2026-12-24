"""Snow lying on a roof of straight slopes (shed, gable, hipped) as one closed body with soft ridges and hips."""
import numpy as np

from scene.environment.snow.solid_edge import smooth_object

RIM_M = .004        # least thickness, so the shell never closes on itself
TUCK_M = .01        # how far a side with an eave lip dips under the lip


def deck_height(planes, x, y):
    """Height of the roof surface: the lowest of the slopes (a, b, c), each z = a x + b y + c."""
    return np.min([a * x + b * y + c for a, b, c in planes], axis=0)


def _rounded_low(planes, x, y, radius_m):
    """The lowest slope with ridges and hips rounded off over `radius_m` of height difference."""
    height = planes[0][0] * x + planes[0][1] * y + planes[0][2]
    for a, b, c in planes[1:]:
        other = a * x + b * y + c
        height = np.minimum(height, other) - np.maximum(radius_m - abs(height - other), 0) ** 2 / (4 * radius_m)
    return height


def snow_top(planes, x, y, depth_m, radius_m=.3):
    """World height of the snow over the roof; `depth_m` is vertical, an array or a number, wind load included."""
    deck = deck_height(planes, x, y)
    return deck + np.maximum(_rounded_low(planes, x, y, radius_m) + depth_m - deck, RIM_M)


def roof_cap(name, planes, outline_m, depth_at, lip_sides="", radius_m=.3, pitch_m=.04):
    """Closed snow body on `planes` inside `outline_m` (left, front, right, back).

    `depth_at(x, y)` gives the vertical depth. Free sides (rakes) thin out round; the sides named in `lip_sides`,
    any of "left front right back", stay full and tuck under an eave lip: set the outline back by the lip's `join_m`."""
    left, front, right, back = outline_m
    x, y = np.meshgrid(np.linspace(left, right, max(3, round((right - left) / pitch_m))),
                       np.linspace(front, back, max(3, round((back - front) / pitch_m))), indexing="ij")
    deck = deck_height(planes, x, y)
    thickness = snow_top(planes, x, y, depth_at(x, y), radius_m) - deck
    for side, inset_m in (("left", x - left), ("front", y - front), ("right", right - x), ("back", back - y)):
        if side in lip_sides.split():
            thickness = thickness - TUCK_M * np.clip(1 - inset_m / .05, 0, 1)
        else:
            share = np.clip(inset_m / np.maximum(.9 * thickness, RIM_M), 0, 1)
            thickness = thickness * np.sqrt(1 - (1 - share) ** 2)
    top = deck + np.maximum(thickness, RIM_M)
    count = x.size
    index = np.arange(count).reshape(x.shape)
    upper = np.stack([index[:-1, :-1], index[1:, :-1], index[1:, 1:], index[:-1, 1:]], -1).reshape(-1, 4)
    border = np.concatenate([index[:, 0], index[-1, 1:], index[-2::-1, -1], index[0, -2:0:-1]])
    after = np.roll(border, -1)
    faces = np.vstack([upper, upper[:, ::-1] + count, np.column_stack([after, border, border + count, after + count])])
    points = np.column_stack([np.tile(x.ravel(), 2), np.tile(y.ravel(), 2), np.concatenate([top.ravel(), deck.ravel()])])
    return smooth_object(name, points, faces)
