"""A valley's own water at a sheet's cut end (references/materials/water/water-edge-drips.md §4.4b): the
rivulet the valley gathers, wrapping the cut end and narrowing into the solved thread below it. Every shape
here comes from the flow:

- Rivulet: a steady laminar film down the valley. Its free surface is level across the valley, and per
  unit width it carries g sin(a) h^3 / (3 nu) (lubrication), so the flow fixes the level:
  Q = g sin(a) / (3 nu) * integral of h(x)^3 across the valley. The flow grows with the run above.
- Lip: at the cut end the film's Weber number rho u^2 h / gamma is near 1, far too slow to jump clear, so it
  wraps the end (teapot effect) and leaves from the lower arris. Going over the end its back flattens
  against the end face.
- Tongue: below the arris the film's free edges retract at the Taylor-Culick speed sqrt(2 gamma / (rho t))
  while its area follows the solved thread (continuity); once as narrow as a circle of that area it is the
  round thread. Nothing pushes it sideways, so its centre falls plumb.
- The thread leaves the arris with the rivulet's own area (contact radius sqrt(A / pi)) and is solved from
  there (slender_jet); below the tongue its rings are the solved profile.
"""
from dataclasses import dataclass

import numpy as np
from mathutils import Vector

from materials.water import drip_threads, surface_contact
from materials.water.drip_cones import SIDES
from materials.water.slender_jet import DENSITY_KG_M3, GRAVITY_M_S2, SURFACE_TENSION_N_M, VISCOSITY_PA_S

ACROSS_SAMPLES_M = np.linspace(-0.02, 0.02, 321)   # bed samples across a valley, about its bottom
LIP_PROBE_M = 0.001                                # the lip section is taken this far up from the cut end
RUN_STATIONS = 48                                  # rivulet rings up the valley, denser towards the lip
WRAP_RINGS = 10                                    # rings turning over the cut end
FACE_RINGS = 4                                     # rings down the end face
TONGUE_STEP_M = 0.0002                             # integration step and ring spacing of the tongue
LOWEST_FLOW_SHARE = 0.05                           # the rivulet's far end still carries this share
ANGLES = np.arange(SIDES) * 2 * np.pi / SIDES


@dataclass
class SlopeFrame:
    """Directions of a sheet falling at slope_rad towards its plan direction `downhill_xy`: down the slope,
    out of the top face, across the valleys."""
    slope_rad: float
    downhill_xy: tuple = (0.0, -1.0)

    @property
    def down(self):
        x, y = self.downhill_xy
        return np.array([x * np.cos(self.slope_rad), y * np.cos(self.slope_rad), -np.sin(self.slope_rad)])

    @property
    def normal(self):
        x, y = self.downhill_xy
        return np.array([x * np.sin(self.slope_rad), y * np.sin(self.slope_rad), np.cos(self.slope_rad)])

    @property
    def across(self):
        x, y = self.downhill_xy
        return np.array([-y, x, 0.0])

    def turned(self, angle_rad):
        """(down, normal) turned over the cut end by angle_rad; at pi/2 - slope, down is plumb."""
        return (np.cos(angle_rad) * self.down - np.sin(angle_rad) * self.normal,
                np.sin(angle_rad) * self.down + np.cos(angle_rad) * self.normal)


@dataclass
class Tongue:
    """One valley's water above its thread: the lip section and everything needed to lay it out."""
    frame: SlopeFrame
    end_down_m: float          # the cut end's distance along `down`
    bottom_x_m: float          # the valley bottom along `across`
    bottom_height_m: float     # the valley bottom along `normal` at the lip
    arris_z_m: float           # height of the lower arris the thread leaves from
    flow_m3_s: float
    run_m: float               # how far up the valley the rivulet is shown
    sheet_run_m: float         # the sheet's length down the slope: the rivulet's flow grows over it
    lip: tuple                 # (across, normal) loop of the lip section, about the valley bottom
    lip_thickness_m: np.ndarray
    lip_bed_m: np.ndarray

    @property
    def area_m2(self):
        return polygon_area(*self.lip)

    @property
    def contact_radius_m(self):
        """The thread leaves the arris with the rivulet's own cross-section."""
        return float(np.sqrt(self.area_m2 / np.pi))


def polygon_area(across_m, normal_m):
    return 0.5 * abs(np.sum(across_m * np.roll(normal_m, -1) - normal_m * np.roll(across_m, -1)))


def polygon_centre(across_m, normal_m):
    following_across, following_normal = np.roll(across_m, -1), np.roll(normal_m, -1)
    cross = across_m * following_normal - normal_m * following_across
    return np.array([np.sum((across_m + following_across) * cross),
                     np.sum((normal_m + following_normal) * cross)]) / (3 * cross.sum())


