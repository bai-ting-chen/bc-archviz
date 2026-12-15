"""Closed mortar sections in transverse and outward millimetres."""
from dataclasses import dataclass
from math import sqrt

from .records import Point

FILLET_HALF_WIDTH_MM = 1


@dataclass(frozen=True)
class Section:
    """The visible backing trace and optional separate contrasting strip."""
    surface_mm: tuple[Point, ...]
    fillet_mm: tuple[Point, ...] = ()

    @property
    def backing_mm(self):
        """Close the exposed surface at the 12 mm fixture backing plane."""
        return self.surface_mm + ((self.surface_mm[-1][0], -12),
                                  (self.surface_mm[0][0], -12), self.surface_mm[0])


def section(profile, width_mm):
    """Sample a section from the negative to the positive side of a joint."""
    if width_mm <= 0:
        raise ValueError("A mortar section needs a positive width")
    half_mm = width_mm/2
    if profile in ("beaded", "concave"):
        relief_mm = 3 if profile == "beaded" else -3
        return Section(tuple((half_mm*i/16, relief_mm*sqrt(1-(i/16)**2))
                             for i in range(-16, 17)))
    if profile == "v":
        return Section(((-half_mm, 0), (0, -3), (half_mm, 0)))
    if profile == "tuckpointed":
        strip_mm = min(FILLET_HALF_WIDTH_MM, half_mm/2)
        return Section(((-half_mm, 0), (half_mm, 0)),
                       ((-strip_mm, 0), (-strip_mm, 2), (strip_mm, 2),
                        (strip_mm, 0), (-strip_mm, 0)))
    lower_mm, upper_mm = {"flush": (0, 0), "weathered": (0, -3),
                          "struck": (-3, 0), "raked": (-3, -3)}[profile]
    return Section(((-half_mm, lower_mm), (half_mm, upper_mm)))
