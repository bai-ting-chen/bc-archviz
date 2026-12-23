"""Per-layer source choices and local default assets; missing-id logs are deduplicated per process."""
from effects.wear.layer_names import canonical_layer
from effects.wear.image_masks import asset_mask, mask_field
from effects.wear.procedural_patterns import procedural_field
from materials.shared.node_graph import active_socket

DEFAULT_SOURCES = {'grunge': 'hybrid', 'dried-marks': 'hybrid',
                   'chipping': 'hybrid', 'scratches': 'hybrid'}
DEFAULT_MASKS = {'grunge': ('uh4tfagc', 'Mask', 'grunge'),
                 'dried-vertical': ('tjwtbgvc', 'Roughness', 'window stains'),
                 'dried-up': ('uh4tdhic', 'Mask', 'stains'),
                 'scratches': ('vdekdjrc', 'Mask', 'scratched metal'),
                 'chipping': ('uh4tbdhc', 'Mask', 'stains')}
_missing_reported = set()


def report_missing(asset_id,search):
    """Log a named default's procedural fallback and Fab search once per missing id."""
    if asset_id not in _missing_reported:
        print('surface-wear: missing ' + asset_id + '; procedural fallback; Fab search: '
              + 'scripts/assets/fab_search.py <out.json> --query "' + search + '" --max-results 48 (match id '
              + asset_id + ')',flush=True)
        _missing_reported.add(asset_id)


def default_field(graph, kind, settings, vector, frame):
    """Load the layer's default mask, blend dried-mark zones, or use the procedural fallback."""
    kind = canonical_layer(kind)
    fallback = None
    def value(key, row):
        nonlocal fallback
        asset_id, map_name, search = DEFAULT_MASKS[key]
        mask = asset_mask(asset_id, map_name)
        if mask is not None:
            return mask_field(graph, mask, vector, frame, crossed=kind == 'scratches', row=row)
        report_missing(asset_id,search)
        if fallback is None:
            fallback = procedural_field(graph, kind, vector, settings.scale_m, settings.scratch_width_m, frame)
        return fallback
    if kind != 'dried-marks':
        return value(kind, 0)
    vertical = value('dried-vertical', 0)
    up = value('dried-up', 1)
    geometry = graph.node('ShaderNodeNewGeometry', (-1000, -7000), frame)
    normal = graph.node('ShaderNodeSeparateXYZ', (-800, -7000), frame)
    graph.link(geometry.outputs['Normal'], normal.inputs[0])
    zone = graph.map_range(normal.outputs['Z'], .25, .75, (-600, -7000), frame=frame,
                   smooth=True, label='dried marks up-facing zone')
    mix = graph.node('ShaderNodeMix', (-300, -7000), frame)
    mix.data_type = 'FLOAT'
    graph.link(zone, mix.inputs[0])
    graph.link(vertical, active_socket(mix.inputs, 'A'))
    graph.link(up, active_socket(mix.inputs, 'B'))
    return active_socket(mix.outputs, 'Result')
