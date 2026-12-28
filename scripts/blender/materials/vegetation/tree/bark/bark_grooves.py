"""Every groove of the bark its own depth: many are hairlines, some middling, a few deep and black. Grooves of one depth look
like cement.

Grooves follow lines that prepare_scan.py traces through the scan from plate to plate; along each line the depth swells and fades
slowly, so deep furrows are long and connected. Two random fields change that from tile to tile, a tall one, and a short one that
lets the depth rise and fall a little. They count in ridges of the scan and run on past the edge of the tile, so they never repeat. The thicker the wood, the deeper its grooves and the more deep ones among them; that moves the average
only, and the spread from groove to groove stays. Each limb also has its own offset, "bark-limb" from -1 to 1, so that limbs of
one thickness differ. Depths ease towards the thickness of the bark, which no
groove passes. Drawing every stretch by itself fits the counts on real trunks better, but its clumps look like stains.
"""
import numpy as np


DEPTH_EXPONENT = .6                                     # depth against the wood's thickness; the width follows ridge_shrink_exponent
LIMB_DOUBLINGS, LIMB_DEVIATIONS = .45, .5               # reach of a limb's own offset on its depth and on that turn
DEEP_SHARE, HAIRLINE_DOUBLINGS = 1.7, -3.4              # a deep groove against the thickest bark, before it eases, and a hairline against it
HAIRLINE_BELOW, DEEP_ABOVE = -.5, 1.                    # deviations of the tall field: about 40 % hairlines and 30 % deep grooves on a trunk
DEEP_LATER = .15                                        # what each halving of the diameter adds to the second,
HAIRLINE_LATER, HAIRLINE_HALVINGS = .25, (1.6, 2.3)     # and wood between these halvings to the first: 50 % hairlines at a fifth
LINE_PART = .9                                          # part of the scan's groove lines in that depth; the field changes it from tile to tile
FURROW_FROM = .1, .75                                   # depth against a deep groove where a groove starts to widen, and is a furrow
INSIDE_WIDE_PLATES = .2                                 # depth left to a groove that a wide plate has closed
STREAKS = ((1.3, 8.), .65), ((.5, 3.), .35)             # width and height of the waves in ridges, and their parts
BARK_GROWTH_M, FULL_TREE_M = .2, 1.                     # diameter by which most of the bark has grown; one with bark of full thickness
GROOVE_RIDGES = 2.5, 14.                                # width and height of its waves
ALONG_RIDGES, ALONG_DOUBLINGS = (1.2, 2.4), .3          # the short field: size of its waves, and its strength
NOISE_DEVIATION = .13                                   # standard deviation of Blender's noise without detail
FULL_CUT_SPREADS = 1.3                                  # a groove this deep in the scan stays open even as a hairline
WIDE_VALLEY_SHARE = .55                                 # depth left to wide valleys, which are not cracks
LEVEL_TO, WALL_FROM, LEVEL_KEEPS = (.3, .06), (.95, .75), .35    # shares of a typical groove where the level top ends and the full wall
                                                        # starts, for hairlines and for deep grooves, which are wider;
                                                        # relief left on the top
SHALLOW_STILL_DARK, SHALLOW_DARKEST = .5, .65           # power of a groove's depth that its darkness follows, and the darkest it may get:
                                                        # only depth makes a crack black, other grooves stay brown
BLACK_FROM, BLACK_AT = .25, .5                          # depth, in ridge widths, where the floor of a crack starts to go black, and is


def waves(g, place, size_ridges, ridges, width_to_height, shift):
    """Noise from about 0 to 1 with waves of the given width and height. place counts in tiles."""
    stretched = g.vector_math("MULTIPLY_ADD", place, (ridges/size_ridges[0], ridges/width_to_height/size_ridges[1], 0.), (shift, shift, 0.))
    noise = g.add("ShaderNodeTexNoise", noise_dimensions="2D")
    g.put(noise.inputs["Vector"], stretched)
    noise.inputs["Scale"].default_value = 1
    noise.inputs["Detail"].default_value = 0
    return noise.outputs["Fac"]


