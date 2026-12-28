---
name: bc-archviz
description: >-
  Photoreal architectural visualization in Blender 5.3 with Cycles and LuxCore,
  with Rhino as the geometry source. Use when the user asks to create or revise an
  architectural render or animation, asks for a visual field study (learning from many
  photographs how a real thing looks before building it), or wants to maintain this skill
  (pull, edit, push).
---
<!-- bc-archviz-skill-loaded-marker -->

# bc-archviz

Read [RULES.md](RULES.md), then the task reference below. When the skill is pulled or loaded, follow [skill-maintaining.md](references/workflow/skill-maintaining.md) › Pull, then MIGRATE.md:
if `MIGRATE.md` holds sections from another machine (their `From:` line), apply and remove only those.
Method and code live here; study data lives in the current project.

## Workflow
GAT_xx = a user approval gate ([RULES.md](RULES.md)).
Research → GAT_01 → Rhino geometry → GAT_02 → import/camera/light/materials → GAT_03 → look
rounds and control proof → GAT_04 → open-UI final → study notes → user-declared closure.

Work mode: if the ai-work-modes skill is installed, it handles modes, briefs, Codex runs, reviews and the machine
lock, and the stage table and study documents below plug into it. Without it, Claude works alone.

## Task router
Read the files for the stage you are in.

### General
- [Study stages](references/workflow/study-stages.md): each stage's split between Claude and Codex
- [Study documents](references/workflow/agent-exchange.md): brief additions, source list, material schedule, research note
- [Review checklist](references/workflow/review-checklist.md): what a reviewer of this skill checks
- [Gates](references/workflow/gates.md): what to show the user at GAT_01–04
- [Assets](references/assets/index.md): which source to search first for plants, materials, furniture, lamps, props, people,
  HDRIs and IES files (tiers), then one page per source with its search and download steps
- Writing Blender code: [Blender Python helpers](references/scene/blender-python-helpers.md) (use these first),
  [Blender API traps](references/scene/blender-api-traps.md) (check before running)
- [Troubleshooting](references/workflow/troubleshooting.md): errors and unexpected images
- [Machine setup](references/workflow/machine-setup.md): install, MCP tools, where each tool lives

### 1. Research (→ GAT_01)
- [Capabilities](references/scene/capabilities.md): check what the pipeline already does
- [Research sources](references/research/research-sources.md): where to look for facts, methods and reference looks
- [Reference library](references/research/reference-library.md): find reference images
- [Visual field study](references/research/visual-field-study.md): something not built before; learn the real thing from many photographs
- [Research loop](references/research/research-loop.md): a new method is needed
- [Learning from video](references/research/learning-from-video.md): the source is a video

### 2. Rhino geometry and import (→ GAT_02)
- [Pipeline](references/scene/pipeline.md): the phases, their checks, Rhino and import
- [Assets](references/assets/index.md): find and download plants, furniture and other models
- [Max import](references/scene/max-import.md): 3ds Max assets
- [Terrain](references/scene/environment/terrain.md): naturally sloped ground around a building pad

### 3. Camera, light and materials (→ GAT_03)
- [Lighting](references/scene/lighting/index.md): HDRI, lumens, IES fixtures, fog, vapor over water; the cheat sheet of common values
- [Camera](references/scene/camera/camera.md): view, verticals, exposure, white balance, depth of field
- [Reference match](references/scene/reference-match.md): recreating a reference image, camera first
- [Materials](references/materials/index.md): general rules, material families (water in `materials/water/`) and
  shared effects (`references/effects/`: wear, variation, wet surfaces, condensation, caustics, anisotropy); the index routes all three
- [Snow](references/scene/environment/snow.md): snow on roofs, ledges and ground: depth, wind, edges, trail;
  [several situations from one weather record](references/scene/environment/snow-weather-model.md), with what the model does and what goes to an AI edit;
  [sticky snow on rails, ledges and walls](references/scene/environment/snow-fall.md): simulated caps, drawn clinging snow;
  [frost and snow on trees](references/materials/vegetation/tree-snow.md)
