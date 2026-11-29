"""Trace sharp outward arrises or down-outward normal contours on smooth convex nosings."""
import bmesh
import numpy as np
from mathutils import Vector


def _ordered_lines(segments, tolerance_m):
    """Weld segment endpoints and walk each non-branching connected chain."""
    positions = []
    adjacency = {}
    buckets = {}

    def vertex_id(point):
        key = tuple(np.floor(np.asarray(point) / tolerance_m).astype(int))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for index in buckets.get((key[0] + dx, key[1] + dy, key[2] + dz), ()):
                        if np.linalg.norm(positions[index] - point) <= tolerance_m:
                            return index
        index = len(positions)
        positions.append(np.asarray(point))
        buckets.setdefault(key, []).append(index)
        return index

    for start, end in segments:
        first, second = vertex_id(start), vertex_id(end)
        if first != second:
            adjacency.setdefault(first, set()).add(second)
            adjacency.setdefault(second, set()).add(first)
    if any(len(neighbours) > 2 for neighbours in adjacency.values()):
        raise ValueError('Arris branches; choose only the intended edge-band meshes')
    remaining = {tuple(sorted((first, second))) for first in adjacency for second in adjacency[first]}
    lines = []
    while remaining:
        endpoints = sorted(vertex for vertex in adjacency
                           if sum(tuple(sorted((vertex, other))) in remaining for other in adjacency[vertex]) == 1)
        current = endpoints[0] if endpoints else min(remaining)[0]
        chain = [current]
        while True:
            following = sorted(other for other in adjacency[current]
                               if tuple(sorted((current, other))) in remaining)
            if not following:
                break
            other = following[0]
            remaining.remove(tuple(sorted((current, other))))
            chain.append(other)
            current = other
        lines.append(np.asarray([positions[index] for index in chain]))
    return sorted(lines, key=lambda line: -arc_lengths(line)[-1])


def _sharp_segments(mesh, outward):
    segments = []
    for edge in mesh.edges:
        normals = [face.normal for face in edge.link_faces]
        bottom = any(normal.z < -0.7 for normal in normals)
        side = any(abs(normal.z) < 0.4 and normal.dot(outward) > 0.05 for normal in normals)
        if bottom and side and edge.is_convex and edge.calc_face_angle(0) >= np.deg2rad(30):
            segments.append([tuple(vertex.co) for vertex in edge.verts])
    return segments


def _normal_contour(mesh, outward, detach_angle_deg):
    """Intersect the interpolated outward-normal elevation with the chosen angle."""
    # End-cap normals must not pull the detachment line back underneath the nose.
    normals = {}
    for vertex in mesh.verts:
        normal = Vector((0, 0, 0))
        for loop in vertex.link_loops:
            if loop.face.normal.dot(outward) > 0.05:
                first = loop.link_loop_prev.vert.co - vertex.co
                second = loop.link_loop_next.vert.co - vertex.co
                normal += loop.face.normal * first.angle(second, 0)
        normals[vertex] = normal.normalized()
    convex_faces = {face for face in mesh.faces
                    if any(edge.is_convex and edge.calc_face_angle(0) > 0.001 for edge in face.edges)}
    faces = [face for face in convex_faces if face.normal.dot(outward) > 0.05]
    # Triangulate disposable copies only; normals retain the smooth pre-triangulation field.
    result = bmesh.ops.triangulate(mesh, faces=faces)
    triangles = result['faces']
    segments = []
    # A vertex lying exactly on the contour (a normal exactly at the angle) gives no sign change; offset it.
    sine = np.sin(np.deg2rad(detach_angle_deg)) + 1e-7
    for face in triangles:
        crossings = []
        for edge in face.edges:
            first, second = edge.verts
            first_value = normals[first].z + sine
            second_value = normals[second].z + sine
            if first_value * second_value < 0:
                fraction = first_value / (first_value - second_value)
                point = first.co.lerp(second.co, fraction)
                normal = normals[first].lerp(normals[second], fraction)
                if normal.dot(outward) > 0.05:
                    crossings.append(tuple(point))
        if len(crossings) == 2:
            segments.append(crossings)
    return segments


