"""The elder's tent from within: bent poles under sewn hides, light through the smoke hole, a life's belongings along the wall.

    blender -b -P film_elder_tent.py [-- look [front,close]]

Whoever comes in walks along +Y here, which is -Z in the game: from the door at y -3 to the seat at y 1.5.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
from surfaces import *
from tiles import *
from bones import *
from small_things import *
from places import *

NAME = 'film_elder_tent'
FIRE = np.array([1.5, .4])          # the middle of the fire ring
DOOR = 2.12                         # how high the way in is
STICKS, FRONT = 13, -math.pi / 2
r = np.random.default_rng(12)


# ------------------------------------------------------------------------------------------------ the sheet
def reach(z): return np.interp(z, [-1, 0, .6, 1.1, 1.6, 2.0, 2.4, 2.8, 3.1, 3.35, 3.6, 5], [3.05, 3.02, 2.97, 2.87, 2.63, 2.30, 1.84, 1.28, .84, .52, .34, .2])


def corner(g):
    """Flat between one pole and the next."""
    h = math.pi / STICKS; return math.cos(h) / np.cos((g - FRONT) % (2 * h) - h)


def dome(p):
    """Negative beneath the hides, the way in left out."""
    x, y, z = p.T; g = np.arctan2(y, x); rr = np.hypot(x, y); k = np.abs(((g - FRONT) / (2 * math.pi / STICKS)) % 1 - .5) * 2; R = reach(z) * (corner(g) * .7 + .3); d = (rr - R) * np.interp(z, [0, 1.2, 2, 3], [.99, .92, .75, .6]); return d + .050 * (1 - k * k) * step(.1, 1.2, z) * step(3.3, 2.5, z) + .014 * noise(np.stack([g * 9, z * 1.2, z * 0], 1).astype(np.float32), 4) + .010 * noise(p * 1.7, 8)


def under(p):
    x, y, z = p.T; hood = np.maximum(np.maximum(np.abs(x) - .93 - .012 * np.sin(z * 7), -3.03 - y), np.maximum(z - 2.30 + .30 * np.abs(x) ** 2, y + 1.3)); return blend(dome(p), hood + .010 * noise(p * 4, 3), .16)


def sheet():
    v, q = field_quads(under, (-3.3, -3.3, -.12), (3.3, 3.3, 3.62), .046); m = v[q].mean(1); g = np.arctan2(m[:, 1], m[:, 0]); keep = (m[:, 2] > -.07) & (m[:, 2] < 3.36 + .05 * np.sin(g * 5) + .03 * np.sin(g * 11)) & ~((m[:, 1] < -2.93) & (np.abs(m[:, 0]) < .80) & (m[:, 2] < DOOR + .03)); q = q[keep]
    n = np.cross(v[q[:, 1]] - v[q[:, 0]], v[q[:, 2]] - v[q[:, 0]]); out_ = gradient(under, v[q].mean(1)[::200], .02)
    if (n[::200] * out_).sum() > 0: q = q[:, ::-1]          # it is seen from within
    # Its rims are cut clean: round the smoke hole, and round the way in.
    e = np.sort(np.concatenate([q[:, [k, (k + 1) % 4]] for k in range(4)]), 1); e, many = np.unique(e, axis=0, return_counts=True); rim = np.unique(e[many == 1]); p = v[rim]; g = np.arctan2(p[:, 1], p[:, 0]); top = p[:, 2] > 3.; door = (p[:, 1] < -2.6) & (np.abs(p[:, 0]) < .95) & ~top; low = door & (p[:, 2] < DOOR - .03)
    p = np.where(top[:, None], np.stack([.485 * np.cos(g), .485 * np.sin(g), np.full(len(g), 3.315)], 1), p); p[low, 0] = np.sign(p[low, 0]) * .835; p[door & ~low, 2] = DOOR + .06; v[rim] = p
    lv, lf = fewer(v, q, 4600); p = Part(lv, lf, STUFF['hide']); p.n = -gradient(under, lv, .02); t = lv[lf]; g = np.arctan2(t[..., 1], t[..., 0]); g = np.where(np.abs(g - g[:, :1]) > math.pi, g - np.sign(g) * 2 * math.pi, g); zs = np.linspace(-1, 4, 400); run = np.r_[0, np.cumsum(np.hypot(np.diff(reach(zs)), np.diff(zs)))]; uv = np.stack([g / (2 * math.pi) * 10, np.interp(t[..., 2], zs, run) / HIDE_M], -1); m = t.mean(1); hood = (np.abs(m[:, 0]) < .97) & (m[:, 1] < -1.3) & (m[:, 2] > 1.95) & (np.hypot(m[:, 0], m[:, 1]) > reach(m[:, 2]) + .06); uv[hood] = np.stack([t[hood][..., 0], t[hood][..., 1]], -1) / HIDE_M + .31; p.uv = uv.reshape(-1, 2); return p


tie = lambda *a: bound(*a[:4], *a[4:], steps=6, sides=3)


def on_wall(g, z):
    """Where the wall stands, seen from the middle at this angle and height."""
    a, b = reach(z) * .6, reach(z) * 1.08; way = np.stack([np.cos(g), np.sin(g)], 1)
    for _ in range(16): m = (a + b) / 2; low = dome(np.c_[way * m[:, None], z].astype(np.float32)) < 0; a, b = np.where(low, m, a), np.where(low, b, m)
    return np.c_[way * a[:, None], z]


ZS = np.linspace(-.2, 3.6, 500); RUN = np.r_[0, np.cumsum(np.hypot(np.diff(reach(ZS)), np.diff(ZS)))]; RUN -= np.interp(0, ZS, RUN)          # height measured along the wall


class Skin:
    """One flayed skin laid on the wall: its middle, how it is turned, and how far it stands off, its lower edge over the row beneath."""
    def __init__(self, kind, g, up, turn, size, patch=False): self.patch = patch; self.kind, self.g, self.up, self.turn, self.size, self.tone = kind, g, up, turn, size, r.random(); self.R = reach(np.interp(up, RUN, ZS))
    def world(self, a, b): c, s = math.cos(self.turn), math.sin(self.turn); u, w = (a * c - b * s) * self.size, (a * s + b * c) * self.size; z = np.interp(self.up + w, RUN, ZS); return self.g + u / (.5 * self.R + .5 * reach(z)), z
    def local(self, g, z): w = np.interp(z, ZS, RUN) - self.up; u = ((g - self.g + math.pi) % (2 * math.pi) - math.pi) * (.5 * self.R + .5 * reach(z)); c, s = math.cos(self.turn), math.sin(self.turn); return (u * c + w * s) / self.size, (-u * s + w * c) / self.size
    def off(self, g, z): w = np.interp(z, ZS, RUN) - self.up; u = ((g - self.g + math.pi) % (2 * math.pi) - math.pi) * self.R; return .006 + 0 * u if self.patch else .034 - .017 * np.clip(w / .60, -1, 1) + .008 * np.clip(u / .60, -1, 1)
    def covers(self, g, z, within=0.): a, b = self.local(g, z); return np.hypot(a, b) < skin_edge(self.kind, np.arctan2(b, a)) - within / self.size


def height_at(skins, g, z):
    """The outermost skin at these places, and how far its face stands off the wall."""
    top, who = np.zeros(len(g)), np.full(len(g), -1)
    for i, k in enumerate(skins): h = np.where(k.covers(g, z), k.off(g, z), -1); who = np.where(h > top, i, who); top = np.maximum(top, h)
    return top, who


def in_door(p): return (np.abs(p[:, 0]) < .93) & (p[:, 1] < -1.2) & (p[:, 2] < 2.42)


def skins():
    """Whole skins lapped like shingles from the ground up, crosses of thong wherever one lies over the next, and what was painted by the door."""
    from mathutils import geometry
    hung = []
    for row, (up, many, size) in enumerate(((.52, 14, 1.16), (1.36, 13, 1.17), (2.20, 11, 1.12), (2.98, 8, 1.0), (3.62, 6, .80))):
        for i in range(many): kind = int(r.choice([0, 1, 2, 3], p=[.28, .28, .24, .20])); hung.append(Skin(kind, FRONT + (i + .5 * (row % 2) + .5 + r.uniform(-.09, .09)) * 2 * math.pi / many, up + r.uniform(-.05, .05), r.uniform(-.16, .16) + (math.pi if r.random() < .4 else 0), size * r.uniform(.94, 1.08)))
    # Mended: wherever daylight would show between them, a smaller skin is sewn in behind.
    g, up = np.meshgrid(np.linspace(-math.pi, math.pi, 200, endpoint=False), np.linspace(.03, 4.05, 58)); g, z = g.ravel(), np.interp(up.ravel(), RUN, ZS); wall = np.stack([reach(z) * np.cos(g), reach(z) * np.sin(g), z], 1); bare = (z < 3.3) & ~((np.abs(wall[:, 0]) < .99) & (wall[:, 1] < -1.2) & (z < 2.45)); up = up.ravel()
    for k in hung: bare &= ~k.covers(g, z, .035)
    for _ in range(40):
        if not bare.any(): break
        i = np.flatnonzero(bare); near = np.linalg.norm(wall[i][:, None] - wall[i][None], axis=2) < .36; best = near[near.sum(1).argmax()]; c = wall[i][best].mean(0); k = Skin(int(r.integers(3)), math.atan2(c[1], c[0]), np.interp(c[2], ZS, RUN), r.uniform(0, 6.3), .74 if best.sum() > 14 else .56, True); hung.append(k); bare &= ~k.covers(g, z, .02)
    print('still bare', bare.sum(), flush=True); out, V, F, U = [], [], [], []
    for index, k in enumerate(hung):
        m = 24 if k.patch else 44; a = np.arange(720) / 720 * 2 * math.pi; e = skin_edge(k.kind, a); a = a[thinned(np.stack([np.cos(a) * e, np.sin(a) * e], 1), m)]; e = skin_edge(k.kind, a); rim = np.stack([np.cos(a) * e, np.sin(a) * e], 1); s = .26 if k.patch else .215; q = np.stack(np.meshgrid(np.arange(-1, 1, s), np.arange(-1, 1, s)), -1).reshape(-1, 2); q[:, 0] += s / 2 * (np.round((q[:, 1] + 1) / s) % 2); rr = np.hypot(*q.T); q = q[rr < skin_edge(k.kind, np.arctan2(q[:, 1], q[:, 0])) - .06]; pts = np.concatenate([rim, q]); done = geometry.delaunay_2d_cdt([Vector(p) for p in pts], [(i, (i + 1) % m) for i in range(m)], [], 1, 1e-6); flat = np.array([tuple(p) for p in done[0]]); f = np.array(done[2]); g, z = k.world(*flat.T); z = np.clip(z, -.06, 3.33); v = on_wall(g, z); n = np.stack([np.cos(g) * .82, np.sin(g) * .82, np.full(len(g), .57)], 1); edge = np.hypot(*flat.T) > skin_edge(k.kind, np.arctan2(flat[:, 1], flat[:, 0])) - .01
        v = v - n * (k.off(g, z) - .005 * edge)[:, None]; mid = v[f].mean(1); flatz = np.ptp(z[f], axis=1) < 1e-6; inn = in_door(v); f = f[~inn[f].all(1) & ~flatz]
        if len(f) == 0: continue
        beside = inn & (.93 - np.abs(v[:, 0]) < 2.42 - v[:, 2]); over = inn & ~beside; g = np.where(beside, np.arctan2(v[:, 1], np.sign(v[:, 0]) * .93), g); z = np.where(over, 2.42, z); w = on_wall(g[inn], z[inn]) - n[inn] * k.off(g[inn], z[inn])[:, None]; v[inn] = w; v[beside, 0] = np.sign(v[beside, 0]) * .93          # turned in round the way in
        c = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); wrong = (c * n[f[:, 0]]).sum(1) > 0; f[wrong] = f[wrong][:, ::-1]; p = Part(v, f, STUFF['skins'], extra=np.full(len(v), .02 + .9 * k.tone)); uv = np.stack([(k.kind % 2 + .5 + flat[:, 0] / SKIN) / 2, 1 - (k.kind // 2 + .5 - flat[:, 1] / SKIN) / 2], 1); p.uv = uv[f].reshape(-1, 2); out.append(p)
        if k.patch: continue
        # Crosses of thong along what lies on top.
        fine = np.arange(720) / 720 * 2 * math.pi; e = skin_edge(k.kind, fine); line = np.stack([np.cos(fine) * e, np.sin(fine) * e], 1); run = np.r_[0, np.cumsum(length(np.diff(line, axis=0)))] * k.size
        for s in np.arange(.03, run[-1], .112):
            i = int(np.searchsorted(run, s)) % 720; c = line[i]; t = line[(i + 3) % 720] - line[i - 3]; t /= length(t); nn = np.array([-t[1], t[0]]); mid = c + nn * .006; g, z = k.world(*mid[:, None]); p0 = on_wall(g, z); top, who = height_at([x for x in hung if x is not k], g, z)
            if z[0] < .05 or z[0] > 3.25 or in_door(p0 * [1 / 1.04, 1, 1 / 1.02])[0] or top[0] > k.off(g, z)[0]: continue
            for w in (-1, 1):
                ends = np.stack([mid + nn * .036 * j + t * w * j * .021 for j in (-1, 0, 1)]); g, z = k.world(*ends.T); h, _ = height_at(hung, g, z); p = on_wall(g, z); n = np.stack([np.cos(g) * .82, np.sin(g) * .82, np.full(3, .57)], 1); h[1] = max(h[0], h[1], h[2]); p = p - n * (h + [.001, .004, .001])[:, None]; d = p[2] - p[0]; side = np.cross(d, n[1]); side = side / length(side) * .0072; j = len(V); V += [p[0] - side * .8, p[0] + side * .8, p[1] - side - n[1] * .0045, p[1] + side - n[1] * .0045, p[2] - side * .8, p[2] + side * .8]; F += [[j, j + 1, j + 3], [j, j + 3, j + 2], [j + 2, j + 3, j + 5], [j + 2, j + 5, j + 4]]; U += [(.012 + .012 * (q % 2), .02 + .016 * (q // 2)) for q in range(6)]
    V = np.array(V); F = np.array(F); c = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); m = V[F].mean(1); wrong = (c * m * [1, 1, 0]).sum(1) > 0; F[wrong] = F[wrong][:, ::-1]; laces = Part(V, F, STUFF['skins'], extra=np.full(len(V), .0)); laces.uv = np.array(U)[F].reshape(-1, 2); out.append(laces)
    # Painted by the door: hands, a spiral, a small sun. Each is a leaf that lies on the skins; box: its place in the picture.
    signs = []
    for g, z, wide, box in ((-28, 1.42, .66, (.53, .02, .99, .47)), (27, 1.50, .62, (.53, .53, .79, .80)), (47, 1.36, .52, (.53, .02, .74, .23)), (-50, 1.62, .42, (.76, .53, .97, .72)), (33, .86, .46, (.77, .77, .99, .98))):
        x, y = np.meshgrid(np.linspace(-.5, .5, 9), np.linspace(-.5, .5, 9)); x, y = x.ravel(), y.ravel(); tall = wide * (box[3] - box[1]) / (box[2] - box[0]); zz = z + y * tall * .85; gg = FRONT + math.radians(g) + x * wide / reach(z); h, _ = height_at(hung, gg, zz); H = h.reshape(9, 9); P = np.pad(H, 1, mode='edge'); h = np.max([P[a:a + 9, b:b + 9] for a in range(3) for b in range(3)], 0).ravel(); v = on_wall(gg, zz); n = np.stack([np.cos(gg) * .82, np.sin(gg) * .82, np.full(81, .57)], 1); v = v - n * (h + .018)[:, None]; f = grid_faces(9, 9); f = f if np.cross(v[f[0, 1]] - v[f[0, 0]], v[f[0, 2]] - v[f[0, 0]]) @ n[0] < 0 else f[:, ::-1]; p = Part(v, f, STUFF['signs'], extra=np.full(81, .3)); uv = np.stack([box[0] + (x + .5) * (box[2] - box[0]), box[1] + (y + .5) * (box[3] - box[1])], 1); p.uv = uv[f].reshape(-1, 2); signs.append(p)
    print('skins', len(hung), 'crosses', len(F) // 8, flush=True); return out, signs, hung


def straw():
    """Loose stalks on the floor, thickest by the wall."""
    V, F, U = [], [], []
    for _ in range(420):
        a, d = r.uniform(0, 6.28), 2.95 * r.random() ** .42; x, y = d * math.cos(a), d * math.sin(a)
        if np.hypot(x - FIRE[0], y - FIRE[1]) < .62 or (abs(x) < 1.02 and y < 2.3): continue
        g = r.uniform(0, 6.28); l = r.uniform(.05, .16); e = np.array([math.cos(g), math.sin(g)]) * l / 2; s = np.array([-e[1], e[0]]) / l * 2 * r.uniform(.0012, .0024); j = len(V)
        for q, w in ((-1, -1), (-1, 1), (1, 1), (1, -1)): p = np.array([x, y]) + e * q + s * w; V.append((*p, lie1(*p) + .004 + .004 * (q > 0)))
        F.append([j, j + 1, j + 2, j + 3]); U += [(.022 + .01 * r.random(), .03 + .03 * r.random())] * 4
    V = np.array(V); F = [f if np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]])[2] > 0 else f[::-1] for f in F]; p = Part(V, F, STUFF['skins'], extra=np.full(len(V), .0)); p.n = np.tile([0, 0, 1.], (len(V), 1)).astype(np.float32); p.uv = np.array(U)[np.array(F)].reshape(-1, 2); return p


def sticks():
    """Bent poles, tied to two hoops, and the frame of the way in."""
    out, ties = [], []; hemp = fibre('hemp', srgb('9a8055'), srgb('4c3a24')); inside_ = lambda g, z, back: np.array([math.cos(g), math.sin(g), 0]) * (reach(z) * corner(g + 1e-4) - back) + np.array([0, 0, z])
    for k in range(1, STICKS):
        g = FRONT + k * 2 * math.pi / STICKS; j = r.uniform(-.02, .02); w = r.uniform(.032, .043); path = [inside_(g + j, z, .055 + w) for z in (-.1, .5, 1.0, 1.5, 2.0, 2.5, 2.95, 3.25)]; c = np.array([math.cos(g + .35), math.sin(g + .35), 0]); path += [np.array([math.cos(g), math.sin(g), 0]) * .30 + np.array([0, 0, 3.52]), -c * r.uniform(.05, .22) + np.array([0, 0, 3.86 + r.uniform(-.08, .08)])]; out.append(timber(path, np.linspace(w * 1.1, w * .55, 13), 7, seed=k))
        for z, wide in ((1.52, .020), (2.62, .016)):
            if z < 2 and k in (1, STICKS - 1): continue
            ties.append(tie(inside_(g + j, z, .075 + w), np.array([-math.sin(g), math.cos(g), .5]), w + .020, .05, .0052, hemp))
    for z, back, w, a, b in ((1.52, .135, .020, .62, 2 * math.pi - .62), (2.62, .125, .016, 0, 2 * math.pi)): g = np.linspace(a, b, 34); out.append(timber([inside_(FRONT + x, z + .02 * math.sin(x * 4), back + .012 * math.sin(x * 7)) for x in g], np.full(60, w), 6, seed=20 + z))
    # Ring of twisted withies at the smoke hole, and the binding where the poles cross.
    g = np.linspace(0, 2 * math.pi, 40); [out.append(timber(np.stack([(.475 + .012 * np.cos(g * 6 + a)) * np.cos(g), (.475 + .012 * np.cos(g * 6 + a)) * np.sin(g), 3.30 + .014 * np.sin(g * 6 + a)], 1), np.full(50, .013), 5, seed=30 + a)) for a in (0, 2.1, 4.2)]; ties += [k for a in range(3) for k in rope(np.stack([(.235 - a * .015) * np.cos(g[:20] * 2.1), (.235 - a * .015) * np.sin(g[:20] * 2.1), 3.60 + .03 * a + .008 * np.sin(g[:20] * 9)], 1), .011, hemp, sides=4, gap=.05)]
    for s in (-1, 1): out.append(timber([(s * .86, -2.965, -.1), (s * .845, -2.96, 1.1), (s * .855, -2.965, 2.33)], np.linspace(.046, .038, 9), 9, seed=40 + s)); out.append(timber([(s * .84, -2.99, 2.17), (s * .74, -2.3, 2.12), (s * .56, -1.7, 2.32), (s * .40, -1.05, 2.72), (s * .24, -.55, 3.18)], np.linspace(.032, .022, 12), 7, seed=44 + s)); ties.append(tie((s * .85, -2.995, 2.19), (0, 0, 1), (.060, .075), .075, .0055, hemp))
    out.append(timber([(-1.06, -3.035, 2.185), (0, -3.03, 2.205), (1.07, -3.035, 2.18)], np.linspace(.036, .030, 9), 8, seed=50)); return out, ties


# ------------------------------------------------------------------------------------------------ underfoot
def lie(x, y): p = np.stack([np.asarray(x, np.float32), np.asarray(y, np.float32), np.zeros_like(np.asarray(x, np.float32))], 1); return .014 * fbm(p * 1.3, 3, 4) + .005 * fbm(p * 7, 3, 7)
def lie1(x, y): return float(lie(np.array([x]), np.array([y]))[0])


def soil():
    s = .16; g = np.arange(-3.52, 3.53, s); x, y = np.meshgrid(g, g); x, y = x.ravel(), y.ravel(); rr = np.hypot(x, y); z = lie(x, y) - .25 * step(3.1, 3.5, rr) + .035 * step(2.75, 3.0, rr); z = z - .05 * step(.34, .12, np.hypot(x - FIRE[0], y - FIRE[1])); f = grid_faces(len(g), len(g)); f = np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]]); m = np.hypot(x[f].mean(1), y[f].mean(1)) < 3.5; f = f[m]; f = f[:, ::-1] if np.cross([x[f[0, 1]] - x[f[0, 0]], y[f[0, 1]] - y[f[0, 0]], 0], [x[f[0, 2]] - x[f[0, 0]], y[f[0, 2]] - y[f[0, 0]], 0])[2] < 0 else f; p = Part(np.stack([x, y, z], 1), f, STUFF['earth']); p.uv = (p.v[f][..., :2] / EARTH).reshape(-1, 2); return p


def rug(c, wide, long, turn, half, seed, lift=.010):
    """Lies as it fell: a few low folds, a corner turned, and a fringe at its ends."""
    nx, ny = 20, int(20 * long / wide); u, w = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, ny)); u, w = u.ravel(), w.ravel(); a, b = (u - .5) * wide, (w - .5) * long; q = np.stack([a, b, a * 0 + seed], 1).astype(np.float32); a = a * (1 + .025 * noise(q * vec(0, 1.6, 1), 3)); R = turned(z=turn)[:2, :2]; xy = np.stack([a, b], 1) @ R.T + np.array(c)
    ridge = np.exp(-((b - .28 * long + .35 * a + .05 * noise(q * 3, 5)) / .035) ** 2) * .030 * step(-.1, .5, a * np.sign(math.sin(seed)) / wide * 2) + .010 * np.maximum(noise(q * vec(2.2, 4, 1), 8), 0); z = lie(xy[:, 0], xy[:, 1]) + lift + ridge; v = np.c_[xy, z]; f = grid_faces(ny, nx); f = f if np.cross(v[f[0, 1]] - v[f[0, 0]], v[f[0, 2]] - v[f[0, 0]])[2] > 0 else f[:, ::-1]; top = Part(v, np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]]), STUFF['rugs']); uv = np.stack([u * .496 + .002 + half * .5, w], 1); top.uv = uv[np.array(top.f)].reshape(-1, 2)
    rim = np.r_[np.arange(nx), np.arange(1, ny) * nx + nx - 1, np.arange(nx - 2, -1, -1) + (ny - 1) * nx, np.arange(ny - 2, 0, -1) * nx]; m = len(rim); low = v[rim] - np.array([0, 0, lift + .004]); e = [[i, m + i, m + (i + 1) % m] for i in range(m)] + [[i, m + (i + 1) % m, (i + 1) % m] for i in range(m)]; side = Part(np.concatenate([v[rim], low]), e, STUFF['rugs']); uu = np.concatenate([uv[rim]] * 2); side.uv = uu[np.array(e)].reshape(-1, 2); out = [top, side]; V, F, U = [], [], []
    for end in (0, 1):
        for t in np.linspace(.01, .99, int(wide / .021)):
            i = np.array([np.interp(t, np.linspace(0, 1, nx), v[end * (ny - 1) * nx:end * (ny - 1) * nx + nx, k]) for k in range(3)]); d = R @ np.array([r.normal(0, .3), 1 if end else -1]); d = np.r_[d / length(d), 0] * r.uniform(.05, .075); s = np.array([-d[1], d[0], 0]) / length(d) * .0034; j = i + d; j[2] = lie1(j[0], j[1]) + .003; mid = (i + j) / 2 + np.array([0, 0, .003]); k = len(V); V += [i - s, i + s, mid - s, mid + s, j]; F += [[k, k + 1, k + 3], [k, k + 3, k + 2], [k + 2, k + 3, k + 4]] if end == 0 else [[k + 1, k, k + 3], [k + 3, k, k + 2], [k + 3, k + 2, k + 4]]; U += [(half * .5 + r.uniform(.1, .4), .973)] * 5
    fr = Part(np.array(V), F, STUFF['rugs']); fr.uv = np.array(U)[np.array(F)].reshape(-1, 2); fr.n = np.tile([0, 0, 1.], (len(V), 1)).astype(np.float32); return out + [fr]


# ------------------------------------------------------------------------------------------------ belongings
def woven(name, pale, dark, band):
    def build(t):
        x, y, z = t.xyz(t.rest); g = S(t, x._m('ARCTAN2', y, x).out) / (2 * math.pi); row = z / .013; k = row._m('FLOOR', row); weft = (g * 34 + k * .5).fract(); over = t.step((weft - .5).abs(), .47, .30); round_ = 1 - ((row.fract() - .5).abs() * 2) ** 2.; big = t.noise(9, 4); hair = t.noise(400, 2, .6, t.stretch(t.rest, (1, 1, 2)))
        c = t.mix(srgb(dark), srgb(pale), (over * .55 + round_ * .45) * (.75 + big * .5)); zig = t.step(((z - band) - ((g * 11).fract() - .5).abs() * .07).abs(), .016, .010); c = t.mix(c, srgb('54221a'), zig * .75); c = t.mix(c, srgb('241811'), t.step(over * round_, .25, .0) * .7); t.done(t.times(c, .7 + hair * .6), .85, 0., round_ * over * .0045 + hair * .0006)
    return surface(name, build)


def painted(name, tone, paint, kind):
    """Coiled and scraped by hand, fired in the open, so with clouds of soot; each kind has its own painting."""
    def build(t):
        x, y, z = t.xyz(t.rest); g = S(t, x._m('ARCTAN2', y, x).out) / (2 * math.pi); big = t.noise(5, 4); mid = t.noise(34, 5, .65); fine = t.noise(230, 3); worn = t.step(mid * .6 + fine * .4, .60, .50); wob = z + (t.noise(16, 3) - .5) * .010; line = lambda at, w: t.step((wob - at).abs(), w, w * .6); zig = lambda n, tall: ((g * n).fract() - .5).abs() * 2 * tall
        if kind == 0: m = line(.115, .004) + line(.235, .004) + t.step((wob - .135 - zig(11, .075)).abs(), .011, .008)
        elif kind == 1: m = line(.075, .003) + line(.185, .003) + t.step(((wob - .130).abs() + zig(9, .042) * 1.), .040, .037) * t.step(((g * 9 * 5 + wob * 90).fract() - .5).abs(), .22, .16)
        elif kind == 2: m = line(.10, .007) + line(.125, .003) + t.step(((g * 7).fract() - .5).abs() * .12 + (wob - .165).abs(), .020, .017) + line(.205, .003)
        else: m = t.step(wob, .2, .17) * 0. + line(.20, .003)
        c = t.mix(srgb(tone), tuple(k * .62 for k in srgb(tone)), t.step(big, .40, .66)); c = t.mix(c, srgb(paint), (m.clamp() * worn * .85)); c = t.mix(c, srgb('1d1713'), t.step(t.noise(7, 3, .5, None, .6), .56, .72) * (.75 if kind == 3 else .5)); c = t.mix(c, srgb('c9b594'), t.step(t.edges(), .54, .62) * .4); c = t.mix(c, srgb('1a120c'), t.step(t.edges(), .47, .38) * .6); t.done(t.times(c, .8 + fine * .4), .74 + mid * .15, 0., mid * .0010 + (z * 700).sin() * .00012 + fine * .0002)
    return surface(name, build)


def basket(rad, high, mat, seed, lid=False):
    prof = [(rad * .02, .004), (rad * .70, 0), (rad * .80, .012), (rad * .97, high * .35), (rad, high * .6), (rad * .90, high * .94), (rad * .88, high), (rad * .84, high), (rad * .86, high * .9), (rad * .94, high * .6), (rad * .75, .03), (rad * .02, .025)]; b = lathe(prof, 22, mat, .035, seed=seed); out = [b]; g = np.linspace(0, 2 * math.pi, 31); out += rope(np.stack([rad * .87 * np.cos(g), rad * .87 * np.sin(g), high + .004 + .006 * np.sin(g * 2 + seed)], 1), .012, fibre('withy', srgb('a3814f'), srgb('4e3820')), sides=3, gap=.055)
    if lid: out.append(lathe([(rad * .98, high * 1.02), (rad * .99, high * 1.05), (rad * .60, high * 1.17), (rad * .14, high * 1.22), (rad * .13, high * 1.28), (rad * .02, high * 1.29)], 26, mat, .03, seed=seed + 3))
    return out


def jar(kind, s, mat, seed):
    k = {'tall': [(.02, .003), (.085, 0), (.10, .012), (.155, .12), (.175, .24), (.150, .36), (.095, .44), (.078, .48), (.095, .525), (.105, .53), (.092, .522), (.068, .48), (.08, .44), (.02, .30)], 'round': [(.02, .003), (.08, 0), (.10, .010), (.19, .09), (.215, .17), (.19, .25), (.13, .295), (.125, .315), (.145, .335), (.135, .336), (.11, .312), (.16, .25), (.02, .12)], 'jug': [(.02, .003), (.075, 0), (.09, .010), (.135, .08), (.145, .15), (.115, .23), (.055, .28), (.045, .33), (.060, .355), (.050, .352), (.034, .33), (.02, .26)]}[kind]
    p = lathe([(a * s, b * s) for a, b in k], 23, mat, .018, seed=seed); out = [p]
    if kind == 'jug': out.append(tube(smooth_path(np.array([(.048, 0, .325), (.105, 0, .335), (.150, 0, .28), (.138, 0, .20)]) * s, 11), np.interp(np.linspace(0, 1, 11), [0, .5, 1], [.013, .011, .015]) * s, 7, mat, flat=.7))
    return out


def thinned(line, many):
    """Those points of a closed outline that keep its shape best."""
    n = len(line); keep = [0, n // 2]
    while len(keep) < many:
        best = (0, 0)
        for i, j in zip(keep, keep[1:] + [n]):
            a, b = line[i], line[j % n]; d = b - a; q = line[i:j] - a; far = np.abs(q[:, 0] * d[1] - q[:, 1] * d[0]) / max(length(d), 1e-9); m = int(far.argmax()); best = max(best, (float(far[m]), i + m))
        keep = sorted(set(keep + [best[1]]))
    return keep


def herbs(at, long, seed, tone):
    """A bunch hung head down to dry."""
    q = np.random.default_rng(seed); at = np.array(at, float); out = [bound(at - np.array([0, 0, .035]), (0, 0, 1), .013, .022, .0028, steps=6, sides=3)]; leaf = plain('leaf_' + tone[0], (srgb(tone[0]), srgb(tone[1])), .9, grain=120, relief=.001); stem = plain('stem', (srgb('7a6a3e'), srgb('4a3a1e')), .9); V, F, R = [], [], []
    out.append(tube(np.array([at + np.array([0, 0, .12]), at + np.array([.004, .003, .04]), at - np.array([0, 0, .03])]), .0028, 4, HIDE()))
    for i in range(12):
        g = q.uniform(0, 6.28); spread_ = q.uniform(.03, .15) * long * 2.4; L = long * q.uniform(.7, 1.05); line = smooth_path([at + np.array([math.cos(g), math.sin(g), 0]) * .012 + np.array([0, 0, .02]), at - np.array([0, 0, .035]), at + np.array([math.cos(g) * spread_ * .6, math.sin(g) * spread_ * .6, -L * .55]), at + np.array([math.cos(g) * spread_, math.sin(g) * spread_, -L])], 5); out.append(tube(line, [.0022, .0021, .0019, .0014, .0008], 3, stem, caps=False))
        for k in range(12):
            u = q.uniform(1.3, 4); a = np.array([np.interp(u, range(5), line[:, j]) for j in range(3)]); d = np.array([q.normal(), q.normal(), -1.4]); d /= length(d); w = np.cross(d, (q.normal(), q.normal(), .2)); w /= length(w); n_ = np.cross(d, w); l = q.uniform(.030, .062); m = l * q.uniform(.18, .32); j = len(V); V += [a, a + d * l * .5 + w * m + n_ * m * .5, a + d * l * .5 - w * m + n_ * m * .5, a + d * l - n_ * m * .4]; F += [[j, j + 1, j + 3], [j, j + 3, j + 2]]; R += [(0, 0, 0), (m, 0, l / 2), (-m, 0, l / 2), (0, 0, l)]
    out.append(Part(np.array(V), F, leaf, np.array(R) + seed)); return out


def rounded_stone(size, seed, tris, mat):
    q = np.random.default_rng(seed); half = np.array(size) / 2
    def f(p): a, b, who = cells(p / half.max() * 1.3 + seed * 3.1, seed); return ellipsoid(p, (0, 0, 0), half) + half.min() * (.12 * fbm(p / half.max() * 1.2 + seed, 3, seed) + .34 * (who - .5) * step(0, .16, b - a) + .03 * noise(p / half.max() * 7, seed))
    return sculpt(f, -half * 1.3, half * 1.3, half.max() / 16, tris, mat)


def charred():
    def build(t):
        long = t.stretch(t.rest, (1, 1, .12)); hair = t.noise(150, 4, .6, long); big = t.noise(14, 4); crack = t.step(t.noise(75, 3, .5, None, .4, True), .90, .99); burn = t.step(t.extra + (big - .5) * .35, .30, .42); ash = t.step(t.noise(30, 4) + t.extra * .04, .66, .74) * burn; c = t.mix(srgb('6f563b'), srgb('3b2919'), t.step(hair, .4, .7)); c = t.mix(c, srgb('14100e'), burn * .94); c = t.mix(c, srgb('7c766c'), ash * .34); c = t.mix(c, srgb('060505'), crack * burn); t.done(t.times(c, .75 + hair * .5), .88 - burn * .2 + ash * .2, 0., hair * .0014 - crack * burn * .0022)
    return surface('charred', build)


def fire_ring():
    out = []; rock_ = [rock('hearth_stone', srgb('453d34'), srgb('1a1613')), rock('hearth_stone_b', srgb('3b332b'), srgb('14110f'))]; kinds = [rounded_stone((.24, .17, .17), 60 + i, 230, rock_[i % 2]) for i in range(6)]; ash = plain('ash', (srgb('6d675e'), srgb('2c2825')), .97, grain=60, relief=.004); char = plain('charcoal', (srgb('2b2724'), srgb('0d0b0a')), .9, grain=90, relief=.004, wear=.6, stretch=(1, 1, .3))
    for i in range(12): g = i / 12 * 2 * math.pi + r.uniform(-.06, .06); k = kinds[i % 6].copy(); k.rest = kinds[i % 6].rest + i; s = r.uniform(.82, 1.08); x, y = FIRE + .335 * np.array([math.cos(g), math.sin(g)]); out.append(k.move((x, y, lie1(x, y) + .045), turned(z=math.degrees(g) + 90 + r.uniform(-15, 15)) @ turned(x=r.uniform(-14, 14)), s))
    m = lathe([(.30, -.045), (.24, -.018), (.15, .002), (.07, .012), (.001, .014)], 26, ash); m.v[:, 2] += .010 * noise(m.v * 22, 3); out.append(m.move((*FIRE, lie1(*FIRE))))
    burnt = charred()
    for i, (a, l, lift) in enumerate(((20, .50, .05), (95, .44, .075), (160, .52, .06), (250, .40, .09), (305, .46, .07))):
        g = math.radians(a); d = np.array([math.cos(g), math.sin(g), 0]); side = np.array([-d[1], d[0], 0]); c = np.array([*FIRE, .02]); line = smooth_path([c - d * .05 + np.array([0, 0, .030 + lift * .3]), c + d * l * .4 + side * r.uniform(-.03, .03) + np.array([0, 0, .05 + lift * .7]), c + d * l * .84 + side * r.uniform(-.03, .03) + np.array([0, 0, .07 + lift])], 12); u = np.linspace(0, 1, 12); k = tube(line, np.interp(u, [0, .12, .45, 1], [.010, .022, .029, .033]) * r.uniform(.85, 1.15), 9, burnt); ring = np.repeat(u, 9); q = k.v[:len(ring)] - np.repeat(line, 9, 0); angle = np.tile(np.arange(9) * 40., 12); grow = 1 + .16 * np.sin(np.radians(angle * 2 + i * 70)) + .10 * noise(np.stack([np.cos(np.radians(angle)) * 2, np.sin(np.radians(angle)) * 2, ring * 5 + i * 3], 1).astype(np.float32), 6); k.v[:len(ring)] = np.repeat(line, 9, 0) + q * grow[:, None]; k.extra = np.r_[1 - ring, np.zeros(len(k.v) - len(ring))].astype(np.float32); k.extra[len(ring):] = [1. if length(p - line[0]) < .05 else 0. for p in k.v[len(ring):]]; out.append(k)
    for i in range(26): g, q = r.uniform(0, 6.28), .20 * math.sqrt(r.random()); w = r.uniform(.010, .028); c = lathe([(.001, -.7), (.8, -.5), (.95, .1), (.5, .6), (.001, .65)], 5, char); c.v = c.v * vec(w, w * 1.3, w); out.append(c.move((FIRE[0] + q * math.cos(g), FIRE[1] + q * math.sin(g), lie1(*FIRE) + .010 + .4 * w), turned(*r.uniform(-40, 40, 2), r.uniform(0, 360))))
    return out


def roll(at, long, rad, turn, mat, seed):
    """A sleeping roll: a hide wound up, tied twice."""
    def f(p): g = np.arctan2(p[:, 1], p[:, 2]); rr = np.hypot(p[:, 1], p[:, 2]); e = np.maximum(rr - rad * (1 + .06 * np.sin(g * 2 + 1)) + .012 * noise(p * vec(6, 11, 11), seed) - .010 * noise(p * vec(14, 5, 5), seed + 2) + sum(.045 * np.exp(-((p[:, 0] - s * long * .27) / .03) ** 2) for s in (-1, 1)) * .8, np.abs(p[:, 0]) - long / 2 + .02 * noise(np.stack([g * 2, rr * 20, rr * 0], 1).astype(np.float32), 4)); wound = np.abs((rr / .030 - g / (2 * math.pi)) % 1 - .5); return carve(e, np.maximum(wound * .030 - .0045, long / 2 - .055 - np.abs(p[:, 0])), .006) * .8
    k = sculpt(f, (-long / 2 - .05, -rad * 1.3, -rad * 1.3), (long / 2 + .05, rad * 1.3, rad * 1.3), .0115, 1400, mat); out = [k] + [bound((s * long * .27, 0, 0), (1, 0, 0), rad * .82, .045, .0060) for s in (-1, 1)]; return [p.move(at, turned(z=turn)) for p in out]


def heap(at, size, turn, layers_, seed):
    """Folded hides one on the other."""
    out = []; z = 0
    for i in range(layers_):
        w, l = size[0] * r.uniform(.86, 1.05), size[1] * r.uniform(.86, 1.05); h = r.uniform(.035, .055); mat = (leather('fold_a', srgb('87613c'), srgb('452b17'), srgb('b58f5f')), plain('fold_fur', (srgb('6b4b2e'), srgb('2f1e12')), .95, grain=500, relief=.003, stretch=(1, .2, 1)), leather('fold_b', srgb('a5825a'), srgb('5c4028'), srgb('cbb083')))[i % 3]
        def f(p, i=i, w=w, l=l, h=h): q = p - vec(0, 0, 1) * (.018 * noise(p * vec(4, 4, 0), seed + i))[:, None]; d = block(q, (0, 0, 0), (w / 2, l / 2, h / 2), h * .46); fold = np.maximum(np.abs(q[:, 2]) - .0035, w / 2 - .5 * w - q[:, 0]); return carve(d, fold, .008) + .004 * noise(p * 14, seed + i)
        out.append(sculpt(f, (-w / 2 - .04, -l / 2 - .04, -h), (w / 2 + .04, l / 2 + .04, h), .0125, 460, mat).move((r.uniform(-.02, .02), r.uniform(-.02, .02), z + h / 2), turned(z=r.uniform(-7, 7)))); z += h * .92
    return [p.move(at, turned(z=turn)) for p in out]


def drum(at, rad, high):
    w = wood('drum_wood', srgb('7a5434'), srgb('2e1b0f'), .5); body = lathe([(rad * .82, 0), (rad * .86, .01), (rad * .78, high * .35), (rad * .84, high * .7), (rad, high * .96), (rad * .97, high)], 32, w, .01); skin = lathe([(rad * 1.02, high * .84), (rad * 1.03, high * .96), (rad * 1.0, high * 1.004), (rad * .6, high * 1.002), (rad * .02, high * 1.0)], 32, plain('drum_skin', (srgb('cbb086'), srgb('8a6a42')), .7, grain=60, relief=.001)); skin.v[:32, 2] += .012 * np.sin(np.arange(32) * 2.1); out = [body, skin]; n = 9
    top = [np.array([math.cos(g) * rad * 1.035, math.sin(g) * rad * 1.035, high * .87]) for g in np.arange(n) / n * 2 * math.pi]; low = [np.array([math.cos(g) * rad * .885, math.sin(g) * rad * .885, high * .10]) for g in (np.arange(n) + .5) / n * 2 * math.pi]; mid = lambda a, b: (a + b) / 2 * np.array([.93, .93, 1]) ** 0 * np.array([.94, .94, 1])
    for i in range(n): out += [tube(np.array([top[i], mid(top[i], low[i]), low[i]]), .0038, 5, HIDE()), tube(np.array([low[i], mid(low[i], top[(i + 1) % n]), top[(i + 1) % n]]), .0038, 5, HIDE())]
    g = np.linspace(0, 2 * math.pi, 33); out.append(tube(np.stack([rad * .89 * np.cos(g), rad * .89 * np.sin(g), 0 * g + high * .10], 1), .0055, 5, HIDE(), caps=False)); return [p.move(at) for p in out]


def shield(at, turn):
    """Rawhide on a hoop, with a sun and a track of hoofs painted on it, feathers below."""
    def build(t):
        x, y, z = t.xyz(t.rest); rad = (x * x + z * z) ** .5; g = S(t, x._m('ARCTAN2', z, x).out) / (2 * math.pi); worn = t.noise(26, 5, .7); ring = t.step((rad - .235).abs(), .013, .009); sun = t.step(rad, .070, .064); ray = t.step(((g * 12).fract() - .5).abs(), .13, .10) * t.step(rad, .085, .090) * t.step(rad, .165, .158); half = t.step(z, -.02, -.024) * t.step(rad, .222, .216) * (1 - ray) * (1 - sun)
        c = t.mix(srgb('c3a677'), srgb('8e6b41'), t.step(t.noise(7, 5), .35, .7)); c = t.mix(c, srgb('6d2a19'), ((ring + sun + ray) * t.step(worn, .36, .44)).clamp() * .9); c = t.mix(c, srgb('2c4148'), half * t.step(worn, .40, .50) * .65); t.done(c, .75, 0., t.noise(90, 4) * .0008 + t.noise(8, 3) * .004)
    m = surface('shield_hide', build); face = lathe([(.292, .012), (.295, .0), (.285, -.012), (.20, -.020), (.02, -.026), (.001, -.026)], 40, m); face.v[:, 2] += .010 * noise(face.v * 5, 3); face.v = face.v[:, [0, 2, 1]] * vec(1, 1, -1); face.rest = face.v.copy(); g = np.linspace(0, 2 * math.pi, 41); out = [face, tube(np.stack([.298 * np.cos(g), 0 * g + .008, .298 * np.sin(g)], 1), .014, 7, wood('hoop'), caps=False)]
    for i in range(26): a = i / 26 * 2 * math.pi; u = np.array([math.cos(a), 0, math.sin(a)]); out.append(tube(np.array([u * .272 + (0, -.014, 0), u * .30 + (0, -.010, 0), u * .318 + (0, .008, 0)]), .0032, 4, HIDE(), caps=False))
    for i, x in enumerate((-.17, -.06, .05, .16)): z = -math.sqrt(.30 ** 2 - x * x); out.append(tube(np.array([(x, -.004, z), (x, -.014, z - .035), (x, -.012, z - .07)]), .0020, 4, HIDE())); out += [p.move((x, -.012, z - .068), turned(z=r.uniform(-25, 25), y=r.uniform(-9, 9))) for p in feather(feather_surface(), r.uniform(.20, .26), .042, .02)]
    return [p.move(at, turned(z=turn) @ turned(x=36)) for p in out]


def belongings():
    out = []; clays = [painted('clay_red', 'a0603a', '2a1c14', 0), painted('clay_dark', '5d4434', 'b59a72', 1), painted('clay_pale', 'b0926a', '5c2c1a', 2), painted('clay_soot', '7a4c30', '33241a', 3)]; reed = [woven('reed_a', 'b8965d', '5e4424', .16), woven('reed_b', '94713f', '40301b', .10)]; put = lambda ps, x, y, turn=0, tilt=0, z=0.: out.extend([p.move((x, y, lie1(x, y) + z - .004), turned(z=turn) @ turned(x=tilt)) for p in ps])
    # Left of the way in: baskets, then jars, then the drum behind the seat.
    put(basket(.27, .36, reed[0], 1), -2.18, -.92, 20); put(basket(.20, .25, reed[1], 2, True), -1.68, -1.20, 70); put(basket(.23, .20, reed[1], 5), -2.38, -.28, 10)
    ears = plain('dry_corn', (srgb('b98a34'), srgb('7a3c1a')), .6, grain=160, relief=.0012)
    for i in range(9): g = r.uniform(0, 6.28); q = .11 * math.sqrt(r.random()); e = lathe([(.004, 0), (.022, .015), (.025, .06), (.020, .13), (.006, .17), (.001, .172)], 9, ears, .03, seed=i); out.append(e.move((-2.38 + q * math.cos(g), -.28 + q * math.sin(g), .155 + .035 * (i % 3)), turned(z=r.uniform(0, 360)) @ turned(x=r.uniform(68, 100))))
    put(jar('tall', 1.12, clays[0], 3), -2.05, .42, 30); put(jar('round', 1.0, clays[1], 4), -1.62, .62, 0); put(jar('jug', .95, clays[2], 5), -1.70, .16, -60); put(jar('tall', .8, clays[2], 6), -2.34, .86, 10); put(jar('jug', .8, clays[3], 7), -1.98, .98, 200)
    out.extend(drum((-1.68, 1.72, lie1(-1.68, 1.72)), .235, .44)); [out.append(p.move((-1.66, 1.62, .452), turned(z=35))) for p in (tube(np.array([(0, -.16, .012), (0, 0, .014), (.01, .17, .016)]), .0085, 7, wood('stick')), lathe([(.001, -.03), (.024, -.02), (.030, 0), (.024, .02), (.001, .03)], 10, leather('stick_head')).move((.01, .19, .030)))]
    out.extend(shield((-1.27, 1.85, 1.74), 34.5))
    # Right: the sleeping place, jars by the fire, stores at the back.
    out.extend(heap((2.12, -1.12, lie1(2.12, -1.12)), (.78, 1.05), 28, 4, 5)); out.extend(roll((2.02, -1.05, .30), .74, .115, 118, leather('roll_hide', srgb('7b5836'), srgb('3b2413'), srgb('a98352')), 3))
    put(jar('round', .85, clays[3], 8), 2.36, .30, 0); put(jar('jug', 1.05, clays[1], 9), 2.30, .82, 120); put(basket(.25, .42, reed[0], 7, True), 1.98, 1.42, 0); put(jar('tall', .95, clays[2], 11), 1.52, 1.98, 0); put(basket(.19, .17, reed[1], 9), 1.18, 2.24, 0); put(jar('round', .62, clays[2], 12), -.98, 2.40, 0)
    # A pot on three stones by the fire, a ladle in it; staffs against the wall.
    for x, y, h, k in ((.62, 2.62, 1.9, 0), (-2.62, .10, 1.75, 1)):
        c = np.array([x, y]); inward = -c / length(c); foot = np.array([x, y, 0]); top_ = np.r_[c * .80, h]; out.append(tube(smooth_path([foot, (foot + top_) / 2 + (.02, .01, 0), top_], 12), np.linspace(.020, .015, 12), 8, wood('staff', srgb('7b5a39'), srgb('33200f'), .5))); d = (top_ - foot) / length(top_ - foot); out.append(bound(top_ - d * .10, d, .016, .08, .0035)); out.extend(beads(np.array([top_ - d * .14 + np.r_[inward, 0] * .02, top_ - d * .30 + np.r_[inward, 0] * .035]), .0085, stones())); out.extend([p.move(top_ - d * .29 + np.r_[inward, 0] * .035, turned(z=40 * k)) for p in feather(feather_surface(), .20, .036, .02)])
    skull = [horned_skull(.40, 1500, bone('old_bone', srgb('b7a27c'), srgb('4f3a22')))] + horns(.40); out.extend([p.move((0, 2.01, 2.03), turned(x=52)) for p in skull]); out.append(bound((0, 2.08, 2.17), (1, 0, 0), .030, .03, .0045))
    # What hangs: herbs from the lower hoop and from a line, beads from the smoke hole.
    tones = [('6f7146', '3c4022'), ('8a7a48', '4c3d1f'), ('7b5a3a', '43301b'), ('5f6a50', '333c2a')]
    for i, a in enumerate((58, 84, 108, 136, 226, 252, 278, 304)): g = FRONT + math.radians(a); q = reach(1.52) * corner(g) - .17; out.extend(herbs((q * math.cos(g), q * math.sin(g), 1.44), r.uniform(.26, .40), 70 + i, tones[i % 4]))
    a, b = np.array([-1.62, 1.02, 2.42]), np.array([1.62, 1.12, 2.44]); line = smooth_path([a, (a + b) / 2 + (0, .42, -.12), b], 30); line = smooth_path([a, np.array([-.8, 1.56, 2.36]), np.array([.8, 1.60, 2.36]), b], 30); out.append(tube(line, .0045, 5, HIDE()))
    for i, k in enumerate((4, 7, 11, 18, 22, 25)): out.extend(herbs(line[k] - np.array([0, 0, .10]), r.uniform(.24, .36), 90 + i, tones[(i + 1) % 4]))
    for i in range(9):
        g = i / 9 * 2 * math.pi + .2; top_ = np.array([.46 * math.cos(g), .46 * math.sin(g), 3.28]); l = r.uniform(.35, .75); end = top_ - np.array([0, 0, l]); out.append(tube(np.array([top_, (top_ + end) / 2, end]), .0016, 3, HIDE(), caps=False)); out.extend(beads(np.array([top_ - (0, 0, l * .45), end + (0, 0, .01)]), .0085, stones(), 1.6))
        if i % 2 == 0: out.extend([p.move(end, turned(z=r.uniform(0, 360))) for p in feather(feather_surface(), .17, .032, .015)])
    return out


def stones(): return [plain('bead_bone', (srgb('d6c6a0'), srgb('8d774f'))), plain('bead_blue', (srgb('2f6d78'), srgb('1b3f47')), .4), plain('bead_red', (srgb('8c2f1b'), srgb('4d190e')), .5)]


# ------------------------------------------------------------------------------------------------ the two cloths at the door
def door_weave():
    def build(t):
        x, y, z = t.xyz(t.rest); X, Z = x.abs(), z * -1.; warp = ((x * 330).fract() - .5).abs(); weft = ((z * 210).fract() - .5).abs(); big = t.noise(3.5, 5); fade = t.noise(11, 5, .65); streak = t.noise(4, 4, .6, t.stretch(t.rest, (6, 1, .4)))
        q = lambda v, s: (v / s)._m('FLOOR', v / s) * s; sx, sz = q(X, .022), q(Z, .022); zig = (((sx / .176).fract() - .5).abs() * .176); band = lambda a, b: t.step(Z, a - .003, a) * t.step(Z, b, b - .003); c = t.mix(srgb('8a6a44'), srgb('6b4a2c'), t.step(streak, .35, .65)); dark, red, pale, blue = srgb('2d1f17'), srgb('7c3420'), srgb('c5af86'), srgb('33505a')
        for a, b, tone in ((.05, .11, red), (.11, .125, pale), (.40, .415, pale), (.415, .47, dark), (.47, .485, pale), (1.42, 1.435, pale), (1.435, 1.58, red), (1.58, 1.595, pale), (1.83, 1.90, dark), (1.90, 1.915, pale)): c = t.mix(c, tone, band(a, b))
        c = t.mix(c, pale, band(1.44, 1.575) * t.step((sz - 1.505 - zig + .044).abs(), .020, .018)); c = t.mix(c, blue, band(.135, .395) * t.step(((sz - .26).abs() + zig * 1.5), .078, .074)); c = t.mix(c, pale, band(.135, .395) * t.step(((sz - .26).abs() + zig * 1.5), .036, .032)); c = t.mix(c, srgb('9c8a66'), t.step(big * .5 + fade * .5, .45, .75) * .55); c = t.mix(c, srgb('33261a'), t.step(Z + (fade - .5) * .5, 1.75, 2.15) * .65)
        t.done(t.times(c, .72 + warp * .35 + weft * .55), .92, 0., (warp + weft) * -.0011 + fade * .0010)
    return surface('door_weave', build)


def door_cloth(s):
    """Hangs from its upper edge; the origin is its upper outer corner. s is -1 for the left one."""
    nx, ny = 36, 32; u, w = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, ny)); u, w = u.ravel(), w.ravel(); wide, high = .955, 2.07; q = np.stack([u * 5, w * .5, u * 0 + s], 1).astype(np.float32); fold = np.sin(u * 2 * math.pi * 4.2 + s + .8 * noise(q, 3)) * (.012 + .030 * step(0, .5, w)) + .018 * noise(q * vec(2.2, 1.6, 1), 5) * step(0, .3, w); sag = .030 * np.sin((u * 5 % 1) * math.pi) * step(.12, 0, w)
    x = u * wide * (1 - .06 * step(0, .4, w)) + .010 * noise(q * vec(1, 6, 1), 7); v = np.stack([-s * x, fold, -w * high - sag + .012 * noise(q * vec(3, 0, 1), 9) * w], 1); f = grid_faces(ny, nx); f = f if np.cross(v[f[0, 1]] - v[f[0, 0]], v[f[0, 2]] - v[f[0, 0]])[1] < 0 else f[:, ::-1]; mat = door_weave(); rest = np.stack([u * wide, 0 * u, -w * high], 1); front = Part(v, f, mat, rest); n = np.zeros_like(v); t = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 3]] - v[f[:, 0]]); [np.add.at(n, f[:, k], t) for k in range(4)]; n /= length(n)[:, None]; out = [front]
    # Loops over the bar, tassels along the hem.
    for k in np.linspace(.06, .94, 6): i = int(k * (nx - 1)); p = v[i]; g = np.linspace(-.5, 1.5, 12) * math.pi; out.append(tube(np.stack([p[0] + 0 * g, .040 * np.cos(g), p[2] + .035 + .042 * np.sin(g)], 1), .007, 5, mat, flat=1.6))
    for k in np.linspace(.02, .98, 24): i = int(k * (nx - 1)) + (ny - 1) * nx; p = v[i]; l = r.uniform(.05, .08); out.append(tube(np.array([p + (0, 0, .004), p + (r.normal(0, .004), r.normal(0, .004), -l * .5), p + (r.normal(0, .01), r.normal(0, .01), -l)]), [.0045, .0060, .0025], 4, mat))
    return out


# ------------------------------------------------------------------------------------------------ all of it
def look_of(t, x, y, z, pos):
    """Dim in the corners, smoke under the roof, trodden dirt low down, a scorched ring by the fire."""
    big = t.noise(.8, 5, .6, pos); mid = t.noise(3.2, 5, .65, pos); wide, near = t.open(.9, samples=24), t.open(.16, samples=16); shade = (wide * .55 + .45) * (near * .45 + .55) * 1.08; B = 1 / BRIGHT; c = t.mix((B, B * .97, B * .92), (B * .72, B * .64, B * .56), t.step(big, .38, .66)); c = t.mix(c, (1., .93, .80), t.step(mid * .5 + big * .5, .55, .68) * .4)
    c = t.mix(c, (B * .24, B * .19, B * .15), t.step(z + (mid - .5) * .8, 2.35, 3.35) * .80); c = t.mix(c, (B * .45, B * .37, B * .29), t.step(z + (mid - .5) * .35, .42, .02) * t.step((x * x + y * y) ** .5, 2.5, 2.8) * .8); c = t.mix(c, (B * .46, B * .35, B * .27), t.step(t.extra, .35, .95) * .55); fire = ((x - float(FIRE[0])) ** 2. + (y - float(FIRE[1])) ** 2.) ** .5; c = t.mix(c, (B * .16, B * .14, B * .13), t.step(fire + (mid - .5) * .3, .62, .25) * t.step(z, .2, .06) * .85); return t.times(c, shade)


def thin():
    """Daylight comes through the hides."""
    for name in ('tent_hide', 'tent_skins'): glow(bpy.data.materials[name].node_tree)


def glow(m):
    b = m.nodes['Principled BSDF']; k = m.nodes.new('ShaderNodeBsdfTranslucent'); a = m.nodes.new('ShaderNodeMixShader'); a.inputs[0].default_value = .5; m.links.new(b.inputs['Base Color'].links[0].from_socket, k.inputs[0]); o = next(n for n in m.nodes if n.type == 'OUTPUT_MATERIAL'); m.links.new(b.outputs[0], a.inputs[1]); m.links.new(k.outputs[0], a.inputs[2]); m.links.new(a.outputs[0], o.inputs[0])


HIDE_M = 1.63
VIEWS = {'front': ((0, 1.2, 1.15), (0, -2.75, 1.6), 22, (1600, 900)), 'three': ((1.3, .6, .75), (-1.15, -1.75, 1.65), 22, (1600, 900)), 'close': ((1.55, .45, .10), (.62, -.55, .85), 32, (1500, 1000)), 'left': ((-1.95, .2, .5), (.2, -.9, 1.35), 26, (1600, 900)), 'door': ((0, -3, 1.2), (.2, 1.5, 1.6), 24, (1600, 900)), 'up': ((0, .6, 3.4), (.2, -1.4, 1.2), 22, (1200, 1200))}
LIGHTS = [('SPOT', (.7, .9, 7.5), (0, .5, 0), 9000, (1, .95, .84), 20), ('SUN', (4, 3, 6), (0, 0, 0), 7., (1, .93, .80), 1), ('POINT', (*FIRE, .32), (0, 0, 0), 22, (1, .50, .20), .12), ('AREA', (0, -1.2, 2.5), (0, .8, .8), 14, (1, .90, .76), 1.)]
if not ARGS or ARGS[0] != 'look':
    bpy.ops.wm.read_factory_settings(use_empty=True); count = lambda ps: sum(sum(len(f) - 2 for f in p.f) for p in ps); STUFF.update(hide=hide_tile(), skins=skins_picture(), signs=signs_picture(1024, ('bd7a30', '86481d')), rugs=rug_picture(), earth=soil_tile(few=(.99, .975), strewn=3), timber=timber_tile()); print('tiles drawn', flush=True)
    skin = sheet(); laid, signs, hung = skins(); bare = np.array(skin.f); m = skin.v[bare].mean(1)
    keep = (np.abs(m[:, 0]) < 1.12) & (m[:, 1] < -1.2) & (m[:, 2] < 2.62); skin.f = bare[keep].tolist(); skin.uv = skin.uv.reshape(-1, 3, 2)[keep].reshape(-1, 2); print('laid', count(laid), 'signs', count(signs)); poles, ties = sticks(); ground_ = [soil()]; rugs = rug((0, -1.35), 1.12, 2.45, 2, 0, 1.) + rug((.03, 1.28), 2.0, 1.95, -3, 1, 2.); things = belongings() + fire_ring() + ties; print('skin', count([skin]), 'poles', count(poles), 'rugs', count(rugs), 'things', count(things), flush=True)
    tent = assemble('tent', [skin] + laid + poles + ground_ + rugs + [straw()]); marks = assemble('signs', signs); gear = together('belongings', things); a, b = (together(n, door_cloth(s)) for n, s in (('cloth_left', -1), ('cloth_right', 1))); unwrap(gear, 60, .0012); bake(gear, 'tent_things', 2048, small={'orm': 1024}, two_sided=True)
    for o in (a, b): unwrap(o, 66, .002)
    bake(a, 'cloth_left', 1024, small={'orm': 512}, two_sided=True); bake(b, 'cloth_right', 1024, small={'orm': 512}, two_sided=True); tint([tent], look_of); a.location, b.location = (-.88, -3.05, 2.12), (.88, -3.05, 2.12); export(NAME, [tent, marks, gear, a, b], quality=80, colours=True)
look(NAME, VIEWS, LIGHTS, world=(.62, .70, .85), power=1.1, exposure=1.3, ground=None, samples=64, only=ARGS[1].split(',') if len(ARGS) > 1 else None, adapt=thin)
