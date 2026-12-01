"""Check edge drips on a sharp kink, a smooth nose and a thin corrugated sheet
(references/materials/water/water-edge-drips.md; numbers in §4).

Run headless: blender -b --python-exit-code 1 --python edge_drips_check.py -- <output-folder>
Writes edge-drips-check.json and fails if any rule is broken.
"""
import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'blender'))
from materials.water import (drip_cones, drip_detachment, drip_line, drip_sites, edge_drips, mesh_builders,
                             motion_blur, surface_contact, surface_walk)
from materials.water.drip_params import EdgeDripParams

TOP_M, BOTTOM_M, DEPTH_M = 3.42, 3.18, 0.25     # the test band: top, underside height and depth
NOSE_RADIUS_M = 0.12
OUTWARD_XY = (1, -1)
TIP_LINE_OFFSET_M = 0.04     # the smooth case gets a tip line this far off the mesh
SPLIT_START_M = 0.005        # a tube starting this far off the surface is a split rope's second strand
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


def tube_triangles(ring_count, sides, capped=True):
    """Triangles of a ring tube, capped at both ends as mesh_builders.ring_tubes builds it."""
    index = np.arange(ring_count * sides).reshape(ring_count, sides)
    following = np.roll(index, -1, axis=1)
    quads = np.stack([index[:-1], following[:-1], following[1:], index[1:]], axis=-1).reshape(-1, 4)
    caps = [[ring[0], ring[j], ring[j + 1]] for ring in (index[0], index[-1]) for j in range(1, sides - 1)]
    return np.r_[quads[:, [0, 1, 2]], quads[:, [0, 2, 3]], caps if capped else np.zeros((0, 3), dtype=int)]


def crossing_facets(points, triangles, projector):
    """Water triangles that intersect the roof mesh."""
    water = BVHTree.FromPolygons((points - projector.origin).tolist(), triangles.tolist(), all_triangles=True)
    return len({face for face, _ in water.overlap(projector.tree)})


def check_attachment(kind, projector, sites, params, results):
    """Measure the wetted back, the collar against the actual solid, crossings and the cone's own size."""
    walker = surface_walk.SurfaceWalker(projector)
    rng = np.random.default_rng(params.seed)
    cap_distances_m, collar_gaps_m, spans = [], [], []
    top_face_vertices = crossings = 0
    for site in sites:
        raw, info = drip_cones.cone_rings(site, params, rng)
        rings = drip_cones.hang_cone(raw, walker, info)
        cap = rings[:info['cap_rings'] + 1].reshape(-1, 3)
        normals, distances_m = surface_distances(walker, cap)
        cap_distances_m.extend(distances_m)
        top_face_vertices += np.count_nonzero(normals[:, 2] > .5)
        contact = rings[info['cap_rings']]
        spans.append(np.linalg.norm(contact[:, None] - contact[None], axis=2).max() / (2 * info['top_radius_m']))
        # Air under the collar: a ray up from a collar vertex reaches the roof without passing the cone's
        # own wetted back (under the back there is water, however high the roof is above the vertex). Only
        # columns that hang from an underside: above a column that leaves a steep face or a nose, the roof
        # may overhang it, as it does a real drop.
        back = BVHTree.FromPolygons((cap - projector.origin).tolist(),
                                    tube_triangles(info['cap_rings'] + 1, drip_cones.SIDES, capped=False).tolist(),
                                    all_triangles=True)
        _, contact_normals, _ = projector.nearest(contact)
        flank = rings[info['cap_rings']:]
        depths_m = contact[:, 2] - flank[..., 2]
        in_collar = (depths_m >= 0) & (depths_m <= info['collar_depth_m']) & (contact_normals[:, 2] < -UNDERSIDE_NORMAL_Z)
        for vertex, depth_m in zip(flank[in_collar], depths_m[in_collar]):
            start = vertex - projector.origin
            hit, _, _, distance_m = projector.tree.ray_cast(start, (0, 0, 1), info['height_m'])
            if hit is None:
                continue
            back_hit, _, _, back_m = back.ray_cast(start, (0, 0, 1), info['height_m'])
            collar_gaps_m.append(distance_m - back_m if back_hit is not None else max(0., distance_m - depth_m))
        crossings += crossing_facets(rings.reshape(-1, 3), tube_triangles(len(rings), drip_cones.SIDES), projector)
    max_cap_m, min_cap_m = max(cap_distances_m), min(cap_distances_m)
    max_gap_m = max(collar_gaps_m, default=0.)
    rule(results, f'{kind}: wetted back on surface',
         .5 * surface_contact.LIFT_M <= min_cap_m and max_cap_m <= 2 * surface_contact.LIFT_M,
         min_mm=min_cap_m * 1000, max_mm=max_cap_m * 1000)
    rule(results, f'{kind}: collar follows surface', bool(collar_gaps_m) and max_gap_m <= ATTACHMENT_TOLERANCE_M,
         max_gap_mm=max_gap_m * 1000, upward_hits=len(collar_gaps_m))
    rule(results, f'{kind}: no cone facet crosses the roof', crossings == 0, facets=crossings)
    rule(results, f'{kind}: cones keep their size', min(spans) >= MIN_CONTACT_SPAN_SHARE,
         smallest_span_of_top_width=float(min(spans)))
    if kind == 'thin-corrugated':
        rule(results, f'{kind}: wetted back avoids sheet top', top_face_vertices == 0, vertices=int(top_face_vertices))


