"""A faint field of water in the air in front of a dripping edge in rain
(references/materials/water/water-edge-drips.md §4.10).

- Rain: drops of 0.3-2 mm from the Marshall-Palmer size spectrum of the rain rate,
  N(D) = 8000 exp(-4.1 R^-0.21 D) per m^3 per mm, each falling at its terminal speed (Gunn-Kinzer) and drifting
  with the breeze, drawn smeared over the exposure (motion_blur.exposure_smear); rain_size_scale enlarges
  them in the picture only.
- Floating droplets: spray and drizzle of 0.05-0.3 mm (rain shattering on edges, threads and the ground).
  They settle at their Stokes speed, a few cm/s to 0.3 m/s, so they go where the air takes them: the breeze
  plus gusts in every direction. Most are below a pixel and show only as a sparkle in the light.
- Only open air holds them: no drop under the roof (a ray up from it meets a shelter object), none within
  `column_clearance_m` of a drip column, and none in front of a column within `screen_clearance_px` of it in
  the picture, so the field never crosses the threads it surrounds.
- The camera sees the field from `near_m` to `far_m`; closer drops would be large blurred blobs, farther
  ones fall below a pixel (a haze, atmosphere.fog_volume, stands for them).
"""
from dataclasses import dataclass

import numpy as np
from mathutils.bvhtree import BVHTree

from materials.water import mesh_builders, motion_blur
from materials.water.drip_drops import equilibrium_axis_ratio, terminal_speed_m_s

MARSHALL_PALMER_PER_M3_MM = 8000.0
AIR_VISCOSITY_PA_S = 1.8e-5
WATER_DENSITY_KG_M3 = 998.0
GRAVITY_M_S2 = 9.81


@dataclass
class AirborneParams:
    seed: int = 41
    rain_mm_h: float = 80.0
    rain_diameter_mm: tuple = (0.3, 2.0)
    rain_share: float = 1.0                 # share of the rain's drops shown
    floating_per_m3: float = 2000.0
    floating_diameter_mm: tuple = (0.05, 0.3)   # log-uniform
    breeze_m_s: tuple = (0.5, 0.0)          # steady wind, x and y
    gust_m_s: float = 0.6                   # RMS of the air's own motion that carries the floating droplets
    near_m: float = 1.5
    far_m: float = 6.0
    view_margin: float = 0.05               # share of the frame beyond each side still filled
    column_clearance_m: float = 0.05
    screen_clearance_px: float = 14.0
    render_scale: float = 1.0               # drop widths x this, as EdgeDripParams.render_scale
    rain_size_scale: float = 1.0            # picture-only: rain widths x this, up to the columns' small drops
    smear_s: float = 1 / 1000               # the camera's exposure, drawn into each drop, as EdgeDripParams.smear_s


def rain_per_m3(rain_mm_h, diameter_mm):
    """Marshall-Palmer drops per m^3 between two diameters."""
    slope = 4.1 * rain_mm_h ** -0.21
    low, high = diameter_mm
    return MARSHALL_PALMER_PER_M3_MM / slope * (np.exp(-slope * low) - np.exp(-slope * high))


def rain_diameters_mm(rain_mm_h, diameter_mm, count, rng):
    """Diameters drawn from the Marshall-Palmer spectrum between two diameters (inverse of its CDF)."""
    slope = 4.1 * rain_mm_h ** -0.21
    low, high = diameter_mm
    share = rng.uniform(0, 1, count) * (1 - np.exp(-slope * (high - low)))
    return low - np.log(1 - share) / slope


def stokes_speed_m_s(diameter_mm):
    """Settling speed of a small droplet in still air."""
    return WATER_DENSITY_KG_M3 * GRAVITY_M_S2 * (diameter_mm / 1000) ** 2 / (18 * AIR_VISCOSITY_PA_S)


class CameraView:
    """The scene camera's frame: points in view, their pixel position and distance."""

    def __init__(self, scene):
        camera = scene.camera
        matrix = np.array(camera.matrix_world)
        self.location, self.rotation = matrix[:3, 3], matrix[:3, :3]
        self.width_px = scene.render.resolution_x * scene.render.resolution_percentage / 100
        self.height_px = scene.render.resolution_y * scene.render.resolution_percentage / 100
        self.half_width = camera.data.sensor_width / (2 * camera.data.lens)        # tan of half the view, across
        self.half_height = self.half_width * self.height_px / self.width_px

    def frustum_volume_m3(self, near_m, far_m, margin):
        return 4 * (1 + 2 * margin) ** 2 * self.half_width * self.half_height * (far_m ** 3 - near_m ** 3) / 3

    def frustum_points(self, near_m, far_m, margin, count, rng):
        """Points spread evenly through the view between two distances."""
        distance = np.cbrt(rng.uniform(near_m ** 3, far_m ** 3, count))
        across = rng.uniform(-1 - 2 * margin, 1 + 2 * margin, (count, 2))
        local = np.c_[across[:, 0] * self.half_width * distance, across[:, 1] * self.half_height * distance,
                      -distance]
        return local @ self.rotation.T + self.location

    def pixels(self, points):
        """(x px, y px, distance m) of each point; distance along the view axis."""
        local = (np.asarray(points) - self.location) @ self.rotation
        distance = -local[:, 2]
        safe = np.maximum(distance, 1e-9)
        x = (local[:, 0] / safe / self.half_width + 1) * self.width_px / 2
        y = (local[:, 1] / safe / self.half_height + 1) * self.height_px / 2
        return x, y, distance


