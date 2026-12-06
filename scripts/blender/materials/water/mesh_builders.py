"""Water meshes: closed sheets, string tubes, drop spheroids and bubble domes."""
from functools import lru_cache
from itertools import chain

import bpy
import numpy as np


def _finish(me, material, smooth=True):
    if material is not None:
        me.materials.append(material)
    if len(me.polygons):
        me.polygons.foreach_set('use_smooth', np.full(len(me.polygons), smooth, dtype=bool))
    me.update()
    return me


def _link(name, me, collection):
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


def _mesh_from_loops(name, verts, loops, sizes):
    """Mesh data from vertices (N, 3), the face corners in order (loops) and each face's corner count."""
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts))
    me.vertices.foreach_set('co', np.asarray(verts, np.float32).ravel())
    me.loops.add(len(loops))
    me.loops.foreach_set('vertex_index', np.asarray(loops, np.int32))
    me.polygons.add(len(sizes))
    me.polygons.foreach_set('loop_start', (np.cumsum(sizes) - sizes).astype(np.int32))
    me.polygons.foreach_set('loop_total', np.asarray(sizes, np.int32))
    me.update(calc_edges=True)
    return me


def _outward_loops(verts, loops, sizes):
    """Face corners with every closed island wound outward, by its signed volume.

    Islands are vertex sets joined by faces (label propagation with pointer jumping). Each island's volume
    is taken relative to one of its own vertices, to avoid cancellation at large world coordinates. The
    faces of an island must already be wound consistently with each other.
    """
    verts = np.asarray(verts, float)
    starts = np.cumsum(sizes) - sizes
    face_of_loop = np.repeat(np.arange(len(sizes)), sizes)
    label = np.arange(len(verts))
    while True:
        face_label = np.minimum.reduceat(label[loops], starts)
        joined = label.copy()
        np.minimum.at(joined, loops, face_label[face_of_loop])
        while not np.array_equal(joined, joined[joined]):
            joined = joined[joined]
        if np.array_equal(joined, label):
            break
        label = joined
    fan_face = np.repeat(np.arange(len(sizes)), sizes - 2)
    fan_corner = np.arange(len(fan_face)) - np.repeat(np.cumsum(sizes - 2) - (sizes - 2), sizes - 2) + 1
    first = loops[starts[fan_face]]
    second, third = loops[starts[fan_face] + fan_corner], loops[starts[fan_face] + fan_corner + 1]
    island = label[first]
    origin = verts[island]
    volume = np.einsum('ij,ij->i', verts[first] - origin, np.cross(verts[second] - origin, verts[third] - origin))
    inside_out = np.bincount(island, weights=volume, minlength=len(verts)) < 0
    flip = inside_out[label[loops[starts]]]
    corner = np.arange(len(loops)) - starts[face_of_loop]
    corner = np.where(flip[face_of_loop], sizes[face_of_loop] - 1 - corner, corner)
    return loops[starts[face_of_loop] + corner]


def from_arrays(name, verts, faces, material=None, collection=None, smooth=True, outward=False):
    """Object from vertices (N, 3) and faces: an (M, k) array or a list of any polygon sizes.

    outward: wind every closed island so its normals point out (water bodies: an inside-out body puts the
    camera inside an unbounded volume and refracts the wrong way).
    """
    if isinstance(faces, np.ndarray) and faces.ndim == 2:
        index_type = np.int32 if faces.dtype == np.int32 else np.int64
        loops = faces.ravel().astype(index_type, copy=False)
        sizes = np.full(len(faces), faces.shape[1])
    else:
        sizes = np.fromiter((len(face) for face in faces), np.int64, len(faces))
        loops = np.fromiter(chain.from_iterable(faces), np.int64, int(sizes.sum()))
    if outward and len(sizes):
        loops = _outward_loops(verts, loops, sizes)
    return _link(name, _finish(_mesh_from_loops(name, verts, loops, sizes), material, smooth), collection)


def _grid_quads(n_rows, n_cols):
    """Quads (a, a+1, a+cols+1, a+cols) of a row-major grid."""
    first = (np.arange(n_rows - 1)[:, None] * n_cols + np.arange(n_cols - 1)[None, :]).ravel().astype(np.int32)
    return np.c_[first, first + 1, first + n_cols + 1, first + n_cols]


