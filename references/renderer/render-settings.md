# Render settings (Cycles)

`archviz.render_setup(width, height, samples, look, exposure=0.0)`: GPU, adaptive threshold,
OptiX denoise, AgX, bounces 12. It **sets view exposure** - call it before `physical_camera`.

Render times are a property of the machine, not of the craft — measure once on the box you are
on (first OptiX run in a fresh Blender also pays a one-off kernel compile) and plan iterations
around that, rather than carrying someone else's numbers.

## Sampling and denoising
- Adaptive threshold ~0.01 for working stills, tighter for finals; min samples auto.
- **Final-render denoising runs on CPU by default** — `cycles.denoising_use_gpu = True`
  (`finals.setup_unlimited` sets it).
- Denoiser: the manual rates **OIDN** highest quality (GPU on RTX); prefilter ACCURATE, quality
  HIGH, passes RGB_ALBEDO_NORMAL - finals use it (`finals.setup_unlimited`, and the rebuild from
  passes). OptiX (`render_setup`) for previews and look-dev. *(OIDN vs OptiX crop A/B not yet run.)*
- **A still of moderate samples** (200 to 320, minutes instead of hours): `archviz.denoise_finely()` after `render_setup`, the
  finals' denoiser on every sample. Rounds that judge fine relief, such as bark, keep the grain: a denoiser can take relief for it.
- **Know your noise floor before trusting any comparison.** Render the same frame twice with
  only the seed changed; that difference is the floor. At moderate sample counts with denoising
  it is high enough to swamp a real effect — hence finals at a thousand-plus samples, and the
  control criterion of RULES VAL_01.
- Light tree on (default); `light_sampling_threshold` is ignored while it is on.
- **Fireflies vs real highlights:** per region compare the raw *mean / median* (≈ 1 clean, ≫ 1 =
  energy in rare samples) and look again in an independent render: real caustic hot spots span
  several pixels and land on the same pixels; fireflies are lone random pixels. Remove fireflies
  *before* the denoiser (clamping; [luxcore.md](luxcore.md) › Fireflies) — OIDN smears them into blotches.

## Overall ambient occlusion (RULES REN_03)
`scripts/blender/renderer/occlusion_overlay.py`: `switch_on(scene)` before the render, `lay_over(scene, picture)` after it. It is a choice
of taste, not light: the path tracer already computes the real shadow. It separates leaves, joints and things that touch, above all under a
closed sky.
- **Strength 0.35, reach 0.30 m** held on forest floors and on an interior close-up: joints and the line where a wall meets the floor gain
  depth. A reach of 1 m only greyed the whole floor; at strength 0.75 sunlit leaves turn grey.
- **Where it goes wrong:** the pass sees the first surface only, so nothing seen through or in glass, mirrors and water; it greys the corners of
  white rooms; it darkens in full sun, where no shadow should be. In fog leave it out: it draws the edges the fog should hide, and the pass is
  not denoised, so it comes out grainy.
- Compare versions, controls (VAL_01) and measurements on the plain pictures. An AI edit starts from the plain one; lay the pass over afterwards.
- LuxCore has no such pass.

## Final in the open UI (`finals.py`, RULES GAT_04)
Cycles: `scripts/blender/renderer/finals/finals.py` does the whole run. `start_in_ui(out_dir, res)`
starts an untiled render with no limit (samples high, `time_limit = 0`, adaptive off; LuxCore no
halt), registers the savers and fits the view; `stop_in_ui()` ends it; `-- denoise` and `-- png`
rebuild the finals from the saved passes. The mechanics, for a case it does not cover:
- `bpy.ops.render.render("INVOKE_DEFAULT")` inside `bpy.context.temp_override(window=…)` returns
  at once and the user watches it. Register the saver on `render_complete` **and** `render_cancel`
  (Esc fires only the latter); it `save_render`s every pass to the study folder and removes itself.
  Wait for the file from the shell.
- Blender not open yet: launch it **with UI** on the build script (`blender --python build.py -- …`,
  no `-b`); the script builds the owned scene, saves the .blend only with explicit authorization,
  and starts the render from `bpy.app.timers.register(start, first_interval=3)`. No render window →
  put an Image Editor on `Render Result` (blender-api-traps.md).
- The pre-final full-frame test runs the same build script headless at reduced resolution: it
  catches broken savers and UI-only context errors before a multi-hour run. Tests and previews run
  headless, one at a time; tell the user when a CPU-only engine leaves the GPU idle.
- Estimate before launch from a full-frame test at the final settings: s/sample measured, raw
  noise in a smooth region at two sample counts; noise ~ 1/sqrt(N). Tell the user the time at
  which more samples stop showing (raw ~1-2 % on a smooth sky with OIDN, ~0.4 % = one 8-bit
  step without) - Blender's own countdown is to the 1e6 cap and means nothing.
- **Auto-tiling:** frames larger than the 2048 px tile render tile by tile; with no limit only
  the first tile ever renders. Auto-tile off **and** tile size > frame (a large frame can still
  show tiles with auto-tile off; read the UI header). The untiled frame and its passes must fit
  VRAM: watch `nvidia-smi` during the full-frame test.
- **Stopping skips the denoiser:** a stop from the viewer fired render_complete but saved
  Combined == Noisy Image; Esc fires render_cancel and skips the compositor. Save every pass
  (multilayer EXR with the denoising passes) and rebuild: `finals.py -- denoise` (OIDN from
  Noisy Image + Albedo + Normal) then `-- png` (the scene's view settings). Means match the raw.
- A fine speckle seen only in a downscaled 8-bit crop can be scaling; check 1:1 and with
  `render.dither_intensity = 0` before chasing it in the scene.

## Biased settings — use knowingly
Bounce caps (energy beyond is lost), `sample_clamp_indirect` (keep direct at 0), Filter Glossy,
caustics off, Fast GI, `volume_biased`, shadow-transparent glass. Unbiased: Russian roulette
(`min_light_bounces`), adaptive sampling, blue-noise pattern, denoising (post).
Water lying on a light surface traps light by total internal reflection: raise the bounce caps or
wet white turns grey (`references/materials/water/water-edge-drips.md` §4.9).

## Memory
Know the GPU's VRAM before committing to a heavy scene; adaptive subdivision over large diced
surfaces is the usual way to exhaust it. Tools: `texture_limit_render`, `texture_resolution_render`;
Texture Cache (`render.use_texture_cache`; auto-generate writes `.tx` beside each image — set
Preferences `texture_cache_directory` first to keep `library/` clean); a large `tile_size`
(small tiles are slow on GPU); instances (Alt+D); `use_persistent_data` for re-render loops.

**What usually fills VRAM:** check evaluated triangle counts per object and image sizes before
cutting samples.
- A modifier that subdivides a whole object to carry a field (proximity, wetness) multiplies every
  face; adaptive dicing then adds more. Prefer fields that do not need the subdivision.
- 16-bit 8K maps load as float RGBA (~1 GiB each): use half precision (`image.use_half_precision`)
  for data maps, a 1K map or a procedural field for low-frequency data.
- Simulated or sculpted water films can reach tens of millions of triangles: decimate them where
  the camera cannot resolve them.

## Colour management
Per-file working space (Rec.709 default / Rec.2020 / ACEScg) — pick it at project start, because
changing it later re-reads every material. Views: AgX (our default), ACES 2.0, Khronos PBR
Neutral. Pick the AgX look from the reference's contrast, not from habit. `film_exposure` acts on
render data, `view_settings.exposure` on the view; we set exposure via `physical_camera`.
