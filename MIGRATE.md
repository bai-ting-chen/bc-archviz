# MIGRATE: trees in a group, near leaves, free bark edits
From: LAPTOP-25

## What changed
- `materials.vegetation.tree.edit.bark_mask`: `rendered_coverage(folder, objects)` is gone; use `coverages(folder)`, which gives a function from an object's name to its
  share, and add up the objects. `coverage(path)` refuses a file that holds the objects of several view layers unless `view_layer=` names one.
- `bark/bark_materials.py`: `raised_by_skin` is now `raised_by`. `bark/bark_growth.py`: `threshold(g, cover)` takes the graph first; `grown` and `mossy` return the share of moss as
  a third value.
- `BarkGraph` (`bark/bark_graph.py`) takes the place of `CompactGraph` for whoever calls the bark helpers; bark settings put together by hand need `"in_a_stand": false` and
  `"scars_folder": null`, as in `tree_defaults.json`.
- Scanned bark on a tree that is **turned, mirrored or stretched** in the scene: crust, wear and growth sit up to a plate's width elsewhere than before, for the middle of a plate was looked up in the
  wrong space. Any other tree looks the same.
- Folded rings of a vendor trunk are mended at every build (`wood/ring_folds.py`). The log says how many; `built-*.blend` stored before keep the fold until they are stored again.

## Steps
- Only for scars on trees in a group: `library/local/bark-scars/` needs `scars.png`, or trees have no scars; `scars.json` beside it names its source, to make it anew (tree-stand.md).

## Check after pull
- `uv run --no-project --with numpy --with scipy --with opencv-python --with openexr python scripts/controls/vegetation/<name>.py` for `species_rules_check`, `stand_check`, `ring_folds_check` and `near_leaves_check`: the last line of each begins with ok.

# MIGRATE: signed edge-drip solves and explicit drainage inputs
From: LAPTOP-25

## What changed
- `EdgeDripParams` takes keywords only. For example, replace `EdgeDripParams(17, 1.0, 0.5, 0.015)`
  with `EdgeDripParams(seed=17, render_scale=1.0, wrap=0.5, tip_band_m=0.015)`. The `streams` default
  is `'solved'`, and its other supported value is `'drawn'`. Any other value raises an error.
- Pass `wrap=params.wrap` to `drip_detachment.detachment`. The parameter object supplies the default and
  detachment requires the keyword.
- Drawn-geometry settings (`rope_*`, `chain_*`, `bulb_*`, cone ratios, `pendant_diameter_m`,
  `column_period_s`, `column_reach_fraction`, `column_max_gap_m`, `satellite_fraction`,
  `drop_rope_diameter_ratio` and `drop_size_log_sigma`) live on `EdgeDripParams.drawn`
  (`DrawnRopeParams`). `breakup_share` is removed. Drop breakup uses the Weber number.
- `drip_sites.Site` takes `(distance_m, tip_point, point, region, flow, flow_m3_s, contact_radius_m)`.
  Supply custom sites with `edge_drips(..., sites=...)`. A custom head goes in `head=`.
- `drip_streams.hanging_stream` takes a `Rope`. `drip_drops.column` moved to `drawn_drips.column`.
  Use `drip_drops.ordinary_surface(axis_ratio_value, pear, sides, rings)` for a mode-shaped drop
  and `drip_wind.column_winds(sites, params, rng, outward)` for column winds.
- `drip_cones.cone_rings(site_point, contact_radius_m, depths_m, radii_m, cone_height_m, axis_point=None)`
  takes a profile and optional axis. `drip_cones.clear_faces` replaces `_clear_chords`.
- Snap sites before solving. `drip_threads.solve_threads` and each result of `solve_thread_sets` return a
  `ThreadSolve` (also `objects['threads']`); pass it whole to `edge_drips(..., solutions=...)`, which refuses it if
  the sites, solver jobs, camera solve mask or solver revision changed. To show only some sites, pass them with
  `solutions.select(kept)`. Plain solution lists and older caches are refused: solve again.
- `drainage_flow.strip_widths_m` and `site_flows_m3_s` require `edge_bounds_m=(start_m, end_m)`
  in place of `edge_length_m`; end strips reach the bounds, the gather reach applied to each side.
  `valley_drips.valley_sites` takes the horizontal run and the across-coordinate bounds.
- `trickle_thickness_m` is removed. Set `trickle_width_m` and `trickle_contact_angle_deg` to size the
  section (§4.3).
- Replace direct calls to `airborne_drops.stokes_speed_m_s` with `drip_drops.terminal_speed_m_s`
  (diameter in mm). Floating and shed drops share the same terminal-speed model.
- `EdgeDripParams.shutter_s` defaults to 1/2500 s. `EdgeDripParams.smear_s` and
  `AirborneParams.smear_s` default to 1/1000 s.
- `heavy_flow_m3_s` defaults to 0 m³/s (off). `cull_shed_drops` defaults to True and
  `shed_frame_margin` to 0.05. Culling applies after drift and retains off-frame threads.

## Steps
- Update local callers to keyword parameters, explicit wrap and drainage bounds. Regenerate unsigned
  solve caches before reusing them.
- For a drawn-rope build using Cycles exposure blur alone, choose `streams='drawn'`, set `smear_s=0`
  and set `shutter_s` to the intended exposure.

## Check after pull
- Run `slender_jet_check.py` with Blender's Python and `edge_drips_check.py` headless (water-edge-drips.md §3).

# MIGRATE: forward-only, self-contained skill; study closure rebuilt
From: LAPTOP-25

## What changed
- RULES GOV_01: the skill serves new studies only; every existing study counts as finished. New files and folders
  are kebab-case (AST_05); new studies are `studies/<yymmdd>-<topic>/` with `study-notes.md`.
- RULES GOV_02: the skill is self-contained. It runs with an empty CLAUDE.md and memory; machine files may name the
  skill but never its files or sections.
- `study_close.py` rebuilt (RULES AST_02, `references/workflow/study-close.md`, renamed from `study-lifecycle.md`):
  deletes an allow-list only; the study stays in place and gets `closed.md`.
- New rules PIP_02, VAL_05, MAT_09 (they were stated only in references before).
- Renamed study documents in the references: `loop-log.md`, `brief-/report-/review-<stage>.md`,
  `<topic>-sources.md`, `materials-schedule.md`, `pair-vNN.png`.

## Steps
- Add the kebab-case naming rule to your global `~/.claude/CLAUDE.md` (it does not sync through git).
- In this machine's project CLAUDE.md, AGENTS.md and memory files, remove pointers into the skill's files or sections and any
  copy of a skill rule; keep "use the bc-archviz skill" and facts about this machine.
- Do not run `study_close.py` on a study created before this change.

## Check after pull
- `python scripts/workflow/structure_check.py` reports 0 problems.

# MIGRATE: skill restructure (5ea2e80, 2026-10-26), if this machine has not applied it
From: LAPTOP-25

## What changed
- Scripts and Blender modules moved into topic folders (`scripts/workflow/`, `research/`, `review/`, `scene/`,
  `controls/<topic>/`; modules `core.*`, `scene.io.*`, `scene.lighting.*`, `materials.<family>.*`, `effects.*`,
  `renderer.*`). The full old → new list: `git show c54d5bf:MIGRATE.md`.
- V-Ray is retired; the skill has no V-Ray files.

## Steps
- Delete stale `__pycache__` folders in the skill folder.
- Delete `~/.claude/skills/vray` if it exists.
- Outside the skill (Blender MCP setup, `~/.codex/config.toml`, the `~/.agents/skills/bc-archviz` junction, any
  local script), replace old skill paths and module names using that list. Finished studies need no changes.
- Restart Claude Code so it reloads the skill.

# MIGRATE: forward-only shared rounded edges and crooked crack masks
From: LAPTOP-25

## What changed
- Removed `materials.wood.wood_arrises` / `round_arrises`. All geometry rounding uses `effects.round_edges.round_edges(obj, method='geometry')`.
- The shared scene radius is configured with `effects.round_edges.set_round_radius` before building. Defaults remain 2.5 mm, two segments and a 30-degree edge threshold.
- `effects.cracks.ribbon_masks` is replaced by `effects.crack_ribbon.crooked_ribbon_masks`.
- Also removed: `materials.wood.wood_wear` (import from `wood_damage` / `wood_shading`), `materials.wood.wood_uv.grain_uv`
  (use `archviz.directional_uv`), and the private `_GN`/`_input`/`_math`/`_range`/`_noise`/`_attr` re-exports of `effects.edge_wear`.
- The LuxCore dust bake now stores edge line (R) and dust (G); rebake cached dust PNGs.

## Steps
- Update external imports/callers of the removed names; use the shared layer directly. Do not recreate forwarding shims.

## Check after pull
- `rg "round_arrises|wood_arrises" scripts references` finds no callers or references.
- `python scripts/workflow/structure_check.py` reports 0 problems.

# MIGRATE: explicit edge-wear builders and lean controls
From: LAPTOP-25

## What changed
- `weathered_concrete`: `dirt_band` -> `line_width`, `dirt_amount` -> `line_amount`, `dust_band` -> `dust_width`.
- `edge_dirt_masks` now returns `(line, dust, vertex_join)`; `corner=False/True` becomes `kind='outside'/'corner'`.
  All shared dirt builders use `line_width` / `dust_width` instead of `line_w` / `dust_w`.
- Removed the overloaded `round_edges`: use `round_shader(g, normal, ...)`, `round_geometry(obj, ...)`,
  or `switch_rounding(material, ...)`; the boolean keyword is `rounded_edges` everywhere.
- Removed `effects.crack_path` and `crack_profile`; use `effects.crack_ribbon.crack_polylines(seed)` directly.
- The dirt lab removes `--reference-soffit`, `--cap-control`, `--vertex-before` and their one-off outputs.
  Scene and native board code now live in `controls/effects/edge_lab_common.py`.
- No forwarding shims. The protected edge-wear reference still names the old API; follow this section and
  the regenerated helper index until its owner revises that reference.

## Steps
- Update external callers to the names and return values above; do not replay controls for finished studies.

## Check after pull
- `python scripts/workflow/structure_check.py` reports 0 problems.
- Run `edge_wear_graph_check`, `wood_wear_graph_check`, and the affected helper regressions with local fixtures.

# MIGRATE: variation split into tiling, per-unit and surface marks
From: LAPTOP-25

## What changed
- Removed `effects.variation` and `references/effects/variation.md`. Use `effects.variation_tiling` (`anti_tile`),
  `effects.variation_per_unit_shading` (`unit_key`, `set_unit_keys`, `unit_values`, `random_tone_material`) and
  `effects.variation_surface_marks` (`macro_tone`, `grunge`, `patchy_extent`).
- References: `variation-tiling.md`, `variation-per-unit-shading.md`, `variation-per-unit-geometry.md`,
  `variation-surface-marks.md`. RULES MAT_05 and MAT_06 point to them.

## Steps
- Update external imports and links to the names above; no forwarding shims.

## Check after pull
- `rg "effects\.variation\b|variation\.md" scripts references` finds nothing.
- `python scripts/workflow/structure_check.py` reports 0 problems.

# MIGRATE: bitmap leak stain removed from concrete
From: LAPTOP-25

## What changed
- `concrete_study()` lost `stain`, `stain_mult` and `stain_map`; `weathered_concrete()` lost `stain`. The Megascans
  leak map (`library/local/leakage_tdlbbd1c`) is no longer loaded. Leak streaks come only from `add_leak_field` +
  `add_runoff` (edge-wear.md › Run-off).
- `render_variant.py stain=off` now cuts the run-off `leak streak mask`.

## Steps
- Drop `stain=`, `stain_mult=` and `stain_map=` from external calls to these two builders.

## Check after pull
- `rg "stain_map|stain_mult|stain=(True|False)" scripts` finds nothing.
- `python scripts/workflow/structure_check.py` reports 0 problems.

# MIGRATE: caustic_photons drops two private re-exports
From: LAPTOP-25

## What changed
- `effects.caustics.caustic_photons` no longer re-exports `_stem` and `_load_grid`; import them from
  `effects.caustics.photon_grid`. Headings in `caustics.md` renamed (§1 › Choosing the method, §4 steps 1–4).

## Steps
- Update external imports of the two names; no forwarding shims.

## Check after pull
- `rg "caustic_photons\b.*_(stem|load_grid)|photons\._(stem|load_grid)" scripts` finds nothing.
- `python scripts/workflow/structure_check.py` reports 0 problems.

# MIGRATE: caustics down to two methods; photon bake deleted
From: LAPTOP-25

## What changed
- Caustics use GN wavefront (sun through a water body) or LuxCore (all glass, lamps); MNEE and the photon
  bake are no longer caustics methods. Deleted: `effects.caustics.caustic_photons` and `photon_bake`,
  `photon_geometry`, `photon_grid`, `photon_shading`, `photon_trace` (supersedes the section above).
  MNEE code outside caustics (`glass_of_water_mnee`, `render_variant.py mnee=off`) is unchanged.

## Steps
- Delete stale `__pycache__` in `scripts/blender/effects/caustics/`. External photon-bake callers: render
  the glass in LuxCore instead; no shims.

## Check after pull
- `rg "caustic_photons|photon_(bake|geometry|grid|shading|trace)" scripts references` finds nothing.
- `python scripts/workflow/structure_check.py` reports 0 problems.

# MIGRATE: fab_sheet.py renamed asset_sheet.py
From: LAPTOP-25

## What changed
- `scripts/scene/assets/fab_sheet.py` is now `asset_sheet.py`; it tiles Fab and Maxtree rows.

