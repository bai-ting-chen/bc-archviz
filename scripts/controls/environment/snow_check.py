"""Control of the snow tools: numbers against known answers, then a plain hut on which each snow feature is taken away.

    blender -b --python-exit-code 1 --python scripts/controls/environment/snow_check.py -- <folder> [tools] [roofs] [hut]

Prints one line per check and stops at the first that fails. Three parts, a minute and a half side by side: `tools` each tool on its own,
`roofs` the bodies put together, `hut` the pictures. Leave out `--factory-startup`
(references/scene/blender-api-traps.md, MCP). The hut is also the example of how the tools go together."""
import os
import sys
from dataclasses import replace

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
HIPPED_M = (0, 0, 6, 5)


def hipped_planes(front_slope, side_slope):
    """Front, right, back and left slope of a roof over HIPPED_M; a flat roof is one plane."""
    if not front_slope and not side_slope:
        return [(0, 0, 0)]
    return [(0, front_slope, 0), (-side_slope, 0, 6 * side_slope), (0, -front_slope, 5 * front_slope), (side_slope, 0, 0)]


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
    many = exposure.world_surface([solid("layers", [(x, y, 2 + .01 * z) for z in range(30) for x, y in ((-50, -50), (50, -50), (50, 50), (-50, 50))],
                                          [(4 * z, 4 * z + 1, 4 * z + 2, 4 * z + 3) for z in range(30)])])
    share = exposure.sky_share(under, directions[:20], foliage=many, opaque_share=.05)[0]
    passed("through thirty thin layers, known %.3f" % .95 ** 30, round(share, 3), abs(share - .95 ** 30) < .01)
    depths = exposure.snow_depth_m(.3, np.array([1., .5, 1.]), np.array([1., 1., .3]))
    passed("depth on flat, half hidden, steep", depths.round(3).tolist(), np.allclose(depths, [.3, .15, 0]))
    for name in ("endless-wall", "porch", "cards", "layers"):
        bpy.data.objects.remove(bpy.data.objects[name])


def check_sliding():
    """A steep roof sheds the same snow whichever way the grid lies; without wind a flat field does not move."""
    moved = []
    for toward_deg in (0, 30, 45, 90):
        grid = wind_drift.DriftGrid(wind_drift.Wind(toward_deg, strength=0), (0, 0), 5.)
        bed_m = np.maximum(0, 3 - abs(grid.x)) * np.tan(np.deg2rad(44))
        change_m = grid.transport(bed_m, (abs(grid.x) > 3) | (abs(grid.y) > 2))
        moved.append(float(np.maximum(change_m, 0).sum() * grid.pitch_m ** 2 * 1000))
        assert np.isfinite(grid.read(change_m, grid.x, grid.y)).all()
    passed("litres that slide on a 44 deg roof with a closed edge, grid at 0, 30, 45, 90 deg", np.round(moved, 1).tolist(), max(moved) < 1.25 * min(moved))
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
        grid = wind_drift.DriftGrid.over(wind_drift.Wind(toward_deg), -7, -7, 7, 7, pitch_m=.05)
        assert np.isfinite(grid.read(grid.x, np.array([-7., 7, 7, -7]), np.array([-7., -7, 7, 7]))).all()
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
    again_m = wind_drift.DriftGrid.over(wind_drift.Wind(75), -7, -7, 7, 7, pitch_m=.05).transport(0., walls)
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


