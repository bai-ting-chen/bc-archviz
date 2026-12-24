"""Let the size of the bark plates differ over the wood by place. The picture coordinates carry it.
The ridge sets of ridge_count.py take up its mean round the limb, the fit here spreads the rest within every ring."""
import numpy as np

from materials.vegetation.tree.wood.picture_fitting import calmed_at, fit_edge_steps, smoothstep
from materials.vegetation.tree.wood.ridge_count import profile

CALMING_ROUNDS = 10
STATIONS = 64                           # along a limb


def at_places(places, finer):
    """Finer plates on one flank, by up to the given share, and half as much above the first fork."""
    flank = smoothstep(places["bark-side"], .2, .9)
    return (1-finer*flank)*(1-.5*finer*places["bark-height"])


def facing(coordinates):
    """Which way round each face lies in the picture."""
    first, second = coordinates[:, 1]-coordinates[:, 0], coordinates[:, 2]-coordinates[:, 0]
    return np.sign(first[:, 0]*second[:, 1]-first[:, 1]*second[:, 0])


def fitted(faces, uv, windings, size):
    """The coordinates with plates size times as large at every point, against the mean at the same height of the limb: the
    ridge sets take up that mean, for width and length alike. Both sides of a winding seam move alike."""
    result = uv.copy()
    for name in np.unique(windings):
        chosen = np.flatnonzero(windings == name)
        vertices, local = np.unique(faces[chosen], return_inverse=True)
        local = local.reshape(-1, 3)
        coordinates = uv[chosen].astype(float)
        steps = np.roll(coordinates, -1, axis=1)-coordinates
        height = np.bincount(local.ravel(), coordinates[..., 1].ravel())/np.bincount(local.ravel())
        change = np.log(size[vertices])
        stations = np.linspace(height.min(), height.max()+1e-9, STATIONS)
        wanted = np.exp(change-np.interp(height, stations, profile(height, change, stations)))[local]
        finer = 2/(wanted+np.roll(wanted, -1, axis=1))
        correction = fit_edge_steps(len(vertices), local.ravel(), np.roll(local, -1, axis=1).ravel(),
                                    (steps*(finer[..., None]-1)).reshape(-1, 2))
        result[chosen] += correction[local]
    return result


def follow(faces, uv, windings, size):
    """Change uv in place to follow size. Where the vendor's coordinates are too distorted to take it, and a face would turn
    over, the field is calmed and the fit repeated. Returns the size that was used."""
    change = np.log(size)
    before = facing(uv)
    for rounds in range(CALMING_ROUNDS):
        result = fitted(faces, uv, windings, np.exp(change))
        crossed = facing(result) != before
        if not crossed.any():
            break
        change = calmed_at(faces, crossed, change, 1.)
    uv[:] = result
    print("BARK plate size field: rounds of calming", rounds, "faces turned over", int(crossed.sum()), flush=True)
    return np.exp(change)
