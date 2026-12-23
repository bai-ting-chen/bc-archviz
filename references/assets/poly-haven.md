# Poly Haven
Use when: a material, HDRI or model comes from Poly Haven. Shared steps: index.md › From search to file.

- Search: `python scripts/assets/polyhaven_fetch.py search <textures|hdris|models> <category>` prints ids by popularity. It
  matches categories only; for names and tags, filter `api.polyhaven.com/assets?t=<textures|hdris|models>`.
- Look: put 10-20 thumbnails in one image (`cdn.polyhaven.com/asset_img/thumbs/<id>.png?width=300`). An HDRI is judged on
  its equirect instead: `references/scene/lighting/hdri.md` §4 step 1.
- Fetch: `python scripts/assets/polyhaven_fetch.py tex <id> --resolution 2k`, `hdri <id> --resolution 4k` or
  `model <id> --resolution 2k`. Textures: maps diff, arm, nor_gl, disp, with `dimensions_mm` in `meta.json`. Models: a
  `.blend` with its maps in `textures/`.

HTTP 520–525 is Cloudflare: retry the same call.