def bed_section(projector, frame, x_m, along_down_m):
    """Valley bed heights (along `normal`) across one section, between the crests either side of its bottom:
    (offsets from the bottom, heights above it, bottom x, bottom height)."""
    top = (projector.points @ frame.normal).max() + 0.1
    origins = ((x_m + ACROSS_SAMPLES_M)[:, None] * frame.across + along_down_m * frame.down + top * frame.normal)
    ray = Vector(-frame.normal)
    heights = np.full(len(origins), np.nan)
    for index, origin in enumerate(origins):
        point, normal, face, _ = projector.tree.ray_cast(Vector(origin - projector.origin), ray)
        if point is not None and np.dot(normal, frame.normal) * projector.face_signs[face] > 0.3:
            heights[index] = (np.array(point) + projector.origin) @ frame.normal
    bottom = int(np.nanargmin(heights))
    left = bottom
    while left > 0 and heights[left - 1] >= heights[left]:
        left -= 1
    right = bottom
    while right < len(heights) - 1 and heights[right + 1] >= heights[right]:
        right += 1
    offsets = ACROSS_SAMPLES_M[left:right + 1] - ACROSS_SAMPLES_M[bottom]
    return offsets, heights[left:right + 1] - heights[bottom], x_m + ACROSS_SAMPLES_M[bottom], heights[bottom]


def film_level(offsets_m, bed_m, flow_m3_s, slope_rad):
    """Level of the film's free surface above the valley bottom that carries flow_m3_s (lubrication)."""
    mobility = DENSITY_KG_M3 * GRAVITY_M_S2 * np.sin(slope_rad) / (3 * VISCOSITY_PA_S)

    def carried(level_m):
        return mobility * np.trapezoid(np.maximum(level_m - bed_m, 0) ** 3, offsets_m)

    low, high = 0.0, min(bed_m[0], bed_m[-1])
    assert carried(high) > flow_m3_s, 'the valley overflows'
    for _ in range(40):
        middle = (low + high) / 2
        low, high = (middle, high) if carried(middle) < flow_m3_s else (low, middle)
    return (low + high) / 2


def film_loop(offsets_m, bed_m, level_m):
    """The film's section as a loop (across, normal) about the valley bottom: a level top over the bed,
    lifted off it; also each loop vertex's film thickness and bed height."""
    bottom = int(np.argmin(bed_m))
    left = np.interp(level_m, bed_m[:bottom + 1][::-1], offsets_m[:bottom + 1][::-1])
    right = np.interp(level_m, bed_m[bottom:], offsets_m[bottom:])
    across = (left + right) / 2 + (right - left) / 2 * np.cos(ANGLES)
    bed = np.interp(across, offsets_m, bed_m)
    thickness = np.where(np.sin(ANGLES) >= 0, np.maximum(level_m - bed, 0), 0.0)
    return (across, bed + surface_contact.LIFT_M + thickness), thickness, bed


def valley_tongue(projector, frame, x_m, arris_z_m, flow_m3_s, run_m):
    """The lip section of one valley's rivulet (x_m: its position along frame.across) and what its rings need."""
    along_down = projector.points @ frame.down
    end_down_m = float(along_down.max())
    offsets, bed, bottom_x_m, bottom_height_m = bed_section(projector, frame, x_m, end_down_m - LIP_PROBE_M)
    loop, thickness, lip_bed = film_loop(offsets, bed, film_level(offsets, bed, flow_m3_s, frame.slope_rad))
    return Tongue(frame, end_down_m, float(bottom_x_m), float(bottom_height_m), float(arris_z_m), float(flow_m3_s),
                  run_m, float(np.ptp(along_down)), loop, thickness, lip_bed)


def _world(tongue, origin, across_m, outward_m, outward):
    return origin + across_m[:, None] * tongue.frame.across + outward_m[:, None] * outward


def rivulet_rings(tongue, projector):
    """Rings up the valley to the lip (top ring first) and their velocities."""
    frame = tongue.frame
    stations = np.r_[np.geomspace(tongue.run_m, LIP_PROBE_M, RUN_STATIONS), 0.0]
    rings, velocities = [], []
    for station_m in stations:
        flow = tongue.flow_m3_s * max(1 - station_m / tongue.sheet_run_m, LOWEST_FLOW_SHARE)
        if station_m > LIP_PROBE_M:
            offsets, bed, bottom_x, bottom_height = bed_section(projector, frame, tongue.bottom_x_m,
                                                                tongue.end_down_m - station_m)
            loop, _, _ = film_loop(offsets, bed, film_level(offsets, bed, flow, frame.slope_rad))
        else:
            loop, bottom_x, bottom_height = tongue.lip, tongue.bottom_x_m, tongue.bottom_height_m
        origin = bottom_x * frame.across + (tongue.end_down_m - station_m) * frame.down + bottom_height * frame.normal
        rings.append(_world(tongue, origin, *loop, frame.normal))
        velocities.append(flow / polygon_area(*loop) * frame.down)
    return rings, velocities


