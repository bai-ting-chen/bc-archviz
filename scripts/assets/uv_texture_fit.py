"""Draw a model's UVs over a texture to prove the texture belongs to that model (RULES AST_05).

Usage (MCP venv python; Blender path as in machine-setup.md):
    python uv_texture_fit.py <model.usd|.fbx|.glb|.blend> <texture> <out.png> [--material <part of a name>]
Blender opens the model headless and writes each mesh's UV polygons (a sample of 3000 per mesh);
this script then draws them in red on the texture. They fit when the outlines sit on the painted
features (leaf outlines on a leaf sheet, bark strips on a bark map). --material keeps only faces
whose material name contains that text (e.g. TwoSided for Megaplants leaves).
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile

BLENDER = os.path.join(os.environ.get("PROGRAMFILES", r"C:\Program Files"), "Blender Foundation", "Blender 5.3", "blender.exe")
SAMPLE_FACES_PER_MESH = 3000
IMPORTERS = {".usd": "wm.usd_import", ".usda": "wm.usd_import", ".usdc": "wm.usd_import",
             ".fbx": "wm.fbx_import", ".glb": "import_scene.gltf", ".gltf": "import_scene.gltf"}


def dump_uvs_in_blender(model_path, json_path, material_filter):
    """Inside Blender: import the model and write sampled UV polygons per mesh to json_path."""
    import random
    import bpy
    extension = os.path.splitext(model_path)[1].lower()
    if extension == ".blend":
        bpy.ops.wm.open_mainfile(filepath=model_path)
    else:
        bpy.data.batch_remove(bpy.data.objects)  # a factory reset would disturb the user's extensions (blender-api-traps.md)
        module, operator = IMPORTERS[extension].split(".")
        getattr(getattr(bpy.ops, module), operator)(filepath=model_path)
    meshes = {}
    for obj in bpy.data.objects:
        if obj.type != "MESH" or not obj.data.uv_layers.active:
            continue
        mesh, uv = obj.data, obj.data.uv_layers.active.data
        names = [m.name if m else "" for m in mesh.materials]
        faces = [f for f in mesh.polygons
                 if not material_filter or (f.material_index < len(names) and material_filter in names[f.material_index])]
        sample = random.sample(faces, min(SAMPLE_FACES_PER_MESH, len(faces)))
        meshes[obj.name] = {"materials": names, "faces": len(faces),
                            "uv_faces": [[list(uv[i].uv) for i in f.loop_indices] for f in sample]}
    json.dump(meshes, open(json_path, "w"))


def draw(texture_path, meshes, out_path, size_px=1024):
    """Draw every UV polygon in red over the texture (alpha shown on white)."""
    from PIL import Image, ImageDraw
    texture = Image.open(texture_path).convert("RGBA")
    background = Image.new("RGBA", texture.size, (255, 255, 255, 255))
    background.alpha_composite(texture)
    image = background.convert("RGB").resize((size_px, size_px))
    pen = ImageDraw.Draw(image)
    for name, mesh in meshes.items():
        print(f"{name}: {mesh['faces']} faces, materials {mesh['materials']}")
        for face in mesh["uv_faces"]:
            tile_u, tile_v = (math.floor(min(axis)) for axis in zip(*face))  # shift the whole face into the first tile
            pen.polygon([((u - tile_u) * size_px, (1 - (v - tile_v)) * size_px) for u, v in face], outline=(255, 0, 0))
    image.save(out_path)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model")
    parser.add_argument("texture")
    parser.add_argument("out")
    parser.add_argument("--material", default="")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as scratch:
        json_path = os.path.join(scratch, "uvs.json")
        subprocess.run([BLENDER, "-b", "--python", os.path.abspath(__file__), "--",
                        "--in-blender", os.path.abspath(args.model), json_path, args.material],
                       check=True, capture_output=True)
        draw(args.texture, json.load(open(json_path)), args.out)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    if "--in-blender" in sys.argv:
        model_path, json_path, material_filter = sys.argv[sys.argv.index("--in-blender") + 1:][:3]
        dump_uvs_in_blender(model_path, json_path, material_filter)
    else:
        main()
