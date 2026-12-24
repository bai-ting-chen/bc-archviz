"""Node trees of hundreds of nodes, written like formulas: every call returns a socket and places its own node.

NodeGraph (node_graph.py) is for materials that somebody opens and edits: its nodes have places, frames and labels. A bark
or a leaf is calculated from its settings, and nobody lays its nodes out by hand; this is NodeGraph for that case."""
from pathlib import Path

import bpy

from materials.shared.node_graph import NodeGraph, active_socket


class CompactGraph:
    """The node tree of one Cycles material: a new one by name, or an existing material to add to."""

    def __init__(self, target):
        self.material = target
        if isinstance(target, str):
            self.material = bpy.data.materials.new(target)
        self.graph = NodeGraph(self.material, clear=isinstance(target, str))
        self.tree = self.graph.tree

    def add(self, kind, **settings):
        """A node of this kind with properties set by keyword."""
        count = len(self.tree.nodes)+1
        return self.graph.node_with_props(kind, (220*(count % 8), -260*(count//8)), **settings)

    def put(self, socket, value):
        """Link a socket into an input, or set its value; three numbers fill a colour."""
        if isinstance(value, bpy.types.NodeSocket):
            self.graph.link(value, socket)
        else:
            socket.default_value = (*value, 1) if isinstance(value, (tuple, list)) and len(value) == 3 and socket.type == "RGBA" else value

    def math(self, operation, first, second=0., third=0., clamp=False):
        """One Math node from sockets or numbers."""
        node = self.add("ShaderNodeMath", operation=operation, use_clamp=clamp)
        for socket, value in zip(node.inputs, (first, second, third)):
            self.put(socket, value)
        return node.outputs[0]

    def vector_math(self, operation, first, second=None, third=None, scale=None):
        """One Vector Math node; DOT_PRODUCT and LENGTH return a number, the others a vector."""
        node = self.add("ShaderNodeVectorMath", operation=operation)
        for socket, value in zip(node.inputs, (first, second, third)):
            if value is not None:
                self.put(socket, value)
        if scale is not None:
            self.put(node.inputs["Scale"], scale)
        return node.outputs["Value" if operation in ("DOT_PRODUCT", "LENGTH") else "Vector"]

    def blend(self, factor, first, second, mode="MIX"):
        """Mix two colours."""
        node = self.add("ShaderNodeMix", data_type="RGBA", blend_type=mode)
        self.put(node.inputs["Factor"], factor)
        self.put(active_socket(node.inputs, "A"), first)
        self.put(active_socket(node.inputs, "B"), second)
        return active_socket(node.outputs, "Result")

    def scaled(self, colour, gain, saturation=1., hue=.5):
        """A colour made brighter, more saturated or turned in hue."""
        node = self.add("ShaderNodeHueSaturation")
        for name, value in (("Color", colour), ("Value", gain), ("Saturation", saturation), ("Hue", hue)):
            self.put(node.inputs[name], value)
        return node.outputs[0]

    def smooth_range(self, value, low, high):
        """0 below low, 1 above high, a soft step between; low may lie above high."""
        node = self.add("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        for name, wanted in (("Value", value), ("From Min", low), ("From Max", high)):
            self.put(node.inputs[name], wanted)
        return node.outputs["Result"]

    def separate(self, vector):
        """The X, Y and Z sockets of a vector."""
        node = self.add("ShaderNodeSeparateXYZ")
        self.put(node.inputs[0], vector)
        return node.outputs["X"], node.outputs["Y"], node.outputs["Z"]

    def channels(self, colour):
        """The red, green and blue sockets of a colour."""
        node = self.add("ShaderNodeSeparateColor")
        self.put(node.inputs[0], colour)
        return node.outputs["Red"], node.outputs["Green"], node.outputs["Blue"]

    def picture(self, path, colour=False, vector=None):
        """An image from a file, linear in colour or read as data."""
        image = bpy.data.images.load(str(Path(path)), check_existing=True)
        if not colour:
            image.colorspace_settings.name = "Non-Color"
        node = self.add("ShaderNodeTexImage", image=image, interpolation="Cubic" if not colour else "Linear")
        if vector:
            self.put(node.inputs[0], vector)
        return node.outputs[0]

    def image(self, image, vector, **settings):
        """The colour of an image that is loaded already."""
        node = self.add("ShaderNodeTexImage", image=image, **settings)
        self.put(node.inputs[0], vector)
        return node.outputs[0]

    def grey(self, path, vector=None):
        """A one-value map read from its red channel: Megascans packs such maps in red only, and a plain grey picture
        has the same value in red."""
        return self.channels(self.picture(path, False, vector))[0]

    def attribute(self, name):
        """The value of a mesh attribute; 0 where the mesh has none."""
        return self.add("ShaderNodeAttribute", attribute_name=name).outputs["Fac"]

    def object_place(self):
        """The place in the space of the object."""
        return self.add("ShaderNodeTexCoord").outputs["Object"]

    def finish(self, surface, displacement=None):
        """Connect the output and return the material."""
        output = self.add("ShaderNodeOutputMaterial")
        self.put(output.inputs["Surface"], surface)
        if displacement:
            self.put(output.inputs["Displacement"], displacement)
        return self.material
