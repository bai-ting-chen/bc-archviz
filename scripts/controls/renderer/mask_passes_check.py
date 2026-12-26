"""Control of the mask passes: a flat scene whose every coverage is known, rendered through `renderer.mask_passes`.

    blender -b --python-exit-code 1 --python scripts/controls/renderer/mask_passes_check.py -- <folder>

Prints one line per check and stops at the first that fails; about half a minute on the CPU. Leave out
`--factory-startup` (references/scene/blender-api-traps.md, MCP)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "blender"))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
import OpenImageIO as oiio  # noqa: E402

from renderer import mask_passes  # noqa: E402

WIDTH_PX, HEIGHT_PX = 400, 300
VIEW_WIDTH_M = 8.0                      # the camera looks straight down on x -4..4, y -3..3
PROBE_COLUMNS, PROBE_ROWS = 40, 15      # many object names, so that every kind of name code is among them
HALF_WEIGHT = 0.5


def passed(label, value, ok):
    """Print one result and stop when it is wrong."""
    print(("ok    " if ok else "FAILED"), label, value, flush=True)
    assert ok, label


def plane(name, low, high, height_m, material):
    """A level rectangle between two corners, facing up."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(low[0], low[1], height_m), (high[0], low[1], height_m), (high[0], high[1], height_m), (low[0], high[1], height_m)],
                     [], [(0, 1, 2, 3)])
    mesh.materials.append(material)
    item = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(item)
    return item


def material(name, see_through=0.0):
    """A grey surface; see_through is the share of each camera ray that passes it."""
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    graph = made.node_tree
    graph.nodes.clear()
    output = graph.nodes.new("ShaderNodeOutputMaterial")
    surface = graph.nodes.new("ShaderNodeBsdfDiffuse")
    if see_through:
        mix, clear = graph.nodes.new("ShaderNodeMixShader"), graph.nodes.new("ShaderNodeBsdfTransparent")
        mix.inputs[0].default_value = see_through
        graph.links.new(surface.outputs[0], mix.inputs[1])
        graph.links.new(clear.outputs[0], mix.inputs[2])
        surface = mix
    graph.links.new(surface.outputs[0], output.inputs["Surface"])
    return made


def fog(name):
    """A box of thin fog between the camera and everything else."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 3))
    box = bpy.context.active_object
    box.name, box.scale = name, (10, 8, 1)
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    graph = made.node_tree
    graph.nodes.clear()
    volume, output = graph.nodes.new("ShaderNodeVolumeScatter"), graph.nodes.new("ShaderNodeOutputMaterial")
    volume.inputs["Density"].default_value = 0.5
    graph.links.new(volume.outputs[0], output.inputs["Volume"])
    box.data.materials.append(made)
    return box


def build():
    """The scene: ground, a strip that is half a second class, two see-through cards, a grid of probes, fog."""
    bpy.ops.wm.read_homefile(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = WIDTH_PX, HEIGHT_PX, 100
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.type, camera.data.ortho_scale, camera.location = "ORTHO", VIEW_WIDTH_M, (0, 0, 10)
    scene.collection.objects.link(camera)
    scene.camera = camera
    ground, strip = material("ground"), material("strip")
    half = strip.node_tree.nodes.new("ShaderNodeValue")
    half.outputs[0].default_value = HALF_WEIGHT
    plane("ground", (-4, -3), (0, 3), 0, ground)
    plane("strip", (-2, -3), (-1, 3), 0.1, strip)
    plane("dense-card", (-4, 1), (-2.5, 3), 1, material("dense-card", see_through=0.5))
    plane("thin-card", (-4, -3), (-2.5, -2), 1, material("thin-card", see_through=0.9))
    probe_material, probes = material("probe"), []
    for row in range(PROBE_ROWS):
        for column in range(PROBE_COLUMNS):
            low = (0.1 * column, -3 + 0.4 * row)
            probes.append(plane(f"probe-{row:02d}-{column:02d}", low, (low[0] + 0.1, low[1] + 0.4), 0, probe_material))
    classes = {"ground": [(ground, 1.0), (strip, HALF_WEIGHT)], "strip": [(strip, half.outputs[0])]}
    return scene, classes, probes, fog("fog")


def read(path):
    """A 16-bit mask as levels, rows from the top."""
    source = oiio.ImageInput.open(str(path))
    spec = source.spec()
    assert (spec.width, spec.height, spec.nchannels, spec.format) == (WIDTH_PX, HEIGHT_PX, 1, oiio.UINT16), spec
    levels = source.read_image(0, 0, 0, 1, oiio.UINT16)[..., 0].astype(np.int64)
    source.close()
    return levels


def patch(levels, x_m, y_m, size_px=6):
    """Mean share of the pixels round a place given in metres."""
    column, row = round((x_m + 4) * WIDTH_PX / VIEW_WIDTH_M), round((3 - y_m) * WIDTH_PX / VIEW_WIDTH_M)
    return float(levels[row - size_px:row + size_px, column - size_px:column + size_px].mean()) / mask_passes.FULL


def state(scene, fog_box):
    """What a mask render sets for itself and has to put back."""
    layer, image = bpy.context.view_layer, scene.render.image_settings
    return (len(layer.aovs), layer.active_aov_index, layer.pass_alpha_threshold, layer.use_pass_cryptomatte_object,
            [other.use for other in scene.view_layers], scene.cycles.samples, scene.cycles.max_bounces, scene.cycles.device,
            fog_box.hide_render, image.file_format, image.exr_codec, image.views_format, scene.render.filepath,
            scene.render.use_compositing, sum(len(item.node_tree.nodes) for item in bpy.data.materials))


def probe_shares(levels, probes):
    """Mean share inside each probe's own pixels, its edge columns and rows left out."""
    shares = []
    for index in range(len(probes)):
        row, column = divmod(index, PROBE_COLUMNS)
        top, left = HEIGHT_PX - 20 * (row + 1), WIDTH_PX // 2 + 5 * column
        shares.append(float(levels[top + 2:top + 18, left + 1:left + 4].mean()) / mask_passes.FULL)
    return np.array(shares)


