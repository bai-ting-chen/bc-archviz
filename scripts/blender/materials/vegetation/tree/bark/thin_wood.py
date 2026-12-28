"""Bark of thin wood, from the vendor's own pictures: thin branches, shoots, buds and leaf stalks.

Wood under YOUNG_GIRTH_M[0] in girth is young: olive-brown, darker toward the tips, with pale raised lenticels, pale lichen and a fine
grain along the twig, its relief only shaded. Above that the vendor's picture shows, in the species' bark colour."""
from functools import cache

import bpy
import numpy as np

from materials.vegetation.tree.bark.bark_patterns import stretched_noise
from materials.vegetation.tree.bark.bark_sampling import joint_sampler, mix_maps

YOUNG_GIRTH_M = .095, .25                               # wood is young below the first girth, and not at all above the second
YOUNG_VALUE = .18                                       # value the young bark's colours were chosen at
YOUNG_COLOUR_SHARE = .68                                # share of the young bark's own colour over the species' colour
TONE, GAIN, SATURATION, CONTRAST = .086, 3., .5, .85    # every vendor picture is brought to one tone; its colour and contrast are kept in part
YOUNG_CONTRAST = .44                                    # gamma on the vendor picture of young wood
SHOWS_COLOUR_M = .055, .085                             # girth between which wood takes the species' bark colour

LENTICEL_SPACING_M, LENTICEL_SIZE = .012, .14
LICHEN_PATCH_M, LICHEN_FROM, LICHEN_COLOUR = .04, .6, (.3, .32, .26)
GRAIN_SPACING_PX, GRAIN_STRETCH, GRAIN_WIDTH, GRAIN_DARKENING = 8, 10, .06, .3
TWIG_TONE_M, TWIG_TONE_DRIFT, BUD_TONE_DRIFT = .25, .26, .6
TIP_GIRTH_M, TIP_DARKENING = .008, .35

RIDGE_COLOUR, CAVITY_COLOUR, CAVITY_RANGE = (.88, .91, .955), (.34, .29, .245), (.42, .88)    # high and low places of the vendor's relief
BUD_TINT = .9, .42, .21
STALK_GAINS, STALK_BUD = ((1.7, 1.75, .95), (2.6, 2.8, 1.25)), (1.12, .43, .28)               # on the vendor's own green picture
ROUGHNESS_GAIN, SPECULAR_LEVEL = .75, .2                # bark is porous: at the usual .5 a limb mirrors a bright sky and reads pale
DEPTH_M, DEPTH_GIRTH_M, DEPTH_EXPONENT, YOUNG_DEPTH_M = .035, 2.5, 1.04, .0012
CALM_DEPTH, SHOOT_BUMP = .84, .38                       # share of the depth in calm places, and on young wood apart from its buds


@cache
def mean_tone(path):
    """Mean linear luminance of a picture. The vendor's trunk and branch pictures of one tree differ by up to a third, which
    shows at every joint."""
    image = bpy.data.images.load(str(path), check_existing=True)
    pixels = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(pixels)
    return float((pixels.reshape(-1, 4)[:, :3]**2.2).mean(0) @ np.array([.2126, .7152, .0722]))     # stored as sRGB


def height_name(part):
    """File name of a part's height picture (prepare/prepare_tree.py)."""
    return f"{part.lower().replace('_', '-')}-height.png"


def creases(g, vector, scale):
    """1 away from, 0 on the creases of noise (where it crosses its middle); scale stretches the noise per axis."""
    noise = g.add("ShaderNodeTexNoise", noise_dimensions="2D")
    g.put(noise.inputs["Vector"], g.vector_math("MULTIPLY_ADD", vector, scale, (3.7, 9.2, 0)))
    for name, value in (("Scale", 1), ("Detail", 2.), ("Distortion", .3)):
        noise.inputs[name].default_value = value
    return g.smooth_range(g.math("ABSOLUTE", g.math("SUBTRACT", noise.outputs["Fac"], .5)), 0., GRAIN_WIDTH)


