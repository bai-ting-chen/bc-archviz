"""Marks that grow with the age of the wood, such as black cork on a white skin: few small cores high up, large joined marks at the foot.

A second photograph shows the same skin fully marked, and its alpha channel says at which age each point turns: 0 first, 1 last. So a
mark shrinks to its own core on younger wood, and none is ever cut. This age is apart from that of the ridges (bark_aging.py) and also
works on a species without a scan.

Values of the tree:
- "marks_folder": folder in library/local with the marked skin, *Trunk_01_albedo.png and *Trunk_01_normal.png, of the size and place of
  the clean skin; null for none. Needs "skin_places" 1
- "marks_by_width_m": width of the wood where the first cores show, and where everything is marked
- "marks_climb": height up to which the foot is ahead, in widths of its own stem
- "marks_under_limbs": age added below and above the foot of a limb
"""
from pathlib import Path

import bpy
import numpy as np

from materials.vegetation.tree.bark.bark_aging import foot_age, grown_diameter_m
from materials.vegetation.tree.bark.bark_disturbance import field

MARKS_EDGE = .04                                     # softness of the border of a mark, as a share of the whole age
PATCHES, PATCH_SHIFT = ((2.2, .7), (.7, .3)), 1.     # areas in trunk diameters that are marked earlier or later, and how much


def marked_photograph(look, stem):
    """Path of the marked skin, None for a tree without marks."""
    if not look["marks_folder"] or "marks" in look["layers_off"]:
        return None
    return str(next((Path(stem).parents[2]/look["marks_folder"]).rglob("*Trunk_01_albedo.png")))


def marks_age(g, look):
    """0 where the skin is clean to 1 where all of it is marked."""
    width_m, (first_m, all_m) = grown_diameter_m(g, look), look["marks_by_width_m"]
    age = g.math("DIVIDE", g.math("LOGARITHM", g.math("DIVIDE", g.telling_m(width_m), first_m), 2.), np.log2(all_m/first_m))
    if look["marks_climb"]:
        age = g.math("MAXIMUM", age, foot_age(g, g.object_place(), g.climbing(g.math("MULTIPLY", width_m, look["marks_climb"]))))
    age = g.math("MULTIPLY_ADD", g.attribute("bark-under-limb"), look["marks_under_limbs"], age, clamp=True)
    between = g.math("MULTIPLY", age, g.math("SUBTRACT", 1., age))          # clean and fully marked wood stay as they are
    ahead = g.math("MULTIPLY", field(g, look["trunk_diameter_m"], 74, PATCHES), PATCH_SHIFT)
    return g.math("MULTIPLY_ADD", ahead, between, age, clamp=True)


def marked_share(g, look, marked_path, place):
    """1 on marks, 0 on clean skin."""
    image = bpy.data.images.load(marked_path, check_existing=True)
    image.alpha_mode = "CHANNEL_PACKED"                                     # else the threshold would darken the colour
    node = g.add("ShaderNodeTexImage", image=image)
    g.put(node.inputs[0], place)
    past = g.math("SUBTRACT", g.math("MULTIPLY", marks_age(g, look), 1+MARKS_EDGE), node.outputs["Alpha"])
    return g.math("DIVIDE", past, MARKS_EDGE, clamp=True)
