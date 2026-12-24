"""Say where on the wood the bark has a reason to differ. Everything follows from the tree's own shape and one seed; the shader decides what
a place looks like. Point attributes, 0 to 1 unless said otherwise:

- "bark-event": how near the closest limb or site of an old branch is, 1 at its edge
- "bark-loose": loose, coarse bark below some events; "bark-worn": worn or healed strips; "bark-ledge": level folds below a ring of limbs
- "bark-saddle": small crumbled blocks below a fork and above a limb; "bark-crotch": the fold above every limb
- "bark-under-limb": right below a limb and in the corner above it; "bark-contact": how deep a point lies in the fold of a joint
- "bark-runoff": narrow runs of water down from crotches and old wounds
- "bark-underside", "bark-upside": lower and upper side of leaning wood; "bark-side": -1 to 1, the weather side
- "bark-foot": 1 at the soil; "bark-toe-hollow": between the roots; "bark-moss-corner": corners between roots that hold a cushion
- "bark-height": 1 above the forks; "bark-limb": -1 to 1, how much finer or coarser a limb's bark is than its girth asks

Nothing may change at one height all round the trunk: the eye catches such a ring at once (check/level_rings.py)."""
import numpy as np

from materials.vegetation.tree.wood.joint_shape import outward_normals
from materials.vegetation.leaf_blades import clump_noise
from materials.vegetation.tree.wood.limb_events import large, ledges, live_events, old_sites, Unrolled
from materials.vegetation.tree.wood.picture_fitting import smoothstep
from materials.vegetation.tree.wood import ridge_bends
from materials.vegetation.tree.wood.ridge_count import profile, rounds_over, smoothed
from materials.vegetation.tree.wood import trunk_foot

PLACES_SEED = 1                         # any seed must give a natural tree: if one looks wrong, a rule is wrong
OLD_WOOD = .2, .5                       # limb against trunk width: thinner wood carries no traces of its past, thicker wood all of them
EVENT_REACH = .4, .4, 1.4               # beyond the edge of an event to the sides, up and down: longer than the bark's own change
EVENT_RAGGED = .3                       # how far its edge comes and goes, as a share of that reach
FLUTE_DEPTH = .03, .1                   # against the radius of the wood
FLUTE_SHARE = .5                        # of the trees; on the others the flutes carry the same bark as the rest
WEATHER_LEAN = .6                       # how much the upper side of leaning wood counts as weather side
# From photographs of trunks, all against the width of the wood they are on.
LOOSE = .45, (.4, .6), (.5, 1.5)        # share of large events that have it, width, length below the event
STRIP = .35, (.1, .2), (1., 1.6)        # the same for a worn, healed strip
RUNS = 4, (.08, .16), (.8, 2.)          # at most so many runs of water on the trunk and as many on all other wood; width, length
UNDER_LIMB = .35                        # length of the dark place right below a limb or crotch
CROTCH = .12, .4                           # reach of the fold above a limb, in widths of the limb: whole, and faded out
UNDERSIDE = .15, .6                     # how far wood has to face the ground to count as a lower side
FOOT_HEIGHT = .3                        # over which the foot fades out from the soil, higher between the roots
HOLLOW_HEIGHT, MOSS_CORNERS, CORNER = .5, 2, (.16, .2)      # hollows between roots: height; how many hold moss, its width and height
SEAM = (.15, .2), (1., 2.5)             # width and length below a fork
SADDLE = .4, .8                         # width and length of the crumbled patch below a fork
LEDGE_OPEN = .13, .22                   # a ledge never closes round the limb: from the middle of its gap, in shares of a turn
LEDGE_HEIGHT = .4, .5                   # of the level folds below such a ring
CHANGE_SPREAD, TONGUES = 2.2, .7        # above a fork the bark changes over this length, in tongues up and down; both in trunk widths
TONGUE_WIDTH, TONGUE_TALL = .35, 5.     # in trunk widths, and height against width
FINEST_TONGUE_M = .14                   # two faces of the vendor's mesh
CALM_HEIGHT, CHANGING_SHARE = .3, .33    # bark changes with height on a third of all trees; the others get this much of the step
MARKS = "bark-event", "bark-loose", "bark-worn", "bark-saddle", "bark-ledge", "bark-runoff", "bark-under-limb", "bark-crotch"
OPEN_SIDES, OPEN_STEP = 8, .1           # how a mark is read round the trunk: sides, and stations along it in its widths
JOINT_BLEND = .32                       # how far the characters of welded limbs run into one another, in trunk widths
OWN_CHARACTER = .3, 7.                  # distance over which a separate branch takes on its own character, in its widths


