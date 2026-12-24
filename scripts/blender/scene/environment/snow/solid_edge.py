"""Solid snow edges on a volume grid, so they can sag, overhang and crumble: a bank at a wall and a lip at an eave.

Both run along a straight line and return one closed mesh in world metres, linked to no collection yet.
Inside a field is negative."""
import bpy
import numpy as np
import openvdb

from scene.environment.snow.edge_line import wander

BAND_M = .02        # width of the distance band kept around the surface
ROUNDED_M = .4      # farthest that the rounding of a ridge or hip reaches, in plan
INSIDE_JOIN_M = .10 # how far a lip runs on under the roof snow, thinning out to nothing
NEARLY_FLAT = .35   # turn between two slopes from which the slope itself keeps the two eaves of a corner apart
PAST_HIP_M = .10    # how far a lip runs past a hip corner, in height difference, so nothing opens between lip and roof snow
TOP_SCALE = .7      # makes the height above a sloping top roughly a distance


def rounded_max(a, b, radius_m):
    """Intersection of two distance fields with a rounded edge."""
    return np.maximum(a, b) + np.maximum(radius_m - abs(a - b), 0) ** 2 / (4 * radius_m)


def ridge_radius(depth_m, radius_m, gradient, other_gradient):
    """Rounding where two roof slopes meet, in metres of height difference.

    It takes at most half the snow away and reaches at most ROUNDED_M to each side, so slopes that hardly differ stay as they are."""
    turn = np.hypot(*np.subtract(gradient, other_gradient))
    return np.maximum(np.minimum(np.minimum(radius_m, 2 * np.asarray(depth_m, float)), ROUNDED_M * turn), 1e-9)


def free_end(inset_m, depth_m):
    """0..1 profile of snow thinning out round towards a free side, over nine tenths of its depth."""
    share = np.clip(inset_m / np.maximum(.9 * depth_m, 1e-9), 0, 1)
    return np.sqrt(1 - (1 - share) ** 2)


def grain(u, v, scale_m, seed):
    """Smooth value noise in -1..1 on a plane."""
    knots = np.random.default_rng(seed).uniform(-1, 1, (256, 256))
    i, j = np.floor(u / scale_m).astype(int), np.floor(v / scale_m).astype(int)
    s, t = u / scale_m - i, v / scale_m - j
    s, t = s * s * (3 - 2 * s), t * t * (3 - 2 * t)
    row = [(1 - s) * knots[i % 256, k % 256] + s * knots[(i + 1) % 256, k % 256] for k in (j, j + 1)]
    return (1 - t) * row[0] + t * row[1]


def crumble(field, along, out, up, seed, strength):
    """Roughen a distance field by a few millimetres at three sizes, on oblique planes so no direction shows.

    `strength` holds one factor per position in `out`, so the grain can fade into smooth snow."""
    near = np.nonzero(abs(field) < .013)
    a, o, u = (axis[index] for axis, index in zip((along, out, up), near))
    rough = .004 * grain(a + .35 * o, u - .46 * o, .033, seed)
    rough += .003 * grain(o - .72 * a, u + .48 * a, .015, seed + 1)
    rough += .002 * grain(a + .7 * u, o - .81 * u, .007, seed + 2)
    field[near] += strength[near[1]] * rough


def closed_mesh(name, field, axes, place):
    """Mesh the zero surface, keep its largest piece, move it with `place(along, out, up)`, and face it outwards.

    The three axes need one common pitch: the volume grid is cubic."""
    pitch_m = axes[0][1] - axes[0][0]
    assert all(np.isclose(axis[1] - axis[0], pitch_m) for axis in axes), "axes with different pitch"
    for axis in range(3):
        np.moveaxis(field, axis, 0)[[0, -1]] = BAND_M           # nothing may touch the edge of the grid
    grid = openvdb.FloatGrid(BAND_M)
    grid.copyFromArray(np.clip(field, -BAND_M, BAND_M).astype(np.float32))
    points, triangles, quads = grid.convertToPolygons(adaptivity=.05)
    faces = np.vstack([triangles, _halves(points, quads)]).astype(int)
    points, faces = _largest_piece(points, faces)
    points = np.column_stack(place(*(points * pitch_m + [axis[0] for axis in axes]).T))
    a, b, c = (points[faces] - points.mean(0)).transpose(1, 0, 2)       # centred: large offsets cost digits
    if np.sum(a * np.cross(b, c)) < 0:
        faces = faces[:, ::-1]
    return smooth_object(name, points, faces)


