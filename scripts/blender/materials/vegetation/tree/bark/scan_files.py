"""The files of a bark scan: its maps by name, and what its source wrote down. Used with and without Blender."""
import json
from pathlib import Path

# What Quixel, Poly Haven and ambientCG call their maps, and the channel that holds a one-value map.
MAP_NAMES = {"BaseColor": ("_BaseColor.", "_diff_", "_Color."), "Normal": ("_Normal.", "_nor_gl_", "_NormalGL."),
             "Displacement": ("_Displacement.", "_disp_"), "Roughness": ("_Roughness.", "_arm_")}
PICTURE_FORMATS = ".jpg", ".png"        # an .exr of the same map beside them is left alone
VALUE_CHANNEL = {"_arm_": "Green"}      # Poly Haven packs occlusion, roughness and metal in one picture
RIDGE_COUNT_SHARE = .35                 # a ridge counts when it stands this share of the relief's spread above its cracks


def scan_maps(folder):
    """The path of each map of a scan."""
    pictures = [file for file in sorted(Path(folder).iterdir()) if file.suffix in PICTURE_FORMATS]
    maps = {name: next((file for file in pictures if any(kind in file.name for kind in kinds)), None) for name, kinds in MAP_NAMES.items()}
    missing = [f"{name} (*{'*, *'.join(MAP_NAMES[name])}*)" for name, path in maps.items() if path is None]
    if missing:
        raise FileNotFoundError(f"{folder} lacks as {' or '.join(PICTURE_FORMATS)}: {', '.join(missing)}")
    return maps


def recorded_values(folder):
    """Every value the source wrote down, also a 0: Quixel in <id>.json, Poly Haven in meta.json."""
    found = {}

    def collect(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if item not in (None, "", []) and not isinstance(item, dict):
                    found.setdefault(key, item)
                collect(item)
        elif isinstance(value, list):
            for item in value:
                collect(item)

    for file in (folder/f"{folder.name}.json", folder/"meta.json"):
        if file.exists():
            collect(json.loads(file.read_text(encoding="utf-8")))
    return found
