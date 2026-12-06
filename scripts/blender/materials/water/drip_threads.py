"""Threads solved from the physics (slender_jet) and laid into the scene (references/materials/water/
water-edge-drips.md §4.5): the conditions each drip site gives its thread, the thread's rings hanging from
the cone, the pieces still falling within the solved depth, and the drops that left it, carried on in free
fall to the moment shown.

Every site is solved from a short start-up column; the start-up passes in `warm_up_s`. Each thread is shown
at its own moment, so no two share a phase. A thread hangs plumb on an axis just outside the surface: moved
out from the site only as far as its body below the cone needs to clear the solid (hanging_axis). Sites
outside the camera's view reuse the solution of a solved site with the most similar flow (they are seen at
most in reflections).
"""
import warnings
from dataclasses import dataclass, replace
from typing import NamedTuple

import numpy as np

from materials.water import drip_cones, drip_drops, slender_jet
from materials.water.ballistic_sheet import GRAVITY_M_S2

RING_SPACING_IN_RADII = 0.35           # rings along a thread or piece, in its local radius
RING_SPACING_M = (0.00012, 0.0008)     # limits of that spacing
TIP_RADIUS_M = 2e-5                    # a free tip closes in a ring this small
AXIS_PROBE_RINGS = 120                 # thread rings tested against the solid when placing its axis
AXIS_SEARCH_M = 0.05                   # farthest a thread's axis moves out from its site
PIECE_WIDTH_MARGIN = 1.15              # a fresh drop drawn in its wobble is up to this much wider than solved
AXIS_CLEARANCE_M = 0.0005              # the hanging water keeps this clear of the solid: its faces, not only
                                       # its vertices, stay outside (a probe ring's chords cut a curve)
SHOWN_MOMENT_SPREAD_S = 0.08           # threads are shown up to this far apart in time
DRAG_FALL_MARGIN = 1.3                 # air drag slows a 1-2 mm drop's fall to the ground by up to this
DROP_LENGTH_IN_RADII = 2.2             # a piece no longer than this, in its sphere radii, has gathered into a drop
FRESH_DROP_AXIS_RATIO, FRESH_DROP_SWING = 1.1, 0.25   # such a drop's height/width: 0.85-1.35
THREAD_WIDTH_RAMP_M = 0.03             # below its cone a thread eases up to params.thread_width_scale over this
THREAD_END_RAMP_M = 0.05               # and back to its solved width over this above its free end


def thread_jobs(sites, ground_height_m, params):
    """One solver job per site: its contact and flow, a disturbance, a slow surge, and a duration that lets
    the drops shed after the start-up reach the ground, slowed by air drag."""
    rng = np.random.default_rng(params.seed + 9)
    low, high = np.log(params.jet_disturbance)
    pulse_rng = np.random.default_rng(params.seed + 10)          # its own stream: the disturbances stay as they were
    jobs = []
    for index, site in enumerate(sites):
        conditions = slender_jet.JetConditions(
            site.contact_radius_m, site.flow_m3_s, float(np.exp(rng.uniform(low, high))),
            seed=params.seed * 1000 + index, pulse=float(pulse_rng.uniform(*params.jet_pulse)),
            pulse_hz=float(np.exp(pulse_rng.uniform(*np.log(params.jet_pulse_hz)))))
        below_m = max(site.point[2] - ground_height_m - params.solved_depth_m, 0.0)
        speed_m_s = np.sqrt(2 * GRAVITY_M_S2 * params.solved_depth_m)     # at least this fast when shed
        fall_s = (np.sqrt(speed_m_s ** 2 + 2 * GRAVITY_M_S2 * below_m) - speed_m_s) / GRAVITY_M_S2
        duration_s = params.warm_up_s + DRAG_FALL_MARGIN * fall_s + rng.uniform(0, SHOWN_MOMENT_SPREAD_S)
        jobs.append((conditions, float(duration_s), params.solved_depth_m))
    return jobs


class _SolveSite(NamedTuple):
    distance_m: float
    point: tuple
    contact_radius_m: float
    flow_m3_s: float


class _SolveSignature(NamedTuple):
    revision: int
    sites: tuple
    jobs: tuple
    mask: tuple


@dataclass(frozen=True)
class ThreadSolve:
    """Solved threads in site order with the signature of the inputs they were solved for. `indices`: each
    solution's place in the full solve, when only some sites are shown (select)."""

    signature: _SolveSignature
    solutions: tuple
    indices: tuple

    def select(self, kept):
        """The solutions at the kept positions, still tied to the full solve's signature."""
        return ThreadSolve(self.signature, tuple(self.solutions[index] for index in kept),
                           tuple(self.indices[index] for index in kept))


