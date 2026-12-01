"""Walk over a closed surface mesh by a distance measured along the surface (references/materials/water/water-edge-drips.md §4.4).

Each walk is a straightest geodesic (Polthier and Schmies 1998). It runs straight inside a triangle. At an
edge it turns onto the next triangle as if the two were unfolded flat, so it crosses an arris with a point on
the arris. A walk that starts along an arris follows the arris instead (a straightest walk would zig-zag
across it). Water that spreads from a point (a drip's wetted back) covers the surface out to a set walk
length in every direction.
"""
import numpy as np

WELD_M = 1e-7                 # vertices closer than this are one vertex (Rhino meshes are split at face seams)
ON_POINT_M = 1e-6             # a point this close to a triangle or an edge lies on it
ARRIS_TURN_DEG = 20           # an edge where the normals turn more than this is an arris
ARRIS_BEND_LIMIT_DEG = 60     # a walk along an arris stops where the arris turns more than this
MIN_LIFT_COSINE = .2          # a lift off two faces is at most 1 / this times the lift off one
MAX_CROSSINGS = 400


class SurfaceWalker:
    """Triangles of a SurfaceProjector's mesh with welded edges, outward normals and arrises."""

    def __init__(self, projector):
        self.projector = projector
        keys = np.round(projector.points / WELD_M).astype(np.int64)
        _, first, welded = np.unique(keys, axis=0, return_index=True, return_inverse=True)
        self.points = projector.points[first]
        triangles, polygons = [], []
        for polygon, face in enumerate(projector.faces):
            for j in range(1, len(face) - 1):
                triangles.append([welded[face[0]], welded[face[j]], welded[face[j + 1]]])
                polygons.append(polygon)
        triangles, polygons = np.array(triangles).reshape(-1, 3), np.array(polygons)
        corners = self.points[triangles]
        normals = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
        lengths = np.linalg.norm(normals, axis=1)
        keep = lengths > 1e-14
        self.triangles = triangles[keep]
        self.normals = normals[keep] / lengths[keep, None] * projector.face_signs[polygons[keep]][:, None]
        corners = corners[keep]
        self.low, self.high = corners.min(axis=1), corners.max(axis=1)
        self.neighbours = self._neighbours()
        self.arrises = self._arrises()

    def _neighbours(self):
        """(T, 3): the triangle across edge i (corners i, i+1), or -1 on an open edge."""
        count = len(self.triangles)
        starts, ends = self.triangles, np.roll(self.triangles, -1, axis=1)
        keys = (np.minimum(starts, ends) * len(self.points) + np.maximum(starts, ends)).ravel()
        order = np.argsort(keys, kind='stable')
        neighbours = np.full(3 * count, -1)
        same = keys[order[1:]] == keys[order[:-1]]
        left, right = order[:-1][same], order[1:][same]
        neighbours[left], neighbours[right] = right // 3, left // 3
        return neighbours.reshape(count, 3)

    def _arrises(self):
        """Vertex -> [(other vertex, the vector that lifts a point on that edge a unit off both faces)]."""
        arrises = {}
        limit = np.cos(np.radians(ARRIS_TURN_DEG))
        for triangle, edge in zip(*np.nonzero(self.neighbours >= 0)):
            other = self.neighbours[triangle, edge]
            if triangle > other or self.normals[triangle] @ self.normals[other] > limit:
                continue
            start, end = self.triangles[triangle, edge], self.triangles[triangle, (edge + 1) % 3]
            lift = _lift_off_both(self.normals[triangle], self.normals[other])
            arrises.setdefault(start, []).append((end, lift))
            arrises.setdefault(end, []).append((start, lift))
        return arrises

    def _star(self, point):
        """Triangles that touch a surface point, with each one's wedge of directions at the point."""
        # Double precision throughout: the float BVH can miss long, thin triangles by more than ON_POINT_M.
        near = np.flatnonzero(np.all((self.low <= point + ON_POINT_M) & (self.high >= point - ON_POINT_M), axis=1))
        wedges = []
        for triangle in near:
            corners = self.points[self.triangles[triangle]]
            winding = _unit(np.cross(corners[1] - corners[0], corners[2] - corners[0]))
            if abs((point - corners[0]) @ winding) > ON_POINT_M:
                continue
            to_corners = corners - point
            at_corner = np.flatnonzero(np.linalg.norm(to_corners, axis=1) < ON_POINT_M)
            if len(at_corner):
                k = at_corner[0]
                first, last = to_corners[(k + 1) % 3], to_corners[(k + 2) % 3]
            else:
                inside = np.array([np.cross(corners[(i + 1) % 3] - corners[i], point - corners[i]) @ winding
                                   / np.linalg.norm(corners[(i + 1) % 3] - corners[i]) for i in range(3)])
                if np.any(inside < -ON_POINT_M):
                    continue
                on_edge = np.flatnonzero(inside < ON_POINT_M)
                if not len(on_edge):
                    first = _unit(to_corners[0])
                    return [dict(triangle=triangle, first=first, side=_unit(np.cross(winding, first)), angle=2 * np.pi)]
                k = on_edge[0]
                first, last = to_corners[(k + 1) % 3], to_corners[k]
            first, last = _unit(first), _unit(last)
            inward = corners.mean(axis=0) - point
            wedges.append(dict(triangle=triangle, first=first, last=last, side=_unit(inward - (inward @ first) * first),
                               angle=float(np.arccos(np.clip(first @ last, -1, 1)))))
        return _ordered(wedges)

    def start_directions(self, point, count):
        """`count` directions spread evenly over the surface angle at a point, starting on its sharpest arris;
        any other arris gets the nearest direction moved onto it. Returns (triangle, direction, on arris)."""
        wedges = self._star(point)
        turns = [np.degrees(np.arccos(np.clip(self.normals[w['triangle']] @ self.normals[wedges[i - 1]['triangle']], -1, 1)))
                 for i, w in enumerate(wedges)] if len(wedges) > 1 else [0.0]
        sharpest = int(np.argmax(turns))
        wedges, turns = wedges[sharpest:] + wedges[:sharpest], turns[sharpest:] + turns[:sharpest]
        bounds = np.cumsum([0.0] + [w['angle'] for w in wedges])
        # Off any plain edge: a walk that starts along an edge between two triangles zig-zags across it.
        angles = (np.arange(count) + (0 if turns[0] > ARRIS_TURN_DEG else .5)) * bounds[-1] / count
        on_arris = np.zeros(count, dtype=bool)
        for bound, turn in zip(bounds[:-1], turns):
            if turn > ARRIS_TURN_DEG:
                nearest = np.argmin(np.abs(angles - bound))
                angles[nearest], on_arris[nearest] = bound, True
        picks = []
        for angle, arris in zip(angles, on_arris):
            index = min(int(np.searchsorted(bounds, angle, side='right')) - 1, len(wedges) - 1)
            wedge, within = wedges[index], angle - bounds[index]
            picks.append((wedge['triangle'], _unit(np.cos(within) * wedge['first'] + np.sin(within) * wedge['side']), arris))
        return picks

    def walk_column(self, point, pick, length_m, blocked):
        """Walk from one of start_directions' picks: along the arris when it starts on one."""
        triangle, direction, arris = pick
        if arris:
            return self.walk_arris(point, direction, length_m)
        return self.walk(point, triangle, direction, length_m, blocked)

    def walk(self, point, triangle, direction, length_m, blocked):
        """Straightest walk of length_m from a point on a triangle. Stops early at an open edge or before a
        blocked triangle. Returns the path's points and each segment's lift (its triangle's outward normal)."""
        points, segments = [np.asarray(point, dtype=float)], []
        remaining_m = length_m
        for _ in range(MAX_CROSSINGS):
            corners = self.points[self.triangles[triangle]]
            edge, travel_m, crossing = _exit(corners, points[-1], direction, self.normals[triangle])
            segments.append(triangle)
            if travel_m >= remaining_m:
                points.append(points[-1] + remaining_m * direction)
                break
            points.append(crossing)
            remaining_m -= travel_m
            following = self.neighbours[triangle, edge]
            if following < 0 or blocked[following]:
                break
            direction = _unfold(direction, corners, edge, self.points[self.triangles[following]])
            triangle = following
        return np.array(points), self.normals[segments]

    def walk_arris(self, point, direction, length_m):
        """Follow the arris through a point for length_m, as far as it runs on without a sharp turn. Returns
        the path's points and each segment's lift (off both faces of its edge)."""
        points, lifts = [np.asarray(point, dtype=float)], []
        remaining_m, previous = length_m, None
        vertex = self._arris_vertex_at(points[0])
        for _ in range(MAX_CROSSINGS):
            here = points[-1]
            if vertex is not None:
                options = [(end, lift) for end, lift in self.arrises[vertex] if end != previous]
            else:          # the walk starts inside an arris edge
                options = [(end, lift) for start, ends in self.arrises.items() for end, lift in ends
                           if _on_segment(here, self.points[start], self.points[end])]
            best = max(options, key=lambda option: _unit(self.points[option[0]] - here) @ direction, default=None)
            if best is None or _unit(self.points[best[0]] - here) @ direction < np.cos(np.radians(ARRIS_BEND_LIMIT_DEG)):
                break
            target, lift = best
            step = self.points[target] - here
            step_m = np.linalg.norm(step)
            direction = step / step_m
            lifts.append(lift)
            if step_m >= remaining_m:
                points.append(here + remaining_m * direction)
                break
            points.append(self.points[target])
            remaining_m -= step_m
            previous, vertex = vertex, target
        if not lifts:
            return np.array([points[0], points[0]]), np.zeros((1, 3))
        return np.array(points), np.array(lifts)

    def _arris_vertex_at(self, point):
        """The arris vertex at a point, or None when the point lies inside an arris edge."""
        vertices = np.fromiter(self.arrises, dtype=np.int64)
        distances_m = np.linalg.norm(self.points[vertices] - point, axis=1)
        return int(vertices[np.argmin(distances_m)]) if distances_m.min() < ON_POINT_M else None

    @staticmethod
    def along_path(path_points, segment_lifts, distances_m):
        """Points at distances along a path and the vector that lifts each one a unit off every face it
        touches: a point where two segments meet is lifted off both."""
        steps = np.linalg.norm(np.diff(path_points, axis=0), axis=1)
        along = np.r_[0.0, np.cumsum(steps)]
        distances_m = np.minimum(distances_m, along[-1])
        index = np.clip(np.searchsorted(along, distances_m, side='right') - 1, 0, len(steps) - 1)
        share = (distances_m - along[index]) / np.maximum(steps[index], 1e-30)
        points = path_points[index] + share[:, None] * (path_points[index + 1] - path_points[index])
        lifts = segment_lifts[index].copy()
        for row, (i, s) in enumerate(zip(index, share)):
            if s <= 1e-9 and i > 0:
                lifts[row] = _lift_off_both(lifts[row], segment_lifts[i - 1])
            elif s >= 1 - 1e-9 and i + 1 < len(segment_lifts):
                lifts[row] = _lift_off_both(lifts[row], segment_lifts[i + 1])
        return points, lifts


