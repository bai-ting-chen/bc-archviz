"""Wet areas on an edge surface: where they are, a faint darkening, and beaded drops on them
(references/effects/wet-surfaces.md §4.3). The water itself is a thin layer (wet_water_layer.py).

Rain on a smooth nosing is wettest along the tip, where all the water passes; it spreads as halos
around each trickle and shows as a broken sheen with many small beaded drops.
1. Where: wetness = tip proximity + trickle halos + edge noise, then warped in three octaves so no
   border follows the profile or runs straight along a trickle; a wide ramp, so edges thin out.
2. Look: a faint darkening of the surface (wet-surfaces.md §4.1 gamma), kept to DARKENING_SHARE: more
   reads as flat matte grey on a light surface.
3. Beads: sessile drops of the scene's water material over the wet areas, denser where wetter.
"""
from functools import cached_property

import bpy
import numpy as np
from mathutils.kdtree import KDTree

from effects.flow_chart import FLOW_CHART_ATTRIBUTE
from materials.shared.node_graph import active_socket
from materials.water import mesh_builders
from materials.water.surface_contact import LIFT_M, SurfaceProjector

WET_IMAGE = 'edge-wet-areas'
MASK_SIZE_PX = (8192, 256)       # along the edge x down the profile
WET_GAMMA = 1.45                  # full wet darkening of the base colour (wet-surfaces.md §4.1)
WET_ROUGHNESS_DROP = 0.24          # full wet roughness reduction (share of the dry roughness)
SEED = 2311
TIP_REACH_ABOVE_M = 0.08          # wetness falls off over this distance up and over the top
TIP_REACH_BELOW_M = 0.20          # ... and over this distance down the belly
HALO_ALONG_M = 0.035              # trickle halo half-width along the edge
HALO_DOWN_M = 0.03                # ... and along the flow: nearly round, so halos don't make profile strips
WET_RAMP = (0.15, 0.85)           # wetness from dry to fully wet: a wide ramp, so edges thin out
TIP_REACH_RANGE = (0.4, 1.6)      # the tip reach varies along the edge by this factor
TIP_REACH_CELL_M = 0.3            # ... over stretches of about this length
EDGE_NOISE_WEIGHT = 0.8
# Warp octaves (cell size, push along the edge, push down the profile): borders wander off the profile.
# The finest octave works at the halo's own width, so the straight halo sides along each trickle waver.
WARP_OCTAVES_M = ((0.4, 0.25, 0.12), (0.1, 0.06, 0.04), (0.035, 0.035, 0.015))
HALO_STRENGTH_RANGE = (0.3, 1.3)  # each halo's strength drifts along its trickle, so its sides narrow and break
HALO_STRENGTH_CELL_M = 0.05
DARKENING_SHARE = 0.15            # faint: at 0.4 a light surface reads flat matte grey
BEADS_PER_M2 = 900                # where the surface is fully wet
BEAD_RADIUS_MEDIAN_M = 0.001      # physical; x render_scale
BEAD_HEIGHT_SHARE = 0.45          # beads on wet porcelain sit flat: height / base radius


def box_blur(field, radius_rows, radius_columns, passes=3):
    """Separable box blur repeated to approximate a Gaussian."""
    for _ in range(passes):
        for axis, radius in ((0, radius_rows), (1, radius_columns)):
            if radius < 1:
                continue
            padded = np.concatenate([np.repeat(np.take(field, [0], axis), radius, axis), field,
                                     np.repeat(np.take(field, [-1], axis), radius, axis)], axis)
            summed = np.cumsum(padded, axis=axis)
            summed = np.concatenate([np.zeros_like(np.take(summed, [0], axis)), summed], axis)
            size = 2 * radius + 1
            field = (np.take(summed, np.arange(size, summed.shape[axis]), axis)
                     - np.take(summed, np.arange(0, summed.shape[axis] - size), axis)) / size
    return field


def smooth_noise(rng, rows, columns, cells_down, cells_along):
    coarse = rng.random((cells_down + 2, cells_along + 2))
    horizontal = np.array([np.interp(np.linspace(0, cells_along + 1, columns), np.arange(cells_along + 2), row)
                           for row in coarse])
    return np.array([np.interp(np.linspace(0, cells_down + 1, rows), np.arange(cells_down + 2), horizontal[:, i])
                     for i in range(columns)]).T


