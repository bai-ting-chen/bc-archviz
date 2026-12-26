# Snow from one weather record

## 1. Overview
All the snow of a scene computed from one record of the weather and one of how the place is used, so that deep calm snow, a storm and a thin cover are
the same code with other numbers.

**Use when:** a scene needs more than one snow situation, or its deposits must agree with each other (roof, ledges, trees, ground, trail). One situation
on one building: `snow.md`, whose tools this method uses for roofs and ground.

**State:** built and run in one study on a test hut and a house in a forest: four weathers and three uses from one command. **No picture of it alone passed as a photograph.** A fresh critic judged the house round after round beside photographs: each time "a good
architectural visualisation"; the thin cover passed once, narrowly, and the ground of the empty house passed. The look the user approved is the render
plus an AI edit (step 7). The study's code is not in the skill (§3).

## 2. Procedure diagram
```
 ┌─ SNOW FROM ONE WEATHER RECORD — PROCEDURE DIAGRAM ───────────────────────┐
 │ 1 records    weather × use, scene facts ─► the only inputs               │
 │   ▼                                                                      │
 │ 2 receivers  every surface: width, slope, sky share, roughness, warmth   │
 │   ▼                                                                      │
 │ 3 processes  fall ─► wind ─► holding ─► settling ─► shedding ─► melt     │
 │              ─► traffic ─► surface state      ─► a depth on each receiver│
 │   ▼                                                                      │
 │ 4 bodies     three shared mechanisms ─► meshes, masks for the material   │
 │   ▼                                                                      │
 │ 5 checks     measured from the report ─► one path, six records           │
 │   ▼                                                                      │
 │ 6 judge      a fresh critic beside photographs, round by round           │
 │   ▼                                                                      │
 │ 7 split      what the model keeps ─► what goes to the AI edit            │
 └──────────────────────────────────────────────────────────────────────────┘
```

## 3. Code
No builder in the skill. The study's model was written against its two scenes and its near trees failed as geometry, so it does not meet
skill-maintaining.md › What may go in; build from this page and the tools of `snow.md` §3. In the skill: the mask export
([mask-passes.md](../../renderer/mask-passes.md)), which the split of step 7 needs with every picture.

## 4. Instructions and parameters

### Step 1. Records
How snow lies is in `snow.md`, step by step: one cover under four inputs (its step 1). Put those inputs in a record, and
keep everything else out of the code: no branch on a situation's name, no amount typed in for one place, no edge drawn by hand.

| Weather record | Unit | Deep calm | Dry storm | Sticky storm | Thin |
|---|---|---|---|---|---|
| snowfall on open flat ground | m | 0.6 | 0.6 | 0.6 | 0.08 |
| wind speed | m/s | 0.5 | 12 | 12 | 3 |
| wind direction (where it blows to), and how far it swung | degrees | any, 0 | scene, 40 | scene, 40 | scene, 10 |
| stickiness (0 cold and dry, 1 wet near freezing) | 0..1 | 0.8 | 0.1 | 0.8 | 0.5 |
| hours since the fall | h | 24 | 2 | 2 | 24 |
| rime (fog frost on what faces the wind) | 0..1 | 0.2 | 0 | 0.5 | 0 |

| Use record | One person returning | Lived in for days | Cold and empty |
|---|---|---|---|
| roof heat (0 cold, 1 warm) | 0.6 | 0.8 | 0 |
| passages on the route since the fall | 1 | 30 | 0 |
| step and path shovelled | no | yes | no |

**Scene facts,** the same in every picture: the real ground under the snow (model it; depth sits on it and a thin cover shows it), the roofing's module
along each eave, the route. The use record also sets what is not snow: no walker and dark windows in the empty house, tracks only behind the walker.