def band(limb, around, top_m, length_m, width_m):
    """1 along a line that runs down the limb from a place, 0 beside it, fading toward its lower end."""
    below_m = top_m-limb.along_m
    beside = 1-smoothstep(abs(limb.across_m(around)), .25*width_m, .75*width_m)
    return beside*smoothstep(below_m, -.25*width_m, .25*width_m)*(1-smoothstep(below_m, .35*length_m, length_m))


def kept_open(trunk, values):
    """A mark without what it has in common all the way round the trunk at a height. Where several limbs leave at one height their
    marks run together, and the eye catches such a ring at once: one side always stays free."""
    stations = np.arange(0, trunk.length_m+OPEN_STEP*trunk.width_m, OPEN_STEP*trunk.width_m)
    side = (trunk.around*OPEN_SIDES).astype(int) % OPEN_SIDES
    common = np.full(len(stations), np.inf)
    for i in np.unique(side):
        mine = np.flatnonzero(side == i)
        common = np.minimum(common, profile(trunk.along_m[mine], values[mine], stations))
    return np.maximum(values-np.interp(trunk.along_m, stations, common), 0)


def flutes(points, limb):
    """1 in the upright hollows of the wood, by how far they lie inside the mean radius at their height."""
    stations = np.linspace(0, limb.length_m, 48)
    place = points[limb.vertices]
    centre = np.stack([profile(limb.along_m, place[:, i], stations) for i in range(3)], 1)
    axis = np.stack([np.interp(limb.along_m, stations, centre[:, i]) for i in range(3)], 1)
    radius_m = np.linalg.norm(place-axis, axis=1)
    mean_m = np.interp(limb.along_m, stations, profile(limb.along_m, radius_m, stations))
    still_thick = smoothstep(limb.girth_m/(np.pi*limb.width_m), .7, .9)         # a thin top is worn all round or not at all
    return still_thick*smoothstep(smoothed(limb.local, 1-radius_m/mean_m, 2), *FLUTE_DEPTH)


def foot_places(points, faces, trunk, random):
    """The wood at the soil, the hollows between the roots, and the few of them that hold a moss cushion."""
    on, height_m = trunk.vertices, points[trunk.vertices, 2]
    centre = points[on[trunk_foot.in_stretch(height_m, .3*trunk.width_m, 1.1*trunk.width_m)], :2].mean(0)
    radius_m = trunk_foot.section_radii(points, faces, centre, .02*trunk.width_m)
    wide = np.mean([np.roll(radius_m, shift) for shift in range(-9, 10)], axis=0)
    hollow = smoothstep(1-radius_m/wide, 0, .1)
    x, y = (points[on, :2]-centre).T
    angle = np.arctan2(y, x)
    between = np.interp(angle, trunk_foot.ANGLES, hollow, period=2*np.pi)
    low = np.clip(1-height_m/(HOLLOW_HEIGHT*trunk.width_m), 0, 1)
    peaks = [i for i in range(len(hollow)) if hollow[i] > .5 and radius_m[i] == radius_m[np.arange(i-5, i+6) % len(hollow)].min()]
    moss = np.zeros(len(on))
    for i in random.permutation(peaks)[:random.integers(1, MOSS_CORNERS+1)]:
        away_m = abs((angle-trunk_foot.ANGLES[i]+np.pi) % (2*np.pi)-np.pi)*radius_m[i]
        moss = np.maximum(moss, (1-smoothstep(away_m, .3*CORNER[0]*trunk.width_m, CORNER[0]*trunk.width_m)) *
                          (1-smoothstep(height_m, .4*CORNER[1]*trunk.width_m, CORNER[1]*trunk.width_m)))
    result = {name: np.zeros(len(points)) for name in ("bark-foot", "bark-toe-hollow", "bark-moss-corner")}
    result["bark-foot"][on] = np.clip(1-height_m/(FOOT_HEIGHT*trunk.width_m*(.6+.8*between)), 0, 1)
    result["bark-toe-hollow"][on] = between*smoothstep(low, 0, .5)
    result["bark-moss-corner"][on] = moss
    return result


