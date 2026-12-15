# Wet Surfaces

## 1. Overview
A surface wet with a thin film of water. The water body itself: water-surface.md.

## 2. Layers and node-editor diagram
Specific layers are described in §4. Generic layers are written once, in their own reference.

```
                          WET SURFACES — LAYER DIAGRAM
 ┌───────────────────────────────────────────────────────────────────────────┐
 │ SPECIFIC (§4)                              GENERIC (own reference)        │
 │ 1 Wet look   → colour, roughness, coat     Water body → water-surface.md  │
 │ 2 Wet extent → mask for layer 1            Patchy extent → RULES MAT_03   │
 │ 3 Wet areas around trickles → mask, thin water layer, beads               │
 └───────────────────────────────────────────────────────────────────────────┘
   wet extent (2) ─► mask 0–1 ─► mixes dry and wet values
   dry albedo ─► 1 dry^gamma ─► Base Color;  roughness and water coat ─► Principled
```

- **Mask and look:** layer 2 decides where, layer 1 how wet it looks. A material that is wet all over (a lawn
  after rain) uses layer 1 with a soft patch noise as its mask.

## 3. Code
- Wet look, grass blades: `materials.vegetation.vegetation.blade_material(wet=WET_BLADE_DEFAULTS)` (gamma, water coat, soft
  patch mask).
- Wet look, soil: `materials.ground.ground.ground_material(wet_gamma=1.4)` darkens the whole ground and
  multiplies its roughness by `wet_rough` (0.6). It adds no coat and no mask: damp soil, not a water film.
- Other materials: the Gamma node and coat values of §4.1 on their own Principled; `effects.condensation_wall.wet_look`
  applies them by a film mask and a damp mask.
- Wet extent behind falling water: `scripts/blender/materials/water/wet_wall_proxy.py` (`materials.water.wet_wall_proxy`),
  `build_proxy(lip, pool_z, WetParams)`; `falling_film_assembly.falling_film(wet_proxy=...)` replaces the proxy mesh in place.
- No builder for a wet band along a standing water edge: it is node graph only (§4.2).
- Wet areas around trickles on an edge (§4.3): `scripts/blender/effects/flow_chart.py` (`add_flow_chart`),
  `effects/wet_areas.py` (`add_wet_areas`: mask, faint darkening, beads), `effects/wet_water_layer.py`
  (`add_wet_water_layer`). They take the trickles and water material of
  `references/materials/water/water-edge-drips.md`.
- Controls: `scripts/controls/material_graph_check.py` topics `vegetation` and `ground` (wet cases),
  `scripts/controls/water/water_numeric_check.py` (the proxy).

## 4. Instructions and parameters, per layer
### 4.1 Wet look
- Why: light reflects inside the water film and is absorbed again, so wet reads darker, more
  saturated and glossier (Lekner & Dorf 1988; Jensen et al. 1999).
- Colour: wet = dry ** gamma (Gamma node). Albedo falls non-linearly: a bright surface darkens less than a
  dark one, which a plain multiply cannot do.
- A water film on top: Principled coat, IOR 1.333.
- **Porous masonry absorbs its water.** Wet brick and mortar go darker and stay fairly matte: roughness drops only
  slightly and there is no continuous coat. The wet-stone values below are for dense stone; on brick they read as glass.
  A coat belongs only in broken patches, in hollows and on dense, hard-fired units.
- A wet lawn from a low camera is mostly grazing angles: the film reflects the sky and greys the grass out. That
  sheen is right; a higher gamma (~1.7) keeps the lawn reading as wet.

| Parameter | Value |
|---|---|
| Gamma, soil and stone | ~1.4 (1.8 turns a warm white beige-brown and reads as dirt) |
| Gamma, grass | ~1.7 |
| Roughness, wet dense stone | ~0.1 |
| Roughness, wet brick and mortar | not below ~0.7 |
| Darkening in the render, mortar damp / saturated | ~12 % / ~55 % |
| Water coat | Principled coat, IOR 1.333, roughness ~0.03 (grass 0.08) |

### 4.2 Wet extent
- **Wet where the water reaches, not where it is near.** Measure the mask on the wet surface itself, from the
  place the water lands or touches:
  - a standing water edge (pool coping, basin rim): distance from the edge. For an arc edge use the analytic
    distance d = R − |P.xy − C|, which needs no mesh density;
  - falling water in front of a wall: the sheet stands off the wall (tens of cm at the foot), so distance to the
    water leaves the wall behind it dry. Use a proxy mesh lying on the wall face over the whole footprint of the
    fall (`materials.water.wet_wall_proxy.build_proxy`); behind the water everything is wet from spray, run-down and condensation.
- **Ragged edge (RULES MAT_03).** A slow noise along the edge drives the wet width, down to negative (dry). Behind
  falling water the wet edge wanders past each end of the fall, with run-off fingers hanging from the top near
  the ends. A constant-width band or a straight wet/dry line is a rigid tell.
