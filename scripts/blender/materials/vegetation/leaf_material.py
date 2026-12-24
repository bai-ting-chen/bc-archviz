"""Leaf material for vendor trees: a thin sheet that reflects and transmits, with an optional rain film."""
from materials.shared.compact_graph import CompactGraph

WATER_IOR = 1.333


def rain_on_leaf(g, look, under):
    """Share of a leaf wet with a thin water film after rain from above: upper faces wet, undersides mostly dry, patchy
    so no wet edge is a line (RULES MAT_03). Water beads were tried and left out: they read as too much."""
    place = g.add("ShaderNodeNewGeometry").outputs["Position"]
    patches = g.add("ShaderNodeTexNoise")
    g.put(patches.inputs["Vector"], place)
    patches.inputs["Scale"].default_value = 1/look["wet_patch_m"]
    patchy = g.add("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    g.put(patchy.inputs["Value"], patches.outputs["Fac"])
    patchy.inputs["From Min"].default_value, patchy.inputs["From Max"].default_value = .3, .6
    patchy.inputs["To Min"].default_value = 1-look["wet_patchiness"]
    upper = g.math("MULTIPLY_ADD", under, -look["underside_dryness"], 1.)
    return g.math("MULTIPLY", g.math("MULTIPLY", upper, patchy.outputs["Result"]), look["wetness"])


def leaf(stem, part, look):
    """Leaf material from a Maxtree-style map set: <stem><part>_<map>.jpg."""
    pictures = {name: f"{stem}{part}_{name}.jpg" for name in ("albedo", "translucency", "normal", "glossiness", "opacity")}
    return leaf_sheet(f"{part}-leaf".lower().replace("_", "-"), pictures, look)


def leaf_sheet(name, pictures, look):
    """A leaf as a thin sheet (Principled Thin Wall): half the light it scatters goes back, half goes through.

    One lobe reflects only (subsurface anisotropy -1) with the upper or paler, matt under face colour; the other
    transmits only (+1) with the asset's translucency colour. Mixed half and half, each at twice its colour, they
    return the measured reflectance and transmittance without adding light. Both carry the waxy specular layer.
    pictures: albedo, translucency, opacity, and glossiness or roughness; normal if the asset has one."""
    g = CompactGraph(name)
    tone, clump = g.attribute("leaf-tone"), g.attribute("leaf-clump")
    under = g.add("ShaderNodeNewGeometry").outputs["Backfacing"]
    gain = g.math("MULTIPLY", g.math("MULTIPLY_ADD", tone, 2*look["tone_spread"], 1-look["tone_spread"]),
                  g.math("MULTIPLY_ADD", clump, 2*look["clump_spread"], 1-look["clump_spread"]))
    hue = g.math("MULTIPLY_ADD", clump, -look["hue_spread"], .5+look["hue_spread"]/2+look["hue_shift"])
    albedo = g.picture(pictures["albedo"], True)
    upper = g.scaled(albedo, g.math("MULTIPLY", gain, 2*look["reflect_gain"]), look["saturation"], hue)
    lower = g.scaled(albedo, g.math("MULTIPLY", gain, 2*look["reflect_gain"]*look["under_gain"]), look["under_saturation"], hue)
    passed = g.scaled(g.picture(pictures["translucency"], True), g.math("MULTIPLY", gain, 2*look["transmit_gain"]),
                      look["transmit_saturation"], g.math("ADD", hue, look["transmit_hue_shift"]))     # backlit leaves go yellow-lime
    normal = None
    if "normal" in pictures:
        normal = g.add("ShaderNodeNormalMap")
        g.put(normal.inputs["Color"], g.picture(pictures["normal"]))
        g.put(normal.inputs["Strength"], look["normal_strength"])
    base_rough = g.grey(pictures["roughness"]) if "roughness" in pictures else g.math("SUBTRACT", 1., g.grey(pictures["glossiness"]))
    rough = g.math("ADD", g.math("MULTIPLY", base_rough, look["roughness_gain"]),
                   g.math("MULTIPLY", under, look["under_roughness"]), clamp=True)
    reflected = g.blend(under, upper, lower)
    film = None
    if look["wetness"]:
        film = rain_on_leaf(g, look, under)
        darker = g.add("ShaderNodeGamma")                    # wet = dry ^ gamma (wet-surfaces.md 4.1); a waxy leaf darkens little
        g.put(darker.inputs["Color"], reflected)
        darker.inputs["Gamma"].default_value = look["wet_gamma"]
        reflected = g.blend(film, reflected, darker.outputs[0])
        rough = g.math("MULTIPLY", rough, g.math("MULTIPLY_ADD", film, look["wet_roughness_gain"]-1, 1.))
    lobes = []
    for colour, direction in ((reflected, -1.), (passed, 1.)):
        sheet = g.add("ShaderNodeBsdfPrincipled")
        g.put(sheet.inputs["Base Color"], colour)
        g.put(sheet.inputs["Thin Wall"], True)
        g.put(sheet.inputs["Subsurface Weight"], 1.)
        g.put(sheet.inputs["Subsurface Anisotropy"], direction)
        g.put(sheet.inputs["Roughness"], rough)
        g.put(sheet.inputs["IOR"], look["ior"])
        g.put(sheet.inputs["Specular IOR Level"], g.math("MULTIPLY_ADD", under, look["under_specular"]-look["specular"], look["specular"]))
        if normal:
            g.put(sheet.inputs["Normal"], normal.outputs[0])
        if film:
            g.put(sheet.inputs["Coat Weight"], g.math("MULTIPLY", film, look["film_coat"]))
            g.put(sheet.inputs["Coat IOR"], WATER_IOR)
            g.put(sheet.inputs["Coat Roughness"], look["coat_roughness"])
        lobes.append(sheet.outputs[0])
    blade = g.add("ShaderNodeMixShader")
    blade.inputs[0].default_value = .5
    g.put(blade.inputs[1], lobes[0])
    g.put(blade.inputs[2], lobes[1])
    cut = g.add("ShaderNodeMixShader")
    g.put(cut.inputs[0], g.math("GREATER_THAN", g.grey(pictures["opacity"]), .5))
    g.put(cut.inputs[1], g.add("ShaderNodeBsdfTransparent").outputs[0])
    g.put(cut.inputs[2], blade.outputs[0])
    return g.finish(cut.outputs[0])
