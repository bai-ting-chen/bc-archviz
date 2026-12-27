"""What lies in and behind the joints of hung panels: a dark backing for open joints, and grout for bedded tiles."""
import bpy
import numpy as np

from materials.shared.node_graph import NodeGraph

BACKING_DEPTH = 1.08        # behind the set-out, as a share of the panel's thickness: just behind the ceramic
SAME_EDGE_M = .002
UNDER_CERAMIC_M = .001      # grout runs so far under the edge of the ceramic
CORNERS = np.array([[0., 0.], [1., 0.], [1., 1.], [0., 1.]])


def _loop(panels, i, outside_m, behind_m):
    """Four corners round panel i, `outside_m` beyond its ceramic, `behind_m` behind its set-out."""
    size = np.array(panels.face_size(i))
    return panels.wall_points(i, *(CORNERS * (size + 2 * outside_m) - outside_m).T, behind_m)


def backing_arrays(panels):
    """Points and quads that close the wall behind all panels, also across the corners between them."""
    points = np.concatenate([_loop(panels, i, panels.fit.joint / 2, BACKING_DEPTH * panels.fit.thickness) for i in range(len(panels.quads))])
    faces = np.arange(len(points)).reshape(-1, 4)
    return points, np.concatenate([faces, _bridges(panels.quads, points, faces)])


def _bridges(quads, points, loops):
    """Quads between the `loops` (numbers of four points each) of two panels that share an edge but not a plane: at a hollow corner they would
    stand apart."""
    sides = {}
    for i, quad in enumerate(np.round(quads / SAME_EDGE_M).astype(np.int64)):
        for k in range(4):
            sides.setdefault(frozenset((tuple(quad[k]), tuple(quad[(k + 1) % 4]))), []).append((loops[i, k], loops[i, (k + 1) % 4]))
    pairs = [side for side in sides.values() if len(side) == 2 and np.linalg.norm(points[side[0][0]] - points[side[1][1]]) > 1e-4]
    return np.array([(b, a, d, c) for (a, b), (c, d) in pairs], int).reshape(-1, 4)


def grout_arrays(panels, recess_m):
    """Points and quads of the grout round every panel, `recess_m` below its face. It stays where a tile has broken away."""
    half, ring = panels.fit.joint / 2, np.array([[k, (k + 1) % 4, 4 + (k + 1) % 4, 4 + k] for k in range(4)])
    points = np.concatenate([np.concatenate([_loop(panels, i, half, recess_m), _loop(panels, i, -UNDER_CERAMIC_M, recess_m)]) for i in range(len(panels.quads))])
    outer = 8 * np.arange(len(panels.quads))[:, None] + np.arange(4)
    faces = [ring + 8 * i for i in range(len(panels.quads))]
    return points, np.concatenate([*faces, _bridges(panels.quads, points, outer)])


def joint_material(dark=(.030, .032, .030), pale=(.200, .205, .185), name="joint"):
    """Mostly `dark`, here and there filled with `pale` dirt, so that no two joints read alike. For grout give two close tones."""
    material = bpy.data.materials.new(name)
    graph = NodeGraph(material)
    position = graph.node("ShaderNodeNewGeometry", (-900, 0)).outputs["Position"]
    filled = graph.map_range(graph.noise_texture(position, 2.6, (-700, 0), detail=5.), .36, .60, (-450, 0), 0., 1., smooth=True)
    grain = graph.noise_texture(position, 700., (-700, -300), detail=3.)
    color = graph.mix((*dark, 1), (*pale, 1), filled, (-220, 0))
    shader = graph.node("ShaderNodeBsdfPrincipled", (200, 0), Roughness=.9)
    graph.link(graph.vector_math("SCALE", color, graph.map_range(grain, .3, .7, (-450, -300), .85, 1.15), (0, 0)), shader.inputs["Base Color"])
    graph.link(shader.outputs[0], graph.node("ShaderNodeOutputMaterial", (500, 0)).inputs[0])
    return material
