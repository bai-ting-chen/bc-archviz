"""Control of the snow tools: numbers against known answers, then a plain hut on which each snow feature is taken away.

    blender -b --python-exit-code 1 --python scripts/controls/environment/snow_check.py -- <folder> [numbers]

Prints one line per check and stops at the first that fails; about a minute. `numbers` skips the pictures. Leave out
`--factory-startup` (references/scene/blender-api-traps.md, MCP). The hut is also the example of how the tools go together."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "blender"))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Vector  # noqa: E402

import core.archviz as archviz  # noqa: E402
from materials.shared.flat_color_materials import flat_color_material  # noqa: E402
from scene.environment.snow import edge_line, exposure, roof_cap, solid_edge, wind_drift  # noqa: E402

SNOWFALL_M = .30
WIND = wind_drift.Wind(toward_deg=200, strength=.6)     # from the right of the picture, slightly towards the camera
LEFT_M, RIGHT_M, FRONT_M, BACK_M = -2.5, 2.5, 0., 4.    # hut walls
EAVE_M, EAVE_Z_M, RAKE_M, SLOPE = .4, 2.5, .3, .7       # roof overhangs, eave height, rise per metre
ROOF_M = (LEFT_M - RAKE_M, FRONT_M - EAVE_M, RIGHT_M + RAKE_M, BACK_M + EAVE_M)
ROOF_PLANES = [(0, SLOPE, EAVE_Z_M - SLOPE * ROOF_M[1]), (0, -SLOPE, EAVE_Z_M + SLOPE * ROOF_M[3])]
PACKED = wind_drift.LooseSnow(depth_m=.12, repose_deg=50.)


def passed(label, value, ok):
    """Print one result and stop when it is wrong."""
    print(("ok    " if ok else "FAILED"), label, value, flush=True)
    assert ok, label


def link(obj):
    """Show an object in the scene."""
    bpy.context.scene.collection.objects.link(obj)
    return obj


def solid(name, points, faces):
    """Flat-shaded mesh object in the scene."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    return link(bpy.data.objects.new(name, mesh))


def box(name, low, high):
    """Box between two corners."""
    corners = [(x, y, z) for z in (low[2], high[2]) for y in (low[1], high[1]) for x in (low[0], high[0])]
    return solid(name, corners, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])


def ground_sheet(name, height_at):
    """The snow surface of the clearing."""
    x, y = np.meshgrid(np.arange(-7, 7, .035), np.arange(-7, 7, .035), indexing="ij")
    index = np.arange(x.size).reshape(x.shape)
    quads = np.stack([index[:-1, :-1], index[1:, :-1], index[1:, 1:], index[:-1, 1:]], -1).reshape(-1, 4)
    points = np.column_stack([x.ravel(), y.ravel(), height_at(x, y).ravel()])
    return link(solid_edge.smooth_object(name, points, quads))


def check_exposure():
    """An endless wall hides a known piece of the disc of fall directions, wherever the objects' own origins lie."""
    wall = box("endless-wall", (1, -500, 0), (1.2, 500, 3))
    directions = exposure.fall_directions(spread=.68)
    chord = (1 / 3) / .68
    known = 1 - (np.arccos(chord) - chord * np.sqrt(1 - chord ** 2)) / np.pi
    share = exposure.sky_share([(0, 0, 0)], directions, exposure.world_surface([wall]))[0]
    passed("sky share beside a wall, known %.3f" % known, round(share, 3), abs(share - known) < .01)
    leeward = exposure.sky_share([(0, 0, 0)], exposure.fall_directions(wind=(-.3, 0)), exposure.world_surface([wall]))[0]
    passed("less snow when it blows from behind the wall", round(leeward, 3), leeward < share - .1)
    porch = box("porch", (-50, -50, 0), (50, 50, .1))
    porch.location.z = 3
    bpy.context.view_layer.update()
    under = [(0, 0, 1)]
    passed("under a porch moved to its place", exposure.sky_share(under, directions, exposure.world_surface([porch]))[0],
           exposure.sky_share(under, directions, exposure.world_surface([porch]))[0] < .01)
    cards = exposure.world_surface([solid("cards", [(x, y, z) for z in (2, 3) for x, y in ((-50, -50), (50, -50), (50, 50), (-50, 50))],
                                          [(0, 1, 2, 3), (4, 5, 6, 7)])])
    share = exposure.sky_share(under, directions, foliage=cards, opaque_share=.4)[0]
    passed("through two layers of leaf cards, known 0.36", round(share, 3), abs(share - .36) < .02)
    depths = exposure.snow_depth_m(.3, np.array([1., .5, 1.]), np.array([1., 1., .3]))
    passed("depth on flat, half hidden, steep", depths.round(3).tolist(), np.allclose(depths, [.3, .15, 0]))
    for name in ("endless-wall", "porch", "cards"):
        bpy.data.objects.remove(bpy.data.objects[name])


