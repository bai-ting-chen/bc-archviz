"""Falling drops below each thread, and a sparse scatter of rain between them
(references/materials/water/water-edge-drips.md §4.6).

- Columns: the drops each solved thread shed (drip_threads), falling under air drag (dragged_fall); a column
  fans out slowly with fall (wind).
- Shape by the speed a drop actually has: aerodynamic flattening scales with the Weber number, so with
  v^2. The Beard-Chuang axis ratio holds at terminal speed (~9 m/s); a drop 0-3 m below an edge moves at
  2-7 m/s and is nearly round, wobbling after pinch-off (viscous damping tau = R^2 / 5 nu, about 1 s for a 4.4 mm drop).
- Ordinary drops below 1 mm are spheres. Larger ordinary drops are deformed by their two lowest modes,
  r = 1 + e2 P2(cos t) + e3 P3(cos t). e2 sets the axis ratio; e3 makes it a pear: a falling drop's flatter
  base, a fresh drop's tail towards its pinch-off side. A perfect sphere reads as a glass bead.
- A drop breaks up in air only above the bag-breakup Weber number, rho_air v^2 D / gamma > 12 (Pilch &
  Erdman 1987): then it is shown in a bag-breakup stage (disc, bowl, inflated bag, burst spray). Drips of
  4-5 mm falling a few metres stay far below it.
- Drop velocity is a per-vertex attribute (motion_blur.set_velocity); the exposure is drawn into each drop
  (motion_blur.exposure_smear) and Cycles' short shutter only softens it.
"""
from functools import lru_cache

import numpy as np

from materials.water import drip_line, mesh_builders, motion_blur
from materials.water.ballistic_sheet import GRAVITY_M_S2, speed_after_drop_m_s

WATER_VISCOSITY_M2_S = 1.0e-6
WOBBLE_AMPLITUDE = 0.6        # axis-ratio swing just after pinch-off: drops leave a thread far from round
PEAR_OF_FLATTENING = 0.1      # e3 of a flattened falling drop, per unit of flattening (1 - axis ratio)
PEAR_OF_WOBBLE = 0.25         # e3 of a fresh drop, per unit of axis-ratio wobble: above ~0.1 it reads as a bell
FLATTEST_AXIS_RATIO = 0.85    # flatter drops seen from below read as discs and smear into bars
BREAKUP_STAGES = ('disc', 'bowl', 'bag', 'burst')
AIR_DENSITY_KG_M3 = 1.2
AIR_VISCOSITY_PA_S = 1.81e-5
SURFACE_TENSION_N_M = 0.072
BAG_BREAKUP_WEBER = 12.0


def terminal_speed_m_s(diameter_mm):
    """Schiller–Naumann settling of small spherical drops, meeting the Atlas et al. rain fit."""
    diameter_mm = np.asarray(diameter_mm)
    rain_m_s = 9.65 - 10.3 * np.exp(-0.6 * diameter_mm)
    if np.all(diameter_mm >= .6):
        return rain_m_s
    # The two fits cross between 0.5 and 0.6 mm. Below it solve the spherical drag balance
    # v (1 + 0.15 Re^0.687) = v_Stokes with Newton's method.
    diameter_m = np.minimum(diameter_mm, .6) / 1000
    stokes_m_s = (998. - AIR_DENSITY_KG_M3) * GRAVITY_M_S2 * diameter_m ** 2 / (18 * AIR_VISCOSITY_PA_S)
    speed_m_s = stokes_m_s
    for _ in range(6):
        reynolds = AIR_DENSITY_KG_M3 * diameter_m * speed_m_s / AIR_VISCOSITY_PA_S
        correction = .15 * reynolds ** .687
        speed_m_s = speed_m_s - (speed_m_s * (1 + correction) - stokes_m_s) / (1 + 1.687 * correction)
    return np.maximum(rain_m_s, speed_m_s)


