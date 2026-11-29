"""A thin water layer over the wet areas, built like the trickles so both read as the same water
(references/effects/wet-surfaces.md §4.3).

A coat on the surface's own material is a reflection, not water, and hardly shows; the wet areas are a
real closed water layer in the scene's water material:
- a fine grid in the surface's flow chart (5 mm along the edge, 4 mm down the profile), kept where the
  wet mask is above MINIMUM_WETNESS. Imported surface meshes are often too coarse to carry it;
- each grid point is laid onto the surface by locating its chart coordinate in a surface triangle; where
  hidden faces share chart coordinates with the visible surface, the one nearest the camera wins;
- FILM_THICKNESS_M where fully wet, varying with noise so it refracts and glints, thinning to nothing;
- underside lifted and fully clear, the same as every water body on a surface (surface_contact). With a
  water-to-air underside, light inside meets it near water's critical angle (48.6 deg) at grazing views,
  and wherever the uneven top tilts it is reflected back and lost: dark patches;
- at most THIN_WATER_SHARE water (`water-clearness`): a full-water flat layer over a light surface reads as
  dark puddles at grazing angles.
"""
import numpy as np

from effects.wet_areas import smooth_noise
from materials.water import mesh_builders
from materials.water.surface_contact import CLEARNESS_ATTRIBUTE, LIFT_M, THIN_WATER_SHARE

STEP_ALONG_M = 0.005
STEP_DOWN_M = 0.004
MINIMUM_WETNESS = 0.03
FILM_THICKNESS_M = 0.0003
THICKNESS_VARIATION = 0.8           # +-80 % of the local thickness
FULL_WATER_WETNESS = 0.9            # wetness from which the layer reaches its full water share

SEED = 4411


def locate_on_surface(chart, triangles, normals, along_m, profile_m, camera_location):
    """3D point and normal on the surface for every chart grid point (NaN where no triangle covers it);
    where several triangles cover a point, the one nearest the camera (the visible surface) wins."""
    points = np.full((len(profile_m), len(along_m), 3), np.nan)
    grid_normals = np.zeros_like(points)
    nearest_m = np.full((len(profile_m), len(along_m)), np.inf)
    chart_corners = np.stack([chart.along_m[triangles], chart.profile_m[triangles]], axis=2)
    for triangle, corners, normal in zip(triangles, chart_corners, normals):
        lower, upper = corners.min(axis=0), corners.max(axis=0)
        columns = np.arange(np.searchsorted(along_m, lower[0]), np.searchsorted(along_m, upper[0], 'right'))
        rows = np.arange(np.searchsorted(profile_m, lower[1]), np.searchsorted(profile_m, upper[1], 'right'))
        if not len(columns) or not len(rows):
            continue
        grid_columns, grid_rows = np.meshgrid(columns, rows)
        query = np.stack([along_m[grid_columns], profile_m[grid_rows]], axis=-1)
        edge_a, edge_b = corners[1] - corners[0], corners[2] - corners[0]
        determinant = edge_a[0] * edge_b[1] - edge_a[1] * edge_b[0]
        if abs(determinant) < 1e-14:
            continue
        offset = query - corners[0]
        first = (offset[..., 0] * edge_b[1] - offset[..., 1] * edge_b[0]) / determinant
        second = (edge_a[0] * offset[..., 1] - edge_a[1] * offset[..., 0]) / determinant
        inside = (first >= -1e-9) & (second >= -1e-9) & (first + second <= 1 + 1e-9)
        if not inside.any():
            continue
        world = chart.world[triangle]
        located = world[0] + first[inside, None] * (world[1] - world[0]) + second[inside, None] * (world[2] - world[0])
        distance_m = np.linalg.norm(located - camera_location, axis=1)
        rows_in, columns_in = grid_rows[inside], grid_columns[inside]
        nearer = distance_m < nearest_m[rows_in, columns_in]
        rows_in, columns_in = rows_in[nearer], columns_in[nearer]
        points[rows_in, columns_in] = located[nearer]
        grid_normals[rows_in, columns_in] = normal
        nearest_m[rows_in, columns_in] = distance_m[nearer]
    return points, grid_normals


def closed_layer(top, bottom, valid, grid_normals):
    """Top and bottom sheets over the valid grid cells, closed by walls along the open edges.

    Every top face is wound so its normal points away from the surface (the local surface normal); the
    bottom and the walls follow from it. A per-island volume test is unreliable on so thin a layer.
    """
    index = np.full(valid.shape, -1)
    index[valid] = np.arange(valid.sum())
    count = int(valid.sum())
    vertices = np.concatenate([top[valid], bottom[valid]])
    corner = [index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]]
    cells = np.all([c >= 0 for c in corner], axis=0)
    quads = np.stack([c[cells] for c in corner], axis=1)
    corners = vertices[quads]
    face_normals = np.cross(corners[:, 2] - corners[:, 0], corners[:, 3] - corners[:, 1])
    outward = grid_normals[valid][quads].sum(axis=1)
    inward = np.sum(face_normals * outward, axis=1) < 0
    quads[inward] = quads[inward][:, ::-1]
    faces = np.concatenate([quads, quads[:, ::-1] + count])
    edges = np.concatenate([quads[:, [0, 1]], quads[:, [1, 2]], quads[:, [2, 3]], quads[:, [3, 0]]])
    keys = np.sort(edges, axis=1)
    _, inverse, counts = np.unique(keys, axis=0, return_inverse=True, return_counts=True)
    open_edges = edges[counts[inverse.ravel()] == 1]
    walls = np.stack([open_edges[:, 1], open_edges[:, 0], open_edges[:, 0] + count, open_edges[:, 1] + count], axis=1)
    return vertices, np.concatenate([faces, walls])


def add_wet_water_layer(chart, mask, material, collection):
    """Closed thin water layer over the wet mask; returns the object."""
    rng = np.random.default_rng(SEED)
    along_m = np.arange(0, chart.length_m, STEP_ALONG_M)
    profile_m = np.arange(chart.top_m, chart.bottom_m, STEP_DOWN_M)
    wetness = chart.wetness_at(mask, along_m[None, :], profile_m[:, None])
    triangles, _, normals = chart.triangles
    points, grid_normals = locate_on_surface(chart, triangles, normals, along_m, profile_m, chart.camera_location)
    valid = (wetness > MINIMUM_WETNESS) & ~np.isnan(points[..., 0])
    variation = 1 + THICKNESS_VARIATION * (2 * smooth_noise(rng, *wetness.shape, wetness.shape[0] // 4,
                                                             wetness.shape[1] // 4) - 1)
    thickness = FILM_THICKNESS_M * np.clip(wetness / FULL_WATER_WETNESS, 0, 1) * variation
    bottom = points + grid_normals * LIFT_M
    top = bottom + grid_normals * thickness[..., None]
    vertices, faces = closed_layer(top, bottom, valid, grid_normals)
    film = mesh_builders.from_arrays('edge-wet-water-layer', vertices, faces, material, collection)
    clearness = 1 - THIN_WATER_SHARE * np.clip(wetness[valid] / FULL_WATER_WETNESS, 0, 1)
    attribute = film.data.attributes.new(CLEARNESS_ATTRIBUTE, 'FLOAT', 'POINT')
    clear_underside = np.ones_like(clearness)
    attribute.data.foreach_set('value', np.concatenate([clearness, clear_underside]).astype(np.float32))
    return film
