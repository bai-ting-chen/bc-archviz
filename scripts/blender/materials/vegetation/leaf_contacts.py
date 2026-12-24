"""Keep the leaves the method adds or reshapes (second leaves, rolled leaves) from passing through other leaves.

Leaves are tested group against group with Blender's BVH overlap, so faces of one leaf never count against each other.
A random split into groups misses a pair that lands in one group; several splits make that rare.
"""
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

SIDEWAYS = .5        # share of the sideways turn beside the up or down turn


def _tree(vertices, quads):
    """BVH of loose quads, built through a temporary mesh (fast in C); the mesh is removed again."""
    used, numbered = np.unique(quads, return_inverse=True)
    mesh = bpy.data.meshes.new("leaf-contact-test")
    mesh.vertices.add(len(used))
    mesh.vertices.foreach_set("co", vertices[used].ravel())
    mesh.loops.add(quads.size)
    mesh.loops.foreach_set("vertex_index", numbered.ravel().astype(np.int32))
    mesh.polygons.add(len(quads))
    mesh.polygons.foreach_set("loop_start", np.arange(0, quads.size, 4, dtype=np.int32))
    mesh.update(calc_edges=True)
    item = bpy.data.objects.new("leaf-contact-test", mesh)
    bpy.context.scene.collection.objects.link(item)
    found = BVHTree.FromObject(item, bpy.context.evaluated_depsgraph_get())
    bpy.data.objects.remove(item)
    bpy.data.meshes.remove(mesh)
    return found


def _sets(vertices, quads, members):
    """BVH and quad numbers of each set of quads."""
    return [(_tree(vertices, quads[m]), m) for m in members if len(m)]


def _pairs(one, other):
    """Quad number pairs where a quad of one set crosses a quad of the other."""
    found = np.array(one[0].overlap(other[0]), int).reshape(-1, 2)
    assert not len(found) or (found[:, 0].max() < len(one[1]) and found[:, 1].max() < len(other[1])), "BVH gave triangle numbers"
    return np.c_[one[1][found[:, 0]], other[1][found[:, 1]]]


def crossing(leaves, suspects=None, splits=3, groups=4, seed=0):
    """Pairs of leaf numbers whose blades cross. Touching only in their first row of quads (a shared bud) is allowed.

    With suspects, only pairs that include one of them are looked for."""
    per_leaf, columns = leaves["quads_per_leaf"], leaves["columns"]
    quads, vertices = leaves["quads"], leaves["vertices"]
    count = len(quads)//per_leaf
    owner = np.arange(len(quads))//per_leaf
    blade = np.arange(len(quads)) % per_leaf >= columns-1
    random = np.random.default_rng(seed)
    found = [np.zeros((0, 2), int)]
    if suspects is None:
        for _ in range(splits):
            group = random.integers(groups, size=count)[owner]
            sets = _sets(vertices, quads, [np.flatnonzero(group == g) for g in range(groups)])
            found += [_pairs(sets[i], sets[j]) for i in range(len(sets)) for j in range(i+1, len(sets))]
    else:
        marked = np.isin(owner, suspects)
        sets = _sets(vertices, quads, [np.flatnonzero(marked), np.flatnonzero(~marked)])
        found += [_pairs(*sets)] if len(sets) == 2 else []
        for _ in range(splits):
            half = random.integers(2, size=count)[owner]
            sets = _sets(vertices, quads, [np.flatnonzero(marked & (half == 0)), np.flatnonzero(marked & (half == 1))])
            found += [_pairs(*sets)] if len(sets) == 2 else []
    pairs = np.concatenate(found)
    pairs = pairs[blade[pairs[:, 0]] | blade[pairs[:, 1]]]
    leaf_pairs = np.unique(np.sort(owner[pairs], 1), axis=0)
    return leaf_pairs[leaf_pairs[:, 0] != leaf_pairs[:, 1]]


