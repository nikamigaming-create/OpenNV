"""Shared tools for the film props: solids described by distance, tubes, ropes and lathed forms, surfaces drawn by nodes,
baking to one picture per prop, export and pictures to judge by.

Metres, Z up, the front looks along -Y, which the export turns into +Z. All of it is our own geometry and paint.
"""
import math
import os
import sys

import bpy
import numpy as np
import openvdb
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MODELS = os.path.join(ROOT, 'runtime', 'assets', 'classic', 'props')
SOURCES = os.path.join(ROOT, 'art', 'classic', 'films')
PICTURES = os.path.join(HERE, 'renders')
WORK = os.path.join(HERE, 'work')
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
os.makedirs(WORK, exist_ok=True)


# ------------------------------------------------------------------------------------------------ noise at points
def _hash(i, j, k, seed):
    h = (i.astype(np.uint32) * np.uint32(374761393) + j.astype(np.uint32) * np.uint32(668265263)
         + k.astype(np.uint32) * np.uint32(2147483647) + np.uint32(seed * 1274126177 & 0xffffffff))
    h = (h ^ (h >> np.uint32(13))) * np.uint32(1274126177)
    h = (h ^ (h >> np.uint32(16))) * np.uint32(2246822519)
    return h ^ (h >> np.uint32(13))


def noise(p, seed=0):
    """Smooth noise between about -1 and 1."""
    p = np.asarray(p, np.float32)
    c = np.floor(p).astype(np.int32)
    f = p - c
    w = f * f * f * (f * (f * 6 - 15) + 10)
    out = np.zeros(len(p), np.float32)
    for n in range(8):
        a, b, d = n & 1, n >> 1 & 1, n >> 2 & 1
        h = _hash(c[:, 0] + a, c[:, 1] + b, c[:, 2] + d, seed)
        gx = (h & np.uint32(1023)).astype(np.float32) / 511.5 - 1
        gy = (h >> np.uint32(10) & np.uint32(1023)).astype(np.float32) / 511.5 - 1
        gz = (h >> np.uint32(20) & np.uint32(1023)).astype(np.float32) / 511.5 - 1
        out += ((w[:, 0] if a else 1 - w[:, 0]) * (w[:, 1] if b else 1 - w[:, 1]) * (w[:, 2] if d else 1 - w[:, 2])
                * (gx * (f[:, 0] - a) + gy * (f[:, 1] - b) + gz * (f[:, 2] - d)))
    return out * 1.6


def fbm(p, octaves=4, seed=0, gain=.5):
    p = np.asarray(p, np.float32)
    out, size = np.zeros(len(p), np.float32), 1.
    for i in range(octaves):
        out += noise(p * 2 ** i + 17.3 * i, seed + i) * size
        size *= gain
    return out


def cells(p, seed=0):
    """Distance to the nearest and the second nearest of scattered points, and a number for the nearest."""
    p = np.asarray(p, np.float32)
    c = np.floor(p).astype(np.int32)
    first, second, who = np.full(len(p), 9., np.float32), np.full(len(p), 9., np.float32), np.zeros(len(p), np.float32)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for d in (-1, 0, 1):
                q = c + np.array([a, b, d])
                h = _hash(q[:, 0], q[:, 1], q[:, 2], seed)
                at = np.stack([(h >> np.uint32(s) & np.uint32(1023)).astype(np.float32) / 1023 for s in (0, 10, 20)], 1)
                r = np.sqrt(((q + at - p) ** 2).sum(1))
                near = r < first
                second = np.where(near, first, np.minimum(second, r))
                who = np.where(near, (h >> np.uint32(5) & np.uint32(4095)).astype(np.float32) / 4095, who)
                first = np.minimum(first, r)
    return first, second, who


