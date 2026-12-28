"""A neutral place to judge one tree in: lawn, neighbours, horizon, one sky, and cameras on the whole tree, its trunk and its leaves.

    blender -b --python-exit-code 1 -P trial_scene.py -- <project> <trial folder> <views>

project: the folder whose library/ holds the tree. The trial folder holds trial.json: {"tree": "<folder in library/local>", "variant": "<variant>"} and any value of
trial_defaults.json or, in the group "tree-settings", of tree_defaults.json that this trial changes. Pictures are written into it. views, with
commas: "check" builds and checks only; "store" and "store-light" keep the tree for other scenes; "<view>-<light>" renders. Every run checks
first and stops when the check fails; "anyway" with a view renders all the same, into
failed-check/, to look at the fault.

This script empties the scene it runs in, so it runs only in a background Blender. In a scene of your own use build_tree.py."""
import json
import math
from pathlib import Path
import sys
import tempfile
import time

import bpy
from mathutils import Vector
import numpy as np

SCRIPTS = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(SCRIPTS))
import core.archviz as archviz
from materials.shared.compact_graph import CompactGraph
from materials.vegetation.tree import stored_trees
from materials.vegetation.tree.build_tree import build_leaves, build_tree
from materials.vegetation.tree.check.build_check import check
from materials.vegetation.tree.edit import bark_mask
from materials.vegetation.tree.mesh_objects import mesh_object
from materials.vegetation.tree.tree_facts import map_stem
from materials.vegetation.tree.tree_settings import record_of, tree_settings
from materials.vegetation.tree.trial import planted_trees
from materials.vegetation.tree.trial.trial_settings import trial_settings
from scene.camera import light_meter
from scene.environment import horizon, meadow_in_view

FLAT_GROUND_M = 3000                    # half its width where nothing rises
FALLEN_LEAF_SPREAD_M, FALLEN_SEED = .015, 3


def fallen_leaves(look, centre):
    """Places for leaves lying on the grass under the crown, in the form leaf_blades expects."""
    random, count = np.random.default_rng(FALLEN_SEED), look["count"]
    radius = look["radius_m"]*np.sqrt(random.random(count))
    angle, heading = random.uniform(0, 2*np.pi, (2, count))
    base = np.c_[centre[0]+radius*np.cos(angle), centre[1]+radius*np.sin(angle), random.uniform(*look["height_m"], count)]
    length_m = random.normal(look["length_m"], FALLEN_LEAF_SPREAD_M, count)
    return {"base": base, "midrib": np.c_[np.cos(heading), np.sin(heading), np.zeros(count)]*length_m[:, None],
            "normal": np.tile([0., 0, 1], (count, 1))}


def ground_material(look):
    """Soil near the tree and one colour beyond the lawn, so that the crown gets a believable bounce."""
    g = CompactGraph("ground")
    place = g.object_place()
    soil = archviz.library("polyhaven", "textures", look["soil"], f"{look['soil']}_diff_2k.jpg")
    near = g.scaled(g.picture(soil, True, g.vector_math("SCALE", place, scale=1/look["soil_width_m"])), look["soil_gain"])
    beyond = g.math("GREATER_THAN", g.vector_math("LENGTH", place), look["soil_ends_m"])
    surface = g.add("ShaderNodeBsdfPrincipled")
    g.put(surface.inputs["Base Color"], g.blend(beyond, near, tuple(look["colour"])))
    surface.inputs["Roughness"].default_value = .9
    return g.finish(surface.outputs[0])


def build_ground(look, far):
    """Flat ground, rising far away when the horizon says so."""
    if not far["rise_m"]:
        half = FLAT_GROUND_M
        return mesh_object("ground", np.array([[-half, -half, 0], [half, -half, 0], [half, half, 0], [-half, half, 0]]),
                           np.array([[0, 1, 2, 3]]), np.zeros((4, 2)), [ground_material(look)])
    points, middle, quads = horizon.ground(far)
    mesh = bpy.data.meshes.new("ground")
    mesh.from_pydata(points.tolist(), [], middle.tolist()+quads.tolist())
    mesh.materials.append(ground_material(look))
    item = bpy.data.objects.new("ground", mesh)
    bpy.context.scene.collection.objects.link(item)
    return item


