"""The bark's picture near a joint: eased where the vendor's coordinates pinch it, and the parent's picture unrolled onto a welded limb."""
import numpy as np

from materials.vegetation.tree.connected import joined_points
from materials.vegetation.tree.wood import joint_turns
from materials.vegetation.tree.wood.picture_fitting import fit_edge_steps, picture_size_px, smoothstep, tangent_frame, unit

PINCHED = 1.25, 1.8                     # distortion of the vendor's coordinates where easing starts, and is full (prepare/wood_facts.py)
PARENT_REACH = .85                      # how far the parent's picture runs onto a limb, in diameters of the limb
WIDEST_PICTURE = 1.2                    # stretched more than this, the parent's picture ends sooner


def pinched(tree, distortion):
    """0 on sound coordinates to 1 on pinched ones, per corner."""
    return smoothstep(np.asarray(distortion)[tree["triangles"]], *PINCHED).astype(np.float32)


def extend_picture(points, faces, anchors, anchor_px, pixels_per_m, diameter_m):
    """Fit a short band of approximately rigid triangles to the parent rim in picture space."""
    edges = np.column_stack((faces.ravel(), np.roll(faces, -1, axis=1).ravel()))
    start, end = np.vstack((edges, edges[:, ::-1])).T
    lengths_m = np.linalg.norm(points[end]-points[start], axis=1)
    distance_m = np.full(len(points), np.inf)
    distance_m[anchors] = 0.
    for _ in range(12):
        np.minimum.at(distance_m, end, distance_m[start]+lengths_m)
    belt = faces[distance_m[faces].min(1) < diameter_m*PARENT_REACH]
    used, local = np.unique(belt, return_inverse=True)
    local = local.reshape(-1, 3)
    fixed = np.searchsorted(used, anchors)
    triangles = points[belt]
    delta = np.roll(triangles, -1, axis=1)-triangles
    normal = unit(np.cross(delta[:, 0], delta[:, 1]))
    across = unit(delta[:, 0])
    along = np.cross(normal, across)
    # Represent 2D vectors as complex numbers to fit one rotation per triangle.
    steps = np.sum(delta*(across+1j*along)[:, None], axis=2)*pixels_per_m
    center = anchor_px.mean(0)
    flat = np.zeros((len(used), 2))
    flat[fixed] = anchor_px-center
    position = flat[:, 0]+1j*flat[:, 1]
    start = local.ravel()
    end = np.roll(local, -1, axis=1).ravel()
    # Soft constraints let an over-stretched rim borrow a little room on the parent side.
    pin = position[fixed].copy()
    graph_start = np.r_[start, np.tile(fixed, 3)]
    graph_end = np.r_[end, np.full(3*len(fixed), len(used))]
    for _ in range(22):
        current = (position[end]-position[start]).reshape(-1, 3)
        rotation = np.sum(current*steps.conj(), axis=1, keepdims=True)
        rotation /= np.maximum(np.abs(rotation), 1e-10)
        error = (steps*rotation-current).ravel()
        error = np.r_[error, np.tile(position[fixed]-pin, 3)]
        correction = fit_edge_steps(len(used)+1, graph_start, graph_end, np.column_stack((error.real, error.imag)),
                                    len(used))
        position += correction[:-1, 0]+1j*correction[:-1, 1]
    result = np.zeros((len(points), 2))
    result[used] = center+np.column_stack((position.real, position.imag))
    return result, distance_m


def ease_pinches(points, faces, uv, shift, pixels_per_m, calm, look):
    """Fit metric picture steps through distorted bands. Both copies of a wrap get the same correction,
    and a patch only if its picture gets less stretched by it."""
    size_px = picture_size_px(look)
    for repeat in np.unique(shift):
        selected = shift == repeat
        if np.max(calm[selected]) <= .1:
            continue
        vertices, local = np.unique(faces[selected], return_inverse=True)
        local = local.reshape(-1, 3)
        triangles = points[faces[selected]]
        coords = uv[selected]
        across, along, normal = tangent_frame(triangles, coords)
        severity = np.zeros(len(vertices))
        np.maximum.at(severity, local, calm[selected])
        # Carry the direction of the sound wood into locally folded triangles.
        for _ in range(5):
            grain = np.zeros((len(vertices), 3))
            np.add.at(grain, local, along[:, None])
            across = unit(np.cross(unit(grain[local]).sum(1), normal))
            along = np.cross(normal, across)
        scale = pixels_per_m[selected][:, None, None]
        delta_m = np.roll(triangles, -1, axis=1)-triangles
        desired = np.stack([np.sum(delta_m*axis[:, None], axis=2) for axis in (across, along)], axis=-1)*scale
        actual = (np.roll(coords, -1, axis=1)-coords)*size_px
        free = severity > .1
        for _ in range(2):
            free[local[free[local].any(axis=1)]] = True
        correction = fit_edge_steps(len(vertices), local.ravel(), np.roll(local, -1, axis=1).ravel(),
                                    (desired-actual).reshape(-1, 2), ~free)
        correction[~less_stretched(points[vertices], local, coords*size_px, correction, free, pixels_per_m[selected])] = 0
        uv[selected] += correction[local]/size_px


