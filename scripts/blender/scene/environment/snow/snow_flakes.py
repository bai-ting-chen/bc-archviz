"""Fresh flakes on the skin of the snow: small clusters of crystals as instances, where the camera can see them.

The body of the snow comes from the simulation and is calm; what makes it snow and not foam at close range is this fringe of millimetres."""
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from materials.shared.node_graph import NodeGraph, geometry_node_group
from materials.water.camera_frame import CameraView

SPACING_M = .0030           # one cluster per square of this side
CLUSTER_M = (.0016, .0042)  # smallest and largest reach of a cluster
KINDS = 10
SIGHT_CELL_M = .04         # one sight line per cube of this side ...
SIGHT_SLACK_M = .06        # ... that may end so far behind a wall: snow at an edge counts as seen


def cluster_mesh(name, rng, material):
    """A few thin crystals grown together, about 1 in reach: flat needles and plates in all directions."""
    points, faces = [], []
    for _ in range(rng.integers(6, 10)):
        axis = rng.normal(size=3)
        axis /= np.linalg.norm(axis)
        side = np.cross(axis, rng.normal(size=3))
        side /= np.linalg.norm(side)
        flat = np.cross(axis, side)
        start, length = rng.normal(0, .22, 3), rng.uniform(.5, 1.)
        wide, thick = rng.uniform(.10, .24), rng.uniform(.03, .07)
        base = len(points)
        for along, taper in ((-.5, .5), (.1, 1.), (.5, .35)):
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                points.append(start + axis * along * length + side * a * wide * taper + flat * b * thick * taper)
        for ring in (0, 4):
            faces += [[base + ring + i, base + ring + (i + 1) % 4, base + ring + 4 + (i + 1) % 4, base + ring + 4 + i] for i in range(4)]
        faces += [[base + 3, base + 2, base + 1, base], [base + 8, base + 9, base + 10, base + 11]]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(p) for p in points], [], faces)
    mesh.materials.append(material)
    return bpy.data.objects.new(name, mesh)


def thin_snow_material(name, through_share):
    """Snow so thin that a share of the light goes through."""
    material = bpy.data.materials.new(name)
    graph = NodeGraph(material)
    color = (.93, .945, .96, 1)
    diffuse, through = graph.node("ShaderNodeBsdfDiffuse", (0, 100), Color=color), graph.node("ShaderNodeBsdfTranslucent", (0, -100), Color=color)
    mix = graph.node("ShaderNodeMixShader", (250, 0))
    mix.inputs[0].default_value = through_share
    graph.link(diffuse.outputs[0], mix.inputs[1])
    graph.link(through.outputs[0], mix.inputs[2])
    graph.link(mix.outputs[0], graph.node("ShaderNodeOutputMaterial", (450, 0)).inputs[0])
    return material


def skin_points(points, faces, view, rng, facing):
    """Random places on the faces that look towards the camera of `view` (cosine above `facing`) and lie in its picture: (positions, normals)."""
    faces = faces[in_frame(points[faces[:, 0]])]
    a, b, c = (points[faces[:, i]] for i in range(3))
    normal = np.cross(b - a, c - a)
    double = np.linalg.norm(normal, axis=1)
    normal /= np.maximum(double, 1e-12)[:, None]
    to_eye = view.location - a if view.perspective else np.broadcast_to(view.rotation[:, 2], a.shape)
    seen = np.einsum("ij,ij->i", normal, to_eye) / np.linalg.norm(to_eye, axis=1) > facing
    share = np.where(seen, double / 2, 0)
    count = rng.poisson(share / SPACING_M ** 2)
    pick = np.repeat(np.arange(len(faces)), count)
    u, v = rng.random(len(pick)), rng.random(len(pick))
    over = u + v > 1
    u[over], v[over] = 1 - u[over], 1 - v[over]
    return a[pick] + u[:, None] * (b - a)[pick] + v[:, None] * (c - a)[pick], normal[pick]


def sight_blocker(building):
    """Search tree of the building's meshes, for `in_sight`."""
    points, faces = [], []
    for item in building:
        start = len(points)
        points += [item.matrix_world @ vertex.co for vertex in item.data.vertices]
        faces += [[start + index for index in polygon.vertices] for polygon in item.data.polygons]
    return BVHTree.FromPolygons(points, faces)