- [Trees](references/materials/vegetation/trees.md): a Maxtree tree made photoreal, step by step: leaves, bark, surroundings, trees in a
  group, leaves close to the camera, AI edit of the bark

### 4. Look rounds and controls (→ GAT_04)
- [Renderer choice](references/renderer/renderer-choice.md): Cycles, or LuxCore for caustics
- [Caustics](references/effects/caustics.md), [LuxCore](references/renderer/luxcore.md): when caustics are needed
- [Render settings](references/renderer/render-settings.md): quality, VRAM, denoising
- [Mask passes](references/renderer/mask-passes.md): masks of classes and whole objects beside a picture, for an edit of part of it
- [Validation](references/review/validation.md): the match list and look rounds, controls, PNG measurements, bisects
- [Study run](references/workflow/study-run.md): rendering one look round with `study_run.py`
- [Neutral check](references/review/neutral-check.md): is it taken for a photograph; photographs first, a judge who knows nothing, a control
- [People](references/scene/people.md): photographed cutouts fitted to the render (shadow, foot contact, tones)

### 5. Final and closure
- [Render settings](references/renderer/render-settings.md) › Final in the open UI
- [Closing a study](references/workflow/study-close.md): the user calls the study finished

### Skill maintenance
- [Maintaining](references/workflow/skill-maintaining.md): skill changes, Git, review, sync

## Repository map
Reference folders and code folders use the same topic names. Each code folder's README (where present) names the reference it implements.

| Topic | Reference folder | Code folder |
|---|---|---|
| Workflow, study tools | `references/workflow/` | `scripts/workflow/` |
| Research (reference library, visual field study, new methods, video) | `references/research/` | `scripts/research/` |
| Assets: source tiers, search and download, one page per source | `references/assets/` | `scripts/assets/` |
| Scene: Rhino and Max import, camera, reference match, lighting, environment | `references/scene/` | `scripts/blender/core/`, `scripts/blender/scene/` (`scripts/blender/scene/environment/snow/`: lying snow, flakes and grains), `scripts/scene/` (`scripts/scene/snow/`: snowfall simulation, clinging snow) |
| Materials, one folder per family | `references/materials/` | `scripts/blender/materials/` (`scripts/blender/materials/modular/`: `layout/` sets out and `build/` makes solid units, `panels/` hangs tiles, `drawn_tiles/` draws them, `drawn_stone/` draws pavers and stone tiles, `breakage/` breaks them; `scripts/blender/materials/vegetation/tree/`: `prepare/` reads the vendor's tree, `wood/`, `twigs/` and `bark/` build it, `check/` checks it, `stand/` and `species/` give trees in a group their bark, `near_leaves/` gives leaves close to the camera body, `trial/` is the scene to judge it in, `edit/` lays an AI edit in) |
| Effects: caustics, variation, wet surfaces, condensation | `references/effects/` | `scripts/blender/effects/` |
| Wear by mechanism and shared locations/patterns | `references/effects/wear/` | `scripts/blender/effects/wear/` |
| Renderer: Cycles and LuxCore, finals | `references/renderer/` | `scripts/blender/renderer/` |
| Review: controls, validation | `references/review/` | `scripts/controls/`, `scripts/review/` |
| Rook geometry extraction (host) | — | `scripts/rhino/` |

| Stage | Reference | Code |
|---|---|---|
| 1. Research | `references/research/` | `scripts/research/` |
| 2. Rhino geometry and import | `references/scene/pipeline.md` | `scripts/blender/scene/io/`, `scripts/blender/core/` |
| 3. Camera, light, materials | `references/scene/camera/`, `references/scene/reference-match.md`, `references/scene/lighting/`, `references/materials/` | `scripts/blender/scene/camera/`, `scripts/scene/`, `scripts/blender/scene/lighting/`, `scripts/blender/materials/` |
| 4. Look rounds and controls | `references/renderer/`, `references/review/` | `scripts/blender/renderer/`, `scripts/controls/`, `scripts/review/` |
| 5. Final and closure | `references/renderer/render-settings.md`, `references/workflow/study-close.md` | `scripts/blender/renderer/finals/`, `scripts/workflow/` |

Tool locations and invocation: [machine-setup.md](references/workflow/machine-setup.md).
