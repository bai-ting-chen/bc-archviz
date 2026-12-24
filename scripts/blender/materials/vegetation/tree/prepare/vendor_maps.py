"""The vendor's own maps of a tree: all there, all readable, and the tree's picture coordinates on them. Every map is looked at, also those the
builder does not use, since a pack with a broken one is a broken download (RULES.md AST_05)."""
import numpy as np
from PIL import Image

WOOD_MAPS, LEAF_MAPS = ("albedo", "normal", "glossiness"), ("albedo", "normal", "glossiness", "opacity", "translucency")
ON_A_LEAF = .5                          # least share of the leaf faces whose middle lies on a leaf of the leaf map


def sizes_px(folder, stem, part, faults):
    """Width and height of each map of a part. What is missing or broken is added to faults."""
    found = {}
    for kind in LEAF_MAPS if part.startswith("Leaf") else WOOD_MAPS:
        name = f"{stem}{part}_{kind}.jpg"
        try:
            with Image.open(folder/name) as picture:
                picture.load()
                found[kind] = picture.size
        except FileNotFoundError:
            faults.append(f"{name} is missing")
        except OSError as error:
            faults.append(f"{name} cannot be read ({error})")
    return found


def on_a_leaf(opacity_path, uv):
    """Share of the faces whose middle lies on an opaque pixel."""
    with Image.open(opacity_path) as picture:
        opaque = np.asarray(picture.convert("L")) > 127
    middle = uv.mean(1) % 1
    rows, columns = opaque.shape
    return float(opaque[((1-middle[:, 1])*rows).astype(int) % rows, (middle[:, 0]*columns).astype(int) % columns].mean())


def check(asset, tree, stem):
    """Stop with every fault found; otherwise print one line per part and return the size of its albedo."""
    folder, faults, albedo_px = asset/"maps", [], {}
    knots = tree.get("knots")
    for holder in (tree, *([knots] if knots else ())):
        for number, part in enumerate(map(str, holder["parts"])):
            sizes = sizes_px(folder, stem, part, faults)
            uv = holder["uv"][holder["slot"] == number]
            if not np.isfinite(uv).all() or not np.ptp(uv.reshape(-1, 2), axis=0).all():
                faults.append(f"{part} has no usable picture coordinates")
                continue
            low, high = uv.reshape(-1, 2).min(0), uv.reshape(-1, 2).max(0)
            line = f"VENDOR MAPS {part}: {len(sizes)} maps {sorted(set(sizes.values()))} px, {len(uv)} faces, u {low[0]:.2f} to {high[0]:.2f}, v {low[1]:.2f} to {high[1]:.2f}"
            if "opacity" in sizes:
                share = on_a_leaf(folder/f"{stem}{part}_opacity.jpg", uv)
                line += f", {share:.0%} of them on a leaf"
                if share < ON_A_LEAF:
                    faults.append(f"only {share:.0%} of the faces of {part} lie on a leaf of its map")
            print(line, flush=True)
            albedo_px[part] = sizes.get("albedo")
    if faults:
        raise SystemExit(f"the vendor's maps in {folder} are not in order: {'; '.join(faults)}")
    return albedo_px