## Steps
- Point any local note or script that calls `fab_sheet.py` at `asset_sheet.py`; no shim.

## Check after pull
- `rg "fab_sheet" scripts references` finds nothing.
- `python scripts/workflow/structure_check.py` reports 0 problems.

# MIGRATE: work modes moved to the ai-work-modes skill
From: LAPTOP-25

## What changed
- Work modes, briefs and reports, Codex runs, reviews and the machine lock now live in a separate skill,
  `ai-work-modes` (`github.com/bai-ting-chen/ai-work-modes`). bc-archviz keeps the study stages, the study
  documents (`agent-exchange.md`) and the new `references/workflow/review-checklist.md`.
- Removed: `references/workflow/work-modes.md`, `references/workflow/agent-lock.md`, `scripts/workflow/codex_review.py`
  (now `ai-work-modes/scripts/codex_run.py review --checklist references/workflow/review-checklist.md`).
- RULES AGT_01, AGT_02 and AGT_04 are removed: modes, review and the machine lock live only in ai-work-modes.
  bc-archviz installed alone works as Claude only.
- The machine lock moved from `%LOCALAPPDATA%\BlenderMCP\AGENT_LOCK` to `%LOCALAPPDATA%\ai-work-modes\agent-lock.txt`.

## Steps
- Clone the skill: `git clone https://github.com/bai-ting-chen/ai-work-modes "%USERPROFILE%\.claude\skills\ai-work-modes"`,
  then set the per-clone identity (skill-maintaining.md › Before editing).
- Link it for Codex: `mklink /J "%USERPROFILE%\.agents\skills\ai-work-modes" "%USERPROFILE%\.claude\skills\ai-work-modes"`.
- In `~/.codex/AGENTS.md`, add a "Work modes" section that names the ai-work-modes skill (it does not sync through git).
- If `%LOCALAPPDATA%\BlenderMCP\AGENT_LOCK` exists and no agent is working, delete it.
- Delete stale `scripts/workflow/__pycache__/codex_review.*`.

## Check after pull
- `python scripts/workflow/structure_check.py` reports 0 problems.
- `python %USERPROFILE%\.claude\skills\ai-work-modes\scripts\agent_lock.py check` runs.

# MIGRATE: Blender 5.3.0 runtime
From: LAPTOP-25

## What changed
- Blender 5.3.0 is now the skill's version. Setup commands and the default executable in
  `scripts/workflow/study_close.py` target its install directory.
- Another clone can fail to launch Blender from that path or lack the MCP add-on and renderer/import
  extensions in the new version's user directory. Extensions need their own compatibility check.

## Steps
- Install Blender 5.3.0; follow `references/scene/pipeline.md` for the executable path and install command.
- Reinstall the MCP add-on and required extensions there. Check LuxCore separately with
  `references/renderer/luxcore.md` before choosing that engine.
- Update local launcher/MCP executable paths to the installed executable and restart the MCP connection.

## Check after pull
- The executable reports Blender 5.3.0; MCP connects to that instance after the add-on is enabled.
- `python -m compileall -q scripts` passes; `python scripts/workflow/structure_check.py` reports 0 problems.
- `python scripts/workflow/helper_index.py` regenerates the helper index.
- Run every `*_graph_check.py` except `edge_wear` (needs an asset) and `luxcore` (needs its extension),
  and the four cases of `anisotropy_lab.py` (needs `nvidia-smi`), with `-b --factory-startup` and each
  script's own arguments after `--`;
  for LuxCore use its installed extension and verify a small render.

# MIGRATE: dew removed from vegetation
From: LAPTOP-25

## What changed
- `blade_material()` lost its `dew` argument; `DEW_GRASS`, `DEW_BROAD` and `materials.vegetation.blade_dew` are deleted.
- `wet-surfaces.md` now has two sections: §4.1 Wet look, §4.2 Wet extent (the former wet surround and wet wall).

## Steps
- Drop `dew=` from external calls to `blade_material`; no shim. Delete stale `__pycache__` in
  `scripts/blender/materials/vegetation/`.

## Check after pull
- `rg -i "\bdew" scripts references` finds nothing.
- `python scripts/workflow/structure_check.py` reports 0 problems.

# MIGRATE: one clear-glass builder; glass references split
From: LAPTOP-25

## What changed
- `glass_material` is deleted (from `materials.shared.dielectric` and `materials.shared.pbr`). The one builder is
  `materials.glass.glass.clear_glass(name="GLASS", tint=(1, 1, 1), roughness=0.0, ior=1.52)`.
- `clear_glass`: the second positional argument is now `tint`, not `ior`. The default is white (the old
  `glass_material` default was green, (0.92, 0.96, 0.97)) and the default material name is `GLASS`, not `Glass_Clear`.
- The `"glass"` material spec builds through `clear_glass`, so it is white by default.
- References: cast relief and glass block left `glass.md` for `glass-relief.md` and `glass-block.md`; liquid in glass
  moved to `water-attached-film.md` §4.2; caustics.md step 2 is now "Size the relief".

## Steps
- In external calls replace `glass_material(...)` with `clear_glass(...)`; pass `ior=` by keyword; pass `tint=` for
  green glass. No shim. Delete stale `__pycache__` in `scripts/blender/materials/`.

## Check after pull
- `rg "glass_material" scripts references` finds nothing.
- `python scripts/workflow/structure_check.py` reports 0 problems.

# MIGRATE: macro tone reference and helper renamed
From: LAPTOP-25

## What changed
- `references/effects/variation-surface-marks.md` -> `references/effects/variation-macro-tone.md`.
- `scripts/blender/effects/variation_surface_marks.py` -> `scripts/blender/effects/variation_macro_tone.py`.
- Mark extent/strength instructions now belong to `references/effects/surface-wear.md`.
- `patchy_extent` is removed; `surface_wear_extent.patch_extent` owns slow zero-reaching wear patches.
- The old Python module is a thin `macro_tone` / `grunge` re-export marked for removal after callers migrate.

## Steps
- Update external links to the new reference. Import `macro_tone` from `effects.variation_macro_tone`
  and `grunge` from `effects.surface_wear`; stop using the deprecated module.
- Replace external `patchy_extent` calls with `surface_wear_extent.patch_extent` and tune its
  black/white thresholds in the shot; its signature is different and has no coverage parameter.
- Delete stale `__pycache__` under `scripts/blender/effects/` after pulling.

## Check after pull
- Old path/name searches hit only the deprecated re-export and this migration note.
- `variation_lab.py --only marks --check-only` and `surface_wear_graph_check.py` pass headless.
- `python scripts/workflow/structure_check.py` reports 0 problems.

# MIGRATE: wear family organised by mechanism
From: LAPTOP-25

## What changed
- `references/effects/edge-wear.md` and `surface-wear.md` are deprecated pointer files.
  Start at `references/effects/wear/wear.md`. Locations no longer separate edge from face wear.
- Canonical layer name `worn-through` → `chipping`, including `var_surface-chipping` AOV names,
  frame labels and control manifests. The old layer spelling remains an input alias.
- Defaults, scalar settings, switches and graph behaviour are unchanged. Scratch hybrid remains held;
  grunge's 0.20 edge width is unchanged pending a render test.

| Old reference section | New reference under `references/effects/wear/` |
|---|---|
| Edge §4.1–4.2, surface location settings, leak origin | `wear-locations.md` |
| Edge §4.3 | `edge-line.md` |
| Edge §4.4, surface §4.1 | `dirt.md` |
| Edge §4.6, surface §4.3 | `water-marks.md` |
| Edge §4.5, surface §4.4 | `chipping.md` |
| Surface §4.2 | `scratches.md` |
| Edge §4.7 | `cracks.md` |
| Shared assembly, source choice, tiling, loading and strength matching | `wear.md` |

Canonical Python modules moved from `scripts/blender/effects/` into its `wear/` package.
Old modules are thin re-exports marked for removal; update imports in other clones now.

| Old `effects.*` module | New `effects.wear.*` owner |
|---|---|
| `edge_wear` | package assembly API `effects.wear` |
| `surface_wear` | `wear` (`grunge` implementation in `dirt`) |
| `edge_chips`, `surface_wear_chips` | `chipping` (clean `edge_field` in `wear_locations`) |
| `edge_dirt` | `dirt`; line profile in `edge_line`, shared support in `edge_profile` |
| `round_edges`, `surface_wear_extent` | `wear_locations` |
| `runoff`, `surface_wear_deposits` | `water_marks` |
| `cracks`, `edge_cracks`, `crack_ribbon` | same basename inside `wear` |
| `leak_field` | `leak_field` |
| `edge_masks`, `edge_shading` | `mask_views`, `concrete_shading` |
| `wear_nodes` | `nodes` |
| `surface_wear_fields` | `patterns` dispatcher; patterns live in mechanism modules |
| `surface_wear_masks`, `surface_wear_defaults`, `surface_wear_hybrid` | `masks`, `defaults`, `hybrid` (held `scratch_hybrid` in `scratches`) |
| `surface_wear_tiling`, `surface_wear_stamps`, `surface_wear_atlas` | `tiling`, `stamps`, `atlas` |

## Steps
- Change external imports/doc bookmarks to the owners above; change layer keys and requested AOVs
  to `chipping`. Existing finished studies need no changes. Do not edit downloaded assets.
- Delete stale skill `__pycache__` folders. Keep the compatibility re-exports until their removal is announced.

## Check after pull
- `python scripts/workflow/structure_check.py` reports 0 problems.
- `python scripts/workflow/helper_index.py` regenerates the helper index.
- Headless Blender 5.3: `--python-exit-code 1 --python scripts/controls/effects/edge_wear_graph_check.py -- <out.json>`
  with `ARCHVIZ_PROJECT` set to a library containing `concrete_wall_009`.
- Headless Blender 5.3: `--python-exit-code 1 --python scripts/controls/effects/surface_wear_graph_check.py -- --project <project> --out <dir>`.
- Snapshot source graphs with `--python scripts/controls/effects/wear_graph_check.py -- --project <project> --out <json>`;
  add `--baseline <old-json>` to compare every source/switch path. Only the declared layer-label rename is normalised.

# MIGRATE: wood wear merged into the shared chip group
From: LAPTOP-25

## What changed
- Deleted `materials.wood.wood_damage` and `materials.wood.wood_shading`. Everything wood is in `materials.wood.wood`.
- `wood_wear_group(...)` -> `effects.wear.edge_wear_group(**WOOD_CHIPS)`; grain breaks are `GrainBreaks(share, depth_m,
  grain_stretch)` (was `break_share`, `break_depth`, `grain_stretch`). The group socket `Subdivisions` is now `Band Subdivisions`.
- `weathered_wood(inner_tint=, inner_mix=, inner_gain=)` -> `weathered_wood(tint=, mix=, gain=)`; the raw-wood under-layer
  is its own builder, `raw_wood_under(g, color, normal)`.

## Steps
- Update external imports and calls to the names above; no shim. Delete stale `__pycache__` in `scripts/blender/materials/wood/`.

## Check after pull
- `rg "wood_damage|wood_shading|wood_wear_group" scripts references` finds nothing.
- `python scripts/workflow/structure_check.py` reports 0 problems.

# MIGRATE: deprecated wear re-exports removed; one graph-check runner; shared controls path
From: LAPTOP-25

## What changed
- Removal announced and done: the 23 `effects.*` wear re-export modules (`effects.edge_wear`, `effects.surface_wear*`,
  `effects.edge_*`, `effects.runoff`, `effects.round_edges`, `effects.cracks`, `effects.crack_ribbon`, `effects.leak_field`,
  `effects.wear_nodes`) and `effects.variation_surface_marks`. Import from the `effects.wear.*` owners and
  `effects.variation_macro_tone` (tables in the wear section above); `grunge` is `effects.wear.dirt.grunge`.
- `effects.wear.nodes` is deleted: use the `G` methods `g.attr`, `g.noise`, `g.math`, `g.range` (its `frame` is a keyword,
  after `tmin`/`tmax`); `frame_for` moved to `materials.shared.nodes`.
- The 13 one-line `*_graph_check.py` wrappers in `scripts/controls/material/`, `tile/` and `water/` are deleted, and
  `controls/material_graph_cases.py` is now `controls/material_graph_check.py`:
  `--python scripts/controls/material_graph_check.py -- <topic> <out.json>`.
- Controls put their topic folders on `sys.path` through `scripts/controls/_paths.py`.

## Steps
- Update external imports and command lines to the names above; no shims. Delete stale `__pycache__` under
  `scripts/blender/effects/` and `scripts/controls/`, and the empty `scripts/controls/material/` folder.

## Check after pull
- `rg "effects\.(edge_wear|surface_wear|runoff|round_edges|wear_nodes|variation_surface_marks)\b|effects\.wear\.nodes|material_graph_cases" scripts references` finds nothing.
- `python scripts/workflow/structure_check.py` reports 0 problems.

# MIGRATE: shared map, pixel and node helpers
From: LAPTOP-25

## What changed
- `materials.stone.stone_ramp` is deleted, and `materials.stone.stone` no longer re-exports `_ramp`: use `G.ramp(loc, frame,
  stops, label, interp)`. `G` also gained `mix(...)` and `vmath(...)`; the private `_mix_color`, `_vector` and `_mix`
  helpers in the wear and variation modules are gone.
- New shared helpers: `materials.shared.pbr_maps.box_maps` (BoxUV map block), `materials.shared.map_measure.image_rgb`
  and `srgb_to_linear`, and `surface_wear_lab.surface_region` for the labs.

