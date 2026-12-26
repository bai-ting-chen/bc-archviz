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


def coverage(path):
    """A function from an object's name to its share of every pixel, 0 to 1, rows from the top."""
    source, codes, pairs, part = oiio.ImageInput.open(str(path)), {}, [], 0
    while source.seek_subimage(part, 0):
        spec = source.spec()
        kinds = {attribute.name.split("/")[1] for attribute in spec.extra_attribs       # objects only: a material may bear an object's name
                 if attribute.name.startswith("cryptomatte/") and attribute.name.endswith("/name") and attribute.value.lower().split(".")[-1] == "cryptoobject"}
        for attribute in spec.extra_attribs:
            if attribute.name.startswith("cryptomatte/") and attribute.name.endswith("/manifest") and attribute.name.split("/")[1] in kinds:
                codes |= json.loads(attribute.value)
        names = [name.lower() for name in spec.channelnames]
        # "<view layer>.CryptoObject00.r": the pass is the part before the channel, whatever the view layer is called.
        layers = sorted({name.rpartition(".")[0] for name in names
                         if name.rpartition(".")[0].rpartition(".")[2].rstrip("0123456789") == "cryptoobject"})
        if layers:
            pixels = source.read_image(part, 0, 0, spec.nchannels, oiio.FLOAT)
            pairs += [tuple(pixels[..., names.index(f"{layer}.{channel}")] for channel in pair) for layer in layers for pair in PAIRS]
        part += 1
    source.close()
    if not pairs:
        raise ValueError(f"{path} holds no coverage of objects")
    pairs = [(np.ascontiguousarray(which).view(np.uint32), share) for which, share in pairs]
    return lambda name: sum(share*(which == pixel_code(codes[name])) for which, share in pairs) if name in codes else 0.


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


def rendered_coverage(folder, objects):
    """The share of these objects in every pixel, seen through the active camera. folder: for the raw file, which is read and dropped."""
    scene, layer = bpy.context.scene, bpy.context.view_layer
    raw = Path(folder)/"coverage.exr"
    with (set_for_now(scene.cycles, samples=SAMPLES, use_denoising=False, use_adaptive_sampling=False),
          set_for_now(layer, use_pass_cryptomatte_object=True, pass_cryptomatte_depth=6),
          # ZIP keeps every bit: an object's number is compared exactly.
          set_for_now(scene.render.image_settings, media_type="MULTI_LAYER_IMAGE", file_format="OPEN_EXR_MULTILAYER", color_depth="32", exr_codec="ZIP"),
          set_for_now(scene.render, filepath=str(raw))):
        bpy.ops.render.render(write_still=True)
    share_of = coverage(raw)
    return sum(share_of(item.name) for item in objects)


def render_to(path, objects):
    """Write the coverage of these objects through the active camera as a grey picture. Nothing in the scene changes."""
    with tempfile.TemporaryDirectory() as folder:
        share = rendered_coverage(folder, objects)
    grey = oiio.ImageOutput.create(str(path))
    grey.open(str(path), oiio.ImageSpec(share.shape[1], share.shape[0], 1, oiio.UINT8))
    grey.write_image(np.rint(255*np.clip(share, 0, 1))[..., None].astype(np.uint8))
    grey.close()
    print("BARK MASK", path.name, round(100*float((share > .5).mean()), 1), "% of the picture", flush=True)
