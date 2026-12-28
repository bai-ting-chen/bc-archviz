"""Soil that lies a little higher round every trunk, uneven all round, so that no trunk meets the ground in a level line. One mesh for the stand."""
import bpy
import numpy as np

INSIDE = 0., .55, .9                     # rings under the trunk, in its radii
OUTSIDE = 0., .12, .3, .55, 1.          # rings beyond the bark, in shares of the mound's width
PROFILE = 1., 1., 1., .97, .72, .4, .14, 0.              # height of every ring against the soil at the bark
WIDTH_M, WIDTH_OF_TRUNK = .14, .5       # of the mound beyond the bark: for any tree, and what each metre of trunk radius adds
SIDES = 28
HEIGHT_M, HEIGHT_OF_TRUNK = (.03, .07), .06             # of the soil at the bark: least and most from tree to tree, and what a metre of radius adds
UNEVEN = .55                            # how far that height comes and goes round one trunk
WAVES = 2, 3, 5, 8                      # hollows and heaps round a trunk
DEEP_M = .02                            # the outer edge lies so far under the ground


def rings_m(radius_m):
    """Distances of the rings from the middle of a trunk."""
    width_m = WIDTH_M+WIDTH_OF_TRUNK*radius_m
    return [share*radius_m for share in INSIDE]+[radius_m+share*width_m for share in OUTSIDE]


def mound(radius_m, random):
    """Points of the soil round one trunk, ring by ring, about 0, 0."""
    turn = np.arange(SIDES)*2*np.pi/SIDES
    around = sum(random.normal(0, 1/np.sqrt(count))*np.sin(count*turn+random.uniform(0, 2*np.pi)) for count in WAVES)
    height_m = (random.uniform(*HEIGHT_M)+HEIGHT_OF_TRUNK*radius_m)*np.clip(1+UNEVEN*around, .1, 1.8)
    out = 1+.15*np.sin(3*turn+random.uniform(0, 2*np.pi))
    rings = []
    for number, (reach_m, share) in enumerate(zip(rings_m(radius_m), PROFILE)):
        reach = reach_m*(out if number > len(INSIDE) else 1)
        rough = random.normal(0, .006*share, SIDES)
        rings.append(np.c_[np.cos(turn)*reach, np.sin(turn)*reach, height_m*share+rough-DEEP_M*(1-share)])
    return np.concatenate(rings)


def usual_height_m(away_m, radius_m):
    """Of the soil at a distance from the middle of a trunk, for what lies on it."""
    beyond = np.clip((away_m-radius_m)/(WIDTH_M+WIDTH_OF_TRUNK*radius_m), 0, 1)
    return (sum(HEIGHT_M)/2+HEIGHT_OF_TRUNK*radius_m)*np.interp(beyond, OUTSIDE, PROFILE[len(INSIDE):])


def heap(trees, radii_m, material, seed, ground_m=lambda x, y: 0.):
    """trees: as in planted_stand.py. radii_m: of their trunks. material: of the ground, which counts in the space of the scene."""
    points = [mound(radius_m, np.random.default_rng([seed, 77, number]))+[*tree["at_m"], ground_m(*tree["at_m"])]
              for number, (tree, radius_m) in enumerate(zip(trees, radii_m))]
    ring, side = (index.ravel() for index in np.meshgrid(np.arange(len(PROFILE)-1), np.arange(SIDES), indexing="ij"))
    after = (side+1) % SIDES
    quads = np.c_[ring*SIDES+side, (ring+1)*SIDES+side, (ring+1)*SIDES+after, ring*SIDES+after]
    quads = (quads[None]+np.arange(len(trees))[:, None, None]*len(PROFILE)*SIDES).reshape(-1, 4)
    mesh = bpy.data.meshes.new("foot-soil")
    mesh.from_pydata(np.concatenate(points).tolist(), [], quads.tolist())
    mesh.shade_smooth()
    mesh.materials.append(material)
    item = bpy.data.objects.new("foot-soil", mesh)
    bpy.context.scene.collection.objects.link(item)
    return item
