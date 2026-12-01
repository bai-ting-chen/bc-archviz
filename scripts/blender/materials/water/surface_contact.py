"""How water meshes touch an opaque surface (references/materials/water/water-edge-drips.md §4.7).

Water never sits inside or flush against the surface: it is lifted by `LIFT_M` along the surface
normal, and the vertices that form its underside are made optically clear by the water material
(`water-clearness` = 1), so the water refracts only at its free surface, as real water on a wetted
surface does.

Outward normals come from the solid itself, not from the stored winding: imported Rhino surfaces are not
wound alike. A ray from each face along its normal crosses a closed surface an odd number of times when
the normal points inside; those faces are flipped. Turning normals towards the camera is not enough:
faces the camera cannot see (a roof top above a street-level camera) then point inside. The surface
must be closed (a solid or closed polysurface).
"""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

LIFT_M = 0.0001                 # water underside this far clear of the surface
MAX_RAY_CROSSINGS = 64          # a closed surface is crossed far fewer times
PARITY_RAY = np.array([.31, .17, .93]) / np.linalg.norm([.31, .17, .93])  # slanted: never along an axis-aligned face
UNDERSIDE_TOLERANCE_M = 0.00005  # vertices within this of the lift height count as underside
CLEARNESS_ATTRIBUTE = 'water-clearness'
THIN_WATER_SHARE = 0.63         # thin water on a light surface: at most this much water, or it reads as dark puddles


