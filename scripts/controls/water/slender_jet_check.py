"""Check the slender-jet solver against three known results (references/materials/water/water-edge-drips.md §4.5).

1. A fast jet thins as it falls by continuity and Bernoulli with the capillary pressure.
2. A jet without gravity forced at the Rayleigh wavelength (9.02 radii) breaks into drops of 1.89 jet
   diameters (Rayleigh 1878; Plateau-Rayleigh breakup).
3. Slow dripping sheds drops of Tate's volume with the Harkins-Brown correction, m g = 2 pi r gamma f.
   The solver's slow drips from a 1.5 mm contact are about 12 % larger in diameter (+40 % volume); the
   check guards that known bias, not an exact match.

Pure numpy; run with Blender's Python: python slender_jet_check.py [<output-folder>]
Writes slender-jet-check.json and fails if any result is off.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'blender'))
from materials.water import slender_jet as jet_solver
from materials.water.slender_jet import DENSITY_KG_M3, GRAVITY_M_S2, SURFACE_TENSION_N_M, JetConditions

THINNING_TOLERANCE = 0.04          # share of the predicted diameter
RAYLEIGH_TOLERANCE = 0.06
DRIP_TOLERANCE = 0.15             # share of the diameter: a slow drip's hanging drop is not slender, and the
                                   # 1D model makes it steadily 12 % large (4.95 for 4.43 mm here)
SATELLITE_DIAMETER_SHARE = 0.6     # pieces smaller than this share of the expected drop are satellites
HARKINS_BROWN = ((0.3, 0.7256), (0.4, 0.6613), (0.5, 0.6297), (0.6, 0.6034), (0.7, 0.6011), (0.8, 0.6098))


def diameter_mm(volume_m3):
    return float(2000 * jet_solver.sphere_radius_m(volume_m3))


def thinning():
    """Jet diameter at three depths against Bernoulli with capillary pressure."""
    radius_m, speed_m_s = 0.0015, 1.0
    conditions = JetConditions(radius_m, np.pi * radius_m ** 2 * speed_m_s, disturbance=1e-4)
    thread = jet_solver.solve(conditions, 0.12, solved_depth_m=0.3).thread
    depths, radii = thread.profile(radius_m)
    rows = []
    for depth_m in (0.02, 0.04, 0.06):
        head = .5 * speed_m_s ** 2 + SURFACE_TENSION_N_M / (DENSITY_KG_M3 * radius_m) + GRAVITY_M_S2 * depth_m
        candidates = np.linspace(.3, 1, 7001) * radius_m
        energy = (.5 * (speed_m_s * radius_m ** 2 / candidates ** 2) ** 2
                  + SURFACE_TENSION_N_M / (DENSITY_KG_M3 * candidates))
        predicted_m = candidates[np.argmin(abs(energy - head))]
        solved_m = float(np.interp(depth_m, depths, radii))
        rows.append(dict(depth_mm=depth_m * 1000, solved_mm=2000 * solved_m, predicted_mm=2000 * predicted_m,
                         error=abs(solved_m / predicted_m - 1)))
    return dict(rows=rows, passed=all(row['error'] < THINNING_TOLERANCE for row in rows))


def rayleigh_breakup():
    """Main drop diameter of a forced jet without gravity against 1.89 jet diameters."""
    radius_m, speed_m_s = 0.001, 2.0
    conditions = JetConditions(radius_m, np.pi * radius_m ** 2 * speed_m_s, disturbance=0.02,
                               forcing_hz=speed_m_s / (9.02 * radius_m), gravity_m_s2=0.0)
    solution = jet_solver.solve(conditions, 0.15, solved_depth_m=0.3)
    expected_mm = 1.89 * 2000 * radius_m
    sizes = [diameter_mm(piece.volume_m3) for piece in solution.falling + solution.shed]
    main = [size for size in sizes if size > SATELLITE_DIAMETER_SHARE * expected_mm]
    median = float(np.median(main)) if main else 0.0
    return dict(expected_mm=expected_mm, main_drop_mm=median, main_drops=len(main),
                satellites=len(sizes) - len(main), error=abs(median / expected_mm - 1),
                passed=len(main) >= 5 and abs(median / expected_mm - 1) < RAYLEIGH_TOLERANCE)


def dripping():
    """Drop volume of a slow drip against Tate's law with the Harkins-Brown factor."""
    radius_m, flow_m3_s = 0.0015, 2e-7
    solution = jet_solver.solve(JetConditions(radius_m, flow_m3_s, disturbance=0.0), 2.5, solved_depth_m=0.2)
    in_order = solution.shed + solution.falling[::-1]               # first shed first
    volumes = [piece.volume_m3 for piece in in_order[1:]]           # the first drop carries the start-up column
    tate_m3 = 2 * np.pi * radius_m * SURFACE_TENSION_N_M / (DENSITY_KG_M3 * GRAVITY_M_S2)
    expected_m3 = tate_m3 * .65
    for _ in range(20):                                     # f depends on r / V^(1/3)
        ratio = radius_m / np.cbrt(expected_m3)
        factor = np.interp(ratio, *zip(*HARKINS_BROWN))
        expected_m3 = tate_m3 * factor
    main = [volume for volume in volumes if volume > .3 * expected_m3]
    drop_m3 = float(np.median(main)) if main else 0.0
    return dict(expected_mm=diameter_mm(expected_m3), drop_mm=diameter_mm(drop_m3) if drop_m3 else 0.0,
                drops=len(main), error=abs(np.cbrt(drop_m3 / expected_m3) - 1) if drop_m3 else 1.0,
                passed=bool(main) and abs(np.cbrt(drop_m3 / expected_m3) - 1) < DRIP_TOLERANCE)


