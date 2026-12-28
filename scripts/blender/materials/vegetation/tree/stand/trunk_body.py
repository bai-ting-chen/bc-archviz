"""Body and colour for the bark of a trunk seen close: long flutes, and on ridged bark the scan's own brown instead of grey, and no shine.
Without them bark of the right pattern looks like plaster. The tree gets a trunk and materials of its own; others that share the model stay as they are."""
import bpy
import numpy as np
from mathutils import Vector, noise

from materials.shared.compact_graph import CompactGraph

FLUTES_PER_M, FLUTE_HEIGHT = (9., 9., .45), .07         # across and up, and height as a share of the trunk's width. Long and shallow: a trunk tapers evenly and
                                        # never has a waist; this moves its outline by about 1 %, waves as long as the trunk is wide move it by 10 %
SMOOTH_FLUTES = .3                      # share of their height on smooth bark
LEAST_GIRTH_M = .07                     # thinner wood has no flutes
LIGHTER_GIRTH_M = .22, .5               # thin wood has no dark grooves to make up for, so only thick wood gets lighter


def flute(trunk, number, ridged):
    """Long shallow flutes up a trunk, on a mesh of its own. number: of the tree, so that each has other ones. ridged: 0 smooth to 1."""
    mesh = trunk.data = trunk.data.copy()
    height = FLUTE_HEIGHT*(SMOOTH_FLUTES+(1-SMOOTH_FLUTES)*ridged)
    points, normals = (np.empty((len(mesh.vertices), 3), np.float32) for _ in range(2))
    mesh.vertices.foreach_get("co", points.ravel())
    mesh.vertex_normals.foreach_get("vector", normals.ravel())
    girth_m = girth_of_points(mesh)
    rise_m = np.zeros(len(points), np.float32)
    for index in np.flatnonzero(girth_m > LEAST_GIRTH_M):
        x, y, z = points[index]*FLUTES_PER_M
        rise_m[index] = noise.noise(Vector((x+31*number, y, z)))*height*girth_m[index]/np.pi
    points += normals*rise_m[:, None]
    mesh.vertices.foreach_set("co", points.ravel())
    if "custom_normal" in mesh.attributes:
        mesh.attributes.remove(mesh.attributes["custom_normal"])
    mesh.update()


def girth_of_points(mesh):
    """Girth of the wood at every point, which some meshes keep at the corners of their faces."""
    girths = mesh.attributes["bark-girth"]
    values = np.empty(len(girths.data), np.float32)
    girths.data.foreach_get("value", values)
    if girths.domain == "CORNER":
        of_points = np.empty(len(mesh.loops), np.int32)
        mesh.loops.foreach_get("vertex_index", of_points)
        count = len(mesh.vertices)
        values = np.bincount(of_points, values, count)/np.maximum(np.bincount(of_points, minlength=count), 1)
    return values.astype(np.float32)


def recolour(parts, look, ridged):
    """Materials of its own for the wood of one tree. look: "ridged_look" of its species. ridged: 0 smooth to 1, how much of the look it takes."""
    own = {}
    for slot in [slot for part in parts for slot in part.material_slots]:
        shared = slot.material
        if shared not in own:
            own[shared] = shared.copy()
            colour(own[shared], look, ridged)
        slot.link = "OBJECT"
        slot.material = own[shared]


def colour(material, look, ridged):
    """The bark's own hues drawn apart and warmer, thick wood lighter, and ridged bark without shine."""
    saturation, lightness, *tint = (1+ridged*(value-1) for value in (look["saturation"], look["lightness"], *look["tint"]))
    g = CompactGraph(material)
    thick = g.smooth_range(g.attribute("bark-girth"), *LIGHTER_GIRTH_M)
    gain = g.math("MULTIPLY_ADD", thick, lightness-1, 1.)
    for node in [node for node in g.tree.nodes if node.type == "BSDF_PRINCIPLED" and node.inputs["Base Color"].is_linked]:
        socket, shine = node.inputs["Base Color"], node.inputs["Specular IOR Level"]
        g.put(socket, g.blend(1., g.scaled(socket.links[0].from_socket, gain, saturation), tint, mode="MULTIPLY"))
        if shine.is_linked:
            g.put(shine, g.math("MULTIPLY", shine.links[0].from_socket, 1-ridged))
        else:
            shine.default_value *= 1-ridged
