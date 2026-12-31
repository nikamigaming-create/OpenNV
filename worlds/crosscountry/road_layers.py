"""Rebuild the visible upper surface of the stock road after grading.

Straightening the three-dimensional crown of an old road also flattens
the gaps between its paint, repairs and tar. Keep the cutout materials
separate. Within a material layer retain only the upper envelope, including
the donor UVs, vertex colours and normals on each side of a fold.
"""
from collections import defaultdict

import numpy as np

EPS = 1.e-8


def paint(vertices, triangles):
    """Distinguish the free paint strips and studs from the continuous bed."""
    from .salvage import islands
    groups = sorted(islands(vertices, triangles), key=len, reverse=True)
    if not groups or len(groups[0]) <= len(triangles) // 2:
        raise ValueError('Ambiguous asphalt and paint islands')
    selected = np.zeros(len(vertices), dtype=bool)
    for indices in groups[1:]:
        selected[triangles[indices]] = True
    return selected


def area(points):
    """Twice the projected area of a convex polygon about a local origin."""
    if len(points) < 3:
        return 0.
    p = points[:, :2] - points[0, :2]
    return p[1:-1, 0] @ p[2:, 1] - p[1:-1, 1] @ p[2:, 0]


def plane_split(points, distance):
    """Split at a signed plane. Interpolate the entire attribute stream."""
    pos, neg = [], []
    a, start = points[-1], distance[-1]
    for b, end in zip(points, distance, strict=True):
        if start * end < 0.:
            cross = a + (b - a) * (start / (start - end))
            pos.append(cross)
            neg.append(cross)
        if end >= 0.:
            pos.append(b)
        if end <= 0.:
            neg.append(b)
        a, start = b, end
    return np.asarray(pos), np.asarray(neg)


def outside(polygon, triangle, normal, win_tie):
    """Subtract only where an upward face actually obscures this polygon."""
    part = polygon
    keep = []
    for start, end in zip(triangle, triangle[[1, 2, 0]], strict=True):
        u, v = end[:2] - start[:2]
        side = u * (part[:, 1] - start[1]) - v * (part[:, 0] - start[0])
        if side.max() <= EPS:
            return [polygon]
        if side.min() < -EPS:
            part, strip = plane_split(part, side)
            if area(strip) > EPS:
                keep.append(strip)
    if area(part) <= EPS:
        return [polygon]
    # Project the other triangle's plane onto the clipped polygon. A
    # coplanar area belongs to exactly one face, by stable source order.
    height = (triangle[0] - part[:, :3]) @ normal
    if height.max() <= EPS and (win_tie or height.min() < -EPS):
        return [polygon]
    if height.min() < -EPS:
        _, shown = plane_split(part, height)
        if area(shown) > EPS:
            keep.append(shown)
    return keep


def neighbours(faces, layer):
    """Sweep in X. Do not split adjacent triangles sharing a sound edge."""
    faces = np.asarray(faces, dtype=float)
    if (faces.ndim != 3 or faces.shape[1:] != (3, 3) or not len(faces) or
            np.shape(layer) != (len(faces),) or not np.isfinite(faces).all()):
        raise ValueError('Expected finite triangles and one layer per face')
    normal = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
    up = normal[:, 2] > EPS
    normal[up] /= normal[up, 2:3]
    lo = faces[:, :, :2].min(axis=1)
    hi = faces[:, :, :2].max(axis=1)
    edges = np.roll(faces[:, :, :2], -1, axis=1) - faces[:, :, :2]
    axes = np.stack([-edges[:, :, 1], edges[:, :, 0]], axis=2)
    intercepts = (axes * faces[:, :, :2]).sum(axis=2)
    ids = np.flatnonzero(up)
    order = ids[np.argsort(lo[ids, 0], kind='stable')]
    starts = lo[order, 0]
    pairs = []
    for k, i in enumerate(order):
        group = order[k+1:np.searchsorted(starts, hi[i, 0] - EPS)]
        group = group[(lo[group, 1] < hi[i, 1] - EPS) & (hi[group, 1] > lo[i, 1] + EPS)
                      & (layer[group] == layer[i])]
        pairs.extend((i, j) for j in group)
    candidates = defaultdict(list)
    if pairs:
        first, second = np.asarray(pairs).T
        # Separating axes of both projected triangles. Shared edges and
        # adjacent lanes are excluded before any polygons are cut.
        for _ in range(2):
            depths = axes[first] @ faces[second, :, :2].transpose(0, 2, 1)
            inside = (depths.max(2) > intercepts[first] + EPS).all(1)
            first, second = second[inside], first[inside]
        for i, j in zip(first, second, strict=True):
            candidates[i].append(j)
            candidates[j].append(i)
    return normal, candidates


