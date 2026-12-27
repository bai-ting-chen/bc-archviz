# Snow on buildings and ground

## 1. Overview
Lying snow in a still picture: on roofs, ledges and open ground, where it meets walls and eaves, shaped by one wind, with a trodden trail.

**Use when:** the snow is on the building or the ground. Frost and snow on trees: `references/materials/vegetation/tree-snow.md`. Several
situations from one set of rules, or deposits that must agree across a whole scene: [snow-weather-model.md](snow-weather-model.md). Rails, ledges,
bars and walls near the camera: [snow-fall.md](snow-fall.md).

**State:** used in two studies in overcast light. The first (fog, about 7 mm per pixel at the house) matched a reference render and the user closed it
with this look; there the shade above the eave stayed weaker than the reference and the receding eave a little smoother. The second set out to pass as a
photograph: in a neutral grade its snow never did by modelling alone, and the look the user approved is the render finished by an AI edit, element by
element (snow-weather-model.md, step 7). So this page gives amounts, bodies and contacts; fine form and surface grain near the camera go to the edit. The
tools of §3 are proved by their control on plain gable, hipped and flat roofs.
**Not tried:** sun, views closer than about 4 mm per pixel, snow sliding off a whole roof, car tracks, falling snow. Snow heaped on a stump failed three times
(balloon, sheet over a frame, pile of clumps): start from a scan.

## 2. Procedure diagram
```
 ┌─ SNOW — PROCEDURE DIAGRAM ───────────────────────────────────────────────┐
 │ 1 look      photographs and reference: what kind of snow, which wind     │
 │   ▼                                                                      │
 │ 2 list      every upward surface: gets snow / already snow / bare + why  │
 │   ▼                                                                      │
 │ 3 depth     snowfall × sky share × slope ─► metres on each surface       │
 │   ▼                                                                      │
 │ 4 wind      transport over ground and roof ─► change of that depth       │
 │   ▼                                                                      │
 │ 5 bodies    roof cap, eave lips, wall bank ─► closed, uneven edges       │
 │   ▼                                                                      │
 │ 6 trail     churned trough ─► a few prints on top                        │
 │   ▼                                                                      │
 │ 7 material  matte white; light and fog give the colour                   │
 │   ▼                                                                      │
 │ 8 judge     native crops beside photographs, then the measures           │
 └──────────────────────────────────────────────────────────────────────────┘
```
Wind comes before edges: rough edges on clean planes read as mechanical however rough they are, because nothing explains them.

## 3. Code
`scripts/blender/scene/environment/snow/`; world metres, run in Blender. Objects come back unlinked.

| Module | Use |
|---|---|
| `exposure.py` | `world_surface()`, `fall_directions()`, `sky_share()`, `snow_depth_m()`: step 3 |
| `wind_drift.py` | `Wind`, `LooseSnow`, `DriftGrid` (`transport()`, `broken_runs()`, `under_walls()`, `read()`): step 4 |
| `roof_cap.py` | `roof_cap()`: snow on a shed, gable or hipped roof as one closed body; `snow_top()`, `deck_height()`: step 5 |
| `solid_edge.py` | `eave_lip()`, `wall_bank()`; `closed_mesh()`, `rounded_max()`, `crumble()` for a body of your own: step 5 |
| `edge_line.py` | `crest_m()`, `wander()`: uneven lines; `roughness_bands()`, `calm_share()`, `longest_straight_run()`: step 8 |

**Example and control:** `scripts/controls/environment/snow_check.py` (three parts, a minute and a half side by side). Its functions `roof_snow()` and `ground_snow()` put steps 3 to 5 together for a gable hut:
start from them; `check_hipped_roof()` shows a hipped roof with its corners. No builder yet: ledges, dark gaps in an eave, trail (method in §4).
**Switches:** each body is its own object; `Wind(strength=0)` stops the wind but not the sliding.

## 4. Instructions and parameters

