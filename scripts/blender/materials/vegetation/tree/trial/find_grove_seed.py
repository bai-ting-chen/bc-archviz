"""Find seeds for a grove that leave the main tree in free sight and close the horizon. Without Blender, about a minute:

    uv run --no-project --with numpy python find_grove_seed.py <tree folder> <trial folder> <view> [seeds to try, default 400]

trial.json gives the view and its neighbours. It prints the best seeds: how much of the horizon
line stays open, and how many neighbours stand near. Leaves count as closed, so the picture shows a little more sky."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from materials.vegetation.tree.tree_settings import record_of
from materials.vegetation.tree.trial.grove_places import SUNK_M, neighbour_places
from materials.vegetation.tree.trial.trial_settings import trial_settings

SENSOR_MM = 36                          # the longer side of the picture
CELL_M, SLICE_M, SIDES = .05, .1, 8     # grid of the outline, thickness of a slice, directions a neighbour is seen from
FREE_ROUND_TREE_M, FREE_ROUND_EYE_M = 1.5, 1.2
FREE_BEFORE, FREE_BEHIND = (1.3, .55), (4.3, .04)       # metres behind the main tree, and share of the depth to each side, without neighbours
NEAR_M = 10
MOST_ASIDE = .2                         # a camera that looks further aside sees past the grove
COLUMNS = 800                           # of the horizon line


def outlines(tree):
    """For every slice of the tree and every side the grid cells its wood and leaves fill."""
    corner = tree["vertices"][tree["triangles"]]
    low, high = corner[..., 2].min(1), corner[..., 2].max(1)
    turns = np.arange(SIDES)*np.pi/SIDES
    result = []
    for height_m in np.arange(SLICE_M, high.max(), SLICE_M):
        flat = corner[(low < height_m+SLICE_M/2) & (high > height_m-SLICE_M/2)][..., :2]
        across = [np.floor(flat@(np.cos(turn), np.sin(turn))/CELL_M).astype(int) for turn in turns]
        result.append([np.unique(np.concatenate([np.arange(a.min(), a.max()+1) for a in side])) if len(side) else side.ravel() for side in across])
    return result


def open_horizon(places, slices, eye, half_width):
    """Share of the horizon line without a neighbour before it, or None where one stands in the way of the main tree."""
    tree_depth = -eye[1]
    offset = places[:, :2]-eye[:2]
    depth, side = offset[:, 1], offset[:, 0]/np.maximum(offset[:, 1], .01)
    ahead = depth > 0
    before, behind = ((ahead & (depth < tree_depth+reach) & (abs(side) < width)).any() for reach, width in (FREE_BEFORE, FREE_BEHIND))
    if before or behind or np.hypot(*places[:, :2].T).min() < FREE_ROUND_TREE_M or np.hypot(*offset.T).min() < FREE_ROUND_EYE_M:
        return None
    covered = np.zeros(COLUMNS, bool)
    for (x, y, turn, size), away in zip(places, depth):
        number = round((eye[2]+SUNK_M)/size/SLICE_M)-1
        if away < tree_depth+FREE_BEFORE[0] or number >= len(slices):
            continue
        cells = slices[number][int(turn % np.pi//(np.pi/SIDES))]*CELL_M*size
        start = ((x-eye[0]+cells)/away/half_width+1)*COLUMNS/2
        for first in start[(start > -COLUMNS) & (start < 2*COLUMNS)]:
            covered[max(int(first), 0):max(int(np.ceil(first+CELL_M*size/away/half_width*COLUMNS/2)), 0)] = True
    return 1-covered.mean(), int(((depth > tree_depth) & (depth < NEAR_M) & (abs(side) < half_width)).sum())


def main():
    """Try the seeds and print the best."""
    asset, folder, name = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    tries = int(sys.argv[4]) if len(sys.argv) > 4 else 400
    trial = json.loads((folder/"trial.json").read_text(encoding="utf-8"))
    view = trial_settings(trial, record_of(asset, trial["variant"]), folder/"trial.json")["views"][name]
    half_width = SENSOR_MM/2/view["lens_mm"]*view["size_px"][0]/max(view["size_px"])
    across_m, ahead_m = np.subtract(view["target_m"], view["eye_m"])[:2]
    if ahead_m <= 0 or abs(across_m) > MOST_ASIDE*ahead_m:
        raise SystemExit(f"a grove lies along +Y, and view {name} looks another way: turn the tree or the sky, not the camera")
    slices = outlines(np.load(asset/f"{trial['variant']}.npz"))
    found = [(result, seed) for seed in range(tries)
             if (result := open_horizon(neighbour_places(view["neighbours"] | {"seed": seed}), slices, np.array(view["eye_m"]), half_width))]
    print(len(found), "of", tries, "seeds leave the tree in free sight")
    for (share, near), seed in sorted(found)[:8]:
        print(f"seed {seed}: {share:.0%} of the horizon open, {near} neighbours nearer than {NEAR_M} m")


if __name__ == "__main__":
    main()
