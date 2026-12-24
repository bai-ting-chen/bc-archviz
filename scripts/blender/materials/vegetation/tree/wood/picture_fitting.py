"""Fit bark pictures to a surface: directions on its faces, and texture coordinates from the steps wanted along its edges."""
import numpy as np


def smoothstep(value, low, high):
    """0 below low, 1 above high, a soft rise between."""
    ramp = np.clip((value-low)/(high-low), 0, 1)
    return ramp*ramp*(3-2*ramp)


def unit(vectors):
    """Every vector at length 1."""
    return vectors/np.maximum(np.linalg.norm(vectors, axis=-1, keepdims=True), 1e-10)


def picture_size_px(look):
    """Width and height of the trunk's picture."""
    return np.array(look["trunk_picture_px"], float)


def fit_edge_steps(count, start, end, steps, anchors=None):
    """Integrate desired texture increments on the welded surface, sharing one value per point.

    A loop around a fork seldom sums to zero. Solve the graph least-squares system with
    conjugate gradients on the degree-normalized Laplacian. Translation is immaterial.
    """
    degree = np.bincount(start, minlength=count)+np.bincount(end, minlength=count)

    def divergence(values):
        return np.column_stack([np.bincount(end, axis, count)-np.bincount(start, axis, count)
                                for axis in values.T])

    coordinates = np.zeros((count, steps.shape[1]))
    residual = divergence(steps)
    if anchors is not None:
        degree = degree.astype(float)
        degree[anchors] = np.inf
    direction = residual / degree[:, None]
    energy = np.sum(residual*direction)
    initial = energy
    if not energy:
        return coordinates.astype(np.float32)
    for _ in range(240):
        difference = direction[end]-direction[start]
        scale = energy/np.sum(difference*difference)
        coordinates += scale*direction
        residual -= scale*divergence(difference)
        adjusted = residual/degree[:, None]
        remaining = np.sum(residual*adjusted)
        if remaining < initial*1e-9:
            break
        direction = adjusted+(remaining/energy)*direction
        energy = remaining
    return coordinates.astype(np.float32)


def tangent_frame(triangles, uv):
    """Orthonormal frame oriented with increasing vendor U and V."""
    edge = triangles[:, 1:]-triangles[:, :1]
    delta = uv[:, 1:]-uv[:, :1]
    normal = unit(np.cross(edge[:, 0], edge[:, 1]))
    along = unit(edge[:, 1]*delta[:, 0, :1]-edge[:, 0]*delta[:, 1, :1])
    return unit(np.cross(along, normal)), along, normal


def calmed_at(faces, where, change, share):
    """A change per point, less by the given share at the chosen faces and by less and less round them."""
    calm = np.zeros(len(change))
    calm[faces[where]] = share
    for _ in range(3):
        wider = np.zeros(len(change))
        np.maximum.at(wider, faces, calm[faces].max(1)[:, None]*.75)
        calm = np.maximum(calm, wider)
    return change*(1-calm)
