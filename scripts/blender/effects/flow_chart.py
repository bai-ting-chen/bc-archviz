"""Flow chart of an edge surface: every vertex gets (distance along the edge, 0, -distance down the profile)
in metres, so masks can be painted in flow coordinates (references/effects/wet-surfaces.md §4.3).

The profile coordinate is 0 on the tip line, negative over the top, positive down towards the bottom edge.
It is read from one cross-section by height, so the profile is taken as constant along the edge and must
rise steadily from the bottom edge to the top: a smooth nose. A flat top or soffit, or a kinked profile,
collapses rows (not handled yet).
"""
import numpy as np
from mathutils.kdtree import KDTree

from materials.water import drip_line

FLOW_CHART_ATTRIBUTE = 'edge-flow-chart-m'
STATION_SPACING_M = 0.008


def add_flow_chart(surface, matrix, detach):
    """Write the chart onto the surface mesh; return its layout (lengths in metres)."""
    tip = detach.tip
    length_m = float(drip_line.arc_lengths(tip)[-1])
    stations_m = np.linspace(0, length_m, round(length_m / STATION_SPACING_M) + 1)
    stations = drip_line.sample_polyline(tip, stations_m)
    nearest = KDTree(len(stations))
    for index, point in enumerate(stations):
        nearest.insert((point[0], point[1], 0), index)
    nearest.balance()
    section = drip_line.profile_section(detach.contours, stations[len(stations) // 3])
    distance_m = drip_line.arc_lengths(section)
    distance_m -= distance_m[list(detach.contours).index(0.0)]
    world = np.array([matrix @ vertex.co for vertex in surface.data.vertices])
    along_m = np.array([stations_m[nearest.find((point[0], point[1], 0))[1]] for point in world])
    profile_m = np.interp(world[:, 2], section[::-1, 2], distance_m[::-1])
    attribute = (surface.data.attributes.get(FLOW_CHART_ATTRIBUTE)
                 or surface.data.attributes.new(FLOW_CHART_ATTRIBUTE, 'FLOAT_VECTOR', 'POINT'))
    attribute.data.foreach_set('vector', np.c_[along_m, np.zeros(len(world)), -profile_m].astype(np.float32).ravel())
    return dict(length_m=length_m, profile_top_m=float(distance_m[0]), profile_bottom_m=float(distance_m[-1]))
