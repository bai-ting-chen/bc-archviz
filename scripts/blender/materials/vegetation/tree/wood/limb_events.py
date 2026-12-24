"""What happened where on the wood: limbs that leave it, and the sites of branches that were shed long ago."""
from typing import NamedTuple

import numpy as np

from materials.vegetation.tree.wood.joint_shape import rims
from materials.vegetation.tree.wood.picture_fitting import smoothstep
from materials.vegetation.tree.wood.ridge_count import profile

STATIONS = 96
FORK = .25, .5                          # limb against parent width, right at the joint: from a mere branch to a full fork
STUB = 4.                               # length of a limb against its width up to which it is a stub, if nothing grows on it
STEEPEST = .35                          # sine of the angle between a limb and its parent, at least
THICKER = 1.1                           # how much thicker than a separate limb its parent is at least
SITE_CLEARANCE = 1.5                    # of the widths of two events, so that sites keep away from limbs
# From photographs of trunks, all against the width of the wood they are on.
LARGE_SITES, SMALL_SITES = ((1.2, 4.), (.25, .4)), ((.6, 2.), (.08, .15))       # distance along the limb, and width
LEDGE_LIMBS, LEDGE_SPAN = (2, .15), .7  # limbs that make a ring: how many, how wide; and within what length of the parent


class Event(NamedTuple):
    """A limb that leaves its parent, or the site of an old branch, which has the first four values only."""
    limb: float                         # name of the wood it is on
    around: float                       # share of a turn
    along_m: float
    width_m: float
    fork: float = 0.                    # 0 for a branch or a stub, 1 for a full fork, between them by thickness
    crotch: float = None                # place round of the fold above the limb
    crotch_m: float = None              # and along
    lowest_m: float = None              # along, at the lowest edge
    fold: np.ndarray = None             # points in the fold above the limb


class Unrolled:
    """One limb laid flat: how far round (a share of a turn), how far along in metres from its base, and its girth."""

    def __init__(self, points, faces, chosen, maxtree_v, wrap, girth_m):
        self.vertices, local = np.unique(faces[chosen], return_inverse=True)
        self.local = local.reshape(-1, 3)
        corner = self.local.ravel()
        count = np.bincount(corner)
        winding = np.bincount(corner, np.cos(2*np.pi*wrap[chosen]).ravel())+1j*np.bincount(corner, np.sin(2*np.pi*wrap[chosen]).ravel())
        self.closed = np.ptp(wrap[chosen]) > .9
        self.around = np.angle(winding)/(2*np.pi) % 1
        self.girth_m = np.bincount(corner, girth_m[chosen].ravel())/count
        self.width_m = np.median(self.girth_m)/np.pi
        v = np.bincount(corner, maxtree_v[chosen].ravel())/count
        triangle = points[faces[chosen]]
        first, second = triangle[:, 1]-triangle[:, 0], triangle[:, 2]-triangle[:, 0]
        normal = np.cross(first, second)
        step, other = (maxtree_v[chosen][:, i, None]-maxtree_v[chosen][:, 0, None] for i in (1, 2))
        gradient = (np.cross(second, normal)*step+np.cross(normal, first)*other)/np.maximum((normal**2).sum(1), 1e-18)[:, None]
        metres = 1/np.maximum(np.linalg.norm(gradient, axis=1), 1e-3)
        stations = np.linspace(v.min(), v.max()+1e-6, STATIONS)
        rate = profile(maxtree_v[chosen].mean(1), metres, stations)
        length_m = np.r_[0, np.cumsum((rate[1:]+rate[:-1])/2*np.diff(stations))]
        self.along_m, self.length_m = np.interp(v, stations, length_m), length_m[-1]

    def across_m(self, around):
        return ((self.around-around+.5) % 1-.5)*self.girth_m

    def place_of(self, rows):
        """Mean place of some of its points."""
        return np.angle(np.exp(2j*np.pi*self.around[rows]).mean())/(2*np.pi) % 1, self.along_m[rows].mean()


