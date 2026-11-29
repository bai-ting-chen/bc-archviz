"""Falling drops below each stream, and a sparse scatter of rain between them
(references/materials/water/water-edge-drips.md §4.6).

- Columns: drops leave at irregular intervals (gamma-distributed) and accelerate, v = sqrt(v0^2 + 2 g d);
  a column fans out slowly with fall; small satellites sit between the main drops.
- Shape by the speed a drop actually has: aerodynamic flattening scales with the Weber number, so with
  v^2. The Beard-Chuang axis ratio holds at terminal speed (~9 m/s); a drop 0-3 m below an edge moves at
  2-7 m/s and is nearly round, wobbling after pinch-off (viscous damping tau = R^2 / 5 nu, about 1 s for a 4.4 mm drop).
- Every ordinary drop is a smooth closed body (an oblate drop with a softly flattened base, a prolate drop
  narrowing towards its pinch-off side): flat faces blurred at the shutter read as boxes.
- The largest, deepest drops are shown in bag-breakup stages (disc, bowl, inflated bag, burst spray).
- Drop velocity is a per-vertex attribute (motion_blur.set_velocity); the shutter sets the streak.
"""
import numpy as np

from materials.water import drip_line, mesh_builders, motion_blur
from materials.water.ballistic_sheet import GRAVITY_M_S2, speed_after_drop_m_s
from materials.water.seeded_noise import smoothstep

WATER_VISCOSITY_M2_S = 1.0e-6
WOBBLE_AMPLITUDE = 0.35       # axis-ratio swing just after pinch-off
BASE_FLATTENING = 0.2         # an oblate drop's base sits this much flatter than its dome
TAIL_NARROWING = 0.3          # a prolate drop's top (pinch-off side) is up to this much narrower
BREAKUP_STAGES = ('disc', 'bowl', 'bag', 'burst')


def terminal_speed_m_s(diameter_mm):
    """Gunn-Kinzer fit for raindrop terminal speed (Atlas et al. 1973)."""
    return 9.65 - 10.3 * np.exp(-0.6 * diameter_mm)


def equilibrium_axis_ratio(diameter_mm):
    """Beard-Chuang (1987) linear fit at terminal speed, b/a = 1.075 - 0.075 D[mm]."""
    return float(np.clip(1.075 - .075 * diameter_mm, .5, 1))


def fall_time_s(launch_speed_m_s, depth_m):
    return (speed_after_drop_m_s(launch_speed_m_s, depth_m) - launch_speed_m_s) / GRAVITY_M_S2


def fall_depth_m(launch_speed_m_s, time_s):
    return launch_speed_m_s * time_s + .5 * GRAVITY_M_S2 * time_s ** 2


def axis_ratio(diameter_mm, launch_speed_m_s, depth_m, phase_rad):
    """Height/width of a drop at its own fall speed, with a decaying random-phase wobble."""
    speed = speed_after_drop_m_s(launch_speed_m_s, depth_m)
    damping_s = (diameter_mm / 2000) ** 2 / (5 * WATER_VISCOSITY_M2_S)
    mean = 1 - (1 - equilibrium_axis_ratio(diameter_mm)) * min(speed / terminal_speed_m_s(diameter_mm), 1) ** 2
    wobble = WOBBLE_AMPLITUDE * np.exp(-fall_time_s(launch_speed_m_s, depth_m) / damping_s)
    return float(np.clip(mean + wobble * np.sin(phase_rad), .6, 1.5)), wobble


def drop_record(point, depth_m, diameter_m, launch_speed_m_s, params, rng, kind, drift):
    """One drop: where (with drift and spread growing with fall), how big, how it is tilted."""
    spread_m = params.column_spread_m_per_m * depth_m ** 1.1
    offset = drift * depth_m + rng.normal(0, spread_m, 2)
    if kind == 'body':
        diameter_m *= rng.lognormal(0, params.drop_size_log_sigma)
    centre = np.array([point[0] + offset[0], point[1] + offset[1], point[2] - depth_m])
    return dict(kind=kind, centre_m=centre, depth_m=float(depth_m), diameter_m=float(diameter_m),
                origin_height_m=float(point[2]), launch_speed_m_s=float(launch_speed_m_s),
                drift=offset / max(depth_m, 1e-3), tilt_deg=float(rng.uniform(-params.drop_tilt_deg, params.drop_tilt_deg)),
                azimuth_rad=float(rng.uniform(0, 2 * np.pi)), phase_rad=float(rng.uniform(0, 2 * np.pi)))


