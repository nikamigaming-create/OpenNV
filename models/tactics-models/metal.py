"""Machines of painted and bare metal: shells cut as sheets with drawn charts, turned and swept parts, one worn surface for all,
packing, baking, poses and files. Built on boss_kit (bones, motions) and steel (what is drawn on plates)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boss_kit import *
import steel as D                       # charts and what is drawn on them
from steel import groove, raised, rivet, rivets, rim, slots, rect
from cloth import Chart, blur, fbm, scratches, smooth, noise as spots, sample
from bones import Bones
FINE = .74      # how finely curves are cut

# ---- grids of places into faces --------------------------------------------------------------------------------------
def strips(P, closed=False, chunk=.30, first=0, flat=False):
    """Faces of a grid, and for each corner a place on a flat pattern in metres. Long ones are cut into pieces that fit a picture."""
    n, m = P.shape[:2]; Q = np.concatenate([P, P[:, :1]], 1) if closed else P; M = Q.shape[1]
    U = np.concatenate([np.zeros((n, 1)), np.cumsum(np.linalg.norm(np.diff(Q, axis=1), axis=2), 1)], 1); W = np.concatenate([np.zeros((1, M)), np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=2), 0)], 0)
    u = np.outer(np.ones(n), U[np.argmax(U[:, -1])]); w = np.outer(W.mean(1), np.ones(M)); f = []; uv = []; cu = np.floor(u[0] / chunk + 1e-6) if u[0, -1] > chunk * 1.6 else 0 * u[0]; cw = np.floor(w[:, 0] / chunk + 1e-6) if w[-1, 0] > chunk * 1.6 else 0 * w[:, 0]
    for i in range(n - 1):
        for k in range(M - 1):
            j = (k + 1) % m; o = np.array([cu[k] * 3, cw[i] * 3]); f.append((first + i * m + k, first + i * m + j, first + (i + 1) * m + j, first + (i + 1) * m + k)); uv += [(u[i, k], w[i, k]) + o, (u[i, k + 1], w[i, k + 1]) + o, (u[i + 1, k + 1], w[i + 1, k + 1]) + o, (u[i + 1, k], w[i + 1, k]) + o]
    return f, uv
def flat(v, f):
    """A pattern for blocks: every face laid down along the axis that it looks along most."""
    v = np.asarray(v, float); uv = []
    for g in f:
        p = v[list(g)]; n = np.zeros(3)
        for a, b in zip(p, np.roll(p, -1, 0)): n += np.cross(a, b)
        k = int(np.argmax(np.abs(n))); s = np.sign(n[k]) or 1; a, b = [i for i in range(3) if i != k]; uv += [(q[a] * s + 10 * k + 40 * s, q[b]) for q in p]
    return uv
def outward(v, f, uv):
    """Turns a closed part inside out if it is so."""
    v = np.asarray(v); c = v.mean(0); vol = 0.
    for g in f:
        p = v[list(g)] - c
        for i in range(1, len(g) - 1): vol += p[0] @ np.cross(p[i], p[i + 1])
    if vol >= 0: return f, uv
    out = []; k = 0; uu = []
    for g in f: n = len(g); out.append(g[::-1]); uu += list(uv[k:k + n])[::-1]; k += n
    return out, uu

def turned(profile, seg=24, r=.004, n=2, arc=1.):
    """On the lathe round Z; profile of (radius, height). Flat faces and steep ones get patterns of their own."""
    seg = max(6, int(round(seg * FINE / 2) * 2)); p = rounded(profile, r, 1 if r < .0026 else n); v = []; rows = []; f = []; uv = []; ang = np.arange(seg) * 2 * math.pi / seg
    for rad, z in p:
        if rad < 1e-6: rows.append([len(v)]); v.append((0, 0, z))
        else: rows.append(list(range(len(v), len(v) + seg))); v += [(rad * math.cos(a), rad * math.sin(a), z) for a in ang]
    side = 0.
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        dr, dz = p[i + 1] - p[i]; level = abs(dr) > abs(dz) * 1.3; big = max(p[i][0], p[i + 1][0]); s1 = side + math.hypot(dr, dz)
        for k in range(seg):
            j = (k + 1) % seg; g = (a[0], b[j], b[k]) if len(a) == 1 else (a[k], a[j], b[0]) if len(b) == 1 else (a[k], a[j], b[j], b[k]); 
            if len(a) == 1 and len(b) == 1: continue
            f.append(g)
            if level: uv += [(v[q][0] + 5 * np.sign(dr), v[q][1]) for q in g]
            else:
                x0, x1 = k / seg * 2 * math.pi * big, (k + 1) / seg * 2 * math.pi * big; cut = 3 * (k * 2 // seg) if 2 * math.pi * big > .5 else 0
                uv += [((x0 + x1) / 2 + cut, side), (x1 + cut, s1), (x0 + cut, s1)] if len(a) == 1 else [(x0 + cut, side), (x1 + cut, side), ((x0 + x1) / 2 + cut, s1)] if len(b) == 1 else [(x0 + cut, side), (x1 + cut, side), (x1 + cut, s1), (x0 + cut, s1)]
        side = s1
    return (np.array(v), *outward(v, f, uv))
def swept(path, section, up=(0, 0, 1), n=None, cap=True, chunk=.3, turns=0.):
    """section(t) gives a closed outline (k, 2): first number along the side, second along up. Path is smoothed."""
    p = curve(path, n) if n else np.array(path, float); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1)[:, None] + 1e-12; a = np.array(up, float); rows = []; s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; s /= s[-1]
    for i in range(len(p)):
        a = a - t[i] * (a @ t[i]); a /= np.linalg.norm(a) + 1e-12; b = np.cross(t[i], a); q = np.asarray(section(s[i]), float); w = math.radians(turns * s[i]); A, B = a * math.cos(w) + b * math.sin(w), b * math.cos(w) - a * math.sin(w); rows.append(p[i] + q[:, :1] * B + q[:, 1:2] * A)
    P = np.array(rows); f, uv = strips(P, True, chunk); v = P.reshape(-1, 3); m = P.shape[1]
    if cap:
        for r in (range(m), range(len(v) - m, len(v))):
            g = tuple(r)[::-1] if r[0] == 0 else tuple(r); c = v[list(g)]; e = c - c.mean(0); x = e[0] / (np.linalg.norm(e[0]) + 1e-12); k = np.cross(t[0 if r[0] == 0 else -1], x); f.append(g); uv += [(q @ x + 60 + (r[0] == 0), q @ k) for q in e]
    return (v, *outward(v, f, uv))
def circle(r, k=10, flat_=1.): a = np.arange(k) * 2 * math.pi / k; return np.c_[r * np.cos(a), r * flat_ * np.sin(a)]
def pipe(path, r, seg=8, n=None, ribs=0, deep=.25, cap=True):
    """A pipe, or a hose with ribs."""
    seg = max(6, int(seg * FINE + 1)); n = n or max(len(path) * 4, ribs * 3 + 1); R = (lambda t: r * (1 - deep * (.5 + .5 * math.cos(t * ribs * 2 * math.pi + .5)))) if ribs else (lambda t: r) if np.isscalar(r) else (lambda t: float(np.interp(t, np.linspace(0, 1, len(r)), r)))
    d = np.array(path[1], float) - path[0]; return swept(path, lambda t: circle(R(t), seg), (0, 0, 1) if abs(d[2]) < .9 * np.linalg.norm(d) else (0, 1, 0), n, cap)
def slab(outline, thick, bevel=.003, taper=1.):
    """A flat shape (x, z) cut from plate, thick along Y, with bevelled edges."""
    q = np.array(outline, float); area = np.sum(q[:, 0] * np.roll(q[:, 1], -1) - q[:, 1] * np.roll(q[:, 0], -1)); q = q if area > 0 else q[::-1]; a = q - np.roll(q, 1, 0); b = np.roll(q, -1, 0) - q; a /= np.linalg.norm(a, axis=1)[:, None]; b /= np.linalg.norm(b, axis=1)[:, None]; na, nb = np.c_[a[:, 1], -a[:, 0]], np.c_[b[:, 1], -b[:, 0]]; k = na + nb; k /= np.maximum((k * na).sum(1), .35)[:, None]; i = q - k * bevel; h = thick / 2; c = q.mean(0)
    rows = [(i, -h), (q, -h + bevel), (q, h - bevel), (i, h)]; P = np.array([[(x * (taper if y > 0 else 1) + (c[0] * (1 - taper) if y > 0 else 0), y, z * (taper if y > 0 else 1) + (c[1] * (1 - taper) if y > 0 else 0)) for x, z in s] for s, y in rows]); f, uv = strips(P, True); v = P.reshape(-1, 3); m = len(q)
    for r in (tuple(range(m))[::-1], tuple(range(3 * m, 4 * m))): f.append(r); uv += [(v[j][0] + 50 + r[0], v[j][2]) for j in r]
    return (v, *outward(v, f, uv))
def block(x, y, z, bevel=.004, taper=None, seg=1): v, f = box(x, y, z, bevel, seg, taper); return (v, *outward(v, f, flat(v, f)))
def round_box(x, y, z, r, n=3): return block(x, y, z, r, None, n)
def hoop(R, r, seg=32, k=8, arc=360.):
    """A ring of round bar about Z."""
    a = np.radians(np.linspace(0, arc, seg + (arc < 360), endpoint=arc < 360)); c = np.arange(k) * 2 * math.pi / k; P = np.array([[((R + r * math.cos(q)) * math.cos(t), (R + r * math.cos(q)) * math.sin(t), r * math.sin(q)) for q in c] for t in a])
    if arc >= 360: P = np.concatenate([P, P[:1]], 0)
    f, uv = strips(P, True); return (P.reshape(-1, 3), *outward(P.reshape(-1, 3), f, uv))

# ---- drawing on charts: distances in metres ------------------------------------------------------------------------------
def away(c, pts, closed=False):
    """How far each place of a chart is from a line, and how far along the line its nearest place lies."""
    p = np.array(pts, float); q = np.roll(p, -1, 0) if closed else p[1:]; p = p if closed else p[:-1]; best = np.full(c.shape, 9.); run = np.zeros(c.shape); s = 0.
    for a, b in zip(p, q):
        d = b - a; L = np.hypot(*d) + 1e-9; t = np.clip(((c.x - a[0]) * d[0] + (c.y - a[1]) * d[1]) / L ** 2, 0, 1); e = np.hypot(c.x - a[0] - t * d[0], c.y - a[1] - t * d[1]); k = e < best; best[k] = e[k]; run[k] = (s + t * L)[k]; s += L
    return best, run
def within(c, pts):
    """Distance to a shape: below nothing inside it."""
    p = np.array(pts, float); d, _ = away(c, p, True); ins = np.zeros(c.shape, bool)
    for a, b in zip(p, np.roll(p, -1, 0)):
        k = (a[1] > c.y) != (b[1] > c.y); ins ^= k & (c.x < (b[0] - a[0]) * (c.y - a[1]) / (b[1] - a[1] + 1e-12) + a[0])
    return np.where(ins, -d, d)
def seam(c, pts, wide=.0018, deep=.0022, closed=False, lip=.0004): d, _ = away(c, pts, closed); c.height -= deep * np.exp(-(d / wide) ** 2); c.height += lip * np.exp(-((d - wide * 2.2) / wide) ** 2)
def panel(c, pts, high=.002, soft=.0014, gap=True):
    d = within(c, pts); raised(c, d, high, soft)
    if gap: c.height -= .0014 * np.exp(-((d - .0022) / .0013) ** 2)
    return d
def weld(c, pts, wide=.0042, high=.0022, closed=False):
    """A bead laid by hand: scales along it, never quite straight."""
    d, s = away(c, pts, closed); d = d + .0011 * spots(c.shape, .012 / c.px, c.seed + 71); q = np.sqrt(np.clip(1 - (d / wide) ** 2, 0, 1)); c.height += high * q * (.72 + .28 * np.abs(np.sin(s / .0034 + 9 * (d / wide) ** 2 * .35))); c.height -= .0007 * np.exp(-((d - wide * 1.2) / .0012) ** 2)
def dent(c, x, y, r, deep=.006): c.height -= deep * np.exp(-(np.hypot(c.x - x, (c.y - y)) / r) ** 2 * 1.5); c.height += deep * .16 * np.exp(-((np.hypot(c.x - x, c.y - y) - r * 1.25) / (r * .3)) ** 2)
def hole(c, x, y, r):
    """Shot through: a dark hole with a lifted lip."""
    d = np.hypot(c.x - x, c.y - y); c.height += .0022 * np.exp(-((d - r * 1.2) / (r * .3)) ** 2); c.height -= .008 * smooth(r, r * .75, d)
def screws(c, pts, r=.0036):
    for x, y in pts:
        d = np.hypot(c.x - x, c.y - y); a = c.seed + x * 991; c.height += .0012 * smooth(r, r * .8, d) - .0010 * np.exp(-(((c.x - x) * math.cos(a) + (c.y - y) * math.sin(a)) / .0007) ** 2) * (d < r * .75) - .0012 * np.exp(-((d - r * 1.2) / .0008) ** 2)
SEVEN = {'0': 'abcdef', '1': 'bc', '2': 'abged', '3': 'abgcd', '4': 'fgbc', '5': 'afgcd', '6': 'afgedc', '7': 'abc', '8': 'abcdefg', '9': 'abcfgd', '-': 'g', 'C': 'afed', 'H': 'fegbc', 'E': 'afged', 'U': 'fedcb'}
def stencil(c, text, x, y, high, mirror=False):
    """A number sprayed through a mask, mostly worn away."""
    w = high * .5; pen = high * .085; g = {'a': ((0, 0), (1, 0)), 'b': ((1, 0), (1, .5)), 'c': ((1, .5), (1, 1)), 'd': ((0, 1), (1, 1)), 'e': ((0, .5), (0, 1)), 'f': ((0, 0), (0, .5)), 'g': ((0, .5), (1, .5))}; k = np.zeros(c.shape)
    for i, ch in enumerate(text):
        for s in SEVEN[ch]:
            a, b = g[s]; X = lambda p: x + (-1 if mirror else 1) * (i * w * 1.55 + (p[0] * .86 + .07) * w); q = 0 if a[0] != b[0] else pen * 1.25; d, _ = away(c, [(X(a) , y + a[1] * high + q), (X(b), y + b[1] * high - q)]); k = np.maximum(k, smooth(pen * 1.05, pen * .85, d))
    c.dye = np.maximum(c.dye, k)

# ---- the machine being put together ------------------------------------------------------------------------------------
class Machine:
    now = 'upper'      # the set of pictures that parts go to unless told otherwise
    def __init__(s, name, px=.001): s.name, s.px = name, px; s.parts = []; s.charts = []; s.r = np.random.default_rng(sum(map(ord, name)))
    def part(s, vfu, mat, bone, at=None, atlas='upper', dense=1., chart=None, du=None, own=None):
        """bone: a name, shares of several, or a function of the places giving those."""
        v, f, uv = vfu; v = np.asarray(v, float); uv = np.asarray(uv, float)
        if at is not None:
            v = put(at, v)
            if np.linalg.det(at[:3, :3]) < 0:
                k = 0; g2 = []; order = []
                for g in f: n = len(g); g2.append(g[::-1]); order += list(range(k, k + n))[::-1]; k += n
                f = g2; uv = uv[order]; du = None if du is None else np.asarray(du)[order]
        s.parts.append(dict(v=v, f=f, uv=uv, mat=mat, bone=bone, atlas=s.now if atlas == 'upper' else atlas, dense=dense, chart=chart, du=du, own=s.r.random() if own is None else own)); return s.parts[-1]
    def chart(s, high, wide, draw, seed, px=None, dents=1., cuts=1.):
        """Draws one sheet: what draw puts on it, then the knocks and scores it has had since."""
        c = Chart(high, wide, px or s.px, seed); c.dye = np.zeros(c.shape); draw(c); q = c.px; big = spots(c.shape, .035 / q, seed + 13); c.height -= dents * .0014 * smooth(1.3, 2.6, big); c.height += .00035 * dents * spots(c.shape, .05 / q, seed + 14)
        c.cuts = scratches(c.shape, q, seed + 17, int(high * wide * 420 * cuts) + 1, .07, .0008); c.height -= .00022 * c.cuts; near = (blur(c.height, .0022 / q) - c.height) / .00035; wide_ = (blur(c.height, .007 / q) - c.height) / .0011
        c.edge = np.clip(np.clip(-near, 0, 2) * .4 + np.clip(-wide_, 0, 2) * .35, 0, 1); c.deep = np.clip(np.clip(near, 0, 2) * .4 + np.clip(wide_, 0, 2) * .45, 0, 1); c.slow = blur(c.height, .003 / q); s.charts.append(c); return c
    def sheet(s, shape, mat, bone, rows=24, cols=24, chart=None, thick=.008, closed=False, centre=None, at=None, atlas='upper', back='inside', puff=1., dense=1., backdense=.35, own=None, hole=None):
        """A shell. shape(t down, s across) gives places; centre lies on its inner side. It gets a rounded edge and an inner side."""
        rows, cols = max(6, int(rows * FINE)), max(6, int(cols * FINE)); S = np.arange(cols) / cols if closed else np.linspace(0, 1, cols); T, S = np.meshgrid(np.linspace(0, 1, rows), S, indexing='ij'); P = np.asarray(shape(T, S), float); a = np.gradient(P, axis=0); b = (np.roll(P, -1, 1) - np.roll(P, 1, 1)) if closed else np.gradient(P, axis=1); N = np.cross(b, a); N /= np.linalg.norm(N, axis=2, keepdims=True) + 1e-12
        C = P.reshape(-1, 3).mean(0) if centre is None else np.array(centre, float); flip = ((P - C) * N).sum() < 0; N = -N if flip else N; own = s.r.random() if own is None else own
        if chart is not None: P = P + N * (puff * sample(chart.slow, T * (chart.shape[0] - 1), S * (chart.shape[1] - 1)))[..., None]
        def lay(Q, tt, ss, turn, m, d, wrap):
            f, uv = strips(Q, wrap); n, k = Q.shape[:2]; tt, ss = tt.ravel(), ss.ravel(); du = []
            for g in f:
                x = [ss[i] for i in g]
                if wrap: hi = max(x); x = [1. if hi > .75 and q < .25 else q for q in x]
                du += [(q, tt[i]) for q, i in zip(x, g)]
            if turn: f2 = [g[::-1] for g in f]; o = np.arange(len(uv)).reshape(-1, 4)[:, ::-1].ravel(); uv = np.asarray(uv)[o]; du = np.asarray(du)[o]; f = f2
            s.part((Q.reshape(-1, 3), f, uv), m, bone, at, atlas, d, chart, du if chart is not None else None, own)
        n0 = np.cross(P[0, 1] - P[0, 0], P[1, 1] - P[0, 0]); k0 = rows // 2; n0 = np.cross(P[k0, 1] - P[k0, 0], P[k0 + (k0 < rows - 1), 1] - P[k0, 0]) if rows > 2 else n0; turn = n0 @ N[k0, 0] < 0; lay(P, T, S, turn, mat, dense, closed)
        if not thick: return
        B = P - N * thick; e = thick
        def edge(E, I, M, tt, ss, wrap): o = E - I; o -= M * (o * M).sum(1, keepdims=True); o /= np.linalg.norm(o, axis=1, keepdims=True) + 1e-12; Q = np.stack([E, E + o * e * .28 - M * e * .18, E + o * e * .28 - M * e * .74, E - M * e]); k = Q.shape[1]; q0 = np.cross(Q[0, 1] - Q[0, 0], Q[1, 0] - Q[0, 0]); lay(Q, np.tile(tt, (4, 1)), np.tile(ss, (4, 1)), q0 @ o[0] < 0, mat, dense, wrap)
        if closed: edge(P[0], P[1], N[0], T[0], S[0], True); edge(P[-1], P[-2], N[-1], T[-1], S[-1], True)
        else:
            def loop(A): return np.concatenate([A[0, :-1], A[:-1, -1], A[-1, :0:-1], A[:0:-1, 0]])
            I = P.copy(); I[0] = P[1]; I[-1] = P[-2]; I[:, 0] = P[:, 1]; I[:, -1] = P[:, -2]; I[0, 0], I[0, -1], I[-1, 0], I[-1, -1] = P[1, 1], P[1, -2], P[-2, 1], P[-2, -2]; edge(loop(P), loop(I), loop(N), loop(T), loop(S), True)
        if back:
            i = np.unique(np.r_[np.arange(0, rows, 3), rows - 1]); j = np.arange(0, cols, 2) if closed else np.unique(np.r_[np.arange(0, cols, 2), cols - 1]); lay(B[np.ix_(i, j)], T[np.ix_(i, j)], S[np.ix_(i, j)], not turn, back, backdense, closed)
    def trim(s, shape, edge, r, mat, bone, at=None, atlas='upper', lift=.0, n=40, centre=None, flat_=1., a=0., b=1.):
        """A bar laid along one edge of a sheet: 'top', 'bottom', 'left' or 'right', or a function of (0 to 1) giving (t, s)."""
        q = np.linspace(a, b, n); T, S = {'top': (0 * q, q), 'bottom': (0 * q + 1, q), 'left': (q, 0 * q), 'right': (q, 0 * q + 1)}[edge] if isinstance(edge, str) else edge(q); T, S = np.broadcast_arrays(np.asarray(T, float), np.asarray(S, float)); P = np.asarray(shape(T[None], S[None]))[0]
        if centre is not None: o = P - np.array(centre, float); o /= np.linalg.norm(o, axis=1)[:, None]; P = P + o * lift
        s.part(swept(P, lambda t: circle(r, 8, flat_), (0, 0, 1) if np.ptp(P[:, 2]) < .6 * np.ptp(P, axis=0).max() else (0, 1, 0)), mat, bone, at, atlas)
    def bolt(s, p, n, bone, r=.007, mat='bolt', at=None, atlas='upper', head='dome', sink=.002):
        n = np.array(n, float); n /= np.linalg.norm(n); m = frame(np.array(p, float) - n * sink, np.array(p, float) + n, (0, 1, 0) if abs(n[1]) < .9 else (0, 0, 1)) @ turn('Z', s.r.uniform(0, 60)); m = m if at is None else at @ m
        s.part(turned([(r, 0), (r * .97, r * .45), (r * .62, r * .82), (0, r * .92)], 8, 0) if head == 'dome' else turned([(r * 1.3, 0), (r * 1.3, r * .25), (r, r * .3), (r, r * 1.05), (r * .8, r * 1.2), (0, r * 1.2)], 6, 0), mat, bone, m, atlas)
    def rod(s, a, b, r, mat, bone, seg=12, at=None, atlas='upper', ends=.002, dense=1.):
        a, b = np.array(a, float), np.array(b, float); L = np.linalg.norm(b - a); m = frame(a, b, (0, 1, 0) if abs((b - a)[1]) < .9 * L else (0, 0, 1)); s.part(turned([(0, 0), (r, 0), (r, L), (0, L)], seg, ends, 1), mat, bone, m if at is None else at @ m, atlas, dense)
    def lathe(s, a, b, profile, mat, bone, seg=24, r=.003, at=None, atlas='upper', dense=1.):
        """Turned about the line from a towards b; profile heights are metres from a."""
        a, b = np.array(a, float), np.array(b, float); m = frame(a, b, (0, 1, 0) if abs((b - a)[1]) < .9 * np.linalg.norm(b - a) else (0, 0, 1)); s.part(turned(profile, seg, r), mat, bone, m if at is None else at @ m, atlas, dense)
    def piston(s, a, b, r, bone, bone2=None, at=None, at2=None, atlas='upper', share=.58, sleeve='brass', rod='steel'):
        """A sleeve and the bright rod that slides in it, with an eye at each end."""
        a, b = np.array(a, float), np.array(b, float); L = np.linalg.norm(b - a); q = L * share; bone2 = bone2 or bone; at2 = at if at2 is None else at2
        s.lathe(a, b, [(0, -r * .2), (r * .8, -r * .2), (r, r * .3), (r, q * .30), (r * 1.22, q * .33), (r * 1.22, q * .40), (r, q * .43), (r, q - r * 1.2), (r * 1.3, q - r * 1.0), (r * 1.3, q), (r * .6, q), (0, q)], sleeve, bone, 14, .0012, at, atlas); s.lathe(b, a, [(0, 0), (r * .52, 0), (r * .52, L - q * .5), (0, L - q * .5)], rod, bone2, 10, .001, at2, atlas)
        for p, k, t in ((a, bone, at), (b, bone2, at2)):
            x = np.cross(b - a, (0.3, .2, 1.)); x /= np.linalg.norm(x); s.lathe(p - x * r * .9, p + x, [(0, 0), (r * 1.05, 0), (r * 1.05, r * 1.8), (0, r * 1.8)], 'iron', k, 12, .001, t, atlas)
    def triangles(s): return sum(len(g) - 2 for q in s.parts for g in q['f'])
    # ---- one picture of all charts, read by the surface below
    def drawing(s):
        size = 4096 if sum(c.shape[0] * c.shape[1] for c in s.charts) < 11e6 else 8192; H = np.zeros((size, size), np.float32); M = np.zeros((size, size, 4), np.float32); M[..., 3] = 1; x = y = 8; tall = 0; g = 6
        for c in sorted(s.charts, key=lambda c: -c.shape[0]):
            h, w = c.shape
            if x + w + 2 * g > size: x, y, tall = 8, y + tall, 0
            assert y + h + 2 * g <= size, 'the drawing is full'
            at = np.s_[y:y + h + 2 * g, x:x + w + 2 * g]; e = lambda a: np.pad(a, g, mode='edge'); H[at] = e(c.height); M[at + (0,)] = e(c.edge); M[at + (1,)] = e(c.deep); M[at + (2,)] = e(c.cuts); M[at + (3,)] = e(1 - np.clip(c.dye, 0, 1)); c.place = (x + g, y + g); x += w + 2 * g; tall = max(tall, h + 2 * g)
        for n, a in (('DRAWN_HIGH', np.dstack([H, H, H, np.ones_like(H)])), ('DRAWN_MARKS', np.dstack([M[..., :3], np.ones_like(H)])), ('DRAWN_DYE', np.dstack([1 - M[..., 3]] * 3 + [np.ones_like(H)]))): i = bpy.data.images.new(n, size, size, alpha=False, float_buffer=True, is_data=True); i.pixels.foreach_set(a[::-1].astype(np.float32).ravel()); i.pack() if False else i.update()
        s.size = size
    def on_drawing(s, q):
        n = sum(len(g) for g in q['f'])
        if q['chart'] is None or q['du'] is None: return np.full((n, 2), 2. / s.size)
        c = q['chart']; h, w = c.shape; x, y = c.place; d = np.asarray(q['du']); return np.c_[(x + .5 + d[:, 0] * (w - 1)) / s.size, 1 - (y + .5 + d[:, 1] * (h - 1)) / s.size]
def count(m):
    """Where the triangles are."""
    c = {}
    for q in m.parts: k = (q['atlas'], q['mat'], 'sheet' if q['chart'] is not None else 'part'); c[k] = c.get(k, 0) + sum(len(g) - 2 for g in q['f'])
    print(m.triangles(), sorted(c.items(), key=lambda x: -x[1])[:14])
def shares(bone, v):
    k = len(v)
    if isinstance(bone, str): return {bone: np.ones(k)}
    if isinstance(bone, dict): t = sum(bone.values()); return {b: np.full(k, x / t) for b, x in bone.items()}
    return {b: np.broadcast_to(np.asarray(x, float), (k,)) for b, x in bone(v).items()}

def assemble(m, mats, atlases=None, pose=None, offset=(0, 0, 0), arm=None, tag=''):
    """Meshes of the machine, one for each picture set. pose: for each bone where it takes what follows it."""
    if not hasattr(m, 'size'): m.drawing()
    made = {}
    for atlas in dict.fromkeys(q['atlas'] for q in m.parts):
        if atlases and atlas not in atlases: continue
        parts = [q for q in m.parts if q['atlas'] == atlas]; names = list(dict.fromkeys(q['mat'] for q in parts)); V = np.vstack([q['v'] for q in parts]); rest = V.copy(); f = []; ids = []; dens = []; own = []; uv = []; du = []; W = {}; n = 0
        for q in parts:
            k = len(q['v']); w = shares(q['bone'], q['v'])
            for b, x in w.items(): W.setdefault(b, []).append((n, x))
            if pose is not None: h = np.c_[q['v'], np.ones(k)]; V[n:n + k] = sum((h @ pose[b].T)[:, :3] * x[:, None] for b, x in w.items())
            f += [tuple(i + n for i in g) for g in q['f']]; j = len(q['f']); ids += [names.index(q['mat'])] * j; dens += [q['dense']] * j; own += [q['own']] * k; uv.append(q['uv']); du.append(m.on_drawing(q)); n += k
        me = bpy.data.meshes.new(f'{m.name}_{atlas}{tag}'); me.from_pydata((V + np.array(offset)).tolist(), [], f); assert len(me.polygons) == len(f), 'faces lost'
        me.polygons.foreach_set('material_index', ids); me.polygons.foreach_set('use_smooth', [True] * len(f)); [me.materials.append(mats[k]) for k in names]; me.attributes.new('dense', 'FLOAT', 'FACE').data.foreach_set('value', dens); me.attributes.new('own', 'FLOAT', 'POINT').data.foreach_set('value', own); me.attributes.new('rest', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', rest.astype(np.float32).ravel())
        for name, a in (('UV', uv), ('draw', du)): me.uv_layers.new(name=name).data.foreach_set('uv', np.vstack(a).astype(np.float32).ravel())
        o = bpy.data.objects.new(me.name, me); bpy.context.collection.objects.link(o); me.uv_layers['UV'].active_render = True; me.uv_layers.active = me.uv_layers['UV']
        if arm:
            for b, rows in W.items():
                g = o.vertex_groups.new(name=b)
                for start, x in rows:
                    if np.ptp(x) == 0: g.add(list(range(start, start + len(x))), float(x[0]), 'REPLACE') if x[0] > 0 else None
                    else: [g.add([start + i], float(y), 'REPLACE') for i, y in enumerate(x) if y > .002]
            bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.to_mesh(me); bm.free(); o.parent = arm; o.modifiers.new('bones', 'ARMATURE').object = arm
        me.set_sharp_from_angle(angle=math.radians(40)); made[atlas] = o
    return made

# ---- one worn surface ----------------------------------------------------------------------------------------------------
# paint: colour over primer over steel. metal: bare. soft: rubber. gloss is how rough it is when new; metal how much of a mirror.
STUFF = {
    'orange': dict(kind='paint', tone='bf6b1e', alt='713910', pale='eda658', under='2e1a10', metal=.60, rough=.34),
    'rust':   dict(kind='paint', tone='8c4d18', alt='4a270c', pale='c47c38', under='24150d', metal=.50, rough=.42),
    'gold':   dict(kind='metal', tone='b08d40', alt='5c451b', bright='f2d890', rough=.31, rust=.45, rot='2e2110'),
    'steel':  dict(kind='metal', tone='bcbfbd', alt='858887', bright='f0f1ee', rough=.23, rust=.24),
    'dull':   dict(kind='metal', tone='9b9e99', alt='646661', bright='dadcd5', rough=.33, rust=.60),
    'mirror': dict(kind='metal', tone='b4b7b7', alt='8b8f90', bright='e2e4e2', rough=.17, rust=.12),
    'iron':   dict(kind='metal', tone='24231f', alt='131210', bright='66635b', rough=.44, rust=.30),
    'bolt':   dict(kind='metal', tone='4c473e', alt='2b2822', bright='99917f', rough=.45, rust=.50),
    'brass':  dict(kind='metal', tone='7a5a28', alt='3a2a12', bright='cda75c', rough=.38, rust=.5, rot='271b0d'),
    'copper': dict(kind='metal', tone='7a432a', alt='47241a', bright='c48660', rough=.38, rust=.0, green=.35),
    'inside': dict(kind='metal', tone='1b1612', alt='0f0d0b', bright='2c261f', rough=.72, rust=.40),
    'rubber': dict(kind='soft', tone='1d1b19', alt='100f0e', rough=.62),
}
def stuff(name, q, mud=.35, floor=.25):
    """Wear follows the shape and the drawing: bright on what stands out, dirty in what lies deep, streaked downwards."""
    m = bpy.data.materials.new(name); m.use_nodes = True; w = Net(m); rest = w.n('Attribute', attribute_name='rest').outputs['Vector']; own = w.n('Attribute', attribute_name='own').outputs['Fac']; sep = w.n('SeparateXYZ'); w.link(rest, sep.inputs[0]); z = sep.outputs[2]
    far = w.n('CombineXYZ'); [w.link(w.math('MULTIPLY', own, k), far.inputs[i]) for i, k in enumerate((17., 11., 0.))]; add = w.n('VectorMath', operation='ADD'); w.link(rest, add.inputs[0]); w.link(far.outputs[0], add.inputs[1]); at = add.outputs[0]
    where = w.n('UVMap', uv_map='draw').outputs[0]
    def pic(n): i = w.n('TexImage'); i.image = bpy.data.images[n]; i.interpolation = 'Cubic' if n == 'DRAWN_HIGH' else 'Linear'; w.link(where, i.inputs[0]); return i.outputs[0]
    marks = w.n('SeparateColor'); w.link(pic('DRAWN_MARKS'), marks.inputs[0]); up, low, cut = marks.outputs[0], marks.outputs[1], marks.outputs[2]; dye = pic('DRAWN_DYE'); drawn = pic('DRAWN_HIGH')
    big, mid, fine, drip = w.noise(at, 6., 4, .6), w.noise(at, 34, 6, .66), w.noise(at, 210, 3), w.noise(at, 1., 5, .65, (52, 52, 4.))
    inner = w.n('AmbientOcclusion', samples=6, inside=True, only_local=True); inner.inputs['Distance'].default_value = .006; outer = w.n('AmbientOcclusion', samples=8); outer.inputs['Distance'].default_value = .07
    edge = w.math('MAXIMUM', w.math('SUBTRACT', 1., inner.outputs['AO']), w.math('MULTIPLY', w.math('MULTIPLY', up, w.ramp(big, .30, .62, .25, 1.)), .85)); hollow = w.math('SUBTRACT', 1., outer.outputs['AO']); k = q['kind']; mm = w.math('SUBTRACT', mid, .5); bb = w.math('SUBTRACT', big, .5)
    tone = w.mix(rgb(q['tone']), rgb(q['alt']), w.ramp(w.math('ADD', w.math('ADD', big, w.math('MULTIPLY', own, .22)), w.math('MULTIPLY', mm, .35)), .42, .80)); grime = w.ramp(w.math('ADD', w.math('ADD', w.math('MULTIPLY', hollow, .80), w.math('MULTIPLY', low, .95)), w.math('ADD', w.math('MULTIPLY', mm, 1.2), w.math('MULTIPLY', bb, .8))), .17, .72); run = w.math('MULTIPLY', w.ramp(drip, .50, .66), w.ramp(big, .40, .58))
    shine = w.math('MULTIPLY', w.ramp(w.math('ADD', bb, w.math('MULTIPLY', mm, .4)), -.06, .16), w.math('SUBTRACT', 1., grime))
    if k == 'paint':
        worn = w.math('ADD', w.math('MULTIPLY', edge, .62), w.math('ADD', w.math('MULTIPLY', mm, 1.15), w.math('MULTIPLY', bb, 1.0))); worn = w.math('ADD', worn, w.math('MULTIPLY', cut, .42)); chip = w.ramp(worn, .325, .345); core = w.ramp(worn, .385, .41); bleed = w.ramp(worn, .20, .33); rub = w.ramp(w.math('ADD', w.math('MULTIPLY', edge, .8), w.math('MULTIPLY', mm, .8)), .15, .75)
        col = w.mix(tone, rgb(q.get('pale', 'e79a52')), w.math('MULTIPLY', rub, .42)); col = w.mix(col, rgb(q.get('pale', 'e79a52')), w.math('MULTIPLY', shine, .30)); col = w.mix(col, rgb('d9cba6'), w.math('MULTIPLY', w.math('MULTIPLY', dye, w.ramp(mid, .36, .50)), .8)); col = w.mix(col, rgb('3b1c0c'), w.math('MULTIPLY', bleed, .62)); col = w.mix(col, rgb(q['under']), chip); steel = w.mix(rgb('55504a'), rgb('aaa59b'), w.ramp(edge, .2, .8)); steel = w.mix(steel, rgb('5d3318'), w.math('MULTIPLY', w.ramp(drip, .45, .62), .55)); col = w.mix(col, steel, core)
        metal = w.math('ADD', w.math('MULTIPLY', w.math('SUBTRACT', 1., chip), q['metal']), w.math('MULTIPLY', core, .85)); rough = w.math('ADD', w.math('ADD', q['rough'], w.math('MULTIPLY', mm, .35)), w.math('MULTIPLY', w.math('SUBTRACT', chip, core), .35)); high = w.math('ADD', w.math('MULTIPLY', chip, -.00022), w.math('ADD', w.math('MULTIPLY', mid, .0005), w.math('MULTIPLY', fine, .00005))); rk = .72
    elif k == 'metal':
        worn = w.ramp(w.math('ADD', w.math('ADD', w.math('MULTIPLY', edge, .75), w.math('MULTIPLY', mm, .9)), w.math('MULTIPLY', cut, .55)), .16, .72); col = w.mix(tone, rgb(q['bright']), worn); rot = w.math('MULTIPLY', w.ramp(w.math('ADD', w.math('ADD', mid, w.math('MULTIPLY', bb, .7)), w.math('MULTIPLY', w.math('ADD', hollow, low), .16)), .60, .74), q['rust']); col = w.mix(col, rgb(q.get('rot', '5a3019')), rot)
        if q.get('green'): rot = w.math('MULTIPLY', w.ramp(w.math('ADD', big, w.math('MULTIPLY', w.math('ADD', hollow, low), .3)), .56, .82), q['green']); col = w.mix(col, rgb('56786a'), rot)
        metal = w.math('SUBTRACT', .95, w.math('MULTIPLY', rot, .85)); rough = w.math('ADD', w.math('ADD', w.math('SUBTRACT', q['rough'], w.math('MULTIPLY', worn, .08)), w.math('MULTIPLY', mm, .38)), w.math('MULTIPLY', rot, .35)); high = w.math('ADD', w.math('MULTIPLY', mid, .0007), w.math('ADD', w.math('MULTIPLY', fine, .0001), w.math('MULTIPLY', rot, .0003))); rk = .6
    else:
        col = w.mix(tone, rgb('5d564b'), w.math('MULTIPLY', w.ramp(w.math('ADD', edge, mm), .3, .9), .4)); metal = 0.; rough = w.math('ADD', q['rough'], w.math('MULTIPLY', mm, .3)); high = w.math('ADD', w.math('MULTIPLY', mid, .0008), w.math('MULTIPLY', fine, .0002)); rk = .2
    rough = w.math('SUBTRACT', rough, w.math('MULTIPLY', shine, .13)) if k != 'soft' else rough
    ground = w.ramp(w.math('ADD', z, w.math('MULTIPLY', mm, .35)), .0, floor, mud, 0.); nz = w.n('SeparateXYZ'); w.link(w.n('NewGeometry').outputs['Normal'], nz.inputs[0]); dust = w.math('MULTIPLY', w.ramp(w.math('ADD', nz.outputs[2], w.math('MULTIPLY', mm, 1.6)), .45, 1.25), q.get('dust', .22))
    soil = w.math('MAXIMUM', w.math('MULTIPLY', grime, .86), w.math('MULTIPLY', run, rk)); col = w.mix(col, w.mix(rgb('17110c'), rgb('3a2413'), w.ramp(drip, .4, .7)), soil); light = w.math('MAXIMUM', dust, ground); col = w.mix(col, rgb('80694c'), light); soil = w.math('MAXIMUM', soil, light)
    metal = w.math('MULTIPLY', metal, w.math('SUBTRACT', 1., w.math('MULTIPLY', soil, .85))); rough = w.math('ADD', rough, w.math('MULTIPLY', soil, .34), clamp=True); rough = w.math('MAXIMUM', rough, .16)
    b1 = w.n('Bump'); b1.inputs['Strength'].default_value = 1; b1.inputs['Distance'].default_value = 1; w.link(w.math('ADD', high, drawn), b1.inputs['Height'])
    b = w.n('BsdfPrincipled'); w.link(col, b.inputs['Base Color']); w.link(metal, b.inputs['Metallic']); w.link(rough, b.inputs['Roughness']); w.link(b1.outputs[0], b.inputs['Normal']); o = w.n('OutputMaterial', name='OUT'); w.link(b.outputs[0], o.inputs[0])
    ao = w.n('AmbientOcclusion', samples=8); ao.inputs['Distance'].default_value = .30; orm = w.n('CombineColor'); w.link(w.math('ADD', w.math('MULTIPLY', ao.outputs['AO'], .85), .15), orm.inputs[0]); w.link(rough, orm.inputs[1]); w.link(metal, orm.inputs[2])
    for key_, source in (('base', col), ('orm', orm.outputs[0])): e = w.n('Emission', name=key_); w.link(source, e.inputs[0])
    b.name = 'normal'; w.n('TexImage', name='PICTURE'); return m
def stuffs(m, extra={}, **k):
    """Surfaces for everything that the machine is made of."""
    if not hasattr(m, 'size'): m.drawing()
    out = {}
    for n in dict.fromkeys(q['mat'] for q in m.parts):
        q = {**STUFF, **extra}[n]; out[n] = glow(f'{m.name}_{n}', q['tone'], q['glow'], q.get('dark')) if 'glow' in q else stuff(f'{m.name}_{n}', q, **k)
    return out
def clay(m): c = bpy.data.materials.new('clay'); c.use_nodes = True; b = c.node_tree.nodes['Principled BSDF']; b.inputs[0].default_value = (.42, .40, .37, 1); b.inputs['Roughness'].default_value = .5; return {q['mat']: c for q in m.parts}

# ---- pictures --------------------------------------------------------------------------------------------------------------
def pack(o, margin=.0014):
    """Lays all patterns, which are in metres, side by side on the picture."""
    me = o.data; bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; d = np.empty(len(me.polygons)); me.attributes['dense'].data.foreach_get('value', d); per = np.repeat(d, [p.loop_total for p in me.polygons]); uv = np.empty(len(me.loops) * 2); me.uv_layers['UV'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2) * per[:, None]; me.uv_layers['UV'].data.foreach_set('uv', uv.ravel()); me.uv_layers.active = me.uv_layers['UV']
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=margin, shape_method='CONVEX'); bpy.ops.object.mode_set(mode='OBJECT')
    uv = np.empty(len(me.loops) * 2); me.uv_layers['UV'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2); assert uv.min() > -.01 and uv.max() < 1.01; a = w = 0.
    for p in me.polygons: q = uv[p.loop_start:p.loop_start + p.loop_total]; a += abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - q[:, 1] * np.roll(q[:, 0], -1))) / 2; w += p.area
    print(o.name, 'picture used %.0f%%' % (a * 100), 'mm per texel at 2048: %.2f' % (1000 * math.sqrt(w / a) / 2048), flush=True)
def drawn_on(objects, size=2048, samples=5):
    """Bakes each object's surfaces into one set of pictures. Lit glass keeps its plain surface."""
    sc = cycles(samples); sc.render.bake.margin = 6; sc.cycles.use_denoising = False; os.makedirs(OUT, exist_ok=True); done = {}
    for o in objects:
        t0 = time.time(); pack(o); print('packed', o.name, '%.0f s' % (time.time() - t0), flush=True); lit = [i for i, m in enumerate(o.data.materials) if 'PICTURE' not in m.node_tree.nodes]; images = {}
        for key_ in ('base', 'orm', 'normal'):
            i = images[key_] = bpy.data.images.new(f'{o.name}_{key_}', size, size, alpha=False); i.colorspace_settings.name = 'sRGB' if key_ == 'base' else 'Non-Color'
            for m in o.data.materials:
                t = m.node_tree
                if 'PICTURE' not in t.nodes: q = t.nodes.new('ShaderNodeTexImage'); q.name = 'DUMMY'; q.image = i; t.nodes.active = q; continue
                t.nodes['PICTURE'].image = i; t.nodes.active = t.nodes['PICTURE']; t.links.new(t.nodes[key_].outputs[0], t.nodes['OUT'].inputs[0])
            sc.cycles.samples = samples if key_ == 'normal' else max(1, samples // 2)
            bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.bake(type='NORMAL' if key_ == 'normal' else 'EMIT', use_clear=True)
            for m in o.data.materials:
                t = m.node_tree
                if 'PICTURE' in t.nodes: t.links.new(t.nodes['normal'].outputs[0], t.nodes['OUT'].inputs[0])
                else: t.nodes.remove(t.nodes['DUMMY'])
            print(' ', i.name, '%.0f s' % (time.time() - t0), flush=True); path = f'{OUT}/{i.name}.webp'; sc.render.image_settings.file_format = 'WEBP'; sc.render.image_settings.quality = 93; i.filepath_raw = path; i.file_format = 'WEBP'; i.save(quality=93); i.source = 'FILE'; i.filepath = path; i.reload(); i.pack(); os.remove(path)
        done[o] = (images, lit); print('baked', o.name, '%.0f s' % (time.time() - t0), flush=True)
    for o, (images, lit) in done.items():
        me = o.data; m = bpy.data.materials.new(o.name); m.use_nodes = True; t = m.node_tree; b = t.nodes['Principled BSDF']; pic = {}
        for key_, i in images.items(): pic[key_] = t.nodes.new('ShaderNodeTexImage'); pic[key_].image = i
        t.links.new(pic['base'].outputs[0], b.inputs['Base Color']); q = t.nodes.new('ShaderNodeSeparateColor'); t.links.new(pic['orm'].outputs[0], q.inputs[0]); t.links.new(q.outputs[1], b.inputs['Roughness']); t.links.new(q.outputs[2], b.inputs['Metallic']); n = t.nodes.new('ShaderNodeNormalMap'); t.links.new(pic['normal'].outputs[0], n.inputs['Color']); t.links.new(n.outputs[0], b.inputs['Normal'])
        g = bpy.data.node_groups.get('glTF Material Output') or bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
        if not g.interface.items_tree: g.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
        k = t.nodes.new('ShaderNodeGroup'); k.node_tree = g; t.links.new(q.outputs[0], k.inputs[0]); keep = [me.materials[i] for i in lit]; ids = np.empty(len(me.polygons), int); me.polygons.foreach_get('material_index', ids); new = np.zeros(len(ids), int)
        for j, i in enumerate(lit): new[ids == i] = j + 1
        me.materials.clear(); [me.materials.append(x) for x in [m, *keep]]; me.polygons.foreach_set('material_index', new); me.uv_layers.remove(me.uv_layers['draw'])
        for a in ('dense', 'own', 'rest'): me.attributes.remove(me.attributes[a])

def look(path, at, deg, far, high, size=(700, 900), lens=60, samples=20, ortho=None, cut=False):
    """deg 0 sees the side that looks along -Y, 180 the one along +Y, 90 the one along +X. ortho with a pitch of 30 degrees is the view of the original."""
    sc = cycles(samples); sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = size; c = bpy.data.cameras.new('c'); c.lens = lens; o = bpy.data.objects.new('c', c); bpy.context.collection.objects.link(o); t = math.radians(deg); at = Vector(at)
    if ortho: c.type = 'ORTHO'; c.ortho_scale = ortho; p = math.radians(30); eye = at + Vector((math.sin(t) * math.cos(p), -math.cos(t) * math.cos(p), math.sin(p))) * 12
    else: eye = Vector((at[0] + far * math.sin(t), at[1] - far * math.cos(t), high))
    sc.render.film_transparent = cut; sc.render.image_settings.color_mode = 'RGBA' if cut else 'RGB'
    for q in bpy.data.objects:
        if q.name.startswith('floor'): q.hide_render = cut
        if q.name.startswith('sun') and cut: q.rotation_euler = [math.radians(a) for a in ((42, 0, deg - 38) if q.data.energy > 2 else (65, 0, deg + 100))]
    o.location = eye; o.rotation_euler = (at - eye).to_track_quat('-Z', 'Y').to_euler(); sc.camera = o; sc.render.filepath = path; sc.render.image_settings.file_format = 'PNG' if path.endswith('png') else 'JPEG'; sc.render.image_settings.quality = 92; bpy.ops.render.render(write_still=True); bpy.data.objects.remove(o)
def stage(front=1):
    """Daylight in which bare metal has something to mirror: a sky that is lighter above and has a dark ground. front: +1 if the machine looks along +Y."""
    sc = bpy.context.scene; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; t = w.node_tree; g = t.nodes.new('ShaderNodeTexGradient'); c = t.nodes.new('ShaderNodeTexCoord'); m = t.nodes.new('ShaderNodeMapping'); m.inputs['Rotation'].default_value = (0, math.radians(90), 0); r = t.nodes.new('ShaderNodeValToRGB')
    sepz = t.nodes.new('ShaderNodeSeparateXYZ'); t.links.new(c.outputs['Generated'], sepz.inputs[0]); mr = t.nodes.new('ShaderNodeMapRange'); mr.inputs[1].default_value = -1; mr.inputs[2].default_value = 1; t.links.new(sepz.outputs[2], mr.inputs[0]); t.links.new(mr.outputs[0], r.inputs[0]); e = r.color_ramp.elements; e[0].position = .46; e[0].color = (.09, .07, .055, 1); e[1].position = 1.; e[1].color = (.38, .47, .62, 1); q = e.new(.52); q.color = (.80, .76, .68, 1); q = e.new(.66); q.color = (.55, .60, .66, 1); t.links.new(r.outputs[0], t.nodes['Background'].inputs[0]); t.nodes['Background'].inputs[1].default_value = .75
    for rot, power, col, angle in (((48, 0, 145 if front > 0 else -35), 3.9, (1, .93, .82), .03), ((62, 0, -110 if front > 0 else 70), .9, (.75, .85, 1), .6)): l = bpy.data.lights.new('sun', 'SUN'); l.energy = power; l.color = col; l.angle = angle; o = bpy.data.objects.new('sun', l); o.rotation_euler = [math.radians(a) for a in rot]; bpy.context.collection.objects.link(o)
    me = bpy.data.meshes.new('floor'); me.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)]); o = bpy.data.objects.new('floor', me); bpy.context.collection.objects.link(o); m = bpy.data.materials.new('floor'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs[0].default_value = (.16, .13, .10, 1); b.inputs['Roughness'].default_value = .95; me.materials.append(m)
def clean():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def beside(files, out, high=900):
    """Several pictures in one row, all equally high."""
    got = []
    for n in files:
        i = bpy.data.images.load(n); w, h = i.size; a = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(a); a = a.reshape(h, w, 4)
        if h != high: y = (np.arange(high) * h / high).astype(int); x = (np.arange(int(w * high / h)) * h / high).astype(int); a = a[y][:, x]
        got.append(a); bpy.data.images.remove(i)
    a = np.concatenate(got, 1); i = bpy.data.images.new('row', a.shape[1], a.shape[0]); i.pixels.foreach_set(a.ravel()); i.filepath_raw = out; i.file_format = 'PNG' if out.endswith('png') else 'JPEG'; i.save()

def posed(o, M, offset=(0, 0, 0)):
    """A copy of a finished mesh whose points follow bones moved to M."""
    me = o.data.copy(); q = bpy.data.objects.new(o.name + '_posed', me); bpy.context.collection.objects.link(q); n = len(me.vertices); v = np.empty(n * 3); me.vertices.foreach_get('co', v); h = np.c_[v.reshape(-1, 3), np.ones(n)]; out = np.zeros((n, 3)); all_ = {g.index: (h @ M[g.name].T)[:, :3] for g in o.vertex_groups if g.name in M}
    for i, p in enumerate(me.vertices): t = sum(g.weight for g in p.groups); out[i] = sum(all_[g.group][i] * g.weight for g in p.groups) / t
    me.vertices.foreach_set('co', (out + np.array(offset)).ravel()); me.update(); return q
def deliver(arm, objects, name, moves=True):
    """The model for the game and the file to go on working in."""
    bpy.context.scene.render.fps = 30      # the clips are counted in thirtieths of a second
    for o in list(bpy.data.objects):
        if o is not arm and o not in objects: bpy.data.objects.remove(o)
    glb = f'{ROOT}/runtime/assets/tactics/robots/{name}.glb'; blend = f'{ROOT}/art/tactics/robots/{name}.blend'; [os.makedirs(os.path.dirname(p), exist_ok=True) for p in (glb, blend)]
    bpy.data.orphans_purge(do_recursive=True); bpy.ops.object.select_all(action='SELECT'); bpy.context.view_layer.objects.active = arm; bpy.context.preferences.filepaths.save_version = 0; bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True); tracks = arm.animation_data.nla_tracks if moves and arm.animation_data else ()
    for t in tracks: t.mute = False
    bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', use_selection=True, export_yup=True, export_tangents=True, export_animations=moves, export_animation_mode='NLA_TRACKS', export_force_sampling=True, export_frame_step=1, export_image_format='WEBP', export_image_quality=92, export_skins=True, export_influence_nb=4, export_apply=False)
    print(name, os.path.getsize(glb) // 1024, 'KB')

# ---- folded plates and tracks ----------------------------------------------------------------------------------------------
def bent(line, r=.02, n=3):
    """A line of places with its corners rounded; returns a function of 0 to 1 along it, and its length."""
    p = [np.array(q, float) for q in line]; out = [p[0]]
    for a, b, c in zip(p, p[1:], p[2:]):
        u, v = a - b, c - b; k = min(r, np.linalg.norm(u) * .45, np.linalg.norm(v) * .45); s, e = b + u / np.linalg.norm(u) * k, b + v / np.linalg.norm(v) * k; out += [(1 - t) ** 2 * s + 2 * t * (1 - t) * b + t * t * e for t in np.linspace(0, 1, n + 1)]
    q = np.array(out + [p[-1]]); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; return (lambda t: np.stack([np.interp(np.asarray(t) * L[-1], L, q[:, i]) for i in range(q.shape[1])], -1)), float(L[-1])
def folded(m, line, across, mat, bone, draw, seed, r=.02, wide=None, rows=None, cols=16, thick=.010, puff=.0, centre=None, at=None, px=None, atlas='upper', dense=1.):
    """A plate folded along a line of places (its middle), reaching half of across to each side; wide(t) narrows it."""
    f, L = bent(line, r); a = np.array(across, float); W = np.linalg.norm(a); g = lambda t, s: f(np.clip(t, 0, 1)) + ((np.asarray(s) - .5) * (wide(t) if wide else 1.))[..., None] * a; c = m.chart(L, W, draw, seed, px)
    m.sheet(g, mat, bone, rows or max(8, int(L / .028)), cols, c, thick, centre=centre, at=at, atlas=atlas, dense=dense); return g
class Track:
    """A belt of links round some wheels [(y, z, r)], each link on a bone of its own, so that it truly runs."""
    def __init__(s, name, x, wide, wheels, pitch, lift=.02):
        s.name, s.x, s.wide = name, x, wide; a = np.linspace(0, 2 * np.pi, 72, endpoint=False); p = np.concatenate([np.c_[y + (r + lift) * np.cos(a), z + (r + lift) * np.sin(a)] for y, z, r in wheels]); p = p[np.lexsort((p[:, 1], p[:, 0]))]
        def half(q):
            h = []
            for c in q:
                while len(h) > 1 and np.cross(h[-1] - h[-2], c - h[-2]) <= 1e-12: h.pop()
                h.append(c)
            return h
        h = np.array(half(p)[:-1] + half(p[::-1])[:-1]); h = np.r_[h, h[:1]]; s.L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(h, axis=0), axis=1))]; s.h = h; s.n = int(round(s.L[-1] / pitch)); s.p = s.L[-1] / s.n; s.wheels = wheels
        w = np.linspace(0, s.L[-1], 721); q = s.place(w); d = s.place(w + .02) - s.place(w - .02); s.ang = np.unwrap(np.arctan2(d[:, 1], d[:, 0])); s.w = w
    def place(s, w): w = np.mod(w, s.L[-1]); return np.stack([np.interp(w, s.L, s.h[:, i]) for i in (0, 1)], -1)
    def angle(s, w): k = np.floor(w / s.L[-1]); return np.interp(w - k * s.L[-1], s.w, s.ang) + k * 2 * np.pi
    def joints(s, parent='hips'): return {f'{s.name}_{i}': (parent, (s.x, *s.place(i * s.p))) for i in range(s.n)}
    def moves(s, links, t):
        """Turns and steps of all links when the belt has run t of so many links; at t = 1 each stands where another stood."""
        T, S = {}, {}
        for i in range(s.n):
            a, b = i * s.p, (i + links * t) * s.p; d = s.place(b) - s.place(a); T[f'{s.name}_{i}'] = (math.degrees(s.angle(b) - s.angle(a)), 0, 0); S[f'{s.name}_{i}'] = (0, float(d[0]), float(d[1]))
        return T, S
    def build(s, m, link, atlas='upper'):
        """link(m, bone, at, i) makes one link: local Y runs along the belt, Z outwards."""
        for i in range(s.n): y, z = s.place(i * s.p); a = float(s.angle(i * s.p)); M = np.eye(4); M[:3, 1] = 0, math.cos(a), math.sin(a); M[:3, 2] = 0, math.sin(a), -math.cos(a); M[:3, 0] = np.cross(M[:3, 1], M[:3, 2]); M[:3, 3] = s.x, y, z; link(m, f'{s.name}_{i}', M, i)
