"""Write <tree folder>/<variant>.json, the record of one variant: what is measured on it, and the choices to make for it.

    uv run --no-project --with numpy --with pillow python describe_tree.py <tree folder> <variant> <scan folder, or none>

Run after prepare_tree.py. none is for bark that never cracks. A record that is there keeps its values, so choices made by hand survive a
second run; delete a value to have it measured again. What each value means and how to choose it: references, tree-bark.md."""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from materials.vegetation.tree.bark.scan_files import scan_maps
from materials.vegetation.tree.tree_facts import chest_girth_m, map_stem, trunk_faces, with_parts_in_order
from materials.vegetation.tree.twigs import stalk_strips

# Two trees framed by eye; a power law through both gives the trunk camera for any girth at chest height.
FRAMED_GIRTH_M = 2.98, .89
TRUNK_VIEW_M = {"distance": (7.5, 3.8), "height": (3.4, 2.3)}
EYE_HEIGHT_M = 1.6
LUMINANCE = np.array([.2126, .7152, .0722])


def trunk_view_m(name, girth_m):
    """Distance or target height of the trunk camera."""
    large, small = TRUNK_VIEW_M[name]
    exponent = np.log(large/small)/np.log(FRAMED_GIRTH_M[0]/FRAMED_GIRTH_M[1])
    return round(float(large*(girth_m/FRAMED_GIRTH_M[0])**exponent), 4)


def rounded(values, digits=2):
    """Plain numbers for the record."""
    return [round(float(v), digits) for v in values]


def linear_mean(path):
    """Mean linear colour of a picture."""
    with Image.open(path) as image:
        small = image.convert("RGB").reduce(4)
    return ((np.asarray(small, np.float32)/255)**2.2).reshape(-1, 3).mean(0)


def starting_colour(vendor_colour, scan):
    """The vendor's hue for the species at the brightness of the scan: a first guess, to be judged in a render."""
    if scan is None:
        return vendor_colour
    scan_colour = linear_mean(scan_maps(scan)["BaseColor"])
    return vendor_colour*(scan_colour@LUMINANCE)/(vendor_colour@LUMINANCE)


def leaf_target(feet, height_m):
    """The fullest half-metre cell of low leaves on the camera side of the crown."""
    low = np.percentile(feet[:, 2], 2)
    near = feet[(feet[:, 1] < 0) & (feet[:, 2] < low+.12*height_m)]
    near = near[near[:, 1] <= np.percentile(near[:, 1], 40)]
    cells, count = np.unique(np.floor(near/.5), axis=0, return_counts=True)
    return (cells[np.argmax(count)]+.5)*.5


def views(vertices, trunk, feet, girth_m):
    """Whole tree, trunk and leaf cameras, looking along +Y at eye height. The framing holds for these lenses."""
    height_m, crown_m = vertices[:, 2].max(), np.ptp(vertices[:, 0])
    middle_x = (vertices[:, 0].max()+vertices[:, 0].min())/2
    foot = trunk[trunk[:, 2] < trunk[:, 2].min()+.1*np.ptp(trunk[:, 2])].mean(0)
    whole_m = 1.2*max(1.2*height_m/.771, 1.1*crown_m/1.029)     # 35 mm lens, 4:3 frame
    leaf = leaf_target(feet, height_m)
    trunk_z = min(trunk_view_m("height", girth_m), .45*height_m)
    return {
        "whole": {"eye_m": rounded((middle_x, -whole_m, EYE_HEIGHT_M)), "target_m": rounded((middle_x, 0, .52*height_m)), "lens_mm": 35},
        "trunk": {"eye_m": rounded((foot[0]+.2, foot[1]-trunk_view_m("distance", girth_m), EYE_HEIGHT_M)),
                  "target_m": rounded((foot[0]+.1, foot[1], trunk_z)), "lens_mm": 35},
        "leaf": {"eye_m": rounded(leaf+(.3, -2., -.8)), "target_m": rounded(leaf), "lens_mm": 85}}


def describe(asset, variant, scan):
    """The record of a prepared variant. scan: folder of its bark scan, None without one."""
    derived = asset/"derived"
    tree, density = with_parts_in_order(dict(np.load(asset/f"{variant}.npz"))), np.load(derived/f"{variant}-bark-density.npy")
    trunk = trunk_faces(tree, density)
    girth_m = chest_girth_m(tree, density, np.load(derived/f"{variant}-thick-bark.npy"))
    trunk_part = str(tree["parts"][tree["slot"][trunk][0]])
    vendor_colour = linear_mean(asset/"maps"/f"{map_stem(asset)}{trunk_part}_albedo.jpg")
    leaves = dict(np.load(derived/f"{variant}-leaves.npz"))
    outlined = json.loads((derived/f"{variant}-leaf-pictures.json").read_text())
    shown = set(leaves["picture"].tolist())                     # the leaf map may hold a ruler, too
    pictures = {name: int(name in shown) for part, outlines in outlined.items() for name in (f"{part}/{i}" for i in range(len(outlines)))}
    bark = {"scan": scan.name if scan else "none", "bark_colour": rounded(starting_colour(vendor_colour, scan), 3)}
    if not scan:
        bark["crack_warmth"] = 0                                # a photographed skin has its own colour in its deep places
    return {
        "measured": {"height_m": round(float(tree["vertices"][:, 2].max()), 2), "trunk_girth_m": round(girth_m, 3), "leaves": len(leaves["base"])},
        "views": views(tree["vertices"], tree["vertices"][tree["triangles"][trunk]].reshape(-1, 3), leaves["base"], girth_m),
        "trunk_clear_m": round(max(.2, girth_m/(2*np.pi)), 2),
        "stalks_from_strips": len(stalk_strips.find(tree, outlined, leaves["base"])[0]) > 0,
        "clustered_end_buds": False,
        "leaf-shape": {"pictures": pictures}, "bark": bark}


def kept(measured, chosen):
    """Values already in the record win over measured ones; a set of leaf pictures is kept whole."""
    result = dict(measured)
    for key, value in chosen.items():
        nested = isinstance(value, dict) and isinstance(result.get(key), dict) and key != "pictures"
        result[key] = kept(result[key], value) if nested else value
    return result


if __name__ == "__main__":
    folder, name, bark_scan = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    record = folder/f"{name}.json"
    facts = describe(folder, name, None if bark_scan == "none" else Path(bark_scan))
    if record.exists():
        facts = kept(facts, json.loads(record.read_text(encoding="utf-8")))
    record.write_text(json.dumps(facts, indent=1)+"\n", encoding="utf-8")
    print("TREE", record, json.dumps(facts["measured"]))
