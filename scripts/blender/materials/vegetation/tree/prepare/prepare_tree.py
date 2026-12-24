"""Read from a stored tree variant what the builder needs: leaf outlines and places, bark height, bark density, and the wood that gets
relief. Takes half a minute to two minutes, without Blender:

    uv run --no-project --with numpy --with pillow --with scipy --with scikit-image python prepare_tree.py <tree folder> <variant>

The tree folder holds <variant>.npz (extract_tree.py) and the vendor's maps in maps/. Results lie in derived/, named after the variant; the
pictures of bark height belong to the maps and serve every variant."""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from materials.vegetation.leaf_prepare import card_points, leaf_outlines, vendor_leaves
from materials.vegetation.tree import tree_facts
from materials.vegetation.tree.prepare import vendor_maps, wood_facts

CHART_PX = 1600


def last_file(asset, variant):
    """Written when all the others are, so it tells whether a variant is prepared."""
    return asset/f"derived/{variant}-thick-bark.npy"


def leaf_chart(albedo_path, outlines, output):
    """The leaf map with the number of each picture on its leaf, to choose by."""
    with Image.open(albedo_path) as picture:
        chart = picture.convert("RGB").resize((CHART_PX, CHART_PX))
    draw = ImageDraw.Draw(chart)
    for number, outline in enumerate(outlines):
        x, y = (np.add(outline["base"], outline["tip"])/2*(1, -1)+(0, 1))*CHART_PX
        draw.text((x, y), str(number), fill="white", stroke_fill="black", stroke_width=4, font_size=CHART_PX//32, anchor="mm")
    chart.save(output, quality=90)


def prepare(asset, variant):
    """Write everything for one variant. Pictures of its wood are made for its own parts; another variant may use others."""
    derived, stem = asset/"derived", tree_facts.map_stem(asset)
    tree = tree_facts.with_parts_in_order(dict(np.load(asset/f"{variant}.npz")))
    sizes_px = vendor_maps.check(asset, tree, stem)
    leaves = [part for part in sizes_px if part.startswith("Leaf")]
    wood = [part for part in sizes_px if part not in leaves]
    (derived/"relief").mkdir(parents=True, exist_ok=True)
    pictures = {part: leaf_outlines(asset/"maps"/f"{stem}{part}_opacity.jpg", *card_points(tree, part)) for part in leaves}
    (derived/f"{variant}-leaf-pictures.json").write_text(json.dumps(pictures, indent=1))
    np.savez(derived/f"{variant}-leaves.npz", **vendor_leaves(tree, pictures))
    for part, outlines in pictures.items():
        chart = derived/f"{variant}-{part.lower().replace('_', '-')}-numbers.jpg"
        leaf_chart(asset/"maps"/f"{stem}{part}_albedo.jpg", outlines, chart)
        print("LEAF PICTURES", part, len(outlines), "numbered in", chart, flush=True)
    for part in wood:
        name = f"{part.lower().replace('_', '-')}-height.png"
        wood_facts.bark_height(asset/"maps"/f"{stem}{part}_normal.jpg", derived/name)
        if part.startswith("Trunk"):
            wood_facts.furrowed_height(derived/name, asset/"maps"/f"{stem}{part}_albedo.jpg", derived/"relief"/name)

    density = wood_facts.bark_density(tree, sizes_px)
    np.save(derived/f"{variant}-bark-density.npy", density)
    np.save(derived/f"{variant}-bark-distortion.npy", wood_facts.uv_distortion(tree, density, sizes_px))
    thick = wood_facts.thick_bark(tree)
    np.save(last_file(asset, variant), thick)
    print("THICK WOOD", int(thick.sum()), "faces, up to m", round(float(tree["vertices"][tree["triangles"][thick]][..., 2].max()), 1), flush=True)


if __name__ == "__main__":
    folder, name = Path(sys.argv[1]), sys.argv[2]
    if last_file(folder, name).exists():
        raise SystemExit(f"{name} of {folder.name} is prepared already; delete its files in derived/ to do it again")
    prepare(folder, name)