def together(*pairs):
    T, S = {}, {}
    for t, s in pairs: T.update(t); S.update(s)
    return T, S

# ---- walking machines ------------------------------------------------------------------------------------------------------
def basis(a, n): a = Vector(a).normalized(); n = Vector(n); n = (n - a * n.dot(a)).normalized(); b = n.cross(a); return Matrix((a, b, n)).transposed()
class Walker(Mover):
    """Any number of legs of two joints. legs: {name: (upper bone, lower bone, place of the foot at rest)}; feet: {name: where it stands, as a step from its place at rest}.
    A leg that feet does not name hangs on the body and follows its turns."""
    def __init__(s, arm, joints, legs, moving=('hips',), level=None): super().__init__(arm, joints); s.legs = legs; s.moving = moving; s.level = level or {}
    def solve(s, turns, shift, feet):
        told = {b: q for b, q in turns.items() if q[0] == 'world'}; L = {b: s.euler(*(turns[b] if b in turns and b not in told else (0, 0, 0))) for b in s.j}; W = {}; P = {}; feet = feet or {}; owner = {q[0]: k for k, q in s.legs.items()}
        for b, (parent, _) in s.j.items():
            step = Vector(shift.get(b, (0, 0, 0)))
            if b in told: L[b] = Quaternion().slerp(W[parent].inverted() @ s.euler(*told[b][1]), told[b][2])      # ('world', turns, how much)
            if parent: W[b] = W[parent] @ L[b]; P[b] = P[parent] + W[parent] @ (s.rest[b] - s.rest[parent] + step)
            else: W[b] = L[b]; P[b] = s.rest[b] + step
            k = owner.get(b)
            if k in feet:
                a, c, foot = s.legs[k]; H, K, F = s.rest[a], s.rest[c], Vector(foot); l1, l2 = (K - H).length, (F - K).length; goal = F + Vector(feet[k]); d = goal - P[a]; far = min(max(d.length, abs(l1 - l2) * 1.02), (l1 + l2) * .9995); d.normalize(); n0 = (K - H).cross(F - H).normalized(); n = W[parent] @ n0 if parent else n0; n = (n - d * n.dot(d)).normalized(); u = d.cross(n)
                if u.dot(W[parent] @ (K - H) if parent else K - H) < 0 and (K - H).normalized().dot((F - H).normalized()) < .99: pass
                ca = (l1 * l1 + far * far - l2 * l2) / (2 * l1 * far); al = math.acos(min(1, max(-1, ca))); best = None
                for q in (u, -u):
                    k1 = (d * math.cos(al) + q * math.sin(al)); m = k1.cross(d)
                    if m.dot(n) > 0: best = k1
                k1 = best if best is not None else d; knee = P[a] + k1 * l1; low = P[a] + d * far - knee; WA = basis(k1, n) @ basis(K - H, n0).transposed(); WB = basis(low, n) @ basis(F - K, n0).transposed(); L[a] = W[parent].inverted() @ WA.to_quaternion() if parent else WA.to_quaternion(); W[a] = WA.to_quaternion(); s.want = getattr(s, 'want', {}); s.want[c] = WB.to_quaternion()
            for k2, q in s.legs.items():
                if q[1] == b and k2 in feet: W[b] = s.want[b]; L[b] = W[s.j[b][0]].inverted() @ W[b]
            if b in s.level and s.level[b] in feet: W[b] = L[b]; L[b] = W[parent].inverted() @ W[b]      # a foot stays flat on the ground
        return L, P
