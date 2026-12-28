"""Shapes for the hall, on top of the kit's own: things swept along a line, panels with flanges, letters, pipes, bolts."""
import bpy, bmesh, math, numpy as np
from boss_kit import curve, rounded, lathe, tube, grid, box, ball, ring, frame, move, turn, put
FONTS = 'C:/Windows/Fonts/'
MID = np.array((0., 0., 2.6))

class Room:
    """All parts. g: the picture they share; dense: how fine they are drawn there; way: 'out' for closed bodies, 'room' for sheets."""
    def __init__(s): s.parts = []; s.at = np.eye(4)
    def __call__(s, vf, mat, at=None, g='shell', dense=1., way='out', bevel=0.):
        v, f = vf; v = np.asarray(v, float); f = [tuple(map(int, q)) for q in f]; at = s.at if at is None else s.at @ at
        if way == 'out' or bevel:
            bm = bmesh.new(); q = [bm.verts.new(p) for p in v]
            for k in f:
                try: bm.faces.new([q[i] for i in k])
                except ValueError: pass
            if way == 'out': bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            if bevel:
                e = [k for k in bm.edges if len(k.link_faces) == 2 and k.calc_face_angle() > math.radians(35)]; bmesh.ops.bevel(bm, geom=e, offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
            bm.verts.index_update(); v = np.array([p.co[:] for p in bm.verts]); f = [tuple(p.index for p in k.verts) for k in bm.faces]; bm.free()
        loc = v; v = put(at, v)
        if np.linalg.det(at[:3, :3]) < 0: f = [k[::-1] for k in f]
        if way == 'room':
            total = 0.
            for k in f: a, b, c = v[k[0]], v[k[1]], v[k[2]]; total += np.cross(b - a, c - a) @ (MID - a)
            if total < 0: f = [k[::-1] for k in f]
        s.parts.append(dict(v=v, f=f, mat=mat, g=g, dense=dense, loc=loc)); return s.parts[-1]
    def triangles(s, g=None): return sum(len(k) - 2 for q in s.parts for k in q['f'] if g in (None, q['g']))

def swept(rows, closed=True, caps=True, loop=False):
    """rows: sections one after the other, each the same count of points."""
    P = np.asarray(rows, float); n, m = P.shape[:2]; f = []
    for i in range(n if loop else n - 1):
        j = (i + 1) % n
        for k in range(m if closed else m - 1): l = (k + 1) % m; f.append((i * m + k, i * m + l, j * m + l, j * m + k))
    if caps and closed and not loop: f += [tuple(range(m))[::-1], tuple(range(n * m - m, n * m))]
    return P.reshape(-1, 3), f

def along(path, section, up=(0, 0, 1), loop=False, scale=None):
    """A section (side, up) carried along a line; side is to the right of the way."""
    p = np.asarray(path, float); t = (np.roll(p, -1, 0) - np.roll(p, 1, 0)) if loop else np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; up = np.broadcast_to(np.asarray(up, float), p.shape); rows = []
    a = np.diff(np.vstack([p[-1:], p, p[:1]]) if loop else np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]), axis=0); a /= np.linalg.norm(a, axis=1)[:, None]
    for i in range(len(p)):
        s = np.cross(t[i], up[i]); s /= np.linalg.norm(s); u = np.cross(s, t[i]); wide = 1 / max(math.sqrt(max((1 + a[i] @ a[i + 1]) / 2, .1)), .3); k = 1 if scale is None else scale[i]
        rows.append([p[i] + s * q[0] * wide * k + u * q[1] * k for q in section])
    return swept(rows, loop=loop)

def pipe(points, r, bend=.12, seg=12):
    """A pipe through straight runs with real bends."""
    p = rounded(points, bend, 5); keep = np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > 1e-5]; p = p[keep]; a = np.arange(seg) * 2 * math.pi / seg
    t = np.gradient(p, axis=0); d = np.diff(p, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]; t = np.vstack([d[:1], d[:-1] + d[1:], d[-1:]]); t /= np.linalg.norm(t, axis=1)[:, None]
    u = np.cross(t[0], (0, 0, 1) if abs(t[0][2]) < .9 else (1, 0, 0)); u /= np.linalg.norm(u); rows = []
    for i, q in enumerate(p): u = u - t[i] * (u @ t[i]); u /= np.linalg.norm(u); w = np.cross(t[i], u); rows.append(q + r * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * w))
    return swept(rows)

def rod(a, b, r, seg=12, r2=None):
    a, b = np.array(a, float), np.array(b, float); v, f = lathe([(0, 0), (r, 0), (r if r2 is None else r2, np.linalg.norm(b - a)), (0, np.linalg.norm(b - a))], seg, min(r * .15, .006), 1, full=True); d = (b - a) / np.linalg.norm(b - a)
    return put(frame(a, b, (0, -1, 0) if abs(d[1]) < .9 else (0, 0, 1)), v), f

