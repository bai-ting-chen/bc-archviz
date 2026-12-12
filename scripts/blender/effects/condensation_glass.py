"""The pane that carries condensation in Blender: fog between the drops, cleared in the tracks, glass to water under a drop.

Method and numbers: references/effects/condensation.md. The mask image and its lookup: effects.condensation_surface.
"""
import bpy

from effects.condensation_surface import masks_in_frame
from materials.shared.dielectric import GLASS_IOR, WATER_IOR


def fogged_glass(name, image, frame, size_m, fog_roughness=0.38, clear_roughness=0.0, fog=True, drop_interface=True):
    """Pane material: fog between the drops as roughness, cleared in the tracks; under a drop the wet side's
    interface is glass to water, not glass to air."""
    material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.inputs["Base Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    shader.inputs["Transmission Weight"].default_value = 1.0
    shader.inputs["IOR"].default_value = GLASS_IOR
    shader.inputs["Roughness"].default_value = clear_roughness
    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (400, 0)
    links.new(shader.outputs[0], output.inputs["Surface"])
    cover, fog_amount, _ = masks_in_frame(nodes, links, image, frame, size_m)

    # which face of the pane this is: 1 on the wet face. Cycles flips True Normal towards the ray on a back-facing
    # hit, so the dot product is turned back by (1 - 2 x Backfacing) to test the face's own outward normal
    geometry = nodes.new("ShaderNodeNewGeometry")
    geometry.location = (-1200, -500)
    facing = nodes.new("ShaderNodeVectorMath")
    facing.operation = "DOT_PRODUCT"
    facing.location = (-1000, -500)
    facing.inputs[1].default_value = tuple(frame.matrix_world.to_3x3().col[2])
    links.new(geometry.outputs["True Normal"], facing.inputs[0])
    hit_side = nodes.new("ShaderNodeMath")                 # 1 front-facing, -1 back-facing
    hit_side.operation = "MULTIPLY_ADD"
    hit_side.inputs[1].default_value = -2.0
    hit_side.inputs[2].default_value = 1.0
    hit_side.location = (-1000, -700)
    links.new(geometry.outputs["Backfacing"], hit_side.inputs[0])
    outward = nodes.new("ShaderNodeMath")
    outward.operation = "MULTIPLY"
    outward.location = (-900, -600)
    links.new(facing.outputs["Value"], outward.inputs[0])
    links.new(hit_side.outputs[0], outward.inputs[1])
    wet_side = nodes.new("ShaderNodeMath")
    wet_side.operation = "GREATER_THAN"
    wet_side.inputs[1].default_value = 0.5
    wet_side.location = (-800, -500)
    links.new(outward.outputs[0], wet_side.inputs[0])

    if fog:
        bare = nodes.new("ShaderNodeMath")                 # fog only between the drops, on the wet side
        bare.operation = "SUBTRACT"
        bare.inputs[0].default_value = 1.0
        bare.location = (-600, -150)
        links.new(cover, bare.inputs[1])
        fog_here = nodes.new("ShaderNodeMath")
        fog_here.operation = "MULTIPLY"
        fog_here.location = (-400, -150)
        links.new(bare.outputs[0], fog_here.inputs[0])
        links.new(fog_amount, fog_here.inputs[1])
        on_wet_side = nodes.new("ShaderNodeMath")
        on_wet_side.operation = "MULTIPLY"
        on_wet_side.location = (-200, -150)
        links.new(fog_here.outputs[0], on_wet_side.inputs[0])
        links.new(wet_side.outputs[0], on_wet_side.inputs[1])
        roughness = nodes.new("ShaderNodeMix")
        roughness.data_type = "FLOAT"
        roughness.location = (-200, -350)
        roughness.inputs["A"].default_value = clear_roughness
        roughness.inputs["B"].default_value = fog_roughness
        links.new(on_wet_side.outputs[0], roughness.inputs["Factor"])
        links.new(roughness.outputs["Result"], shader.inputs["Roughness"])
    if drop_interface:
        under_drop = nodes.new("ShaderNodeMath")
        under_drop.operation = "MULTIPLY"
        under_drop.location = (-400, -600)
        links.new(cover, under_drop.inputs[0])
        links.new(wet_side.outputs[0], under_drop.inputs[1])
        interface = nodes.new("ShaderNodeMix")
        interface.data_type = "FLOAT"
        interface.location = (-200, -600)
        interface.inputs["A"].default_value = GLASS_IOR
        interface.inputs["B"].default_value = GLASS_IOR / WATER_IOR
        links.new(under_drop.outputs[0], interface.inputs["Factor"])
        links.new(interface.outputs["Result"], shader.inputs["IOR"])
    return material