class Trial:
    """The scene round a built tree, and its pictures."""

    def __init__(self, folder, settings, asset, built, wanted):
        """wanted: the names of the views to come, so that every kind of tree they show gets its haze."""
        self.folder, self.settings = folder, settings
        self.kinds, self.planted, self.lit, self.offsets = stored_trees.TreeKinds(asset, built.objects), None, None, {}
        metered = [settings["views"][name]["exposure_as"] or name for name in wanted]
        groves = [settings["neighbours"], *(settings["views"][name]["neighbours"] for name in (*wanted, *metered))]
        self.shown_kinds = list(dict.fromkeys(kind for grove in groves for kind in grove["kinds"]))
        self.bark = [item for item in built.wood if item.name in ("trunk-and-limbs", "bark-knots")]
        self.ground = build_ground(settings["ground"], settings["horizon"])
        if settings["horizon"]["layers"]:
            planted_trees.belt(self.kinds.with_own(settings["neighbours"]["kinds"]), settings["horizon"])
        archviz.render_setup(100, 100, settings["samples"], settings["view_look"])
        bpy.context.scene.cycles.transparent_max_bounces = settings["transparent_bounces"]

    def plant(self, neighbours):
        """The neighbours of a view; a grove of one view gives way to the next."""
        if neighbours == self.planted:
            return
        for item in [item for item in bpy.context.scene.objects if item.name.startswith(planted_trees.NEIGHBOUR)]:
            bpy.data.objects.remove(item)
        planted_trees.neighbours(self.kinds.with_own(neighbours["kinds"]), neighbours)
        self.planted = neighbours

    def light(self, name):
        """The sky of a light, and haze in its colour on everything outdoors."""
        if name == self.lit:
            return
        look, far = self.settings["lights"][name], self.settings["horizon"]
        archviz.world_hdri_lux(look["hdri"], look["lux"], look["rotation_deg"])
        if far["haze_per_km"]:
            outdoors = [self.ground, *(item for kind in self.kinds.with_own(self.shown_kinds) for item in kind)]
            horizon.haze({material for item in outdoors for material in item.data.materials}, far, bpy.context.scene.world)
        self.lit = name

    def camera(self, name, view, light):
        """The camera of a view, set as a photographer would, with the lawn it sees."""
        item = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        bpy.context.scene.collection.objects.link(item)
        item.location = view["eye_m"]
        item.rotation_euler = (Vector(view["target_m"])-item.location).to_track_quat("-Z", "Y").to_euler()
        archviz.physical_camera(item, light["iso"], light["f_stop"], light["shutter_s"], view["lens_mm"], 36,
                                focus_distance=math.dist(view["eye_m"], view["target_m"]), dof=view["blur"])
        if view["level"]:
            archviz.straighten_verticals(item)
        item.data.sensor_fit = "AUTO"
        bpy.context.view_layer.update()         # the lawn asks the camera which way it looks
        lawn = meadow_in_view.grass(f"grass-{name}", item, archviz.library("polyhaven", "models"), self.settings["meadow"], self.settings["meadow"]["trunk_clear_m"])
        return item, lawn

    def picture(self, path, name, view, light):
        """Render one view at its exposure offset: without grain, or with "grain" for judging fine relief, which a denoiser may take for noise.
        "bark_mask" also gives the mask an AI edit needs."""
        scene, light = bpy.context.scene, self.settings["lights"][light]
        camera, lawn = self.camera(name, view, light)
        scene.render.resolution_x, scene.render.resolution_y = view["size_px"]
        scene.view_settings.exposure += light["exposure_offset"]+view["exposure_offset"]
        for item in scene.objects:
            for modifier in (m for m in item.modifiers if m.type == "SUBSURF"):
                modifier.adaptive_pixel_size = view["relief_px"]
        scene.cycles.samples = view["samples"]
        if view["grain"]:
            archviz.keep_grain(self.settings["noise"])
        else:
            archviz.denoise_finely()
        started = time.time()
        archviz.render_to(str(path))
        if view["bark_mask"]:
            self.write_masks(path, view)
        print("RENDERED", path.name, "exposure", round(scene.view_settings.exposure, 2), round(time.time()-started), "s", flush=True)
        for item in (camera, lawn):
            bpy.data.objects.remove(item)

    def write_masks(self, path, view):
        """The bark of the tree in front, for an AI edit."""
        bark_mask.render_to(path.with_name(f"{path.stem}-bark-mask.png"), self.bark)

    def exposure_offset(self, name, light):
        """The offset of a view under a light: its own, measured by its "meter", or that of the view named in "exposure_as"."""
        view = self.settings["views"][name]
        if view["exposure_as"]:
            return self.exposure_offset(view["exposure_as"], light)
        if not view["meter"]:
            return view["exposure_offset"]
        if (name, light) not in self.offsets:
            self.plant(view["neighbours"])

            def test(size_px, relief_px, samples, offset):
                small = {"size_px": size_px, "relief_px": relief_px, "samples": samples, "exposure_offset": offset, "bark_mask": False, "grain": False}
                with tempfile.TemporaryDirectory() as folder:
                    path = Path(folder)/"meter.png"
                    self.picture(path, "meter", view | small, light)
                    image = bpy.data.images.load(str(path))
                    pixels = np.array(image.pixels[:], np.float32).reshape(image.size[1], image.size[0], 4)
                    bpy.data.images.remove(image)
                return pixels
            meter = view["meter"]
            self.offsets[name, light] = light_meter.exposure_offset(meter["box"], meter["mean"], view["size_px"], view["exposure_offset"], test)
        return self.offsets[name, light]

    def render(self, name, light):
        """One finished picture, <view>-<light>.png in the trial folder."""
        view = self.settings["views"][name]
        self.light(light)
        offset = self.exposure_offset(name, light)
        self.plant(view["neighbours"])
        self.picture(self.folder/f"{name}-{light}.png", name, view | {"exposure_offset": offset}, light)