# ------------------------------------------------------------------------------------------------ solids by distance
def vec(*v): return np.array(v, np.float32)
def length(v): return np.sqrt((v * v).sum(-1))
def step(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def blend(a, b, soft):
    if soft <= 0:
        return np.minimum(a, b)
    h = np.maximum(soft - np.abs(a - b), 0) / soft
    return np.minimum(a, b) - h * h * soft * .25


def carve(a, b, soft=0.): return -blend(-a, b, soft)
def overlap(a, b, soft=0.): return -blend(-a, -b, soft)


def ellipsoid(p, c, r, turn=None):
    q = p - vec(*c)
    if turn is not None:
        q = q @ turn
    r = vec(*r)
    k0, k1 = length(q / r), length(q / (r * r))
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def limb(p, a, b, ra, rb=None):
    rb = ra if rb is None else rb
    a, b = vec(*a), vec(*b)
    d = b - a
    t = np.clip((p - a) @ d / max(float(d @ d), 1e-12), 0, 1)
    return length(p - a - t[:, None] * d) - (ra + (rb - ra) * t)


def strand(p, points, radii, soft=0.):
    d = None
    for i in range(len(points) - 1):
        piece = limb(p, points[i], points[i + 1], radii[i], radii[i + 1])
        d = piece if d is None else blend(d, piece, soft)
    return d


def block(p, c, half, edge=0., turn=None):
    q = p - vec(*c)
    if turn is not None:
        q = q @ turn
    q = np.abs(q) - (vec(*half) - edge)
    return length(np.maximum(q, 0)) + np.minimum(q.max(1), 0) - edge


def turned(x=0, y=0, z=0):
    """Rotation in degrees; points as rows are turned with p @ turned(...).T, and p @ turned(...) goes back."""
    x, y, z = (math.radians(a) for a in (x, y, z))
    X = np.array([[1, 0, 0], [0, math.cos(x), -math.sin(x)], [0, math.sin(x), math.cos(x)]])
    Y = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    Z = np.array([[math.cos(z), -math.sin(z), 0], [math.sin(z), math.cos(z), 0], [0, 0, 1]])
    return (Z @ Y @ X).astype(np.float32)


def field_quads(shape, low, high, size, near=None):
    """The surface of a solid as quads. With near, the costly shape is only asked where the cheap one is close to 0."""
    low, high = np.array(low, np.float32), np.array(high, np.float32)
    n = np.ceil((high - low) / size).astype(int) + 1
    axes = [np.float32(low[i] + size * np.arange(n[i])) for i in range(3)]
    field = np.empty(n, np.float32)
    slab = max(1, 1_200_000 // int(n[1] * n[2]))
    yz = np.stack(np.meshgrid(axes[1], axes[2], indexing='ij'), -1).reshape(-1, 2)
    for i in range(0, n[0], slab):
        xs = axes[0][i:i + slab]
        p = np.empty((len(xs) * len(yz), 3), np.float32)
        p[:, 0] = np.repeat(xs, len(yz))
        p[:, 1:] = np.tile(yz, (len(xs), 1))
        if near is None:
            d = shape(p)
        else:
            guess, reach = near
            d = guess(p)
            ask = np.abs(d) < reach
            if ask.any():
                d = d.copy()
                d[ask] = shape(p[ask])
        field[i:i + slab] = d.reshape(len(xs), n[1], n[2])
    grid = openvdb.FloatGrid(background=3 * size)
    grid.copyFromArray(np.clip(field, -3 * size, 3 * size))
    v, q = grid.convertToQuads(isovalue=0)
    return (v * size + low).astype(np.float32), np.asarray(q)


def gradient(shape, v, e):
    g = np.stack([shape(v + vec(*(e if k == i else 0 for k in range(3)))) - shape(v - vec(*(e if k == i else 0 for k in range(3)))) for i in range(3)], 1)
    return g / np.maximum(length(g), 1e-9)[:, None]


# ------------------------------------------------------------------------------------------------ parts
class Part:
    """Points and faces with the place each point had before it was put somewhere (rest) and one number of its own (tone)."""
    def __init__(s, v, f, mat, rest=None, tone=None, uv=None, smooth=True, extra=None):
        s.v, s.mat, s.smooth, s.uv = np.asarray(v, np.float32), mat, smooth, uv
        s.f = f if isinstance(f, list) else np.asarray(f).tolist()
        s.rest = s.v.copy() if rest is None else np.asarray(rest, np.float32)
        s.tone = np.full(len(s.v), CHANCE.random() if tone is None else tone, np.float32) if np.ndim(tone) == 0 else np.asarray(tone, np.float32)
        s.extra = np.zeros(len(s.v), np.float32) if extra is None else np.asarray(extra, np.float32)

    def copy(s, tone=None):
        return Part(s.v.copy(), s.f, s.mat, s.rest + CHANCE.random(3) * 7, CHANCE.random() if tone is None else tone, s.uv, s.smooth, s.extra)

    def move(s, at=(0, 0, 0), turn=None, scale=1.):
        s.v = s.v * np.asarray(scale, np.float32)
        if turn is not None:
            s.v = s.v @ np.asarray(turn, np.float32).T
        s.v = (s.v + vec(*at)).astype(np.float32)
        if np.linalg.det(np.diag(np.broadcast_to(np.asarray(scale, float), 3))) < 0:
            s.f = [list(q)[::-1] for q in s.f]
        return s


CHANCE = np.random.default_rng(13)


def mesh_object(name, part, link=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(part.v.tolist(), [], part.f)
    me.polygons.foreach_set('use_smooth', [part.smooth] * len(me.polygons))
    a = me.attributes.new('rest', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', part.rest.ravel())
    a = me.attributes.new('tone', 'FLOAT', 'POINT'); a.data.foreach_set('value', part.tone)
    a = me.attributes.new('extra', 'FLOAT', 'POINT'); a.data.foreach_set('value', part.extra)
    uv = me.uv_layers.new(name='UVMap')
    if part.uv is not None:
        loops = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', loops)
        uv.data.foreach_set('uv', (np.asarray(part.uv)[loops] if len(part.uv) == len(part.v) else np.asarray(part.uv)).astype(np.float32).ravel())
    if part.mat is not None:
        me.materials.append(part.mat)
    me.validate()
    o = bpy.data.objects.new(name, me)
    if link:
        bpy.context.collection.objects.link(o)
    return o


def arrays(me):
    me.calc_loop_triangles()
    v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v)
    f = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', f)
    return v.reshape(-1, 3), f.reshape(-1, 3)


def fewer(v, f, triangles):
    """The same surface with this many triangles."""
    me = bpy.data.meshes.new('t'); me.from_pydata(v.tolist(), [], np.asarray(f).tolist())
    o = bpy.data.objects.new('t', me); bpy.context.collection.objects.link(o)
    m = o.modifiers.new('d', 'DECIMATE'); n = sum(len(q) - 2 for q in f) if len(f) < 10 else len(f) * (len(f[0]) - 2)
    m.ratio = min(1, triangles / n); m.use_collapse_triangulate = True
    got = arrays(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())
    bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
    return got


def unfolded(shape, v, f, size):
    """Thinning a surface folds a triangle over here and there, which shows as a dark sliver: draw those corners flat again and back onto the solid."""
    v = np.array(v, np.float32); f = np.asarray(f); e = np.unique(np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1), axis=0); many = np.bincount(e.ravel(), minlength=len(v))[:, None]; first, best = None, (10 ** 9, v)
    for _ in range(14):
        t = v[f]; n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); n /= np.maximum(length(n), 1e-12)[:, None]; g = gradient(shape, t.mean(1).astype(np.float32), size); g /= np.maximum(length(g), 1e-9)[:, None]
        bad = (n * g).sum(1) < .15; first = bad.sum() if first is None else first
        if first > .02 * len(f): return v          # so rough a solid has no single way out; its corners are better left
        if bad.sum() < best[0]: best = (bad.sum(), v.copy())
        if not bad.any(): break
        i = np.unique(f[bad]); mean = np.zeros_like(v); np.add.at(mean, e[:, 0], v[e[:, 1]]); np.add.at(mean, e[:, 1], v[e[:, 0]]); p = v[i] * .4 + (mean[i] / many[i]) * .6; g = gradient(shape, p.astype(np.float32), size); k = length(g); d = shape(p.astype(np.float32)); back = np.clip(d / np.maximum(k, 1e-6), -2 * size, 2 * size); v[i] = p - back[:, None] * g / np.maximum(k, 1e-9)[:, None]
    if first: print('unfolded', first, '->', best[0], 'of', len(f), flush=True)
    return best[1]


def sculpt(shape, low, high, size, triangles, mat, near=None, keep=None, calm=0):
    """A Part from a solid. The full surface is returned too when keep is given, for baking its detail. Calm smooths a rough one before it is thinned, that no triangle folds over."""
    v, q = field_quads(shape, low, high, size, near)
    a, b, c = v[q[:, 0]], v[q[:, 1]], v[q[:, 2]]
    n = np.cross(b - a, c - a); mid = v[q].mean(1); g = gradient(shape, mid[::max(1, len(mid) // 500)], size)
    if (n[::max(1, len(mid) // 500)] * g).sum() < 0:
        q = q[:, ::-1]
    even = v
    for _ in range(calm):
        mean, many = np.zeros_like(v), np.zeros(len(v), np.float32)
        for k in range(4): np.add.at(mean, q[:, k], even[q[:, (k + 1) % 4]] + even[q[:, (k + 3) % 4]]); np.add.at(many, q[:, k], 2)
        even = (even * .3 + mean / np.maximum(many, 1)[:, None] * .7).astype(np.float32)
    lv, lf = fewer(even, q, triangles) if triangles and triangles < 2 * len(q) else (v, q)
    if len(lf) != len(q) and not calm: lv = unfolded(shape, lv, lf, size)
    part = Part(lv, lf, mat)
    return (part, Part(v, q, mat, tone=float(part.tone[0]))) if keep else part


def grid_faces(rows, cols, around=False, flip=False):
    i = np.arange(rows * cols).reshape(rows, cols)
    r = np.roll(i, -1, 1) if around else i[:, 1:]
    l = i if around else i[:, :-1]
    q = np.stack([l[:-1], r[:-1], r[1:], l[1:]], -1).reshape(-1, 4)
    return q[:, ::-1] if flip else q


def lathe(profile, sides, mat, wobble=0., close=False, seed=0):
    """Profile from bottom outside to top as (radius, height)."""
    pr = np.array(profile, np.float32); a = np.arange(sides) / sides * 2 * math.pi
    v = np.stack([pr[:, :1] * np.cos(a), pr[:, :1] * np.sin(a), np.repeat(pr[:, 1:], sides, 1)], -1).reshape(-1, 3)
    if wobble:
        v[:, :2] *= 1 + wobble * noise(v * 9, seed)[:, None]
    f = grid_faces(len(pr), sides, True).tolist(); m = len(pr) * sides
    for row, back in ((0, True), (len(pr) - 1, False)):          # a form that comes to a point is closed there
        if pr[row, 0] < .0021: ring = [row * sides + i for i in range(sides)]; f.append(ring[::-1] if back else ring)
    part = Part(v, f, mat)
    along = np.r_[0, np.cumsum(length(np.diff(pr, axis=0)))]
    part.extra = np.repeat(along / along[-1], sides).astype(np.float32)
    return part


def smooth_path(points, n=None, gap=None):
    """Evenly spaced points on a smooth line through the given ones."""
    p = np.asarray(points, float)
    if len(p) > 2:
        t = np.r_[0, np.cumsum(np.maximum(length(np.diff(p, axis=0)), 1e-6) ** .5)]
        s = np.linspace(0, t[-1], max(200, 30 * len(p)))
        m = np.empty_like(p)
        m[1:-1] = ((p[1:-1] - p[:-2]) / (t[1:-1] - t[:-2])[:, None] * (t[2:] - t[1:-1])[:, None] + (p[2:] - p[1:-1]) / (t[2:] - t[1:-1])[:, None] * (t[1:-1] - t[:-2])[:, None]) / (t[2:] - t[:-2])[:, None]
        m[0], m[-1] = 1.5 * (p[1] - p[0]) / (t[1] - t[0]) - .5 * m[1], 1.5 * (p[-1] - p[-2]) / (t[-1] - t[-2]) - .5 * m[-2]
        i = np.clip(np.searchsorted(t, s, 'right') - 1, 0, len(p) - 2); h = (t[i + 1] - t[i])[:, None]; u = (s[:, None] - t[i][:, None]) / h
        p = (2 * u ** 3 - 3 * u ** 2 + 1) * p[i] + (u ** 3 - 2 * u ** 2 + u) * h * m[i] + (3 * u ** 2 - 2 * u ** 3) * p[i + 1] + (u ** 3 - u ** 2) * h * m[i + 1]
    l = np.r_[0, np.cumsum(length(np.diff(p, axis=0)))]
    n = n or max(2, int(round(l[-1] / gap)) + 1)
    return np.stack([np.interp(np.linspace(0, l[-1], n), l, p[:, k]) for k in range(3)], 1)


def frames(path, up=(0, 0, 1)):
    """Along, and two directions across that turn as little as possible."""
    t = np.gradient(path, axis=0); t /= np.maximum(length(t), 1e-9)[:, None]
    u = np.cross(t[0], up)
    if length(u) < 1e-3:
        u = np.cross(t[0], (1, 0, 0))
    a = [u / length(u)]
    for i in range(1, len(t)):
        u = a[-1] - t[i] * (a[-1] @ t[i]); a.append(u / max(length(u), 1e-9))
    a = np.array(a)
    return t, a, np.cross(t, a)


def tube(path, radius, sides, mat, caps=True, flat=1., up=(0, 0, 1), twist=0.):
    path = np.asarray(path, float); n = len(path); r = np.broadcast_to(np.asarray(radius, float), (n,))
    t, a, b = frames(path, up); g = np.arange(sides) / sides * 2 * math.pi + np.arange(n)[:, None] * twist
    v = path[:, None] + r[:, None, None] * (np.cos(g)[..., None] * a[:, None] + flat * np.sin(g)[..., None] * b[:, None])
    f = grid_faces(n, sides, True).tolist()
    along = np.r_[0, np.cumsum(length(np.diff(path, axis=0)))]
    rest = np.stack([r[:, None] * np.cos(g), r[:, None] * np.sin(g), np.repeat(along[:, None], sides, 1)], -1).reshape(-1, 3)
    v = v.reshape(-1, 3)
    if caps:
        v = np.r_[v, path[:1] - t[:1] * r[0] * .35, path[-1:] + t[-1:] * r[-1] * .35]; rest = np.r_[rest, [[0, 0, 0]], [[0, 0, along[-1]]]]; m = n * sides
        f += [[(k + 1) % sides, k, m] for k in range(sides)] + [[m - sides + k, m - sides + (k + 1) % sides, m + 1] for k in range(sides)]
    p = Part(v, f, mat, rest + CHANCE.random(3) * 5)
    p.extra = np.r_[np.repeat(np.linspace(0, 1, n), sides), [0, 1] if caps else []].astype(np.float32)
    return p


def rope(path, radius, mat, pitch=5.5, sides=5, gap=None, strands=3):
    """Laid rope: real strands wound round each other."""
    path = smooth_path(path, gap=gap or radius * 1.5); t, a, b = frames(path)
    along = np.r_[0, np.cumsum(length(np.diff(path, axis=0)))]; out = []
    for k in range(strands):
        g = along / (radius * pitch) * 2 * math.pi + 2 * math.pi * k / strands
        line = path + radius * .50 * (np.cos(g)[:, None] * a + np.sin(g)[:, None] * b)
        out.append(tube(line, radius * .56, sides, mat))
    return out


def merged(parts, mat=None):
    v, f, rest, tone, extra, at = [], [], [], [], [], 0
    for p in parts:
        v.append(p.v); f += [[i + at for i in q] for q in p.f]; rest.append(p.rest); tone.append(p.tone); extra.append(p.extra); at += len(p.v)
    return Part(np.concatenate(v), f, mat or parts[0].mat, np.concatenate(rest), np.concatenate(tone), extra=np.concatenate(extra))


def settle(parts, ground, sink=.0015):
    """Lets things down until they touch what is under them."""
    parts = parts if isinstance(parts, list) else [parts]; v = np.concatenate([p.v for p in parts]); low = v[v[:, 2] < v[:, 2].min() + .012]
    drop = min(q[2] - ground(q[0], q[1]) for q in low[::max(1, len(low) // 40)]) + sink
    for p in parts: p.v = p.v - vec(0, 0, drop)
    return parts


def together(name, parts):
    """Many parts in one object that keeps their surfaces."""
    slots, groups = [], {}
    for p in parts:
        groups.setdefault(p.mat.name, []).append(p)
    made = [mesh_object(name, merged(g)) for g in groups.values()]
    bpy.ops.object.select_all(action='DESELECT')
    for o in made: o.select_set(True)
    bpy.context.view_layer.objects.active = made[0]
    if len(made) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = o.data.name = name
    return o


# ------------------------------------------------------------------------------------------------ surfaces drawn by nodes
class S:
    """A value inside a surface; ordinary sums make nodes."""
    def __init__(s, t, out): s.t, s.out = t, out
    def _m(s, kind, *a):
        n = s.t.nodes.new('ShaderNodeMath'); n.operation = kind
        for i, x in enumerate(a): s.t.put(n.inputs[i], x)
        return S(s.t, n.outputs[0])
    def __add__(s, o): return s._m('ADD', s, o)
    __radd__ = __add__
    def __mul__(s, o): return s._m('MULTIPLY', s, o)
    __rmul__ = __mul__
    def __sub__(s, o): return s._m('SUBTRACT', s, o)
    def __rsub__(s, o): return s._m('SUBTRACT', o, s)
    def __truediv__(s, o): return s._m('DIVIDE', s, o)
    def __pow__(s, o): return s._m('POWER', s, o)
    def min(s, o): return s._m('MINIMUM', s, o)
    def max(s, o): return s._m('MAXIMUM', s, o)
    def abs(s): return s._m('ABSOLUTE', s)
    def sin(s): return s._m('SINE', s)
    def fract(s): return s._m('FRACT', s)
    def clamp(s): return s.max(0.).min(1.)


class Tree:
    """Shorthand for building one surface."""
    def __init__(s, m):
        s.m = m; m.use_nodes = True; s.nodes = m.node_tree.nodes; s.links = m.node_tree.links
        s.rest = s.attr('rest', 'Vector'); s.tone = s.attr('tone', 'Fac'); s.extra = s.attr('extra', 'Fac')

    def put(s, socket, x):
        if isinstance(x, S): s.links.new(x.out, socket)
        elif isinstance(x, (tuple, list, np.ndarray)): socket.default_value = (*x, 1)[:len(socket.default_value)] if len(x) < len(socket.default_value) else tuple(x)
        else: socket.default_value = x

    def attr(s, name, out):
        n = s.nodes.new('ShaderNodeAttribute'); n.attribute_name = name; return S(s, n.outputs[out])

    def xyz(s, v):
        n = s.nodes.new('ShaderNodeSeparateXYZ'); s.put(n.inputs[0], v); return [S(s, n.outputs[i]) for i in range(3)]

    def point(s, x, y, z):
        n = s.nodes.new('ShaderNodeCombineXYZ')
        for i, a in enumerate((x, y, z)): s.put(n.inputs[i], a)
        return S(s, n.outputs[0])

    def stretch(s, v, scale):
        n = s.nodes.new('ShaderNodeVectorMath'); n.operation = 'MULTIPLY'; s.put(n.inputs[0], v); n.inputs[1].default_value = scale; return S(s, n.outputs[0])

    def noise(s, scale, detail=4, rough=.55, v=None, bend=0., ridged=False):
        n = s.nodes.new('ShaderNodeTexNoise'); n.normalize = True
        s.put(n.inputs['Vector'], v or s.rest); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail; n.inputs['Roughness'].default_value = rough; n.inputs['Distortion'].default_value = bend
        out = S(s, n.outputs[0]); return 1 - (out * 2 - 1).abs() if ridged else out

    def cells(s, scale, feature='F1', v=None, rand=1., out='Distance'):
        n = s.nodes.new('ShaderNodeTexVoronoi'); n.feature = feature; s.put(n.inputs['Vector'], v or s.rest); n.inputs['Scale'].default_value = scale; n.inputs['Randomness'].default_value = rand
        return S(s, n.outputs[out])

    def step(s, x, a, b):
        n = s.nodes.new('ShaderNodeMapRange'); n.interpolation_type = 'SMOOTHSTEP'; s.put(n.inputs[0], x)
        if a < b: n.inputs[1].default_value, n.inputs[2].default_value = a, b; return S(s, n.outputs[0])
        n.inputs[1].default_value, n.inputs[2].default_value = b, a; n.inputs[3].default_value, n.inputs[4].default_value = 1, 0; return S(s, n.outputs[0])

    def mix(s, a, b, f):
        n = s.nodes.new('ShaderNodeMix'); n.data_type = 'RGBA'; s.put(n.inputs['Factor'], f); s.put(n.inputs['A'], a); s.put(n.inputs['B'], b)
        for i in n.inputs:
            if i.type == 'RGBA' and i.name in 'AB': s.put(i, a if i.name == 'A' else b)
        return S(s, [o for o in n.outputs if o.type == 'RGBA'][0])

    def times(s, a, k):
        """A colour made lighter or darker."""
        n = s.nodes.new('ShaderNodeVectorMath'); n.operation = 'SCALE'
        if isinstance(a, S): s.put(n.inputs[0], a)
        else: n.inputs[0].default_value = tuple(a)[:3]
        s.put(n.inputs['Scale'], k); return S(s, n.outputs[0])

    def edges(s):
        """How far a place stands out; .5 is flat."""
        n = s.nodes.new('ShaderNodeNewGeometry'); return S(s, n.outputs['Pointiness'])

    def rims(s, radius):
        """How near a place is to a corner of the body, however large the faces beside it are; 0 on a flat."""
        n, b, d = s.nodes.new('ShaderNodeNewGeometry'), s.nodes.new('ShaderNodeBevel'), s.nodes.new('ShaderNodeVectorMath'); b.samples = 8; b.inputs['Radius'].default_value = radius; d.operation = 'DOT_PRODUCT'
        s.links.new(n.outputs['Normal'], d.inputs[0]); s.links.new(b.outputs[0], d.inputs[1]); return 1 - S(s, d.outputs['Value'])

    def upward(s):
        n = s.nodes.new('ShaderNodeNewGeometry'); return s.xyz(S(s, n.outputs['Normal']))[2]

    def place(s):
        n = s.nodes.new('ShaderNodeNewGeometry'); return s.xyz(S(s, n.outputs['Position']))

    def open(s, reach=.05, local=False, samples=12):
        n = s.nodes.new('ShaderNodeAmbientOcclusion'); n.samples = samples; n.only_local = local; n.inputs['Distance'].default_value = reach; return S(s, n.outputs['AO'])

    def image(s, img, uv):
        n = s.nodes.new('ShaderNodeTexImage'); n.image = img; n.extension = 'CLIP'; s.put(n.inputs[0], uv); return S(s, n.outputs['Color'])

    def done(s, colour, rough=.8, metal=0., height=None, spec=.5, glow=None):
        b = s.nodes['Principled BSDF']; s.put(b.inputs['Base Color'], colour); s.put(b.inputs['Roughness'], rough); s.put(b.inputs['Metallic'], metal)
        for key, x in (('colour', colour), ('rough', rough), ('metal', metal)):
            e = s.nodes.new('ShaderNodeEmission') if key == 'colour' else s.nodes.new('ShaderNodeValue'); e.name = 'OUT_' + key
            if key == 'colour': s.put(e.inputs[0], colour)
            elif isinstance(x, S):
                s.nodes.remove(e); e = s.nodes.new('NodeReroute'); e.name = 'OUT_' + key; s.links.new(x.out, e.inputs[0])
            else: e.outputs[0].default_value = x
        if height is not None:
            n = s.nodes.new('ShaderNodeBump'); n.inputs['Strength'].default_value = 1; n.inputs['Distance'].default_value = 1; s.put(n.inputs['Height'], height); s.links.new(n.outputs[0], b.inputs['Normal'])
        return s.m


def surface(name, build):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); build(Tree(m)); return m


def srgb(h):
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]); return tuple(float(x) for x in np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4))


# ------------------------------------------------------------------------------------------------ pictures of the surface
def unwrap(o, angle=60, margin=.0025, keep=False):
    """Spreads an object over one picture. With keep, the charts it already has are only scaled and packed."""
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    if not keep: bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin)
    bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(rotate=True, margin=margin, margin_method='ADD')
    bpy.ops.object.mode_set(mode='OBJECT')


def engine(samples=1):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = samples
    sc.render.threads_mode = 'FIXED'; sc.render.threads = 20
    return sc


FAR = 3.          # touching pieces are baked this far from each other, or each would show up on its neighbour


def spread(low, high):
    """Sets pieces apart, each with its own finer self (one part or several); returns all the fine ones."""
    assert len(low) == len(high); fine = [h if isinstance(h, list) else [h] for h in high]
    for i, (a, b) in enumerate(zip(low, fine)):
        for p in {id(p): p for p in [a] + b}.values(): p.v = p.v + vec(FAR * (i % 12), FAR * (i // 12), 0)
    return [p for b in fine for p in b]


def gather(o):
    v = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', v); v = v.reshape(-1, 3); v[:, :2] -= FAR * np.round(v[:, :2] / FAR); o.data.vertices.foreach_set('co', v.ravel()); o.data.update()


def bake(o, name, size=2048, high=None, reach=.02, small=None, two_sided=False, apart=False):
    """Colour, light-in-hollows / roughness / metal, and the fine relief of an object, as one new surface."""
    sc = engine(); mats = [m for m in o.data.materials]
    pics = {k: bpy.data.images.new(f'{name}_{k}', *(2 * [(small or {}).get(k, size)]), alpha=False, float_buffer=False, is_data=k != 'colour') for k in ('colour', 'orm', 'normal')}
    everyone = set(mats) | set(m for h in (high or []) for m in h.data.materials)
    def aim(pic):
        for m in mats:
            t = m.node_tree; n = t.nodes.get('TARGET') or t.nodes.new('ShaderNodeTexImage'); n.name = 'TARGET'; n.image = pic; t.nodes.active = n
    def ends(kind):
        for m in everyone:
            t = m.node_tree; out = next(n for n in t.nodes if n.type == 'OUTPUT_MATERIAL')
            if kind == 'normal': t.links.new(t.nodes['Principled BSDF'].outputs[0], out.inputs[0]); continue
            if kind == 'colour': t.links.new(t.nodes['OUT_colour'].outputs[0], out.inputs[0]); continue
            e = t.nodes.get('ORM') or t.nodes.new('ShaderNodeEmission'); e.name = 'ORM'; c = t.nodes.new('ShaderNodeCombineColor'); a = t.nodes.new('ShaderNodeAmbientOcclusion'); a.samples = 24; a.inputs['Distance'].default_value = .25
            t.links.new(a.outputs['AO'], c.inputs[0]); t.links.new(t.nodes['OUT_rough'].outputs[0], c.inputs[1]); t.links.new(t.nodes['OUT_metal'].outputs[0], c.inputs[2]); t.links.new(c.outputs[0], e.inputs[0]); t.links.new(e.outputs[0], out.inputs[0])
    sc.render.bake.margin = 12; sc.render.bake.use_clear = True
    for k, n in (('colour', 4), ('normal', 4), ('orm', 4)):
        if apart and k == 'orm': gather(o)
        sc.cycles.samples = n; ends(k); aim(pics[k])
        bpy.ops.object.select_all(action='DESELECT')
        use = bool(high) and k != 'orm'
        for h in high or []: h.hide_render = not use; h.select_set(use)
        o.select_set(True); bpy.context.view_layer.objects.active = o
        sc.render.bake.use_selected_to_active = use; sc.render.bake.cage_extrusion = reach; sc.render.bake.max_ray_distance = reach * 2.5
        bpy.ops.object.bake(type='NORMAL' if k == 'normal' else 'EMIT')
        pics[k].filepath_raw = os.path.join(WORK, f'{name}_{k}.png'); pics[k].file_format = 'PNG'; pics[k].save(); pics[k].pack()
    m = pictured(name, pics, two_sided)
    o.data.materials.clear(); o.data.materials.append(m)
    o.data.polygons.foreach_set('material_index', [0] * len(o.data.polygons))
    for h in high or []: bpy.data.objects.remove(h)
    return m


def pictured(name, pics, two_sided=False):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; b = t.nodes['Principled BSDF']
    def tex(k):
        n = t.nodes.new('ShaderNodeTexImage'); n.image = pics[k]; n.name = k; return n.outputs[0]
    t.links.new(tex('colour'), b.inputs['Base Color'])
    s = t.nodes.new('ShaderNodeSeparateColor'); t.links.new(tex('orm'), s.inputs[0]); t.links.new(s.outputs[1], b.inputs['Roughness']); t.links.new(s.outputs[2], b.inputs['Metallic'])
    n = t.nodes.new('ShaderNodeNormalMap'); t.links.new(tex('normal'), n.inputs['Color']); t.links.new(n.outputs[0], b.inputs['Normal'])
    g = bpy.data.node_groups.get('glTF Material Output')
    if g is None:
        g = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree'); g.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
    q = t.nodes.new('ShaderNodeGroup'); q.node_tree = g; t.links.new(s.outputs[0], q.inputs[0])
    m.use_backface_culling = not two_sided
    return m


# ------------------------------------------------------------------------------------------------ out of here
def export(name, objects, quality=88, colours=False):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects: o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    for d in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
        for x in list(d):
            if x.users == 0: d.remove(x)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SOURCES, name + '.blend'), compress=True)
    path = os.path.join(MODELS, name + '.glb')
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_tangents=False, export_animations=False, export_image_format='JPEG', export_image_quality=quality, export_attributes=False,
                              export_vertex_color='ACTIVE' if colours else 'NONE', export_all_vertex_colors=colours)
    report(name)


def report(name):
    import json, struct
    path = os.path.join(MODELS, name + '.glb'); b = open(path, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n]); a = j['accessors']
    tris = sum(a[p['indices']]['count'] // 3 for x in j['meshes'] for p in x['primitives'])
    print('MADE', name, f'{len(b) / 1e6:.2f} MB', tris, 'triangles', [m['name'] for m in j['materials']], [x['name'] for x in j['nodes']], flush=True)


def look(name, views, lights, world=(.05, .055, .065), power=1., samples=96, ground=(.10, .085, .07), exposure=0., only=None, adapt=None):
    """Pictures of the exported file itself. views: name -> (at, from, lens, size); lights: (kind, place, aim, watts, colour, size)."""
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=os.path.join(MODELS, name + '.glb'))
    sc = engine(samples); sc.cycles.use_denoising = True; sc.cycles.denoiser = 'OPENIMAGEDENOISE'; sc.cycles.max_bounces = 5
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = exposure
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (*world, 1); w.node_tree.nodes['Background'].inputs[1].default_value = power
    for o in [o for o in bpy.data.objects if o.type == 'MESH' and o.data.color_attributes]:          # the tint at the corners darkens the picture, as in the game
        for m in o.data.materials:
            t = m.node_tree; b = t.nodes['Principled BSDF']; s = b.inputs['Base Color']
            if any(n.type in ('VERTEX_COLOR', 'ATTRIBUTE') for n in t.nodes): continue
            c = t.nodes.new('ShaderNodeVertexColor'); c.layer_name = o.data.color_attributes[0].name; x = t.nodes.new('ShaderNodeVectorMath'); x.operation = 'MULTIPLY'; t.links.new(s.links[0].from_socket, x.inputs[0]); t.links.new(c.outputs[0], x.inputs[1]); t.links.new(x.outputs[0], s)
    if adapt: adapt()
    for kind, at, aim, watts, colour, size in lights:
        l = bpy.data.lights.new('l', kind); l.energy = watts; l.color = colour
        if kind == 'AREA': l.size = size
        elif kind == 'SPOT': l.spot_size = math.radians(size); l.spot_blend = .4; l.shadow_soft_size = .08
        else: l.shadow_soft_size = size if kind == 'POINT' else 0
        o = bpy.data.objects.new('l', l); o.location = at; o.rotation_euler = (Vector(aim) - Vector(at)).to_track_quat('-Z', 'Y').to_euler(); bpy.context.collection.objects.link(o)
    if ground:
        me = bpy.data.meshes.new('g'); me.from_pydata([(-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)]); g = bpy.data.objects.new('g', me); bpy.context.collection.objects.link(g)
        m = bpy.data.materials.new('g'); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs[0].default_value = (*ground, 1); m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .9; me.materials.append(m)
    for key, (at, eye, lens, size) in views.items():
        if only and key not in only: continue
        c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); c.data.lens = lens; c.data.clip_start = .01; c.location = eye; c.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler(); bpy.context.collection.objects.link(c); sc.camera = c
        sc.render.resolution_x, sc.render.resolution_y = size; sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 90
        sc.render.filepath = os.path.join(PICTURES, f'{name}_{key}.jpg'); bpy.ops.render.render(write_still=True)
