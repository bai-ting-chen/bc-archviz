"""Snow lying on a roof of straight slopes (shed, gable, hipped) as one closed body with soft ridges and hips."""
import numpy as np

from scene.environment.snow.solid_edge import PAST_HIP_M, free_end, ridge_radius, smooth_object

TUCK_M = .01        # how far the roof snow dips under an eave lip
UNDER_LIP_M = .05   # how far it runs on under the lip, and over which the dip ends
FINER = 8           # steps per cell in which the mesh is compared with the true roof


def deck_height(planes, x, y):
    """Height of the roof surface: the lowest of the slopes (a, b, c), each z = a x + b y + c. A flat roof is one plane."""
    return np.min([a * x + b * y + c for a, b, c in planes], axis=0)


def snow_top(planes, x, y, depth_m, radius_m=.3):
    """World height of the snow over the roof; `depth_m` is vertical, an array or a number, wind load included."""
    height = planes[0][0] * x + planes[0][1] * y + planes[0][2]
    for index, (a, b, c) in enumerate(planes[1:], 1):
        other = a * x + b * y + c
        radius = np.min([ridge_radius(depth_m, radius_m, (a, b), plane[:2]) for plane in planes[:index]], axis=0)
        height = np.minimum(height, other) - np.maximum(radius - abs(height - other), 0) ** 2 / (4 * radius)
    return np.maximum(height + depth_m, deck_height(planes, x, y))


def _beyond_lips(planes, eaves_m, x, y, lip_sides, join_m):
    """Plan distance from the area the lips cover: past their join, or past their end beyond the hip."""
    left, front, right, back = eaves_m
    middle = (left + right) / 2, (front + back) / 2
    insets = {"left": (x - left, left, middle[1]), "front": (y - front, middle[0], front),
              "right": (right - x, right, middle[1]), "back": (back - y, middle[0], back)}
    distance = np.full(x.shape, np.inf)
    for side in lip_sides.split():
        inset_m, eave_x, eave_y = insets[side]
        a, b, c = min(planes, key=lambda plane: plane[0] * eave_x + plane[1] * eave_y + plane[2])
        beyond = inset_m - join_m
        for other in planes:
            turn = np.hypot(a - other[0], b - other[1])
            if turn > 1e-6:
                beyond = np.maximum(beyond, (a * x + b * y + c - other[0] * x - other[1] * y - other[2] - PAST_HIP_M) / turn)
        distance = np.minimum(distance, beyond)
    return distance


def _corners(field):
    return field[:-1, :-1], field[1:, :-1], field[1:, 1:], field[:-1, 1:]


def _split_along_ridge(deck):
    """Per cell: whether its two triangles share the diagonal from the first to the third corner, the one that lies higher."""
    a, b, c, d = _corners(deck)
    return a + c >= b + d


def _raised_over_roof(planes, x, y, deck, thickness):
    """Thickness raised where the straight triangles of the mesh would let a ridge or hip through."""
    share = np.arange(FINER + 1) / FINER
    split = _split_along_ridge(deck)
    top = _corners(deck + thickness)
    left_x, right_x, front_y, back_y = x[:-1, :-1], x[1:, 1:], y[:-1, :-1], y[1:, 1:]
    missing = np.zeros(split.shape)
    a, b, c, d = top
    thin_a, thin_b, thin_c, thin_d = _corners(thickness)
    for u in share:
        for v in share:
            first = a + (u * (b - a) + v * (c - b) if u >= v else v * (d - a) + u * (c - d))
            second = a + u * (b - a) + v * (d - a) if u + v <= 1 else c + (1 - u) * (d - c) + (1 - v) * (b - c)
            roof = deck_height(planes, left_x + u * (right_x - left_x), front_y + v * (back_y - front_y))
            lying = (1 - u) * ((1 - v) * thin_a + v * thin_d) + u * ((1 - v) * thin_b + v * thin_c)
            missing = np.maximum(missing, roof + .3 * lying + .002 - np.where(split, first, second))
    snowy = np.maximum.reduce(_corners(thickness)) > 0
    around = np.pad(missing * snowy, 1)
    lift = np.maximum.reduce(_corners(around))
    # A corner at the foot of the snow stays on the roof unless a ridge runs through its cells.
    ridge = np.maximum.reduce(_corners(np.pad(_kinked(planes, x, y), 1)))
    return thickness + lift * ridge