def equilibrium_axis_ratio(diameter_mm):
    """Beard-Chuang (1987) linear fit at terminal speed, b/a = 1.075 - 0.075 D[mm]."""
    return float(np.clip(1.075 - .075 * diameter_mm, .5, 1))


def fall_time_s(launch_speed_m_s, depth_m):
    return (speed_after_drop_m_s(launch_speed_m_s, depth_m) - launch_speed_m_s) / GRAVITY_M_S2


def fall_depth_m(launch_speed_m_s, time_s):
    return launch_speed_m_s * time_s + .5 * GRAVITY_M_S2 * time_s ** 2


def dragged_fall(speed_m_s, time_s, diameter_mm):
    """(distance fallen, speed) after time_s under quadratic air drag, from speed_m_s: dv/dt = g (1 - v²/vt²).
    Small drops lag big ones, so drops shed at an even rhythm spread out as they fall."""
    if time_s == 0:
        return 0.0, float(speed_m_s)
    terminal_m_s = terminal_speed_m_s(diameter_mm)
    # The exponential form gives the accelerating and decelerating branches with the same expression.
    scaled_time = GRAVITY_M_S2 * time_s / terminal_m_s
    start_ratio = speed_m_s / terminal_m_s
    approach = -np.expm1(-2 * scaled_time)
    adjustment = (start_ratio - 1) * approach
    distance_m = terminal_m_s ** 2 / GRAVITY_M_S2 * (scaled_time + np.log1p(adjustment / 2))
    speed_m_s = terminal_m_s * (2 * start_ratio - adjustment) / (2 + adjustment)
    return float(distance_m), float(speed_m_s)


def axis_ratio(diameter_mm, launch_speed_m_s, depth_m, phase_rad):
    """Height/width of a drop at its own fall speed, with a decaying random-phase wobble. The wobble is drawn
    in its stretched half only: photographs show falling drops as upright teardrops, and an oblate
    phase seen from below reads as a disc (§4.6)."""
    return _shape_ratio(diameter_mm, speed_after_drop_m_s(launch_speed_m_s, depth_m),
                        fall_time_s(launch_speed_m_s, depth_m), phase_rad)


def _shape_ratio(diameter_mm, speed_m_s, elapsed_s, phase_rad):
    damping_s = (diameter_mm / 2000) ** 2 / (5 * WATER_VISCOSITY_M2_S)
    speed_ratio = min(speed_m_s / terminal_speed_m_s(diameter_mm), 1)
    mean = 1 - (1 - equilibrium_axis_ratio(diameter_mm)) * speed_ratio ** 2
    wobble = WOBBLE_AMPLITUDE * np.exp(-elapsed_s / damping_s)
    return float(np.clip(mean + wobble * abs(np.sin(phase_rad)), FLATTEST_AXIS_RATIO, 1.7)), wobble


def fresh_pear(wobble, phase_rad):
    """e3 of a drop still wobbling after pinch-off: its tail points up, towards where it broke off, and swings
    with a phase of its own (P3 runs off P2's phase)."""
    return PEAR_OF_WOBBLE * wobble * (1 + np.sin(2.3 * phase_rad + 1)) / 2


def drop_record(point, depth_m, diameter_m, launch_speed_m_s, params, rng, kind, drift, *, drag_motion=None):
    """One drop's position, size, tilt and motion. drag_motion is (instantaneous speed, time since shedding)."""
    spread_m = params.column_spread_m_per_m * depth_m ** 1.1
    offset = drift * depth_m + rng.normal(0, spread_m, 2)
    centre = np.array([point[0] + offset[0], point[1] + offset[1], point[2] - depth_m])
    if drag_motion is None:
        speed_m_s = speed_after_drop_m_s(launch_speed_m_s, depth_m)
        elapsed_s = fall_time_s(launch_speed_m_s, depth_m)
    else:
        speed_m_s, elapsed_s = drag_motion
    return dict(kind=kind, centre_m=centre, depth_m=float(depth_m), diameter_m=float(diameter_m),
                origin_height_m=float(point[2]), launch_speed_m_s=float(launch_speed_m_s),
                fall_speed_m_s=float(speed_m_s), fall_time_s=float(elapsed_s),
                drift=offset / max(depth_m, 1e-3), tilt_deg=float(rng.uniform(-params.drop_tilt_deg, params.drop_tilt_deg)),
                azimuth_rad=float(rng.uniform(0, 2 * np.pi)), phase_rad=float(rng.uniform(0, 2 * np.pi)))