def _border_loop(n_rows, n_cols):
    """Grid indices round the outer border, in order."""
    n = n_rows * n_cols
    return np.r_[np.arange(n_cols), np.arange(2 * n_cols - 1, n, n_cols),
                 np.arange(n - 2, n - n_cols - 1, -1), np.arange(n - 2 * n_cols, 0, -n_cols)]


def film_sheet(name, front, back, keep, material=None, collection=None):
    """Closed water body from front/back grids (nd, ns, 3); quads whose four corners are all torn are removed.

    Vertex order = front grid then back grid (row-major), which water.motion_blur.film_velocity relies on.
    Faces are wound outward for either lip handedness (front faces point from the back skin to the front skin).
    """
    n_rows, n_cols = keep.shape
    n = n_rows * n_cols
    quads = _grid_quads(n_rows, n_cols)
    quads = quads[keep.ravel()[quads].any(axis=1)]
    border = _border_loop(n_rows, n_cols)
    nxt = np.roll(border, -1)
    sides = np.c_[nxt, border, border + n, nxt + n].astype(np.int32)
    along_s = np.diff(front, axis=1)[:-1]
    along_d = np.diff(front, axis=0)[:, :-1]
    if np.sum(np.cross(along_s, along_d) * (front - back)[:-1, :-1]) < 0:
        quads = quads[:, ::-1]
        sides = sides[:, ::-1]
    loops = np.r_[quads.ravel(), (quads[:, ::-1] + n).ravel(), sides.ravel()]
    count = 2 * len(quads) + len(sides)
    coords = np.r_[front.reshape(-1, 3), back.reshape(-1, 3)]
    me = _mesh_from_loops(name, coords, loops, np.full(count, 4))
    return _link(name, _finish(me, material), collection)


def _tube_rings(points, radius, sides):
    """Ring vertices (M, sides, 3) round a polyline, perpendicular to its tangent."""
    tangent = np.gradient(points, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True) + 1e-12
    reference = np.where(np.abs(tangent[:, :1]) < .9, [[1., 0, 0]], [[0, 1., 0]])
    u = np.cross(tangent, reference)
    u /= np.linalg.norm(u, axis=1, keepdims=True) + 1e-12
    w = np.cross(tangent, u)
    angle = np.linspace(0, 2 * np.pi, sides + 1)[:-1]
    offset = np.cos(angle)[None, :, None] * u[:, None] + np.sin(angle)[None, :, None] * w[:, None]
    return points[:, None] + radius[:, None, None] * offset


def tubes(name, strings, material=None, collection=None, sides=6):
    """Capped tubes along polylines; each string is an (M, 4) array x, y, z, radius."""
    verts, faces, base = [], [], 0
    for string in strings:
        rings = _tube_rings(string[:, :3], string[:, 3], sides)
        m = len(rings)
        verts.append(rings.reshape(-1, 3))
        for i in range(m - 1):
            for j in range(sides):
                a0 = base + i * sides + j
                a1 = base + i * sides + (j + 1) % sides
                faces.append([a0, a1, a1 + sides, a0 + sides])
        faces.append(list(range(base + sides - 1, base - 1, -1)))                # start cap
        faces.append(list(range(base + (m - 1) * sides, base + m * sides)))       # end cap
        base += m * sides
    return from_arrays(name, np.concatenate(verts) if verts else np.zeros((0, 3)), faces, material, collection)


def revolve(profile, sides, *, share_triangles=False):
    """Closed surface of revolution about z from (radius, height) pairs, first and last on the axis.

    Listed from top to bottom, the triangles face outward. Returns points (N, 3) and triangles (M, 3).
    Shared triangles are read-only.
    """
    profile = np.asarray(profile, float)
    angles = np.arange(sides) * 2 * np.pi / sides
    rings = profile[1:-1]
    ring_points = np.stack([rings[:, :1] * np.cos(angles), rings[:, :1] * np.sin(angles),
                            np.repeat(rings[:, 1:], sides, axis=1)], axis=-1).reshape(-1, 3)
    points = np.vstack([[0, 0, profile[0, 1]], ring_points, [0, 0, profile[-1, 1]]])
    triangles = _revolve_triangles(len(rings), sides)
    return points, triangles if share_triangles else triangles.copy()