## Steps
- Update external imports of `_ramp` and the deleted helpers; no shims. Delete stale `__pycache__` in
  `scripts/blender/materials/stone/`.

## Check after pull
- `rg "stone_ramp|_mix_color|import _ramp" scripts references` finds nothing.
- `python scripts/workflow/structure_check.py` reports 0 problems.

# MIGRATE: node builder renamed NodeGraph; descriptive method names
From: LAPTOP-25

## What changed
Supersedes the builder names in the sections above. `materials.shared.nodes` is now `materials.shared.node_graph`.

| Old | New |
|---|---|
| `G` | `NodeGraph` |
| `sock` | `active_socket` |
| `.nt` | `.tree` |
| `.L(a, b)` | `.link(a, b)` (now returns the link) |
| `.n(kind, loc, **props)` | `.node_with_props(...)` |
| `._in(socket, value)` | `.link_or_set(socket, value)` |
| `.img`, `.uv` | `.image_texture`, `.uv_map` |
| `.range`, `.noise`, `.vmath`, `.ramp`, `.combine` | `.map_range`, `.noise_texture`, `.vector_math`, `.color_ramp`, `.combine_xyz` |
| `.attr`, `.store`, `.named` | `.attribute`, `.store_attribute`, `.named_attribute` |

`scripts/controls/_paths.py` is now `scripts/controls/controls_import_paths.py`. Node graphs are unchanged.

## Steps
- Update external imports and calls with the table; no shim. Delete stale `__pycache__` in `scripts/blender/materials/shared/`.

## Check after pull
- `rg "materials\.shared\.nodes\b|import _paths" scripts references` finds nothing.
- `python scripts/workflow/structure_check.py` reports 0 problems.

# MIGRATE: descriptive file and API names, round A
From: LAPTOP-25

## What changed
Public imports, helper names, constants and CLI spellings now use descriptive names. No compatibility shims remain.
Graph construction, numeric results, parameter names and settings fields are unchanged. The video reference remains
`references/research/learning-from-video.md`, paired with `scripts/research/learning_from_video.py`.

Paths in the table are relative to the skill root. Symbol and flag rows identify their original owner;
apply the file row first to locate its new owner. Re-exported symbols use the same new spelling.

