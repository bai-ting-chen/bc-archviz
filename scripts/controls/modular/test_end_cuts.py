import pytest

from materials.modular.layout.bonds import brick_panel
from materials.modular.layout.brick import Brick
from materials.modular.layout.coverage import measure
from materials.modular.layout.wall import pier_wall


@pytest.mark.parametrize("brick", [Brick(), Brick(194, 92, 57, 12), Brick(minimum_cut_mm=70)])
def test_free_ends(brick):
    for width_mm in (670, 1000, 1410, 1550):
        for layout in (brick_panel("flemish", width_mm, 2, brick), pier_wall(width_mm, 2, brick)):
            ends = [face for unit in layout.units for face in unit.faces
                    if face.left_mm == 0 or face.right_mm == layout.width_mm]
            assert min(face.width_mm for face in ends) >= (brick.minimum_cut_mm or brick.length_mm/4)
            clearance = measure(layout)
            assert clearance.excess_mm == clearance.shortfall_mm == clearance.overlap_mm == 0


def test_impossible_end():
    with pytest.raises(ValueError, match="minimum cut"):
        brick_panel("stack", 40, 1)