def solve_signature(sites, ground_height_m, params, in_view=None):
    """What a solve depends on: ordered snapped sites, solver jobs, the camera solve mask and the solver revision.
    Picture-only controls stay out."""
    ordered = tuple(_SolveSite(site.distance_m, tuple(site.point), site.contact_radius_m, site.flow_m3_s)
                    for site in sites)
    if in_view is not None and np.shape(in_view) != (len(sites),):
        raise ValueError("The solve mask must have one entry per site")
    mask = tuple(map(bool, in_view)) if np.any(in_view) else (True,) * len(sites)
    jobs = tuple(thread_jobs(ordered, ground_height_m, params))
    return _SolveSignature(slender_jet.SOLVER_REVISION, ordered, jobs, mask)


def checked_threads(supplied, sites, ground_height_m, params, camera_mask):
    """The supplied ThreadSolve when it was solved for these sites (a selection keeps the full solve's other sites
    as donors), today's solver jobs, camera mask (camera_mask(sites, ground)) and solver revision; else raise."""
    message = "Thread solutions do not match these sites, solver jobs, camera or solver revision. Solve again."
    if (not isinstance(supplied, ThreadSolve) or len(sites) != len(supplied.indices)
            or list(supplied.indices) != sorted(set(supplied.indices))):
        raise ValueError(message)
    original = list(supplied.signature.sites)
    for index, site in zip(supplied.indices, sites):
        original[index] = site
    if supplied.signature != solve_signature(original, ground_height_m, params, camera_mask(original, ground_height_m)):
        raise ValueError(message)
    return supplied


def solve_threads(sites, ground_height_m, params, in_view=None):
    """Solved threads for the sites, in site order; sites not in view reuse a solved one of similar flow."""
    return solve_thread_sets([(sites, ground_height_m, params, in_view)], params.solve_workers)[0]


def solve_thread_sets(sets, workers=0):
    """solve_threads for several edges at once, each a (sites, ground_height_m, params, in_view), in one pool
    of workers: edge by edge, a handful of threads leaves most workers idle while the last ones finish.
    Each thread keeps its own edge's job, so the solutions are the same."""
    plans, jobs = [], []
    for sites, ground_height_m, params, in_view in sets:
        signature = solve_signature(sites, ground_height_m, params, in_view)
        edge_jobs, solved = signature.jobs, signature.mask
        indices = np.flatnonzero(solved)
        plans.append((sites, signature, solved, indices, len(jobs)))
        jobs += [edge_jobs[index] for index in indices]
    found = slender_jet.solve_many(jobs, workers)
    results = []
    for sites, signature, solved, indices, first in plans:
        solutions = dict(zip(indices, found[first:first + len(indices)]))
        flows = np.log([site.flow_m3_s for site in sites])
        ordered = tuple(solutions[index] if solved[index]
                        else solutions[indices[np.argmin(abs(flows[indices] - flows[index]))]]
                        for index in range(len(sites)))
        results.append(ThreadSolve(signature, ordered, tuple(range(len(sites)))))
    return results


def resampled_profile(depths_m, radii_m, piece):
    """Ring depths, radii and speeds along a profile: spaced by the local radius, a small ring at a tip."""
    rings = [depths_m[0]]
    while rings[-1] < depths_m[-1]:
        radius_m = np.interp(rings[-1], depths_m, radii_m)
        rings.append(rings[-1] + np.clip(RING_SPACING_IN_RADII * radius_m, *RING_SPACING_M))
    rings[-1] = depths_m[-1]
    rings = np.array(rings)
    radii = np.maximum(np.interp(rings, depths_m, radii_m), TIP_RADIUS_M)
    speeds = np.interp(rings, piece.depths_m, piece.speeds_m_s)
    return rings, radii, speeds


def _circles(site_point, depths_m, radii_m):
    centres = np.repeat(np.asarray(site_point, dtype=float)[None], len(depths_m), axis=0)
    centres[:, 2] -= depths_m
    return np.stack([drip_cones.circle(centre, radius_m) for centre, radius_m in zip(centres, radii_m)])


def _eased(values):
    values = np.clip(values, 0, 1)
    return values * values * (3 - 2 * values)


