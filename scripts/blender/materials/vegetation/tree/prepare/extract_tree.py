"""Store one variant of a Maxtree FBX as plain arrays in metres, so later steps need not open the vendor's large file.

    blender -b --python-exit-code 1 -P extract_tree.py -- <file.fbx> <object name> <tree folder>/<variant>.npz

Without the last two it lists the variants in the file, with what a choice needs: height, thickness of the stem, and how dense the crown is. Flowers and fruit are left out with their stalks; every other part stays."""
from pathlib import Path
import re
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from materials.vegetation.tree.connected import joined_points, near_any

LEFT_OUT = "Flower", "Fruit"            # parts that are neither wood nor leaf
STALKS = "Branch"
CHEST_M = 1.3
LEAF_WITHIN_M = .002                    # a stalk that carries a leaf touches it


def column(items, attribute, width, kind=np.float32):
    """One property of all items as an array."""
    values = np.empty(len(items)*width, kind)
    items.foreach_get(attribute, values)
    return values.reshape(-1, width)


def part_name(material):
    """Trunk_01, Branch_01, Leaf_01 and so on, from the end of the vendor's material name."""
    return re.search(r"[A-Za-z]+_\d+$", material.name.split(".")[0])[0]


def arrays_of(item):
    """The tree in metres. Volumes are drawn in centimetres or inches; the importer turns the file's unit into the object's scale."""
    mesh, metres_per_unit = item.data, item.matrix_world.median_scale
    if len(mesh.loops) != 3*len(mesh.polygons):
        raise SystemExit(f"{item.name} holds faces that are no triangles: this is not a Maxtree FBX")
    print("UNIT", round(metres_per_unit, 5), "m", flush=True)
    return {"vertices": column(mesh.vertices, "co", 3)*metres_per_unit,
            "triangles": column(mesh.loops, "vertex_index", 1, np.int32).reshape(-1, 3),
            "normals": column(mesh.corner_normals, "vector", 3).reshape(-1, 3, 3).astype(np.float16),
            "uv": column(mesh.uv_layers[0].data, "uv", 2).reshape(-1, 3, 2),
            "slot": column(mesh.polygons, "material_index", 1, np.int32)[:, 0].astype(np.int8),
            "parts": np.array([part_name(material) for material in mesh.materials])}


def bare_stalks(tree):
    """True for the faces of stalks that touch no leaf. Vendors store the stalks of flowers and fruit with those of the leaves, so they would
    hang bare."""
    stalk, leaf = (np.char.startswith(tree["parts"], kind)[tree["slot"]] for kind in (STALKS, "Leaf"))
    found = np.zeros(len(stalk), bool)
    if not stalk.any() or not leaf.any():
        return found
    triangles, places = tree["triangles"], tree["vertices"].astype(float)
    piece = joined_points(len(places), triangles[stalk])
    points = np.unique(triangles[stalk])
    carries_leaf = np.zeros(len(places), bool)
    carries_leaf[piece[points[near_any(places[points], places[np.unique(triangles[leaf])], LEAF_WITHIN_M)]]] = True
    found[stalk] = ~carries_leaf[piece[triangles[stalk][:, 0]]]
    return found


def without_flowers(tree):
    """The tree without flowers, fruit and their stalks."""
    kept_parts = ~np.logical_or.reduce([np.char.startswith(tree["parts"], kind) for kind in LEFT_OUT])
    if kept_parts.all():
        return tree
    kept = kept_parts[tree["slot"]] & ~bare_stalks(tree)
    print("LEFT OUT", tree["parts"][~kept_parts].tolist(), "and", int(np.sum(kept_parts[tree["slot"]] & ~kept)), "faces of their stalks", flush=True)
    used, triangles = np.unique(tree["triangles"][kept], return_inverse=True)
    return {"vertices": tree["vertices"][used], "triangles": triangles.reshape(-1, 3).astype(np.int32), "normals": tree["normals"][kept],
            "uv": tree["uv"][kept], "slot": (np.cumsum(kept_parts)-1)[tree["slot"][kept]].astype(np.int8), "parts": tree["parts"][kept_parts]}


def stem_width_m(tree):
    """Width of the thickest stem at chest height above the ground, which is height 0, from its girth: the longest line in which a level plane
    cuts the wood. 0 where no wood reaches that height. An estimate for choosing; the build measures the prepared trunk."""
    points = tree["vertices"].astype(float)
    wood = tree["triangles"][np.char.startswith(tree["parts"], "Trunk")[tree["slot"]]]
    away_m = points[:, 2]-CHEST_M
    sides = np.stack([wood, np.roll(wood, -1, axis=1)], 2)                  # the three sides of every face
    crosses = (away_m[sides[..., 0]] > 0) != (away_m[sides[..., 1]] > 0)
    ends = np.sort(sides[crosses], axis=1)                                  # two for each face that is cut
    share = away_m[ends[:, 0]]/(away_m[ends[:, 0]]-away_m[ends[:, 1]])
    places = points[ends[:, 0]]+share[:, None]*(points[ends[:, 1]]-points[ends[:, 0]])
    names, side = np.unique(ends, axis=0, return_inverse=True)
    line = joined_points(len(names), side.reshape(-1, 2))[side.reshape(-1, 2)[:, 0]]
    length_m = np.linalg.norm(places[1::2]-places[::2], axis=1)
    return np.bincount(line, length_m).max(initial=0)/np.pi


def surface_m2(points, faces):
    """Surface of every face."""
    corner = points[faces]
    return np.linalg.norm(np.cross(corner[:, 1]-corner[:, 0], corner[:, 2]-corner[:, 0]), axis=1)/2


def leaf_layers(tree):
    """How often the leaves would cover the ground under the crown: surface of the leaf cards against the ellipse the tree fills."""
    leaf = tree["triangles"][np.char.startswith(tree["parts"], "Leaf")[tree["slot"]]]
    across_m = np.ptp(tree["vertices"][:, :2], axis=0)
    return surface_m2(tree["vertices"], leaf).sum()/(np.pi/4*across_m.prod())


def main():
    """List the variants of a file, or store one."""
    source, *wanted = sys.argv[sys.argv.index("--")+1:]
    known = set(bpy.data.objects)
    bpy.ops.wm.fbx_import(filepath=source)
    variants = {item.name: item for item in bpy.data.objects if item not in known and item.type == "MESH"}
    if not wanted:
        for name, item in sorted(variants.items()):
            tree = arrays_of(item)
            print(f"VARIANT {name}: {len(item.data.polygons)} faces, {item.dimensions.z:.1f} m high, stem about {100*stem_width_m(tree):.0f} cm at chest height, "
                  f"leaves {leaf_layers(tree):.1f} times the ground they cover", flush=True)
        return
    name, output = wanted
    if name not in variants:
        raise SystemExit(f"no variant {name} in the file; it holds {sorted(variants)}")
    if Path(output).exists():
        raise SystemExit(f"{output} is there already")
    tree = without_flowers(arrays_of(variants[name]))
    np.savez(output, **tree)
    print("STORED", len(tree["triangles"]), "faces, height m", round(float(np.ptp(tree["vertices"][:, 2])), 2),
          {str(part): int((tree["slot"] == number).sum()) for number, part in enumerate(tree["parts"])}, flush=True)


main()
