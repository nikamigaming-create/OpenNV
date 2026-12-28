"""Breaks the Cathedral of the Children into pieces that can be thrown about: walls along their bays, storeys, spires,
arches and the angel, each with rough broken faces and bent bars. At rest the pieces make up the building exactly.

    blender -b --python film_cathedral_burst.py -- [final] [renders [whole,seams,apart,...]]

It reads the finished cathedral.glb, so that not a corner differs. Metres, Z up, front along -Y.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PROPS = os.path.join(ROOT, 'runtime', 'assets', 'classic', 'props')
NAME = 'film_cathedral_burst'
ARGUMENTS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
CHANCE = np.random.default_rng(2161)
TOWER = np.array([0., 11.])
LEFT, RIGHT, BACK, DECK = -10.5, 10.5, 22., 2.4
STONE, DARK, RUST = 'stone', 'stone_dark', 'rust'


# ---------------------------------------------------------------------------------------------------------------------
# Triangles on their own, each corner with its place, direction, colour and chart.
# ---------------------------------------------------------------------------------------------------------------------

class Heap:
    """A set of triangles: p corner places, a corner values (direction 3, colour 4, chart 2), kind, part and whether the part stays whole."""

    def __init__(self, p, a, kind, part, whole):
        self.p, self.a, self.kind, self.part, self.whole = p, a, kind, part, whole

    def __len__(self):
        return len(self.p)

    def take(self, keep):
        return Heap(*(q[keep] for q in (self.p, self.a, self.kind, self.part, self.whole)))

    @staticmethod
    def of(heaps):
        return Heap(*(np.concatenate([getattr(h, k) for h in heaps]) for k in ('p', 'a', 'kind', 'part', 'whole')))


def welded(p):
    keys = np.round(p.reshape(-1, 3) * 5000).astype(np.int64)
    _, first, back = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    return p.reshape(-1, 3)[first], back.reshape(-1, 3)


def parts_of(f, n):
    """Which triangles hang together."""
    label = np.arange(n)
    while True:
        low = label[f].min(1)
        new = label.copy()
        np.minimum.at(new, f.ravel(), np.repeat(low, 3))
        np.minimum.at(new, label, new.copy())
        new = new[new]
        if (new == label).all():
            return label[f[:, 0]]
        label = new


_LATTICE = np.random.default_rng(5).random((32, 32, 32)) * 2 - 1


def noise(p, size):
    q = np.asarray(p, float) / size + 900.
    i = np.floor(q).astype(int)
    t = q - i
    t = t * t * (3 - 2 * t)
    out = 0.
    near, far, side = i % 32, (i + 1) % 32, 1 - t
    for x in (0, 1):
        for y in (0, 1):
            for z in (0, 1):
                w = (t if x else side)[..., 0] * (t if y else side)[..., 1] * (t if z else side)[..., 2]
                out = out + w * _LATTICE[(far if x else near)[..., 0], (far if y else near)[..., 1], (far if z else near)[..., 2]]
    return out


class Break:
    """A broken surface: a plane that wanders. Its height is positive on the side its direction points to."""

    def __init__(self, way, at, rough=.34, size=1.7):
        self.way = np.asarray(way, float) / np.linalg.norm(way)
        self.off = float(self.way @ np.asarray(at, float))
        self.seed = CHANCE.uniform(0, 200, 3)
        self.rough, self.size = rough, size

    def __call__(self, p):
        return p @ self.way - self.off + self.rough * noise(p + self.seed, self.size) + self.rough * .3 * noise(p + self.seed[::-1], self.size * .28)


SOLID = {}                                                                    # the unbroken parts, to know where stone continues


def within(part, p):
    """Is this place inside the stone of the unbroken part?"""
    tree = SOLID.get(part)
    if tree is None:
        return False
    votes = 0
    for way in ((.31, .87, .38), (-.72, .21, .66), (.13, -.45, .88)):
        way, at, count = Vector(way).normalized(), Vector(p), 0
        while True:
            hit = tree.ray_cast(at, way)
            if hit[0] is None or count > 60:
                break
            count += 1
            at = hit[0] + way * 1e-4
        votes += count % 2
    near = tree.find_nearest(Vector(p))[3]
    return votes >= 2 and near is not None and near > .05


def refined(h, height, fine):
    """Halves the long edges across the break; an edge is judged by itself, so that neighbours always agree. Slender parts simply snap."""
    low, high = np.full((h.part.max() + 1, 3), 1e9), np.full((h.part.max() + 1, 3), -1e9)
    np.minimum.at(low, h.part, h.p.min(1))
    np.maximum.at(high, h.part, h.p.max(1))
    slim = np.sort(high - low, 1)[:, 1] < 1.8
    for _ in range(5):
        points, f = welded(h.p)
        d = height(points)
        a, b = f, np.roll(f, -1, 1)
        size = np.linalg.norm(points[a] - points[b], axis=2)
        split = (size > fine) & ((d[a] > 0) != (d[b] > 0)) & ~slim[h.part][:, None]
        count = split.sum(1)
        if not count.any():
            break
        out = [h.take(count == 0)]
        mid = lambda q: (q + np.roll(q, -1, 1)) / 2
        for n in (1, 2, 3):
            for turn in range(3 if n < 3 else 1):
                pattern = [(k - turn) % 3 < n for k in range(3)]
                rows = (split == pattern).all(1)
                if not rows.any():
                    continue
                s = h.take(rows)
                roll = lambda q: np.roll(q, -turn, 1)
                pa = [np.concatenate([roll(q), roll(mid(q))], 1) for q in (s.p, s.a)]     # corners 0 1 2, middles 3:01 4:12 5:20
                for tri in {1: ((0, 3, 2), (3, 1, 2)), 2: ((0, 3, 2), (3, 4, 2), (3, 1, 4)), 3: ((0, 3, 5), (3, 1, 4), (5, 4, 2), (3, 4, 5))}[n]:
                    out.append(Heap(pa[0][:, tri], pa[1][:, tri], s.kind, s.part, s.whole))
        h = Heap.of(out)
    return h


def split(h, height, fine=1.2, spare=(), caps=True, bars=True):
    """Breaks a heap in two along the surface. Small parts, and those to spare, go whole to one side;
    what is to be spared may name the place that decides for it. Gives the upper and the lower heap."""
    if not len(h):
        return h, h
    whole = h.whole | np.isin(h.part, list(spare))
    middle, count = np.zeros((h.part.max() + 1, 3)), np.zeros(h.part.max() + 1)
    np.add.at(middle, h.part, h.p.mean(1))
    np.add.at(count, h.part, 1)
    middle /= np.maximum(count, 1)[:, None]
    if isinstance(spare, dict):
        for part, place in spare.items():
            if part < len(middle):
                middle[part] = place
    side = height(middle[h.part]) > 0
    up, down = [h.take(whole & side)], [h.take(whole & ~side)]
    s = h.take(~whole)
    if len(s):
        s = refined(s, height, fine)
        points, f = welded(s.p)
        d = height(points)
        d = np.where(np.abs(d) < 2e-3, 2e-3, d)
        top = d[f] > 0
        n = top.sum(1)
        up.append(s.take(n == 3))
        down.append(s.take(n == 0))
        edge = {}
        for lone, mine, other in ((1, up, down), (2, down, up)):
            rows = np.flatnonzero(n == lone)
            if not len(rows):
                continue
            turn = (top[rows] == (lone == 1)).argmax(1)
            order = (turn[:, None] + np.arange(3)) % 3
            g = np.take_along_axis(f[rows], order, 1)
            p = np.take_along_axis(s.p[rows], order[..., None], 1)
            a = np.take_along_axis(s.a[rows], order[..., None], 1)
            new = []
            for k in (1, 2):                                                  # from the lone corner to each other one, always counted from the same end
                i, j = g[:, 0], g[:, k]
                t = d[i] / (d[i] - d[j])
                lo, hi = np.minimum(i, j), np.maximum(i, j)
                w = (d[lo] / (d[lo] - d[hi]))[:, None]
                new.append((points[lo] + (points[hi] - points[lo]) * w, a[:, 0] + (a[:, k] - a[:, 0]) * t[:, None]))
            (p1, a1), (p2, a2) = new
            same = [q[rows] for q in (s.kind, s.part, s.whole)]
            mine.append(Heap(np.stack([p[:, 0], p1, p2], 1), np.stack([a[:, 0], a1, a2], 1), *same))
            other.append(Heap(np.stack([p1, p[:, 1], p[:, 2]], 1), np.stack([a1, a[:, 1], a[:, 2]], 1), *same))
            other.append(Heap(np.stack([p1, p[:, 2], p2], 1), np.stack([a1, a[:, 2], a2], 1), *same))
            for part in np.unique(same[1]):
                mask = same[1] == part
                edge.setdefault(part, []).append((np.stack([p1[mask], p2[mask]], 1), same[0][mask][0]))
        if caps:
            for part, bits in edge.items():
                cap(np.concatenate([b[0] for b in bits]), bits[0][1], part, height, up, down, bars)
    return Heap.of(up), Heap.of(down)


def cap(lines, kind, part, height, up, down, bars):
    """Fills the broken face on both sides, each side hollowed a little so that the stone is rough and the two never touch."""
    keys = np.round(lines.reshape(-1, 3) * 5000).astype(np.int64)
    _, first, back = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    points, e = lines.reshape(-1, 3)[first], back.reshape(-1, 2)
    e = e[e[:, 0] != e[:, 1]]
    if len(e) < 2:
        return
    ends = list(np.flatnonzero(np.bincount(e.ravel(), minlength=len(points)) % 2))
    extra = []
    while len(ends) > 1:                                                      # where the part was open, the gap is closed straight across
        a = ends.pop()
        k = int(((points[ends] - points[a]) ** 2).sum(1).argmin())
        extra.append((a, ends.pop(k)))
    e = np.concatenate([e, np.array(extra, int).reshape(-1, 2)])
    if len(e) < 3:
        return
    way = height.way
    u = np.cross(way, (0, 0, 1.) if abs(way[2]) < .8 else (1., 0, 0))
    u /= np.linalg.norm(u)
    v = np.cross(way, u)
    flat = np.stack([points @ u, points @ v], 1)
    a, b = flat[e[:, 0]], flat[e[:, 1]]

    def inside(q):
        cross = (a[:, 1] > q[:, None, 1]) != (b[:, 1] > q[:, None, 1])
        with np.errstate(divide='ignore', invalid='ignore'):
            x = a[:, 0] + (q[:, None, 1] - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
        return ((cross & (q[:, None, 0] < x)).sum(1) % 2) == 1

    def away(q):
        d = b - a
        t = np.clip(((q[:, None] - a) * d).sum(2) / np.maximum((d * d).sum(1), 1e-12), 0, 1)
        return np.linalg.norm(q[:, None] - a - d * t[..., None], axis=2).min(1)
    low, high = flat.min(0), flat.max(0)
    step = (.84 if bars else 1.25) if kind != RUST else 9.
    inner = np.zeros((0, 2))
    if (high - low).min() > .3 and kind != RUST:
        nx, ny = (np.ceil((high - low) / step).astype(int) + 1)
        grid = np.stack(np.meshgrid(np.arange(nx), np.arange(ny), indexing='ij'), -1).reshape(-1, 2) * step + low
        grid = grid + CHANCE.uniform(-.24, .24, grid.shape)
        grid = grid[inside(grid)]
        if len(grid):
            inner = grid[away(grid) > .13]
    everything = np.concatenate([flat, inner])
    try:
        out, _, faces, origin, _, _ = delaunay_2d_cdt([Vector(q) for q in everything], [tuple(map(int, q)) for q in e], [], 0, 1e-6)
    except Exception as fault:
        print('CAP', fault)
        return
    out = np.array([tuple(q) for q in out])
    faces = np.array([q for q in faces if len(q) == 3], int).reshape(-1, 3)
    if not len(faces):
        return
    faces = faces[inside(out[faces].mean(1))]
    if not len(faces):
        return
    base = way * height.off

    def lifted(q):                                                            # from the chart back onto the wandering surface
        q = u * q[:, :1] + v * q[:, 1:] + base
        for _ in range(5):
            q = q - way * height(q)[:, None]
        return q
    place, rim = lifted(out), np.zeros(len(out), bool)
    for i, o in enumerate(origin):
        o = [k for k in o if k < len(points)]
        if o:
            place[i], rim[i] = points[o[0]], True
    depth = np.where(rim, 0, np.minimum(away(out), .45) / .45)
    c, c2 = out[faces[:, 1]] - out[faces[:, 0]], out[faces[:, 2]] - out[faces[:, 0]]
    turn = c[:, 0] * c2[:, 1] - c[:, 1] * c2[:, 0]                            # u, v and the way make a right-handed set
    area, flip = np.abs(turn).sum() / 2, turn < 0
    faces[flip] = faces[flip][:, ::-1]
    for heap, sign in ((up, 1), (down, -1)):
        hollow = depth * CHANCE.uniform(.04, .34, len(out)) if kind != RUST else depth * 0
        q = place + sign * way * hollow[:, None]
        f = faces[:, ::-1] if sign > 0 else faces
        p = q[f]
        n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        shade = np.clip(.95 - hollow[f] * 1.5 - CHANCE.uniform(0, .16, (len(f), 1)), .3, 1)
        value = np.concatenate([np.repeat(n[:, None], 3, 1), shade[..., None], np.full((*shade.shape, 1), .14), np.full((*shade.shape, 1), .6), np.ones((*shade.shape, 1)), out[f]], 2)
        heap.append(Heap(p, value, np.full(len(f), kind, object), np.full(len(f), part), np.zeros(len(f), bool)))
        if bars and kind == STONE and area > .5 and len(inner):
            for k in CHANCE.permutation(len(inner))[:min(4, 1 + int(area / 1.6))]:
                bar(heap, part, lifted(inner[k:k + 1])[0] + sign * way * .3, -sign * way)


NEXT_PART = [10 ** 6]


def bar(heap, part, at, way):
    """A bent iron bar that sticks out of the break, but at rest stays inside the stone of the neighbour."""
    side = np.cross(way, CHANCE.normal(0, 1, 3))
    side /= np.linalg.norm(side)
    long, bend = CHANCE.uniform(.75, 1.45), CHANCE.uniform(-.34, .34)
    path = [at, at + way * long * .5 + side * bend * .15, at + way * long * .8 + side * bend * .6, at + way * long + side * bend * 1.3]
    while len(path) > 2 and not all(within(part, q) for q in path[1:]):
        path.pop()
    if len(path) < 3:
        return
    path = np.array(path)
    b1 = np.cross(way, side)
    rings = [[q + (side * math.cos(t) + b1 * math.sin(t)) * .028 for t in (0, 2.094, 4.189)] for q in path]
    p, n = [], []
    for r, s in zip(rings[:-1], rings[1:]):
        for i in range(3):
            j = (i + 1) % 3
            p += [[r[i], s[j], r[j]], [r[i], s[i], s[j]]]
    p.append([rings[-1][0], rings[-1][2], rings[-1][1]])
    p = np.array(p)
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    mid = path[:-1].mean(0)
    if ((p[0].mean(0) - path[:2].mean(0)) @ n[0]) < 0:
        p, n = p[:, ::-1], -n
    one = np.ones((len(p), 3, 1))
    value = np.concatenate([np.repeat(n[:, None], 3, 1), one * .8, one * .3, one * .7, one, (p @ way)[..., None], (p @ side)[..., None]], 2)
    NEXT_PART[0] += 1
    heap.append(Heap(p, value, np.full(len(p), RUST, object), np.full(len(p), NEXT_PART[0] % 100000 + 5000), np.ones(len(p), bool)))


# ---------------------------------------------------------------------------------------------------------------------
# The building, taken apart as it would come apart.
# ---------------------------------------------------------------------------------------------------------------------

def load():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(PROPS, 'cathedral.glb'))
    thing = next(o for o in bpy.data.objects if o.type == 'MESH')
    mesh, turn = thing.data, np.array(thing.matrix_world)
    count = len(mesh.polygons)
    get = lambda data, key, n, wide, kind=np.float32: (lambda out: (data.foreach_get(key, out), out.reshape(-1, wide))[1])(np.empty(n * wide, kind))
    v = get(mesh.vertices, 'co', len(mesh.vertices), 3).astype(float) @ turn[:3, :3].T + turn[:3, 3]
    f = get(mesh.polygons, 'vertices', count, 3, np.int32)
    n = get(mesh.corner_normals, 'vector', count * 3, 3).astype(float) @ turn[:3, :3].T
    layer = mesh.color_attributes[0]
    colour = get(layer.data, 'color', len(layer.data), 4).astype(float)
    colour = colour if layer.domain == 'CORNER' else colour[f.ravel()]
    chart = get(mesh.uv_layers[0].data, 'uv', count * 3, 2).astype(float)
    names = np.array([m.name for m in mesh.materials], object)
    kind = names[get(mesh.polygons, 'material_index', count, 1, np.int32).ravel()]
    materials = {m.name: m for m in mesh.materials}
    bpy.data.objects.remove(thing)
    h = Heap(v[f], np.concatenate([n, colour, chart], 1).reshape(-1, 3, 9), kind, np.zeros(count, int), np.zeros(count, bool))
    points, g = welded(h.p)
    _, h.part = np.unique(parts_of(g, len(points)), return_inverse=True)
    print('WHOLE', count, 'triangles', h.part.max() + 1, 'parts', flush=True)
    return h, materials


def filling(low, high, part, step=2.2):
    """A block of plain stone under the thin skins of the plinth."""
    low, high = np.array(low, float), np.array(high, float)
    p = []
    for k in range(3):
        i, j = (k + 1) % 3, (k + 2) % 3
        us, vs = (np.linspace(low[q], high[q], max(2, round((high[q] - low[q]) / step) + 1)) for q in (i, j))
        for end, sign in ((low[k], -1), (high[k], 1)):
            for a0, a1 in zip(us[:-1], us[1:]):
                for b0, b1 in zip(vs[:-1], vs[1:]):
                    q = np.zeros((4, 3))
                    q[:, k], q[:, i], q[:, j] = end, (a0, a1, a1, a0), (b0, b0, b1, b1)
                    q = q if sign > 0 else q[::-1]
                    p += [q[[0, 1, 2]], q[[0, 2, 3]]]
    p = np.array(p)
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    one = np.ones((len(p), 3, 1))
    return Heap(p, np.concatenate([np.repeat(n[:, None], 3, 1), one * .5, one * .1, one * .4, one, p[..., :2]], 2), np.full(len(p), STONE, object), np.full(len(p), part), np.zeros(len(p), bool))


def take_apart(h):
    """Every heap in the list becomes a piece."""
    n = h.part.max() + 1
    low, high = np.full((n, 3), 1e9), np.full((n, 3), -1e9)
    np.minimum.at(low, h.part, h.p.min(1))
    np.maximum.at(high, h.part, h.p.max(1))
    size, mid, amount = high - low, (low + high) / 2, np.bincount(h.part, minlength=n)
    kind = np.empty(n, object)
    kind[h.part] = h.kind
    h.whole = (size.max(1) < 1.75)[h.part]
    r = np.abs(mid[:, :2] - TOWER)
    pinnacle = (np.abs(np.abs(mid[:, 0]) - 8.25) < 1.2) & (np.minimum(np.abs(mid[:, 1] - 3.3), np.abs(mid[:, 1] - 18.9)) < 1.2) & (size[:, 0] < 2.4) & (size[:, 1] < 2.4) & (high[:, 2] > 2.7) & (low[:, 2] > 2.2)
    angel = amount > 3000
    halo = (kind == RUST) & (mid[:, 1] < 1.4) & (low[:, 2] > 5) & (high[:, 2] < 10.5)
    wing = (kind == STONE) & (mid[:, 1] < 4.9) & (low[:, 2] > 2.6) & (high[:, 2] < 19) & (np.abs(mid[:, 0]) > .7) & ~pinnacle & ~angel & (size.max(1) > 1.5) & (size[:, 2] < 12)
    leap = (kind == RUST) & (r.max(1) > 6.4) & ~pinnacle & (low[:, 2] > 2.4) & (high[:, 2] > 8)
    shoulder = (kind == RUST) & (size[:, 2] > 5) & (low[:, 2] > 26) & (high[:, 2] < 48) & (size[:, :2].max(1) > .9)
    plinth = (low[:, 2] < 2.2) | (high[:, 2] < 3.4) & ~pinnacle & ~leap
    corner = (r.max(1) > 9.3) & (np.abs(np.abs(mid[:, 0]) - 9.95) < .9) & (low[:, 2] > 2.2) & (high[:, 2] < 6) & ~pinnacle      # what stands on the corner posts
    plinth |= corner
    plinth &= ~angel
    leap &= ~halo
    leap, shoulder, wing, halo = (q & ~plinth for q in (leap, shoulder, wing, halo))
    rest = ~(pinnacle | angel | halo | wing | leap | shoulder | plinth)
    for part in np.flatnonzero((size.max(1) >= 1.75) & (kind != RUST)):
        q = h.p[h.part == part]
        SOLID[part] = BVHTree.FromPolygons(q.reshape(-1, 3).tolist(), np.arange(len(q) * 3).reshape(-1, 3).tolist())
    of = lambda mask: h.take(mask[h.part])
    pieces = []

    def add(*heaps):
        pieces.extend(q for q in heaps if len(q))

    # The plinth, in blocks of about four metres.
    base = Heap.of([of(plinth), filling((LEFT + .55, 1.95, .02), (RIGHT - .55, BACK - .55, DECK - .07), n)])
    SOLID[n] = BVHTree.FromPolygons(base.p[base.part == n].reshape(-1, 3).tolist(), np.arange((base.part == n).sum() * 3).reshape(-1, 3).tolist())
    for y in (3.7, 8.4, 13.5, 17.8, None):
        row, base = split(base, reverse(Break((CHANCE.normal(0, .07), 1, CHANCE.normal(0, .14)), (0, y, 1.2), .5, 2.4))) if y else (base, None)
        for x in (-6.2, -2.0, 2.0, 6.2, None):
            if x is None:
                add(row)
                break
            left, row = split(row, reverse(Break((1, CHANCE.normal(0, .12), CHANCE.normal(0, .16)), (x + CHANCE.uniform(-.7, .7), 0 if y is None else y - 2, 1.2), .5, 2.4)))
            add(left)
    # The great iron arches, each snapped once; their feet go with the deck they are bolted to.
    for part in np.flatnonzero(leap):
        arch = h.take(h.part == part)
        up, down = split(arch, Break((CHANCE.normal(0, .3), CHANCE.normal(0, .3), 1), (0, 0, low[part][2] + size[part][2] * CHANCE.uniform(.45, .66)), .08), .5, bars=False)
        add(up, down)
    for part in np.flatnonzero(shoulder):
        add(h.take(h.part == part))
    # Thorned spires.
    thorns = of(pinnacle)
    for sx in (-1, 1):
        for y in (3.3, 18.9):
            near = np.linalg.norm(thorns.p.mean(1)[:, :2] - (sx * 8.25, y), axis=1) < 1.7
            own = thorns.take(near)
            spire, foot = split(own, Break((*CHANCE.normal(0, .2, 2), 1), (sx * 8.25, y, 4.95), .15, .8), .4)
            tip, spire = split(spire, Break((*CHANCE.normal(0, .3, 2), 1), (sx * 8.25, y, CHANCE.uniform(7.6, 8.8)), .1, .6), .4)
            add(foot, spire, tip)
    # The angel: head, breast, waist, arms.
    head = np.flatnonzero(angel & (size.max(1) < 3) & (np.abs(mid[:, 0]) < .3))[0]
    trunk = of(angel | halo)
    is_head = (trunk.part == head) | np.isin(trunk.part, np.flatnonzero(halo))
    add(trunk.take(is_head))
    trunk = trunk.take(~is_head)
    for s in (-1, 1):
        arm, trunk = split(trunk, Break((s, .1, .25), (s * 1.75, 0, 5.4), .14, .8), .35)
        hand, arm = split(arm, Break((s, -.3, 0), (s * 3.3, 0, 5.4), .1, .6), .3)
        add(hand, arm)
    breast, waist = split(trunk, Break((.12, .1, 1), (0, 0, 4.05), .16, .9), .4)
    add(breast, waist)
    # Its wings: the bone breaks, the feathers fly in bundles.
    feathers = of(wing)
    whole = [p for p in np.flatnonzero(wing) if amount[p] < 60]
    for s in (-1, 1):
        own = feathers.take((mid[feathers.part][:, 0] > 0) == (s > 0))
        for a in (14, 34, 52, 68):
            way = np.array([-s * math.sin(math.radians(a)), 0, math.cos(math.radians(a))])
            own, low_ = split(own, Break(way, (s * 1.7, 2.4, 5.0 + a * .075), .12, .9), .4, spare=whole)
            add(low_)
        add(own)
    # The tower: hollow storeys, each face for itself, then along its bays.
    body = of(rest)
    pillars = [p for p in np.flatnonzero(rest) if size[p][2] > 9 and max(size[p][:2]) < 3.2 and min(r[p]) > 1.9 and abs(r[p][0] - r[p][1]) < .35]

    homes = {p: mid[p] for p in pillars}                                      # thorns and rings stay with the shaft they sit on
    for p in np.flatnonzero(rest & (size.max(1) < 1.75)):
        for q in pillars:
            if np.abs(mid[p][:2] - mid[q][:2]).max() < size[q][:2].max() / 2 + .25 and low[q][2] - .2 < mid[p][2] < high[q][2] + .3:
                homes[p] = mid[q]
                low[p][2] = low[q][2]                                         # and count to its storey
    first, second, third = (low[:, 2] < 25), (low[:, 2] >= 25) & (low[:, 2] < 40), (low[:, 2] >= 40) & (low[:, 2] < 50.4)

    def storey(mask, bands, hollow, rough, bays):
        rising = of(rest & mask)
        for z in (*bands, None):
            if z is None:
                band = rising
            else:
                rising, band = split(rising, Break((*CHANCE.normal(0, .10, 2), 1), (*TOWER, z), rough, 2.0))
            slant = CHANCE.uniform(-.05, .05, 2)                              # a steeper one would leave a corner to the wrong wall, and it would be thrown out below
            right, left = split(band, Break((1, 1 + slant[0], 0), (*TOWER, 0), rough, 2.), spare=homes)
            for part, k in ((right, 0), (left, 1)):
                a, b = split(part, Break((1, -1 + slant[1], 0), (*TOWER, 0), rough, 2.), spare=homes)
                # right of both: +X; right of the first only: +Y; right of the second only: -Y, the front; neither: -X
                for wall, out in ((a, (1, 0)) if k == 0 else (a, (0, -1)), (b, (0, 1)) if k == 0 else (b, (-1, 0))):
                    out = np.array([*out, 0.])
                    wall, _ = split(wall, Break(out, (*(TOWER + out[:2] * hollow), 0), .14, 1.1), 1.5, bars=False)
                    along = np.array([-out[1], out[0], 0])
                    cuts = bays(out)
                    for c in cuts:
                        bay, wall = split(wall, reverse(Break(along + (0, 0, CHANCE.normal(0, .10)), (*TOWER, 0) + along * c + (0, 0, 0 if z is None else z - 2) * np.array([0, 0, 1]), rough, 1.8)))
                        add(bay)
                    add(wall)
    storey(first, (6.9, 11.4, 16.3, 21.4), 2.78, .34, lambda out: (-3.0, 3.0) if out[1] < 0 else (CHANCE.choice((-1.05, 1.05)) + CHANCE.uniform(-.3, .3),))
    storey(second, (31.3, 36.2), 2.47, .28, lambda out: (CHANCE.choice((-.9, .9)) + CHANCE.uniform(-.2, .2),))
    storey(third, (45.9,), 1.17, .22, lambda out: ())
    # The light at the top and what is left of the spire.
    crown = of(rest & (low[:, 2] >= 50.4))
    ribs = [p for p in np.flatnonzero(rest & (low[:, 2] >= 50.4) & (kind == RUST)) if size[p][2] > 3.5]
    for p in ribs:
        add(crown.take(crown.part == p))
    crown = crown.take(~np.isin(crown.part, ribs))
    spire, drum = split(crown, Break((.08, -.05, 1), (*TOWER, 55.05), .12, .8), .4)
    tip, spire = split(spire, Break((.25, .1, 1), (*TOWER, 58.5), .12, .6), .35)
    add(tip, spire)
    a, b = split(drum, Break((1, .5, 0), (*TOWER, 0), .15, .9), .45)
    for part in (a, b):
        add(*split(part, Break((-.5, 1, 0), (*TOWER, 0), .15, .9), .45))
    left_out = plinth.sum() + sum(q.sum() for q in (pinnacle, angel, halo, wing, leap, shoulder, rest))
    print('PARTS', {k: int(q.sum()) for k, q in dict(pinnacle=pinnacle, angel=angel, halo=halo, wing=wing, leap=leap, shoulder=shoulder, plinth=plinth, rest=rest).items()}, 'of', n, 'counted', int(left_out), flush=True)
    return pieces


def reverse(b):
    """The same break seen from the other side."""
    b.way, b.off, rough = -b.way, -b.off, b.rough
    return b


# ---------------------------------------------------------------------------------------------------------------------
# Pieces with a weight.
# ---------------------------------------------------------------------------------------------------------------------

def weight(h):
    """Volume and middle of mass; what is only a skin counts with a thickness of six centimetres."""
    volume, moment = 0., np.zeros(3)
    points, f = welded(h.p)
    for part in np.unique(h.part):
        rows = h.part == part
        p, g = h.p[rows], f[rows]
        e = np.sort(np.concatenate([g[:, [0, 1]], g[:, [1, 2]], g[:, [2, 0]]]), 1)
        _, count = np.unique(e, axis=0, return_counts=True)
        o = p.mean((0, 1))
        q = p - o
        v = np.einsum('ij,ij->i', q[:, 0], np.cross(q[:, 1], q[:, 2])) / 6
        area = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2
        if (count == 1).sum() <= .04 * len(count) and v.sum() > 1e-6:
            volume += v.sum()
            moment += (v[:, None] * q.sum(1) / 4).sum(0) + o * v.sum()
        else:
            volume += area.sum() * .06
            moment += (area[:, None] * p.mean(1)).sum(0) * .06
    return volume, moment / volume


def merged(pieces, least=.035):
    """Splinters join the piece they touch."""
    order = [(weight(h), h) for h in pieces]
    keep = [[w, h] for w, h in order if w[0] >= least and len(h) > 20]
    for w, h in order:
        if w[0] >= least and len(h) > 20:
            continue
        k = int(np.argmin([np.abs(q.p.reshape(-1, 3)[::7] - w[1]).max(1).min() for _, q in keep]))
        keep[k][1] = Heap.of([keep[k][1], h])
        keep[k][0] = weight(keep[k][1])
    return keep


def build(pieces, materials):
    keys = list(materials)
    order = sorted(pieces, key=lambda q: (round(q[0][1][2] / 4), q[0][1][0]))
    total = 0
    for i, ((volume, middle), h) in enumerate(order):
        name = f'piece_{i:03d}'
        mesh = bpy.data.meshes.new(name)
        local = np.float32(h.p - middle).reshape(-1, 3)
        both = np.round(np.concatenate([local * 20000, h.a.reshape(-1, 9)[:, :3] * 300], 1)).astype(np.int64)
        _, first, back = np.unique(both, axis=0, return_index=True, return_inverse=True)
        f = back.reshape(-1, 3)
        good = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])
        a = h.a[good]
        mesh.from_pydata(local[first].tolist(), [], f[good].tolist())
        used = [k for k in keys if (h.kind[good] == k).any()]
        for k in used:
            mesh.materials.append(materials[k])
        mesh.polygons.foreach_set('material_index', np.array([used.index(k) for k in h.kind[good]], np.int32))
        mesh.polygons.foreach_set('use_smooth', [True] * int(good.sum()))
        mesh.uv_layers.new(name='UVMap').data.foreach_set('uv', np.float32(a[..., 7:9]).ravel())
        layer = mesh.color_attributes.new('Color', 'FLOAT_COLOR', 'CORNER')
        layer.data.foreach_set('color', np.float32(np.clip(a[..., 3:7], 0, 1)).ravel())
        n = a[..., :3].reshape(-1, 3)
        mesh.normals_split_custom_set((n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)).tolist())
        thing = bpy.data.objects.new(name, mesh)
        thing.location = middle
        thing['mass'] = round(float(volume), 3)
        bpy.context.collection.objects.link(thing)
        total += int(good.sum())
    volumes = np.array([q[0][0] for q in order])
    print('PIECES', len(order), 'TRIANGLES', total, 'm3', volumes.sum().round(1), 'from', volumes.min().round(3), 'to', volumes.max().round(1), flush=True)
    e = np.array([np.ptp(q[1].p.reshape(-1, 3), 0).max() for q in order])
    print('SIZES', np.round(np.percentile(e, (0, 10, 50, 90, 100)), 1), 'most triangles', max(len(q[1]) for q in order))
    p = np.concatenate([q[1].p.reshape(-1, 3) for q in order])
    print('BOUNDS', p.min(0).round(2), p.max(0).round(2), flush=True)


def export():
    bpy.context.preferences.filepaths.save_version = 0
    where = os.path.join(ROOT, 'art', 'classic', 'films')
    os.makedirs(where, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(where, NAME + '.blend'), compress=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(PROPS, NAME + '.glb'), export_yup=True, export_extras=True, export_vertex_color='ACTIVE', export_all_vertex_colors=True)


# ---------------------------------------------------------------------------------------------------------------------
# Pictures: at rest beside the unbroken one, and thrown apart.
# ---------------------------------------------------------------------------------------------------------------------

def pictures(which):
    sys.argv = [sys.argv[0]]
    sys.path.insert(0, HERE)
    import ruinkit
    ruinkit.MATERIALS.update({k: (.95, .33, .045) for k in ('glow_warm', 'glow_ember')} | {'glow_green': (.05, .30, .13)})
    things = [o for o in bpy.data.objects if o.name.startswith('piece_')]
    rest = {o.name: o.location.copy() for o in things}
    holder = bpy.data.objects.new(NAME, bpy.data.meshes.new(NAME))
    for m in {m.name: m for o in things for m in o.data.materials}.values():
        holder.data.materials.append(m)
    bpy.context.collection.objects.link(holder)
    chance = np.random.default_rng(4)
    blasts = [Vector((1., 7., 5.)), Vector((-1., 13., 24.))]
    for i, name in enumerate(which):
        thrown = {'apart': .55, 'burst': 1.6, 'close': 1.1, 'back': .8}.get(name, 0)
        for o in things:
            o.location, o.rotation_euler = rest[o.name], (0, 0, 0)
            if thrown:
                push = Vector((0, 0, 0))
                for b in blasts:
                    d = rest[o.name] - b
                    push += d.normalized() * (22 / (3 + d.length))
                o.location = rest[o.name] + push * thrown * 1.4
                o.rotation_euler = chance.normal(0, .28 * thrown, 3)
        view = {'whole': ((0, 11, 30), (0, -92, 14), 48, (900, 1300), -34), 'seams': ((0, 5, 14), (22, -44, 9), 50, (1400, 1100), -34), 'three': ((0, 9, 29), (62, -66, 20), 44, (900, 1300), -34),
                'apart': ((0, 9, 29), (72, -76, 24), 40, (1000, 1300), -34), 'burst': ((0, 9, 30), (90, -96, 24), 36, (1200, 1300), -34), 'close': ((2, 4, 18), (26, -34, 16), 34, (1400, 1100), -34),
                'back': ((0, 11, 20), (-44, 66, 22), 36, (1200, 1200), 215)}[name]
        ruinkit.pictures(NAME, {name: view}, None) if i == 0 else again(ruinkit, name, view)


def again(kit, name, view):
    look, eye, lens, size, sun = view
    scene = bpy.context.scene
    bpy.data.objects['sun'].rotation_euler = [math.radians(a) for a in (50, 0, sun)]
    camera = scene.camera
    camera.data.lens, camera.location = lens, eye
    camera.rotation_euler = (Vector(look) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = os.path.join(kit.PICTURES, f'{NAME}_{name}.jpg')
    bpy.ops.render.render(write_still=True)


def compare(h, pieces):
    """Every place on the unbroken building must still lie on some piece. What is missing must at least be out of sight."""
    whole = Heap.of([q for _, q in pieces])
    tree = BVHTree.FromPolygons(whole.p.reshape(-1, 3).tolist(), np.arange(len(whole) * 3).reshape(-1, 3).tolist())
    own = BVHTree.FromPolygons(h.p.reshape(-1, 3).tolist(), np.arange(len(h) * 3).reshape(-1, 3).tolist())
    area = np.linalg.norm(np.cross(h.p[:, 1] - h.p[:, 0], h.p[:, 2] - h.p[:, 0]), axis=1) / 2
    pick = np.random.default_rng(3)
    rows = np.concatenate([np.arange(len(h)), pick.choice(len(h), 60000, p=area / area.sum())])
    t = pick.dirichlet((1, 1, 1), len(rows))
    at = (h.p[rows] * t[..., None]).sum(1)
    n = (h.a[rows][..., :3] * t[..., None]).sum(1)
    far = np.array([(lambda q: 9. if q is None else q)(tree.find_nearest(q)[3]) for q in at.tolist()])
    lost = np.flatnonzero(far > .01)
    print('LOST PARTS', np.unique(h.part[rows][lost], return_counts=True))
    ways = pick.normal(0, 1, (40, 3))
    ways /= np.linalg.norm(ways, axis=1, keepdims=True)
    seen = [i for i in lost if any(w @ n[i] > .1 and own.ray_cast(Vector(at[i] + n[i] * .02), Vector(w))[0] is None for w in ways)]
    depth = np.abs(at[seen][:, :2] - TOWER).max(1) if seen else np.zeros(0)
    print('DEPTH', [(a, b, np.percentile(depth[k], (0, 2, 50, 100)).round(2).tolist()) for a, b in ((2.4, 26), (26, 40.5), (40.5, 51)) for k in [(at[seen][:, 2] > a) & (at[seen][:, 2] < b)] if k.any()])
    print('COMPARED', len(rows), 'places,', len(lost), 'missing, of these in sight', len(seen), [at[i].round(1).tolist() for i in seen[:9]], flush=True)


def main():
    h, materials = load()
    pieces = merged(take_apart(h))
    compare(h, pieces)
    build(pieces, materials)
    if 'final' in ARGUMENTS:
        export()
    if 'renders' in ARGUMENTS:
        asked = ARGUMENTS[ARGUMENTS.index('renders') + 1:]
        pictures(asked[0].split(',') if asked else ['whole', 'seams', 'apart', 'burst', 'close', 'back'])


main()
