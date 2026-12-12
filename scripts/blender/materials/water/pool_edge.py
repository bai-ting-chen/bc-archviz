"""Where a pool's water meets its walls: the meniscus, the rings the walls send back, and a grid fine at the edges.

Numpy only (the mesh functions take a Blender object but need no bpy import). Method and numbers:
references/materials/water/water-surface.md § 4.6. The wet mark on the wall is materials.water.pool_wet_mark.

Water wets a mineral wall, so its surface climbs the wall in a curve: the static rise is
sqrt(2 (1 - sin(contact angle))) capillary lengths and it dies away over about one capillary length. The contact
line catches on rough plaster, so the rise changes along the wall.
"""
import math

import numpy as np

from materials.water.seeded_noise import unit_noise

CAPILLARY_LENGTH_M = 0.0027                       # water at room temperature


def meniscus_rise_m(contact_angle_deg):
    """Static height a water surface climbs a vertical wall."""
    return CAPILLARY_LENGTH_M * math.sqrt(2.0 * (1.0 - math.sin(math.radians(contact_angle_deg))))


def edge_refined_grid_lines(start_m, end_m, cell_m, edge_strip_m=0.04, edge_cell_m=0.0025):
    """Grid coordinates from start_m to end_m: cells of edge_cell_m in a strip edge_strip_m wide at both ends,
    cell_m between. The fine strip carries the meniscus."""
    fine_cells = round(edge_strip_m / edge_cell_m)
    middle_cells = round((end_m - start_m - 2.0 * edge_strip_m) / cell_m)
    return np.concatenate([np.linspace(start_m, start_m + edge_strip_m, fine_cells, endpoint=False),
                           np.linspace(start_m + edge_strip_m, end_m - edge_strip_m, middle_cells, endpoint=False),
                           np.linspace(end_m - edge_strip_m, end_m, fine_cells + 1)])


def _vertex_coordinates(water):
    """The mesh's vertex coordinates as an (n, 3) float32 array."""
    coordinates = np.zeros(len(water.data.vertices) * 3, np.float32)
    water.data.vertices.foreach_get("co", coordinates)
    return coordinates.reshape(-1, 3)


def pool_bounds_m(water):
    """(x_min, x_max, y_min, y_max) of a rectangular pool mesh without object transform: where its walls stand."""
    coordinates = _vertex_coordinates(water)
    return (float(coordinates[:, 0].min()), float(coordinates[:, 0].max()),
            float(coordinates[:, 1].min()), float(coordinates[:, 1].max()))


def add_meniscus(water, contact_angle_deg=40.0, pinning_spread=(0.65, 1.35), pinning_length_m=0.09, seed=2):
    """Raise the diced pool mesh (world coordinates, rectangular, walls at its four edges) towards each wall, at
    real size. The mesh needs cells of a few millimetres at its edges (edge_refined_grid_lines). Returns the
    largest rise in metres."""
    low, high = pinning_spread
    coordinates = _vertex_coordinates(water)
    x, y = coordinates[:, 0].astype(np.float64), coordinates[:, 1].astype(np.float64)
    rise_m = meniscus_rise_m(contact_angle_deg)
    added = np.zeros(len(coordinates))
    for wall, (distance_m, along_m) in enumerate(((x - x.min(), y), (x.max() - x, y), (y - y.min(), x), (y.max() - y, x))):
        # pinning: a smooth irregular factor along the wall, between low and high
        along_noise = unit_noise(along_m - along_m.min(), seed + wall, 0.7 * pinning_length_m, 1.3 * pinning_length_m)
        pinned = low + (high - low) * along_noise
        added = np.maximum(added, rise_m * pinned * np.exp(-distance_m / CAPILLARY_LENGTH_M))
    coordinates[:, 2] += added.astype(np.float32)
    water.data.vertices.foreach_set("co", coordinates.ravel())
    water.data.update()
    return float(added.max())


def with_wall_reflections(falls, bounds_m):
    """The falls plus their mirror images in the pool's four walls, bounds_m = (x_min, x_max, y_min, y_max). A
    wall sends a wave back as if it came from the mirrored impact, so adding the images' rings gives the reflected
    waves (and twice the height at the wall). falls is (x, y, age_s, radius_m) as
    effects.condensation_drips.recent_falls gives it."""
    fall_x, fall_y, age_s, radius_m = falls
    x_min, x_max, y_min, y_max = bounds_m
    mirrored_x = np.concatenate([fall_x, 2.0 * x_min - fall_x, 2.0 * x_max - fall_x, fall_x, fall_x])
    mirrored_y = np.concatenate([fall_y, fall_y, fall_y, 2.0 * y_min - fall_y, 2.0 * y_max - fall_y])
    return mirrored_x, mirrored_y, np.tile(age_s, 5), np.tile(radius_m, 5)
