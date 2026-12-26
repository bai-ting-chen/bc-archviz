"""Coverage masks rendered beside a picture, for an edit that may change only part of it.

Classes (snow on the ground, on trees, a trodden strip) come from the materials' own weights, written as one
AOV output per class, so a mask is as soft as the shader's own mix. Whole objects come from the coverage Cycles
counts per object (Cryptomatte). Each mask is a 16-bit grey picture of the render's size: white = the class."""
from contextlib import ExitStack, contextmanager
from pathlib import Path
import tempfile

import bpy
import numpy as np
import OpenImageIO as oiio

from materials.vegetation.tree.edit.bark_mask import coverage, set_for_now

FULL = 65535                            # white of a 16-bit mask
HALF_OPAQUE = 0.5                       # a surface at least this opaque is the one a mask counts


@contextmanager
def class_outputs(layer, classes):
    """One AOV output per class in its materials and one pass per class on the view layer, for the length of a with block.

    classes: class name -> list of (material, weight). weight is a 0..1 output socket of that material's graph
    (the mix factor that shows the class), or a number for a material that is the class everywhere."""
    taken = sorted(set(classes) & {aov.name for aov in layer.aovs})
    if taken:
        raise ValueError(f"the view layer already has passes named {taken}: name the classes otherwise")
    nodes, passes, active = [], [], layer.active_aov_index
    try:
        for name, parts in classes.items():
            passes.append(layer.aovs.add())
            passes[-1].name, passes[-1].type = name, "VALUE"
            for material, weight in parts:
                graph = material.node_tree
                nodes.append((graph, graph.nodes.new("ShaderNodeOutputAOV")))
                nodes[-1][1].aov_name = name
                if isinstance(weight, (int, float)):
                    nodes[-1][1].inputs["Value"].default_value = weight
                else:
                    graph.links.new(weight, nodes[-1][1].inputs["Value"])
        yield
    finally:
        for graph, node in nodes:
            graph.nodes.remove(node)
        for aov in passes:
            layer.aovs.remove(aov)
        layer.active_aov_index = active


@contextmanager
def hidden_from_render(items):
    """Objects left out of the renders inside a with block."""
    before = []
    try:
        for item in dict.fromkeys(items):       # each once, or its second entry would record it as hidden
            before.append((item, item.hide_render))
            item.hide_render = True
        yield
    finally:
        for item, was_hidden in before:
            item.hide_render = was_hidden


def _class_shares(path, layer_name, names):
    """The share of each class in every pixel, from that view layer's pass of the class's name; rows from the top."""
    source, shares, part = oiio.ImageInput.open(str(path)), {}, 0
    if not source:
        raise OSError(oiio.geterror())
    while source.seek_subimage(part, 0):
        spec = source.spec()
        part_name = spec.getattribute("name") or ""
        for index, channel in enumerate(spec.channelnames):
            full = channel if channel.startswith(part_name) else f"{part_name}.{channel}"
            for name in names:
                if full.rpartition(".")[0] == f"{layer_name}.{name}":
                    shares[name] = np.clip(source.read_image(part, 0, 0, spec.nchannels, oiio.FLOAT)[..., index], 0, None)
        part += 1
    source.close()
    missing = [name for name in names if name not in shares]
    if missing:
        raise ValueError(f"the render holds no pass for {missing}")
    return shares


def _write(path, share):
    """Write shares of 0 to 1, or whole 16-bit levels, as a grey PNG."""
    levels = share if share.dtype.kind == "i" else np.rint(np.clip(share, 0, 1) * FULL)
    grey = oiio.ImageOutput.create(str(path))
    spec = oiio.ImageSpec(levels.shape[1], levels.shape[0], 1, oiio.UINT16)
    if not (grey.open(str(path), spec) and grey.write_image(levels[..., None].astype(np.uint16)) and grey.close()):
        raise OSError(grey.geterror())


def _write_adding_up(folder, shares, sum_name):
    """Write class masks whose levels add up exactly to their sum's, pixel by pixel, also where two classes share a pixel."""
    total = sum(shares.values())
    scale = FULL / np.maximum(1, total)             # two weights of one material may add up to a little over 1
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
    objects: mask name -> objects; writes `<name>.png` with the share of those objects in each pixel, what stands in
    front taken off. Groups may share objects (each tree, and all trees).
    hidden: objects left out of this render: fog and other volumes, which would fade every mask with distance.
    Only the active view layer is rendered. device "CPU": after a large picture the GPU still holds its buffers."""
    scene, layer, folder = bpy.context.scene, bpy.context.view_layer, Path(folder)
    classes, objects = classes or {}, objects or {}
    names = [*classes, *objects] + [sum_name] * bool(classes)
    if len(set(names)) < len(names):
        raise ValueError(f"two masks would be written to one file: {sorted(names)}")
    if not all(objects.values()):
        raise ValueError("a mask of objects names no object")
    folder.mkdir(parents=True, exist_ok=True)
    image = scene.render.image_settings
    with ExitStack() as scene_as_before, tempfile.TemporaryDirectory() as raw_folder:
        raw = Path(raw_folder) / "masks.exr"
        # Registered first, so put back last: a stereo setting is dropped by the change to EXR and cannot be set while it holds.
        scene_as_before.callback(setattr, image, "views_format", image.views_format)
        for other in scene.view_layers:
            scene_as_before.enter_context(set_for_now(other, use=other == layer))
        for held in (class_outputs(layer, classes), hidden_from_render(hidden),
                     # Camera rays only: no light is needed.
                     set_for_now(scene.cycles, samples=samples, use_denoising=False, use_adaptive_sampling=False,
                                 max_bounces=0, device=device),
                     set_for_now(layer, use_pass_cryptomatte_object=bool(objects), pass_cryptomatte_depth=12,
                                 pass_alpha_threshold=HALF_OPAQUE),
                     # ZIP keeps every bit: object numbers are compared exactly.
                     set_for_now(image, media_type="MULTI_LAYER_IMAGE", file_format="OPEN_EXR_MULTILAYER",
                                 color_depth="32", exr_codec="ZIP"),
                     set_for_now(scene.render, filepath=str(raw), use_compositing=False)):
            scene_as_before.enter_context(held)
        bpy.ops.render.render(write_still=True)
        if classes:
            _write_adding_up(folder, _class_shares(raw, layer.name, list(classes)), sum_name)
        if objects:
            share_of = coverage(raw)
            for name, items in objects.items():
                share = sum(share_of(item.name) for item in items)
                if not isinstance(share, np.ndarray):
                    raise ValueError(f"{name}: none of its objects is in this view layer's render")
                _write(folder / f"{name}.png", share)
