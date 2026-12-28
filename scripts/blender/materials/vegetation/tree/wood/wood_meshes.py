"""The wood of a tree as Blender meshes: displaced trunk and limbs, thin wood, and the vendor's bark knots.

The attributes written here are what the shader knows of a place. On displaced wood: "bark-wrap" and "bark-shift" (winding round the limb,
and one turn in the picture), "bark-girth", "bark-size" (ridge size, 1 is the scan's own), "bark-joint-uv" and "bark-joint-wrap" (a second
set of coordinates and its share: the parent's bark at a joint, elsewhere the next ridge set), "bark-separate", "bark-trunk", "bark-facing",
"skin-uv" and "skin-shift" (coordinates without ridge sets, for smooth skin), and the places of bark_places.py. "maxtree-uv" keeps the
vendor's coordinates in whole turns."""
from mathutils.bvhtree import BVHTree
import numpy as np

from materials.vegetation.tree.bark import bark_materials
from materials.vegetation.tree.bark.scan_facts import NO_SCAN, full_size_pixels_per_m, wood_pixels_per_m
from materials.vegetation.tree.bark.thin_wood import height_name
from materials.vegetation.tree.mesh_objects import mesh_object
from materials.vegetation.tree.wood import bark_knots, bark_places, joint_shape, joint_turns, mesh_mends, plate_size, ridge_count, ring_folds, root_toes, trunk_foot
from materials.vegetation.tree.wood.branch_bases import inserted_bark
from materials.vegetation.tree.wood.joint_pictures import ease_pinches, joint_coordinates

PLATES_FINER_AT_PLACES = .1             # share by which plates are finer on the sheltered flank
LIMB_SIZE_SPREAD = .25                  # how far a limb's bark may be coarser or finer than its girth asks


def add_attribute(mesh, name, kind, domain, values):
    """Store values as an attribute of a mesh."""
    field = "vector" if kind == "FLOAT_VECTOR" else "value"
    mesh.attributes.new(name, kind, domain).data.foreach_set(field, np.asarray(values, np.float32).ravel())


def bark_attributes(mesh, bark_faces, bark_corners, chosen):
    """The fields every wood mesh carries."""
    for name, values in bark_faces.items():
        add_attribute(mesh, name, "FLOAT", "FACE", values[chosen])
    for name, values in bark_corners.items():
        add_attribute(mesh, name, "FLOAT", "CORNER", values[chosen])


def build_wood(tree, thick, bark_faces, bark_corners, stem, derived, look):
    """Build the wood of a prepared tree and return its objects. The arrays of the tree are used up."""
    pinched = bark_corners.pop("pinched")       # only for the coordinates, not for the shader
    parts, slot = [str(p) for p in tree["parts"]], tree["slot"]
    wood = ~np.char.startswith(tree["parts"], "Leaf")[slot]
    heights = {part: (derived/"relief" if part.startswith("Trunk") else derived)/height_name(part) for part in parts}
    plain = [bark_materials.thin_material(stem, part, look, heights) for part in parts if not part.startswith("Leaf")]
    roots, bases, turns, raised, contacts, displaced = inserted_bark(
        tree, thick, bark_faces["bark-shift"], bark_corners["bark-wrap"], bark_corners["bark-girth"], look)
    thin = build_thin_wood(tree, wood & ~displaced, plain, bark_faces, bark_corners, roots[~raised], bases[~raised], turns[~raised],
                           stem, heights, look)
    trunk = build_displaced_wood(tree, displaced, bark_faces, bark_corners, pinched, roots[raised], bases[raised], turns[raised], contacts, stem, look)
    return [thin, trunk]+([build_knots(trunk, tree["knots"], stem, look)] if "knots" in tree else [])


