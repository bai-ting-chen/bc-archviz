"""The leaf pictures of one tree with stronger veins, for leaves close to the camera. Without Blender, about ten seconds:

    uv run --no-project --with numpy --with pillow --with scipy python leaf_pictures.py <tree folder> <variant>

Writes derived/<variant>-near-leaves/<picture>_albedo-veins.png and <picture>_translucency-veins.png for every leaf map the variant shows, and how steep
its normal picture is. It prints how far the veins of the two pictures agree. Where they do not, light veins in one would cancel dark ones in the other in
a leaf lit from both sides; the pattern of the albedo is then laid into the translucency too. leaf_thickness.py comes next."""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from materials.vegetation.tree.near_leaves.leaf_files import NORMAL_SLOPES, near_folder
from materials.vegetation.tree.tree_facts import map_stem
from materials.vegetation.tree.tree_settings import record_of

SIZE_PX = 2048
FINE = .0097                            # what is finer than this belongs to the veins, against the length of a leaf
STRONGER, LIMIT_STOPS = 2, 1.6          # times the veins of the albedo, and the most a vein may differ from the leaf round it
INSIDE_PX = 4                           # away from the rim, where vendors round the normals off
AGREE = .4                              # correlation of the veins in the two pictures from which they count as one pattern
LUMA = np.array([.2126, .7152, .0722])


def shown_leaves(asset, variant):
    """The leaves a variant shows: by part ("Leaf_01") the outlines by their number, and the usual length of a leaf against the width of its map.
    Maps draw their leaves at any size, so everything on a leaf is measured by that length."""
    outlines = json.loads((asset/f"derived/{variant}-leaf-pictures.json").read_text(encoding="utf-8"))
    weights = record_of(asset, variant)["leaf-shape"]["pictures"]
    found = {}
    for part, drawn in outlines.items():
        used = {number: outline for number, outline in enumerate(drawn) if weights.get(f"{part}/{number}")}
        if used:
            found[part] = used, float(np.median([np.hypot(*np.subtract(outline["tip"], outline["base"])) for outline in used.values()]))
    return found


def linear(path):
    """A picture in linear light at the working size."""
    shown = np.asarray(Image.open(path).convert("RGB").resize((SIZE_PX, SIZE_PX), Image.BOX), np.float32)/255
    return np.where(shown <= .04045, shown/12.92, ((shown+.055)/1.055)**2.4)


def without_veins(picture, blade, fine_px):
    """The picture without its fine pattern; nothing from outside the leaves runs in."""
    weight = np.maximum(gaussian_filter(blade, fine_px), 1e-3)
    return np.dstack([gaussian_filter(picture[..., channel]*blade, fine_px)/weight for channel in range(3)])


def stops(picture):
    """Lightness in doublings."""
    return np.log2(picture @ LUMA+1e-3)


def hue_of(picture):
    """The colour alone, at lightness 1."""
    return picture/np.maximum(picture @ LUMA, 1e-4)[..., None]


def save(path, picture):
    """Write linear light as an ordinary picture."""
    shown = np.where(picture <= .0031308, picture*12.92, 1.055*np.maximum(picture, 0)**(1/2.4)-.055)
    Image.fromarray(np.rint(255*np.clip(shown, 0, 1)).astype(np.uint8)).save(path)


def normal_slope(path, blade):
    """The mean slope of the normal picture on the leaves, against the direction most of it has."""
    normal = np.asarray(Image.open(path).convert("RGB").resize((SIZE_PX, SIZE_PX), Image.BOX), np.float32)[..., :2]/127.5-1
    on_leaves = normal[gaussian_filter(blade, INSIDE_PX) > .98]
    return float(np.sqrt(((on_leaves-np.median(on_leaves, axis=0))**2).sum(1).mean()))


def with_veins(maps, stem, length, out):
    """Write the two pictures of one leaf map. length: of a leaf, against the width of the map. Returns the slope of its normal picture."""
    opacity = Image.open(maps/f"{stem}_opacity.jpg").convert("L").resize((SIZE_PX, SIZE_PX), Image.BOX)
    blade = (np.asarray(opacity) > 128).astype(np.float32)
    fine_px = FINE*length*SIZE_PX
    pictures = {name: linear(maps/f"{stem}_{name}.jpg") for name in ("albedo", "translucency")}
    broad = {name: without_veins(picture, blade, fine_px) for name, picture in pictures.items()}
    veins = {name: stops(pictures[name])-stops(broad[name]) for name in pictures}
    inside = gaussian_filter(blade, fine_px) > .98
    agreement = float(np.corrcoef(*(gaussian_filter(veins[name], 1)[inside] for name in pictures))[0, 1])
    one_pattern = agreement >= AGREE
    print(f"LEAF PICTURES {stem}: veins agree {agreement:+.2f}", "" if one_pattern else "- those of the albedo laid into the translucency", flush=True)
    hues = {name: hue_of(picture) for name, picture in pictures.items()}
    if not one_pattern:
        veins["translucency"], hues["translucency"] = veins["albedo"], hue_of(broad["translucency"])
    for name, picture in pictures.items():
        times = 1 if one_pattern and name == "translucency" else STRONGER         # thickness_look.py darkens veins there: twice makes grooves
        raised = hues[name]*((broad[name] @ LUMA)*2**np.clip(times*veins[name], -LIMIT_STOPS, LIMIT_STOPS))[..., None]
        save(out/f"{stem}_{name}-veins.png", np.where(blade[..., None] > 0, raised, picture))
    return normal_slope(maps/f"{stem}_normal.jpg", blade)


def main():
    """The pictures of every leaf map a variant shows."""
    asset, variant = Path(sys.argv[1]), sys.argv[2]
    out = near_folder(asset, variant)
    out.mkdir(parents=True, exist_ok=True)
    stems = {f"{map_stem(asset)}{part}": length for part, (_, length) in shown_leaves(asset, variant).items()}
    slopes = {stem: round(with_veins(asset/"maps", stem, length, out), 3) for stem, length in stems.items()}
    (out/NORMAL_SLOPES).write_text(json.dumps(slopes, indent=1)+"\n")
    print("NORMAL SLOPES", slopes)


if __name__ == "__main__":
    main()
