"""Sample and test positions in Blender's perspective or orthographic camera frame."""
import numpy as np


class CameraView:
    """Blender's frame bounds, using axial depth in metres and positions in render pixels."""

    def __init__(self, scene):
        camera = scene.camera
        if camera.data.type not in ('PERSP', 'ORTHO'):
            raise ValueError('Drip camera tests require a perspective or orthographic camera')
        matrix = np.array(camera.matrix_world.normalized())
        self.location, self.rotation = matrix[:3, 3], matrix[:3, :3]
        self.perspective = camera.data.type == 'PERSP'
        self.clip_start_m, self.clip_end_m = camera.data.clip_start, camera.data.clip_end
        self.size_px = np.array([scene.render.resolution_x, scene.render.resolution_y])
        self.size_px = np.floor(self.size_px * scene.render.resolution_percentage / 100)
        corners = np.array(camera.data.view_frame(scene=scene))
        frame = corners[:, :2] / -corners[:, 2, None] if self.perspective else corners[:, :2]
        self.lower = frame.min(axis=0)
        self.span = frame.max(axis=0) - self.lower

    def _depth_bounds(self, near_m, far_m):
        near_m = max(near_m, self.clip_start_m)
        return near_m, max(near_m, min(far_m, self.clip_end_m))

    def _camera_coordinates(self, points):
        return (np.asarray(points) - self.location) @ self.rotation

    def frustum_volume_m3(self, near_m, far_m, margin):
        """Volume of the margin-expanded frame between two axial depths."""
        near_m, far_m = self._depth_bounds(near_m, far_m)
        area = np.prod(self.span) * (1 + 2 * margin) ** 2
        return area * ((far_m ** 3 - near_m ** 3) / 3 if self.perspective else far_m - near_m)

    def frustum_points(self, near_m, far_m, margin, count, rng):
        """Points uniformly sampled by volume through the margin-expanded frame."""
        near_m, far_m = self._depth_bounds(near_m, far_m)
        if self.perspective:
            distance_m = np.cbrt(rng.uniform(near_m ** 3, far_m ** 3, count))
        else:
            distance_m = rng.uniform(near_m, far_m, count)
        local_xy = self.lower + self.span * rng.uniform(-margin, 1 + margin, (count, 2))
        if self.perspective:
            local_xy *= distance_m[:, None]
        return np.c_[local_xy, -distance_m] @ self.rotation.T + self.location

    def pixels(self, points):
        """(x px, y px, axial depth m) of each world point."""
        local = self._camera_coordinates(points)
        distance_m = -local[:, 2]
        local_xy = local[:, :2]
        if self.perspective:
            local_xy = local_xy / np.maximum(distance_m[:, None], 1e-9)
        pixels = (local_xy - self.lower) / self.span * self.size_px
        return pixels[:, 0], pixels[:, 1], distance_m

    def _plane_distances(self, points, margin):
        """Signed distances up to a positive scale; inside is nonnegative on each plane."""
        local = self._camera_coordinates(points)
        distance_m = -local[:, 2]
        scale = distance_m[:, None] if self.perspective else 1
        lower = (self.lower - self.span * margin) * scale
        upper = (self.lower + self.span * (1 + margin)) * scale
        return np.c_[local[:, :2] - lower, upper - local[:, :2],
                     distance_m - self.clip_start_m, self.clip_end_m - distance_m]

    def segments_in_frame(self, starts, ends, margin):
        """True where the world segment intersects the frame after expanding each side by margin."""
        start_planes = self._plane_distances(starts, margin)
        end_planes = self._plane_distances(ends, margin)
        start_outside = start_planes < 0
        end_outside = end_planes < 0
        slope = end_planes - start_planes
        crossing = np.divide(-start_planes, slope, out=np.zeros_like(start_planes), where=slope != 0)
        enters = np.where(start_outside, crossing, 0).max(axis=1)
        exits = np.where(end_outside, crossing, 1).min(axis=1)
        return ~(start_outside & end_outside).any(axis=1) & (enters <= exits)
