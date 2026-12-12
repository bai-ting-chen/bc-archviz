"""Condensation on an opaque wall or ceiling in Blender: wet and damp masks, the wet look, the veil and the light spots.

Method and numbers: references/effects/condensation.md. Every builder reads the surfaces' mask images through
effects.condensation_surface.masks_in_frame; a material that spans several surfaces takes one mask per surface.
"""
from effects.condensation_surface import masks_in_frame
from materials.shared.dielectric import WATER_IOR
from materials.shared.node_graph import active_socket


def _larger_of(nodes, links, first, second, location=(0, 0)):
    """MAXIMUM of two mask sockets; with first None, second."""
    if first is None:
        return second
    both = nodes.new("ShaderNodeMath")
    both.operation = "MAXIMUM"
    both.location = location
    links.new(first, both.inputs[0])
    links.new(second, both.inputs[1])
    return both.outputs[0]


def _principled(material):
    """The material's Principled BSDF."""
    return next(node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED")


def _feed(links, shader_input, target):
    """Feed what drives shader_input into target: its incoming link, or a copy of its value when it is unlinked."""
    if shader_input.is_linked:
        links.new(shader_input.links[0].from_socket, target)
    elif isinstance(shader_input.default_value, float):
        target.default_value = shader_input.default_value
    else:                                                    # a colour into a colour or a vector socket
        target.default_value = tuple(shader_input.default_value)[:len(target.default_value)]


def wall_wet_mask(graph, surface_masks, damp_under_drops=0.4, damp_in_traces=0.5):
    """Film and damp sockets (0..1) for wet_look: a water film where the mask's stream channel says so; a damp
    (darker) wall under every drop; and a damp trace where a drop slid down a moment ago, fading as the track
    grows new drops. graph is the wall material's NodeGraph; surface_masks is a list of (image, frame, size_m),
    one per wall surface."""
    nodes, links = graph.tree.nodes, graph.tree.links
    film = damp = None
    for index, (image, frame, size_m) in enumerate(surface_masks):
        cover, fog_amount, stream = masks_in_frame(nodes, links, image, frame, size_m, x=-1200, y=1400 + 700 * index)
        damp_here = nodes.new("ShaderNodeMath")
        damp_here.operation = "MULTIPLY"
        damp_here.inputs[1].default_value = damp_under_drops
        damp_here.location = (200, 1200 + 700 * index)
        links.new(cover, damp_here.inputs[0])
        trace_here = nodes.new("ShaderNodeMath")           # (1 - fog amount) x damp_in_traces
        trace_here.operation = "MULTIPLY_ADD"
        trace_here.inputs[1].default_value = -damp_in_traces
        trace_here.inputs[2].default_value = damp_in_traces
        trace_here.location = (200, 1050 + 700 * index)
        links.new(fog_amount, trace_here.inputs[0])
        film = _larger_of(nodes, links, film, stream, (400, 1400 + 700 * index))
        damp = _larger_of(nodes, links, damp, damp_here.outputs[0], (400, 1200 + 700 * index))
        damp = _larger_of(nodes, links, damp, trace_here.outputs[0], (600, 1100 + 700 * index))
    return film, damp


def wet_look(graph, shader, colour, roughness, film, damp, wet_gamma=1.4, film_roughness=0.12, coat_roughness=0.03, damp_roughness_gain=0.8):
    """Apply the two wet masks to a Principled shader's inputs and return the new (colour, roughness) sockets.
    film: water standing on the surface (darker, smooth, water coat). damp: soaked surface (darker, hardly
    smoother, no coat). Values from references/effects/wet-surfaces.md 4.1."""
    if "wet look" not in graph.frames:
        graph.frame("wet look")
    darker = graph.node("ShaderNodeGamma", (900, 600), "wet look", label="wet = dry ^ gamma", Gamma=wet_gamma)
    graph.link(colour, darker.inputs["Color"])
    colour = graph.mix(colour, darker.outputs["Color"], graph.math("MAXIMUM", film, damp, (900, 300), "wet look"), (1100, 400), "wet look", label="wet colour")
    damp_roughness = graph.math("MULTIPLY", roughness, graph.math("SUBTRACT", 1.0, graph.math("MULTIPLY", damp, 1.0 - damp_roughness_gain, (700, -100), "wet look"), (900, -100), "wet look"), (1000, 0), "wet look")
    roughness = graph.mix(damp_roughness, film_roughness, film, (1200, 0), "wet look", data_type="FLOAT", label="film roughness")
    shader.inputs["Coat IOR"].default_value = WATER_IOR
    shader.inputs["Coat Roughness"].default_value = coat_roughness
    graph.link_or_set(shader.inputs["Coat Weight"], film)
    return colour, roughness


def veil(material, veil_masks, colour, amount, roughness_gain, patch_per_m, grows_in_z_m=None):
    """Mix the pale satin veil of fine condensate into a finished wall material: its Principled's Base Color
    moves towards colour by amount under full cover, its Roughness is multiplied by roughness_gain
    there, and the veil is uneven at patch_per_m (noise, 0.35..1 of the cover). An unlinked input's value is copied.
    veil_masks is a list of (image, frame, size_m) whose red channel is the averaged drop cover
    (effects.condensation_masks.veil_rasters). grows_in_z_m = (start, full): world heights over which the veil
    grows in, for a wall a pool keeps wet below; None: the veil is everywhere.
    Call it once per material build: a second call stacks a second veil on the first."""
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = _principled(material)
    colour_input, roughness_input = shader.inputs["Base Color"], shader.inputs["Roughness"]
    cover = None
    for index, (image, frame, size_m) in enumerate(veil_masks):
        surface_cover, _fog_amount, _stream = masks_in_frame(nodes, links, image, frame, size_m, x=-1200, y=3000 + 500 * index)
        cover = _larger_of(nodes, links, cover, surface_cover)
    position = nodes.new("ShaderNodeNewGeometry")
    patches = nodes.new("ShaderNodeTexNoise")
    patches.inputs["Scale"].default_value = patch_per_m
    patches.inputs["Detail"].default_value = 3.0
    links.new(position.outputs["Position"], patches.inputs["Vector"])
    uneven = nodes.new("ShaderNodeMapRange")                 # noise 0.35..0.65 -> veil share 0.35..1
    uneven.inputs["From Min"].default_value, uneven.inputs["From Max"].default_value = 0.35, 0.65
    uneven.inputs["To Min"].default_value, uneven.inputs["To Max"].default_value = 0.35, 1.0
    links.new(patches.outputs[0], uneven.inputs["Value"])
    patchy = nodes.new("ShaderNodeMath")
    patchy.operation = "MULTIPLY"
    links.new(cover, patchy.inputs[0])
    links.new(uneven.outputs[0], patchy.inputs[1])
    veil_share = patchy.outputs[0]
    if grows_in_z_m is not None:
        height = nodes.new("ShaderNodeSeparateXYZ")
        links.new(position.outputs["Position"], height.inputs[0])
        grown = nodes.new("ShaderNodeMapRange")
        grown.interpolation_type = "SMOOTHSTEP"
        grown.inputs["From Min"].default_value, grown.inputs["From Max"].default_value = grows_in_z_m
        links.new(height.outputs["Z"], grown.inputs["Value"])
        in_height = nodes.new("ShaderNodeMath")
        in_height.operation = "MULTIPLY"
        links.new(veil_share, in_height.inputs[0])
        links.new(grown.outputs["Result"], in_height.inputs[1])
        veil_share = in_height.outputs[0]
    paler = nodes.new("ShaderNodeMix")
    paler.data_type = "RGBA"
    active_socket(paler.inputs, "B").default_value = (*colour, 1.0)
    colour_share = nodes.new("ShaderNodeMath")
    colour_share.operation = "MULTIPLY"
    colour_share.inputs[1].default_value = amount
    links.new(veil_share, colour_share.inputs[0])
    links.new(colour_share.outputs[0], paler.inputs["Factor"])
    _feed(links, colour_input, active_socket(paler.inputs, "A"))
    smoother = nodes.new("ShaderNodeMath")                   # roughness x (1 - (1 - gain) x veil)
    smoother.operation = "MULTIPLY_ADD"
    smoother.inputs[1].default_value = -(1.0 - roughness_gain)
    smoother.inputs[2].default_value = 1.0
    links.new(veil_share, smoother.inputs[0])
    satin = nodes.new("ShaderNodeMath")
    satin.operation = "MULTIPLY"
    _feed(links, roughness_input, satin.inputs[0])
    links.new(smoother.outputs[0], satin.inputs[1])
    links.new(active_socket(paler.outputs, "Result"), colour_input)
    links.new(satin.outputs[0], roughness_input)


def light_spots(material, spot_masks, gain=1.5):
    """Brighten a finished wall material where a drop gathers light onto it: its Principled's Base Color times
    (1 + gain) in the spots (an unlinked Base Color's value is copied). spot_masks is a list of (image, frame, size_m) whose red channel is
    effects.condensation_masks.light_spot_raster. Cycles does not bring that light back through a clear cap.
    Call it once per material build: a second call stacks a second brightening on the first."""
    nodes, links = material.node_tree.nodes, material.node_tree.links
    colour_input = _principled(material).inputs["Base Color"]
    spots = None
    for index, (image, frame, size_m) in enumerate(spot_masks):
        surface_spots, _fog_amount, _stream = masks_in_frame(nodes, links, image, frame, size_m, x=-1200, y=5200 + 500 * index)
        spots = _larger_of(nodes, links, spots, surface_spots)
    brightness = nodes.new("ShaderNodeMath")                 # 1 + gain x spot
    brightness.operation = "MULTIPLY_ADD"
    brightness.inputs[1].default_value = gain
    brightness.inputs[2].default_value = 1.0
    links.new(spots, brightness.inputs[0])
    brighter = nodes.new("ShaderNodeVectorMath")
    brighter.operation = "SCALE"
    _feed(links, colour_input, brighter.inputs[0])
    links.new(brightness.outputs[0], brighter.inputs["Scale"])
    links.new(brighter.outputs["Vector"], colour_input)
