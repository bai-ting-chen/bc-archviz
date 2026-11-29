"""The one water material for every water mesh of an edge-drip scene, and the render settings it needs
(references/materials/water/water-edge-drips.md §4.7, §4.9).

- Clear water (IOR 1.333, roughness 0.012) without an absorbing volume. Thin water bodies that touch a
  surface trap rays inside the volume and render black; a 0.3-1 mm film absorbs under 1 % anyway.
- Shadow rays see the water as clear glass: Cycles shadow rays stop at refracting surfaces and the
  surface under every drop or film would sit in a near-black shadow (references/effects/caustics.md).
- The point attribute `water-clearness` (0 = water, 1 = fully clear) fades a mesh towards clear: film
  edges and the clear underside of anything lying on a surface. Meshes without it render as full water.
"""
from materials.shared.dielectric import WATER_IOR, dielectric
from materials.water.surface_contact import CLEARNESS_ATTRIBUTE

WATER_ROUGHNESS = 0.012
WATER_TINT = (.99, .99, .99)
SHADOW_TRANSMISSION = 0.92      # light passing the water to shadow rays

# Light scattered by a light surface under water is totally reflected at the water's free surface above
# ~48.6 deg and escapes only after several bounces; Cycles' default 4 diffuse / 4 glossy cut it off and
# wet white turns grey.
WATER_BOUNCES = dict(max_bounces=32, diffuse_bounces=12, glossy_bounces=16, transmission_bounces=24)


def edge_water(name='edge-water'):
    """Build (or rebuild) the shared water material."""
    material = dielectric(name, WATER_IOR, tint=WATER_TINT, roughness=WATER_ROUGHNESS)
    tree = material.node_tree
    principled = next(node for node in tree.nodes if node.type == 'BSDF_PRINCIPLED')
    output = next(node for node in tree.nodes if node.type == 'OUTPUT_MATERIAL')
    clearness = tree.nodes.new('ShaderNodeAttribute')
    clearness.attribute_name = CLEARNESS_ATTRIBUTE
    clear = tree.nodes.new('ShaderNodeBsdfTransparent')
    fade = tree.nodes.new('ShaderNodeMixShader')
    fade.label = 'fade-to-clear'
    tree.links.new(clearness.outputs['Fac'], fade.inputs['Fac'])
    tree.links.new(principled.outputs['BSDF'], fade.inputs[1])
    tree.links.new(clear.outputs['BSDF'], fade.inputs[2])
    light_path = tree.nodes.new('ShaderNodeLightPath')
    shadow_clear = tree.nodes.new('ShaderNodeBsdfTransparent')
    shadow_clear.inputs['Color'].default_value = (SHADOW_TRANSMISSION,) * 3 + (1,)
    shadow = tree.nodes.new('ShaderNodeMixShader')
    shadow.label = 'shadow-rays-pass'
    tree.links.new(light_path.outputs['Is Shadow Ray'], shadow.inputs['Fac'])
    tree.links.new(fade.outputs['Shader'], shadow.inputs[1])
    tree.links.new(shadow_clear.outputs['BSDF'], shadow.inputs[2])
    tree.links.new(shadow.outputs['Shader'], output.inputs['Surface'])
    return material


def set_water_bounces(scene):
    for setting, value in WATER_BOUNCES.items():
        setattr(scene.cycles, setting, value)
