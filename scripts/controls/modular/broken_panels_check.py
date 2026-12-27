"""Control: broken panels, cement and leaks on two walls of other formats, a flat one of small square tiles and a curved one of wide slabs.

blender -b --factory-startup --python broken_panels_check.py [-- <folder>]   PASS or FAIL; with a folder it also renders both walls
(about five minutes): whole, repeated, without glaze layers, broken and dry, broken with leaks, and measures what each switch and each layer changes."""
import os
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "blender"))
from materials.modular.breakage.broken_panel import broken_panel  # noqa: E402
from materials.modular.breakage.broken_piece import CEMENT, CLAY, Breakage, piece_moves  # noqa: E402
from materials.modular.breakage.crack_pattern import KINDS, Damage, broken  # noqa: E402
from materials.modular.breakage.damage_groups import damaged_panels  # noqa: E402
from materials.modular.breakage.damage_in_view import panels_in_view  # noqa: E402
from materials.modular.breakage.leak_stains import Courses, Leakage, stain_image  # noqa: E402
from materials.modular.breakage.panel_cut import cut_panel, doubled_area, inside_any  # noqa: E402
from materials.modular.panels.glazed_panel import LAYERS  # noqa: E402
from materials.modular.panels.hung_panels import HungPanels, PanelFit, panel_arrays  # noqa: E402
from materials.modular.panels.panel_joints import backing_arrays, grout_arrays, joint_material  # noqa: E402
from materials.modular.panels.panel_wall import hang_wall  # noqa: E402

CREAM = (.42, .36, .26), (.55, .49, .37), (.68, .62, .50)
SLATE = (.030, .036, .045), (.045, .055, .068), (.070, .084, .100)


def wall_of(columns, rows, width, height, bend_m=0.):
    """Quads of a wall that faces -y, row by row from below; `bend_m`: how far its middle bulges out."""
    x = (np.arange(columns + 1) - columns / 2) * width
    y = -bend_m * np.cos(np.pi * x / (columns * width))
    z = np.arange(rows + 1) * height
    corners = [(column + a, row + b) for row in range(rows) for column in range(columns) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
    return np.array([(x[a], y[a], z[b]) for a, b in corners]).reshape(-1, 4, 3)


def walls():
    """name -> (panels, glaze tones, share broken)."""
    small = PanelFit(joint=.003, thickness=.008, rim_radius=.0012, corner_offset=.0003, step=.0003, shift=.0003, camber=.0001)
    square, wide = wall_of(14, 10, .15, .15), wall_of(5, 5, .90, .45, bend_m=.35)
    return {"small-square": (HungPanels(square, np.ones(len(square)), small), CREAM, .12), "wide-curved": (HungPanels(wide, np.ones(len(wide))), SLATE, .3)}


def broken_as_expected(name, panels, fails):
    """Every kind on every fifth panel: finite, not a sheet of clay, breaks the short way, pieces apart, cement inside the wall's depth."""
    fit, touching, tested = panels.fit, 0, 0
    for i in range(0, len(panels.quads), 5):
        size = np.array(panels.face_size(i))
        for kind in KINDS:
            damage = broken(kind, size, np.random.default_rng([3, i]))
            points, faces, materials, _ = broken_panel(panels, i, damage)
            corners = points[faces]
            area = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1)
            if not np.isfinite(points).all() or area[materials == CLAY].sum() > .4 * area.sum():
                fails.append(f"{name} panel {i} {kind}: not a broken panel")
            if kind == "across":
                span = np.ptp(damage.cracks[0].line, axis=0)
                if span[np.argmin(size)] < .95 * size.min():
                    fails.append(f"{name} panel {i}: the break does not cross the short side")
            behind = (points[np.unique(faces[materials == CEMENT])] - panels.quads[i].mean(0)) @ panels.normal[i]
            if len(behind) and np.abs(behind + Breakage().cement_share * fit.thickness).max() > 1e-6:
                fails.append(f"{name} panel {i} {kind}: cement off its place")
            cut = cut_panel(size, damage, fit.rim_radius)
            moved = {k: cut.points[cut.triangles[cut.piece == k]] + move.slide for k, move in piece_moves(cut, Breakage(), np.random.default_rng([0, i])).items()}
            for k, own in moved.items():
                for other in moved.values():
                    if other is not own:
                        touching += int((inside_any(own.mean(1), other) & (np.abs(doubled_area(own)) > 1e-8)).sum())
                        tested += len(own)
    if touching > 1e-4 * tested:
        fails.append(f"{name}: {touching} of {tested} triangles lie in another piece")
    print(f"{name}: triangles of a piece inside another {touching} of {tested}")


