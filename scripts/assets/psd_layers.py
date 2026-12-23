"""Save the picture layers of a layered PSD cutout as aligned, transparent PNGs."""
import io
import os
import re

from PIL import Image
from psd_tools import PSDImage

IGNORED_LAYERS = re.compile(r"badge|logo|icon", re.IGNORECASE)


def export_layers(psd_bytes, folder):
    """Write one full-canvas PNG per picture layer that is not empty, named after it; return the file names."""
    document = PSDImage.open(io.BytesIO(psd_bytes))
    names = []
    for layer in document.descendants():
        if layer.kind != "pixel" or IGNORED_LAYERS.search(layer.name):
            continue
        canvas = Image.new("RGBA", document.size)
        canvas.paste(layer.topil().convert("RGBA"), layer.offset)
        if canvas.getbbox() is None:
            continue
        names.append(re.sub(r"[^a-z0-9]+", "-", layer.name.lower()).strip("-") + ".png")
        canvas.save(os.path.join(folder, names[-1]))
    return names