def _unit(vector):
    return vector / max(np.linalg.norm(vector), 1e-30)


def _lift_off_both(first, second):
    """The shortest vector along the mean direction that lifts a point at least as far as either lift."""
    if not np.any(second):
        return first
    mean = _unit(_unit(first) + _unit(second))
    return mean * max(np.linalg.norm(first) / max(mean @ _unit(first), MIN_LIFT_COSINE),
                      np.linalg.norm(second) / max(mean @ _unit(second), MIN_LIFT_COSINE))


def _on_segment(point, start, end):
    along = end - start
    share = np.clip((point - start) @ along / max(along @ along, 1e-30), 0, 1)
    return np.linalg.norm(start + share * along - point) < ON_POINT_M


def _ordered(wedges):
    """Chain wedges so that each one starts where the previous one ends."""
    if len(wedges) <= 1:
        return wedges
    chain, rest = [wedges[0]], wedges[1:]
    while rest:
        end = chain[-1]['last']
        match = next(((wedge, flip) for wedge in rest for flip in (False, True)
                      if (wedge['last'] if flip else wedge['first']) @ end > 1 - 1e-6), None)
        if match is None:
            break
        wedge, flip = match
        rest.remove(wedge)
        if flip:
            first, last = wedge['last'], wedge['first']
            side = _unit(last - (last @ first) * first) if abs(last @ first) < 1 - 1e-9 else wedge['side']
            wedge = dict(wedge, first=first, last=last, side=side)
        chain.append(wedge)
    return chain