def live_events(points, faces, islands, girth_m, contacts, limbs):
    """Where limbs leave: those with a rim in common with their parent, and the contacts, which are skins of their own."""
    events = []
    names = np.array(list(limbs))
    joints = rims(faces, islands, girth_m.mean(1))
    bearing = {parent for *_, parent in joints}          # limbs that carry limbs: the vendor builds some in several short pieces
    for rim, width_m, ratio, child, _ in joints:
        stub = child not in bearing and (child not in limbs or limbs[child].length_m < STUB*limbs[child].width_m)
        parents = [n for n in names if np.isin(rim, limbs[n].vertices).mean() > .6]
        if not parents:                     # its parent has no full turn, so no places either
            continue
        parent = limbs[max(parents)]        # the thickest wood that shares the rim
        rows = np.flatnonzero(np.isin(parent.vertices, rim))
        by_height, fifth = rows[np.argsort(points[parent.vertices[rows], 2])], max(2, len(rows)//5)
        events.append(Event(max(parents), *parent.place_of(rows), width_m, (not stub)*smoothstep(ratio, *FORK), *parent.place_of(by_height[-fifth:]),
                            parent.along_m[by_height[:fifth]].mean(), points[parent.vertices[by_height[-len(rows)//2:]]]))
    for origin, axis, radius_m in contacts:
        def nearest(name, place):
            away_m = np.linalg.norm(points[limbs[name].vertices]-place, axis=1)
            return np.argmin(away_m), away_m.min()

        hosts = [n for n in names if limbs[n].width_m > THICKER*2*radius_m] or [names.max()]
        owner = min(hosts, key=lambda n: nearest(n, origin)[1])
        host = limbs[owner]
        half_m = radius_m/max(np.hypot(*axis[:2]), STEEPEST)        # a limb that rises steeply cuts a long oval from its parent
        side, crotch, low = (nearest(owner, origin+[0, 0, up_m])[0] for up_m in (0, half_m, -half_m))
        events.append(Event(owner, *host.place_of([side]), 2*radius_m, smoothstep(2*np.pi*radius_m/host.girth_m[side], *FORK), *host.place_of([crotch]),
                            host.along_m[low], points[host.vertices[[crotch]]]))
    return events


def ledges(limb, live):
    """Heights along the limb below which a ring of limbs leaves it."""
    found, along = [], sorted(e.along_m-e.width_m/2 for e in live if e.width_m > LEDGE_LIMBS[1]*limb.width_m)
    while along:
        ring = [a for a in along if a-along[0] < LEDGE_SPAN*limb.width_m]
        if len(ring) >= LEDGE_LIMBS[0]:
            found.append(ring[0])
        along = along[len(ring):]
    return found


def old_sites(name, limb, events, random):
    """Places where branches were shed long ago: a few large ones, more small ones, at uneven steps up the limb, turned at
    random and clear of living limbs."""
    sites = []
    for step, width in (LARGE_SITES, SMALL_SITES):
        along_m, column = random.uniform(.3, step[1])*limb.width_m, None
        while along_m < limb.length_m-.3*limb.width_m:
            width_m = random.uniform(*width)*limb.width_m
            for _ in range(12):
                # Branches often stood above one another: half of the sites keep to the column of the last one.
                around = random.random() if column is None or random.random() < .5 else (column+random.normal(0, .03)) % 1
                taken = [np.hypot(((around-e.around+.5) % 1-.5)*limb.width_m*np.pi, along_m-e.along_m) < SITE_CLEARANCE*(e.width_m+width_m)/2
                         for e in events+sites if e.limb == name]
                if not any(taken):
                    sites.append(Event(name, around, along_m, width_m))
                    column = around
                    break
            along_m += random.uniform(*step)*limb.width_m
    return sites


def large(event, limb):
    """Whether a lost branch was large against the limb it stood on."""
    return event.width_m > LARGE_SITES[1][0]*limb.width_m
