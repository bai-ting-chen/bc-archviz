"""Lead the ridges round old wounds and let them swerve where the wood forks, never so far that the bark's picture folds."""
import numpy as np

from materials.vegetation.leaf_blades import clump_noise
from materials.vegetation.tree.wood.picture_fitting import calmed_at, smoothstep

BEND_CORE = 2.                             # above 1, or the picture folds over in the middle of a site
BEND_REACH = 2.5, 5.                    # where ridges stop bending round a site, in its half widths
RIDGE_STRETCH, BEND_ROUNDS = 1.9, 30       # ridges bend to at most so many times their width, or to that part of it
DISORDER_WAVE, DISORDER_SWING = .3, .028        # length and size of the swerves of ridges at forks and ledges


def bent_round(limb, sites):
    """Metres each point of the picture shifts round the limb, so ridges part above a site and close again below it."""
    shift_m = np.zeros(len(limb.vertices))
    for site in sites:
        half_m, across_m = site.width_m/2, limb.across_m(site.around)
        distance = np.hypot(across_m, limb.along_m-site.along_m)/half_m
        shift_m -= across_m/(distance**2+BEND_CORE)*(1-smoothstep(distance, *BEND_REACH))
    return shift_m


def without_folds(limb, shift):
    """The shift, in shares of a turn, less wherever it would press the ridges of a face together or spread them beyond
    RIDGE_STRETCH."""
    def step(values, i):
        return values[limb.local[:, i]]-values[limb.local[:, 0]]

    turn_1, turn_2 = ((step(limb.around, i)+.5) % 1-.5 for i in (1, 2))
    up_1, up_2 = (step(limb.along_m, i) for i in (1, 2))
    flat = turn_1*up_2-turn_2*up_1
    flat = np.where(abs(flat) < 1e-9, 1e-9, flat)
    for _ in range(BEND_ROUNDS):
        density = 1+(step(shift, 1)*up_2-step(shift, 2)*up_1)/flat      # of the ridges on this face, 1 before the bend
        wrong = (density < 1/RIDGE_STRETCH) | (density > RIDGE_STRETCH)
        if not wrong.any():
            break
        shift = calmed_at(limb.local, wrong, shift, .2)
    return shift


def bend(limb, points, sites, restless, random):
    """How far round the ridges move, a share of a turn for every point of the limb. restless, from 0 to 1, is where they turn,
    end and crowd, each time in another way."""
    swerve_m = DISORDER_SWING*limb.width_m*restless*clump_noise(points, DISORDER_WAVE*limb.width_m, random)
    return without_folds(limb, (bent_round(limb, sites)+swerve_m)/limb.girth_m)
