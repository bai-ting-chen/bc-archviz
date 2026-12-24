"""Let the ridges of the trunk run on into its limbs. A vendor's limb has ridges along its own axis from the first ring on, so
at the joint they meet the trunk's at an angle, along a line. Here they leave the joint in the trunk's direction and turn."""
import numpy as np

from materials.vegetation.tree.wood.joint_shape import rims
from materials.vegetation.tree.wood.picture_fitting import calmed_at, fit_edge_steps, smoothstep
from materials.vegetation.tree.wood.plate_size import facing

REACH = 1.3                             # length of the turn, in widths of the limb
ACROSS_DEG = 65, 105                    # ridges that meet at more than this stay apart: in a crotch bark folds against bark
PASSES, CALMING_ROUNDS = 4, 6
NEIGHBOURS = 4                          # points of the rim that a face takes its direction from


def gradients(points, faces, uv):
    """Per face its normal, twice its area and how fast both picture coordinates change over the wood."""
    first, second = points[faces[:, 1]]-points[faces[:, 0]], points[faces[:, 2]]-points[faces[:, 0]]
    normal = np.cross(first, second)
    size = np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
    normal /= size
    step_1, step_2 = uv[:, 1]-uv[:, 0], uv[:, 2]-uv[:, 0]
    slopes = [(np.cross(second, normal)*step_1[:, i, None]+np.cross(normal, first)*step_2[:, i, None])/size for i in (0, 1)]
    return normal, size[:, 0], slopes


def ridge_directions(normal, slopes):
    """Unit vectors along the ridges, toward the tip."""
    along = np.cross(normal, slopes[0])
    along *= np.where(np.sum(along*slopes[1], axis=1) < 0, -1, 1)[:, None]
    return along/np.maximum(np.linalg.norm(along, axis=1, keepdims=True), 1e-12)


def angles_to_parent(points, faces, normal, size, ridges, limb, parent, rim):
    """For the faces of a limb: the signed angle from their ridges to those of the parent at the nearest rim, and the distance."""
    touching = parent[np.isin(faces[parent], rim).any(1)]
    direction = np.zeros((len(points), 3))
    np.add.at(direction, faces[touching], (ridges[touching]*size[touching, None])[:, None])
    middle = points[faces[limb]].mean(1)
    away_m = np.linalg.norm(middle[:, None]-points[rim], axis=2)
    nearest = np.argsort(away_m, axis=1)[:, :NEIGHBOURS]
    wanted = direction[rim][nearest].sum(1)
    angle = np.arctan2(np.sum(normal[limb]*np.cross(ridges[limb], wanted), axis=1), np.sum(ridges[limb]*wanted, axis=1))
    return angle, away_m.min(1)


def turned(points, faces, uv, local, turn, normal, slopes):
    """The coordinates of a limb with its ridges turned by an angle per face, as far as no face turns over."""
    count = local.max()+1
    edges = np.roll(points[faces], -1, axis=1)-points[faces]
    calm = np.ones(count)
    for _ in range(CALMING_ROUNDS):
        back = (-turn*calm[local].mean(1))[:, None, None]
        change = edges*(np.cos(back)-1)+np.cross(normal[:, None], edges)*np.sin(back)
        steps = np.stack([np.sum(change*slope[:, None], axis=2) for slope in slopes], axis=2)
        result = uv+fit_edge_steps(count, local.ravel(), np.roll(local, -1, axis=1).ravel(), steps.reshape(-1, 2))[local]
        crossed = facing(result) != facing(uv)
        if not crossed.any():
            return result
        calm = calmed_at(local, crossed, calm, .6)
    return uv


def follow_parents(points, faces, uv, islands, girth_m):
    """Change uv in place, thick limbs first, so that a branch follows a limb that already follows the trunk."""
    joints = 0
    for rim, width_m, _, name, parent_name in sorted(rims(faces, islands, girth_m), key=lambda joint: -joint[3]):
        limb = np.flatnonzero(islands == name)
        local = np.unique(faces[limb], return_inverse=True)[1].reshape(-1, 3)
        around = np.isin(islands, (name, parent_name))
        beside, on_limb = faces[around], np.flatnonzero(islands[around] == name)
        on_parent = np.flatnonzero(islands[around] == parent_name)
        for _ in range(PASSES):             # the fit spreads every turn over the limb, so part of the angle is left each time
            normal, size, slopes = gradients(points, beside, uv[around])
            angle, away_m = angles_to_parent(points, beside, normal, size, ridge_directions(normal, slopes), on_limb, on_parent, rim)
            turn = angle*(1-smoothstep(away_m/width_m, 0, REACH))*(1-smoothstep(np.degrees(abs(angle)), *ACROSS_DEG))
            uv[limb] = turned(points, faces[limb], uv[limb], local, turn, normal[on_limb], [slope[on_limb] for slope in slopes])
        joints += 1
    print("BARK ridges run on from the parent into", joints, "limbs", flush=True)
