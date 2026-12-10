"""Put a condensation simulation on a surface in Blender: drop geometry, and one mask image for the shaders.

Method and numbers: references/effects/condensation.md. The simulation is effects.condensation_simulation.
What is modelled at real size and what by aggregate appearance (RULES MAT_02):
  - drops from the simulation's smallest radius up: real geometry, one spherical cap per drop;
  - finer drops (the fog between the caps): aggregate, as roughness of the glass, from the mask image;
  - swept tracks: the simulation removes the drops there; the mask clears the fog by the track's age.

The surface is described by a frame: an empty at its lower left corner, x along the surface, y up, z out
of the wet side. Everything the simulation made is placed in that frame, so no UV map is needed.
"""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

from materials.shared.dielectric import GLASS_IOR, WATER_IOR, dielectric

STREAM_FILM_SHARE = 0.70                          # width of a running stream's water film, as a share of its swept track
SURFACE_REACH_M = 0.02                             # the masks apply within this distance of the surface plane


# --- masks ------------------------------------------------------------------------------------------------

def _stamp_discs(raster, x_px, y_px, radius_px, values, combine):
    """Write values into the raster over discs, grouped by rounded pixel radius."""
    height_px, width_px = raster.shape
    rounded = np.maximum(1, np.rint(radius_px).astype(np.int64))
    for disc_radius in np.unique(rounded):
        chosen = np.flatnonzero(rounded == disc_radius)
        span = np.arange(-disc_radius, disc_radius + 1)
        shift_x, shift_y = np.meshgrid(span, span)
        inside = shift_x ** 2 + shift_y ** 2 <= disc_radius ** 2
        columns = (np.floor(x_px[chosen]).astype(np.int64)[:, None] + shift_x[inside][None, :]).ravel()
        rows = (np.floor(y_px[chosen]).astype(np.int64)[:, None] + shift_y[inside][None, :]).ravel()
        stamped = np.repeat(values[chosen], int(inside.sum()))
        on_raster = (columns >= 0) & (columns < width_px) & (rows >= 0) & (rows < height_px)
        combine.at(raster, (rows[on_raster], columns[on_raster]), stamped[on_raster])


def footprint_axes(result, head_elongation=0.45):
    """Long and short half-axes of every footprint (same area as its circle) and the long axis angle.
    The head of a running stream is drawn out along the fall line."""
    head = result.kind == 2
    elongation = np.where(head, head_elongation, result.elongation)
    angle = np.where(head, math.pi / 2.0, result.long_axis_rad)
    aspect = np.sqrt((1.0 + elongation) / (1.0 - elongation))       # long axis / short axis
    return result.radius_m * np.sqrt(aspect), result.radius_m / np.sqrt(aspect), angle


def bake_masks(result, pixel_m, refog_steps, swept_track_film=0.45, stream_gather_m=0.5):
    """Three rasters, row 0 at the bottom: drop cover, fog amount, stream film (each 0..1). The film is whole
    in a running stream and swept_track_film in a track swept a moment ago, fading as the track fogs over;
    it grows in strength and width over the first stream_gather_m, where the stream has gathered little water."""
    params = result.params
    width_px, height_px = int(round(params.width_m / pixel_m)), int(round(params.height_m / pixel_m))
    cover = np.zeros((height_px, width_px), np.float32)
    radius_px = result.radius_m / pixel_m
    small = radius_px < 0.75
    # a drop smaller than a pixel covers a share of it
    np.add.at(cover, (np.clip((result.y_m[small] / pixel_m).astype(np.int64), 0, height_px - 1),
                      np.clip((result.x_m[small] / pixel_m).astype(np.int64), 0, width_px - 1)),
              (math.pi * radius_px[small] ** 2).astype(np.float32))
    large = ~small
    # an elongated footprint is stamped as three discs along its long axis
    long_m, short_m, angle = footprint_axes(result)
    full = np.ones(int(large.sum()), np.float32)
    for along_axis in (-1.0, 0.0, 1.0):
        shift_m = along_axis * (long_m - short_m)[large]
        _stamp_discs(cover, (result.x_m[large] + shift_m * np.cos(angle[large])) / pixel_m,
                     (result.y_m[large] + shift_m * np.sin(angle[large])) / pixel_m, short_m[large] / pixel_m, full, np.maximum)
    np.clip(cover, 0.0, 1.0, out=cover)

    last_step = int(result.history[-1][0])
    fog = np.ones((height_px, width_px), np.float32)
    age_share = np.clip((last_step - result.track_step) / float(refog_steps), 0.0, 1.0).astype(np.float32)
    _stamp_discs(fog, result.track_x_m / pixel_m, result.track_y_m / pixel_m, result.track_half_width_m / pixel_m, age_share, np.minimum)
    stream = np.zeros((height_px, width_px), np.float32)
    if result.track_id.size:
        start_y_m = np.full(int(result.track_id.max()) + 1, -np.inf)
        np.maximum.at(start_y_m, result.track_id, result.track_y_m)
        gathered = np.clip((start_y_m[result.track_id] - result.track_y_m) / stream_gather_m, 0.0, 1.0)
        freshness = np.where(result.track_running, 1.0, swept_track_film * (1.0 - age_share))
        film_half_width_m = STREAM_FILM_SHARE * result.track_half_width_m * (0.35 + 0.65 * gathered)
        _stamp_discs(stream, result.track_x_m / pixel_m, result.track_y_m / pixel_m, film_half_width_m / pixel_m,
                     (gathered * freshness).astype(np.float32), np.maximum)
    return cover, fog, stream


