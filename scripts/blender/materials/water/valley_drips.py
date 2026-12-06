"""Edge drips from profiled sheets: one solved thread per valley, fed by the valley's own rivulet
(references/materials/water/water-edge-drips.md §4.2b, §4.4b).

Each valley carries the rain off its strip of the sheet (drainage_flow: half-way to the next valleys, over
the sheet's whole run). That water is the valley's rivulet, which wraps the cut end and narrows into the
thread (valley_rivulet); the thread is solved (slender_jet) with the edge-drip layers (edge_drips with the
rivulet as its head). Every sheet's threads are solved in one pool of workers.
"""
import time
from dataclasses import replace

import numpy as np

from materials.water import drainage_flow, drip_line, drip_threads, edge_drips, sheet_valleys, surface_contact
from materials.water import valley_rivulet
from materials.water.drip_sites import Site

SHEET_SEED_STEP = 101          # each sheet's own seed: no repeats between sheets


def valley_sites(detach, valley_across_m, frame, horizontal_run_m, params, rng, *, edge_bounds_m):
    """One site per wet valley, fed by the rain on its strip of the sheet's plan footprint."""
    if params.rain_mm_h == 0:
        return []
    tip_across_m = detach.tip @ frame.across
    distances_m = np.interp(valley_across_m, tip_across_m, drip_line.arc_lengths(detach.tip))
    shares = drainage_flow.unevenness(len(distances_m), params.flow_log_sigma, params.flow_unevenness_clip, rng)
    flows_m3_s = drainage_flow.site_flows_m3_s(valley_across_m, horizontal_run_m, params.rain_mm_h, shares,
                                             edge_bounds_m=edge_bounds_m)   # a valley takes all its strip's water
    return [Site(float(distance_m), tip_point, tip_point.copy(), 'tip', float(share), float(flow_m3_s), 0.0)
            for distance_m, tip_point, share, flow_m3_s
            in zip(distances_m, drip_line.sample_polyline(detach.tip, distances_m), shares, flows_m3_s)]


def valley_edge_drips(sheets, ground_height_m, params, downhill_xy, name='valley-drips'):
    """Drips of every sheet; returns per-sheet stats, each drip column (its site and the ground below it) and
    the water material. Sheets are closed solids falling towards the plan direction `downhill_xy`."""
    downhill = np.asarray(downhill_xy, dtype=float)
    frame = sheet_valleys.SheetFrame(tuple(downhill / np.linalg.norm(downhill)))
    by_sheet = {}
    for sheet_index, across_m in sheet_valleys.valley_points(sheets, frame):
        by_sheet.setdefault(sheet_index, []).append(across_m)
    prepared = []
    for sheet_index, valley_across_m in sorted(by_sheet.items()):
        obj = sheets[sheet_index]
        sheet_params = replace(params, seed=params.seed + SHEET_SEED_STEP * sheet_index)
        projector = surface_contact.SurfaceProjector.from_object(obj, obj.matrix_world.copy())
        slope = valley_rivulet.SlopeFrame(float(np.arctan(sheet_valleys.roof_slope(obj, frame))), frame.downhill_xy)
        detach = sheet_valleys.sheet_detachment(obj, frame)
        horizontal_run_m = float(np.ptp(projector.points @ frame.downhill))
        across_m = projector.points @ frame.across
        sites = valley_sites(detach, np.array(valley_across_m), frame, horizontal_run_m, sheet_params,
                             np.random.default_rng(sheet_params.seed),
                             edge_bounds_m=(across_m.min(), across_m.max()))
        tongues = {}
        for site in sites:
            tongue = valley_rivulet.valley_tongue(projector, slope, site.point @ frame.across, site.point[2],
                                                  site.flow_m3_s, params.rivulet_shown_m)
            site.contact_radius_m = tongue.contact_radius_m
            tongues[id(site)] = tongue
        edge_drips.snap_sites(sites, projector)
        prepared.append((sheet_index, obj, sheet_params, projector, detach, sites, tongues))
    solve_started = time.perf_counter()
    solved = drip_threads.solve_thread_sets(
        [(sites, ground_height_m, sheet_params, edge_drips.sites_in_view(sites, ground_height_m))
         for _, _, sheet_params, _, _, sites, _ in prepared], params.solve_workers)
    print(f'threads solved in {time.perf_counter() - solve_started:.0f} s', flush=True)
    results, columns, material = [], [], None
    for (sheet_index, obj, sheet_params, projector, detach, sites, tongues), solutions in zip(prepared, solved):
        objects, _, stats = edge_drips.edge_drips(detach, ground_height_m, projector, sheet_params, sites=sites,
                                                  head=valley_rivulet.tongue_head(tongues, projector),
                                                  name=f'{name}-{sheet_index:02d}', solutions=solutions)
        material = objects['material']
        columns += [(site.point, np.r_[site.point[:2], ground_height_m]) for site in sites]
        stats.update(flows_ml_s=[round(site.flow_m3_s * 1e6, 2) for site in sites],
                     contact_radii_mm=[round(site.contact_radius_m * 1000, 2) for site in sites])
        results.append(dict(sheet=obj.name, **stats))
    return results, columns, material
