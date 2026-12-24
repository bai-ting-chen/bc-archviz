"""Broad colour of the bark: dark parts that have a cause, areas of different hue between them, and places where a block fell.

Every part adds doublings of red, green and blue, so parts lie over each other without going grey. "colour_strength" makes the
hues weaker or stronger; light and dark keep theirs. The causes are the places the geometry marks: "bark-under-limb", "bark-saddle",
"bark-underside" and "bark-height". "limb_darkening" is the strength of the first on limbs, 0 to 1. Nothing is washed on: every change of hue or tone is taken by whole blocks (bark_spot.py). The relief has
colours of its own: faces are weathered grey, walls brown, and worn edges pale. Smooth bark has fainter areas. Sizes are shares of the trunk's diameter.
"""
import numpy as np

from materials.vegetation.tree.bark.bark_aging import grown_diameter_m

LIMB_FROM, LIMB_TO = .75, .35                            # share of the trunk's diameter where wood starts to darken, and is dark
DARK_LIMB, DARK_UNDERSIDE = .75, .6                      # brightness of a dark part against the bark around it
SOFT_BROW, BROW_CHANGE = .55, 6.                         # a brow of this brightness ends softly, over so many times the usual edge; a black one sharply
# On eight real trunks hue changes by a tenth to a fifth from place to place, but brightness from half to twice. So the hues are
# close together, one family from grey-brown to warm brown without any blue, and the relief carries the contrast.
RED_BROWN, COLD_GREY, OLIVE, WARM_GREY = (1.1, .98, .86), (.99, 1., .99), (1., 1.01, .88), (1.04, .99, .94)
HUE_LIMIT, HUE_CHANGE = .22, 7.                          # field value beyond which an area takes its hue; width of the change against a sharp edge
FACE, WALL, WORN_EDGE = (1.02, 1., 1.), (.62, .5, .38), 1.28            # colour of the relief: weathered top, broken side and floor, rubbed edge
WALL_FROM, WALL_TO, EDGE_FROM, EDGE_TO = .05, .16, .02, .1              # depth under the plate tops, in ridge widths
HUE_PATCHES = (.55, .65), (.22, .35)                     # patch width in trunk diameters, and its part of the result
TONE_PATCHES = (.45, .6), (.16, .5)
TONE_DOUBLINGS = .8                                      # how dark the dark areas are
LIGHT_SHARE = .5                                         # how much of the darkness of the dark areas the light ones go the other way
DARK_IN_CRACKS = .3                                      # how far the cracks run ahead of the plates into a dark area
ON_SMOOTH_BARK = .25                                     # strength of the areas there
SHED, SHED_ABOVE = (.62, .5, .42), .985                  # colour where a block fell off not long ago, and the lots that did


class Doublings:
    """A sum of colour changes, each with its share at every place, in doublings of red, green and blue."""

    def __init__(self, g):
        self.g, self.total = g, [0., 0., 0.]

    def add(self, share, gain, strength=1.):
        """gain: factor on the colour where the share is 1, one value or one per channel."""
        for i, value in enumerate(np.log2(np.broadcast_to(gain, 3))*strength):
            self.total[i] = self.g.math("MULTIPLY_ADD", share, float(value), self.total[i])

    def applied(self, colour):
        gain = self.g.add("ShaderNodeCombineColor")
        for name, value in zip(("Red", "Green", "Blue"), self.total):
            self.g.put(gain.inputs[name], self.g.math("POWER", 2., value))
        return self.g.blend(1., colour, gain.outputs[0], mode="MULTIPLY")


def painted(spot, colour):
    """Lay the broad colour over the bark. The light and dark of its plates and cracks stays."""
    change, off = Doublings(spot.g), spot.look["layers_off"]
    if "broad-colour" not in off:
        dark_parts(spot, change)
        areas(spot, change)
        shed_blocks(spot, change)
    if "relief-colour" not in off:
        relief_colours(spot, change)
    return change.applied(colour)


