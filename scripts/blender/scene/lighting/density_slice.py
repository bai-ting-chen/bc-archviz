"""Save a flat slice of a volume's density grid as a grey image, to look at the grid without rendering it.

See references/scene/lighting/vapor.md. Run inside Blender after the volume object exists:
    density_slice.save(path, vapor, corner_m=(0, 0, 0.75), across_m=(6, 0, 0), up_m=(0, 3, 0))
"""
import bpy
import numpy as np

DENSITY_ATTRIBUTE = "slice_density"


def _sampler_group(vapor):
    """Geometry Nodes group that stores the vapor's grid density at every vertex of the slice mesh."""
    group = bpy.data.node_groups.new("density-slice", "GeometryNodeTree")
    group.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    group.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nodes, links = group.nodes, group.links
    group_input, group_output = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")
    source = nodes.new("GeometryNodeObjectInfo")
    source.inputs["Object"].default_value = vapor
    source.transform_space = "RELATIVE"
    grid = nodes.new("GeometryNodeGetNamedGrid")
    grid.data_type = "FLOAT"
    grid.inputs["Name"].default_value = "density"
    links.new(source.outputs["Geometry"], grid.inputs["Volume"])
    sample = nodes.new("GeometryNodeSampleGrid")
    sample.data_type = "FLOAT"
    links.new(grid.outputs["Grid"], sample.inputs["Grid"])
    links.new(nodes.new("GeometryNodeInputPosition").outputs[0], sample.inputs["Position"])
    store = nodes.new("GeometryNodeStoreNamedAttribute")
    store.data_type, store.domain = "FLOAT", "POINT"
    store.inputs["Name"].default_value = DENSITY_ATTRIBUTE
    links.new(group_input.outputs[0], store.inputs["Geometry"])
    links.new(sample.outputs["Value"], next(s for s in store.inputs if s.name == "Value" and s.enabled))
    links.new(store.outputs["Geometry"], group_output.inputs[0])
    return group


def sample(vapor, corner_m, across_m, up_m, step_m=0.005):
    """Density on the rectangle corner + across + up, sampled every step_m; returns a rows x columns array."""
    corner, across, up = (np.array(v, dtype=float) for v in (corner_m, across_m, up_m))
    columns = int(round(np.linalg.norm(across) / step_m)) + 1
    rows = int(round(np.linalg.norm(up) / step_m)) + 1
    shares_across, shares_up = np.meshgrid(np.linspace(0, 1, columns), np.linspace(0, 1, rows))
    points = corner + shares_across[..., None] * across + shares_up[..., None] * up
    mesh = bpy.data.meshes.new("density-slice")
    mesh.from_pydata(points.reshape(-1, 3).tolist(), [], [])
    slice_object = bpy.data.objects.new("density-slice", mesh)
    bpy.context.scene.collection.objects.link(slice_object)
    group = _sampler_group(vapor)
    slice_object.modifiers.new("sample", "NODES").node_group = group

    evaluated = slice_object.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    values = np.zeros(rows * columns, dtype=np.float32)
    evaluated.attributes[DENSITY_ATTRIBUTE].data.foreach_get("value", values)
    values = values.reshape(rows, columns)
    bpy.data.objects.remove(slice_object)
    bpy.data.meshes.remove(mesh)
    bpy.data.node_groups.remove(group)
    return values


def save(path, vapor, corner_m, across_m, up_m, step_m=0.005, white_density=0.3):
    """Write the slice as a grey PNG (white at white_density) to path; returns value statistics."""
    values = sample(vapor, corner_m, across_m, up_m, step_m)
    rows, columns = values.shape
    grey = np.clip(values / white_density, 0.0, 1.0)
    pixels = np.repeat(grey[..., None], 4, axis=2)
    pixels[..., 3] = 1.0
    image = bpy.data.images.new("density-slice", columns, rows)
    image.pixels.foreach_set(pixels.astype(np.float32).ravel())
    image.filepath_raw = path
    image.file_format = "PNG"
    image.save()
    bpy.data.images.remove(image)
    return {"size": [columns, rows], "min": float(values.min()), "max": float(values.max()), "mean": float(values.mean())}
