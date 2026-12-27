"""Glazed ceramic panels: one reactive glaze, different on every piece. Each look layer has its own switch:
tone, streaks, blotches, rim and clouds multiply around 1; grime films the sheltered pieces; runoff lays a deposit over all;
stains are what leaks out of broken panels (an image from leak_stains)."""
import bpy

from materials.shared.node_graph import NodeGraph
from materials.modular.breakage.stain_layer import lay_stains

LAYERS = {"piece-tone": 1., "piece-hue": 1., "piece-gloss": 1., "streaks": 1., "blotches": 1., "thin-rim": 1., "clouds": 1., "grime": 1., "runoff": 1.,
          "waviness": 1., "stains": 1.}


def glaze_material(tones, name="ceramic-glaze", layers=LAYERS, stain_image=None):
    """Material for the mesh of hung_panels. `tones`: three linear albedos of the glaze, dark to pale. `layers`: strengths that differ from LAYERS; 0 switches one off."""
    layers = LAYERS | layers
    material = bpy.data.materials.new(name)
    graph = NodeGraph(material)
    random = graph.node("ShaderNodeSeparateXYZ", (-1500, 300))
    graph.link(graph.attribute("tile-random", (-1700, 300), output_name="Vector"), random.inputs[0])
    first, second, third = random.outputs           # hue, tone and gloss of the piece
    uv = graph.attribute("tile-uv", (-1700, 0), output_name="Vector")
    offset = graph.vector_math("SCALE", graph.attribute("tile-random", (-1700, -200), output_name="Vector"), 37., (-1500, -200))
    patch = graph.vector_math("ADD", uv, offset, (-1300, -50))          # every piece shows its own part of the pattern

    def stretched(across, along, location, detail=4.):
        scaled = graph.vector_math("MULTIPLY", patch, (across, along, 1.), location)
        return graph.noise_texture(scaled, 1., (location[0] + 200, location[1]), detail=detail)

    def amount_of(key, y):
        """Value node that switches a layer; every part of the layer reads this one."""
        amount = graph.node("ShaderNodeValue", (-500, y + 120), label=key + " amount")
        amount.name = key
        amount.outputs[0].default_value = layers[key]
        return amount.outputs[0]

    def layer(key, multiplier, y, amount=None):
        """Neutral 1 when the layer is off."""
        return graph.mix(1., multiplier, amount or amount_of(key, y), (-300, y), data_type="FLOAT", label=key)

    streak = stretched(17., 1.1, (-1100, 200))
    fine = stretched(75., 3., (-1100, 0))
    blotch = stretched(9., 3.2, (-1100, -200), 3.)
    tone = layer("piece-tone", graph.map_range(second, 0, 1, (-700, 700), .86, 1.13), 700)
    streaks = layer("streaks", graph.math("MULTIPLY", graph.map_range(streak, .3, .7, (-800, 450), .965, 1.04),
                                          graph.map_range(fine, .3, .7, (-800, 300), .99, 1.01), (-650, 450)), 450)
    blotchy = amount_of("blotches", 150)
    blotches = layer("blotches", graph.map_range(blotch, .3, .7, (-700, 150), .91, 1.09), 150, blotchy)
    edge = graph.attribute("edge-m", (-1100, -500))
    ragged = graph.math("ADD", edge, graph.map_range(streak, .3, .7, (-900, -650), -.002, .003), (-850, -500))
    rim = layer("thin-rim", graph.map_range(ragged, .001, .007, (-700, -500), 1.16, 1., smooth=True), -500)

    # Exposure darkens the glaze by grime; it is cloudy, not a flat tint.
    exposure = graph.attribute("exposure", (-1100, -1600))
    grimy = amount_of("grime", -1600)
    grime = layer("grime", graph.math("POWER", exposure, graph.map_range(blotch, .3, .7, (-900, -1700), .9, 1.12), (-700, -1600)), -1600, grimy)
    # In the sheltered places everything carries the same film, so pieces differ less there.
    tone = graph.mix(1., tone, graph.mix(1., exposure, grimy, (-250, 600), data_type="FLOAT"), (-100, 700), data_type="FLOAT")
    clouds = layer("clouds", _clouds(graph), -2000)

    first = graph.mix(.5, first, amount_of("piece-hue", 1300), (-700, 1200), data_type="FLOAT")
    third = graph.mix(.5, third, amount_of("piece-gloss", -250), (100, -200), data_type="FLOAT")
    hue = graph.math("ADD", first, graph.math("MULTIPLY", graph.map_range(blotch, .3, .7, (-700, 950), -.18, .18), blotchy, (-600, 950)), (-500, 950), clamp=True)
    color = graph.color_ramp((-300, 1000), None, [(0., tones[0]), (.5, tones[1]), (1., tones[2])], "tones").outputs[0]
    graph.link(hue, color.node.inputs[0])
    for number, factor in enumerate((tone, streaks, blotches, rim, clouds)):
        color = graph.vector_math("SCALE", color, factor, (0 + 180 * number, 800))
    # The film of grime takes more blue than red out of the glaze.
    filmed = graph.vector_math("MULTIPLY", color, (.40, .47, .30), (1000, 1000))
    shelter = graph.map_range(grime, 1., .45, (1000, 1200), 0., 1.)
    color = graph.mix(color, filmed, shelter, (1180, 900))
    color = _runoff(graph, color, layers["runoff"])

    dull = 0.
    if stain_image:
        color, dull = lay_stains(graph, color, stain_image, amount_of("stains", 2300))

    shader = graph.node("ShaderNodeBsdfPrincipled", (1300, 300), IOR=1.52)
    graph.link(color, shader.inputs["Base Color"])
    gloss = graph.math("ADD", graph.map_range(third, 0, 1, (400, 100), .09, .20), graph.math("MULTIPLY", graph.map_range(blotch, .3, .7, (400, -50), -.02, .05), blotchy, (550, -50)), (650, 50))
    graph.link(graph.math("ADD", gloss, dull, (850, 50)), shader.inputs["Roughness"])
    wave = graph.node("ShaderNodeBump", (1050, -200), Strength=1., Distance=.0006)
    graph.link(stretched(14., 5., (500, -300), 2.), wave.inputs["Height"])
    graph.link(amount_of("waviness", -500), wave.inputs["Strength"])
    graph.link(wave.outputs[0], shader.inputs["Normal"])
    output = graph.node("ShaderNodeOutputMaterial", (1600, 300))
    graph.link(shader.outputs[0], output.inputs[0])
    return material