def mask_image(name, cover, fog, stream):
    """Pack the rasters into a Blender image: R drop cover, G fog amount, B running stream."""
    height_px, width_px = cover.shape
    image = bpy.data.images.get(name)
    if image is not None:
        bpy.data.images.remove(image)
    image = bpy.data.images.new(name, width_px, height_px, alpha=False, float_buffer=False, is_data=True)
    pixels = np.ones((height_px, width_px, 4), np.float32)
    pixels[..., 0], pixels[..., 1], pixels[..., 2] = cover, fog, stream
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    return image


def remove_objects_with_data(objects):
    """Remove objects from an earlier build, with their mesh or light when nothing else uses it, so a rebuild
    keeps the same names."""
    for scene_object in list(objects):
        data = scene_object.data
        bpy.data.objects.remove(scene_object)
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Light):
                bpy.data.lights.remove(data)


# --- frame and geometry -----------------------------------------------------------------------------------

def surface_frame(name, corner, along, up):
    """Empty at the surface's lower left corner: x along the surface, y up, z out of the wet side."""
    along, up = Vector(along).normalized(), Vector(up).normalized()
    out = along.cross(up)
    frame = bpy.data.objects.get(name) or bpy.data.objects.new(name, None)
    if frame.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(frame)
    frame.matrix_world = Matrix((
        (along.x, up.x, out.x, corner[0]), (along.y, up.y, out.y, corner[1]), (along.z, up.z, out.z, corner[2]), (0.0, 0.0, 0.0, 1.0)))
    frame.empty_display_size = 0.05
    return frame


def cap_mesh(name, contact_angle_deg, outline_seed=None, outline_unevenness=0.22, segments=28, rings=7):
    """Spherical cap with contact radius 1 on the z = 0 plane, open underneath. With outline_seed the contact
    line is uneven (a pinned, merged drop): a few random waves round the outline."""
    waves = []
    if outline_seed is not None:
        random = np.random.default_rng(outline_seed)
        waves = [(order, outline_unevenness / order * random.uniform(0.5, 1.0), random.uniform(0.0, 2.0 * math.pi)) for order in (2, 3, 4, 5)]
    angle = math.radians(contact_angle_deg)
    sphere_radius = 1.0 / math.sin(angle)
    centre_z = -sphere_radius * math.cos(angle)
    vertices = [(0.0, 0.0, centre_z + sphere_radius)]
    for ring in range(1, rings + 1):
        polar = angle * ring / rings
        for segment in range(segments):
            turn = 2.0 * math.pi * segment / segments
            reach = sphere_radius * math.sin(polar) * (1.0 + sum(size * math.cos(order * turn + phase) for order, size, phase in waves))
            vertices.append((reach * math.cos(turn), reach * math.sin(turn), centre_z + sphere_radius * math.cos(polar)))
    faces = [(0, 1 + segment, 1 + (segment + 1) % segments) for segment in range(segments)]
    for ring in range(rings - 1):
        first, second = 1 + ring * segments, 1 + (ring + 1) * segments
        for segment in range(segments):
            following = (segment + 1) % segments
            faces.append((first + segment, second + segment, second + following, first + following))
    mesh = bpy.data.meshes.get(name)
    if mesh is not None:
        bpy.data.meshes.remove(mesh)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    return mesh


