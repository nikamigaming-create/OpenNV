"""Our own bosses: shapes, surfaces that wear where they are knocked, baking, bones, motions and export.
Metres, Z up, the front looks along -Y (the export turns that into +Z); the creature's left is +X."""
import bpy, bmesh, math, os, shutil, time, numpy as np
from mathutils import Matrix, Vector, Quaternion
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = HERE + '/out'
V = lambda *a: np.array(a, float)

# ---- shapes -------------------------------------------------------------------------------------------------------
def curve(points, n):
    """A smooth line through the points, n places on it."""
    p = np.array(points, float); q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]); out = []
    for t in np.linspace(0, len(p) - 1 - 1e-9, n):
        i = int(t); f = t - i; a, b, c, d = q[i:i + 4]; out.append(.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3))
    return np.array(out)

def rounded(points, r=.012, n=3, closed=False):
    """A profile whose corners are turned with a radius."""
    if r < 1e-6: return np.array(points, float)
    p = [np.array(q, float) for q in points]; out = []; N = len(p)
    for i, q in enumerate(p):
        if not closed and i in (0, N - 1): out.append(q); continue
        a, b = p[i - 1] - q, p[(i + 1) % N] - q; la, lb = np.linalg.norm(a), np.linalg.norm(b)
        if la < 1e-9 or lb < 1e-9: out.append(q); continue
        c = min(r, la * .45, lb * .45); s, e = q + a / la * c, q + b / lb * c
        for t in np.linspace(0, 1, n + 1): out.append((1 - t) ** 2 * s + 2 * t * (1 - t) * q + t * t * e)
    return np.array(out)

def lathe(profile, seg=32, r=.012, n=2, full=False):
    """Turned round Z. Profile: (radius, z) from one end to the other; ends on the axis are closed with one point."""
    big = max(q[0] for q in profile); seg = seg if full else min(seg, 32 if big > .2 else 24 if big > .12 else 16 if big > .055 else 12 if big > .025 else 8); n = min(n, 2 if big > .1 else 1); p = rounded(profile, r, n); v = []; f = []; rows = []
    for rad, z in p:
        if rad < 1e-6: rows.append([len(v)]); v.append((0, 0, z))
        else: rows.append(list(range(len(v), len(v) + seg))); v += [(rad * math.cos(2 * math.pi * k / seg), rad * math.sin(2 * math.pi * k / seg), z) for k in range(seg)]
    for a, b in zip(rows, rows[1:]):
        for k in range(seg):
            j = (k + 1) % seg
            if len(a) == 1 and len(b) == 1: continue
            if len(a) == 1: f.append((a[0], b[j], b[k]))
            elif len(b) == 1: f.append((a[k], a[j], b[0]))
            else: f.append((a[k], a[j], b[j], b[k]))
    return np.array(v), f

def tube(path, rad, seg=10, n=None, ribs=0, deep=.0, caps=True, lobes=0):
    """A pipe or hose; ribs is their number along it."""
    p = curve(path, n or max(len(path) * 6, ribs * 4 + 1)); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]
    u = np.cross(t[0], (0, 0, 1) if abs(t[0][2]) < .9 else (1, 0, 0)); u /= np.linalg.norm(u); v = []; f = []; s = np.linspace(0, 1, len(p)); R = np.full(len(p), rad) if np.isscalar(rad) else np.interp(s, np.linspace(0, 1, len(rad)), rad)
    if ribs: R = R * (1 - deep * (.5 + .5 * np.cos(s * ribs * 2 * math.pi)))
    for i, q in enumerate(p):
        u = u - t[i] * (u @ t[i]); u /= np.linalg.norm(u); w = np.cross(t[i], u); a = np.arange(seg) * 2 * math.pi / seg; v += list(q + (R[i] * (1 + (.13 * np.sin(lobes * a + s[i] * 7) + .05 * np.sin(s[i] * 41 + a) if lobes else 0 * a)))[:, None] * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * w))
    for i in range(len(p) - 1):
        for k in range(seg): j = (k + 1) % seg; f.append((i * seg + k, i * seg + j, (i + 1) * seg + j, (i + 1) * seg + k))
    if caps: f += [tuple(range(seg))[::-1], tuple(range(len(v) - seg, len(v)))]
    return np.array(v), f

def grid(P, closed=False):
    n, m = P.shape[:2]; f = []
    for i in range(n - 1):
        for k in range(m if closed else m - 1): j = (k + 1) % m; f.append((i * m + k, i * m + j, (i + 1) * m + j, (i + 1) * m + k))
    return P.reshape(-1, 3), f

