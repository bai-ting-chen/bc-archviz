"""An end of flat ground without a bare straight edge: far away the ground rises softly, and haze takes everything there into the sky.

The haze has the colour of the sky behind it, read from the world's own picture, and only the camera sees it, so light and shade nearby stay as
they are. Lengths and heights come in a dict: "seed", "rise_m", "rise_between_m", "haze_from_m", "haze_per_km"."""
import numpy as np

from materials.shared.compact_graph import CompactGraph

FAR_M = 3000                            # end of the ground
RINGS, AROUND = 60, 240                 # grid of the risen ground
WAVES = ((2, .45), (5, .3), (11, .25))  # hills: how many go round the horizon, and their part of the rise
UNEVEN = .45                            # part of the rise that the hills take away
LOWEST_SKY = .03                        # height of the sky that colours the haze, as part of the view's direction


def smooth_step(value, low, high):
    """0 below low, 1 above high, a soft step between."""
    share = np.clip((value-low)/(high-low), 0, 1)
    return share*share*(3-2*share)


def height_at(x, y, look):
    """Height of the ground in metres."""
    turn, random = np.arctan2(y, x), np.random.default_rng(look["seed"])
    hills = sum(part*np.sin(count*turn+random.uniform(0, 2*np.pi)) for count, part in WAVES)
    return look["rise_m"]*smooth_step(np.hypot(x, y), *look["rise_between_m"])*(1-UNEVEN*(.5+.5*hills))


def ground(look):
    """Points and faces of the risen ground: flat round the tree, a grid beyond."""
    start, end = look["rise_between_m"]
    radius = np.r_[np.linspace(start, end, RINGS), FAR_M]
    turn = np.arange(AROUND)*2*np.pi/AROUND
    x, y = (np.outer(radius, way(turn)).ravel() for way in (np.cos, np.sin))
    points = np.r_[[[0., 0., 0.]], np.c_[x, y, height_at(x, y, look)]]
    ring, side = (index.ravel() for index in np.meshgrid(np.arange(len(radius)-1), np.arange(AROUND), indexing="ij"))
    after = (side+1) % AROUND
    quads = 1+np.c_[ring*AROUND+side, (ring+1)*AROUND+side, (ring+1)*AROUND+after, ring*AROUND+after]
    side = np.arange(AROUND)
    middle = np.c_[np.zeros(AROUND, int), 1+side, 1+(side+1) % AROUND]
    return points, middle, quads


def without_haze(tree):
    """Take an earlier haze out of a node tree again."""
    hazed = [node for node in tree.nodes if node.name.startswith("haze-")]
    for node in hazed:
        if node.type == "MIX_SHADER":
            tree.links.new(node.inputs[1].links[0].from_socket, node.outputs[0].links[0].to_socket)
    for node in hazed:
        tree.nodes.remove(node)


def haze(materials, look, sky):
    """Mix the sky behind it into these materials, far away. Give only materials of the outdoor scene: lamps among them would stop lighting.
    sky: the world, whose picture, turn and strength the haze copies. Called again for another light, it replaces the haze."""
    nodes = sky.node_tree.nodes
    picture = next(node for node in nodes if node.type == "TEX_ENVIRONMENT")
    turned = next(node for node in nodes if node.type == "MAPPING")
    strength = next(node for node in nodes if node.type == "BACKGROUND").inputs["Strength"].default_value
    for material in materials:
        material.cycles.emission_sampling = "NONE"        # else Cycles takes every hazed triangle for a lamp: 15 times the render time
        without_haze(material.node_tree)
        known = set(material.node_tree.nodes)
        g = CompactGraph(material)
        away = g.math("SUBTRACT", g.add("ShaderNodeCameraData").outputs["View Distance"], look["haze_from_m"])
        clear = g.math("EXPONENT", g.math("MULTIPLY", g.math("MAXIMUM", away, 0.), -look["haze_per_km"]/1000))
        share = g.math("MULTIPLY", g.math("SUBTRACT", 1., clear), g.add("ShaderNodeLightPath").outputs["Is Camera Ray"], clamp=True)
        # The way the camera looks, held just above the horizon.
        across, along, up = g.separate(g.vector_math("SCALE", g.add("ShaderNodeNewGeometry").outputs["Incoming"], scale=-1.))
        level, way = g.add("ShaderNodeCombineXYZ"), g.add("ShaderNodeMapping", vector_type=turned.vector_type)
        for socket, value in zip(level.inputs, (across, along, g.math("MAXIMUM", up, LOWEST_SKY))):
            g.put(socket, value)
        for name in ("Location", "Rotation", "Scale"):
            if name in way.inputs and name in turned.inputs:
                way.inputs[name].default_value = turned.inputs[name].default_value
        g.put(way.inputs["Vector"], level.outputs[0])
        light, mix = g.add("ShaderNodeEmission"), g.add("ShaderNodeMixShader")
        g.put(light.inputs["Color"], sky_colour(g, picture.image, way.outputs[0]))
        g.put(light.inputs["Strength"], strength)
        surface = next(node for node in material.node_tree.nodes if node.type == "OUTPUT_MATERIAL").inputs["Surface"]
        for socket, value in zip(mix.inputs, (share, surface.links[0].from_socket, light.outputs[0])):
            g.put(socket, value)
        g.put(surface, mix.outputs[0])
        for node in set(material.node_tree.nodes)-known:
            node.name = f"haze-{node.name}"


def sky_colour(g, image, direction):
    """The sky's own picture in one direction."""
    node = g.add("ShaderNodeTexEnvironment", image=image)
    g.put(node.inputs[0], direction)
    return node.outputs[0]