### Step 1. Look
**One cover, four inputs.** All snow in a picture is one cover under four things: **snowfall** (how deep it lies on open flat ground), **wind**
(strength, and whether its direction held), **stickiness** (wet near freezing against cold and dry) and **time since the fall**. Deep calm snow,
a storm and a thin cover are corners of that space, not three kinds of snow. The rules in the steps below come from about 1,500 usable
photographs read by two lookers; they are first rules, ratios read by eye, without centimetres.
- **One direction, one history.** Every object is loaded on the same side and to a degree that fits its neighbours. Calm and sticky: roof, rails,
  every twig and bough carry snow at once. Wind: twigs and rails bare, open ground thin, snow in lee drifts. Storm with sticky snow: one-sided
  plaster on trees and posts, carved ground. Shelter from above, and where people cleared, are the exceptions.
- **Thin snow shows what is under it and where it is warm.** Roof courses, cobble joints and grass read through; heated parts of a roof are
  patchy while an unheated porch is white; coping, sills and string courses each carry one thin unbroken line; walked ground is bare and wet.
- **Time removes by kind of surface,** not in a fixed list: whatever is steep, smooth, warm, flexible or narrow loses first. Under trees, litter
  collects on old snow.

Search photographs of the same situation for this study (RULES RES_03): roof snow at an eave, snow at a wall of the same material, a track over open snow. Decide **one wind** for the whole
scene; the same one frosts the trees. If there is a reference, trace its snow edges in native crops now; step 8 measures them.

| Decide | From |
|---|---|
| Snowfall depth; stickiness; hours since the fall | the weather the picture is to show; one set for everything in it |
| Cap on narrow supports, eave projection, width of a used trail | the ratios of steps 3, 5 and 6, by stickiness and age |
| `Wind.toward_deg` | which side of roof and trees is loaded in the reference; else across the picture, so that drifts show from the side |
| Falling snow's drift for step 3 | `wind = speed / 1 m/s × direction`: flakes fall about 1 m/s, so 0.3 is a light breeze |

### Step 2. List the surfaces
- Go through **every** upward surface, thin ones too: sills, rails, steps. A forgotten one shows at once.
- Modelled ground is often already the snow's top. Mark it so and add no second layer; its relief may still change in step 4.
- A bare spot needs a written reason (warm flue, cleared step). Keep it with the scene, and check that snow returns when the reason is taken away.
- Keep clear: panes, door swings, hardware, vents.

| Surface | Record |
|---|---|
| gets snow | depth of step 3, a body of step 5 |
| already snow | none on top; relief of step 4 only |
| bare | the reason, and a mask set to 0 again **after** the wind, which would blow snow in; `roof_cap()` leaves a hole there |

### Step 3. Depth
`snow_depth_m(snowfall, sky_share(points, fall_directions(), world_surface(solids), world_surface(cards), opaque_share), normal_z)`.
- Points and blockers in world space. A `BVHTree.FromObject` keeps the object's own space and gives full snow under a moved porch.
- Trees go in as `foliage` with the mean of their opacity map. As solid cards they leave bare shadows.
- **Flat tops get the ground's depth.** In calm weather a stack, a balcony slab and a gentle roof carry what the ground carries. Steep, smooth
  or warm roofs carry less or none; returns and junctions collect several times more.
- **On narrow supports the width limits the cap.** It carries what fell, but no more than its width allows: sticky and fresh, 1 to 2 of its own
  widths on a rail or picket, flush or slightly overhanging, domed, cut clean at every post; a post top carries a dome about as high as wide.
  Dry, windy or older: far less, and narrow supports lose first. A deep cap on a ledge is rounded and broken in two or three places; a thin line on a sill is unbroken.
  Treads are white and risers dark at any depth.
- Take the share at many points of a surface, not one: a roof under a tree or beside a tower is loaded unevenly.
- Lower snowfall must thin every surface that is not at its width's limit, and none must leave none. A least depth can silently override it,
  and so can a width limit set lower than the photographs give.

| Parameter | Start |
|---|---|
| `count` | 96 to try, 384 to keep |
| `spread` | 0.68 m sideways per metre fallen, calm weather |
| `bare_below` | 0.35 (nothing stays above 70°); smooth metal or glass sheds much earlier |