def main():
    folder = Path(sys.argv[sys.argv.index("--") + 1])
    scene, classes, probes, fog_box = build()
    # Settings a scene may come with, which would spoil the masks if they were not set for the render.
    scene.view_layers.new("ground")
    bpy.context.view_layer.pass_alpha_threshold = 0
    scene.render.image_settings.exr_codec = "PXR24"
    scene.render.image_settings.views_format = "STEREO_3D"
    bpy.context.view_layer.use_pass_cryptomatte_material = True
    bpy.context.view_layer.name = "cryptoobject"
    kept_pass = bpy.context.view_layer.aovs.add()
    kept_pass.name = "kept"
    before = state(scene, fog_box)
    split = PROBE_COLUMNS * 7
    groups = {"probes-low": probes[:split], "probes-high": probes[split:], "probes": probes, "one-probe": probes[:1]}
    mask_passes.render_masks(folder, classes, groups, hidden=[fog_box, fog_box], samples=16)
    ground, strip, everything = (read(folder / f"{name}.png") for name in ("ground", "strip", "all"))

    passed("open ground is full white without the fog", patch(ground, -3, -1), patch(ground, -3, -1) == 1)
    passed("classes add up to their sum in every pixel", int(abs(ground + strip - everything).max()), (ground + strip == everything).all())
    passed("a material that is half one class and half another", (patch(ground, -1.5, 0), patch(strip, -1.5, 0)),
           abs(patch(ground, -1.5, 0) - HALF_WEIGHT) < .01 and abs(patch(strip, -1.5, 0) - HALF_WEIGHT) < .01)
    passed("a card that is at least half opaque hides the ground behind it", patch(ground, -3.3, 2), patch(ground, -3.3, 2) == 0)
    passed("a card that is less than half opaque lets the ground count by the rays that pass", patch(ground, -3.3, -2.5), abs(patch(ground, -3.3, -2.5) - .9) < .05)
    passed("nothing where no class is", patch(everything, 2, 0), patch(everything, 2, 0) == 0)

    low, high = (probe_shares(read(folder / f"{name}.png"), probes) for name in ("probes-low", "probes-high"))
    passed("every object of a group is in its mask, whatever its name", (float(low[:split].min()), float(high[split:].min())),
           (low[:split] == 1).all() and (high[split:] == 1).all())
    passed("no object is in the other group's mask", (float(low[split:].max()), float(high[:split].max())),
           (low[split:] == 0).all() and (high[:split] == 0).all())
    both, one = (probe_shares(read(folder / f"{name}.png"), probes) for name in ("probes", "one-probe"))
    passed("groups that share objects are each whole", (float(both.min()), float(one[0]), float(one[1:].max())),
           (both == 1).all() and one[0] == 1 and (one[1:] == 0).all())

    after = state(scene, fog_box)
    passed("the scene is as before", after, after == before)
    try:
        mask_passes.render_masks(folder / "bad", {"ground": [(bpy.data.materials["ground"], 1.0), (bpy.data.materials["strip"], "no socket")]})
    except Exception as error:
        passed("a failed set-up leaves the scene as before too", type(error).__name__, state(scene, fog_box) == before)
    else:
        passed("a weight that is no socket is refused", None, False)
    for label, arguments in (("a class named like a pass the view layer has", dict(classes={"kept": [(bpy.data.materials["ground"], 1.0)]})),
                             ("a group whose objects are not in the render", dict(objects={"gone": [bpy.data.objects.new("probe", None)]}))):  # named like a material that is in the render
        try:
            mask_passes.render_masks(folder / "bad", **arguments)
        except ValueError as error:
            passed(label + " is refused, the scene as before", str(error)[:60], state(scene, fog_box) == before)
        else:
            passed(label + " is refused", None, False)

    mask_passes.render_masks(folder / "in-fog", classes, samples=16)
    in_fog = patch(read(folder / "in-fog" / "ground.png"), -3, -1)
    passed("with the fog left in, the same ground fades: hide volumes", in_fog, in_fog < .9)
    print("MASK PASSES CHECK PASSED", flush=True)


if __name__ == "__main__":
    main()