def lowest(objects):
    """The lowest place of the machine as it stands now."""
    z = 9.; g = bpy.context.evaluated_depsgraph_get()
    for o in objects: e = o.evaluated_get(g); me = e.to_mesh(); v = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', v); z = min(z, v[2::3].min()); e.to_mesh_clear()
    return float(z)
def settle(mv, objs, pose, parts, start=2., n=40):
    """Carries a motion by the ground: the body by its own lowest place, and each piece that has come off (bone: how much, by time) by the lowest of its own."""
    under = {b: b for b in parts}
    for b, (parent, _) in mv.j.items():
        if b not in under and parent in under: under[b] = under[parent]
    owner = []
    for o in objs:
        names = {g.index: under.get(g.name, '') for g in o.vertex_groups}; owner.append(np.array([names[max(v.groups, key=lambda g: g.weight).group] for v in o.data.vertices]))
    T = np.linspace(0, 1, n + 1); up = []; off = {b: [] for b in parts}
    for t in T:
        turns, shift, feet = pose(t); mv.show(turns, shift, feet); g = bpy.context.evaluated_depsgraph_get(); low = {}
        for o, w in zip(objs, owner):
            e = o.evaluated_get(g); me = e.to_mesh(); v = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', v); z = v[2::3]; e.to_mesh_clear()
            for k in ('', *parts):
                if (w == k).any(): low[k] = min(low.get(k, 9.), float(z[w == k].min()))
        u = -low[''] if t >= start else max(-low[''], 0); up.append(u); L, _ = mv.solve(turns, shift, feet); W = {}
        for b, (parent, _) in mv.j.items(): W[b] = W[parent] @ L[b] if parent else L[b]
        for b, much in parts.items(): k = much(t); d = -(low[b] + u); d = d * k if d < 0 else d * min(1, k * 4); off[b].append(tuple(W[mv.j[b][0]].inverted() @ Vector((0, 0, d))))
    mv.clear(); off = {b: np.array(q) for b, q in off.items()}; up = np.array(up)
    def carried(t):
        a, shift, feet = pose(t); shift = dict(shift); x = shift.get('hips', (0, 0, 0)); shift['hips'] = (x[0], x[1], x[2] + float(np.interp(t, T, up)))
        for b, q in off.items(): y = shift.get(b, (0, 0, 0)); shift[b] = tuple(y[i] + float(np.interp(t, T, q[:, i])) for i in range(3))
        return a, shift, feet
    return carried