def shelter_tree(objects):
    """One BVH of the shelter objects in world space."""
    points, faces = [], []
    for obj in objects:
        matrix = np.array(obj.matrix_world)
        local = np.array([vertex.co[:] for vertex in obj.data.vertices])
        offset = sum(len(block) for block in points)
        points.append(local @ matrix[:3, :3].T + matrix[:3, 3])
        faces += [[offset + index for index in polygon.vertices] for polygon in obj.data.polygons]
    return BVHTree.FromPolygons(np.concatenate(points).tolist(), faces)


def in_open_air(points, tree):
    """True where a ray straight up meets no shelter."""
    return np.array([tree.ray_cast(point, (0, 0, 1))[0] is None for point in points.tolist()], dtype=bool)


def clear_of_columns(points, columns, view, params):
    """True for points away from every drip column: in space, and in the picture where they are in front."""
    x_px, y_px, distance = view.pixels(points)
    clear = np.ones(len(points), dtype=bool)
    for top, bottom in columns:
        offset = np.linalg.norm(points[:, :2] - top[:2], axis=1)
        clear &= ~((offset < params.column_clearance_m) & (points[:, 2] <= top[2] + params.column_clearance_m))
        ends_x, ends_y, ends_distance = view.pixels(np.array([top, bottom]))
        share = np.clip((y_px - ends_y[0]) / (ends_y[1] - ends_y[0]), 0, 1)
        column_x = ends_x[0] + share * (ends_x[1] - ends_x[0])
        within = (y_px - min(ends_y)) * (y_px - max(ends_y)) <= 0
        in_front = distance < ends_distance[0] + share * (ends_distance[1] - ends_distance[0])
        clear &= ~(within & in_front & (abs(x_px - column_x) < params.screen_clearance_px))
    return clear


def airborne_drops(scene, shelters, columns, ground_height_m, material, params=None, collection=None,
                   name='airborne-drops'):
    """Build the field as one mesh with per-vertex velocities; returns the object and its stats.

    `shelters`: objects that keep the rain off what is under them. `columns`: (top point, bottom point) of
    each drip column the field must keep clear of."""
    params = params or AirborneParams()
    rng = np.random.default_rng(params.seed)
    view = CameraView(scene)
    breeze = np.r_[params.breeze_m_s, 0.0]
    tree = shelter_tree(shelters)
    groups, stats = [], {}
    volume_m3 = view.frustum_volume_m3(params.near_m, params.far_m, params.view_margin)
    rain_count = rain_per_m3(params.rain_mm_h, params.rain_diameter_mm) * params.rain_share
    for kind, per_m3 in (('rain', rain_count), ('floating', params.floating_per_m3)):
        points = view.frustum_points(params.near_m, params.far_m, params.view_margin,
                                     rng.poisson(per_m3 * volume_m3), rng)
        points = points[points[:, 2] > ground_height_m]
        points = points[in_open_air(points, tree)]
        points = points[clear_of_columns(points, columns, view, params)]
        if kind == 'rain':
            diameters_mm = rain_diameters_mm(params.rain_mm_h, params.rain_diameter_mm, len(points), rng)
            velocities = breeze + np.c_[np.zeros((len(points), 2)), -terminal_speed_m_s(diameters_mm)]
            ratios = np.array([equilibrium_axis_ratio(diameter) for diameter in diameters_mm])
            diameters_mm = diameters_mm * params.rain_size_scale
        else:
            diameters_mm = np.exp(rng.uniform(*np.log(params.floating_diameter_mm), len(points)))
            velocities = (breeze + rng.normal(0, params.gust_m_s, (len(points), 3))
                          - np.c_[np.zeros((len(points), 2)), stokes_speed_m_s(diameters_mm)])
            ratios = np.ones(len(points))
        groups.append((points, diameters_mm, ratios, velocities))
        stats[kind] = dict(count=len(points), per_m3=round(float(per_m3), 1),
                           median_diameter_mm=round(float(np.median(diameters_mm)), 3) if len(points) else None)
    points, diameters_mm, ratios, velocities = (np.concatenate(parts) for parts in zip(*groups))
    drops = np.c_[points, diameters_mm / 1000 * params.render_scale, ratios]
    obj = mesh_builders.spheroids(name, drops, material, collection)
    vertices_per_drop = len(obj.data.vertices) // max(len(drops), 1)
    if len(drops):
        positions = np.empty(len(obj.data.vertices) * 3)
        obj.data.vertices.foreach_get('co', positions)
        offsets = positions.reshape(len(drops), vertices_per_drop, 3) - points[:, None]
        smeared = motion_blur.exposure_smear(offsets, velocities[:, None], params.smear_s) + points[:, None]
        obj.data.vertices.foreach_set('co', smeared.ravel())
        obj.data.update()
    motion_blur.set_velocity(obj, np.repeat(velocities, vertices_per_drop, axis=0))
    return obj, stats
