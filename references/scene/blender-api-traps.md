# Blender API traps

## Nodes
- Principled BSDF has 34 inputs; Glass BSDF has 10. Resolve sockets by name, not a saved index.
- GN modifier inputs: `mod["Socket_N"]` fails; values live at `mod.properties.inputs.<id>.value`
  (empty `.name`; resolve via `node_group.interface.items_tree`) → `materials.shared.node_graph.set_modifier_input`. Group defaults
  are copied only at modifier creation. New code re-hits this with `mod[ident] = v`.
- Edge Angle (signed): convex arrises read **positive** on outward-normal Rhino meshes.
- ShaderNodeMix: hidden per-type sockets share names `A/B/Result` → `materials.shared.node_graph.active_socket`.
- Noise Texture output: "Factor" in GN; index 0 is safest.
- Capture Attribute: socket index 1 is Selection — link by name.
- Object/Collection Info geometry keeps source materials → Set Material.
- Bump invert is a property (`bump.invert`), not a socket.
- `ShaderNodeSeparateRGB` / `CombineRGB` no longer exist (`Node type … undefined`): use
  Separate/Combine Color — or Separate XYZ when the material must also convert to LuxCore.
- `Material.use_nodes` / `World.use_nodes` log a DeprecationWarning (removal planned for 6.0);
  new materials and worlds already have nodes enabled.
- Noise Texture values cluster at 0.5 (sd ≈ 0.1): threshold near 0.5.
- No per-axis Extend: keep once-spanning UVs inside 0..1 with REPEAT.
- Image Texture › Box picks its face from the object-space normal: feed it Object coordinates, not world
  Position, or a rotated object projects onto a constant axis (streaks).

- Noise Texture `W` input exists only with `noise_dimensions = "4D"` (KeyError otherwise) - set
  the dimensions first.
- Random Value (GN) has one output named "Value" (`outputs[1]` is out of range).
- Volume Scatter `phase = "MIE"` adds the `Diameter` input (um); set the phase first.
- Vector Rotate `rotation_type` for an arbitrary axis is `"AXIS_ANGLE"` (not `"AXIS"`).
- Principled `subsurface_method = "BURLEY"` works on open sheets (water surfaces); Random Walk
  needs closed meshes.
- Node-group menu inputs (e.g. *Scatter on Surface* "Instance Type") take the item name as a
  string: `node.inputs["Instance Type"].default_value = "Collection"`.

## Volume grids (Geometry Nodes)
- **Grid Advect does nothing, without a warning, unless the voxels are exact cubes.** Volume Cube spaces its
  samples (resolution − 1) apart: make each side a whole number of voxels and set resolution = count + 1.
  Proved with a constant velocity: a sphere moves 0.5 m on cubic voxels and 0 m with one extra sample on one axis.
- **Grid Voxelize before Grid Advect.** A uniform region is stored as one value per 8-voxel block, and the flow
  writes into such a block only along its faces: thin vapor lands on a lattice of bars and boxes 8 voxels apart.
- A voxel at the background value may be inactive and cannot receive anything carried into it: keep a tiny
  value everywhere (1e-4).
- Grid Curl and Grid Advect work in world units (metres, seconds).
- Field to Grid items: `node.grid_items.new("VECTOR", "Name")`; the socket then carries that name.
- A grid has no values to read from Python: sample it onto mesh vertices with Sample Grid and read the
  attribute (`scene.lighting.density_slice`).

## Mesh / scene
- Subdivision adaptive (5.x): the properties live on the **Subdivision Surface modifier** —
  `mod.use_adaptive_subdivision`, `mod.adaptive_space='PIXEL'`, `mod.adaptive_pixel_size`. The old
  `obj.cycles.use_adaptive_subdivision` no longer exists and raises AttributeError.
  It works only while that modifier is **last** in the stack; anywhere else it is evaluated as plain
  subdivision at render levels before the modifiers after it.
- `matrix_world` is stale right after a script sets `location`/`rotation_euler`: call
  `view_layer.update()` before reading it (`straighten_verticals` read a camera as pointing straight
  down: yaw −90°, lens shift −2·10¹⁶, black frame).
