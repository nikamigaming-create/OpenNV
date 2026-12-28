"""Two mutant heads of our own, in their own centimetres: 0,0,0 lies behind the bridge of the nose, their right is +x, y goes forward."""
from kit import *
from gear import lathe, frame

def seated(solid, start, towards):
    """Where a line from outside meets the skin, and which way the skin faces there."""
    x = np.asarray(start, F)[None].copy(); t = np.asarray(towards, F) - x[0]; t /= np.linalg.norm(t)
    for _ in range(90):
        d = solid(x); x = x + t * d[:, None] * .6
        if abs(d[0]) < .02: break
    e = .1 * np.eye(3, dtype=F); g = np.array([solid(x + e[i])[0] - solid(x - e[i])[0] for i in range(3)])
    return x[0], g / np.linalg.norm(g)

class Head:
    """What both have in common: lids, lips, ears, cracked hide, teeth. A head of its own gives the masses and the folds."""
    cave = ((0, 4.8, -9.6), (7.4, 7., 3.3)); warts = (); wound = None; pout = None; taut = (); hide_plates = 1.; teeth_shown = True

    # ---- shape
    def solid(s, P):
        d = s.masses(P); d = s.lips(P, d)
        for eye in s.eyes: d = s.lids(P, d, **eye)
        d = s.ears(P, d)
        for at, r in s.warts:
            near = nrm(P - at) < r * 3 + .8
            if near.any(): d[near] = su(d[near], ell(P[near], at, (r, r, r * .9)), .28 * r + .08)
        neck = cone(P, (0, -6, -6), (0, -13, -30), *s.neck); d = su(d, neck, 4)
        return su(d, both(P, lambda q: cone(q, (9.6, -6, -6), (4.5, -1, -28), 2.6, 2.2)), 2.4)
    def lids(s, P, d, at, r, open_, low=0., tilt=0.):
        """Heavy lids over a ball. low: how far the slit hangs under the middle; tilt: rise per centimetre outwards."""
        side = np.sign(at[0]); near = (nrm(P - V3(*at)) < r * 3) & (P[:, 0] * side > 0)
        if not near.any(): return d
        q = P[near] - V3(*at); out = q[:, 0] * side; ball = nrm(q); w = r * 1.14
        slit = np.abs(q[:, 2] + low - tilt * out + .035 * q[:, 0] ** 2 * np.sign(q[:, 2] + low)) - open_ * np.clip(1 - (out / w) ** 2, -1, 1); slit = np.maximum(slit, -q[:, 1])
        e = su(d[near], np.maximum(ball - r - .42, -(ball - r - .05)), .7); e = ss(e, np.maximum(ball - r - .05, -(P[near, 1] - 3)), .1); e = ss(e, np.maximum(slit, np.abs(q[:, 0]) - w - .1), .18)
        d = d.copy(); d[near] = e; return d
    def lips(s, P, d):
        x, y, z = P.T; w = s.wide; (uy, ur, uz), (ly, lr, lz), corner = s.upper, s.lower, s.corner
        def line(mid, rise, r):
            a = [(k * w, corner, s.line(w)) for k in (-1, 1)]; b = lambda k: (k * w * .62, corner + (mid - corner) * .74, s.line(w * .62) + rise * .85); c = lambda k: (k * w * .22, mid, s.line(w * .22) + rise)
            return bez([a[0], b(-1), c(-1), c(1), b(1), a[1]], 30)
        radius = lambda r: r * (.62 + .38 * np.sin(np.linspace(0, np.pi, 26)))
        for mid, r, rise, k in ((uy, ur, uz, 1.2), (ly, lr, -lz, 2.)): l = line(mid, rise, r); d = su(d, tube(P, l, np.interp(np.linspace(0, 1, len(l)), np.linspace(0, 1, 26), radius(r)), .4), k)
        slot = np.abs(z - s.line(x)) - np.clip(s.gap * (1 - (np.abs(x) / (w - .5)) ** 4), -2, 2); slot = np.maximum.reduce([slot, np.abs(x) - w + .5, -(y - 1)])
        d = d if s.pout is None else su(d, ell(P, s.pout, (4.0, 2.1, 2.2), turn(0, -7, 0)), 1.5); d = ss(d, slot * .8, min(.35, s.gap * .7)); return ss(d, ell(P, *s.cave), .5)
    def ear(s, P, d, k, size=1., notches=()):
        """A big cauliflower; notches are bites that somebody took: (y, z, radius)."""
        q = (P * V3(k, 1, 1) - V3(s.ear_at[0], s.ear_at[1], s.ear_at[2])) / size; near = nrm(q) < 9
        if not near.any(): return d
        q = q[near]; e = su(ell(q, (0, 0, 0), (1., 2.7, 4.1), turn(0, -8, 24)), tube(q, bez([(-.4, 2., -3.4), (.8, 1.4, .2), (1.2, -.2, 3.6), (1.8, -2.7, 2.4), (1.4, -2.9, -1.6), (.2, -.8, -4.)], 22), .78, .4), .5)
        e = ss(e, ell(q, (1.7, .2, -.4), (1.3, 1.6, 2.4), turn(0, -8, 24)), .5); e = su(e, tube(q, bez([(.6, 1.2, 1.8), (1.1, -.6, 1.4), (1.2, -1.4, -.8)], 12), .42, .3), .4)
        for y, z, r in notches: e = ss(e, nrm((q - V3(0, y, z)) * V3(.15, 1, 1)) - r, .3)
        d = d.copy(); d[near] = su(d[near], e * size, .8); return d

    # ---- skin
    def sculpt(s, step):
        p, q = mesh_of(lambda P: np.maximum(s.solid(P), -(P[:, 2] + 28)), (-20, -28, -29), (20, 24, 21), step); k = Skin(p, q); log(s.name, len(p)); k.smooth(2, .5); x, y, z = k.p.T
        front = smooth01(k.n[:, 1], -.1, .4); k.push(fbm(k.p, 6.5, s.seed, 2) * .40 + fbm(k.p, 2.6, s.seed + 2, 2) * .17 * front)
        D = s.folds(k, np.zeros(len(k.p), F)); r = np.random.default_rng(s.seed + 1)
        for x0, x1, z0, z1, n, lean in s.wrinkles:          # many short creases, as on an elephant
            for _ in range(n):
                cx, cz, w = r.uniform(x0, x1) * r.choice([-1, 1]), r.uniform(z0, z1), r.uniform(.8, 2.3); t = np.sign(cx) * lean * w; D += k.stroke([(cx - w * (1 - abs(lean)), cz + t + r.uniform(-.1, .1)), (cx, cz + r.uniform(-.1, .15)), (cx + w * (1 - abs(lean)), cz - t + r.uniform(-.1, .1))], r.uniform(.13, .24), r.uniform(.14, .34))
        D += smooth01(-z, 17, 21) * (ridged(k.p * np.array([1, 1, .35], F), 2.6, 71, 2) - .75) * -.5
        # hide in plates: coarse in some places, fine in others, and none where it is drawn tight over bone
        taut = np.zeros(len(k.p), F)
        for at, reach in s.taut: taut = np.maximum(taut, np.exp(-(nrm((k.p - V3(*at)) / V3(*reach) + .22 * np.stack([noise(k.p, 1.9, a) for a in (4, 5, 6)], 1)) ** 4)))
        w = (k.p + np.stack([noise(k.p, 2.4, a) * 1.1 for a in (1, 2, 3)], 1)) * np.array([.8, .8, 1.25], F); loud = smooth01(fbm(k.p, 5, 61, 2), -.30, .30); size = smooth01(fbm(k.p, 6.5, 83, 2), -.12, .12)
        hide = np.clip(smooth01(z, 2.8, 6.5) + .8 * smooth01(np.abs(x), 5.5, 9.) + .7 * smooth01(-z, 11, 14) + .5 * smooth01(-y, -2, 4), .18, 1) * (1 - .92 * taut); k.m['hide'] = hide; k.m['taut'] = taut
        for grain, share, deep, up in ((s.plate * 1.75, size, .17, .11), (s.plate * .72, 1 - size, .10, .05)): f1, f2, who = cells(w, grain, 7 + s.seed); D += s.hide_plates * hide * share * (.12 + .88 * loud) * (-deep * np.exp(-((f2 - f1) / (.15 * grain)) ** 2) + up * (who - .5))
        f1, f2, _ = cells(w, .55, 9); D += (1 - .8 * taut) * (-.060 * np.exp(-((f2 - f1) / .09) ** 2)); D += fbm(k.p, .9, 31, 3) * .08 * (1 - .75 * taut)
        wart = np.zeros(len(k.p), F)
        for at, r_ in s.warts: wart = np.maximum(wart, np.exp(-(np.maximum(nrm(k.p - at) - r_ * .8, 0) / (.5 * r_)) ** 2))
        D = D * (1 - .7 * wart) + wart * fbm(k.p, .55, 51, 2) * .12; k.push(D); k.m['cup'] = k.cup(7); k.m['wart'] = wart; k.m['bare'] = np.zeros(len(k.p), F)
        # lips and sore places
        l = s.line(x); t = np.where(z > l, (z - l) / (s.upper[1] * 1.05), (l - z) / (s.lower[1] * 1.55)) + .22 * noise(k.p, 1.1, 91); k.m['lip'] = smooth01(1.15 - t, 0, .55) * np.where(z > l, .55, 1.) * smooth01(s.wide + .6 - np.abs(x), 0, 1.6) * smooth01(y, 6, 9); raw = np.zeros(len(k.p), F)
        for e in s.eyes: raw = np.maximum(raw, .75 * np.exp(-(nrm(k.p - V3(*e['at']) - V3(0, e['r'], 0)) / (e['r'] * 1.1)) ** 2))
        k.m['raw'] = np.clip(np.maximum(raw, s.sores(k)), 0, 1); k.m['wet'] = np.clip(1.2 * k.m['lip'] + .8 * raw + .75 * np.exp(-((z - s.brow(x)) / 1.6) ** 2) * smooth01(y, 9, 13) + .7 * np.exp(-(nrm((k.p - V3(0, 16.5, -2)) / V3(4.2, 3, 2.4)) ** 2)), 0, 1); return k
    def brow(s, x): return 3.2 + .30 * np.abs(x)
    def sores(s, k): return 0

    # ---- what is in the mouth, and the eyes
    def gumline(s, low): return [(x, s.arch[0] - s.arch[1] * abs(x / s.wide) ** 2.3 + (s.under if low else 0), s.line(x)) for x in np.linspace(-s.wide * .92, s.wide * .92, 15)]
    def pegs(s, low):
        """Place, half width, half thickness, length, lean of every tooth."""
        r = np.random.default_rng(s.seed + (12 if low else 5)); w0, h0, up = (s.low_teeth if low else s.up_teeth); n = int(s.wide * 1.86 / (2.12 * w0)); out = []
        for i in range(n):
            a = (i - (n - 1) / 2) / ((n - 1) / 2); x = a * s.wide * .84; w = w0 * r.uniform(.88, 1.1) * (1 - .15 * abs(a)); h = h0 * r.uniform(.82, 1.12) * (1 - .18 * abs(a)); tip = up + r.uniform(-.15, .2)
            if (low, i) in s.missing: continue
            if (low, i) in s.tusks: h *= 1.35; tip += .55; w *= 1.15
            y = s.arch[0] - s.arch[1] * abs(a) ** 2.3 + (s.under if low else 0); z = s.line(x) + (tip - h if low else -tip + h); out.append(((x, y, z), w, w * .62, h, r.uniform(-9, 9)))
        return out
    def tooth(s, P, at, w, t, h, lean, low):
        q = (P - V3(*at)) @ turn(0, lean, 0); up = q[:, 2] * (1 if low else -1); k = np.clip(up / h, -.2, 1.2); r = np.stack([w * (.80 + .24 * np.sin(k * 2.2)), t * (1 - .35 * k)], 1)
        d = (((np.abs(q[:, 0]) / r[:, 0]) ** 2.7 + (np.abs(q[:, 1]) / r[:, 1]) ** 2.7) ** (1 / 2.7) - 1) * min(w, t); return si(d, np.abs(up - h / 2) - h / 2, .3)
    def teeth(s, low, step=.12):
        P, Q, root, who, n = [], [], [], [], 0
        for i, t in enumerate(s.pegs(low)):
            a = np.array(t[0]); m = Skin(*mesh_of(lambda X: s.tooth(X, *t, low), a - 4, a + 4, step)); m.push(fbm(m.p, .5, i + 90, 3) * .06 + fbm(m.p * np.array([4, 4, .8], F), .9, i, 2) * .03); u = (m.p[:, 2] - a[2]) * (1 if low else -1); P.append(m.p); Q.append(m.q + n); n += len(m.p); root.append(1 - np.clip(u / t[3], 0, 1)); who.append(np.full(len(m.p), (i * .37) % 1))
        k = Skin(np.concatenate(P), np.concatenate(Q)); k.m = {'root': np.concatenate(root), 'who': np.concatenate(who)}; return k
    def gums(s, low, step=.18):
        w, h, tip = s.low_teeth if low else s.up_teeth; sg = -1 if low else 1; line = [(x, y - .25, z + sg * (h - tip) * .86) for x, y, z in s.gumline(low)]; c = V3(*s.cave[0])
        def f(P):
            d = tube(P, line, 1.05, .3); return su(d, ell(P, (0, c[1] + .8, s.line(0) - 1.9), (4.2, 6.4, 1.25)), .8) if low else d
        k = Skin(*mesh_of(f, (-11, -5, s.line(0) - 8), (11, 17, s.line(0) + 7), step)); k.push(fbm(k.p, .8, 77, 3) * .09); k.m = {'wet': smooth01(k.p[:, 1], 2, 9)}; return k
    def eyeballs(s):
        for e in s.eyes:
            c, r = V3(*e['at']), e['r'] * .985; d = V3(-.05 * np.sign(c[0]), 1, -.05); d /= np.linalg.norm(d); a = np.linspace(0, np.pi, 25); p, q = lathe([(max(r * np.sin(t), .001), r * np.cos(t)) for t in a[::-1]], c, d, 48); yield p, q, {'front': ((p - c) @ d) / r}
    def mask(s, reach=.4):
        """The face without its hollows: what straps and goggles lie on."""
        return lambda P: s.masses(P)

