"""How the bark's pictures are read through the coordinates of the wood: closed round the stem, and continued across a joint.

Geometry writes the coordinates and the attributes named here (wood/bark_geometry.py)."""
WRAP_BLEND = .22                        # share of a turn over which a picture fades into its next turn


def closing_sampler(g, uv=None, wrap=None, shift=None):
    """A function that reads a picture and cross-fades it, opposite the winding seam, into the same picture one turn on. So a
    picture that covers only part of the girth closes without a seam. wrap: winding round the limb; shift: one turn in the picture."""
    if uv is None:
        uv, wrap, shift = g.add("ShaderNodeTexCoord").outputs["UV"], g.attribute("bark-wrap"), g.attribute("bark-shift")
    turn = g.add("ShaderNodeCombineXYZ")
    g.put(turn.inputs["X"], shift)
    next_turn = g.vector_math("SUBTRACT", uv, turn.outputs[0])
    fade = g.smooth_range(wrap, .5-WRAP_BLEND/2, .5+WRAP_BLEND/2)

    def sample(source, colour=False, vector_map=False):
        """source: a picture's path, or a function that makes a value from a place in the picture."""
        look_up = source if callable(source) else lambda place: g.picture(source, colour, place)
        here, there = look_up(uv), look_up(next_turn)
        if colour or vector_map:
            return g.blend(fade, here, there)
        return g.math("ADD", here, g.math("MULTIPLY", fade, g.math("SUBTRACT", there, here)))
    return sample


def joint_sampler(g):
    """Sampler of the parent's picture across a joint, the share of the parent, and the number of its trunk part."""
    uv = g.add("ShaderNodeAttribute", attribute_name="bark-joint-uv").outputs["Vector"]
    _, _, share = g.separate(uv)
    winding, turn, part = g.separate(g.add("ShaderNodeAttribute", attribute_name="bark-joint-wrap").outputs["Vector"])
    return closing_sampler(g, uv, winding, turn), share, part


def mix_maps(g, factor, first, second):
    """Two sets of maps mixed by one factor: colours and vectors, single values, or a map that neither set has."""
    def mixed(a, b):
        if a is None:
            return None
        if a.type == "VALUE":
            return g.math("MULTIPLY_ADD", factor, g.math("SUBTRACT", b, a), a)
        return g.blend(factor, a, b)
    return tuple(mixed(a, b) for a, b in zip(first, second))
