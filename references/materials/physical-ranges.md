# Physical Ranges

## Physical ranges and conventions
These transfer to any scene and any renderer — they are measurements of the world, not settings.

- Non-metal albedo ~ 0.03-0.85 linear: charcoal 0.02, asphalt 0.04, brick 0.26, concrete 0.51,
  paper 0.79, marble 0.83. Keep <= 0.8 to limit bounce noise.
- Real IOR: stone/concrete 1.5, water 1.333, glass 1.52. `Specular IOR Level` 0.5 = neutral.
  Specular Tint white on dielectrics; on metals it is the F82 edge tint.
- Polished steel base ~ (0.67, 0.64, 0.60) with edge tint ~0.8 — a property of the metal, not of
  a scene. For other metals, measured n,k go into Metallic BSDF *Physical Conductor*.
- Colour maps sRGB, data maps Non-Color. ARM: R = AO, G rough, B metal.
- Image maps on real-metre UVs (`box_uv`, Poly Haven `dimensions_mm`). Tangent-space normal maps
  need a UV map; shader-box-projected maps get Bump from height instead (`materials.shared.pbr.pbr_material`).
- Bump: Distance = the real height of the relief in metres, Strength 1. Relief chain:
  Normal Map -> Bump -> (Bevel node). The Bevel node costs ~20 % and is invalid on MNEE
  casters/receivers → use the Bevel *modifier* there.


- Rough mineral surfaces (plaster, concrete, brick, fabric): Principled **Diffuse Roughness**
  (Oren-Nayar, 4.3+) — to try.


## MAT_01 procedure

Real-world UVs; physically plausible albedo/IOR (materials/index.md) — wrong scale or albedo reads as "CG" faster
than any lighting error. List the maps in the package, then wire each one:

| Map | Use |
|---|---|
| Base colour, roughness, metallic, normal, opacity | their own sockets |
| Displacement or height | real displacement where the relief shows in the shot (MAT_02), else bump |
| Occlusion | `min(1, map / its median)`, multiplied into the base colour |
| Cavity | the same, squared, because these maps are pale |
| Translucency, transmission | the light through a leaf, petal or thin cloth; a grey map gives only the pattern, the colour comes from the leaf |
| Fuzz | sheen weight |
| Gloss | only when there is no roughness map, as `1 - gloss` |
| Bump | only when there is neither normal nor height |
| Specular | only when it varies; one flat grey says nothing |

Occlusion and cavity are divided by their median because used raw they darken the whole surface and move its albedo off
its measured value; this way only the hollows darken. They add the small hollows that the mesh does not have, so weaken
them where real displacement already casts those shadows.