def box(x, y, z, bevel=.015, seg=1, taper=None):
    """A block, bevelled. taper = (x, y) scale of its upper end."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for q in bm.verts:
        s = taper if taper and q.co.z > 0 else (1, 1); q.co = Vector((q.co.x * x * s[0], q.co.y * y * s[1], q.co.z * z))
    if bevel: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=seg, profile=.5, affect='EDGES', clamp_overlap=True)
    bm.verts.index_update(); v = np.array([q.co[:] for q in bm.verts]); f = [tuple(q.index for q in g.verts) for g in bm.faces]; bm.free(); return v, f

def ball(r, seg=24, rows=12, lo=0., hi=1.):
    a = np.linspace(lo, hi, rows + 1) * math.pi; return lathe([(r * math.sin(t) if 1e-6 < t < math.pi - 1e-6 else 0, -r * math.cos(t)) for t in a], seg, 0, 1)

def frame(at, to, front=(0, -1, 0)):
    """Local Z runs from at to to; local -Y looks as much as it can along front."""
    z = np.array(to, float) - at; z /= np.linalg.norm(z); y = -np.array(front, float); y -= z * (y @ z); y /= np.linalg.norm(y); m = np.eye(4); m[:3, 0] = np.cross(y, z); m[:3, 1] = y; m[:3, 2] = z; m[:3, 3] = at; return m
def move(x=0, y=0, z=0): m = np.eye(4); m[:3, 3] = x, y, z; return m
def turn(axis, deg): m = np.eye(4); m[:3, :3] = np.array(Matrix.Rotation(math.radians(deg), 3, axis)); return m
def put(m, v): return np.asarray(v) @ m[:3, :3].T + m[:3, 3]

class Loft:
    """A body of rounded sections. rows: (z, half width, half depth, middle y, squareness[, middle x])."""
    def __init__(s, rows): s.r = np.array([tuple(q) + (0,) * (6 - len(q)) for q in rows], float); s.k = curve(s.r, 200); s.z = np.maximum.accumulate(s.k[:, 0] * np.sign(s.r[-1, 0] - s.r[0, 0]))
    def __call__(s, z, deg, out=0.):
        """deg 0 is the front, 90 the creature's left."""
        z, deg = np.broadcast_arrays(np.asarray(z, float), np.asarray(deg, float)); q = z * np.sign(s.r[-1, 0] - s.r[0, 0]); a, b, c, e, x = [np.interp(q, s.z, s.k[:, i]) for i in range(1, 6)]
        t = np.radians(deg); S, C = np.sin(t), np.cos(t); d = (np.abs(S) ** e + np.abs(C) ** e) ** (-1 / e); return np.stack([x + (a + out) * d * S, c - (b + out) * d * C, z], -1)
    def skin(s, z0, z1, rows=16, cols=40, out=0.):
        T, A = np.meshgrid(np.linspace(z0, z1, rows), np.arange(cols) * 360 / cols, indexing='ij'); return s(T, A, out)

def outward(vf):
    """A closed shape with its faces looking out, whichever way round they were written; an open one as it is."""
    v, f = np.asarray(vf[0], float), [tuple(int(i) for i in g) for g in vf[1]]; e = {(a, b) for g in f for a, b in zip(g, g[1:] + g[:1])}
    if any((b, a) not in e for a, b in e): return v, f
    c = v.mean(0); full = sum(np.dot(v[g[0]] - c, np.cross(v[g[i]] - c, v[g[i + 1]] - c)) for g in f for i in range(1, len(g) - 1)); return v, f if full >= 0 else [g[::-1] for g in f]

# ---- the creature being put together --------------------------------------------------------------------------------
class Body:
    def __init__(s, name): s.name = name; s.parts = []
    def add(s, vf, mat, bone, atlas='upper', at=None, solid=0., bevel=0., sub=0, dense=1., flush=False):
        """flush: it lies on something, so its back is left out. bone: a name, or a function of points giving {bone: weights}."""
        v, f = vf; v = np.asarray(v, float)
        if at is not None:
            v = put(at, v)
            if np.linalg.det(at[:3, :3]) < 0: f = [g[::-1] for g in f]
        if solid or bevel or sub:
            me = bpy.data.meshes.new('t'); me.from_pydata(v.tolist(), [], [list(g) for g in f]); o = bpy.data.objects.new('t', me); bpy.context.collection.objects.link(o)
            if sub: q = o.modifiers.new('u', 'SUBSURF'); q.levels = q.render_levels = sub
            if solid: q = o.modifiers.new('s', 'SOLIDIFY'); q.thickness = abs(solid); q.offset = -1 if solid > 0 else 1; q.use_even_offset = False; q.use_rim_only = flush
            if bevel: q = o.modifiers.new('b', 'BEVEL'); q.width = bevel; q.segments = 1; q.limit_method = 'ANGLE'; q.angle_limit = math.radians(38)
            e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); v = np.array([q.co[:] for q in e.vertices]); f = [tuple(p.vertices) for p in e.polygons]; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
        s.parts.append(dict(v=v, f=f, mat=mat, bone=bone, atlas=atlas, dense=dense)); return s.parts[-1]
    def plate(s, P, mat, bone, atlas='upper', thick=.03, bevel=.007, at=None, trim=None, trimmat='iron', bolts=None, step=.11, boltr=.013, inset=.05, dense=1., flush=False, away=None):
        """A sheet given as a grid of places, outside out: away from its own middle, or from the place given, which a nearly flat one needs. trim: radius of a rod along its edge. bolts: which edges carry rivets (t, b, l, r)."""
        P = np.asarray(P, float); N = np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)); N /= np.maximum(np.linalg.norm(N, axis=2), 1e-9)[..., None]; mid = P.reshape(-1, 3).mean(0) if away is None else np.asarray(away, float)
        if ((P - mid) * N).sum() < 0: N = -N; flip = True
        else: flip = False
        v, f = grid(P); A = v[list(f[0])]; n0 = np.cross(A[1] - A[0], A[2] - A[0])
        if n0 @ N.reshape(-1, 3)[f[0][0]] < 0: f = [g[::-1] for g in f]
        s.add((v, f), mat, bone, atlas, at, solid=thick, bevel=bevel, dense=dense, flush=flush)
        if trim:
            loop = np.vstack([P[0], P[1:, -1], P[-1, -2::-1], P[-2:0:-1, 0]]); s.add(ring(loop, trim), trimmat, bone, atlas, at)
        if bolts:
            for side in bolts:
                L, M = {'t': (P[-1], N[-1]), 'b': (P[0], N[0]), 'l': (P[:, 0], N[:, 0]), 'r': (P[:, -1], N[:, -1])}[side]; I = {'t': P[-2], 'b': P[1], 'l': P[:, 1], 'r': P[:, -2]}[side]; d = I - L; d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]; L = L + d * inset
                c = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))]; n = max(int(round((c[-1] - 2 * inset) / step)), 1)
                for q in np.linspace(inset, c[-1] - inset, n + 1): s.bolt([np.interp(q, c, L[:, i]) for i in range(3)], [np.interp(q, c, M[:, i]) for i in range(3)], bone, atlas, boltr, at)
    def bolt(s, p, n, bone, atlas='upper', r=.013, at=None, mat='rivet', hexed=False):
        n = np.array(n, float); m = frame(np.array(p, float), np.array(p, float) + n, (0, -1, 0) if abs(n[1]) < .9 * np.linalg.norm(n) else (0, 0, 1)); m = m if at is None else at @ m
        s.add(lathe([(r * 1.12, -.004), (r * 1.12, r * .75), (0, r * .75)], 6, r * .2, 1) if hexed else lathe([(r, -.003), (r * .80, r * .52), (0, r * .74)], 7, 0, 1), mat, bone, atlas, m)
    def mirrored(s, first, swap=lambda b: b):
        """Everything added since first, once more on the other side."""
        for q in list(s.parts[first:]):
            b = q['bone']; other = swap(b) if isinstance(b, str) else (lambda g: lambda v: {swap(k): w for k, w in g(v * [-1, 1, 1]).items()})(b)
            s.parts.append(dict(q, v=q['v'] * [-1, 1, 1], f=[g[::-1] for g in q['f']], bone=other))
    def triangles(s): return sum(len(g) - 2 for q in s.parts for g in q['f'])

