"""Drops that fall from a condensing ceiling: the ones in the air at this instant, and the rings on the pool.

The simulation records where drops fell (CondensationResult.fall_*). The most recent falls are given an age:
a negative age is a drop still in the air, a positive one a ring pattern that has been spreading that long.

Rings (water-wave facts, sizes set by eye for the picture): waves on water travel no slower than about
0.18 m/s as a group, so a calm disc opens at the centre and the ring band lies between that radius and a
faster front; long waves trail at the inner edge, short ones lead. Heights are added to the vertices of the
pool mesh itself, so a modifier above it (an Ocean swell) stays; the mesh must be diced finer than the
shortest ring wavelength and carry no object transform (its vertex coordinates are read as world ones).
Method and numbers: references/effects/condensation.md.
"""
import math
from dataclasses import dataclass

import bmesh
import bpy
import numpy as np

from effects.condensation_drops import remove_objects_with_data
from materials.shared.dielectric import WATER_IOR, dielectric

GRAVITY_M_S2 = 9.81


@dataclass
class DripParams:
    """How many falls show, and the rings they make. Lengths in metres, times in seconds."""
    seed: int = 5
    rings_shown: int = 26                      # most recent falls that still show rings
    ring_life_s: float = 4.5                   # oldest ring pattern shown
    in_air: int = 5                            # drops caught in the air
    inner_speed_m_s: float = 0.18              # slowest group speed of water waves: edge of the calm centre
    front_speed_m_s: float = 0.42              # the leading ripples
    inner_wavelength_m: float = 0.10           # larger than life, to read from across the room
    front_wavelength_m: float = 0.045
    ring_height_m: float = 0.0022              # crest height just after the impact, 0.05 m from it (spreading factor 1)
    ring_fade_s: float = 2.2                   # the rings lose height with this time constant
    crater_s: float = 0.25                     # a crater with a raised rim shows this long after the impact
    crater_depth_m: float = 0.008
    crater_radius_m: float = 0.035


def recent_falls(result, frame, params, pool_z_m):
    """World x, y and age (s) of the falls that show: positive ages are rings, negative ones drops in the air,
    which fall from the ceiling to the pool surface at world height pool_z_m. Returns (x, y, age_s, contact_radius_m)."""
    random = np.random.default_rng(params.seed)
    shown = min(result.fall_x_m.size, params.rings_shown + params.in_air)
    chosen = np.arange(result.fall_x_m.size - shown, result.fall_x_m.size)
    world = np.array(frame.matrix_world)
    local = np.stack([result.fall_x_m[chosen], result.fall_y_m[chosen], np.zeros(shown), np.ones(shown)])
    points = world @ local
    fall_height_m = float(points[2].mean()) - pool_z_m
    age_s = random.uniform(0.05, params.ring_life_s, shown)
    in_air = random.permutation(shown)[:params.in_air]
    age_s[in_air] = -random.uniform(0.1, 0.9, in_air.size) * math.sqrt(2.0 * fall_height_m / GRAVITY_M_S2)
    return points[0], points[1], age_s, result.fall_radius_m[chosen]


def _smooth_step(value):
    value = np.clip(value, 0.0, 1.0)
    return value * value * (3.0 - 2.0 * value)


def ring_heights(x, y, impact_x, impact_y, age_s, params):
    """Height (m) the rings of one impact add at the points x, y."""
    distance = np.hypot(x - impact_x, y - impact_y)
    inner, front = params.inner_speed_m_s * age_s, params.front_speed_m_s * age_s + 0.03
    band = front - inner
    across = np.clip((distance - inner) / band, 0.0, 1.0)
    # wavelength shortens from the inner edge to the front; the phase is the integral of 1 / wavelength
    wavelength = params.inner_wavelength_m + (params.front_wavelength_m - params.inner_wavelength_m) * across
    phase = 2.0 * math.pi * band * np.log(wavelength / params.inner_wavelength_m) / (params.front_wavelength_m - params.inner_wavelength_m)
    window = _smooth_step(across / 0.2) * _smooth_step((1.0 - across) / 0.25)
    spreading = np.sqrt(0.1 / (distance + 0.05))
    height = params.ring_height_m * math.exp(-age_s / params.ring_fade_s) * spreading * window * np.cos(phase)
    if age_s < params.crater_s:
        fresh = 1.0 - age_s / params.crater_s
        scaled = distance / params.crater_radius_m
        height += params.crater_depth_m * fresh * (0.6 * np.exp(-(scaled - 1.3) ** 2 / 0.15) - np.exp(-scaled ** 2))
    return height