def pictures_in(requests, settings):
    """The view and light of every picture asked for. Anything that cannot be done stops here, before the tree is built."""
    if "store-light" in requests and len(requests) > 1:
        raise SystemExit("store-light builds another, lighter tree: ask for it alone")
    if {"store", "anyway"} <= set(requests):
        raise SystemExit("a tree that fails its check is not stored: ask for a view only")
    pictures = [tuple(request.rpartition("-")[::2]) for request in requests if request not in {"check", "anyway", "store", "store-light"}]
    unknown = [f"{name}-{light}" for name, light in pictures if name not in settings["views"] or light not in settings["lights"]]
    if unknown:
        raise SystemExit(f"no such view or light: {', '.join(unknown)}. Views: {', '.join(settings['views'])}; lights: {', '.join(settings['lights'])}")
    return pictures


def main():
    """Build, check, and do what was asked."""
    if not bpy.app.background:
        raise SystemExit("trial_scene.py empties the scene: run it with blender -b, or use build_tree.py in a scene of your own")
    project, folder, requests = sys.argv[sys.argv.index("--")+1:]
    folder, requests = Path(folder), requests.split(",")
    archviz.set_project(project)
    trial = json.loads((folder/"trial.json").read_text(encoding="utf-8"))
    asset, variant = Path(archviz.library("local"))/trial["tree"], trial["variant"]
    settings = trial_settings(trial, record_of(asset, variant), folder/"trial.json")
    look = tree_settings(asset, variant, trial.get("tree-settings"))
    pictures = pictures_in(requests, settings)
    for item in list(bpy.data.objects):
        bpy.data.objects.remove(item)
    light_only = "store-light" in requests
    built = build_tree(asset, variant, look, settings["views"], light=light_only)
    if not check(built, look["known_open_ends"]):
        if "anyway" not in requests or not pictures:
            raise SystemExit(1)
        folder = folder/"failed-check"          # never over a picture of a good tree
        folder.mkdir(exist_ok=True)
    if light_only or "store" in requests:
        stored_trees.store(built, asset, variant, light_only)
    if not pictures:
        return
    fallen = settings["fallen-leaves"]
    if fallen["count"]:
        outlines = json.loads((asset/f"derived/{variant}-leaf-pictures.json").read_text())
        build_leaves("fallen-leaves", fallen_leaves(fallen, built.leaf_places.mean(0)), outlines, str(asset/"maps"/map_stem(asset)),
                     look["leaf"] | fallen["leaf"], look["leaf-shape"] | fallen["leaf-shape"] | {"pictures": fallen["pictures"]})
    scene = Trial(folder, settings, asset, built, [name for name, _ in pictures])
    for name, light in pictures:
        scene.render(name, light)


if __name__ == "__main__":
    main()
