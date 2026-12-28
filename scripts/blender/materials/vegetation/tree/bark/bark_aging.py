"""How bark changes with the age of the wood."""
import numpy as np

from materials.vegetation.tree.bark.bark_patterns import bark_facing, stretched_noise

AGE_PATCHES_PER_M = 5.   # patches in which the bark ages faster or slower
AGE_PATCH_SHIFT = 8.     # how far such a patch runs ahead of or behind the diameter
AGE_SIDE_SHIFT = .4      # the same for the weather side against the lee side
AGE_BLOCK_SHIFT = 1.5    # the same for single plates, so that bark and skin interlock
FOOT_AGE = 1.3           # age of a climbing foot at the ground; it is fully ridged up to a quarter of its height
OWN_AGE_WAVES, OWN_AGE_DOUBLINGS = 7.3, .5               # turns "bark-limb" into a number of its own; reach on the first-crack diameter
ROOTS_END, FOOT_ENDS = .55, 1.1     # heights in trunk diameters: roots thinner than the shaft end; the foot counts as trunk no more


def grown_diameter_m(g, look):
    """Diameter that tells the age and the colour of the wood. The girth falls toward the ground, because roots have finer bark, but
    they are as old as the trunk: there the trunk's diameter counts."""
    diameter_m = g.math("DIVIDE", g.attribute("bark-girth"), np.pi)
    trunk_m = look["trunk_diameter_m"]
    above = g.smooth_range(g.separate(g.object_place())[2], ROOTS_END*trunk_m, FOOT_ENDS*trunk_m)
    return g.math("MAXIMUM", diameter_m, g.math("MULTIPLY", g.math("SUBTRACT", 1., above), trunk_m))


def foot_age(g, place, reach_m):
    """The foot is the oldest bark: it is ahead of the wood above it up to this height."""
    return g.math("MULTIPLY_ADD", g.math("DIVIDE", g.separate(place)[2], reach_m), -FOOT_AGE, FOOT_AGE)


def bark_age(g, look, displaced, block):
    """0 on smooth young wood to 1 on fully ridged wood: the limb's diameter between the species' two limits, pushed
    ahead or back in large patches and on one side ("older_side", a direction), because the age of the wood decides and not its thickness
    alone. block: a random number of every plate."""
    smooth_m, ridged_m = look["smooth_below_diameter_m"], look["ridged_above_diameter_m"]
    if ridged_m is None:                    # a species that never cracks
        return 0.
    # Every limb cracks a little earlier or later than the species. The wave gives each its own number without a step at a joint.
    own = g.math("SINE", g.math("MULTIPLY", g.attribute("bark-limb"), OWN_AGE_WAVES))
    diameter_m = g.math("MULTIPLY", g.telling_m(grown_diameter_m(g, look)), g.math("POWER", 2., g.math("MULTIPLY", own, OWN_AGE_DOUBLINGS)))
    age = g.math("DIVIDE", g.math("LOGARITHM", g.math("DIVIDE", diameter_m, smooth_m), 2.), np.log2(ridged_m/smooth_m))
    if look["foot_climbs"]:
        age = g.math("MAXIMUM", age, foot_age(g, g.object_place(), g.climbing(look["foot_climbs"]*look["trunk_diameter_m"])))
    patches = stretched_noise(g, g.noise_place(), (AGE_PATCHES_PER_M,)*3).outputs["Fac"]
    side = g.vector_math("DOT_PRODUCT", bark_facing(g, displaced), look["older_side"])
    ahead = g.math("MULTIPLY_ADD", g.math("SUBTRACT", patches, .5), AGE_PATCH_SHIFT, g.math("MULTIPLY", side, AGE_SIDE_SHIFT))
    ahead = g.math("MULTIPLY_ADD", g.math("SUBTRACT", block, .5), AGE_BLOCK_SHIFT, ahead)
    between = g.math("MULTIPLY", age, g.math("SUBTRACT", 1., age), clamp=True)      # 0 at both limits: no patch crosses them
    return g.math("MULTIPLY_ADD", ahead, between, age, clamp=True)