- After `bmesh.ops.delete`: `bm.faces.ensure_lookup_table()` before indexing.
- MCP context has no `bpy.context.object` after add-primitive operators → bmesh + `objects.new`.
- Editor operators need `bpy.context.temp_override(window=, area=, region=)`;
  `render.render('INVOKE_DEFAULT')` from MCP needs `temp_override(window=…)`.

## Camera
- `shift_x/shift_y` with `sensor_fit = HORIZONTAL` are fractions of the frame width (also on
  portrait frames); +shift_x moves the frame right. Probe with `world_to_camera_view`.
- `archviz.physical_camera()` resets lens/sensor fit — re-apply the solved shifts after it.

## MCP
- `execute_blender_code`: `result` must be a dict, not a string.
- A second Blender started with `--factory-startup` while another Blender is open moves the extensions' Python
  wheels aside (`extensions/.local/.../site-packages` ends up holding only `.~stale~` folders). Start Blender
  normally once afterwards and check an extension import (`import rhino3dm`) before relying on it.
- `bpy.ops.wm.read_factory_settings()` in a normally started background Blender disables the extensions and deletes
  their wheels the same way, with the same repair. To start empty, delete the objects instead.
- Blender's Python has numpy but not scipy: do sparse solves and graph work with the host Python, or in numpy.
- Shader Attribute node on a missing attribute returns 0 (not an error) — gate masks that
  treat 0 as meaningful.

## Render / images
- `cycles.volume_bounces` defaults to **0**: Volume Scatter then only removes light (murky,
  dark water/haze). 2-4 for absorbing water and light haze; ~8 for dense forward-peaked Mie fog,
  which needs multiple scattering (`atmosphere.volume_render_settings`).
- Ray visibility (`visible_diffuse / visible_transmission …`) follows the type of the LAST bounce.
- Changing `light.type` (POINT → SPOT) keeps the datablock but the Python handle keeps the old
  subclass (`'PointLight' object has no attribute 'spot_size'`): re-fetch `bpy.data.lights[name]`.
- Lights created from Python default to `visible_camera = False`: a "visible bulb" point light
  renders nothing until you set it.
- Area lights emit along local −Z; with rotation (θ, 0, 0) the beam goes along (0, sin θ, −cos θ).
- Solidify on a sphere (thin glass shell): `offset` −1 keeps the outer surface where it was,
  so the shell grows inward and the silhouette does not change.
- `view_settings.white_balance_temperature`: lower = cooler. `white_balance_tint` is neutral at
  its default 10 (daylight), not at 0.
- A **generated float image** (`images.new(..., float_buffer=True)`): set
  `colorspace_settings.name` **before** writing pixels — changing it afterwards regenerates the
  buffer and wipes it to zeros. A generated image is not saved with the .blend: save it as a float
  EXR (or pack it) and read min/max back after a reload.
