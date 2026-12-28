"""How the blades of a planted leaf object lie in its mesh (leaf_blades.py writes them): full trees have seven columns of points, light ones three."""
from typing import NamedTuple

import numpy as np

from materials.vegetation.tree.check.build_check import stored_values

OWN_PLACE = "leaf-own"                  # UV map: across the leaf, 0 to 1, and along it from foot to tip
FIRST_FACES = 400                       # more than one leaf has


class LeafLayout(NamedTuple):
    """Numbers of one leaf object."""
    leaves: int
    points: int                         # of one leaf, in rows from edge to edge, the first row at its foot
    columns: int
    faces: int                          # of one leaf

    @property
    def midrib(self):
        """The column of the midrib."""
        return self.columns//2


def layout_of(mesh):
    """The layout of a mesh of blades. Stops when it is something else."""
    corners = stored_values(mesh.loops, "vertex_index", kind=np.int32)
    faces = corners[:4*FIRST_FACES].reshape(-1, 4)
    columns = int(faces[0, 3])          # the first face goes round by the next row
    reach = np.maximum.accumulate(faces.max(1))
    new_leaf = np.flatnonzero(faces[1:].min(1) > reach[:-1])
    points = int(reach[new_leaf[0]])+1 if len(new_leaf) else len(mesh.vertices)
    leaves, faces_of_one = len(mesh.vertices)//points, (points//columns-1)*(columns-1)
    if columns % 2 == 0 or points % columns or len(mesh.vertices) % points or len(mesh.polygons) != leaves*faces_of_one:
        raise ValueError(f"{mesh.name} is no mesh of leaf blades (leaf_blades.py)")
    return LeafLayout(leaves, points, columns, faces_of_one)


def lay_out(mesh):
    """Write the place on its own leaf of every corner."""
    if OWN_PLACE in mesh.uv_layers:
        return
    layout = layout_of(mesh)
    on_leaf = stored_values(mesh.loops, "vertex_index", kind=np.int32) % layout.points
    own = np.c_[on_leaf % layout.columns/(layout.columns-1), on_leaf//layout.columns/(layout.points//layout.columns-1)]
    mesh.uv_layers.new(name=OWN_PLACE, do_init=False).data.foreach_set("uv", own.astype(np.float32).ravel())


def usual_length_m(item):
    """The usual length of the leaves of a planted object, from foot to tip, in the world."""
    layout = layout_of(item.data)
    points = stored_values(item.data.vertices, "co", 3).reshape(layout.leaves, layout.points, 3)
    along = points[:, layout.points-1-layout.midrib]-points[:, layout.midrib]
    return float(np.median(np.linalg.norm(along@np.array(item.matrix_world)[:3, :3].T, axis=1)))