def roof_drift(planes, outline_m, wind, snow=PACKED, lying_at=None):
    """Grid, change of depth and roof cells for the wind over a roof standing free in the air.

    `lying_at(x, y)` is the depth before the wind: at most three fifths of it can move."""
    left, front, right, back = outline_m
    grid = wind_drift.DriftGrid.over(wind, left, front, right, back, margin_m=1.5)
    air = (grid.x < left) | (grid.x > right) | (grid.y < front) | (grid.y > back)
    if lying_at:
        lying_m = lying_at(np.clip(grid.x, left, right), np.clip(grid.y, front, back))
        snow = replace(snow, depth_m=np.minimum(snow.depth_m, .6 * lying_m))
    bed_m = np.where(air, 0, roof_cap.deck_height(planes, grid.x, grid.y))
    return grid, grid.transport(bed_m, np.zeros_like(air), snow, air=air), ~air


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
        lip, join_m = solid_edge.eave_lip("probe", (0, 0, 0), (2, 0, 0), (0, -1), depth_m, slope, seed=seed)
        surface = exposure.world_surface([link(lip)])
        along_m = np.linspace(.43, 1.57, 39)                # between the ends, which thin out
        wanted_m = join_m * slope + (depth_m(along_m) if callable(depth_m) else depth_m)
        hits = [surface.ray_cast((x, join_m, 3), (0, 0, -1))[0] for x in along_m]
        assert all(hits), "the lip ends before its join"
        worst_mm.append(round(float(1000 * abs(np.array([hit.z for hit in hits]) - wanted_m).max()), 1))
        bpy.data.objects.remove(lip)
    passed("largest step at the join, mm (tuck 10)", worst_mm, max(worst_mm) < 6)


def solid_stretches(surface, x, y):
    """(low, high) stretches of one closed body above a plan position.

    A ray that runs exactly along an edge or a vertical side finds an odd number of faces: it is moved by a tenth of a millimetre."""
    for attempt in range(6):
        heights, z = [], 20.
        while (hit := surface.ray_cast((x + attempt * 1.3e-4, y + attempt * 1.7e-4, z), (0, 0, -1)))[0] is not None:
            heights.append((hit[0].z, hit[1].z > 0))
            z = hit[0].z - 1e-5
        if [up for _, up in heights] == [True, False] * (len(heights) // 2):
            return [(low[0], high[0]) for high, low in zip(heights[::2], heights[1::2])]
    raise AssertionError("a body is open at %.3f, %.3f" % (x, y))


def layers_over(surfaces, x, y):
    """Stretches of all bodies together, merged from the bottom up."""
    merged = []
    for low, high in sorted(stretch for surface in surfaces for stretch in solid_stretches(surface, x, y)):
        if merged and low <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], high)
        else:
            merged.append([low, high])
    return merged


def ridge_points(planes, eaves_m):
    """Plan positions exactly on the lines where two slopes meet, up to 1 cm from the eaves."""
    left, front, right, back = eaves_m
    points = []
    for index, (a, b, c) in enumerate(planes):
        for a2, b2, c2 in planes[:index]:
            turn = np.array([a - a2, b - b2])
            foot = turn * (c2 - c) / (turn @ turn)
            line = foot + np.arange(-12, 12, .0137)[:, None] * np.array([-turn[1], turn[0]]) / np.linalg.norm(turn)
            x, y = line.T
            lowest = np.isclose(a * x + b * y + c, roof_cap.deck_height(planes, x, y))
            inside = (x > left + .01) & (x < right - .01) & (y > front + .01) & (y < back - .01)
            points.append(line[lowest & inside])
    return np.vstack(points) if points else np.zeros((0, 2))


def check_assembled(label, bodies, planes, eaves_m, join_m, sides, depth_at=lambda x, y: 0.):
    """Seen from above the bodies make one layer: it lies on the roof, has no gap in it and no step across a join.

    Steps are measured on the difference from the snow asked for, `depth_at`, along every eave in `sides`."""
    surfaces = [exposure.world_surface([body]) for body in bodies]
    left, front, right, back = eaves_m
    spread = [(x, y) for x in np.linspace(left + .013, right - .011, 61) for y in np.linspace(front + .012, back - .013, 53)]
    corner = [(left + x, front + y) for x in np.arange(.02, .9, .02) for y in np.arange(.02, .9, .02)]
    gap_mm = sunk_mm = 0.
    for x, y in spread + corner + ridge_points(planes, eaves_m).tolist():
        layers = layers_over(surfaces, x, y)
        assert layers, "%s: bare roof at %.2f, %.2f" % (label, x, y)
        deck = float(roof_cap.deck_height(planes, x, y))
        sunk_mm = max(sunk_mm, 1000 * (deck - layers[-1][1]))
        gap_mm = max([gap_mm, 1000 * (layers[0][0] - deck)] + [1000 * (upper[0] - lower[1]) for lower, upper in zip(layers, layers[1:])])
    step_mm = rise_mm = 0.
    inwards = np.arange(join_m - .06, join_m + .14, .002)
    for side in sides:
        across = side in ("left", "right")
        low, high = (front, back) if across else (left, right)
        for along in np.concatenate([[low + .01, low + .06], np.arange(low + .1, high - .05, .1), [high - .06, high - .01]]):
            line = {"left": left + inwards, "right": right - inwards, "front": front + inwards, "back": back - inwards}[side]
            points = [(value, along) if across else (along, value) for value in line]
            differences = np.array([layers_over(surfaces, x, y)[-1][1] - float(roof_cap.snow_top(planes, x, y, depth_at(x, y))) for x, y in points])
            step_mm = max(step_mm, 1000 * float(abs(np.diff(differences)).max()))
            if low + .5 < along < high - .5:            # clear of round ends and corners: no slab rises behind the lip
                rise_mm = max(rise_mm, 1000 * float(abs(differences[10:] - differences[:-10]).max()))
    passed("%s: gap under or in the snow, roof through the snow, step in 2 mm and rise in 20 mm at the join, mm" % label,
           [round(float(value), 1) for value in (gap_mm, sunk_mm, step_mm, rise_mm)],
           gap_mm < 20 and sunk_mm < .5 and step_mm < 12 and rise_mm < 15)


