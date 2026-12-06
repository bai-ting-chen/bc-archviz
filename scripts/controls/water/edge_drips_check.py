"""Check edge drips on a sharp kink, a smooth nose and a thin corrugated sheet
(references/materials/water/water-edge-drips.md; numbers in §4).

Run headless: blender -b --python-exit-code 1 --python edge_drips_check.py -- <output-folder>
Writes edge-drips-check.json and fails if any rule is broken.
"""
import json
import math
import sys
import time
import warnings
from pathlib import Path
from types import SimpleNamespace

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'blender'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from edge_drips_runtime_check import check_runtime
from materials.water import (drip_cones, drip_detachment, drip_drops, drip_line, drip_sites, drip_threads, edge_drips,
                             mesh_builders, motion_blur, slender_jet, surface_contact, surface_walk)
from materials.water.drip_params import EdgeDripParams

TOP_M, BOTTOM_M, DEPTH_M = 3.42, 3.18, 0.25     # the test band: top, underside height and depth
NOSE_RADIUS_M = 0.12
OUTWARD_XY = (1, -1)
TIP_LINE_OFFSET_M = 0.04     # the smooth case gets a tip line this far off the mesh
GROUND_M = TOP_M - 0.9      # a short fall keeps the solve quick; the drop columns still leave the solved depth
MAX_RING_STEP_M = 0.015      # an edge between neighbouring rings longer than this is a stretched face
ATTACHMENT_TOLERANCE_M = 0.0005
SHEET_THICKNESS_M = 0.003
UNDERSIDE_NORMAL_Z = 0.7     # a face whose outward normal points down more than this is an underside
MIN_CONTACT_SPAN_SHARE = 0.8   # contact line at least this share of the cone's top width across


def rounded_l_path():
    """Outer edge of a rounded L in plan, with the outward direction at each point."""
    corner = np.linspace(-math.pi / 2, 0, 65)
    outer = np.r_[[[0, 0]], np.c_[2.6 + .4 * np.cos(corner), .4 + .4 * np.sin(corner)], [[3, 2.4]]]
    outward = np.r_[[[0, -1]], np.c_[np.cos(corner), np.sin(corner)], [[1, 0]]]
    return outer, outward


def swept_band(name, profile):
    """Sweep a closed (inset, height) profile along the rounded L; outward-wound closed mesh."""
    outer, outward = rounded_l_path()
    vertices = [[*(point - direction * inset), height] for point, direction in zip(outer, outward) for inset, height in profile]
    width = len(profile)
    faces = [[i * width + j, i * width + (j + 1) % width, (i + 1) * width + (j + 1) % width, (i + 1) * width + j]
             for i in range(len(outer) - 1) for j in range(width)]
    faces += [list(range(width - 1, -1, -1)), list(range((len(outer) - 1) * width, len(vertices)))]
    return mesh_builders.from_arrays(name, vertices, faces, smooth=False, outward=True)


def kinked_profile():
    """Vertical outer face meeting the flat underside at a sharp arris."""
    return [(0.0, TOP_M), (0.0, BOTTOM_M), (DEPTH_M, BOTTOM_M), (DEPTH_M, TOP_M)]


def smooth_profile():
    """A quarter-circle nose over a flat top, running into the underside."""
    angles = np.linspace(-math.pi / 2, math.pi / 2, 129)
    nose = [(NOSE_RADIUS_M * (1 - math.cos(a)), (TOP_M + BOTTOM_M) / 2 + NOSE_RADIUS_M * math.sin(a)) for a in angles]
    return nose[::-1] + [(DEPTH_M, BOTTOM_M + .06), (DEPTH_M, TOP_M - .06)]


def corrugated_sheet():
    """Closed 3 mm sheet with a curved valley and an underside that rises inward."""
    across_m = np.linspace(-.12, .12, 97)
    underside_m = BOTTOM_M + .016 * (1 - np.cos(2 * np.pi * across_m / .12))
    vertices = [(x, y, z + rise_m) for x, z in zip(across_m, underside_m)
                for y, rise_m in ((0, 0), (.3, .135), (.3, .135 + SHEET_THICKNESS_M), (0, SHEET_THICKNESS_M))]
    faces = [[4 * i + j, 4 * (i + 1) + j, 4 * (i + 1) + (j + 1) % 4, 4 * i + (j + 1) % 4]
             for i in range(len(across_m) - 1) for j in range(4)]
    faces.extend([[0, 1, 2, 3], list(range(len(vertices) - 1, len(vertices) - 5, -1))])
    sheet = mesh_builders.from_arrays('corrugated-sheet', vertices, faces, smooth=False, outward=True)
    return sheet, np.asarray(vertices)[::4]


