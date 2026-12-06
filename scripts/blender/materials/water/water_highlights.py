"""Brighter highlights on falling water (references/materials/water/water-edge-drips.md §4.9): two large area
lights that light only the water, as a photographer lights rain.

Under an even overcast sky every drop mirrors the same dull grey, and threads and drops read grey on grey.
A bright patch of sky above the camera puts a white glint on the front of each drop and a core line down
each thread; one beyond the drops rims them from behind. Cycles links the lights to the given water
objects and hides the lights from the camera. The optional AgX look changes contrast across the scene.
Light the falling threads and drops only: lit rain over a bright sky turns into white specks, like snow, and lit
surface trickles into bright wires on the surface.
"""
import bpy
import numpy as np
from mathutils import Vector

LIGHT_SIZE_M = 8.0
LIGHT_POWER_W = 80000.0         # radiance, not distance, sets a glint's brightness: keep it with the size
FRONT_OFFSET_M = (3.0, 4.0)     # front light: behind the camera, above it
BACK_OFFSET_M = (8.0, 3.0)      # back light: beyond the drops, above them
CONTRAST_LOOK = 'AgX - High Contrast'


def water_highlights(scene, water_objects, subject_distance_m, contrast=True, name='water-highlight'):
    """Add the front and back lights for `water_objects` (edge_drips' streams and drops), the drops
    `subject_distance_m` in front of the scene camera; optionally the high-contrast view look. Returns the lights."""
    receivers = bpy.data.collections.new(name + '-receivers')
    for obj in water_objects:
        receivers.objects.link(obj)
    camera = scene.camera.matrix_world
    camera_point = np.array(camera.translation)
    view = -np.array(camera.to_3x3().col[2])
    subject = camera_point + subject_distance_m * view
    up = np.array([0.0, 0.0, 1.0])
    positions = dict(front=camera_point - FRONT_OFFSET_M[0] * view + FRONT_OFFSET_M[1] * up,
                     back=subject + BACK_OFFSET_M[0] * view + BACK_OFFSET_M[1] * up)
    lights = []
    for side, position in positions.items():
        data = bpy.data.lights.new(f'{name}-{side}', 'AREA')
        data.shape = 'DISK'
        data.size = LIGHT_SIZE_M
        data.energy = LIGHT_POWER_W
        light = bpy.data.objects.new(f'{name}-{side}', data)
        scene.collection.objects.link(light)
        light.location = Vector(position)
        light.rotation_euler = (Vector(subject) - Vector(position)).to_track_quat('-Z', 'Y').to_euler()
        light.visible_camera = False
        light.light_linking.receiver_collection = receivers
        lights.append(light)
    if contrast:
        scene.view_settings.look = CONTRAST_LOOK
    return lights