def check_roof_caps():
    """Thin snow hides every ridge and hip, right up to the rakes; a flat roof and bare strips stay as asked."""
    least_mm = []
    for planes, eaves_m in (([(0, .8, 0), (0, -.8, 3.84)], (0, 0, 6, 4.8)), ([(0, .8, 0), (0, -.8, 3.864)], (0, 0, 6, 4.83)),
                            (hipped_planes(.8, .8), HIPPED_M), (hipped_planes(.5, 1.), HIPPED_M)):
        for depth_m in (.05, .012):
            cap = link(roof_cap.roof_cap("thin-cap", planes, eaves_m, lambda x, y: depth_m))
            surface = exposure.world_surface([cap])
            tops = [surface.ray_cast((x, y, 9), (0, 0, -1))[0].z - roof_cap.deck_height(planes, x, y) for x, y in ridge_points(planes, eaves_m)]
            least_mm.append(round(float(1000 * min(tops)), 1))
            bpy.data.objects.remove(cap)
    passed("least snow on ridges and hips of four roofs at 50 and 12 mm, mm", least_mm, min(least_mm) > 0)
    x = np.array([1., 2.])
    flat = [float((roof_cap.snow_top(planes, x, x, depth) - roof_cap.deck_height(planes, x, x)).min())
            for planes in ([(0, 0, 3)], [(0, 0, 3), (0, 0, 3)]) for depth in (.05, .2)]
    passed("flat roof as one plane and as two", flat, np.allclose(flat, [.05, .2, .05, .2]))
    cleared = link(roof_cap.roof_cap("cleared-cap", [(0, 0, 0)], (0, 0, 4, 4), lambda x, y: np.where(abs(x - 2) < .5, 0, .2)))
    check_closed(cleared)
    passed("nothing on the cleared strip", 0, not layers_over([exposure.world_surface([cleared])], 2.01, 2.01))
    bpy.data.objects.remove(cleared)
    passed("no snow, no cap", 0, roof_cap.roof_cap("no-cap", [(0, 0, 0)], (0, 0, 4, 4), lambda x, y: 0 * x) is None)


