"""Brick stock and bond dimensions in millimetres."""
from dataclasses import dataclass, replace

from .records import exact_mm, normalize
from .courses import Stock, course_faces, DEPTH_MM, HEIGHT_MM, LENGTH_MM, JOINT_MM


@dataclass(frozen=True)
class Brick:
    length_mm: float = LENGTH_MM
    depth_mm: float = DEPTH_MM
    height_mm: float = HEIGHT_MM
    joint_mm: float = JOINT_MM
    minimum_cut_mm: float | None = None
    bed_mm: float | None = None

    def __post_init__(self):
        normalize(self, "length_mm", "depth_mm", "height_mm", "joint_mm")
        if self.bed_mm is None:
            object.__setattr__(self, "bed_mm", self.joint_mm)
        normalize(self, "bed_mm")
        if self.minimum_cut_mm is not None:
            normalize(self, "minimum_cut_mm")

    @property
    def rise_mm(self):
        return self.height_mm + self.bed_mm

    @property
    def half_pitch_mm(self):
        return (self.length_mm + self.joint_mm)/2

    @property
    def stretcher(self):
        return Stock("stretcher", (self.length_mm, self.height_mm, self.depth_mm))

    @property
    def header(self):
        return Stock("header", (self.depth_mm, self.height_mm, self.length_mm))

    @property
    def closer(self):
        width_mm = (self.length_mm - self.depth_mm)/2 - self.joint_mm
        return Stock("closer", self.header.nominal_mm, width_mm)

    def row(self, stock, length_mm, course, start_mm=0, upright=False, protected_start=0, protected_end=0):
        length_mm = exact_mm(length_mm)
        faces = list(course_faces(stock, length_mm, course*self.rise_mm, self.joint_mm, start_mm))
        minimum_mm = self.length_mm/4 if self.minimum_cut_mm is None else self.minimum_cut_mm
        if not 0 < minimum_mm <= self.length_mm:
            raise ValueError("Incompatible minimum cut")
        for reverse, locked, opposite in ((False, protected_start, protected_end),
                                          (True, protected_end, protected_start)):
            if locked:
                continue
            if reverse:
                faces.reverse()
            if faces[0].cut and faces[0].width_mm < minimum_mm:
                limit = len(faces)-opposite
                eligible = faces[:limit]
                self._rebalance(eligible, minimum_mm, upright)
                faces[:limit] = eligible
            if reverse:
                faces.reverse()
        return faces

    def _rebalance(self, faces, minimum_mm, upright):
        """Replace a short end and the fewest neighbours that can supply stock."""
        stock_mm = faces[0].nominal_mm if upright else self.stretcher.nominal_mm
        for count in range(2, len(faces)+1):
            start_mm = min(faces[0].left_mm, faces[count-1].left_mm)
            end_mm = max(faces[0].right_mm, faces[count-1].right_mm)
            pieces = 1 if end_mm-start_mm <= stock_mm[0] else count
            width_mm = (end_mm-start_mm+self.joint_mm)/pieces-self.joint_mm
            if minimum_mm <= width_mm <= stock_mm[0]:
                cuts = []
                for index in range(pieces):
                    left_mm = start_mm + index*(width_mm+self.joint_mm)
                    right_mm = end_mm if index == pieces-1 else left_mm+width_mm
                    cuts.append(replace(faces[0], role="cut" if upright else "bat",
                                        left_mm=left_mm, right_mm=right_mm, nominal_mm=stock_mm))
                faces[:count] = cuts if faces[0].left_mm == start_mm else cuts[::-1]
                return
        raise ValueError("Course cannot accommodate minimum cut")
