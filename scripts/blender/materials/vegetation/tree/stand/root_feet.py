"""Trunks of a stand with feet that spread into the ground (root_shape.py). Trees go on sharing meshes: each kind gets a few feet, quiet to strong,
each on a copy of its trunk. The stored trees stay as they are."""
import bpy
import numpy as np

from materials.vegetation.tree.check.build_check import stored_values
from materials.vegetation.tree.stand import root_shape
from materials.vegetation.tree.wood import root_toes

SIZE = {"FLOAT": ("value", 1), "FLOAT2": ("vector", 2), "FLOAT_VECTOR": ("vector", 3)}
PICTURE_LAYERS = "vendor-uv", "skin-uv"  # coordinates that bark is read with


def attributes_of(mesh):
    """Name, type, domain and values of everything the bark knows of a place."""
    for one in mesh.attributes:
        if one.data_type in SIZE and one.domain in {"POINT", "CORNER", "FACE"} and one.name != "position" and not one.name.startswith("."):
            yield one.name, one.data_type, one.domain, stored_values(one.data, *SIZE[one.data_type])


def with_foot(mesh, strength, reach, random):
    """A copy of the trunk with roots, or the trunk itself where every stem shows some already."""
    points, faces = stored_values(mesh.vertices, "co", 3).astype(float), stored_values(mesh.loops, "vertex_index", 1, np.int32).reshape(-1, 3)
    cut, before = root_shape.finer_foot(points, faces, stored_values(mesh.vertices, "normal", 3))
    stem = root_shape.stems(points, faces)[faces[cut.parent[cut.first//3], 0]]
    moved, pocket = root_shape.rooted(before, stem, strength, reach, random)
    if (moved == before).all():
        return mesh
    made = bpy.data.meshes.new(f"{mesh.name}-foot")
    made.vertices.add(len(moved))
    made.vertices.foreach_set("co", moved.astype(np.float32).ravel())
    made.loops.add(cut.faces.size)
    made.loops.foreach_set("vertex_index", cut.faces.astype(np.int32).ravel())
    made.polygons.add(len(cut.faces))
    made.polygons.foreach_set("loop_start", np.arange(0, cut.faces.size, 3, dtype=np.int32))
    for material in mesh.materials:
        made.materials.append(material)
    made.polygons.foreach_set("material_index", stored_values(mesh.polygons, "material_index", 1, np.int32)[cut.parent])
    made.polygons.foreach_set("use_smooth", np.ones(len(cut.faces), bool))
    for name, kind, domain, values in attributes_of(mesh):
        if domain == "CORNER":
            values = cut.at_corners(values.reshape(len(faces), 3, *values.shape[1:]).astype(float))
            if name in PICTURE_LAYERS:
                root_toes.widen_picture(before, moved, cut.faces, values)
        else:
            values = cut.at_points(values, faces) if domain == "POINT" else values[cut.parent]
        if name == "bark-toe-hollow":
            values = np.maximum(values, pocket)
        if kind == "FLOAT2":
            made.uv_layers.new(name=name).data.foreach_set("uv", values.astype(np.float32).ravel())
        else:
            made.attributes.new(name, kind, domain).data.foreach_set(SIZE[kind][0], values.astype(np.float32).ravel())
    made.uv_layers[next(layer.name for layer in mesh.uv_layers if layer.active_render)].active_render = True
    made.update(calc_edges=True)
    return made


class RootFeet:
    """The feet of all kinds in a stand, each made when the first tree asks for it."""

    def __init__(self, per_kind, reach, seed):
        """per_kind: how many different feet each kind gets; 0 leaves every trunk as it was stored. reach: see root_shape.drawn_toes."""
        self.per_kind, self.reach, self.seed, self.made = per_kind, reach, seed, {}

    def reach_of(self, kind):
        """One reach for all kinds, or by a part of a kind's name with "usual" for the rest: slender trunks need more, or grass hides their roots."""
        if not isinstance(self.reach, dict):
            return self.reach
        return next((reach for name, reach in self.reach.items() if name in kind), self.reach["usual"])

    def mesh(self, kind, part, age):
        """The mesh of a trunk for one tree. age: in doublings, 0 is usual; older and thicker trees spread more."""
        if not self.per_kind or not part.data.name.startswith("trunk-and-limbs"):
            return part.data
        number = int(np.clip((.5+age/2)*self.per_kind, 0, self.per_kind-1))
        if (kind, number) not in self.made:
            strength = np.interp(number, (0, max(self.per_kind-1, 1)), (root_shape.QUIET, root_shape.STRONG))
            self.made[kind, number] = with_foot(part.data, strength, self.reach_of(kind), np.random.default_rng([self.seed, 78, number, *kind.encode()]))
        return self.made[kind, number]