def _clouds(graph):
    """Slow drift of tone over the whole wall that ignores the joints."""
    position = graph.node("ShaderNodeNewGeometry", (-1700, -2000)).outputs["Position"]
    drift = graph.noise_texture(graph.vector_math("MULTIPLY", position, (1.6, 1.6, .7), (-1500, -2000)), 1., (-1300, -2000), detail=5.)
    return graph.map_range(drift, .3, .7, (-1050, -2000), .87, 1.11)


def _runoff(graph, color, amount):
    """Drip marks in world space, continuous over the joints: pale lime and dark dirt, long, thin, present only here and there."""
    position = graph.node("ShaderNodeNewGeometry", (-1700, -900)).outputs["Position"]
    lines = graph.noise_texture(graph.vector_math("MULTIPLY", position, (24., 24., .75), (-1500, -900)), 1., (-1300, -900), detail=3.)
    where = graph.noise_texture(graph.vector_math("MULTIPLY", position, (1.3, 1.3, .8), (-1500, -1100)), 1., (-1300, -1100), detail=2.)
    present = graph.map_range(where, .38, .58, (-1050, -1250), 0., 1., smooth=True)
    switch = graph.node("ShaderNodeValue", (-1050, -1450), label="runoff amount")
    switch.name = "runoff"
    switch.outputs[0].default_value = amount
    present = graph.math("MULTIPLY", present, switch.outputs[0], (-850, -1250))
    for number, (start, full, strength, deposit) in enumerate(((.56, .70, .28, (.42, .50, .47, 1)), (.42, .28, .40, (.035, .060, .045, 1)))):
        mark = graph.map_range(lines, start, full, (-1050, -850 - 200 * number), 0., strength, smooth=True)
        color = graph.mix(color, deposit, graph.math("MULTIPLY", mark, present, (-650, -850 - 200 * number)), (850 + 180 * number, 700))
    return color