### Step 4. Wind
**Ground:** `transport(bed, solid)` → `broken_runs()` → `under_walls()` → `read()` onto the ground mesh. `solid` marks house, step and trunks.
- Raw transport leaves parallel ripples like corduroy. `broken_runs()` lets marks end, fork and merge and keeps part of the ground calm. It redraws, so it no longer keeps
  the amount of snow; the raw transport does.
- Protect what is already shaped (trail, trunk foot): fade the change to 0 there.
- A house corner to windward has a scoured dip and **one** smooth drift running from it along the wall in the lee, thinning out. Add it as one broad bump if the
  transport leaves it too faint. No round balls.

**Roof:** the same transport over the roof planes with `air` for everything beyond the eaves, so snow blows off (`roof_drift()` in the control).
- Snow leaves the windward slope and loads the lee one; the ridge between them is rounded by `roof_cap()`. Keep the change as it is: no `broken_runs()` on a roof.
- Stronger than the ground: the skyline must be softly uneven. A ruled ridge or hip is the first thing the eye finds.

| Parameter | Start |
|---|---|
| Grid | `DriftGrid.over()` the site's rectangle with a 3 m margin, for any wind; pitch 0.04–0.05 m |
| `Wind.strength` | ground 0.35 (quiet) to 0.6; roof 0.6 to 1 |
| `LooseSnow.depth_m` | about three fifths of what step 3 gives, as an array on the grid; 0 where it is bare |
| `LooseSnow.repose_deg` | 38 loose, 50 packed on a roof; below the roof's pitch the snow slides |
| `calm_share` | 0.5 |

Under an overcast sky slope makes the tone, not depth: relief of a few centimetres shows only where it is steep. **Open ground is nearly blank in
that light.** What shows: metre-wide swells over buried things, pits from fallen clumps under trees, a path. Sharp crests come only with wind: a
gentle back, a sharp lip, a hollow, all aligned, beside quiet areas. Relief on untouched ground that reads at first glance is wrong unless the
weather is a storm; low sun shows everything.

### Step 5. Bodies and edges
Height fields cannot overhang and look cut out at the edge; edges are solid bodies.
- **Events, not noise.** A real edge has calm stretches, then a group of teeth, a sag, a gap, each of another size. Even noise reads as a ruffle, equal bumps as beads,
  straight-sided ones as paper, round ones as popcorn. `crest_m()` makes hollow wedges, steep to windward and trailing to lee.
- **Wall foot:** `wall_bank()` with `ground_m` from step 4, so it grows out of the drift. In real board joints a few thin films may climb higher.
  Calm: the surface runs to the wall in one line; under a deep overhang it is lower at the wall. Wind: a hollow on one side and a bank at the
  return, about one obstacle height wide. A trench along the wall is never a rule.
- **The eave edge depends on roof and age, not on a style.** Fresh and cold: flush, a vertical face, projecting about a tenth of the depth.
  Settled or wet: a rounded nose, a third to three quarters of the depth. Creeping: it hangs one depth or more, to about one and a half, sags in scallops at the roofing's
  own module, cracks behind and breaks off clean; very deep, it curls under towards the ground. Icicles hang from the cap's lower edge or from
  bare metal. Teeth or slots along an eave must repeat with the roofing, and need a creeping cap. Ridge and hips round off with depth: crisp
  when shallow, a loaf when deep.
- **Roof:** `eave_lip()` along each eave with the depth of steps 3 and 4 at its join, then `roof_cap()` over the whole roof with the eaves' own outline, the sides that carry a lip and
  their `join_m`; free sides thin out round. A flat roof is one plane. Decide eave by eave: snow too thin for a lip lies there as cap alone.
- **Corner of two eaves:** give each lip the neighbour's slope in `ends` and both the same depth there, `inside_m` and `radius_m`. Then both follow one shape round the hip.
  Two straight lips that merely overlap leave a floating shelf.
- **The curl decides the eave.** The snow rolls over the rim in one curve and darkens gradually towards it. Built as a groove with an upper edge it met the averaged tone
  and looked like a hat brim. A second body with its own crease looks like a slab.