def build_knots(trunk, knots, stem, look):
    """The vendor's bark knots, unchanged, with the girth of the wood they sit on; and how far they and the trunk are from their
    visible edge."""
    wood = trunk.data
    points, faces, girth_m = np.empty(3*len(wood.vertices), np.float32), np.empty(len(wood.loops), np.int32), np.empty(len(wood.loops), np.float32)
    wood.vertices.foreach_get("co", points)
    wood.loops.foreach_get("vertex_index", faces)
    wood.attributes["bark-girth"].data.foreach_get("value", girth_m)
    on_knots, on_trunk, wood_face = bark_knots.fields(
        knots, points.reshape(-1, 3), faces.reshape(-1, 3),
        lambda places, corners: BVHTree.FromPolygons(places.tolist(), corners.tolist(), all_triangles=True))
    materials = [bark_materials.knot_material(stem, part, look) for part in map(str, knots["parts"])]
    item = mesh_object("bark-knots", knots["vertices"], knots["triangles"], knots["uv"].reshape(-1, 2), materials, knots["slot"])
    add_attribute(item.data, "bark-knot", "FLOAT", "POINT", on_knots)
    add_attribute(wood, "bark-knot", "FLOAT", "POINT", on_trunk)
    add_attribute(item.data, "bark-girth", "FLOAT", "POINT", girth_m.reshape(-1, 3)[wood_face].mean(1))
    return item


def build_thin_wood(tree, chosen, materials, bark_faces, bark_corners, roots, bases, turns, stem, heights, look):
    """Everything that is not displaced. Only faces beside a joint pay for reading the parent's pictures as well."""
    used, faces = np.unique(tree["triangles"][chosen], return_inverse=True)
    vertices, faces = tree["vertices"][used], faces.reshape(-1, 3)
    slot, on_joint = tree["slot"][chosen].copy(), np.searchsorted(used, roots)
    if len(roots):
        active = np.zeros(len(vertices), bool)
        active[on_joint] = bases[:, 2] > 0
        covered = active[faces].any(axis=1)
        for index in np.unique(slot[covered]):
            slot[covered & (slot == index)] = len(materials)
            materials.append(bark_materials.thin_material(stem, str(tree["parts"][index]), look, heights, at_joint=True))
    item = mesh_object("twigs-and-branches", vertices, faces, tree["uv"][chosen].reshape(-1, 2), materials, slot)
    item.data.uv_layers.new(name="maxtree-uv").data.foreach_set("uv", tree["maxtree-uv"][chosen].ravel())
    item.data.normals_split_custom_set(tree["normals"][chosen].reshape(-1, 3).astype(np.float32))
    bark_attributes(item.data, bark_faces, bark_corners, chosen)
    if "bark-bud" in tree:                      # only grown shoots have buds
        add_attribute(item.data, "bark-bud", "FLOAT", "POINT", tree["bark-bud"][used])
    if len(roots):
        for name, data in (("bark-joint-uv", bases), ("bark-joint-wrap", turns)):
            values = np.zeros_like(vertices, dtype=np.float32)
            values[on_joint] = data
            add_attribute(item.data, name, "FLOAT_VECTOR", "POINT", values)
    return item