def scatter(tip, outward, ground_height_m, count, params):
    """Sparse rain and splash-off between the columns, in front of and below the edge."""
    if not count:
        return []
    placement, shape = np.random.SeedSequence([params.seed, 3]).spawn(2)
    placement_rng = np.random.default_rng(placement)
    shape_rng = np.random.default_rng(shape)
    distances_m = placement_rng.uniform(0, drip_line.arc_lengths(tip)[-1], count)
    drops = []
    for point in drip_line.sample_polyline(tip, distances_m):
        minimum_depth_m = .15
        maximum_depth_m = (point[2] - ground_height_m) * .95
        if maximum_depth_m <= minimum_depth_m:
            continue
        point[:2] += outward * shape_rng.uniform(.04, .4)
        depth_m = shape_rng.uniform(minimum_depth_m, maximum_depth_m)
        diameter_m = np.exp(shape_rng.uniform(*np.log(params.scatter_diameter_m))) * params.render_scale
        drops.append(drop_record(point, depth_m, diameter_m, 0.0, params, shape_rng, 'scatter', np.zeros(2)))
    return drops


def mode_profile(axis_ratio_value, pear, rings):
    """(radius, height) from the top pole to the bottom of a drop of unit equivalent radius, centred on its
    centroid: a sphere deformed by the P2 mode (height/width = axis_ratio_value) and the P3 mode (pear)."""
    oblate_prolate = (axis_ratio_value - 1) / (1 + axis_ratio_value / 2)
    latitude = np.linspace(0, np.pi, rings + 2)
    cosine = np.cos(latitude)
    reach = 1 + oblate_prolate * (1.5 * cosine ** 2 - .5) + pear * (2.5 * cosine ** 3 - 1.5 * cosine)
    radius, height = reach * np.sin(latitude), reach * cosine
    slices = np.pi * radius ** 2
    volume = -np.trapezoid(slices, height)
    centroid = -np.trapezoid(slices * height, height) / volume
    scale = np.cbrt(4 / 3 * np.pi / volume)
    return radius * scale, (height - centroid) * scale


def ordinary_surface(axis_ratio_value, pear, sides, rings, *, share_triangles=False):
    """Smooth closed drop of unit equivalent radius (mode_profile). Shared triangles are read-only."""
    profile = np.column_stack(mode_profile(axis_ratio_value, pear, rings))
    return mesh_builders.revolve(profile, sides, share_triangles=share_triangles)


@lru_cache(maxsize=3)
def _unit_sphere(sides, rings):
    return ordinary_surface(1.0, 0.0, sides, rings, share_triangles=True)


def _drop_tessellation(diameter_m):
    if diameter_m < .004:
        return 16, 10
    if diameter_m < .010:
        return 24, 14
    return 32, 20


def air_weber_number(diameter_mm, speed_m_s):
    """rho_air v^2 D / gamma: aerodynamic force against surface tension on a falling drop."""
    return AIR_DENSITY_KG_M3 * speed_m_s ** 2 * diameter_mm / 1000 / SURFACE_TENSION_N_M


