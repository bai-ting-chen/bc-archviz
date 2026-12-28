# Pipeline capabilities

What the pipeline can do and which technique does it; each row was proved with a control render
(RULES VAL_01).

| Effect | Technique | State |
|---|---|---|
| Rain dripping off an edge | Detachment from the profile (kink or vertical tangent), clustered sites, surface trickles, hanging cones, streams with bulb ends and drop chains, speed-shaped falling drops, wet areas with a thin water layer and beads; one water material ([water-edge-drips.md](../materials/water/water-edge-drips.md)) | control-proved (kinked and smooth swept profiles) and used (one study, user-approved); `materials.water.edge_drips`, `edge_drips_check.py` |
| Directional roughness | shared [anisotropy](../effects/anisotropy.md) on a BSDF; reflection and glass transmission | control: reflection and transmission |
| Daylight | HDRI scaled to real lux, rotated to place its sun; the sole natural light | solid |
| Specified light fixtures | manufacturer IES on a point light at 177.83/683 W (`artificial.ies_light`), candela reproduced 1.000; room direct illuminance = hand calc ±1 % | solid |
| Linear fixtures (cove, linear pendant) | the IES split into N point lights at lumens/N along the run | solid |
| Eulumdat-only fixtures | `scripts/scene/lighting/ldt_to_ies.py` (lumens checked; rotational symmetry tested, other symmetries untested) | partial |
| Camera | `physical_camera`, `straighten_verticals` | solid |
| Tone match to a reference | Mix Multiply (`color_mult`) | solid |
| Edge highlight | Bevel node with Normal input, or Bevel modifier | solid |
| Edge wear (shading) | GN `edge_dist` x noise | solid |
| Edge chips (geometry) | GN band subdivision + Set Position; per-object `Seed` | solid |
| Displacement | Displacement + adaptive subdivision | solid, fast |
| Tiling by real height | `height_span_uv` + REPEAT | solid |
| Caustics | GN wavefront for sun through a water body; all glass and lamps → LuxCore ([RULES REN_02](../renderer/renderer-choice.md)) | solid |
| Caustics through patterned glass / glass block (sun, room-scale) | LuxCore PATH, GPU + CPU light tracing (luxcore.md), energy-checked ([caustics.md](../effects/caustics.md)) | solid |
| Glass-block wall | block definitions with real inner relief, random variants + turns, mortar mesh ([glass-block.md](../materials/glass/glass-block.md), [glass-relief.md](../materials/glass/glass-relief.md)) | solid |
| Baked procedural textures for LuxCore (terrazzo, smooth concrete, sand mortar) | numpy seamless colour + roughness maps | test |
| Tangled glass-block caustics across units | long-wave relief at higher slope (Wave/Iceberg mix), sized by a thin-lens sim ([caustics.md](../effects/caustics.md) › Step 2. Size the relief) | test |
| Clean caustic renders without OIDN blotches | LuxCore radiance clamping (camera paths only) | solid, measured |
| Concave-corner dust | AO band × noise × height; Cycles live or baked for LuxCore (`renderer.luxcore.luxcore.bake_dust`) | test |
| Anti-tiling | LuxCore Randomized Tiling (native); Cycles: noise-mixed lookups / hex tiling built from nodes | LuxCore test, Cycles untested |
| Per-instance variation | Object Info Random / Attribute Instancer (converts to LuxCore per instance) | test |
| Layered BRDF | Mix Shader | solid |
| White-backdrop product shot | Light Path *Is Camera Ray* backdrop | solid |
| Headless batch | `blender -b … render_variant.py` | solid |
| Model-vs-reference geometry check | `scripts/rhino/project_edges.py` + `scripts/scene/edge_overlay.py` | solid |
| Matching overcast HDRI | tag shortlist → equirect strip with elevation lines → rotation formula | solid |
| Burnished / polished white concrete | low roughness clouds, two-scale tone, stretched-noise trowel marks | solid |
| Faint dirty arris on huge meshes | shader Bevel normal vs true normal mask | solid, control-proved |
| Wind ripples on a pool | Ocean DISPLACE on a finely diced mesh, slight chop | solid |
| Pool edge: meniscus, rings reflected by the walls, wet mark on the wall | grid fine at the walls, real-size meniscus on the mesh, mirror-image impacts, a MAT_03 wet mark with no top edge ([water-surface.md](../materials/water/water-surface.md) §4.6) | used (one study); `materials.water.pool_edge`, `materials.water.pool_wet_mark`; checks in `condensation_check.py` |
| Pool water, reflective + slightly clear | IOR 1.333 transmission + Volume Absorption + Scatter (volume_bounces > 0) | solid |
| Opaque stylised pool | opaque diffuse body under IOR 1.333 surface (declared) | solid |
| 3ds Max assets (vegetation) | io_scene_max + `max_import` repairs (bands, IDs, slots, UV channel), materials rebuilt by hand from maps; checked on 4 models 25–320 MB | solid |
| Photoreal tree from a Maxtree model ([trees](../materials/vegetation/trees.md)) | leaves rebuilt as thin-sheet blades, round shoots, bark from a scan with displacement or from a photographed skin, by age; grove, horizon with haze, exposure metered on the trunk | used (one study, six species approved); `materials.vegetation.tree.build_tree`, build check in `tree/check/` |
| AI edit of a tree's bark in a still | many trunks on sheets, drawn freely, laid back tree by tree through the render's masks; or one trunk by counted ridges, with photographs at its scale ([tree-bark-ai-edit](../materials/vegetation/tree-bark-ai-edit.md)) | used (two studies, user-approved: four single trees, one wood with eight trunks) |
| Trees in a group ([tree-stand](../materials/vegetation/tree-stand.md)) | shared meshes, bark of its own for every tree, by rules from a record for each species | used (one study: forest, group, park); cracked bark on a species without a record of its own not proved; `materials.vegetation.tree.stand` |
| Leaves close to the camera ([tree-near-leaves](../materials/vegetation/tree-near-leaves.md)) | modelled leaves cut from the vendor's pictures, instanced, with rim, domes and differences; recipes tried on one branch in seconds | used (one study, an oak in a wood, user-approved) and proved on a linden in the trial scene; nearer than 2 m not settled; `materials.vegetation.tree.near_leaves` |
| Foliage cards | Principled + Translucent (transmission map) cut by opacity; roughness from the glossiness map | solid, control-proved |
| Wet surround, splashes, dried marks | analytic edge distance mask; dry**1.4 + coat film IOR 1.333; patchy by noise | test |
| Hill / landform around a building pad | GN smoothstep fall on noise-warped pad distance ([terrain](environment/terrain.md)) | solid |
| Snow on a building and the ground ([snow](environment/snow.md)) | sky share for the depth, one wind as a transport simulation over ground and roof, a closed roof cap with soft ridges, solid edges on a volume grid at eaves and walls, a churned trail | method used (two studies, overcast); passes beside a reference render in fog, not as a photograph in grey light without the AI edit below; the general tools `scene.environment.snow` are control-proved on plain gable, hipped and flat roofs (`snow_check.py`); no builder for ledges, dark gaps and the trail |
| Sticky snow on rails, ledges, bars and walls ([snow-fall](environment/snow-fall.md)) | clumps falling on 5 mm cells with sticking, sliding and breaking for what lies; clots and bar ridges drawn by rules with an amount dial for what clings; flakes as instances | amounts, wind, closed bodies and the dial checked by numbers (`snow_fall_check.py`), the look judged by eye without a control render; used (one study, overcast, 4 mm per pixel); amounts and places user-approved, the final surface by an AI edit; `scripts/scene/snow/` |
| Several snow situations from one set of rules ([snow-weather-model](environment/snow-weather-model.md)) | a weather record and a use record; every surface a receiver; fall, wind, holding, settling, shedding, melt, traffic; three shared mechanisms from amount to surface | method used (one study: four weathers and three uses from one command, checks passed); amounts and masks hold, contacts and wall plaster did not pass, no picture of it alone passed as a photograph; no code in the skill |
| Frost and snow on trees ([tree-snow](../materials/vegetation/tree-snow.md)) | thickened needle maps, frost placed by sky access and patches, one snow body per laden bough | method used (one study, in fog, trees from the middle ground back); near the camera conifer snow failed five ways as geometry and goes to the AI edit; no builder, no control |
| Masks of classes and whole objects beside a render ([mask-passes](../renderer/mask-passes.md)) | one AOV output per class from the material's own weight, object coverage for whole things, rendered after the picture without fog, 16-bit | control-proved (`mask_passes_check.py`) and used (one study, the default with every picture); `renderer.mask_passes` |
| A snowy still finished as a photograph | the render gives amounts, the trail's route and the masks; an image model redraws each element through its own mask, crop and prompt (the bc-image-roaster skill, "Picture by elements") | used (one study, one overcast winter view, user-approved); variants of a view need the edit again |
| Meadow on terrain (multi-species, upright) | native Scatter on Surface + patch / bare-soil / pad / frustum masks (`scatter.meadow_layer_group`) | solid |
| Modelled grass blades | Principled + Translucent, per-instance tone + dry patches (`materials.vegetation.vegetation.blade_material`) | solid |
| Wet lawn / wet ground | dry^gamma + water coat (`materials.vegetation.vegetation.WET_BLADE_DEFAULTS`, `materials.ground.ground.ground_material(wet_gamma)`) | solid, control-proved |
| Volumetric fog / mist | Volume Scatter Mie, sigma = 3.912/V (`atmosphere.fog_volume`) | solid, control-proved (1.000) |
| Low vapor over warm water: one field with swirls, tails, dense and empty areas | Geometry Nodes density grid on cubic voxels, carried through a curl-noise flow (Grid Voxelize, Grid Advect), clumps laid over, Mie scatter ([vapor.md](lighting/vapor.md)) | used (one study); grid control `vapor_field_check.py`; `scene.lighting.vapor_field` |
| Condensation on walls, ceiling and glass | one coalescence-and-sliding simulation per surface (numpy, host) makes the drop field and the streams; glass: drops as instanced spherical caps, fog and tracks from one mask image; an opaque wall seen from a distance: a veil and damp traces, no drops; near the camera, drops at least a pixel wide as shadowless caps with light spots; ceiling drops fall and ring the pool ([condensation.md](../effects/condensation.md)) | used (one study; real-size close-up and the room view accepted); control `condensation_check.py` (rules, pixel rule, thinning, veil mean without Blender; build counts in Blender); `effects.condensation_simulation`, `condensation_masks`, `condensation_visible_drops`, `condensation_surface`, `condensation_drops`, `condensation_glass`, `condensation_wall`, `condensation_drips` |
| Runoff / leak streaks below drip edges | GN raycast drip-edge field + streak shader (`effects.wear.add_leak_field`, `add_runoff`) | solid, control-proved |
| Tiles and ceramic panels as real pieces ([tiles](../materials/modular/tiles.md)) | one mesh from quads in world metres, also on a curved plan; tilt and step per piece, reactive glaze in switchable layers, open joints or grout | geometry checked by numbers, damage, leaks and every glaze layer by control renders (`broken_panels_check.py`; gloss and waviness only show where something is reflected); used (one study, user-approved); `materials.modular.panels` |
| Broken tiles with leaks ([breakage](../materials/modular/breakage.md)) | cracks drawn by rules, panels cut into real pieces with clay and cement, grime, lime and rust walked down from the damage; groups, and a choice by what the camera sees | the same control; used (one study, user-approved); tiles only; `materials.modular.breakage` |
| Concrete cracks | corner shrinkage cracks + patchy Voronoi map-cracking (`effects.wear.add_cracks`) | solid, control-proved |
| Glazing distortion | roller wave + IGU pillowing bump (`materials.glass.glass.glass_distortion`) | solid |
| Water film down a wall / textured glass | surface carrier from a raycast + Nusselt thickness, with the free-falling film's stream, ribbon and meander layers ([water-attached-film.md](../materials/water/water-attached-film.md)); water against glass: interface IOR 1.14 ([glass.md](../materials/glass/glass.md) §4.3) | test (one study, no builder or control yet) |
| Whitewater / plunge foam | opaque milky subsurface surface + soft marbled foam + milky body below + splash drops ([water-foam.md](../materials/water/water-foam.md)) | test |
| Choppy pool hiding the floor | shared geometry wave field (64 cosines + gust envelope) + dark floor + absorption ([water-ripple.md](../materials/water/water-ripple.md)) | test |
| Free-falling curtain off a lip | 2D field map on a ballistic carrier: stream flow, fall-time stretch, meander, tears into braids, gap strings/drops, dissolving edges, velocity motion blur ([water-free-falling-film.md](../materials/water/water-free-falling-film.md)) | used (one study, user-approved); `materials.water.falling_film_assembly.falling_film`, control `falling_film_check.py` |
| Foot of a fall: impacts, crowns, foam, bubbles, pool waves | impacts from the film's landing row; thin-wall crowns; drifting foam and bubbles; pool bump from a float height map ([water-splash.md](../materials/water/water-splash.md), [water-foam.md](../materials/water/water-foam.md), [water-ripple.md](../materials/water/water-ripple.md)) | used (one study, user-approved); `materials.water.impact_locations`, `impact_crowns`, `impact_foam`, `impact_bubbles`, `materials.water.pool_ripples`, `materials.water.ripple_bump` |
| Fluid simulation (splash, plunge) | FLIP source/Demo bakes and hybrid slice integration tested; sub-voxel inlet flux/momentum and pool boundaries require validation ([water-splash.md](../materials/water/water-splash.md)); Mantaflow alternative | research; no matched-physics superiority established |
| People as photographed cutouts, overcast or fog | hidden rounded body with shoe volumes for the ground contact, a grey tone probe at the foot point for the person's tones, outline softened to a rendered edge, one composite in linear light ([people.md](people.md)) | test (one study and scene, measured there against a rendered grey figure; no builder and no reusable control in the skill; a far person sat, a near person still read as a photograph; direct sun not proved) |
| Soft backplate vs crisp model | measured edge widths + slight DOF in front of the subject | solid |
| No-limit Cycles final in the UI | `finals.py` (untiled, savers, OIDN from passes) | solid |
