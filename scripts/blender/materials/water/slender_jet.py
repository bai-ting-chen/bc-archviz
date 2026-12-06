"""Solve the shape of falling water: a thread leaving a wetted edge, its necking, breakup and the drops it sheds.

The one-dimensional slender-jet equations (Eggers & Dupont 1994) with the full curvature, in a Lagrangian
form. Each element carries a fixed volume of water between two nodes that move with the water; its radius
follows from its volume and length. The axial force on a cross-section

    T = pi h^2 (-gamma * curvature + 3 mu du/ds) + 2 pi gamma h / sqrt(1 + (dh/ds)^2)

pulls on the nodes: rho * node volume * du/dt = T below - T above + rho * node volume * g.

Free ends are spherical caps: the end element of a piece takes the shape of a sphere segment on the radius
of the element next to it, with its own volume. A cap carries no axial force (a sphere segment's pressure
and surface tension balance across its base), so the thread next to it pulls the end back at the
Taylor-Culick rate, and water that the retracting thread pushes into the cap swells it into the bulb of the
next drop. A piece of one or two elements is a sphere.

A neck thinner than PINCH_RADIUS_M breaks the chain in two: the pieces are the drops and satellites; pieces
whose ends meet merge. Water enters at the contact (a fixed radius, the wetted edge) at the flow rate, with a
small random disturbance of its speed that seeds the breakup, as the unsteady flow off a roof does.

Depths are measured down from the contact. Pure numpy, no Blender: `solve_many` runs threads in parallel
worker processes of the same Python (Blender's own python.exe inside Blender).
"""
import os
import pickle
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

DENSITY_KG_M3 = 998.0
SURFACE_TENSION_N_M = 0.072
VISCOSITY_PA_S = 1.0e-3
GRAVITY_M_S2 = 9.81

PINCH_RADIUS_M = 6e-5            # a neck this thin is broken (far below a pixel at any architectural shot)
SHORTEST_ELEMENT_M = 1e-4        # element length limits along the thread
LONGEST_ELEMENT_M = 3e-4         # a 4 mm drop keeps over a dozen elements while it is still a long piece
ELEMENT_LENGTH_IN_RADII = 0.5    # target element length where the thread is thin
MERGE_GAP_M = 5e-5               # pieces whose ends come this close coalesce
TIME_STEP_SAFETY = 0.3           # share of the explicit stability limit
REMESH_EVERY_STEPS = 4
SOLVER_REVISION = 2             # increment when stored thread solutions are no longer compatible
WORKER_POLL_S = 0.2              # solve_many checks its worker processes this often
DISTURBANCE_BAND_HZ = (8.0, 250.0)   # disturbance frequencies at the contact
DISTURBANCE_MODES = 24
CAP_SAMPLES = 8                  # profile points over a cap
CAP_HEIGHT_IN_RADII = 0.5        # a cap is at most this high on its base; more water is a free element above it
LONGEST_CAP_GROWTH_M = 0.005     # and that element at most this long: on a neck about to pinch the base radius is
                                 # near zero and the water would grow into a long needle


@dataclass
class JetConditions:
    """What feeds one thread: the wetted contact it hangs from and the water arriving there."""
    contact_radius_m: float
    flow_m3_s: float
    disturbance: float = 0.03     # RMS of the relative speed noise at the contact
    seed: int = 0
    forcing_hz: float = 0.0       # > 0: the disturbance is one sine of this frequency (a forced jet)
    gravity_m_s2: float = GRAVITY_M_S2
    pulse: float = 0.0            # relative amplitude of a slow surge in the flow (roll waves in the rivulet)
    pulse_hz: float = 1.0


def sphere_radius_m(volume_m3):
    return np.cbrt(3 * np.asarray(volume_m3) / (4 * np.pi))


def cap_length_m(volume_m3, base_radius_m):
    """Height of the sphere segment on a circle of base_radius_m that holds volume_m3:
    pi L (3 a^2 + L^2) / 6 = V, solved by Cardano."""
    p = 3 * np.asarray(base_radius_m) ** 2
    q = -6 * np.asarray(volume_m3) / np.pi
    root = np.sqrt(q ** 2 / 4 + p ** 3 / 27)
    return np.cbrt(-q / 2 + root) + np.cbrt(-q / 2 - root)