def column(point, start_depth_m, diameter_m, launch_speed_m_s, ground_height_m, params, rng, single):
    """Drops falling from one stream end (or a single forming drop's site) down to near the ground."""
    available_m = point[2] - ground_height_m
    stop_m = max(start_depth_m, available_m * rng.uniform(*params.column_reach_fraction))
    period_s = rng.uniform(*params.column_period_s)
    time_s = fall_time_s(launch_speed_m_s, start_depth_m) + rng.uniform(.4, 1.0) * period_s
    end_s = fall_time_s(launch_speed_m_s, stop_m)
    limit = rng.integers(1, 5) if single else np.inf
    times_s = []
    while time_s < end_s and len(times_s) < limit:
        times_s.append(time_s)
        gap_s = fall_time_s(launch_speed_m_s, fall_depth_m(launch_speed_m_s, time_s) + params.column_max_gap_m) - time_s
        time_s += min(period_s * rng.gamma(params.spacing_gamma_shape, 1 / params.spacing_gamma_shape), gap_s)
    depths_m = fall_depth_m(launch_speed_m_s, np.asarray(times_s))
    drift = rng.normal(0, params.column_drift_m_per_m, 2)
    drops = [drop_record(point, depth, diameter_m, launch_speed_m_s, params, rng, 'body', drift) for depth in depths_m]
    for upper_m, lower_m in zip(depths_m[:-1], depths_m[1:]):
        if rng.random() < params.satellite_fraction:
            drops.append(drop_record(point, rng.uniform(upper_m, lower_m), diameter_m * rng.uniform(.18, .45),
                                     launch_speed_m_s, params, rng, 'satellite', drift))
    return drops


def scatter(tip, outward, ground_height_m, count, params):
    """Sparse rain and splash-off between the columns, in front of and below the edge."""
    rng = np.random.default_rng(params.seed + 3)
    distances_m = rng.uniform(0, drip_line.arc_lengths(tip)[-1], count)
    drops = []
    for point in drip_line.sample_polyline(tip, distances_m):
        point[:2] += outward * rng.uniform(.04, .4)
        depth_m = rng.uniform(.15, (point[2] - ground_height_m) * .95)
        diameter_m = np.median(params.pendant_diameter_m) * params.render_scale * rng.uniform(.18, .50)
        drops.append(drop_record(point, depth_m, diameter_m, 0.0, params, rng, 'scatter', np.zeros(2)))
    return drops


def ordinary_surface(axis_ratio_value, sides, rings):
    """Smooth closed drop of unit equivalent radius; height/width = axis_ratio_value."""
    latitude = np.linspace(0, np.pi, rings + 2)
    height, radius = np.cos(latitude), np.sin(latitude)
    if axis_ratio_value < 1:
        height = height + BASE_FLATTENING * np.maximum(-height, 0) ** 2
    elif axis_ratio_value > 1:
        radius = radius * (1 - TAIL_NARROWING * smoothstep(height))
    height = height * axis_ratio_value * 2 * radius.max() / np.ptp(height)
    points, faces = mesh_builders.revolve(np.c_[radius, height], sides)
    points[:, 2] -= (points[:, 2].max() + points[:, 2].min()) / 2
    return points / axis_ratio_value ** (1 / 3), faces


def assign_shapes(drops, params):
    """Shape family and axis ratio per drop; the largest deep drops take the bag-breakup stages."""
    deep = sorted((i for i, drop in enumerate(drops) if drop['depth_m'] > 1
                   and drop['diameter_m'] / params.render_scale > .004),
                  key=lambda i: -drops[i]['diameter_m'])
    breakup = set(deep[:round(len(drops) * params.breakup_share)])
    for index, drop in enumerate(drops):
        diameter_mm = drop['diameter_m'] / params.render_scale * 1000
        if index in breakup:
            drop['shape'], drop['axis_ratio'] = BREAKUP_STAGES[index % 4], .24
        elif diameter_mm < 1:
            drop['shape'], drop['axis_ratio'] = 'sphere', 1.0
        else:
            ratio, wobble = axis_ratio(diameter_mm, drop['launch_speed_m_s'], drop['depth_m'], drop['phase_rad'])
            drop['shape'], drop['axis_ratio'] = ('oscillating' if wobble > .08 else 'bun'), ratio


def drop_mesh(name, drops, material, collection):
    """All drops as one mesh with a per-vertex fall velocity."""
    coordinates, faces, velocities, offset = [], [], [], 0
    for drop in drops:
        sides, rings = (16, 10) if drop['diameter_m'] < .004 else (24, 14) if drop['diameter_m'] < .010 else (32, 20)
        if drop['shape'] in ('bowl', 'bag', 'burst'):
            local, triangles = staged_surface(drop['shape'], drop['phase_rad'])
        else:
            local, triangles = ordinary_surface(drop['axis_ratio'], sides, rings)
        local = local * drop['diameter_m'] / 2
        angle = np.deg2rad(drop['tilt_deg'])
        axis = np.array([np.cos(drop['azimuth_rad']), np.sin(drop['azimuth_rad']), 0])
        local = (local * np.cos(angle) + np.cross(axis, local) * np.sin(angle)
                 + (local @ axis)[:, None] * axis * (1 - np.cos(angle)))
        coordinates.append(local + drop['centre_m'])
        faces.append(triangles + offset)
        offset += len(local)
        speed = motion_blur.fall_speed(drop['launch_speed_m_s'], drop['origin_height_m'], drop['centre_m'][2])
        direction = np.r_[drop['drift'], -1]
        velocities.append(np.tile(direction / np.linalg.norm(direction) * speed, (len(local), 1)))
    obj = mesh_builders.from_arrays(name, np.concatenate(coordinates), np.concatenate(faces), material, collection)
    motion_blur.set_velocity(obj, np.concatenate(velocities))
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