def beam(a, b, wide, high, bevel=.006, front=(0, -1, 0)):
    """A squared bar from a to b."""
    a, b = np.array(a, float), np.array(b, float); v, f = box(wide, high, np.linalg.norm(b - a), bevel); return put(frame(a, b, front) @ move(0, 0, np.linalg.norm(b - a) / 2), v), f

def angle_iron(a, b, w=.05, t=.006, front=(0, -1, 0)):
    a, b = np.array(a, float), np.array(b, float); m = frame(a, b, front); L = np.linalg.norm(b - a); s = [(0, 0), (w, 0), (w, t), (t, t), (t, w), (0, w)]
    return put(m, swept([[(x, y, z) for x, y in s] for z in (0, L)])[0]), swept([[(x, y, z) for x, y in s] for z in (0, L)])[1]

def bolt(place, n, r=.014, washer=False):
    n = np.array(n, float); n /= np.linalg.norm(n); m = frame(np.array(place, float), np.array(place, float) + n, (0, -1, 0) if abs(n[1]) < .9 else (0, 0, 1)); a = np.arange(6) * math.pi / 3 + place[0] * 7 % 1; v = []
    rows = ((r, 0), (r, r * .85), (r * .72, r * 1.1)) if r > .0185 else ((r, 0), (r * .94, r * .95))
    for q, z in rows: v += [(q * math.cos(k), q * math.sin(k), z) for k in a]
    f = [(i * 6 + k, i * 6 + (k + 1) % 6, i * 6 + 6 + (k + 1) % 6, i * 6 + 6 + k) for i in range(len(rows) - 1) for k in range(6)] + [tuple(range(len(v) - 6, len(v)))]
    if washer: w = len(v); v += [(r * 1.5 * math.cos(k), r * 1.5 * math.sin(k), z) for z in (0, .003) for k in np.arange(8) * math.pi / 4]; f += [(w + k, w + (k + 1) % 8, w + 8 + (k + 1) % 8, w + 8 + k) for k in range(8)] + [tuple(range(w + 8, w + 16))]
    return put(m, v), f

def rivet(place, n, r=.012):
    n = np.array(n, float); n /= np.linalg.norm(n); m = frame(np.array(place, float), np.array(place, float) + n, (0, -1, 0) if abs(n[1]) < .9 else (0, 0, 1)); v, f = lathe([(r, 0), (0, r * .62)], 6, 0, 1, full=True); return put(m, v), f

def panel(at, lipu, lipt, high=.09, low=.0, mid=2, midu=1):
    """A cast panel: at(u, t, out) for u, t from 0 to 1. A flange runs round a sunken pan."""
    e = .012; U = [0, lipu, lipu + e] + list(np.linspace(lipu + e, 1 - lipu - e, midu + 1)[1:-1]) + [1 - lipu - e, 1 - lipu, 1]; T = [0, lipt, lipt + e] + list(np.linspace(lipt + e, 1 - lipt - e, mid + 1)[1:-1]) + [1 - lipt - e, 1 - lipt, 1]; n, m = len(T), len(U)
    P = np.array([[at(u, t, high if j in (0, 1, n - 2, n - 1) or i in (0, 1, m - 2, m - 1) else low) for i, u in enumerate(U)] for j, t in enumerate(T)]); v, f = grid(P); k = len(v)
    side = [P[0], P[:, -1], P[-1][::-1], P[:, 0][::-1]]; back = [[at(u, 0, low - .02) for u in U], [at(1, t, low - .02) for t in T], [at(u, 1, low - .02) for u in U][::-1], [at(0, t, low - .02) for t in T][::-1]]
    for a, b in zip(side, back): q, g = grid(np.array([b, a])); f = f + [tuple(i + len(v) for i in h) for h in g]; v = np.vstack([v, q])
    return v, f

def merge(*parts):
    v, f, n = [], [], 0
    for a, b in parts: v.append(a); f += [tuple(i + n for i in g) for g in b]; n += len(a)
    return np.vstack(v), f

def letters(text, font, high, depth=.02, bevel=0., wide=None, spacing=1., shear=0.):
    """Raised letters in the x-z plane, looking along -y, standing on z = 0, centred on x."""
    c = bpy.data.curves.new('t', 'FONT'); c.body = text; c.font = bpy.data.fonts.load(FONTS + font, check_existing=True); c.extrude = depth / 2; c.bevel_depth = bevel; c.bevel_resolution = 0; c.resolution_u = 3; c.space_character = spacing; c.shear = shear
    o = bpy.data.objects.new('t', c); bpy.context.collection.objects.link(o); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); v = np.array([q.co[:] for q in e.vertices]); f = [tuple(p.vertices) for p in e.polygons]; bpy.data.objects.remove(o); bpy.data.curves.remove(c)
    tall = np.ptp(v[:, 1]); k = high / tall; v[:, 0] = (v[:, 0] - (v[:, 0].min() + v[:, 0].max()) / 2) * k; v[:, 1] = (v[:, 1] - v[:, 1].min()) * k
    if wide: v[:, 0] *= wide / np.ptp(v[:, 0])
    return np.c_[v[:, 0], -v[:, 2] - depth / 2, v[:, 1]], f