def build_displaced_wood(tree, chosen, bark_faces, bark_corners, pinched, roots, bases, turns, contacts, stem, look):
    """Trunk and limbs as one welded surface, whose face corners keep their own coordinates."""
    windings, maxtree_uv, wrap = tree["bark-island"], tree["maxtree-uv"][chosen], bark_corners["bark-wrap"][chosen]
    shift, slot, trunk = bark_faces["bark-shift"][chosen], tree["slot"][chosen], tree["bark-trunk"]
    vertices = mesh_mends.untwisted(tree["vertices"], tree["triangles"][chosen], maxtree_uv, windings)
    vertices = ring_folds.smoothed(vertices, tree["triangles"][chosen], maxtree_uv, windings)
    corner = vertices[tree["triangles"][chosen]].reshape(-1, 3)
    _, first, faces = np.unique(np.round(corner, 4), axis=0, return_index=True, return_inverse=True)
    faces, uv = faces.reshape(-1, 3), tree["uv"][chosen]
    points = root_toes.pulled_out(corner[first], look["root_toes"])
    root_toes.widen_picture(corner[first], points, faces, uv)
    girth_m = bark_corners["bark-girth"][chosen]
    separate = np.isin(tree["triangles"][chosen].ravel()[first], roots)

    contact = joint_shape.shape(points, faces, windings, girth_m.mean(1), contacts, separate)
    ease_pinches(points, faces, uv, windings, tree["bark-scale"], pinched[chosen], look)
    joint_turns.follow_parents(points, faces, uv, windings, girth_m.mean(1))
    fields, bend = bark_places.places(points, faces, windings, maxtree_uv, wrap, girth_m, contacts, separate, contact, trunk)
    uv[..., 0] += bend*shift[:, None]
    girth_m[trunk] = trunk_foot.bark_girth(points[faces[trunk]][..., 2], girth_m[trunk], tree["trunk-girth-m"])
    size = plate_size.follow(faces, uv, windings, plate_size.at_places(fields, PLATES_FINER_AT_PLACES))
    size = size*(1+LIMB_SIZE_SPREAD*fields["bark-limb"])        # the same all round a limb, so the ridge sets take it up alone
    joint, turn = joint_coordinates(points, faces, uv, windings, shift, wrap, girth_m, slot, tree["bark-scale"], look)
    if len(roots):
        attached = np.isin(tree["triangles"][chosen], roots)
        at = np.searchsorted(roots, tree["triangles"][chosen][attached])
        joint[attached], turn[attached] = bases[at], turns[at]
    one_piece, one_piece_shift = uv.copy(), shift.copy()
    cracks = look["scan"] != NO_SCAN
    if cracks:                                  # else there are no ridges to count, and the picture runs on in one piece
        restless = np.maximum(fields["bark-saddle"], fields["bark-ledge"])
        ridge_count.follow_girth(points, faces, uv, tree["bark-piece"], wrap, shift, slot, girth_m, tree["trunk-girth-m"], size[faces], restless,
                                 joint, turn, look, tree["bark-added"])
    bark_faces["bark-shift"][chosen], bark_corners["bark-girth"][chosen] = shift, girth_m
    bark_corners["bark-size"][chosen] = (full_size_pixels_per_m(look["scan"], look["trunk_picture_px"][0]) /
                                         wood_pixels_per_m(girth_m, tree["trunk-girth-m"], look))

    materials = [bark_materials.thick_material(stem, str(part), look) for part in tree["parts"] if part.startswith("Trunk")]
    item = mesh_object("trunk-and-limbs", points, faces, uv.reshape(-1, 2), materials, slot)
    mesh = item.data
    mesh.uv_layers.new(name="maxtree-uv").data.foreach_set("uv", maxtree_uv.ravel())
    if cracks:                                  # for the smooth skin of thin wood, where a jump between ridge sets would show
        mesh.uv_layers.new(name="skin-uv").data.foreach_set("uv", one_piece.ravel())
        add_attribute(mesh, "skin-shift", "FLOAT", "FACE", one_piece_shift)
    bark_attributes(mesh, bark_faces, bark_corners, chosen)
    for name, values in (fields | {"bark-separate": separate}).items():
        add_attribute(mesh, name, "FLOAT", "POINT", values)
    add_attribute(mesh, "bark-trunk", "FLOAT", "FACE", trunk)
    add_attribute(mesh, "bark-joint-uv", "FLOAT_VECTOR", "CORNER", joint)
    add_attribute(mesh, "bark-joint-wrap", "FLOAT_VECTOR", "CORNER", turn)
    facing = np.empty(len(mesh.vertices)*3, np.float32)
    mesh.vertices.foreach_get("normal", facing)
    add_attribute(mesh, "bark-facing", "FLOAT_VECTOR", "POINT", facing)
    divide = item.modifiers.new("render-detail", "SUBSURF")
    divide.uv_smooth = "PRESERVE_BOUNDARIES"
    divide.use_adaptive_subdivision = True
    print("RELIEF faces", int(chosen.sum()), flush=True)
    return item
