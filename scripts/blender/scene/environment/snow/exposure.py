"""Share of the falling snow that reaches each point, by rays in world space against the snow's fall directions."""
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

SKIN_M = 1e-4       # start of a ray above its own surface
NEGLIGIBLE = 1e-3   # snow left in a ray that is not worth following further


def fall_directions(wind=(0., 0.), spread=.68, count=384):
    """Unit rays from the ground towards the falling snow, even over a disc of horizontal travel.

    `wind` and `spread` are metres of horizontal travel per metre fallen: the steady drift and its scatter."""
    index = np.arange(count)
    angle = index * np.pi * (3 - np.sqrt(5))
    radius = spread * np.sqrt((index + .5) / count)
    rays = np.column_stack([radius * np.cos(angle) - wind[0], radius * np.sin(angle) - wind[1], np.ones(count)])
    return rays / np.linalg.norm(rays, axis=1)[:, None]


def world_surface(objects):
    """One BVHTree of evaluated meshes in world metres (`BVHTree.FromObject` would keep each object's own space)."""
    graph = bpy.context.evaluated_depsgraph_get()
    points, faces = [], []
    for obj in objects:
        evaluated = obj.evaluated_get(graph)
        first = len(points)
        points += [evaluated.matrix_world @ vertex.co for vertex in evaluated.data.vertices]
        faces += [[first + index for index in polygon.vertices] for polygon in evaluated.data.polygons]
    return BVHTree.FromPolygons(points, faces)


def _passed(origin, ray, foliage, opaque_share):
    """Light left after the cards on the way: each stops the opaque share of its picture."""
    left = 1.
    while left > NEGLIGIBLE:
        hit = foliage.ray_cast(origin, ray)[0]
        if hit is None:
            return left
        left *= 1 - opaque_share
        origin = tuple(hit[axis] + SKIN_M * ray[axis] for axis in range(3))
    return 0.


def sky_share(points_m, directions, solid=None, foliage=None, opaque_share=.4):
    """0..1 per world point: the share of `directions` that leaves past `solid`, thinned by `foliage` cards.

    Both are `world_surface()` trees. `opaque_share` is the mean of the cards' opacity map; as solid cards a tree
    would shade the ground and its own inner shoots completely."""
    free = np.zeros(len(points_m))
    for direction in directions:
        ray = tuple(direction)
        for index, (x, y, z) in enumerate(points_m):
            origin = (x, y, z + SKIN_M)
            if solid is None or solid.ray_cast(origin, ray)[0] is None:
                free[index] += 1. if foliage is None else _passed(origin, ray, foliage, opaque_share)
    return free / len(directions)


def snow_depth_m(snowfall_m, share, normal_z, bare_below=.35):
    """Vertical depth in metres: snowfall x share x slope hold; nothing stays where normal_z <= `bare_below` (about 70 deg)."""
    return snowfall_m * share * np.clip((normal_z - bare_below) / (1 - bare_below), 0, 1)
