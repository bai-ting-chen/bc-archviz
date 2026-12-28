"""Near leaves with a real shape from a small store: every leaf of the map, cut along its outline by prepare/leaf_thickness.py, is bent in a few ways and
gets bulging fields and a rim with thickness. The planted leaves are exchanged for instances; the memory holds the store, not the leaves."""
import bpy
from mathutils import Matrix
import numpy as np

from materials.vegetation.tree.check.build_check import stored_values
from materials.vegetation.tree.near_leaves.leaf_files import file_of
from materials.vegetation.tree.near_leaves.leaf_layout import OWN_PLACE, layout_of
from materials.vegetation.tree.near_leaves.leaf_nodes import picture_nodes

FOLDS = -.6, -.25, .08, .28, .5, .8     # slope of the two halves; below 0 the edges hang
BENDS = -.04, .04, .12                  # rise of the middle of the midrib over its ends, against the length
STEEPEST = 1.5                          # slope above which a leaf is rolled; it stays the planted one, for the store has no rolls
ARCH, WAVE, WAVES = (.16, .05), .035, (1.2, 2.6)          # arch of a half against its width (mean, spread), height of the waves, how many along a leaf
BULGE, RIM_THICKNESS = .008, .0045      # against the length of the leaf; .45 mm on a leaf of 10 cm
SAME_PICTURE = .02                      # how far foot and tip may lie from those of a stored leaf on the map
SEED = 22


def exchange(item, folder, is_wanted, look):
    """Exchange leaves of one planted leaf object; there they shrink to a point. folder: of prepare/leaf_thickness.py. is_wanted: tells from the middles
    of all leaves in the world which. look: group "shape" of the recipe. Returns the new objects, in a collection of their own beside the
    planted ones, so that a view layer that leaves the tree out leaves them out too."""
    mesh = item.data
    layout, matrix = layout_of(mesh), np.array(item.matrix_world)
    points = stored_values(mesh.vertices, "co", 3).reshape(layout.leaves, layout.points, 3)
    blades = points.reshape(layout.leaves, -1, layout.columns, 3)
    frames, slope, sag = lie_of(blades, layout)
    wanted = is_wanted(points.mean(1)@matrix[:3, :3].T+matrix[:3, 3])
    chosen = np.flatnonzero(wanted & (np.abs(slope) <= STEEPEST))
    flat = dict(np.load(folder/"flat-leaves.npz"))
    names = sorted({name.rpartition("/")[0] for name in flat})
    picture, slot = pictures_shown(mesh, layout, chosen, flat, names, folder)
    fold, bend = (np.abs(values[chosen]-np.array(steps)[:, None]).argmin(0) for values, steps in ((slope, FOLDS), (sag, BENDS)))

    own_values = values_of_leaves(mesh, layout)
    materials = [for_instances(material, own_values) for material in mesh.materials]
    collection = bpy.data.collections.new(f"{item.name}-near")
    collection.hide_render = item.hide_render
    for beside in item.users_collection:
        beside.children.link(collection)
    store, made = {}, []
    for index, leaf in enumerate(chosen):
        key = picture[index], fold[index], bend[index], slot[index]
        if key not in store:
            store[key] = modelled(flat, names[key[0]], FOLDS[key[1]], BENDS[key[2]], materials[key[3]], len(store), look)
        new = bpy.data.objects.new(f"{item.name}-near-{index:05d}", store[key])
        new.matrix_world = Matrix((matrix@frames[leaf]).tolist())
        for name in item.keys():
            new[name] = item[name]
        for name, values in own_values.items():
            new[f"own-{name}"] = float(values[leaf])
        collection.objects.link(new)
        made.append(new)
    points[chosen] = points[chosen][:, :1]
    mesh.vertices.foreach_set("co", points.ravel())
    mesh.update()
    print("MODELLED LEAVES", len(made), "of", int(wanted.sum()), "wanted on", item.name, "from", len(store), "meshes; rolled and left", int(wanted.sum())-len(made),
          "; slope p5/50/95", np.percentile(slope[wanted], [5, 50, 95]).round(2) if wanted.any() else "-", flush=True)
    return made