def rule(results, name, passed, **numbers):
    results[name] = dict(passed=bool(passed), **numbers)


def triangle_distance_m(triangles):
    """Shortest distance from the origin to any triangle, evaluated in double precision."""
    edges = np.roll(triangles, -1, axis=1) - triangles
    normals = np.cross(edges[:, 0], edges[:, 1])
    normal_lengths = np.linalg.norm(normals, axis=1)
    normals /= np.maximum(normal_lengths, 1e-30)[:, None]
    # The plane projection lies in the triangle when it is left of every directed edge.
    inward = np.sum(np.cross(edges, -triangles) * normals[:, None], axis=2)
    plane_distance = np.abs(np.sum(triangles[:, 0] * normals, axis=1))
    plane_distance[(normal_lengths == 0) | np.any(inward < 0, axis=1)] = np.inf
    edge_shares = np.clip(-np.sum(triangles * edges, axis=2) / np.maximum(np.sum(edges ** 2, axis=2), 1e-30), 0, 1)
    edge_distance = np.linalg.norm(triangles + edges * edge_shares[..., None], axis=2)
    return min(plane_distance.min(), edge_distance.min())


def surface_distances(walker, points):
    """Distances to the surface, checking nearby triangles in double precision where the BVH picks the
    wrong face on a narrow curved strip; and the normal of the face found."""
    _, normals, distances_m = walker.projector.nearest(points)
    triangles = walker.points[walker.triangles]
    for index in np.flatnonzero(distances_m > 2 * surface_contact.LIFT_M):
        point = points[index]
        reach_m = distances_m[index] + 1e-8
        nearby = np.all((walker.low <= point + reach_m) & (walker.high >= point - reach_m), axis=1)
        distances_m[index] = triangle_distance_m(triangles[nearby] - point)
    return normals, distances_m


def emitted_triangles(mesh):
    """Read Blender's tessellated faces and the mesh polygon that owns each triangle."""
    mesh.calc_loop_triangles()
    triangles = np.empty((len(mesh.loop_triangles), 3), dtype=np.int32)
    polygons = np.empty(len(triangles), dtype=np.int32)
    mesh.loop_triangles.foreach_get('vertices', triangles.ravel())
    mesh.loop_triangles.foreach_get('polygon_index', polygons)
    return triangles, polygons


def crossing_facets(points, triangles, projector):
    """Water triangles intersecting the roof, paired with the roof polygons they meet."""
    water = BVHTree.FromPolygons((points - projector.origin).tolist(), triangles.tolist(), all_triangles=True)
    return sorted(water.overlap(projector.tree))


