"""Closed rounded boxes. Refine near arrises and concentrate samples at local breaks."""
from itertools import product
from random import Random

import numpy as np

from ..layout.records import variation


def prototype(unit, detailed, seed):
    face = unit.faces[0]
    family = variation(unit.key, seed) % 16 if detailed else -1
    return (*map(float, face.actual_mm), family)


def _axis(size_mm, radius_mm, count, extra_mm=()):
    rim = [0, radius_mm*0.45, radius_mm, radius_mm*2, radius_mm*3]
    return sorted(set(rim + [size_mm-value for value in rim] + list(extra_mm)
                      + list(np.linspace(radius_mm*3, size_mm-radius_mm*3, count))))


def box_grid(axes):
    indices = {}
    quads = []
    for normal in range(3):
        first, second = (normal+1) % 3, (normal+2) % 3
        for side in (0, -1):
            grid = {}
            for i, j in product(range(len(axes[first])), range(len(axes[second]))):
                point = [0]*3
                point[normal] = axes[normal][side]
                point[first], point[second] = axes[first][i], axes[second][j]
                grid[i, j] = indices.setdefault(tuple(point), len(indices))
                if i and j:
                    face = (grid[i-1, j-1], grid[i, j-1], grid[i, j], grid[i-1, j])
                    quads.append(face if side else face[::-1])
    return np.array(list(indices), dtype=float), quads


def unit_mesh(key, radius_mm, chips=True):
    width_mm, height_mm, depth_mm, family = key
    detailed = family >= 0
    rng = Random(family)
    center_mm = width_mm*rng.uniform(.28, .72)
    reach_mm = rng.uniform(7, 13)
    loss_mm = rng.uniform(3, 5) if family % 4 else 0
    cuts = center_mm+reach_mm*np.linspace(-1, 1, 9) if detailed else ()
    size_mm = np.array([width_mm, depth_mm, height_mm])
    if radius_mm <= 0 or min(size_mm) <= 6*radius_mm:
        raise ValueError(f"A {width_mm:g} x {height_mm:g} x {depth_mm:g} mm unit is too thin for a "
                         f"{radius_mm:g} mm edge radius: change the field size to avoid the sliver, or lower the radius")
    axes = [_axis(width_mm, radius_mm, 12 if detailed else 2, cuts),
            _axis(depth_mm, radius_mm, 2), _axis(height_mm, radius_mm, 6 if detailed else 2)]
    clean_mm, quads = box_grid(axes)
    clean_mm -= (width_mm/2, 0, height_mm/2)
    distances_mm = np.minimum(clean_mm+(width_mm/2, 0, height_mm/2),
                              (width_mm/2, depth_mm, height_mm/2)-clean_mm)
    edge_mm = np.sort(distances_mm, axis=1)[:, 1]
    masks = {"unit-edge-mm": edge_mm, "arris": np.clip(1-edge_mm/radius_mm, 0, 1),
             "mortar": np.zeros(len(edge_mm))}
    delta_mm = np.maximum(0, radius_mm-distances_mm)
    delta_mm *= np.sign(clean_mm-(0, depth_mm/2, 0))
    rounded_mm = clean_mm-delta_mm+delta_mm*radius_mm/np.maximum(
        radius_mm, np.linalg.norm(delta_mm, axis=1, keepdims=True))
    if detailed:
        x, y, z = clean_mm.T
        wave = np.sin(x*.12+family)*np.cos(z*.17+family) + .45*np.cos(x*.21-z*.23)
        rounded_mm[:, 1] += .32*wave*np.clip(edge_mm/7, 0, 1)*(y == 0)
        if chips and loss_mm:
            distance = abs(x+width_mm/2-center_mm)/reach_mm
            fracture = np.clip(1-distance**1.4, 0, 1)*(.88+.12*np.sin(1.5*x))
            band = np.clip(1-(y+height_mm/2-z)/8, 0, 1)
            chip_mm = loss_mm*fracture*band
            rounded_mm[:, 1] += chip_mm
            rounded_mm[:, 2] -= chip_mm*.85
    return clean_mm, masks, rounded_mm, quads
