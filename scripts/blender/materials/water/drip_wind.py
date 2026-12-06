"""Wind and throw on the water below an edge (references/materials/water/water-edge-drips.md §4.5).

Each drip column has its own exposure: sheltered by a post or a lap it falls plumb; in the open the breeze
and its gusts push it sideways. Water at a depth d below the contact left it t = sqrt(2 d / g) ago and has
been dragged towards the wind's speed w since, with the response time tau of a few-mm drop or thread:

    drift = w (t - tau (1 - exp(-t / tau))),    sideways speed = w (1 - exp(-t / tau)).

The wind each parcel felt is the gust at the middle of its fall, so a column bends where the gusts
changed while it fell. Water on the surface (above `start_depth_m`) does not move.

Throw: water leaves the edge with a little sideways speed u of its own (the gathering flow's run, mostly
lost in the wrap), so a column is a parabola, drift = u t: bent most near the edge, straighter below.
"""
import numpy as np

from materials.water.ballistic_sheet import GRAVITY_M_S2
from materials.water.drip_sites import site_rng
from materials.water.seeded_noise import clustered_noise

RESPONSE_S = 0.6                     # drag response time of a 2-5 mm drop or thread (its terminal speed / g)
GUST_TIMES_S = (0.15, 0.6)           # gusts change over this span of time


class ColumnWind:
    """The wind one drip column feels: its mean velocity (x, y) and its gusts."""

    def __init__(self, velocity_m_s, gust, seed, start_depth_m, throw_m_s=(0.0, 0.0)):
        self.velocity_m_s = np.asarray(velocity_m_s, dtype=float)
        self.throw_m_s = np.asarray(throw_m_s, dtype=float)
        self.gust, self.seed, self.start_depth_m = gust, seed, start_depth_m

    def _felt(self, depths_m):
        fall_s = np.sqrt(2 * np.maximum(np.asarray(depths_m, dtype=float) - self.start_depth_m, 0) / GRAVITY_M_S2)
        strength = 1 + self.gust * clustered_noise(-fall_s / 2, self.seed, *GUST_TIMES_S)
        return fall_s, strength[..., None] * self.velocity_m_s

    def drift_m(self, depths_m):
        """(n, 2) sideways offset of the water at each depth below the contact."""
        fall_s, wind = self._felt(depths_m)
        return (wind * (fall_s - RESPONSE_S * (1 - np.exp(-fall_s / RESPONSE_S)))[..., None]
                + self.throw_m_s * fall_s[..., None])

    def speed_m_s(self, depths_m):
        """(n, 2) sideways speed of the water at each depth."""
        fall_s, wind = self._felt(depths_m)
        return wind * (1 - np.exp(-fall_s / RESPONSE_S))[..., None] + self.throw_m_s * (fall_s > 0)[..., None]


def column_winds(sites, params, rng, outward):
    """One ColumnWind per site: a speed drawn from `wind_m_s` (uniform), a direction about
    `wind_direction_deg`, and a throw off the edge drawn from `throw_m_s` (uniform) about the `outward`
    direction in plan; the water above the cone's height stays on the surface."""
    wind_seed = int(rng.integers(0, 2**63, dtype=np.int64))
    outward_deg = np.rad2deg(np.arctan2(outward[1], outward[0]))
    winds = []
    for site in sites:
        wind_rng = site_rng(wind_seed, site, 0)
        throw_rng = site_rng(params.seed, site, 7)
        throw_angle = np.deg2rad(outward_deg + throw_rng.uniform(-1, 1) * params.throw_spread_deg)
        throw = throw_rng.uniform(*params.throw_m_s) * np.array([np.cos(throw_angle), np.sin(throw_angle)])
        angle = np.deg2rad(params.wind_direction_deg + wind_rng.normal(0, params.wind_direction_spread_deg))
        speed = wind_rng.uniform(*params.wind_m_s)
        winds.append(ColumnWind(speed * np.array([np.cos(angle), np.sin(angle)]), params.wind_gust,
                                int(wind_rng.integers(0, 2 ** 31)),
                                params.cone_height_in_contact_radii * site.contact_radius_m, throw))
    return winds
