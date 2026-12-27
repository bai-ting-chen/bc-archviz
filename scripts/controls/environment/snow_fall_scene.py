"""The small scene of the snowfall control: a wall with a coping, a post, a railing with bars, a lean-to roof (metres, wind along +y)."""
import numpy as np

LOW, HIGH = (0., 0., 0.), (2.0, 1.0, 1.5)
POST_M, COPING_TOP_M, RAIL_TOP_M = .09, .70, 1.10
WALL_FACE_Y_M, WALL_X_M = .55, (.10, 1.00)
BAR_X_M = np.arange(1.15, 1.90, .10)
BAR_Y_M, BAR_FOOT_M = (.50, .53), .42


def box(low, high):
    """Points and outward triangles of a box."""
    points = np.array([(x, y, z) for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])], float)
    faces = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    return points, np.array(faces)


def solids():
    """name -> (points, triangles) of every closed solid."""
    parts = {"ground": box((0, 0, 0), (2, 1, .05)), "wall": box((WALL_X_M[0], WALL_FACE_Y_M, .05), (WALL_X_M[1], .75, .66)),
             "coping": box((.08, .52, .66), (1.02, .78, COPING_TOP_M)), "post": box((1.04, .47, .05), (1.04 + POST_M, .47 + POST_M, 1.20)),
             "kerb": box((1.13, .45, .05), (1.95, .58, BAR_FOOT_M)), "rail": box((1.13, .49, RAIL_TOP_M - .02), (1.95, .54, RAIL_TOP_M))}
    for number, x in enumerate(BAR_X_M):
        parts[f"bar-{number}"] = box((x - .006, BAR_Y_M[0], BAR_FOOT_M), (x + .006, BAR_Y_M[1], RAIL_TOP_M - .02))
    return parts
