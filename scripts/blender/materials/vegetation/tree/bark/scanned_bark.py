"""The species' cracked bark from a scan: every groove, plate and ridge of it shaped for the place it lies in.

sample_scan() lays the layers over one another, each from a module of its own; cracked_by_age() cuts the result flat where the wood
is still young; shape() turns it into shading and real relief."""
from functools import cache
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

from materials.vegetation.tree.bark import bark_grooves, bark_plates, bark_relief, bark_ridge_shape, bark_small_relief
from materials.vegetation.tree.bark.picture_arrays import averaged, calculated_picture, linear_picture
from materials.vegetation.tree.bark.scan_files import VALUE_CHANNEL
from materials.vegetation.tree.bark.scan_facts import (NO_SCAN, PLAIN_TILE_RIDGES, mean_colour, ridge_lean, ridges_per_tile,
                                                       scan_facts, trunk_relief_m)

AGE_REACH_SPREADS = 2.6                 # the cut level runs this many spreads below to above the scan's mean height
FIRST_CRACKS_AT, UNDER_ALL_GROOVES = .15, 3.             # age at which the usual cut is reached; a depth no groove has, in units of height
SKIN_EDGE_SPREADS, FULL_AGE_FROM = .15, .8              # softness of the edge of smooth skin; the age from which none is left
PLATES_FORM = .45, .85                  # age between which skin gives way to plates
YOUNG_CRACK_EDGE = .2, .4               # crack mask where a first crack starts, and is open
YOUNG_CRACK_DARKNESS = .45              # crack mask of the first cracks against that of old ones
YOUNG_CRACK_DEPTH_SHARE = .35           # first cracks against the full relief at the same ridge size
PLATE_TOP_SHARE = .85                   # share of the scan that lies below its plate tops
TYPICAL_GROOVE_SHARE = .9               # share of the scan that lies less deep under the plate tops than the floor of a typical groove
CRACK_FLOOR_TINT = 1., .72, .5          # hue of a crack floor against the plate top
GRAIN_SURROUNDINGS_RIDGES = .12         # what counts as fine, in ridge widths
FIBRE_RIDGES, FIBRE_CONTRAST = .15, .22 # half length of the fibres, and the deviation of their light and dark
FIBRES_FROM, FIBRES_MORE = .2, 1.6      # strength of the fibres on a block: the least, and what its lot adds
FINE_NORMAL_STRENGTH = .4               # the displaced surface already carries the broad slopes


class BarkMaps(NamedTuple):
    """The bark at one place, as sockets."""
    colour: Any
    height: Any                         # in units of the scan's height
    normal: Any                         # None for bark that never cracks
    roughness: Any
    crack: Any                          # 1 in the cracks
    lot: Any                            # a random number of every plate
    outline: Any                        # 1 round the plates
    streaks: Any                        # noise that runs along the grooves
    small_relief: Any                   # grain on the plates, in units of the scan's height; None for bark that never cracks
    to_middle: Any                      # way to the middle of the plate, in tiles; None for bark that never cracks
    below: Any                          # depth under the plate tops, in ridge widths


def fibres(folder):
    """The scan's fine light and dark drawn out along the grain, around 1: upright fibres instead of an even sandy grain."""
    colour = linear_picture(scan_facts(folder)["maps"]["BaseColor"], 2048).mean(2)
    ridge_px = colour.shape[1]/ridges_per_tile(folder)
    fine = np.log(np.maximum(colour, 1e-3)/np.maximum(averaged(colour[..., None], GRAIN_SURROUNDINGS_RIDGES*ridge_px)[..., 0], 1e-3))
    along = np.fft.fftfreq(fine.shape[0])[:, None]
    drawn = np.fft.irfft2(np.fft.rfft2(fine)*np.exp(-2*(np.pi*FIBRE_RIDGES*ridge_px*along)**2), fine.shape)
    return np.repeat(np.exp(np.clip(drawn/drawn.std(), -3, 3)*FIBRE_CONTRAST)[..., None], 3, 2)


