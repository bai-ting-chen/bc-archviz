"""Grey cement behind a fallen piece: sandy, with lumps, pits and a few broad trowel marks, damp and dirty in patches."""
import bpy

from materials.shared.node_graph import NodeGraph
from materials.modular.breakage.stain_layer import lay_stains

DRY, DAMP = (.400, .375, .320, 1), (.150, .143, .120, 1)       # linear albedo


def cement_material(stain_image, stains=1., name="grey-cement"):
    """Reads tile-uv (m), so that the trowel marks follow the panel, and the stain image, so that the water runs on over the cement."""
    material = bpy.data.materials.new(name)
    graph = NodeGraph(material)
    position = graph.node("ShaderNodeNewGeometry", (-1300, 0)).outputs["Position"]
    cloud = graph.noise_texture(position, 7., (-1000, 0), detail=6.)
    sand = graph.noise_texture(position, 700., (-1000, -250), detail=4.)
    lumps = graph.noise_texture(position, 45., (-1000, -500), detail=5.)
    drawn = graph.vector_math("MULTIPLY", graph.attribute("tile-uv", (-1500, -750), output_name="Vector"), (7., 26., 1.), (-1250, -750))
    ridges = graph.noise_texture(drawn, 1., (-1000, -750), detail=1.)
    pits = graph.map_range(graph.noise_texture(position, 130., (-1000, -1000), detail=2.), .24, .34, (-700, -1000), 0., 1., smooth=True)
    hollow = graph.node("ShaderNodeAmbientOcclusion", (-1000, 300), Distance=.022)
    # Damp and dirt stay under the overhanging edge of the ceramic.
    damp = graph.math("MAXIMUM", graph.map_range(cloud, .44, .66, (-700, 0), 0., .85, smooth=True), graph.map_range(hollow.outputs["AO"], .45, .95, (-700, 300), .9, 0.), (-560, 100))
    soaked = graph.map_range(graph.noise_texture(position, 34., (-1000, 600), detail=5.), .53, .62, (-700, 600), 0., .75, smooth=True)
    damp = graph.math("MAXIMUM", damp, soaked, (-480, 250))
    tone = graph.math("MULTIPLY", graph.map_range(sand, .3, .7, (-700, -250), .74, 1.24), graph.map_range(lumps, .3, .7, (-700, -450), .80, 1.16), (-500, -300))
    tone = graph.math("MULTIPLY", tone, graph.map_range(pits, 0., 1., (-500, -1000), .45, 1.), (-350, -300))
    shader = graph.node("ShaderNodeBsdfPrincipled", (300, 0))
    color = graph.vector_math("SCALE", graph.mix(DRY, DAMP, damp, (-450, 0)), tone, (-200, 0))
    graph.link(lay_stains(graph, color, stain_image, stains)[0], shader.inputs["Base Color"])
    graph.link(graph.map_range(damp, 0., 1., (-200, -200), .95, .62), shader.inputs["Roughness"])
    height = graph.math("ADD", graph.math("MULTIPLY", sand, .06, (-500, -600)), graph.math("ADD", graph.math("MULTIPLY", lumps, .55, (-700, -650)), graph.math("MULTIPLY", ridges, .45, (-700, -800)), (-500, -750)), (-300, -650))
    height = graph.math("ADD", height, graph.math("MULTIPLY", pits, .12, (-500, -900)), (-150, -650))
    rough = graph.node("ShaderNodeBump", (50, -350), Strength=1., Distance=.016)
    graph.link(height, rough.inputs["Height"])
    graph.link(rough.outputs[0], shader.inputs["Normal"])
    graph.link(shader.outputs[0], graph.node("ShaderNodeOutputMaterial", (600, 0)).inputs[0])
    return material