def crotches(points, events):
    """1 in the fold above every limb, on the limb and on its parent alike."""
    result = np.zeros(len(points))
    for event in events:
        near = np.flatnonzero(np.linalg.norm(points-event.fold.mean(0), axis=1) < 2*event.width_m)
        away = np.linalg.norm(points[near, None]-event.fold, axis=2).min(1)/event.width_m
        result[near] = np.maximum(result[near], 1-smoothstep(away, *CROTCH))
    return result


def limb_characters(points, faces, limbs, separate, seed):
    """One number per limb from -1 (finer bark than its girth asks) to 1 (coarser), 0 on the trunk. Values run into one another
    over the wood round a joint, so nothing steps there; a separate branch starts with the value of the wood it leaves."""
    character = np.zeros(len(points))
    order = sorted(limbs.items(), reverse=True)
    for number, (_, limb) in enumerate(order[1:]):
        character[limb.vertices] = np.clip(np.random.default_rng([seed, 11, number]).normal(0, .6), -1, 1)
    trunk = order[0][1].vertices
    character[trunk] = 0
    character = smoothed(faces, character, rounds_over(JOINT_BLEND*order[0][1].width_m, points, order[0][1].vertices[order[0][1].local]))
    welded = np.flatnonzero(~separate)
    for _, limb in order[1:]:
        if separate[limb.vertices].all():
            base = points[limb.vertices[limb.along_m < limb.along_m.min()+.3*limb.width_m]].mean(0)
            start = character[welded[np.argmin(np.sum((points[welded]-base)**2, axis=1))]]
            out = np.linalg.norm(points[limb.vertices]-base, axis=1)/limb.width_m
            character[limb.vertices] = start+(character[limb.vertices]-start)*smoothstep(out, *OWN_CHARACTER)
    return character


