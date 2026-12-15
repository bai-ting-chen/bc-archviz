"""Numeric layout fixtures shared by the plots and the acceptance checks."""
from materials.modular.layout.bonds import board_impressions, brick_panel, planks
from materials.modular.layout.courses import sloped_course
from materials.modular.layout.glass import glass_panels
from materials.modular.layout.paving import paving
from materials.modular.layout.wall import pier_wall


def fixtures():
    """Build independent layouts in a fixed display order."""
    panels = {bond: brick_panel(bond, 1410, 6)
              for bond in ("stretcher", "flemish", "english", "stack")}
    panels["pier"] = pier_wall(1550, 6)
    for role in ("soldier", "rowlock"):
        panels[role] = sloped_course(role, (0, 0), (960, 280))
    for pattern in ("herringbone", "basket-weave"):
        panels[pattern] = paving(pattern, 1100, 765)
    panels["random-planks"] = planks(2600, 6, seed=4)
    panels["boards"] = board_impressions(1600, 5)
    panels["glass-inner"], panels["glass-outer"] = glass_panels(6, 4, 1600)
    return panels
