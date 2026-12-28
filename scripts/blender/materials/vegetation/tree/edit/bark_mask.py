"""Which pixels of a picture are bark of the tree in front, and how much of each: the coverage Cycles counts per object (Cryptomatte).

Leaves, grass and other trees in front of the bark take their share away, so the mask ends where they begin."""
from contextlib import contextmanager
import json
from pathlib import Path
import tempfile

import bpy
import numpy as np
import OpenImageIO as oiio

SAMPLES = 64
PAIRS = "rg", "ba"                      # each layer holds two objects: which one, and its share of the pixel


def pixel_code(manifest_code):
    """The number an object has in the pixels. Its code in the file's list is flipped in one bit there when it would
    not read as an ordinary number (exponent bits all 0 or all 1): about one object name in 128."""
    code = int(manifest_code, 16)
    return code ^ 0x800000 if (code >> 23) & 255 in (0, 255) else code


def layer_and_pass(name):
    """The view layer and the pass in "<view layer>.CryptoObject00", the pass in small letters and without the number."""
    layer, _, own_pass = name.rpartition(".")
    return layer, own_pass.lower().rstrip("0123456789")


def coverage_pairs(path, view_layer=None):
    """What a raw file knows of its objects: the number of every name, and pairs of pictures, which object and its share of the pixel, rows from the top.
    view_layer: name of the layer to read; without it the file may hold the objects of one layer only."""
    source, codes, pairs, part, seen_layers = oiio.ImageInput.open(str(path)), {}, [], 0, set()
    is_wanted = lambda layer, own_pass: own_pass == "cryptoobject" and (view_layer is None or layer == view_layer)
    while source.seek_subimage(part, 0):
        spec = source.spec()
        kinds = {attribute.name.split("/")[1] for attribute in spec.extra_attribs       # objects only: a material may bear an object's name
                 if attribute.name.startswith("cryptomatte/") and attribute.name.endswith("/name") and is_wanted(*layer_and_pass(attribute.value))}
        for attribute in spec.extra_attribs:
            if attribute.name.startswith("cryptomatte/") and attribute.name.endswith("/manifest") and attribute.name.split("/")[1] in kinds:
                codes |= json.loads(attribute.value)
        names = [f"{own_pass}.{channel.lower()}" for own_pass, _, channel in (name.rpartition(".") for name in spec.channelnames)]
        layers = sorted({name.rpartition(".")[0] for name in names if is_wanted(*layer_and_pass(name.rpartition(".")[0]))})
        seen_layers |= {layer_and_pass(layer)[0] for layer in layers}
        if layers:
            pixels = source.read_image(part, 0, 0, spec.nchannels, oiio.FLOAT)
            pairs += [tuple(pixels[..., names.index(f"{layer}.{channel}")] for channel in pair) for layer in layers for pair in PAIRS]
        part += 1
    source.close()
    if not pairs:
        raise ValueError(f"{path} holds no coverage of objects{f' of the view layer {view_layer}' if view_layer else ''}")
    if len(seen_layers) > 1:
        raise ValueError(f"{path} holds the objects of {len(seen_layers)} view layers: name the one to read")
    return {name: pixel_code(code) for name, code in codes.items()}, [(np.ascontiguousarray(which).view(np.uint32), share) for which, share in pairs]


def coverage(path, view_layer=None):
    """A function from an object's name to its share of every pixel, 0 to 1, rows from the top. view_layer: as in coverage_pairs."""
    codes, pairs = coverage_pairs(path, view_layer)
    return lambda name: sum(share*(which == codes[name]) for which, share in pairs) if name in codes else 0.


@contextmanager
def set_for_now(owner, **values):
    """Settings of a Blender object that hold inside a with block and come back afterwards, also after a failure."""
    before = {name: getattr(owner, name) for name in values}
    try:
        for name, value in values.items():
            setattr(owner, name, value)
        yield
    finally:
        for name, value in before.items():
            setattr(owner, name, value)


def coverages(folder):
    """A function from an object's name to its share of every pixel, seen through the active camera. folder: for the raw file, which is read and dropped."""
    scene, layer = bpy.context.scene, bpy.context.view_layer
    raw = Path(folder)/"coverage.exr"
    with (set_for_now(scene.cycles, samples=SAMPLES, use_denoising=False, use_adaptive_sampling=False),
          set_for_now(layer, use_pass_cryptomatte_object=True, pass_cryptomatte_depth=6),
          # ZIP keeps every bit: an object's number is compared exactly.
          set_for_now(scene.render.image_settings, media_type="MULTI_LAYER_IMAGE", file_format="OPEN_EXR_MULTILAYER", color_depth="32", exr_codec="ZIP"),
          set_for_now(scene.render, filepath=str(raw))):
        bpy.ops.render.render(write_still=True)
    return coverage(raw, layer.name)


def write_grey(path, values, depth=np.uint8):
    """A picture of one channel, whole numbers of 8 bits, or of 16 with depth=np.uint16."""
    grey = oiio.ImageOutput.create(str(path))
    grey.open(str(path), oiio.ImageSpec(values.shape[1], values.shape[0], 1, oiio.UINT16 if depth == np.uint16 else oiio.UINT8))
    grey.write_image(values[..., None].astype(depth))
    grey.close()


def render_to(path, objects):
    """Write the coverage of these objects through the active camera as a grey picture. Nothing in the scene changes."""
    with tempfile.TemporaryDirectory() as folder:
        share_of = coverages(folder)
    share = sum(share_of(item.name) for item in objects)
    write_grey(path, np.rint(255*np.clip(share, 0, 1)))
    print("BARK MASK", path.name, round(100*float((share > .5).mean()), 1), "% of the picture", flush=True)
