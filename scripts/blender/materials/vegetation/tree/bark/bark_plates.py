"""Every plate of the bark its own: as each brick of a good wall has its own tone, colour, height and roughness.

prepare_scan.py numbers the plates of a scan and the blocks they break into. Here a plate draws its lot from that number and the tile it lies in, so the
same plate one tile further looks different. The lot also decides, where two sets of bark meet, which set a plate comes from.
"""
from pathlib import Path

import bpy

from materials.vegetation.tree.bark import bark_disturbance


APART_PATCHES, LEAST_APART = ((.4, .65), (.13, .35)), .25  # areas where plates differ in tone, as in bark_disturbance; what is left between them
TONE_DOUBLINGS = .15                    # reach of a plate's own tone either way
WARMTH = .02, 0., -.03                  # reach in red, green and blue
TILT_ACROSS, TILT_ALONG = .3, .06        # steepest lean of a block across and along the ridges
LIP_RIDGES, LIP_FROM, LIP_TO = .05, .03, .16              # height of the lifted edge beside a groove; depth under the plate tops where it is
LIFTED_LOTS = .45, .75                  # draws of the plates whose edges stand up
HEIGHT_SPREADS = .8                     # reach in spreads of the relief
ROUGHNESS = .07
OUTLINE, FAINTEST_OUTLINE = .8, .25      # strength of the cracks round the plates, and of the faintest against the strongest
OUTLINE_DEPTH_SPREADS = .8              # their depth, in spreads of the relief
BREAK_DEPTH_RIDGES, BREAK_DARKNESS = .2, .75             # breaks across a plate: as deep and dark as a middling groove
BREAK_PATCHES, FAINT_AREAS = ((.35, .65), (.13, .4)), .45 # areas of strong and of faint breaks, as in bark_disturbance; strength in the faint ones


def plate_picture(folder, name):
    """One of the pictures prepare_scan.py made of a scan, as numbers."""
    path = Path(folder)/f"derived/{name}.png"
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing: run prepare_scan.py on this scan first")
    image = bpy.data.images.load(str(path), check_existing=True)
    image.colorspace_settings.name = "Non-Color"
    image.alpha_mode = "CHANNEL_PACKED"
    return image


def lots(g, place, folder):
    """Random numbers from 0 to 1 for the block at a place, which counts in tiles: three as a colour, and a fourth."""
    picture = g.add("ShaderNodeTexImage", image=plate_picture(folder, "wide-blocks"), interpolation="Closest")
    g.put(picture.inputs[0], place)
    number = g.add("ShaderNodeSeparateColor")
    g.put(number.inputs[0], picture.outputs[0])
    step = g.math("ROUND", g.math("MULTIPLY", number.outputs["Blue"], 255/40))
    row = g.math("FLOOR", g.math("DIVIDE", step, 3.))
    column = g.math("SUBTRACT", step, g.math("MULTIPLY", row, 3.))
    here = g.add("ShaderNodeSeparateXYZ")
    g.put(here.inputs[0], place)
    seed = g.add("ShaderNodeCombineXYZ")
    for axis, step_there, part in (("X", column, "Red"), ("Y", row, "Green")):
        tile = g.math("ADD", g.math("FLOOR", here.outputs[axis]), g.math("SUBTRACT", step_there, 1.))
        g.put(seed.inputs[axis], g.math("MULTIPLY_ADD", number.outputs[part], 255., g.math("MULTIPLY", tile, 311.)))
    chance = g.add("ShaderNodeTexWhiteNoise", noise_dimensions="2D")
    g.put(chance.inputs["Vector"], seed.outputs[0])
    return chance.outputs["Color"], chance.outputs["Value"]


def edges(g, place, folder, output="Color"):
    """As a colour: the outline of the plates, the grooves inside wide plates, and how deep the grooves would like to be. As
    "Alpha": the cross section of a furrow."""
    picture = g.add("ShaderNodeTexImage", image=plate_picture(folder, "wide-outlines"))
    g.put(picture.inputs[0], place)
    return picture.outputs[output]


def to_the_middle(g, place, folder):
    """Way from a place to the middle of its block, in tiles."""
    picture = g.add("ShaderNodeTexImage", image=plate_picture(folder, "block-centres"), interpolation="Closest")
    g.put(picture.inputs[0], place)
    high_low = g.add("ShaderNodeSeparateColor")
    g.put(high_low.inputs[0], picture.outputs["Color"])
    away = g.add("ShaderNodeCombineXYZ")
    for axis, high, low in (("X", high_low.outputs["Red"], high_low.outputs["Green"]), ("Y", high_low.outputs["Blue"], picture.outputs["Alpha"])):
        value = g.math("MULTIPLY_ADD", high, 255*256/65535, g.math("MULTIPLY", low, 255/65535))
        g.put(away.inputs[axis], g.math("SUBTRACT", value, .5))
    return away.outputs[0]


def wish_in_deviations(g, blue):
    """How deep a groove wants to be, in standard deviations, from the channel that stores it."""
    return g.math("MULTIPLY_ADD", blue, 6., -3.)


def tilted(g, lot, to_middle, ridges, width_to_height):
    """Height by which a block leans, in ridge widths: one edge lifted, the other tucked under its neighbour. 0 at its middle."""
    total = 0.
    for draw, away, size, slope in zip(g.channels(lot), g.separate(to_middle), (ridges, ridges/width_to_height), (TILT_ACROSS, TILT_ALONG)):
        total = g.math("MULTIPLY_ADD", g.math("MULTIPLY_ADD", draw, 2*slope*size, -slope*size), away, total)
    return total


