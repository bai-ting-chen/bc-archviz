"""Render into linear light, keep it in an EXR, and show it: another exposure or a repair laid in needs no new render."""
from contextlib import ExitStack, contextmanager
from pathlib import Path
import tempfile

import bpy
import numpy as np
import OpenImageIO as oiio

import core.archviz as archviz
from materials.vegetation.tree.edit.bark_mask import set_for_now

DENOISING = "use_adaptive_sampling", "use_denoising", "denoiser", "denoising_input_passes", "denoising_prefilter"           # what denoise_finely() sets
RAW_SHARE = .2                          # of the picture without denoiser: it keeps veins crisp; more shows as grain on dark leaves


@contextmanager
def active_layer_alone():
    """Renders inside a with block hold the active view layer only and nothing of the compositor, so that all passes belong to one picture."""
    scene, layer = bpy.context.scene, bpy.context.view_layer
    image = scene.render.image_settings
    with ExitStack() as scene_as_before:
        # Registered first, so put back last: both follow the file format when it changes.
        for name in ("views_format", "color_mode"):
            scene_as_before.callback(setattr, image, name, getattr(image, name))
        for other in scene.view_layers:
            scene_as_before.enter_context(set_for_now(other, use=other == layer))
        scene_as_before.enter_context(set_for_now(scene.render, use_compositing=False))
        yield


def of_pass(path, name, letters="RGB"):
    """The channels of one pass of the active view layer in a raw file, rows from the top."""
    source, part, wanted = oiio.ImageInput.open(str(path)), 0, [f"{bpy.context.view_layer.name}.{name}.{letter}" for letter in letters]
    while source.seek_subimage(part, 0):
        names = list(source.spec().channelnames)
        if set(wanted) <= set(names):
            pixels = source.read_image(part, 0, 0, len(names), oiio.FLOAT)[..., [names.index(channel) for channel in wanted]]
            source.close()
            return pixels
        part += 1
    raise ValueError(f"{path} holds no pass {wanted}")


def taken(samples, raw_share=RAW_SHARE):
    """What the active camera sees inside its border, in linear light: mostly denoised, a little raw. The settings of the scene are as before afterwards."""
    scene, layer = bpy.context.scene, bpy.context.view_layer
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/"linear.exr"
        with (active_layer_alone(), set_for_now(scene.cycles, samples=samples, **{name: getattr(scene.cycles, name) for name in DENOISING}),
              set_for_now(layer.cycles, denoising_store_passes=True),
              set_for_now(scene.render.image_settings, media_type="MULTI_LAYER_IMAGE", file_format="OPEN_EXR_MULTILAYER", color_depth="32"),
              set_for_now(scene.render, filepath=str(path))):
            archviz.denoise_finely()
            bpy.ops.render.render(write_still=True)
        return raw_share*of_pass(path, "Noisy Image")+(1-raw_share)*of_pass(path, "Combined")


def picture_size():
    """Width and height of the picture that the scene renders, in pixels."""
    render = bpy.context.scene.render
    return tuple(side*render.resolution_percentage//100 for side in (render.resolution_x, render.resolution_y))


def write_exr(path, light, **more):
    """Linear light with 16 bits a channel, and more pictures of one channel by name."""
    out = oiio.ImageOutput.create(str(path))
    spec = oiio.ImageSpec(light.shape[1], light.shape[0], 3+len(more), oiio.HALF)
    spec.channelnames = ("R", "G", "B", *more)
    spec.attribute("compression", "zip")
    out.open(str(path), spec)
    out.write_image(np.ascontiguousarray(np.dstack([light, *more.values()]), np.float32))
    out.close()