def less_stretched(points, faces, picture_px, correction, free, pixels_per_m):
    """The points of the patches whose picture easing leaves less stretched along the limb. A few badly pinched faces can drag the good ones of their patch along:
    the skin of a trunk's foot was pulled into streaks."""
    edges = np.column_stack((faces.ravel(), np.roll(faces, -1, axis=1).ravel()))
    patch = joined_points(len(points), edges[free[edges].all(1)])
    of_face = patch[faces[np.arange(len(faces)), free[faces].argmax(1)]]
    touched = free[faces].any(1)
    change = np.zeros(len(points))
    for sign, picture in ((-1, picture_px), (1, picture_px+correction[faces])):
        _, size, (_, upward) = joint_turns.gradients(points, faces, picture)
        stretch = abs(np.log(np.clip(np.linalg.norm(upward, axis=1)/pixels_per_m, .02, 50)))
        change += sign*np.bincount(of_face[touched], (size*stretch)[touched], len(points))
    return change[patch] <= 0


def picture_width(points, faces, picture_px, pixels_per_m):
    """How much wider than intended the picture lies on the surface around each point, in its most stretched direction."""
    triangles = points[faces]
    first, second = triangles[:, 1]-triangles[:, 0], triangles[:, 2]-triangles[:, 0]
    across = unit(first)
    along = np.cross(unit(np.cross(first, second)), across)
    surface = np.stack([np.stack([np.sum(edge*axis, axis=1) for edge in (first, second)], 1) for axis in (across, along)], 1)
    picture = np.stack([picture_px[faces[:, i]]-picture_px[faces[:, 0]] for i in (1, 2)], 2)
    finest = np.linalg.svd(picture@np.linalg.pinv(surface), compute_uv=False)[:, 1]
    width = np.minimum(pixels_per_m/np.maximum(finest, 1e-9), 10.)
    return np.bincount(faces.ravel(), np.repeat(width, 3), len(points))/np.maximum(np.bincount(faces.ravel(), minlength=len(points)), 1)


def joint_coordinates(points, faces, uv, shift, repeats, wrap, girth_m, slot, pixels_per_m, look):
    """Unroll the parent's Maxtree picture over the first diameter of a welded child."""
    size_px = picture_size_px(look)
    joint = np.zeros((*faces.shape, 3), np.float32)
    turn = np.zeros_like(joint)
    for repeat in np.unique(shift):
        child = shift == repeat
        if child.sum() < 4:
            continue
        vertices, local = np.unique(faces[child], return_inverse=True)
        shared = np.isin(faces, vertices)
        border = shared & (shift > 1.08*repeat)[:, None] & (wrap != 0)
        if not np.any(border):
            continue
        neighbors, counts = np.unique(shift[np.nonzero(border)[0]], return_counts=True)
        parent_shift = neighbors[np.argmax(counts)]
        border = shared & (shift == parent_shift)[:, None]
        rim, first = np.unique(faces[border], return_index=True)
        if len(rim) < 3:
            continue
        parent = np.nonzero(border)[0][first]
        parent_turn = repeats[parent[0]]
        anchor = uv[border][first].copy()
        winding = wrap[border][first]
        center = np.angle(np.mean(np.exp(2j*np.pi*winding)))/(2*np.pi)
        laps = np.round(winding-center)
        anchor[:, 0] -= laps*parent_turn
        phase = np.median(anchor[:, 0]-(winding-laps)*parent_turn)
        scale = np.median(pixels_per_m[parent])
        local = local.reshape(-1, 3)
        diameter_m = np.median(girth_m[child])/np.pi
        picture_px, distance_m = extend_picture(points[vertices], local, np.searchsorted(vertices, rim),
                                                 anchor*size_px, scale, diameter_m)
        change = picture_px[np.searchsorted(vertices, rim)]/size_px-anchor
        host = shift == parent_shift
        indices = faces[host]
        correction = np.zeros((len(points), 2))
        correction[rim] = change
        degree = np.maximum(1, 3*np.bincount(indices.ravel(), minlength=len(points)))
        for _ in range(5):
            surrounding = np.zeros_like(correction)
            np.add.at(surrounding, indices, correction[indices].sum(1)[:, None])
            correction = surrounding/degree[:, None]
            correction[rim] = change
        uv[host] += correction[indices]
        width = picture_width(points[vertices], local, picture_px, scale)
        weight = 1-smoothstep(distance_m/diameter_m, 0., PARENT_REACH-.65*smoothstep(width, WIDEST_PICTURE, WIDEST_PICTURE+.4))
        coordinates = picture_px/size_px
        winding = (coordinates[:, 0]-phase)/parent_turn
        # Keep the two closing samples in the same turn as the anchor.
        if center < -.2:
            coordinates[:, 0] += parent_turn
            winding += 1
        joint[child] = np.column_stack((coordinates, weight))[local]
        turn[child, :, 0] = winding[local]
        turn[child, :, 1] = parent_turn
        turn[child, :, 2] = slot[parent[0]]
    return joint, turn