- Dark gaps behind the rim, if the reference has them: subtract thin uneven boxes from the lip's field before meshing, keep the snow around each gap joined, and check them in the final camera.
  A correct slit can disappear in soft light.
- **A free side thins out over nine tenths of the snow's depth** (`free_end()`): right for a thin cap, but it takes half a metre off each free edge of
  a 0.6 m cap, which then reads as a dome bevelled to nothing. Real deep caps hold their depth to the rim. For deep snow give the side a lip
  (`lip_sides`), or build the edge as one body with the cap (snow-weather-model.md, step 4).
- **Check the assembled snow, not each body.** Cast rays down through all bodies at once and compare every pair of surfaces they cross: no air under or inside the snow, no roof above it, no
  step across a join, right up to the rakes and corners (`check_assembled()` in the control). Closed bodies can still float or sink.

| Parameter | Start |
|---|---|
| Voxel (`pitch_m`) | about half a pixel of the shot; thinner snow than four voxels gets no lip |
| `radius_m` of ridge and hips | 0.3; thin snow and slopes that hardly differ round less by themselves |
| `crest_m` tallest | 40–60 mm, `calm_share` 0.5 |
| `crumble` | three sizes, 33, 15 and 7 mm; fades out before the join |

### Step 6. Trail
1. Outline of the trodden band: traced in the reference and projected through the camera onto the ground, or a band along the path with its outline broken at several sizes.
2. Press an uneven trough with pits, raise a broken rim, add clods along it.
3. Only then stamp prints, and let few survive. A row of clean prints reads as a stamp.
4. Never press deeper than the snow lies; partly refill what was pressed.
5. Fresh broken snow is slightly brighter, pressed floors slightly darker; store both as mesh attributes for the material, without a colour of
   their own: a tint in the trodden state rendered as blue holes.
6. A person stands in the trail, sunk by the depth of the print, the shoe behind a small broken rim (`references/scene/people.md`).

**How often it was used decides the trail.** One passage in deep soft snow: a trench under one body wide with slumped walls, not prints. A route used again: a band of
overlapping crisp holes, two to three bodies wide, stray prints beside it. Around a deep step in loose snow the broken strip is 2 to 3 hole
widths. Cleared: straight cuts, lumps at the foot, heaps beyond, greyer and rougher than untouched snow. A deep trench pressed as a shape read
as a rut, a ladder or cut pits: snow-weather-model.md, step 4.

Refine **one** ground mesh locally by splitting shared edges. Separate patches show their borders.

| Parameter | Start |
|---|---|
| Band | 0.5–0.7 m for one person |
| Trough / print below it | 60–100 mm / 50–80 mm before refill |
| Step, side offset | 0.65 m, 0.07–0.15 m, turned and shifted at random |
| Clods | 30–100 mm |

### Step 7. Material and light
- Matte, no sparkle: grains are smaller than a pixel. Subsurface was not needed at 7 mm per pixel in fog. In a neutral grade a plain white
  material read as cartoon: there a scanned snow surface with subsurface light replaced it, one scan per state (untouched, wind-packed, trodden,
  thrown, thin on grass), mixed by the weights the model stores on the mesh.
- Smooth forms at one scale read as low-poly whatever the material: snow-weather-model.md, step 4.
- The blue of dusk snow comes from light and grade. Do not paint it into the base.
- For bright snow or fog try the *Standard* view transform first; Khronos PBR Neutral compresses above about 0.8.

| Parameter | Start |
|---|---|
| Base colour, roughness, specular | (0.93, 0.95, 0.97), 1, low |
| Diffuse bounces | 8 |

### Step 8. Judge
Native crops beside photographs at 100, 200 and 300 %: the eye first, then the numbers. Judge contacts, the trunk foot above all, in the final scene with its light and
grade; a neutral preview hid a fin. Judge whether it passes as a photograph in a neutral grade as well: dusk blue and mist hide what grey light shows
(`references/review/neutral-check.md`; round by round with a critic: snow-weather-model.md, step 6).

**Same scale first.** Bring the photograph or reference to your picture's millimetres per pixel at that edge, then trace both with the same rule, one height per pixel column. The same edge at half
the scale changes every number here. The limits are provisional: they separated good from bad in one study. Each measure was passed by something ugly, so use them together.

