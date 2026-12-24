"""Rebuild the vendor's flat leaf cards as curved blades that hang from the same points of the same twigs.

Every blade keeps its attachment point and takes its picture, angle, size and bend from the settings.
"""
import numpy as np

ACROSS = np.linspace(-1, 1, 7).astype(np.float32)      # left edge, midrib in the middle, right edge; enough to roll


def unit(vectors):
    return vectors/np.maximum(np.linalg.norm(vectors, axis=-1, keepdims=True), 1e-9)


def turn(vectors, axis, angle):
    """Rotate each vector about its own unit axis, angle in radians."""
    cosine, sine = np.cos(angle)[:, None], np.sin(angle)[:, None]
    return vectors*cosine+np.cross(axis, vectors)*sine+axis*(vectors*axis).sum(1, keepdims=True)*(1-cosine)


def clump_noise(points, wavelength_m, random):
    """Smooth random field of about unit size, so leaves of one spray share a tendency."""
    field = np.zeros(len(points))
    for _ in range(12):
        wave = unit(random.normal(size=3))*2*np.pi/(wavelength_m*random.uniform(.7, 1.5))
        field += np.sin(points@wave+random.uniform(0, 2*np.pi))
    return field/np.sqrt(6)


def angles(normal, midrib):
    """How leaves lie, for the log. Inclination: of the blade against the level, 0 to 90 degrees. Midrib: how far it rises (+) or hangs (-)."""
    inclination_deg = np.degrees(np.arccos(np.clip(abs(unit(normal)[:, 2]), 0, 1)))
    rise_deg = np.degrees(np.arcsin(np.clip(unit(midrib)[:, 2], -1, 1)))
    return " ".join(f"{name} deg p10/50/90 {np.percentile(values, [10, 50, 90]).round().astype(int).tolist()}"
                    for name, values in (("inclination", inclination_deg), ("midrib", rise_deg)))


def with_second_leaves(leaf, look):
    """The vendor's leaves plus a second leaf on a share of the buds; 'second' marks the added ones."""
    again = np.random.default_rng(look["seed"]).random(len(leaf["base"])) < look["second_leaf_share"]
    leaf = {key: np.concatenate([values, values[again]]) for key, values in leaf.items()}
    leaf["second"] = np.r_[np.zeros(len(again), bool), np.ones(again.sum(), bool)]
    return leaf


def cross_section(width, fold, curl):
    """Sideways and lift of every column when each half blade bends away from the midrib.

    The edge turns by fold + curl (radians, per leaf and side; positive lifts the edge), growing evenly with the distance
    from the midrib, so a large curl rolls the half blade into a tube. Arc length stays the picture's width."""
    middle = len(ACROSS)//2
    reach = np.abs(width)
    sideways, lift = np.zeros_like(width), np.zeros_like(width)
    for side, columns in ((1, range(middle+1, len(ACROSS))), (0, range(middle-1, -1, -1))):
        edge = np.maximum(reach[..., columns[-1]], 1e-9)
        before = middle
        for column in columns:
            step = reach[..., column]-reach[..., before]
            angle = fold[..., 0]+curl[:, side, None]*(reach[..., column]+reach[..., before])/2/edge
            sideways[..., column] = sideways[..., before]+np.sign(width[..., column])*step*np.cos(angle)
            lift[..., column] = lift[..., before]+step*np.sin(angle)
            before = column
    return sideways, lift


