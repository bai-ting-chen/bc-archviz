"""Dark marks and dark patches at the foot for slim stems of species that have them ("marks" in species/*.json). Photographed marks grow with the
width of the wood, so a stem a hand wide has hardly any and looks like a pale pipe from afar."""
import numpy as np

from materials.shared.compact_graph import CompactGraph
from materials.vegetation.tree.bark.bark_patterns import stretched_noise

SHOWN_CLOSE = .45                       # share of the marks on a slim stem with real depth: it shows those of the photograph too
SHOWN_BY = "slim-stem-marks"            # property of an object: 0 none, 1 all
FOOT_BY = "dark-foot-m"                 # property of an object: up to where its foot has dark patches
FOOT_SPREAD, FOOT_SEED = .5, 23         # of the height of the foot from tree to tree, in doublings
FOOT_PATCHES_PER_M = 14, 14, 5          # noise the patches are cut from, across and up
FOOT_LEAST, FOOT_MORE, FOOT_SOFT = .28, .30, .035    # of that noise: patches at the upper end, how many more at the ground, their edge. Some light bark stays everywhere
FOOT_LEFT_OF_LIGHT = .3                 # dark grey and rough, not the black of a mark


def give(parts, look, trunk_m, has_relief, number):
    """Mark one tree if it is slim. parts: its trunk and limbs, whose materials may be shared: other trees stay without marks until they are given
    some. look: "marks" of its species. trunk_m: width of the trunk. number: of the tree, for the height of its dark foot."""
    slimness = trunk_m/look["below_diameter_m"]
    if slimness >= 1:
        return
    foot_m = look["foot_height_m"]*slimness*2**float(np.random.default_rng([FOOT_SEED, number]).normal(0, FOOT_SPREAD))
    for part in parts:
        for slot in part.material_slots:
            marked(slot.material, look)
        part[SHOWN_BY], part[FOOT_BY] = SHOWN_CLOSE if has_relief else 1., foot_m


def marked(material, look):
    """Let a material darken the bark where a mark or a patch at the foot is, as far as the object asks for it."""
    if SHOWN_BY in material:
        return
    g = CompactGraph(material)
    shown, foot_m = (g.add("ShaderNodeAttribute", attribute_type="OBJECT", attribute_name=name).outputs["Fac"] for name in (SHOWN_BY, FOOT_BY))
    place = g.object_place()
    mark = g.smooth_range(stretched_noise(g, place, (look["across_per_m"], look["across_per_m"], look["up_per_m"]), 2).outputs[0], look["noise_from"], look["noise_full"])
    nearness = g.math("SUBTRACT", 1., g.math("DIVIDE", g.separate(place)[2], foot_m), clamp=True)       # 1 at the ground, 0 at the upper end of the foot
    darkest = g.math("MULTIPLY", g.math("CEIL", nearness), g.math("MULTIPLY_ADD", nearness, FOOT_MORE, FOOT_LEAST))
    patch = g.smooth_range(g.math("SUBTRACT", darkest, stretched_noise(g, place, FOOT_PATCHES_PER_M, 5).outputs[0]), -FOOT_SOFT, FOOT_SOFT)
    dark = g.math("MAXIMUM", g.math("MULTIPLY", mark, 1-look["left_of_light"]), g.math("MULTIPLY", patch, 1-FOOT_LEFT_OF_LIGHT))
    gain = g.math("SUBTRACT", 1., g.math("MULTIPLY", dark, shown))
    for node in [node for node in g.tree.nodes if node.type == "BSDF_PRINCIPLED" and node.inputs["Base Color"].is_linked]:
        g.put(node.inputs["Base Color"], g.scaled(node.inputs["Base Color"].links[0].from_socket, gain))
    material[SHOWN_BY] = True