| Kind / original owner | Old | New |
|---|---|---|
| File | `scripts/research/imgstats.py` | `scripts/research/image_statistics.py` |
| File | `scripts/research/refsolve.py` | `scripts/research/reference_camera.py` |
| File | `scripts/research/refmatch.py` | `scripts/research/reference_match.py` |
| File | `scripts/research/refmatch_grid.py` | `scripts/research/reference_grid.py` |
| File | `scripts/research/refmatch_image.py` | `scripts/research/reference_image.py` |
| File | `scripts/research/refmatch_pair.py` | `scripts/research/reference_pair.py` |
| File | `scripts/research/refmatch_patches.py` | `scripts/research/reference_patches.py` |
| File | `scripts/research/yt_learn.py` | `scripts/research/learning_from_video.py` |
| File | `scripts/blender/core/projectpath.py` | `scripts/blender/core/project_paths.py` |
| File | `scripts/blender/scene/io/blend_refs.py` | `scripts/blender/scene/io/blend_references.py` |
| File | `scripts/scene/lighting/ldt2ies.py` | `scripts/scene/lighting/ldt_to_ies.py` |
| File | `scripts/scene/assets/polyhaven_meta.py` | `scripts/scene/assets/polyhaven_metadata.py` |
| File | `scripts/review/regress_helpers.py` | `scripts/review/helper_regression.py` |
| File | `scripts/review/regress_compare.py` | `scripts/review/regression_compare.py` |
| File | `scripts/controls/regression/regress_cases.py` | `scripts/controls/regression/regression_cases.py` |
| File | `scripts/controls/regression/regress_dump.py` | `scripts/controls/regression/regression_dump.py` |
| File | `scripts/controls/regression/regress_graph.py` | `scripts/controls/regression/regression_graph.py` |
| File | `scripts/controls/regression/regress_rig.py` | `scripts/controls/regression/regression_rig.py` |
| File | `scripts/controls/regression/stage_b_files_check.py` | `scripts/controls/regression/render_reference_files_check.py` |
| File | `scripts/controls/regression/stage_b_graph_check.py` | `scripts/controls/regression/scene_renderer_graph_check.py` |
| File | `scripts/controls/regression/stage_b_import_check.py` | `scripts/controls/regression/scene_renderer_import_check.py` |
| File | `scripts/controls/_scene.py` | `scripts/controls/photometric_scene.py` |
| File | `scripts/blender/renderer/render.py` | `scripts/blender/renderer/cycles_render.py` |
| File | `scripts/blender/renderer/luxcore/engine.py` | `scripts/blender/renderer/luxcore/engine_settings.py` |
| File | `scripts/blender/renderer/luxcore/lux_textured.py` | `scripts/blender/renderer/luxcore/textured_material.py` |
| File | `scripts/blender/materials/shared/simple.py` | `scripts/blender/materials/shared/flat_color_materials.py` |
| File | `scripts/blender/materials/shared/map_measure.py` | `scripts/blender/materials/shared/map_measurements.py` |
| File | `scripts/blender/materials/shared/material_spec.py` | `scripts/blender/materials/shared/material_specification.py` |
| File | `scripts/blender/materials/water/build.py` | `scripts/blender/materials/water/falling_film_assembly.py` |
| File | `scripts/blender/materials/water/curtain.py` | `scripts/blender/materials/water/ballistic_sheet.py` |
| File | `scripts/blender/materials/water/film.py` | `scripts/blender/materials/water/falling_film.py` |
| File | `scripts/blender/materials/water/film_build.py` | `scripts/blender/materials/water/film_surfaces.py` |
| File | `scripts/blender/materials/water/foot.py` | `scripts/blender/materials/water/pool_impacts.py` |
| File | `scripts/blender/materials/water/foot_config.py` | `scripts/blender/materials/water/impact_config.py` |
| File | `scripts/blender/materials/water/foot_impacts.py` | `scripts/blender/materials/water/impact_locations.py` |
| File | `scripts/blender/materials/water/foot_crowns.py` | `scripts/blender/materials/water/impact_crowns.py` |
| File | `scripts/blender/materials/water/foot_foam.py` | `scripts/blender/materials/water/impact_foam.py` |
| File | `scripts/blender/materials/water/foot_bubbles.py` | `scripts/blender/materials/water/impact_bubbles.py` |
| File | `scripts/blender/materials/water/foot_splash.py` | `scripts/blender/materials/water/impact_splash.py` |
| File | `scripts/blender/materials/water/foot_drift.py` | `scripts/blender/materials/water/impact_drift.py` |
| File | `scripts/blender/materials/water/mesh.py` | `scripts/blender/materials/water/mesh_builders.py` |
| File | `scripts/blender/materials/water/noise.py` | `scripts/blender/materials/water/seeded_noise.py` |
| File | `scripts/blender/materials/water/shading.py` | `scripts/blender/materials/water/surface_shading.py` |
| File | `scripts/blender/materials/water/motion.py` | `scripts/blender/materials/water/motion_blur.py` |
| File | `scripts/blender/materials/water/wet.py` | `scripts/blender/materials/water/wet_wall_proxy.py` |
| File | `scripts/blender/materials/water/fragments.py` | `scripts/blender/materials/water/film_fragments.py` |
| File | `scripts/blender/materials/water/thin_wall.py` | `scripts/blender/materials/water/thin_wall_material.py` |
| File | `scripts/blender/materials/water/height_image.py` | `scripts/blender/materials/water/ripple_height_image.py` |
| File | `scripts/blender/materials/tile/tile_bsdf.py` | `scripts/blender/materials/tile/tile_shading.py` |
| File | `scripts/blender/effects/caustics/gn_caustics.py` | `scripts/blender/effects/caustics/geometry_node_caustics.py` |
| File | `scripts/blender/scene/environment/scatter_asset.py` | `scripts/blender/scene/environment/scatter_node_asset.py` |
| File | `scripts/blender/effects/wear/atlas.py` | `scripts/blender/effects/wear/decal_atlas.py` |
| File | `scripts/blender/effects/wear/defaults.py` | `scripts/blender/effects/wear/default_sources.py` |
| File | `scripts/blender/effects/wear/hybrid.py` | `scripts/blender/effects/wear/hybrid_sources.py` |
| File | `scripts/blender/effects/wear/masks.py` | `scripts/blender/effects/wear/image_masks.py` |
| File | `scripts/blender/effects/wear/patterns.py` | `scripts/blender/effects/wear/procedural_patterns.py` |
| File | `scripts/blender/effects/wear/stamps.py` | `scripts/blender/effects/wear/decal_stamps.py` |
| File | `scripts/blender/effects/wear/tiling.py` | `scripts/blender/effects/wear/scan_sampling.py` |
| File | `scripts/blender/effects/wear/layers.py` | `scripts/blender/effects/wear/layer_names.py` |
| File | `scripts/blender/materials/water/ripple.py` | `scripts/blender/materials/water/pool_ripples.py` |
| Class: `scripts/blender/materials/water/build.py` | `Setup` | `FallingFilmSetup` |
| Class: `scripts/blender/materials/water/curtain.py` | `Lip` | `LaunchLip` |
| Class: `scripts/blender/materials/water/curtain.py` | `Flow` | `SheetFlow` |
| Class: `scripts/blender/materials/water/foot_config.py` | `FootParams` | `ImpactParams` |
| Class: `scripts/research/refsolve.py` | `Solve` | `ReferenceCameraSolve` |
| Class: `scripts/controls/regression/regress_rig.py` | `Modules` | `LazyModules` |
| Class: `scripts/blender/materials/tile/tile_graph.py` | `_Graph` | `_TileGraph` |
| Public function/method: `scripts/blender/materials/tile/tile_graph.py` | `_Graph.m` | `math` |
| Public function/method: `scripts/blender/materials/tile/damage_graph.py` | `_DamageGraph.m` | `math` |
| Public function/method: `scripts/blender/materials/tile/tile_graph.py` | `_Graph.v` | `vector_math` |
| Public function/method: `scripts/blender/materials/tile/damage_graph.py` | `_DamageGraph.v` | `vector_math` |
| Public function/method: `scripts/blender/materials/tile/tile_graph.py` | `_Graph.xyz` | `combine_xyz` |
| Public function/method: `scripts/blender/materials/tile/damage_graph.py` | `_DamageGraph.xyz` | `combine_xyz` |
| Public function/method: `scripts/blender/materials/tile/tile_graph.py` | `_Graph.rand` | `hash_noise` |
| Public function/method: `scripts/blender/materials/tile/tile_graph.py` | `_Graph.put` | `link_or_set` |
| Public function/method: `scripts/blender/materials/tile/tile_graph.py` | `_Graph.split` | `separate_xyz` |
| Public function/method: `scripts/blender/materials/tile/tile_graph.py` | `_Graph.loc` | `next_location` |
| Public function/method: `scripts/blender/materials/tile/tile_graph.py` | `_Graph.noise` | `noise_texture` |
| Public function/method: `scripts/blender/materials/tile/damage_graph.py` | `_DamageGraph.mad` | `multiply_add` |
| Public function/method: `scripts/blender/materials/tile/damage_graph.py` | `_DamageGraph.knot` | `knot_noise` |
| Public function/method: `scripts/blender/materials/tile/damage_graph.py` | `_DamageGraph.interval` | `interpolate_interval` |
| Public function/method: `scripts/research/refsolve.py` | `Solve.to_f` | `camera_to_facade` |
| Public function/method: `scripts/research/refsolve.py` | `Solve.floor_pt` | `pixel_to_floor` |
| Public function/method: `scripts/research/refsolve.py` | `Solve.pt_at_z` | `pixel_to_height` |
| Public function/method: `scripts/research/refsolve.py` | `Solve.plane_pt` | `pixel_to_facade_plane` |
| Public function/method: `scripts/research/refsolve.py` | `Solve.blender` | `blender_camera_settings` |
| Public function/method: `scripts/research/yt_learn.py` | `learn` | `extract_tutorial` |
| Public function/method: `scripts/research/yt_learn.py` | `clean_vtt` | `clean_caption_cues` |
| Public function/method: `scripts/scene/assets/asset_sheet.py` | `fetch_thumb` | `fetch_thumbnail` |
| Public function/method: `scripts/scene/assets/polyhaven_texture.py` | `fetch_tex` | `fetch_texture` |
| Public function/method: `scripts/controls/regression/regress_graph.py` | `val` | `stable_value` |
| Public function/method: `scripts/controls/regression/regress_graph.py` | `sig` | `node_signature` |
| Public function/method: `scripts/controls/regression/regress_rig.py` | `mods` | `lazy_modules` |
| Public function/method: `scripts/controls/regression/regress_rig.py` | `eval_positions` | `evaluated_positions` |
| Public function/method: `scripts/workflow/helper_index.py` | `sig` | `function_signature` |
| Public function/method: `scripts/blender/scene/environment/leaf_geometry.py` | `leaf_proto` | `leaf_prototype` |
| Public function/method: `scripts/blender/materials/water/noise.py` | `smooth` | `smoothstep` |
| Public function/method: `scripts/blender/materials/water/noise.py` | `clustered` | `clustered_noise` |
| Public function/method: `scripts/blender/materials/water/noise.py` | `unit` | `unit_noise` |
| Public function/method: `scripts/blender/materials/water/motion.py` | `enable` | `enable_motion_blur` |
| Public function/method: `scripts/blender/materials/water/wet.py` | `proxy` | `build_proxy` |
| Public function/method: `scripts/blender/materials/water/height_image.py` | `readback_mm` | `height_range_mm` |
| Public function/method: `scripts/blender/materials/water/curtain.py` | `mean_launch` | `mean_launch_speed_m_s` |
| Public function/method: `scripts/blender/materials/water/curtain.py` | `flux` | `flow_per_width_m2_s` |
| Public function/method: `scripts/blender/materials/water/curtain.py` | `launch` | `launch_speed_m_s` |
| Public function/method: `scripts/blender/materials/water/curtain.py` | `speed` | `fall_speed_m_s` |
| Public function/method: `scripts/blender/materials/water/curtain.py` | `thickness` | `sheet_thickness_m` |
| Public function/method: `scripts/blender/materials/tile/tile_bsdf.py` | `bsdfs` | `surface_shader` |
| Public function/method: `scripts/blender/materials/tile/damage_shading.py` | `damage_bsdfs` | `damage_shaders` |
| Public function/method: `scripts/blender/materials/shared/simple.py` | `simple_material` | `flat_color_material` |
| Public function/method: `scripts/blender/materials/shared/map_measure.py` | `map_mean` | `map_mean_linear_rgb` |
| Public function/method: `scripts/blender/renderer/luxcore/lux_textured.py` | `lux_textured` | `textured_material` |
| Module constant: `scripts/blender/materials/water/curtain.py` | `G` | `GRAVITY_M_S2` |
| Module constant: `scripts/blender/materials/water/motion.py` | `G` | `GRAVITY_M_S2` |
| Module constant: `scripts/blender/effects/variation_macro_tone.py` | `SD1` | `SINGLE_OCTAVE_NOISE_SD` |
| Module constant: `scripts/blender/effects/wear/wear_locations.py` | `ROUND_RADIUS` | `ROUND_RADIUS_M` |
| Module constant: `scripts/blender/materials/shared/pbr_config.py` | `BUMP_DISTANCE` | `BUMP_DISTANCE_M` |
| Module constant: `scripts/research/refmatch_image.py` | `W` | `COMPARISON_WIDTH_PX` |
| Module constant: `scripts/rhino/project_edges.py` | `CREASE` | `CREASE_ANGLE_RAD` |
| Module constant: `scripts/scene/assets/asset_sheet.py` | `TILE_W` | `TILE_WIDTH_PX` |
| Module constant: `scripts/scene/assets/asset_sheet.py` | `TILE_H` | `TILE_HEIGHT_PX` |
| Module constant: `scripts/scene/assets/asset_sheet.py` | `LABEL_H` | `LABEL_HEIGHT_PX` |
| Module constant: `scripts/scene/assets/asset_sheet.py` | `UA` | `REQUEST_HEADERS` |
| Module constant: `scripts/scene/assets/maxtree_search.py` | `UA` | `REQUEST_HEADERS` |
| Module constant: `scripts/scene/assets/polyhaven_config.py` | `UA` | `REQUEST_HEADERS` |
| Module constant: `scripts/scene/assets/maxtree_search.py` | `API` | `CATALOG_API_URL` |
| Module constant: `scripts/scene/assets/polyhaven_config.py` | `API` | `API_BASE_URL` |
| Module constant: `scripts/scene/assets/maxtree_search.py` | `PAGE` | `PAGE_SIZE` |
| Module constant: `scripts/scene/assets/maxtree_search.py` | `SCHEMA` | `CATALOG_SCHEMA_VERSION` |
| Module constant: `scripts/scene/assets/maxtree_search.py` | `VARIANT` | `VARIANT_PATTERN` |
| Module constant: `scripts/scene/assets/maxtree_search.py` | `COMMON` | `COMMON_NAME_PATTERN` |
| Module constant: `scripts/scene/assets/maxtree_search.py` | `SPECIES` | `SPECIES_PATTERN` |
| Module constant: `scripts/scene/assets/maxtree_search.py` | `VOLUME` | `VOLUME_PATTERN` |
| Module constant: `scripts/scene/assets/polyhaven_config.py` | `LIB` | `LIBRARY_DIR` |
| Module constant: `scripts/scene/assets/polyhaven_config.py` | `PROJECT` | `PROJECT_ROOT` |
| Module constant: `scripts/scene/assets/polyhaven_config.py` | `TEX_MAPS` | `TEXTURE_MAP_FORMATS` |
| Module constant: `scripts/scene/assets/fab_fetch.py` | `LOCAL` | `LOCAL_LIBRARY_DIR` |
| Module constant: `scripts/research/yt_learn.py` | `LINKS` | `WINGET_LINKS_DIR` |
| Module constant: `scripts/research/yt_learn.py` | `YTDLP` | `YT_DLP_EXE` |
| Module constant: `scripts/research/yt_learn.py` | `FFMPEG` | `FFMPEG_EXE` |
| Module constant: `scripts/workflow/structure_check.py` | `BS` | `BACKSLASH` |
| Module constant: `scripts/workflow/structure_check.py` | `SKILL` | `SKILL_ROOT` |
| Module constant: `scripts/workflow/helper_index.py` | `HERE` | `WORKFLOW_DIR` |
| Module constant: `scripts/workflow/helper_index.py` | `SRC` | `BLENDER_SCRIPTS_DIR` |
| Module constant: `scripts/workflow/helper_index.py` | `OUT` | `HELPER_REFERENCE_PATH` |
| Module constant: `scripts/controls/lighting/ies_units.py` | `D` | `LIGHT_HEIGHT_M` |
| Module constant: `scripts/controls/lighting/ies_units.py` | `I0` | `TEST_INTENSITY_CD` |
| Module constant: `scripts/controls/lighting/ies_units.py` | `V` | `VERTICAL_ANGLES_DEG` |
| Module constant: `scripts/controls/lighting/ies_units.py` | `H` | `HORIZONTAL_ANGLES_DEG` |
| Module constant: `scripts/controls/lighting/ies_units.py` | `ISO` | `ISOTROPIC_PROFILE_PATH` |
| Module constant: `scripts/controls/lighting/ies_units.py` | `DOWN` | `DOWNWARD_PROFILE_PATH` |
| Module constant: `scripts/controls/lighting/ies_units.py` | `C0` | `C0_PROFILE_PATH` |
| Module constant: `scripts/controls/lighting/ies_units.py` | `C90` | `C90_PROFILE_PATH` |
| Module constant: `scripts/controls/lighting/ies_units.py` | `TMP` | `TEMP_DIR` |
| Module constant: `scripts/controls/lighting/light_units.py` | `D` | `LIGHT_HEIGHT_M` |
| Module constant: `scripts/controls/lighting/light_units.py` | `P` | `LIGHT_POWER_W` |
| Module constant: `scripts/blender/scene/environment/terrain_graph.py` | `BARE_W` | `BARE_SOIL_NOISE_W` |
| Module constant: `scripts/blender/scene/environment/terrain_graph.py` | `BARE` | `BARE_SOIL_NOISE_SETTINGS` |
| Module constant: `scripts/blender/scene/lighting/ies_fixture.py` | `IES_POWER` | `IES_REFERENCE_POWER_W` |
| Module constant: `scripts/blender/renderer/luxcore/engine.py` | `ADDON` | `ADDON_MODULE` |
| Module constant: `scripts/blender/renderer/luxcore/engine.py` | `DEPTH_TOTAL` | `MAX_PATH_BOUNCES` |
| Module constant: `scripts/blender/renderer/luxcore/engine.py` | `DEPTH_DIFFUSE` | `MAX_DIFFUSE_BOUNCES` |
| Module constant: `scripts/blender/renderer/luxcore/engine.py` | `DEPTH_GLOSSY` | `MAX_GLOSSY_BOUNCES` |
| Module constant: `scripts/blender/renderer/luxcore/engine.py` | `DEPTH_SPECULAR` | `MAX_SPECULAR_BOUNCES` |
| Module constant: `scripts/blender/renderer/luxcore/engine.py` | `CLAMP` | `CAMERA_RADIANCE_CLAMP` |
| Module constant: `scripts/blender/scene/io/max_import.py` | `MOD` | `IMPORTER_MODULE` |
| Module constant: `scripts/controls/tile/tile_layout_rig.py` | `OUTS` | `OUTPUT_SOCKET_NAMES` |
| Module constant: `scripts/controls/regression/regress_graph.py` | `SKIP` | `IGNORED_NODE_PROPERTIES` |
| Module constant: `scripts/blender/effects/wear/cracks.py` | `CRACK` | `CRACK_DEFAULTS` |
| Module constant: `scripts/blender/effects/wear/edge_cracks.py` | `EDGE_CRACK` | `EDGE_CRACK_DEFAULTS` |
| Module constant: `scripts/blender/effects/wear/water_marks.py` | `LEAK` | `RUNOFF_DEFAULTS` |
| Module constant: `scripts/blender/materials/vegetation/blade_config.py` | `BLADE` | `BLADE_DEFAULTS` |
| Module constant: `scripts/blender/materials/vegetation/blade_config.py` | `WET` | `WET_BLADE_DEFAULTS` |
| Module constant: `scripts/blender/materials/tile/damage_contract.py` | `PARAMS` | `DAMAGE_INPUT_SOCKETS` |
| Module constant: `scripts/blender/materials/tile/damage_contract.py` | `DEFAULTS` | `DAMAGE_DEFAULT_VALUES` |
| Module constant: `scripts/blender/renderer/render_variant.py` | `KNOWN` | `SUPPORTED_OVERRIDES` |
| Module constant: `scripts/blender/effects/wear/edge_profile.py` | `LINE_WIDTH` | `LINE_WIDTH_M` |
| Module constant: `scripts/blender/effects/wear/edge_profile.py` | `DUST_WIDTH` | `DUST_WIDTH_M` |
| Module constant: `scripts/blender/effects/wear/edge_profile.py` | `AO_REACH` | `AO_REACH_M` |
| Module constant: `scripts/blender/materials/glass/glass_assembly.py` | `N_GLASS` | `GLASS_IOR` |
| Module constant: `scripts/blender/materials/glass/glass_assembly.py` | `N_WATER` | `WATER_IOR` |
| Module constant: `scripts/blender/materials/water/noise.py` | `_X0` | `_DOMAIN_MIN_M` |
| Module constant: `scripts/blender/materials/water/noise.py` | `_X1` | `_DOMAIN_MAX_M` |
| Module constant: `scripts/controls/environment/outdoor_smoke.py` | `C` | `PAD_CENTER_M` |
| Module constant: `scripts/controls/environment/outdoor_smoke.py` | `HALF` | `PAD_HALF_SIZE_M` |
| Module constant: `scripts/controls/lighting/fog_koschmieder.py` | `V` | `VISIBILITY_M` |
| Module constant: `scripts/controls/lighting/fog_koschmieder.py` | `D` | `EMITTER_DISTANCE_M` |
| Module constant: `scripts/controls/tile/tile_damage_rig.py` | `W` | `TILE_WIDTH_M` |
| Module constant: `scripts/controls/tile/tile_damage_rig.py` | `H` | `TILE_HEIGHT_M` |
| Module constant: `scripts/controls/tile/tile_damage_rig.py` | `J` | `JOINT_WIDTH_M` |
| Module constant: `scripts/controls/tile/tile_damage_rig.py` | `PX` | `METRES_PER_PIXEL` |
| Module constant: `scripts/controls/tile/tile_damage_rig.py` | `NT` | `TILE_COUNT` |
| Module constant: `scripts/controls/tile/tile_damage_rig.py` | `GLAZE` | `GLAZE_THICKNESS_M` |
| Module constant: `scripts/controls/tile/tile_damage_rig.py` | `ENGOBE` | `ENGOBE_THICKNESS_M` |
| Module constant: `scripts/controls/tile/tile_layout_rig.py` | `RES` | `RESOLUTION_PX` |
| Module constant: `scripts/controls/tile/tile_layout_rig.py` | `SIZE` | `FRAME_SIZE_M` |
| Module constant: `scripts/scene/assets/fab-search.js` | `FAB_PAGE` | `FAB_PAGE_SIZE` |
| Cli flag: `scripts/workflow/study_run.py` | `--pct` | `--resolution-percent` |
| Cli flag: `scripts/workflow/study_run.py` | `--spp` | `--samples` |
| Cli flag: `scripts/workflow/study_run.py` | `--ref` | `--reference` |
| Cli flag: `scripts/research/edge_overlay.py` | `--w` | `--width-px` |
| Cli flag: `scripts/scene/assets/asset_sheet.py` | `--cols` | `--columns` |
| Cli flag: `scripts/scene/assets/polyhaven_fetch.py` | `--res` | `--resolution` |
| Cli flag: `scripts/research/yt_learn.py` | `--n` | `--max-results` |
| Cli flag: `scripts/research/yt_learn.py` | `--scene` | `--scene-change-threshold` |
| Cli flag: `scripts/research/yt_learn.py` | `--every` | `--frame-interval-s` |
| Cli flag: `scripts/research/yt_learn.py` | `--max-height` | `--max-height-px` |
| Cli flag: `scripts/scene/assets/maxtree_search.py` | `--min-height` | `--min-height-cm` |
| Cli flag: `scripts/scene/assets/maxtree_search.py` | `--max-height` | `--max-height-cm` |
| Cli flag: `scripts/blender/renderer/render_variant.py` | `res=` | `resolution=` |
| Cli flag: `scripts/blender/renderer/render_variant.py` | `disp=` | `displacement=` |
| Cli flag: `scripts/blender/renderer/render_variant.py` | `coll=` | `collection=` |
| Cli flag: `scripts/blender/renderer/render_variant.py` | `woodwear=` | `wood_wear=` |
| Override: `scripts/blender/materials/tile/damage_graph.py` | `_DamageGraph.split` | `_DamageGraph.separate_xyz` |

