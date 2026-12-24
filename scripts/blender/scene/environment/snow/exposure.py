"""Share of the falling snow that reaches each point, by rays against the snow's fall directions."""
import numpy as np

SKIN_M = 1e-4       # start of a ray above its own surface


def fall_directions(wind=(0., 0.), spread=.68, count=384):
    """Unit rays from the ground towards the falling snow, even over a disc of horizontal travel.

    `wind` and `spread` are metres of horizontal travel per metre fallen: the steady drift and its scatter."""
    index = np.arange(count)
    angle = index * np.pi * (3 - np.sqrt(5))
    radius = spread * np.sqrt((index + .5) / count)
    rays = np.column_stack([radius * np.cos(angle) - wind[0], radius * np.sin(angle) - wind[1], np.ones(count)])
    return rays / np.linalg.norm(rays, axis=1)[:, None]


def sky_share(points_m, directions, blockers):
    """0..1 per point: the share of `directions` that leaves without hitting the BVHTree `blockers`."""
    free = np.zeros(len(points_m))
    for direction in directions:
        ray = tuple(direction)
        free += [blockers.ray_cast((x, y, z + SKIN_M), ray)[0] is None for x, y, z in points_m]
    return free / len(directions)


def snow_depth_m(snowfall_m, share, normal_z, bare_below=.35):
    """Vertical depth in metres: snowfall x share x slope hold; nothing stays where normal_z <= `bare_below` (about 70 deg)."""
    return snowfall_m * share * np.clip((normal_z - bare_below) / (1 - bare_below), 0, 1)