| Measure | Unit | Ours against the reference | What it misses |
|---|---|---|---|
| `roughness_bands()` | pixels, bands 4–15, 15–50, 50–200 px | each within 0.7–1.4 | an even ruffle |
| `calm_share()` | 0..1 | within a quarter | a smooth wave |
| `longest_straight_run()` | pixels | at most 1.3 times | beads |
| Tone across the eave: means of rows parallel to it, every 3 px from the rim up the roof | 8-bit luminance against mid-roof | same **shape**: falls evenly, no step | — |
| Ground relief: subtract the broad slope, shift the height grid along and across the wind, and take the shift at which its correlation falls to 0.37 (`correlation_m()` in the control) | m | longer along the wind | corduroy: look for a peak in the spectrum across the wind |

No reference: photographs of step 1 serve for the first three. Then prove each layer by hiding it, against a repeat with another seed (RULES VAL_01).

**Twelve questions for a snow render:**
1. Do three objects agree on the wind direction? 2. Could all deposits come from the one stated weather? 3. Is untouched ground quiet in this light?
4. Do flat tops at different heights carry the same depth? 5. Does the eave edge fit the roofing and the age? 6. Do narrow supports carry less than
broad ones, and is the cap cut at posts? 7. Are treads white and risers dark? 8. Are the undersides of loaded boughs open and dark? 9. Do steep fine
twigs lose their ridge? 10. Does the trail show how often it was used? 11. In thin snow, does the substrate read through? 12. Is anything loaded that
time would have cleared first?

Give-aways found while building from these rules: equal forms in a row (pads, scallops, footfalls, lumps under a tree); loads that sit on the foliage
as separate objects with clean rims; a smooth single-scale surface where real snow breaks up from metres down to crumbs; contacts drawn as a ruled
line; fresh trodden snow tinted blue.

Not known: what drives the eave overhang; roof depth against ground depth on pitched roofs; a deep well at a trunk; the tone inside prints and trails.

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Everything rough and still mechanical | roughness over clean planes | wind first (step 4) |
| Snow looks low-poly though the mesh is fine | straight-sided bumps, or guide points joined by straight lines | curves through the points; `crest_m()` (step 5) |
| A line parallel to the eave | two bodies with a crease, or a hollow with an upper edge | one curl; the lip's own `join_m` given to the cap (step 5) |
| Round balls at a corner or wall | clumps placed on top | one drift, wedges against the boards (steps 4, 5) |
| Parallel stripes on the ground | raw transport | `broken_runs()`, lower `strength` (step 4) |
| Holes down to the ground | `LooseSnow.depth_m` larger than the snow that lies there | step 4 |
| Roof snow slides off or piles at the ridge | `repose_deg` below the roof's pitch | step 4 |
| Roof shows through the snow, or a shelf floats at a corner or rake | bodies checked one by one | check them assembled; `ends` of the lips (step 5) |
| A melted opening fills up | the bare mask applied before the wind only | step 2 |
| Light snowfall looks like heavy | a least depth, or mobile snow larger than what lies there | steps 3, 4 |
| Step in the ground at a wall | the grid is 0 inside the walls | `under_walls()` (step 4) |
| Full snow under a porch or tree | blockers in object space, or left out | step 3 |
| Ground snow doubled, contact line too high | the ground was already snow | step 2 |
| Doubled outline at an edge | two bodies overlap | cast camera rays, find the first hits, tuck one under (step 5) |
| A check never fails | it tests nothing | break the real snow on purpose and see it fail (step 8) |
| A deep cap bevels to nothing at a rake | `free_end()` tapers over nine tenths of the depth | a lip on that side, or one body (step 5) |
| Trail holes blue | a tint in the trodden state | no colour of its own (step 6) |
| Snow reads as cartoon in grey light | plain white material on smooth forms | break-up, then scanned snow with subsurface (step 7) |

Generic problems that show up with snow, in troubleshooting.md:
- noise or blotches in large pale surfaces
- highlights compressed or tinted by the view transform
- a render on the CPU because no device is set
