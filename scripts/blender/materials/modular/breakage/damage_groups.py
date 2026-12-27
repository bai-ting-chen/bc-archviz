"""Which panels of a wall are broken, and how: groups with a cause, whole panels in between (numpy only)."""
import numpy as np

from materials.modular.breakage.crack_pattern import broken

GROUP_SIZES, GROUP_ODDS = (1, 2, 3, 5, 8), (.34, .24, .18, .15, .09)
GROUP_REACH = 1.7           # how fast damage thins out from the middle of a group, in panel sizes
NEIGHBOUR_REACH = 1.4       # in panel sizes
SAME_FACE = .5              # cosine between the normals of panels that one blow or movement can reach
KIND_ODDS = {"across": .62, "corner": .38}
STAR_ODDS = .45             # of a group of three or more: a blow in its middle
LARGE = 3.                  # panels so many times the usual size seldom break


def _sizes(panels):
    """Size of each panel (root of its area) and the usual one, metres."""
    sizes = np.sqrt(panels.width * panels.height)
    return sizes, np.median(sizes)


def liability(panels):
    """How easily each panel breaks: at outer edges of piers and openings, more towards the foot; seldom overhead or when it is very large.

    Set entries to 0 for panels nothing presses or hits, such as a course under a coping."""
    middles, (sizes, usual) = panels.quads.mean(1), _sizes(panels)
    odds = np.ones(len(middles))
    for i, middle in enumerate(middles):
        near = np.linalg.norm(middles - middle, axis=1) < NEIGHBOUR_REACH * usual
        if (panels.normal[near] @ panels.normal[i] < .3).any():
            odds[i] = 2.5
    depth = (middles[:, 2].max() - middles[:, 2]) / max(np.ptp(middles[:, 2]), 1e-6)
    odds *= .7 + .8 * depth
    odds[np.abs(panels.normal[:, 2]) > .5] *= .3
    odds[sizes > LARGE * usual] *= .2
    return odds


def damaged_panels(panels, share, seed, odds=None):
    """Panel number -> Damage for `share` of all panels; `odds`: liability of each panel, by default `liability(panels)`."""
    rng = np.random.default_rng([seed, 11])
    odds = liability(panels) if odds is None else np.asarray(odds, float)
    middles, (sizes, usual) = panels.quads.mean(1), _sizes(panels)
    wanted, kinds = min(int(round(share * len(middles))), np.count_nonzero(odds)), {}
    while len(kinds) < wanted:
        free = odds > 0
        free[list(kinds)] = False
        middle = rng.choice(len(middles), p=odds * free / (odds * free).sum())
        size = min(rng.choice(GROUP_SIZES, p=GROUP_ODDS), wanted - len(kinds))
        closeness = np.exp(-np.linalg.norm(middles - middles[middle], axis=1) / (GROUP_REACH * usual))
        closeness *= free & (panels.normal @ panels.normal[middle] > SAME_FACE)
        closeness[middle] = 0
        closeness[closeness < .02] = 0
        others = []
        if size > 1 and closeness.any():
            others = rng.choice(len(middles), min(size - 1, np.count_nonzero(closeness)), replace=False, p=closeness / closeness.sum())
        for i in (middle, *others):
            kinds[int(i)] = rng.choice(list(KIND_ODDS), p=list(KIND_ODDS.values()))
        if size >= 3 and sizes[middle] < LARGE * usual and rng.random() < STAR_ODDS:
            kinds[int(middle)] = "star"
    return {i: broken(kind, panels.face_size(i), np.random.default_rng([seed, i])) for i, kind in kinds.items()}