def thread_catches_drop():
    """The thread joins a stationary drop without making momentum or changing its inlet speed."""
    jet = jet_solver.SlenderJet(JetConditions(.001, 1e-6))
    jet.joined = np.array([True, True, False, True])
    jet.depths_m = np.array([0., .001, .002, .00201, .00301])
    jet.speeds_m_s = np.array([2., 2., 2., 0., 0.])
    jet.volumes_m3 = np.array([1e-9, 1e-9, 0., 1e-9])
    before = np.sum(jet._piece_momenta(jet._piece_bounds()), axis=0)
    jet._coalesce()
    after = np.sum(jet._piece_momenta(jet._piece_bounds()), axis=0)
    passed = jet.joined.all() and jet.speeds_m_s[0] == 2. and np.allclose(before, after, rtol=1e-14, atol=0)
    return dict(before=before.tolist(), after=after.tolist(), passed=bool(passed))


def shed_depth_order():
    """A shed cap that crossed its base records positive element lengths and keeps its centre and volume."""
    jet = jet_solver.SlenderJet(JetConditions(.001, 1e-6))
    jet.joined = np.array([True, False, True, True])
    jet.depths_m = np.array([0., .01, .301, .302150, .301931])
    jet.speeds_m_s = np.full(5, 2.)
    jet.volumes_m3 = np.array([1e-9, 0., 1e-9, 2e-9])
    before = jet.pieces()[-1]
    jet._shed_below(.30)
    after, = jet.shed
    lengths_m = np.diff(after.depths_m)
    passed = ((lengths_m > 0).all() and abs(after.centre_m - before.centre_m) < 1e-14
              and after.volume_m3 == before.volume_m3 and after.speed_m_s == before.speed_m_s)
    return dict(before_m=np.diff(before.depths_m).tolist(), after_m=lengths_m.tolist(), passed=bool(passed))


def main():
    output = Path(sys.argv[-1]) if len(sys.argv) > 1 else Path.cwd()
    output.mkdir(parents=True, exist_ok=True)
    report = {}
    for check in (thinning, rayleigh_breakup, dripping, thread_catches_drop, shed_depth_order):
        name = check.__name__
        started = time.perf_counter()
        report[name] = check()
        report[name]['seconds'] = round(time.perf_counter() - started, 1)
        print(name, json.dumps(report[name], default=lambda value: value.item()), flush=True)
    (output / 'slender-jet-check.json').write_text(json.dumps(report, indent=2, default=lambda value: value.item()))
    failed = [name for name, result in report.items() if not result['passed']]
    print('FAILED: ' + ', '.join(failed) if failed else 'all checks passed')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