def lifted(g, below, lot, own_lots, to_middle, ridges, width_to_height):
    """Plates have thickness: they lean, and the edges of some stand up a little beside a groove. In ridge widths."""
    edge = g.smooth_range(below, 0., LIP_FROM)
    edge = g.math("MULTIPLY", edge, g.math("SUBTRACT", 1., g.smooth_range(below, LIP_FROM, LIP_TO)))
    edge = g.math("MULTIPLY", edge, g.smooth_range(lot, *LIFTED_LOTS))
    return g.math("MULTIPLY_ADD", edge, LIP_RIDGES, tilted(g, own_lots, to_middle, ridges, width_to_height))


def apart(g, diameter_m):
    """How far the tones of neighbouring plates lie apart: far in some areas, and hardly in others."""
    area = bark_disturbance.field(g, diameter_m, 81, APART_PATCHES)
    return g.math("MULTIPLY_ADD", g.smooth_range(area, -.6, .9), 1-LEAST_APART, LEAST_APART)


def varied(g, maps, lot, look, spread):
    """Give the maps of one scan the plate's own tone, colour, height and roughness. The cracks keep theirs."""
    colour, height, normal, roughness, crack = maps
    tone, warmth, lift = (g.math("MULTIPLY_ADD", draw, 2., -1.) for draw in g.channels(lot))
    hue = g.add("ShaderNodeCombineColor")
    for socket, reach in zip(("Red", "Green", "Blue"), WARMTH):
        g.put(hue.inputs[socket], g.math("MULTIPLY_ADD", warmth, reach, 1.))
    shown = g.math("MULTIPLY", tone, apart(g, look["trunk_diameter_m"]))
    colour = g.scaled(colour, g.math("POWER", 2., g.math("MULTIPLY", shown, TONE_DOUBLINGS)))
    colour = g.blend(1., colour, hue.outputs[0], mode="MULTIPLY")
    plate = g.math("SUBTRACT", 1., crack, clamp=True)
    height = g.math("MULTIPLY_ADD", g.math("MULTIPLY", lift, plate), HEIGHT_SPREADS*spread, height)
    return colour, height, normal, g.math("MULTIPLY_ADD", tone, ROUGHNESS, roughness, clamp=True), crack


def outlined(g, maps, outline, lot, spread):
    """Cut the cracks round the plates, above all across the grain, where scans show them too faintly, round some more than round others."""
    colour, height, normal, roughness, crack = maps
    cut = g.math("MULTIPLY", outline, g.math("MULTIPLY", g.math("MULTIPLY_ADD", lot, 1-FAINTEST_OUTLINE, FAINTEST_OUTLINE), OUTLINE))
    height = g.math("MULTIPLY_ADD", cut, -OUTLINE_DEPTH_SPREADS*spread, height)
    return colour, height, normal, roughness, g.math("MAXIMUM", crack, cut)


def breaks(g, place, folder):
    """1 on the breaks across the plates."""
    picture = g.add("ShaderNodeTexImage", image=plate_picture(folder, "wide-blocks"))
    g.put(picture.inputs[0], place)
    return picture.outputs["Alpha"]


def broken(g, maps, top, breaks, relief_ridges, look):
    """Cut the breaks across the plates down from the plate tops, strong in some areas and faint in others.
    "cross_breaks" is their strength on the species, 0 to 1: less where breaks are mostly hairlines.
    relief_ridges: depth of one unit of height, in ridge widths."""
    colour, height, normal, roughness, crack = maps
    strong = g.smooth_range(bark_disturbance.field(g, look["trunk_diameter_m"], 21, BREAK_PATCHES), -.6, .5)
    breaks = g.math("MULTIPLY", breaks, g.math("MULTIPLY", g.math("MULTIPLY_ADD", strong, 1-FAINT_AREAS, FAINT_AREAS), look["cross_breaks"]))
    floor = g.math("MULTIPLY_ADD", breaks, -BREAK_DEPTH_RIDGES/relief_ridges, top)
    height = g.math("MULTIPLY_ADD", g.math("GREATER_THAN", breaks, 0.), g.math("SUBTRACT", g.math("MINIMUM", height, floor), height), height)
    return colour, height, normal, roughness, g.math("MAXIMUM", crack, g.math("MULTIPLY", breaks, BREAK_DARKNESS))


def joined(g, mix_maps, share, first, second):
    """Two sets of bark on one wood, as BarkMaps. Every plate comes whole from one of them, by its lot; along the border the
    shallower groove of the two wins, so that no deep groove ends in a step. share: part of the second set, 0 to 1."""
    mixed = type(first)(*mix_maps(g, g.math("GREATER_THAN", share, first.lot), first, second))
    both = g.math("MULTIPLY", g.math("MULTIPLY", share, g.math("SUBTRACT", 1., share)), 4., clamp=True)
    shallower = g.math("MAXIMUM", first.height, second.height)
    border = g.math("MULTIPLY", first.outline, both)
    return mixed._replace(height=g.math("MULTIPLY_ADD", border, g.math("SUBTRACT", shallower, mixed.height), mixed.height))
