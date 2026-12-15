"""Independent profile ordinates at the 33 section stations."""
import numpy as np


def expected_trace(profile):
    offsets_mm = np.linspace(-5, 5, 33)
    height_mm = {"flush": 0, "raked": -3, "weathered": -.3*(offsets_mm+5),
              "struck": .3*(offsets_mm-5), "v": .6*abs(offsets_mm)-3,
              "beaded": 3*np.sqrt(1-(offsets_mm/5)**2), "concave": -3*np.sqrt(1-(offsets_mm/5)**2),
              "tuckpointed": 0}[profile]
    return np.column_stack((offsets_mm, np.broadcast_to(height_mm, offsets_mm.shape)))