def blades(leaf, pictures, look, unrolled=False):
    """Vertices, quads, UVs and per-leaf values of all blades; leaf holds base, midrib, normal and 'second' of each.

    Smooth fields shared by neighbouring leaves (spray tilt, tone) and each leaf's own pose draw from separate streams.
    unrolled builds the same leaves with every roll left out (the same draws, so each leaf is otherwise identical)."""
    field = np.random.default_rng(look["seed"])
    random = np.random.default_rng([look["seed"], 1])
    count = len(leaf["base"])
    spread = lambda centre, deviation: random.normal(centre, deviation, count)
    share = lambda name: clump_noise(leaf["base"], look["clump_m"], field)*np.radians(look[name])

    length = np.linalg.norm(leaf["midrib"], axis=1)*np.clip(spread(*look["size"]), .5, 1.25)
    along = unit(leaf["midrib"])
    up = unit(leaf["normal"]-along*(leaf["normal"]*along).sum(1, keepdims=True))
    across = np.cross(along, up)
    yaw = np.radians(spread(0, look["yaw_deg"]))
    yaw[leaf["second"]] += np.radians(look["second_leaf_yaw_deg"])*random.choice([-1, 1], leaf["second"].sum())
    along, across = turn(along, up, yaw), turn(across, up, yaw)
    pitch = np.radians(spread(*look["pitch_deg"]))+share("clump_pitch_deg")
    along, up = turn(along, across, pitch), turn(up, across, pitch)
    roll = np.radians(spread(0, look["roll_deg"]))+share("clump_roll_deg")
    across, up = turn(across, along, roll), turn(up, along, roll)

    names = [name for name in look["pictures"] for _ in range(look["pictures"][name])]
    picked = random.integers(len(names), size=count)
    outline = [pictures[part][int(number)] for part, number in (name.split("/") for name in names)]
    stations = len(outline[0]["left"])
    start = np.array([o["start"] for o in outline])
    along_blade = start[:, None]+(1-start[:, None])*np.linspace(0, 1, stations)          # 0 at the attachment, 1 at the tip
    left, right = (np.array([o[side] for o in outline]) for side in ("left", "right"))
    half = np.where(ACROSS[None, None] < 0, left[..., None], right[..., None])*ACROSS       # picture, station, column
    base, tip = (np.array([o[end] for o in outline]) for end in ("base", "tip"))
    midrib = tip-base
    picture_length = np.linalg.norm(midrib, axis=1)
    rib = midrib/picture_length[:, None]
    uv = (base[:, None, None]+midrib[:, None, None]*along_blade[:, :, None, None]
          + half[..., None]*np.stack([rib[:, 1], -rib[:, 0]], 1)[:, None, None])

    t = along_blade[picked]
    width = half[picked]*(length/picture_length[picked])[:, None, None]
    bend = np.radians(spread(*look["bend_deg"]))[:, None]*t                 # tangent angle along the blade
    step = length[:, None]*np.diff(t, axis=1)
    middle_bend = (bend[:, 1:]+bend[:, :-1])/2
    first_step = (length*t[:, 0])[:, None]                                  # lobes behind the attachment start behind it
    forward = first_step+np.c_[np.zeros(count), np.cumsum(np.cos(middle_bend)*step, 1)]
    down = np.c_[np.zeros(count), np.cumsum(np.sin(middle_bend)*step, 1)]
    relative = np.abs(width)/np.maximum(np.abs(width).max((1, 2)), 1e-9)[:, None, None]
    fold = np.radians(np.clip(spread(*look["fold_deg"]), -15, 65))[:, None, None]
    rolled = (random.random(count) < look["rolled_share"]) & (not unrolled)
    rolled_up = np.where(random.random(count) < look["rolled_up_share"], 1, -1)
    curl = np.radians(np.c_[spread(*look["curl_deg"]), spread(*look["curl_deg"])]
                      + rolled[:, None]*rolled_up[:, None]*np.clip(random.normal(*look["rolled_deg"], (count, 2)), 40, 170))
    sideways, lift = cross_section(width, fold, curl)
    wave = (np.sin(2*np.pi*random.uniform(.8, 1.8, count)[:, None, None]*t[..., None]
                   + random.uniform(0, 2*np.pi, (count, 1, 1))+np.where(ACROSS < 0, 0, random.uniform(0, 2*np.pi, (count, 1, 1))))
            * relative**1.5*length[:, None, None]*np.abs(spread(0, look["wave"]))[:, None, None])
    lift = lift+wave*np.where(rolled, .3, 1)[:, None, None]
    twist = np.radians(spread(0, look["twist_deg"]))[:, None]*t
    cosine, sine = np.cos(twist)[..., None], np.sin(twist)[..., None]
    sideways, lift = sideways*cosine-lift*sine, sideways*sine+lift*cosine
    y = forward[..., None]+lift*np.sin(bend)[..., None]
    z = -down[..., None]+lift*np.cos(bend)[..., None]
    points = (leaf["base"][:, None, None]+sideways[..., None]*across[:, None, None]
              + y[..., None]*along[:, None, None]+z[..., None]*up[:, None, None])

    columns = len(ACROSS)
    first = (np.arange(stations-1)[:, None]*columns+np.arange(columns-1)).ravel()
    quad = np.c_[first, first+1, first+1+columns, first+columns]
    quads = (np.arange(count)[:, None, None]*stations*columns+quad[None]).reshape(-1, 4)
    middle = np.array([name.split("/")[0] for name in names])
    print("LEAVES", count, "rolled", int(rolled.sum()), angles(up, along), flush=True)
    return {"vertices": points.reshape(-1, 3).astype(np.float32), "quads": quads.astype(np.int32),
            "uv": uv.reshape(len(names), -1, 2)[picked][:, quad.ravel()].reshape(-1, 2).astype(np.float32),
            "part": middle[picked], "start": start[picked].astype(np.float32), "quads_per_leaf": len(quad), "columns": columns, "base": leaf["base"].astype(np.float32),
            "rolled": rolled, "second": leaf["second"],
            "tone": random.random(count).astype(np.float32),
            "clump": np.clip(.5+.35*clump_noise(leaf["base"], look["tone_clump_m"], field), 0, 1).astype(np.float32)}


