"""Close a partition of the exposed strike without caps inside the mortar."""
from bisect import bisect_left, bisect_right
from collections import defaultdict
from itertools import pairwise


def _edge_key(first, last):
    return tuple(sorted((first[:2], last[:2])))


def _interpolate(first, last, fraction):
    return tuple(round(a+(b-a)*fraction, 9) for a, b in zip(first, last))


def _segments(patches):
    """Split at every terminating edge on both sides of a through joint."""
    knots = defaultdict(set)
    for patch in patches:
        for x, z, _ in patch:
            knots[0, z].add(x)
            knots[1, x].add(z)
    lines = {key: sorted(values) for key, values in knots.items()}
    segments = defaultdict(list)
    for index, patch in enumerate(patches):
        for first, last in pairwise(patch+patch[:1]):
            if first[:2] == last[:2]:
                continue
            points = [first]
            for axis in (0, 1):
                if first[1-axis] != last[1-axis]:
                    continue
                line = lines[axis, first[1-axis]]
                low, high = sorted((first[axis], last[axis]))
                cuts = line[bisect_right(line, low):bisect_left(line, high)]
                for value in cuts if first[axis] == low else reversed(cuts):
                    points.append(_interpolate(first, last, (value-first[axis])/(last[axis]-first[axis])))
            points.append(last)
            for a, b in pairwise(points):
                segments[_edge_key(a, b)].append((index, a, b))
    return segments


def _perimeters(patches, backing_mm):
    rims = [[] for _ in patches]
    walls = []
    heights = defaultdict(set)
    for owners in _segments(patches).values():
        index, a, b = owners[0]
        if len(owners) == 1:
            c, d = (*a[:2], backing_mm), (*b[:2], backing_mm)
        else:
            if len(owners) != 2:
                raise ValueError("Overlapping strike patches")
            other, d, c = owners[1]
            if a[:2] != c[:2]:
                raise ValueError("Inconsistent strike winding")
            rims[other].append(d)
        rims[index].append(a)
        heights[a[:2]].update((a[2], c[2], backing_mm))
        heights[b[:2]].update((b[2], d[2], backing_mm))
        # Opposing profiles can cross partway along a shared edge.
        first, last = a[2]-c[2], b[2]-d[2]
        if first*last < 0:
            crossing = _interpolate(a, b, first/(first-last))
            rims[index].append(crossing)
            rims[other].append(crossing)
            heights[crossing[:2]].update((crossing[2], backing_mm))
            walls.extend(((a, crossing, crossing, c), (crossing, b, d, crossing)))
        elif first or last:
            walls.append((a, b, d, c))
    return rims, walls, heights


def shell(patches, backing_mm, position):
    """Input patches run counterclockwise in developed X,Z with outward height."""
    from math import atan2
    patches = [tuple(tuple(round(float(value), 9) for value in point) for point in patch)
               for patch in patches]
    rims, walls, heights = _perimeters(patches, backing_mm)
    vertices, faces = {}, []

    def polygon(points):
        face = []
        for x, z, height_mm in points:
            point = position(x, z, -height_mm)
            index = vertices.setdefault(point, len(vertices))
            if index not in face:
                face.append(index)
        if len(face) >= 3:
            faces.append(face)

    for rim in rims:
        x = sum(point[0] for point in rim)/len(rim)
        z = sum(point[1] for point in rim)/len(rim)
        rim.sort(key=lambda point: atan2(point[1]-z, point[0]-x))
        polygon(rim)
        polygon([(a, b, backing_mm) for a, b, _ in reversed(rim)])

    def vertical(first, last):
        low, high = sorted((first[2], last[2]))
        middle = sorted((value for value in heights[first[:2]] if low < value < high),
                        reverse=first[2] > last[2])
        return [first]+[(*first[:2], value) for value in middle]+[last]

    for a, b, d, c in walls:
        rim = vertical(a, c)+vertical(d, b)
        polygon(rim)
    return list(vertices), faces
