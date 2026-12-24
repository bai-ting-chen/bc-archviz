"""Built trees kept as .blend files, to stand in other scenes: neighbours of another variant or species, full or light.

A stored tree lies beside the tree it was built from, library/local/<tree>/derived/built-<variant>[-light].blend. Elsewhere a kind is named
"<variant>", "<variant>-light" or "<tree>/<variant>-light". Its materials know the width of its own trunk, so each variant keeps its own; the
pictures of a species are shared."""
import hashlib

import bpy


def stored_path(asset, kind):
    """asset: folder of the scene's own tree, library/local/<tree>."""
    tree, _, variant = kind.rpartition("/")
    return (asset.parent/tree if tree else asset)/f"derived/built-{variant}.blend"


def store(built, asset, variant, light):
    """Write a checked tree. The pictures stay outside, by paths relative to the file, so the project can move."""
    path = stored_path(asset, variant+("-light" if light else ""))
    bpy.data.libraries.write(str(path), set(built.objects), path_remap="RELATIVE_ALL", compress=True)
    print("STORED", path.name, round(path.stat().st_size/1e6), "MB", flush=True)
    return path


def picture_key(image):
    """What makes two pictures the same: the file, or the content of a calculated one, whose name says too little; and how it is read."""
    content = hashlib.sha1(image.packed_file.data).digest() if image.packed_file else bpy.path.abspath(image.filepath, library=image.library)
    return content, image.colorspace_settings.name, image.alpha_mode


class TreeKinds:
    """The kinds of tree in a scene: its own, and each stored one loaded once. A kind is a list of objects."""

    def __init__(self, asset, own_objects):
        self.asset, self.own_objects, self.loaded, self.pictures = asset, own_objects, {}, {}
        self.share_pictures(own_objects)

    def share_pictures(self, objects):
        """One copy of every picture; a stored variant brings those of its species again."""
        materials = {material for item in objects for material in item.data.materials if material}
        nodes = [node for material in materials for node in material.node_tree.nodes if node.type == "TEX_IMAGE" and node.image]
        kept = {image: self.pictures.setdefault(picture_key(image), image) for image in {node.image for node in nodes}}
        for node in nodes:
            node.image = kept[node.image]

    def stored(self, kind):
        """The objects of a stored kind."""
        if kind not in self.loaded:
            path = stored_path(self.asset, kind)
            if not path.exists():
                raise FileNotFoundError(f"{path} is missing: build and store this kind first (view \"store\" of trial_scene.py)")
            with bpy.data.libraries.load(str(path)) as (there, here):
                here.objects = there.objects
            self.share_pictures(here.objects)
            self.loaded[kind] = list(here.objects)
        return self.loaded[kind]

    def with_own(self, kinds):
        """The scene's own tree and the stored kinds, each as a list of objects."""
        return [self.own_objects]+[self.stored(kind) for kind in kinds]