@dataclass
class Piece:
    """A chain of water at one moment: node depths and speeds, element volumes. `attached`: it hangs from
    the contact (its first element is not a cap)."""
    depths_m: np.ndarray
    speeds_m_s: np.ndarray
    volumes_m3: np.ndarray
    attached: bool = False
    time_s: float = 0.0           # when it was recorded (shed pieces: when they left the solved depth)

    @property
    def volume_m3(self):
        return float(self.volumes_m3.sum())

    @property
    def centre_m(self):
        centres = .5 * (self.depths_m[1:] + self.depths_m[:-1])
        return float(np.sum(centres * self.volumes_m3) / self.volume_m3)

    @property
    def speed_m_s(self):
        node_volumes = np.r_[self.volumes_m3, 0] / 2 + np.r_[0, self.volumes_m3] / 2
        return float(np.sum(self.speeds_m_s * node_volumes) / node_volumes.sum())

    def profile(self, contact_radius_m=None):
        """(depths, radii) along the piece, top to bottom, with its caps sampled as sphere segments and
        radius 0 at each free tip.

        For the picture, not the solve: each body radius is read over a window as long as the radius
        (_bulge_radii: an element squeezed by a drop that has just merged reads as a disc otherwise), and a free end at least
        a hemisphere takes the volume of the elements above it (surface tension rounds a tip within a
        capillary time, far shorter than the solver's remeshing lets its caps follow)."""
        depths, volumes = self.depths_m, self.volumes_m3
        count = len(volumes)
        if count <= 2 and not self.attached:
            return self._sphere_profile()
        lengths = np.maximum(np.diff(depths), 1e-12)
        first = 0 if self.attached else 1
        body = slice(first, count - 1)
        centres = .5 * (depths[1:] + depths[:-1])
        radii = np.zeros(count)
        radii[body] = _bulge_radii(volumes[body], lengths[body], centres[body])
        bottom, bottom_volume = count - 2, volumes[-1]
        while bottom > first and bottom_volume < _HEMISPHERE * radii[bottom] ** 3:
            bottom_volume += volumes[bottom]
            bottom -= 1
        top, top_volume = first, volumes[0]
        if not self.attached:
            while top < bottom and top_volume < _HEMISPHERE * radii[top] ** 3:
                top_volume += volumes[top]
                top += 1
        if top >= bottom and not self.attached:
            return self._sphere_profile()
        body_depths, body_radii = list(centres[top:bottom + 1]), list(radii[top:bottom + 1])
        if self.attached:
            body_depths.insert(0, depths[0])
            body_radii.insert(0, contact_radius_m if contact_radius_m else radii[first])
        else:
            top_depths, top_radii = _cap_samples(depths[top], radii[top], top_volume, -1)
            body_depths = list(top_depths) + body_depths
            body_radii = list(top_radii) + body_radii
        bottom_depths, bottom_radii = _cap_samples(depths[bottom + 1], radii[bottom], bottom_volume, 1)
        return np.array(body_depths + list(bottom_depths)), np.array(body_radii + list(bottom_radii))

    def _sphere_profile(self):
        radius = float(sphere_radius_m(self.volumes_m3.sum()))
        angles = np.linspace(np.pi, 0, 2 * CAP_SAMPLES + 1)
        return self.centre_m + radius * np.cos(angles), radius * np.sin(angles)


def _bulge_radii(volumes, lengths, centres):
    """Element radii for the picture: each read over its neighbours and over a window as long as the radius
    on either side. A lump packed into a short element (a drop just merged into the thread) is a bulge
    about as long as it is wide, not a disc."""
    index = np.arange(len(volumes))
    summed_volumes, summed_lengths = np.r_[0, np.cumsum(volumes)], np.r_[0, np.cumsum(lengths)]

    def over(starts, ends):
        return np.sqrt((summed_volumes[ends] - summed_volumes[starts])
                       / (np.pi * (summed_lengths[ends] - summed_lengths[starts])))

    starts, ends = np.maximum(index - 1, 0), np.minimum(index + 2, len(volumes))
    radii = over(starts, ends)
    starts = np.minimum(starts, np.searchsorted(centres, centres - radii))
    ends = np.maximum(ends, np.searchsorted(centres, centres + radii, side='right'))
    return over(starts, ends)


_HEMISPHERE = 2 * np.pi / 3          # a hemisphere's volume over its radius cubed


def _cap_samples(base_depth_m, base_radius_m, volume_m3, direction):
    """Sphere segment from its base (depth, radius) to its tip; direction +1 down, -1 up; base excluded."""
    length = float(cap_length_m(volume_m3, base_radius_m))
    sphere = (base_radius_m ** 2 + length ** 2) / (2 * length)
    heights = np.linspace(0, length, CAP_SAMPLES + 1)[1:]
    from_centre = heights - (length - sphere)                       # along the axis, from the sphere centre
    radii = np.sqrt(np.maximum(sphere ** 2 - from_centre ** 2, 0))
    depths = base_depth_m + direction * heights
    order = slice(None) if direction > 0 else slice(None, None, -1)
    return depths[order], radii[order]


