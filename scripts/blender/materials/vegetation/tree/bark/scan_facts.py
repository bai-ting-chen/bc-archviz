"""What a bark scan is: its maps, real size and relief, how many ridges it holds, and how large it is laid on the wood.

Everything is read from the scan's own files, so a species' bark is one folder name. The size a scan records is not the bark size of
the species: "ridge_spacing_m" is. Coordinates of the wood count in tiles of the scan at the trunk's size."""
from functools import cache
from pathlib import Path

import bpy
import numpy as np

from materials.vegetation.tree.bark.picture_arrays import averaged
from materials.vegetation.tree.bark.scan_files import RIDGE_COUNT_SHARE, recorded_values, scan_maps

NO_SCAN = "none"                        # "scan" of a species whose bark never cracks: all it shows is smooth skin (bark_skin.py)
PLAIN_TILE = {"width_m": 1., "relief_m": .01, "maps": None, "width_to_height": 1.}
PLAIN_TILE_RIDGES = 25.                 # only a measure for the picture coordinates
UNRECORDED_WIDTH_M = 1.                 # stands in for a scan without a recorded size, which "ridge_spacing_m" then sets


@cache
def scan_facts(folder):
    """Width and full relief of a tileable scan, and the path of each map. A source without a recorded
    relief has it measured from its normal map."""
    if folder == NO_SCAN:
        return PLAIN_TILE
    folder = Path(folder)
    recorded, maps = recorded_values(folder), scan_maps(folder)
    width_m = float(recorded["physicalSize"].split("x")[0]) if "physicalSize" in recorded else recorded.get("dimensions_mm", [1000*UNRECORDED_WIDTH_M])[0]/1000
    picture_size = bpy.data.images.load(str(maps["Displacement"]), check_existing=True).size
    if float(recorded.get("displacementScale", 0)):
        relief_m = float(recorded["displacementScale"])/100
    else:
        height, normal = (data_picture(maps[name], 2048) for name in ("Displacement", "Normal"))
        relief_m = width_m*relief_from_normals(height[..., 0], normal)
    return {"width_m": width_m, "relief_m": relief_m, "maps": maps, "width_to_height": picture_size[0]/picture_size[1]}


@cache
def data_picture(path, side_px=1024):
    """A map that holds data, not colour, averaged down to about the given width."""
    image = bpy.data.images.load(str(path), check_existing=True)
    image.colorspace_settings.name = "Non-Color"
    pixels = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(pixels)
    width, height = image.size
    step = max(1, width//side_px)
    whole = pixels.reshape(height, width, 4)[:height//step*step, :width//step*step, :3]
    return whole.reshape(height//step, step, width//step, step, 3).mean((1, 3))


def relief_from_normals(height, normal):
    """Full relief as a share of the scan's width: the depth at which the height map is as steep across the ridges as
    the normal map. On three Quixel barks this gives 4 to 18 % less than the depth they record."""
    facing = normal*2-1
    facing /= np.linalg.norm(facing, axis=2, keepdims=True)
    steepness = facing[..., 0]/np.maximum(facing[..., 2], .1)
    slope = (np.roll(height, -1, 1)-np.roll(height, 1, 1))/2*height.shape[1]
    fine_px = height.shape[1]/700               # below this size the two maps differ in sharpness, not in relief
    return float(averaged(steepness[..., None], fine_px).std()/averaged(slope[..., None], fine_px).std())


def full_size_pixels_per_m(folder, picture_width_px):
    """Density in pixels of the vendor's trunk picture, which the wood UVs count, that lays the scan at its real width."""
    return picture_width_px/scan_facts(folder)["width_m"]


@cache
def ridges_per_tile(folder):
    """Ridges across one width of the scan, counted on its height map: rises from below to above the local level."""
    if folder == NO_SCAN:
        return PLAIN_TILE_RIDGES
    height = data_picture(scan_facts(folder)["maps"]["Displacement"])[..., 0]
    waves = np.fft.rfft(height, axis=1)
    waves[:, :3] = 0                                                # broad swells are not ridges
    level = np.fft.irfft(waves, height.shape[1], axis=1)
    limit = RIDGE_COUNT_SHARE*level.std()
    side_of_level = np.where(level > limit, 1, np.where(level < -limit, -1, 0))
    twice = np.concatenate([side_of_level, side_of_level], axis=1)  # the tile closes, so the second turn starts settled
    last = np.maximum.accumulate(np.where(twice != 0, np.arange(twice.shape[1]), 0), axis=1)
    settled = np.take_along_axis(twice, last, axis=1)
    width = height.shape[1]
    return float(((settled[:, width:] == 1) & (settled[:, width-1:-1] == -1)).sum(1).mean())


@cache
def ridge_lean(folder):
    """How far the scan's ridges shift sideways, in tile widths per tile height, on average. 0 is upright."""
    height = averaged(data_picture(scan_facts(folder)["maps"]["Displacement"])[..., :1], 3)[..., 0]
    across, along = (np.roll(height, -1, axis)-np.roll(height, 1, axis) for axis in (1, 0))
    return -float((across*along).sum()/(across*across).sum())*height.shape[0]/height.shape[1]


@cache
def report_ridges(folder, spacing_m):
    """One line in the log: a copy of a scan with other relief can count half the ridges, and then its bark comes out half as wide."""
    facts, ridges = scan_facts(folder), ridges_per_tile(folder)
    print(f"BARK scan {Path(folder).name}: {ridges:.1f} ridges per tile, recorded {100*facts['width_m']/ridges:.1f} cm wide,",
          f"laid {100*spacing_m:.1f} cm wide on the trunk, tile {spacing_m*ridges:.2f} m", flush=True)


def trunk_tile_width_m(look):
    """Width one scan tile covers on the trunk: the species' ridge spacing times the ridges in the tile.
    Without a spacing the scan keeps its recorded size, which says nothing about the bark size of the species."""
    if look["ridge_spacing_m"]:
        report_ridges(look["scan"], look["ridge_spacing_m"])
        return look["ridge_spacing_m"]*ridges_per_tile(look["scan"])
    return scan_facts(look["scan"])["width_m"]


def trunk_ridge_m(look):
    """Width of a ridge on the trunk."""
    return trunk_tile_width_m(look)/ridges_per_tile(look["scan"])


def trunk_relief_m(look):
    """Full relief of a scan on the trunk, at the ridge size it is laid with."""
    facts = scan_facts(look["scan"])
    return facts["relief_m"]*trunk_tile_width_m(look)/facts["width_m"]


def wood_pixels_per_m(girth_m, trunk_girth_m, look):
    """Density in pixels of the vendor's trunk picture, which the wood UVs count: ridges shrink from trunk to branch."""
    return look["trunk_picture_px"][0]/trunk_tile_width_m(look)*(np.maximum(girth_m, .01)/trunk_girth_m)**-look["ridge_shrink_exponent"]


@cache
def mean_colour(folder):
    """Mean linear colour of the scan."""
    if folder == NO_SCAN:
        return 1., 1., 1.
    image = bpy.data.images.load(str(scan_facts(folder)["maps"]["BaseColor"]), check_existing=True)
    pixels = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(pixels)
    return tuple(float(c) for c in (pixels.reshape(-1, 4)[::37, :3]**2.2).mean(0))
