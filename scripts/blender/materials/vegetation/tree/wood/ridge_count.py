"""Let the number of ridges around the wood follow its girth, and let no part of the scan come back along a limb.

One closed set of picture coordinates carries the same number of ridges from the thick to the thin end of a limb: they
swell on the root flare and shrink to cords on the limb. It also repeats the scan at every tile. Here every limb gets a row
of coordinate sets along its length. Each has the ridge count wanted at its middle and its own place in the scan. A new set
starts where the count has to change by one step, or after a little more than one tile. Neighbouring sets take turns in the
two the shader can read, vendor-uv and bark-joint-uv, and a set is exchanged only where the other one covers it.
"""
import numpy as np

from materials.vegetation.leaf_blades import clump_noise
from materials.vegetation.tree.wood.picture_fitting import picture_size_px, smoothstep
from materials.vegetation.tree.bark.scan_facts import ridges_per_tile, scan_facts, wood_pixels_per_m

STEP = 1.4                              # largest change of the ridge count within one set
SET_LENGTH_TILES = 1.25                 # longest set, against the height of a tile
CHANGE_RIDGES = 7                       # length of the change between two sets, in ridge widths: two or three plates share it
WHOLE_TILES = 50                        # sets also start this many tiles apart at most, so a plate draws another lot in each
LONGEST_CHANGE = .6                     # of a set, so that short sets still show on their own
RESTLESS_SETS = 2.                      # this many times as many changes, on top, where the wood forks or was hurt: ridges end there
WANDER = .15                            # the changes wander along the limb by about this share of a set, so they form no ring
STATIONS = 96                           # along a limb
SMOOTHING = .27                         # reach of the smoothing, in widths of the limb
MOST_ROUNDS = 60


def pixels_per_m_around(points, faces, uv, look):
    """Picture pixels per metre across the grain, measured on the surface as it is, per face."""
    corner = points[faces].astype(float)
    first, second = corner[:, 1]-corner[:, 0], corner[:, 2]-corner[:, 0]
    normal = np.cross(first, second)
    step, other = (uv[:, i, :1]-uv[:, 0, :1] for i in (1, 2))
    gradient = (np.cross(second, normal)*step+np.cross(normal, first)*other)/np.maximum((normal**2).sum(1), 1e-18)[:, None]
    return np.linalg.norm(gradient, axis=1)*picture_size_px(look)[0]


def rounds_over(length_m, points, faces):
    """Rounds of averaging that carry a value about this far over a mesh, however fine it is."""
    edge_m = np.median(np.linalg.norm(points[faces]-points[np.roll(faces, 1, axis=1)], axis=2))
    return int(np.clip(round((length_m/edge_m)**2), 1, MOST_ROUNDS))


def smoothed(local, values, rounds):
    """Values per point averaged with their neighbours."""
    count = 3*np.bincount(local.ravel(), minlength=len(values))
    for _ in range(rounds):
        total = np.zeros(len(values))
        np.add.at(total, local, values[local].sum(1)[:, None])
        values = total/count
    return values


def profile(place, values, stations):
    """Mean of the values at stations along the limb, smoothed; gaps are bridged."""
    index = np.clip(np.searchsorted(stations, place), 0, len(stations)-1)
    count = np.bincount(index, minlength=len(stations))
    mean = np.bincount(index, values, len(stations))/np.maximum(count, 1)
    mean = np.interp(stations, stations[count > 0], mean[count > 0])
    return np.convolve(np.pad(mean, 2, mode="edge"), np.full(5, .2), mode="valid")


class Limb:
    """One winding: its faces and points, the row of sets along it, and where each point lies in that row."""

    def __init__(self, number, faces, chosen, uv, pixels_per_m, wanted_pixels_per_m, parent_weight, wander, restless, size_px, tile_height, ridges,
                 smoothing_rounds):
        self.number, self.chosen = number, chosen
        self.tiles_per_v, self.tile_height = size_px[1]/size_px[0], tile_height      # both in widths of a tile
        self.vertices, local = np.unique(faces[chosen], return_inverse=True)
        self.local = local.reshape(-1, 3)
        count = np.bincount(self.local.ravel())
        ratio = np.log(wanted_pixels_per_m[chosen]/np.maximum(pixels_per_m[chosen], 1e-6)[:, None])
        change = smoothed(self.local, np.bincount(self.local.ravel(), ratio.ravel())/count, smoothing_rounds)
        place = np.bincount(self.local.ravel(), uv[chosen, :, 1].ravel())/count*self.tiles_per_v
        # Along the limb: the change of ridge count wanted (as a logarithm), and how many sets have gone by.
        stations = np.linspace(place.min(), place.max()+1e-6, STATIONS)
        self.change = profile(place, change, stations)
        rate = np.maximum(np.exp(self.change)/(SET_LENGTH_TILES*tile_height), abs(np.gradient(self.change, stations))/np.log(STEP))
        rate *= 1+RESTLESS_SETS*profile(place, restless[self.vertices], stations)
        self.passed = np.r_[0, np.cumsum((rate[1:]+rate[:-1])/2*np.diff(stations))]
        self.position = np.interp(place, stations, self.passed)+wander[self.vertices]
        self.half_change = np.interp(place, stations, np.minimum(CHANGE_RIDGES/ridges*rate/np.exp(self.change), LONGEST_CHANGE)/2)
        self.on_joint = parent_weight[chosen].max(1) > 0       # these faces show the parent's bark in the second set
        near = np.zeros(len(self.vertices))
        near[self.local[self.on_joint]] = 1
        self.clear = 1-smoothstep(smoothed(self.local, near, 4), 0, .3) if self.on_joint.any() else np.ones(len(near))
        self.clear[self.local[self.on_joint]] = 0
        self.base = np.round(np.median(self.position[near > 0] if self.on_joint.any() else self.position))

    def ridge_gain(self, index):
        """Ridge count of a set against the limb's present count."""
        return np.exp(np.interp(index, self.passed, self.change))

    def in_set(self, coordinates, index):
        """Picture coordinates with the ridge count of a set and its own place in the scan."""
        index = np.asarray(index, float)
        first, second = self.number*.755+index*.57, self.number*.57+index*.755
        across, along = (part % 1+np.floor(WHOLE_TILES*(other*.618 % 1)) for part, other in ((first, second), (second, first)))
        start = np.stack([across, along*self.tile_height/self.tiles_per_v], axis=-1)
        return coordinates*self.ridge_gain(index)[..., None, None]+start[..., None, :]