class Marks:
    """Everything that marks one limb. Each method adds its places to the shared fields; where two meet, the stronger counts."""

    def __init__(self, fields, points, limb, live, old, traces, random):
        self.fields, self.points, self.limb, self.live, self.old, self.traces, self.random = (
            fields, points[limb.vertices], limb, live, old, traces, random)

    def add(self, field, values):
        values_here = self.fields[field]
        values_here[self.limb.vertices] = np.maximum(values_here[self.limb.vertices], values)

    def near_events(self):
        ragged = EVENT_RAGGED*clump_noise(self.points/[1, 1, 3], max(.4*self.limb.width_m, FINEST_TONGUE_M), self.random)
        for event, strength in [(live, 1) for live in self.live]+[(old, self.traces) for old in self.old]:
            up_m = self.limb.along_m-event.along_m
            side, up, down = (event.width_m/2+reach*self.limb.width_m for reach in EVENT_REACH)
            distance = np.hypot(self.limb.across_m(event.around)/side, up_m/np.where(up_m > 0, up, down))+ragged
            self.add("bark-event", strength*(1-smoothstep(distance, event.width_m/2/side, 1)))

    def loose_and_worn(self, events):
        for event, kind in zip(events, self.random.random(len(events))):        # many trunks are one bark from foot to crown
            if kind < LOOSE[0]:
                field, (_, width, length) = "bark-loose", LOOSE
            elif kind < LOOSE[0]+STRIP[0]:
                field, (_, width, length) = "bark-worn", STRIP
            else:
                continue
            strength = self.traces*self.random.uniform(.5, 1)
            length_m, width_m = (self.random.uniform(*reach)*self.limb.width_m for reach in (length, width))
            self.add(field, strength*band(self.limb, event.around, event.along_m+.3*event.width_m, length_m, width_m))

    def joints(self):
        limb = self.limb
        for event in self.live:
            under_m, width_m = UNDER_LIMB*min(limb.width_m, 2*event.width_m), event.width_m
            self.add("bark-under-limb", band(limb, event.around, event.lowest_m+.2*width_m, under_m, 1.1*width_m))
            self.add("bark-under-limb", band(limb, event.crotch, event.crotch_m+.1*width_m, .3*width_m, .5*width_m))
            if event.fork:
                self.add("bark-saddle", event.fork*band(limb, event.crotch, event.crotch_m, SADDLE[1]*limb.width_m, SADDLE[0]*limb.width_m))
                length_m, width_m = (self.random.uniform(*reach)*limb.width_m for reach in SEAM[::-1])
                self.add("bark-worn", event.fork*band(limb, event.crotch, event.crotch_m, length_m, width_m))

    def ledges(self):
        width_m, open_at = self.limb.width_m, self.random.random()           # one gap for all, or two ledges would close each other's
        for top_m in ledges(self.limb, self.live):
            swing = clump_noise(self.points, .6*width_m, self.random)     # no level line
            below_m = top_m-self.limb.along_m+.14*width_m*swing
            height_m = self.random.uniform(*LEDGE_HEIGHT)*width_m
            self.add("bark-ledge", self.traces*smoothstep(below_m, -.15*height_m, .15*height_m)*(1-smoothstep(below_m, .6*height_m, 1.1*height_m)) *
                     smoothstep(abs((self.limb.around-open_at+.5) % 1-.5)+.05*swing, *LEDGE_OPEN))

    def runs_of_water(self, wounds, most):
        """From crotches and old wounds, the largest first."""
        limb = self.limb
        springs = [(e.width_m, e.crotch, e.crotch_m) for e in self.live if e.fork > .5]+[(e.width_m, e.around, e.along_m) for e in wounds]
        for _, around, start_m in sorted(springs, reverse=True)[:most]:
            width_m, length_m = (self.random.uniform(*reach)*limb.width_m for reach in RUNS[1:])
            waver = .5*width_m/limb.girth_m*np.sin(2*np.pi*limb.along_m/(.9*limb.width_m)+self.random.uniform(0, 6))
            self.add("bark-runoff", band(limb, around+waver, start_m, length_m, width_m))


def facing_places(points, faces, side):
    """The places that follow from which way the wood faces. side is the direction of the weather, in radians."""
    normal = outward_normals(points, faces)
    upward = smoothed(faces, normal[:, 2], 3)
    weather = normal[:, 0]*np.cos(side)+normal[:, 1]*np.sin(side)+WEATHER_LEAN*np.maximum(normal[:, 2], 0)
    return {"bark-underside": smoothstep(-upward, *UNDERSIDE), "bark-upside": smoothstep(upward, *UNDERSIDE),
            "bark-side": np.clip(weather, -1, 1)}


def above_forks(points, limbs, trunk, forks, random):
    """0 on the clear trunk, 1 where the wood above the forks begins. The thicker the limb that leaves, the more of the change
    happens at its joint. It climbs in tongues along the grooves, further on one side than on another, never as a level ring.
    On a limb its length counts from the height of its base, so one that leaves level or hangs changes along its way too."""
    along_m, height_m = np.sort(trunk.along_m), np.sort(points[trunk.vertices, 2])
    tongues = TONGUES*clump_noise(points/[1, 1, TONGUE_TALL], max(TONGUE_WIDTH*trunk.width_m, FINEST_TONGUE_M), random)
    level_m = points[:, 2].copy()
    for limb in limbs:
        if limb is not trunk:
            out_m = limb.along_m-limb.along_m.min()
            base_m = points[limb.vertices[out_m < .2*limb.width_m], 2].mean()
            level_m[limb.vertices] = np.maximum(level_m[limb.vertices], base_m+out_m)
    unchanged = np.ones(len(points))
    for fork in forks:
        rise = (level_m-np.interp(fork.crotch_m, along_m, height_m))/trunk.width_m
        unchanged *= 1-fork.fork*smoothstep(rise+tongues, -.5*CHANGE_SPREAD, .5*CHANGE_SPREAD)
    return 1-unchanged


