"""Small camera, cached-column, ground and dry-input fixtures for the edge-drip geometry control."""
from dataclasses import replace

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

from materials.water import airborne_drops, drip_detachment, drip_drops, drip_sites, drip_threads, edge_drips, slender_jet
from materials.water.camera_frame import CameraView
from materials.water.drip_params import EdgeDripParams


def _check_camera(scene, camera, results, rule):
    scene.render.resolution_x, scene.render.resolution_y = 460, 820
    scene.render.pixel_aspect_x, scene.render.pixel_aspect_y = 1., 1.4
    scene.render.resolution_percentage = 75
    camera.data.shift_x, camera.data.shift_y = -.17, .26
    rng = np.random.default_rng(23)
    for camera_type, sensor_fit in (('PERSP', 'AUTO'), ('PERSP', 'HORIZONTAL'), ('ORTHO', 'VERTICAL')):
        camera.data.type = camera_type
        camera.data.sensor_fit = sensor_fit
        view = CameraView(scene)
        points = view.frustum_points(1., 3., .05, 256, rng)
        pixels = np.column_stack(view.pixels(points))[:, :2]
        projected = np.array([world_to_camera_view(scene, camera, Vector(point))[:] for point in points])
        reference = projected[:, :2] * view.size_px
        error_px = abs(pixels - reference).max()
        bounds = projected[:, :2]
        rule(results, f'camera: {camera.data.type} {sensor_fit} frame', error_px < .001
             and bounds.min(axis=0).max() < 0 and bounds.max(axis=0).min() > 1
             and bounds.min() >= -.05001 and bounds.max() <= 1.05001, max_error_px=error_px, points=len(points))

    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = 1.
    camera.data.shift_x = camera.data.shift_y = 0.
    scene.render.resolution_x = scene.render.resolution_y = 400
    scene.render.pixel_aspect_y = scene.render.pixel_aspect_x = 1.
    camera.matrix_world = (Matrix.Translation((0, -2, .5)) @ Matrix.Rotation(np.pi / 2, 4, 'X')
                           @ Matrix.Rotation(np.pi / 2, 4, 'Z'))
    bpy.context.view_layer.update()
    ends = np.array([[0, 0, .2], [0, 0, .8]])
    clear = airborne_drops.clear_of_columns(np.array([[0, -.4, .5], [.2, -.4, .5], [0, .4, .5]]),
                                             [ends], CameraView(scene), airborne_drops.AirborneParams())
    rule(results, 'camera: horizontal projected column', clear.tolist() == [False, True, True], clear=clear.tolist())
    camera.matrix_world = Matrix.Translation((0, -2, .625)) @ Matrix.Rotation(np.pi / 2, 4, 'X')
    camera.data.ortho_scale = .04
    bpy.context.view_layer.update()
    site = drip_sites.Site(0., ends[0], np.array([0., 0., 2.]), 'tip', 1., 1e-6, .003)
    visible = edge_drips.sites_in_view([site], 0., scene)
    rule(results, 'camera: segment crosses between sampled heights', visible.tolist() == [True], visible=int(visible.sum()))
    camera.data.ortho_scale = 1.


def _column_fixture():
    points = [np.array([-.72, 0., 1.]), np.array([.26, 0., 1.01])]
    sites = [drip_sites.Site(float(index), point, point, 'tip', 1., flow, .003)
             for index, (point, flow) in enumerate(zip(points, [8e-6, 1e-6]))]
    tip = np.array(points)
    detach = drip_detachment.Detachment('kink', {0.: tip}, tip, (1., 0., 0.), np.array([1., 0.]))
    depths_m = np.linspace(0, .18, 7)
    thread = slender_jet.Piece(depths_m, np.linspace(0, 1.5, 7), np.diff(depths_m) * np.pi * .002**2, True)

    def piece(depth_m, speed_m_s, time_s):
        return slender_jet.Piece(depth_m + np.array([-.001, .001]), np.full(2, speed_m_s),
                                 np.array([np.pi * .006**3 / 6]), time_s=time_s)

    falling = [piece(depth, 1., 1.) for depth in (.10, .24)]
    shed = [piece(.1 + index * .012, 12. if index % 2 else 1.5, .99) for index in range(32)]
    return sites, detach, slender_jet.JetSolution(1., thread, falling, shed)


def _plumb_head(site, solution, params):
    rings, _, speeds = drip_threads.thread_rings(site, solution, params, site.point)
    return [(rings, np.c_[np.zeros((len(speeds), 2)), -speeds])], site.point