def _turn_apart(blocks, base, pairs, movable, step_rad):
    """Turn the movable leaf of every crossing pair about its attachment: up if it is the higher of the two, down if
    the lower (crowded leaves layer like shingles), with a little sideways turn away from the other."""
    middle = blocks.mean(1)
    reach = middle-base
    lift = np.cross(reach, [0., 0, 1])
    lift /= np.maximum(np.linalg.norm(lift, axis=1, keepdims=True), 1e-12)
    turn = np.zeros_like(base)
    for mine, other in ((pairs[:, 0], pairs[:, 1]), (pairs[:, 1], pairs[:, 0])):
        mine, other = mine[movable[mine]], other[movable[mine]]
        higher = np.where(middle[mine, 2] >= middle[other, 2], 1., -1.)[:, None]
        aside = np.cross(reach[mine], middle[mine]-middle[other])
        aside /= np.maximum(np.linalg.norm(aside, axis=1, keepdims=True), 1e-12)
        np.add.at(turn, mine, higher*lift[mine]+SIDEWAYS*aside)
    moved = np.flatnonzero(np.linalg.norm(turn, axis=1) > 1e-9)
    axis = turn[moved]/np.linalg.norm(turn[moved], axis=1, keepdims=True)
    offset = blocks[moved]-base[moved, None]
    cosine, sine = np.cos(step_rad), np.sin(step_rad)
    blocks[moved] = base[moved, None]+(offset*cosine+np.cross(axis[:, None], offset)*sine
                                       + axis[:, None]*(offset*axis[:, None]).sum(2, keepdims=True)*(1-cosine))
    return moved


def untangle(leaves, flat, rounds=4, step_deg=12):
    """Make sure what the method adds to the vendor's leaves crosses nothing.

    A rolled leaf that crosses another takes its unrolled shape from flat (the same leaves built without rolls).
    An added second leaf that crosses another turns away from it for a few rounds and is left out if it still crosses.
    The vendor's own leaves keep their places; crossings among them are counted, not changed."""
    count = len(leaves["base"])
    blocks = leaves["vertices"].reshape(count, -1, 3)
    second = leaves["second"]
    pairs = crossing(leaves)
    print("CROSSING pairs", len(pairs), "of them between vendor leaves", int((~second[pairs]).all(1).sum()), flush=True)
    for _ in range(2):
        hit = np.unique(pairs)
        rolled = hit[leaves["rolled"][hit]]
        if not len(rolled):
            break
        blocks[rolled] = flat["vertices"].reshape(count, -1, 3)[rolled]
        leaves["rolled"][rolled] = False
        print("CROSSING rolled leaves unrolled", len(rolled), flush=True)
        pairs = crossing(leaves, np.union1d(np.flatnonzero(second), rolled))
    for attempt in range(1, rounds+1):
        added = pairs[second[pairs].any(1)]
        print("CROSSING round", attempt, "pairs with an added leaf", len(added), flush=True)
        if not len(added):
            return leaves
        moved = _turn_apart(blocks, leaves["base"], added, second, np.radians(step_deg))
        pairs = crossing(leaves, moved, seed=attempt)
    added = pairs[second[pairs].any(1)]
    keep = ~np.isin(np.arange(count), np.unique(added[second[added]]))
    print("CROSSING second leaves left out", int((~keep).sum()), flush=True)
    return drop(leaves, keep)


def drop(leaves, keep):
    """The leaves where keep is True, renumbered."""
    per_leaf = leaves["quads_per_leaf"]
    result = dict(leaves)
    result["vertices"] = leaves["vertices"].reshape(len(keep), -1, 3)[keep].reshape(-1, 3)
    result["uv"] = leaves["uv"].reshape(len(keep), -1, 2)[keep].reshape(-1, 2)
    result["quads"] = leaves["quads"][:keep.sum()*per_leaf]
    for key in ("part", "start", "tone", "clump", "base", "rolled", "second"):
        result[key] = leaves[key][keep]
    return result
