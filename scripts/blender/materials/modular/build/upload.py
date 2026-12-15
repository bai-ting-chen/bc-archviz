"""Upload millimetre vertices, fields and linked objects to Blender."""
import bpy
import numpy as np


def add_attribute(mesh, name, values, domain="POINT"):
    values = np.asarray(values, np.float32)
    vector = values.ndim == 2
    field = mesh.attributes.new(name, "FLOAT_VECTOR" if vector else "FLOAT", domain)
    field.data.foreach_set("vector" if vector else "value", values.ravel())


def new_mesh(name, points_mm, faces, surface):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata((np.asarray(points_mm, dtype=float)*.001).tolist(), [], faces)
    if surface:
        mesh.materials.append(surface)
    return mesh


def link_object(name, mesh):
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj
