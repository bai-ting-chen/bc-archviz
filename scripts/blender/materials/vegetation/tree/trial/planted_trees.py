"""Copies of built trees in the trial scene: neighbours that close the view and give shade, and a belt of trees at the horizon.

kinds: a list of trees, each a list of objects (stored_trees.TreeKinds); the first is the tree in front."""
import math

import bpy
import numpy as np

from materials.vegetation.tree.trial.grove_places import SUNK_M, neighbour_places
from scene.environment import horizon

CROWN_CLOSED = .7                       # share of a crown's width that closes the view
NEIGHBOUR = "neighbour-"                # how the names of neighbours begin


def varied(count, kinds, look):
    """For every neighbour which kind it is and how it leans, in degrees across and along."""
    random = np.random.default_rng(look["seed"]+1000)        # apart from the draws that place the neighbours
    return random.integers(kinds, size=count), random.normal(0, look["lean_deg"], (count, 2))


def neighbours(kinds, look):
    """Trees in the strip "distance_m" beside and behind the one in front, "span_m" wide, at sizes between "size". They share its meshes, so
    hundreds cost little. "seed" decides the places (find_grove_seed.py)."""
    kind, lean_deg = varied(look["count"], len(kinds), look)
    for number, (x, y, turn, size) in enumerate(neighbour_places(look)):
        place_copy(f"{NEIGHBOUR}{number}", kinds[kind[number]], (x, y, -SUNK_M), (*np.radians(lean_deg[number]), turn), size)


def place_copy(name, objects, place, rotation, size):
    """One more tree from the meshes of a built one."""
    for item in objects:
        copy = bpy.data.objects.new(f"{name}-{item.name}", item.data)
        copy.location, copy.rotation_euler, copy.scale = place, rotation, (size,)*3
        bpy.context.scene.collection.objects.link(copy)


def crown_width_m(parts):
    """Width of a tree, from its meshes: a stored one that stands in no scene yet has no dimensions."""
    widest = 0.
    for part in parts:
        points = np.empty(3*len(part.data.vertices), np.float32)
        part.data.vertices.foreach_get("co", points)
        widest = max(widest, float(np.ptp(points.reshape(-1, 3)[:, :2], axis=0).max()))
    return widest


def belt(kinds, look):
    """Trees all round on the risen ground, as many as close the view "layers" times."""
    random = np.random.default_rng(look["seed"]+1)
    near, far = look["belt_m"]
    crown_m = np.mean([crown_width_m(parts) for parts in kinds])*np.mean(look["belt_size"])
    count = math.ceil(look["layers"]*math.pi*(near+far)/(CROWN_CLOSED*crown_m))
    for number in range(count):
        turn = 2*np.pi*(number+random.uniform(-.5, .5))/count
        distance = math.sqrt(random.uniform(near**2, far**2))
        x, y = distance*math.cos(turn), distance*math.sin(turn)
        place = x, y, float(horizon.height_at(np.array(x), np.array(y), look))-SUNK_M
        lean, size = np.radians(random.normal(0, look["lean_deg"], 2)), random.uniform(*look["belt_size"])
        own_turn = random.uniform(0, 2*np.pi)
        place_copy(f"belt-{number}", kinds[random.integers(len(kinds))], place, (*lean, own_turn), size)
    print("BELT", count, "trees between", near, "and", far, "m", flush=True)
