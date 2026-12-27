"""Mesh objects from numpy arrays."""
import bpy
import numpy as np


def mesh_object(name, points, faces, materials=(), attributes=None, material_of_face=None, smooth=True):
    """Mesh object with point attributes, linked to the scene. `faces`: (n, 3) or (n, 4); `smooth`: one value, or one for each face."""
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set("co", np.asarray(points, np.float32).ravel())
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set("loop_start", np.arange(0, faces.size, faces.shape[1], dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", np.broadcast_to(np.asarray(smooth, bool), len(faces)).copy())
    for material in materials:
        mesh.materials.append(material)
    if material_of_face is not None:
        mesh.polygons.foreach_set("material_index", material_of_face.astype(np.int32))
    mesh.update(calc_edges=True)
    for label, values in (attributes or {}).items():
        kind, width = {1: ("FLOAT", "value"), 2: ("FLOAT2", "vector"), 3: ("FLOAT_VECTOR", "vector")}[1 if values.ndim == 1 else values.shape[1]]
        mesh.attributes.new(label, kind, "POINT").data.foreach_set(width, values.astype(np.float32).ravel())
    item = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(item)
    return item