def check_profile(kind, band, results):
    started = time.perf_counter()
    detach = drip_detachment.detachment([band], OUTWARD_XY)
    if kind == 'smooth':      # a drawn tip line off the mesh, as a user's curve can be
        shift = np.r_[OUTWARD_XY, 0] / np.linalg.norm(OUTWARD_XY) * TIP_LINE_OFFSET_M
        detach = drip_detachment.detachment([band], OUTWARD_XY, tip_line=detach.tip + shift)
    rule(results, f'{kind}: profile classified', detach.kind == kind, found=detach.kind)
    projector = surface_contact.SurfaceProjector.from_object(band)
    params = EdgeDripParams(seed=3, render_scale=2.0, roof_backrun_m=.08)
    objects, sites, stats = edge_drips.edge_drips(detach, 0.2, projector, params, name=f'{kind}-drips')
    check_attachment(kind, projector, sites, params, results)
    tip_m = drip_line.arc_lengths(detach.tip)
    distances = np.array([site.distance_m for site in sites])
    rule(results, f'{kind}: drip spacing', np.diff(distances).min() >= params.min_spacing_m - 1e-9,
         minimum_mm=float(np.diff(distances).min() * 1000), sites=len(sites), edge_m=float(tip_m[-1]))
    points = np.array([site.point for site in sites])
    if kind == 'kink':
        start, segment = detach.tip[:-1], np.diff(detach.tip, axis=0)
        share = np.clip(np.sum((points[:, None] - start) * segment, axis=2) / np.sum(segment * segment, axis=1), 0, 1)
        to_arris = np.linalg.norm(points[:, None] - (start + share[..., None] * segment), axis=2).min(axis=1)
        rule(results, 'kink: every drip starts on the arris', to_arris.max() < .001, max_mm=float(to_arris.max() * 1000))
    else:
        counts = stats['regions']
        shares = np.array([counts[region] for region in drip_detachment.REGIONS]) / len(sites)
        rule(results, 'smooth: region shares', np.all(abs(shares - np.array(detach.shares)) <= 1.5 / len(sites)),
             shares=shares.round(3).tolist(), target=list(detach.shares))
    # Every water body is wound consistently and outward: an inside-out body refracts the wrong way.
    for key in ('streams', 'trickles', 'drops'):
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
        flipped = int(np.sum(mesh_builders._outward_loops(verts.reshape(-1, 3), loops, sizes) != loops))
        rule(results, f'{kind}: {key} wound outward', repeated == 0 and flipped == 0,
             repeated_directed_edges=repeated, corners_to_flip=flipped)
    stream_mesh = objects['streams'].data
    stream_points = np.array([vertex.co[:] for vertex in stream_mesh.vertices])
    stream_triangles = np.array([[polygon.vertices[0], polygon.vertices[j], polygon.vertices[j + 1]]
                                 for polygon in stream_mesh.polygons for j in range(1, len(polygon.vertices) - 1)])
    facets = crossing_facets(stream_points, stream_triangles, projector)
    rule(results, f'{kind}: no stream facet crosses the roof', facets == 0, facets=facets)
    # Water never inside the surface; trickles are clear underneath (cones keep a full-water back).
    for key in ('streams', 'trickles'):
        mesh = objects[key].data
        coordinates = np.array([vertex.co[:] for vertex in mesh.vertices])
        hits, normals, distances_m = projector.nearest(coordinates)
        signed = np.sum((coordinates - hits) * normals, axis=1)
        near = distances_m < .01
        # At a convex arris a clear point can lie in the plane of one face (signed 0): test for points
        # inside (negative) and for clearance from the surface separately.
        rule(results, f'{kind}: {key} outside the surface',
             signed[near].min() > -1e-5 and distances_m[near].min() >= surface_contact.LIFT_M * .5,
             most_inside_mm=float(signed[near].min() * 1000), closest_mm=float(distances_m[near].min() * 1000))
        if key == 'streams':
            continue
        clearness = np.zeros(len(coordinates))
        mesh.attributes[surface_contact.CLEARNESS_ATTRIBUTE].data.foreach_get('value', clearness)
        underside = near & (distances_m <= surface_contact.LIFT_M + surface_contact.UNDERSIDE_TOLERANCE_M * .5)
        cloudy = underside & (clearness < .999)
        rule(results, f'{kind}: {key} clear underneath', cloudy.sum() <= .002 * max(underside.sum(), 1),
             underside_vertices=int(underside.sum()), not_clear=int(cloudy.sum()),
             not_clear_distance_mm=np.percentile(distances_m[cloudy] * 1000, [0, 50, 100]).round(3).tolist()
             if cloudy.any() else [])
    # Streams hang plumb and end in a bulb; their sway stays in one plane (no corkscrew); no face stretches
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
    rule(results, f'{kind}: no stretched stream faces', lengths_m.max() < MAX_RING_STEP_M,
         longest_mm=float(lengths_m.max() * 1000), ring_in_stream=int(ring_in_stream),
         ends=flat[worst].round(4).tolist())
    breaks = first_rings[1:]
    # A split rope's second strand starts at the neck, off the surface; it and its sibling part sideways,
    # which is not a corkscrew, so the pair stays out of the planarity test.
    _, _, start_distances_m = projector.nearest(centres[first_rings])
    second_strands = np.flatnonzero(start_distances_m > SPLIT_START_M)
    split_tubes = set(second_strands) | set(second_strands - 1)
    walker = surface_walk.SurfaceWalker(projector)
    planar, bulbs, leans = [], [], []
    for tube, (first, stream_centres, stream_radii) in enumerate(zip(
            first_rings, np.split(centres, breaks), np.split(radii, breaks))):
        # A cone's first rings are its wetted back, lying on the surface: not part of the hanging water.
        hanging = 0
        while hanging < len(stream_centres) - 1 and surface_distances(
                walker, rings[first + hanging])[1].max() <= 3 * surface_contact.LIFT_M:
            hanging += 1
        stream_centres, stream_radii = stream_centres[hanging:], stream_radii[hanging:]
        if len(stream_centres) < 30:
            continue
        if tube not in split_tubes:
            lower = stream_centres[len(stream_centres) // 3:, :2]
            offsets = lower - lower.mean(axis=0)
            singular = np.linalg.svd(offsets, compute_uv=False)
            planar.append(singular[1] / max(singular[0], 1e-12))
        if len(stream_radii) > 150:                  # long ropes: thread from the middle, bulb at the end
            thread = np.median(stream_radii[len(stream_radii) // 2:int(len(stream_radii) * .7)])
            bulbs.append(stream_radii[-30:].max() / max(thread, 1e-12))
        leans.append(np.linalg.norm(stream_centres[-1, :2] - stream_centres[len(stream_centres) // 2, :2])
                     / max(stream_radii.max(), 1e-12))
    rule(results, f'{kind}: sway in one plane', np.percentile(planar, 90) < .35, p90=float(np.percentile(planar, 90)),
         streams_measured=len(planar), tubes=len(first_rings), split_tubes=len(split_tubes))
    rule(results, f'{kind}: streams end in a bulb', np.percentile(bulbs, 10) > 1.2, p10=float(np.percentile(bulbs, 10)))
    rule(results, f'{kind}: streams hang plumb', np.percentile(leans, 90) < 2.0, p90=float(np.percentile(leans, 90)))
    # Falling drops: velocity matches free fall from their origin.
    velocity = np.zeros(len(objects['drops'].data.vertices) * 3)
    objects['drops'].data.attributes['velocity'].data.foreach_get('vector', velocity)
    lowest = np.argmin(np.array([vertex.co[2] for vertex in objects['drops'].data.vertices]))
    speed = np.linalg.norm(velocity.reshape(-1, 3)[lowest])
    expected = motion_blur.fall_speed(0.0, TOP_M, 0.2)
    rule(results, f'{kind}: drop fall speed', 0.4 * expected < speed < 1.05 * expected,
         measured_m_s=float(speed), free_fall_from_top_m_s=float(expected))
    results[f'{kind}: stats'] = dict(stats, build_s=time.perf_counter() - started)


def main():
    output = Path(sys.argv[sys.argv.index('--') + 1]) if '--' in sys.argv else Path.cwd()
    output.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_homefile(use_empty=True)
    results = {}
    try:
        check_profile('kink', swept_band('kinked-band', kinked_profile()), results)
        check_profile('smooth', swept_band('smooth-band', smooth_profile()), results)
        sheet, arris = corrugated_sheet()
        projector = surface_contact.SurfaceProjector.from_object(sheet)
        sites = [drip_sites.Site(0., point, point, 'tip', 1., True, .004, .2)
                 for point in arris[[40, 48, 56]]]
        check_attachment('thin-corrugated', projector, sites, EdgeDripParams(seed=3, chain_rope_share=.9), results)
    finally:
        (output / 'edge-drips-check.json').write_text(json.dumps(results, indent=2, default=float))
    print(json.dumps({name: value['passed'] for name, value in results.items() if 'passed' in value}), flush=True)
    failed = [name for name, value in results.items() if value.get('passed') is False]
    if failed:
        raise AssertionError(', '.join(failed))


if __name__ == '__main__':
    main()
