"""Layout charts, transforms and large test walls."""
from dataclasses import replace
from math import cos, radians, sin

from materials.modular.layout.bonds import brick_panel
from materials.modular.layout.brick import Brick
from materials.modular.layout.courses import sloped_course
from materials.modular.layout.wall import pier_wall

from materials.modular.build.placement import Chart


def fixtures(name, stock=Brick(194, 92, 57, 12)):
    if name == "corner":
        front_mm = 1550
        wall = replace(pier_wall(front_mm, 12, stock), profile="flush")
        slope_deg = 12
        base_mm = stock.length_mm*cos(radians(slope_deg))
        projection_mm = stock.length_mm*sin(radians(slope_deg))
        soldier = sloped_course("soldier", (0, 0), (front_mm, 0), brick=stock)
        coping = sloped_course("rowlock", (0, 0), (front_mm, 0), brick=stock)
        return [Chart("plinth", soldier, (0, -projection_mm, 0), slope_deg),
                Chart("pier", wall, (0, 0, base_mm+stock.joint_mm), below="plinth"),
                Chart("coping", coping, (0, 0, base_mm+wall.height_mm+2*stock.joint_mm), below="pier")]
    width_mm, courses = {"panel": (1000, 15), "1k": (7700, 20),
                         "10k": (19250, 80), "50k": (38500, 200)}[name]
    panel = brick_panel("flemish", width_mm, courses, stock)
    return [Chart(name, replace(panel, profile="flush"))]
