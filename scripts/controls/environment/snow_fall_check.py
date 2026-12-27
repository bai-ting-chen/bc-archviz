"""Control: a sticky snowfall on a small scene, outside Blender (about a minute).

uv run --no-project --with numba --with scipy --with scikit-image python snow_fall_check.py [<folder>]
PASS or FAIL; with a folder it writes snow.npz there, which snow_fall_render.py (Blender) shows."""
from dataclasses import replace
from pathlib import Path
import sys

import numpy as np
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "scene")]
import snow_fall_scene as scene  # noqa: E402
from snow.bar_ridges import Bar, all_ridges  # noqa: E402
from snow.clinging_dials import Clinging  # noqa: E402
from snow.clinging_grains import clinging_grains, flat_front, speckles  # noqa: E402
from snow.scene_cells import add_mesh, axes  # noqa: E402
from snow.snow_strength import break_off, carried_cells  # noqa: E402
from snow.snow_surface import surface  # noqa: E402
from snow.snowfall import CELL_M, SNOW, WALL, Weather, snowfall  # noqa: E402

WEATHER = Weather(depth_m=.20, wind_m_s=(0., .5), gust=.30, adhesion_pa=14.)


def fallen(weather, seed=1):
    """The scene's cells after a fall, and their axes."""
    corners = axes(scene.LOW, scene.HIGH, CELL_M)
    cells = np.zeros([len(axis) for axis in corners], np.uint8)
    for points, triangles in scene.solids().values():
        add_mesh(cells, corners, CELL_M, points, triangles)
    snowfall(cells, CELL_M, weather, np.zeros(cells.shape[:2], bool), break_off, seed=seed)
    return cells, corners


def at(corners, x=None, y=None, z=None):
    """Index of the cells between the given limits (metres); None takes all."""
    return tuple(slice(None) if limits is None else slice(*np.searchsorted(axis, limits)) for axis, limits in zip(corners, (x, y, z)))


def open_edges(faces):
    """Edges that do not have exactly two faces: none on a closed body."""
    edges = np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), 1)
    return (np.unique(edges, axis=0, return_counts=True)[1] != 2).sum() if len(faces) else 0


def volume_m3(points, faces):
    """Signed volume: positive when the faces look outwards."""
    a, b, c = (points[faces[:, i]] for i in range(3))
    return np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6


def odd_cases(fails):
    """What other scenes bring: a tiny calm region, a single spell, nothing at all, a short bar, long bars, a bare front."""
    ground = np.zeros((16, 16, 60), np.uint8)
    ground[:, :, :3] = WALL
    calm = Weather(depth_m=.02, gust=0., scatter=0.)
    snowfall(ground, CELL_M, calm, np.zeros((16, 16), bool), break_off, swings=np.zeros((1, 2)))
    if not .5 < (ground == SNOW).sum() * CELL_M / 256 / .02 < 1.5:
        fails.append(f"a tiny calm region gets {(ground == SNOW).sum()} clumps")
    points, faces = surface(np.zeros((16, 16, 16), np.uint8), CELL_M, calm)
    if len(points) or len(faces) or len(clinging_grains([], Clinging())[0]):
        fails.append("snow out of nothing")
    loaded = 0
    for height in (.1, .8):
        for seed in range(12):
            points, faces = all_ridges([Bar((0, 0), (0, -1), 0., height, .3)], Clinging(), seed)
            loaded += len(faces) > 0
            caps = points[faces][np.ptp(points[faces][..., 2], axis=1) < 1e-9]
            up = np.cross(caps[:, 1] - caps[:, 0], caps[:, 2] - caps[:, 0])[:, 2] > 0
            if open_edges(faces) or len(faces) and (volume_m3(points, faces) <= 0 or up.sum() != len(up) / 2):
                fails.append(f"the ridge of a {height} m bar, seed {seed}, is not a closed body")
    if loaded < 12:
        fails.append("most bars stay bare")
    speckles(flat_front((0, 0), (0, 1), .3, (0., 1.)), Clinging(), np.random.default_rng(1))


def check_walls(cells, corners, fails):
    volume = (cells == WALL).sum() * CELL_M ** 3
    wanted = 2 * .05 + .9 * .2 * .61 + .94 * .26 * .04 + scene.POST_M ** 2 * 1.15 + .82 * .13 * .37 + .82 * .05 * .02
    print(f"walls {volume:.4f} m3, solids without bars {wanted:.4f}")
    if abs(volume / wanted - 1) > .06:
        fails.append("the solids do not come out as cells")


def check_lying(cells, corners, fails):
    """Amounts and shapes of the lying snow."""
    snow, lies = cells == SNOW, carried_cells(cells, 2)
    open_ground = snow[at(corners, (.3, 1.7), (.05, .30))].sum(2).mean() * CELL_M
    post = at(corners, (1.04, 1.04 + scene.POST_M), (.47, .47 + scene.POST_M), (1.20, 1.5))
    cap = snow[post].sum(2).max() * CELL_M / scene.POST_M
    print(f"open ground {open_ground:.3f} m of {WEATHER.depth_m}, cap on the post {cap:.2f} of its width")
    if not .8 < open_ground / WEATHER.depth_m < 1.2:
        fails.append("wrong amount on open ground")
    if not .9 < cap < 2.3:
        fails.append("the cap on the post is no cap")
    labels, _ = ndimage.label(cells > 0, structure=np.ones((3, 3, 3)))
    if (labels[snow] != labels[cells == WALL][0]).any():
        fails.append("snow floats in the air")
    if lies.sum() < .8 * snow.sum():
        fails.append("too much snow hangs")