def ring(loop, r, seg=8):
    """A rod along a closed line."""
    p = np.array(loop, float); t = np.roll(p, -1, 0) - np.roll(p, 1, 0); t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]; u = np.cross(t[0], (.31, .52, .79)); v = []; f = []; n = len(p)
    for i in range(n): u = u - t[i] * (u @ t[i]); u /= np.linalg.norm(u); w = np.cross(t[i], u); a = np.arange(seg) * 2 * math.pi / seg; v += list(p[i] + r * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * w))
    q0 = np.array(v[:seg]); last = np.array(v[-seg:]); shift = min(range(seg), key=lambda k: np.linalg.norm(np.roll(q0, -k, 0) - last, axis=1).sum())
    for i in range(n):
        for k in range(seg):
            j = (k + 1) % seg; o = shift if i == n - 1 else 0; e = ((i + 1) % n) * seg; f.append((i * seg + k, i * seg + j, e + (j + o) % seg, e + (k + o) % seg))
    return np.array(v), f

# ---- surfaces -------------------------------------------------------------------------------------------------------
def rgb(h): return tuple(((c / 12.92) if c <= .04045 else ((c + .055) / 1.055) ** 2.4) for c in (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))) + (1,)
class Net:
    """A few words for joining shader nodes."""
    def __init__(s, m): s.t = m.node_tree; s.t.nodes.clear()
    def n(s, kind, **k):
        q = s.t.nodes.new('ShaderNode' + kind)
        for a, b in k.items(): setattr(q, a, b)
        return q
    def link(s, a, b):
        if hasattr(a, 'links'): s.t.links.new(a, b)
        else: b.default_value = a
    def math(s, op, a, b=0., c=None, clamp=False):
        q = s.n('Math', operation=op, use_clamp=clamp); s.link(a, q.inputs[0]); s.link(b, q.inputs[1])
        if c is not None: s.link(c, q.inputs[2])
        return q.outputs[0]
    def ramp(s, x, lo, hi, a=0., b=1.):
        q = s.n('MapRange', interpolation_type='SMOOTHSTEP'); [s.link(v, q.inputs[i]) for i, v in enumerate((x, lo, hi, a, b))]; return q.outputs[0]
    def mix(s, a, b, f):
        q = s.n('Mix', data_type='RGBA'); s.link(f, q.inputs[0]); s.link(a, q.inputs[6]); s.link(b, q.inputs[7]); return q.outputs[2]
    def noise(s, at, scale, detail=4., rough=.55, stretch=None):
        if stretch: m = s.n('Mapping'); s.link(at, m.inputs[0]); m.inputs['Scale'].default_value = stretch; at = m.outputs[0]
        q = s.n('TexNoise'); s.link(at, q.inputs['Vector']); q.inputs['Scale'].default_value = scale; q.inputs['Detail'].default_value = detail; q.inputs['Roughness'].default_value = rough; return q.outputs[0]

