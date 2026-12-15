"""Physical units and their visible rectangles in a developed surface."""
from dataclasses import dataclass
from fractions import Fraction
from hashlib import blake2b


def exact_mm(value):
    """Preserve decimal input and all subsequent ratios without binary round-off."""
    return value if isinstance(value, Fraction) else Fraction(str(value))


def normalize(record, *names):
    for name in names:
        object.__setattr__(record, name, exact_mm(getattr(record, name)))


Point = tuple[float, float]
Dimensions = tuple[float, float, float]


@dataclass(frozen=True)
class Face:
    """Visible footprint in chart axes, with stock dimensions in the same axes."""
    role: str
    left_mm: float
    bottom_mm: float
    right_mm: float
    top_mm: float
    nominal_mm: Dimensions
    rotation_deg: int = 0

    def __post_init__(self):
        normalize(self, "left_mm", "bottom_mm", "right_mm", "top_mm")
        object.__setattr__(self, "nominal_mm", tuple(map(exact_mm, self.nominal_mm)))

    @property
    def width_mm(self):
        return self.right_mm - self.left_mm

    @property
    def height_mm(self):
        return self.top_mm - self.bottom_mm

    @property
    def depth_mm(self):
        return self.nominal_mm[2]

    @property
    def actual_mm(self):
        return self.width_mm, self.height_mm, self.depth_mm

    @property
    def cut(self):
        return self.actual_mm != self.nominal_mm

    @property
    def center_mm(self):
        return self.left_mm + self.width_mm/2, self.bottom_mm + self.height_mm/2


@dataclass(frozen=True)
class Unit:
    """A physical piece can expose both a long and a short face."""
    key: str
    course: int
    faces: tuple[Face, ...]


@dataclass(frozen=True)
class Layout:
    """Surface domain, transverse gaps, elevation frame and left turns in plan."""
    units: tuple[Unit, ...]
    width_mm: float
    height_mm: float
    head_mm: float
    bed_mm: float
    profile: str = "flush"
    treatment: str = "filled"
    origin_mm: Point = (0, 0)
    tangent: Point = (1, 0)
    folds_mm: tuple[float, ...] = ()

    def __post_init__(self):
        normalize(self, "width_mm", "height_mm", "head_mm", "bed_mm")
        object.__setattr__(self, "folds_mm", tuple(map(exact_mm, self.folds_mm)))

    def point_mm(self, along_mm, up_mm):
        """Map a developed point into the drawing elevation."""
        x, y = self.origin_mm
        dx, dy = self.tangent
        return x + dx*along_mm - dy*up_mm, y + dy*along_mm + dx*up_mm

    def plan_point_mm(self, along_mm, inward_mm=0):
        """Walk the wall from its front, turning left at each fold."""
        x, y = 0, 0
        dx, dy = 1, 0
        start_mm = 0
        for fold_mm in self.folds_mm:
            if along_mm < fold_mm:
                break
            x += dx*(fold_mm - start_mm)
            y += dy*(fold_mm - start_mm)
            dx, dy = -dy, dx
            start_mm = fold_mm
        return x + dx*(along_mm-start_mm) - dy*inward_mm, y + dy*(along_mm-start_mm) + dx*inward_mm

    def plan_bounds_mm(self, face):
        """Project the face inward using its own segment normal at a fold."""
        center_mm = face.center_mm[0]
        x, y = self.plan_point_mm(center_mm)
        back_x, back_y = self.plan_point_mm(center_mm, face.depth_mm)
        half_x = face.width_mm/2 if x == back_x else 0
        half_y = face.width_mm/2 if y == back_y else 0
        return (min(x, back_x)-half_x, min(y, back_y)-half_y,
                max(x, back_x)+half_x, max(y, back_y)+half_y)


def variation(key, seed):
    """Return a stable unsigned 64-bit variation key, independent of traversal."""
    return int.from_bytes(blake2b(f"{seed}:{key}".encode(), digest_size=8).digest(), "big")