class Marcus(Head):
    """Old, heavy, sour. A narrow skull standing on a jaw like an anvil, a brow that comes down on the eyes, a lower lip pushed out and drawn up at one corner."""
    name = 'marcus'; seed = 3; neck = (13.0, 16.0); plate = 1.15; hide_plates = 2.1; wide = 6.9; gap = .245; corner = 11.4; upper = (15.9, 1.95, 1.80); lower = (17.2, 3.15, 3.05); pout = (1.7, 17.4, -13.7); ear_at = (11.6, -2.8, .6)
    arch = (13.0, 4.0); under = -.75; low_teeth = (.95, 2.7, .30); up_teeth = (1., 2.7, .35); missing = {(True, 5), (False, 1)}; tusks = set(); cave = ((0, 5.4, -11.3), (6.4, 7.0, 3.2)); taut = (((4.4, 15.6, 4.6), (4.2, 5, 1.7)), ((-4.6, 15.6, 4.4), (3.8, 5, 1.6)), ((8.8, 11., -2.4), (2.6, 5, 2.0)), ((-8.2, 11., -.9), (1.9, 5, 1.2)), ((0, 16.6, -.8), (3.2, 5, 2.6)), ((2.6, 11, 14.5), (4.6, 9, 2.6)))
    eyes = (dict(at=(-4.6, 8.9, .65), r=1.45, open_=.40, low=.20, tilt=.14), dict(at=(4.6, 9.1, .85), r=1.40, open_=.36, low=.14, tilt=.14))
    wrinkles = ((8, 12.5, -11, -1, 44, .55), (0, 7, 5.8, 12, 20, .05))
    def __init__(s):
        r = np.random.default_rng(8); s.warts = (); f = lambda P: s.lips(P, s.masses(P)); out = []
        # down his left side they stand in heaps: temple, under the eye, cheek, corner of the jaw
        for (x, z), spread, n, big in (((-8.6, 4.6), 1.2, 4, .62), ((-7.4, -2.6), 1.7, 8, 1.05), ((-9.6, -8.2), 2.0, 9, 1.35), ((-9.0, -15.2), 2.3, 9, 1.2), ((-3.3, -.9), .5, 2, .55), ((-12.6, -12.4), 1.8, 6, 1.0)):
            for i in range(n):
                a, l = r.uniform(0, 6.283), spread * np.sqrt(i / n); w = big * (1 if i == 0 else r.uniform(.32, .72)); at, n_ = seated(f, (1.25 * (x + l * np.cos(a)), 28, z + l * np.sin(a)), (x + l * np.cos(a), -2, z + l * np.sin(a))); out.append((at + n_ * w * .30, w))
        for x, z, w in ((8.6, -15.8, .55), (3.2, 10.4, .42), (9.6, -5.4, .45), (5.2, -18.6, .5)): at, n_ = seated(f, (x * 1.3, 28, z), (x, -2, z)); out.append((at + n_ * w * .25, w))
        s.warts = out
    def line(s, x): return -10.75 - .020 * x * x + .40 * smooth01(x, 2.2, 6.4) - .85 * smooth01(-x, 2.4, 6.6) - .24 * np.exp(-(x / 1.5) ** 2) + .15 * np.exp(-((np.abs(x) - 3.) / 1.5) ** 2)       # his right corner drawn up
    def masses(s, P):
        B = lambda f, k=None: both(P, f, k)
        d = ell(P, (0, -3.4, 6.6), (9.6, 13.0, 12.4)); d = su(d, box(P, (0, 2.0, 7.0), (7.6, 7.8, 6.2), 4.6), 3)                                               # the skull: tall and narrow
        d = su(d, ell(P, (0, 2.8, -12.0), (15.6, 12.6, 9.8)), 4); d = su(d, B(lambda q: ell(q, (12.0, 3.4, -14.6), (5.6, 8.2, 6.2))), 3.4)                  # and what it stands on
        d = su(d, ell(P, (0, 10.8, -17.0), (11.4, 7.0, 6.6)), 3.2); d = su(d, B(lambda q: ell(q, (4.2, 14.2, -18.4), (4.4, 2.5, 3.4))), 1.7); d = su(d, B(lambda q: ell(q, (9.8, 7.6, -14.6), (3.6, 4.6, 5.2), turn(0, 14, 0))), 2.4)     # chin, and jowls that hang beside it
        d = su(d, ell(P, (0, 10.2, -8.0), (7.8, 5.6, 5.4)), 2.8); d = su(d, ell(P, (0, 13.4, -7.2), (5.4, 2.7, 2.7)), 1.6)                                          # the long upper lip
        d = su(d, B(lambda q: tube(q, [(4.4, 11.6, -2.6), (7.8, 9.4, -2.6), (10., 4., -1.6)], [2.0, 2.7, 2.2], 1)), 2.2); d = su(d, B(lambda q: ell(q, (9.2, 7.0, -7.6), (3.3, 4.8, 4.8), turn(0, 10, 0))), 2.8)
        d = ss(d, B(lambda q: ell(q, (4.8, 14.4, .7), (3.5, 4.7, 2.2), turn(0, -14, 0))), 1.2)
        d = su(d, tube(P, bez([(-8.8, 3.4, 4.7), (-7.8, 10.2, 4.6), (-3.8, 14.9, 3.7), (0, 15.6, 3.1), (3.8, 15.0, 3.9), (7.8, 10.3, 4.9), (8.8, 3.4, 4.8)], 30), 1.1 + 1.65 * np.sin(np.linspace(0, np.pi, 30)) ** .6, 1), 2.8); d = su(d, B(lambda q: ell(q, (7.9, 6.2, 6.0), (2.9, 5.0, 4.4), turn(0, 0, 18))), 3)        # the brow, bent down to the nose
        d = su(d, B(lambda q: ell(q, (2.6, 14.6, 3.9), (2.0, 1.6, 2.0), turn(0, 24, 0))), .9); d = ss(d, ell(P, (0, 17.2, 4.6), (.55, 1.9, 2.4)), .7)                  # knotted over it
        d = su(d, tube(P, [(0, 12.8, 1.9), (.1, 14.0, -.3), (0, 14.6, -1.6)], [2.5, 3.0, 3.2], 1.2), 1.4); d = su(d, ell(P, (.1, 15.0, -1.8), (4.5, 2.2, 1.8)), .9); d = su(d, B(lambda q: ell(q, (5.1, 13.3, -2.1), (2.6, 2.5, 1.8), turn(0, 0, -20))), .8)
        return ss(d, B(lambda q: ell(q, (2.4, 15.9, -2.95), (1.35, 1.8, .75), turn(34, 0, -12))), .4)
    def ears(s, P, d): return s.ear(P, s.ear(P, d, -1, 1.), 1, .72)
    def folds(s, k, D):
        K = k.stroke
        for a in (1, -1):
            up = .5 if a > 0 else 0.                                                                                                                                  # the sneer pulls his right side together
            D += K([(a * 1.1, 8.8), (a * 1.7, 6.4), (a * .9, 3.8)], .46, .52); D += K([(a * 2.7, 9.2), (a * 3.6, 7.2), (a * 3.2, 5.6)], .34, .30)
            D += K([(a * 5.6, -2.6 + up), (a * 7.2, -5.6 + up), (a * 9.0, -10.4), (a * 9.8, -15.2), (a * 9.0, -19.)], 1.35, .85, .5); D += K([(a * 9.4, -6.2), (a * 11.4, -10.2), (a * 10.8, -15.6)], .80, 1.05, .5)      # beside the mouth, and where the jowl hangs
            D += K([(a * 2.9, -1.2), (a * 5., -1.9), (a * 7.6, -.2)], .42, .85); D += K([(a * 3.4, -2.3), (a * 5.4, -3.1), (a * 7.4, -2.0)], .30, .40)                                           # one heavy bag under the eye
            for i in range(3): D += K([(a * (7.0 + .3 * i), 1.3 - 1.0 * i), (a * (8.6 + .1 * i), 2.0 - 1.7 * i), (a * 9.8, 2.6 - 2.4 * i)], .20 + .04 * i, .30 + .1 * (i == 1))
        for x, z, h, w, e in ((-3.1, -5.8, 1.6, .80, .20), (.6, -5.6, 2.0, .90, .18), (3.9, -5.2, 1.7, .80, .24)): D += K([(x, z), (x * 1.06 + .1, z - h * .5), (x * 1.10, z - h)], w, e)       # the lip gathered, no two alike
        for i in range(3): D += K([(3.0 + .9 * i, .2 - .5 * i), (4.6 + .9 * i, -1.6 - .6 * i)], .24, .45)                                                                  # and wrinkles his nose
        for h, a0, a1, w, e in ((8.0, -7.2, 6.4, .50, .58), (9.9, -4.2, 7.0, .38, .40), (11.6, -5.6, 2.4, .30, .24)): D += K([(a0, h + .7), (a0 * .5, h + .3), (0, h - 1.2), (a1 * .5, h + .4), (a1, h + .7)], w, e)
        w = k.on(bez([(6.4, 9.6, 0), (7.6, 4.4, 0), (8.6, -1.6, 0), (8.2, -6.6, 0)])[:, :2]); d, _ = k.dist(w, 3); s.scar = np.exp(-(d / .55) ** 2); D += .20 * np.exp(-(d / .7) ** 2) - .42 * np.exp(-(d / .24) ** 2)      # an old cut through the brow
        return D + K([(-4.8, -14.9), (0, -15.6), (4.8, -14.9)], 1.0, .7) + K([(.2, -16.2), (-.2, -20.)], .8, .35)
    def sores(s, k):
        out = .35 * s.scar
        for at, w in s.warts[::3]: out = np.maximum(out, .8 * np.exp(-(nrm(k.p - at) / (w * 1.9)) ** 2) * (k.p[:, 0] < 0))
        return out

