"""A light overall ambient occlusion laid over a finished render, with the plain picture kept beside it.

    occlusion_overlay.switch_on(scene)                      # before the render, after the world is set
    bpy.ops.render.render(write_still=True)
    occlusion_overlay.lay_over(scene, picture)              # writes picture, keeps picture-plain
"""
from pathlib import Path

import bpy
import numpy as np
import OpenImageIO as oiio

REACH_M = .30                           # how near a neighbour must stand to darken a point
STRENGTH = .35                          # of the full pass; .75 greys sunlit leaves
OPEN_PERCENTILE = 97                    # what stands this free is not darkened


def switch_on(scene, reach_m=REACH_M):
    """Ask Cycles for the occlusion pass of the coming render."""
    bpy.context.view_layer.use_pass_ambient_occlusion = True
    scene.world.light_settings.distance = reach_m


def occlusion_pass(scene, path):
    """The pass of the last render, 0 to 1, by way of a layered file at this path, which is removed again."""
    settings = scene.render.image_settings
    before = settings.file_format, settings.color_mode, settings.color_depth
    settings.media_type, settings.file_format = "MULTI_LAYER_IMAGE", "OPEN_EXR_MULTILAYER"
    bpy.data.images["Render Result"].save_render(str(path), scene=scene)
    settings.media_type = "IMAGE"
    settings.file_format, settings.color_mode, settings.color_depth = before
    layers = oiio.ImageInput.open(str(path))
    part = 0
    while "Occlusion" not in layers.spec().channelnames[0]:
        part += 1
        if not layers.seek_subimage(part, 0):
            raise RuntimeError("the render holds no occlusion pass: call switch_on() before it")
    values = layers.read_image(part, 0, 0, 1, oiio.FLOAT)
    layers.close()
    path.unlink()
    return np.clip(values/np.percentile(values, OPEN_PERCENTILE), 0, 1)


def lay_over(scene, picture, strength=STRENGTH):
    """Darken a saved 16-bit PNG by the pass; the picture as rendered stays as <name>-plain."""
    picture = Path(picture)
    occlusion = occlusion_pass(scene, picture.with_name(picture.stem+"-occlusion.exr"))
    pixels = oiio.ImageBuf(str(picture)).get_pixels(oiio.FLOAT)[..., :3]
    picture.replace(picture.with_stem(picture.stem+"-plain"))
    file = oiio.ImageOutput.create(str(picture))
    file.open(str(picture), oiio.ImageSpec(pixels.shape[1], pixels.shape[0], 3, oiio.UINT16))
    file.write_image(np.ascontiguousarray(pixels*(1-strength+strength*occlusion), np.float32))
    file.close()