@lru_cache(maxsize=16)
def _revolve_triangles(rings, sides):
    index = 1 + np.arange(rings * sides).reshape(rings, sides)
    following = np.roll(index, -1, axis=1)
    last = rings * sides + 1
    top = np.c_[np.zeros(sides), index[0], following[0]]
    middle = np.r_[np.stack([index[:-1], index[1:], following[1:]], axis=-1).reshape(-1, 3),
                   np.stack([index[:-1], following[1:], following[:-1]], axis=-1).reshape(-1, 3)]
    bottom = np.c_[np.full(sides, last), following[-1], index[-1]]
    triangles = np.r_[top, middle, bottom].astype(np.int32)
    triangles.flags.writeable = False
    return triangles


def ring_tubes(name, ring_sets, material=None, collection=None):
    """Capped tubes from ready-made rings: each set is an (M, sides, 3) array, top ring first."""
    verts, faces, base = [], [], 0
    for rings in ring_sets:
        m, sides = rings.shape[:2]
        verts.append(rings.reshape(-1, 3))
        index = base + np.arange(m * sides).reshape(m, sides)
        following = np.roll(index, -1, axis=1)
        faces.extend(np.stack([index[:-1], following[:-1], following[1:], index[1:]], axis=-1).reshape(-1, 4).tolist())
        faces.append(index[0][::-1].tolist())
        faces.append(index[-1].tolist())
        base += m * sides
    return from_arrays(name, np.concatenate(verts) if verts else np.zeros((0, 3)), faces, material, collection,
                       outward=True)


def _unit_sphere():
    """Low-poly unit sphere (4 rings x 8 segments + poles): vertices and triangles."""
    polar = np.linspace(0, np.pi, 6)[1:-1]
    azimuth = np.linspace(0, 2 * np.pi, 9)[:-1]
    ring = [[np.sin(a) * np.cos(b), np.sin(a) * np.sin(b), np.cos(a)] for a in polar for b in azimuth]
    unit = np.r_[[[0, 0, 1]], ring, [[0, 0, -1]]]
    tris = [[0, 1 + k, 1 + (k + 1) % 8] for k in range(8)]
    for r in range(len(polar) - 1):
        for k in range(8):
            a0 = 1 + r * 8 + k
            a1 = 1 + r * 8 + (k + 1) % 8
            tris += [[a0, a0 + 8, a1 + 8], [a0, a1 + 8, a1]]
    last = 1 + (len(polar) - 1) * 8
    tris += [[last + k, len(unit) - 1, last + (k + 1) % 8] for k in range(8)]
    return unit, np.array(tris)


def spheroids(name, drops, material=None, collection=None):
    """Low-poly drops from an (N, 5) array x, y, z, diameter, stretch along z."""
    drops = np.asarray(drops)
    if not len(drops):
        return from_arrays(name, np.zeros((0, 3)), [], material, collection)
    unit, tris = _unit_sphere()
    half = drops[:, 3] / 2
    scale = np.c_[half, half, half * drops[:, 4]]
    verts = (unit[None] * scale[:, None] + drops[:, None, :3]).reshape(-1, 3)
    faces = (tris[None] + (np.arange(len(drops)) * len(unit))[:, None, None]).reshape(-1, 3)
    return from_arrays(name, verts, faces, material, collection)


def _dome():
    """Unit dome (upper hemisphere, 8 segments): vertices and quad/triangle faces."""
    angle = np.linspace(0, 2 * np.pi, 9)[:-1]
    elevation = np.array([0., .55, 1.05, 1.45])
    ring = np.array([[np.cos(e) * np.cos(t), np.cos(e) * np.sin(t), np.sin(e)] for e in elevation[:-1] for t in angle])
    unit = np.r_[ring, [[0, 0, 1]]]
    faces = []
    for r in range(len(elevation) - 2):
        for j in range(8):
            a0 = r * 8 + j
            a1 = r * 8 + (j + 1) % 8
            faces.append([a0, a1, a1 + 8, a0 + 8])
    top = (len(elevation) - 2) * 8
    faces += [[top + j, top + (j + 1) % 8, len(unit) - 1] for j in range(8)]
    return unit, faces
