"""Mesh objects from plain arrays."""
import bpy
import numpy as np


def mesh_object(name, vertices, faces, uv, materials, slot=None, smooth=True):
    """A mesh object from plain arrays; every face has the same number of corners."""
    mesh = bpy.data.meshes.new(name)
    corners = faces.shape[1]
    mesh.vertices.add(len(vertices))
    mesh.vertices.foreach_set("co", vertices.astype(np.float32).ravel())
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set("loop_start", np.arange(0, faces.size, corners, dtype=np.int32))
    mesh.uv_layers.new(name="vendor-uv").data.foreach_set("uv", uv.astype(np.float32).ravel())
    for material in materials:
        mesh.materials.append(material)
    if slot is not None:
        mesh.polygons.foreach_set("material_index", slot.astype(np.int32))
    mesh.polygons.foreach_set("use_smooth", np.full(len(faces), smooth))
    mesh.update(calc_edges=True)
    item = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(item)
    return item


def packed(vertices, faces):
    """The vertices the faces use, with the faces renumbered."""
    used, numbered = np.unique(faces, return_inverse=True)
    return vertices[used], numbered.reshape(faces.shape)
