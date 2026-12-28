"""Where the prepared pictures and flat leaves of a tree lie. With and without Blender."""
from pathlib import Path

NORMAL_SLOPES = "normal-slopes.json"     # by leaf map the mean slope of its normal picture: vendors make them flat or steep


def near_folder(asset, variant):
    """The folder of everything for the near leaves of a variant. asset: library/local/<tree>."""
    return Path(asset)/f"derived/{variant}-near-leaves"


def prepared(asset, variant):
    """The same folder; stops with the scripts to run when it is not filled yet."""
    folder = near_folder(asset, variant)
    for script, sign in (("leaf_pictures.py", "*_translucency-veins.png"), ("leaf_thickness.py", "flat-leaves.npz")):
        if not list(folder.glob(sign)):
            raise FileNotFoundError(f"{folder} holds no {sign}: run prepare/{script} {asset} {variant}")
    return folder


def file_of(folder, stems, ending):
    """The prepared file of the one of these leaf maps that has it."""
    found = [folder/f"{stem}{ending}" for stem in sorted(stems) if (folder/f"{stem}{ending}").exists()]
    if len(found) != 1:
        raise FileNotFoundError(f"{folder} should hold one *{ending} for {sorted(stems)}, found {len(found)}: was another variant prepared than the one planted?")
    return found[0]