@dataclass
class JetSolution:
    """The thread hanging from the contact, the pieces falling below it, and the pieces shed past the solved
    depth (with the time they left)."""
    time_s: float
    thread: Piece
    falling: list = field(default_factory=list)
    shed: list = field(default_factory=list)
    steps: int = 0


class _Disturbance:
    """Smooth random relative speed noise at the contact: random-phase modes over a band, unit RMS."""

    def __init__(self, seed):
        rng = np.random.default_rng(seed)
        low, high = DISTURBANCE_BAND_HZ
        self.frequencies_hz = np.exp(rng.uniform(np.log(low), np.log(high), DISTURBANCE_MODES))
        self.phases = rng.uniform(0, 2 * np.pi, DISTURBANCE_MODES)
        self.amplitudes = rng.rayleigh(1.0, DISTURBANCE_MODES)
        self.amplitudes *= np.sqrt(2.0 / np.sum(self.amplitudes ** 2))

    def __call__(self, time_s):
        return float(np.sum(self.amplitudes * np.sin(2 * np.pi * self.frequencies_hz * time_s + self.phases)))


@dataclass
class _Topology:
    ends: tuple
    cap: np.ndarray
    single: np.ndarray
    bottom_caps: np.ndarray
    top_bases: np.ndarray
    pairs: np.ndarray
    hanging: np.ndarray
    rising: np.ndarray
    dynamic: np.ndarray
    left_body: np.ndarray
    right_body: np.ndarray
    cap_neighbours: np.ndarray