def young_bark(g, look, sample, picture_px):
    """Colour and relief of young wood. Lenticels, lichen and tone lie in the space of the tree; the grain follows the twig."""
    place = g.noise_place()

    def noise(size_m, detail):
        node = g.add("ShaderNodeTexNoise")
        g.put(node.inputs["Vector"], place)
        node.inputs["Scale"].default_value = 1/size_m
        node.inputs["Detail"].default_value = detail
        return node.outputs["Fac"]

    cells = g.add("ShaderNodeTexVoronoi")
    g.put(cells.inputs["Vector"], place)
    cells.inputs["Scale"].default_value = 1/LENTICEL_SPACING_M
    lenticel = g.math("SUBTRACT", 1., g.smooth_range(cells.outputs["Distance"], LENTICEL_SIZE, LENTICEL_SIZE*1.6))
    lichen = g.smooth_range(noise(LICHEN_PATCH_M, 4), LICHEN_FROM, LICHEN_FROM+.06)
    width, height = picture_px
    across = 2*width/GRAIN_SPACING_PX
    grain = sample(lambda vector: creases(g, vector, (across, across*height/width/GRAIN_STRETCH, 0)))
    tips = g.smooth_range(g.attribute("bark-girth"), TIP_GIRTH_M, YOUNG_GIRTH_M[0])
    drift = g.math("MULTIPLY_ADD", g.attribute("bark-bud"), BUD_TONE_DRIFT-TWIG_TONE_DRIFT, TWIG_TONE_DRIFT)
    variation = g.math("SUBTRACT", noise(TWIG_TONE_M, 2), .5)
    tone = g.math("MULTIPLY", g.math("MULTIPLY_ADD", variation, drift, 1.), g.math("MULTIPLY_ADD", tips, TIP_DARKENING, 1-TIP_DARKENING))
    tone = g.math("MULTIPLY", tone, g.math("MULTIPLY_ADD", grain, GRAIN_DARKENING, 1-GRAIN_DARKENING))
    colour = g.scaled(look["twig_colour"], tone)
    colour = g.blend(g.math("MULTIPLY", lenticel, .6), colour, look["lenticel_colour"])
    colour = g.blend(lichen, colour, LICHEN_COLOUR)
    relief = g.math("ADD", g.math("MULTIPLY", grain, .5), g.math("ADD", g.math("MULTIPLY", lenticel, .6), g.math("MULTIPLY", lichen, .3)))
    return colour, relief


def vendor_maps(g, sample, stem, part, heights):
    """Colour at the shared tone, height, normal and gloss of one part's own pictures. heights: path of the height picture by part."""
    albedo = f"{stem}{part}_albedo.jpg"
    colour = g.scaled(sample(albedo, True), GAIN*TONE/mean_tone(albedo), SATURATION)
    colour = g.blend(1-CONTRAST, colour, (TONE*GAIN,)*3)
    return colour, sample(heights[part]), sample(f"{stem}{part}_normal.jpg", vector_map=True), sample(f"{stem}{part}_glossiness.jpg")


def parent_wins(g, own_height, parent_height, share):
    """1 where the parent's bark shows at a joint: the higher plate wins, along a ragged line on a branch that is not welded."""
    bias = g.math("MULTIPLY_ADD", share, 2.2, -1.1)
    ragged = stretched_noise(g, g.noise_place(), (24., 24., 24.), 3).outputs["Fac"]
    band = g.math("MULTIPLY", g.attribute("bark-separate"), g.math("MULTIPLY", share, g.math("SUBTRACT", 1., share)))
    bias = g.math("MULTIPLY_ADD", g.math("SUBTRACT", ragged, .5), g.math("MULTIPLY", band, 5.), bias)
    return g.smooth_range(g.math("ADD", g.math("SUBTRACT", parent_height, own_height), bias), -.08, .08)


def continued_from_parent(g, own, stem, look, heights):
    """The maps with the parent's laid in across the joint, and the share of the parent."""
    sample, share, parent_part = joint_sampler(g)
    parent, *others = (vendor_maps(g, sample, stem, part, heights) for part in look["trunk_parts"])
    for number, other in enumerate(others):
        parent = mix_maps(g, g.math("SUBTRACT", parent_part, number, clamp=True), parent, other)
    return mix_maps(g, parent_wins(g, own[1], parent[1], share), own, parent), share


def shows_colour(g):
    """0 on shoots to 1 on wood thick enough for the species' bark colour."""
    return g.smooth_range(g.attribute("bark-girth"), *SHOWS_COLOUR_M)


