"""Maxtree's bark knots: wood with pictures of its own that comes out of the bark.

"bark-knot" is .5 where a knot comes out of the bark, more further up the knot, and less on the bark around it; .5 is a quarter of
the knot's width. Trees without knots do not have it and read 0. A knot is a place the tree has closed over: it wears the colour of
the bark around it at its edge and a duller, darker brown in the middle, and its own picture gives light and dark. The bark's
upright lines run up onto its edge, and a dark seam shows only in places.

"knot_folds", 0 to 1, for bark whose skin is a photograph: the skin itself climbs onto the rim, the middle is darker, and dark folds lie
round it on both sides of the edge, most of them below, as the wood has pushed the bark together there.
"""
import bpy
import numpy as np

from materials.vegetation.tree.bark.bark_disturbance import field
from materials.vegetation.tree.bark.bark_patterns import stretched_noise
from materials.vegetation.tree.bark.picture_arrays import linear_picture

FRAYED, FRAYS_PER_M = .18, (45., 45., 45.)               # how far noise moves the edge, and its waves
ON_KNOT = .45, 1.1                                       # from the bark's colour to the knot's own, over a good quarter of its width
OWN_BRIGHTNESS = .72                                    # of the knot's middle against the bark; real knots are duller and darker (six photos)
LINES_END = .7, 1.2                                      # the bark's lines run out over about a third of the knot
LINE_WIDTH, LINE_LONG, LINE_SHARE = .02, 14., (.5, .62)  # of a line, in trunk diameters; its length against that; noise where it starts and is full
LINE_TONE = .75, .78, .62                                # colour of a line against the bark
SEAM, SEAM_TONE = (.3, .5, .72), .55                     # where the seam starts, is darkest and ends; its brightness
SEAM_PATCHES = (.12, .6), (.04, .3)                      # places where it shows, in trunk diameters, as in bark_disturbance
RELIEF_ENDS = .3, .5                                     # the bark's relief runs out towards the knot
ROUGH = .8

SKIN_ENDS = .72, 1.15                                    # with folds: from the skin of the bark to the knot's own picture
FOLDED_BRIGHTNESS = .3                                   # of the knot's middle against the bark, as in four photos
FOLDS_FROM, FOLDS_TO = -.45, 1.25                        # "bark-knot" where the folds begin on the bark, and end on the knot
FOLDS, FOLD_WIDTH = 12., (.3, 1.)                         # the more, the closer they lie; the wave where a fold starts, and is darkest
FOLD_TONE = .2, .165, .14                                # colour in a fold
FOLD_SWAY, FOLD_SWAYS = .07, ((.6, 1.),)                 # how far a fold leaves the outline of the knot, and over what length
FOLD_ENDS, FOLD_SHOWN = ((.25, 1.),), (-.35, .6)         # length of a fold in trunk diameters; field value from which it shows, and is full
APART_M = 3.7                                            # reads the noise of every fold somewhere else
BETWEEN_FOLDS = .4                                       # of a fold's darkness, on the bark it has pushed up
FOLDS_ABOVE = .35                                        # strength above the knot against below it
FOLD_DEPTH_M = .004


def nearness(g):
    """"bark-knot" with a frayed edge."""
    place = g.noise_place()
    noise = stretched_noise(g, place, FRAYS_PER_M, 3).outputs["Fac"]
    return g.math("MULTIPLY_ADD", g.math("SUBTRACT", noise, .5), 2*FRAYED, g.attribute("bark-knot"))


def relief_share(g):
    """1 on bark, 0 where a knot comes out of it."""
    return g.math("SUBTRACT", 1., g.smooth_range(g.attribute("bark-knot"), *RELIEF_ENDS))


def bark_lines(g, look, near):
    """Share of the bark's upright lines on the edge of a knot."""
    place = g.noise_place()
    wave = .5/(LINE_WIDTH*look["trunk_diameter_m"])
    line = g.smooth_range(stretched_noise(g, place, (wave, wave, wave/LINE_LONG), 3).outputs["Fac"], *LINE_SHARE)
    return g.math("MULTIPLY", line, g.math("SUBTRACT", 1., g.smooth_range(near, *LINES_END)))


def seam(g, look, near):
    """Brightness of the fold between knot and bark: dark in places, and open to the light in others."""
    start, darkest, end = SEAM
    fold = g.math("MULTIPLY", g.smooth_range(near, start, darkest), g.math("SUBTRACT", 1., g.smooth_range(near, darkest, end)))
    places = g.smooth_range(field(g, look["trunk_diameter_m"], 91, SEAM_PATCHES), 0., .8)
    return g.math("MULTIPLY_ADD", g.math("MULTIPLY", fold, places), SEAM_TONE-1, 1.)


