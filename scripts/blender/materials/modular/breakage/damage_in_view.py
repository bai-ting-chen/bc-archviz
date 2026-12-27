"""How much of the damage a camera really sees: panels behind something, outside the picture or covered do not count.

A share of broken panels says little about the picture: rate some 100 seeds of damaged_panels and take one whose damage shows."""
import bpy
import numpy as np
from mathutils import Vector

from materials.water.camera_frame import CameraView

IN_FRONT_M = .02            # sample points stand so far in front of the panel
ACROSS, UP = (.2, .5, .8), (.1, .3, .5, .7, .9)


def panels_in_view(panels, scene, covered=None):
    """Share of each panel (0..1) that the scene's camera sees. `covered`: grey picture of the render's shape (rows from the top) that is above .3 where
    something lies on the wall, such as snow. The panels themselves need not be in the scene."""
    bpy.context.view_layer.update()
    graph, view = bpy.context.evaluated_depsgraph_get(), CameraView(scene)
    samples = []
    for i in range(len(panels.quads)):
        width, height = panels.face_size(i)
        a, b = (values.ravel() for values in np.meshgrid(np.array(ACROSS) * width, np.array(UP) * height))
        samples.append(panels.wall_points(i, a, b, -IN_FRONT_M))
    points, normals = np.concatenate(samples), np.repeat(panels.normal, len(ACROSS) * len(UP), axis=0)
    x, y, distance = view.pixels(points)
    x, y = x / view.size_px[0], y / view.size_px[1]
    towards = view.location - points if view.perspective else np.broadcast_to(view.rotation[:, 2], points.shape)
    seen = (distance > 0) & (x > 0) & (x < 1) & (y > 0) & (y < 1) & (np.einsum("ij,ij->i", towards, normals) > 0)
    for n in np.flatnonzero(seen):
        if covered is not None and covered[int((1 - y[n]) * len(covered)), int(x[n] * covered.shape[1])] > .3:
            seen[n] = False
            continue
        point, back = Vector(points[n]), Vector(view.rotation[:, 2])
        eye = Vector(view.location) if view.perspective else point + back * distance[n]
        way = point - eye
        seen[n] = not scene.ray_cast(graph, eye, way.normalized(), distance=way.length - IN_FRONT_M / 2)[0]
    return seen.reshape(len(panels.quads), -1).mean(1)
