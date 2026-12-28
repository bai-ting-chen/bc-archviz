"""What a leaf shows from a few metres besides its thickness: stronger veins, yellower margins, dull and shining leaves."""
import json

import bpy

from materials.shared.compact_graph import CompactGraph
from materials.vegetation.tree.near_leaves.leaf_files import NORMAL_SLOPES, file_of
from materials.vegetation.tree.near_leaves.leaf_nodes import drawn, linked, own_place, picture_nodes, sheets

MARGIN, TIP = .55, .72                  # where the yellower margin begins, from midrib to edge and from foot to tip
YELLOWER = (1.22, 1.04, .8)


def give(materials, folder, look):
    """materials: of the near leaves, which have their own copies. folder: of prepare/leaf_pictures.py. look: group "detail" of the recipe."""
    slopes = json.loads((folder/NORMAL_SLOPES).read_text())
    for material in materials:
        slope = next(slopes[stem] for stem, kind in picture_nodes(material).values() if kind == "normal")
        show_veins(material, folder)
        g = CompactGraph(material)
        for node in [node for node in g.tree.nodes if node.type == "NORMAL_MAP"]:
            node.inputs["Strength"].default_value *= look["relief"]/slope
        across, along, _ = g.separate(own_place(g))
        from_midrib = g.math("ABSOLUTE", g.math("MULTIPLY_ADD", across, 2., -1.))
        margin = g.math("MAXIMUM", g.smooth_range(from_midrib, MARGIN, 1.), g.smooth_range(along, TIP, 1.))
        yellower = g.math("MULTIPLY", margin, g.math("MULTIPLY", drawn(g, 37.), look["yellower_margins"]))
        rougher = g.math("MULTIPLY_ADD", drawn(g, 71.), look["gloss_differs"], -.3*look["gloss_differs"])
        for sheet, _ in sheets(g):
            colour, rough = linked(sheet.inputs["Base Color"]), linked(sheet.inputs["Roughness"])
            g.put(sheet.inputs["Base Color"], g.blend(yellower, colour, g.vector_math("MULTIPLY", colour, YELLOWER)))
            g.put(sheet.inputs["Roughness"], g.math("ADD", rough, rougher, clamp=True))


def show_veins(material, folder):
    """The prepared pictures in place of the vendor's."""
    for node, (stem, kind) in picture_nodes(material).items():
        if kind in ("albedo", "translucency"):
            colours = node.image.colorspace_settings.name
            node.image = bpy.data.images.load(str(file_of(folder, [stem], f"_{kind}-veins.png")), check_existing=True)
            node.image.colorspace_settings.name = colours