def folds(g, look):
    """1 in the dark folds round a knot, on the bark and on the knot alike."""
    away = g.attribute("bark-knot")
    sway = g.math("MULTIPLY", field(g, look["trunk_diameter_m"], 92, FOLD_SWAYS), FOLD_SWAY)
    # Close together at the edge of the knot and wider apart away from it, on both sides.
    from_edge = g.math("ABSOLUTE", g.math("SUBTRACT", g.math("ADD", away, sway), .5))
    count = g.math("MULTIPLY", g.math("SQRT", from_edge), FOLDS)
    wave = g.math("MULTIPLY_ADD", g.math("COSINE", g.math("MULTIPLY", count, 2*np.pi)), .5, .5)
    lines = g.smooth_range(wave, *FOLD_WIDTH)
    # Every fold ends for itself, after a part of the way round.
    own, moved = g.add("ShaderNodeCombineXYZ"), g.add("ShaderNodeVectorMath", operation="ADD")
    g.put(own.inputs["Z"], g.math("MULTIPLY", g.math("ROUND", count), APART_M))
    g.put(moved.inputs[0], g.noise_place())
    g.put(moved.inputs[1], own.outputs[0])
    broken = g.smooth_range(field(g, look["trunk_diameter_m"], 93, FOLD_ENDS, moved.outputs[0]), *FOLD_SHOWN)
    middle = (FOLDS_FROM+FOLDS_TO)/2
    reach = g.math("MULTIPLY", g.smooth_range(away, FOLDS_FROM, middle), g.math("SUBTRACT", 1., g.smooth_range(away, middle, FOLDS_TO)))
    # Weight pushes the bark together below a knot; above it only a few folds stay.
    level = g.add("ShaderNodeSeparateXYZ")
    g.put(level.inputs[0], g.add("ShaderNodeNewGeometry").outputs["Normal"])
    below = g.math("MULTIPLY_ADD", g.smooth_range(level.outputs["Z"], .5, -.2), 1-FOLDS_ABOVE, FOLDS_ABOVE)
    dark = g.math("MULTIPLY_ADD", g.math("MULTIPLY", lines, broken), 1-BETWEEN_FOLDS, BETWEEN_FOLDS)
    return g.math("MULTIPLY", g.math("MULTIPLY", g.math("MULTIPLY", dark, reach), below), look["knot_folds"], clamp=True)


def folded(g, look, colour):
    """The bark's colour with the folds round its knots."""
    return g.blend(folds(g, look), colour, FOLD_TONE, mode="MULTIPLY")


def skin_on_knot(g, look, albedo, gain):
    """The photograph of the skin at its size on the trunk, laid on from all sides, since a knot has no coordinates of the bark."""
    image = bpy.data.images.load(albedo, check_existing=True)
    around_m = np.pi*look["trunk_diameter_m"]/look["skin_turns"]
    size = g.add("ShaderNodeVectorMath", operation="MULTIPLY")
    g.put(size.inputs[0], g.object_place())
    size.inputs[1].default_value = (1/around_m, 1/around_m, image.size[0]/image.size[1]/around_m)
    node = g.add("ShaderNodeTexImage", image=image, projection="BOX", projection_blend=.3)
    g.put(node.inputs[0], size.outputs[0])
    return g.blend(1., node.outputs[0], gain, mode="MULTIPLY")


def knot(g, stem, part, look, skin_albedo):
    """Surface of a knot: its own pictures, brought to the colour of the bark around it, so only the light and dark of the wood and
    a little of its hue stand out."""
    albedo = f"{stem}{part}_albedo.jpg"
    uv = g.add("ShaderNodeUVMap", uv_map="vendor-uv").outputs[0]
    bark = tuple(look["skin_colour"] or look["bark_colour"])
    mean = linear_picture(albedo, 256).mean((0, 1))
    # In the middle its hue lies half way between its picture and the bark.
    light = np.array([.2126, .7152, .0722])
    middle = np.sqrt(np.multiply(bark, mean)*(light@bark)/(light@mean))
    middle *= (FOLDED_BRIGHTNESS if look["knot_folds"] else OWN_BRIGHTNESS)*(light@bark)/(light@middle)
    gain = tuple(float(wanted/usual) for wanted, usual in zip(middle, mean))
    own = g.blend(1., g.picture(albedo, True, uv), gain, mode="MULTIPLY")
    near = nearness(g)
    share = g.smooth_range(near, *(SKIN_ENDS if look["knot_folds"] else ON_KNOT))
    grey = g.add("ShaderNodeRGBToBW")
    g.put(grey.inputs[0], own)
    # The light and dark of the knot's picture in the bark's colour.
    tone = g.math("DIVIDE", grey.outputs[0], float(light@middle))
    if look["knot_folds"]:
        usual = linear_picture(skin_albedo, 256).mean((0, 1))
        as_bark = skin_on_knot(g, look, skin_albedo, tuple(float(wanted/value) for wanted, value in zip(bark, usual)))
        colour = folded(g, look, g.blend(share, as_bark, own))
    else:
        line = tuple(channel*tint for channel, tint in zip(bark, LINE_TONE))
        as_bark = g.scaled(g.blend(bark_lines(g, look, near), bark, line), tone)
        colour = g.scaled(g.blend(share, as_bark, own), seam(g, look, near))
    normal = g.add("ShaderNodeNormalMap", uv_map="vendor-uv")
    g.put(normal.inputs["Color"], g.picture(albedo.replace("_albedo.", "_normal."), False, uv))
    if look["knot_folds"]:
        bump = g.add("ShaderNodeBump")
        g.put(bump.inputs["Normal"], normal.outputs[0])
        g.put(bump.inputs["Height"], g.math("MULTIPLY", folds(g, look), -1.))
        bump.inputs["Distance"].default_value = FOLD_DEPTH_M
        normal = bump
    surface = g.add("ShaderNodeBsdfPrincipled")
    g.put(surface.inputs["Base Color"], g.toned(colour))
    surface.inputs["Roughness"].default_value = ROUGH
    g.put(surface.inputs["Normal"], normal.outputs[0])
    return g.finish(surface.outputs[0])
