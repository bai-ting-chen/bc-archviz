"""What grows on bark, from thin to thick: a green film of algae on plate faces, crusts of lichen, and cushions of moss.

Each layer covers the share of the trunk that "wear" in the settings gives it. The cracks cut every layer on ridged bark; smooth
bark has none, so a layer stays whole there.
"""
import math
from statistics import NormalDist


FILM = .8, .88, .6                                       # factor on the bark under the green film, olive to grey-green
FILM_SOFT, FILM_GRAIN = 1.2, .5                          # width of its edge, in the units of "bark-side"; how far the bark's grain breaks it
UPSIDE_MORE = .6                                         # what the upper side of leaning wood adds for film and moss
LICHEN, LICHEN_COVER = (.36, .385, .33), .75
LICHEN_CELL, LICHEN_RADIUS = .1, .46                     # one crust or none in every cell: its size in trunk diameters, largest radius in cells
LICHEN_BENT = .35                                        # how far noise pulls the outline about, in cells
LICHEN_PATCHES = (.6, .7), (.2, .4)                      # patch width in trunk diameters, and its part of the result
BARK_VALUE = .16                                         # usual value of bark, so that a crust keeps the light and dark under it
MOSS, MOSS_COVER = (.05, .072, .014), .9
FIELD_DEVIATION = .6                                     # spread of a field of patches
TUKEY, TUKEY_GAIN = .135, 5.05                           # share of a normal distribution as a formula
LEAST_COVER = .001                                       # where that formula still holds
FOOT_MORE, CORNER_MORE = .9, 1.6                         # what the lowest trunk and a sheltered corner add for moss


def threshold(g, cover):
    """Value that a field of patches passes on the given share of the bark. cover: a number, or a socket where each tree has its own."""
    if isinstance(cover, (int, float)):
        return FIELD_DEVIATION*NormalDist().inv_cdf(1-min(cover, .95))
    cover = g.math("MAXIMUM", g.math("MINIMUM", cover, .95), LEAST_COVER)
    # The same curve within a hundredth, by Tukey's formula.
    less = g.math("SUBTRACT", g.math("POWER", g.math("SUBTRACT", 1., cover), TUKEY), g.math("POWER", cover, TUKEY))
    return g.math("MULTIPLY", less, FIELD_DEVIATION*TUKEY_GAIN)


def grown(spot, colour, roughness):
    """Colour and roughness with everything that grows on the bark, thin things first, and the share of moss (None without any)."""
    colour = filmed(spot, colour)
    colour = crusted(spot, colour)
    return mossy(spot, colour, roughness)


def filmed(spot, colour):
    """The colour with the green film of algae on the damp side."""
    cover = spot.cover("film")
    if not cover:
        return colour
    g = spot.g
    # "bark-side" is the cosine of the way around from the damp flank, so the edge of a flank of this cover lies here.
    edge = g.math("COSINE", g.math("MULTIPLY", cover, math.pi))
    side = g.math("MULTIPLY_ADD", g.attribute("bark-upside"), UPSIDE_MORE, spot.side)
    side = g.math("MULTIPLY_ADD", g.math("SUBTRACT", spot.grain((60., 60., 25.)), .5), FILM_GRAIN*2, side)
    film = g.math("MULTIPLY", g.grown(g.smooth_range(side, *(g.math("ADD", edge, away) for away in (-FILM_SOFT/2, FILM_SOFT/2))), cover), spot.face)
    return g.blend(film, colour, g.blend(1., colour, FILM, mode="MULTIPLY"))


def crusted(spot, colour):
    """Pale crusts of several sizes in loose groups."""
    cover = spot.cover("lichen")
    if not cover:
        return colour
    g, cell_m = spot.g, LICHEN_CELL*spot.diameter_m
    bend = g.add("ShaderNodeTexNoise")
    g.put(bend.inputs["Vector"], spot.place)
    bend.inputs["Scale"].default_value, bend.inputs["Detail"].default_value = 1.6/cell_m, 4
    bent = g.add("ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    g.put(bent.inputs[0], bend.outputs["Color"])
    bent.inputs[1].default_value = (2*LICHEN_BENT*cell_m,)*3
    g.put(bent.inputs[2], spot.place)
    cells = g.add("ShaderNodeTexVoronoi")
    g.put(cells.inputs["Vector"], bent.outputs[0])
    cells.inputs["Scale"].default_value = 1/cell_m
    own = g.add("ShaderNodeSeparateColor")
    g.put(own.inputs[0], cells.outputs["Color"])
    # A group takes in half as much again as the cover, and in it most cells hold a crust.
    start = threshold(g, cover*3 if isinstance(cover, float) else g.math("MULTIPLY", cover, 3.))
    group = g.smooth_range(spot.area(34, LICHEN_PATCHES), *(g.math("ADD", start, away) for away in (-.2, .4)))
    radius = g.math("MULTIPLY", g.math("MULTIPLY", own.outputs["Red"], group), LICHEN_RADIUS)
    crust = g.grown(g.smooth_range(g.math("SUBTRACT", radius, cells.outputs["Distance"]), 0., .06), cover)
    grey = g.add("ShaderNodeRGBToBW")
    g.put(grey.inputs[0], colour)
    texture = g.math("MINIMUM", g.math("MULTIPLY_ADD", grey.outputs[0], .5/BARK_VALUE, .45), 1.4)
    texture = g.math("MULTIPLY", texture, g.math("MULTIPLY_ADD", spot.grain((160.,)*3), .6, .7))
    return g.blend(g.math("MULTIPLY", g.math("MULTIPLY", crust, spot.face), LICHEN_COVER), colour, g.scaled(LICHEN, texture))


def mossy(spot, colour, roughness):
    """Cushions that start in corners which hold water, on upper sides and at the foot, and climb along the ridges."""
    cover = spot.cover("moss")
    if not cover:
        return colour, roughness, None
    g = spot.g
    low = g.math("SUBTRACT", 1., g.smooth_range(spot.height, 0., g.moss_climbs(cover)))
    held = g.math("MAXIMUM", g.math("MAXIMUM", g.attribute("bark-moss-corner"), g.attribute("bark-crotch")),
                  g.math("MULTIPLY", g.attribute("bark-upside"), UPSIDE_MORE))
    place = g.math("MULTIPLY_ADD", held, CORNER_MORE, g.math("MULTIPLY", low, FOOT_MORE))
    place = g.math("MULTIPLY_ADD", spot.side, .4, place)
    tuft = spot.grain((90., 90., 60.))
    moss = g.moss_share(spot, g.math("SUBTRACT", place, threshold(g, cover)), tuft)
    moss = g.math("MULTIPLY", g.grown(moss, cover), MOSS_COVER)
    colour = g.blend(moss, colour, g.moss_colour(MOSS, tuft))
    return colour, g.math("MULTIPLY_ADD", moss, g.math("SUBTRACT", 1., roughness), roughness), g.math("MULTIPLY", moss, g.math("MULTIPLY_ADD", tuft, .8, .4))