def plain_maps(g, sample, look):
    """Bark that never cracks: level, without cracks, plates or relief."""
    def streaks(vector):
        width_px, height_px = look["trunk_picture_px"]
        return bark_grooves.streaks(g, g.vector_math("MULTIPLY", vector, (1., height_px/width_px, 1.)), PLAIN_TILE_RIDGES, 1.)
    zero, middle = g.math("ADD", 0., 0.), g.math("ADD", .5, 0.)
    white = g.blend(0., (1., 1., 1.), (1., 1., 1.))
    return BarkMaps(white, zero, None, g.math("ADD", .8, 0.), zero, middle, zero, sample(streaks), None, None, zero)


def sample_scan(g, sample, look):
    """The bark's maps through one of the samplers of bark_sampling.py."""
    folder, off = look["scan"], look["layers_off"]
    if folder == NO_SCAN:
        return plain_maps(g, sample, look)
    facts, ridges, (_, spread, _) = scan_facts(folder), ridges_per_tile(folder), relief_levels(folder)
    paths, tall = facts["maps"], facts["width_to_height"]
    relief_ridges = facts["relief_m"]*ridges/facts["width_m"]            # depth of one unit of height, in ridge widths
    places = {}

    def in_tiles(vector):
        """A place in the picture coordinates of the wood, in upright tiles of the scan."""
        if vector not in places:
            width_px, height_px = look["trunk_picture_px"]
            square = g.vector_math("MULTIPLY", vector, (1., height_px/width_px*tall, 1.))
            sideways = g.add("ShaderNodeCombineXYZ")
            g.put(sideways.inputs["X"], g.math("MULTIPLY", g.separate(square)[1], ridge_lean(folder)))
            places[vector] = g.scan_place(g.vector_math("ADD", square, sideways.outputs[0]))
        return places[vector]

    def from_file(name, colour=False):
        def at(vector):
            picture = g.picture(paths[name], colour, in_tiles(vector))
            if name != "Roughness":
                return picture
            channel = next((c for kind, c in VALUE_CHANNEL.items() if kind in paths[name].name), "Red")
            return g.channels(picture)[("Red", "Green", "Blue").index(channel)]
        return at

    def made(name, make_pixels, channel=None):
        def at(vector):
            picture = g.image(calculated_picture(f"{Path(folder).name}-{name}", (folder, name), lambda: make_pixels(folder)), in_tiles(vector))
            return picture if channel is None else g.channels(picture)[channel]
        return at

    def plate_lot(which):
        return lambda vector: bark_plates.lots(g, in_tiles(vector), folder)[which]

    colour = sample(from_file("BaseColor", True), colour=True)
    roughness = sample(from_file("Roughness"))
    height, crack, tops = (sample(made("relief", bark_relief.relief_picture, channel)) for channel in range(3))
    normal = sample(made("finest-normal", bark_small_relief.finest_normal), vector_map=True)
    lot, own_lots = sample(plate_lot(1)), sample(plate_lot(0), colour=True)
    outline, closed, wish = g.channels(sample(lambda vector: bark_plates.edges(g, in_tiles(vector), folder), colour=True))
    maps = colour, height, normal, roughness, crack
    if "fibres" not in off:
        strands = g.add("ShaderNodeGamma")
        g.put(strands.inputs["Color"], sample(made("fibres", fibres), colour=True))
        g.put(strands.inputs["Gamma"], g.math("MULTIPLY_ADD", lot, FIBRES_MORE, FIBRES_FROM))
        maps = (g.blend(1., colour, strands.outputs[0], mode="MULTIPLY"), *maps[1:])
    if "plate-outlines" not in off:
        maps = bark_plates.outlined(g, maps, outline, lot, spread)

    tall_wave, short_wave = (sample(lambda vector: bark_grooves.groove_waves(g, in_tiles(vector), ridges, tall)[i]) for i in (0, 1))
    own_depth = bark_grooves.own_depth(g, bark_plates.wish_in_deviations(g, wish), tall_wave, short_wave, look)
    own_depth = g.math("MULTIPLY", own_depth, g.math("MULTIPLY_ADD", closed, bark_grooves.INSIDE_WIDE_PLATES-1, 1.))
    if "furrows" not in off:
        section = sample(lambda vector: bark_plates.edges(g, in_tiles(vector), folder, "Alpha"))
        height, crack = bark_grooves.with_furrows(g, own_depth, maps[1], maps[4], tops, section, typical_groove(folder))
        maps = (maps[0], height, *maps[2:4], crack)
    if "unequal-grooves" not in off:
        scale = {"relief_m": facts["relief_m"], "trunk_relief_m": trunk_relief_m(look), "relief_ridges": relief_ridges, "spread": spread,
                 "typical_groove": typical_groove(folder)}
        maps = bark_grooves.unequal(g, maps, tops, own_depth, look, scale)
    if look["cross_breaks"] and "breaks" not in off:
        maps = bark_plates.broken(g, maps, tops, sample(lambda vector: bark_plates.breaks(g, in_tiles(vector), folder)), relief_ridges, look)
    if "plate-tones" not in off:
        maps = bark_plates.varied(g, maps, own_lots, look, spread)
    streaks = sample(lambda vector: bark_grooves.streaks(g, in_tiles(vector), ridges, tall))

    colour, height, normal, roughness, crack = maps
    to_middle = sample(lambda vector: bark_plates.to_the_middle(g, in_tiles(vector), folder), colour=True)
    below = g.math("MULTIPLY", g.math("SUBTRACT", tops, height), relief_ridges)
    raised = 0.
    if "plate-tilt" not in off:
        raised = bark_plates.lifted(g, below, lot, own_lots, to_middle, ridges, tall)
    small = g.math("ADD", *(sample(made("small-relief", bark_small_relief.small_relief, channel)) for channel in (0, 1)))
    if "small-relief" in off:
        small = g.math("MULTIPLY", small, 0.)
    if look["ridge_rounding"] and "rounding" not in off:
        crown = sample(made("crowns", bark_ridge_shape.crown_picture, 0))
        raised = g.math("ADD", raised, bark_ridge_shape.height(g, crown, look["ridge_rounding"]))
        colour = bark_ridge_shape.toned(g, colour, crown, to_middle, ridges, tall)
        colour, small = bark_ridge_shape.calm_walls(g, look, colour, small, below)
    height = g.math("ADD", height, g.math("DIVIDE", raised, relief_ridges))
    return BarkMaps(colour, height, normal, roughness, crack, lot, outline, streaks, small, to_middle, below)


