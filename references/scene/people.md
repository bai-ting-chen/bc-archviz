# People: photographed cutouts in a render

## 1. Overview
People as photographed cutouts, fitted to a finished render: the picture of the person stays a photograph,
the scene supplies the shadow, the foot contact and the tones.
**Use when:** the shot needs people that read as photographed. A person added by an AI edit of the whole
image is the bc-image-roaster skill's "Add people" edit, not this file.

The person is a declared fake (RULES REN_01): a 2D photograph laid over the render. No 3D person is
rendered. Free 3D people and posed mannequins were tried and dropped: they read as models, and their
shading did not help to relight a photograph.

**Proved so far:** a standing or walking person on open ground, not overlapped by anything nearer to the
camera, in overcast light with and without fog. A person about a third of the frame height sat like a
rendered object. A person about two thirds of the frame height still read as a photograph after every
step (finer detail than the render, the photograph's own light on skin and cloth): passing the checks
below does not make a near person convincing; the choice in step 1 does most of that.
**Not proved:** direct sun (step 4), a sun running along the card, a person behind a railing or planting,
groups, seated people, interiors, reflections of people in glass (RULES RES_01).

## 2. Procedure diagram
```
 ┌─ PEOPLE — PROCEDURE DIAGRAM ────────────────────────────────────────────┐
 │ Choose        cutout whose own light suits the scene                    │
 │   ▼                                                                     │
 │ Fix the photo glare or burnt white only ─► RGBA cutout, same size       │
 │   ▼                                                                     │
 │ Place         foot and head through the camera ─► coverage in the frame │
 │   ▼                                                                     │
 │ Hidden caster outline ─► rounded body + shoe volumes ─► render pair     │
 │   ▼                                                                     │
 │ Tone probe    grey capsule at the foot point ─► tone curve per channel  │
 │   ▼                                                                     │
 │ Sharpness     blur to the width of a rendered edge at that distance     │
 │   ▼                                                                     │
 │ Composite     once, in linear light ─► frame                            │
 │   ▼                                                                     │
 │ Check         outside the masks the frame equals the render             │
 └─────────────────────────────────────────────────────────────────────────┘
```
The architecture is never touched: every pixel outside the person and the contact patch stays the render's.

## 3. Code
No code in the skill yet (RULES GOV_01): build each step from §4. The fog box is
`scene.lighting.atmosphere.fog_volume` ([fog.md](lighting/fog.md)).

## 4. Instructions and parameters
Needs: the editable scene with its final camera, light and render settings locked, and the finished
render of that camera saved without loss. Each step needs the one before it. "Display values" are the
saved render's pixels; "linear" is those values decoded from sRGB.

1. **Choose the cutout by its light.** The photograph's light is the one thing the later steps cannot
   change, so it decides the result.
   - Overcast or fog: a cutout photographed in soft light.
   - Sun: a cutout whose sun comes from the same side and height as the scene's.
   - No cutout matches: an xoio multilight figure, one PNG per lamp. Start from `light-ambient`; screen the lamps on the
     scene's lit side over it, each times its strength and tint: `out = 1 - (1 - out) * (1 - strength * lamp)`. Keep the
     ambient layer's alpha; the result is the cutout for step 2.
   - The person in the photograph is at least as tall in pixels as it will be in the frame.
   - A PNG with transparency, normally exposed. Sources and download:
     `references/assets/people-cutouts.md`; candidates go to the user (RULES AST_04).
   Check: beside a crop of the render, the cutout's lit side, shadow hardness and colour temperature
   agree. If they do not: another cutout.
2. **Fix the photograph, only if needed.** Glare and burnt-out white can be taken off a person by an AI
   edit; the lit and shaded sides of a face or an arm cannot. The edit is the bc-image-roaster skill's
   way "Light on a photographed person". Hand it the largest cutout, the scene's light in words (soft or
   hard, side and height of the sun, cool or warm) and the person's height in the frame in pixels; it returns
   a checked cutout of the same size with the same transparency. Without that skill, or when its result fails
   its check: another cutout.
   The cast shadow and the foot contact are never part of that edit; they come from step 4.
3. **Place.**
   - Inputs: the foot point on the ground in the scene, the person's real height, mirrored or not.
   - In the cutout, measure the person from the alpha's lowest opaque row to its highest, ignoring the
     PNG's empty margin. The contact point is the lowest point of a planted shoe.
   - Project the foot point and the point one body height above it through the final camera. Scale the
     cutout so its measured height spans those two image points, and set its contact point on the
     projected foot point. The scaled alpha is the person's coverage in the frame.
   - Unobstructed placements only: nothing nearer to the camera may overlap the person. A foreground
     holdout is not built.
   - Never show the photograph on an emissive card to the camera: the scene's view transform is then
     applied to a picture that already has one, and the person comes out darker and harder than the
     photograph. The pixels are laid in after the render (step 7).
   Check: the person's eye level against the horizon agrees with the camera height (an eye-height
   camera puts every standing adult's eyes near the horizon); the head top is at a believable height
   against a door or a storey. If not: correct the foot point or the height, not the scale by eye.
