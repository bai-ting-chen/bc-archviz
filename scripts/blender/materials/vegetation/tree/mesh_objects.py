"""Mesh objects from plain arrays."""
import numpy as np

from materials.shared import array_mesh


def mesh_object(name, vertices, faces, uv, materials, slot=None, smooth=True):
    """A mesh object from plain arrays with the vendor's UVs; every face has the same number of corners."""
    item = array_mesh.mesh_object(name, vertices, faces, materials, material_of_face=slot, smooth=smooth)
    item.data.uv_layers.new(name="vendor-uv").data.foreach_set("uv", uv.astype(np.float32).ravel())
    return item


def packed(vertices, faces):
    """The vertices the faces use, with the faces renumbered."""
    used, numbered = np.unique(faces, return_inverse=True)
    return vertices[used], numbered.reshape(faces.shape)
