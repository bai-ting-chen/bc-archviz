"""Control of the snow tools on a plain hut: numbers against known answers, then a picture with and without snow.

    blender -b --factory-startup --python-exit-code 1 --python scripts/controls/environment/snow_check.py -- <folder> [numbers]

Prints one line per check and stops at the first that fails. `numbers` skips the two pictures."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "blender"))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

from materials.shared.flat_color_materials import flat_color_material  # noqa: E402
from scene.environment.snow import edge_line, exposure, solid_edge, wind_drift  # noqa: E402

SNOWFALL_M, SLOPE = .30, .7
LEFT, RIGHT, FRONT, BACK = -2.5, 2.5, 0., 4.            # hut walls
EAVE_Y, EAVE_Z = -.4, 2.5                               # front roof edge
RIDGE_Y = 2.
WIND = wind_drift.Wind(toward_deg=200, strength=.6)     # from the right of the picture, slightly towards the camera


def passed(label, value, ok):
    print(("ok    " if ok else "FAILED"), label, value, flush=True)
    assert ok, label


def box(name, low, high):
    corners = [(x, y, z) for z in (low[2], high[2]) for y in (low[1], high[1]) for x in (low[0], high[0])]
    faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    return add(name, corners, faces)


def add(name, points, faces, smooth=False):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(point) for point in points], [], [tuple(face) for face in faces])
    mesh.polygons.foreach_set("use_smooth", [smooth] * len(faces))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def sheet(name, x, y, z):
    """Mesh of a grid of points given as three arrays of the same shape."""
    index = np.arange(x.size).reshape(x.shape)
    quads = np.stack([index[:-1, :-1], index[1:, :-1], index[1:, 1:], index[:-1, 1:]], -1).reshape(-1, 4)
    a, b, c = (np.column_stack([axis.ravel() for axis in (x, y, z)])[quads[0, corner]] for corner in (0, 1, 2))
    if np.cross(b - a, c - a)[2] < 0:
        quads = quads[:, ::-1]
    return add(name, np.column_stack([x.ravel(), y.ravel(), z.ravel()]), quads.tolist(), smooth=True)


def check_exposure():
    """An endless wall hides a known piece of the disc of fall directions."""
    wall = BVHTree.FromPolygons([(1, -500, 0), (1, 500, 0), (1, 500, 3), (1, -500, 3)], [(0, 1, 2, 3)])
    directions = exposure.fall_directions(spread=.68)
    chord = (1 / 3) / .68
    known = 1 - (np.arccos(chord) - chord * np.sqrt(1 - chord ** 2)) / np.pi
    share = exposure.sky_share([(0, 0, 0)], directions, wall)[0]
    passed("sky share beside a wall, known %.3f" % known, round(share, 3), abs(share - known) < .01)
    tilted = exposure.sky_share([(0, 0, 0)], exposure.fall_directions(wind=(-.3, 0)), wall)[0]
    passed("less snow when it blows from behind the wall", round(tilted, 3), tilted < share - .1)
    depths = exposure.snow_depth_m(.3, np.array([1., .5, 1.]), np.array([1., 1., .3]))
    passed("depth on flat, half hidden, steep", depths.round(3).tolist(), np.allclose(depths, [.3, .15, 0]))


def correlation_m(field, axis, pitch_m):
    field = np.moveaxis(field - field.mean(), axis, 0)
    for lag in range(1, len(field) // 2):
        if (field[:-lag] * field[lag:]).mean() < field.var() / np.e:
            return lag * pitch_m
    return len(field) // 2 * pitch_m


def check_wind():
    """Snow is moved, not made; it lies in the lee; its marks run with the wind; some ground stays calm."""
    grid = wind_drift.DriftGrid(WIND, (0, 0), 13., .05)
    solid = (grid.x > LEFT) & (grid.x < RIGHT) & (grid.y > FRONT) & (grid.y < BACK)
    bed_m = np.zeros_like(grid.x)
    raw_m = grid.transport(bed_m, solid)
    passed("snow gained or lost, share of what moved", float(raw_m.sum() / abs(raw_m).sum()),
           abs(raw_m.sum()) < 1e-6 * abs(raw_m).sum())
    passed("nothing inside the hut", float(abs(raw_m[solid]).max()), not raw_m[solid].any())
    lee = wind_drift.shift(solid, 12, 0) & ~solid
    windward = wind_drift.shift(solid, -12, 0) & ~solid
    passed("mean change in the lee and to windward, mm", [round(float(1000 * raw_m[zone].mean()), 1) for zone in (lee, windward)],
           raw_m[lee].mean() > 0)
    drift_m = np.where(solid, 0, grid.broken_runs(raw_m))
    far = np.s_[30:200, 30:-30]
    lengths = [correlation_m(drift_m[far], axis, grid.pitch_m) for axis in (0, 1)]
    passed("marks along and across the wind, m", np.round(lengths, 2).tolist(), lengths[0] > 1.5 * lengths[1])
    calm = float(np.mean(abs(drift_m[~solid]) < .003))
    passed("share of ground moved less than 3 mm", round(calm, 2), .3 < calm < .75)
    still = wind_drift.DriftGrid(wind_drift.Wind(200, strength=0), (0, 0), 13., .05)
    passed("no wind, no change", 0, not still.transport(bed_m, solid).any())
    again_m = wind_drift.DriftGrid(WIND, (0, 0), 13., .05).transport(bed_m, solid)
    passed("the same seed repeats", 0, np.array_equal(raw_m, again_m))
    return grid, solid, drift_m


def check_edges():
    """Together the measures tell an uneven crest from a ruled line, a wave and even noise; none does it alone."""
    along = np.arange(0, 6, .007)                       # one sample per picture pixel at the hut
    pixels = lambda line: line / .007                   # noqa: E731
    crest = pixels(edge_line.crest_m(along, .06, calm_share=.5, downwind=-1))
    wave = pixels(.02 * np.sin(along * 25))
    noise = pixels(.012 * np.random.default_rng(1).uniform(-1, 1, len(along)))
    shares = [round(edge_line.calm_share(line), 2) for line in (crest, noise)]
    passed("calm share of the crest and of even noise", shares, .3 < shares[0] < .8 and shares[1] < .1)
    # A smooth wave looks calm in short windows; its relief gives it away, all in one band. A real wall line had 2.9.
    leaning = [round(float(bands.max() / bands.min()), 1) for bands in map(edge_line.roughness_bands, (crest, wave))]
    passed("strongest band over weakest, crest and wave", leaning, leaning[0] < 3.5 and leaning[1] > 5)
    line = pixels(.3 * along)
    passed("straight run of a ruled line, all of it", edge_line.longest_straight_run(line), edge_line.longest_straight_run(line) == len(line))
    runs = [edge_line.longest_straight_run(pixels(edge_line.crest_m(along, .06, downwind=-1, seed=seed)
                                                  + .05 * edge_line.wander(along, .9, seed + 50))) for seed in range(1, 8)]
    passed("straight runs of seven crests on a wandering drift, px of 7 mm", runs, np.median(runs) < 65)


def check_closed(obj):
    mesh = obj.data
    sides = np.zeros(len(mesh.edges), int)
    for polygon in mesh.polygons:
        for key in polygon.loop_indices:
            sides[mesh.loops[key].edge_index] += 1
    points = np.array([vertex.co for vertex in mesh.vertices])
    faces = np.array([polygon.vertices for polygon in mesh.polygons])
    a, b, c = (points[faces] - points.mean(0)).transpose(1, 0, 2)
    volume = float(np.sum(a * np.cross(b, c)) / 6)
    passed("%s: closed, outward, litres" % obj.name, round(volume * 1000, 1), (sides == 2).all() and volume > 0)


def hut():
    parts = [box("walls", (LEFT, FRONT, 0), (RIGHT, BACK, EAVE_Z + .15))]
    rise = (RIDGE_Y - EAVE_Y) * SLOPE
    back_y = 2 * RIDGE_Y - EAVE_Y
    points = [(x, y, z + drop) for drop in (0, -.12) for x in (LEFT - .3, RIGHT + .3)
              for y, z in ((EAVE_Y, EAVE_Z), (RIDGE_Y, EAVE_Z + rise), (back_y, EAVE_Z))]
    faces = [(0, 3, 4, 1), (1, 4, 5, 2), (6, 7, 10, 9), (7, 8, 11, 10), (0, 6, 9, 3), (2, 5, 11, 8),
             (0, 1, 7, 6), (1, 2, 8, 7), (3, 9, 10, 4), (4, 10, 11, 5)]
    parts.append(add("roof", points, faces))
    return parts


def snow_on(hut_parts, grid, drift_m):
    """Roof snow with a solid lip, ground shaped by the wind, a bank at the front wall."""
    blockers = BVHTree.FromObject(hut_parts[1], bpy.context.evaluated_depsgraph_get())
    x, y = np.meshgrid(np.linspace(LEFT - .28, RIGHT + .28, 60), np.linspace(EAVE_Y + .25, RIDGE_Y, 40), indexing="ij")
    z = EAVE_Z + (y - EAVE_Y) * SLOPE
    share = exposure.sky_share(np.column_stack([x.ravel(), y.ravel(), z.ravel()]), exposure.fall_directions(count=96), blockers)
    depth = exposure.snow_depth_m(SNOWFALL_M, share, 1 / np.hypot(1, SLOPE)).reshape(x.shape)
    lip_depth = float(np.median(depth[:, 0]))
    depth[:, 0] -= .01                                  # tucked under the lip
    objects = [sheet("roof snow", x, y, z + depth),
               solid_edge.eave_lip("eave lip", (LEFT - .3, EAVE_Y, EAVE_Z), (RIGHT + .3, EAVE_Y, EAVE_Z), (0, -1), lip_depth, SLOPE, inside_m=.35)]
    gx, gy = np.meshgrid(np.arange(-7, 7, .035), np.arange(-7, 7, .035), indexing="ij")
    ground_m = grid.read(drift_m, gx, gy) + .05 * np.exp(-((gx + .8) / 1.6) ** 2 - (np.minimum(gy, 0) / .6) ** 2)
    objects.append(sheet("ground snow", gx, gy, ground_m))

    def surface_m(along, out):
        x, y = LEFT + along, FRONT - out
        return grid.read(drift_m, x, y) + .05 * np.exp(-((x + .8) / 1.6) ** 2 - (np.minimum(y, 0) / .6) ** 2)
    objects.append(solid_edge.wall_bank("wall bank", (LEFT, FRONT, 0), (RIGHT, FRONT, 0), (0, -1),
                                        lambda along: edge_line.crest_m(along, .06, downwind=-1), surface_m))
    for obj in objects:
        if not obj.users_collection:
            bpy.context.scene.collection.objects.link(obj)
    return objects


def picture(path):
    scene = bpy.context.scene
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(path, check_existing=False)
    pixels = np.array(image.pixels[:]).reshape(image.size[1], image.size[0], 4)[..., :3]
    bpy.data.images.remove(image)
    return pixels


def studio():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.use_denoising = 64, True
    scene.render.resolution_x, scene.render.resolution_y = 1100, 800
    scene.view_settings.view_transform = "Standard"
    scene.world = bpy.data.worlds.new("overcast")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.60, .72, .86, 1)
    sun = bpy.data.objects.new("soft sky side", bpy.data.lights.new("soft sky side", "SUN"))
    sun.data.energy, sun.data.angle, sun.rotation_euler = .35, 1.2, (.9, .5, 0)
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.location = 4.6, -7.4, 1.6
    camera.rotation_euler = (Vector((.1, 0, 1.55)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = 30
    for obj in (sun, camera):
        scene.collection.objects.link(obj)
    scene.camera = camera


arguments = sys.argv[sys.argv.index("--") + 1:]
folder = os.path.abspath(arguments[0])
os.makedirs(folder, exist_ok=True)
bpy.ops.wm.read_homefile(use_empty=True)
check_exposure()
grid, solid, drift_m = check_wind()
check_edges()
parts = hut()
layers = snow_on(parts, grid, drift_m)
for layer in layers:
    if layer.name in ("eave lip", "wall bank"):
        check_closed(layer)
if "numbers" not in arguments:
    timber, white = flat_color_material("timber", (.09, .07, .055), .8), flat_color_material("snow", (.93, .95, .97), 1.)
    plain = sheet("bare ground", *np.broadcast_arrays(*np.meshgrid([-7., 7.], [-7., 7.], indexing="ij"), np.zeros((2, 2)) - .3))
    for obj in parts + [plain]:
        obj.data.materials.append(timber)
    for obj in layers:
        obj.data.materials.append(white)
    studio()
    with_snow = picture(os.path.join(folder, "snow-on.png"))
    for obj in layers:
        obj.hide_render = True
    without = picture(os.path.join(folder, "snow-off.png"))
    changed = float(np.mean(abs(with_snow - without).max(-1) > .02))
    passed("share of the picture that the snow changes", round(changed, 2), changed > .3)
print("snow_check passed")