The vector-separation override follows its renamed base method so its expression cache remains active.
Gravity has one authority: `materials.water.ballistic_sheet.GRAVITY_M_S2`; `motion_blur` imports it.
Short argparse destinations remain internal until the parameter/field round; callers use the new flags above.

## Steps
1. Update external imports, attribute accesses, file paths and command invocations using the table. Do not retain old shims.
2. Clear stale `__pycache__` directories under `scripts/`, especially the renamed module families.
3. Regenerate the helper reference with `python scripts/workflow/helper_index.py`.

## Check after pull
- `python scripts/workflow/structure_check.py` reports 0 problems; `python -m compileall -q scripts` passes.
- In factory-startup headless Blender, run `scripts/controls/material_graph_check.py -- <topic> <output.json>`
  for concrete, glass, ground, luxcore, pbr, stone, vegetation, wood_wear, tile_damage, tile_layout, tile_mapping, tile_nodes and water.
- Run `scripts/controls/effects/edge_wear_graph_check.py -- <output.json>` with `ARCHVIZ_PROJECT=<project>`.
- Run `scripts/controls/effects/surface_wear_graph_check.py` and `wear_graph_check.py` with `-- --project <project> --out <output>`;
  the first output is a directory, the second a JSON file. Run `variation_lab.py -- --only marks --check-only --out <directory>`.
- Dump helpers with `scripts/review/helper_regression.py -- dump <skill>/scripts/blender <project> <output.json>` in Blender;
  compare saved baselines using `python scripts/review/helper_regression.py compare <before.json> <after.json>`.
- Import `scripts/controls/water/water_numeric_check.py` in Blender with `scripts/blender` on `sys.path`,
  then compare the JSON result of `check(Path(<output-directory>))` with the saved numeric baseline.
- Compare graph and numeric outputs exactly. Missing source assets must produce the same errors as the saved baseline.
- Import library and host modules in their Blender/MCP Python environments. Load command/control declarations without running renders.
- Search for the old paths and qualified APIs outside this migration history; no obsolete import or invocation should remain.
  Common words, unrelated local bindings, unchanged fields and third-party interfaces retain their established spellings.

# MIGRATE: descriptive parameters and settings (round B)
From: LAPTOP-25

## What changed

Python parameters, dataclass fields and camera state now name their roles and units. Positional argument order, defaults, calculations, Blender properties and socket names are unchanged. Update external keyword callers and attribute accesses with the tables below; no compatibility aliases are retained.

### Parameters

