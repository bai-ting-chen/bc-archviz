"""Clinging snow as instances: loose grains, and the solid bodies of larger clots; each place has its own turn and size."""
import bmesh
import bpy
import numpy as np

from scene.environment.snow import snow_flakes

KINDS = 28
# Lumps of a shape: how many, how tight, how high.
GRAIN_LUMPS = ((5, (4, 9), (.3, .8)), (22, (18, 45), (.12, .38)))
BODY_LUMPS = ((7, (3, 8), (.25, .7)), (40, (20, 60), (.08, .28)), (160, (120, 300), (.03, .10)))


def ragged_mesh(name, rng, material, subdivisions, lump_sizes):
    """A ragged shape about 1 wide, 1 high and 1 thick on a wall at z = 0."""
    mesh = bpy.data.meshes.new(name)
    sphere = bmesh.new()
    bmesh.ops.create_icosphere(sphere, subdivisions=subdivisions, radius=1)
    sphere.to_mesh(mesh)
    sphere.free()
    points = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", points)
    way = points.reshape(-1, 3)
    reach = np.full(len(way), .55)
    for lumps, tight, height in lump_sizes:
        axes = rng.normal(size=(lumps, 3))
        axes /= np.linalg.norm(axes, axis=1)[:, None]
        for axis in axes:
            reach += rng.uniform(*height) * np.exp(rng.uniform(*tight) * (way @ axis - 1)) * (1 if rng.random() < .72 else -.7)
    shape = way * np.maximum(reach, .15)[:, None]
    shape[:, 2] = np.where(shape[:, 2] < 0, shape[:, 2] * .15, shape[:, 2])
    low, high = shape.min(0), shape.max(0)
    shape[:, :2] = (shape[:, :2] - (low + high)[:2] / 2) / (high - low)[:2]
    shape[:, 2] /= high[2]
    mesh.vertices.foreach_set("co", shape.astype(np.float32).ravel())
    mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), bool))
    mesh.materials.append(material)
    return bpy.data.objects.new(name, mesh)


def grain_material():
    """Snow too small for relief or scattering: a little of the light goes through."""
    return snow_flakes.thin_snow_material("snow-grains", .12)


def add_clinging_snow(places, turns, sizes, solid, body_material):
    """Grains, and where `solid` bodies, at `places` with Euler `turns` and `sizes` (along, up, thick) in metres, where the active camera shows them;
    returns how many of each. Set the camera and the picture's size before."""
    shown = snow_flakes.in_frame(places)
    loose, solid = shown & ~solid, shown & solid
    rng = np.random.default_rng(3)
    material = grain_material()
    kinds = [ragged_mesh("grain-kind-%02d" % number, rng, material, 3, GRAIN_LUMPS) for number in range(KINDS)]
    cloud = snow_flakes.instance_cloud("snow-grains-cloud", places[loose], turns[loose], sizes[loose], kinds)
    # Light wanders from grain to grain in real snow; grains that shade each other as solids would turn grey.
    cloud.visible_shadow = cloud.visible_diffuse = False
    bodies = [ragged_mesh("clot-kind-%02d" % number, rng, body_material, 5, BODY_LUMPS) for number in range(KINDS)]
    snow_flakes.instance_cloud("snow-clots-cloud", places[solid], turns[solid], sizes[solid], bodies)
    return int(loose.sum()), int(solid.sum())