def wrap_rings(tongue):
    """Rings turning over the cut end and down its face; the film's back flattens onto the end face."""
    frame = tongue.frame
    speed_m_s = tongue.flow_m3_s / tongue.area_m2
    arris = tongue.bottom_x_m * frame.across + tongue.end_down_m * frame.down + tongue.bottom_height_m * frame.normal
    across, _ = tongue.lip
    full_turn_rad = np.pi / 2 - frame.slope_rad
    rings, velocities = [], []
    for share in np.linspace(0, 1, WRAP_RINGS + 1)[1:]:
        down, normal = frame.turned(share * full_turn_rad)
        back = tongue.lip_bed_m * (1 - share) + surface_contact.LIFT_M
        rings.append(_world(tongue, arris, across, back + tongue.lip_thickness_m, normal))
        velocities.append(speed_m_s * down)
    face_m = max(arris[2] - tongue.arris_z_m, 0.0)
    for drop_m in np.linspace(0, face_m, FACE_RINGS + 1)[1:]:
        rings.append(rings[WRAP_RINGS - 1] - [0, 0, drop_m])
        velocities.append([0, 0, -speed_m_s])
    return rings, velocities


def tongue_and_thread_rings(tongue, solution, params):
    """Rings below the lower arris: the film narrowing into the thread, then the solved thread itself."""
    frame = tongue.frame
    _, outward = frame.turned(np.pi / 2 - frame.slope_rad)
    across, normal = tongue.lip
    normal = normal - tongue.lip_bed_m        # the back flat against the end face
    centre = polygon_centre(across, normal)
    origin = tongue.bottom_x_m * frame.across + tongue.end_down_m * frame.down + tongue.bottom_height_m * frame.normal
    origin[2] = tongue.arris_z_m
    thread = solution.thread
    depths_m, radii_m = thread.profile(tongue.contact_radius_m)
    scale = tongue.contact_radius_m / radii_m[0]          # a borrowed solution keeps this valley's own size
    radius_at = lambda depth_m: scale * np.interp(depth_m, depths_m, radii_m)
    speed_at = lambda depth_m: np.interp(depth_m, thread.depths_m, thread.speeds_m_s)
    lens = np.c_[across - centre[0], normal - centre[1]]
    start_width_m = np.ptp(across)
    width_m, depth_m = start_width_m, 0.0
    rings, velocities = [], []
    while depth_m < depths_m[-1]:
        radius_m = radius_at(depth_m)
        if width_m <= 2 * radius_m:
            break
        roundness = np.clip((start_width_m - width_m) / max(start_width_m - 2 * radius_m, 1e-12), 0, 1)
        shape = (1 - roundness) * lens * [width_m / start_width_m, 1] + roundness * radius_m * np.c_[
            np.cos(ANGLES), np.sin(ANGLES)]
        shape[:, 1] *= np.pi * radius_m ** 2 / polygon_area(*shape.T)
        rings.append(_world(tongue, origin - [0, 0, depth_m], centre[0] + shape[:, 0], centre[1] + shape[:, 1],
                            outward))
        velocities.append([0, 0, -speed_at(depth_m)])
        sheet_thickness_m = np.pi * radius_m ** 2 / width_m
        retract_m_s = np.sqrt(2 * SURFACE_TENSION_N_M / (DENSITY_KG_M3 * sheet_thickness_m))
        width_m -= 2 * retract_m_s * TONGUE_STEP_M / max(speed_at(depth_m), 0.05)
        depth_m += TONGUE_STEP_M
    below = depths_m >= depth_m
    ring_depths, ring_radii, ring_speeds = drip_threads.resampled_profile(
        np.r_[depth_m, depths_m[below]], np.r_[radius_at(depth_m), scale * radii_m[below]], thread)
    ring_radii = drip_threads.thread_widths(ring_depths, ring_radii, depth_m, params)
    for ring_depth, ring_radius, ring_speed in zip(ring_depths, ring_radii, ring_speeds):
        rings.append(_world(tongue, origin - [0, 0, ring_depth], centre[0] + ring_radius * np.cos(ANGLES),
                            centre[1] + ring_radius * np.sin(ANGLES), outward))
        velocities.append([0, 0, -ring_speed])
    axis_point = _world(tongue, origin, centre[:1], centre[1:], outward)[0]
    return rings, velocities, depth_m, axis_point


def tongue_head(tongues, projector):
    """An edge_drips head: each site's rivulet, its wrap over the cut end, the tongue and the solved thread
    as one tube, and the thread's axis."""
    def head(site, solution, params):
        tongue = tongues[id(site)]
        rings, velocities = rivulet_rings(tongue, projector)
        wrap, wrap_velocities = wrap_rings(tongue)
        below, below_velocities, _, axis_point = tongue_and_thread_rings(tongue, solution, params)
        return [(np.array(rings + wrap + below), np.array(velocities + wrap_velocities + below_velocities,
                                                          dtype=float))], axis_point
    return head