def _halves(points, quads):
    """Two triangles per quad, cut along the diagonal that folds neither over: merged cells can have an inward corner."""
    def agreement(first, second):
        normals = [np.cross(points[half[:, 1]] - points[half[:, 0]], points[half[:, 2]] - points[half[:, 0]]) for half in (first, second)]
        return np.sum(normals[0] * normals[1], axis=1)
    one, other = (quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]), (quads[:, [0, 1, 3]], quads[:, [1, 2, 3]])
    better = (agreement(*one) >= agreement(*other))[:, None]
    return np.vstack([np.where(better, half, alternative) for half, alternative in zip(one, other)])


def smooth_object(name, points, faces):
    """Smooth-shaded mesh object from arrays of points and faces."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points.tolist(), [], faces.tolist())
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    return bpy.data.objects.new(name, mesh)


def _largest_piece(points, faces):
    labels = np.arange(len(points))
    while True:
        lowest = labels[faces].min(1)
        before = labels.copy()
        for corner in faces.T:
            np.minimum.at(labels, corner, lowest)
        labels = labels[labels]
        if (labels == before).all():
            break
    keep = labels == np.bincount(labels).argmax()
    return points[keep], (keep.cumsum() - 1)[faces[keep[faces[:, 0]]]]


def _frame(start_m, end_m, outward):
    """Length of the run and the function from (along, out, up) to world x, y, z."""
    start_m, end_m = np.asarray(start_m, float), np.asarray(end_m, float)
    length_m = float(np.linalg.norm(end_m - start_m))
    direction = (end_m - start_m) / length_m
    normal = np.append(np.asarray(outward, float) / np.linalg.norm(outward), 0.)
    return length_m, lambda along, out, up: [start_m[i] + along * direction[i] + out * normal[i] + (up if i == 2 else 0)
                                              for i in range(3)]


def wall_bank(name, start_m, end_m, outward, crest, ground_m=lambda along, out: 0 * along, reach_m=.10,
              pitch_m=.004, seed=1):
    """Packed snow against a wall foot from `start_m` to `end_m`, thinning out over `reach_m`.

    `crest(along)` is its height at the wall (edge_line.crest_m); `ground_m(along, out)` the snow surface above
    the line, so the bank grows out of the drift. It reaches 1 cm into the wall and 5 cm into the ground."""
    length_m, place = _frame(start_m, end_m, outward)
    along = np.arange(-pitch_m, length_m + 2 * pitch_m, pitch_m)
    out = np.arange(-.02, reach_m + .06, pitch_m)
    heights = crest(along)
    base = ground_m(*np.meshgrid(along, out, indexing="ij"))
    up = np.arange(base.min() - .07, base.max() + heights.max() + .04, pitch_m)
    a, o, u = np.meshgrid(along, out, up, indexing="ij", sparse=True)
    fall = np.clip(1 - np.maximum(o, 0) / reach_m, 0, 1) ** 1.6                 # thin and steep at the boards
    top = u - base[:, :, None] - heights[:, None, None] * fall + .012 * np.clip(o / reach_m, 0, 1)
    field = np.maximum(top * .8, base[:, :, None] - .05 - u)
    field = np.maximum(np.maximum(field, -.01 - o), o - reach_m - .03)
    field = np.maximum(np.maximum(field, -a), a - length_m).astype(np.float32)
    crumble(field, along, out, up, seed, np.clip((reach_m + .03 - out) / .05, 0, 1))
    return closed_mesh(name, field, (along, out, up), place)


def _rolled(depth, loading, overhang, sag, outward, up, roof_slope, join_m, dives=False):
    """Fields of snow rolling over one eave: its top, its front face and the roof under it. `dives`: it runs out inside the join."""
    # Quarter-ellipse rise at the rim: vertical at the nose, over before the join.
    curl_m = np.minimum(.9 * depth * loading, join_m - .02)
    share = np.clip(np.maximum(overhang - outward, 0) / curl_m, 0, 1)
    blend = np.clip(-outward / join_m, 0, 1)
    blend = blend * blend * (3 - 2 * blend)                 # back to the even depth at the join, without a fold
    thickness = depth * (loading * (1 - blend) + blend) * np.sqrt(1 - (1 - share) ** 2)
    if dives:
        thickness = thickness * (1 - np.clip((-outward - join_m - .02) / (INSIDE_JOIN_M - .02), 0, 1))
    roof = np.maximum(-outward, 0) * roof_slope
    under = roof - np.maximum(sag, -.004) * np.clip(1 + outward / .03, 0, 1) - up
    return TOP_SCALE * (up - roof - thickness), outward - overhang, under


def eave_lip(name, start_m, end_m, outward, depth_m, roof_slope, ends=("free", "free"), inside_m=None, radius_m=.3,
             pitch_m=.005, seed=1):
    """Snow curling over a straight eave as one body with the roof snow behind it; returns the object and its `join_m`.

    `depth_m` is the vertical snow depth where the roof snow begins, a number or a function of the position along the
    eave; `roof_slope` is rise per metre. The lip rises steeply at the rim and eases into the roof slope without a line; its overhang,
    height and underside vary over metres. `join_m` inside the rim it has the roof snow's height; from there
    it runs out under the roof snow, which roof_cap begins there, tucked 1 cm low.

    `ends` at start and end: "free" thins out round like the roof cap at a rake; the slope of the neighbouring roof side, a number,
    turns a hip corner. Build both lips of a corner with the same depth there, `inside_m` and `radius_m`: they share its shape."""
    length_m, place = _frame(start_m, end_m, outward)
    reach = [0. if end == "free" else .12 for end in ends]
    along = np.arange(-reach[0] - pitch_m, length_m + reach[1] + 2 * pitch_m, pitch_m)
    inner = np.clip(along, 0, length_m)
    depth = np.broadcast_to(depth_m(inner) if callable(depth_m) else float(depth_m), along.shape)
    assert depth.min() >= 4 * pitch_m, "snow thinner than four cells: lower pitch_m, or leave this eave without a lip"
    inside_m = 1.1 * depth.max() + .20 if inside_m is None else inside_m
    join_m = inside_m - INSIDE_JOIN_M
    out = np.arange(-inside_m - .03, .12, pitch_m)
    up = np.arange(-.07, depth.max() * 1.3 + inside_m * roof_slope + .05, pitch_m)
    a, o, u = np.meshgrid(along, out, up, indexing="ij", sparse=True)
    # At a hip corner every variation fades, so that both lips have one and the same profile there.
    free = np.ones_like(along)
    for end, distance_m in zip(ends, (inner, length_m - inner)):
        if end != "free":
            free = free * np.clip((distance_m - inside_m) / .4, 0, 1)
    overhang = .035 + free * (.03 * wander(along, 1.15, seed) + .008 * wander(along, .23, seed + 1))
    sag = .008 + free * (.012 * wander(along, .47, seed + 2) + .006 * wander(along, .09, seed + 3))
    loading = 1 + free * (.18 * wander(along, 1.7, seed + 4) + .05 * wander(along, .4, seed + 5))
    for end, distance_m in zip(ends, (along, length_m - along)):
        if end == "free":
            depth = depth * np.maximum(free_end(distance_m, depth), 1e-3)
    depth_line, loading_line = depth[:, None, None], loading[:, None, None]
    top, face, under = _rolled(*(line[:, None, None] for line in (depth, loading, overhang, sag)), o, u, roof_slope, join_m, dives=True)
    limit = np.maximum(-o - inside_m, np.maximum(-reach[0] - a, a - length_m - reach[1]))
    for end, beyond, corner_depth in zip(ends, (-a, a - length_m), (depth[0], depth[-1])):
        if end != "free":
            # The neighbour's snow has the corner's depth at the corner and, like the roof snow, this eave's own depth past the
            # join. On a flat roof no slope lifts it above this eave's swellings: there it takes them over as well.
            inward = np.clip(-beyond / join_m, 0, 1)
            flat = max(0., 1 - np.hypot(roof_slope, end) / NEARLY_FLAT)
            own_depth = depth_line * (1 + flat * np.maximum(loading_line - 1, 0))
            next_depth = corner_depth + (own_depth - corner_depth) * inward * inward * (3 - 2 * inward)
            radius = ridge_radius(next_depth, radius_m, (roof_slope, 0), (0, end))
            top_2, face_2, under_2 = _rolled(next_depth, 1., .035, .008, beyond, u, end, join_m)
            top, face, under = rounded_max(top, top_2, TOP_SCALE * radius), rounded_max(face, face_2, .06), np.minimum(under, under_2)
            limit = np.maximum(limit, np.maximum(-o, 0) * roof_slope - np.maximum(-beyond, 0) * end - PAST_HIP_M)
    field = rounded_max(rounded_max(top, under, .012), face, .02)
    field = np.maximum(field, limit).astype(np.float32)
    crumble(field, along, out, up, seed + 6, 1.3 * (1 - np.clip(-out / join_m, 0, 1)) ** 2)
    return closed_mesh(name, field, (along, out, up), place), join_m
