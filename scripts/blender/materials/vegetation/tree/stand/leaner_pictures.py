"""Pictures at the size a stand needs. A tree by itself is looked at from an arm's length; in a stand a ridge of bark is some ten pixels wide, and
the pictures made for the near view fill the card.

Calculated pictures come with 32 bits a channel: half of that shows no difference. They go through a file, since Cycles takes 16 bits only from one.

A picture that was in the scene before is never changed: its trees go on using it, and the stand gets a copy."""
import hashlib
from pathlib import Path

import bpy
import numpy as np
import OpenImageIO as oiio

from materials.vegetation.tree.bark.picture_arrays import MADE_FROM

MOST_PX = 2048
ENCODED = "blocks", "outlines", "centres"   # pictures of numbers from prepare_scan.py: averaged, a number means another plate


def pictures_of(objects):
    """Every picture the materials of these objects read, with its nodes."""
    found = {}
    for material in {material for item in objects for material in item.data.materials if material}:
        for node in material.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image:
                found.setdefault(node.image, []).append(node)
    return found


def halved(image, folder):
    """A calculated picture from a file with 16 bits a channel, averaged down where it is larger than MOST_PX. The file is named by what the picture
    was made from, without the number Blender adds to a name in use, so that the variants of a species share it (stored_trees.py)."""
    width, height = image.size
    pixels = np.empty(width*height*4, np.float32)
    image.pixels.foreach_get(pixels)
    step = max(1, max(width, height)//MOST_PX)
    pixels = pixels.reshape(height//step, step, width//step, step, 4).mean((1, 3))[::-1]           # a file begins at the top
    path = Path(folder)/f"{bpy.path.clean_name(image.name.split('.')[0])}-{hashlib.sha1(str(image.get(MADE_FROM) or bpy.path.abspath(image.filepath)).encode()).hexdigest()[:8]}.exr"
    file = oiio.ImageOutput.create(str(path))
    file.open(str(path), oiio.ImageSpec(pixels.shape[1], pixels.shape[0], 4, oiio.HALF))
    file.write_image(np.ascontiguousarray(pixels))
    file.close()
    result = bpy.data.images.load(str(path))
    result.colorspace_settings.name = "Non-Color"
    return result


def reduced(image, is_foreign):
    """A picture from a file, averaged down and kept inside the .blend. Its path no longer names the file, or a tree built later would find it
    under that name and take it for the whole picture; the file's name stays readable."""
    image = image.copy() if is_foreign else image
    image.scale(*(side*MOST_PX//max(image.size) for side in image.size))
    image.filepath_raw = f"//{MOST_PX}-px/{Path(image.filepath_raw).name}"
    image.pack()
    return image


def given_back(objects, foreign):
    """Pictures that were in the scene before read again as they did; where these trees read them otherwise they get a copy. foreign: colour space of each."""
    used = pictures_of(objects)
    for image, colours in foreign.items():
        if image.colorspace_settings.name != colours:
            own = image.copy()
            for node in used.get(image, []):
                node.image = own
            image.colorspace_settings.name = colours


def lean(objects, folder, foreign):
    """Make the pictures of these trees leaner. folder: for the files, which stay beside the tree. foreign: pictures that were in the scene before
    these trees; they stay as they are."""
    before = after = 0
    for image, nodes in pictures_of(objects).items():
        is_float, lighter = image.is_float, image
        before += image.size[0]*image.size[1]*(16 if is_float else 4)
        if is_float:
            lighter = halved(image, folder)
        elif max(image.size) > MOST_PX and not any(word in image.name for word in ENCODED):
            lighter = reduced(image, image in foreign)
        for node in nodes:
            node.image = lighter
        after += lighter.size[0]*lighter.size[1]*(8 if is_float else 4)
        if is_float and image not in foreign:
            bpy.data.images.remove(image)
    print("PICTURES", round(before/1e6), "MB, now", round(after/1e6), "MB", flush=True)