- **Velocity motion blur:** Cycles reads a mesh's `velocity` POINT FLOAT_VECTOR attribute in
  **m/s** (with the object's deformation motion blur on); `motion_blur_shutter` is in frames, so the
  streak = speed × shutter / fps. Verified with a known speed and shutter.
- Principled BSDF **Thin Wall** = a transparent sheet with reflection and straight transmission:
  use it for open shells (crowns, bubbles, thin overlays); a solid water material on an open shell
  traps light and glows white.
- `Image.save()` on float images applies view transform + exposure → for data EXRs use
  `img.save_render(path)` with OPEN_EXR 32-bit.
- Pixel analysis: `img.pixels.foreach_get(np_array)` is linear for **float** images only; 8-bit
  sRGB textures come back sRGB-encoded — read with `map_measurements.image_rgb` and decode with
  `map_measurements.srgb_to_linear` (`materials.shared.map_measurements`) before measuring an
  albedo (encoded means read about twice the linear value on mid-grey maps).
- **An emission mixed into a surface makes a lamp of every triangle.** Cycles then samples a finely cut mesh as millions of
  lamps and needs many times as long, even where the emission's share is 0. For haze, glow or a debug tint set
  `material.cycles.emission_sampling = "NONE"` (`scene.environment.horizon.haze` does).
- Object coverage (Cryptomatte): set `view_layer.use_pass_cryptomatte_object`, render a multilayer EXR and match each layer's
  id channel, read as `uint32`, with the hash in the EXR's `cryptomatte/…/manifest`; the names there are object names
  (`materials.vegetation.tree.edit.bark_mask`).
- A camera moved by a script keeps its old `matrix_world` until `view_layer.update()`: anything that asks it where it looks
  (a frustum scatter) is laid out for the old direction.
- `libraries.write` stores image paths as they are; give `path_remap="RELATIVE_ALL"`, or the file loses its pictures when the
  project moves.
- Compositor in 5.x is a node group: `bpy.data.node_groups.new(name, "CompositorNodeTree")`,
  an output socket via `tree.interface.new_socket("Image", in_out="OUTPUT",
  socket_type="NodeSocketColor")`, a `NodeGroupOutput` node, then `scene.compositing_node_group
  = tree` and `scene.render.use_compositing = True` (`scene.node_tree` is gone).
- The `scene.compositing_node_group` property used by `final_images.py` still assigns and renders
  a group, but logs a DeprecationWarning (removal planned for 6.0).
- `render.render("INVOKE_DEFAULT")` from a startup-script timer renders but may open no render
  window: switch the largest area to `IMAGE_EDITOR` showing `Render Result` to watch it.
- Headless runs load user prefs unless `--factory-startup` (which disables add-ons, CPU device —
  `archviz.render_setup` turns OptiX on when no compute device is set; a control that builds its
  own scene must call `archviz.use_gpu()` (`controls/photometric_scene.black_scene` does), or it silently
  renders on the CPU at ~10x the time —
  and gives new worlds a grey 0.05 background (+π·0.05 W/m² on every surface) — set the
  Background Strength to 0 for a black test world).

- A multilayer EXR loaded as an image reports `size == (0, 0)` until its pixels load: read the
  size with OpenImageIO (a compositor render sized from it came out 4x4).
- Cycles only: `Render Result` cannot be saved while a render runs ("could not be saved") - no
  mid-render snapshots from Python. LuxCore allows them (luxcore.md › Final in the open UI).
- `bpy.ops.render.view_cancel()` (viewer stop) fires render_complete - yet the denoiser had not
  run; see [render-settings.md](../renderer/render-settings.md) > Final in the open UI.

## Windows shell
- Pass Blender output paths with forward slashes from bash.
- Edit skill/script files as UTF-8; several skill files use CRLF (use the Edit tool, or
  `newline=''` when scripting).

## Output and UI scripts
- **Multilayer EXR is a media type now:** `image_settings.media_type = "MULTI_LAYER_IMAGE"`
  first, then `file_format = "OPEN_EXR_MULTILAYER"` (setting the format alone raises "enum not
  found"); set `media_type = "IMAGE"` back before saving PNGs. `Render Result.save_render()`
  then writes every pass (e.g. Combined + DENOISED) into one file. Read layers back with the
  bundled `OpenImageIO` (`seek_subimage` per layer); `scripts/blender/renderer/finals/from_passes.py`.
  The file is **multi-part**: every pass is its own part, so a reader that opens only the first
  part sees Combined alone and concludes the AOVs are missing. Loop `seek_subimage(i, 0)` and take
  the part name from `spec.getattribute("name")`. OpenImageIO ships with Blender: no pip install.
- **File Output:** inputs are `file_output_items.new(socket_type, name)` (FLOAT, RGBA …), the
  format is `node.format.media_type` then `file_format`; it writes only when the scene compositor
  (`scene.compositing_node_group`) runs.
- **Blender's render cancel skips the compositor** (Esc, status-bar ✕): `render_cancel` fires,
  `render_complete` does not, and the composited Render Result is the uncomposited image.
- **After a `--python` startup script with UI loads a file** (`open_mainfile`, `read_homefile`), its
  operators see no active object, even after `view_layer.objects.active = ob` (`mode_set.poll()`
  fails: "Context missing active object"). `-b` does not do this, nor does a script that loads no
  file. Wrap them: `bpy.context.temp_override(window=w, screen=w.screen, object=ob, active_object=ob,
  selected_objects=[ob], edit_object=ob)` (`renderer.luxcore.dust_uv._ctx`). Test UI-run code in the UI
  once — a headless pass proves nothing about it.
- An object with **no material slots bakes nothing** ("No active image found"): give it a
  temporary slot for the bake material.

- `archviz.render_setup` sets `view_settings.exposure` (default 0) — call it before `archviz.physical_camera`, which writes the camera's exposure there; the other order renders white.