def check_sliding():
    """A steep roof sheds the same snow whichever way the grid lies; without wind a flat field does not move."""
    moved = []
    for toward_deg in (0, 30, 45, 90):
        grid = wind_drift.DriftGrid(wind_drift.Wind(toward_deg, strength=0), (0, 0), 5.)
        bed_m = np.maximum(0, 3 - abs(grid.x)) * np.tan(np.deg2rad(44))
        change_m = grid.transport(bed_m, (abs(grid.x) > 3) | (abs(grid.y) > 2))
        moved.append(float(abs(change_m).sum() * grid.pitch_m ** 2 * 1000))
        assert np.isfinite(grid.read(change_m, grid.x, grid.y)).all()
    passed("litres shed by a 44 deg roof, grid at 0, 30, 45, 90 deg", np.round(moved, 1).tolist(), max(moved) < 1.25 * min(moved))
    passed("no wind, flat field: no change", 0, not grid.transport(0., np.zeros(grid.x.shape, bool)).any())


def hut_mask(grid):
    """Cells inside the hut's walls."""
    return (grid.x > LEFT_M) & (grid.x < RIGHT_M) & (grid.y > FRONT_M) & (grid.y < BACK_M)


def correlation_m(field, axis, pitch_m):
    """Distance over which a field stays alike along one axis."""
    field = np.moveaxis(field - field.mean(), axis, 0)
    for lag in range(1, len(field) // 2):
        if (field[:-lag] * field[lag:]).mean() < field.var() / np.e:
            return lag * pitch_m
    return len(field) // 2 * pitch_m


def check_ground_wind():
    """Snow is moved, not made; it lies in the lee; its marks run with the wind; some ground stays calm."""
    for toward_deg in (WIND.toward_deg, 75):
        grid = wind_drift.DriftGrid(wind_drift.Wind(toward_deg), (0, 0), 13., .05)
        walls = hut_mask(grid)
        raw_m = grid.transport(0., walls)
        passed("wind to %d deg: snow gained or lost, share of what moved" % toward_deg,
               float(raw_m.sum() / abs(raw_m).sum()), abs(raw_m.sum()) < 1e-6 * abs(raw_m).sum())
        lee = wind_drift.shift(walls, 12, 0) & ~walls
        passed("mean change in the lee, mm", round(float(1000 * raw_m[lee].mean()), 1), raw_m[lee].mean() > .005)
        drift_m = grid.broken_runs(raw_m, ~walls)
        far = np.s_[30:200, 30:-30]
        lengths_m = [correlation_m(drift_m[far], axis, grid.pitch_m) for axis in (0, 1)]
        passed("marks along and across the wind, m", np.round(lengths_m, 2).tolist(), lengths_m[0] > 1.5 * lengths_m[1])
        calm = float(np.mean(abs(drift_m[~walls]) < .003))
        passed("share of ground moved less than 3 mm", round(calm, 2), .3 < calm < .8)
        passed("nothing inside the walls", 0, not raw_m[walls].any() and not drift_m[walls].any())
    again_m = wind_drift.DriftGrid(wind_drift.Wind(75), (0, 0), 13., .05).transport(0., walls)
    passed("the same seed repeats", 0, np.array_equal(raw_m, again_m))


def check_trunk():
    """A trunk thinner than a hop still collects snow, thin snow is never dug through, and a far house changes nothing."""
    thin = wind_drift.LooseSnow(depth_m=.05)
    grid = wind_drift.DriftGrid(wind_drift.Wind(90), (0, 0), 6.)
    trunk = np.hypot(grid.x, grid.y) < .06
    raw_m = grid.transport(0., trunk, thin)
    drift_m = grid.broken_runs(raw_m, ~trunk, thin)
    passed("least snow left of 50 mm, raw and drawn, mm", [round(float(1000 * (field.min() + .05)), 1) for field in (raw_m, drift_m)],
           raw_m.min() > -.05 and drift_m.min() > -.05)
    front = (abs(grid.x) < .1) & (grid.y < -.06) & (grid.y > -.30)
    bare_m = grid.transport(0., np.zeros_like(trunk), thin)
    passed("snow the trunk gathers in front, mm", round(float(1000 * (raw_m - bare_m)[front].mean()), 1), (raw_m - bare_m)[front].mean() > .001)
    empty = np.zeros_like(trunk)
    house = (abs(grid.x - 4.5) < 1) & (abs(grid.y) < 1)
    near = np.hypot(grid.x, grid.y) < .8
    speeds = [float(grid.wind_speed(np.zeros_like(grid.x), mask, empty, 3.)[near].max()) for mask in (trunk, trunk | house)]
    passed("speed beside the trunk, alone and with a house 4 m away", np.round(speeds, 3).tolist(), abs(speeds[0] - speeds[1]) < .01)


def roof_drift(planes, outline_m, wind, seed_depth=PACKED):
    """Grid, change of depth and roof cells for the wind over a roof standing free in the air."""
    left, front, right, back = outline_m
    centre_m = ((left + right) / 2, (front + back) / 2)
    grid = wind_drift.DriftGrid(wind, centre_m, np.hypot(right - left, back - front) / 2 + 1.5)
    air = (grid.x < left) | (grid.x > right) | (grid.y < front) | (grid.y > back)
    bed_m = np.where(air, 0, roof_cap.deck_height(planes, grid.x, grid.y))
    return grid, grid.transport(bed_m, np.zeros_like(air), seed_depth, air=air), ~air


def check_roof_wind():
    """Across a ridge the wind strips the near slope, loads the far one and carries some snow off the roof."""
    results = []
    for slope in (0., .45, .9):
        planes = [(0, slope, 0), (0, -slope, 4.8 * slope)]
        grid, change_m, roof = roof_drift(planes, (-3, 0, 3, 4.8), wind_drift.Wind(90))
        near, far = (change_m[roof & side].mean() * 1000 for side in (grid.y < 2.2, (grid.y > 2.6) & (grid.y < 4.4)))
        results.append((round(float(near), 1), round(float(far), 1)))
        passed("slope %.2f: litres blown off" % slope, round(float(-change_m.sum() * grid.pitch_m ** 2 * 1000)), change_m.sum() < 0)
    passed("windward and lee slope, mm, flat to steep", results,
           all(near < far for near, far in results[1:]) and results[2][1] - results[2][0] > results[1][1] - results[1][0])


def check_edge_lines():
    """Together the measures tell an uneven crest from a ruled line, a wave and even noise; none does it alone."""
    along_m = np.arange(0, 6, .007)                         # one sample per picture pixel at the hut
    crests = [edge_line.crest_m(along_m, .06, downwind=-1, seed=seed) for seed in range(1, 8)]
    passed("tallest tooth of seven crests, mm", round(float(1000 * max(crest.max() for crest in crests)), 1),
           max(crest.max() for crest in crests) <= .06 + 1e-9)
    wave = .02 * np.sin(along_m * 25) / .007
    noise = .012 * np.random.default_rng(1).uniform(-1, 1, len(along_m)) / .007
    calm = [round(edge_line.calm_share(line), 2) for line in [crest / .007 for crest in crests] + [noise]]
    passed("calm share of seven crests, then of even noise", calm, all(.3 < share < .85 for share in calm[:-1]) and calm[-1] < .1)
    # A smooth wave looks calm in short windows; its relief gives it away, all in one band.
    leaning = [round(float(bands.max() / bands.min()), 1) for bands in map(edge_line.roughness_bands, (crests[0] / .007, wave))]
    passed("strongest band over weakest, crest and wave", leaning, leaning[0] < 3.5 and leaning[1] > 5)
    ruled = .3 * along_m / .007
    passed("straight run of a ruled line: all of it", edge_line.longest_straight_run(ruled), edge_line.longest_straight_run(ruled) == len(ruled))
    runs = [edge_line.longest_straight_run((crest + .05 * edge_line.wander(along_m, .9, seed + 50)) / .007)
            for seed, crest in enumerate(crests, 1)]
    passed("straight runs of the crests on a wandering drift, px of 7 mm", runs, np.median(runs) < 65)


def check_closed(obj):
    """Every edge has two faces and the volume is positive."""
    mesh = obj.data
    edges = np.zeros(len(mesh.loops), int)
    mesh.loops.foreach_get("edge_index", edges)
    points = np.zeros(3 * len(mesh.vertices))
    mesh.vertices.foreach_get("co", points)
    points = points.reshape(-1, 3)
    mesh.calc_loop_triangles()
    faces = np.zeros(3 * len(mesh.loop_triangles), int)
    mesh.loop_triangles.foreach_get("vertices", faces)
    a, b, c = (points[faces.reshape(-1, 3)] - points.mean(0)).transpose(1, 0, 2)
    volume_m3 = float(np.sum(a * np.cross(b, c)) / 6)
    passed("%s: closed and facing out, litres" % obj.name, round(volume_m3 * 1000, 1),
           (np.bincount(edges, minlength=len(mesh.edges)) == 2).all() and volume_m3 > 0)


def check_lip_joins():
    """The lip has the roof snow's height where the roof snow begins, for thin, deep and uneven snow."""
    worst_mm = []
    for depth_m, slope, seed in ((.06, .7, 1), (.20, .97, 2), (.35, 0., 4), (.45, 0., 1), (lambda along: .16 + .05 * np.sin(2 * along), .7, 3)):
        lip, join_m = solid_edge.eave_lip("probe", (0, 0, 0), (1.2, 0, 0), (0, -1), depth_m, slope, seed=seed)
        surface = exposure.world_surface([link(lip)])
        along_m = np.linspace(.03, 1.17, 39)
        wanted_m = join_m * slope + (depth_m(along_m) if callable(depth_m) else depth_m)
        hits = [surface.ray_cast((x, join_m, 3), (0, 0, -1))[0] for x in along_m]
        assert all(hits), "the lip ends before its join"
        worst_mm.append(round(float(1000 * abs(np.array([hit.z for hit in hits]) - wanted_m).max()), 1))
        bpy.data.objects.remove(lip)
    passed("largest step at the join, mm (tuck 10)", worst_mm, max(worst_mm) < 6)


def check_hipped_roof():
    """Four slopes make one closed body whose hips and peak lie lower than sharp ones, and nowhere below the roof."""
    planes = [(.8, 0, 0), (-.8, 0, 4.8), (0, .8, 0), (0, -.8, 4.)]
    cap = link(roof_cap.roof_cap("hipped-cap", planes, (0, 0, 6, 5), lambda x, y: np.full_like(x, .2)))
    check_closed(cap)
    x, y = np.array([3., 1.5, 3.]), np.array([2.5, 1.5, 1.])       # ridge, hip, middle of a slope
    lower_m = roof_cap.deck_height(planes, x, y) + .2 - roof_cap.snow_top(planes, x, y, .2)
    passed("rounded off at ridge, hip and open slope, mm", np.round(1000 * lower_m).tolist(), min(lower_m[:2]) > .05 and lower_m[2] < 1e-9)
    bpy.data.objects.remove(cap)


def hut():
    """Walls and a gable roof on the ground."""
    walls = box("hut-walls", (LEFT_M, FRONT_M, -.3), (RIGHT_M, BACK_M, EAVE_Z_M + .15))
    left, front, right, back = ROOF_M
    ridge = (front + back) / 2, EAVE_Z_M + SLOPE * (back - front) / 2
    section = [(front, EAVE_Z_M), ridge, (back, EAVE_Z_M)]
    points = [(x, y, z + drop) for drop in (0, -.12) for x in (left, right) for y, z in section]
    roof = solid("hut-roof", points, [(0, 3, 4, 1), (1, 4, 5, 2), (6, 7, 10, 9), (7, 8, 11, 10), (0, 6, 9, 3), (2, 5, 11, 8),
                                      (0, 1, 7, 6), (1, 2, 8, 7), (3, 9, 10, 4), (4, 10, 11, 5)])
    return walls, roof


def roof_snow(roof):
    """Cap and two eave lips: snowfall by sky share, loaded and stripped by the wind."""
    grid, change_m, _ = roof_drift(ROOF_PLANES, ROOF_M, WIND)
    share = exposure.sky_share([(0, y, z + .01) for y, z in ((1., EAVE_Z_M + SLOPE * 1.4),)],
                               exposure.fall_directions(count=96), exposure.world_surface([roof]))[0]
    even_m = float(exposure.snow_depth_m(SNOWFALL_M, share, 1 / np.hypot(1, SLOPE)))

    def depth_at(x, y):
        inside = [np.clip(value, low + .15, high - .15) for value, low, high in ((x, ROOF_M[0], ROOF_M[2]), (y, ROOF_M[1], ROOF_M[3]))]
        return np.maximum(even_m + grid.read(change_m, *inside), .03)
    left, front, right, back = ROOF_M
    lips = []
    for name, y, inwards in (("front-eave-lip", front, 1), ("back-eave-lip", back, -1)):
        def join_depth(along, y=y, inwards=inwards):
            return depth_at(left + along, np.full_like(along, y + .35 * inwards))
        lip, join_m = solid_edge.eave_lip(name, (left, y, EAVE_Z_M), (right, y, EAVE_Z_M), (0, -inwards), join_depth, SLOPE,
                                          inside_m=.45, seed=5 + inwards)
        lips.append(link(lip))
    cap = link(roof_cap.roof_cap("roof-cap", ROOF_PLANES, (left, front + join_m, right, back - join_m), depth_at, "front back"))
    return cap, lips


def ground_snow():
    """Ground shaped by the wind, and the bank against the front wall growing out of it."""
    grid = wind_drift.DriftGrid(WIND, (0, 0), 13., .05)
    walls = hut_mask(grid)
    drift_m = grid.under_walls(grid.broken_runs(grid.transport(0., walls), ~walls), ~walls)

    def height_at(x, y):
        return grid.read(drift_m, x, y) + .06 * np.exp(-((x - .9) / 1.4) ** 2 - (np.minimum(y, 0) / .6) ** 2)
    ground = ground_sheet("wind-ground", height_at)
    bank = link(solid_edge.wall_bank("wall-bank", (LEFT_M, FRONT_M, 0), (RIGHT_M, FRONT_M, 0), (0, -1),
                                     lambda along: edge_line.crest_m(along, .06, downwind=-1),
                                     lambda along, out: height_at(LEFT_M + along, FRONT_M - out)))
    return ground, bank


def studio():
    """Overcast sky and the camera."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    archviz.use_gpu()
    scene.cycles.samples, scene.cycles.use_denoising = 48, True
    scene.render.resolution_x, scene.render.resolution_y = 1000, 720
    scene.view_settings.view_transform = "Standard"
    scene.world = bpy.data.worlds.new("overcast")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.60, .72, .86, 1)
    side = bpy.data.objects.new("brighter-sky-side", bpy.data.lights.new("brighter-sky-side", "SUN"))
    side.data.energy, side.data.angle, side.rotation_euler = .35, 1.2, (.9, .5, 0)
    camera = bpy.data.objects.new("hut-camera", bpy.data.cameras.new("hut-camera"))
    camera.location = 4.6, -7.4, 1.6
    camera.rotation_euler = (Vector((.1, 0, 1.55)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = 30
    link(side)
    scene.camera = link(camera)
    bpy.context.view_layer.update()


def picture(folder, name, seed=0):
    """Render, keep the file, return its pixels with row 0 at the bottom."""
    scene = bpy.context.scene
    scene.cycles.seed = seed
    scene.render.filepath = os.path.join(folder, name + ".png")
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(scene.render.filepath, check_existing=False)
    pixels = np.array(image.pixels[:]).reshape(image.size[1], image.size[0], 4)[..., :3]
    bpy.data.images.remove(image)
    return pixels


def pixels_of(points, shape):
    """Mask of the frame: every pixel within 4 px of one of the given world points."""
    scene = bpy.context.scene
    mask = np.zeros(shape[:2], bool)
    for point in points:
        x, y, distance = world_to_camera_view(scene, scene.camera, Vector(point))
        if distance > 0 and 0 <= x < 1 and 0 <= y < 1:
            row, column = int(y * shape[0]), int(x * shape[1])
            mask[max(row - 4, 0):row + 5, max(column - 4, 0):column + 5] = True
    return mask


def check_pictures(folder, features, flat_ground):
    """Each feature shows where it lies, clearly above the noise, and only because it is there."""
    studio()
    whole, repeat = picture(folder, "snow-on"), picture(folder, "snow-on-repeat", seed=1)
    for name, objects, points in features:
        place = pixels_of(points, whole.shape)
        noise = float(np.percentile(abs(whole - repeat)[place].max(-1), 99))
        for obj in objects:
            obj.hide_render = True
        flat_ground.hide_render = name != "ground-relief"
        without = picture(folder, "without-" + name)
        for obj in objects:
            obj.hide_render = False
        flat_ground.hide_render = True
        shown = float(np.mean(abs(whole - without)[place].max(-1) > 2 * noise))
        control = float(np.mean(abs(whole - repeat)[place].max(-1) > 2 * noise))
        passed("%s: share of its place above twice the noise (%.3f), and the repeat" % (name, noise), [round(shown, 2), round(control, 3)],
               shown > .1 and shown > 20 * control)


def main():
    """Run the checks in order."""
    arguments = sys.argv[sys.argv.index("--") + 1:]
    folder = os.path.abspath(arguments[0])
    os.makedirs(folder, exist_ok=True)
    bpy.ops.wm.read_homefile(use_empty=True)
    check_exposure()
    check_sliding()
    check_ground_wind()
    check_trunk()
    check_roof_wind()
    check_edge_lines()
    check_lip_joins()
    check_hipped_roof()
    walls, roof = hut()
    cap, lips = roof_snow(roof)
    ground, bank = ground_snow()
    for obj in [cap, bank] + lips:
        check_closed(obj)
    if "numbers" not in arguments:
        flat_ground = ground_sheet("flat-ground", lambda x, y: 0 * x)
        flat_ground.hide_render = True
        timber, white = flat_color_material("timber", (.09, .07, .055), .8), flat_color_material("snow", (.93, .95, .97), 1.)
        for obj in (walls, roof):
            obj.data.materials.append(timber)
        for obj in [cap, ground, bank, flat_ground] + lips:
            obj.data.materials.append(white)
        sample = {obj.name: [vertex.co for vertex in list(obj.data.vertices)[::7]] for obj in (cap, bank, lips[0])}
        near_ground = [(x, y, 0) for x in np.arange(-3, 3, .05) for y in np.arange(-3.5, -.8, .05)]
        check_pictures(folder, [("roof-cap", [cap], sample["roof-cap"]), ("eave-lip", lips, sample["front-eave-lip"]),
                                ("wall-bank", [bank], sample["wall-bank"]), ("ground-relief", [ground], near_ground)], flat_ground)
    print("snow_check passed")


main()
