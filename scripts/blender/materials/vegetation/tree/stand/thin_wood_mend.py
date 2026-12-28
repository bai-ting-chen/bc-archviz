"""Mend thin wood after thinning. Blender's Decimate joins points of twigs that lie on different sides of a limb, or on two twigs: a few long
triangles then stand off the wood like sails. It also carries the vendor's shading normals along, and on what is left they can point into the
wood, which renders black. The sails go, and the wood is shaded from its own faces."""
from typing import NamedTuple

import bmesh
import numpy as np

WIDER = 1.5                             # a triangle this much wider than its wood is thick lies on no wood
LEAST_M = .02                           # below this width nobody sees one


class Facts(NamedTuple):
    """Of every triangle of a mesh."""
    longest_m: np.ndarray
    width_m: np.ndarray                 # over its longest side
    area_m2: np.ndarray
    wood_m: np.ndarray                  # thickness of the wood it should lie on
    normal_cosine: np.ndarray           # shading normal of the three corners against the face


def facts(mesh):
    """Read them from a mesh of triangles with the attribute "bark-girth"."""
    count = len(mesh.polygons)
    points, corner, normals, girth_m = np.empty(3*len(mesh.vertices), np.float32), np.empty(3*count, np.int32), np.empty(9*count, np.float32), np.empty(3*count, np.float32)
    mesh.vertices.foreach_get("co", points)
    mesh.loops.foreach_get("vertex_index", corner)
    mesh.corner_normals.foreach_get("vector", normals)
    mesh.attributes["bark-girth"].data.foreach_get("value", girth_m)
    corners = points.reshape(-1, 3)[corner].reshape(-1, 3, 3)
    across = np.cross(corners[:, 1]-corners[:, 0], corners[:, 2]-corners[:, 0])
    twice_m2 = np.linalg.norm(across, axis=1)
    longest_m = np.linalg.norm(corners-np.roll(corners, 1, 1), axis=2).max(1)
    face = across/np.maximum(twice_m2, 1e-12)[:, None]
    return Facts(longest_m, twice_m2/np.maximum(longest_m, 1e-9), twice_m2/2, girth_m.reshape(-1, 3).max(1)/np.pi,
                 (normals.reshape(-1, 3, 3)*face[:, None]).sum(2))


def is_sail(found):
    """Whether each triangle stands off the wood."""
    return (found.width_m > LEAST_M) & (found.width_m > WIDER*found.wood_m)


def mend(mesh):
    """Take the sails out and let the wood shade by its own faces. Returns how many sails there were."""
    sails = np.flatnonzero(is_sail(facts(mesh)))
    work = bmesh.new()
    work.from_mesh(mesh)
    work.faces.ensure_lookup_table()
    bmesh.ops.delete(work, geom=[work.faces[number] for number in sails], context="FACES")
    for face in work.faces:
        face.smooth = True
    work.to_mesh(mesh)
    work.free()
    if "custom_normal" in mesh.attributes:
        mesh.attributes.remove(mesh.attributes["custom_normal"])
    mesh.update()
    return len(sails)
