"""Round leaf stalks in the place of the vendor's flat strips (stalk_strips.py), joined to the built twig and the built leaf."""
import bpy
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import numpy as np
import OpenImageIO as oiio

from materials.vegetation.leaf_blades import unit

SIDES = 6
LEAF_WITHIN_M, WOOD_WITHIN_M = .05, .03 # how far the built leaf and twig may lie from the vendor's
INTO_WOOD_M = .0006
TONES, TONE_SEED = (.8, 1.2), 7         # from stalk to stalk
ROUGHNESS = .45
END_RISE_M, END_WIDTH = (.00046, .00068), (.81, .40)              # the last two rings of a stalk, past its end: height, and share of its width


def sweep(path, diameter_m, sides):
    """Rings of points along each path, thicker at the twig, with a rounded end that lies in the leaf's midrib."""
    delta = np.diff(path, axis=1)
    length = np.linalg.norm(delta, axis=2)
    distance_m = np.cumsum(np.pad(length, ((0, 0), (1, 0))), axis=1)
    direction = unit(delta)
    axis = np.concatenate((direction[:, :1], unit(direction[:, :-1]+direction[:, 1:]), direction[:, -1:]), axis=1)
    # Transport the frame around the curve, including a hooked leaf end.
    radial = np.empty_like(axis)
    first = axis[:, 0]
    radial[:, 0] = unit(np.cross(first, np.eye(3)[np.abs(first).argmin(1)]))
    for i in range(1, path.shape[1]):
        previous = radial[:, i-1]
        normal = axis[:, i]
        radial[:, i] = unit(previous-normal*(previous*normal).sum(1, keepdims=True))
    across = np.cross(axis, radial)
    turn = (np.arange(sides)*2*np.pi/sides).astype(np.float32)[None, None, :, None]
    spokes = radial[:, :, None]*np.cos(turn)+across[:, :, None]*np.sin(turn)
    radius_m = .5*diameter_m*(1+.30*np.clip(1-distance_m/.003, 0, 1)**2)
    points = path[:, :, None]+radius_m[:, :, None, None]*spokes
    rise_m, shrink = np.array(END_RISE_M, np.float32), np.array(END_WIDTH, np.float32)*(.5*diameter_m)
    center = path[:, -1:, :]+rise_m[None, :, None]*axis[:, -1:, :]
    return np.concatenate((points, center[:, :, None]+shrink[None, :, None, None]*spokes[:, -1:]), axis=1)


def topology(stations, sides):
    """Corners and starts of the faces of one stalk: quad walls and two closed ends."""
    row, side = np.indices((stations-1, sides)).reshape(2, -1)
    adjacent = (side+1) % sides
    walls = row[:, None]*sides+np.stack((side, adjacent, adjacent+sides, side+sides), 1)
    cap = np.arange(sides)
    index = np.r_[walls.ravel(), cap[::-1], cap+(stations-1)*sides].astype(np.int32)
    starts = np.r_[np.arange(len(walls))*4, walls.size, walls.size+sides].astype(np.int32)
    return index, starts


def shell(points, index, starts, name):
    """One mesh object of many stalks, all of the same faces."""
    count, stations, sides, _ = points.shape
    mesh = bpy.data.meshes.new(name)
    item = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(item)
    mesh.vertices.add(count*stations*sides)
    mesh.vertices.foreach_set("co", points.astype(np.float32, copy=False).ravel())
    offset = np.arange(count, dtype=np.int32)[:, None]
    mesh.loops.add(count*len(index))
    mesh.loops.foreach_set("vertex_index", (index+offset*(stations*sides)).ravel())
    mesh.polygons.add(count*len(starts))
    mesh.polygons.foreach_set("loop_start", (starts+offset*len(index)).ravel())
    mesh.update(calc_edges=True)
    return item