def thread_widths(depths_m, radii_m, free_from_m, params):
    """Drawn radii of a thread: x render_scale, and between free_from_m (where it leaves its cone or head) and
    its free end x thread_width_scale. Every ring takes the same factor, so necks and bulbs keep their
    proportions; it eases in below free_from_m and back out above the free end, so drops leave at their solved
    size and the braid stands out against them."""
    if params.thread_width_scale == 1.0:
        return radii_m * params.render_scale
    end_ramp_m = max(min(THREAD_END_RAMP_M, (depths_m[-1] - free_from_m) / 3), 1e-6)
    factor = 1 + (params.thread_width_scale - 1) * (_eased((depths_m - free_from_m) / THREAD_WIDTH_RAMP_M)
                                                    * _eased((depths_m[-1] - depths_m) / end_ramp_m))
    return radii_m * factor * params.render_scale


def _piece_profile(piece, profile_cache):
    if profile_cache is None:
        return piece.profile()
    key = id(piece)
    if key not in profile_cache:
        profile_cache[key] = piece.profile()
    return profile_cache[key]


def hanging_axis(site, solution, params, projector, *, profile_cache=None):
    """The point the thread's plumb axis passes through at the site's height: the site itself, or moved out
    straight out from the surface just far enough that the thread below its cone and the pieces falling on
    the same axis clear the solid by AXIS_CLEARANCE_M. Warn and use the least obstructed tested offset
    if the probes cannot clear the solid within AXIS_SEARCH_M."""
    depths_m, radii_m = solution.thread.profile(site.contact_radius_m)
    cone_depth_m = params.cone_height_in_contact_radii * site.contact_radius_m
    radii_m = thread_widths(depths_m, radii_m, cone_depth_m, params)
    site_point = np.asarray(site.point, dtype=float)
    reach_m = site_point[2] - projector.points[:, 2].min()        # rings deeper than this cannot meet it
    below = (depths_m >= cone_depth_m) & (depths_m <= reach_m)
    probe = np.linspace(0, below.sum() - 1, min(AXIS_PROBE_RINGS, below.sum())).astype(int)
    depths_m, radii_m = depths_m[below][probe], radii_m[below][probe]
    for piece in solution.falling:           # a fresh drop is about twice the thread's width and swings wider
        piece_depths_m, piece_radii_m = _piece_profile(piece, profile_cache)
        near = piece_depths_m <= reach_m
        depths_m = np.r_[depths_m, piece_depths_m[near]]
        radii_m = np.r_[radii_m, piece_radii_m[near] * params.render_scale * PIECE_WIDTH_MARGIN]
    radii_m = radii_m + AXIS_CLEARANCE_M
    direction = outward_direction(site_point, site.contact_radius_m * params.render_scale, projector)

    def inside_count(offset_m):
        rings = _circles(site_point + offset_m * direction, depths_m, radii_m)
        return np.count_nonzero(projector.inside(rings.reshape(-1, 3)))

    if not len(depths_m):
        return site_point
    best_inside = inside_count(0.0)
    if not best_inside:
        return site_point
    best_offset_m = low_m = 0.0
    high_m = min(AXIS_SEARCH_M, max(float(radii_m.max()), site.contact_radius_m * params.render_scale))
    while inside := inside_count(high_m):
        if inside <= best_inside:
            best_inside, best_offset_m = inside, high_m
        if high_m == AXIS_SEARCH_M:
            best_axis = site_point + best_offset_m * direction
            moved_mm = 1000 * np.linalg.norm(best_axis - site_point)
            warnings.warn(f"Hanging thread at {site_point.tolist()} could not clear the surface within "
                          f"{AXIS_SEARCH_M * 1000:g} mm. Using {moved_mm:g} mm outward "
                          f"with {best_inside} probes inside.", stacklevel=2)
            return best_axis
        low_m, high_m = high_m, min(2 * high_m, AXIS_SEARCH_M)
    for _ in range(12):
        middle_m = (low_m + high_m) / 2
        if inside_count(middle_m):
            low_m = middle_m
        else:
            high_m = middle_m
    return site_point + high_m * direction


def outward_direction(site_point, radius_m, projector):
    """Horizontal direction out of the surface at a site: the mean normal of the faces around it (at an arris,
    of every face meeting there)."""
    sphere = np.array([[np.cos(a) * np.sin(b), np.sin(a) * np.sin(b), np.cos(b)]
                       for a in np.linspace(0, 2 * np.pi, 8, endpoint=False)
                       for b in (np.pi / 4, np.pi / 2, 3 * np.pi / 4)])
    _, normals, _ = projector.nearest(site_point + radius_m * sphere)
    direction = np.r_[normals[:, :2].mean(axis=0), 0.0]
    return direction / max(np.linalg.norm(direction), 1e-12)