class Harry(Head):
    """Big and slow of thought. A small skull behind a ledge of bone, a jaw that comes out like a drawer."""
    name = 'harry'; seed = 11; neck = (12.0, 15.8); plate = 1.45; hide_plates = 2.2; wide = 8.2; gap = .42; corner = 9.4; upper = (12.5, 1.0, 1.05); lower = (16.2, 1.35, 1.75); ear_at = (12.4, -2.8, -.2)
    arch = (10.4, 4.0); under = 4.6; low_teeth = (.88, 3.4, 1.55); up_teeth = (.92, 2.0, .1); missing = {(True, 4), (False, 3), (False, 0), (False, 1)}; tusks = {(True, 1), (True, 6)}; cave = ((0, 5.2, -9.7), (7.7, 7.4, 3.4)); taut = (((4.6, 16., 4.4), (4.4, 5, 1.8)), ((9.0, 11., -2.2), (2.6, 5, 2.0)), ((-9.2, 10.6, -2.6), (2.2, 5, 1.8)), ((2.4, 17.6, -15.8), (4.4, 5, 2.6)), ((-5.6, 16., -17.0), (2.4, 5, 1.8)), ((.2, 16.8, -.6), (2.8, 5, 2.4)), ((-2.4, 10, 10.6), (4.2, 9, 1.8)))
    eyes = (dict(at=(4.75, 9.9, 1.1), r=1.62, open_=.38, low=.10, tilt=.17),)
    wrinkles = ((2, 9, -20, -16.5, 30, .12), (6, 10.8, -11, -1, 52, .5), (0, 9, 7, 12, 22, .05), (0, 7, -7.4, -4., 14, .75))
    def line(s, x): return -8.9 - .017 * x * x + .75 * smooth01(x, 2.5, 7.4)
    def masses(s, P):
        B = lambda f, k=None: both(P, f, k)
        d = ell(P, (0, -4.6, 4.4), (11.0, 13., 9.8)); d = su(d, ell(P, (0, 1.6, 6.6), (10., 8.8, 5.2)), 3); d = su(d, ell(P, (0, 1.8, -9.4), (13.8, 11.3, 11.4)), 4); d = su(d, B(lambda q: ell(q, (10.6, .6, -10.4), (4.2, 7.4, 8.0), turn(0, -6, 0))), 4)
        d = su(d, box(P, (0, 10.8, -16.2), (11.2, 6.2, 5.8), 4.3), 3.4); d = su(d, ell(P, (0, 14.8, -16.4), (4.8, 2.8, 3.0)), 2)                                # the drawer
        d = su(d, ell(P, (0, 9.2, -5.6), (7.8, 4.4, 4.8)), 2.6); d = su(d, B(lambda q: tube(q, [(4.2, 11.4, -2.), (8.6, 9.2, -1.4), (11.2, 4., -.4)], [2.3, 3.0, 2.5], 1)), 2.4); d = su(d, B(lambda q: ell(q, (9.6, 7.2, -7.), (3.4, 4.4, 5.2), turn(0, 14, 0))), 2.6)
        d = ss(d, B(lambda q: ell(q, (5.0, 14.2, 1.2), (3.7, 3.9, 2.2))), 1.4); d = su(d, tube(P, bez([(-11.2, 5., 4.8), (-8., 11.6, 5.0), (-4.2, 14.8, 3.6), (0, 15.2, 2.5), (4.2, 14.9, 3.3), (8., 11.7, 5.1), (11.2, 5., 5.0)], 30), 2.55, 1), 1.6)
        d = su(d, B(lambda q: ell(q, (2.9, 14.6, 4.6), (2.3, 1.8, 2.1), turn(0, 24, 0))), .9); d = ss(d, ell(P, (0, 17.2, 5.0), (.6, 2., 2.6)), .7); d = su(d, tube(P, [(0, 12.2, 3.), (.7, 13.8, .8), (.2, 15.4, -1.5)], [1.9, 2.1, 2.5], 1.2), 1.5)       # nose, broken once and never set
        d = su(d, ell(P, (.2, 15.9, -1.9), (2.9, 2.1, 1.9)), .9); d = su(d, B(lambda q: ell(q, (3.7, 13.8, -2.6), (2.1, 2.3, 1.7), turn(0, 0, -22))), .9); return ss(d, B(lambda q: ell(q, (2.0, 15.9, -3.3), (1.3, 1.5, 1.), turn(28, 0, -14))), .45)
    def ears(s, P, d): return s.ear(P, s.ear(P, d, -1, 1.05), 1, 1.1, ((-2.6, 3.4, 1.5), (-3.3, .2, 1.0), (.4, 4.6, .8)))
    def folds(s, k, D):
        K = k.stroke
        for a in (1, -1):
            D += K([(a * .8, 8.4), (a * 1.5, 6.), (a * .9, 3.)], .48, .75); D += K([(a * 2.7, 9.0), (a * 3.8, 7.0), (a * 3.2, 5.2)], .36, .65); D += K([(a * 3.6, -1.8), (a * 6.2, -4.2), (a * 9.4, -7.4), (a * 10.6, -13.)], .95, 2.0, .7); D += K([(a * 10.8, -5.4), (a * 12.2, -9.6), (a * 11.4, -15.)], .7, .9, .5)
            D += K([(a * 2.3, .5), (a * 3.8, -1.1)], .34, .70 if a > 0 else .35); D += K([(a * 3.6, -.4), (a * 5.4, -1.8)], .22, .35)

            for i in range(3): D += K([(a * (7.4 + .2 * i), 1.2 - 1.0 * i), (a * (8.8 + .1 * i), 1.4 - 1.5 * i), (a * 10.2, 1.5 - 2.2 * i)], .18 + .05 * i, .28 + .12 * (i == 1))
            for i, (b, c) in enumerate(((-1.1, .2), (-1.8, .1))): D += K([(a * 3.1, b), (a * 5.2, b - .5 - .2 * i), (a * 7.4, b + c + .5)], .22, .30)
            for i, (h, e) in enumerate(((1.9, .5), (1.2, .25), (2.1, .45), (1.5, .3)) if a > 0 else ((1.3, .3), (2.2, .55), (1.4, .25))): D += K([(a * (1. + i * 1.7), -5.0 + .1 * i), (a * (1.2 + i * 1.8), -5.0 - h)], .22 + .2 * e, e)
        for i, h in enumerate((7.8, 9.3, 10.7)): D += K([(-8 + .5 * i, h - 1.7), (-4, h - .2), (0, h - .9), (4, h), (8 - .5 * i, h - .9)], .42, .85 - .08 * i)
        # a cut from the brow over the cheek, sewn by himself
        w = k.on(bez([(7.6, 7.4, 0), (8.0, 3.6, 0), (7.4, -1.2, 0), (8.2, -5.2, 0)])[:, :2]); d, a = k.dist(w, 3); s.scar = .55 * np.exp(-(d / .8) ** 2) * (.6 + .5 * noise(k.p, 1.2, 4)); D += .26 * np.exp(-(d / .65) ** 2) - .32 * np.exp(-(d / .17) ** 2) - .12 * np.exp(-((((a * 11) % 1) - .5) / .13) ** 2) * (d < 1.1)
        return D + K([(-5.4, -12.4), (0, -13.5), (5.4, -12.4)], .75, 1.2) + K([(.2, -14.6), (-.2, -19.)], .55, .6)
    def sores(s, k): return s.scar

BY = {'marcus': Marcus, 'harry': Harry}
