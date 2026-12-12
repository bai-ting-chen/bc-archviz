"""Run the condensation simulation on the host and draw a flat preview, to judge the pattern before any render.

    python scripts/scene/condensation_simulate.py <output-folder> <name> [key=value ...]
    e.g.  ... _wip/simulation glass-v01 width_m=0.5 height_m=0.8 slide_radius_m=0.0034

Keys are the fields of effects.condensation_simulation.CondensationParams (a range as bead_radius_share=0.1,0.28); picture_scale=5 makes all the water
five times larger than life (a surface seen from across a room; references/effects/condensation.md steps 1-2).
Writes <output-folder>/<name>.npz (read it in Blender with condensation_simulation.load) and <name>.png
(fog grey, swept tracks darker the younger they are, running ones blue; drops light, beads amber, heads blue).
Run with the MCP venv python (numpy, Pillow).
"""
import os
import sys
import time

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "blender"))
from effects import condensation_simulation as simulation  # noqa: E402

PREVIEW_LONGEST_SIDE_PX = 4500


def draw(result, path):
    """Flat picture of the surface: fog grey, tracks darker the younger they are, drops as light discs."""
    params = result.params
    pixel_m = max(0.8 * params.smallest_radius_m, max(params.width_m, params.height_m) / PREVIEW_LONGEST_SIDE_PX)
    width_px, height_px = int(params.width_m / pixel_m), int(params.height_m / pixel_m)
    image = Image.new("RGB", (width_px, height_px), (118, 124, 130))
    pen = ImageDraw.Draw(image)

    def to_px(x_m, y_m):
        return x_m / pixel_m, height_px - y_m / pixel_m

    last_step = int(result.history[-1][0])
    for x_m, y_m, half_width_m, step, running in zip(result.track_x_m, result.track_y_m, result.track_half_width_m,
                                                     result.track_step, result.track_running):
        age = (last_step - step) / max(last_step, 1)
        shade = int(30 + 85 * min(1.0, 4.0 * age))
        colour = (shade // 2, shade // 2 + 40, shade + 60) if running else (shade, shade + 3, shade + 6)
        centre_x, centre_y = to_px(x_m, y_m)
        half_px = half_width_m / pixel_m
        pen.ellipse((centre_x - half_px, centre_y - half_px, centre_x + half_px, centre_y + half_px), fill=colour)
    order = np.argsort(result.radius_m)
    kind_colour = {0: (236, 240, 244), 1: (250, 214, 150), 2: (140, 200, 255)}
    for index in order:
        centre_x, centre_y = to_px(result.x_m[index], result.y_m[index])
        radius_px = result.radius_m[index] / pixel_m
        pen.ellipse((centre_x - radius_px, centre_y - radius_px, centre_x + radius_px, centre_y + radius_px),
                    fill=kind_colour[int(result.kind[index])], outline=(60, 66, 72))
    image.save(path)


def main(arguments):
    folder, name = arguments[0], arguments[1]
    params = simulation.CondensationParams()
    picture_scale = 1.0
    for argument in arguments[2:]:
        key, value = argument.split("=")
        if key == "picture_scale":
            picture_scale = float(value)
        else:
            current = getattr(params, key)
            if isinstance(current, bool):
                value = value == "True"
            elif isinstance(current, tuple):                 # a range such as bead_spacing_radii=3,9
                value = tuple(float(part) for part in value.split(","))
            else:
                value = type(current)(value)
            setattr(params, key, value)
    params = simulation.enlarged(params, picture_scale)
    started = time.time()
    result = simulation.simulate(params, report=print)
    seconds = time.time() - started
    os.makedirs(folder, exist_ok=True)
    simulation.save(result, os.path.join(folder, name + ".npz"))
    draw(result, os.path.join(folder, name + ".png"))
    tracks = int(result.track_id.max()) + 1 if result.track_id.size else 0
    print("%s: %d drops, %d tracks, %d falls, %.1f s" % (name, result.x_m.size, tracks, result.fall_x_m.size, seconds))
    radius_mm = 1000.0 * result.radius_m
    print("radius mm percentiles 5/50/95/99.9/max: %.2f %.2f %.2f %.2f %.2f" % tuple(np.percentile(radius_mm, [5, 50, 95, 99.9, 100])))


if __name__ == "__main__":
    main(sys.argv[1:])
