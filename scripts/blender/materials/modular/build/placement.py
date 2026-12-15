"""Group physical pieces by their chart frame before choosing Blender instances."""
from bisect import bisect_right
from dataclasses import dataclass
from collections import defaultdict
from math import cos, radians, sin

import numpy as np

from ..layout.records import Layout


@dataclass(frozen=True)
class Chart:
    """A layout placed in the world; `below` names the chart it stands on."""
    name: str
    layout: Layout
    origin_mm: tuple = (0, 0, 0)
    slope_deg: float = 0
    below: str | None = None

    def point_mm(self, x, z, depth_mm=0):
        along_mm, inward_mm = self.layout.plan_point_mm(x, depth_mm)
        return self.plan_to_world_mm(along_mm, inward_mm, z)

    def plan_to_world_mm(self, along_mm, inward_mm, z):
        if not self.slope_deg:
            return self.origin_mm[0]+along_mm, self.origin_mm[1]+inward_mm, self.origin_mm[2]+z
        angle = radians(self.slope_deg)
        return (self.origin_mm[0]+along_mm,
                self.origin_mm[1]+inward_mm*cos(angle)+z*sin(angle),
                self.origin_mm[2]+z*cos(angle)-inward_mm*sin(angle))


def batches(chart, units):
    grouped = defaultdict(list)
    for unit in units:
        face = unit.faces[0]
        turns = bisect_right(chart.layout.folds_mm, face.center_mm[0])
        center_mm = np.array(chart.point_mm(*face.center_mm), dtype=float)
        grouped[turns].append((unit, center_mm))
    angle = radians(chart.slope_deg)
    tilt = np.array([[1, 0, 0], [0, cos(angle), sin(angle)], [0, -sin(angle), cos(angle)]])
    for turns, group in grouped.items():
        x, y = ((1, 0), (0, 1), (-1, 0), (0, -1))[turns % 4]
        yield tilt @ [[x, -y, 0], [y, x, 0], [0, 0, 1]], group