def check_hipped_roof(front_slope=.8, side_slope=.8, wind=None):
    """Four lips and a cap on a hipped or flat roof, even or shaped by the wind: one layer round every corner."""
    corners, planes = [(0, 0, 0), (6, 0, 0), (6, 5, 0), (0, 5, 0)], hipped_planes(front_slope, side_slope)
    if wind:
        grid, change_m, _ = roof_drift(planes, HIPPED_M, wind, lying_at=lambda x, y: np.full(np.shape(x), .2))

    def depth_at(x, y):
        # Read a little inside the roof, the same place for both eaves of a corner.
        return .2 + grid.read(change_m, np.clip(x, .35, 5.65), np.clip(y, .35, 4.65)) if wind else np.full(np.shape(x), .16)
    bodies, short_mm = [], 0.
    for side, outward in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
        own, next_slope = (front_slope, side_slope) if side % 2 == 0 else (side_slope, front_slope)
        start, end = np.array(corners[side][:2], float), np.array(corners[(side + 1) % 4][:2], float)
        run = (end - start) / np.linalg.norm(end - start)

        def join_depth(along, start=start, run=run, outward=outward):
            return depth_at(*(start[axis] + run[axis] * along - .35 * outward[axis] for axis in (0, 1)))
        lip, join_m = solid_edge.eave_lip("hip-lip-%d" % side, corners[side], corners[(side + 1) % 4], outward, join_depth, own,
                                          ends=(next_slope, next_slope), inside_m=.45, seed=side)
        bodies.append(link(lip))
        surface = exposure.world_surface([lip])
        for along in np.arange(.9, np.linalg.norm(end - start) - .9, .05):
            x, y = start + run * along - join_m * np.array(outward)
            wanted = float(roof_cap.snow_top(planes, x, y, float(join_depth(np.array(along)))))
            short_mm = max(short_mm, 1000 * abs(surface.ray_cast((x, y, 9), (0, 0, -1))[0].z - wanted))
    passed("lips against the roof snow they should meet, largest difference, mm", round(float(short_mm), 1), short_mm < 1000 * roof_cap.TUCK_M)
    bodies.append(link(roof_cap.roof_cap("hipped-cap", planes, HIPPED_M, depth_at, "left front right back", join_m)))
    for body in bodies:
        check_closed(body)
    check_assembled("roof with slopes %.1f and %.1f, %s" % (front_slope, side_slope, "wind" if wind else "calm"), bodies, planes, HIPPED_M, join_m,
                    ("front", "right", "back", "left"), depth_at)
    return bodies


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


def roof_snow(blocking, snowfall_m=SNOWFALL_M, bare_at=lambda x, y: np.zeros(np.shape(x), bool)):
    """Cap and two eave lips: snowfall by sky share at every point, loaded and stripped by the wind.

    `bare_at(x, y)` marks places kept clear for a reason, such as a warm flue: no snow blows in there either."""
    left, front, right, back = ROOF_M
    blockers = exposure.world_surface(blocking)
    columns, rows = np.linspace(left, right, 13), np.linspace(front, back, 17)
    x, y = np.meshgrid(columns, rows, indexing="ij")
    points = np.column_stack([x.ravel(), y.ravel(), roof_cap.deck_height(ROOF_PLANES, x, y).ravel() + .01])
    share = exposure.sky_share(points, exposure.fall_directions(count=96), blockers)
    lying_m = exposure.snow_depth_m(snowfall_m, share, 1 / np.hypot(1, SLOPE)).reshape(x.shape)

    def lying_at(x, y):
        i, j = (np.clip((value - line[0]) / (line[1] - line[0]), 0, len(line) - 1.0001) for value, line in ((x, columns), (y, rows)))
        a, b = i.astype(int), j.astype(int)
        u, v = i - a, j - b
        return ((1 - u) * ((1 - v) * lying_m[a, b] + v * lying_m[a, b + 1]) + u * ((1 - v) * lying_m[a + 1, b] + v * lying_m[a + 1, b + 1]))
    grid, change_m, _ = roof_drift(ROOF_PLANES, ROOF_M, WIND, lying_at=lambda x, y: np.where(bare_at(x, y), 0, lying_at(x, y)))

    def depth_at(x, y):
        # The grid is cut off sharply at the roof's edge: read the wind's change a little inside it.
        inside = [np.clip(value, low + .15, high - .15) for value, low, high in ((x, left, right), (y, front, back))]
        return np.where(bare_at(x, y), 0, np.maximum(lying_at(x, y) + grid.read(change_m, *inside), 0))
    lips, sides, join_m = [], [], 0.
    for side, y, inwards in (("front", front, 1), ("back", back, -1)):
        start_x, turn = (left, 1) if inwards > 0 else (right, -1)

        def join_depth(along, y=y, inwards=inwards, start_x=start_x, turn=turn):
            return depth_at(start_x + turn * along, np.full_like(along, y + .35 * inwards))
        if join_depth(np.linspace(0, right - left, 60)).min() > .05:      # thinner snow does not curl over an eave
            lip, join_m = solid_edge.eave_lip(side + "-eave-lip", (start_x, y, EAVE_Z_M), (left + right - start_x, y, EAVE_Z_M),
                                              (0, -inwards), join_depth, SLOPE, inside_m=.45, seed=5 + inwards)
            lips.append(link(lip))
            sides.append(side)
    cap = roof_cap.roof_cap("roof-cap", ROOF_PLANES, ROOF_M, depth_at, " ".join(sides), join_m)
    return cap and link(cap), lips, join_m