| Owner (under `scripts/`) | Old → new |
|---|---|
| `blender/effects/variation_macro_tone.py:_field` | `g` → `graph` |
| `blender/effects/variation_macro_tone.py:macro_tone` | `g` → `graph` |
| `blender/effects/variation_per_unit_shading.py:_cell_key` | `g` → `graph` |
| `blender/effects/variation_per_unit_shading.py:_hash` | `g` → `graph` |
| `blender/effects/variation_per_unit_shading.py:_instancer_key` | `g` → `graph` |
| `blender/effects/variation_per_unit_shading.py:_island_key` | `g` → `graph` |
| `blender/effects/variation_per_unit_shading.py:_tilt` | `g` → `graph` |
| `blender/effects/variation_per_unit_shading.py:_with_object` | `g` → `graph` |
| `blender/effects/variation_per_unit_shading.py:random_tone_material` | `c0` → `color_min`; `c1` → `color_max` |
| `blender/effects/variation_per_unit_shading.py:unit_key` | `g` → `graph` |
| `blender/effects/variation_per_unit_shading.py:unit_values` | `g` → `graph` |
| `blender/effects/variation_tiling.py:_blend_masks` | `g` → `graph` |
| `blender/effects/variation_tiling.py:_lookup` | `g` → `graph` |
| `blender/effects/variation_tiling.py:_relink` | `g` → `graph` |
| `blender/effects/variation_tiling.py:_shift` | `g` → `graph` |
| `blender/effects/variation_tiling.py:anti_tile` | `g` → `graph`; `texs` → `textures` |
| `blender/effects/variation_tiling.py:randomized_vectors` | `g` → `graph` |
| `blender/effects/wear/chipping.py:_grain_breaks` | `b` → `graph`; `gi` → `group_input`; `rp` → `rest_position` |
| `blender/effects/wear/chipping.py:_or_up_facing` | `b` → `graph` |
| `blender/effects/wear/chipping.py:chip_field` | `b` → `graph`; `gi` → `group_input`; `rp` → `rest_position`; `dd` → `edge_distance_m`; `seg_scale` → `segment_scale`; `prof_end` → `profile_end` |
| `blender/effects/wear/chipping.py:chipping_field` | `g` → `graph` |
| `blender/effects/wear/chipping.py:rejoin` | `b` → `graph`; `sep` → `separated_geometry`; `go` → `group_output`; `x0` → `node_x` |
| `blender/effects/wear/concrete_shading.py:_fresh_break` | `g` → `graph` |
| `blender/effects/wear/crack_ribbon.py:crooked_ribbon_masks` | `g` → `graph`; `F` → `frame`; `wob` → `wobble`; `on` → `plane_mask`; `C` → `settings`; `L` → `length_m` |
| `blender/effects/wear/cracks.py:apply_crack_masks` | `g` → `graph`; `F` → `frame`; `C` → `settings` |
| `blender/effects/wear/cracks.py:crack_masks` | `g` → `graph`; `F` → `frame`; `C` → `settings` |
| `blender/effects/wear/decal_stamps.py:_random` | `g` → `graph` |
| `blender/effects/wear/decal_stamps.py:_size` | `g` → `graph` |
| `blender/effects/wear/decal_stamps.py:_stamp` | `g` → `graph` |
| `blender/effects/wear/decal_stamps.py:deposit_stamps` | `g` → `graph` |
| `blender/effects/wear/decal_stamps.py:scatter_stamps` | `g` → `graph` |
| `blender/effects/wear/decal_stamps.py:stamps_field` | `g` → `graph` |
| `blender/effects/wear/default_sources.py:default_field` | `g` → `graph` |
| `blender/effects/wear/dirt.py:_dust_mask` | `g` → `graph` |
| `blender/effects/wear/dirt.py:_relative_dust_color` | `g` → `graph`; `loc` → `location` |
| `blender/effects/wear/dirt.py:corner_dirt_masks` | `g` → `graph`; `loc` → `location` |
| `blender/effects/wear/dirt.py:dust_surface` | `g` → `graph`; `loc` → `location` |
| `blender/effects/wear/dirt.py:edge_dirt_masks` | `g` → `graph`; `loc` → `location` |
| `blender/effects/wear/dirt.py:grunge` | `g` → `graph` |
| `blender/effects/wear/dirt.py:grunge_field` | `g` → `graph` |
| `blender/effects/wear/edge_line.py:_line_mask` | `g` → `graph` |
| `blender/effects/wear/edge_profile.py:_corner_context` | `g` → `graph` |
| `blender/effects/wear/edge_profile.py:_extent` | `g` → `graph` |
| `blender/effects/wear/edge_profile.py:_falloff` | `g` → `graph` |
| `blender/effects/wear/edge_profile.py:_finish_mask` | `g` → `graph` |
| `blender/effects/wear/edge_profile.py:_join_context` | `g` → `graph` |
| `blender/effects/wear/edge_profile.py:_noise_context` | `g` → `graph` |
| `blender/effects/wear/edge_profile.py:_outside_context` | `g` → `graph` |
| `blender/effects/wear/edge_profile.py:edge_vertex_join` | `g` → `graph`; `loc` → `location` |
| `blender/effects/wear/hybrid_sources.py:hybrid_field` | `g` → `graph` |
| `blender/effects/wear/image_masks.py:image_mask` | `g` → `graph` |
| `blender/effects/wear/image_masks.py:mask_field` | `g` → `graph` |
| `blender/effects/wear/image_masks.py:surface_coordinates` | `g` → `graph` |
| `blender/effects/wear/procedural_patterns.py:procedural_field` | `g` → `graph` |
| `blender/effects/wear/scan_sampling.py:stochastic_mask` | `g` → `graph` |
| `blender/effects/wear/scratches.py:scratch_hybrid` | `g` → `graph` |
| `blender/effects/wear/scratches.py:scratches_field` | `g` → `graph` |
| `blender/effects/wear/water_marks.py:deposit_distance` | `g` → `graph` |
| `blender/effects/wear/water_marks.py:deposit_profile` | `g` → `graph` |
| `blender/effects/wear/water_marks.py:dried_marks_field` | `g` → `graph` |
| `blender/effects/wear/water_marks.py:irregular_deposits` | `g` → `graph` |
| `blender/effects/wear/wear.py:_multiply_input` | `g` → `graph` |
| `blender/effects/wear/wear.py:apply_surface_wear` | `g` → `graph` |
| `blender/effects/wear/wear.py:wear_factor` | `g` → `graph` |
| `blender/effects/wear/wear_locations.py:edge_field` | `b` → `graph`; `gi` → `group_input`; `x0` → `node_x` |
| `blender/effects/wear/wear_locations.py:face_z` | `g` → `graph` |
| `blender/effects/wear/wear_locations.py:location_extent` | `g` → `graph` |
| `blender/effects/wear/wear_locations.py:patch_extent` | `g` → `graph` |
| `blender/effects/wear/wear_locations.py:round_shader` | `g` → `graph`; `loc` → `location` |
| `blender/materials/concrete/concrete_masks.py:_bevel_chips` | `g` → `graph` |
| `blender/materials/concrete/concrete_masks.py:_edge_mask` | `g` → `graph`; `loc` → `location` |
| `blender/materials/glass/glass_assembly.py:glass_of_water` | `z0` → `base_height_m`; `water_h` → `water_height_m` |
| `blender/materials/glass/glass_assembly.py:glass_of_water_mnee` | `z0` → `base_height_m`; `water_h` → `water_height_m` |
| `blender/materials/glass/glass_shell.py:glass_shell` | `objs` → `objects`; `thickness` → `thickness_m` |
| `blender/materials/glass/tumbler_profiles.py:tumbler_profiles` | `z0` → `base_height_m`; `r_out_b` → `outer_base_radius_m`; `r_out_t` → `outer_top_radius_m`; `r_in_b` → `inner_base_radius_m`; `r_in_t` → `inner_top_radius_m`; `rim_r` → `rim_radius_m`; `water_h` → `water_height_m`; `cap_len` → `cap_length_m` |
| `blender/materials/shared/map_measurements.py:image_rgb` | `img` → `image` |
| `blender/materials/shared/node_graph.py:NodeGraph.attribute` | `loc` → `location`; `out` → `output_name` |
| `blender/materials/shared/node_graph.py:NodeGraph.color_ramp` | `loc` → `location`; `interp` → `interpolation` |
| `blender/materials/shared/node_graph.py:NodeGraph.combine_xyz` | `loc` → `location` |
| `blender/materials/shared/node_graph.py:NodeGraph.image_texture` | `loc` → `location` |
| `blender/materials/shared/node_graph.py:NodeGraph.map_range` | `fmin` → `source_min`; `fmax` → `source_max`; `tmin` → `target_min`; `tmax` → `target_max`; `loc` → `location` |
| `blender/materials/shared/node_graph.py:NodeGraph.math` | `op` → `operation`; `loc` → `location` |
| `blender/materials/shared/node_graph.py:NodeGraph.mix` | `loc` → `location` |
| `blender/materials/shared/node_graph.py:NodeGraph.named_attribute` | `dtype` → `data_type`; `loc` → `location` |
| `blender/materials/shared/node_graph.py:NodeGraph.node` | `loc` → `location` |
| `blender/materials/shared/node_graph.py:NodeGraph.node_with_props` | `loc` → `location`; `props` → `properties` |
| `blender/materials/shared/node_graph.py:NodeGraph.noise_texture` | `loc` → `location`; `rough` → `roughness` |
| `blender/materials/shared/node_graph.py:NodeGraph.store_attribute` | `dtype` → `data_type`; `loc` → `location` |
| `blender/materials/shared/node_graph.py:NodeGraph.uv_map` | `loc` → `location` |
| `blender/materials/shared/node_graph.py:NodeGraph.vector_math` | `op` → `operation`; `loc` → `location` |
| `blender/materials/shared/node_graph.py:layer_frame` | `g` → `graph` |
| `blender/materials/shared/node_graph.py:layer_switch` | `g` → `graph` |
| `blender/materials/shared/pbr_maps.py:box_maps` | `g` → `graph` |
| `blender/materials/stone/stone_tiles.py:stone_tiles` | `var` → `tone_variation`; `coat_rough` → `coat_roughness` |
| `blender/materials/tile/damage_fields.py:_fine_fields` | `a` → `graph`; `i` → `inputs` |
| `blender/materials/tile/damage_fields.py:_piece_fields` | `a` → `graph`; `i` → `inputs` |
| `blender/materials/tile/damage_fields.py:_rand` | `a` → `graph` |
| `blender/materials/tile/damage_fields.py:_voronoi` | `a` → `graph` |
| `blender/materials/tile/damage_fields.py:_warp` | `a` → `graph`; `i` → `inputs` |
| `blender/materials/tile/damage_layers.py:_layers` | `a` → `graph`; `i` → `inputs` |
| `blender/materials/tile/damage_shading.py:damage_shaders` | `a` → `graph`; `i` → `inputs`; `d` → `damage_inputs` |
| `blender/materials/tile/layout_reference.py:_jitter_transform` | `tile_w` → `tile_width_m`; `tile_h` → `tile_height_m`; `joint` → `joint_width_m` |
| `blender/materials/tile/layout_reference.py:reference` | `tile_w` → `tile_width_m`; `tile_h` → `tile_height_m`; `joint` → `joint_width_m` |
| `blender/materials/tile/tile_albedo.py:albedo` | `a` → `graph`; `i` → `inputs` |
| `blender/materials/tile/tile_albedo.py:desaturate` | `a` → `graph` |
| `blender/materials/tile/tile_albedo.py:dust` | `a` → `graph`; `i` → `inputs` |
| `blender/materials/tile/tile_albedo.py:face_tone` | `a` → `graph`; `i` → `inputs` |
| `blender/materials/tile/tile_build.py:tile_material` | `tile_w` → `tile_width_m`; `tile_h` → `tile_height_m`; `joint` → `joint_width_m`; `coat_rough` → `coat_roughness`; `tint_var` → `tint_variation`; `rough_var` → `roughness_variation`; `wave_amp` → `wave_amplitude_m`; `off` → `disabled_features`; `piece_tilt` → `piece_tilt_rad`; `pixel_size` → `pixel_size_px` |
| `blender/materials/tile/tile_displacement.py:store_displacement` | `pixel_size` → `pixel_size_px` |
| `blender/materials/tile/tile_displacement.py:use_damage_displacement` | `pixel_size` → `pixel_size_px` |
| `blender/materials/tile/tile_displacement.py:use_displacement` | `pixel_size` → `pixel_size_px` |
| `blender/materials/tile/tile_finish.py:gate` | `a` → `graph`; `i` → `inputs` |
| `blender/materials/tile/tile_glazed.py:glazed_tiles` | `grout_col` → `grout_color` |
| `blender/materials/tile/tile_relief.py:height` | `a` → `graph`; `i` → `inputs` |
| `blender/materials/tile/tile_shading.py:surface_shader` | `a` → `graph`; `i` → `inputs` |
| `blender/materials/tile/tile_specks.py:specks` | `a` → `graph`; `i` → `inputs` |
| `blender/materials/vegetation/blade_build.py:blade_material` | `tex` → `texture` |
| `blender/materials/vegetation/blade_wet.py:_wet` | `g` → `graph` |
| `blender/materials/water/ballistic_sheet.py:carrier_grid` | `d` → `drop_m` |
| `blender/materials/water/ballistic_sheet.py:effective_depth` | `d` → `drop_m`; `k` → `stretch_exponent`; `d_ref` → `stretch_reference_m` |
| `blender/materials/water/ballistic_sheet.py:fall_speed_m_s` | `d` → `drop_m` |
| `blender/materials/water/ballistic_sheet.py:flow_per_width_m2_s` | `d` → `drop_m` |
| `blender/materials/water/ballistic_sheet.py:launch_speed_m_s` | `d` → `drop_m` |
| `blender/materials/water/ballistic_sheet.py:sheet_thickness_m` | `d` → `drop_m` |
| `blender/materials/water/ballistic_sheet.py:stream_factor` | `d` → `drop_m` |
| `blender/materials/water/ballistic_sheet.py:throw` | `d` → `drop_m` |
| `blender/materials/water/falling_film_assembly.py:_foot_objects` | `pool_z` → `pool_height_m` |
| `blender/materials/water/falling_film_assembly.py:_replace_wet_proxy` | `pool_z` → `pool_height_m` |
| `blender/materials/water/falling_film_assembly.py:falling_film` | `pool_z` → `pool_height_m` |
| `blender/materials/water/film_meander.py:meander` | `p` → `params`; `v` → `stretched_depth_m`; `d` → `drop_m` |
| `blender/materials/water/film_ribbons.py:_ribbon` | `p` → `params` |
| `blender/materials/water/film_ribbons.py:_ribbon_base` | `p` → `params` |
| `blender/materials/water/film_ribbons.py:_ribbon_seed` | `p` → `params` |
| `blender/materials/water/film_ribbons.py:ribbon_envelope` | `p` → `params`; `S` → `along_lip_m`; `V` → `stretched_depth_m`; `h` → `thickness_m` |
| `blender/materials/water/film_surfaces.py:film_surfaces` | `p` → `params`; `d` → `drop_m` |
| `blender/materials/water/film_swell.py:swell_field` | `v` → `stretched_depth_m` |
| `blender/materials/water/film_tears.py:_gap_field` | `p` → `params`; `S` → `along_lip_m`; `D` → `drop_m`; `V` → `stretched_depth_m` |
| `blender/materials/water/film_tears.py:tear_value` | `p` → `params`; `v` → `stretched_depth_m` |
| `blender/materials/water/film_waves.py:_wave_train` | `v` → `stretched_depth_m` |
| `blender/materials/water/film_waves.py:roll_waves` | `p` → `params`; `v` → `stretched_depth_m`; `d` → `drop_m` |
| `blender/materials/water/film_zones.py:zones` | `p` → `params`; `v` → `stretched_depth_m` |
| `blender/materials/water/fragment_edges.py:edge_drops` | `p` → `params`; `ff` → `film_fields` |
| `blender/materials/water/fragment_gaps.py:gap_fill` | `p` → `params`; `ff` → `film_fields` |
| `blender/materials/water/impact_bubbles.py:bubbles` | `p` → `params`; `pts` → `impact_points`; `pool_z` → `pool_height_m` |
| `blender/materials/water/impact_crowns.py:crowns` | `p` → `params`; `pts` → `impact_points` |
| `blender/materials/water/impact_drift.py:_drift` | `p` → `params`; `pts` → `impact_points` |
| `blender/materials/water/impact_drift.py:_span` | `pts` → `impact_points` |
| `blender/materials/water/impact_foam.py:_fleck` | `p` → `params` |
| `blender/materials/water/impact_foam.py:foam` | `p` → `params`; `pts` → `impact_points`; `pool_z` → `pool_height_m` |
| `blender/materials/water/impact_locations.py:impacts` | `p` → `params`; `land_mid` → `landing_midpoints`; `land_keep` → `landing_mask`; `land_thick` → `landing_thickness_m`; `pool_z` → `pool_height_m` |
| `blender/materials/water/impact_splash.py:splash` | `p` → `params`; `pts` → `impact_points`; `pool_z` → `pool_height_m` |
| `blender/materials/water/motion_blur.py:fall_speed` | `v0` → `launch_speed_m_s`; `lip_z` → `lip_height_m` |
| `blender/materials/water/motion_blur.py:falling_velocity` | `ob` → `obj`; `lip_z` → `lip_height_m`; `v0` → `launch_speed_m_s` |
| `blender/materials/water/motion_blur.py:film_velocity` | `lip_z` → `lip_height_m`; `v0` → `launch_speed_m_s` |
| `blender/materials/water/motion_blur.py:set_velocity` | `ob` → `obj` |
| `blender/materials/water/pool_ripples.py:_chop` | `p` → `params` |
| `blender/materials/water/pool_ripples.py:_craters` | `p` → `params` |
| `blender/materials/water/pool_ripples.py:_soft_cap` | `H` → `height_m` |
| `blender/materials/water/pool_ripples.py:_waves` | `p` → `params` |
| `blender/materials/water/pool_ripples.py:grid` | `p` → `params` |
| `blender/materials/water/pool_ripples.py:height_field` | `p` → `params`; `impact_pts` → `impact_points` |
| `blender/materials/water/pool_ripples.py:slope_stats` | `step` → `cell_m`; `H` → `height_m` |
| `blender/materials/water/ripple_height_image.py:save_height_exr` | `H` → `height_m` |
| `blender/materials/water/seeded_noise.py:_knots` | `lo` → `min_knot_spacing_m`; `hi` → `max_knot_spacing_m` |
| `blender/materials/water/seeded_noise.py:clustered_noise` | `lo` → `min_knot_spacing_m`; `hi` → `max_knot_spacing_m` |
| `blender/materials/water/seeded_noise.py:unit_noise` | `lo` → `min_knot_spacing_m`; `hi` → `max_knot_spacing_m` |
| `blender/materials/water/water_mesh.py:water_surface` | `cell` → `cell_m` |
| `blender/materials/water/wet_wall_proxy.py:build_proxy` | `p` → `params`; `pool_z` → `pool_height_m` |
| `blender/materials/water/wet_wall_proxy.py:wet_mask` | `p` → `params`; `pool_z` → `pool_height_m` |
| `blender/materials/wood/wood.py:raw_wood_under` | `g` → `graph`; `loc` → `location` |
| `blender/renderer/luxcore/textured_material.py:textured_material` | `me` → `mesh` |
| `blender/scene/environment/terrain_graph.py:_centred` | `g` → `graph`; `loc` → `location` |
| `blender/scene/environment/terrain_graph.py:_noise4` | `g` → `graph`; `loc` → `location` |
| `blender/scene/environment/terrain_graph.py:landform_group` | `pad_half` → `pad_half_size_m`; `verts` → `vertex_count`; `pad_z` → `pad_height_m`; `crest` → `crest_distance_m`; `fall` → `fall_height_m`; `run` → `slope_run_m` |
| `blender/scene/environment/terrain_graph.py:pad_distance` | `g` → `graph`; `pad_half` → `pad_half_size_m`; `loc` → `location` |
| `blender/scene/environment/terrain_height.py:height` | `pad_half` → `pad_half_size_m`; `pad_z` → `pad_height_m`; `crest` → `crest_distance_m`; `fall` → `fall_height_m`; `run` → `slope_run_m` |
| `blender/scene/lighting/emitter_shading.py:emitter_dots` | `n` → `emitter_count` |
| `blender/scene/lighting/ies_fixture.py:ies_light` | `loc` → `location_m`; `rot` → `rotation_rad`; `coll` → `collection` |
| `blender/scene/lighting/light_fixtures.py:downlight` | `loc` → `location_m`; `coll` → `collection` |
| `blender/scene/lighting/light_fixtures.py:led_strip` | `coll` → `collection` |
| `blender/scene/lighting/light_fixtures.py:panel_light` | `loc` → `location_m`; `rot` → `rotation_rad`; `coll` → `collection` |
| `blender/scene/lighting/light_objects.py:_light_obj` | `loc` → `location_m`; `rot` → `rotation_rad`; `coll` → `collection` |
| `controls/effects/surface_wear_lab.py:_base_shader` | `g` → `graph` |
| `controls/effects/surface_wear_lab.py:_surface_vector` | `g` → `graph` |
| `controls/effects/variation_lab.py:_check_macro_graph` | `g` → `graph` |
| `controls/effects/variation_lab.py:emission` | `g` → `graph` |
| `controls/effects/weathering_fields.py:joint_leaks` | `P` → `settings` |
| `controls/effects/weathering_fields.py:runoff` | `P` → `settings` |
| `controls/effects/weathering_fields.py:zones` | `P` → `settings` |
| `controls/effects/weathering_nodes.py:operations` | `b` → `graph` |
| `controls/effects/weathering_rig.py:render` | `sc` → `scene`; `W` → `wall_width_m`; `H` → `wall_height_m`; `O` → `output_dir`; `TAG` → `variant_name` |
| `controls/effects/weathering_shader.py:shader` | `b` → `graph`; `sep` → `position_components`; `H` → `wall_height_m`; `P` → `settings`; `em` → `emission_node` |
| `controls/regression/regression_dump.py:dump` | `SRC` → `blender_scripts_dir`; `HERE` → `project_dir`; `OUT` → `output_path` |
| `controls/regression/regression_dump.py:dump.B` | `fn` → `function` |
| `controls/regression/regression_graph.py:graph` | `nt` → `node_tree` |
| `controls/tile/tile_damage_rig.py:grid_faces` | `cols` → `columns` |
| `controls/tile/tile_damage_rig.py:grid_rig` | `cols` → `columns` |
| `controls/tile/tile_damage_rig.py:setup` | `nx` → `columns`; `ny` → `rows` |
| `controls/tile/tile_layout_rig.py:pixel_coords` | `RES` → `resolution_px`; `SIZE` → `frame_size_m` |
| `controls/tile/tile_layout_rig.py:plane_with` | `RES` → `resolution_px`; `SIZE` → `frame_size_m` |
| `controls/water/falling_film_physics.py:check_physics` | `H` → `drop_height_m` |
| `controls/water/falling_film_render.py:check_render` | `OUT` → `output_dir` |
| `controls/water/falling_film_rig.py:scene` | `OUT` → `output_dir`; `RES` → `resolution_px` |
| `research/image_statistics.py:describe` | `a` → `pixels` |
| `research/learning_from_video.py:extract_tutorial` | `max_height` → `max_height_px`; `scene` → `scene_change_threshold`; `every` → `frame_interval_s` |
| `research/learning_from_video.py:search` | `n` → `result_count` |
| `research/reference_camera.py:ReferenceCameraSolve.__init__` | `xs` → `repeat_x_px`; `bases` → `base_y_px`; `tops` → `top_y_px`; `pitch` → `repeat_pitch_m`; `f_px` → `focal_length_px`; `cx` → `principal_x_px`; `W` → `image_width_px`; `H` → `image_height_px` |
| `research/reference_camera.py:ReferenceCameraSolve.pixel_to_facade_plane` | `yf` → `plane_depth_m` |
| `research/reference_grid.py:grid` | `ref` → `reference_path`; `out` → `output_path` |
| `research/reference_pair.py:pair` | `ref` → `reference_path`; `out` → `output_path` |
| `research/reference_patches.py:patches` | `ref` → `reference_path` |
| `scene/assets/asset_sheet.py:build_sheet` | `cols` → `columns` |
| `scene/assets/asset_sheet.py:fetch_thumbnail` | `dst` → `destination` |
| `scene/assets/maxtree_search.py:matches` | `lo` → `min_height_cm`; `hi` → `max_height_cm` |
| `scene/assets/maxtree_search.py:model_row` | `p` → `product` |
| `scene/assets/maxtree_search.py:search` | `lo` → `min_height_cm`; `hi` → `max_height_cm` |
| `scene/assets/polyhaven_hdri.py:fetch_hdri` | `res` → `resolution` |
| `scene/assets/polyhaven_texture.py:fetch_texture` | `res` → `resolution` |
| `scene/lighting/ies_write.py:write_ies` | `d` → `profile` |
| `scene/lighting/ldt_planes.py:planes` | `d` → `profile` |
| `scene/lighting/photometry_integral.py:lumens` | `v` → `vertical_angles_deg`; `h` → `horizontal_angles_deg` |
| `workflow/helper_index.py:function_signature` | `fn` → `function` |
| `blender/effects/wear/leak_field.py:world_z` | `loc` → `location` |
| `blender/materials/concrete/concrete_build.py:_union` | `loc` → `location` |
| `blender/materials/shared/pbr_maps.py:_img` | `loc` → `location` |
| `blender/materials/tile/layout_build.py:separate` | `loc` → `location` |
| `blender/materials/tile/layout_build.py:combine` | `loc` → `location` |
| `blender/materials/tile/layout_instance.py:add_layout` | `loc` → `location` |
| `blender/materials/tile/tile_uv_node.py:layout_vector` | `loc` → `location` |

