"""The materials of all wood of a tree: one per vendor part, for displaced wood, for thin wood, and for thin wood at a joint.

Thick wood carries the species' bark: a scan where it is cracked, a photographed skin where it is smooth, on one tree both by age.
Thin wood shows the vendor's own pictures (thin_wood.py), and the two run into each other by girth. "layers_off" in the settings
names layers to leave out for a control: LAYERS below."""

from materials.vegetation.tree.bark import bark_colours, bark_crust, bark_disturbance, bark_growth, bark_knots_material, bark_plates, bark_wear, own_scars, scanned_bark
from materials.vegetation.tree.bark.bark_aging import bark_age
from materials.vegetation.tree.bark.bark_graph import bark_graph
from materials.vegetation.tree.bark.bark_marks import marked_photograph
from materials.vegetation.tree.bark.bark_sampling import closing_sampler, joint_sampler, mix_maps
from materials.vegetation.tree.bark.bark_skin import NORMAL_ON_RELIEF, photograph, smooth_skin
from materials.vegetation.tree.bark.bark_spot import Spot
from materials.vegetation.tree.bark.thin_wood import SPECULAR_LEVEL, thin_bark

SCAN_SHOWS_M = .10, .20                 # girth between which thin wood takes over the bark of thick wood
LAYERS = ("plate-outlines", "furrows", "unequal-grooves", "breaks", "plate-tones", "fibres", "plate-tilt", "rounding", "small-relief",
          "depth-patches", "broad-colour", "relief-colour", "crust", "fresh-cracks", "dust", "runs", "film", "lichen", "moss", "marks", "knot-folds", "own-scars")


def with_skin_normal(g, normal, picture, skin, strength):
    """The normal map of the photographed skin where the wood is smooth, the scan's own beside it."""
    own = g.add("ShaderNodeNormalMap")
    g.put(own.inputs["Color"], picture)
    g.put(own.inputs["Strength"], strength if normal is not None else g.math("MULTIPLY", skin, strength))
    if normal is None:
        return own.outputs[0]
    mixed = g.add("ShaderNodeMix", data_type="VECTOR")
    g.put(mixed.inputs["Factor"], skin)
    for name, value in (("A", normal), ("B", own.outputs[0])):
        g.put(next(s for s in mixed.inputs if s.name == name and s.type == "VECTOR"), value)
    return g.vector_math("NORMALIZE", next(s for s in mixed.outputs if s.type == "VECTOR"))


def raised_by(g, displacement, height_m):
    """A displacement and one more height together."""
    raised = g.add("ShaderNodeDisplacement")
    g.put(raised.inputs["Height"], height_m)
    raised.inputs["Midlevel"].default_value, raised.inputs["Scale"].default_value = 0., 1.
    return g.vector_math("ADD", displacement, raised.outputs[0])


def scan_maps(g, sample, look, joined):
    """The maps of the scan on this wood, continued from the parent across a joint."""
    own = scanned_bark.sample_scan(g, sample, look)
    if not joined:
        return own
    parent_sample, share, _ = joint_sampler(g)
    return bark_plates.joined(g, mix_maps, share, own, scanned_bark.sample_scan(g, parent_sample, look))