def assign_shapes(drops, params):
    """Shape family and axis ratio per drop; drops above the bag-breakup Weber number take its stages."""
    for drop in drops:
        diameter_mm = drop['diameter_m'] / params.render_scale * 1000
        speed_m_s = drop['fall_speed_m_s']
        if air_weber_number(diameter_mm, speed_m_s) > BAG_BREAKUP_WEBER:
            stage = int(drop['phase_rad'] / (2 * np.pi) * len(BREAKUP_STAGES))
            drop['shape'], drop['axis_ratio'], drop['pear'] = BREAKUP_STAGES[stage], .24, 0.0
        elif diameter_mm < 1:
            drop['shape'], drop['axis_ratio'], drop['pear'] = 'sphere', 1.0, 0.0
        else:
            ratio, wobble = _shape_ratio(diameter_mm, speed_m_s, drop['fall_time_s'], drop['phase_rad'])
            drop['shape'], drop['axis_ratio'] = ('oscillating' if wobble > .08 else 'bun'), ratio
            drop['pear'] = PEAR_OF_FLATTENING * max(1 - ratio, 0) + fresh_pear(wobble, drop['phase_rad'])


def drop_mesh(name, drops, material, collection, smear_s=0.0):
    """All drops as one mesh with a per-vertex fall velocity, each drawn smeared over smear_s of its fall
    (motion_blur.exposure_smear)."""
    staged = {}
    vertex_count = face_count = 0
    for index, drop in enumerate(drops):
        if drop['shape'] in ('bowl', 'bag', 'burst'):
            local, triangles = staged[index] = staged_surface(drop['shape'], drop['phase_rad'])
        else:
            local, triangles = _unit_sphere(*_drop_tessellation(drop['diameter_m']))
        vertex_count += len(local)
        face_count += len(triangles)

    coordinates = np.empty((vertex_count, 3), dtype=np.float32)
    faces = np.empty((face_count, 3), dtype=np.int32)
    velocities = np.empty_like(coordinates)
    vertex_start = face_start = 0
    for index, drop in enumerate(drops):
        if index in staged:
            local, triangles = staged[index]
        else:
            sides, rings = _drop_tessellation(drop['diameter_m'])
            if drop['axis_ratio'] == 1.0 and drop['pear'] == 0.0:
                local, triangles = _unit_sphere(sides, rings)
            else:
                local, triangles = ordinary_surface(drop['axis_ratio'], drop['pear'], sides, rings,
                                                    share_triangles=True)
        local = local * drop['diameter_m'] / 2
        angle = np.deg2rad(drop['tilt_deg'])
        axis = np.array([np.cos(drop['azimuth_rad']), np.sin(drop['azimuth_rad']), 0])
        local = (local * np.cos(angle) + np.cross(axis, local) * np.sin(angle)
                 + (local @ axis)[:, None] * axis * (1 - np.cos(angle)))
        direction = np.r_[drop['drift'], -1]
        velocity = direction * drop['fall_speed_m_s']
        local = motion_blur.exposure_smear(local, velocity, smear_s)
        vertex_end, face_end = vertex_start + len(local), face_start + len(triangles)
        coordinates[vertex_start:vertex_end] = local + drop['centre_m']
        np.add(triangles, vertex_start, out=faces[face_start:face_end])
        velocities[vertex_start:vertex_end] = velocity
        vertex_start, face_start = vertex_end, face_end
    obj = mesh_builders.from_arrays(name, coordinates, faces, material, collection)
    motion_blur.set_velocity(obj, velocities)
    return obj


BAG_MAJOR_RADIUS = 0.68         # torus rim of a bowl or bag, in drop radii
BAG_MINOR_RADIUS = 0.28
BAG_HEIGHT = dict(bowl=0.40, bag=1.15)
BAG_MEMBRANE_THICKNESS = 0.04
BURST_FRAGMENTS = 42            # droplets of the burst membrane
BURST_RIM_PIECES = 5            # arcs left from the rim
BURST_RIM_RADIUS = 0.74
BURST_RIM_TUBE_RADIUS = 0.075
BURST_RIM_ARC_RAD = 0.35        # half the angle each rim arc spans