def thread_rings(site, solution, params, axis_point):
    """Rings of the thread hanging at the site on its axis (cone part first, for drip_cones.hang_cone), its
    cone info and the fall speed of every ring."""
    depths_m, radii_m = solution.thread.profile(site.contact_radius_m)
    depths_m, radii_m, speeds = resampled_profile(depths_m, radii_m, solution.thread)
    cone_depth_m = params.cone_height_in_contact_radii * site.contact_radius_m
    rings, cone_info = drip_cones.cone_rings(site.point, site.contact_radius_m * params.render_scale, depths_m,
                                             thread_widths(depths_m, radii_m, cone_depth_m, params),
                                             cone_depth_m, axis_point)
    return rings, cone_info, np.r_[np.zeros(len(rings) - len(speeds)), speeds]


def fresh_drop_profile(piece, rng):
    """(depths, radii) of a piece that has gathered into a drop: just after pinch-off it oscillates, so it is
    drawn in a random phase of its two lowest modes (drip_drops.mode_profile), never as a sphere. It leaves
    the thread stretched along it and swings about that: oblate phases wider than a short disc read as
    flanges on the stream."""
    phase = rng.uniform(0, 2 * np.pi)
    ratio = FRESH_DROP_AXIS_RATIO + FRESH_DROP_SWING * np.sin(phase)
    pear = drip_drops.fresh_pear(FRESH_DROP_SWING, phase)
    radii, heights = drip_drops.mode_profile(ratio, pear, 2 * slender_jet.CAP_SAMPLES)
    radius_m = float(slender_jet.sphere_radius_m(piece.volume_m3))
    depths_m = np.maximum.accumulate(piece.centre_m - heights * radius_m)     # a dimpled pole drawn flat
    return depths_m, radii * radius_m


def piece_rings(solution, params, axis_point, rng, *, profile_cache=None):
    """(rings, ring speeds) of every piece falling within the solved depth on the thread's axis."""
    found = []
    for piece in solution.falling:
        depths_m, radii_m = _piece_profile(piece, profile_cache)
        if np.ptp(depths_m) <= DROP_LENGTH_IN_RADII * slender_jet.sphere_radius_m(piece.volume_m3):
            depths_m, radii_m = fresh_drop_profile(piece, rng)
        depths_m, radii_m, speeds = resampled_profile(depths_m, radii_m, piece)
        found.append((_circles(axis_point, depths_m, radii_m * params.render_scale), speeds))
    return found


def tamed_params(site, params):
    """Picture-only (§4.6): a site wetter than params.heavy_flow_m3_s shows its shed drops and thread width as if it
    carried that flow (drops in proportion, width by its square root), so the heaviest ropes stop outweighing the
    rest; the solve is unchanged."""
    if not params.heavy_flow_m3_s or site.flow_m3_s <= params.heavy_flow_m3_s:
        return params
    share = params.heavy_flow_m3_s / site.flow_m3_s
    return replace(params, shed_drop_share=params.shed_drop_share * share,
                   thread_width_scale=params.thread_width_scale * share ** 0.5)


def shed_drops(axis_point, solution, ground_height_m, params, rng):
    """Drop records (drip_drops) for the pieces that left the solved depth after the start-up, carried on
    under air drag to the moment shown (small drops lag, so the shed rhythm breaks up lower down and no two
    columns read in step); drops past the ground are gone."""
    drift = rng.normal(0, params.column_drift_m_per_m, 2)
    drops = []
    piece_seeds = rng.integers(0, 2**63, len(solution.shed), dtype=np.int64)
    for piece, piece_seed in zip(solution.shed, piece_seeds):
        if piece.time_s < params.warm_up_s:
            continue
        piece_rng = np.random.default_rng(piece_seed)
        if piece_rng.random() >= params.shed_drop_share:
            continue
        true_diameter_m = 2 * float(slender_jet.sphere_radius_m(piece.volume_m3))
        elapsed_s = solution.time_s - piece.time_s
        launch_speed_m_s = piece.speed_m_s
        fallen_m, speed_m_s = drip_drops.dragged_fall(launch_speed_m_s, elapsed_s, true_diameter_m * 1000)
        depth_m = piece.centre_m + fallen_m
        if axis_point[2] - depth_m <= ground_height_m:
            continue
        diameter_m = true_diameter_m * params.render_scale
        drops.append(drip_drops.drop_record(axis_point, depth_m, diameter_m, launch_speed_m_s, params, piece_rng,
                                           'solved', drift, drag_motion=(speed_m_s, elapsed_s)))
    return drops
