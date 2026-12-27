"""Lays the stain image of leak_stains over the colour of a material."""

# What the three channels of the image leave behind (linear albedo): grime, lime, rust.
DEPOSITS = ((.036, .038, .030, 1), (.500, .505, .450, 1), (.220, .115, .048, 1))


def lay_stains(graph, color, image, amount=1.):
    """Colour under the deposits, and how much duller they make the surface. Needs stain-uv. Dried water breaks up in fine upright threads.
    `amount`: a number or a socket, 0 switches the layer off."""
    texture = graph.node("ShaderNodeTexImage", (400, 1500), label="stains")
    texture.image, texture.extension = image, "CLIP"
    graph.link(graph.attribute("stain-uv", (200, 1500), output_name="Vector"), texture.inputs["Vector"])
    channels = graph.node("ShaderNodeSeparateColor", (700, 1500))
    graph.link(texture.outputs["Color"], channels.inputs[0])
    position = graph.node("ShaderNodeNewGeometry", (0, 1800)).outputs["Position"]
    threads = graph.noise_texture(graph.vector_math("MULTIPLY", position, (420., 420., 14.), (200, 1800)), 1., (400, 1800), detail=3.)
    patches = graph.noise_texture(graph.vector_math("MULTIPLY", position, (60., 60., 18.), (200, 2050)), 1., (400, 2050), detail=5.)
    broken = graph.math("MULTIPLY", graph.map_range(threads, .3, .7, (700, 1800), .62, 1.), graph.math("MULTIPLY", graph.map_range(patches, .32, .62, (700, 2050), .55, 1.), amount, (800, 2050)), (850, 1900))
    dull = 0.
    for number, deposit in enumerate(DEPOSITS):
        cover = graph.math("MULTIPLY", channels.outputs[number], broken, (900, 1500 - 150 * number))
        color = graph.mix(color, deposit, cover, (1100, 1500 - 150 * number))
        dull = graph.math("MAXIMUM", dull, graph.math("MULTIPLY", cover, .55, (1100, 1000 - 100 * number)), (1250, 1000 - 100 * number))
    return color, dull