def lowest_outward_arris(objects, outward_direction, *, world_matrices=None,
                         join_tolerance_m=0.0002, detach_angle_deg=45.0):
    """Return ordered outward detachment lines, preferring a sharp arris over a smooth nose.

    Supply one world matrix per object for collection instances. Curved corners retain
    their mesh tessellation. The direction selects a facing half of the perimeter;
    separate opposed edges need separate calls. Outward means away from the canopy
    interior, not toward the lowest lip. Smooth convex noses use the surface-normal
    elevation `detach_angle_deg` below horizontal. Meshes need outward face winding.
    """
    objects = list(objects)
    matrices = list(world_matrices) if world_matrices is not None else [obj.matrix_world for obj in objects]
    outward = Vector((outward_direction[0], outward_direction[1], 0)).normalized()
    segments = []
    for obj, matrix in zip(objects, matrices):
        mesh = bmesh.new()
        mesh.from_mesh(obj.data)
        bmesh.ops.transform(mesh, matrix=matrix, verts=list(mesh.verts))
        bmesh.ops.remove_doubles(mesh, verts=list(mesh.verts), dist=join_tolerance_m)
        mesh.normal_update()
        # Mirrored collection instances reverse transformed face winding.
        if matrix.determinant() < 0:
            bmesh.ops.reverse_faces(mesh, faces=list(mesh.faces))
            mesh.normal_update()
        sharp = _sharp_segments(mesh, outward)
        segments.extend(sharp or _normal_contour(mesh, outward, detach_angle_deg))
        mesh.free()
    return _ordered_lines(segments, join_tolerance_m)


def arc_lengths(polyline):
    """Cumulative world-space arc lengths in metres, starting at zero."""
    return np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(polyline, axis=0), axis=1))]


def nosing_profile(objects, outward_direction, *, world_matrices=None, tip_line=None,
                   angles_deg=(1, 5, 10, 15, 25, 35, 45, 55, 65, 75, 85),
                   top_angles_deg=()):
    """Return ordered normal-angle contours from the outward tip to the inner bottom.

    A supplied tip polyline resolves a horizontal-normal plateau or an exact design
    line. Otherwise the zero-degree normal contour defines the tip. The bottom is
    the sharp inward-facing arris. Sharp outward arrises collapse the profile.
    """
    objects = list(objects)
    matrices = list(world_matrices) if world_matrices is not None else [obj.matrix_world for obj in objects]
    contours = {}
    for angle_deg in ((0,) if tip_line is None else ()) + tuple(angles_deg):
        lines = lowest_outward_arris(objects, outward_direction, world_matrices=matrices,
                                     detach_angle_deg=angle_deg)
        if not lines:
            raise ValueError(f'No nosing contour at {angle_deg} degrees')
        # Nearly horizontal normals also occur on disconnected inner trim fragments.
        # The continuous outside band is the longest connected contour.
        contours[float(angle_deg)] = lines[0]
    if tip_line is not None:
        contours[0.0] = np.asarray(tip_line)
    first_angle = float(angles_deg[0])
    if all(np.array_equal(contours[float(angle)], contours[first_angle]) for angle in angles_deg):
        # Angle-independent extraction means the sharp outward arris won every query.
        return {0.0: contours[first_angle], 90.0: contours[first_angle]}
    inward = [-value for value in outward_direction]
    bottom = lowest_outward_arris(objects, inward, world_matrices=matrices)
    if not bottom:
        raise ValueError('No inner bottom edge')
    contours[90.0] = bottom[0]
    for angle_deg in top_angles_deg:
        lines = lowest_outward_arris(objects, outward_direction, world_matrices=matrices,
                                     detach_angle_deg=angle_deg)
        if not lines:
            raise ValueError(f'No roof-top contour at {angle_deg} degrees')
        contours[float(angle_deg)] = lines[0]
    return dict(sorted(contours.items()))


def profile_section(contours, tip_point):
    """Cross the contours at the nearest plan position to a sampled tip point."""
    section = []
    for line in contours.values():
        first = line[:-1]
        segment = np.diff(line, axis=0)
        squared_length = np.sum(segment[:, :2] ** 2, axis=1)
        fraction = np.clip(np.sum((tip_point[:2] - first[:, :2]) * segment[:, :2], axis=1)
                           / np.maximum(squared_length, 1e-20), 0, 1)
        candidates = first + fraction[:, None] * segment
        nearest = np.argmin(np.linalg.norm(candidates[:, :2] - tip_point[:2], axis=1))
        section.append(candidates[nearest])
    return np.asarray(section)


def sample_polyline(polyline, distances_m):
    """Interpolate world points at distances along the polyline in metres."""
    lengths_m = arc_lengths(polyline)
    return np.stack([np.interp(distances_m, lengths_m, polyline[:, axis]) for axis in range(3)], axis=-1)


def along_edge(tip, distance_m):
    """Horizontal unit direction along a tip polyline at an arc length."""
    near = sample_polyline(tip, np.clip([distance_m - .01, distance_m + .01], 0, arc_lengths(tip)[-1]))
    direction = near[1] - near[0]
    direction[2] = 0
    return direction / np.linalg.norm(direction)
