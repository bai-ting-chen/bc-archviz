# Materials
Use when: choosing which material or effect file (and helper) to read for a surface, or which water method to build.

Recipes describe node structure and mechanisms; tune scene values in study notes (GOV_01). Use all applicable maps at real size with physical surface ranges (MAT_01).

## Layer assembly (MAT_05)
- **Colour and roughness:** each layer is a multiplier around 1 on the base, chained in sequence.
   Older helpers that mix whole BSDFs or MAXIMUM masks (`effects.wear.concrete_shading.weathered_concrete`,
   `add_runoff`) predate MAT_05: migrate them when they are next changed.
- **Height:** geometry-scale relief goes to the Displacement output ([displacement.md](displacement/displacement.md)),
   surface texture to a Bump node on the Normal input.
- **Switching off (MAT_05):** a Value node per layer that scales its deviation from 1 does it; an
   AOV of the layer's multiplier lets you measure what reaches the image ([wear.md](../effects/wear/wear.md)).
- **Geometry fields** measured in Geometry Nodes run before modifiers that move the mesh ([wear-locations.md](../effects/wear/wear-locations.md) § 2).

## Which file
**General rules and techniques** (this folder's root) apply to every material. **Materials:** pick the family the surface
is made of; effects used only by that family live with it (water ripple, foam, splash in `water/`). **Effects**
(`../effects/`) are layers shared by many materials. No row fits: the general rules still apply; a method the skill does not have yet goes through the research loop (RULES RES_01). Say which file and helper you chose and why (RULES MAT_06).

| General rules and techniques | Canonical helper |
|---|---|
| [Physical Ranges](physical-ranges.md) | `materials.shared.pbr` |
| [Texture Selection](texture-selection.md) | `materials.shared.pbr` |
| [Scale](scale.md) | `materials.shared.node_graph` |
| [Displacement](displacement/displacement.md) | `materials.displacement.displacement` |

| Materials | Canonical helper |
|---|---|
| [Concrete](concrete/concrete.md) | `materials.concrete.concrete` |
| [Board Formed Concrete](concrete/board-formed-concrete.md) | `materials.concrete.concrete` |
| [Modular, with joints](modular/modular.md): which page, set-out, units, joints | — |
| [Brick](modular/brick.md), [planks](modular/planks.md) | `materials.modular.build.assemble`, `materials.modular.layout` |
| [Tiles and ceramic panels](modular/tiles.md) | `materials.modular.panels.panel_wall`; drawn: `materials.modular.drawn_tiles.tile_surface` |
| [Breakage](modular/breakage.md): cracks, lost pieces, leaks | `materials.modular.breakage` |
| [Laid stone](modular/stone-units.md): pavers, large tiles, slab floors | `materials.modular.drawn_stone.pavers`, `materials.modular.drawn_stone.stone_tiles` |
| [Stone](stone/stone.md): polished granite, honed limestone and marble | `materials.stone.granite` |
| [Wood](wood/wood.md) | `materials.wood.wood` |
| [Metal](metal/metal.md) | `materials.metal.metal` |
| [Glass](glass/glass.md) (flat pane; glass touching water) | `materials.glass.glass`, `materials.glass.glassware` |
| [Glass Relief](glass/glass-relief.md) (patterned, cast, pressed) | no builder; modelled geometry |
| [Glass Block](glass/glass-block.md) | no builder; modelled geometry |
| [Fabric](fabric/fabric.md) | `materials.fabric.fabric` |
| Ground shader | `materials.ground.ground` |
| [Vegetation](vegetation/vegetation.md) (litter, grass, meadow) | `materials.vegetation.vegetation` |
| [Trees](vegetation/trees.md) (steps; leaves, bark, surroundings, groups, near leaves, AI edit of bark) | `materials.vegetation.tree.build_tree` |
| [Frost and snow on trees](vegetation/tree-snow.md) | — (method only) |
| Water: [Surface](water/water-surface.md) (pool body; its edge at the walls) | `materials.water.pool_material`, `materials.water.water_mesh`, `materials.water.pool_edge`, `materials.water.pool_wet_mark` |
| Water: [Free-Falling Film](water/water-free-falling-film.md) | `materials.water.falling_film_assembly.falling_film` (`materials.water.ballistic_sheet`, `materials.water.film_surfaces`, `materials.water.film_fields`, `materials.water.film_fragments`) |
| Water: [Attached Film](water/water-attached-film.md) | none yet; reuses the free-falling field layers (`materials.water.film_fields`) |
| Water: [Ripple](water/water-ripple.md) | `materials.water.pool_ripples`, `materials.water.ripple_bump` |
| Water: [Foam](water/water-foam.md) | `materials.water.impact_foam`, `materials.water.impact_bubbles` |
| Water: [Splash](water/water-splash.md) | `materials.water.impact_locations`, `materials.water.impact_crowns`, `materials.water.impact_splash` |

| Effects (shared) | Canonical helper |
|---|---|
| [Anisotropy](../effects/anisotropy.md) | `effects.anisotropy` |
| [Wear family](../effects/wear/wear.md) | `effects.wear` |
| [Wear locations](../effects/wear/wear-locations.md) | `effects.wear.wear_locations` |
| [Dirt](../effects/wear/dirt.md) | `effects.wear.dirt` |
| [Water marks](../effects/wear/water-marks.md) | `effects.wear.water_marks` |
| [Chipping](../effects/wear/chipping.md) | `effects.wear.chipping` |
| [Scratches](../effects/wear/scratches.md) | `effects.wear.scratches` |
| [Cracks](../effects/wear/cracks.md) | `effects.wear.cracks` |
| [Edge line](../effects/wear/edge-line.md) | `effects.wear.edge_line` |
| [Variation: Tiling](../effects/variation-tiling.md) | `effects.variation_tiling` |
| [Variation: Per Unit, Shading](../effects/variation-per-unit-shading.md) | `effects.variation_per_unit_shading` |
| [Variation: Per Unit, Geometry](../effects/variation-per-unit-geometry.md) | no builder yet |
| [Variation: Macro Tone](../effects/variation-macro-tone.md) | `effects.variation_macro_tone` |
| [Condensation](../effects/condensation.md) (drops, streams and traces, fogged glass, wall veil, ceiling drips) | `effects.condensation_simulation`, `effects.condensation_masks`, `effects.condensation_visible_drops`, `effects.condensation_surface`, `effects.condensation_drops`, `effects.condensation_glass`, `effects.condensation_wall`, `effects.condensation_drips` |
| [Wet Surfaces](../effects/wet-surfaces.md) | `materials.vegetation.vegetation.WET_BLADE_DEFAULTS`, `materials.ground.ground.ground_material`, `materials.water.wet_wall_proxy` |
| [Caustics](../effects/caustics.md) | `geometry_node_caustics`; LuxCore `renderer.luxcore` |

Shared graph/socket helpers: `materials.shared.node_graph.NodeGraph` / `active_socket`; asset lookup and project state: `archviz`. Lighting stays in `interior`; geometry stays in `terrain` and `scatter`.
[LuxCore materials](../renderer/luxcore.md): `renderer.luxcore.luxcore`; [all helper signatures](../scene/blender-python-helpers.md).

## Water: which method, which file
Water comes in three build methods: choose the method by the shot, then the file by the kind of water. No row fits: a new method is needed (RULES RES_01). Say which method and file you chose and why (RULES MAT_06).

| Method | Choose when | Cost / limits |
|---|---|---|
| **Surface** (shader + diced geometry, Ocean) | pools and still water | fast; reacts to nothing |
| **Field map** (2D fields in the water's own coordinates on an analytic carrier, numpy or GN) | stills of films, curtains, cascades and their foot | fast, sized to the shot, exact control; a physics-informed approximation, not a simulation |
| **Simulation** (Mantaflow, FLIP Fluids) | final-production accuracy, motion, splashes and plunges | slow, memory-hungry; a grid cannot resolve a mm film on a wall of metres (1 mm cells over 6 m = 6 000 cells); one-particle-thick sheets are FLIP's weak case |

- A field map follows physics for shapes, proportions and how they change along the flow; it skips
  conservation proofs and solver-grade validation. When a study asks for exact water, propose the
  simulation workflow as a separate job rather than pushing a field map toward it.
- Simulation tools: Ocean (open-water wind waves, cannot react to objects); Dynamic Paint *Waves*
  (ripples from objects touching water, stack after Ocean); Mantaflow (built-in FLIP with spray,
  foam and bubble particles); FLIP Fluids add-on (check the edition); no shipped GN fluid solver.
  Hybrid plunge zones: [water-splash.md](water/water-splash.md) › Simulated plunge zone.

| Water (kind) | File |
|---|---|
| Rain dripping off an edge: trickles, cones, streams, drops, wet areas (procedural still) | [water-edge-drips.md](water/water-edge-drips.md); `materials.water.edge_drips` |
| Pool, still water, wind ripples; the pool's edge at its walls (meniscus, wet mark) | [water-surface.md](water/water-surface.md) |
| Sheet thrown off a lip, falling free | [water-free-falling-film.md](water/water-free-falling-film.md) |
| Film clinging to a wall or glass | [water-attached-film.md](water/water-attached-film.md) |
| Ripples and waves from impacts; choppy plunge pools | [water-ripple.md](water/water-ripple.md) |
| Foam, floating bubbles, whitewater | [water-foam.md](water/water-foam.md) |
| Landing line, crowns, splash; simulated plunge zones | [water-splash.md](water/water-splash.md) |
| Water against glass or another transparent solid | [glass.md](glass/glass.md) §4.3 |
| Wet surfaces around or behind water | [wet-surfaces.md](../effects/wet-surfaces.md) |
