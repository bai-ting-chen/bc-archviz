"""Where the neighbours of a tree stand, drawn from one seed. Used by the scene and, without Blender, by find_grove_seed.py."""
import numpy as np

SUNK_M = .3                             # neighbours stand this deep in the ground
UNEVEN_M = 3                            # how far a tree strays from an even row


def neighbour_places(look):
    """x, y, turn and size of every neighbour. look: the group "neighbours" of a trial."""
    random = np.random.default_rng(look["seed"])
    return np.array([(look["span_m"]*((number+.5)/look["count"]-.5)+random.normal(0, UNEVEN_M), random.uniform(*look["distance_m"]),
                      random.uniform(0, 2*np.pi), random.uniform(*look["size"])) for number in range(look["count"])])
