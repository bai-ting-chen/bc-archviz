"""Smooth bark of young wood, and of species whose bark never cracks: always a photograph, never drawn marks.

Values of the tree:
- "skin_folder": folder in library/local with the photograph; null for the vendor's own trunk picture
- "skin_turns": how often the photograph goes round the trunk: more than once where it comes from a much thinner tree
- "skin_places": 2 lets two positions of the photograph take turns; 1 for a photograph of few large dark marks, which the higher skin of
  the other position would cut to pieces, and for a skin sewn from a photo, which does not repeat
- "skin_contrast": below 1 it draws the photograph towards one colour, which weakens lichen and stains that belong to another tree
- "skin_colour": where it differs from "bark_colour", the colour of cracked bark; null where it does not
- "foot_colour": colour of the skin at the foot of the trunk, where it is older and drier; null for one colour everywhere
- "skin_roughness"
- "marks_raised": height of corky dots, seams and bands over the skin, in stem widths: marks that are redder than the skin around them.
  0 where the normal map shows them; about .004 for a skin sewn from a photo
- "skin_relief": strength of the height and of the normal map; below 1 for thin flakes and very smooth bark
- marks that grow with age: bark_marks.py

The photograph lies in the bark, so it shrinks with a limb as the ridges do. It is read at two positions that take turns along the
stem, so no large mark comes back at a fixed distance. They never fade into each other: at every point one of them stands alone,
and the border runs where the relief of one rises over the other, along marks and cracks. Places where a photograph with upright
marks has lost their direction give way to the other position, or to calm bark. The normal map also gives a height, which real
relief carries.
"""
from functools import cache
from pathlib import Path
from typing import Any, NamedTuple

import bpy
import numpy as np

from materials.vegetation.tree.bark import bark_marks, scan_facts
from materials.vegetation.tree.bark.bark_disturbance import field
from materials.vegetation.tree.bark.bark_patterns import PICTURE_LEAN
from materials.vegetation.tree.bark.bark_sampling import WRAP_BLEND
from materials.vegetation.tree.bark.picture_arrays import averaged, calculated_picture, linear_picture

TURNS_PATCHES = (1.3, .8), (.4, .3)     # areas of the two positions, in trunk diameters
AREA, PLATE, DIRECTION = 1.6, .6, 3.    # what decides between two positions: the area, the higher relief, and marks with a direction
HIGHEST_RISE = 1.6                      # limit of the relief there, or it would set islands of one position into the other
SEAM = 3.                               # the same for the closing of the picture round the stem
TONE_PATCHES, TONE_DOUBLINGS = ((.9, .5), (.25, .4)), .14                   # slow light and dark over the whole tree

FOOT_COLOUR_CLIMBS = 6                  # trunk diameters over which the skin takes its own colour again above the foot
DAMP_AHEAD, FOOT_PATCHES, FOOT_STRAYS = .35, ((1.6, .6), (.5, .4)), .3     # of the foot's colour: how far the damp side and patches run ahead

HEIGHT_PX = 1024                        # width of the picture of the height
WIDEST_WAVE = 1/12                      # of the picture; what is wider is the shape of the stem and not of its bark
RELIEF = .8                             # of the height the normal map gives
NORMAL_ON_RELIEF = .5                   # strength of the normal map where the surface itself carries the height
MARK_SIZES, MARK_FROM, MARK_FULL = (.0012, .03), 1.2, 3.                      # detail that counts as a mark, as shares of the width; deviations
PLATE_SIZE = .004                       # detail of the relief that a border does not follow, as a share of the width
FLOOR_FROM, FLOOR_FULL = -1., -2.4      # deviations of the relief where the floor of a crack begins, and is reached
FLOOR_DARK = .6, .3                     # brightness against the whole photograph where a deep place counts as a crack, and surely is one
FLOOR = .98, .74, .52                   # colour of that floor against the photograph: warm inner bark

DIRECTION_PX, DIRECTION_WITHIN = 512, .035               # width of the picture searched for direction, and the reach of the search
UPRIGHT, LOST = .25, (.08, .24)         # usual direction of a photograph with upright marks (1 upright, -1 level); where it is lost
CALM = .3                               # relief left where no position has a direction
SECOND_FROM, SECOND_TO = .2, .8         # heights of the picture between which the second position is looked for
REPEAT_WITHIN = 15                      # pixels round a repeat of the picture in itself that count as the repeat