# paint: colour over primer over metal. metal: bare, worn bright on the edges. soft: rubber, no chips.
LOOKS = {
    'green':  dict(kind='paint', tone='43544a', alt='2f3c36', under='5e3423'),
    'bone':   dict(kind='paint', tone='a69672', alt='7f704f', under='5e3423'),
    'iron':   dict(kind='metal', tone='38352f', alt='26241f', bright='8d8679', rough=.60, rust=.55),
    'steel':  dict(kind='metal', tone='77736a', alt='55514a', bright='b9b2a4', rough=.36, rust=.25),
    'copper': dict(kind='metal', tone='8a5230', alt='5c3520', bright='d39a68', rough=.38, rust=0., green=.6),
    'rivet':  dict(kind='metal', tone='45413a', alt='332f2a', bright='6f695e', rough=.55, rust=.5),
    'glaze':  dict(kind='glaze', tone='d9cfba', alt='c3b699', under='8a5f22'),
    'lacquer': dict(kind='paint', tone='4a1d18', alt='2f1310', under='2b1a10'),
    'leather': dict(kind='soft', tone='4c3422', alt='2e1f15', rough=.72),
    'root':   dict(kind='soft', tone='3d332a', alt='241d18', rough=.86),
    'brass':  dict(kind='metal', tone='7d5f2c', alt='4e3b1d', bright='c9a65c', rough=.36, rust=0., green=.55),
    'rubber': dict(kind='soft', tone='2b2824', alt='1c1a18', rough=.80),
}
def surface(name, q, mud=.55, soot=None):
    """Wear follows the shape: edges are found by looking inwards, hollows by looking outwards."""
    m = bpy.data.materials.new(name); m.use_nodes = True; w = Net(m); at = w.n('NewGeometry').outputs['Position']; sep = w.n('SeparateXYZ'); w.link(at, sep.inputs[0]); z = sep.outputs[2]
    big, mid, fine = w.noise(at, 2.6, 5), w.noise(at, 15, 6, .62), w.noise(at, 85, 3); drip = w.noise(at, 1., 4, .6, (24, 24, 1.5))
    inner = w.n('AmbientOcclusion', samples=8, inside=True, only_local=True); inner.inputs['Distance'].default_value = .014; outer = w.n('AmbientOcclusion', samples=8); outer.inputs['Distance'].default_value = .22
    edge = w.math('SUBTRACT', 1., inner.outputs['AO']); hollow = w.math('SUBTRACT', 1., outer.outputs['AO'])
    grime = w.ramp(w.math('ADD', hollow, w.math('MULTIPLY', w.math('SUBTRACT', mid, .5), .9)), .22, .80); grime = w.math('MULTIPLY', grime, q.get('grime', 1.)); run = w.math('MULTIPLY', w.ramp(drip, .55, .74), w.ramp(big, .40, .62)); floor = w.ramp(w.math('ADD', z, w.math('MULTIPLY', mid, .5)), .22, .78, mud, 0.)
    tone = w.mix(rgb(q['tone']), rgb(q['alt']), w.ramp(big, .36, .66)); kind = q['kind']
    if kind == 'paint':
        worn = w.math('ADD', w.math('MULTIPLY', edge, 1.15), w.math('ADD', w.math('MULTIPLY', mid, .85), w.math('MULTIPLY', w.math('SUBTRACT', big, .5), .75))); chip = w.ramp(worn, .600, .625); core = w.ramp(worn, .640, .665)
        faded = w.mix(tone, rgb('d8ceb2'), w.math('MULTIPLY', w.ramp(edge, .15, .7), .22)); col = w.mix(faded, rgb(q['under']), chip); col = w.mix(col, w.mix(rgb('58534a'), rgb('9c9486'), w.ramp(edge, .3, .8)), core)
        rust = w.math('MULTIPLY', w.ramp(worn, .51, .61), w.math('SUBTRACT', 1., core)); col = w.mix(col, rgb('6a3c20'), w.math('MULTIPLY', rust, .35)); metal = w.math('MULTIPLY', core, .9); rough = w.math('ADD', .44, w.math('MULTIPLY', w.math('SUBTRACT', fine, .5), .25)); high = w.math('ADD', w.math('MULTIPLY', chip, -.0012), w.math('MULTIPLY', mid, .0012)); run = w.math('MULTIPLY', run, .80)
    elif kind == 'metal':
        worn = w.ramp(w.math('ADD', w.math('MULTIPLY', edge, .75), w.math('MULTIPLY', mid, .6)), .48, .86); col = w.mix(tone, rgb(q['bright']), worn); spots = w.math('MULTIPLY', w.ramp(w.math('ADD', mid, w.math('MULTIPLY', hollow, .3)), .54, .72), q['rust']); col = w.mix(col, rgb('6b3d20'), spots)
        if q.get('green'): spots = w.math('MULTIPLY', w.ramp(w.math('ADD', big, w.math('MULTIPLY', hollow, .4)), .52, .74), q['green']); col = w.mix(col, rgb('5f8a78'), spots)
        metal = w.math('SUBTRACT', .92, w.math('MULTIPLY', spots, .8)); rough = w.math('ADD', w.math('SUBTRACT', q['rough'], w.math('MULTIPLY', worn, .14)), w.math('MULTIPLY', spots, .3)); high = w.math('ADD', w.math('MULTIPLY', mid, .0024), w.math('MULTIPLY', fine, .0005)); run = w.math('MULTIPLY', run, .3)
    elif kind == 'cloth':
        # coarse weave, bleached on the ridges, darned and stained
        wv = [w.n('TexWave', wave_type='BANDS', bands_direction=d) for d in 'XZ']
        for q2 in wv: w.link(at, q2.inputs['Vector']); q2.inputs['Scale'].default_value = q.get('weave', 46); q2.inputs['Distortion'].default_value = 1.4; q2.inputs['Detail Scale'].default_value = 2.
        weave = w.math('ADD', .5, w.math('MULTIPLY', w.math('SUBTRACT', w.math('MULTIPLY', w.math('ADD', wv[0].outputs[1], wv[1].outputs[1]), .5), .5), w.ramp(w.math('ADD', w.math('MULTIPLY', big, .5), w.math('MULTIPLY', mid, .5)), .38, .62))); pale = w.math('MULTIPLY', w.ramp(w.math('SUBTRACT', w.math('ADD', mid, w.math('MULTIPLY', edge, .3)), w.math('MULTIPLY', hollow, .5)), .44, .74), .26)
        col = w.mix(w.mix(tone, rgb(q['pale']), pale), rgb('241f1a'), w.math('MULTIPLY', w.math('SUBTRACT', 1., weave), q.get('contrast', .07))); metal = 0.; rough = w.math('ADD', .86, w.math('MULTIPLY', fine, .08)); high = w.math('ADD', w.math('MULTIPLY', weave, q.get('relief', .0006)), w.math('ADD', w.math('MULTIPLY', mid, .0035), w.math('MULTIPLY', fine, .0010))); run = w.math('MULTIPLY', run, .5)
    elif kind == 'scale':
        # round scales with dark seams, and bands across the body
        v = w.n('TexVoronoi', feature='DISTANCE_TO_EDGE'); c2 = w.n('TexVoronoi')
        for k in (v, c2): w.link(at, k.inputs['Vector']); k.inputs['Scale'].default_value = q['size']
        if q.get('fine'):                                                                                    # smaller towards this place, without a border: the space itself is drawn together there
            off = w.n('VectorMath', operation='SUBTRACT'); w.link(at, off.inputs[0]); off.inputs[1].default_value = q['fine']; far = w.n('VectorMath', operation='LENGTH'); w.link(off.outputs[0], far.inputs[0]); size = w.math('MULTIPLY', w.math('POWER', w.math('MINIMUM', w.math('MAXIMUM', far.outputs[1], .04), .5), -.32), q['size'] * .5 ** .32)
            for k in (v, c2): w.link(off.outputs[0], k.inputs['Vector']); w.link(size, k.inputs['Scale'])
        one = w.n('SeparateColor'); w.link(c2.outputs[1], one.inputs[0]); dome = w.ramp(v.outputs[0], .0, .22)
        bands = w.n('TexWave', wave_type='BANDS', bands_direction='Y'); w.link(at, bands.inputs['Vector']); bands.inputs['Scale'].default_value = 2.6; bands.inputs['Distortion'].default_value = 3.; band = w.ramp(bands.outputs[1], .52, .74)
        col = w.mix(w.mix(tone, rgb(q['alt']), w.math('MULTIPLY', one.outputs[0], .55)), rgb(q['band']), w.math('MULTIPLY', band, .85)); col = w.mix(rgb('14130f'), col, w.math('ADD', .35, w.math('MULTIPLY', dome, .65))); metal = 0.; rough = w.math('SUBTRACT', .66, w.math('MULTIPLY', dome, .20)); high = w.math('ADD', w.math('MULTIPLY', dome, .0022), w.math('MULTIPLY', mid, .0025)); run = w.math('MULTIPLY', run, .15)
    elif kind == 'glaze':
        # fired clay: a net of fine cracks, some of them mended with gold, and the clay showing where the glaze is off
        def net(scale, wide): bend = w.n('VectorMath', operation='ADD'); w.link(at, bend.inputs[0]); q2 = w.n('TexNoise'); q2.inputs['Scale'].default_value = 9; w.link(at, q2.inputs['Vector']); sc = w.n('VectorMath', operation='SCALE'); w.link(q2.outputs[1], sc.inputs[0]); sc.inputs['Scale'].default_value = .05; w.link(sc.outputs[0], bend.inputs[1]); v = w.n('TexVoronoi', feature='DISTANCE_TO_EDGE'); w.link(bend.outputs[0], v.inputs['Vector']); v.inputs['Scale'].default_value = scale; return w.ramp(v.outputs[0], 0., wide, 1., 0.)
        craze = w.math('MULTIPLY', net(46, .035), w.ramp(mid, .42, .62)); split = w.math('MULTIPLY', net(5.5, .012), w.ramp(big, .44, .56)); bare = w.ramp(w.math('ADD', w.math('MULTIPLY', edge, .9), w.math('MULTIPLY', mid, .8)), .66, .70)
        col = w.mix(tone, rgb('6b5a42'), w.math('MULTIPLY', craze, .75)); col = w.mix(col, rgb('8d6a4a'), bare); col = w.mix(col, rgb('b98a35'), split); metal = w.math('MULTIPLY', split, .9); rough = w.math('ADD', .20, w.math('ADD', w.math('MULTIPLY', bare, .55), w.math('MULTIPLY', fine, .10))); high = w.math('ADD', w.math('MULTIPLY', craze, -.0003), w.math('ADD', w.math('MULTIPLY', split, .0006), w.math('MULTIPLY', bare, -.0010))); run = w.math('MULTIPLY', run, .45)
    else:
        col = w.mix(tone, rgb('6d6353'), w.math('MULTIPLY', w.ramp(w.math('ADD', edge, w.math('MULTIPLY', mid, .5)), .4, .9), .45)); metal = 0.; rough = w.math('ADD', q['rough'], w.math('MULTIPLY', w.math('SUBTRACT', fine, .5), .2)); high = w.math('ADD', w.math('MULTIPLY', mid, .002), w.math('MULTIPLY', fine, .0008)); run = w.math('MULTIPLY', run, .2)
    dirt = w.math('MAXIMUM', w.math('MAXIMUM', w.math('MULTIPLY', grime, .80), run), floor); col = w.mix(col, w.mix(rgb('1f1a14'), rgb('6f5c43'), w.math('MAXIMUM', floor, w.math('MULTIPLY', w.ramp(mid, .5, .7), .25))), dirt)
    if soot: black = w.ramp(w.math('ADD', z, w.math('MULTIPLY', w.math('SUBTRACT', mid, .5), .7)), *soot, 0., .85); col = w.mix(col, rgb('12100e'), black); dirt = w.math('MAXIMUM', dirt, black)
    metal = w.math('MULTIPLY', metal, w.math('SUBTRACT', 1., w.math('MULTIPLY', dirt, .85))); rough = w.math('ADD', rough, w.math('MULTIPLY', dirt, .34), clamp=True)
    soft = w.n('Bevel', samples=6); soft.inputs[0].default_value = .006; bump = w.n('Bump'); bump.inputs['Strength'].default_value = 1; bump.inputs['Distance'].default_value = 1; w.link(high, bump.inputs['Height']); w.link(soft.outputs[0], bump.inputs['Normal'])
    b = w.n('BsdfPrincipled'); w.link(col, b.inputs['Base Color']); w.link(metal, b.inputs['Metallic']); w.link(rough, b.inputs['Roughness']); w.link(bump.outputs[0], b.inputs['Normal']); o = w.n('OutputMaterial', name='OUT'); w.link(b.outputs[0], o.inputs[0])
    ao = w.n('AmbientOcclusion', samples=8); ao.inputs['Distance'].default_value = .6; orm = w.n('CombineColor'); w.link(w.math('ADD', w.math('MULTIPLY', ao.outputs['AO'], .8), .2), orm.inputs[0]); w.link(rough, orm.inputs[1]); w.link(metal, orm.inputs[2])
    for key, source in (('base', col), ('orm', orm.outputs[0])): e = w.n('Emission', name=key); w.link(source, e.inputs[0])
    b.name = 'normal'; w.n('TexImage', name='PICTURE'); return m

