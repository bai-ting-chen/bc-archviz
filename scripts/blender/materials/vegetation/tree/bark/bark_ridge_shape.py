"""Ridges are round across: every plate falls from its middle to the grooves beside it, and is paler on its crown than at its foot.

The shape comes from the outline of the plates, not from the scan's own slopes, which look like clay when they are kept. Sizes
count in ridge widths. "ridge_rounding" sets the strength of the shape, 0 for level plates.
"""
from functools import cache

import numpy as np

from materials.vegetation.tree.bark import bark_plates
from materials.vegetation.tree.bark.picture_arrays import averaged
from materials.vegetation.tree.bark import scan_facts

SHAPE_PX = 2048                         # width of the picture of the crowns
FULL_WIDTH = 1.1                        # a plate this wide has a crown of full height; narrower ones are lower
EVENED_ACROSS, EVENED_ALONG = .05, .5   # averaging, so that the crown runs on from plate to plate along a ridge
CROWN_HEIGHT = .25                      # how much the crown stands above the edge
CROWN_TONE, CROWN_USUAL = .45, .6       # doublings of tone from the edge to the crown; the usual place on a plate, which keeps its tone
LOWER_END, LOWER_TONE = (.1, 1.3), -.25 # distance below the middle where a plate grows darker, and doublings there
WALL_FROM, WALL_FULL, WALL_CALM = .14, .32, .8           # depth in ridge widths where a steep wall begins and is full; how far it is calmed
TOWARDS_GROOVE = 1.05, .97, .88         # colour at the edge against the crown


@cache
def crowns(folder):
    """1 on the crown of every plate, falling to 0 at the grooves left and right of it, in proportion to its width."""
    image = bark_plates.plate_picture(folder, "wide-blocks")
    pixels = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(pixels)
    columns, rows = image.size
    step = max(1, columns//SHAPE_PX)
    plates = np.rint(pixels.reshape(rows, columns, 4)[::step, ::step, :3]*255)@np.array([1, 256, 65536])
    rows, columns = plates.shape
    ridge_px = columns/scan_facts.ridges_per_tile(folder)
    crown = np.zeros((rows, columns))
    for row, line in enumerate(plates):
        starts = np.flatnonzero(line != np.roll(line, 1))
        if not len(starts):
            continue
        widths = np.diff(np.r_[starts, starts[0]+columns])
        run = np.repeat(np.arange(len(starts)), widths)
        inside = np.arange(columns)+starts[0]
        across = (inside-starts[run]+.5)/widths[run]*2-1
        crown[row, inside % columns] = (1-across**2)*np.minimum(widths[run]/ridge_px/FULL_WIDTH, 1)
    return crown, ridge_px


def crown_picture(folder):
    """The crowns evened along the grain."""
    crown, ridge_px = crowns(folder)
    squeezed = averaged(crown[..., None], EVENED_ACROSS*ridge_px)[..., 0]
    along = np.fft.fftfreq(len(crown))[:, None]
    weight = np.exp(-2*(np.pi*EVENED_ALONG*ridge_px)**2*along**2)
    evened = np.fft.irfft(np.fft.rfft(squeezed.T, axis=1)*weight[:len(crown)//2+1, 0], len(crown), axis=1).T
    # Half of each: the crown runs on, and still knows its own plate.
    return np.dstack([(squeezed+evened)/2]*3).astype(np.float32)


def height(g, crown, strength):
    """What the shape takes from the height, in ridge widths. The crown keeps its height, so a limb keeps its thickness."""
    return g.math("MULTIPLY", g.math("SUBTRACT", crown, 1.), CROWN_HEIGHT*strength)


def toned(g, colour, crown, to_middle, ridges, width_to_height):
    """The light and dark within a plate: pale crown, darker and browner towards the groove and at its lower end."""
    lower = g.smooth_range(g.math("MULTIPLY", g.separate(to_middle)[1], ridges/width_to_height), *LOWER_END)
    tone = g.math("MULTIPLY_ADD", g.math("SUBTRACT", crown, CROWN_USUAL), CROWN_TONE, g.math("MULTIPLY", lower, LOWER_TONE))
    colour = g.scaled(colour, g.math("POWER", 2., tone))
    return g.blend(g.math("SUBTRACT", 1., crown, clamp=True), colour, TOWARDS_GROOVE, mode="MULTIPLY")


def calm_walls(g, look, colour, small, below):
    """A picture laid on a trunk is drawn out into level streaks on the steep walls of its grooves. There the colour goes to the bark's
    mean and the small relief fades."""
    wall = g.math("MULTIPLY", g.smooth_range(below, WALL_FROM, WALL_FULL), WALL_CALM)
    return g.blend(wall, colour, scan_facts.mean_colour(look["scan"])), g.math("MULTIPLY", small, g.math("SUBTRACT", 1., wall))