@cache
def relief_levels(folder):
    """Mean, standard deviation and plate top of the level height."""
    height = bark_relief.relief_picture(folder)[..., 0]
    return float(height.mean()), float(height.std()), float(np.quantile(height, PLATE_TOP_SHARE))


@cache
def typical_groove(folder):
    """Depth of a typical groove of the level height under the plate tops beside it."""
    relief = bark_relief.relief_picture(folder)
    return float(np.quantile(relief[..., 2]-relief[..., 0], TYPICAL_GROOVE_SHARE))


def cracked_by_age(g, height, crack, age, look):
    """Bark cracks from the deepest places outward. The relief is cut flat at a level that rises with age: at first only
    its deepest cracks show, single and short, then they join, and at full age nothing is cut and the ridges stand.
    Returns the cut height, the level of the wood's own surface, the cracks, and where smooth skin is left. Plate tops
    lie on the surface at any age, so a limb keeps its thickness."""
    folder = look["scan"]
    mean, spread, top = relief_levels(folder)
    level = g.math("MULTIPLY_ADD", age, 2*AGE_REACH_SPREADS*spread, mean-AGE_REACH_SPREADS*spread)
    # Below the first cracks nothing is cracked: the level sinks under the deepest groove.
    level = g.math("MULTIPLY_ADD", g.smooth_range(age, FIRST_CRACKS_AT, 0.), -UNDER_ALL_GROOVES, level)
    # At full age the level clears the highest plate, or that plate would be taken for smooth skin and lose its relief.
    highest = bark_relief.relief_picture(folder)[..., 0].max()+(bark_plates.HEIGHT_SPREADS+SKIN_EDGE_SPREADS)*spread
    level = g.math("MULTIPLY_ADD", g.smooth_range(age, FULL_AGE_FROM, 1.), float(highest)-mean-AGE_REACH_SPREADS*spread, level)
    skin = g.smooth_range(g.math("SUBTRACT", height, level), -SKIN_EDGE_SPREADS*spread, SKIN_EDGE_SPREADS*spread)
    # First cracks are shallow, so light still reaches their floor.
    open_to_light = g.math("MULTIPLY_ADD", age, 1-YOUNG_CRACK_DARKNESS, YOUNG_CRACK_DARKNESS, clamp=True)
    # Young bark opens in thin separate cracks. Between them the skin stays whole, and turns to bark on all plates together:
    # by the level alone it would stay in torn patches.
    line, plates = g.smooth_range(crack, *YOUNG_CRACK_EDGE), g.smooth_range(age, *PLATES_FORM)
    under = g.math("MULTIPLY", g.math("MAXIMUM", g.math("SUBTRACT", level, height), 0.), g.math("MAXIMUM", line, plates))
    skin = g.math("SUBTRACT", 1., g.math("MAXIMUM", g.math("MULTIPLY", g.math("SUBTRACT", 1., skin), line), plates))
    crack = g.math("MULTIPLY", crack, g.math("MULTIPLY", g.math("SUBTRACT", 1., skin), open_to_light))
    return g.math("SUBTRACT", level, under), g.math("MINIMUM", level, top), crack, skin