4. **Hidden caster.** Geometry that stands in for the body in the render: hidden from the camera, seen by
   every other ray, matt, carrying the cutout's own colours so its bounce light is right.
   - Body: two surfaces, front and back, raised from the alpha silhouette and joined at the rim. The
     depth at each point is the radius of the largest circle that fits inside the outline there, up to
     the maximum below, so a leg is a round leg. The photograph is mapped on in card coordinates. It
     stands in the card's plane through the foot point, facing the camera.
   - Shoes: each planted shoe is cut out of the body and replaced by a volume from its own outline, with
     its sole on the ground and its front face behind the card's plane. A planted sole that sits higher
     in the picture than the contact point is moved back along the camera's line of sight through that
     sole until it meets the ground. Lifted shoes get no volume.
   - Render the ground region around the feet twice, with and without the caster, same seed and
     samples. Size the region to hold the whole shadow, with a margin.
   - Direct sun: only a flat alpha card was tested, turned half-way between facing the sun and facing
     the camera, with the sun up to about 45° in plan from the camera axis. That test covered the cast
     shadow alone; the rounded body and steps 5 to 7 have not been run in sun.

   | Parameter | Value |
   |---|---|
   | body depth each side of the card | at most 0.13 m |
   | planted shoe | sole within 3 cm of the outline's lowest row |
   | shoe volume depth | 0.10 m, or the outline's width at that height if smaller |

   Check: overlay the projected shoe volumes on the cutout: each lies under its shoe. The with-minus-
   without difference has a dark core touching each planted sole and nothing detached below it. A
   detached dark bar means a shoe volume is in front of the card's plane or above the ground: move it.
5. **Tone probe.** A person-sized upright matt capsule at the foot point, rendered once per grey with the
   final settings. For each grey, take the mean of the capsule's interior pixels (not its rim, not the
   background) from the saved render, per channel, and decode it to linear. Fit a monotone curve through
   the four points from reflectance to linear display value; above the top grey it keeps its last slope.
   Decode the photograph to linear, read its values as reflectance, and send them through the curve.
   Light level, fog, exposure and view transform are all inside the readings, so nothing is matched by
   eye and no separate fog blend is needed. Limit: a photograph that is not normally exposed breaks the
   "values as reflectance" reading; that case is untested.

   | Parameter | Value |
   |---|---|
   | probe reflectances | 0, 0.04, 0.18, 0.75 |
   | probe surface | matt, no sheen (a sheen lifts the dark readings) |

   Check: the capsule's reading for 0.18 is within a few levels of any mid-grey rendered surface beside
   it; the person's darkest tones sit at the reading for 0 to 0.04, and a white garment near the curve's
   value for 0.75 to 0.9, below the frame's brightest white. If not: re-read the probe's interior.
6. **Sharpness.** A photograph is sharper than a render at the same distance. Measure the 10 to 90 % width
   of the tonal step across an outline, along its normal, on the pasted person and on a rendered body at
   that spot (tested against a rendered figure; the probe capsule of step 5 is the nearest stand-in). If the person's is narrower, blur by sigma = sqrt(target² − measured²) / 2.563 px; if it is
   already as wide or wider, do not blur. Blur the linear colours multiplied by the coverage, and the
   coverage, with the same sigma, then divide the colours by the blurred coverage: blurring plain
   colours pulls a dark fringe into the edge. Grain: measure it on a plain rendered surface beside the
   person and add it only if the render carries visibly more than the softened person.
   Check: the two widths agree within about 0.3 px, and the edge shows no dark or light fringe at 100 %.
7. **Composite once, in linear light.** Frame = ground plate × (1 − coverage) + person × coverage, on
   decoded values, encoded once.
   - Contact change: the with-render minus the without-render of step 4, in display values.
   - Contact mask: where the smoothed size of that change is above the noise floor, inside the rendered
     region, feathered, and faded to nothing at the region's border. The noise floor is the difference
     of the same region rendered twice with different seeds.
   - Ground plate: the finished render plus strength × change × mask.

   | Parameter | Value |
   |---|---|
   | contact strength | 1, the physical amount. Raise it only where the contact cannot be seen at delivery size, in the smallest step that shows, and declare the factor (RULES REN_01, MAT_02). In fog a near person has needed it; without fog it has not. The amount needed falls with distance: set it per person |
   | cap | the strengthened change never exceeds the largest change the caster itself makes anywhere, so it cannot paint black |

   Check: look at the mask itself: it covers the shadow under the feet and nothing else (no stray paving,
   no joints, no architecture).
8. **Check the frame.**
   - Outside the person's coverage and the contact mask, the saved frame equals the finished render
     exactly (0 pixels). This proves nothing about what is inside the masks.
   - At delivery size: the contact is seen. At 100 % on head, torso and feet: the contact reads as
     shadow, not paint; the outline has no fringe; the person's detail and light are compared with the
     render around it and any mismatch is reported, not passed.
   - First use in a new kind of scene: render a plain grey body with two separate feet on the ground at
     the foot point (the capsule's one broad base cannot stand in for two shoes) and compare darkness
     and ground contact with the pasted person's.
   Record the cutout, its placement, the contact factor and the measured widths in the study notes
   (RULES GOV_01).

## 5. Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Person reads as a pale see-through layer in fog | whites above, or blacks off, what the scene allows at that spot; the fog amount is rarely the fault | tone probe (step 5) |
| Person darker and more contrasty than the photograph | photograph shown on an emissive card and passed through the view transform | lay the pixels in after the render (step 3, step 7) |
| Feet float | flat alpha card as caster (in soft light it can even lighten the ground), or a body that tapers above the ground | shoe volumes that stand on the ground (step 4) |
| A dark bar detached below the sole | shoe volume in front of the card's plane, or filled straight down | step 4 |
| Contact there in numbers, not seen | physical amount too faint for the frame | contact strength, declared (step 7) |
| Contact looks painted | strength too high, or the mask took in stray paving | step 7 |
| Dark fringe around the person | plain colours blurred without the coverage | step 6 |
| Grey box or grey rim around the person | an edited cutout came back without its transparency | step 2: the edit returns the source's alpha |
| Sunlit arm or dark neck still shows in an overcast scene | side light is in the photograph; no edit removes it | another cutout (step 1) |
| Person too crisp at the outline | photograph sharper than the render | step 6 |
| Bright bag or shoes stand out | they are that saturated in the photograph | another cutout (step 1) |
