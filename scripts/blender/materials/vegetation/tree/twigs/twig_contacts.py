"""What new wood meets: the leaves it may not touch, and the cameras near which it needs its full detail."""
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

from materials.vegetation.leaf_blades import unit
from materials.vegetation.tree.mesh_objects import mesh_object

DETAILED_WITHIN_M = {"leaf": 4.5, "trunk": 2.2}            # by the name of the view


def intersections(points, triangles, blades):
    """Pairs of a new triangle and a leaf face that cross. blades: BVH tree of the leaves."""
    test = mesh_object("twig-contact-test", points, triangles, np.zeros((triangles.size, 2), np.float32), [])
    mesh = test.data
    try:
        shoots = BVHTree.FromObject(test, bpy.context.evaluated_depsgraph_get())
        return np.asarray(shoots.overlap(blades), dtype=int).reshape(-1, 2).T
    finally:
        bpy.data.objects.remove(test, do_unlink=True)
        bpy.data.meshes.remove(mesh)


def close_view(points, views):
    """True for points that one of the near cameras resolves."""
    near = np.zeros(len(points), bool)
    for name, reach_m in DETAILED_WITHIN_M.items():
        eye = np.asarray(views[name]["eye_m"])
        aim = unit(np.asarray(views[name]["target_m"])-eye)
        horizontal = unit(np.cross(aim, [0., 0., 1.]))
        delta = points-eye
        depth = delta@aim
        half_m = depth*18/views[name]["lens_mm"]+.18
        near |= ((depth > 0) & (depth < reach_m) & (abs(delta@horizontal) < half_m) & (abs(delta@np.cross(horizontal, aim)) < half_m))
    return near