def _eased(values):
    return values * values * (3 - 2 * values)


def _bag(height):
    """Torus rim with a membrane above it, as a revolved profile from the top down."""
    radial = np.linspace(0, 1, 25)
    profile = [(t * BAG_MAJOR_RADIUS, height - (height - BAG_MINOR_RADIUS) * e)
               for t, e in zip(radial, _eased(radial))]
    profile += [(BAG_MAJOR_RADIUS + BAG_MINOR_RADIUS * np.cos(angle), BAG_MINOR_RADIUS * np.sin(angle))
                for angle in np.linspace(np.pi / 2, -np.pi / 2, 33)[1:]]
    inner_top = height - BAG_MEMBRANE_THICKNESS
    profile += [(t * BAG_MAJOR_RADIUS, inner_top - (inner_top + BAG_MINOR_RADIUS) * _eased(t))
                for t in np.linspace(1, 0, 25)[1:]]
    points, faces = mesh_builders.revolve(profile, 64)
    points[:, 2] -= (points[:, 2].max() + points[:, 2].min()) / 2
    volume = np.sum(points[faces[:, 0]] * np.cross(points[faces[:, 1]], points[faces[:, 2]])) / 6
    return points, (faces if volume > 0 else faces[:, ::-1])


def _burst(phase_rad):
    """Membrane droplets scattered round the rim, and short arcs of the rim itself."""
    rng = np.random.default_rng(int((phase_rad + 1) * 1e6))
    latitude = np.linspace(0, np.pi, 8)
    droplet, droplet_faces = mesh_builders.revolve(np.c_[np.sin(latitude), np.cos(latitude)], 10)
    points, faces = [], []
    for _ in range(BURST_FRAGMENTS):
        radius = float(np.clip(rng.lognormal(-2.1, .5), .045, .22))
        azimuth = rng.uniform(0, 2 * np.pi)
        centre = np.array([np.cos(azimuth), np.sin(azimuth), rng.normal(0, .12)]) * rng.uniform(.2, .85)
        faces.append(droplet_faces + sum(len(piece) for piece in points))
        points.append(droplet * radius + centre)
    rows, around = 12, 10
    polar = np.arange(around) * 2 * np.pi / around
    for piece in range(BURST_RIM_PIECES):
        azimuth = phase_rad + piece * 2 * np.pi / BURST_RIM_PIECES
        arc = []
        for angle in np.linspace(azimuth - BURST_RIM_ARC_RAD, azimuth + BURST_RIM_ARC_RAD, rows):
            radial = np.array([np.cos(angle), np.sin(angle), 0])
            centre = radial * BURST_RIM_RADIUS + [0, 0, -.12 + .05 * np.sin(3 * angle)]
            arc += [centre + BURST_RIM_TUBE_RADIUS * (radial * np.cos(p) + [0, 0, np.sin(p)]) for p in polar]
        first = sum(len(item) for item in points)
        index = first + np.arange(rows * around).reshape(rows, around)
        following = np.roll(index, -1, axis=1)
        caps = [[index[0, 0], index[0, j], index[0, j + 1]] for j in range(1, around - 1)]
        caps += [[index[-1, 0], index[-1, j + 1], index[-1, j]] for j in range(1, around - 1)]
        tube = np.r_[np.stack([index[:-1], index[1:], following[1:]], axis=-1).reshape(-1, 3),
                     np.stack([index[:-1], following[1:], following[:-1]], axis=-1).reshape(-1, 3)]
        faces.append(np.r_[caps, tube])
        points.append(np.asarray(arc))
    return np.concatenate(points), np.concatenate(faces).astype(np.int32)


def staged_surface(shape, phase_rad):
    """Bag-breakup stages of unit equivalent radius: bowl/parachute, inflated bag, burst spray (§4.6)."""
    return _burst(phase_rad) if shape == 'burst' else _bag(BAG_HEIGHT[shape])