def check_attachment(kind, projector, sites, solutions, params, results, stream_mesh=None):
    """Measure the cone's size, its wetted back, and roof clearance of its emitted triangles."""
    walker = surface_walk.SurfaceWalker(projector)
    if stream_mesh is None:
        ring_sets = []
    else:
        points = np.array([vertex.co[:] for vertex in stream_mesh.vertices])
        triangles, polygons = emitted_triangles(stream_mesh)
        end_caps = [face.index for face in stream_mesh.polygons if len(face.vertices) == drip_cones.SIDES]
        starts = np.r_[0, np.array(end_caps[1::2]) + 1]
    cap_distances_m, collar_gaps, spans, cone_bounds = [], [], [], []
    top_face_vertices = tube_index = 0
    for site, solution in zip(sites, solutions):
        axis_point = drip_threads.hanging_axis(site, solution, params, projector)
        raw, info, _ = drip_threads.thread_rings(site, solution, params, axis_point)
        if stream_mesh is None:
            rings = drip_cones.hang_cone(raw, walker, info)
            mesh = mesh_builders.ring_tubes('attachment-check', [rings]).data
            points = np.array([vertex.co[:] for vertex in mesh.vertices])
            triangles, polygons = emitted_triangles(mesh)
            first_vertex = 0
            ring_sets.append((points, triangles, polygons, len(info['reference'])))
        else:
            first_vertex = stream_mesh.polygons[end_caps[2 * tube_index]].vertices[0]
            first_vertex -= first_vertex % drip_cones.SIDES
            rings = points[first_vertex:first_vertex + raw.size // 3].reshape(raw.shape)
            cone_bounds.append((starts[tube_index], starts[tube_index + 1], len(info['reference'])))
            tube_index += 1 + len(solution.falling)
        cap_count = info['cap_rings'] + 1
        cap = rings[:cap_count].reshape(-1, 3)
        normals, distances_m = surface_distances(walker, cap)
        cap_distances_m.extend(distances_m)
        top_face_vertices += np.count_nonzero(normals[:, 2] > .5)
        contact = rings[cap_count - 1]
        spans.append(np.linalg.norm(contact[:, None] - contact[None], axis=2).max() / (2 * info['top_radius_m']))
        back_triangles = triangles - first_vertex
        back_triangles = back_triangles[(back_triangles >= 0).all(axis=1) & (back_triangles < len(cap)).all(axis=1)]
        back = BVHTree.FromPolygons((cap - projector.origin).tolist(), back_triangles.tolist(), all_triangles=True)
        flank = rings[cap_count - 1:len(info['reference'])]
        depths_m = contact[:, 2] - flank[..., 2]
        in_collar = (depths_m > 0) & (depths_m <= info['collar_depth_m'])
        for vertex in flank[in_collar]:
            start = vertex - projector.origin
            _, _, _, back_m = back.ray_cast(start, (0, 0, 1), info['height_m'])
            if back_m is None:
                continue
            hit, normal, roof_face, roof_m = projector.tree.ray_cast(start, (0, 0, 1), info['height_m'])
            if hit is not None and normal.z * projector.face_signs[roof_face] < -UNDERSIDE_NORMAL_Z:
                collar_gaps.append((roof_m - back_m, vertex.tolist()))
    max_cap_m, min_cap_m = max(cap_distances_m), min(cap_distances_m)
    rule(results, f'{kind}: wetted back on surface',
         .5 * surface_contact.LIFT_M <= min_cap_m and max_cap_m <= 2 * surface_contact.LIFT_M,
         min_mm=min_cap_m * 1000, max_mm=max_cap_m * 1000)
    collar_name = f'{kind}: collar follows surface'
    if collar_gaps:
        max_gap_m, worst_ray = max(collar_gaps)
        rule(results, collar_name, max_gap_m <= ATTACHMENT_TOLERANCE_M,
             max_gap_mm=max_gap_m * 1000, upward_hits=len(collar_gaps), worst_ray_m=worst_ray)
    else:
        results[collar_name] = dict(status='no-sample', upward_hits=0)
    rule(results, f'{kind}: cones keep their size', min(spans) >= MIN_CONTACT_SPAN_SHARE,
         smallest_span_of_top_width=float(min(spans)))
    if kind == 'thin-corrugated':
        rule(results, f'{kind}: wetted back avoids sheet top', top_face_vertices == 0, vertices=int(top_face_vertices))

    if stream_mesh is not None:
        parts = np.full(len(stream_mesh.polygons), 2, dtype=np.uint8)
        for first, end, cone_rings in cone_bounds:
            cone_end = first + (cone_rings - 1) * drip_cones.SIDES
            parts[first:cone_end] = 0
            parts[cone_end:end - 2] = 1
            parts[end - 2] = 0
            parts[end - 1] = 1
        meshes = [(points, triangles, parts[polygons])]
    else:
        meshes = [(points, triangles, ((polygons >= (cone_rings - 1) * drip_cones.SIDES)
                                      & (polygons != polygons.max() - 1)).astype(np.uint8))
                  for points, triangles, polygons, cone_rings in ring_sets]
    for part_index, part in enumerate(('cone', 'free thread', 'falling piece')):
        if stream_mesh is None and part_index == 2:
            continue
        hits, examples = 0, []
        for points, triangles, parts in meshes:
            overlaps = [(facet, roof) for facet, roof in crossing_facets(points, triangles, projector)
                        if parts[facet] == part_index]
            hits += len({facet for facet, _ in overlaps})
            if overlaps and not examples:
                facet, roof = overlaps[0]
                examples.append(dict(triangle=facet, roof_face=roof, vertices_m=points[triangles[facet]].tolist()))
        rule(results, f'{kind}: no {part} facet crosses the roof', hits == 0, facets=hits, first_hit=examples)


def check_profile(kind, band, results, streams='solved'):
    """Build drips on a swept band of the given profile kind with the given stream model and check them."""
    started = time.perf_counter()
    label = kind if streams == 'solved' else f'{kind} {streams}'
    params = EdgeDripParams(seed=3, render_scale=2.0, roof_backrun_m=.08, streams=streams)
    detach = drip_detachment.detachment([band], OUTWARD_XY, wrap=params.wrap)
    if kind == 'smooth':      # a drawn tip line off the mesh, as a user's curve can be
        shift = np.r_[OUTWARD_XY, 0] / np.linalg.norm(OUTWARD_XY) * TIP_LINE_OFFSET_M
        detach = drip_detachment.detachment([band], OUTWARD_XY, tip_line=detach.tip + shift, wrap=params.wrap)
    rule(results, f'{label}: profile classified', detach.kind == kind, found=detach.kind)
    projector = surface_contact.SurfaceProjector.from_object(band)
    objects, sites, stats = edge_drips.edge_drips(detach, GROUND_M, projector, params, name=f'{kind}-{streams}-drips')
    if streams == 'solved':
        check_attachment(kind, projector, sites, objects['threads'].solutions, params, results, objects['streams'].data)
    tip_m = drip_line.arc_lengths(detach.tip)
    distances = np.array([site.distance_m for site in sites])
    rule(results, f'{label}: drip spacing', np.diff(distances).min() >= params.min_spacing_m - 1e-9,
         minimum_mm=float(np.diff(distances).min() * 1000), sites=len(sites), edge_m=float(tip_m[-1]))
    points = np.array([site.point for site in sites])
    if kind == 'kink':
        start, segment = detach.tip[:-1], np.diff(detach.tip, axis=0)
        share = np.clip(np.sum((points[:, None] - start) * segment, axis=2) / np.sum(segment * segment, axis=1), 0, 1)
        to_arris = np.linalg.norm(points[:, None] - (start + share[..., None] * segment), axis=2).min(axis=1)
        rule(results, f'{label}: every drip starts on the arris', to_arris.max() < .001, max_mm=float(to_arris.max() * 1000))
    else:
        counts = stats['regions']
        shares = np.array([counts[region] for region in drip_detachment.REGIONS]) / len(sites)
        rule(results, f'{label}: region shares', np.all(abs(shares - np.array(detach.shares)) <= 1.5 / len(sites)),
             shares=shares.round(3).tolist(), target=list(detach.shares))
    # Every water body is wound consistently and outward, an inside-out body refracts the wrong way; trickles
    # alone are wound inward on purpose, for their glints (surface_trickles module notes).
    for key, facing in (('streams', 'outward'), ('trickles', 'inward'), ('drops', 'outward')):
        mesh = objects[key].data
        verts = np.empty(len(mesh.vertices) * 3)
        mesh.vertices.foreach_get('co', verts)
        loops = np.empty(len(mesh.loops), dtype=np.int64)
        mesh.loops.foreach_get('vertex_index', loops)
        sizes = np.empty(len(mesh.polygons), dtype=np.int64)
        mesh.polygons.foreach_get('loop_total', sizes)
        starts = np.cumsum(sizes) - sizes
        following = np.arange(len(loops)) + 1
        following[starts + sizes - 1] = starts
        directed = loops * len(mesh.vertices) + loops[following]
        repeated = len(directed) - len(np.unique(directed))
        if facing == 'inward':
            loops = loops[np.repeat(starts + starts + sizes - 1, sizes) - np.arange(len(loops))]
        flipped = int(np.sum(mesh_builders._outward_loops(verts.reshape(-1, 3), loops, sizes) != loops))
        rule(results, f'{label}: {key} wound {facing}', repeated == 0 and flipped == 0,
             repeated_directed_edges=repeated, corners_to_flip=flipped)
    if streams == 'drawn':
        stream_mesh = objects['streams'].data
        stream_points = np.array([vertex.co[:] for vertex in stream_mesh.vertices])
        stream_triangles, _ = emitted_triangles(stream_mesh)
        facets = len({facet for facet, _ in crossing_facets(stream_points, stream_triangles, projector)})
        rule(results, f'{label}: no stream facet crosses the roof', facets == 0, facets=facets)
    # Water never inside the surface; trickles are clear underneath (cones keep a full-water back).
    for key in ('streams', 'trickles'):
        mesh = objects[key].data
        coordinates = np.array([vertex.co[:] for vertex in mesh.vertices])
        hits, normals, distances_m = projector.nearest(coordinates)
        signed = np.sum((coordinates - hits) * normals, axis=1)
        near = distances_m < .01
        # At a convex arris a clear point can lie in the plane of one face (signed 0): test for points
        # inside (negative) and for clearance from the surface separately.
        rule(results, f'{label}: {key} outside the surface',
             signed[near].min() > -1e-5 and distances_m[near].min() >= surface_contact.LIFT_M * .5,
             most_inside_mm=float(signed[near].min() * 1000), closest_mm=float(distances_m[near].min() * 1000))
        if key == 'streams':
            continue
        clearness = np.zeros(len(coordinates))
        mesh.attributes[surface_contact.CLEARNESS_ATTRIBUTE].data.foreach_get('value', clearness)
        underside = near & (distances_m <= surface_contact.LIFT_M + surface_contact.UNDERSIDE_TOLERANCE_M * .5)
        cloudy = underside & (clearness < .999)
        rule(results, f'{label}: {key} clear underneath', cloudy.sum() <= .002 * max(underside.sum(), 1),
             underside_vertices=int(underside.sum()), not_clear=int(cloudy.sum()),
             not_clear_distance_mm=np.percentile(distances_m[cloudy] * 1000, [0, 50, 100]).round(3).tolist()
             if cloudy.any() else [])
    # Threads and pieces hang plumb (only gravity moves them once they leave the surface); no face stretches
    # between rings (a drip hung off the surface reaches back to it).
    rings = np.array([vertex.co[:] for vertex in objects['streams'].data.vertices]).reshape(-1, drip_cones.SIDES, 3)
    centres = rings.mean(axis=1)
    radii = np.linalg.norm(rings - centres[:, None], axis=2).mean(axis=1)
    edges = {tuple(sorted(edge.vertices)) for edge in objects['streams'].data.edges}
    sides = drip_cones.SIDES
    flat = rings.reshape(-1, 3)
    along = np.array([pair for pair in edges if pair[1] - pair[0] == sides])
    lengths_m = np.linalg.norm(flat[along[:, 0]] - flat[along[:, 1]], axis=1)
    worst = along[np.argmax(lengths_m)]
    first_rings = [0] + [ring + 1 for ring in range(len(rings) - 1) if (ring * sides, (ring + 1) * sides) not in edges]
    ring_in_stream = worst[0] // sides - max(first for first in first_rings if first <= worst[0] // sides)
    rule(results, f'{label}: no stretched stream faces', lengths_m.max() < MAX_RING_STEP_M,
         longest_mm=float(lengths_m.max() * 1000), ring_in_stream=int(ring_in_stream),
         ends=flat[worst].round(4).tolist())
    walker = surface_walk.SurfaceWalker(projector)
    leans = []
    for first, stream_centres, stream_radii in zip(first_rings, np.split(centres, first_rings[1:]),
                                                   np.split(radii, first_rings[1:])):
        # A cone's first rings are its wetted back, lying on the surface: not part of the hanging water.
        hanging = 0
        while hanging < len(stream_centres) - 1 and surface_distances(
                walker, rings[first + hanging])[1].max() <= 3 * surface_contact.LIFT_M:
            hanging += 1
        stream_centres, stream_radii = stream_centres[hanging:], stream_radii[hanging:]
        if len(stream_centres) >= 30:
            leans.append(np.linalg.norm(stream_centres[-1, :2] - stream_centres[len(stream_centres) // 2, :2])
                         / max(stream_radii.max(), 1e-12))
    rule(results, f'{label}: streams hang plumb', np.percentile(leans, 90) < 2.0, p90=float(np.percentile(leans, 90)),
         tubes=len(first_rings))
    # Check that the lowest drop falls within the shot-wide speed envelope.
    velocity = np.zeros(len(objects['drops'].data.vertices) * 3)
    objects['drops'].data.attributes['velocity'].data.foreach_get('vector', velocity)
    lowest = np.argmin(np.array([vertex.co[2] for vertex in objects['drops'].data.vertices]))
    speed = np.linalg.norm(velocity.reshape(-1, 3)[lowest])
    expected = motion_blur.fall_speed(0.0, TOP_M, GROUND_M)
    rule(results, f'{label}: drop fall speed', 0.4 * expected < speed < 1.05 * expected,
         measured_m_s=float(speed), free_fall_from_top_m_s=float(expected))
    results[f'{label}: stats'] = dict(stats, build_s=time.perf_counter() - started)


def check_dragged_drops(results):
    """A release above terminal speed decelerates, and the drag speed drives the drop's visible shape."""
    initial_m_s = 2.4
    terminal_m_s = drip_drops.terminal_speed_m_s(.2)
    release_m, release_speed_m_s = drip_drops.dragged_fall(initial_m_s, 0., .2)
    early_m, early_speed_m_s = drip_drops.dragged_fall(initial_m_s, .02, .2)
    late_m, late_speed_m_s = drip_drops.dragged_fall(initial_m_s, .1, .2)
    rule(results, 'drag: above-terminal release decays', release_m == 0. and release_speed_m_s == initial_m_s
         and 0. < early_m < late_m and terminal_m_s < late_speed_m_s < early_speed_m_s < initial_m_s,
         terminal_m_s=terminal_m_s, release_m_s=release_speed_m_s, early_m_s=early_speed_m_s,
         late_m_s=late_speed_m_s)

    diameter_m = .004
    volume_m3 = np.pi * diameter_m ** 3 / 6
    piece = slender_jet.Piece(np.array([9.99, 10.01]), np.full(2, initial_m_s), np.array([volume_m3]), time_s=.4)
    solution = slender_jet.JetSolution(1., None, shed=[piece])
    params = EdgeDripParams(column_drift_m_per_m=0., column_spread_m_per_m=0., drop_tilt_deg=0.)
    drop, = drip_threads.shed_drops(np.array([0., 0., 15.]), solution, 0., params, np.random.default_rng(3))
    drop['drift'] = np.array([1., 0.])
    drip_drops.assign_shapes([drop], params)
    bare = drip_drops.drop_mesh('drag-probe', [drop], None, None)
    smear = drip_drops.drop_mesh('drag-probe-smear', [drop], None, None, params.smear_s)
    _, speed_m_s = drip_drops.dragged_fall(initial_m_s, .6, 4.)
    velocity_m_s = np.array(smear.data.attributes['velocity'].data[0].vector)
    speed_uploaded_m_s = -velocity_m_s[2]
    extra_width_m = np.ptp([vertex.co.x for vertex in smear.data.vertices]) - np.ptp(
        [vertex.co.x for vertex in bare.data.vertices])
    bare_height_m = max(vertex.co.z for vertex in bare.data.vertices) - min(vertex.co.z for vertex in bare.data.vertices)
    smear_height_m = max(vertex.co.z for vertex in smear.data.vertices) - min(vertex.co.z for vertex in smear.data.vertices)
    vacuum_m_s = np.sqrt(2 * slender_jet.GRAVITY_M_S2 * drop['depth_m'])
    damping_s = (.5 * diameter_m) ** 2 / (5 * drip_drops.WATER_VISCOSITY_M2_S)
    wobble = drip_drops.WOBBLE_AMPLITUDE * np.exp(-.6 / damping_s)
    mean_ratio = 1 - (1 - drip_drops.equilibrium_axis_ratio(4.)) * (speed_m_s / drip_drops.terminal_speed_m_s(4.)) ** 2
    expected_ratio = np.clip(mean_ratio + wobble * abs(np.sin(drop['phase_rad'])), drip_drops.FLATTEST_AXIS_RATIO, 1.7)
    rule(results, 'drag: shed speed drives shape, breakup, velocity and smear',
         np.allclose(velocity_m_s, [speed_m_s, 0., -speed_m_s]) and np.isclose(drop['axis_ratio'], expected_ratio)
         and np.isclose(extra_width_m, speed_m_s * params.smear_s, atol=1e-6)
         and np.isclose(smear_height_m - bare_height_m, speed_m_s * params.smear_s, atol=1e-6)
         and drop['shape'] == 'oscillating'
         and drip_drops.air_weber_number(4., vacuum_m_s) > drip_drops.BAG_BREAKUP_WEBER,
         drag_m_s=speed_uploaded_m_s, vacuum_m_s=vacuum_m_s, axis_ratio=drop['axis_ratio'],
         sideways_m_s=float(velocity_m_s[0]), smear_m=smear_height_m - bare_height_m, sideways_smear_m=extra_width_m)


def check_hanging_axis_limit(results):
    """Bisection keeps a verified clear endpoint and an overlong ledge produces a warning."""
    class Ledge:
        points = np.array([[0., 0., 0.]])

        def __init__(self, edge_m):
            self.edge_m = edge_m

        def nearest(self, points):
            return points, np.tile([1., 0., 0.], (len(points), 1)), np.zeros(len(points))

        def inside(self, points):
            return (points[:, 2] < .95) & (points[:, 0] < self.edge_m)

    site = SimpleNamespace(point=np.array([0., 0., 1.]), contact_radius_m=.004)
    thread = SimpleNamespace(profile=lambda _: (np.array([0., .1]), np.array([.004, .004])))
    solution = SimpleNamespace(thread=thread, falling=[])
    params = EdgeDripParams()
    clear_ledge = Ledge(.035)
    clear = drip_threads.hanging_axis(site, solution, params, clear_ledge)
    probes = drip_cones.circle(clear - [0., 0., .1], .004 + drip_threads.AXIS_CLEARANCE_M)
    with warnings.catch_warnings(record=True) as reported:
        warnings.simplefilter('always')
        blocked = drip_threads.hanging_axis(site, solution, params, Ledge(.1))
    rule(results, 'axis: clear endpoint and warned bounded fallback',
         not clear_ledge.inside(probes).any() and clear[0] < drip_threads.AXIS_SEARCH_M
         and 0. < blocked[0] <= drip_threads.AXIS_SEARCH_M
         and any('could not clear' in str(item.message) for item in reported),
         clear_mm=1000 * clear[0], fallback_mm=1000 * blocked[0])


def main():
    output = Path(sys.argv[sys.argv.index('--') + 1]) if '--' in sys.argv else Path.cwd()
    output.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_homefile(use_empty=True)
    results = {}
    try:
        check_profile('kink', swept_band('kinked-band', kinked_profile()), results)
        check_profile('smooth', swept_band('smooth-band', smooth_profile()), results)
        check_profile('smooth', swept_band('smooth-band-drawn', smooth_profile()), results, streams='drawn')
        sheet, arris = corrugated_sheet()
        projector = surface_contact.SurfaceProjector.from_object(sheet)
        sites = [drip_sites.Site(0., point, point, 'tip', 1., 6e-6, .004) for point in arris[[40, 48, 56]]]
        thread = slender_jet.solve(slender_jet.JetConditions(.004, 6e-6, seed=3), .35)
        check_attachment('thin-corrugated', projector, sites, [thread] * len(sites), EdgeDripParams(seed=3), results)
        check_dragged_drops(results)
        check_hanging_axis_limit(results)
        check_runtime(results, rule, projector)
    finally:
        (output / 'edge-drips-check.json').write_text(json.dumps(results, indent=2, default=float))
    print(json.dumps({name: value['passed'] for name, value in results.items() if 'passed' in value}), flush=True)
    failed = [name for name, value in results.items() if value.get('passed') is False]
    if failed:
        raise AssertionError(', '.join(failed))


if __name__ == '__main__':
    main()