class SlenderJet:
    """The state of one thread and its pieces, advanced in time by `run`."""

    def __init__(self, conditions):
        self.conditions = conditions
        radius_m = conditions.contact_radius_m
        self.inflow_m_s = conditions.flow_m3_s / (np.pi * radius_m ** 2)
        self.disturbance = (_Disturbance(conditions.seed) if conditions.forcing_hz <= 0
                            else lambda time_s: np.sqrt(2) * np.sin(2 * np.pi * conditions.forcing_hz * time_s))
        self.pulse_phase = np.random.default_rng(conditions.seed + 1).uniform(0, 2 * np.pi)
        count = max(4, int(np.ceil(radius_m / LONGEST_ELEMENT_M)))
        self.depths_m = np.linspace(0, radius_m, count + 1)                 # a short column to start from
        self.speeds_m_s = np.full(count + 1, self.inflow_m_s)
        self.volumes_m3 = np.pi * radius_m ** 2 * np.diff(self.depths_m)
        self.joined = np.ones(count, dtype=bool)                           # False: a gap between two pieces
        self.time_s = 0.0
        self.steps = 0
        self.shed = []
        self._ends_cache = None
        self._joined_snapshot = None
        self._topology_cache = None
        self._tracking_momentum = False
        self._momentum_before = None

    # -- structure ---------------------------------------------------------------------------------------
    def _ends(self):
        """Element masks: the top and the bottom element of each piece, and the caps among them."""
        if self._ends_cache is None:
            if not np.array_equal(self._joined_snapshot, self.joined):
                self._joined_snapshot = self.joined.copy()
                self._topology_cache = None
            self._ends_cache = (self._find_ends() if self._topology_cache is None
                                else self._topology_cache.ends)
        return self._ends_cache

    def _find_ends(self):
        joined = self.joined
        index = np.arange(len(joined))
        previous = np.concatenate(([True], joined[:-1]))
        following = np.concatenate((joined[1:], [False]))
        top = joined & (index > 0) & ~previous
        bottom = joined & ~following
        attached_end = np.zeros(len(joined), dtype=bool)
        if not joined[1:2].any():                     # the thread is element 0 alone: no cap, a free end
            attached_end[0] = True
        caps = (top | bottom) & ~attached_end
        caps[0] = False
        return top, bottom, caps

    def _topology(self):
        ends = self._ends()
        if self._topology_cache is None:
            top, bottom, caps = ends
            cap = np.flatnonzero(caps)
            single = top[cap] & bottom[cap]
            hanging = cap[bottom[cap] & ~top[cap]]
            rising = cap[top[cap] & ~bottom[cap]]
            pair_mask = (rising + 1 < len(bottom)) & bottom[np.minimum(rising + 1, len(bottom) - 1)]
            dynamic = self.joined & ~caps
            self._topology_cache = _Topology(
                ends, cap, cap[single], hanging, rising + 1, rising[pair_mask],
                hanging[~top[hanging - 1]], rising[~pair_mask], dynamic,
                np.r_[True, dynamic[:-1]], np.r_[dynamic[1:], False],
                np.clip(np.where(bottom[cap], cap - 1, cap + 1), 0, len(top) - 1))
        return self._topology_cache

    def _body_radii(self):
        joined = self.joined
        lengths = np.where(joined, np.maximum(np.diff(self.depths_m), 1e-12), 1.0)
        return lengths, np.where(joined, np.sqrt(self.volumes_m3 / (np.pi * lengths)), 0.0)

    def _cap_radii(self, topology):
        """Base radius of each cap, from its neighbour or from the volume of a round piece."""
        _, radii = self._body_radii()
        cap_radii = radii.copy()
        top, bottom, _ = topology.ends
        cap, neighbour = topology.cap, topology.cap_neighbours
        single = top[cap] & bottom[cap]
        dynamic, volumes = topology.dynamic, self.volumes_m3
        own = volumes[cap]
        cap_radii[cap] = np.where(single, sphere_radius_m(own),
                                  np.where(dynamic[neighbour], radii[neighbour],
                                           sphere_radius_m(own + volumes[neighbour])))   # two caps: one sphere
        return cap_radii

    def _node_volumes(self):
        """The water each node carries: half of each dynamic element beside it; a cap rides on its base node;
        a one-element piece is shared by its two nodes."""
        volumes = self.volumes_m3
        node_volumes = np.zeros(len(self.depths_m))
        topology = self._topology()
        top, bottom, caps = topology.ends
        shared = np.where(topology.dynamic | (caps & top & bottom), volumes / 2, 0.0)
        node_volumes[:-1] += shared
        node_volumes[1:] += shared
        base_of_bottom, base_of_top = topology.bottom_caps, topology.top_bases
        np.add.at(node_volumes, base_of_bottom, volumes[base_of_bottom])
        np.add.at(node_volumes, base_of_top, volumes[base_of_top - 1])
        return node_volumes

    def _piece_momenta(self, bounds, node_volumes=None):
        """(momentum, volume) of the water between each pair of node bounds, on the solver's node masses."""
        if node_volumes is None:
            node_volumes = self._node_volumes()
        return [(float(np.dot(node_volumes[first:last], self.speeds_m_s[first:last])),
                 float(node_volumes[first:last].sum())) for first, last in zip(bounds[:-1], bounds[1:])]

    def _piece_bounds(self):
        return np.r_[0, np.flatnonzero(~self.joined) + 1, len(self.depths_m)]

    def _before_remesh_write(self):
        if self._tracking_momentum and self._momentum_before is None:
            bounds = self._piece_bounds()
            self._momentum_before = bounds, len(self.depths_m), self._piece_momenta(bounds)

    def _keeping_momentum(self, change):
        """Run a remeshing change, then shift each piece's speeds evenly so it keeps the momentum it had.
        Moving water between nodes (a removed node, a cap that takes over its neighbour's water) otherwise
        hands a small piece a speed it never had."""
        self._tracking_momentum = True
        try:
            change()
        finally:
            snapshot, self._momentum_before = self._momentum_before, None
            self._tracking_momentum = False
        if snapshot is None:
            return
        bounds, node_count, before = snapshot
        self._ends_cache = None
        if len(self.depths_m) != node_count:          # nodes added or removed, pieces kept: bounds by piece order
            bounds = self._piece_bounds()
        if len(bounds) != len(before) + 1:
            return
        for (first, last), (momentum, _), (now, volume) in zip(zip(bounds[:-1], bounds[1:]), before,
                                                               self._piece_momenta(bounds)):
            if volume > 0:
                self.speeds_m_s[first:last] += (momentum - now) / volume

    # -- forces ------------------------------------------------------------------------------------------
    def _accelerations(self):
        """Node accelerations, the largest stable time step, and the element radii."""
        topology = self._topology()
        dynamic = topology.dynamic
        lengths, radii = self._body_radii()
        depths, volumes = self.depths_m, self.volumes_m3
        centres = .5 * (depths[1:] + depths[:-1])
        left_ok, right_ok = topology.left_body, topology.right_body
        # neighbours for the slope and bend; beside a cap or a gap the profile is mirrored (zero slope)
        left_radii = np.where(left_ok, np.concatenate(([self.conditions.contact_radius_m], radii[:-1])), radii)
        left_centres = np.where(left_ok, np.concatenate((depths[:1], centres[:-1])), centres - lengths)
        right_radii = np.where(right_ok, np.concatenate((radii[1:], [0.0])), radii)
        right_centres = np.where(right_ok, np.concatenate((centres[1:], [0.0])), centres + lengths)
        left_gap = np.maximum(centres - left_centres, 1e-12)
        right_gap = np.maximum(right_centres - centres, 1e-12)
        span = left_gap + right_gap
        slope = ((right_radii - radii) * left_gap / (right_gap * span)
                 + (radii - left_radii) * right_gap / (left_gap * span))
        bend = 2 * ((right_radii - radii) / right_gap - (radii - left_radii) / left_gap) / span
        root = np.sqrt(1 + slope ** 2)
        safe_radii = np.maximum(radii, 1e-12)
        curvature = 1 / (safe_radii * root) - bend / root ** 3
        stretching = np.diff(self.speeds_m_s) / lengths
        tension = (np.pi * radii ** 2 * (-SURFACE_TENSION_N_M * curvature + 3 * VISCOSITY_PA_S * stretching)
                   + 2 * np.pi * SURFACE_TENSION_N_M * radii / root)
        tension = np.where(dynamic, tension, 0.0)
        force = np.zeros(len(depths))
        force[:-1] += tension
        force[1:] -= tension
        node_volumes = self._node_volumes()
        accelerations = force / (DENSITY_KG_M3 * np.maximum(node_volumes, 1e-18)) + self.conditions.gravity_m_s2
        capillary = np.sqrt(DENSITY_KG_M3 * lengths ** 4 / (SURFACE_TENSION_N_M * safe_radii))
        viscous = DENSITY_KG_M3 * lengths ** 2 / (6 * VISCOSITY_PA_S)
        limit = np.min(np.where(dynamic, np.minimum(capillary, viscous), np.inf), initial=1e-3)
        return accelerations, TIME_STEP_SAFETY * limit, radii

    def _place_caps(self):
        """Tip nodes follow their cap's base; the cap's height comes from its volume and base radius."""
        topology = self._topology()
        if not len(topology.cap):
            return
        cap_radii = self._cap_radii(topology)
        single = topology.single
        depths, speeds, volumes = self.depths_m, self.speeds_m_s, self.volumes_m3
        centres = .5 * (depths[single] + depths[single + 1])
        mean_speeds = .5 * (speeds[single] + speeds[single + 1])
        self._before_remesh_write()
        depths[single], depths[single + 1] = centres - cap_radii[single], centres + cap_radii[single]
        speeds[single], speeds[single + 1] = mean_speeds, mean_speeds
        # A two-element piece is two caps on one base, each sizing the other: held as a sphere, as a single
        # element is, or it collapses into a disc that a merge then carries into the thread.
        pairs, rising, hanging = topology.pairs, topology.rising, topology.hanging
        totals = volumes[pairs] + volumes[pairs + 1]
        radii = sphere_radius_m(totals)
        volumes[pairs], volumes[pairs + 1] = totals / 2, totals / 2
        centres = depths[pairs + 1]
        depths[pairs], depths[pairs + 2] = centres - radii, centres + radii
        speeds[pairs] = speeds[pairs + 2] = speeds[pairs + 1]       # both caps ride on their base: its speed is the drop's
        depths[hanging + 1] = depths[hanging] + cap_length_m(volumes[hanging], cap_radii[hanging])
        speeds[hanging + 1] = speeds[hanging]
        depths[rising] = depths[rising + 1] - cap_length_m(volumes[rising], cap_radii[rising])
        speeds[rising] = speeds[rising + 1]

    # -- one step ----------------------------------------------------------------------------------------
    def _step(self, longest_step_s):
        accelerations, step_s, _ = self._accelerations()
        step_s = min(step_s, longest_step_s)
        self.speeds_m_s += accelerations * step_s
        conditions = self.conditions
        surge = 1 + conditions.pulse * np.sin(2 * np.pi * conditions.pulse_hz * self.time_s + self.pulse_phase)
        self.speeds_m_s[0] = self.inflow_m_s * surge * (1 + conditions.disturbance * self.disturbance(self.time_s))
        self.depths_m += self.speeds_m_s * step_s
        self.depths_m[0] = 0.0
        self.volumes_m3[0] += conditions.flow_m3_s * (self.speeds_m_s[0] / self.inflow_m_s) * step_s
        self._place_caps()
        self.time_s += step_s
        self.steps += 1
        return step_s

    # -- topology ----------------------------------------------------------------------------------------
    def _target_lengths(self, radii):
        return np.clip(ELEMENT_LENGTH_IN_RADII * radii, SHORTEST_ELEMENT_M, LONGEST_ELEMENT_M)

    def _split_long(self):
        _, _, caps = self._ends()
        _, radii = self._body_radii()
        lengths = np.diff(self.depths_m)
        split = np.flatnonzero(self.joined & ~caps & (lengths > 2 * self._target_lengths(radii)))
        if not len(split):
            return
        middles = .5 * (self.depths_m[split] + self.depths_m[split + 1])
        speeds = .5 * (self.speeds_m_s[split] + self.speeds_m_s[split + 1])
        self._before_remesh_write()
        self.volumes_m3[split] /= 2
        self.depths_m = np.insert(self.depths_m, split + 1, middles)
        self.speeds_m_s = np.insert(self.speeds_m_s, split + 1, speeds)
        self.volumes_m3 = np.insert(self.volumes_m3, split + 1, self.volumes_m3[split])
        self.joined = np.insert(self.joined, split + 1, True)

    def _merge_short(self):
        """Merge each element shorter than half its target into its shorter neighbour by removing the node
        between them (a neighbouring cap swells: the bulb gathers the retracting thread)."""
        _, _, caps = self._ends()
        _, radii = self._body_radii()
        lengths = np.diff(self.depths_m)
        target = self._target_lengths(radii)
        joined = self.joined
        nodes = []
        for element in np.flatnonzero(joined & ~caps & (lengths < .5 * target)):
            above = element > 1 and joined[element - 1]
            below = element + 1 < len(joined) and joined[element + 1]
            if above and (not below or lengths[element - 1] <= lengths[element + 1]):
                node = element
            elif below:
                node = element + 1
            else:
                continue
            if not nodes or node > nodes[-1] + 1:
                nodes.append(node)
        if not nodes:
            return
        nodes = np.array(nodes)
        self._before_remesh_write()
        self.volumes_m3[nodes - 1] += self.volumes_m3[nodes]
        self.depths_m = np.delete(self.depths_m, nodes)
        self.speeds_m_s = np.delete(self.speeds_m_s, nodes)
        self.volumes_m3 = np.delete(self.volumes_m3, nodes)
        self.joined = np.delete(self.joined, nodes)

    def _pinch(self):
        """Break necks thinner than PINCH_RADIUS_M between two joined neighbours; their water goes to them."""
        _, _, caps = self._ends()
        _, radii = self._body_radii()
        interior = self.joined & ~caps & np.r_[False, self.joined[:-1]] & np.r_[self.joined[1:], False]
        for neck in np.flatnonzero(interior & (radii < PINCH_RADIUS_M)):
            if neck == 0 or not (self.joined[neck] and self.joined[neck - 1] and self.joined[neck + 1]):
                continue
            self._before_remesh_write()
            self.volumes_m3[neck - 1] += self.volumes_m3[neck] / 2
            self.volumes_m3[neck + 1] += self.volumes_m3[neck] / 2
            self.volumes_m3[neck] = 0.0
            self.joined[neck] = False

    def _coalesce(self):
        """The thread's end merges with a piece it catches into one node (momentum kept). Two falling pieces
        that meet fall on together but apart: in 3D a column's drops are a millimetre or so off its axis, so
        a catch-up grazes or bounces off rather than merging, and merging every one builds drops several
        times the thread's width. Tips moving apart, as just after a pinch-off, stay apart."""
        gaps = np.flatnonzero(~self.joined)
        closing = self.speeds_m_s[gaps] > self.speeds_m_s[gaps + 1]
        meeting = gaps[(np.diff(self.depths_m)[gaps] < MERGE_GAP_M) & closing]
        if not len(meeting):
            return
        self._fall_together(meeting[meeting != gaps[0]])
        if meeting[0] == gaps[0]:
            drop_end = gaps[1] + 1 if len(gaps) > 1 else len(self.depths_m)
            self._merge_thread_at(gaps[0], drop_end)

    def _merge_thread_at(self, gap, drop_end):
        """Join the thread to its caught drop, keeping their combined momentum and the prescribed inlet speed."""
        node_volumes = self._node_volumes()
        momentum = np.dot(node_volumes[:drop_end], self.speeds_m_s[:drop_end])
        junction = slice(gap, gap + 2)
        junction_volume = node_volumes[junction].sum()
        if junction_volume > 0:
            self.speeds_m_s[gap] = np.dot(node_volumes[junction], self.speeds_m_s[junction]) / junction_volume
        self.depths_m[gap] = .5 * (self.depths_m[gap] + self.depths_m[gap + 1])
        self.depths_m = np.delete(self.depths_m, gap + 1)
        self.speeds_m_s = np.delete(self.speeds_m_s, gap + 1)
        self.volumes_m3 = np.delete(self.volumes_m3, gap)
        self.joined = np.delete(self.joined, gap)
        self._ends_cache = None
        merged = slice(0, drop_end - 1)
        free_nodes = slice(1, drop_end - 1)
        node_volumes = self._node_volumes()
        current = np.dot(node_volumes[merged], self.speeds_m_s[merged])
        self.speeds_m_s[free_nodes] += (momentum - current) / node_volumes[free_nodes].sum()

    def _fall_together(self, meeting):
        """The two pieces at each meeting gap take their common speed (momentum kept), each shifted evenly."""
        if not len(meeting):
            return
        bounds = self._piece_bounds()
        node_volumes = self._node_volumes()
        for gap in meeting:
            upper = int(np.searchsorted(bounds, gap, side='right')) - 1         # the piece ending at node gap
            momenta = self._piece_momenta(bounds[upper:upper + 3], node_volumes)
            common = sum(momentum for momentum, _ in momenta) / max(sum(volume for _, volume in momenta), 1e-18)
            for piece, (momentum, volume) in enumerate(momenta):
                if volume > 0:
                    first, last = bounds[upper + piece], bounds[upper + piece + 1]
                    self.speeds_m_s[first:last] += common - momentum / volume

    def _shed_below(self, depth_m):
        """Pieces whose top has passed depth_m leave the solution (they keep falling freely)."""
        gaps = np.flatnonzero(~self.joined)
        while len(gaps):
            top = gaps[-1] + 1
            if self.depths_m[top] < depth_m:
                break
            piece = Piece(self.depths_m[top:].copy(), self.speeds_m_s[top:].copy(),
                          self.volumes_m3[top:].copy(), False, self.time_s)
            lengths_m = np.diff(piece.depths_m)
            if np.any(lengths_m <= 0):
                # A cap can cross its base during remeshing. Keep the shed drop's centre and mass intact.
                centre_m = piece.centre_m
                piece.depths_m[1:] = piece.depths_m[0] + np.cumsum(np.maximum(lengths_m, 1e-12))
                piece.depths_m += centre_m - piece.centre_m
            self.shed.append(piece)
            self.depths_m = self.depths_m[:top]
            self.speeds_m_s = self.speeds_m_s[:top]
            self.volumes_m3 = self.volumes_m3[:top - 1]
            self.joined = self.joined[:top - 1]
            gaps = gaps[:-1]

    def _cut_thread_at(self, depth_m):
        """A thread still whole at depth_m is cut there: below it the water is solved no further."""
        if not self.joined.all() or self.depths_m[-1] < depth_m:
            return
        element = int(np.searchsorted(self.depths_m, depth_m)) - 1
        if 0 < element < len(self.joined) - 1:
            self._before_remesh_write()
            self.volumes_m3[element - 1] += self.volumes_m3[element] / 2
            self.volumes_m3[element + 1] += self.volumes_m3[element] / 2
            self.volumes_m3[element] = 0.0
            self.joined[element] = False

    def _limit_caps(self):
        """A cap holds at most a sphere segment CAP_HEIGHT_IN_RADII high on its base; the rest becomes a free
        element of the base's radius between the base and the cap, so gravity and surface tension shape a
        swelling bulb rather than a rigid cap."""
        top, bottom, caps = self._ends()
        cap_radii = self._cap_radii(self._topology())
        height = CAP_HEIGHT_IN_RADII * cap_radii
        hemispheres = np.pi * height * (3 * cap_radii ** 2 + height ** 2) / 6
        extra = self.volumes_m3 - hemispheres
        lengths = np.minimum(extra / (np.pi * np.maximum(cap_radii, 1e-12) ** 2), LONGEST_CAP_GROWTH_M)
        grow = caps & ~(top & bottom) & (lengths > 2 * SHORTEST_ELEMENT_M)
        for element in np.flatnonzero(grow)[::-1]:
            if bottom[element] and self.joined[element - 1]:
                base = element                                            # node between the body and the cap
                depth, at = self.depths_m[base] + lengths[element], element + 1
                new_index = element
            elif top[element] and element + 1 < len(self.joined) and self.joined[element + 1]:
                base = element + 1
                depth, at = self.depths_m[base] - lengths[element], element + 1
                new_index = element + 1
            else:
                continue
            self._before_remesh_write()
            self.volumes_m3[element] = hemispheres[element]
            self.depths_m = np.insert(self.depths_m, at, depth)
            self.speeds_m_s = np.insert(self.speeds_m_s, at, self.speeds_m_s[base])
            self.volumes_m3 = np.insert(self.volumes_m3, new_index, extra[element])
            self.joined = np.insert(self.joined, new_index, True)

    def _remesh(self, solved_depth_m):
        """Topology changes, each keeping every piece's momentum; coalescing keeps it by itself and shedding
        only removes pieces."""
        for change, kept_by_itself in ((self._pinch, False), (self._coalesce, True), (self._limit_caps, False),
                                       (self._split_long, False), (self._merge_short, False),
                                       (lambda: self._cut_thread_at(solved_depth_m), False),
                                       (lambda: self._shed_below(solved_depth_m), True), (self._place_caps, False)):
            if kept_by_itself:
                change()
                self._ends_cache = None
            else:
                self._keeping_momentum(change)

    # -- public ------------------------------------------------------------------------------------------
    def run(self, until_s, solved_depth_m=0.6):
        """Advance to until_s; water past solved_depth_m below the contact is shed."""
        while self.time_s < until_s:
            self._step(until_s - self.time_s)
            if self.steps % REMESH_EVERY_STEPS == 0:
                self._remesh(solved_depth_m)
        return self.solution()

    def pieces(self):
        """The thread (attached to the contact) and the falling pieces below it, top to bottom."""
        bounds = np.r_[0, np.flatnonzero(~self.joined) + 1, len(self.depths_m)]
        found = []
        for first, last in zip(bounds[:-1], bounds[1:]):
            if last - first < 2:
                continue
            found.append(Piece(self.depths_m[first:last].copy(), self.speeds_m_s[first:last].copy(),
                               self.volumes_m3[first:last - 1].copy(), first == 0, self.time_s))
        return found

    def solution(self):
        found = self.pieces()
        return JetSolution(self.time_s, found[0], found[1:], list(self.shed), self.steps)