def _instancing_tree(name, cap_objects, material):
    """Geometry Nodes: one cap per point. The point's `outline` picks the cap (0 round, 1.. uneven); the cap is
    scaled to the footprint's long and short half-axes and turned to its long axis."""
    tree = bpy.data.node_groups.get(name)
    if tree is not None:
        bpy.data.node_groups.remove(tree)
    tree = bpy.data.node_groups.new(name, "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nodes, links = tree.nodes, tree.links
    group_in, group_out = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")

    def point_value(attribute_name):
        node = nodes.new("GeometryNodeInputNamedAttribute")
        node.data_type = "FLOAT"
        node.inputs["Name"].default_value = attribute_name
        return node.outputs["Attribute"]

    scale = nodes.new("ShaderNodeCombineXYZ")
    links.new(point_value("long_m"), scale.inputs["X"])
    links.new(point_value("short_m"), scale.inputs["Y"])
    links.new(point_value("height_scale_m"), scale.inputs["Z"])
    rotation = nodes.new("ShaderNodeCombineXYZ")
    links.new(point_value("long_axis_rad"), rotation.inputs["Z"])
    outline = point_value("outline")
    join = nodes.new("GeometryNodeJoinGeometry")
    for outline_index, cap_object in enumerate(cap_objects):
        cap = nodes.new("GeometryNodeObjectInfo")
        cap.inputs["Object"].default_value = cap_object
        chosen = nodes.new("ShaderNodeMath")
        chosen.operation = "COMPARE"
        chosen.inputs[1].default_value = float(outline_index)
        chosen.inputs[2].default_value = 0.5
        links.new(outline, chosen.inputs[0])
        instance = nodes.new("GeometryNodeInstanceOnPoints")
        links.new(group_in.outputs[0], instance.inputs["Points"])
        links.new(chosen.outputs[0], instance.inputs["Selection"])
        links.new(cap.outputs["Geometry"], instance.inputs["Instance"])
        links.new(rotation.outputs[0], instance.inputs["Rotation"])
        links.new(scale.outputs[0], instance.inputs["Scale"])
        links.new(instance.outputs[0], join.inputs[0])
    set_material = nodes.new("GeometryNodeSetMaterial")
    set_material.inputs["Material"].default_value = material
    links.new(join.outputs[0], set_material.inputs["Geometry"])
    links.new(set_material.outputs[0], group_out.inputs[0])
    for index, node in enumerate(nodes):
        node.location = (220 * (index % 8), -220 * (index // 8))
    return tree


# footprint elongation from which a drop gets a slightly uneven, then a clearly uneven outline, with the
# outline's unevenness; below the first level a drop has grown round again since its last merge
OUTLINE_LEVELS = ((0.15, 0.09), (0.35, 0.20))
OUTLINES_PER_LEVEL = 3


def build_drops(name, result, frame, seed=0):
    """One cap per simulated drop, as instances on a point mesh parented to the surface frame. The more
    elongated a footprint still is (the fresher its last merge), the more uneven its outline."""
    remove_objects_with_data([scene_object for scene_object in bpy.data.objects
                              if scene_object.name == name or scene_object.name.startswith(name + "-cap")])
    cap_objects = []
    unevenness_of_cap = [None] + [unevenness for _elongation, unevenness in OUTLINE_LEVELS for _copy in range(OUTLINES_PER_LEVEL)]
    for outline_index, unevenness in enumerate(unevenness_of_cap):
        cap_name = "%s-cap-%d" % (name, outline_index)
        cap_object = bpy.data.objects.new(cap_name, cap_mesh(cap_name, result.params.contact_angle_deg,
                                                             outline_seed=outline_index or None, outline_unevenness=unevenness or 0.0))
        bpy.context.scene.collection.objects.link(cap_object)
        cap_object.hide_render = cap_object.hide_viewport = True
        cap_objects.append(cap_object)
    water = dielectric("condensation-water", WATER_IOR)

    count = result.x_m.size
    long_m, short_m, angle = footprint_axes(result)
    outline_level = np.zeros(count, np.int64)                # 0 round, 1 slightly uneven, 2 clearly uneven
    for from_elongation, _unevenness in OUTLINE_LEVELS:
        outline_level += result.elongation >= from_elongation
    outline_level[result.kind == 2] = 0
    which = np.random.default_rng(seed).integers(0, OUTLINES_PER_LEVEL, count)
    outline = np.where(outline_level > 0, 1 + (outline_level - 1) * OUTLINES_PER_LEVEL + which, 0)
    points = bpy.data.meshes.new(name)
    points.vertices.add(count)
    coordinates = np.zeros((count, 3), np.float32)
    coordinates[:, 0], coordinates[:, 1] = result.x_m, result.y_m
    points.vertices.foreach_set("co", coordinates.ravel())
    for attribute_name, values in (("long_m", long_m), ("short_m", short_m), ("height_scale_m", short_m),
                                   ("long_axis_rad", angle), ("outline", outline)):
        points.attributes.new(attribute_name, "FLOAT", "POINT").data.foreach_set("value", np.asarray(values, np.float32))
    drops = bpy.data.objects.new(name, points)
    bpy.context.scene.collection.objects.link(drops)
    drops.parent = frame
    modifier = drops.modifiers.new("condensation drops", "NODES")
    modifier.node_group = _instancing_tree(name + "-instancing", cap_objects, water)
    return drops


# --- shading ----------------------------------------------------------------------------------------------

def _masks_in_frame(nodes, links, image, frame, size_m, x=-1200, y=0):
    """Image lookup in the surface frame. Returns (cover, fog, stream) sockets; outside the surface: 0, 1, 0."""
    coordinates = nodes.new("ShaderNodeTexCoord")
    coordinates.object = frame
    coordinates.location = (x, y)
    to_unit = nodes.new("ShaderNodeVectorMath")
    to_unit.operation = "DIVIDE"
    to_unit.inputs[1].default_value = (size_m[0], size_m[1], 1.0)
    to_unit.location = (x + 200, y)
    links.new(coordinates.outputs["Object"], to_unit.inputs[0])
    lookup = nodes.new("ShaderNodeTexImage")
    lookup.image = image
    lookup.interpolation = "Linear"
    lookup.extension = "CLIP"
    lookup.location = (x + 400, y)
    links.new(to_unit.outputs[0], lookup.inputs["Vector"])
    split = nodes.new("ShaderNodeSeparateColor")
    split.location = (x + 700, y)
    links.new(lookup.outputs["Color"], split.inputs[0])
    # inside = on the image (CLIP gives alpha 0 outside it) and on the surface's own plane, not on a
    # parallel surface behind it; outside, the fog is whole and there are no drops or streams
    depth = nodes.new("ShaderNodeSeparateXYZ")
    depth.location = (x + 200, y - 300)
    links.new(coordinates.outputs["Object"], depth.inputs[0])
    on_plane = nodes.new("ShaderNodeMath")
    on_plane.operation = "COMPARE"
    on_plane.inputs[1].default_value = 0.0
    on_plane.inputs[2].default_value = SURFACE_REACH_M
    on_plane.location = (x + 400, y - 300)
    links.new(depth.outputs["Z"], on_plane.inputs[0])
    inside = nodes.new("ShaderNodeMath")
    inside.operation = "MULTIPLY"
    inside.location = (x + 700, y - 300)
    links.new(lookup.outputs["Alpha"], inside.inputs[0])
    links.new(on_plane.outputs[0], inside.inputs[1])
    masked = []
    for channel, outside_value in (("Red", 0.0), ("Green", 1.0), ("Blue", 0.0)):
        choose = nodes.new("ShaderNodeMix")
        choose.data_type = "FLOAT"
        choose.location = (x + 900, y - 150 * len(masked))
        choose.inputs["A"].default_value = outside_value
        links.new(inside.outputs[0], choose.inputs["Factor"])
        links.new(split.outputs[channel], choose.inputs["B"])
        masked.append(choose.outputs["Result"])
    return tuple(masked)


def fogged_glass(name, image, frame, size_m, fog_roughness=0.38, clear_roughness=0.0, fog=True, drop_interface=True):
    """Pane material: fog between the drops as roughness, cleared in the tracks; under a drop the wet side's
    interface is glass to water, not glass to air."""
    material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.inputs["Base Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    shader.inputs["Transmission Weight"].default_value = 1.0
    shader.inputs["IOR"].default_value = GLASS_IOR
    shader.inputs["Roughness"].default_value = clear_roughness
    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (400, 0)
    links.new(shader.outputs[0], output.inputs["Surface"])
    cover, fog_amount, _ = _masks_in_frame(nodes, links, image, frame, size_m)

    # which face of the pane this is: 1 on the wet face. Cycles flips True Normal towards the ray on a back-facing
    # hit, so the dot product is turned back by (1 - 2 x Backfacing) to test the face's own outward normal
    geometry = nodes.new("ShaderNodeNewGeometry")
    geometry.location = (-1200, -500)
    facing = nodes.new("ShaderNodeVectorMath")
    facing.operation = "DOT_PRODUCT"
    facing.location = (-1000, -500)
    facing.inputs[1].default_value = tuple(frame.matrix_world.to_3x3().col[2])
    links.new(geometry.outputs["True Normal"], facing.inputs[0])
    hit_side = nodes.new("ShaderNodeMath")                 # 1 front-facing, -1 back-facing
    hit_side.operation = "MULTIPLY_ADD"
    hit_side.inputs[1].default_value = -2.0
    hit_side.inputs[2].default_value = 1.0
    hit_side.location = (-1000, -700)
    links.new(geometry.outputs["Backfacing"], hit_side.inputs[0])
    outward = nodes.new("ShaderNodeMath")
    outward.operation = "MULTIPLY"
    outward.location = (-900, -600)
    links.new(facing.outputs["Value"], outward.inputs[0])
    links.new(hit_side.outputs[0], outward.inputs[1])
    wet_side = nodes.new("ShaderNodeMath")
    wet_side.operation = "GREATER_THAN"
    wet_side.inputs[1].default_value = 0.5
    wet_side.location = (-800, -500)
    links.new(outward.outputs[0], wet_side.inputs[0])

    if fog:
        bare = nodes.new("ShaderNodeMath")                 # fog only between the drops, on the wet side
        bare.operation = "SUBTRACT"
        bare.inputs[0].default_value = 1.0
        bare.location = (-600, -150)
        links.new(cover, bare.inputs[1])
        fog_here = nodes.new("ShaderNodeMath")
        fog_here.operation = "MULTIPLY"
        fog_here.location = (-400, -150)
        links.new(bare.outputs[0], fog_here.inputs[0])
        links.new(fog_amount, fog_here.inputs[1])
        on_wet_side = nodes.new("ShaderNodeMath")
        on_wet_side.operation = "MULTIPLY"
        on_wet_side.location = (-200, -150)
        links.new(fog_here.outputs[0], on_wet_side.inputs[0])
        links.new(wet_side.outputs[0], on_wet_side.inputs[1])
        roughness = nodes.new("ShaderNodeMix")
        roughness.data_type = "FLOAT"
        roughness.location = (-200, -350)
        roughness.inputs["A"].default_value = clear_roughness
        roughness.inputs["B"].default_value = fog_roughness
        links.new(on_wet_side.outputs[0], roughness.inputs["Factor"])
        links.new(roughness.outputs["Result"], shader.inputs["Roughness"])
    if drop_interface:
        under_drop = nodes.new("ShaderNodeMath")
        under_drop.operation = "MULTIPLY"
        under_drop.location = (-400, -600)
        links.new(cover, under_drop.inputs[0])
        links.new(wet_side.outputs[0], under_drop.inputs[1])
        interface = nodes.new("ShaderNodeMix")
        interface.data_type = "FLOAT"
        interface.location = (-200, -600)
        interface.inputs["A"].default_value = GLASS_IOR
        interface.inputs["B"].default_value = GLASS_IOR / WATER_IOR
        links.new(under_drop.outputs[0], interface.inputs["Factor"])
        links.new(interface.outputs["Result"], shader.inputs["IOR"])
    return material


def wall_wet_mask(graph, surface_masks, damp_under_drops=0.9):
    """Film and damp sockets (0..1) for wet_look: a water film where the mask's stream channel says so, and a damp
    (darker) wall under every drop, which is what makes the drops read on a matt wall.
    graph is the wall material's NodeGraph; surface_masks is a list of (image, frame, size_m), one per wall surface."""
    nodes, links = graph.tree.nodes, graph.tree.links

    def larger_of(first, second, location):
        if first is None:
            return second
        both = nodes.new("ShaderNodeMath")
        both.operation = "MAXIMUM"
        both.location = location
        links.new(first, both.inputs[0])
        links.new(second, both.inputs[1])
        return both.outputs[0]

    film = damp = None
    for index, (image, frame, size_m) in enumerate(surface_masks):
        cover, _, stream = _masks_in_frame(nodes, links, image, frame, size_m, x=-1200, y=1400 + 700 * index)
        damp_here = nodes.new("ShaderNodeMath")
        damp_here.operation = "MULTIPLY"
        damp_here.inputs[1].default_value = damp_under_drops
        damp_here.location = (200, 1200 + 700 * index)
        links.new(cover, damp_here.inputs[0])
        film = larger_of(film, stream, (400, 1400 + 700 * index))
        damp = larger_of(damp, damp_here.outputs[0], (400, 1200 + 700 * index))
    return film, damp


def wet_look(graph, shader, colour, roughness, film, damp, wet_gamma=1.4, film_roughness=0.12, coat_roughness=0.03, damp_roughness_gain=0.8):
    """Apply the two wet masks to a Principled shader's inputs and return the new (colour, roughness) sockets.
    film: water standing on the surface (darker, smooth, water coat). damp: soaked surface (darker, hardly
    smoother, no coat). Values from references/effects/wet-surfaces.md 4.1."""
    if "wet look" not in graph.frames:
        graph.frame("wet look")
    darker = graph.node("ShaderNodeGamma", (900, 600), "wet look", label="wet = dry ^ gamma", Gamma=wet_gamma)
    graph.link(colour, darker.inputs["Color"])
    colour = graph.mix(colour, darker.outputs["Color"], graph.math("MAXIMUM", film, damp, (900, 300), "wet look"), (1100, 400), "wet look", label="wet colour")
    damp_roughness = graph.math("MULTIPLY", roughness, graph.math("SUBTRACT", 1.0, graph.math("MULTIPLY", damp, 1.0 - damp_roughness_gain, (700, -100), "wet look"), (900, -100), "wet look"), (1000, 0), "wet look")
    roughness = graph.mix(damp_roughness, film_roughness, film, (1200, 0), "wet look", data_type="FLOAT", label="film roughness")
    shader.inputs["Coat IOR"].default_value = WATER_IOR
    shader.inputs["Coat Roughness"].default_value = coat_roughness
    graph.link_or_set(shader.inputs["Coat Weight"], film)
    return colour, roughness


# --- lights ----------------------------------------------------------------------------------------------

def drop_highlights(drop_objects, lights, name="condensation-highlight"):
    """Disc lights that reach only the drops and are hidden from the camera; returns the lights.

    lights maps a name to (position, aim point, disc diameter m, power W), placed by the caller for its room:
    a small disc gives a small, sharp glint; one above and ahead of the camera puts a glint on each drop, one
    beyond the surface towards the camera rims them. materials.water.water_highlights does the same for falling
    water in the open and places its large lights from the camera; inside a room those positions land behind
    walls, so here the caller places them.
    """
    remove_objects_with_data([scene_object for scene_object in bpy.data.objects if scene_object.name.startswith(name + "-")])
    stale_receivers = bpy.data.collections.get(name + "-receivers")
    if stale_receivers is not None:
        bpy.data.collections.remove(stale_receivers)
    receivers = bpy.data.collections.new(name + "-receivers")
    for drops in drop_objects:
        receivers.objects.link(drops)
    built = []
    for side, (position, aim, diameter_m, power_w) in lights.items():
        data = bpy.data.lights.new("%s-%s" % (name, side), "AREA")
        data.shape, data.size, data.energy = "DISK", diameter_m, power_w
        light = bpy.data.objects.new("%s-%s" % (name, side), data)
        bpy.context.scene.collection.objects.link(light)
        light.location = position
        light.rotation_euler = (Vector(aim) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
        light.visible_camera = False
        light.light_linking.receiver_collection = receivers
        built.append(light)
    return built
