"""Thin layers that lie on bark or break it open: dust and soil, runs of water, fresh cracks. What grows on it: bark_growth.py.

"wear" in the settings gives the layers a tree carries, each with the share of the trunk it covers: "fresh-cracks" here, "film", "lichen" and
"moss" in bark_growth.py. "runs" is true or false: the crotches and scars of the tree decide where water runs. A real tree carries none, one
or two of them, never all. Dust and soil are on every tree. Patches count in trunk diameters: width, and part of the result."""
from statistics import NormalDist

DUST, SOIL = (.115, .098, .078), (.05, .036, .024)
DUST_COVER, SOIL_COVER = .5, .6
DUST_PATCHES = (.5, .7), (.14, .45)
DUST_FROM, DUST_FULL = .15, .8                           # field values: less than half of the grooves hold dust
FOLD_MORE = .8                                           # what a ledge or a crotch adds to that field
SOIL_FROM, SOIL_FULL, HOLLOW_MORE = .7, 1.15, .3         # "bark-foot" where soil starts and is full, and what a hollow between roots adds
ROUGHER = .12

RUN_BRIGHTNESS, EDGE_BRIGHTNESS = .35, 1.3               # of a run of water, and of its dry edge, against the bark
STREAK_WIDTH, STREAK_UPRIGHT = .03, 14.                  # in trunk diameters, and height against width

RUST, RUST_COVER = (.27, .105, .04), .7                  # inner bark in a fresh crack
NARROW = (.1, .25), (.45, .7)                            # crack mask of a narrow young groove: it starts, is full, starts to end, has ended
GROWING_PATCHES = (.35, .6), (.12, .6)
FIELD_DEVIATION, SOFT = .6, .35                          # spread of that field, and the width of its edge


def dusted(spot, colour, roughness):
    """Dust that settles in grooves and folds, and soil at the foot. The bark's own light and dark stays visible under it."""
    if "dust" in spot.look["layers_off"]:
        return colour, roughness
    g = spot.g
    fold = g.math("MAXIMUM", g.attribute("bark-ledge"), g.attribute("bark-crotch"))
    held = g.smooth_range(g.math("MULTIPLY_ADD", fold, FOLD_MORE, spot.area(31, DUST_PATCHES)), DUST_FROM, DUST_FULL)
    # Smooth bark is a photograph with the dust it had; more of it lies in flat grey patches over the texture.
    grooves = g.math("MULTIPLY", g.smooth_range(spot.crack, .15, .6), g.math("SUBTRACT", 1., spot.skin, clamp=True))
    dust = g.math("MULTIPLY", g.math("MULTIPLY", held, grooves), DUST_COVER)
    colour = g.blend(dust, colour, DUST)

    # A hollow counts only near the ground, where the foot field is high.
    ground = g.math("MULTIPLY", g.attribute("bark-foot"), g.math("MULTIPLY_ADD", g.attribute("bark-toe-hollow"), HOLLOW_MORE, 1.))
    soil = g.smooth_range(g.math("MULTIPLY_ADD", spot.ragged, .4, ground), SOIL_FROM, SOIL_FULL)
    soil = g.splashed(g.math("MULTIPLY", soil, SOIL_COVER), spot.height, spot.ragged)
    colour = g.blend(soil, colour, SOIL)
    return colour, g.math("MULTIPLY_ADD", g.math("MAXIMUM", dust, soil), ROUGHER, roughness, clamp=True)


def stained(spot, colour):
    """Runs that come down from crotches and scars ("bark-runoff"), break into streaks and end ragged, with a paler dry edge."""
    if "runs" in spot.look["layers_off"] or not spot.look["wear"]["runs"]:
        return colour
    g = spot.g
    reach = spot.edged("bark-runoff", .25, .5)
    run = g.math("MULTIPLY", reach, spot.strands(STREAK_WIDTH, STREAK_UPRIGHT, .4, .6))
    edge = g.math("MULTIPLY", g.math("MULTIPLY", reach, g.math("SUBTRACT", 1., reach)), 4.)
    gain = g.math("MULTIPLY", g.math("MULTIPLY_ADD", run, RUN_BRIGHTNESS-1, 1.), g.math("MULTIPLY_ADD", edge, EDGE_BRIGHTNESS-1, 1.))
    return g.scaled(colour, gain)


def opened(spot, colour):
    """Where the wood grows, a few of the narrow young grooves show rust-orange inner bark."""
    cover = spot.look["wear"]["fresh-cracks"]
    if "fresh-cracks" in spot.look["layers_off"] or not cover:
        return colour
    g = spot.g
    start = FIELD_DEVIATION*NormalDist().inv_cdf(1-cover)-SOFT/2
    starts, ends = NARROW
    narrow = g.math("MULTIPLY", g.smooth_range(spot.crack, *starts), g.math("SUBTRACT", 1., g.smooth_range(spot.crack, *ends)))
    growing = g.smooth_range(spot.area(33, GROWING_PATCHES), start, start+SOFT)
    return g.blend(g.math("MULTIPLY", g.math("MULTIPLY", narrow, growing), RUST_COVER), colour, RUST)
