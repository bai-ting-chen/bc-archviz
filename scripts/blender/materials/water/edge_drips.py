"""Edge drips for still renders: build every water layer from a detachment analysis
(references/materials/water/water-edge-drips.md).

detachment (drip_detachment) -> sites (drip_sites) -> per site either a thread solved from the physics
(drip_threads, slender_jet: its head, by default the cone laid on the surface, drip_cones, with the thread
below it, the pieces falling below it and the drops it shed) or a drawn cone, rope and drop column
(drawn_drips, params.streams 'drawn') -> scatter (drip_drops) -> surface trickles (surface_trickles).
All water shares one material (edge_water); the scene gets the shutter and bounce limits it needs.
"""
from collections import Counter

import bpy
import numpy as np

from materials.water import (drawn_drips, drip_cones, drip_detachment, drip_drops, drip_sites, drip_threads,
                             drip_wind, edge_water, mesh_builders, motion_blur, surface_walk)
from materials.water.camera_frame import CameraView
from materials.water.surface_trickles import surface_trickles
from materials.water.drip_params import EdgeDripParams

VIEW_MARGIN = 0.1        # share of the frame around it that still counts as in view


def sites_in_view(sites, ground_height_m, scene=None):
    """Which plumb site-to-ground segments meet the scene camera's solve frame; None without a camera."""
    scene = scene or bpy.context.scene
    if scene.camera is None:
        return None
    tops = np.asarray([site.point for site in sites]).reshape(-1, 3)
    bottoms = tops.copy()
    bottoms[:, 2] = np.minimum(ground_height_m, tops[:, 2])
    return CameraView(scene).segments_in_frame(tops, bottoms, VIEW_MARGIN)


def snap_sites(sites, projector):
    """Move each site onto the surface: a drawn tip line can sit off the mesh, and a cone hung from a point
    in the air reaches back to the surface as a flag. Every drip leaves from the surface itself."""
    if not sites:
        return
    on_surface, _, distances_m = projector.nearest(np.array([site.point for site in sites]))
    for site, point, distance_m in zip(sites, on_surface, distances_m):
        if distance_m > 1e-10:  # preserve an already-snapped point through repeat BVH projections
            site.point = point


def cone_head(walker, *, profile_cache=None):
    """The default head: the site's cone laid on the surface, with its solved thread below on its axis."""
    def head(site, solution, params):
        axis_point = drip_threads.hanging_axis(site, solution, params, walker.projector, profile_cache=profile_cache)
        rings, cone_info, speeds = drip_threads.thread_rings(site, solution, params, axis_point)
        return [(drip_cones.hang_cone(rings, walker, cone_info), np.c_[np.zeros((len(speeds), 2)), -speeds])], axis_point
    return head


def _above_ground(rings, velocities, ground_height_m):
    """Truncate a tube at the floor, interpolating its last ring and velocity."""
    heights_m = rings[..., 2]
    above = np.flatnonzero((heights_m > ground_height_m).any(axis=1))
    if not len(above):
        return rings[:0], velocities[:0]
    last = above[-1]
    if last + 1 < len(rings):
        shares = np.clip((heights_m[last] - ground_height_m)
                         / np.maximum(heights_m[last] - heights_m[last + 1], 1e-15), 0, 1)
        end = rings[last] + shares[:, None] * (rings[last + 1] - rings[last])
        velocity = velocities[last] + shares.mean() * (velocities[last + 1] - velocities[last])
        rings = np.concatenate([rings[:last + 1], end[None]])
        velocities = np.concatenate([velocities[:last + 1], velocity[None]])
    if (rings[..., 2] < ground_height_m).any():
        rings = rings.copy()
        rings[..., 2] = np.maximum(rings[..., 2], ground_height_m)
    return rings, velocities


