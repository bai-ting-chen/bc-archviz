"""Random fields over the whole tree, and the depth of the bark that follows them.

The fields live in the space of the tree, not in the picture, so they run on across joints and never repeat with the scan.
Sizes are shares of the trunk's diameter, so one set serves every tree. Two kinds of change: a change of degree is made here
(depth) and in bark_colours.py (tone and hue), a change of kind, from smooth skin to cracked bark, in bark_aging.py.
"""
DEPTH_PATCHES = (.4, .65), (.16, .35)                   # patch width in trunk diameters, and its part of the result
UPRIGHT = 2.5                                           # patches are this much taller than wide
DEPTH_DOUBLINGS = .15                                   # reach of the field either way
NOISE_DEVIATION = .115                                  # standard deviation of Blender's noise around .5
PLACES = {"bark-worn": -1., "bark-runoff": -.2}         # doublings of depth a place adds; the small relief of the plates keeps its own


def field(g, diameter_m, seed, patches, place=None):
    """One field from about -1 to 1 with calm plateaus and quick changes between them, at a place in the space of the tree."""
    place = place or g.object_place()
    total = 0.
    for i, (width, part) in enumerate(patches):
        wave = .5/(width*diameter_m)
        moved = g.vector_math("MULTIPLY_ADD", place, (wave, wave, wave/UPRIGHT), (seed*17.3+i*5.1, seed*-9.7+i*3.3, seed*4.9))
        noise = g.add("ShaderNodeTexNoise")
        g.put(noise.inputs["Vector"], moved)
        noise.inputs["Scale"].default_value = 1
        noise.inputs["Detail"].default_value = 1.5
        noise.inputs["Distortion"].default_value = .6       # patches with ragged, not round, outlines
        total = g.math("MULTIPLY_ADD", g.math("SUBTRACT", noise.outputs["Fac"], .5), part/NOISE_DEVIATION, total)
    plateau = g.add("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    g.put(plateau.inputs["Value"], total)
    for name, value in (("From Min", -1.15), ("From Max", 1.15), ("To Min", -1.), ("To Max", 1.)):
        plateau.inputs[name].default_value = value
    return plateau.outputs["Result"]


def depth_factor(g, look):
    """Factor for the depth and darkness of the cracks at every place on the tree."""
    if "depth-patches" in look["layers_off"]:
        return 1.
    depth = g.math("MULTIPLY", field(g, look["trunk_diameter_m"], 2, DEPTH_PATCHES), DEPTH_DOUBLINGS)
    for name, more in PLACES.items():
        depth = g.math("MULTIPLY_ADD", g.attribute(name), more, depth)
    return g.math("POWER", 2., depth)