def matched_colour(g, colour, crack, look):
    """Bring the scan's mean colour to the species' colour, and darken the cracks. Their floors are browner than the weathered tops."""
    gain = tuple(wanted/mean for wanted, mean in zip(look["bark_colour"], mean_colour(look["scan"])))
    colour = g.blend(1., colour, gain, mode="MULTIPLY")
    if look["crack_warmth"]:
        colour = g.blend(g.math("MULTIPLY", crack, look["crack_warmth"]), colour, CRACK_FLOOR_TINT, mode="MULTIPLY")
    return g.scaled(colour, g.math("POWER", look["crack_brightness"], crack))


def shape(g, height, level, normal_colour, look, displaced, age, variation, normal_strength):
    """Shading normal and, on displaced wood, the scan's real relief. Its depth follows the ridge size and varies from
    place to place, and young cracks are shallower still."""
    depth_m = g.math("MULTIPLY", g.bark_size(), scan_facts(look["scan"])["relief_m"])
    depth_m = g.math("MULTIPLY", g.math("MULTIPLY", depth_m, variation), bark_grooves.depth_by_thickness(g, look))
    depth_m = g.math("MULTIPLY", depth_m, g.math("MULTIPLY_ADD", age, 1-YOUNG_CRACK_DEPTH_SHARE, YOUNG_CRACK_DEPTH_SHARE))
    normal = None
    if normal_colour is not None:
        node = g.add("ShaderNodeNormalMap")
        g.put(node.inputs["Color"], normal_colour)
        g.put(node.inputs["Strength"], normal_strength)
        normal = node.outputs[0]
    if displaced:
        node = g.add("ShaderNodeDisplacement")
        for name, value in (("Height", height), ("Midlevel", level), ("Scale", depth_m)):
            g.put(node.inputs[name], value)
        g.material.displacement_method = "BOTH"         # what the mesh is too coarse to carry is shaded as bump
        return normal, node.outputs[0]
    bump = g.add("ShaderNodeBump")
    if normal is not None:
        g.put(bump.inputs["Normal"], normal)
    g.put(bump.inputs["Height"], g.math("SUBTRACT", height, level))
    g.put(bump.inputs["Distance"], depth_m)
    return bump.outputs[0], None