def parent_at_joint(limb, limbs, points, repeats):
    """The parent and the set it shows where this limb leaves it, from the nearest points of thicker wood. Works for welded
    and for separate branches."""
    thicker = [other for name, other in limbs.items() if name > 1.08*repeats]
    if not thicker:
        return None, 0
    place = points[limb.vertices[np.unique(limb.local[limb.on_joint])]].mean(0)
    distance = [np.linalg.norm(points[other.vertices]-place, axis=1) for other in thicker]
    parent = thicker[int(np.argmin([d.min() for d in distance]))]
    nearest = np.argsort(np.linalg.norm(points[parent.vertices]-place, axis=1))[:8]
    return parent, np.round(np.median(parent.position[nearest]))


def follow_girth(points, faces, uv, islands, wrap, shift, slot, girth_m, trunk_girth_m, size, restless, joint, turn, look, added):
    """Change uv, shift, joint and turn in place. All are per corner or face of the displaced wood.
    size is how much larger than its girth asks the bark is wanted, 1 or a value per corner. restless, a value per
    point, is 1 where ridges should end more often. added is true for faces of pieces that are counted after all limbs."""
    present = pixels_per_m_around(points, faces, uv, look)
    wanted = wood_pixels_per_m(girth_m, trunk_girth_m, look)/size
    wander = WANDER*clump_noise(points, .5*trunk_girth_m, np.random.default_rng(261222))
    tile_height = 1/scan_facts(look["scan"]).get("width_to_height", 1)
    limbs, names = {}, np.unique(islands)
    last = np.isin(names, islands[added])
    for number, name in zip(np.argsort(np.argsort(last, kind="stable")), names):
        chosen = np.flatnonzero(islands == name)
        rounds = rounds_over(SMOOTHING*np.median(girth_m[chosen])/np.pi, points, faces[chosen])
        limbs[name] = Limb(number, faces, chosen, uv, present, wanted, joint[..., 2], wander, restless, picture_size_px(look),
                           tile_height, ridges_per_tile(look["scan"]), rounds)
    for repeats, limb in limbs.items():
        chosen, free = limb.chosen, ~limb.on_joint
        relative = limb.position[limb.local]-limb.base
        middle = relative.mean(1)
        own = 2*np.round(middle/2)
        other = 2*np.round((middle-1)/2)+1
        own[limb.clear[limb.local].min(1) < 1] = 0       # the second set is busy with the joint here
        half = limb.half_change[limb.local]
        weight = smoothstep(1-abs(relative-other[:, None]), .5-half, .5+half)*limb.clear[limb.local]
        if limb.on_joint.any():
            held = chosen[limb.on_joint]
            parent, index = parent_at_joint(limb, limbs, points, repeats)
            if parent:
                joint[held, :, :2] = parent.in_set(joint[held, :, :2], index)
                turn[held, :, 1] *= parent.ridge_gain(index)
        second = limb.base+other[free]
        joint[chosen[free], :, :2] = limb.in_set(uv[chosen[free]], second)
        joint[chosen[free], :, 2] = weight[free]
        turn[chosen[free], :, 0] = wrap[chosen[free]]
        turn[chosen[free], :, 1] = (shift[chosen[free]]*limb.ridge_gain(second))[:, None]
        turn[chosen[free], :, 2] = slot[chosen[free], None]
        uv[chosen] = limb.in_set(uv[chosen], limb.base+own)
        shift[chosen] *= limb.ridge_gain(limb.base+own)
    sets = [np.ptp(np.round(limb.position))+1 for limb in limbs.values()]
    print("BARK ridge sets: limbs", len(limbs), "sets per limb p50/max", np.percentile(sets, (50, 100)), flush=True)