def _exit(corners, point, direction, normal):
    """Edge where a ray from a point in a triangle leaves it, the distance to it and the crossing point."""
    across = np.cross(normal, direction)
    best = (0, -np.inf, point)
    for i in range(3):
        start, end = corners[i], corners[(i + 1) % 3]
        start_side, end_side = (start - point) @ across, (end - point) @ across
        if start_side * end_side > 0 or start_side == end_side:
            continue
        crossing = start + start_side / (start_side - end_side) * (end - start)
        travel_m = (crossing - point) @ direction
        if travel_m > best[1]:
            best = (i, travel_m, crossing)
    edge, travel_m, crossing = best
    return edge, max(travel_m, 0.0), crossing


def _unfold(direction, corners, edge, next_corners):
    """Turn a direction over an edge onto the next triangle, keeping its angle to the edge."""
    start, end = corners[edge], corners[(edge + 1) % 3]
    along = _unit(end - start)
    away = start - corners[(edge + 2) % 3]
    away = _unit(away - (away @ along) * along)
    shared = {tuple(start), tuple(end)}
    opposite = next(c for c in next_corners if tuple(c) not in shared)
    into = opposite - start
    into = _unit(into - (into @ along) * along)
    return _unit((direction @ along) * along + max(direction @ away, 0.0) * into)
