
import os as _os, sys as _sys
_sys.path.append(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import controls_import_paths  # noqa: E402,F401 -- every controls topic folder on sys.path
# Rerun after a Blender upgrade: blender -b --factory-startup --python-exit-code 1 --python scripts/controls/effects/condensation_graph_check.py
# Control for effects.condensation, without rendering: each builder, with every layer on and with each
# layer switched off in turn, must give a material whose links are all valid, and a layer switched off
# must leave no nodes of its own. It checks the graph, not the look.
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "blender"))
import effects.condensation as condensation  # noqa: E402
from materials.shared.node_graph import NodeGraph  # noqa: E402

problems = []


def labels(material):
    return {node.label for node in material.node_tree.nodes if node.label}


def invalid_links(material):
    return [(link.from_node.name, link.to_node.name) for link in material.node_tree.links if not link.is_valid]


def wet_wall(name, **switches):
    """A plain Principled wall with the condensation masks and the wet look on it."""
    material = bpy.data.materials.new(name)
    graph = NodeGraph(material)
    shader = graph.node("ShaderNodeBsdfPrincipled", (1500, 200))
    colour = graph.node("ShaderNodeRGB", (0, 400)).outputs[0]
    roughness = graph.node("ShaderNodeValue", (0, 0)).outputs[0]
    position = graph.node("ShaderNodeNewGeometry", (-1700, -300)).outputs["Position"]
    film, damp = condensation.wall_wet_mask(**switches)(graph, position)
    colour, roughness = condensation.wet_look(graph, shader, colour, roughness, film, damp)
    graph.link(colour, shader.inputs["Base Color"])
    graph.link(roughness, shader.inputs["Roughness"])
    graph.link(shader.outputs[0], graph.node("ShaderNodeOutputMaterial", (1800, 200)).inputs["Surface"])
    return material


full = wet_wall("wall-all")
for expected in ("meander", "run profile", "wall zone", "damp patches", "beads 170/m"):
    if expected not in labels(full):
        problems.append("wall with every layer lacks the node '%s'" % expected)
cases = {"runs": "run profile", "beads": "wall zone", "damp": "damp patches"}
for switch, label in cases.items():
    material = wet_wall("wall-no-" + switch, **{switch: False})
    if label in labels(material):
        problems.append("%s=False still builds '%s'" % (switch, label))
    if invalid_links(material):
        problems.append("%s=False leaves invalid links: %s" % (switch, invalid_links(material)))
if invalid_links(full):
    problems.append("wall with every layer has invalid links: %s" % invalid_links(full))

glass = condensation.fogged_glass("glass-all")
bare = condensation.fogged_glass("glass-bare", fog=False, tracks=False, beads=False)
for material in (glass, bare):
    if invalid_links(material):
        problems.append("%s has invalid links: %s" % (material.name, invalid_links(material)))
if "fog roughness" not in labels(glass) or "beads" not in labels(glass):
    problems.append("fogged glass lacks its fog or bead nodes")
if labels(bare) & {"fog roughness", "beads", "run profile"}:
    problems.append("glass with every layer off still builds condensation nodes")

if problems:
    raise SystemExit("condensation_graph_check FAILED: " + "; ".join(problems))
print("condensation_graph_check passed")