def solved_water(sites, solutions, head, detach, ground_height_m, params, *, profile_cache=None):
    """Ring sets and per-ring velocities of the head and pieces, plus shed drops after column drift."""
    if profile_cache is None:
        profile_cache = {}
    scene = bpy.context.scene
    view = CameraView(scene) if params.cull_shed_drops and scene.camera else None
    winds = drip_wind.column_winds(sites, params, np.random.default_rng(params.seed + 6), detach.outward)
    ring_sets, velocities, drops = [], [], []
    for site, solution, wind in zip(sites, solutions, winds):
        piece_rng = drip_sites.site_rng(params.seed, site, 1)
        shed_rng = drip_sites.site_rng(params.seed, site, 2)
        site_params = drip_threads.tamed_params(site, params)
        tubes, axis_point = head(site, solution, site_params)
        tubes += [(piece, np.c_[np.zeros((len(piece_speeds), 2)), -piece_speeds])
                  for piece, piece_speeds in drip_threads.piece_rings(
                      solution, params, axis_point, piece_rng, profile_cache=profile_cache)]
        for rings, ring_velocities in tubes:
            rings, ring_velocities = _above_ground(rings, ring_velocities, ground_height_m)
            if len(rings) < 2:
                continue
            depths_m = axis_point[2] - rings[..., 2]
            ring_sets.append(np.concatenate([rings[..., :2] + wind.drift_m(depths_m), rings[..., 2:]], axis=-1))
            velocities.append(ring_velocities + np.c_[wind.speed_m_s(depths_m.mean(axis=1)), np.zeros(len(rings))])
        column = drip_threads.shed_drops(axis_point, solution, ground_height_m, site_params,
                                         shed_rng)
        if not column:
            continue
        depths_m = np.array([drop['depth_m'] for drop in column])
        centres = np.array([drop['centre_m'] for drop in column])
        centres[:, :2] += wind.drift_m(depths_m)
        keep = np.ones(len(column), dtype=bool)
        if view is not None:
            x_px, y_px, depth_m = view.pixels(centres)
            frame = np.c_[x_px, y_px] / view.size_px
            margin = params.shed_frame_margin
            keep = (depth_m > 0) & ((frame >= -margin) & (frame <= 1 + margin)).all(axis=1)
        for index in np.flatnonzero(keep):
            drop = column[index]
            drop['centre_m'] = centres[index]
            drop['drift'] += wind.speed_m_s(depths_m[index]) / max(drop['fall_speed_m_s'], 1e-3)
            drops.append(drop)
    return ring_sets, velocities, drops


def edge_drips(detach, ground_height_m, projector, params=None, collection=None, name='edge-drips', sites=None,
               head=None, solutions=None):
    """Build the drip water for one detachment analysis; returns objects (and the solved threads), sites
    and stats.

    `projector` is a surface_contact.SurfaceProjector of the (closed) surface the water hangs from.
    `sites`: given drip sites in place of drip_sites.drip_sites'.
    Solved threads only (params.streams 'solved'):
    `head(site, solution, params)`: the water from the surface down the solved thread, as a list of
    (rings (n, SIDES, 3), velocities (n, 3)), and a point on the thread's plumb axis at the site's height
    (the falling pieces and drops follow it); default cone_head. A head of its own brings the water that
    feeds each site, so the surface trickles are left out.
    `solutions`: a drip_threads.ThreadSolve (returned as objects['threads']; solve on sites snapped with
    snap_sites, with the mask from sites_in_view). It is checked against the sites, solver jobs, camera and
    solver revision and refused if any changed. To show only some sites, pass them with solutions.select(kept).
    """
    params = params or EdgeDripParams()
    material = edge_water.edge_water()
    sites = sites if sites is not None else drip_sites.drip_sites(detach, params)
    snap_sites(sites, projector)
    walker = surface_walk.SurfaceWalker(projector) if sites and (params.streams == 'drawn' or head is None) else None
    own_head = head is not None
    stats = dict(detachment=detach.kind, shares=list(detach.shares), sites=len(sites),
                 regions={region: sum(site.region == region for site in sites) for region in drip_detachment.REGIONS})
    if params.streams == 'drawn':
        rng = np.random.default_rng(params.seed + 5)
        ropes = drawn_drips.site_ropes(sites, params, rng)
        ring_sets, velocities, drops = drawn_drips.site_water(sites, ropes, detach, walker, ground_height_m, params, rng)
        stats['ropes'] = sum(rope.rope for rope in ropes)
    else:
        if solutions is None:
            solutions = drip_threads.solve_threads(sites, ground_height_m, params, sites_in_view(sites, ground_height_m))
        else:
            solutions = drip_threads.checked_threads(solutions, sites, ground_height_m, params, sites_in_view)
        profiles = {}
        ring_sets, velocities, drops = solved_water(sites, solutions.solutions,
                                                    head or cone_head(walker, profile_cache=profiles),
                                                    detach, ground_height_m, params, profile_cache=profiles)
        stats.update(solved=sum(solutions.signature.mask[index] for index in solutions.indices),
                     falling_pieces=sum(len(solution.falling) for solution in solutions.solutions))
    streams = mesh_builders.ring_tubes(name + '-streams', ring_sets, material, collection)
    if velocities:
        motion_blur.set_velocity(streams, np.repeat(np.concatenate(velocities), drip_cones.SIDES, axis=0))
    shed = len(drops)
    drops += drip_drops.scatter(detach.tip, detach.outward, ground_height_m, round(shed * params.scatter_fraction), params)
    drip_drops.assign_shapes(drops, params)
    falling = drip_drops.drop_mesh(name + '-drops', drops, material, collection, params.smear_s)
    trickles = None if own_head or not sites else surface_trickles(sites, detach, projector, material, params,
                                                      name + '-trickles', collection)
    scene = bpy.context.scene
    motion_blur.enable_motion_blur(scene, params.shutter_s * scene.render.fps)
    edge_water.set_water_bounces(scene)
    stats.update(shed_drops=shed, drops=len(drops), drop_shapes=dict(Counter(drop['shape'] for drop in drops)))
    return dict(streams=streams, drops=falling, trickles=trickles, material=material, threads=solutions), sites, stats