def outlines(letter, font, resolution=6):
    """The closed lines round one letter, in font units."""
    c = bpy.data.curves.new('t', 'FONT'); c.body = letter; c.font = bpy.data.fonts.load(FONTS + font, check_existing=True); c.resolution_u = resolution
    o = bpy.data.objects.new('t', c); bpy.context.collection.objects.link(o); d = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(d).to_mesh(); v = np.array([q.co[:] for q in e.vertices]); f = [tuple(p.vertices) for p in e.polygons]
    used = {}
    for g in f:
        for a, b in zip(g, g[1:] + g[:1]): used[(a, b)] = 1
    edge = {a: b for a, b in used if (b, a) not in used}; loops = []
    while edge:
        a = next(iter(edge)); line = [a]
        while line[-1] in edge: line.append(edge.pop(line[-1]))
        loops.append(v[line[:-1]][:, :2])
    bpy.data.objects.remove(o); bpy.data.curves.remove(c); return v[:, :2], f, loops

def gear(r0, r1, tip, teeth, thick, seg=None):
    """A flat ring with teeth outside, lying on z = 0."""
    a = []; step = 2 * math.pi / teeth
    for k in range(teeth): a += [(r1, k * step - step * .30), (tip, k * step - step * .16), (tip, k * step + step * .16), (r1, k * step + step * .30)]
    outer = np.array([(r * math.cos(q), r * math.sin(q)) for r, q in a]); inner = np.array([(r0 * math.cos(q), r0 * math.sin(q)) for r, q in a]); c = .008
    rows = [np.c_[inner, np.zeros(len(a))], np.c_[outer, np.zeros(len(a))], np.c_[outer, np.full(len(a), thick - c)], np.c_[outer * (1 - c / tip), np.full(len(a), thick)], np.c_[inner * (1 + c / r0), np.full(len(a), thick)], np.c_[inner, np.full(len(a), thick - c)]]
    return swept(np.swapaxes(np.array(rows), 0, 1), loop=True)

def wheel(r, spokes=5, thick=.022, hub=.05, dish=.05):
    """A handwheel lying on z = 0, hub sunk by dish."""
    a = np.arange(28) * 2 * math.pi / 28; parts = [ring(np.c_[r * np.cos(a), r * np.sin(a), 0 * a], thick, 8), lathe([(0, -dish - .03), (hub, -dish - .03), (hub, -dish + .025), (hub * .5, -dish + .04), (0, -dish + .04)], 14, .006, 1)]
    for k in range(spokes): q = 2 * math.pi * k / spokes + .3; parts.append(tube([(hub * .8 * math.cos(q), hub * .8 * math.sin(q), -dish), (r * .55 * math.cos(q), r * .55 * math.sin(q), -dish * .8), (r * math.cos(q), r * math.sin(q), 0)], thick * .75, 6, 5))
    return merge(*parts)

def chain(a, b, r=.012, sag=0.):
    """Links from a to b, every second one turned."""
    a, b = np.array(a, float), np.array(b, float); n = max(int(np.linalg.norm(b - a) / (r * 5.2)), 1); parts = []; q = np.arange(8) * 2 * math.pi / 8; T = np.linspace(0, 1, n + 1); P = a + (b - a) * T[:, None] - np.c_[0 * T, 0 * T, sag * 4 * T * (1 - T)]
    for i in range(n): m = frame(P[i], P[i + 1], (.3, -1, .2)) @ turn('Z', 90 * (i % 2)); L = np.linalg.norm(P[i + 1] - P[i]); v, f = ring(np.c_[r * 1.9 * np.cos(q), 0 * q, L / 2 + (L * .5 + r * 1.1) * np.sin(q)], r * .62, 4); parts.append((put(m, v), f))
    return merge(*parts)

def cage(r, long, bars=6):
    """The wire guard of a lamp, from z = 0 upwards."""
    parts = []; q = np.arange(16) * 2 * math.pi / 16
    for k in range(bars): a = 2 * math.pi * k / bars; c, s = math.cos(a), math.sin(a); parts.append(tube([(r * c, r * s, 0), (r * c, r * s, long * .6), (r * .7 * c, r * .7 * s, long * .92), (0, 0, long)], .0045, 5, 9))
    for z in (.02, long * .35, long * .65): parts.append(ring(np.c_[r * np.cos(q), r * np.sin(q), 0 * q + z], .0045, 5))
    return merge(*parts)

def rack(a, b, up=(0, 0, 1), pitch=.04, wide=.05, high=.02):
    """A bar with teeth from a to b."""
    a, b, up = (np.array(k, float) for k in (a, b, up)); L = np.linalg.norm(b - a); d = (b - a) / L; s = np.cross(d, up); n = int(L / pitch); rows = []
    for i in range(n):
        for x, h in ((.05, .4), (.25, 1), (.6, 1), (.8, .4)): p = a + d * (i + x) * L / n; rows.append([p - s * wide / 2, p + s * wide / 2, p + s * wide / 2 + up * high * h, p - s * wide / 2 + up * high * h])
    return swept(rows)
