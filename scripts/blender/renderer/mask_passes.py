"""Coverage masks rendered beside a picture, for an edit that may change only part of it.

Classes (snow on the ground, on trees, a trodden strip) come from the materials' own weights, written as one
AOV output per class, so a mask is as soft as the shader's own mix. Whole objects come from the coverage Cycles
counts per object (Cryptomatte). Each mask is a 16-bit grey picture of the render's size: white = the class."""
from pathlib import Path
import re
import tempfile

import bpy
import numpy as np
import OpenImageIO as oiio

from materials.vegetation.tree.edit.bark_mask import coverage, set_for_now

FULL = 65535                            # white of a 16-bit mask


def class_outputs(classes):
    """Add one AOV output per class to its materials; returns the new nodes, for `remove_nodes`.

    classes: class name -> list of (material, weight). weight is a 0..1 output socket of that material's graph
    (the mix factor that shows the class), or a number for a material that is the class everywhere."""
    nodes = []
    for name, parts in classes.items():
        for material, weight in parts:
            graph = material.node_tree
            output = graph.nodes.new("ShaderNodeOutputAOV")
            output.aov_name = name
            if isinstance(weight, (int, float)):
                output.inputs["Value"].default_value = weight
            else:
                graph.links.new(weight, output.inputs["Value"])
            nodes.append((graph, output))
    return nodes


def remove_nodes(nodes):
    """Take the AOV outputs of `class_outputs` out of their graphs again."""
    for graph, node in nodes:
        graph.nodes.remove(node)


def _passes(path):
    """Every channel of a multilayer EXR by its full name, rows from the top."""
    source, channels, part = oiio.ImageInput.open(str(path)), {}, 0
    if not source:
        raise OSError(oiio.geterror())
    while source.seek_subimage(part, 0):
        spec = source.spec()
        layer = spec.getattribute("name") or ""
        pixels = source.read_image(part, 0, 0, spec.nchannels, oiio.FLOAT)
        for index, channel in enumerate(spec.channelnames):
            channels[channel if channel.startswith(layer) else f"{layer}.{channel}"] = pixels[..., index]
        part += 1
    source.close()
    return channels


def _class_share(channels, name):
    """The share of one class in every pixel, from the pass of that name."""
    wanted = re.compile(rf"(^|\.){re.escape(name)}(\.|$)")
    found = [values for key, values in channels.items() if wanted.search(key)]
    if not found:
        raise ValueError(f"the render holds no pass named {name}")
    return np.clip(found[0], 0, None)


def _write(path, levels):
    """Write whole 16-bit levels as a grey PNG."""
    grey = oiio.ImageOutput.create(str(path))
    spec = oiio.ImageSpec(levels.shape[1], levels.shape[0], 1, oiio.UINT16)
    if not (grey.open(str(path), spec) and grey.write_image(levels[..., None].astype(np.uint16)) and grey.close()):
        raise OSError(grey.geterror())


def _write_adding_up(folder, shares, sum_name):
    """Write masks whose levels add up exactly to their sum's, pixel by pixel, also where two classes share a pixel."""
    total = sum(shares.values())
    scale = FULL / np.maximum(1, total)             # contributions of several see-through cards can pass 1
    running, before = np.zeros_like(total), np.zeros(total.shape, np.int64)
    for name, share in shares.items():
        running += share
        now = np.rint(running * scale).astype(np.int64)
        _write(folder / f"{name}.png", now - before)
        before = now
    _write(folder / f"{sum_name}.png", before)


def render_masks(folder, classes=None, objects=None, sum_name="all", hidden=(), samples=32, device="CPU"):
    """Render the masks of the active camera's view into `folder`; the scene is as before afterwards.

    classes: as for `class_outputs`; writes `<class>.png` and their sum `<sum_name>.png`.
    objects: mask name -> objects; writes `<name>.png` with the share of those objects in each pixel, things in
    front taken off; `<sum_name>-objects.png` holds all of them together.
    hidden: objects left out of this render: fog and other volumes, which would fade every mask with distance.
    Call it after the picture is written: an added output can change how Cycles evaluates a shader.
    device "CPU": after a large picture the GPU still holds its buffers."""
    scene, layer, folder = bpy.context.scene, bpy.context.view_layer, Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    nodes = class_outputs(classes or {})
    passes = [layer.aovs.add() for _ in (classes or {})]
    for aov, name in zip(passes, classes or {}):
        aov.name, aov.type = name, "VALUE"
    shown = [(item, item.hide_render) for item in hidden]
    try:
        for item, _ in shown:
            item.hide_render = True
        with tempfile.TemporaryDirectory() as raw_folder:
            raw = Path(raw_folder) / "masks.exr"
            # Camera rays only: no light is needed, and see-through cards still count by their opacity.
            with (set_for_now(scene.cycles, samples=samples, use_denoising=False, use_adaptive_sampling=False,
                              max_bounces=0, device=device),
                  set_for_now(layer, use_pass_cryptomatte_object=bool(objects), pass_cryptomatte_depth=12),
                  set_for_now(scene.render.image_settings, media_type="MULTI_LAYER_IMAGE",
                              file_format="OPEN_EXR_MULTILAYER", color_depth="32"),
                  set_for_now(scene.render, filepath=str(raw), use_compositing=False)):
                bpy.ops.render.render(write_still=True)
            if classes:
                channels = _passes(raw)
                _write_adding_up(folder, {name: _class_share(channels, name) for name in classes}, sum_name)
            if objects:
                share_of = coverage(raw)
                groups = {name: sum(share_of(item.name) for item in items) + np.zeros(1) for name, items in objects.items()}
                _write_adding_up(folder, groups, sum_name + "-objects")
    finally:
        for item, was_hidden in shown:
            item.hide_render = was_hidden
        for aov in passes:
            layer.aovs.remove(aov)
        remove_nodes(nodes)