def check_wind(cells, corners, fails):
    """The wall keeps snow off the ground behind it: the wind blows towards +y."""
    snow = cells == SNOW
    before, behind = (snow[at(corners, (.2, .9), y, None)].sum(2).mean() * CELL_M for y in ((.40, .50), (.80, .90)))
    print(f"snow before the wall {before:.3f} m, behind it {behind:.3f} m")
    if behind > .8 * before:
        fails.append("no shelter behind the wall")


def clinging(cells, corners, amount):
    """Drawn snow for one amount: grains and ridges."""
    look = Clinging(amount=amount)
    front = flat_front((scene.WALL_X_M[0], scene.WALL_FACE_Y_M), (1, 0), .9, (.05, .66), bed_joints_m=tuple(np.arange(.05, .66, .075)), ledges_m=(.66,), seed=3)
    snow = cells == SNOW
    stations = np.arange(.02, .88, .02)
    rows = np.searchsorted(corners[0], stations + scene.WALL_X_M[0])
    cap = snow[at(corners, None, (.53, .57), (scene.COPING_TOP_M, 1.4))].sum(2).mean(1)[rows] * CELL_M
    grains = clinging_grains([front], look, crumbs=[(front, .66, stations, cap, .03)])
    bars = []
    for x in scene.BAR_X_M:
        pile = snow[at(corners, (x - .03, x + .03), (.46, .50), (scene.BAR_FOOT_M, 1.))].sum(2).mean() * CELL_M
        bars.append(Bar((x, scene.BAR_Y_M[0]), (0, -1), scene.BAR_FOOT_M + pile, scene.RAIL_TOP_M - .02, x))
    return front, grains, all_ridges(bars, look)


def check_clinging(cells, corners, fails):
    amounts = [0., .25, .5, .85]
    made = [clinging(cells, corners, amount) for amount in amounts]
    grains = [len(part[1][0]) for part in made]
    print("grains for amounts", dict(zip(amounts, grains)), " ridge triangles", [len(part[2][1]) for part in made])
    if any(len(part[2][1]) == 0 for part in made[1:]):
        fails.append("no snow on the bars of the railing")
    if grains[0] or len(made[0][2][1]) or grains != sorted(grains) or len(set(grains)) < 4:
        fails.append("the amount dial does not run from bare to heavy")
    places, *_ = made[2][1]
    x, y, _ = places.T
    if x.min() < scene.WALL_X_M[0] - .01 or x.max() > scene.WALL_X_M[1] + .01 or y.max() > scene.WALL_FACE_Y_M + 1e-6:
        fails.append("grains off the wall")
    rng, near, far = np.random.default_rng(2), 0, 0
    for seed in range(30):
        s = speckles(flat_front((0, 0), (1, 0), .8, (0., 1.), windward=1, seed=seed), Clinging(), rng)[:, 0]
        near, far = near + (s > .6).sum(), far + (s < .2).sum()
    print(f"speckles near the windward arris {near}, near the other {far}")
    if near < 1.5 * far:
        fails.append("not denser at the windward arris")
    return made[2]


def main(folder=None):
    fails = []
    odd_cases(fails)
    cells, corners = fallen(WEATHER)
    check_walls(cells, corners, fails)
    check_lying(cells, corners, fails)
    check_wind(cells, corners, fails)
    none, _ = fallen(replace(WEATHER, depth_m=0.))
    if (none == SNOW).any():
        fails.append("snow without a snowfall")
    _, (places, turns, sizes, solid), ridges = check_clinging(cells, corners, fails)
    points, faces = surface(cells, CELL_M, WEATHER)
    points = points + scene.LOW
    volume, fell, leaks = volume_m3(points, faces), carried_cells(cells, 2).sum() * CELL_M ** 3, open_edges(faces)
    print(f"surface: {len(faces)} triangles, {volume:.4f} m3 of {fell:.4f} that fell, {leaks} edges not shared by two")
    if not .7 < volume / fell < 1.05:
        fails.append("the surface loses or gains snow, or looks inwards")
    if leaks > 2e-4 * len(faces):
        fails.append("the surface is torn")
    if folder:
        np.savez(Path(folder) / "snow.npz", points=points, faces=faces, places=places, turns=turns, sizes=sizes, solid=solid, ridge_points=ridges[0], ridge_faces=ridges[1])
    print("SNOW_FALL_CHECK", "FAIL" if fails else "PASS", *fails, sep="\n  ")
    sys.exit(bool(fails))


if __name__ == "__main__":
    main(*sys.argv[1:])