class SurfaceChart:
    """A surface with its flow chart (flow_chart.add_flow_chart) and the wet mask laid on it.

    camera_location picks the visible surface where hidden faces share chart coordinates with it.
    """

    def __init__(self, surface, matrix, layout, camera_location):
        self.camera_location = np.asarray(camera_location)
        self.world = np.array([matrix @ v.co for v in surface.data.vertices])
        chart = np.empty(len(self.world) * 3)
        surface.data.attributes[FLOW_CHART_ATTRIBUTE].data.foreach_get('vector', chart)
        chart = chart.reshape(-1, 3)
        self.along_m, self.profile_m = chart[:, 0], -chart[:, 2]
        self.top_m, self.bottom_m = layout['profile_top_m'], layout['profile_bottom_m']
        self.length_m = layout['length_m']
        self.faces = [list(face.vertices) for face in surface.data.polygons]
        self.tree = KDTree(len(self.world))
        for i, point in enumerate(self.world):
            self.tree.insert(point, i)
        self.tree.balance()

    def pixel(self, along_m, profile_m, rows, columns):
        column = np.clip(along_m / self.length_m * (columns - 1), 0, columns - 1)
        row = (profile_m - self.top_m) / (self.bottom_m - self.top_m) * (rows - 1)
        return row, column

    def nearest_chart(self, points):
        indices = np.array([self.tree.find(point)[1] for point in points])
        return self.along_m[indices], self.profile_m[indices]

    def wetness_at(self, mask, along_m, profile_m):
        """Wet-mask value at chart coordinates; 0 outside the mapped profile."""
        rows, columns = mask.shape
        row, column = self.pixel(along_m, profile_m, rows, columns)
        row, column = np.broadcast_arrays(row, column)
        inside = (row >= 0) & (row <= rows - 1)
        wetness = np.zeros(row.shape)
        wetness[inside] = mask[np.round(row[inside]).astype(int), np.round(column[inside]).astype(int)]
        return wetness

    @cached_property
    def triangles(self):
        """Fan-triangulated faces, their areas and outward unit normals (from the solid, not the stored
        winding: surface_contact.SurfaceProjector)."""
        owners = [index for index, face in enumerate(self.faces) for _ in range(len(face) - 2)]
        triangles = np.array([[face[0], face[i], face[i + 1]] for face in self.faces for i in range(1, len(face) - 1)])
        corners = self.world[triangles]
        cross = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
        areas = np.linalg.norm(cross, axis=1) / 2
        normals = cross / np.maximum(2 * areas, 1e-12)[:, None]
        return triangles, areas, normals * SurfaceProjector(self.world, self.faces).face_signs[owners][:, None]


def wet_field(chart, trickle_points, rows, columns):
    """1 where the surface is wet: tip proximity plus trickle halos, edges roughened and warped."""
    rng = np.random.default_rng(SEED)
    profile_m = np.linspace(chart.top_m, chart.bottom_m, rows)[:, None]
    # The tip term depends on the profile alone, so it would draw bands parallel to the profile;
    # its reach therefore varies along the edge.
    reach_share = TIP_REACH_RANGE[0] + np.diff(TIP_REACH_RANGE)[0] * smooth_noise(
        rng, 1, columns, 1, round(chart.length_m / TIP_REACH_CELL_M))
    reach_m = np.where(profile_m < 0, TIP_REACH_ABOVE_M, TIP_REACH_BELOW_M) * reach_share
    tip = np.exp(-(profile_m / reach_m) ** 2)
    along_m, trickle_profile_m = chart.nearest_chart(trickle_points)
    row, column = chart.pixel(along_m, trickle_profile_m, rows, columns)
    inside = (row >= 0) & (row <= rows - 1)
    halo = np.zeros((rows, columns))
    np.add.at(halo, (np.round(row[inside]).astype(int), np.round(column[inside]).astype(int)), 1.0)
    row_m = (chart.bottom_m - chart.top_m) / rows
    column_m = chart.length_m / columns
    halo = box_blur(halo, max(1, round(HALO_DOWN_M / row_m)), max(1, round(HALO_ALONG_M / column_m)))
    if halo.max() > 0:                                   # no trickle on the chart: tip term only
        halo = np.clip(halo / np.percentile(halo[halo > 0], 40), 0, 1)
    profile_span_m = chart.bottom_m - chart.top_m
    halo_strength = smooth_noise(rng, rows, columns, round(profile_span_m / HALO_STRENGTH_CELL_M),
                                 round(chart.length_m / HALO_STRENGTH_CELL_M))
    halo *= HALO_STRENGTH_RANGE[0] + np.diff(HALO_STRENGTH_RANGE)[0] * halo_strength
    # Edge noise with cells of about the same size in both directions (6 cm, then 2 cm), so the
    # borders do not line up with the profile.
    noise = .6 * smooth_noise(rng, rows, columns, round(profile_span_m / .06), round(chart.length_m / .06)) \
        + .4 * smooth_noise(rng, rows, columns, round(profile_span_m / .02), round(chart.length_m / .02))
    wetness = .95 * tip + .75 * halo + EDGE_NOISE_WEIGHT * (noise - .5)
    for cell_m, along_push_m, down_push_m in WARP_OCTAVES_M:
        wetness = warp(wetness, rng, row_m, column_m, chart, cell_m, along_push_m, down_push_m)
    value = np.clip((wetness - WET_RAMP[0]) / (WET_RAMP[1] - WET_RAMP[0]), 0, 1)
    return value * value * (3 - 2 * value)