def places(points, faces, islands, maxtree_uv, wrap, girth_m, contacts, separate, contact, trunk):
    """The fields by name, one value per point, and how far round (a share of a turn, per corner) the ridges bend."""
    seed = PLACES_SEED
    random = np.random.default_rng(seed)
    limbs = {name: Unrolled(points, faces, np.flatnonzero(islands == name), maxtree_uv[..., 1], wrap, girth_m)
             for name in np.unique(islands)}
    limbs = {name: limb for name, limb in limbs.items() if limb.closed}
    trunk_name = islands[trunk][0]
    if trunk_name not in limbs:
        raise ValueError("the trunk's picture coordinates do not go once round it: the wood of this tree is not built as Maxtree builds it")
    trunk_m = limbs[trunk_name].width_m
    events = live_events(points, faces, islands, girth_m, contacts, limbs)
    noise = clump_noise(points, 2*trunk_m, random)
    worn_flutes = random.random() < FLUTE_SHARE
    side = random.uniform(0, 2*np.pi)
    height_change = 1 if random.random() < CHANGING_SHARE else CALM_HEIGHT
    fields = {name: np.zeros(len(points)) for name in MARKS if name != "bark-crotch"}
    bend, sites = np.zeros(faces.shape), 0
    for number, (name, limb) in enumerate(sorted(limbs.items(), reverse=True)):
        random = np.random.default_rng([seed, number])          # each limb draws for itself, whatever grows elsewhere
        traces = float(smoothstep(limb.width_m/trunk_m, *OLD_WOOD))          # how much of its past a limb shows
        live = [event for event in events if event.limb == name]
        old = old_sites(name, limb, events, random) if traces else []
        wounds = [site for site in old if large(site, limb)]
        sites += len(old)
        marks = Marks(fields, points, limb, live, old, traces, random)
        marks.near_events()
        marks.loose_and_worn([event for event in live if traces and large(event, limb)]+wounds)
        marks.joints()
        if traces:
            marks.ledges()
        marks.runs_of_water(wounds, RUNS[0] if name == trunk_name else 1)
        if traces and worn_flutes:
            marks.add("bark-worn", traces*flutes(points, limb)*smoothstep(noise[limb.vertices], -.4, .6))
        if traces:
            restless = np.maximum(fields["bark-saddle"], fields["bark-ledge"])[limb.vertices]
            bend[islands == name] = traces*ridge_bends.bend(limb, points[limb.vertices], old, restless, random)[limb.local]
    forks = [event for event in events if event.fork and event.limb == trunk_name]
    fields |= foot_places(points, faces[trunk], limbs[trunk_name], np.random.default_rng([seed, 5]))
    fields |= facing_places(points, faces, side)
    fields["bark-height"] = above_forks(points, limbs.values(), limbs[trunk_name], forks, np.random.default_rng([seed, 17]))*height_change
    fields["bark-limb"] = limb_characters(points, faces, limbs, separate, seed)
    fields["bark-crotch"] = crotches(points, events)
    fields["bark-saddle"] = np.maximum(fields["bark-saddle"], fields["bark-crotch"])       # bark squeezed from both sides crumbles
    fields["bark-contact"] = contact
    # A root flare faces up all round, and the fold of a limb as thick as the trunk goes round it.
    for name in (*MARKS, "bark-underside", "bark-upside", "bark-contact"):
        fields[name][limbs[trunk_name].vertices] = kept_open(limbs[trunk_name], fields[name][limbs[trunk_name].vertices])
    share = {name: round(float(np.mean(fields[name][limbs[trunk_name].vertices] > .5)), 2)
             for name in ("bark-loose", "bark-worn", "bark-saddle", "bark-ledge", "bark-runoff")}
    print("BARK places: limbs and branches", len(events), "forks", sum(event.fork > .5 for event in events), "old sites", sites,
          "| share of the trunk", share, flush=True)
    return {name: values.astype(np.float32) for name, values in fields.items()}, bend