- **Splash fades with distance.** Splash drops (Voronoi) thin out away from the water. Above a pool the splash
  band is low and fades past both ends of the fall; it never covers the whole wall.
- **Gate by height** so canopies and far floors stay dry.
- Dried marks and tide rings: [water-marks.md](wear/water-marks.md) §4.2.
- Keep the proxy a plain hidden mesh referenced by the wetness GN and replace its mesh data in place. Deleting
  the object empties every reference and the noise term draws blotches.

| Parameter | Value |
|---|---|
| Arc edge distance | d = R − \|P.xy − C\| |
| Wet width along an edge | slow noise; negative = dry |
| Wet edge past each end of a fall | 5–30 cm, changing with height |
| Splash band above the pool | 0.2–0.6 m, varying along the wall |
| Splash fade past each end of a fall | e-fold ~0.45 m |

### 4.3 Wet areas around trickles
- **Where:** an edge in rain is wettest along the tip, where all the water passes, and spreads as halos
  around each trickle. Wetness = tip proximity + trickle halos + edge noise, painted in the surface's flow
  chart (distance along the edge × distance down the profile). The chart needs a smooth nose that
  rises steadily from bottom edge to top; flat tops, soffits and kinked profiles are not charted yet.
- **No profile-parallel borders.** Tip proximity depends on the profile alone and draws bands parallel to
  it, so its reach varies along the edge. Halos are nearly round, and their strength drifts along each
  trickle. The whole map is warped in three octaves, the finest at the halo's own width; otherwise borders
  run straight along the profile or along a trickle, like a brush stroke.
- **Wide ramp**, smoothstepped, so the wet edge thins out instead of cutting off.
- **Water, not a coat:** a closed thin water layer (0.3 mm, uneven) in the scene's water material, laid on a
  fine grid in the flow chart. It is at most 63 % water: a full-water flat layer over a light surface reads
  as dark puddles at grazing angles. Its underside is lifted and clear, like every water body on a surface
  (rules: `references/materials/water/water-edge-drips.md` §4.7). Where hidden faces share chart
  coordinates with the visible surface, the one nearest the camera carries the layer.
- **Faint darkening** of the surface itself (§4.1 gamma), kept to 15 %: more reads as flat matte grey on a
  light surface.
- **Beads:** sessile drops of the water material, about 1 mm (× the drips' `render_scale`), flattened
  (height 0.45 of the radius), denser where wetter.

| Parameter | Value |
|---|---|
| Tip reach | 0.08 m over the top, 0.20 m down the belly, × 0.4–1.6 along the edge |
| Halo | 35 mm along the edge × 30 mm down the flow; strength 0.3–1.3 over 50 mm |
| Warp octaves (cell, along, down) | (0.4, 0.25, 0.12), (0.1, 0.06, 0.04), (0.035, 0.035, 0.015) m |
| Wet ramp | 0.15–0.85, smoothstep |
| Water layer | 0.3 mm ± 80 %, grid 5 × 4 mm, ≤ 63 % water |
| Darkening share | 0.15 of gamma 1.45 |
| Beads | 900 per m² where fully wet |

### Generic layers
| Layer | Reference | Note for this material |
|---|---|---|
| Water body (pool, clear water) | water-surface.md | the wet surfaces are here; the water itself is there |
| Patchy extent of wet | RULES MAT_03 | slow noise that reaches zero (§4.2) |

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Wet colour reads as dirt, beige-brown | gamma too high (1.8) | gamma ~1.4 (§4.1) |
| Wet brick looks like glass | dense-stone roughness and a continuous coat on a porous unit | darken, keep it matte (§4.1) |
| Wet lawn goes silvery-grey, loses saturation | grazing-angle sheen of a grey sky | gamma ~1.7 keeps the wet reading; the sheen itself is right (§4.1) |
| Wall behind falling water stays dry | mask from distance to the water; the sheet stands off the wall | proxy on the wall face over the whole footprint (§4.2) |
| Constant-width band, or a straight wet/dry line | wet width fixed | slow noise drives the width; wander and run-off fingers at the ends (§4.2) |
| Whole wall wet | splash not limited | low splash band, fading past the ends (§4.2) |
| Dried marks read as contour lines | marks drawn as lines | wear/water-marks.md §4.2 |
| Canopies or far floors wet | no height gate | gate by height (§4.2) |
| Blotches in the wetness noise term | proxy object deleted, references emptied | replace the proxy's mesh data in place (§4.2) |
| Wet areas on an edge invisible | a coat on the surface material only | thin water layer (§4.3) |
| Wet borders follow the profile, straight sides along trickles | profile-only tip term, long halos, no warp | varying reach, round halos, three-octave warp (§4.3) |
| Wet patches dark or grey | full-water layer, too much darkening | ≤ 63 % water, darkening 0.15 (§4.3) |

Generic problems that often show up with this material, in troubleshooting.md.
