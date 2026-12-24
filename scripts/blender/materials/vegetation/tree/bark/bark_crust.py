"""Pale crusts and specks that belong to old bark: broken into grains, on the tops of the ridges, everywhere some and in places more.

"crust" is about the share of the ridge tops they take, a species value; it is part of the bark and no layer of wear.
Sizes count in ridge widths of the trunk.
"""
from statistics import NormalDist

from materials.vegetation.tree.bark.bark_disturbance import field
from materials.vegetation.tree.bark.bark_patterns import stretched_noise
from materials.vegetation.tree.bark.scan_facts import trunk_ridge_m

KINDS = (.45, .4, 1.3), (.16, .35, .9), (.06, .25, 0.)   # crusts, specks and dots: size, part of the cover, how far grains break them up
GRAIN, SURFACE = .06, .1                 # size of those grains, and of the light and dark on a crust
NOISE_DEVIATION = .115                   # standard deviation of Blender's noise around .5
SOFT = .12                               # edge of a speck, in units of that noise
PATCHES = (.35, .6), (.1, .5)            # places with more and with fewer: width in trunk diameters, and part of the result
LEAST, MOST = .3, 2.4                    # share in the poorest and in the richest place, against the average
TOP_ENDS = .03, .12                      # depth under the plate tops, in ridge widths, where the specks thin out and end
PALE, HIDES = (.36, .365, .335), .65     # colour, and how much of the bark under it a speck hides


def specked(spot, colour):
    """The colour with its pale crusts and specks."""
    cover = spot.look["crust"]
    if not cover or "crust" in spot.look["layers_off"]:
        return colour
    g, ridge_m = spot.g, trunk_ridge_m(spot.look)

    def noise(size, detail):
        return stretched_noise(g, spot.place, (1/(2*size*ridge_m),)*3, detail).outputs["Fac"]
    rich = g.smooth_range(field(g, spot.diameter_m, 61, PATCHES), -.9, .9)
    grains = g.math("SUBTRACT", noise(GRAIN, 2), .5)
    share = 0.
    for size, part, broken in KINDS:
        spread = NOISE_DEVIATION*(1+broken**2)**.5
        few, many = (.5+spread*NormalDist().inv_cdf(1-min(cover*part*more, .5)) for more in (LEAST, MOST))
        limit = g.math("MULTIPLY_ADD", rich, many-few, few)
        speck = g.math("MULTIPLY_ADD", grains, broken, noise(size, 3))
        share = g.math("MAXIMUM", share, g.smooth_range(speck, limit, g.math("ADD", limit, SOFT)))
    top = g.math("SUBTRACT", 1., g.smooth_range(spot.below, *TOP_ENDS))
    share = g.math("MULTIPLY", g.math("MULTIPLY", share, top), g.math("SUBTRACT", 1., spot.skin, clamp=True))
    return g.blend(g.math("MULTIPLY", share, HIDES), colour, g.scaled(PALE, g.math("ADD", noise(SURFACE, 3), .5)))