def glow(name, tone, strength, dark=None, scale=9.):
    """Embers and lit glass; plain factors, no pictures, so that the game can turn them up."""
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = rgb(dark or tone); b.inputs['Roughness'].default_value = .18; b.inputs['Emission Color'].default_value = rgb(tone); b.inputs['Emission Strength'].default_value = strength; return m

# ---- from parts to objects --------------------------------------------------------------------------------------------
def rig(name, joints):
    """joints: {bone: (parent, place)}. All bones stand upright, so that a turn means the same for each."""
    a = bpy.data.armatures.new(name + '_bones'); o = bpy.data.objects.new(name + '_bones', a); bpy.context.collection.objects.link(o); bpy.context.view_layer.objects.active = o; bpy.ops.object.mode_set(mode='EDIT')
    for b, (parent, at) in joints.items(): e = a.edit_bones.new(b); e.head = at; e.tail = Vector(at) + Vector((0, 0, .15)); e.roll = 0; e.parent = a.edit_bones[parent] if parent else None
    bpy.ops.object.mode_set(mode='OBJECT'); return o

def build(body, mats, arm):
    made = {}
    for atlas in dict.fromkeys(q['atlas'] for q in body.parts):
        parts = [q for q in body.parts if q['atlas'] == atlas]; v = np.vstack([q['v'] for q in parts]); f = []; ids = []; dens = []; n = 0; names = list(dict.fromkeys(q['mat'] for q in parts))
        for q in parts: f += [tuple(i + n for i in g) for g in q['f']]; ids += [names.index(q['mat'])] * len(q['f']); dens += list(np.broadcast_to(q['dense'], len(q['f'])).astype(float)); n += len(q['v'])
        me = bpy.data.meshes.new(f'{body.name}_{atlas}'); me.from_pydata(v.tolist(), [], f); assert len(me.polygons) == len(f); me.polygons.foreach_set('material_index', ids); me.polygons.foreach_set('use_smooth', [True] * len(f)); [me.materials.append(mats[k]) for k in names]
        me.attributes.new('dense', 'FLOAT', 'FACE').data.foreach_set('value', dens); o = bpy.data.objects.new(me.name, me); bpy.context.collection.objects.link(o); n = 0; w = {}
        for q in parts:
            k = len(q['v']); g = q['bone']; g = {g: np.ones(k)} if isinstance(g, str) else g(q['v'])
            for b, x in g.items(): w.setdefault(b, []).append((n, np.broadcast_to(x, k)))
            n += k
        for key_ in sorted({k for q in parts for k in q.get('attrs', {})}): me.attributes.new(key_, 'FLOAT', 'POINT').data.foreach_set('value', np.concatenate([np.broadcast_to(q.get('attrs', {}).get(key_, 0.), len(q['v'])) for q in parts]).astype(np.float32))
        for b, rows in w.items():
            vg = o.vertex_groups.new(name=b)
            for start, x in rows:
                if np.ptp(x) == 0:
                    if x[0] > 0: vg.add(list(range(start, start + len(x))), float(x[0]), 'REPLACE')
                else: [vg.add([start + i], float(y), 'REPLACE') for i, y in enumerate(x) if y > .001]
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.to_mesh(me); bm.free(); me.set_sharp_from_angle(angle=math.radians(46)); o.parent = arm; o.modifiers.new('bones', 'ARMATURE').object = arm; made[atlas] = o
    return made

