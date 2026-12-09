
import os as _os, sys as _sys
_sys.path.append(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import controls_import_paths  # noqa: E402,F401 -- every controls topic folder on sys.path
# Rerun after a Blender upgrade: blender -b --factory-startup --python-exit-code 1 --python scripts/controls/lighting/vapor_field_check.py
# Control for scene.lighting.vapor_field and vapor_grid, without rendering: the density grid is sampled
# on slices (scene.lighting.density_slice) with the flow off and on.
#  1. The flow must change the grid. Grid Advect does nothing, without a warning, when the voxels are
#     not exact cubes, so an unchanged grid means the box is no longer snapped to whole voxels.
#  2. Vapor carried into empty air must arrive as a smooth patch, not on the faces of the grid's
#     8-voxel storage blocks: on a slice above the layer, wet voxels on block faces must not
#     outnumber the others. Without Grid Voxelize before the flow nearly all of them sit on faces.
#  3. Clumps laid over the flowed field must raise the density.
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "blender"))
import scene.lighting.density_slice as density_slice  # noqa: E402
import scene.lighting.vapor_field as vapor_field  # noqa: E402

VOXEL_M = 0.04
BOX_MIN_M, BOX_MAX_M = (0.0, 0.0, 0.0), (3.2, 3.2, 1.28)
BLOCK_VOXELS = 8                       # a grid stores its voxels in blocks of 8 x 8 x 8


def slice_values(flow_steps, height_m, clump_density=0.0):
    """Density on a horizontal slice of a fresh vapor field, sampled at the voxel centres."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    params = vapor_field.FieldParams(BOX_MIN_M, BOX_MAX_M, voxel_size_m=VOXEL_M, flow_steps=flow_steps, face_margin_m=0.3,
                                     clump_density=clump_density, empty_threshold=(0.0, 0.01))
    vapor = vapor_field.build(params)
    extent = BOX_MAX_M[0] - BOX_MIN_M[0]
    return density_slice.sample(vapor, (BOX_MIN_M[0], BOX_MIN_M[1], height_m), (extent, 0, 0), (0, extent, 0), step_m=VOXEL_M)


problems = []
layer_still = slice_values(0, 0.20)
layer_flowed = slice_values(16, 0.20)
change = float(np.abs(layer_flowed - layer_still).mean())
print("mean density at 0.20 m: still %.4f, flowed %.4f, mean change %.4f" % (layer_still.mean(), layer_flowed.mean(), change))
if change < 0.005:
    problems.append("the flow did not change the grid: are the voxels exact cubes?")

above = slice_values(16, 0.80)
wet = above > 0.01
rows, columns = np.indices(above.shape)
on_block_face = (rows % BLOCK_VOXELS == 0) | (columns % BLOCK_VOXELS == 0)
face_share_of_slice = on_block_face.mean()
face_share_of_wet = (wet & on_block_face).sum() / max(wet.sum(), 1)
print("at 0.80 m: %d wet samples, %.2f of them on block faces (%.2f of the slice is)" % (wet.sum(), face_share_of_wet, face_share_of_slice))
if wet.sum() < 10:
    problems.append("no vapor was carried up to 0.80 m, so the block-face check has nothing to judge")
elif face_share_of_wet > 2.0 * face_share_of_slice:
    problems.append("carried vapor sits on the faces of the grid's storage blocks: is the grid voxelized before the flow?")

clumped = slice_values(16, 0.20, clump_density=2.2)
print("with clumps: highest density at 0.20 m %.2f (without %.2f)" % (clumped.max(), layer_flowed.max()))
if clumped.max() < 1.2 * max(layer_flowed.max(), 1e-6):
    problems.append("clumps laid over the flowed field did not raise the density")

if problems:
    raise SystemExit("vapor_field_check FAILED: " + "; ".join(problems))
print("vapor_field_check passed")