def warp(field, rng, row_m, column_m, chart, cell_m, along_push_m, down_push_m):
    """Push every pixel of the field by a smooth random offset, so straight borders meander."""
    rows, columns = field.shape
    cells_down = max(1, round((chart.bottom_m - chart.top_m) / cell_m))
    cells_along = round(chart.length_m / cell_m)
    shift_rows = (2 * smooth_noise(rng, rows, columns, cells_down, cells_along) - 1) * down_push_m / row_m
    shift_columns = (2 * smooth_noise(rng, rows, columns, cells_down, cells_along) - 1) * along_push_m / column_m
    source_rows = np.clip(np.round(np.arange(rows)[:, None] + shift_rows), 0, rows - 1).astype(int)
    source_columns = np.clip(np.round(np.arange(columns)[None, :] + shift_columns), 0, columns - 1).astype(int)
    return field[source_rows, source_columns]


def mask_image(mask):
    image = bpy.data.images.get(WET_IMAGE) or bpy.data.images.new(WET_IMAGE, width=mask.shape[1],
                                                                   height=mask.shape[0], alpha=False)
    image.scale(mask.shape[1], mask.shape[0])
    image.colorspace_settings.name = 'Non-Color'
    image.pixels.foreach_set(np.dstack([mask, mask, mask, np.ones_like(mask)]).astype(np.float32).ravel())
    image.pack()
    return image


def _feed(tree, socket, constant_type):
    """The output feeding an input, or a new constant node holding its value."""
    if socket.links:
        return socket.links[0].from_socket
    constant = tree.nodes.new(constant_type)
    constant.outputs[0].default_value = socket.default_value
    return constant.outputs[0]


def wet_darkening(material, mask, chart):
    """Darken the surface material faintly where wet: base colour towards gamma WET_GAMMA, roughness down."""
    tree = material.node_tree
    attribute = tree.nodes.new('ShaderNodeAttribute')
    attribute.attribute_type, attribute.attribute_name = 'GEOMETRY', FLOW_CHART_ATTRIBUTE
    separate = tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(attribute.outputs['Vector'], separate.inputs[0])
    along = tree.nodes.new('ShaderNodeMath')
    along.operation = 'DIVIDE'
    along.inputs[1].default_value = chart.length_m
    tree.links.new(separate.outputs['X'], along.inputs[0])
    down = tree.nodes.new('ShaderNodeMapRange')          # chart z is minus the profile coordinate
    down.inputs['From Min'].default_value, down.inputs['From Max'].default_value = -chart.top_m, -chart.bottom_m
    tree.links.new(separate.outputs['Z'], down.inputs['Value'])
    uv = tree.nodes.new('ShaderNodeCombineXYZ')
    tree.links.new(along.outputs[0], uv.inputs['X'])
    tree.links.new(down.outputs['Result'], uv.inputs['Y'])
    texture = tree.nodes.new('ShaderNodeTexImage')
    texture.image, texture.extension = mask_image(mask), 'EXTEND'
    tree.links.new(uv.outputs[0], texture.inputs['Vector'])
    share = tree.nodes.new('ShaderNodeMath')
    share.operation, share.label = 'MULTIPLY', 'faint-wet-darkening'
    share.inputs[1].default_value = DARKENING_SHARE
    tree.links.new(texture.outputs['Color'], share.inputs[0])
    for shader in [node for node in tree.nodes if node.type == 'BSDF_PRINCIPLED']:
        base = _feed(tree, shader.inputs['Base Color'], 'ShaderNodeRGB')
        gamma = tree.nodes.new('ShaderNodeGamma')
        gamma.inputs['Gamma'].default_value = WET_GAMMA
        tree.links.new(base, gamma.inputs['Color'])
        mix = tree.nodes.new('ShaderNodeMix')
        mix.data_type = 'RGBA'
        tree.links.new(share.outputs[0], mix.inputs['Factor'])
        tree.links.new(base, active_socket(mix.inputs, 'A'))
        tree.links.new(gamma.outputs[0], active_socket(mix.inputs, 'B'))
        tree.links.new(active_socket(mix.outputs, 'Result'), shader.inputs['Base Color'])
        roughness = _feed(tree, shader.inputs['Roughness'], 'ShaderNodeValue')
        drop = tree.nodes.new('ShaderNodeMath')
        drop.operation = 'MULTIPLY_ADD'
        drop.inputs[1].default_value, drop.inputs[2].default_value = -WET_ROUGHNESS_DROP, 1.0
        tree.links.new(share.outputs[0], drop.inputs[0])
        wet_roughness = tree.nodes.new('ShaderNodeMath')
        wet_roughness.operation = 'MULTIPLY'
        tree.links.new(roughness, wet_roughness.inputs[0])
        tree.links.new(drop.outputs[0], wet_roughness.inputs[1])
        tree.links.new(wet_roughness.outputs[0], shader.inputs['Roughness'])