def painted_colour(stem, part, box):
    """Mean linear colour of the stalk in the vendor's leaf picture."""
    pixels = {}
    for kind in ("albedo", "opacity"):
        source = oiio.ImageInput.open(f"{stem}{part}_{kind}.jpg")
        height, width = source.spec().height, source.spec().width
        left, right = int(box[0]*width), int(box[2]*width)+1
        top, bottom = int((1-box[3])*height), int((1-box[1])*height)
        pixels[kind] = source.read_image(0, 0, 0, source.spec().nchannels, oiio.FLOAT)[top:bottom, left:right]
        source.close()
    seen = pixels["albedo"][..., :3][pixels["opacity"][..., 0] > .5]
    return np.where(seen > .04045, ((seen+.055)/1.055)**2.4, seen/12.92).mean(0)


def material(name, colour):
    """Plain surface in the stalk's colour, each stalk in a tone of its own."""
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    nodes, links = made.node_tree.nodes, made.node_tree.links
    surface = nodes["Principled BSDF"]
    tone, scaled = nodes.new("ShaderNodeAttribute"), nodes.new("ShaderNodeVectorMath")
    tone.attribute_name, scaled.operation = "stalk-tone", "SCALE"
    scaled.inputs[0].default_value = tuple(float(value) for value in colour)
    links.new(tone.outputs["Fac"], scaled.inputs["Scale"])
    links.new(scaled.outputs["Vector"], surface.inputs["Base Color"])
    surface.inputs["Roughness"].default_value = ROUGHNESS
    return made


def joined(paths, feet, wood):
    """The paths with their ends moved onto the feet of the built leaves and into the built twigs; the way between goes along evenly."""
    search = KDTree(len(feet))
    for number, foot in enumerate(feet):
        search.insert(foot, number)
    search.balance()
    skins = [BVHTree.FromObject(item, bpy.context.evaluated_depsgraph_get()) for item in wood]
    change = np.zeros((len(paths), 2, 3))
    for number, (start, end) in enumerate(paths[:, [0, -1]]):
        foot, _, gap_m = search.find(end)
        if gap_m < LEAF_WITHIN_M:
            change[number, 1] = np.subtract(foot, end)
        hits = [hit for skin in skins if (hit := skin.find_nearest(start, WOOD_WITHIN_M))[0] is not None]
        if hits:
            place, normal, _, _ = min(hits, key=lambda hit: hit[3])
            change[number, 0] = np.subtract(place, start)-INTO_WOOD_M*np.array(normal)
    step_m = np.linalg.norm(np.diff(paths, axis=1), axis=2)
    share = np.pad(np.cumsum(step_m, axis=1), ((0, 0), (1, 0)))/np.maximum(step_m.sum(1), 1e-9)[:, None]
    moved_mm = 1000*np.linalg.norm(change, axis=2)
    print("STALK ends moved mm p50/99, twig", np.percentile(moved_mm[:, 0], (50, 99)).round(1), "leaf",
          np.percentile(moved_mm[:, 1], (50, 99)).round(1), "| without a twig near", int((moved_mm[:, 0] == 0).sum()), flush=True)
    return paths+change[:, :1]*(1-share)[..., None]+change[:, 1:]*share[..., None]


def build(paths, boxes, stem, diameter_m, feet, wood):
    """All stalks as one object. boxes: where each leaf material shows its stalk (stalk_strips.py). feet: of the built leaves."""
    points = sweep(joined(paths, feet, wood), diameter_m, SIDES)
    index, starts = topology(points.shape[1], SIDES)
    item = shell(points, index, starts, "leaf-stalks")
    item.data.polygons.foreach_set("use_smooth", np.tile(np.arange(len(starts)) < len(starts)-2, len(paths)))
    tone = np.random.default_rng(TONE_SEED).uniform(*TONES, len(paths))
    item.data.attributes.new("stalk-tone", "FLOAT", "FACE").data.foreach_set("value", np.repeat(tone, len(starts)).astype(np.float32))
    colour = np.mean([painted_colour(stem, part, box) for part, box in boxes.items()], axis=0)
    item.data.materials.append(material("leaf-stalk", colour))
    print("STALK colour", colour.round(3), "stalks", len(paths), flush=True)
    return item