def stitch(vertices, triangles, layers, append):
    """Split an edge where a clipped neighbour ends in the middle of it.

    Float32 conversion in a NIF independently rounds the two ends and the
    middle of that join. Insert the same XY on both sides of each affected
    edge, with the UVs, normal, height and tint of its own side.
    """
    points = np.asarray(vertices)
    rounded = points[:, :3].astype('f4').astype(float)
    faces = rounded[triangles]
    _, candidates = neighbours(faces, np.asarray(layers))
    for i, tri in enumerate(triangles):
        if i not in candidates:
            yield tri
            continue
        a = faces[i, :, :2]
        delta = a[[1, 2, 0]] - a
        length = np.linalg.norm(delta, axis=1)
        insert = [[], [], []]
        for j in np.unique(triangles[candidates[i]]):
            q = rounded[j, :2]
            if np.any((a == q).all(1)):
                continue
            cross = delta[:, 0] * (q[1]-a[:, 1]) - delta[:, 1] * (q[0]-a[:, 0])
            if cross.min() < -EPS:
                continue
            k = np.argmin(cross / length)
            step = (q - a[k]) @ delta[k] / (length[k] * length[k])
            if cross[k] / length[k] > .001 or not EPS < step < 1. - EPS:
                continue
            insert[k].append((step, j))
        inside = [tuple(tri)]
        for k, cuts in enumerate(insert):
            u, v = tri[k], tri[(k+1) % 3]
            start = points[u]
            last = a[k]
            for step, j in sorted(cuts):
                if np.array_equal(last, rounded[j, :2]):
                    continue
                value = start + step * (points[v] - start)
                value[:2] = points[j, :2]
                mid = append(value)
                index = next(n for n, t in enumerate(inside) if u in t and v in t)
                w, = (z for z in inside[index] if z not in (u, v))
                inside[index:index + 1] = [(u, mid, w), (mid, v, w)]
                u = mid
                last = rounded[j, :2]
        yield from inside


def upper(shape, marking=None):
    """Eliminate overlapping upward triangles without changing alpha layers."""
    t = shape['t']
    faces = shape['v'][t]
    layer = np.zeros(len(t), dtype=np.uint8) if marking is None else marking[t[:, 0]]
    if marking is not None and not np.all(marking[t] == layer[:, None]):
        raise ValueError('Paint and asphalt share a triangle')
    normals, touching = neighbours(faces, layer)
    if not touching:
        return shape
    keys = [name for name in ('v', 'n', 'uv', 'col') if shape.get(name) is not None]
    attrs = [shape[k] for k in keys]
    stream = np.hstack(attrs)
    vertices = list(stream)
    ids = {tuple(v.round(7)): i for i, v in enumerate(vertices)}
    triangles, layers = [], []

    def append(p):
        key = tuple(p.round(7))
        if key not in ids:
            ids[key] = len(vertices)
            vertices.append(p)
        return ids[key]

    for i, tri in enumerate(t):
        if i not in touching:
            triangles.append(tri)
            layers.append(layer[i])
            continue
        polygons = [stream[tri]]
        for j in sorted(touching[i]):
            polygons = [piece for polygon in polygons
                        for piece in outside(polygon, faces[j], normals[j], i < j)]
            if not polygons:
                break
        for polygon in polygons:
            for n in range(1, len(polygon)-1):
                points = polygon[[0, n, n+1]]
                if area(points) > EPS:
                    tri = tuple(map(append, points))
                    if len(set(tri)) == 3:
                        triangles.append(tri)
                        layers.append(layer[i])
    if not triangles:
        raise ValueError('Lost the road surface')
    stitched = np.asarray(list(stitch(vertices, np.asarray(triangles), layers, append)))
    # Only retain fragments with a stable projected winding. Endpoints
    # are rounded in both X and Y (two spacings at each end of an edge).
    p = np.asarray(vertices)[stitched, :2]
    first, second = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    twice_area = first[:, 0] * second[:, 1] - first[:, 1] * second[:, 0]
    longest = np.linalg.norm(np.roll(p, -1, axis=1) - p, axis=2).max(1)
    precision = np.spacing(abs(p).max(axis=(1, 2)).astype('f4'))
    quantized = p.astype('f4').astype(float)
    x, y = quantized[:, 1] - quantized[:, 0], quantized[:, 2] - quantized[:, 0]
    up = x[:, 0] * y[:, 1] > x[:, 1] * y[:, 0]
    keep = ~up | (twice_area > 4 * longest * precision)
    if not keep.any():
        raise ValueError('Unrepresentable road surface')
    used, indices = np.unique(stitched[keep], return_inverse=True)
    data = dict(shape, t=indices.reshape(-1, 3).astype(np.uint32))
    cuts = np.cumsum([value.shape[1] for value in attrs])[:-1]
    data.update(zip(keys, np.split(np.asarray(vertices)[used], cuts, axis=1), strict=True))
    if 'n' in data:
        data['n'] /= np.maximum(np.linalg.norm(data['n'], axis=1, keepdims=True), 1.e-10)
    return data