### Dataclass fields and camera state

Dataclass constructor keywords, attributes and serialized dataclass keys all follow this table. The camera row covers instance state; its input JSON keys are listed separately below.

| Owner (under `scripts/`) | Old → new |
|---|---|
| `blender/materials/water/ballistic_sheet.py:LaunchLip` | `origin` → `origin_m`; `along` → `along_axis`; `out` → `outward_axis`; `length` → `length_m`; `drop` → `drop_m` |
| `blender/materials/water/ballistic_sheet.py:SheetFlow` | `v0` → `launch_speed_m_s`; `v0_var` → `launch_speed_variation`; `stream_amp` → `stream_variation`; `stream_lo` → `min_stream_width_m`; `stream_hi` → `max_stream_width_m`; `drift` → `stream_drift_m` |
| `blender/materials/water/falling_film_assembly.py:FallingFilmSetup` | `cell` → `film_cell_m`; `s_range` → `along_lip_range_m`; `foot` → `impacts`; `ripple` → `pool_ripples`; `wet` → `wet_wall`; `motion_shutter` → `motion_shutter_frames` |
| `blender/materials/water/film_config.py:FilmFields` | `S` → `along_lip_m`; `D` → `drop_m`; `V` → `stretched_depth_m`; `tear_start` → `tear_start_m`; `folded` → `folded_fraction` |
| `blender/materials/water/film_config.py:FilmParams` | `stretch_k` → `stretch_exponent`; `stretch_ref` → `stretch_reference_m`; `ribbon_spacing` → `ribbon_spacing_m`; `ribbon_wander` → `ribbon_wander_m`; `ribbon_varicose` → `ribbon_width_variation`; `ribbon_twist` → `ribbon_twist_rad`; `ribbons` → `ribbon_relief_strength`; `swell` → `swell_amplitude_m`; `swell_varicose` → `swell_thickness_variation`; `waves` → `wave_amplitude_m`; `wave_len` → `wavelength_m`; `wave_cover_rate` → `wave_coverage_growth_per_m`; `wave_grow` → `wave_amplitude_growth_per_m`; `meander` → `meander_amplitude_m`; `tear_start` → `tear_start_m`; `tear_rate` → `tear_threshold_fall_per_m_power`; `tear_power` → `tear_exponent`; `tear_stretch` → `tear_stretch_threshold`; `slit_lo` → `min_slit_width_m`; `slit_hi` → `max_slit_width_m`; `tear_edge` → `tear_taper_range`; `rim` → `rim_bead_m`; `edge_retreat` → `edge_retreat_coefficient`; `edge_band` → `edge_band_m`; `edge_tear` → `edge_tear_strength` |
| `blender/materials/water/fragment_config.py:FragmentParams` | `edge_drop_d` → `edge_drop_diameter_m`; `edge_drop_max` → `max_edge_drop_diameter_m`; `string_len` → `string_length_m` |
| `blender/materials/water/impact_config.py:ImpactParams` | `impact_spacing` → `impact_spacing_m`; `crowns` → `crown_share`; `foam_size` → `foam_size_m`; `foam_max` → `max_foam_size_m`; `foam_focus` → `foam_focus_exponent`; `foam_reach` → `foam_reach_m`; `foam_spread` → `foam_spread_m`; `drift` → `lateral_spread_per_m`; `bubble_d` → `bubble_diameter_m`; `bubble_reach` → `bubble_reach_m`; `max_out` → `max_outward_m` |
| `blender/materials/water/pool_ripples.py:RippleParams` | `step` → `cell_m`; `reach_out` → `outward_extent_m`; `reach_side` → `side_extent_m`; `crater` → `crater_strength`; `crater_cap` → `crater_height_cap_m`; `chop` → `chop_strength`; `chop_reach` → `chop_decay_m`; `waves` → `wave_strength`; `waves_cap` → `wave_height_cap_m` |
| `blender/materials/water/wet_wall_proxy.py:WetParams` | `cell` → `cell_m`; `gap` → `wall_gap_m`; `band_lo` → `min_splash_height_m`; `band_hi` → `max_splash_height_m`; `beyond` → `end_decay_m`; `margin` → `end_margin_m` |
| `research/reference_camera.py:ReferenceCameraSolve` | `F` → `focal_length_px`; `CX` → `principal_x_px`; `W` → `image_width_px`; `H` → `image_height_px`; `HOR` → `horizon_y_px`; `vp` → `vanishing_point_px`; `pts` → `repeat_points_m`; `cam` → `camera_position_m`; `pitch` → `repeat_pitch_m` |

### Saved keys and options

Existing studies count as finished (RULES GOV_01): new data uses only the new keys. There is no old-data compatibility migration. Blender socket labels and property names remain unchanged, including the `tile_surface_settings` container; the JSON inside it uses the new keys.

| Schema / option owner | Old → new |
|---|---|
| Tile settings JSON, layout inputs and forwarding wrappers | `tile_w` → `tile_width_m`; `tile_h` → `tile_height_m`; `joint` → `joint_width_m`; `wave_amp` → `wave_amplitude_m`; `tint_var` → `tint_variation`; `rough_var` → `roughness_variation`; `off` → `disabled_features`; `piece_tilt` → `piece_tilt_rad`; `pixel_size` → `pixel_size_px`; `coat_rough` → `coat_roughness` |
| Reference camera readings JSON | `xs` → `repeat_x_px`; `bases` → `base_y_px`; `tops` → `top_y_px`; `pitch` → `repeat_pitch_m`; `f_px` → `focal_length_px`; `cx` → `principal_x_px`; `W` → `image_width_px`; `H` → `image_height_px` |
| Terrain group `params` settings | `pad_half` → `pad_half_size_m`; `pad_z` → `pad_height_m`; `crest` → `crest_distance_m`; `fall` → `fall_height_m`; `run` → `slope_run_m` |
| Poly Haven asset metadata | `res` → `resolution` |
| Crack settings | `len` → `length_range_m`; `jag` → `jaggedness_m`; `net_dist` → `network_distortion_m`; `net_keep` → `network_keep_share` |
| Runoff and weathering settings | `streak_w` → `streak_frequency_per_m`; `streak_len` → `streak_vertical_frequency_per_m`; `max_len` → `length_range_m` |
| Fab search options | `q` → `query`; `max` → `max_results` |
| scene/assets/polyhaven_fetch.py argparse | `cmd` → `command`; `ids` → `asset_ids`; `res` → `resolution` |
| scene/assets/asset_sheet.py argparse | `cols` → `columns` |
| scene/assets/maxtree_search.py argparse | `min_height` → `min_height_cm`; `max_height` → `max_height_cm` |
| workflow/study_run.py argparse and research/edge_overlay.py argparse | `ref` → `reference_path`; `out` → `output_path` |

Water numeric snapshots use the `FilmFields` names in the field table. Fab still sends the HTTP query key `q`; only its authored options change. The `s` along-lip and `o` outward convention and `throw` remain.

## Steps

1. Update external keyword calls, constructor arguments, attributes and saved-key producers/consumers using the tables. Use the regenerated `references/scene/blender-python-helpers.md` for complete signatures.
2. Use the new schemas for new studies; do not rebuild finished studies or keep old-name shims.
3. Regenerate the helper reference with `python scripts/workflow/helper_index.py`.

## Check after pull

- Run `python scripts/workflow/structure_check.py` (0 problems), compile `scripts/`, and headlessly import modules; load controls as declarations without executing renders.
- In factory-startup Blender with `--python-exit-code 1`, run the 13 `material_graph_check.py` topics listed in the Round A section, the edge/surface/wear graph checks, `variation_lab.py --only marks --check-only`, helper dump+compare, `scene_renderer_graph_check.py`, and `water_numeric_check.check(Path(<output>))`.
- Use a throwaway copy of the project library: the helper dump writes an albedo cache. Never run it against the source library.
- Compare with the pre-pull baseline. Numeric values and graph contents must match; normalize only explicitly listed saved-key renames. `FilmFields` contributes the five key changes listed above.

# MIGRATE: shared Geometry Nodes skeleton and group inputs
From: LAPTOP-25

## What changed

All six geometry builders use `materials.shared.node_graph.geometry_node_group` with explicit
reuse policy and ordered input specifications. Socket interfaces and graph computations are unchanged.
Removed helpers have no compatibility aliases:

| Old | New owner in `materials.shared.node_graph` |
|---|---|
| `effects.wear.chipping.input_socket` | `add_group_input(group, name, kind, default, subtype)` |
| `scene.environment.terrain_graph._sock` (also exported by `terrain`) | `add_group_input(group, name, kind, default=...)` for inputs; create output sockets explicitly |
| `materials.tile.tile_graph._socket` (also exported by `tile_nodes` and `tile_damage`) | `add_group_input(group, name, kind=..., default=...)` for inputs; create output sockets explicitly |
| `effects.wear.chipping.set_input`, `effects.wear.set_input` | `set_modifier_input(modifier, name, value)` |

## Steps

Update external imports and calls using the table. `add_group_input` supports `subtype`,
`minimum` and `maximum`; it returns the socket. Its third argument is the socket type,
with no input/output direction argument. The geometry skeleton returns `(group, created)`;
reuse callers return immediately when `created` is false. Finished studies need no changes.

## Check after pull

- Run `python scripts/workflow/structure_check.py` (0 problems), compile `scripts/`, and headlessly import modules.
- Compare saved graph controls, evaluated wear geometry, numeric water controls and ordered group interfaces
  against the pre-pull baseline. Include the 13 material topics, edge/surface/wear checks, variation marks,
  helper regression (including caustic and scatter), and scene/renderer controls.

# MIGRATE: lighting and camera split; generic helpers only
From: LAPTOP-25

## What changed

| Old | New |
|---|---|
| `references/scene/lighting-camera.md` | `references/scene/lighting/` (index, hdri, artificial-light, ies-profiles, fog), `references/scene/camera/camera.md`, `references/research/reference-match.md` |
| `scene.lighting.lighting` | `scene.lighting.hdri` |
| `scene.lighting.camera` | `scene.camera.camera` |
| `scene.lighting.interior` | `scene.lighting.artificial` (no `_light_obj`, `_warm` re-exports) |
| `emitter_dots` | deleted |
| `downlight`, `led_strip`, `panel_light` defaults | `lumens`, `beam_deg`, `lm_per_m`, `size` are required |
| `fog_volume` defaults | `centre`, `visibility_m`, `box`, `top` are required; `valley=None` means no hollow boost; `diameter_um` comes after them |

The `archviz` facade names are unchanged.

## Steps

Update external imports and calls using the table. Finished studies need no changes.

## Check after pull

- `python scripts/workflow/structure_check.py` (0 problems).
- `grep -rnE "scene\.lighting\.(interior|lighting|camera)|emitter_dots|lighting-camera" scripts/ references/` returns nothing.

# MIGRATE: water modules merged; one import path per job
From: LAPTOP-25

## What changed
- Removed from `materials.water` (re-export modules and merged files): `falling_film`, `water`, `surface_shading`,
  `pool_impacts`, `film_zones`, `film_swell`, `film_waves`, `film_meander`, `film_ribbons`, `film_tears`,
  `fragment_config`, `fragment_cells`, `fragment_edges`, `fragment_gaps`, `mesh_objects`, `mesh_sheet`, `mesh_tubes`,
  `mesh_drops`, `ripple_height_image`, `thin_wall_material`, `water_normals`.
- New owners: `film_fields` (field layers), `film_config` / `film_surfaces` (FilmParams, film_surfaces), `film_fragments`,
  `mesh_builders`, `ripple_bump` (save_height_exr, height_range_mm, install_bump), `pool_material` (pool_water,
  thin_wall_copy), `water_mesh` (water_surface, smooth_flat), `impact_*` (impacts, crowns, foam, bubbles, splash, ImpactParams).
- `WATER_IOR` and `GLASS_IOR` live in `materials.shared.dielectric`; wet blade coat IOR is now 1.333 (was 1.33).