### Step 2. Receivers
A roof plane, a rail, a sill, a bough, a twig and the ground are one thing to the model: a receiver with sample points and normals, a width, a
flexibility, a roughness, a warmth, and the depth it ends with. No process knows what kind of object it works on; that keeps the situations on one path.
Receivers differ only in how they are found (roof planes, straight eaves, a ground grid, boughs and twigs read from the tree's own mesh).

### Step 3. Processes, in this order
Every amount is a continuous function of record and receiver: no switch, no threshold on a situation.

| Process | Computes |
|---|---|
| Warmth | how warm each receiver is, from heated roofs and flues |
| Fall | depth arriving from the receiver's share of the sky, the fall tilted by wind speed, several directions for the swing (`exposure.sky_share`) |
| Wind transport | scour to windward, banks in the lee and at returns, a hollow beside each obstacle sized by its height; snow stripped from twigs and rails; plaster and rime to windward, growing with wind speed × stickiness |
| Holding (after fall, again after wind) | the most a receiver keeps: what arrived on broad tops; on narrow ones a cap in widths; a slope limit |
| Settling and creep | ridges and edges round with depth; the eave projects by stickiness, hours and depth, with scallops at the roofing's module |
| Shedding | loss by hours, wind and warmth, faster for what is steep, smooth, flexible or narrow; what falls lands below as pits and heaps |
| Melt and ice | patchy cover and a bowl at the flue on a warm roof; icicles where melt meets a cold edge |
| Traffic | from the passages and the depth found above: one walker's furrow, a band of holes, bare wet ground in a thin cover, cut walls and thrown lumps on a cleared path |
| Surface state | weights per area for the material: untouched, wind-packed, trodden, thrown; the substrate showing through a thin cover |

| Parameter | Start |
|---|---|
| Cap on a narrow support, in its own widths (a bough's or twig's thickness) | 0.3 dry; sticky 1 to 2 on a rail, 2 to 4 on a bough, 1.5 to 4 on a twig; grows with stickiness squared and with flexibility + roughness |
| Slope limit | 35° dry to 65° sticky, fading over 10° |
| Eave projection, in depths | 0.1 fresh and cold to about 1.2 when creeping; the observed ranges by age are in `snow.md` step 5 |
| Foot sinks, of the depth | 0.2 to 0.8 by the snow's density (stickiness, hours, wind), at most about 0.45 m; the standing foot a quarter deeper |
| Loose snow's angle of repose | 36° |

Observed ratios: the sticky cap on a rail (`snow.md` step 3) and on boughs and twigs (`references/materials/vegetation/tree-snow.md` §4.4, §4.5),
and the eave's range. The dry 0.3, the exponents, the slope limits and the foot's sinking are one study's estimates, not measurements.

### Step 4. From amount to surface: three shared mechanisms
A design that gives each receiver an amount still has to say how an amount becomes a surface. Without that, every builder invented its own edge, and the
same three faults came back on all of them. Write each mechanism once and use it everywhere.
1. **One body, uneven edge.** Snow and its edge are one volume: no seam between a cap and a lip. Every free edge varies in thickness at three scales
   (metres, hand-widths, crumbs), has a real underside where it projects, and meets what carries it in a line that is not ruled.
2. **Partial cover follows relief.** Where a receiver holds less than a full cover (thin snow, a scoured roof, plaster on a wall or on bark), the snow
   sits where the surface's own relief holds it: troughs, laps, ledges, the up-wind side of ribs. A receiver without relief gets one in the scene, not a
   noise pattern in the snow. Never a blur, a fade or a cut-out.
3. **Few unequal forms.** Crests, scallops, lumps and breaks are few, of unequal size and spacing, one or two dominant, about one in ten missing. Where
   the support repeats (roofing), sizes vary round its module by a third.

What the rounds added:
- **Break-up at every scale.** With meshes of 1 to 2.6 cm the snow still read as low-poly: the shapes were smooth at one scale. The study added
  bands from 100 mm down to 5 mm, each only where the mesh's edges are a third of the band or shorter (so the mesh is refined near the camera first),
  strongest at edges and where it was trodden, fading under old crust; the mean depth stays. It changed the trail clearly, step and trees little.
- **No stamped repeats.** Lumps under a tree and bumps at a wall foot placed as a pattern were seen at once as identical. Take each from its cause: the
  lumps from what the shedding dropped there, the wall line from wind and overhang. Then check that the cause left anything: both overshot to nearly flat.
- **Bridging.** Sticky snow joins neighbouring twigs into loads as long as the bough. The same volume as separate equal pads read as a fraction of it.
- **Things sink in.** In deep snow a walker, a trunk, a wall and a step are in the snow, not on it: a well under the crown where the tree kept snow
  off, the walker in the last footfalls at the depth step 3 gives.
- **A trail is walked, footfall by footfall.** Smudges, stamped holes and a pressed trough with crescents all failed. Lay the gait out backwards from
  the standing feet and walk it forwards: each step sweeps heel, shin and toe through the bed as the steps before left it, compacts most of what it cuts
  and spills the rest forward and out at the angle of repose. The critic called this the best of the model's trails, right in tone and nearer one
  walker's width, and still refused it: beaded saw-tooth rims, no stride to read, the walker hardly sunk. The approved trail came from the edit (step 7).
- **Shrubs keep their twigs.** Taking the leaf cards off deciduous shrubs for winter left hard shards. Build the wood as rooted, connected stems, then
  the ridges on them.

### Step 5. Checks
Measured from a report of every receiver's depth and loaded side, written before meshing rounds the edges off:
- three objects agree on the wind direction; flat tops at different heights carry the same depth in calm; narrow supports carry less than broad ones;
- **one path:** the same script for six records, the four situations and two between them. It fails if anything but the record file differs. Compare
  each in-between result with its neighbours and look at every row that falls outside them: the study's run passed with three small departures inside its
  tolerance and one jump the numbers did not catch (a near conifer lost its pads at once towards the dry storm), so set the tolerance beforehand and
  look at the pictures as well;
- a check must be able to fail: break the snow on purpose once and see it fail.

These prove that the model follows its record. They say nothing about whether the picture passes.

### Step 6. Judge, round by round
With the ai-work-modes skill this is its peer review mode, which has the roles and the rounds; what made it work here:
- **A new critic each round, who sees only pictures and photographs:** the render, its crops, the last round's picture, and the photographs this study
  has gathered for itself and still holds. Here it got less than that mode's page lists: no brief, no report, no earlier verdict. A critic who knows what was changed judges
  the change.
- **It rules per item** (trees, trail, eave, wall foot, ground), names what a stranger would see, and ranks the situations. Ask it each time whether the
  picture would pass at a glance, and at native size.
- **Three "not yet" on one item** (that mode's rule): the cause is then seldom a value. Look for the mechanism that is missing in the design. Wall
  plaster failed three times as paint; that led to partial cover tied to relief (step 4), which is the right mechanism and was still refused, as flat
  and pixelated, to the last round. Conifer loads failed five times and were given up (step 7). A named mechanism is a next attempt, not a pass.
- **Judge in a neutral grade.** Blue dusk, mist and fine frost hid faults that grey light showed at once; keep the mood grade as a second output.
- **Measure tone in the rendered picture, not on rays or in the material.** Trail holes rendered blue from a tint written into the trodden state; grey
  flat patches in the crowns came from a compositor mask adding sky colour. Neither shows in the shader's numbers. Compare the trail's tone with a
  photograph of the same kind of trail, gathered for the study.
- **Look at the picture yourself before sending it to the critic,** and write your own verdict first: the lead read one trail as better than the critic did.

### Step 7. What the model keeps and what goes to the edit
| Kept from the model in the approved picture | Went to the AI edit |
|---|---|
| amounts of snow on roof, ground and step, as the record gives them | near conifers whole: snow, needles and bark together (`references/materials/vegetation/tree-snow.md`) |
| which side is loaded, what is scoured, what melted | surface grain of ground and roof at native size |
| broad ground relief | the roof's lip, the step's cushion |
| the trail's route and place | the trail's depth, walls and footfalls, painted into the crop before the edit; the walker's legs in the snow |
| far trees and whatever stands in haze: redrawn they came back too crisp | the contacts at wall foot and trunk foot; the thicket |
| masks of every class and of each near tree | — |

Not everything on the left was right: the critic's last round still found a balcony carrying far too little snow, which is the model's fault and
stayed in the picture. Contacts never passed in the model (a trunk like a sawn-off post, a ruled or scalloped wall line), although their causes are
in it.

The edit is the bc-image-roaster skill's way "Picture by elements": each element gets its own mask, crop, prompt and check, and the set repeats on a
later render of the view. Render the masks with every picture ([mask-passes.md](../../renderer/mask-passes.md)); a new picture goes to the image service
only on the user's word. Without that skill the model's picture is the result, with the limit of §1 said plainly.

**A variant is a record away in the model and a whole run away in the edit.** Six situations cost six renders, but six edits that will not match each
other in detail. Decide which picture is finished before editing.

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Snow looks low-poly on a fine mesh | smooth shapes at one scale | break-up in bands (step 4) |
| Bumps or lumps "look identical" | stamped repeats | take them from their cause; few unequal forms (step 4) |
| Tree carries too little snow though the amounts are right | separate equal pads | bridging; for a near tree, the edit (steps 4, 7) |
| Wall or bark snow reads as paint, a stencil or peeling plaster | cover placed by noise or a mask | partial cover follows relief (step 4); not solved in the study |
| Deep cap bevels to nothing at a free edge | a taper as long as the snow is deep | `snow.md` step 5 |
| Trail reads as a rut, a ladder or stamped pits | pressed as a shape | walk it footfall by footfall (step 4) |
| Trail holes blue | a tint in the trodden state | measure the rendered tone against the photograph (step 6) |
| Grey flat patches in a crown | a compositor mask adding sky colour | step 6 |
| Walker stands on the snow | placed on the surface | sink by the depth of step 3 (step 4) |
| The same item "not yet" three times | a mechanism is missing, not a value | step 6 |
| Every check passes and the picture does not | checks prove the record, not the look | step 6 |

Generic problems that show up with this method, in troubleshooting.md:
- memory running out with many foliage meshes
- noise or blotches in large pale surfaces