def thickness(g, look):
    """The wood's local diameter against the trunk's."""
    share = g.math("DIVIDE", g.attribute("bark-girth"), np.pi*look["trunk_diameter_m"])
    return g.math("MINIMUM", g.math("MAXIMUM", share, .01), 1.3)


def depth_by_thickness(g, look):
    """Factor on the depth of the relief, 1 on the trunk: it falls faster with the thickness than the width of the ridges."""
    share = thickness(g, look)
    trend = g.math("POWER", share, DEPTH_EXPONENT-look["ridge_shrink_exponent"])
    return g.math("MULTIPLY", trend, g.math("POWER", 2., g.math("MULTIPLY", g.attribute("bark-limb"), LIMB_DOUBLINGS)))


def deepest(g, look, relief_m):
    """Depth of a groove that goes through the whole bark, in units of the scan's height. relief_m: depth of one unit."""
    grown = g.math("EXPONENT", g.math("DIVIDE", g.real_m(g.attribute("bark-girth")), -np.pi*BARK_GROWTH_M))
    bark_m = g.mesh_m(g.math("MULTIPLY", g.math("SUBTRACT", 1., grown), look["thickest_bark_m"]))
    unit_m = g.math("MULTIPLY", g.math("MULTIPLY", g.bark_size(), relief_m), depth_by_thickness(g, look))
    return g.math("DIVIDE", bark_m, g.math("MAXIMUM", unit_m, 1e-5))


def groove_waves(g, place, ridges, width_to_height):
    """The tall and the short field at a place, which counts in tiles."""
    return (waves(g, place, GROOVE_RIDGES, ridges, width_to_height, 0.), waves(g, place, ALONG_RIDGES, ridges, width_to_height, 71.3))


def own_depth(g, line, tall, short, look):
    """Depth of a groove against a deep one, about .1 for hairlines to 1. line: how deep the groove lines of the scan would like to
    be here, in deviations; tall and short: the two fields."""
    halvings = g.math("MAXIMUM", g.math("MULTIPLY", g.math("LOGARITHM", thickness(g, look), 2.), -1.), 0.)
    chance = g.math("DIVIDE", g.math("SUBTRACT", tall, .5), NOISE_DEVIATION)
    chance = g.math("MULTIPLY_ADD", line, LINE_PART, g.math("MULTIPLY", chance, (1-LINE_PART**2)**.5))
    chance = g.math("MULTIPLY_ADD", g.attribute("bark-limb"), LIMB_DEVIATIONS, chance)
    hairline = g.math("MULTIPLY_ADD", g.smooth_range(halvings, *HAIRLINE_HALVINGS), HAIRLINE_LATER, HAIRLINE_BELOW)
    deep = g.smooth_range(chance, hairline, g.math("MULTIPLY_ADD", halvings, DEEP_LATER, DEEP_ABOVE))
    own = g.math("MULTIPLY_ADD", deep, -HAIRLINE_DOUBLINGS, HAIRLINE_DOUBLINGS)
    along = g.math("SUBTRACT", short, .5)
    own = g.math("MULTIPLY_ADD", along, ALONG_DOUBLINGS/NOISE_DEVIATION, own)
    return g.math("POWER", 2., own)


def streaks(g, place, ridges, width_to_height):
    """Noise that runs along the grooves, about 0 and of deviation 1. It frays the edges of dark places."""
    total = 0.
    for i, (size, part) in enumerate(STREAKS):
        noise = waves(g, place, size, ridges, width_to_height, 23.7+i*11.9)
        total = g.math("MULTIPLY_ADD", g.math("SUBTRACT", noise, .5), part/NOISE_DEVIATION, total)
    return total