def _kinked(planes, x, y):
    """Cells whose corners do not all lie on the same slope."""
    slopes = np.argmin([a * x + b * y + c for a, b, c in planes], axis=0)
    a, b, c, d = _corners(slopes)
    return (a != b) | (b != c) | (c != d)


def roof_cap(name, planes, eaves_m, depth_at, lip_sides="", join_m=0., radius_m=.3, pitch_m=.04):
    """Closed snow body on a roof with the eaves (left, front, right, back), with holes where the depth is 0; None without snow.

    `depth_at(x, y)` gives the vertical depth. Free sides (rakes) thin out round. The sides named in `lip_sides`, any of
    "left front right back", carry an eave lip: the body begins at the lip's `join_m` and follows the hip where two lips meet."""
    left, front, right, back = eaves_m
    x, y = np.meshgrid(np.linspace(left, right, max(3, round((right - left) / pitch_m))),
                       np.linspace(front, back, max(3, round((back - front) / pitch_m))), indexing="ij")
    deck = deck_height(planes, x, y)
    depth = depth_at(x, y) * np.ones_like(x)
    thickness = np.where(depth > 0, snow_top(planes, x, y, depth, radius_m) - deck, 0)
    for side, inset_m in (("left", x - left), ("front", y - front), ("right", right - x), ("back", back - y)):
        if side not in lip_sides.split():
            thickness = thickness * free_end(inset_m, thickness)
    beyond_m = _beyond_lips(planes, eaves_m, x, y, lip_sides, join_m)
    thickness = np.maximum(thickness - TUCK_M * np.clip(1 - beyond_m / UNDER_LIP_M, 0, 1), 0) * (beyond_m > -UNDER_LIP_M)
    return _shell(name, x, y, deck, _raised_over_roof(planes, x, y, deck, thickness))


def _outline(triangles, count):
    """Directed edges that belong to one triangle only."""
    edges = np.vstack([triangles[:, [0, 1]], triangles[:, [1, 2]], triangles[:, [2, 0]]])
    return edges[~np.isin(edges[:, 0] * count + edges[:, 1], edges[:, 1] * count + edges[:, 0])]


def _shell(name, x, y, deck, thickness):
    """Closed body between the deck and the deck plus thickness, over the triangles that carry snow."""
    count = x.size
    a, b, c, d = (corner.ravel() for corner in _corners(np.arange(count).reshape(x.shape)))
    split = _split_along_ridge(deck).ravel()
    triangles = np.vstack([np.column_stack([a, b, np.where(split, c, d)]), np.column_stack([np.where(split, a, b), c, d])])
    chosen = (thickness.ravel()[triangles] > 0).any(axis=1)
    if not chosen.any():
        return None
    while True:
        outline = _outline(triangles[chosen], count)
        pinched = np.bincount(outline[:, 0], minlength=count) > 1
        if not pinched.any():
            break
        chosen |= pinched[triangles].any(axis=1)            # parts that touch at one point are joined round it
    upper = triangles[chosen]
    start, end = outline.T
    faces = np.vstack([upper, upper[:, ::-1] + count, np.column_stack([end, start, start + count]),
                       np.column_stack([end, start + count, end + count])])
    points = np.column_stack([np.tile(x.ravel(), 2), np.tile(y.ravel(), 2), np.concatenate([(deck + thickness).ravel(), deck.ravel()])])
    used = np.zeros(2 * count, bool)
    used[faces] = True
    return smooth_object(name, points[used], (used.cumsum() - 1)[faces])