def unwrap(o, margin=.0016):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; o.data.uv_layers.new(name='UV'); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(58), island_margin=0, area_weight=.3, correct_aspect=True, scale_to_bounds=False); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode='OBJECT')
    me = o.data; d = np.empty(len(me.polygons)); me.attributes['dense'].data.foreach_get('value', d); per = np.repeat(d, [p.loop_total for p in me.polygons]); uv = np.empty(len(me.loops) * 2); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2) * per[:, None]; me.uv_layers[0].data.foreach_set('uv', uv.ravel())
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=margin, shape_method='CONCAVE'); bpy.ops.object.mode_set(mode='OBJECT'); me.attributes.remove(me.attributes['dense'])
    uv = np.empty(len(me.loops) * 2); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2); area = 0.; world = 0.
    for p in me.polygons: q = uv[p.loop_start:p.loop_start + p.loop_total]; area += abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - q[:, 1] * np.roll(q[:, 0], -1))) / 2; world += p.area
    print(o.name, 'picture used %.0f%%' % (area * 100), 'mm per texel at 2048: %.1f' % (1000 * math.sqrt(world / area) / 2048))

def cycles(samples):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = samples; sc.render.threads_mode = 'FIXED'; sc.render.threads = 4; return sc

def bake(objects, size=2048, samples=6):
    """Draws what the surfaces look like onto one set of pictures for each object, then gives it a plain surface using them."""
    sc = cycles(samples); sc.render.bake.margin = 6; sc.cycles.use_denoising = False; done = {}
    for o in objects:
        unwrap(o); images = {}
        for key in ('base', 'orm', 'normal'):
            i = images[key] = bpy.data.images.new(f'{o.name}_{key}', size, size, alpha=False); i.colorspace_settings.name = 'sRGB' if key == 'base' else 'Non-Color'
            for m in o.data.materials: t = m.node_tree; t.nodes['PICTURE'].image = i; t.nodes.active = t.nodes['PICTURE']; t.links.new(t.nodes[key].outputs[0], t.nodes['OUT'].inputs[0])
            bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.bake(type='NORMAL' if key == 'normal' else 'EMIT', use_clear=True)
            for m in o.data.materials: t = m.node_tree; t.links.new(t.nodes['normal'].outputs[0], t.nodes['OUT'].inputs[0])
            path = f'{OUT}/{i.name}.webp'; sc.render.image_settings.file_format = 'WEBP'; sc.render.image_settings.quality = 92; i.filepath_raw = path; i.file_format = 'WEBP'; i.save(quality=92); i.source = 'FILE'; i.filepath = path; i.reload(); i.pack(); os.remove(path)
        done[o] = images; print('baked', o.name, flush=True)
    for o, images in done.items():
        m = bpy.data.materials.new(o.name); m.use_nodes = True; t = m.node_tree; b = t.nodes['Principled BSDF']; pic = {}
        for key, i in images.items(): pic[key] = t.nodes.new('ShaderNodeTexImage'); pic[key].image = i
        t.links.new(pic['base'].outputs[0], b.inputs['Base Color']); q = t.nodes.new('ShaderNodeSeparateColor'); t.links.new(pic['orm'].outputs[0], q.inputs[0]); t.links.new(q.outputs[1], b.inputs['Roughness']); t.links.new(q.outputs[2], b.inputs['Metallic']); n = t.nodes.new('ShaderNodeNormalMap'); t.links.new(pic['normal'].outputs[0], n.inputs['Color']); t.links.new(n.outputs[0], b.inputs['Normal'])
        g = bpy.data.node_groups.get('glTF Material Output') or bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
        if not g.interface.items_tree: g.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
        k = t.nodes.new('ShaderNodeGroup'); k.node_tree = g; t.links.new(q.outputs[0], k.inputs[0]); o.data.materials.clear(); o.data.materials.append(m); o.data.polygons.foreach_set('material_index', [0] * len(o.data.polygons))