def wave(t, k=1, p=0.): return math.sin(2 * math.pi * (k * t + p))
def finish(m, name, joints, legs, moves, extra, views, sprite, at, wide, moving=('hips',), mud=.35, floor=.25, size=2048, eye=None, what='clay', pose=None, level=None, muzzle=None):
    """The way from a machine to pictures and files. moves(mover, objects) makes the clips; views: angles in the order of the original's directions."""
    clean(); count(m); lo = np.min([q['v'].min(0) for q in m.parts], 0); hi = np.max([q['v'].max(0) for q in m.parts], 0); print('from', lo.round(3), 'to', hi.round(3), flush=True); stage(-1)
    joints = {b: (p, tuple(float(x) for x in q)) for b, (p, q) in joints.items()}; arm = rig(name, joints); mats = clay(m) if what == 'clay' else stuffs(m, extra, mud=mud, floor=floor); made = assemble(m, mats, arm=arm); objs = list(made.values()); mover = Walker(arm, joints, legs, moving, level)
    if what != 'clay':      # drawn first, seen after: quicker, and what is seen is what the game gets
        for o in bpy.data.objects:
            if o.name.startswith('floor'): o.hide_render = True
        drawn_on(objs, size if what == 'bake' else 1024, 5 if what == 'bake' else 2)
    moves(mover, objs); eye = eye or (at, 32, wide * 1.7, at[2] + wide * .42, 62)
    if pose: mover.show(*pose)
    for n, d in zip('abc', views): look(f'{OUT}/{name}_{n}.png', at, d, 0, 0, (900, 900), 60, 12 if what == 'clay' else 24, wide * 1.25, True)
    look(f'{OUT}/{name}_e.png', eye[0], eye[1], eye[2], eye[3], (900, 960), eye[4], 16 if what == 'clay' else 32); mover.clear(); tracks = [t.name for t in arm.animation_data.nla_tracks]
    if what != 'colour':      # a strip of every motion: is it alive, does anything come apart
        shots = []
        for t in [t for t in tracks if t not in ('idle', 'turn', 'hit') or what == 'bake']:
            act = bpy.data.actions[t]; arm.animation_data.action = act; a, b = act.frame_range; [setattr(q, 'mute', True) for q in arm.animation_data.nla_tracks]
            if act.slots: arm.animation_data.action_slot = act.slots[0]
            for i in range(5): bpy.context.scene.frame_set(int(a + (b - a) * i / (4 if t in ('death', 'attack', 'hit') else 5))); f = f'{OUT}/{name}_{t}{i}.png'; span = max(hi[2], hi[0] - lo[0], hi[1] - lo[1]); look(f, (at[0], at[1], max(hi[2], .1) * .42), 40, span * 2.6, span * 1.0, (360, 300), 60, 4); shots.append(f)
        arm.animation_data.action = None; mover.clear(); bpy.context.scene.frame_set(0); rows = []
        for t in tracks:
            if not any(f'_{t}' in os.path.basename(f) for f in shots): continue
            beside([f for f in shots if f'_{t}' in os.path.basename(f)], f'{OUT}/{name}_row_{t}.png', 300); rows.append(f'{OUT}/{name}_row_{t}.png')
        got = []
        for f in rows: i = bpy.data.images.load(f); w, h = i.size; a = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(a); got.append(a.reshape(h, w, 4))
        a = np.concatenate(got[::-1], 0); i = bpy.data.images.new('all', a.shape[1], a.shape[0]); i.pixels.foreach_set(a.ravel()); i.filepath_raw = f'{OUT}/{name}_moves.jpg'; i.file_format = 'JPEG'; i.save(); [os.remove(f) for f in shots + rows if os.path.exists(f)]
    if what == 'bake':
        if muzzle:      # where the shots leave: an empty that rides on its bone
            e = bpy.data.objects.new('muzzle', None); e.empty_display_size = .05; bpy.context.collection.objects.link(e); e.parent = arm; e.parent_type = 'BONE'; e.parent_bone = muzzle[0]; bpy.context.view_layer.update(); e.matrix_world = Matrix.Translation(muzzle[1]) @ e.matrix_world.to_3x3().to_4x4(); objs = objs + [e]
        deliver(arm, objs, name)