class Skin(NamedTuple):
    """Smooth bark at one place, as sockets."""
    colour: Any
    height_m: Any                       # None where the surface is not displaced
    normal: Any                         # colour of the normal map
    floor: Any                          # 1 on the floors of the photograph's own cracks


def photograph(look, stem, part):
    """Path of the skin's albedo picture; the other maps lie beside it."""
    if not look["skin_folder"]:
        return f"{stem}{part}_albedo.jpg"
    library = Path(stem).parents[2]
    return str(next((library/look["skin_folder"]).rglob("*Trunk_01_albedo.jpg")))


def on_the_picture(g, look, vector, size_px):
    """Where the photograph is read, from the coordinates of the wood, which count in tiles of the scan."""
    width_px, height_px = look["trunk_picture_px"]
    turn = scan_facts.trunk_tile_width_m(look)/look["trunk_diameter_m"]/np.pi*look["skin_turns"]
    across, along, _ = g.separate(vector)
    there = g.add("ShaderNodeCombineXYZ")
    up = g.math("MULTIPLY", along, turn*height_px/width_px*size_px[0]/size_px[1])
    g.put(there.inputs["X"], g.math("MULTIPLY_ADD", up, PICTURE_LEAN, g.math("MULTIPLY", across, turn)))
    g.put(there.inputs["Y"], up)
    return g.picture_place(there.outputs[0])


@cache
def fine_marks(albedo_path):
    """Light and dark of the narrow marks, on a logarithmic scale."""
    tone = np.log(linear_picture(albedo_path, DIRECTION_PX)@np.array([.2126, .7152, .0722])+.003)[..., None]
    return (tone-averaged(tone, .03*tone.shape[1]))[..., 0]


@cache
def direction(albedo_path):
    """1 where the marks run upright and 0 where they have lost their direction; 1 everywhere on a photograph without upright marks."""
    along, across = np.gradient(averaged(fine_marks(albedo_path)[..., None], 1.2)[..., 0])
    reach = DIRECTION_WITHIN*along.shape[1]
    across, along = (averaged((slope**2)[..., None], reach)[..., 0] for slope in (across, along))
    upright = (across-along)/(across+along)
    if np.median(upright) < UPRIGHT:
        return np.ones_like(upright)
    return np.clip((upright-LOST[0])/(LOST[1]-LOST[0]), 0, 1)


@cache
def second_place(albedo_path):
    """Shift to the second position, in widths and heights of the picture: where lost places of the two hardly meet, and away
    from any place where the photograph repeats itself."""
    def with_itself(picture):
        waves = np.fft.rfft2(picture)
        return np.fft.irfft2(waves*np.conj(waves), picture.shape)/picture.size
    lost, marks = 1-direction(albedo_path), fine_marks(albedo_path)
    rows, columns = marks.shape
    repeat = np.abs(with_itself(marks/marks.std()))
    around = repeat.copy()
    for axis in range(2):
        repeat = around
        for step in range(1, REPEAT_WITHIN+1):
            around = np.maximum(around, np.maximum(np.roll(repeat, step, axis), np.roll(repeat, -step, axis)))
    cost = (with_itself(lost)+around)[round(SECOND_FROM*rows):round(SECOND_TO*rows)]
    up, right = np.unravel_index(cost.argmin(), cost.shape)
    return float(right/columns), float(up/rows+SECOND_FROM)


def warm_marks(albedo_path, width_px):
    """1 on marks that are redder than the skin around them, such as corky dots, seams and bands; green lines are not."""
    colour = np.log(np.maximum(linear_picture(albedo_path, width_px), 1e-3))
    warmth = (colour[..., 0]-colour[..., 1])[..., None]
    warmth = averaged(warmth, MARK_SIZES[0]*colour.shape[1])-averaged(warmth, MARK_SIZES[1]*colour.shape[1])
    spread = 1.48*np.median(np.abs(warmth-np.median(warmth)))
    return np.clip((warmth[..., 0]/spread-MARK_FROM)/(MARK_FULL-MARK_FROM), 0, 1)


