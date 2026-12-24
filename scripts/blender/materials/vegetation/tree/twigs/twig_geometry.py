"""Put grown shoots in the place of the vendor's thin branches, round the leaves, which stay as they are."""
import numpy as np
from mathutils.bvhtree import BVHTree
import bpy

from materials.vegetation.leaf_blades import feet_and_directions, unit
from materials.vegetation.tree.twigs import twig_store, twig_tubes
from materials.vegetation.tree.twigs.twig_sections import cross_sections, thin_shoots


def leaf_contacts(tree, blades):
    """Where the leaves sit on the twigs, and which way they leave: the feet of the vendor's stalks, or of the leaves themselves
    where the stalks are painted in the leaf pictures."""
    stalks = np.flatnonzero(np.char.startswith(tree["parts"], "Branch")[tree["slot"]])
    if not len(stalks):
        return feet_and_directions(blades)
    points, _, _, starts, roots, ends = cross_sections(tree["triangles"][stalks], tree["maxtree-uv"][stalks, :, 1])
    centre = np.add.reduceat(tree["vertices"][points], starts, axis=0)/np.diff(np.r_[starts, len(points)])[:, None]
    return centre[roots], unit(centre[ends]-centre[roots])


def install(tree, thick, faces_fields, corner_fields, shoots):
    """Replace the vendor's branches in the tree. New wood takes its bark attributes from the vendor face it replaces. Returns thick for the
    new faces."""
    faces, source, wrap = shoots["faces"], shoots["source"], shoots["wrap"]
    keep = np.ones(len(thick), bool)
    keep[shoots["replaced"]] = False
    maxtree_uv = np.stack((wrap, shoots["along"][faces]), axis=2)
    for layer, uv in (("uv", maxtree_uv*tree["uv-scale"][source, None]), ("maxtree-uv", maxtree_uv)):
        tree[layer] = np.vstack((tree[layer][keep], uv.astype(np.float32)))
    tree["triangles"] = np.vstack((tree["triangles"][keep], shoots["vertex"][faces]))
    tree["bark-bud"] = np.r_[np.zeros(len(tree["vertices"]), np.float32), shoots["bud"]]
    tree["vertices"] = np.vstack((tree["vertices"], shoots["points"]))
    tree["slot"] = np.r_[tree["slot"][keep], tree["slot"][source]]
    tree["normals"] = np.vstack((tree["normals"][keep], shoots["normals"][faces]))
    for name, values in faces_fields.items():
        faces_fields[name] = np.r_[values[keep], values[source]]
    for name, values in corner_fields.items():
        corner_fields[name] = np.vstack((values[keep], wrap if name == "bark-wrap" else values[source]))
    return np.r_[thick[keep], np.zeros(len(source), bool)]


def rebuild(tree, density, leaves, blades, thick, faces_fields, corner_fields, views, clustered_end_buds, stored_in):
    """Grow the shoots, or take them from the store beside the tree. leaves: the built leaf object; blades: its arrays. A small tree may have
    none: then all its wood gets relief."""
    chosen = thin_shoots(tree, density, thick)
    if not len(chosen):
        return thick
    inputs = {name: tree[name] for name in ("vertices", "triangles", "normals", "maxtree-uv", "slot", "parts", "bark-swellings")}
    inputs |= {"density": density, "thick": thick, "leaf points": blades["vertices"]}

    def grow():
        surface = BVHTree.FromObject(leaves, bpy.context.evaluated_depsgraph_get())
        return twig_tubes.grow(tree, chosen, surface, *leaf_contacts(tree, blades), views, clustered_end_buds)
    return install(tree, thick, faces_fields, corner_fields, twig_store.recalled(stored_in, inputs, views, clustered_end_buds, grow))
