"""Build jointed walls and floors from charts: instanced 3D units plus one continuous joint surface."""
from collections import defaultdict

from mathutils import Matrix
import numpy as np

from .closures import closures
from .jointed_section import build_section, joint_object
from .placement import batches
from .units import prototype, unit_mesh
from .upload import add_attribute, link_object, new_mesh

INSTANCED_FROM = 500      # units in one chart; fewer become separate linked objects that can be edited by hand


def place_units(chart, units, surface, radius_mm, seed, chips):
    """Place each unit as a linked copy of one of its seeded prototypes."""
    prototypes = defaultdict(list)
    for unit in units:
        prototypes[prototype(unit, True, seed)].append(unit)
    for index, (key, group) in enumerate(prototypes.items()):
        name = f"{chart.name}-unit-{index}"
        clean_mm, masks, points_mm, quads = unit_mesh(key, radius_mm, chips)
        mesh = new_mesh(name, points_mm, quads, surface)
        for label, values in masks.items():
            add_attribute(mesh, label, values)
        add_attribute(mesh, "rest-pos", clean_mm*.001)
        for batch_index, (rotation, batch) in enumerate(batches(chart, group)):
            orientation = Matrix(rotation.tolist()).to_euler()
            if len(chart.layout.units) < INSTANCED_FROM:
                for unit, center_mm in batch:
                    obj = link_object(f"{chart.name}-{unit.key}", mesh)
                    obj.rotation_euler, obj.location = orientation, center_mm*.001
                continue
            points = new_mesh(f"{name}-{batch_index}-points", [center for _, center in batch], [], None)
            parent = link_object(points.name, points)
            parent.instance_type = "VERTS"
            parent.show_instancer_for_render = parent.show_instancer_for_viewport = False
            parent["unit-keys"] = "|".join(unit.key for unit, _ in batch)
            child = link_object(f"{name}-{batch_index}", mesh)
            child.rotation_euler, child.parent = orientation, parent


def build_modular(charts, unit_material, joint_material, *, fillet_material=None,
                  radius_mm=2.5, seed=42, chips=True):
    """Build every chart and the bearing beds between charts that stand on each other; returns the unit count."""
    def place(chart, units):
        place_units(chart, units, unit_material, radius_mm, seed, chips)

    for chart in charts:
        build_section(chart, joint_material, place, radius_mm, fillet_material)
    for index, (vertices, faces) in enumerate(closures(charts)):
        joint_object(f"bearing-{index}", vertices, faces, joint_material)
    return sum(len(chart.layout.units) for chart in charts)