def in_sight(places, view, blocker):
    """Mask of the places the camera sees past the building, decided cube by cube."""
    cubes = np.floor(places / SIGHT_CELL_M).astype(np.int64)
    _, first, cube_of = np.unique(cubes @ np.array([1, 1 << 20, 1 << 40]), return_index=True, return_inverse=True)
    seen = np.zeros(len(first), bool)
    back = Vector(view.rotation[:, 2])
    for number, place in enumerate(places[first]):
        place = Vector(place)
        eye = Vector(view.location) if view.perspective else place + back * (Vector(view.location) - place).dot(back)
        ray = place - eye
        seen[number] = blocker.ray_cast(eye, ray.normalized(), ray.length - SIGHT_SLACK_M)[0] is None
    return seen[cube_of.ravel()]


def add_flakes(points, faces, blocker, facing, seed=4):
    """Cover a snow mesh where the active camera sees it and it faces it (`facing`, see `skin_points`); the picture's size must be set before. Returns how many clusters."""
    rng, view = np.random.default_rng(seed), CameraView(bpy.context.scene)
    places, _ = skin_points(np.asarray(points, float), faces, view, rng, facing)
    places = places[in_sight(places, view, blocker)]
    size = np.exp(rng.uniform(*np.log(CLUSTER_M), len(places)))
    item = instance_cloud("snow-flakes", places, rng.random((len(places), 3)) * 6.283, np.repeat(size[:, None], 3, 1), _flake_kinds())
    # Loose flakes let light through to the snow below; as solid shadows they would pepper it with dark specks.
    item.visible_shadow = item.visible_diffuse = False
    return len(places)


def instance_cloud(name, places, turns, sizes, kinds):
    """One object that shows a random one of `kinds` (objects) at every place, with its Euler turn and its size along three axes."""
    cloud = bpy.data.meshes.new(name)
    cloud.vertices.add(len(places))
    cloud.vertices.foreach_set("co", np.asarray(places, np.float32).ravel())
    for key, values in (("turn", turns), ("size", sizes)):
        cloud.attributes.new(key, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.asarray(values, np.float32).ravel())
    item = bpy.data.objects.new(name, cloud)
    bpy.context.scene.collection.objects.link(item)
    item.modifiers.new("instances", "NODES").node_group = _instancer(name, kinds)
    return item


def in_frame(points, margin=.02):
    """Mask of the points inside the picture of the active camera, widened by `margin` of it."""
    x, y, distance = CameraView(bpy.context.scene).pixels(points)
    size = CameraView(bpy.context.scene).size_px
    return (distance > 0) & (x > -margin * size[0]) & (x < (1 + margin) * size[0]) & (y > -margin * size[1]) & (y < (1 + margin) * size[1])


def _flake_kinds():
    """The pool of flake clusters, made once."""
    if "flake-kind-0" in bpy.data.objects:
        return [bpy.data.objects["flake-kind-%d" % number] for number in range(KINDS)]
    rng, material = np.random.default_rng(1), thin_snow_material("snow-flakes", .5)
    return [cluster_mesh("flake-kind-%d" % number, rng, material) for number in range(KINDS)]


def _instancer(name, kinds):
    """Node group that sets the kinds at the points of a mesh with `turn` and `size`; clouds of the same kinds share it."""
    names = "|".join(item.name for item in kinds)
    for group in bpy.data.node_groups:
        if group.get("instance-kinds") == names:
            return group
    group, _ = geometry_node_group(name + "-instancer", reuse=False, is_modifier=True)
    group["instance-kinds"] = names
    pool_of = bpy.data.collections.new(name + "-kinds")
    for item in kinds:
        pool_of.objects.link(item)
    graph = NodeGraph(group)
    source, target = graph.node("NodeGroupInput", (-600, 0)), graph.node("NodeGroupOutput", (500, 0))
    pool = graph.node("GeometryNodeCollectionInfo", (-300, -250))
    pool.inputs["Collection"].default_value = pool_of
    pool.inputs["Separate Children"].default_value = True
    pool.inputs["Reset Children"].default_value = True
    place = graph.node("GeometryNodeInstanceOnPoints", (150, 0))
    place.inputs["Pick Instance"].default_value = True
    graph.link(source.outputs[0], place.inputs["Points"])
    graph.link(pool.outputs[0], place.inputs["Instance"])
    turn = graph.node("FunctionNodeEulerToRotation", (-100, -450))
    graph.link(graph.named_attribute("turn", "FLOAT_VECTOR", (-350, -450)), turn.inputs[0])
    graph.link(turn.outputs[0], place.inputs["Rotation"])
    graph.link(graph.named_attribute("size", "FLOAT_VECTOR", (-350, -650)), place.inputs["Scale"])
    graph.link(place.outputs[0], target.inputs[0])
    return group