## Steps
- Study scripts on this machine that import a removed module: switch them to the owner above.

## Check after pull
- `python scripts/workflow/structure_check.py` (0 problems).
- `grep -rnE "materials\.water\.(falling_film|water|surface_shading|pool_impacts)\b" scripts/ references/` returns nothing.

# MIGRATE: reference match moved to scene; image measuring tools to review
From: LAPTOP-25

## What changed
- `references/research/reference-match.md` is now `references/scene/reference-match.md`.
- `scripts/research/` keeps only `learning_from_video.py`. `reference_match.py` (with `reference_grid`, `reference_pair`,
  `reference_patches`, `reference_image`) and `image_statistics.py` moved to `scripts/review/`;
  `reference_camera.py` and `edge_overlay.py` moved to `scripts/scene/`.

## Steps
- Study scripts or notes on this machine that call a moved script: switch them to the new path.

## Check after pull
- `python scripts/workflow/structure_check.py` (0 problems).
- `grep -rnE "research/reference-match|scripts/research/(reference|edge_overlay|image_statistics)" scripts/ references/ SKILL.md RULES.md` returns nothing.

# MIGRATE: RULES.md trimmed to 28 rules and renumbered without gaps
From: LAPTOP-25

## What changed
- Rule ids changed. Older MIGRATE sections and any unpushed edits on this clone still use the old ids. Old → new:
  GOV_01, GOV_02 → GOV_01; GOV_03 → GOV_02; GOV_04 → GOV_03; RES_03 → RES_02; REN_01, REN_02 → REN_01;
  REN_03 → REN_02; MAT_03, MAT_04 → MAT_02; MAT_05 → MAT_03; MAT_06 → MAT_04; MAT_07 → MAT_05; MAT_09 → MAT_06;
  MAT_10, AST_06 → AST_04; VAL_01 → VAL_02 (merged with VAL_05); VAL_02 → VAL_01; AST_01, AST_03 → AST_01;
  AST_05 → AST_03. Unchanged: PIP_01–02, GAT_01–04, RES_01, LGT_01–02, MAT_01, AST_02, SAF_01.
- No longer rules, now how-to in their reference: MAT_02 → wear.md; MAT_08 → wear-locations.md § 2;
  VAL_03, VAL_04 → validation.md (Measuring the rendered look, Diagnosing odd behaviour); AST_04 → machine-setup.md;
  SAF_02 → render-settings.md › Memory.

## Check after pull
- Any of this clone's unpushed skill edits use the new ids.
- `python scripts/workflow/structure_check.py` reports 0 problems.

# MIGRATE: edge-drip bead chains limited to the rope end
From: LAPTOP-25

## What changed
- `EdgeDripParams.chain_start_range` is gone; `chain_bead_count` (default 1–3) sets how many joined beads
  form at the rope end. A study script that passes `chain_start_range` now fails.

## Check after pull
- `scripts/controls/water/edge_drips_check.py` passes every check.

# MIGRATE: edge-drip cone attachment
From: LAPTOP-25

## What changed
- `drip_cones.TOP_BLEND_M` was removed. The full flank starts at the footprint and narrows to the neck.
- `drip_cones.settle_on_surface` takes `cone_profile` in place of `lay_top_ring`. Pass
  `cone_info['profile']` from `drip_cones.cone_rings` for the first ring set and omit it for a split rope's second strand.

## Check after pull
- `scripts/controls/water/edge_drips_check.py` passes every check.

# MIGRATE: edge-drip cones hang from a wetted back
From: LAPTOP-25

## What changed
- `drip_cones.settle_on_surface(rings, projector)` no longer takes `cone_profile`; it only clears rings
  from the solid. Lay a site's first ring set with `drip_cones.hang_cone(rings, walker, cone_info)`, where
  `walker = surface_walk.SurfaceWalker(projector)` is built once per surface and `cone_info` is the info
  dict from `drip_cones.cone_rings`.
- `cone_rings` info has no `profile` entry: `reference`, `cap_rings` and `flank_power` sit in the info
  dict itself. The rings now start with `cap_rings` wetted-back rings at the drip point's height.
- A study script that patched `drip_cones.settle_on_surface` to capture cones (the 261130 study's
  `compare_cone_methods.py`) now fails; patch `hang_cone` instead.

## Check after pull
- `scripts/controls/water/edge_drips_check.py` passes every check.

# MIGRATE: condensation rebuilt as a simulation
From: LAPTOP-25

## What changed
- Removed: `scripts/blender/effects/condensation.py` (`effects.condensation`: `RunParams`, `BeadParams`, `DampParams`,
  `FoggedGlassParams`, `runs_mask`, `bead_zone`, `beads_mask`, `damp_mask`, `wall_wet_mask` with run, damp and bead
  params, `fogged_glass(name, params, ...)`) and `scripts/controls/effects/condensation_graph_check.py`. A study script
  that imports `effects.condensation` now fails.
- `wet_look` moved unchanged to `effects.condensation_surface.wet_look`.

## Check after pull
- `grep -rnE "effects\.condensation\b|effects import condensation\b|condensation_graph_check" scripts/ references/ SKILL.md` returns nothing.
- `python scripts/controls/effects/condensation_check.py` (MCP venv python) ends with "condensation_check passed".
- `python scripts/workflow/structure_check.py` reports 0 problems.

# MIGRATE: condensation modules split by job
From: LAPTOP-25

## What changed
- `effects.condensation_surface` keeps only `surface_frame`, `mask_image` and `masks_in_frame` (was the private
  `_masks_in_frame`). The rest moved, unchanged in behaviour:
  - to `effects.condensation_masks` (numpy): `bake_masks`, `footprint_axes`, `STREAM_FILM_SHARE`;
  - to `effects.condensation_drops`: `build_drops`, `cap_mesh`, `drop_highlights`, `remove_objects_with_data`,
    `OUTLINE_LEVELS`;
  - to `effects.condensation_glass`: `fogged_glass`;
  - to `effects.condensation_wall`: `wall_wet_mask`, `wet_look`.
  A study script that calls these through `effects.condensation_surface` now fails with AttributeError.
- `bake_masks(result, pixel_m, refog_steps, wet_tail_m=0.3, wet_tail_cover=0.55, seed=0)`: `swept_track_film` and
  `stream_gather_m` are gone (a swept track carries no film; water only behind a running head).
- `wall_wet_mask(graph, surface_masks, damp_under_drops=0.4, damp_in_traces=0.5)`: the default damp under drops
  fell from 0.9 to 0.4, and traces are damp by default; pass the old values to keep an older look.

## Check after pull
- `grep -rnE "condensation_surface\.(bake_masks|build_drops|fogged_glass|wall_wet_mask|wet_look|footprint_axes|remove_objects_with_data|drop_highlights|cap_mesh)" scripts/ references/` returns nothing.
- `python scripts/controls/effects/condensation_check.py` (MCP venv python) ends with "condensation_check passed".
- `python scripts/workflow/structure_check.py` reports 0 problems.

# MIGRATE: Quixel on Fab over plain HTTP, browser scripts removed
From: LAPTOP-25

## What changed
- `scripts/scene/assets/fab-search.js` and `fab-download.js` are deleted. `fab_search.py <out.json>`
  searches (same rows, plus `format`); `fab_fetch.py <picks.json>` takes picked rows and gets its own
  signed links, signed out. No built-in browser pane and no Fab sign-in.
- Old `<topic>-links.json` files from `fabDownloadLinks` no longer work: their links expired anyway.

## Check after pull
- `python scripts/scene/assets/fab_search.py <tmp>/rows.json --query plaster --max-results 2`
  (MCP venv python) writes 2 rows with an `id`.
- `rg "fab-search|fab-download|fabSearch" scripts references` finds nothing.

# MIGRATE: Fab library claim scripts, keyring in the host python
From: LAPTOP-25

## What changed
- New `scripts/scene/assets/epic_login.py`, `fab_claim_all.py` and `fab-claim-loop.ps1` add free
  Quixel listings to the user's Fab library (sources.md › Quixel on Fab › Library entry).
- The host python needs `keyring`. The Epic login lives in each machine's Windows Credential Manager
  and claim progress in `~/.bc-archviz/fab-claim/`; neither travels with the repo.

## Steps
- `%LOCALAPPDATA%\BlenderMCP\venv\Scripts\pip install keyring`
- Sign-in only if this machine will run claims: the user runs `epic_login.py login` themselves.

## Check after pull
- `python scripts/scene/assets/epic_login.py status` (MCP venv python) prints a login state, no error.
- `python scripts/scene/assets/fab_claim_all.py --dry-run` ends with "Total: <n> unique listings".

# MIGRATE: asset sources get their own section
From: LAPTOP-25

## What changed
- `scripts/scene/assets/` is now `scripts/assets/`. Read the old path in earlier sections of this file as the new one.
- `references/workflow/sources.md` is split: tiers and shared steps in `references/assets/index.md`, one page per source
  beside it, research sources in `references/research/research-sources.md`.
- `polyhaven_http.py` is replaced by `web_files.py` (`_get` → `read_json`, `_download` → `download`); project paths,
  `meta.json` and row files are in `study_library.py`.
- New packages in the MCP venv: `psd-tools` (layered cutouts) and `scipy` (vendor tree leaves).

## Steps
- `%LOCALAPPDATA%\BlenderMCP\venv\Scripts\python -m pip install psd-tools scipy`
- Unfinished studies whose scripts add `scripts/scene/assets` to `sys.path`: change it to `scripts/assets`.
- Delete `scripts/scene/assets/` if only `__pycache__` is left in it.

## Check after pull
- `python -c "import scipy, psd_tools"` and `python scripts/assets/polyhaven_fetch.py search textures concrete --top 1`
  (MCP venv python) run without an error.

# MIGRATE: trees get their own workflow
From: LAPTOP-25

## What changed
- `vegetation.md` §4.4 (vendor trees) is gone; `references/materials/vegetation/trees.md` and the pages beside it replace it.
- `leaf_material.Graph` moved to `materials.shared.compact_graph.CompactGraph`.
- `leaf_prepare.leaf_outlines(opacity_path, attachments)` is now `leaf_outlines(opacity_path, *card_points(tree, part))`;
  `attachment_points` is gone.
- `leaf_settings.json` is gone: general leaf values lie in `materials/vegetation/tree/tree_defaults.json`, those of a species in its record.

## Check after pull
- `python scripts/workflow/structure_check.py` reports nothing for these files.
- `uv --version` answers: the scripts that prepare a tree and edit its bark run through `uv run`.

## Steps
- Only if that check fails: `winget install --id astral-sh.uv --exact`.

# MIGRATE: field-study pages dissolved into their topic pages
From: DESKTOP-6RE38U4

## What changed
- `references/research/field-studies/` is gone (`trees.md`, `weathering-steel.md`, `snow.md`). Their rules now stand in the topic pages:
  bark in `references/materials/vegetation/tree-bark.md` (questions in §4.13), weathering steel in `references/materials/metal/metal.md` §4.3,
  lying snow in `references/scene/environment/snow.md` (steps 1 to 8) and `references/materials/vegetation/tree-snow.md` §4.4 to §4.6.
- No skill page links to a photograph any more; `scripts/workflow/structure_check.py` reports such a link as a problem.

## Check after pull
- `git grep -n "field-studies/"` in the skill finds only this file.
- `python scripts/workflow/structure_check.py` prints `0 problem(s)`.
- A study note or brief on this machine that points at a `field-studies/` page: point it at the topic page above.

# MIGRATE: tiles moved into the modular section, old tile cracks removed
From: DESKTOP-6RE38U4

## What changed
- `references/materials/tile/tiles.md` is now `references/materials/modular/tiles.md`. The modular section has a page for each unit: `modular.md`
  (general), `brick.md`, `planks.md`, `tiles.md`, `breakage.md`.
- Package `materials.tile` is now `materials.modular.drawn_tiles`; `scripts/controls/tile/` is now `scripts/controls/drawn_tiles/`.
- The crack pattern of the drawn tiles is gone: modules `tile_damage` and `damage_*`, `tile_surface.use_damage_displacement`, `displacement="damage"`,
  the feature `damage`, and the `tile_material` keywords for it (`damage`, `crack_*`, `chip_*`, `spall_*`, `step_height`, `piece_tilt_rad`,
  `glaze_thickness`, `engobe_*`, `glaze_lip_width`, `force_kind`, `shell_exponent`, `dirt_width`, `warp`, `warp_scale`). Broken tiles are real pieces
  now: `materials.modular.breakage`.

## Check after pull
- `scripts/blender/materials/tile/` and `scripts/controls/tile/` hold nothing but `__pycache__`: delete them.
- `python scripts/workflow/structure_check.py` prints `0 problem(s)`.
- `blender -b --factory-startup --python scripts/controls/modular/broken_panels_check.py` prints `PASS`.

# MIGRATE: laid stone moved into the modular section
From: DESKTOP-6RE38U4

## What changed
- Pavers, large stone tiles and slab floors: `references/materials/modular/stone-units.md`. `references/materials/stone/stone.md` keeps the look of the
  stone itself (granite, honed stone).
- `materials.stone.stone` is gone. `long_pavers` is in `materials.modular.drawn_stone.pavers`, `stone_tiles` in
  `materials.modular.drawn_stone.stone_tiles`, `polished_granite` in `materials.stone.granite`. The functions are unchanged.

## Check after pull
- `git grep -n "materials.stone.stone"` in the skill finds only this file; study scripts on this machine that import it: use the paths above.
- `python scripts/workflow/structure_check.py` prints `0 problem(s)`.

Remove each section after applying it; delete this file when none is left.