def add_rings(water, falls, params):
    """Add the ring heights of every landed fall to the diced pool mesh; returns how many falls made rings.
    Heights add up: the mesh must be flat when this is called (the caller re-dices or resets it before a rebuild)."""
    fall_x, fall_y, age_s, _radius = falls
    count = len(water.data.vertices)
    coordinates = np.zeros(count * 3, np.float32)
    water.data.vertices.foreach_get("co", coordinates)
    coordinates = coordinates.reshape(-1, 3)
    for impact_x, impact_y, age in zip(fall_x, fall_y, age_s):
        if age <= 0.0:
            continue
        reach = params.front_speed_m_s * age + 0.2
        near = np.flatnonzero((np.abs(coordinates[:, 0] - impact_x) < reach) & (np.abs(coordinates[:, 1] - impact_y) < reach))
        coordinates[near, 2] += ring_heights(coordinates[near, 0], coordinates[near, 1], impact_x, impact_y, float(age), params)
    water.data.vertices.foreach_set("co", coordinates.ravel())
    water.data.update()
    return int((age_s > 0.0).sum())


def build_falling_drops(name, falls, ceiling_z_m, pool_z_m, volume_factor, left_behind_radius_share, size_scale=1.0, clear_of=None):
    """The drops in the air, as slightly drawn-out spheres at the height their fall time gives, never below the
    pool surface at pool_z_m. Still, not blurred: at a shutter of 1/20 s a real falling drop would be a streak.
    size_scale multiplies each sphere's radius (a ceiling simulated at a picture scale gives drops that large).
    clear_of = (point_xyz in m, distance in m) leaves out a drop nearer than that distance to the point, usually the camera:
    a drop at 4.5x life size 1.45 m in front of the lens rendered as a bright ball 26 px wide."""
    remove_objects_with_data([scene_object for scene_object in bpy.data.objects if scene_object.name.startswith(name + "-")])
    water = dielectric("condensation-water", WATER_IOR)
    fall_x, fall_y, age_s, contact_radius_m = falls
    built = []
    for index in np.flatnonzero(age_s < 0.0):
        fallen_m = 0.5 * GRAVITY_M_S2 * float(age_s[index]) ** 2
        position = (float(fall_x[index]), float(fall_y[index]), max(ceiling_z_m - fallen_m, pool_z_m))
        if clear_of is not None and math.dist(position, clear_of[0]) < clear_of[1]:
            continue
        # the falling volume is the hanging drop's minus what stays on the ceiling
        volume = volume_factor * contact_radius_m[index] ** 3 * (1.0 - left_behind_radius_share ** 3)
        radius_m = size_scale * (3.0 * volume / (4.0 * math.pi)) ** (1.0 / 3.0)
        mesh = bpy.data.meshes.new("%s-%d" % (name, len(built)))
        ball = bmesh.new()
        bmesh.ops.create_uvsphere(ball, u_segments=24, v_segments=16, radius=radius_m)
        for face in ball.faces:
            face.smooth = True
        ball.to_mesh(mesh)
        ball.free()
        drop = bpy.data.objects.new(mesh.name, mesh)
        bpy.context.scene.collection.objects.link(drop)
        drop.location = position
        drop.scale = (0.92, 0.92, 1.18)
        mesh.materials.append(water)
        built.append(drop)
    return built
