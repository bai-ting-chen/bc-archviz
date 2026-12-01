"""Edge drips for still renders: build every water layer from a detachment analysis
(references/materials/water/water-edge-drips.md).

detachment (drip_detachment) -> sites (drip_sites) -> per site: cone (drip_cones) + stream (drip_streams),
settled on the surface -> drop columns and scatter (drip_drops) -> surface trickles (surface_trickles).
All water shares one material (edge_water); the scene gets the shutter and bounce limits it needs.
"""
from collections import Counter

import bpy
import numpy as np

from materials.water import (ballistic_sheet, drip_cones, drip_detachment, drip_drops, drip_line, drip_sites,
                             drip_streams, edge_water, mesh_builders, motion_blur, surface_walk)
from materials.water.surface_trickles import surface_trickles
from materials.water.drip_params import EdgeDripParams

TERMINAL_DROP_GAP_SHARE = 0.9    # the terminal drop hangs this many of its diameters below the rope end



def _launch_speed_m_s(site, params):
    return params.rope_launch_speed_m_s if site.rope else 0.0


def _stream_velocity(rings, site, first_rope_ring, cone_height_m, params):
    """Downward velocity: free fall below the neck, easing in through the cone."""
    centres_z = rings.mean(axis=1)[:, 2]
    speed = motion_blur.fall_speed(_launch_speed_m_s(site, params), site.point[2], centres_z)
    depth_share = np.clip((site.point[2] - centres_z) / max(cone_height_m, 1e-6), 0, 1)
    speed = np.where(np.arange(len(rings)) < first_rope_ring, speed * depth_share, speed)
    velocity = np.zeros(rings.shape)
    velocity[..., 2] = -speed[:, None]
    return velocity.reshape(-1, 3)


def _drop_diameter_m(site, depth_m, launch_m_s, params):
    """Drops pinch off a thread thinned by the fall to its end (r ~ v^-1/2): about 1.9x that thread's width.
    The rope mesh itself is not thinned (§4.5); the drops still are, so they stay small."""
    if not site.rope:
        return 2 * site.neck_radius_m * params.drop_rope_diameter_ratio
    end_speed = ballistic_sheet.speed_after_drop_m_s(launch_m_s, depth_m)
    return 2 * site.neck_radius_m * np.sqrt(launch_m_s / end_speed) * params.drop_rope_diameter_ratio


def edge_drips(detach, ground_height_m, projector, params=None, collection=None, name='edge-drips'):
    """Build the drip water for one detachment analysis; returns objects and stats.

    `projector` is a surface_contact.SurfaceProjector of the (closed) surface the water hangs from.
    """
    params = params or EdgeDripParams()
    material = edge_water.edge_water()
    sites = drip_sites.drip_sites(detach, params)
    # A drawn tip line can sit off the mesh; a cone hung from a point in the air reaches back to the surface
    # as a flag. Every drip leaves from the surface itself.
    on_surface, _, _ = projector.nearest(np.array([site.point for site in sites]))
    for site, point in zip(sites, on_surface):
        site.point = point
    walker = surface_walk.SurfaceWalker(projector)
    rng = np.random.default_rng(params.seed + 5)
    ring_sets, velocities, drops = [], [], []
    for site in sites:
        cone, cone_info = drip_cones.cone_rings(site, params, rng)
        across = drip_line.along_edge(detach.tip, site.distance_m)
        site_rings, first_rope_ring = drip_streams.hanging_stream(
            cone, cone_info, site, across, drip_streams.stream_character(rng, params), rng, params)
        for index, rings in enumerate(site_rings):
            rings = (drip_cones.hang_cone(rings, walker, cone_info) if index == 0
                     else drip_cones.settle_on_surface(rings, projector))
            ring_sets.append(rings)
            velocities.append(_stream_velocity(rings, site, first_rope_ring if index == 0 else 0,
                                               cone_info['height_m'], params))
        start_depth_m = cone_info['height_m'] + site.rope_length_m
        launch_m_s = _launch_speed_m_s(site, params)
        diameter_m = _drop_diameter_m(site, start_depth_m, launch_m_s, params)
        origin = np.r_[cone_info['neck_centre'][:2], site.point[2]]
        drops += drip_drops.column(origin, start_depth_m, diameter_m, launch_m_s, ground_height_m, params, rng,
                                   single=not site.rope)
        if site.rope:        # the drop just pinched off the full-length rope, kept under a shortened one too
            drops.append(drip_drops.drop_record(origin, start_depth_m + TERMINAL_DROP_GAP_SHARE * diameter_m, diameter_m,
                                                launch_m_s, params, rng, 'terminal', np.zeros(2)))
    streams = mesh_builders.ring_tubes(name + '-streams', ring_sets, material, collection)
    motion_blur.set_velocity(streams, np.concatenate(velocities))
    drops += drip_drops.scatter(detach.tip, detach.outward, ground_height_m, round(len(drops) * params.scatter_fraction), params)
    drip_drops.assign_shapes(drops, params)
    falling = drip_drops.drop_mesh(name + '-drops', drops, material, collection)
    trickles = surface_trickles(sites, detach, projector, material, params, name + '-trickles', collection)
    scene = bpy.context.scene
    motion_blur.enable_motion_blur(scene, params.shutter_s * scene.render.fps)
    edge_water.set_water_bounces(scene)
    stats = dict(detachment=detach.kind, shares=list(detach.shares), sites=len(sites),
                 regions={region: sum(site.region == region for site in sites) for region in drip_detachment.REGIONS},
                 ropes=sum(site.rope for site in sites), drops=len(drops), drop_shapes=dict(Counter(drop['shape'] for drop in drops)))
    return dict(streams=streams, drops=falling, trickles=trickles, material=material), sites, stats