def with_furrows(g, own, height, crack, top, section, typical):
    """Height and crack mask with furrows where the grooves are deep. section: cross section of a furrow along its line, 1 at
    the floor, from prepare_scan.py. typical: depth of a typical groove in the scan, in units of height."""
    # A shallower furrow is narrower too, so it ends in a point and not like a hole.
    furrow = g.math("SUBTRACT", g.math("ADD", section, g.smooth_range(own, *FURROW_FROM)), 1., clamp=True)
    floor = g.math("MULTIPLY_ADD", furrow, -typical, top)
    return g.math("MINIMUM", height, floor), g.math("MAXIMUM", crack, furrow)


def unequal(g, maps, top, own, look, scan):
    """Give every groove its own depth below the plate tops beside it. The floors of deep, narrow cracks go dark, closed
    grooves go pale. Wide valleys are not cracks: deep and black they would look like burnt stains.
    own: from own_depth. scan: "relief_m" and "trunk_relief_m", the depth of one unit of height at the scan's own size and on
    the trunk; "relief_ridges", the latter in ridge widths; "spread" and "typical_groove" of its height."""
    colour, height, normal, roughness, crack = maps
    typical = scan["typical_groove"]
    deep = DEEP_SHARE*look["thickest_bark_m"]*min(look["trunk_diameter_m"]/FULL_TREE_M, 1.)**DEPTH_EXPONENT/scan["trunk_relief_m"]
    limit = deepest(g, look, scan["relief_m"])
    valley = g.math("MAXIMUM", g.math("SUBTRACT", top, height), 0.)
    cut = g.math("POWER", g.math("DIVIDE", valley, FULL_CUT_SPREADS*scan["spread"], clamp=True), 1.5)
    shallow = g.math("MINIMUM", own, 1.)
    # A hairline is narrow as well as shallow: only the bottom of the scan's groove is left of it.
    narrowed = g.math("MULTIPLY_ADD", g.math("SUBTRACT", 1., cut), g.math("SUBTRACT", shallow, 1.), 1.)
    # Level plate tops with steep sides: the scan's slow fall from the middle of a plate would look like clay.
    start, full = (g.math("MULTIPLY", g.math("MULTIPLY_ADD", shallow, deep_one-hairline, hairline), typical)
                   for hairline, deep_one in (LEVEL_TO, WALL_FROM))
    wall = g.smooth_range(valley, start, full)
    narrowed = g.math("MULTIPLY", narrowed, g.math("MULTIPLY_ADD", wall, 1-LEVEL_KEEPS, LEVEL_KEEPS))
    narrow = g.smooth_range(crack, .1, .4)
    kept = g.math("MULTIPLY_ADD", narrow, 1-WIDE_VALLEY_SHARE, WIDE_VALLEY_SHARE)
    depth = g.math("MULTIPLY", g.math("MULTIPLY", valley, g.math("MULTIPLY", own, deep/typical)), g.math("MULTIPLY", narrowed, kept))
    # A soft ceiling: deep grooves still differ and no floor is cut flat.
    left = g.math("EXPONENT", g.math("DIVIDE", g.math("MULTIPLY", depth, -1.), limit))
    depth = g.math("MULTIPLY", g.math("SUBTRACT", 1., left), limit)
    dark = g.math("DIVIDE", g.math("MULTIPLY_ADD", depth, scan["relief_ridges"], -BLACK_FROM), BLACK_AT-BLACK_FROM, clamp=True)
    dark = g.math("MULTIPLY", dark, g.smooth_range(crack, .2, .55))
    # Shallow grooves are dark too, only less: their darkness falls more slowly than their depth.
    darkness = g.math("POWER", shallow, SHALLOW_STILL_DARK)
    darkness = g.math("MULTIPLY", darkness, SHALLOW_DARKEST)
    crack = g.math("MAXIMUM", g.math("MULTIPLY", crack, darkness), dark)
    return colour, g.math("SUBTRACT", top, depth), normal, roughness, crack
