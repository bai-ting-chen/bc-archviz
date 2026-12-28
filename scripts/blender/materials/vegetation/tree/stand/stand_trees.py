"""Stored trees ready for a stand: bark that differs from tree to tree, and pictures of the size a stand needs. Making that takes minutes for each
species, so it is kept beside the tree, library/local/<tree>/derived/stand-<variant>-light.blend, and made again only when the stored tree, its
record, the picture of scars, the bark settings of the stand or the code of the bark has changed. What is in the scene already is not touched."""
import hashlib
import json
from pathlib import Path

import bpy

from materials.vegetation.tree import stored_trees
from materials.vegetation.tree.stand import fresh_bark, leaner_pictures

SCARS = "bark-scars"                    # folder in library/local that prepare/prepare_scars.py fills; without it trees have no scars of their own
CODE = Path(__file__).parents[1]
MADE_FROM = "stand-made-from"


def bark_change(local):
    """Settings of the bark for a stand: values of its own for every tree, and scars if there is a picture of some."""
    return {"in_a_stand": True, "scars_folder": SCARS if (local/SCARS/"scars.png").exists() else None}


def made_from(asset, variant, stored):
    """What decides how the tree looks in a stand, as one short text."""
    change = bark_change(asset.parent)
    scars = (asset.parent/SCARS/"scars.png").read_bytes() if change["scars_folder"] else b""
    digest = hashlib.sha1(json.dumps(change).encode()+scars+(asset/f"{variant}.json").read_bytes()+(CODE/"tree_defaults.json").read_bytes())
    digest.update(f"{stored.stat().st_size} {stored.stat().st_mtime_ns}".encode())
    for file in sorted([*(CODE/"bark").glob("*.py"), CODE/"stand/fresh_bark.py", CODE/"stand/leaner_pictures.py"]):
        digest.update(file.read_bytes())
    return digest.hexdigest()


def load(path):
    """The objects of a .blend."""
    with bpy.data.libraries.load(str(path)) as (there, here):
        here.objects = there.objects
    return list(here.objects)


def ready(local, kind):
    """The objects of a tree for a stand. local: library/local. kind: "<tree>/<variant>-light"."""
    tree, _, variant = kind.partition("/")
    asset, variant = local/tree, variant.removesuffix("-light")
    stored = stored_trees.stored_path(asset, f"{variant}-light")
    kept, wanted = asset/f"derived/stand-{variant}-light.blend", made_from(asset, variant, stored)
    note = kept.with_suffix(".made-from")
    if kept.exists() and note.exists() and note.read_text() == wanted:
        return load(kept)
    foreign = {image: image.colorspace_settings.name for image in bpy.data.images}
    objects = load(stored)
    fresh_bark.renew(objects, asset, variant, bark_change(local))
    leaner_pictures.given_back(objects, foreign)
    pictures = asset/"derived/stand-pictures"
    pictures.mkdir(exist_ok=True)
    leaner_pictures.lean(objects, pictures, foreign)
    bpy.data.libraries.write(str(kept), set(objects), path_remap="RELATIVE_ALL", compress=True)
    note.write_text(wanted)
    print("STAND TREE made", kind, round(kept.stat().st_size/1e6), "MB", flush=True)
    return objects


class StandKinds(stored_trees.TreeKinds):
    """The kinds of tree in a stand, each loaded once."""

    def __init__(self, local):
        super().__init__(local/"any", [])
        self.local = local
        if not bark_change(local)["scars_folder"]:
            print(f"STAND without scars: {local/SCARS/'scars.png'} is missing (prepare/prepare_scars.py makes it)", flush=True)

    def stored(self, kind):
        """The objects of a kind."""
        if kind not in self.loaded:
            objects = ready(self.local, kind)
            self.share_pictures(objects)
            self.loaded[kind] = objects
        return self.loaded[kind]