def feet_and_directions(leaves):
    """The point of every built leaf that sits on its stalk, and which way its midrib leaves from there. Lobes may reach back behind it.
    The one place that knows how a blade is laid out."""
    columns, count = leaves["columns"], len(leaves["part"])
    midrib = leaves["vertices"].reshape(count, -1, columns, 3)[:, :, columns//2]
    station = -leaves["start"]/(1-leaves["start"])*(midrib.shape[1]-1)         # they stand evenly from start, below 0, over the attachment to 1
    before = station.astype(int)
    here, after = midrib[np.arange(count), before], midrib[np.arange(count), before+1]
    return here+(after-here)*(station-before)[:, None], unit(after-here)


def simplified(leaves):
    """The same leaves with the edges and the midrib of their grid alone: a third of the faces, for trees in the background. Place, size,
    outline and picture stay; only the curve between midrib and edge becomes straight."""
    columns, count = leaves["columns"], len(leaves["part"])
    kept = np.array([0, columns//2, columns-1])
    stations = leaves["quads_per_leaf"]//(columns-1)+1
    vertices = leaves["vertices"].reshape(count, stations, columns, 3)[:, :, kept]
    corners = leaves["uv"].reshape(count, stations-1, columns-1, 4, 2)          # near left, near right, far right, far left
    left, right = kept[:-1], kept[1:]-1
    uv = np.stack([corners[:, :, left, 0], corners[:, :, right, 1], corners[:, :, right, 2], corners[:, :, left, 3]], 3)
    first = (np.arange(stations-1)[:, None]*3+np.arange(2)).ravel()
    quad = np.c_[first, first+1, first+4, first+3]
    return leaves | {"vertices": vertices.reshape(-1, 3), "uv": uv.reshape(-1, 2), "columns": 3, "quads_per_leaf": len(quad),
                     "quads": (np.arange(count)[:, None, None]*stations*3+quad[None]).reshape(-1, 4).astype(np.int32)}
