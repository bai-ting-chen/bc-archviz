"""Check a built tree before it is rendered or stored: broken numbers, missing pictures, implausible bark, lost leaves, loose wood.

It cannot see everything. Forks, the undersides of limbs, stubs and leaf outlines are for the eye (references: trees.md)."""
import math

from mathutils.bvhtree import BVHTree
import numpy as np

from materials.vegetation.tree.check import level_rings, loose_wood, picture_faults
from materials.vegetation.tree.connected import near_any

OPEN_END_M, SAME_PLACE_M = .025, .1     # radius from which an open end is a fault, and how close a known one has to be
LARGEST_BARK, WITHOUT_BARK = 2.5, .01   # against the scan's own ridge size; share of the bark that may have no size
LEAF_WITHIN_M = .05                     # a blade turned away from its neighbours keeps its foot about here


def stored_values(items, field, width=1, kind=np.float32):
    """An array of one property of all items."""
    result = np.empty(len(items)*width, kind)
    items.foreach_get(field, result)
    return result.reshape(-1, width) if width > 1 else result


class WoodMesh:
    """The arrays of one wood object."""

    def __init__(self, item):
        mesh = item.data
        self.name, self.mesh = item.name, mesh
        self.points = stored_values(mesh.vertices, "co", 3)
        self.faces = stored_values(mesh.loops, "vertex_index", 1, np.int32).reshape(-1, 3)
        self.uv = {layer.name: stored_values(layer.data, "uv", 2) for layer in mesh.uv_layers}
        self.fields = {attribute.name: stored_values(attribute.data, *(("value",) if attribute.data_type == "FLOAT" else ("vector", 3)))
                       for attribute in mesh.attributes if attribute.name.startswith("bark-")}

    def number_faults(self):
        """Every value is finite, and every face has its material."""
        values = {"position": self.points} | self.uv | self.fields
        found = [f"{self.name}: {name} has numbers that are not finite" for name, v in values.items() if not np.isfinite(v).all()]
        slot = stored_values(self.mesh.polygons, "material_index", 1, np.int32)
        if slot.max(initial=0) >= max(1, len(self.mesh.materials)):
            found.append(f"{self.name}: a face uses a material that does not exist")
        return found

    def winding_faults(self):
        """The vendor's coordinates are kept in whole turns: where bark goes round, U is the winding."""
        winding = self.fields["bark-wrap"]
        differs = (winding != 0) & (abs(self.uv["maxtree-uv"][:, 0]-winding) > 1e-5)
        return [f"{self.name}: maxtree-uv differs from the winding on {differs.sum()} corners"] if differs.any() else []

    def size_faults(self):
        """The bark has a plausible size everywhere; a few vendor faces have no usable coordinates."""
        size = self.fields["bark-size"]
        print("CHECK", self.name, "bark size p0/50/100", np.percentile(size, (0, 50, 100)).round(3), flush=True)
        without = np.mean(size <= 0)
        if without <= WITHOUT_BARK and size.max() <= LARGEST_BARK:
            return []
        return [f"{self.name}: {without:.1%} of the bark has no size, largest {size.max():.2f} (limit {LARGEST_BARK})"]

    def ring_faults(self):
        """No bark changes at one height all round the trunk."""
        corner = self.faces.ravel()
        girth_m = np.bincount(corner, self.fields["bark-girth"])/np.maximum(np.bincount(corner), 1)
        on = np.unique(self.faces[self.fields["bark-trunk"] > .5])
        around, height_m, width_m, thick = level_rings.trunk_laid_flat(self.points[on].astype(float), girth_m[on])
        places = {name: v[on][thick] for name, v in self.fields.items() if name != "bark-knot" and len(v) == len(self.points) and v.ndim == 1}
        return [f"{self.name}: {name} changes by {share:.2f} all round the trunk {at_m:.1f} m above its foot (limit {level_rings.MOST})"
                for name, share, at_m in level_rings.rings(around[thick], height_m[thick], places, width_m)]

    def bark_picture_faults(self, layer):
        """The picture in this UV layer runs through on the trunk and is nowhere pulled into streaks."""
        trunk = self.fields["bark-trunk"] > .5
        points, faces, picture = self.points.astype(float), self.faces[trunk], self.uv[layer].reshape(-1, 3, 2)[trunk]
        girth_m = np.median(self.fields["bark-girth"].reshape(-1, 3)[trunk])
        cut, cut_m = picture_faults.largest_cut(points, faces, picture[..., 1], girth_m, self.fields["bark-crotch"])
        pulled, pulled_m = picture_faults.largest_stretch(points, faces, picture.astype(float), girth_m)
        print("CHECK", layer, "level cut", round(cut, 2), "of the way round at m", round(cut_m, 2), "| stretched", round(pulled, 2),
              "of a band at m", round(pulled_m, 2), flush=True)
        found = []
        if cut > picture_faults.MOST_CUT:
            found.append(f"{self.name}: the picture in {layer} breaks off on {cut:.0%} of the way round at {cut_m:.1f} m")
        if pulled > picture_faults.MOST_STRETCHED:
            found.append(f"{self.name}: the picture in {layer} is pulled into streaks on {pulled:.0%} of the trunk at {pulled_m:.1f} m")
        return found


