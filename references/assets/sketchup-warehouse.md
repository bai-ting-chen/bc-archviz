# 3D Warehouse
Use when: no maker offers the piece of furniture, lamp or prop as a file. Shared steps: index.md › From search to file.

Anyone can upload. A fit has the real piece's proportions and its size within a few percent, and enough polygons for its
size in the frame; a verified maker's upload wins over a better preview.
- Search: `python scripts/assets/sketchup_warehouse.py search <rows> "<piece> [maker or model]"`. Verified makers come
  first, then by downloads; `size` is width x depth x height.
- Fetch: `python scripts/assets/sketchup_warehouse.py fetch <name> <id>`, then `bpy.ops.import_scene.gltf`. Check the size
  against the row, and the maps (RULES AST_05).