def _check_columns(scene, results, rule):
    sites, detach, solution = _column_fixture()
    params = EdgeDripParams(cull_shed_drops=False, throw_m_s=(1., 1.), throw_spread_deg=0.)

    def build(settings, ground_m=0.):
        rings, velocities, drops = edge_drips.solved_water(sites, [solution] * 2, _plumb_head, detach, ground_m, settings)
        drip_drops.assign_shapes(drops, settings)
        return rings, velocities, {(drop['origin_height_m'], drop['depth_m']): drop for drop in drops}

    rings, velocities, baseline = build(params)
    tamed_rings, tamed_velocities, tamed = build(replace(params, heavy_flow_m3_s=4e-6))
    culled_rings, culled_velocities, culled = build(replace(params, cull_shed_drops=True, shed_frame_margin=.04))
    light_start = 1 + len(solution.falling)
    light_height_m = sites[1].point[2]
    light_keys = {key for key in baseline if key[0] == light_height_m}
    stable_drops = all(all(np.array_equal(value, baseline[key][field]) for field, value in drop.items())
                       for run in (tamed, culled) for key, drop in run.items() if key in baseline)
    stable_tubes = all(np.array_equal(first, second) for first, second in
                       zip(rings[light_start:] + velocities[light_start:], tamed_rings[light_start:] + tamed_velocities[light_start:]))
    stable_cull = all(np.array_equal(first, second) for first, second in zip(rings + velocities, culled_rings + culled_velocities))
    rule(results, 'random: stable tubes and surviving drops', stable_tubes and stable_cull and stable_drops
         and light_keys <= tamed.keys() and tamed.keys() < baseline.keys() and culled.keys() < baseline.keys()
         and len(tamed) > len(light_keys) and len(culled) > 0,
         baseline=len(baseline), tamed=len(tamed), culled=len(culled), unaffected_light=len(light_keys),
         breakup=sum(drop['shape'] in drip_drops.BREAKUP_STAGES for drop in baseline.values()))

    expected = set()
    for key, drop in baseline.items():
        projected = world_to_camera_view(scene, scene.camera, Vector(drop['centre_m']))
        if projected.z > 0 and all(-.04 <= value <= 1.04 for value in projected[:2]):
            expected.add(key)
    entered = sum(key[0] == sites[0].point[2] for key in expected)
    rule(results, 'camera: shed culling after throw', expected == culled.keys() and entered > 0
         and not edge_drips.sites_in_view(sites, 0., scene)[0], entered=entered, retained=len(expected))

    ground_m = .9
    short_rings, _, _ = build(params, ground_m)
    lowest_m = min(ring[..., 2].min() for ring in short_rings)
    scatter = drip_drops.scatter(detach.tip, detach.outward, ground_m, 25, params)
    rule(results, 'ground: short profiles clipped and scatter omitted', len(short_rings) == 4
         and abs(lowest_m - ground_m) < 1e-9 and not scatter, tubes=len(short_rings), floor_m=ground_m,
         minimum_m=lowest_m, scatter=len(scatter))
    return detach


def _check_dry(scene, detach, projector, results, rule):
    tip = np.array([[0., 0., 1.], [.01, 0., 1.]])
    short = replace(detach, tip=tip, contours={0.: tip})
    wet_sites = drip_sites.drip_sites(short, EdgeDripParams())
    counts = []
    for mode, sites in (('drawn', []), ('solved', []), ('solved', None)):
        params = EdgeDripParams(streams=mode, catchment_run_m=1., rain_mm_h=0.)
        objects, _, stats = edge_drips.edge_drips(short, 0., projector, params, sites=sites)
        counts.append([stats['sites'], len(objects['streams'].data.vertices), len(objects['drops'].data.vertices)])
    rule(results, 'sites: short wet edge and empty dry builds', len(wet_sites) == 1
         and np.isclose(wet_sites[0].distance_m, .005) and not np.any(counts),
         midpoint_mm=wet_sites[0].distance_m * 1000 if wet_sites else None, dry_counts=counts)
    params = airborne_drops.AirborneParams(rain_mm_h=0., floating_per_m3=32., near_m=1., far_m=2.,
                                           floating_diameter_mm=(.3, .3), breeze_m_s=(0., 0.), gust_m_s=0.)
    drops, stats = airborne_drops.airborne_drops(scene, [], [], -10., None, params)
    measured_m_s = -drops.data.attributes['velocity'].data[0].vector.z if len(drops.data.vertices) else 0.
    empty, _ = airborne_drops.airborne_drops(scene, [], [], -10., None, replace(params, floating_per_m3=0.))
    speeds_m_s = drip_drops.terminal_speed_m_s(np.array([.05, .15, .3]))
    rule(results, 'air: dry sky and floating settling speeds', stats['rain']['count'] == 0
         and stats['floating']['count'] > 0 and not len(empty.data.vertices)
         and np.allclose(speeds_m_s, [.0711, .4711, 1.172], atol=.002) and np.isclose(measured_m_s, speeds_m_s[-1]),
         rain=stats['rain']['count'], floating=stats['floating']['count'], settling_m_s=speeds_m_s.tolist(),
         uploaded_m_s=measured_m_s)


def check_runtime(results, rule, projector):
    """Check small independent fixtures after the main control's roof geometry builds."""
    scene = bpy.context.scene
    camera = bpy.data.objects.new('drip-check-camera', bpy.data.cameras.new('drip-check-camera'))
    scene.collection.objects.link(camera)
    scene.camera = camera
    _check_camera(scene, camera, results, rule)
    detach = _check_columns(scene, results, rule)
    _check_dry(scene, detach, projector, results, rule)