def check_chimney(roof):
    """A chimney with a melted opening round it: the opening stays bare in the wind and both eaves keep their lips."""
    chimney = box("chimney", (.6, .8, 2), (1., 1.2, 5.5))
    cap, lips, _ = roof_snow([roof, chimney], bare_at=lambda x, y: np.hypot(x - .8, y - 1.) < .45)
    surface = [exposure.world_surface([cap])]
    in_opening = [bool(layers_over(surface, .8 + .36 * np.cos(turn), 1 + .36 * np.sin(turn))) for turn in np.arange(0, 6.2, .4)]
    passed("lips with a chimney, snow in its opening", [len(lips), sum(in_opening)], len(lips) == 2 and not any(in_opening))
    for obj in [chimney, cap] + lips:
        bpy.data.objects.remove(obj)


def check_light_snow(roof):
    """Less snowfall means less snow on the roof, down to none."""
    medians_mm = []
    for snowfall_m in (0., .02, .06):
        cap, lips, _ = roof_snow([roof], snowfall_m)
        assert not lips
        depths = [0.]
        if cap:
            surface = exposure.world_surface([cap])
            depths = [surface.ray_cast((x, 1., 9), (0, 0, -1))[0] for x in np.linspace(-2, 2, 21)]
            depths = [hit.z - roof_cap.deck_height(ROOF_PLANES, 0, 1.) if hit else 0 for hit in depths]
            bpy.data.objects.remove(cap)
        medians_mm.append(round(float(1000 * np.median(depths)), 1))
    passed("roof snow after 0, 20 and 60 mm, wind included, mm", medians_mm, medians_mm[0] == 0 and 5 < medians_mm[1] < 20 and medians_mm[2] > 2 * medians_mm[1])


def ground_snow():
    """Ground shaped by the wind, and the bank against the front wall growing out of it."""
    grid = wind_drift.DriftGrid.over(WIND, -7, -7, 7, 7, pitch_m=.05)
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


def check_tools():
    """Each tool on its own, against known answers."""
    check_exposure()
    check_sliding()
    check_ground_wind()
    check_trunk()
    check_roof_wind()
    check_edge_lines()
    check_lip_joins()


def check_roofs():
    """Bodies put together on hipped, flat and gable roofs."""
    check_roof_caps()
    strong = replace(WIND, strength=.8)
    for case in ((.8, .8), (.5, 1.), (0., 0.), (.5, 1., strong), (0., 0., strong)):
        for body in check_hipped_roof(*case):
            bpy.data.objects.remove(body)
    walls, roof = hut()
    check_light_snow(roof)
    check_chimney(roof)
    cap, lips, join_m = roof_snow([roof])
    for body in [cap] + lips:
        check_closed(body)
    check_assembled("gable hut", [cap] + lips, ROOF_PLANES, ROOF_M, join_m, ("front", "back"))


def check_hut(folder):
    """The whole hut in snow, and each feature taken away in turn."""
    walls, roof = hut()
    cap, lips, _ = roof_snow([roof])
    ground, bank = ground_snow()
    check_closed(bank)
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


def main():
    """Run the parts named after the folder, or all of them."""
    arguments = sys.argv[sys.argv.index("--") + 1:]
    folder = os.path.abspath(arguments[0])
    os.makedirs(folder, exist_ok=True)
    parts = {"tools": check_tools, "roofs": check_roofs, "hut": lambda: check_hut(folder)}
    for name in arguments[1:] or parts:
        bpy.ops.wm.read_homefile(use_empty=True)
        parts[name]()
        print("snow_check passed:", name)


main()