class SurfaceProjector:
    """Double-precision closest points on a world-space surface mesh, with a local BVH index.

    Float BVH projections on long, thin triangles at large coordinates can miss their own surface by a
    millimetre, so the point is re-projected in double precision onto the face the BVH found.
    """

    def __init__(self, points, faces):
        self.points = np.asarray(points, dtype=float)
        self.origin = self.points.mean(axis=0)
        self.faces = [list(face) for face in faces]
        self.tree = BVHTree.FromPolygons((self.points - self.origin).tolist(), self.faces)
        fans = [[[face[0], face[j], face[j + 1]] for j in range(1, len(face) - 1)] for face in self.faces]
        width = max(len(fan) for fan in fans)
        padded = np.array([fan + [fan[0]] * (width - len(fan)) for fan in fans])     # (faces, width, 3)
        self.triangles = self.points[padded]                                         # (faces, width, 3, 3)
        self.face_signs = self._outward_signs()

    def _outward_signs(self, step_m=1e-5):
        """+1 where a face's stored winding points out of the solid, -1 where it points in (ray parity)."""
        first = self.triangles[:, 0]
        normals = np.cross(first[:, 1] - first[:, 0], first[:, 2] - first[:, 0])
        normals /= np.maximum(np.linalg.norm(normals, axis=1), 1e-30)[:, None]
        starts = first.mean(axis=1) - self.origin + normals * step_m
        signs = np.ones(len(self.faces))
        for index, (start, normal) in enumerate(zip(starts, normals)):
            if self._crossings(start, normal, step_m) % 2:
                signs[index] = -1
        return signs

    def _crossings(self, start, direction, step_m=1e-5):
        """How many times a ray from a local-space point crosses the surface."""
        origin, direction, crossings = Vector(start), Vector(direction), 0
        for _ in range(MAX_RAY_CROSSINGS):
            hit = self.tree.ray_cast(origin, direction)
            if hit[0] is None:
                break
            crossings += 1
            origin = hit[0] + direction * step_m
        return crossings

    def inside(self, points):
        """True for world-space points inside the closed surface (ray parity, along a slanted ray that
        does not run along the faces of an axis-aligned model)."""
        return np.array([self._crossings(point, PARITY_RAY) % 2 == 1
                         for point in np.asarray(points, dtype=float) - self.origin], dtype=bool)

    @classmethod
    def from_object(cls, obj, matrix=None):
        matrix = obj.matrix_world if matrix is None else matrix
        return cls([matrix @ vertex.co for vertex in obj.data.vertices], [face.vertices for face in obj.data.polygons])

    def nearest(self, points, chunk=20000):
        """Closest surface points, outward unit normals and distances for (N, 3) points."""
        points = np.asarray(points, dtype=float)
        hits, normals, distances = (np.empty_like(points), np.empty_like(points), np.empty(len(points)))
        for first in range(0, len(points), chunk):
            part = slice(first, first + chunk)
            hits[part], normals[part], distances[part] = self._nearest(points[part])
        return hits, normals, distances

    def _nearest(self, points):
        face_ids = np.array([self.tree.find_nearest(point)[2] for point in (points - self.origin).tolist()])
        triangles = self.triangles[face_ids]
        first = triangles[:, :, 0]
        edge_a, edge_b = triangles[:, :, 1] - first, triangles[:, :, 2] - first
        normals = np.cross(edge_a, edge_b)
        squared = np.sum(normals * normals, axis=2)
        valid = squared > 1e-24
        safe = np.where(valid, squared, 1)
        query = points[:, None, :]
        projected = query - normals * (np.sum((query - first) * normals, axis=2) / safe)[:, :, None]
        delta = projected - first
        aa, ab, bb = (np.sum(edge_a * edge_a, axis=2), np.sum(edge_a * edge_b, axis=2), np.sum(edge_b * edge_b, axis=2))
        da, db = np.sum(delta * edge_a, axis=2), np.sum(delta * edge_b, axis=2)
        denominator = np.where(valid, aa * bb - ab * ab, 1)
        u, v = (da * bb - db * ab) / denominator, (db * aa - da * ab) / denominator
        inside = valid & (u >= 0) & (v >= 0) & (u + v <= 1)
        candidates = projected.copy()
        candidates[~inside] = np.inf
        alternatives = [candidates]
        for i, j in ((0, 1), (1, 2), (2, 0)):
            start = triangles[:, :, i]
            direction = triangles[:, :, j] - start
            length_squared = np.sum(direction * direction, axis=2)
            share = np.clip(np.sum((query - start) * direction, axis=2) / np.maximum(length_squared, 1e-24), 0, 1)
            candidate = start + share[:, :, None] * direction
            candidate[~valid] = np.inf
            alternatives.append(candidate)
        alternatives = np.stack(alternatives, axis=2)
        squared_distance = np.sum((alternatives - points[:, None, None, :]) ** 2, axis=3)
        best = np.argmin(squared_distance.reshape(len(points), -1), axis=1)
        face, column, row = best // 4, best % 4, np.arange(len(points))
        closest = alternatives[row, face, column]
        normal = normals[row, face] / np.sqrt(safe[row, face])[:, None] * self.face_signs[face_ids][:, None]
        return closest, normal, np.linalg.norm(closest - points, axis=1)


def keep_outside(points, projector, floor_m=LIFT_M, near_m=0.03):
    """Push points that cut into the surface (or lie closer than floor_m) out to floor_m, softly.

    Returns the moved points and a mask of the points that now form the water's underside.
    Points outside and farther than near_m from the surface are left alone (far parts of a stream); points
    inside are always pushed out, however deep.
    """
    points = np.asarray(points, dtype=float)
    hits, normals, distances = projector.nearest(points)
    signed = np.sum((points - hits) * normals, axis=1)
    near = (distances < near_m) | (signed < 0)
    # Soft maximum of (signed, floor_m): deep points land on the floor, points well above keep their place.
    width_m = floor_m / 2
    soft = floor_m + width_m * np.log1p(np.exp(np.clip((signed - floor_m) / width_m, -50, 50)))
    lift = np.where(near, np.maximum(soft - signed, 0), 0)
    moved = points + normals * lift[:, None]
    underside = near & (signed + lift <= floor_m + UNDERSIDE_TOLERANCE_M)
    return moved, underside