def bead_mesh(centres, normals, radii, sides=10, rings=4):
    """Flattened spherical caps on the surface, closed underneath."""
    polar = np.pi / 2 * np.arange(rings, -1, -1) / rings          # top down to the rim
    cap, cap_faces = mesh_builders.revolve(np.r_[np.c_[np.cos(polar), BEAD_HEIGHT_SHARE * np.sin(polar)], [[0, 0]]],
                                           sides)
    vertices, faces = [], []
    for centre, normal, radius in zip(centres, normals, radii):
        helper = np.array([0, 0, 1.]) if abs(normal[2]) < .9 else np.array([1., 0, 0])
        first_axis = np.cross(normal, helper)
        first_axis /= np.linalg.norm(first_axis)
        frame = np.stack([first_axis, np.cross(normal, first_axis), normal])
        faces.append(cap_faces + len(cap) * len(vertices))
        vertices.append(centre + normal * LIFT_M + radius * cap @ frame)
    if not vertices:
        return np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int32)
    return np.concatenate(vertices), np.concatenate(faces)


def scatter_beads(chart, mask, material, collection, render_scale):
    """Area-weighted points on the surface, kept where wet, as beaded drops."""
    rng = np.random.default_rng(SEED + 1)
    triangles, areas, normals = chart.triangles
    corners = chart.world[triangles]
    count = rng.poisson(areas.sum() * BEADS_PER_M2)
    chosen = rng.choice(len(triangles), count, p=areas / areas.sum())
    first, second = rng.random(count), rng.random(count)
    flip = first + second > 1
    first[flip], second[flip] = 1 - first[flip], 1 - second[flip]
    weights = np.c_[1 - first - second, first, second]
    points = np.einsum('ij,ijk->ik', weights, corners[chosen])
    along_m = np.einsum('ij,ij->i', weights, chart.along_m[triangles[chosen]])
    profile_m = np.einsum('ij,ij->i', weights, chart.profile_m[triangles[chosen]])
    keep = rng.random(count) < chart.wetness_at(mask, along_m, profile_m)
    radii = np.clip(rng.lognormal(np.log(BEAD_RADIUS_MEDIAN_M), .45, keep.sum()), .0003, .0027) * render_scale
    vertices, faces = bead_mesh(points[keep], normals[chosen][keep], radii)
    return mesh_builders.from_arrays('edge-wet-beads', vertices, faces, material, collection)


def add_wet_areas(surface, matrix, layout, trickles, water_material, camera_location, render_scale=1.0):
    """Wet mask from the tip and the trickles, faint darkening of the surface, beads on it.

    The darkening goes on a copy of the surface's material ('<name>-wet'): other objects sharing the
    original have no flow chart and would be stained.

    Returns the chart and mask (for wet_water_layer.add_wet_water_layer) and the bead object.
    """
    chart = SurfaceChart(surface, matrix, layout, camera_location)
    trickle_points = np.array([trickles.matrix_world @ trickles.data.vertices[i].co
                               for i in range(0, len(trickles.data.vertices), 25)])
    mask = wet_field(chart, trickle_points, MASK_SIZE_PX[1], MASK_SIZE_PX[0]).astype(np.float32)
    wet_material = surface.data.materials[0].copy()
    wet_material.name = surface.data.materials[0].name + '-wet'
    surface.data.materials[0] = wet_material
    wet_darkening(wet_material, mask, chart)
    beads = scatter_beads(chart, mask, water_material, trickles.users_collection[0], render_scale)
    return chart, mask, beads
