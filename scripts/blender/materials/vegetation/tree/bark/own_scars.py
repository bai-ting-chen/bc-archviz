"""Scars that one tree of a stand has for itself, on a mesh it shares: healed branches, knots and holes from a scan, never drawn.

The tree carries for each of NAMES "tree-scar-<name>": height on the mesh in metres, place round the stem in turns, half width in trunk
diameters; and "tree-scar-<name>-picture": which cell of scars.png (prepare/prepare_scars.py), from 1; 0 for no scar.
"scars_folder": folder in library/local with that picture; null for none."""
from pathlib import Path
from typing import Any, NamedTuple

from materials.vegetation.tree.bark.scar_cells import CELL_REACH, COLUMNS, NAMES, ROWS

TALLER = 1.15                           # a scar is a little taller than wide on a stem that grew in length and girth
DEPTH = .3                              # height of the picture's relief, in half widths of the scar
BARK_LEFT = .55                         # relief of the bark that runs on through a scar
OVERGROWN = .4                          # how far the bark's own pattern is gone on a scar: more, and it looks stuck on
DULLER = .82                            # brightness of a scar against the bark round it


class Scars(NamedTuple):
    """All scars at one place, as sockets."""
    tone: Any                           # brightness against the bark
    height_m: Any
    share: Any                          # 1 on a scar


def around_m(g, direction):
    """Way round the trunk from the middle of a scar to this place, on the mesh. Counted along the wood, so a flute does not split a scar."""
    away = g.math("WRAP", g.math("SUBTRACT", g.attribute("bark-wrap"), direction), .5, -.5)
    return g.math("MULTIPLY", away, g.attribute("bark-girth"))


def one(g, look, picture, name):
    """Tone, height and share of one scar."""
    height_m, direction, width = g.separate(g.of_the_tree(f"tree-scar-{name}", "Vector"))
    number = g.of_the_tree(f"tree-scar-{name}-picture")
    half_m = g.math("MAXIMUM", g.math("MULTIPLY", width, look["trunk_diameter_m"]), 1e-4)
    reach_m = g.math("MULTIPLY", half_m, 2*CELL_REACH)
    up_m = g.math("SUBTRACT", g.separate(g.object_place())[2], height_m)
    across = g.math("DIVIDE", around_m(g, direction), reach_m)
    along = g.math("DIVIDE", up_m, g.math("MULTIPLY", reach_m, TALLER))
    farthest = g.math("MAXIMUM", g.math("ABSOLUTE", across), g.math("ABSOLUTE", along))
    here = g.math("MULTIPLY", g.math("LESS_THAN", farthest, .49), g.math("GREATER_THAN", number, .5))
    here = g.math("MULTIPLY", here, g.attribute("bark-trunk"))
    cell = g.math("SUBTRACT", number, 1.)
    row = g.math("FLOOR", g.math("DIVIDE", cell, COLUMNS))
    column = g.math("SUBTRACT", cell, g.math("MULTIPLY", row, COLUMNS))
    place = g.add("ShaderNodeCombineXYZ")
    g.put(place.inputs["X"], g.math("DIVIDE", g.math("ADD", g.math("ADD", across, .5), column), COLUMNS))
    g.put(place.inputs["Y"], g.math("DIVIDE", g.math("ADD", g.math("ADD", along, .5), g.math("SUBTRACT", ROWS-1, row)), ROWS))
    tone, height, share = g.channels(g.picture(picture, False, place.outputs[0]))
    height_m = g.math("MULTIPLY", g.math("MULTIPLY_ADD", height, 2., -1.), g.math("MULTIPLY", half_m, DEPTH))
    return g.math("MULTIPLY", tone, 2.), g.math("MULTIPLY", height_m, here), g.math("MULTIPLY", share, here)


def scars(g, look, stem):
    """The tree's own scars, None where it has none by design."""
    if not look["in_a_stand"] or not look["scars_folder"] or "own-scars" in look["layers_off"]:
        return None
    picture = Path(stem).parents[2]/look["scars_folder"]/"scars.png"
    first, second = (one(g, look, picture, name) for name in NAMES)
    tone = g.math("MULTIPLY_ADD", second[2], g.math("SUBTRACT", second[0], first[0]), first[0])
    return Scars(tone, g.math("ADD", first[1], second[1]), g.math("MAXIMUM", first[2], second[2]))


def bark_left(g, found):
    """Factor on the relief of the bark under the scars."""
    return g.math("MULTIPLY_ADD", found.share, BARK_LEFT-1, 1.)


def coloured(g, look, found, colour):
    """The colour with the scars: the bark runs on, in part evened out, light and dark as the scar has it."""
    evened = g.blend(OVERGROWN, colour, tuple(look["skin_colour"] or look["bark_colour"]))
    return g.blend(found.share, colour, g.scaled(evened, g.math("MULTIPLY", found.tone, DULLER)))
