"""Build the joint surface of one chart and place its units."""
import numpy as np

from ..layout.joints import network
from .closures import core_mesh
from .mortar import fillet_mesh, mortar_mesh
from .upload import add_attribute, link_object, new_mesh


def joint_object(name, vertices, faces, surface):
    mesh = new_mesh(name, vertices, faces, surface)
    for field, value in (("unit-edge-mm", 0), ("arris", 0), ("mortar", 1)):
        add_attribute(mesh, field, np.full(len(vertices), value))
    link_object(name, mesh)


def build_section(chart, joint_material, place, radius_mm, fillet_material=None):
    """Build one chart; `place(chart, units)` adds the units. A cast `impression` surface has none to place."""
    layout = chart.layout
    if layout.treatment != "open":
        spans = network(layout)
        joint_object(chart.name+"-joints", *mortar_mesh(chart, spans, radius_mm/2), joint_material)
        if layout.treatment == "impression":
            return
        joint_object(chart.name+"-core", *core_mesh(chart), joint_material)
        if layout.profile == "tuckpointed":
            joint_object(chart.name+"-fillet", *fillet_mesh(chart, spans), fillet_material or joint_material)
    place(chart, layout.units)