def leaf_faults(built):
    """Every leaf of the vendor is built, at its place, and none of another variant."""
    lost = ~near_any(built.leaf_places.astype(float), built.leaf_feet.astype(float), LEAF_WITHIN_M)
    print("CHECK leaves placed", len(lost), "lost", int(lost.sum()), flush=True)
    if not lost.any():
        return []
    height_m = built.leaf_places[lost, 2]
    return [f"{lost.sum()} of {len(lost)} leaves are missing, between {height_m.min():.1f} and {height_m.max():.1f} m"]


def loose_wood_faults(meshes, known_open_ends):
    """No branch hangs in the air, and no tube shows its open end except for those the tree's record names."""
    first = np.cumsum([0]+[len(mesh.points) for mesh in meshes])
    found = loose_wood.faults(np.concatenate([mesh.points for mesh in meshes]).astype(float),
                              np.concatenate([mesh.faces+start for mesh, start in zip(meshes, first)]),
                              lambda places, corner: BVHTree.FromPolygons(places.tolist(), corner.tolist(), all_triangles=True))
    loose = [fault for fault in found if fault[0] == "loose branch"]
    ends = [(centre, radius_m) for kind, centre, radius_m in found if kind == "open end"]
    for name, these in (("loose branches", [fault[1:] for fault in loose]), ("open ends", ends)):
        print("CHECK", name, len(these), "largest", [(centre.round(2).tolist(), f"{radius_m*1000:.0f} mm") for centre, radius_m in these[:3]], flush=True)
    return ([f"{len(loose)} branches hang in the air"] if loose else [])+[
        f"a tube of {radius_m*2000:.0f} mm shows its open end at {centre.round(2).tolist()}: look at it, then name it in known_open_ends in the variant's record"
        for centre, radius_m in ends if radius_m > OPEN_END_M and not any(math.dist(centre, known) < SAME_PLACE_M for known in known_open_ends)]


def faults(built, known_open_ends):
    """All faults of a built tree (build_tree.BuiltTree), as sentences."""
    meshes = [WoodMesh(item) for item in built.wood]
    thin, trunk = meshes[:2]
    found = leaf_faults(built)+[fault for mesh in meshes for fault in mesh.number_faults()]
    found += thin.winding_faults()+trunk.winding_faults()+trunk.size_faults()+trunk.ring_faults()
    found += trunk.bark_picture_faults("vendor-uv" if built.one_picture else "skin-uv")
    found += loose_wood_faults([trunk, thin], known_open_ends)
    pictures = {node.image for item in built.objects for material in item.data.materials for node in material.node_tree.nodes
                if node.type == "TEX_IMAGE" and node.image}
    return found+[f"picture missing: {image.filepath}" for image in pictures if image.source == "FILE" and not image.size[0]]


def check(built, known_open_ends):
    """Print the faults and return whether there are none."""
    found = faults(built, known_open_ends)
    print("CHECK", "passed" if not found else "failed: "+"; ".join(found), flush=True)
    return not found