# ---- motions ----------------------------------------------------------------------------------------------------------
class Mover:
    """Poses given as turns about the world's axes, each on top of its parent's; feet can be told where to stand."""
    def __init__(s, arm, joints): s.arm, s.j = arm, joints; s.rest = {b: Vector(p) for b, (_, p) in joints.items()}; s.M = arm.data.bones[0].matrix_local.to_3x3().to_quaternion()
    def euler(s, x=0, y=0, z=0): return Quaternion((0, 0, 1), math.radians(z)) @ Quaternion((0, 1, 0), math.radians(y)) @ Quaternion((1, 0, 0), math.radians(x))
    def solve(s, turns, shift, feet):
        L = {b: s.euler(*turns.get(b, (0, 0, 0))) for b in s.j}; W = {}; P = {}
        def forward():
            for b, (parent, _) in s.j.items():
                if parent: W[b] = W[parent] @ L[b]; P[b] = P[parent] + W[parent] @ (s.rest[b] - s.rest[parent] + Vector(shift.get(b, (0, 0, 0))))
                else: W[b] = L[b]; P[b] = s.rest[b] + Vector(shift.get(b, (0, 0, 0)))
        forward()
        for side, (step, tilt) in (feet or {}).items():
            a, k, f = 'thigh_' + side, 'shin_' + side, 'foot_' + side; goal = s.rest[f] + Vector(step); H = P[a]; v1, v2 = s.rest[k] - s.rest[a], s.rest[f] - s.rest[k]; d = goal - H; far = min(d.length, (v1.length + v2.length) * .9995); d0 = s.rest[f] - s.rest[a]
            def bend(x): return (v1 + Quaternion((1, 0, 0), x) @ v2).length
            lo, hi = -.4, 2.4   # the shin folds back about X
            for _ in range(40):
                m = (lo + hi) / 2
                if bend(m) > far: lo = m
                else: hi = m
            x = Quaternion((1, 0, 0), (lo + hi) / 2); reach = v1 + x @ v2; W[a] = reach.rotation_difference(d); L[a] = W[s.j[a][0]].inverted() @ W[a]; L[k] = x; L[f] = (W[a] @ x).inverted() @ s.euler(*tilt)
        forward(); return L, P
    def clip(s, name, frames, pose, fps=30):
        """pose(t) with t from 0 to 1 gives turns, shifts and feet."""
        act = bpy.data.actions.new(name); s.arm.animation_data_create(); s.arm.animation_data.action = act; last = {}
        for i in range(frames + 1):
            L, P = s.solve(*pose(i / frames))
            for b in s.j:
                p = s.arm.pose.bones[b]; p.rotation_mode = 'QUATERNION'; q = s.M.inverted() @ L[b] @ s.M
                if b in last and last[b].dot(q) < 0: q.negate()
                last[b] = q; p.rotation_quaternion = q; p.keyframe_insert('rotation_quaternion', frame=i)
        for i in range(frames + 1):
            shift = pose(i / frames)[1]
            for b in s.moving: p = s.arm.pose.bones[b]; p.location = s.M.inverted() @ Vector(shift.get(b, (0, 0, 0))); p.keyframe_insert('location', frame=i)
        act.use_fake_user = True; t = s.arm.animation_data.nla_tracks.new(); t.name = name; q = t.strips.new(name, 0, act); s.arm.animation_data.action = None; t.mute = True; s.clear()
    def grounded(s, pose, lowest, start=0., n=40):
        """The same motion, carried by the ground: from start on, the lowest place of the body rests on it."""
        T = np.linspace(0, 1, n + 1); up = []
        for t in T: s.show(*pose(t)); low = lowest(); up.append(-low if t >= start else max(-low, 0))
        s.clear(); up = np.array(up)
        def carried(t): a, shift, feet = pose(t); x = shift.get('hips', (0, 0, 0)); return a, {**shift, 'hips': (x[0], x[1], x[2] + float(np.interp(t, T, up)))}, feet
        return carried
    moving = ('hips',)
    def clear(s):
        for p in s.arm.pose.bones: p.rotation_quaternion = (1, 0, 0, 0); p.location = (0, 0, 0)
    def show(s, turns, shift, feet):
        L, _ = s.solve(turns, shift, feet)
        for b in s.j: p = s.arm.pose.bones[b]; p.rotation_mode = 'QUATERNION'; p.rotation_quaternion = s.M.inverted() @ L[b] @ s.M; p.location = s.M.inverted() @ Vector(shift.get(b, (0, 0, 0)))
        bpy.context.view_layer.update()

