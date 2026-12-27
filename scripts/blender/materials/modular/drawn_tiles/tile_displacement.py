"""Tile geometric displacement: switch a tile material between bump shading and true displacement.

Displacement moves the whole relief. The chosen mode and its objects are stored on the material so a structural rebuild applies exactly the same setting again.
"""
import json
import math


def use_displacement(mat, objects, pixel_size_px=1.0):
    """Opt into world-metre displacement using the shared adaptive subdivision helper."""
    from materials.displacement.displacement import enable_true_displacement
    if not math.isfinite(pixel_size_px) or pixel_size_px <= 0:
        raise ValueError('pixel_size must be positive and finite')
    tree = mat.node_tree
    disp = tree.nodes['TileDisplacement']
    out = next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
    tree.links.new(disp.outputs['Displacement'], out.inputs['Displacement'])
    mat.displacement_method = 'BOTH'
    tree.nodes['TileBump'].inputs['Strength'].default_value = 0
    store_displacement(mat, True, objects, pixel_size_px)
    for obj in objects:
        enable_true_displacement(obj, pixel_size_px)
    return mat


def store_displacement(mat, mode, objects, pixel_size_px):
    """Record the displacement mode and its objects so a structural rebuild re-applies exactly that."""
    settings = json.loads(mat['tile_surface_settings'])
    settings.update(displacement=mode, pixel_size_px=pixel_size_px,
                    displaced_objects=None if mode is False else [o.name for o in objects])
    mat['tile_surface_settings'] = json.dumps(settings)


def use_bump(mat):
    """Restore height bump shading and disconnect geometric displacement."""
    tree = mat.node_tree
    for node in tree.nodes:
        if node.type == 'OUTPUT_MATERIAL':
            for link in list(node.inputs['Displacement'].links):
                tree.links.remove(link)
    tree.nodes['TileBump'].inputs['Strength'].default_value = 1
    mat.displacement_method = 'BUMP'
    store_displacement(mat, False, (), json.loads(mat['tile_surface_settings']).get('pixel_size_px', 1.0))
    return mat   # adaptive-subdivision modifiers stay on the objects: remove them to drop the dicing cost