def grown_bark(g, sample, stem, part, look, displaced, joined):
    """Surface and displacement of the species' bark. joined: it continues the parent's across a joint."""
    maps = scan_maps(g, sample, look, joined)
    if look["scan"] == scanned_bark.NO_SCAN:
        age, skin, height, crack, level = 0., 1., maps.height, maps.crack, 0.
    else:
        age = bark_age(g, look, displaced, maps.lot)
        height, level, crack, skin = scanned_bark.cracked_by_age(g, maps.height, maps.crack, age, look)
    variation = bark_disturbance.depth_factor(g, look)
    beside_knots, scars = bark_knots_material.relief_share(g), own_scars.scars(g, look, stem) if displaced else None
    if scars:
        beside_knots = g.math("MULTIPLY", beside_knots, own_scars.bark_left(g, scars))
    normal_strength = scanned_bark.FINE_NORMAL_STRENGTH
    if maps.small_relief is not None:
        normal_strength = g.math("SUBTRACT", 1., skin)
        # Shallow bark is as rough as deep bark: the place's own depth is taken out of the small relief again.
        height = g.math("MULTIPLY_ADD", maps.small_relief, g.math("DIVIDE", normal_strength, variation), height)
    normal, displacement = scanned_bark.shape(g, height, level, maps.normal, look, displaced, age, g.math("MULTIPLY", variation, beside_knots),
                                              normal_strength)
    photo = smooth_skin(g, look, photograph(look, stem, part), displaced, marked_photograph(look, stem))
    normal = with_skin_normal(g, normal, photo.normal, skin, NORMAL_ON_RELIEF if displaced else 1.)
    if displaced:
        displacement = raised_by(g, displacement, g.math("MULTIPLY", photo.height_m, g.math("MULTIPLY", skin, beside_knots)))
    if scars:
        displacement = raised_by(g, displacement, scars.height_m)

    crack = g.math("MULTIPLY", crack, variation, clamp=True)
    colour = g.blend(skin, scanned_bark.matched_colour(g, maps.colour, crack, look), photo.colour)
    # From here on the cracks of the photograph count as cracks too: wear and growth stop there.
    crack = g.math("MAXIMUM", crack, g.math("MULTIPLY", skin, photo.floor))
    roughness = g.math("MULTIPLY_ADD", skin, g.math("SUBTRACT", look["skin_roughness"], maps.roughness), maps.roughness)
    spot = Spot(g, look, crack, maps, skin, displaced)
    colour = bark_colours.painted(spot, colour)
    colour = bark_crust.specked(spot, colour)
    if scars:
        colour = own_scars.coloured(g, look, scars, colour)
    colour = g.toned(colour)
    colour = bark_wear.opened(spot, colour)
    colour, roughness = bark_wear.dusted(spot, colour, roughness)
    colour = bark_wear.stained(spot, colour)
    colour, roughness, moss = bark_growth.grown(spot, colour, roughness)
    if displaced and moss and g.moss_thick_m:
        displacement = raised_by(g, displacement, g.math("MULTIPLY", moss, g.mesh_m(g.moss_thick_m)))
    if displaced and look["knot_folds"]:
        colour = bark_knots_material.folded(g, look, colour)
    surface = g.add("ShaderNodeBsdfPrincipled")
    # Smooth skin mirrors a bright sky as weakly as the twigs do.
    full = surface.inputs["Specular IOR Level"].default_value
    g.put(surface.inputs["Specular IOR Level"], g.math("MULTIPLY_ADD", skin, SPECULAR_LEVEL-full, full))
    for name, value in (("Base Color", colour), ("Roughness", roughness), ("Normal", normal)):
        g.put(surface.inputs[name], value)
    return surface.outputs[0], displacement


def material_name(part, suffix=""):
    """Name in the scene of the material of a vendor's part."""
    return f"{part}-bark{suffix}".lower().replace("_", "-")


def thick_material(stem, part, look):
    """Bark of displaced wood. The coordinates already carry the size of the bark (wood/bark_texture.py)."""
    g = bark_graph(material_name(part, "-relief"), look)
    return g.finish(*grown_bark(g, closing_sampler(g), stem, part, look, True, True))


def thin_material(stem, part, look, heights, at_joint=False):
    """Bark of wood that is not displaced. at_joint: for the faces that show the parent's bark where a branch leaves it."""
    g = bark_graph(material_name(part, "-insertion" if at_joint else ""), look)
    sample = closing_sampler(g)
    thick = grown_bark(g, sample, stem, part, look, False, at_joint)[0] if part.startswith("Trunk") else None
    thin = thin_bark(g, sample, stem, part, look, heights, at_joint)
    if thick is None:
        return g.finish(thin)
    by_girth = g.add("ShaderNodeMixShader")
    for socket, value in zip(by_girth.inputs, (g.smooth_range(g.attribute("bark-girth"), *SCAN_SHOWS_M), thin, thick)):
        g.put(socket, value)
    return g.finish(by_girth.outputs[0])


def knot_material(stem, part, look):
    """Bark of one of the vendor's knots."""
    g = bark_graph(material_name(part), look)
    return bark_knots_material.knot(g, stem, part, look, photograph(look, stem, look["trunk_parts"][0]))