def leaks_as_expected(name, panels, damages, fails):
    """Leaks leave the broken panels downwards; amount 0 leaves nothing."""
    dry = np.array(stain_image(panels, damages, Leakage(amount=0.), 1).pixels[:]).reshape(-1, 4)[:, :3]
    if dry.any():
        fails.append(f"{name}: leakage amount 0 still leaves stains")
    image = stain_image(panels, damages, Leakage(), 1)
    pixels = np.array(image.pixels[:]).reshape(image.size[1], image.size[0], 4)[..., :3].max(2)
    below = set()
    for i in np.flatnonzero(panels.stain_place[:, 2]):
        left, low, width, height = panels.stain_place[i] * np.tile(image.size, 2)
        if pixels[int(low):int(low + height), int(left):int(left + width)].max() > .1 and i not in damages:
            below.add(i)
            above = [k for k in damages if abs(panels.quads[k, 0, 0] - panels.quads[i, 0, 0]) < 1e-6 and panels.quads[k, 0, 2] > panels.quads[i, 0, 2]]
            if not above:
                fails.append(f"{name} panel {i}: dirt without damage above it")
    if not below:
        fails.append(f"{name}: no leak reached a panel below")
    print(f"{name}: {len(damages)} broken, {len(below)} stained from above")


def light_and_camera(panels, height_px):
    """Sky over a dark ground, so that gloss and waviness have a horizon to reflect, and a camera square to the wall."""
    scene, (low, high) = bpy.context.scene, (panels.quads.min((0, 1)), panels.quads.max((0, 1)))
    scene.world = bpy.data.worlds.new("sky")
    nodes, links = scene.world.node_tree.nodes, scene.world.node_tree.links
    height, ramp = nodes.new("ShaderNodeSeparateXYZ"), nodes.new("ShaderNodeValToRGB")
    links.new(nodes.new("ShaderNodeTexCoord").outputs["Generated"], height.inputs[0])
    links.new(height.outputs["Z"], ramp.inputs[0])
    links.new(ramp.outputs[0], nodes["Background"].inputs["Color"])
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (.10, .09, .08, 1.), (.80, .87, 1., 1.)
    ramp.color_ramp.elements[1].position = .08
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.rotation_euler = 1.6, .3, (.9, .25, 0)
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    middle = Vector(((low + high) / 2).tolist())
    camera.data.type, camera.data.ortho_scale = "ORTHO", float(high[2] - low[2]) * .8
    camera.location, camera.rotation_euler = middle + Vector((0, -4, 0)), (np.pi / 2, 0, 0)
    for item in (sun, camera):
        scene.collection.objects.link(item)
    scene.camera = camera
    scene.render.engine, scene.cycles.samples = "CYCLES", 128
    scene.render.resolution_x = scene.render.resolution_y = height_px
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format, scene.render.image_settings.color_depth = "PNG", "16"     # 8 bits hide the faint layers


def odd_cases(fails):
    """What other scenes bring: a tiny tile, damage without a crack, one panel, no tilt, a wide panel alone, a hollow corner."""
    tiny = HungPanels(wall_of(1, 1, .05, .05), [1.])
    points, faces, _ = panel_arrays(tiny, np.array([0]))
    corners = points[faces]
    front = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]) @ tiny.normal[0]
    if not np.isfinite(points).all() or (front < -1e-9).any():
        fails.append("a 50 mm tile folds over")
    hole = Damage(holes=[np.array([[.01, .01], [.02, .01], [.015, .02]])])
    for label, damage in (("no damage", Damage()), ("a hole alone", hole)):
        if not np.isfinite(broken_panel(tiny, 0, damage)[0]).all():
            fails.append(f"{label}: no panel")
    if not np.isfinite(broken_panel(tiny, 0, broken("corner", tiny.face_size(0), np.random.default_rng(1)), Breakage(tilt_deg=0.))[0]).all():
        fails.append("breakage without tilt fails")
    wide = HungPanels(wall_of(1, 1, 1.2, .3), [1.])
    stain_image(wide, {0: broken("across", wide.face_size(0), np.random.default_rng(1))})
    first = wall_of(1, 1, .5, .5)
    second = first[:, :, [1, 0, 2]] * (1, -1, 1) + (.25, -.25, 0)               # square to the first, meeting it in a hollow corner
    hollow = HungPanels(np.concatenate([first, second]), np.ones(2))
    if len(backing_arrays(hollow)[1]) != 3 or len(grout_arrays(hollow, .002)[1]) != 9:
        fails.append("the backing or the grout leaves a hollow corner open")
    staggered = np.concatenate([wall_of(1, 1, .2, .2) + (0, 0, .2), wall_of(1, 1, .4, .2)])
    below, a = Courses(HungPanels(staggered, np.ones(2))).below(0, .05)
    if below != 1 or abs(a - .15) > 1e-9:
        fails.append("a leak misses the panel of a staggered course")


