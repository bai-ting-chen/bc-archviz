"""The bark of every tree in a stand: from its size, its place and one seed. Without Blender.

    values = bark_values.drawn(trees, look, usual)         # one dict per tree, names as in bark/bark_graph.py

trees: dicts with "at_m" and "size", and if known "id", "tall" and "damp" (0 to 1, the chance of moss on its foot). A tree may bring values of
its own in "bark"; they stand as they are.
usual: what each tree has before chance, by its species (species.py); the draws scatter round it. Without it they scatter round 0, the tree's model.
look, for the whole stand: stand_defaults.json, group "bark". What the rules rest on: the visual field study of trees in groups, part B."""
import math

import numpy as np

from materials.vegetation.tree.bark import scar_cells

KINDS = "own", "colour", "ridges", "film", "lichen", "moss", "scars"      # each draws by itself; add new ones at the end


def slow_run(places, wave_m, random):
    """One slow change over the whole stand, about -1 to 1: a few long waves in different directions."""
    total = np.zeros(len(places))
    for _ in range(3):
        way, phase = random.uniform(0, 2*np.pi, 2)
        length_m = wave_m*random.uniform(.7, 1.5)
        total += np.sin(2*np.pi*(places@[math.cos(way), math.sin(way)])/length_m+phase)
    return total/3**.5/1.2


def drawn(trees, look, usual=None):
    """Every tree draws for itself by its "id" (else its number in the list), and every kind of difference has draws of its own: one more tree,
    or more moss, changes nothing else."""
    places = np.array([tree["at_m"] for tree in trees], float).reshape(-1, 2)
    run = slow_run(places, look["slow_run_m"], np.random.default_rng([look["seed"], 0]))
    return [of_one(tree, run[number], look, tree.get("id", number), usual[number] if usual else {}) for number, tree in enumerate(trees)]


def of_one(tree, run, look, identity, usual):
    """The values of one tree. run: where it stands in the slow change of tone."""
    def random(kind):
        return np.random.default_rng([look["seed"], 1+KINDS.index(kind), identity])
    growth = {"tree-film": amount(look["film"], look["film"]["on"], random("film")), "tree-lichen": amount(look["lichen"], look["lichen"]["on"], random("lichen")),
              "tree-moss": amount(look["moss"], tree.get("damp", look["damp"]), random("moss"))}
    values = {"tree-own": random("own").random(3).tolist()} | colour(run, look, random("colour")) | ridges(look, random("ridges")) | growth | scars(tree, look["scars"], random("scars"))
    return values | {name: values[name]+value for name, value in usual.items()} | tree.get("bark", {})


def spread(deviation, random):
    """One draw around 0, never more than two deviations away."""
    return float(deviation*np.clip(random.normal(), -2, 2))


def colour(run, look, random):
    """Lightness wanders, hue hardly; now and then a tree is far darker."""
    tone = spread(look["tone"], random)+look["slow_run_tone"]*run
    if random.random() < look["dark_share"]:
        tone -= random.uniform(*look["dark_by"])
    return {"tree-tone": float(tone), "tree-warmth": spread(look["warmth"], random)}


def ridges(look, random):
    """Bark coarsens with the size of the tree, which the shader sees; here is the scatter round that."""
    return {"tree-age": spread(look["age"], random), "tree-ridges": spread(look["ridges"], random)}


def amount(look, on, random):
    """Cover of one growth on one tree. on: share of trees that carry it. "cover": the least, the usual and the most on them; "without" is what
    the others get, below 0 to take the species' own away."""
    if random.random() >= on:
        return look["without"]
    least, usual, most = look["cover"]
    return float(np.clip(usual*2**random.normal(0, .8), least, most))


def scars(tree, look, random):
    """Up to two scars, each at a height, on a side and with a picture of its own. Heights are drawn in the scene and given on the mesh."""
    values = {}
    for name, on in zip(scar_cells.NAMES, look["on"]):
        height_m, side = random.uniform(*look["height_m"])/(tree["size"]*tree.get("tall", 1)), random.random()
        width, picture = random.uniform(*look["half_width"]), int(random.integers(1, scar_cells.COLUMNS*scar_cells.ROWS+1))
        if random.random() < on:
            values |= {f"tree-scar-{name}": [height_m, side, width], f"tree-scar-{name}-picture": picture}
    return values