def lie_of(blades, layout):
    """Of every blade its frame (across, along and up times its length, and its foot), the slope of its halves and the sag of its midrib."""
    midrib = blades[:, :, layout.midrib]
    foot, tip = midrib[:, 0], midrib[:, -1]
    length = np.linalg.norm(tip-foot, axis=1)
    along = (tip-foot)/length[:, None]
    edges = (blades[:, :, -1]-blades[:, :, 0]).mean(1)
    across = edges-along*(edges*along).sum(1, keepdims=True)
    across /= np.linalg.norm(across, axis=1, keepdims=True)
    up = np.cross(across, along)
    arms = (blades-midrib[:, :, None])[:, :, [0, -1]]
    lift = (arms*up[:, None, None]).sum(-1).mean((1, 2))
    reach = np.abs((arms*across[:, None, None]).sum(-1)).mean((1, 2))
    frames = np.zeros((len(blades), 4, 4))
    for column, values in enumerate((across, along, up)):
        frames[:, :3, column] = values*length[:, None]
    frames[:, :3, 3], frames[:, 3, 3] = foot, 1
    sag = ((midrib[:, midrib.shape[1]//2]-(foot+tip)/2)*up).sum(1)/length
    return frames, lift/reach, sag


def pictures_shown(mesh, layout, chosen, flat, names, folder):
    """Which stored leaf every chosen blade shows, by its place on the map, and its material slot."""
    corners = 4*layout.faces
    uv = stored_values(mesh.uv_layers[0].data, "uv", 2).reshape(layout.leaves, corners, 2)[chosen]
    on_leaf = stored_values(mesh.loops, "vertex_index", kind=np.int32)[:corners] % layout.points
    foot, tip = (uv[:, np.argmax(on_leaf == point)] for point in (layout.midrib, layout.points-1-layout.midrib))
    slot = stored_values(mesh.polygons, "material_index", kind=np.int32)[chosen*layout.faces]
    parts = np.array([part_of(material, folder) for material in mesh.materials])[slot]
    away = np.stack([np.linalg.norm(foot-flat[f"{name}/foot"], axis=1)+np.linalg.norm(tip-flat[f"{name}/tip"], axis=1)+(parts != name.split("/")[0]) for name in names], 1)
    if len(chosen) and away.min(1).max() > SAME_PICTURE:
        raise ValueError(f"leaves of {mesh.name} do not lie on the pictures in {folder}: prepare the variant that is planted")
    return away.argmin(1), slot


def part_of(material, folder):
    """The name of its leaf map, "Leaf_01"."""
    stems = {stem for stem, kind in picture_nodes(material).values() if kind == "albedo"}
    return file_of(folder, stems, "_thickness.png").name.removesuffix("_thickness.png")[-len("Leaf_01"):]


def values_of_leaves(mesh, layout):
    """The values that every leaf has for itself, such as its tone, by name."""
    return {attribute.name: stored_values(attribute.data, "value")[::layout.faces] for attribute in mesh.attributes
            if attribute.domain == "FACE" and attribute.data_type == "FLOAT"}


def for_instances(material, own_values):
    """The material for instances: the values of a leaf come from the object, and no picture cuts the outline."""
    material = material.copy()
    tree = material.node_tree
    for node in tree.nodes:
        if node.type == "ATTRIBUTE" and node.attribute_type == "GEOMETRY" and node.attribute_name in own_values:
            node.attribute_name, node.attribute_type = f"own-{node.attribute_name}", "OBJECT"
    leaf, followers = cut_by_opacity(tree)
    for socket in followers:
        tree.links.new(leaf, socket)
    return material


def cut_by_opacity(tree):
    """The mix of a transparent shader with the leaf, wherever it sits: haze mixes the sky over it. Returns the leaf's socket and the inputs that the
    mix feeds."""
    found = []
    for node in (node for node in tree.nodes if node.type == "MIX_SHADER"):
        sources = [socket.links[0].from_socket for socket in node.inputs if socket.type == "SHADER" and socket.links]
        leaf = [source for source in sources if source.node.type != "BSDF_TRANSPARENT"]
        if len(sources) == 2 and len(leaf) == 1:
            found.append((leaf[0], [link.to_socket for link in node.outputs[0].links]))
    if len(found) != 1:
        raise ValueError(f"a leaf material should have one mix that cuts by opacity, found {len(found)}")
    return found[0]


def height_over_midrib(x, y, bulge, fold, bend, random, look):
    """How far every point of a leaf of length 1 lies over its midrib's chord. Returns that and the place across each half, 0 to 1."""
    side = (x > 0).astype(int)
    widest = np.array([np.abs(x[x < 0]).max(), x[x > 0].max()])[side]
    out = np.abs(x)/widest
    arch = 4*out*(1-out)*widest*random.normal(*ARCH, 2)[side]
    wave = np.abs(random.normal(0, WAVE))*np.sin(2*np.pi*random.uniform(*WAVES)*y+random.uniform(0, 2*np.pi, 2)[side])
    wave *= out**1.7*np.clip(3*y, 0, 1)                   # most at the edge, none at the foot
    fields = BULGE*(bulge-.5)*np.clip(8*(1-out), 0, 1)
    height = np.abs(x)*fold+4*look["sag"]*bend*y*(1-y)+look["arch"]*arch+look["wave"]*wave+look["bulge"]*fields
    return height, out


def modelled(flat, name, fold, bend, material, number, look):
    """One leaf of the store as a mesh of length 1, its foot at 0, growing along y."""
    local, bulge, triangles, ring = (flat[f"{name}/{field}"] for field in ("local", "bulge", "triangles", "ring"))
    x, y = local.T
    height, out = height_over_midrib(x, y, bulge, fold, bend, np.random.default_rng([SEED, number]), look)
    top = np.c_[x/np.sqrt(1+fold**2), y, height]
    below = top[ring]-[0, 0, RIM_THICKNESS*look["rim_thickness"]]
    here, after = np.arange(len(ring)), np.roll(np.arange(len(ring)), -1)
    walls = np.concatenate([np.c_[ring[here], len(top)+here, len(top)+after], np.c_[ring[here], len(top)+after, ring[after]]])
    faces = np.concatenate([triangles, walls])
    mesh = bpy.data.meshes.new(f"near-leaf-{number:03d}")
    mesh.from_pydata(np.concatenate([top, below]).tolist(), [], faces.tolist())
    mesh.materials.append(material)
    own = np.c_[.5+.5*np.sign(x)*out, np.clip(y, 0, 1)]
    for layer, values in (("picture", flat[f"{name}/uv"]), (OWN_PLACE, own)):
        values = np.concatenate([values, values[ring]])[faces.ravel()]
        mesh.uv_layers.new(name=layer, do_init=False).data.foreach_set("uv", values.astype(np.float32).ravel())
    mesh.polygons.foreach_set("use_smooth", np.r_[np.ones(len(triangles), bool), np.zeros(len(walls), bool)])
    mesh.update()
    return mesh
