"""Choose which simulated drops become geometry: those wide enough to cover a pixel, thinned out towards a zone's edge.

Numpy only (host python or Blender's). The others stay in the masks: they feed the veil and the fog. Method:
references/effects/condensation.md.
"""
import dataclasses

import numpy as np


def keep_drops(result, kept):
    """The result with only the drops where kept is True; tracks and falls stay as they are."""
    per_drop = {field.name: getattr(result, field.name)[kept] for field in dataclasses.fields(result)
                if isinstance(getattr(result, field.name), np.ndarray) and getattr(result, field.name).shape[:1] == result.x_m.shape
                and not field.name.startswith(("track_", "fall_"))}
    return dataclasses.replace(result, **per_drop)


def drops_wider_than_pixels(result, frame_matrix, camera_position_m, sensor_width_mm, focal_length_mm, frame_width_px, least_px):
    """The result with only the drops whose footprint is at least least_px pixels wide from the camera.
    frame_matrix is the surface frame's 4 x 4 world matrix; the pixel size grows with the distance to the camera.
    It is the on-axis value: towards the frame edge of a wide lens a drop is up to twice as wide on screen, so
    slightly fewer drops are kept there than show."""
    world = np.asarray(frame_matrix, np.float64)
    points = world[:3, :3] @ np.stack([result.x_m, result.y_m, np.zeros(result.x_m.size)]) + world[:3, 3:4]
    distance_m = np.linalg.norm(points - np.asarray(camera_position_m, np.float64)[:, None], axis=0)
    pixel_m = distance_m * sensor_width_mm / (focal_length_mm * frame_width_px)
    return keep_drops(result, 2.0 * result.radius_m >= least_px * pixel_m)


def thin_towards_edge(result, from_far_edge_m, fade_m, seed):
    """The result with fewer and fewer drops kept towards a zone's far edge, so its drop geometry ends gradually.
    from_far_edge_m is every drop's distance to that edge; a drop is kept with chance distance / fade_m (at most 1)."""
    kept = np.random.default_rng(seed).random(result.x_m.size) < np.clip(from_far_edge_m / fade_m, 0.0, 1.0)
    return keep_drops(result, kept)
