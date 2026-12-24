"""Root toes: ridges at the foot of a trunk drawn out into unequal roots, for an old tree that the vendor lets go into the ground like a pole.

"root_toes" in the bark settings names each one: "direction_deg" round the tree's origin, 0 along +X; "width_deg"; how far it reaches out at the
ground, "length_m"; and the height at which it begins, "height_m"."""
import numpy as np

from materials.vegetation.tree.wood.picture_fitting import fit_edge_steps, tangent_frame

SWEEP_RAD = .13                         # how far a toe turns round the trunk on its way down
WIDEST_STRETCH = 2.                     # more than this the bark picture is not widened


def pulled_out(points, toes):
    """The points of the trunk with its toes, whose reach fades with height."""
    result = points.copy()
    if not toes:
        return result
    foot = points[:, 2] < max(toe["height_m"] for toe in toes)
    x, y, z = points[foot].T
    angle = np.arctan2(y, x)
    reach_m = np.zeros_like(angle)
    for toe in toes:
        rise = np.clip(z/toe["height_m"], 0., 1.)
        away = angle-np.radians(toe["direction_deg"])-SWEEP_RAD*rise
        across = np.arctan2(np.sin(away), np.cos(away))/np.radians(toe["width_deg"])
        reach_m += toe["length_m"]*np.exp(-across**2)*(1-rise)**2
    result[foot, :2] += np.column_stack((np.cos(angle), np.sin(angle)))*reach_m[:, None]
    return result


def widen_picture(before, points, faces, uv):
    """Give the bark picture as much more width as the toes gave the wood, so its ridges are not stretched. Changes uv; the picture still closes
    with itself. before: the points without toes."""
    moved = np.any(points != before, axis=1)
    selected = moved[faces].any(axis=1)
    if not selected.any():
        return
    vertices, local = np.unique(faces[selected], return_inverse=True)
    local = local.reshape(-1, 3)
    coordinates = uv[selected]

    def width(triangles):
        """Of a face across the grain: its area for each length along V."""
        across, _, _ = tangent_frame(triangles, coordinates)
        step = np.roll(triangles, -1, axis=1)-triangles
        return np.linalg.norm(np.sum(step*across[:, None], axis=2), axis=1)

    stretch = np.clip(width(points[faces[selected]])/np.maximum(width(before[faces[selected]]), 1e-7), 1., WIDEST_STRETCH)
    winding = coordinates[..., 0]
    steps = (np.roll(winding, -1, axis=1)-winding)*(stretch[:, None]-1.)
    correction = fit_edge_steps(len(vertices), local.ravel(), np.roll(local, -1, axis=1).ravel(), steps.reshape(-1, 1), ~moved[vertices])
    uv[selected, :, 0] += correction[local, 0]