def dark_parts(spot, change):
    """Limbs, the wood below a crotch or a limb, and the lower side of leaning wood."""
    g, look = spot.g, spot.look
    thin = g.math("DIVIDE", grown_diameter_m(g, look), spot.diameter_m)
    above_fork = spot.edged("bark-height", .4, .6)
    limb = g.math("MAXIMUM", g.smooth_range(thin, LIMB_FROM, LIMB_TO), above_fork)
    change.add(g.math("MULTIPLY", limb, look["limb_darkening"]), DARK_LIMB)
    brow = look["brow_brightness"]
    soft = BROW_CHANGE if brow >= SOFT_BROW else brow/SOFT_BROW
    under = g.math("MAXIMUM", spot.edged("bark-under-limb", .5, .6, soft), spot.edged("bark-saddle", .5, .65, soft))
    change.add(g.math("MULTIPLY", under, g.math("MULTIPLY_ADD", spot.skin, look["brow_on_smooth_bark"]-1, 1.)), brow)
    change.add(spot.edged("bark-underside", .4, .55), DARK_UNDERSIDE)


def areas(spot, change):
    """Areas of another hue, and light and dark ones, with a cause: the damp side, runs of water and the ground."""
    g = spot.g

    def fainter(share):
        return g.math("MULTIPLY", share, g.math("MULTIPLY_ADD", spot.skin, ON_SMOOTH_BARK-1, 1.))

    hue, other = spot.weathered(11, HUE_PATCHES), spot.area(14, HUE_PATCHES)
    red, cold = spot.beyond(hue, HUE_LIMIT, HUE_CHANGE), spot.beyond(hue, -HUE_LIMIT, HUE_CHANGE)
    rest = g.math("SUBTRACT", g.math("SUBTRACT", 1., red), cold)
    olive = g.math("MULTIPLY", rest, spot.beyond(other, HUE_LIMIT, HUE_CHANGE))
    for share, gain in ((red, RED_BROWN), (cold, COLD_GREY), (olive, OLIVE), (g.math("SUBTRACT", rest, olive), WARM_GREY)):
        change.add(fainter(share), gain, spot.look["colour_strength"])
    # Dark areas darken the cracks first and the faces of the plates less. Light and dark go both ways.
    tone = fainter(g.math("MULTIPLY_ADD", spot.crack, -DARK_IN_CRACKS, spot.weathered(13, TONE_PATCHES)))
    change.add(g.math("MULTIPLY_ADD", g.math("MAXIMUM", tone, 0.), LIGHT_SHARE-1, tone), 2**TONE_DOUBLINGS)


def shed_blocks(spot, change):
    """Blocks fall where the bark is loose or was hurt, never just anywhere."""
    g = spot.g
    hurt = g.smooth_range(g.math("MAXIMUM", g.attribute("bark-loose"), g.attribute("bark-event")), .3, .7)
    change.add(g.math("MULTIPLY", g.smooth_range(spot.block, SHED_ABOVE, SHED_ABOVE+.005), g.math("SUBTRACT", hurt, spot.skin, clamp=True)), SHED)


def relief_colours(spot, change):
    """Weathered tops, brown walls and rubbed edges of the plates."""
    g = spot.g
    wall = g.smooth_range(spot.below, WALL_FROM, WALL_TO)
    on_ridged = g.math("SUBTRACT", 1., spot.skin, clamp=True)
    edge = g.math("MULTIPLY", g.smooth_range(spot.below, 0., EDGE_FROM), g.math("SUBTRACT", 1., g.smooth_range(spot.below, EDGE_FROM, EDGE_TO)))
    for share, gain in ((g.math("SUBTRACT", 1., wall), FACE), (wall, WALL), (edge, WORN_EDGE)):
        change.add(g.math("MULTIPLY", share, on_ridged), gain)
