"""What the near looks share about the node tree of a leaf material (leaf_material.py)."""
from pathlib import Path

from materials.vegetation.tree.near_leaves.leaf_layout import OWN_PLACE

MAPS = "albedo", "translucency", "glossiness", "normal", "opacity"


def picture_nodes(material):
    """The nodes that show leaf maps, each with the stem of its file and its map: "<stem>_albedo.jpg"."""
    found = {}
    for node in material.node_tree.nodes:
        if node.type == "TEX_IMAGE" and node.image:
            stem, _, kind = Path(node.image.filepath.replace("\\", "/")).stem.rpartition("_")
            if kind.partition("-")[0] in MAPS:
                found[node] = stem, kind.partition("-")[0]
    return found


def sheets(g):
    """The two sheets of a leaf, each with whether it is the one that light passes."""
    return [(node, node.inputs["Subsurface Anisotropy"].default_value > 0) for node in g.tree.nodes if node.type == "BSDF_PRINCIPLED"]


def linked(socket):
    """What feeds an input now."""
    return socket.links[0].from_socket


def drawn(g, times):
    """A number from 0 to 1 that every leaf draws from its own tone; another factor gives another draw."""
    return g.math("FRACT", g.math("MULTIPLY", g.attribute("leaf-tone"), times))


def own_place(g):
    """The place on the leaf itself."""
    return g.add("ShaderNodeUVMap", uv_map=OWN_PLACE).outputs[0]