def thin_bark(g, sample, stem, part, look, heights, at_joint):
    """Surface shader of thin wood. at_joint: these faces show the parent's bark where they leave it."""
    maps, parent_share = vendor_maps(g, sample, stem, part, heights), None
    if at_joint:
        maps, parent_share = continued_from_parent(g, maps, stem, look, heights)
    colour, vendor_height, normal_colour, gloss = maps
    girth_m, is_stalk = g.attribute("bark-girth"), part.startswith("Branch")
    young = g.math("SUBTRACT", 1., g.smooth_range(girth_m, *YOUNG_GIRTH_M))
    shoot = None if is_stalk else g.math("MULTIPLY", young, g.math("SUBTRACT", 1., g.attribute("bark-bud")))
    if shoot is not None:
        # Less contrast around the vendor's mean, without losing the picture of the twig.
        gamma = g.add("ShaderNodeGamma")
        g.put(gamma.inputs["Color"], g.scaled(colour, 1/(TONE*GAIN)))
        g.put(gamma.inputs["Gamma"], YOUNG_CONTRAST)
        colour = g.blend(shoot, colour, g.scaled(gamma.outputs[0], TONE*GAIN))
    picture = bpy.data.images.load(f"{stem}{part}_albedo.jpg", check_existing=True)
    young_colour, young_height = young_bark(g, look, sample, picture.size)
    colour = g.blend(g.math("MULTIPLY", young, YOUNG_COLOUR_SHARE), colour, g.scaled(young_colour, 1/YOUNG_VALUE), mode="MULTIPLY")
    height = g.math("ADD", vendor_height, g.math("MULTIPLY", g.math("MULTIPLY", young, .55), g.math("SUBTRACT", young_height, vendor_height)))
    grown = g.math("SUBTRACT", 1., young)
    colour = g.blend(grown, colour, g.scaled(colour, 1.13, .68))
    cavity = g.blend(g.smooth_range(height, *CAVITY_RANGE), CAVITY_COLOUR, RIDGE_COLOUR)
    colour = g.blend(grown, colour, cavity, mode="MULTIPLY")
    if at_joint:
        colour = g.scaled(colour, g.math("MULTIPLY_ADD", g.smooth_range(parent_share, 0., .55), .54, 1.))
    if is_stalk:
        colour = stalk_colour(g, sample, f"{stem}{part}_albedo.jpg")
    else:
        colour = g.blend(g.attribute("bark-bud"), colour, BUD_TINT, mode="MULTIPLY")
        middle = TONE*GAIN*RIDGE_COLOUR[1]
        colour = g.blend(shows_colour(g), colour, g.blend(1., colour, tuple(value/middle for value in look["bark_colour"]), mode="MULTIPLY"))
        colour = g.toned(colour)

    surface = g.add("ShaderNodeBsdfPrincipled")
    g.put(surface.inputs["Base Color"], colour)
    # High places are rubbed a little smoother than the vendor's gloss says.
    worn = g.math("MULTIPLY_ADD", g.math("MULTIPLY", g.math("SUBTRACT", 1., gloss), ROUGHNESS_GAIN), .22, .26)
    roughness = g.math("MULTIPLY_ADD", g.smooth_range(height, .33, .72), g.math("SUBTRACT", worn, 1.), 1.)
    roughness = g.math("ADD", roughness, g.math("MULTIPLY", young, g.math("SUBTRACT", look["twig_roughness"], roughness)))
    g.put(surface.inputs["Roughness"], roughness)
    g.put(surface.inputs["IOR"], 1.45)
    g.put(surface.inputs["Specular IOR Level"], g.math("MULTIPLY_ADD", grown, .13, SPECULAR_LEVEL))
    normal, bump = g.add("ShaderNodeNormalMap"), g.add("ShaderNodeBump")
    g.put(normal.inputs["Color"], normal_colour)
    g.put(normal.inputs["Strength"], g.math("MULTIPLY_ADD", young, .06-.18, .18))
    g.put(bump.inputs["Normal"], normal.outputs[0])
    g.put(bump.inputs["Height"], height)
    g.put(bump.inputs["Distance"], relief_depth_m(g, girth_m, shoot))
    g.put(surface.inputs["Normal"], bump.outputs[0])
    return surface.outputs[0]


def stalk_colour(g, sample, albedo):
    """The vendor's green picture, with one tint along each stalk."""
    chance = g.math("FRACT", g.math("MULTIPLY", g.attribute("bark-shift"), 16381.))
    tint = g.blend(g.attribute("bark-bud"), g.blend(chance, *STALK_GAINS), STALK_BUD)
    return g.blend(1., sample(albedo, True), tint, mode="MULTIPLY")


def relief_depth_m(g, girth_m, shoot):
    """Depth of the shaded relief: with the girth, lower in calm places, and lower on young wood than on its buds."""
    depth = g.math("MULTIPLY", g.math("POWER", g.math("DIVIDE", girth_m, DEPTH_GIRTH_M, clamp=True), DEPTH_EXPONENT), DEPTH_M)
    thin = g.math("SUBTRACT", 1., g.smooth_range(girth_m, YOUNG_GIRTH_M[0], .12))
    depth = g.math("ADD", depth, g.math("MULTIPLY", thin, g.math("SUBTRACT", YOUNG_DEPTH_M, depth)))
    places = stretched_noise(g, g.noise_place(), (3.3, 3.3, 1.85)).outputs["Fac"]
    depth = g.math("MULTIPLY", depth, g.math("MULTIPLY_ADD", g.smooth_range(places, .34, .66), 1-CALM_DEPTH, CALM_DEPTH))
    if shoot is None:
        return depth
    return g.math("MULTIPLY", depth, g.math("MULTIPLY_ADD", shoot, SHOOT_BUMP-1., 1.))