def rendered(path, seed):
    """Render to `path` and return the picture's luminance."""
    scene = bpy.context.scene
    scene.render.filepath, scene.cycles.seed = path, seed
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(path)
    image.reload()
    return np.array(image.pixels[:]).reshape(-1, 4)[:, :3] @ (.2126, .7152, .0722)


def each_switch_shows(name, pictures, fails):
    """Every switch changes more of the picture than a repeat does; same random numbers for all (validation.md)."""
    changed = lambda first, second: float((np.abs(pictures[first] - pictures[second]) > .02 * np.maximum(pictures[first], .05)).mean())
    floor = changed("whole", "whole again")
    print(f"{name}: pixels changed by more than 2 %: repeat {floor:.4f}")
    for first, second in (("whole", "without layers"), ("whole", "dry"), ("dry", "leaking")):
        share = changed(first, second)
        print(f"    {first} -> {second} {share:.4f}")
        if share < 3 * floor + .003:
            fails.append(f"{name}: {second} does not show")


def each_layer_shows(name, panels, tones, damages, folder, fails):
    """Every glaze layer by itself, switched off with the same random numbers, changes the picture; on sheltered panels, so that grime has work."""
    sheltered = HungPanels(panels.quads, np.linspace(.5, 1., len(panels.quads)), panels.fit)
    scene, path = bpy.context.scene, os.path.join(os.path.abspath(folder), "layer.png")
    scene.render.resolution_percentage, scene.cycles.samples = 50, 32

    def look(layers):
        objects = hang_wall(sheltered, tones, damages, seed=2, layers=layers)
        picture = rendered(path, 0)
        for item in objects:
            bpy.data.objects.remove(item)
        return picture
    full = look(LAYERS)
    share = lambda other, least: float((np.abs(other - full) > least * np.maximum(full, .05)).mean())
    again = look(LAYERS)
    print(f"    one layer off, pixels changed by more than 2 % and 0.5 %: repeat {share(again, .02):.4f} {share(again, .005):.4f}")
    for key in LAYERS:
        other = look(LAYERS | {key: 0.})
        print(f"    without {key:12} {share(other, .02):.4f} {share(other, .005):.4f}")
        if share(other, .005) < 3 * share(again, .005) + .01:
            fails.append(f"{name}: the layer {key} does nothing")
    os.remove(path)


def main(folder=None):
    fails = []
    odd_cases(fails)
    for name, (panels, tones, share) in walls().items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        damages = damaged_panels(panels, share, seed=4)
        if len(damages) != round(share * len(panels.quads)):
            fails.append(f"{name}: {len(damages)} broken, not the share asked for")
        broken_as_expected(name, panels, fails)
        leaks_as_expected(name, panels, damages, fails)
        light_and_camera(panels, 600)
        seen = panels_in_view(panels, bpy.context.scene)
        hidden = panels_in_view(panels, bpy.context.scene, covered=np.ones((90, 90)))
        middle = panels.quads.mean(1)
        away = np.abs(middle - (panels.quads.min((0, 1)) + panels.quads.max((0, 1))) / 2)[:, [0, 2]]
        reach, half = np.stack([panels.width, panels.height], 1) / 2, bpy.context.scene.camera.data.ortho_scale / 2
        inside, outside = (away + reach < half).all(1), (away - reach > half).any(1)
        if not inside.any() or not outside.any() or (seen[inside] < 1).any() or seen[outside].any() or hidden.any():
            fails.append(f"{name}: wrong view of the panels")
        looks = {"whole": {}, "whole again": {}, "without layers": {"layers": dict.fromkeys(LAYERS, 0.)},
                 "dry": {"damages": damages, "leakage": Leakage(amount=0.)}, "leaking": {"damages": damages}}
        pictures = {}
        for look, options in looks.items():
            grout = joint_material((.34, .33, .30), (.42, .41, .38), "grout") if name == "small-square" else None
            objects = hang_wall(panels, tones, seed=2, grout=grout, **options)
            if folder:
                pictures[look] = rendered(os.path.join(os.path.abspath(folder), f"{name}-{look.replace(' ', '-')}.png"), seed=0)
            for item in objects:
                bpy.data.objects.remove(item)
        if folder:
            each_switch_shows(name, pictures, fails)
            each_layer_shows(name, panels, tones, damages, folder, fails)
    print("BROKEN_PANELS_CHECK", "FAIL" if fails else "PASS", *fails, sep="\n  ")
    sys.exit(bool(fails))


main(*sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ())
