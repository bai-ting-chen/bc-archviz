"""Bake a condensation result into rasters for the shaders: drop cover, fog and stream, the veil, the light spots.

Numpy only (host python or Blender's). Rows run from the bottom of the surface up, columns along it, in the
surface's own coordinates (effects.condensation_simulation). Method and numbers: references/effects/condensation.md.
"""
import math

import numpy as np

STREAM_FILM_SHARE = 0.70                          # width of a running stream's water film, as a share of its swept track


def _raster_shape(params, pixel_m):
    """Rows and columns of a raster over the whole surface."""
    return int(round(params.height_m / pixel_m)), int(round(params.width_m / pixel_m))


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


def bake_masks(result, pixel_m, refog_steps, wet_tail_m=0.3, wet_tail_cover=0.55, seed=0):
    """Three rasters, row 0 at the bottom: drop cover, fog amount, stream film (each 0..1). A swept track is a
    trace, not a stream: the drop that made it has gone, and the track is bare (fog channel). Only a stream
    still running carries water, over the last wet_tail_m behind its head, and there in patches
    (wet_tail_cover of the length), thinning out upwards."""
    height_px, width_px = _raster_shape(result.params, pixel_m)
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
    running = np.flatnonzero(result.track_running)
    if running.size:
        head_y_m = np.full(int(result.track_id.max()) + 1, np.inf)
        np.minimum.at(head_y_m, result.track_id[running], result.track_y_m[running])
        above_head_m = result.track_y_m[running] - head_y_m[result.track_id[running]]
        towards_head = np.clip(1.0 - above_head_m / wet_tail_m, 0.0, 1.0)
        # patches: a smooth random value along the track, kept where it exceeds a threshold that rises upwards
        random = np.random.default_rng(seed)
        patch_length_m = 4.0 * float(np.median(result.track_half_width_m[running]))
        knots = random.uniform(0.0, 1.0, int(result.params.height_m / patch_length_m) + 3)
        along = result.track_y_m[running] / patch_length_m + 0.37 * result.track_id[running]
        patch_value = np.interp(along % (knots.size - 1), np.arange(knots.size), knots)
        wet = towards_head * (patch_value > 1.0 - wet_tail_cover * towards_head)
        _stamp_discs(stream, result.track_x_m[running] / pixel_m, result.track_y_m[running] / pixel_m,
                     STREAM_FILM_SHARE * result.track_half_width_m[running] / pixel_m, wet.astype(np.float32), np.maximum)
    return cover, fog, stream


def averaged(raster, block_px):
    """The raster averaged over blocks of block_px pixels (a smaller raster)."""
    rows, columns = (raster.shape[0] // block_px) * block_px, (raster.shape[1] // block_px) * block_px
    return raster[:rows, :columns].reshape(rows // block_px, block_px, columns // block_px, block_px).mean(axis=(1, 3))


def veil_rasters(cover, fog, stream, pixel_m, veil_pixel_m, mean_cover):
    """The three rasters averaged over veil_pixel_m, the cover scaled so its mean is mean_cover (clipped at 1).
    Every surface brought to the same mean meets its neighbour without a line where two simulations join."""
    block_px = max(1, int(round(veil_pixel_m / pixel_m)))
    veil_cover = averaged(cover, block_px)
    veil_cover = np.clip(veil_cover * (mean_cover / max(float(veil_cover.mean()), 1e-6)), 0.0, 1.0)
    return veil_cover, averaged(fog, block_px), averaged(stream, block_px)


def light_spot_raster(result, pixel_m, light_xy_m, spot_offset_radii=0.45, spot_radius_radii=0.4):
    """1 in a spot under every drop on its side away from the light, 0 elsewhere. light_xy_m is the light's
    position in the surface's coordinates; the spot's centre sits spot_offset_radii drop radii from the drop's
    centre, its radius is spot_radius_radii drop radii, never smaller than one mask pixel. It stands in for the
    light a drop focuses onto the wall."""
    to_light_x, to_light_y = light_xy_m[0] - result.x_m, light_xy_m[1] - result.y_m
    to_light_m = np.maximum(np.hypot(to_light_x, to_light_y), 1e-9)
    spot_x_m = result.x_m - spot_offset_radii * result.radius_m * to_light_x / to_light_m
    spot_y_m = result.y_m - spot_offset_radii * result.radius_m * to_light_y / to_light_m
    spots = np.zeros(_raster_shape(result.params, pixel_m), np.float32)
    _stamp_discs(spots, spot_x_m / pixel_m, spot_y_m / pixel_m, spot_radius_radii * result.radius_m / pixel_m,
                 np.ones(result.x_m.size, np.float32), np.maximum)
    return spots
