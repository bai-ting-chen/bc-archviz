"""Keep grown shoots beside the tree's other derived files. Growing them takes minutes, loading them seconds."""
import hashlib
import json
from pathlib import Path

import numpy as np

from materials.vegetation import leaf_blades
from materials.vegetation.tree import connected, mesh_objects

KEPT_FILES = 4                          # per tree; one file is about half a gigabyte
VIEW_FIELDS = "eye_m", "target_m", "lens_mm"             # what decides which wood is seen close


def key(inputs, views, clustered_end_buds):
    """Covers everything that shapes the shoots: tree, leaves, cameras and code. Bark size, colour and depth are not part of it."""
    digest = hashlib.sha1()
    for path in (*sorted(Path(__file__).parent.glob("twig_*.py")), *(Path(module.__file__) for module in (leaf_blades, connected, mesh_objects))):
        digest.update(path.read_bytes())
    near = {name: [views[name][field] for field in VIEW_FIELDS] for name in ("leaf", "trunk")}
    digest.update(json.dumps([near, clustered_end_buds], sort_keys=True).encode())
    for name in sorted(inputs):
        digest.update(f"{name} {inputs[name].dtype} {inputs[name].shape}".encode())
        digest.update(np.ascontiguousarray(inputs[name]).view(np.uint8))
    return digest.hexdigest()[:12]


def recalled(folder, inputs, views, clustered_end_buds, grow):
    """The arrays that grow() returns, from the store when the same shoots were grown before."""
    path = folder/f"grown-twigs-{key(inputs, views, clustered_end_buds)}.npz"
    if path.exists():
        print("TWIG reused", path.name, flush=True)
        path.touch()
        return dict(np.load(path))
    shoots = grow()
    partial = path.with_suffix(".partial.npz")          # a stopped build must not leave half a file under the real name
    np.savez(partial, **shoots)
    partial.replace(path)
    for old in sorted(folder.glob("grown-twigs-*.npz"), key=lambda p: p.stat().st_mtime)[:-KEPT_FILES]:
        old.unlink()
    print("TWIG stored", path.name, flush=True)
    return shoots
