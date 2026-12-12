"""Place a condensation simulation on a surface in Blender: the surface frame, the packed mask image and its lookup.

Method and numbers: references/effects/condensation.md. The surface is described by a frame: an empty at its
lower left corner, x along the surface, y up, z out of the wet side. Everything the simulation made is placed in
that frame, so no UV map is needed. The rasters come from effects.condensation_masks; the drops are built by
effects.condensation_drops, the materials by effects.condensation_glass and effects.condensation_wall.
"""
import bpy
import numpy as np
from mathutils import Matrix, Vector

SURFACE_REACH_M = 0.02                             # the masks apply within this distance of the surface plane


def surface_frame(name, corner, along, up):
    """Empty at the surface's lower left corner: x along the surface, y up, z out of the wet side."""
    along, up = Vector(along).normalized(), Vector(up).normalized()
    out = along.cross(up)
    frame = bpy.data.objects.get(name) or bpy.data.objects.new(name, None)
    if frame.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(frame)
    frame.matrix_world = Matrix((
        (along.x, up.x, out.x, corner[0]), (along.y, up.y, out.y, corner[1]), (along.z, up.z, out.z, corner[2]), (0.0, 0.0, 0.0, 1.0)))
    frame.empty_display_size = 0.05
    return frame


def mask_image(name, cover, fog, stream):
    """Pack the rasters into a Blender image: R drop cover, G fog amount, B running stream."""
    height_px, width_px = cover.shape
    image = bpy.data.images.get(name)
    if image is not None:
        bpy.data.images.remove(image)
    image = bpy.data.images.new(name, width_px, height_px, alpha=False, float_buffer=False, is_data=True)
    pixels = np.ones((height_px, width_px, 4), np.float32)
    pixels[..., 0], pixels[..., 1], pixels[..., 2] = cover, fog, stream
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    return image


def masks_in_frame(nodes, links, image, frame, size_m, x=-1200, y=0):
    """Image lookup in the surface frame. Returns (cover, fog, stream) sockets; outside the surface: 0, 1, 0."""
    coordinates = nodes.new("ShaderNodeTexCoord")
    coordinates.object = frame
    coordinates.location = (x, y)
    to_unit = nodes.new("ShaderNodeVectorMath")
    to_unit.operation = "DIVIDE"
    to_unit.inputs[1].default_value = (size_m[0], size_m[1], 1.0)
    to_unit.location = (x + 200, y)
    links.new(coordinates.outputs["Object"], to_unit.inputs[0])
    lookup = nodes.new("ShaderNodeTexImage")
    lookup.image = image
    lookup.interpolation = "Linear"
    lookup.extension = "CLIP"
    lookup.location = (x + 400, y)
    links.new(to_unit.outputs[0], lookup.inputs["Vector"])
    split = nodes.new("ShaderNodeSeparateColor")
    split.location = (x + 700, y)
    links.new(lookup.outputs["Color"], split.inputs[0])
    # inside = on the image (CLIP gives alpha 0 outside it) and on the surface's own plane, not on a
    # parallel surface behind it; outside, the fog is whole and there are no drops or streams
    depth = nodes.new("ShaderNodeSeparateXYZ")
    depth.location = (x + 200, y - 300)
    links.new(coordinates.outputs["Object"], depth.inputs[0])
    on_plane = nodes.new("ShaderNodeMath")
    on_plane.operation = "COMPARE"
    on_plane.inputs[1].default_value = 0.0
    on_plane.inputs[2].default_value = SURFACE_REACH_M
    on_plane.location = (x + 400, y - 300)
    links.new(depth.outputs["Z"], on_plane.inputs[0])
    inside = nodes.new("ShaderNodeMath")
    inside.operation = "MULTIPLY"
    inside.location = (x + 700, y - 300)
    links.new(lookup.outputs["Alpha"], inside.inputs[0])
    links.new(on_plane.outputs[0], inside.inputs[1])
    masked = []
    for channel, outside_value in (("Red", 0.0), ("Green", 1.0), ("Blue", 0.0)):
        choose = nodes.new("ShaderNodeMix")
        choose.data_type = "FLOAT"
        choose.location = (x + 900, y - 150 * len(masked))
        choose.inputs["A"].default_value = outside_value
        links.new(inside.outputs[0], choose.inputs["Factor"])
        links.new(split.outputs[channel], choose.inputs["B"])
        masked.append(choose.outputs["Result"])
    return tuple(masked)
