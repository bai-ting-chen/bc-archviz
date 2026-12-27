"""Bare ceramic body where glaze has flaked off or a panel has broken: matt, grainy, warm buff, rusty and dirty in patches."""
import bpy

from materials.shared.node_graph import NodeGraph

BUFF, RUST, DIRT = (.760, .640, .490, 1), (.360, .215, .120, 1), (.330, .285, .225, 1)      # linear albedo


def clay_material(name="bare-clay"):
    material = bpy.data.materials.new(name)
    graph = NodeGraph(material)
    position = graph.node("ShaderNodeNewGeometry", (-1300, 0)).outputs["Position"]
    grain = graph.noise_texture(position, 900., (-1000, 0), detail=4.)
    patches = graph.noise_texture(position, 55., (-1000, -250), detail=5.)
    wide = graph.noise_texture(position, 9., (-1000, -500), detail=2.)
    rust = graph.map_range(patches, .50, .74, (-700, -200), 0., .7, smooth=True)
    dirt = graph.math("MULTIPLY", graph.map_range(patches, .56, .36, (-700, -400), 0., .8, smooth=True), graph.map_range(wide, .35, .65, (-700, -600), .25, 1.), (-500, -450))
    # Dirt and rust stay in the corner under the standing glaze and at the crack.
    hollow = graph.node("ShaderNodeAmbientOcclusion", (-1000, 400), Distance=.004)
    hollow.only_local = True
    sheltered = graph.map_range(hollow.outputs["AO"], .45, .85, (-700, 350), .85, 0., smooth=True)
    color = graph.mix(graph.mix(BUFF, RUST, graph.math("MAXIMUM", rust, sheltered, (-550, 100)), (-450, 0)), DIRT, dirt, (-250, 0))
    color = graph.vector_math("SCALE", color, graph.map_range(grain, .3, .7, (-450, 250), .80, 1.18), (-50, 100))
    shader = graph.node("ShaderNodeBsdfPrincipled", (300, 0), Roughness=.95)
    graph.link(color, shader.inputs["Base Color"])
    shader.inputs["Specular IOR Level"].default_value = .15
    broken = graph.noise_texture(position, 210., (-1000, -750), detail=5.)
    rough = graph.node("ShaderNodeBump", (50, -300), Strength=1., Distance=.0025)
    graph.link(graph.math("ADD", broken, graph.math("MULTIPLY", grain, .22, (-450, -650)), (-250, -650)), rough.inputs["Height"])
    graph.link(rough.outputs[0], shader.inputs["Normal"])
    graph.link(shader.outputs[0], graph.node("ShaderNodeOutputMaterial", (600, 0)).inputs[0])
    return material
