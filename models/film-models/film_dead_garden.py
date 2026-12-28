"""A garden that has died: soil dried to curled plates, black vines, one melon fallen in on itself.

    blender -b -P film_dead_garden.py [-- look [front,close]]
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
from surfaces import *
from tiles import *
from small_things import *
from places import *

NAME = 'film_dead_garden'
r = np.random.default_rng(21)
SECOND = np.array([.34, .62])  # where the smaller melon lies


# ------------------------------------------------------------------------------------------------ the ground
def bed(x, y):
    """The lie of the land: three old rows, running from left to right, sinking away at the edges."""
    x, y = np.atleast_1d(np.asarray(x, np.float32)), np.atleast_1d(np.asarray(y, np.float32)); p = np.stack([x, y, x * 0], 1); rr = np.hypot(x, y) + .22 * noise(p * .9, 3); rows = .055 * np.cos((y + .15 * noise(p * .5, 5) - .75) * 2 * math.pi / 1.5) * step(.7, 1.9, np.abs(y)); return .010 + rows + .030 * fbm(p * .8, 4, 7) * step(.2, 1.2, rr) + .008 * fbm(p * 4, 3, 9) - .30 * step(2.75, 3.45, rr)
def bed1(x, y): return float(bed(x, y)[0])


def plates(reach_=1.12):
    """Each plate of mud for itself, curled up at its rim; they grow flatter outwards until the picture takes over."""
    s = .140; k = int(reach_ / s) + 3; g = np.arange(-k, k + 1); i, j = np.meshgrid(g, g); pts = np.stack([(i.ravel() + .5 * (j.ravel() % 2)) * s, j.ravel() * s * .88], 1) + r.uniform(-.062, .062, (i.size, 2)); out = []; top, dark = STUFF['mud'], STUFF['mud']; V, F, U, N, E, at = [], [], [], [], [], 0
    for q in pts[np.hypot(*pts.T) < reach_]:
        near = pts[(np.abs(pts - q) < s * 2.6).all(1) & (pts != q).any(1)]; poly = q + s * 1.6 * np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], float)
        for o in near:          # cut away what is nearer to a neighbour
            d = o - q; m = (o + q) / 2; side = (poly - m) @ d; new = []
            for a in range(len(poly)):
                b = (a + 1) % len(poly)
                if side[a] <= 0: new.append(poly[a])
                if (side[a] < 0) != (side[b] < 0): t = side[a] / (side[a] - side[b]); new.append(poly[a] + t * (poly[b] - poly[a]))
            poly = np.array(new)
            if len(poly) < 3: break
        if len(poly) < 3: continue
        c = poly.mean(0); far = np.hypot(*c); fade = 1 - step(.80, reach_, far); near_ = far < .58; e = np.roll(poly, -1, 0) - poly; keep = length(e) > .012; poly = poly[keep]; e = np.roll(poly, -1, 0) - poly; prev = np.roll(poly, 1, 0) - poly
        if len(poly) < 3: continue
        ring = [np.stack([poly + prev * a, poly + e * b], 1).reshape(-1, 2) for a, b in ((r.uniform(.08, .2), r.uniform(.08, .2)),)][0]          # each corner is chipped
        if near_: half = (ring[1::2] + np.roll(ring[::2], -1, 0)) / 2; ring = np.stack([ring[::2], ring[1::2], half], 1).reshape(-1, 2)
        K = len(ring); d = ring - c; R = length(d); size = R.mean()
        if size < .022: continue
        d = d / R[:, None]; R = R * (1 + .022 * r.normal(0, 1, K)) - r.uniform(.0040, .0085); one_side = d @ np.array([math.cos(k := r.uniform(0, 6.28)), math.sin(k)]) * .55 + 1; curl = (r.uniform(.03, .13) + .16 * (r.random() < .22)) * (.25 + .75 * fade) * size; tilt = r.normal(0, .030, 2) * fade; lift = r.uniform(.0, .006) * fade; rings = [.50, .82, .95, 1.] if near_ else [.66, 1.]; thick = r.uniform(.012, .018); body = [np.r_[c, 0.]]
        prof = lambda u: curl * one_side * u ** 3.2
        for u in rings: xy = c + d * (R * u)[:, None]; body += list(np.c_[xy, prof(u) + (xy - c) @ tilt + lift])
        xy = c + d * (R * 1.004)[:, None]; body += list(np.c_[xy, prof(1.) - thick * .35 + (xy - c) @ tilt + lift]); xy = c + d * (R * .96)[:, None]; body += list(np.c_[xy, prof(.95) - thick * 1.5 + (xy - c) @ tilt + lift]); v = np.array(body); v[:, 2] += bed(v[:, 0], v[:, 1]) + .001 + .013 * fade + .0016 * noise(np.c_[v[:, :2] * 38, v[:, 2] * 0].astype(np.float32), 3); f = []
        many = len(rings) + 2; f = [[0, 1 + a, 1 + (a + 1) % K] for a in range(K)]; [f.extend([[1 + m * K + a, 1 + (m + 1) * K + a, 1 + (m + 1) * K + (a + 1) % K], [1 + m * K + a, 1 + (m + 1) * K + (a + 1) % K, 1 + m * K + (a + 1) % K]]) for m in range(many - 1) for a in range(K)]
        f = np.array(f); t = v[f]; fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); nn = np.zeros_like(v); [np.add.at(nn, f[:, m], fn) for m in range(3)]; nn /= np.maximum(length(nn), 1e-12)[:, None]; o = r.uniform(0, 1, 2); a = r.uniform(0, 6.28); T = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]); uv = v[:, :2] @ T / MUD + o; ex = np.zeros(len(v)); ex[1 + len(rings) * K:] = [.55] * K + [1.] * K; V.append(v); F.append(f + at); cut = uv[f]; m = fn / np.maximum(length(fn), 1e-12)[:, None]; steep = np.abs(m[:, 2]) < .55; way = np.stack([-m[:, 1], m[:, 0]], 1); way /= np.maximum(length(way), 1e-9)[:, None]; cut[steep] = np.stack([(t[..., :2] * way[:, None]).sum(2), t[..., 2]], 2)[steep] / MUD + o          # broken sides take the picture upright
        U.append(cut.reshape(-1, 2)); N.append(nn); E.append(ex + 0 * at); at += len(v)
    p = Part(np.concatenate(V), np.concatenate(F), top, uv=np.concatenate(U), extra=np.concatenate(E)); p.n = np.concatenate(N).astype(np.float32); return p


def land():
    """The bed under the plates and all that lies further off."""
    g = np.r_[np.arange(-3.6, -1.21, .15), np.arange(-1.2, 1.201, .08), np.arange(1.35, 3.61, .15)]; x, y = np.meshgrid(g, g); x, y = x.ravel(), y.ravel(); rr = np.hypot(x, y); z = bed(x, y) - .034 * step(1.17, 1.03, rr + .05 * noise(np.stack([x * 5, y * 5, x * 0], 1).astype(np.float32), 8)); f = grid_faces(len(g), len(g)); f = np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]]); f = f[np.hypot(x[f].mean(1), y[f].mean(1)) < 3.6]; v = np.stack([x, y, z], 1); f = f[:, ::-1] if np.cross(v[f[0, 1]] - v[f[0, 0]], v[f[0, 2]] - v[f[0, 0]])[2] < 0 else f; p = Part(v, f, STUFF['cracked']); p.uv = (v[f][..., :2] / 1.6).reshape(-1, 2); return p


def lumps():
    """Clods and stones between the rows, crumbs of broken plates."""
    out = []; kinds = [cut((.16, .13, .10), 500 + i, 56, .012, 10, .035, edge=.02) for i in range(5)]
    for k in kinds: k.mat = STUFF['mud']
    for i in range(58):
        a = r.uniform(0, 6.28); d = r.uniform(.75, 3.0) if i < 36 else r.uniform(.25, .9); s = r.uniform(.25, .85) if i < 36 else r.uniform(.10, .22); x, y = d * math.cos(a), d * math.sin(a)
        if np.hypot(x, y) < .26 or np.hypot(x - SECOND[0], y - SECOND[1]) < .20: continue
        b = again(kinds[i % 5]); b.v *= vec(s * r.uniform(.8, 1.3), s, s * r.uniform(.6, 1)); b.uv = b.uv * s; out.append(placed(b, (x, y, bed1(x, y) + .02 * s + (.014 if d < 1.1 else 0)), turned(*r.uniform(-30, 30, 2), r.uniform(0, 360))))
    return out


# ------------------------------------------------------------------------------------------------ the melons
def rind():
    def build(t):
        x, y, z = t.xyz(t.rest); g = S(t, x._m('ARCTAN2', y, x).out) / (2 * math.pi); big = t.noise(9, 5); mid = t.noise(42, 5, .65); fine = t.noise(260, 3); stripe = t.step(((g * 10 + (mid - .5) * .35).fract() - .5).abs(), .20, .30); rot = t.step(big * .6 + mid * .4 + t.extra * .35, .50, .62); mould = t.step(t.noise(16, 6, .7), .60, .68) * t.step(mid, .42, .6)
        c = t.mix(srgb('7c7440'), srgb('3f4422'), stripe); c = t.mix(c, srgb('9a7f48'), t.step(big, .5, .72) * .5); c = t.mix(c, srgb('2a1d12'), rot * .85); c = t.mix(c, srgb('8f9186'), mould * .65); c = t.mix(c, srgb('1c120b'), t.step(t.edges(), .485, .40) * .8); flesh = t.mix(srgb('6a3320'), srgb('20100b'), t.step(mid * .6 + big * .4, .40, .60)); c = t.mix(c, flesh, t.step(t.extra, .88, .97)); t.done(t.times(c, .75 + fine * .5), (.62 + mid * .3 - rot * .12 - t.step(t.extra, .88, .97) * .08 + mould * .2).clamp(), 0., mid * .0012 + fine * .0003 + stripe * .0008 + mould * .0006)
    return surface('rind', build)


SEEDS = lambda: plain('melon_seed', (srgb('2a1a10'), srgb('120a06')), .45, grain=160, relief=.0004)


def sunken():
    """The first one: it has rotted from within, its crown has fallen in and one side has burst."""
    m = rind(); R = np.array([.178, .168, .140]); hole = lambda p: np.maximum(ellipsoid(p, (.040, -.135, .082), (.078, .070, .046)) + .014 * noise(p * 30, 5) + .008 * noise(p * 75, 6), -.02 - p[:, 1] * 0)
    def f(p):
        x, y, z = p.T; g = np.arctan2(y, x); q = p + vec(0, 0, 1) * (.040 * np.exp(-((x + .02) ** 2 + (y - .01) ** 2) / .0085) + .020 * np.exp(-((x - .08) ** 2 + (y + .06) ** 2) / .004))[:, None]; ribs = .0045 * np.cos(g * 10) * step(.02, .10, np.hypot(x, y)); wrinkle = .0045 * noise(p * vec(22, 22, 12), 3) + .0028 * noise(p * vec(70, 70, 40), 4) + .0014 * noise(p * 130, 14) - .005 * np.maximum(0, 1 - np.abs(noise(p * vec(14, 14, 6), 8)) * 6); d = ellipsoid(q, (0, 0, .092), R) - ribs + wrinkle; d = blend(d, ellipsoid(p, (0, 0, .028), (.172, .162, .034)) + wrinkle * .6, .045); shell = np.maximum(d, -(d + .017)); d = np.maximum(shell, -hole(p)); pulp = np.maximum(ellipsoid(q, (0, 0, .055), R * vec(.9, .9, .62)) + .012 * noise(p * 34, 9) + .006 * noise(p * 90, 10), d * 0 - 9); return np.maximum(np.minimum(d, pulp), .004 - z)
    lo, hi = sculpt(f, (-.24, -.24, -.004), (.24, .24, .26), .0032, 4000, m, keep=True, calm=3)
    for k in (lo, hi):
        q = k.v; d = ellipsoid(q + vec(0, 0, 1) * (.040 * np.exp(-((q[:, 0] + .02) ** 2 + (q[:, 1] - .01) ** 2) / .0085) + .020 * np.exp(-((q[:, 0] - .08) ** 2 + (q[:, 1] + .06) ** 2) / .004))[:, None], (0, 0, .092), R); k.extra = np.clip(np.where(d < -.020, 1., .2 + .6 * np.exp(-np.maximum(hole(q), 0) / .022)), 0, 1).astype(np.float32)
    out, high = [lo], [[hi]]; black = SEEDS()
    for i in range(38): u, w = r.normal(.040, .036), r.normal(-.150, .040); z = r.uniform(.050, .080) if w > -.150 else .012; s = seed(black); s.move((u, w, max(z, .012)), turned(*r.uniform(-50, 50, 2), r.uniform(0, 360))); out.append(s); high.append([s])
    stalk = tube(smooth_path([(-.02, .01, .175), (-.026, .018, .205), (-.052, .030, .226), (-.10, .034, .222), (-.15, .06, .17), (-.20, .11, .05), (-.25, .16, .03)], 22), np.interp(np.linspace(0, 1, 22), [0, .1, .3, 1], [.011, .0065, .0050, .0045]), 7, plain('dead_vine', (srgb('5d4a30'), srgb('2a1e13')), .92, grain=130, relief=.002, stretch=(1, 1, .1))); out.append(stalk); high.append([stalk]); return out, high


def seed(m): s = lathe([(.001, -1), (.8, -.55), (1, .1), (.55, .75), (.001, 1)], 6, m); s.v = s.v * vec(.0042, .0018, .0068); return s


def split():
    """The second: broken open into two dried halves."""
    m = rind(); out, high = [], []; black = SEEDS()
    for s, at, turn in ((-1, (-.072, .0, .062), turned(x=-8, y=-46, z=14)), (1, (.085, -.018, .058), turned(x=12, y=40, z=-10))):
        def f(p, s=s):
            g = np.arctan2(p[:, 1], p[:, 2]); wr = .0045 * noise(p * vec(30, 12, 30), 3 + s) + .0025 * noise(p * 70, 5); d = ellipsoid(p, (0, 0, 0), (.108, .118, .098)) + wr - .003 * np.cos(g * 9); cutx = s * p[:, 0] * -1 - .004 + .012 * np.sin(g * 5 + s) + .007 * noise(p * 45, 7); shell = np.maximum(np.maximum(d, -(d + .013 + .004 * noise(p * 25, 9))), cutx); stringy = np.maximum(np.maximum(d + .010, -(ellipsoid(p, (0, 0, 0), (.062, .078, .060)) + .010 * noise(p * 40, 11) + .006 * noise(p * vec(20, 90, 90), 12))), cutx + .010); return np.minimum(shell, stringy)
        lo, hi = sculpt(f, (-.13, -.14, -.12), (.13, .14, .12), .0029, 1800, m, keep=True, calm=3)
        for k in (lo, hi): d = ellipsoid(k.v, (0, 0, 0), (.108, .118, .098)); k.extra = np.where(d < -.007, 1., .35).astype(np.float32)
        here = []
        for i in range(16): a, b = r.uniform(0, 6.28), r.uniform(.3, 1.0); w = np.array([s * r.uniform(.35, 1), math.cos(a) * b, math.sin(a) * b]); w = w / length(w) * np.array([.060, .076, .058]); here.append(seed(black).move(w, turned(*r.uniform(0, 360, 3))))
        pair = [(lo, [hi])] + [(k, [k]) for k in here]; T = np.array(at) + np.r_[SECOND, bed1(*SECOND) + .012]
        for a, b in pair: [k.move(T, turn) for k in {id(k): k for k in [a] + b}.values()]; out.append(a); high.append(b)
    for i in range(22): x, y = SECOND + r.normal(0, .07, 2) + (0, -.09); s = seed(black).move((x, y, bed1(x, y) + .020), turned(r.uniform(70, 110), 0, r.uniform(0, 360))); out.append(s); high.append([s])
    return out, high


# ------------------------------------------------------------------------------------------------ vines and the frame
def leaf(at, way, size, m, seed_):
    """A lobed leaf that has dried and rolled itself up."""
    q = np.random.default_rng(seed_); n = 6; u = np.linspace(0, 1, n); wide = size * .5 * np.array([.10, .92, .74, .86, .46, .04]); roll_ = q.uniform(1.0, 2.6); way = np.array(way, float); way /= length(way); side = np.cross(way, (0, 0, 1.)); side = side / length(side) if length(side) > .1 else np.array([1., 0, 0]); up = np.cross(side, way); V, R = [], []; droop = q.uniform(.6, 1.9)
    for i in range(n):
        a = u[i] * droop; c = np.array(at) + size * (way * math.sin(a) / droop * 1.2 + up * -(1 - math.cos(a)) / droop * 1.0)
        for k in (-1, -.5, 0, .5, 1): t = k * roll_ * (.5 + .5 * u[i]); V.append(c + side * wide[i] * math.sin(t) / max(roll_, .1) * 1.4 + up * wide[i] * (1 - math.cos(t)) / roll_ * 1.4 + q.normal(0, size * .012, 3)); R.append((k * wide[i], 0, u[i] * size))
    f = grid_faces(n, 5); return Part(np.array(V), f, m, np.array(R) + seed_ * .37)


def dead_leaf():
    def build(t):
        x, y, z = t.xyz(t.rest); vein = t.step(((z * 40 + x.abs() * 55).fract() - .5).abs(), .06, .0); big = t.noise(30, 4); fine = t.noise(260, 3); c = t.mix(srgb('7d5f38'), srgb('40291a'), t.step(big, .35, .65)); c = t.mix(c, srgb('a88a58'), vein * .5); c = t.mix(c, srgb('1f140c'), t.step(t.noise(75, 4), .60, .68) * .8); t.done(t.times(c, .7 + fine * .6), .9, 0., vein * .0012 + fine * .0005)
    return surface('dead_leaf', build)


def creeping():
    """What is left of the plants: vines over the soil, leaves that crumble, tendrils."""
    out = []; m = plain('dead_vine', (srgb('5d4a30'), srgb('2a1e13')), .92, grain=130, relief=.002, stretch=(1, 1, .1)); lm = dead_leaf()
    def grow(x, y, a, long, w, seed_, depth=0):
        q = np.random.default_rng(seed_); pts, run = [], 0
        while run < long: free = np.hypot(x, y); off = np.array([x, y]) - SECOND; way = math.atan2(off[1], off[0]); pts.append((x, y, bed1(x, y) + .020 + w + max(0, .055 * math.sin(run * 11 + seed_)) * (depth == 0) + (.006 if free < 1.2 else 0))); step_ = q.uniform(.05, .09); a += q.normal(0, .26) + (.35 * math.sin(math.atan2(y, x) - a) if free < .27 else 0); a = way if length(off) < .24 else a; x += math.cos(a) * step_; y += math.sin(a) * step_; run += step_
        line = smooth_path(pts, max(6, len(pts))); out.append(tube(line, np.interp(np.linspace(0, 1, len(line)), [0, .7, 1], [w, w * .6, w * .25]), 5 if depth == 0 else 3, m))
        for i in range(1, len(line) - 1):
            if q.random() < (.34 if depth == 0 else .42):
                g = q.uniform(0, 6.28); d = np.array([math.cos(g), math.sin(g), q.uniform(.35, 1.1)]); l = q.uniform(.03, .07); e = line[i] + d * l; out.append(tube(np.array([line[i], line[i] + d * l * .55 + (0, 0, .006), e]), [.0022, .0017, .0013], 3, m, caps=False)); out.append(leaf(e, d * vec(1, 1, .3), q.uniform(.05, .105), lm, seed_ * 31 + i))
            elif q.random() < .10: g = np.linspace(0, q.uniform(9, 16), 20); k = np.linspace(1, .2, 20); c = line[i]; out.append(tube(np.stack([c[0] + .016 * k * np.cos(g), c[1] + .016 * k * np.sin(g), c[2] + g * .0035], 1), .0011, 3, m, caps=False))
        if depth < 1:
            for k in range(3): i = int(q.uniform(.15, .85) * len(line)); grow(line[i][0], line[i][1], a + q.choice([-1, 1]) * q.uniform(.6, 1.5), long * q.uniform(.3, .5), w * .6, seed_ * 7 + k, 1)
    for i, (x, y, a, long, w) in enumerate(((-.25, .16, 2.8, 1.5, .0062), (-1.25, .55, -.5, 2.1, .0068), (1.7, -.55, 2.5, 1.5, .0058), (.40, .72, 1.0, 1.4, .0055), (-1.9, -1.15, .4, 1.8, .0062), (1.3, 1.1, -.4, 1.4, .0055), (-.5, -1.5, -.2, 1.7, .0055))): grow(x, y, a, long, w, 40 + i)
    for i in range(40): a, d = r.uniform(0, 6.28), r.uniform(.28, 2.4); x, y = d * math.cos(a), d * math.sin(a); g = r.uniform(0, 6.28); out.append(leaf((x, y, bed1(x, y) + r.uniform(.022, .040)), (math.cos(g), math.sin(g), .05), r.uniform(.045, .09), lm, 900 + i))
    return out


def frame():
    """Crossed sticks with a bar and strings: one end still stands, the other lies on the ground."""
    wood_, ties = [], []; hemp = fibre('hemp', srgb('8f7850'), srgb('463620')); m = plain('dead_vine', (srgb('5d4a30'), srgb('2a1e13')), .92, grain=130, relief=.002, stretch=(1, 1, .1)); lm = dead_leaf()
    top, low = np.array([1.10, 2.05, 1.30]), np.array([-1.45, 1.62, bed1(-1.45, 1.62) + .035]); g0 = lambda x, y, up=-.12: (x, y, bed1(x, y) + up); bar = [top + (top - low) * .08 + (0, 0, .03), top + (0, 0, .032), (top + low) / 2 + (0, 0, .015), low]
    wood_.append(timber(bar, np.linspace(.023, .016, 14), 8, seed=7))
    for i, (a, b) in enumerate(((g0(.92, 1.48), top + (.06, .10, .24)), (g0(1.42, 2.62), top + (-.06, -.11, .20)), (g0(-1.75, 1.22, .03), g0(-.35, 2.42, .05)), (g0(-1.10, 2.62, .035), g0(-.62, 1.10, .10)), (g0(.95, .98, .03), g0(2.1, 1.45, .035)))): a, b = np.array(a), np.array(b); mid = (a + b) / 2 + r.normal(0, .015, 3) * (1, 1, .3); wood_.append(timber([a, mid, b], np.linspace(.024, .016, 9), 7, seed=i))
    way = (top - low) / length(top - low); ties.append(bound(top + (0, 0, .015), way, .042, .055, .0045, hemp)); ties.append(bound(top + (0, 0, .02), (.1, .3, 1.), .040, .055, .0045, hemp)); ties.append(bound(np.array(g0(-1.0, 1.86, .05)), (.75, .6, 0), .030, .05, .0045, hemp))
    for i, u in enumerate((.10, .20, .31, .42, .55, .68, .80)):
        a = top + (low - top) * u; h = a[2] - bed1(a[0], a[1]); loose = i in (1, 4); long = h * (.55 if loose else 1.) - .01; b = a + (r.uniform(-.05, .05), r.uniform(-.16, .10), -long); pts = [a, (a + b) / 2 + (r.uniform(-.04, .04), r.uniform(-.03, .03), 0), b]
        if not loose: c = b[:2] + r.uniform(-.25, .25, 2); pts += [np.array(g0(*((b[:2] + c) / 2), .020)), np.array(g0(*c, .020))]
        line = smooth_path(pts, 14); line[:, 2] = np.maximum(line[:, 2], bed(line[:, 0], line[:, 1]) + .016); ties.append(tube(line, .0026, 4, hemp))
        if i != 2:          # the bean that once climbed here
            t, u_, w = frames(line); g = np.linspace(0, 11 + i, 14); v = line + .017 * (np.cos(g)[:, None] * u_ + np.sin(g)[:, None] * w); ties.append(tube(smooth_path(v, 30), np.linspace(.0036, .0014, 30), 3, m))
            for k in range(1, 13, 2):
                d = np.array([r.normal(), r.normal(), r.uniform(-.8, .2)]); d /= length(d); ties.append(leaf(v[k], d, r.uniform(.05, .095), lm, 1500 + i * 20 + k))
                if k % 4 == 1 and v[k][2] > .35: l = r.uniform(.07, .11); e = v[k]; ties.append(tube(smooth_path([e, e + (.004, .003, -l * .5), e + (.014, .004, -l)], 7), np.array([.0012, .0034, .0046, .0034, .0046, .0034, .0008]), 5, plain('pod', (srgb('8a6d42'), srgb('4a3420')), .85, grain=120), flat=.55))
    return wood_, ties


# ------------------------------------------------------------------------------------------------ all of it
def look_of(t, x, y, z, pos):
    """Pale crusts, damp long gone from between the plates, a stain where the melon has leaked."""
    big = t.noise(.9, 5, .6, pos); mid = t.noise(4., 5, .65, pos); wide, near = t.open(.30, samples=24), t.open(.045, samples=20); shade = (wide * .5 + .5) * (near * .55 + .45) * 1.12; B = 1 / BRIGHT; c = t.mix((B, B * .97, B * .92), (B * .68, B * .60, B * .52), t.step(big * .6 + mid * .4, .40, .62)); c = t.mix(c, (1., .95, .86), t.step(mid, .54, .66) * .45); c = t.mix(c, (B * .45, B * .36, B * .28), t.extra * .80); stain = ((x - .03) ** 2. + (y + .08) ** 2.) ** .5; c = t.mix(c, (B * .30, B * .20, B * .14), t.step(stain + (mid - .5) * .22, .32, .16) * .85); return t.times(c, shade)


VIEWS = {'front': ((0, .45, .12), (0, -3.6, 1.45), 34, (1600, 1000)), 'three': ((0, .3, .10), (1.9, -2.1, 1.25), 34, (1600, 1000)), 'close': ((.02, -.02, .08), (-.16, -.62, .34), 38, (1500, 1000)), 'split': ((.34, .60, .07), (.62, .10, .34), 38, (1500, 1000)), 'plates': ((-.45, -.55, .02), (-.25, -1.05, .30), 38, (1500, 1000)), 'frame': ((0, 1.8, .5), (-.9, -1.3, .95), 34, (1500, 1000))}
LIGHTS = [('SUN', (-5, -2.5, 3.6), (0, 0, 0), 4.6, (1, .88, .70), 1), ('AREA', (3, 2, 4), (0, 0, 0), 90, (.70, .82, 1), 4.)]
if not ARGS or ARGS[0] != 'look':
    bpy.ops.wm.read_factory_settings(use_empty=True); count = lambda ps: sum(sum(len(f) - 2 for f in p.f) for p in ps); STUFF.update(mud=mud_tile(), cracked=cracked_tile(), timber=timber_tile(), hewn=None); print('tiles drawn', flush=True); STUFF['hewn'] = STUFF['mud']
    crust, base, clods = plates(), land(), lumps(); wood_, ties = frame(); green = creeping(); (a, ha), (b, hb) = sunken(), split(); lift_ = bed1(0, 0) + .010; [p.move((0, 0, lift_)) for p in {id(k): k for k in a + [k for h in ha for k in h]}.values()]; print('plates', count([crust]), 'land', count([base]), 'clods', count(clods), 'frame', count(wood_), 'ties', count(ties), 'vines', count(green), 'melons', count(a + b), flush=True)
    garden = assemble('garden', [crust, base] + clods + wood_); hi = together('high', spread(a + b, ha + hb)); fruit = together('melons', a + b); growth = together('vines', green + ties)
    unwrap(fruit, 60, .003); bake(fruit, 'melons', 2048, [hi], .006, small={'orm': 1024}, two_sided=True, apart=True); unwrap(growth, 66, .0012); bake(growth, 'dead_vines', 1024, small={'orm': 512}, two_sided=True); tint([garden], look_of); export(NAME, [garden, fruit, growth], quality=88, colours=True)
look(NAME, VIEWS, LIGHTS, world=(.55, .65, .80), power=.45, ground=None, samples=64, only=ARGS[1].split(',') if len(ARGS) > 1 else None)
