"""Mesh objects of a tiled wall: whole panels, broken ones, everything that leaks out of them, and what lies in the joints."""
import numpy as np

from materials.modular.breakage.broken_panel import broken_panels
from materials.modular.breakage.broken_piece import Breakage, GLAZE
from materials.modular.breakage.cement_material import cement_material
from materials.modular.breakage.clay_material import clay_material
from materials.modular.breakage.leak_stains import Leakage, stain_image
from materials.modular.panels.glazed_panel import LAYERS, glaze_material
from materials.modular.panels.hung_panels import panel_arrays
from materials.modular.panels.panel_joints import backing_arrays, grout_arrays, joint_material
from materials.shared.array_mesh import mesh_object


def hang_wall(panels, tones, damages=None, seed=1, layers=LAYERS, breakage=Breakage(), leakage=Leakage(),
              backing=None, grout=None, grout_recess_m=.002):
    """Objects of the wall of a HungPanels: whole and broken panels, backing, grout; `tones`: see glaze_material; `damages`: panel number -> Damage.

    With damages=None nothing is broken; `leakage` with amount 0 leaves the breaks dry.
    `backing`: material behind open joints, by default joint_material(); `grout`: material of filled joints, None leaves them open."""
    damages = damages or {}
    stains = stain_image(panels, damages, leakage, seed) if damages else None
    glaze = glaze_material(tones, layers=layers, stain_image=stains)
    whole = np.setdiff1d(np.arange(len(panels.quads)), list(damages))
    points, faces, attributes = panel_arrays(panels, whole)
    objects = [mesh_object("whole-panels", points, faces, [glaze], attributes)]
    if damages:
        points, faces, materials, attributes = broken_panels(panels, damages, breakage, seed)
        objects.append(mesh_object("broken-panels", points, faces, [glaze, clay_material(), cement_material(stains, (LAYERS | layers)["stains"])],
                                   attributes, materials, smooth=materials == GLAZE))
    objects.append(mesh_object("backing", *backing_arrays(panels), [backing or joint_material()], smooth=False))
    if grout:
        objects.append(mesh_object("grout", *grout_arrays(panels, grout_recess_m), [grout], smooth=False))
    return objects
