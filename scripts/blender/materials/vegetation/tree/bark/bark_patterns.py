"""Small shader patterns shared by the bark modules, and what the shader shares with the scripts that make its pictures."""

PICTURE_LEAN = .13                      # turns a photographed skin makes over its own height, so that nothing stands above itself again


def stretched_noise(g, vector, scales, detail=3):
    """Noise node with waves of its own number per metre on each axis."""
    noise = g.add("ShaderNodeTexNoise")
    g.put(noise.inputs["Vector"], g.vector_math("MULTIPLY", vector, scales))
    noise.inputs["Scale"].default_value = 1
    noise.inputs["Detail"].default_value = detail
    return noise


def bark_facing(g, displaced):
    """Which way the wood faces, on displaced wood without its bark."""
    if displaced:
        return g.add("ShaderNodeAttribute", attribute_name="bark-facing").outputs["Vector"]
    return g.add("ShaderNodeNewGeometry").outputs["Normal"]
