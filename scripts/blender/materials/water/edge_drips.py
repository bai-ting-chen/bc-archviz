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
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

from materials.water import (drawn_drips, drip_cones, drip_detachment, drip_drops, drip_sites, drip_threads,
                             drip_wind, edge_water, mesh_builders, motion_blur, surface_walk)
from materials.water.surface_trickles import surface_trickles
from materials.water.drip_params import EdgeDripParams

VIEW_MARGIN = 0.1        # share of the frame around it that still counts as in view


def _in_frame(point, margin):
    return point.z > 0 and -margin < point.x < 1 + margin and -margin < point.y < 1 + margin


def sites_in_view(sites, ground_height_m, scene=None):
    """True for sites whose thread or drop column (site down to the ground) the scene camera sees;
    None without a camera."""
    scene = scene or bpy.context.scene
    camera = scene.camera
    if camera is None:
        return None
    seen = []
    for site in sites:
        column = [np.r_[site.point[:2], height] for height in np.linspace(site.point[2], ground_height_m, 9)]
        frame = [world_to_camera_view(scene, camera, Vector(point)) for point in column]
        seen.append(any(_in_frame(point, VIEW_MARGIN) for point in frame))
    return np.array(seen)


def snap_sites(sites, projector):
    """Move each site onto the surface: a drawn tip line can sit off the mesh, and a cone hung from a point
    in the air reaches back to the surface as a flag. Every drip leaves from the surface itself."""
    on_surface, _, _ = projector.nearest(np.array([site.point for site in sites]))
    for site, point in zip(sites, on_surface):
        site.point = point


def cone_head(walker, *, profile_cache=None):
    """The default head: the site's cone laid on the surface, with its solved thread below on its axis."""
    def head(site, solution, params):
        axis_point = drip_threads.hanging_axis(site, solution, params, walker.projector, profile_cache=profile_cache)
        rings, cone_info, speeds = drip_threads.thread_rings(site, solution, params, axis_point)
        return [(drip_cones.hang_cone(rings, walker, cone_info), np.c_[np.zeros((len(speeds), 2)), -speeds])], axis_point
    return head


def solved_water(sites, solutions, head, detach, ground_height_m, params, rng, *, profile_cache=None, in_view=None):
    """Every site's solved thread below its head (ring sets with per-ring velocities) and the drops it shed,
    carried by the column's wind."""
    if len(solutions) != len(sites):
        raise ValueError(f"Expected {len(sites)} thread solutions, got {len(solutions)}")
    if profile_cache is None:
        profile_cache = {}
    scene = bpy.context.scene
    camera = scene.camera if params.cull_shed_drops else None
    if camera is not None and in_view is None:
        in_view = sites_in_view(sites, ground_height_m, scene)
    winds = drip_wind.column_winds(sites, params, np.random.default_rng(params.seed + 6), detach.outward)
    ring_sets, velocities, drops = [], [], []
    for index, (site, solution, wind) in enumerate(zip(sites, solutions, winds)):
        site_params = drip_threads.tamed_params(site, params)
        tubes, axis_point = head(site, solution, site_params)
        tubes += [(piece, np.c_[np.zeros((len(piece_speeds), 2)), -piece_speeds])
                  for piece, piece_speeds in drip_threads.piece_rings(
                      solution, params, axis_point, rng, profile_cache=profile_cache)]
        for rings, ring_velocities in tubes:
            depths_m = axis_point[2] - rings[..., 2]
            ring_sets.append(np.concatenate([rings[..., :2] + wind.drift_m(depths_m), rings[..., 2:]], axis=-1))
            velocities.append(ring_velocities + np.c_[wind.speed_m_s(depths_m.mean(axis=1)), np.zeros(len(rings))])
        if camera is not None and not in_view[index]:
            continue
        for drop in drip_threads.shed_drops(axis_point, solution, ground_height_m, site_params, rng):
            depth_m = drop['depth_m']
            drop['centre_m'][:2] += wind.drift_m(depth_m)
            if camera is not None:
                projected = world_to_camera_view(scene, camera, Vector(drop['centre_m']))
                if not _in_frame(projected, params.shed_frame_margin):
                    continue
            drop['drift'] += wind.speed_m_s(depth_m) / max(drop['fall_speed_m_s'], 1e-3)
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
    `solutions`: the sites' solved threads, when several edges are solved together
    (drip_threads.solve_thread_sets on sites already snapped with snap_sites).
    """
    params = params or EdgeDripParams()
    material = edge_water.edge_water()
    sites = sites if sites is not None else drip_sites.drip_sites(detach, params)
    snap_sites(sites, projector)
    walker = surface_walk.SurfaceWalker(projector)
    rng = np.random.default_rng(params.seed + 5)
    own_head = head is not None
    stats = dict(detachment=detach.kind, shares=list(detach.shares), sites=len(sites),
                 regions={region: sum(site.region == region for site in sites) for region in drip_detachment.REGIONS})
    if params.streams == 'drawn':
        ropes = drawn_drips.site_ropes(sites, params, rng)
        ring_sets, velocities, drops = drawn_drips.site_water(sites, ropes, detach, walker, ground_height_m, params, rng)
        stats['ropes'] = sum(rope.rope for rope in ropes)
    else:
        in_view = sites_in_view(sites, ground_height_m)
        if solutions is None:
            solutions = drip_threads.solve_threads(sites, ground_height_m, params, in_view)
        profiles = {}
        ring_sets, velocities, drops = solved_water(sites, solutions, head or cone_head(walker, profile_cache=profiles),
                                                    detach, ground_height_m, params, rng, profile_cache=profiles,
                                                    in_view=in_view)
        stats.update(solved=int(len(sites) if in_view is None or not in_view.any() else in_view.sum()),
                     falling_pieces=sum(len(solution.falling) for solution in solutions))
    streams = mesh_builders.ring_tubes(name + '-streams', ring_sets, material, collection)
    motion_blur.set_velocity(streams, np.repeat(np.concatenate(velocities), drip_cones.SIDES, axis=0))
    shed = len(drops)
    drops += drip_drops.scatter(detach.tip, detach.outward, ground_height_m, round(shed * params.scatter_fraction), params)
    drip_drops.assign_shapes(drops, params)
    falling = drip_drops.drop_mesh(name + '-drops', drops, material, collection, params.smear_s)
    trickles = None if own_head else surface_trickles(sites, detach, projector, material, params,
                                                      name + '-trickles', collection)
    scene = bpy.context.scene
    motion_blur.enable_motion_blur(scene, params.shutter_s * scene.render.fps)
    edge_water.set_water_bounces(scene)
    stats.update(shed_drops=shed, drops=len(drops), drop_shapes=dict(Counter(drop['shape'] for drop in drops)))
    return dict(streams=streams, drops=falling, trickles=trickles, material=material, threads=solutions), sites, stats