def solve(conditions, duration_s, solved_depth_m=0.6):
    """Solve one thread from a short column at the contact for duration_s."""
    return SlenderJet(conditions).run(duration_s, solved_depth_m)


def solve_many(jobs, workers=0):
    """Solve threads in parallel worker processes; jobs are (JetConditions, duration_s, solved_depth_m).
    Returns the JetSolutions in job order. workers 0: all cores but one. Negative counts are invalid.
    Each job is its own process, started as soon as a core is free (longest simulated time first): a
    thread's cost depends on its flow and contact as much as on its duration, so jobs dealt out in advance
    leave cores idle behind the slowest share."""
    if workers < 0:
        raise ValueError('solve_workers must be zero or positive')
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    waiting = sorted(range(len(jobs)), key=lambda index: jobs[index][1])      # popped from the end: longest first
    scripts = Path(__file__).resolve().parents[2]
    results = [None] * len(jobs)
    with tempfile.TemporaryDirectory(prefix='slender-jet-') as folder:
        running = {}
        try:
            while waiting or running:
                while waiting and len(running) < workers:
                    index = waiting.pop()
                    inbox, outbox = Path(folder) / f'job-{index}.pickle', Path(folder) / f'solved-{index}.pickle'
                    inbox.write_bytes(pickle.dumps([jobs[index]]))
                    command = [sys.executable, '-m', 'materials.water.slender_jet', str(inbox), str(outbox)]
                    running[index] = (outbox, subprocess.Popen(command, cwd=scripts))
                for index, (outbox, process) in list(running.items()):
                    if process.poll() is None:
                        continue
                    if process.returncode != 0:
                        raise RuntimeError(f'slender_jet worker for job {index} failed (exit {process.returncode})')
                    results[index] = pickle.loads(outbox.read_bytes())[0]
                    del running[index]
                if running:
                    time.sleep(WORKER_POLL_S)
        finally:
            for _, process in running.values():
                if process.poll() is None:
                    process.terminate()
            for _, process in running.values():
                process.wait()
    return results


if __name__ == '__main__':                 # a solve_many worker: solve the pickled jobs in order
    from materials.water import slender_jet    # the package's classes, not __main__'s, go into the pickle
    inbox, outbox = (Path(argument) for argument in sys.argv[1:3])
    solved = [slender_jet.solve(conditions, duration_s, solved_depth_m)
              for conditions, duration_s, solved_depth_m in pickle.loads(inbox.read_bytes())]
    outbox.write_bytes(pickle.dumps(solved))