def height_and_plates(albedo_path, marks_raised):
    """Red: the height whose slopes the normal map shows, in stem widths. Green: the same without its finest detail, in its own
    deviations. Blue: 1 where the marks keep their direction."""
    slopes = 2*linear_picture(normal_path(albedo_path), HEIGHT_PX)**(1/2.2)-1       # the reader takes every picture for a colour
    across, along = (-slopes[..., axis]/np.maximum(slopes[..., 2], .3) for axis in range(2))
    rows, columns = across.shape
    wave_x, wave_y = 2*np.pi*np.fft.rfftfreq(columns)[None], 2*np.pi*np.fft.fftfreq(rows)[:, None]
    squared = wave_x**2+wave_y**2
    squared[0, 0] = 1
    height = -1j*(wave_x*np.fft.rfft2(across)+wave_y*np.fft.rfft2(along))/squared
    height[0, 0] = 0
    kept = 1/(1+(2*np.pi/np.sqrt(squared)/(WIDEST_WAVE*columns))**4)
    height = np.fft.irfft2(height*kept, (rows, columns))/(columns/np.pi)
    if marks_raised:
        height += marks_raised*warm_marks(albedo_path, HEIGHT_PX)[:rows, :columns]
    plates = averaged(height[..., None], PLATE_SIZE*columns)[..., 0]
    kept = direction(albedo_path)
    kept = kept[np.arange(rows)*kept.shape[0]//rows][:, np.arange(columns)*kept.shape[1]//columns]
    return np.dstack([height, np.clip(plates/plates.std(), -3, 3), kept])


def height_picture(albedo_path, marks_raised):
    """height_and_plates() for the shader."""
    return calculated_picture(f"{Path(albedo_path).stem}-height", (albedo_path, "height", marks_raised), lambda: height_and_plates(albedo_path, marks_raised))


def normal_path(albedo_path):
    """The normal map that lies beside a photographed skin."""
    return albedo_path.replace("_albedo.", "_normal.")


def position(g, look, albedo_path, displaced):
    """Where the photograph is read, and its height, plates and direction there (height_picture). Each point has one position."""
    relief = height_picture(albedo_path, look["marks_raised"])
    size_px = bpy.data.images.load(albedo_path, check_existing=True).size

    def with_relief(place):
        values = g.image(relief, place)
        return place, values, *g.channels(values)[1:]

    def chosen(leaning, one, other):
        """The other place where the leaning is above 0, moved by what the relief of both says."""
        place, values, plate, straight = one
        rises = g.math("MAXIMUM", g.math("MINIMUM", g.math("SUBTRACT", other[2], plate), HIGHEST_RISE), -HIGHEST_RISE)
        score = g.math("MULTIPLY_ADD", rises, PLATE, leaning)
        score = g.math("MULTIPLY_ADD", g.math("SUBTRACT", other[3], straight), DIRECTION, score)
        wins = g.math("GREATER_THAN", score, 0.)
        values = g.blend(wins, values, other[1])
        return g.blend(wins, place, other[0]), values, *g.channels(values)[1:]

    def at_the_better(vector):
        first = on_the_picture(g, look, vector, size_px)
        if look["skin_places"] == 1:
            return with_relief(first)
        second = g.vector_math("ADD", first, (*second_place(albedo_path), 0.))
        area = g.math("MULTIPLY", field(g, look["trunk_diameter_m"], 71, TURNS_PATCHES), AREA)
        return chosen(area, with_relief(first), with_relief(second))

    # Opposite the seam of the coordinates the picture closes with itself, moved by one turn, as closing_sampler does for the scan.
    uv, once_round = g.add("ShaderNodeTexCoord").outputs["UV"], "bark-shift"
    if displaced and look["scan"] != scan_facts.NO_SCAN:
        # Thick wood with a scan changes its number of ridges along a limb, and there its coordinates jump. A photograph has no ridges to
        # count, so it has coordinates of its own.
        uv, once_round = g.add("ShaderNodeUVMap", uv_map="skin-uv").outputs[0], "skin-shift"
    turn = g.add("ShaderNodeCombineXYZ")
    g.put(turn.inputs["X"], g.attribute(once_round))
    past = g.math("DIVIDE", g.math("SUBTRACT", g.attribute("bark-wrap"), .5), WRAP_BLEND/2)
    # The way round decides alone outside a narrow band, whatever the relief says.
    past = g.math("MULTIPLY", g.math("MULTIPLY", past, g.math("ABSOLUTE", past)), SEAM)
    place, values, plate, straight = chosen(past, at_the_better(uv), at_the_better(g.vector_math("SUBTRACT", uv, turn.outputs[0])))
    return place, g.channels(values)[0], plate, straight


def by_height(g, look, own, against):
    """The skin's own colour and the colour of the foot below it, both divided by the colour they are laid on."""
    own, foot = (tuple(a/b for a, b in zip(colour, against)) if colour else None for colour in (own, look["foot_colour"]))
    if not foot:
        return own
    climbed = g.math("DIVIDE", g.separate(g.object_place())[2], FOOT_COLOUR_CLIMBS*look["trunk_diameter_m"])
    climbed = g.math("MULTIPLY_ADD", g.weather_side(), DAMP_AHEAD, climbed)
    climbed = g.math("MULTIPLY_ADD", field(g, look["trunk_diameter_m"], 75, FOOT_PATCHES), FOOT_STRAYS, climbed)
    return g.blend(g.smooth_range(climbed, 0., 1.), foot, own)


def mixed(g, share, first, second):
    """Between two values: the first at 0, the second at 1."""
    return g.math("MULTIPLY_ADD", share, g.math("SUBTRACT", second, first), first)


def smooth_skin(g, look, albedo_path, displaced, marked_path=None):
    """The skin on this wood. marked_path: the same skin fully marked, which takes over with age (bark_marks.py)."""
    place, height, plate, straight = position(g, look, albedo_path, displaced)
    colour, normal = g.picture(albedo_path, True, place), g.picture(normal_path(albedo_path), False, place)
    if marked_path:
        marked = bark_marks.marked_share(g, look, marked_path, place)
        marked_height, marked_plate, _ = g.channels(g.image(height_picture(marked_path, 0), place))
        height, plate = mixed(g, marked, height, marked_height), mixed(g, marked, plate, marked_plate)
        normal = g.blend(marked, normal, g.picture(normal_path(marked_path), False, place))
        colour = g.blend(marked, colour, g.picture(marked_path, True, place))

    mean = tuple(float(value) for value in linear_picture(albedo_path, 256).mean((0, 1)))
    floor = g.smooth_range(g.math("MULTIPLY", plate, -1.), -FLOOR_FROM, -FLOOR_FULL)
    light = g.add("ShaderNodeRGBToBW")
    g.put(light.inputs[0], colour)
    usual = float(np.dot(mean, (.2126, .7152, .0722)))
    floor = g.math("MULTIPLY", floor, g.smooth_range(light.outputs[0], *(share*usual for share in FLOOR_DARK)))
    colour = g.blend(look["skin_contrast"], mean, colour)
    colour = g.blend(1., colour, by_height(g, look, look["skin_colour"] or look["bark_colour"], mean), mode="MULTIPLY")
    colour = g.blend(g.math("MULTIPLY", floor, look["crack_warmth"], clamp=True), colour, FLOOR, mode="MULTIPLY")
    tone = g.math("MULTIPLY", field(g, look["trunk_diameter_m"], 73, TONE_PATCHES), TONE_DOUBLINGS)
    colour = g.scaled(colour, g.math("POWER", 2., tone))

    calm = g.math("MULTIPLY_ADD", straight, 1-CALM, CALM)
    normal = g.blend(g.math("MULTIPLY", calm, look["skin_relief"], clamp=True), (.5, .5, 1.), normal)
    if not displaced:
        return Skin(colour, None, normal, floor)
    # The height shrinks with the limb as the picture does.
    on_trunk = scan_facts.trunk_tile_width_m(look)/scan_facts.scan_facts(look["scan"])["width_m"]
    metres = g.math("MULTIPLY", g.attribute("bark-size"), RELIEF*look["skin_relief"]*look["trunk_diameter_m"]/look["skin_turns"]/on_trunk)
    return Skin(colour, g.math("MULTIPLY", g.math("MULTIPLY", height, metres), calm), normal, floor)
