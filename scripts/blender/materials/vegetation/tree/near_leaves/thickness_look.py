"""Signs of thickness in the material of near leaves: thick veins let less light through, the rim is pale, fields bulge between the veins, and halves
arch where the leaf itself is not modelled. The pictures come from prepare/leaf_thickness.py."""
from materials.shared.compact_graph import CompactGraph
from materials.vegetation.tree.near_leaves.leaf_files import file_of
from materials.vegetation.tree.near_leaves.leaf_layout import OWN_PLACE
from materials.vegetation.tree.near_leaves.leaf_nodes import drawn, linked, own_place, picture_nodes, sheets

VEIN_SHARE = .6                         # of the passing light that a thick vein takes away
RIM_LIGHTER, RIM_COLOUR = .5, .75       # how much lighter the rim is than the leaf, and its strength of colour
BULGE = .0114                           # height of a field against the length of the leaf
ARCH = .22                              # height of the arch of a half leaf against its width
PATCHES, RIM_PATCHES = (3.5, 31.), (9., 7.)          # how many along a leaf, and which draw


def give(materials, folder, look, length_m):
    """materials: of the near leaves, which have their own copies. look: group "material" of the recipe; "arch" is 0 for modelled leaves.
    length_m: of the leaves."""
    vein_share = 1-(1-VEIN_SHARE)**look["veins"]
    for material in materials:
        stems = {stem for stem, kind in picture_nodes(material).values() if kind == "albedo"}
        g = CompactGraph(material)
        veins, rim, bulge = g.channels(g.picture(file_of(folder, stems, "_thickness.png")))
        rim = g.math("MULTIPLY", rim, g.smooth_range(patches(g, *RIM_PATCHES), .3, .6))         # an even rim looks drawn
        passing = g.math("MULTIPLY", g.math("MULTIPLY_ADD", veins, -vein_share, 1.), look["light_through"])
        patchy = g.math("MULTIPLY_ADD", patches(g, *PATCHES), 4*look["patches"], 1-2*look["patches"])
        for sheet, passes in sheets(g):
            lighter = round_one(g, drawn(g, 211.), look["between_leaves"]*(1 if passes else .5))          # light that passes differs twice as much
            colour = g.scaled(linked(sheet.inputs["Base Color"]), g.math("MULTIPLY", lighter, patchy))
            if passes:
                colour = g.scaled(colour, passing)
            g.put(sheet.inputs["Base Color"], g.blend(rim, colour, g.scaled(colour, 1+RIM_LIGHTER*look["rim"], RIM_COLOUR)))
            bump = g.add("ShaderNodeBump")
            bump.inputs["Distance"].default_value = BULGE*length_m*look["bulge"]
            g.put(bump.inputs["Height"], bulge)
            normal = linked(sheet.inputs["Normal"])
            g.put(bump.inputs["Normal"], arched(g, normal, ARCH*look["arch"]) if look["arch"] else normal)
            g.put(sheet.inputs["Normal"], bump.outputs[0])


def round_one(g, value, spread):
    """A number from 0 to 1 as a factor round 1."""
    return g.math("MULTIPLY_ADD", value, 2*spread, 1-spread)


def patches(g, per_leaf, draw):
    """Soft patches on a leaf, about .3 to .7, others on every leaf. per_leaf: how many along it."""
    noise = g.add("ShaderNodeTexNoise", noise_dimensions="4D")
    g.put(noise.inputs["Vector"], g.vector_math("MULTIPLY", own_place(g), (.6, 1., 0.)))
    g.put(noise.inputs["W"], g.math("MULTIPLY", g.attribute("leaf-tone"), draw*10))
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = per_leaf, 1.5
    return noise.outputs["Fac"]


def arched(g, normal, height):
    """The normal turned as on two halves that arch between midrib and rim. height: of the arch against the width of a half."""
    from_midrib = g.math("MULTIPLY_ADD", g.separate(own_place(g))[0], 2., -1.)
    slope = g.math("MULTIPLY", g.math("SIGN", from_midrib), g.math("MULTIPLY_ADD", g.math("ABSOLUTE", from_midrib), -8*height, 4*height))
    slope = g.math("MULTIPLY", slope, upper_or_under(g))
    tangent = g.add("ShaderNodeTangent", direction_type="UV_MAP", uv_map=OWN_PLACE).outputs[0]
    return g.vector_math("NORMALIZE", g.vector_math("SUBTRACT", normal, g.vector_math("SCALE", tangent, scale=slope)))


def upper_or_under(g):
    """1 on the upper side of a leaf, -1 on its underside."""
    return g.math("MULTIPLY_ADD", g.add("ShaderNodeNewGeometry").outputs["Backfacing"], -2., 1.)