def key(t, *rows):
    """Smooth passage through (time, value) rows; values may be tuples."""
    T = [r[0] for r in rows]; X = np.array([np.atleast_1d(r[1]) for r in rows], float); t = min(max(t, T[0]), T[-1]); i = min(max(int(np.searchsorted(T, t, 'right')) - 1, 0), len(T) - 2); f = (t - T[i]) / (T[i + 1] - T[i]); f = f * f * (3 - 2 * f); r = X[i] * (1 - f) + X[i + 1] * f; return tuple(r) if len(r) > 1 else float(r[0])

# ---- pictures and files -------------------------------------------------------------------------------------------------
def daylight():
    sc = bpy.context.scene; sc.view_settings.view_transform = 'AgX'; w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.50, .47, .43, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .85
    for rot, power, col, angle in (((50, 0, 35), 3.8, (1, .92, .80), .03), ((65, 0, -120), .8, (.7, .8, 1), .5)): l = bpy.data.lights.new('sun', 'SUN'); l.energy = power; l.color = col; l.angle = angle; o = bpy.data.objects.new('sun', l); o.rotation_euler = [math.radians(a) for a in rot]; bpy.context.collection.objects.link(o)
    me = bpy.data.meshes.new('floor'); me.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)]); o = bpy.data.objects.new('floor', me); bpy.context.collection.objects.link(o); m = bpy.data.materials.new('floor'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs[0].default_value = (.20, .15, .11, 1); b.inputs['Roughness'].default_value = .95; me.materials.append(m)

def shoot(name, at, deg, far, high, size=(700, 800), lens=50, samples=24):
    """deg 0 looks at the front, 90 at the creature's left."""
    sc = cycles(samples); sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = size; c = bpy.data.cameras.new('c'); c.lens = lens; o = bpy.data.objects.new('c', c); bpy.context.collection.objects.link(o); t = math.radians(deg); eye = Vector((at[0] + far * math.sin(t), at[1] - far * math.cos(t), high)); o.location = eye; o.rotation_euler = (Vector(at) - eye).to_track_quat('-Z', 'Y').to_euler(); sc.camera = o; sc.render.filepath = f'{OUT}/{name}.jpg'; sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 88; bpy.ops.render.render(write_still=True)

def save(arm, objects, name, folder='creatures', moves=True):
    """The model for the game and the file to go on working in."""
    for o in list(bpy.data.objects):
        if o is not arm and o not in objects: bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action='SELECT'); bpy.context.view_layer.objects.active = arm; glb = f'{OUT}/{name}.glb'; final = f'{ROOT}/runtime/assets/classic/{folder}/{name}.glb'
    bpy.data.orphans_purge(do_recursive=True); bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_as_mainfile(filepath=f'{ROOT}/art/classic/{folder}/{name}.blend', compress=True)
    for t in arm.animation_data.nla_tracks if moves else (): t.mute = False
    bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', use_selection=True, export_yup=True, export_tangents=True, export_animations=moves, export_animation_mode='NLA_TRACKS', export_force_sampling=True, export_frame_step=1, export_image_format='WEBP', export_image_quality=90, export_skins=True, export_influence_nb=4, export_apply=False)
    for t in arm.animation_data.nla_tracks if moves else (): t.mute = True
    for wait in range(60):                                      # somebody may be reading the old one
        try: shutil.copyfile(glb, final); os.remove(glb); break
        except OSError: time.sleep(2)      # also "invalid argument": the file is mapped by a running game
    else: print('NOT PUT IN PLACE, left at', glb)
    print(name, os.path.getsize(final) // 1024, 'KB')
