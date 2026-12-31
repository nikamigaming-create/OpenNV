"""What the two mutants wear. Head gear in the head's centimetres, body gear in the body's (from the floor)."""
from kit import *; from gear import *; import trunk as B; from trunk import touch, belt_shell
R3 = lambda m: np.asarray(m, F)
HX, HO = V3(1.06, 1, 1), V3(0, 20, 224)                      # where the head sits on the body
def turned(row_profile, at, axis, seg=40, r=.15, **k): return lathe(rounded(row_profile, r), at, axis, seg, **k)
def torus(at, axis, big, thick, seg=28, sides=10):
    a = np.linspace(0, 2 * np.pi, sides + 1); return lathe([(big + thick * np.cos(t), thick * np.sin(t)) for t in a], at, axis, seg)
def rough(p, q, size, deep, seed): s = Skin(p, q); s.push(fbm(s.p, size, seed, 3) * deep); return s.p, s.q
def ribbed(G, line, r, mat, ring, every=3, ends='steel'):
    """A hose with its ribs, and a clamp at both ends."""
    G.add(*pipe(line, r, 14), mat); w = np.gradient(line, axis=0); n = len(line)
    for i in range(2, n - 2, every): G.add(*turned([(r * .95, -.3), (r * 1.2, -.3), (r * 1.2, .3), (r * .95, .3)], line[i], w[i], 18, .08), ring)
    for i in (1, n - 2): G.add(*turned([(r * .9, -1.), (r * 1.32, -1.), (r * 1.32, 1.), (r * .9, 1.)], line[i], w[i], 20, .12), ends)
def tap(G, at, axis, size=1., wheel='red'):
    """A stop cock: body, neck, spindle, wheel with spokes."""
    a = V3(*axis); a /= np.linalg.norm(a); at = V3(*at); R = frame(a); z = size
    G.add(*turned([(.001, -1.2 * z), (1.9 * z, -1.2 * z), (2.1 * z, 0), (1.9 * z, 1.6 * z), (1.1 * z, 2.2 * z), (1.1 * z, 3.4 * z), (1.5 * z, 3.6 * z), (1.5 * z, 4.3 * z), (.45 * z, 4.6 * z), (.45 * z, 7.0 * z), (.001, 7.0 * z)], at, a, 26, .16 * z), 'brass'); c = at + a * 6.3 * z; G.add(*torus(c, a, 2.6 * z, .42 * z), wheel)
    for i in range(3): t = np.radians(60 * i + 10); d = R @ np.array([np.cos(t), np.sin(t), 0]); G.add(*pipe([c - d * 2.5 * z, c, c + d * 2.5 * z], .26 * z, 8), wheel)
    G.add(*rivet(c + a * .5 * z, a, .6 * z, .4 * z, 6), 'steel')
def clamp(G, at, out, along, size=1., mat='steel'):
    """A joiner's clamp that grips a rim: C-shaped frame, screw, shoe and cross bar. out: away from the plate, along: the way the frame lies."""
    o = V3(*out); o /= np.linalg.norm(o); l = V3(*along); l = l - o * (l @ o); l /= np.linalg.norm(l); at = V3(*at); z = size; Q = lambda a, b: at + (l * a + o * b) * z
    G.add(*pipe(bez([Q(0, -1.8), Q(2.2, -2.2), Q(5.4, -1.8), Q(6.2, .8), Q(6.2, 4.8), Q(5.2, 6.6), Q(2.2, 6.9), Q(0, 6.8)], 36), .72 * z, 10), mat); G.add(*turned([(.001, 0), (1.25 * z, 0), (1.25 * z, 1.9 * z), (.001, 1.9 * z)], Q(0, 5.8), o, 18), mat)
    G.add(*pipe([Q(0, .9), Q(0, 5), Q(0, 10.4)], .42 * z, 10), 'steel'); [G.add(*torus(Q(0, h), o, .42 * z, .13 * z, 14, 6), 'steel') for h in np.arange(2., 10., .62)]; G.add(*turned([(.001, 0), (1.35 * z, 0), (1.2 * z, .8 * z), (.5 * z, 1.1 * z), (.001, 1.1 * z)], Q(0, .1), o, 18), 'iron')
    s = np.cross(l, o); G.add(*pipe([Q(0, 10.) - s * 2.7 * z, Q(0, 10.), Q(0, 10.) + s * 2.7 * z], .30 * z, 8), 'steel'); [G.add(*rivet(Q(0, 10.) + s * k * 2.7 * z, s * k, .42 * z, .3 * z, 8), 'steel') for k in (1, -1)]
def buckle(G, solid, x, z, rz, out=1.1, size=1., front=1):
    c, n = touch(solid, (x * 1.3, 60 * front, z), (x * .8, 0, z)); R = R3(frame(n) @ turn(0, 0, rz)); a = size
    for y in (0, 2.6): G.add(*block(c + n * out + R @ V3(0, y * a, 0), (3.3 * a, .42 * a, .34), .15, R), 'steel')
    for sx in (-1, 1): G.add(*block(c + n * out + R @ V3(sx * 3 * a, 1.3 * a, 0), (.42 * a, 1.6 * a, .34), .15, R), 'steel')
    G.add(*block(c + n * (out + .3) + R @ V3(0, 1.2 * a, 0), (.28, 1.7 * a, .2), .1, R), 'iron')
def on_line(P, a, c):
    """Distance from a line drawn on somebody seen from the front (x, z)."""
    a, c = np.array(a, F), np.array(c, F); v = c - a; q = P[:, [0, 2]] - a; t = np.clip(q @ v / (v @ v), 0, 1); return nrm(q - t[:, None] * v)

# ---- heads ---------------------------------------------------------------------------------------------------------------
def head_shell(solid, region, out, inn, lo=(-18, -20, -20), hi=(18, 20, 21), step=.17, k=.16): return belt_shell(solid, region, out, inn, lo, hi, step, k)
def marcus_head(H):
    import heads; G = Parts(); face = H.mask(); r = np.random.default_rng(2)
    # goggles, pushed up on the forehead: two cups of different make on one strap
    cups = []
    for k, tilt in ((1, .16), (-1, .02)):
        c, n = heads.seated(face, (k * 4.6, 30, 9.6 + tilt * 5), (k * 3.9, 0, 8.6 + tilt * 5)); n = n * V3(.7, 1, .35) + V3(0, 0, .06 + tilt); n /= np.linalg.norm(n); c = c - n * .3; cups.append((c, n)); G.add(*rough(*turned([(3.5, -1.3), (3.75, -.5), (3.6, .35), (2.9, .5)], c, n, 48, .25), 1.2, .08, 5), 'foam')
        if k > 0:
            G.add(*turned([(3.1, 0), (3.35, .3), (3.35, 1.6), (3.0, 2.0), (3.0, 2.4), (3.2, 2.6), (3.2, 3.4), (2.75, 3.7), (2.5, 3.6), (2.45, 3.)], c, n, 52, .14), 'iron'); G.add(*turned([(3.36, .7), (3.55, .8), (3.55, 1.2), (3.36, 1.3)], c, n, 52, .06), 'brass'); lens = 2.95
        else:
            G.add(*turned([(3.1, 0), (3.3, .3), (3.2, 1.7), (2.6, 2.2), (2.6, 4.6), (2.8, 4.8), (2.8, 5.6), (2.4, 5.9), (2.15, 5.8), (2.1, 5.2)], c, n, 48, .14), 'brass'); [G.add(*turned([(2.6, h), (2.78, h + .1), (2.78, h + .3), (2.6, h + .4)], c, n, 48, .05), 'iron') for h in (2.6, 3.2, 3.8)]; lens = 5.15
        w = 2.5 if k > 0 else 2.15; a = np.linspace(0, 1, 8); G.add(*lathe([(max(w * np.sin(t * 1.57), .001), lens + .45 * np.cos(t * 1.57)) for t in a[::-1]], c, n, 40), 'glass'); R = frame(n)
        for i in range(6): t = np.radians(60 * i + 15); d = R @ np.array([np.cos(t), np.sin(t), 0]); G.add(*rivet(c + d * 3.3 + n * .95, d, .22, .15, 8), 'steel')
    a, b = cups; G.add(*pipe(bez([a[0] + a[1] * 1.1 + V3(-2.8, 0, -.4), (a[0] + b[0]) / 2 + V3(0, 1.9, .1), b[0] + b[1] * 1.1 + V3(2.8, 0, .2)], 18), .5, 10), 'steel'); G.add(*block((a[0] + b[0]) / 2 + V3(0, 1.8, .1), (.8, .6, .75), .2), 'iron')
    band = lambda P: np.maximum(np.abs(P[:, 2] - (9.2 + .10 * P[:, 0] + .10 * np.minimum(P[:, 1], 6))) - 1.35, -np.maximum(np.abs(P[:, 0]) - 8.0, 4 - P[:, 1])); G.add(*head_shell(face, band, .42, -.1), 'strap')
    for x, z in ((12, 10.2), (-12, 8.0)): buckle_at, n = heads.seated(face, (x * 2, 12, z), (x * .3, 0, z)); R = R3(frame(n)); [G.add(*block(buckle_at + n * .6 + R @ V3(sx, 0, 0), (.22, 1.7, .2), .1, R), 'steel') for sx in (-.8, .8)]; [G.add(*block(buckle_at + n * .6 + R @ V3(0, sy, 0), (1., .22, .2), .1, R), 'steel') for sy in (-1.6, 1.6)]
    # headset: two sprung bows, a pad on the crown, one great cup and one small rest
    E = V3(14.6, -2.6, .2); X = V3(1, .10, .05); X /= np.linalg.norm(X); Rx = frame(X)
    for y, h, w in ((-.9, 20.6, .34), (-4.5, 21.4, .34)): G.add(*pipe(bez([(16.8, y * .7 - .6, 4.6), (16.3, y, 10.4), (12.4, y - .1, 16.8), (6.2, y - .2, h - .7), (0, y - .2, h), (-6.2, y - .2, h - .7), (-12.4, y - .1, 16.4), (-15.4, y, 10.2), (-15.4, y * .6 - 1, 6.6)], 64), w, 10), 'steel')
    G.add(*rough(*mesh_of(lambda P: si(np.abs(nrm((P - V3(0, -2.8, 3.)) * V3(1, 0, 1)) - 17.7) - .75, box(P, (0, -2.8, 20.4), (5.6, 2.7, 3), .9), .5), (-8, -7, 16), (8, 2, 24), .2), 2, .12, 4), 'leatherdark')
    for x, z, d in ((16.5, 9.4, 8), (-15.4, 9.2, -8)): G.add(*block((x, -2.7, z), (.55, 2.9, .7), .2, turn(0, d, 0)), 'iron')
    G.add(*rough(*turned([(3.0, -2.4), (5.3, -2.5), (5.9, -1.5), (5.6, -.4), (4.8, 0), (2.6, 0)], E, X, 56, .5), 1.4, .13, 9), 'foam'); G.add(*turned([(5.2, -.7), (5.75, -.4), (5.75, .5), (5.4, 1.3), (4.2, 2.5), (2.9, 2.9), (2.7, 2.6), (.001, 2.6)], E, X, 60, .3), 'cup'); G.add(*turned([(5.7, -.25), (5.95, -.1), (5.95, .3), (5.7, .45)], E, X, 60, .08), 'steel')
    G.add(*turned([(2.55, 2.5), (2.55, 3.4), (2.1, 3.7), (.9, 3.7), (.8, 4.2), (.001, 4.2)], E, X, 40, .14), 'iron')
    for i in range(12): t = np.radians(30 * i); d = Rx @ np.array([np.cos(t), np.sin(t), 0]); G.add(*block(E + d * 3.9 + X * 2.6, (.18, .75, .16), .06, R3(np.stack([np.cross(d, X), d, X], 1))), 'black')
    for i in range(4): t = np.radians(90 * i + 45); d = Rx @ np.array([np.cos(t), np.sin(t), 0]); G.add(*rivet(E + d * 1.7 + X * 3.68, X, .22, .14, 8), 'brass')
    for sy in (-1, 1): G.add(*pipe(bez([E + V3(1.0, 5.7 * sy * .8, 2.4), E + V3(1.8, 4.4 * sy, 6.), (16.8, -2.7 + sy * 1.6, 7.4)], 14), .36, 9), 'steel'); G.add(*rivet(E + V3(1.6, 4.6 * sy, 2.4), X, .7, .4, 12), 'iron')
    G.add(*rough(*turned([(.001, -1.0), (2.8, -1.), (3.0, .2), (2.2, .9), (.001, 1.0)], (-14.6, -2.6, 5.4), (-1, .1, .35), 36, .4), 1.2, .08, 2), 'leatherdark'); G.add(*turned([(.001, .7), (1.9, .7), (1.7, 1.5), (.001, 1.6)], (-14.6, -2.6, 5.4), (-1, .1, .35), 30), 'iron')
    # boom and microphone; its lead twists back to the cup
    P0 = E + X * 3.6 + V3(0, 1.6, -1.4); boom = bez([P0, P0 + V3(.4, 3.2, -3.2), (17.4, 7.6, -10.), (14.2, 13.4, -13.), (10.6, 16.6, -12.9)], 40); G.add(*pipe(boom, .34, 10), 'steel'); G.add(*turned([(.001, -1.), (1.3, -1.), (1.3, .8), (.001, 1.)], P0, X, 22), 'iron')
    m = boom[-1]; t = V3(-.85, .35, .30); t /= np.linalg.norm(t); G.add(*turned([(.001, -1.9), (.9, -1.8), (1.35, -.9), (1.35, .3), (1.1, .5)], m, t, 28), 'iron'); G.add(*rough(*turned([(1.2, .2), (1.72, .5), (1.85, 1.5), (1.45, 2.6), (.001, 3.0)], m, t, 28, .35), .5, .12, 3), 'foam')
    a = np.linspace(0, 2 * np.pi * 9, 90)[:, None]; bb = bez(boom[4:36:6] + V3(.1, 0, -.1), 90)[:90]; a = a[:len(bb)]; G.add(*pipe(bb + np.concatenate([np.cos(a) * .5, np.zeros_like(a), np.sin(a) * .5], 1), .15, 7), 'wirered')
    G.add(*pipe(bez([E + V3(1., -1.5, -5.4), (16.8, -4.6, -9.), (15.4, -7.4, -13.), (15.2, -9., -18.)], 26), .42, 10), 'rubber'); G.add(*turned([(.001, -1), (.8, -.9), (.8, .9), (.001, 1.)], E + V3(1., -1.5, -5.6), (0, -.2, -1), 16), 'brass')
    G.add(*block(E + X * 3.2 + V3(0, -1.6, 2.6), (.5, .55, .9), .15), 'iron'); G.add(*pipe([E + X * 3.6 + V3(0, -1.6, 2.6), E + X * 4.9 + V3(0, -1.7, 3.1)], .2, 8), 'steel'); return G
def harry_head(H):
    import heads; G = Parts(); face = lambda P: su(H.masses(P), ell(P, (-4.9, 11.6, 1.2), (3.8, 2.5, 3.2)), 2.); r = np.random.default_rng(6)
    # the strap that keeps the left eye shut: aslant round the whole head, a boiled pad where the eye is
    mid = lambda P: (P[:, 2] - (1.4 + .74 * (P[:, 0] + 4.9))) * .804; pad = lambda P: np.exp(-(nrm((P - V3(-4.9, 13, 1.2)) * V3(1, .3, 1)) / 3.5) ** 4)
    G.add(*rough(*head_shell(face, lambda P: np.abs(mid(P)) - 1.35 - 1.75 * pad(P), .55, -.15), 3, .16, 8), 'strap'); G.add(*head_shell(face, lambda P: (nrm(np.stack([(P[:, 0] + 4.9) * .95 + (P[:, 2] - 1.4) * .5, (P[:, 2] - 1.4) * .95 - (P[:, 0] + 4.9) * .5], 1) / V3(3.5, 2.5, 1)[:2]) - 1) * 2.5 + np.where(P[:, 1] < 4, 9., 0.), 1.05, .2), 'leatherdark')
    for x, k in ((7.6, 1.), (-9.6, 1.), (1.6, 1.), (-2.2, 1.6), (-7.6, 1.6)):
        for sg in ((-1, 1) if k > 1 else (0,)): z = 1.4 + .74 * (x + 4.9) + sg * .95; s, n = heads.seated(face, (x * 1.5, 30, z), (x * .8, 0, z)); G.add(*rivet(s + n * (.9 if k > 1 else .5), n, .42, .28, 12), 'steel')
    s, n = heads.seated(face, (-24, 12, -3.4), (-6, 2, -3.4)); R = R3(frame(n) @ turn(0, 0, 8)); [G.add(*block(s + n * .75 + R @ V3(a, 0, 0), (.3, 2.0, .28), .12, R), 'iron') for a in (-1.3, 1.3)]; [G.add(*block(s + n * .75 + R @ V3(0, b, 0), (1.5, .3, .28), .12, R), 'iron') for b in (-1.9, 1.9)]; G.add(*block(s + n * 1. + R @ V3(.2, 0, 0), (1.5, .2, .18), .08, R), 'steel')
    # topknot: stiff black bristle through a leather ring
    top = V3(0, -1.6, 13.0); G.add(*rough(*head_shell(H.mask(), lambda P: np.maximum(nrm((P - top) * V3(1, .8, 0)) - 5.2 - .8 * noise(P, 1.1, 5), 8 - P[:, 2]), .28, -.2), .5, .14, 3), 'hair'); ax = V3(.05, -.10, 1)
    s, n = heads.seated(H.mask(), top + V3(0, 0, 14), top); G.add(*rough(*turned([(2.0, .1), (3.1, .2), (3.3, 1.), (3.1, 1.9), (2.0, 2.)], s, ax, 32, .3), 1, .15, 2), 'strap'); G.add(*torus(s + ax * 1.1, ax, 3.25, .26), 'iron')
    for i in range(250):
        a, w = r.uniform(0, 6.283), np.sqrt(r.random()); d = V3(np.cos(a), np.sin(a), 0) * w; b = s + d * 2.5 + ax * r.uniform(.2, 1.6); l = r.uniform(3.4, 6.0) * (1.1 - .35 * w); out = d * r.uniform(.25, .75) + V3(*r.normal(0, .12, 3)); G.add(*pipe(bez([b, b + ax * l * .5 + out * l * .25, b + ax * l * .92 + out * l * .85], 6), np.linspace(.30, .07, len(bez([b, b, b], 6))), 5), 'hair', 14)
    for i in range(60): a = r.uniform(0, 6.283); d = V3(np.cos(a), np.sin(a), 0); q, m = heads.seated(H.mask(), top + d * r.uniform(3.4, 5.4) + V3(0, 0, 14), top + d * 2.4); G.add(*pipe([q - m * .1, (q + s + ax) / 2 + m * .55, s + ax * 1.2 + d * 2.6], .2, 5), 'hair', 12)
    G.add(*torus((14.6, -4.6, -3.2), (.2, 1, .1), 1.5, .26, 24, 8), 'iron'); return G
HEADGEAR = {'marcus': marcus_head, 'harry': harry_head}

# ---- bodies --------------------------------------------------------------------------------------------------------------
LO, HI = (-50, -48, 120), (50, 36, 232)
class Rig(Parts):
    """Gear and the bones it hangs on. Without a word a piece follows the skin under it."""
    def __init__(s): super().__init__(); s.bind = {}; s.to = None
    def add(s, p, q, mat, low=None, **m):
        if s.to is not None: s.bind[len(s.rows)] = s.to
        return super().add(p, q, mat, low, **m)
    def on(s, how): s.to = how; return s
CHEST, SPINE, HIPS = {'Bip01 Spine2': .8, 'Bip01 Spine1': .2}, {'Bip01 Spine1': .6, 'Bip01 Spine': .4}, {'Bip01 Pelvis': .75, 'Bip01 Spine': .25}
SHOULDER = lambda k: {f'Bip01 {"R" if k > 0 else "L"} Clavicle': .7, f'Bip01 {"R" if k > 0 else "L"} UpperArm': .3}
def layer(G, solid, region, out, inn, mat, step=.42, lo=LO, hi=HI, dents=0, seed=1):
    p, q = belt_shell(solid, region, out, inn, lo, hi, step)
    if dents: p, q = rough(p, q, 5, dents, seed)
    G.add(p, q, mat)
def studs(G, solid, places, r=.8, h=.5, mat='steel', out=0., front=1):
    for x, z in places: c, n = touch(solid, (x * 1.25, 60 * front, z), (x * .85, 0, z)); G.add(*rivet(c + n * out, n, r, h, 12), mat)
def shoulder(G, k, C, r0, tilt, plate, rim, pad, stud, seed, cutaway=(4.6, 20.5), bands=(-3,), dome=1.4):
    """A great shoulder plate: an egg open below and at the neck, a rolled lip, bands, rivets, padding. Gives what lays things on it."""
    C, r0, T = V3(*C), V3(*r0), turn(0, tilt, 0); egg = lambda P, o=0: ell((P - C) @ T, (0, 0, 0), r0 + o); m = V3(k, 1, 1)
    def cut(P, o=0): x, y, z = ((P - C) @ T).T; return np.maximum(-(z + cutaway[0] + .006 * x * x - .012 * y * y + o), -(x + cutaway[1] - .012 * y * y - .10 * z + o))
    lo, hi = C - r0 - 5, C + r0 + 5; put_ = lambda p, q, mat, low=None: G.add(p * m, q[:, ::k], mat, low); G.on(SHOULDER(k))
    p, q = mesh_of(lambda P: si(si(egg(P), -egg(P, -1.1), .3), cut(P), .3), lo, hi, .5); s = Skin(p, q); r = np.random.default_rng(seed); f1, _, _ = cells(s.p, 3.4, seed); D = fbm(s.p, 9, seed + 1, 2) * .45 - .14 * smooth01(1 - f1 / 2.4, 0, 1)
    for _ in range(14): c = s.p[r.integers(len(s.p))]; D -= r.uniform(.25, .75) * np.exp(-(nrm(s.p - c) / r.uniform(1.2, 3.4)) ** 2)
    s.push(D * (np.abs(egg(s.p)) < .6)); put_(s.p, s.q, plate); put_(*mesh_of(lambda P: si(si(egg(P, .6), -egg(P, -1.6), .35), si(cut(P, .35), -cut(P, -2.6), .3), .3), lo, hi, .42), rim)
    for b in bands: put_(*mesh_of(lambda P: si(si(egg(P, .6), -egg(P, -.6), .3), si(np.abs(((P - C) @ T)[:, 1] - b) - 1.5, cut(P, -1.), .3), .25), lo, hi, .42), rim)
    p, q = mesh_of(lambda P: si(si(egg(P, -1.5), -egg(P, -3.4), .6), cut(P, 1.3), .8), lo - 2, hi, .55); put_(*rough(p, q, 4, .5, 3), pad)
    def at(x, y, z, o=.5):
        d = np.array([x, y, z], float); d /= np.linalg.norm(d); l = (np.array([d * t for t in np.linspace(8, 46, 300)]) @ T.T + C).astype(F); p0 = l[np.argmin(np.abs(egg(l, o)))]; e = .2 * np.eye(3, dtype=F); n = np.array([egg((p0 + e[a])[None])[0] - egg((p0 - e[a])[None])[0] for a in range(3)]); return p0 * m, n / np.linalg.norm(n) * m
    for a in np.arange(-150, 151, 25):
        t = np.radians(a); x, y = np.cos(t) * r0[0] * .92, np.sin(t) * r0[1] * .92
        if x > -cutaway[1] + 4: z = -(cutaway[0] + .006 * x * x - .012 * y * y) + 1.3; w = np.sqrt(max(0, 1 - (z / r0[2]) ** 2)); p0, n = at(x * w, y * w, z); G.add(*rivet(p0 - n * .1, n, dome * .75, dome * .5, 14), stud)
    for b in bands:
        for x in np.linspace(-.42, .74, 5) * r0[0]: z = r0[2] * np.sqrt(max(.02, 1 - (x / r0[0]) ** 2 - (b / r0[1]) ** 2)); p0, n = at(x, b, z); G.add(*rivet(p0 - n * .1, n, dome * .65, dome * .45, 14), stud)
    G.on(None); return at
def collar(G, H, mat, out, height, seed, fold=.6, stud=None):
    """Hides where head and body meet."""
    nk = lambda P: su(B.body(P), H.solid((P - HO) / HX), 4); cz = lambda P: (P - V3(0, -3, 211.5)) @ V3(0, .45, .893)
    for i, (o, h, m) in enumerate(((0, height, mat[0]), (out * .7, height * .52, mat[1]))):
        p, q = belt_shell(nk, lambda P: np.maximum(np.abs(cz(P) + .5 + fold * .8 * noise(P, 7, seed + i)) - h, np.abs(P[:, 0]) - 27), out + o, .1 + o, (-34, -46, 184), (34, 34, 238), .46); s = Skin(p, q); s.push(fbm(s.p, 6, seed + 3 + i, 3) * fold + fold * 1.1 * smooth01(ridged(s.p * V3(.35, .35, 1.5), 5.5, seed, 2), .6, 1)); G.add(s.p, s.q, m)
    if stud:
        for a in range(0, 360, 30): t = np.radians(a); d = V3(np.sin(t), np.cos(t) * .893, -np.cos(t) * .45); s, n = touch(lambda P: nk(P) - out * 1.75, V3(0, -3, 211.5) + d * 45, V3(0, -3, 211.5)); G.add(*rivet(s, n, .9, .6, 12), stud)
WAIST = lambda P: su(ell(P, (0, -16, 130), (30, 22.6, 24)), B.legs(P), 2)
def belt(G, pouches, plate='brass'):
    G.on(HIPS); layer(G, WAIST, lambda P: np.abs(P[:, 2] - (134 + .05 * P[:, 1])) - 4.1, 1.5, -.6, 'leather', lo=(-38, -46, 124), hi=(38, 14, 146)); c, n = touch(WAIST, (0, 50, 134), (0, 0, 134)); G.add(*block(c + n * 1.6, (6.2, 1.1, 4.6), .5), plate); G.add(*block(c + n * 2.5, (4.6, .7, 3.), .4), 'iron')
    studs(G, WAIST, [(x, 134 + s * 2.8) for x in (-26, -11, 11, 26) for s in (1, -1)], .55, .35, 'steel', 1.4)
    for i, (x, z, h) in enumerate(pouches):
        c, n = touch(WAIST, (x * 2.2, 46, z), (x * .6, -10, z)); R = frame(n); R = R3(np.stack([R[:, 0], R[:, 2], R[:, 1]], 1)); G.add(*rough(*mesh_of(lambda P: box(P, c + n * (h[1] + .6), h, 1.1, R), c - 13, c + 13, .4), 4, .5, 70 + i), 'leatherdark'); fl = c + n * (h[1] + .9) + R @ V3(0, .3, h[2] * .45); G.add(*block(fl, (h[0] + .3, h[1] + .35, h[2] * .6), .7, R), 'leather'); G.add(*rivet(fl + n * (h[1] + .2) - R @ V3(0, 0, h[2] * .3), n, .8, .5, 12), 'brass')
    G.on(None)
def forearm(G, k, plate, strap, stud, out=1.25):
    """A split cuff of sheet metal round one forearm (k: 1 the right, -1 the left)."""
    a, b = V3(68 * k, -12.5, 181), V3(89 * k, -8, 164.5); u = (b - a) / np.linalg.norm(b - a); l = float(np.linalg.norm(b - a)); al = lambda P: (P - a) @ u; lo, hi = np.minimum((54 * k, -32, 148), (104 * k, 12, 200)), np.maximum((54 * k, -32, 148), (104 * k, 12, 200)); away = lambda P: 50 - P[:, 0] * k
    layer(G, B.body, lambda P: np.maximum.reduce([-(al(P) + 1), al(P) - l, away(P)]), out, .2, plate, .42, lo, hi, .35, 5)
    for o in (0, l * .5, l - 1):
        layer(G, B.body, lambda P: np.maximum(np.abs(al(P) - o) - 1.15, away(P)), out + .5, .6, strap, .38, lo, hi)
        for t in np.radians(np.arange(0, 360, 45)): e = np.cross(u, [0, 1., 0]); e /= np.linalg.norm(e); s, n = touch(B.body, a + u * o + 30 * (np.cos(t) * e + np.sin(t) * np.cross(u, e)), a + u * o); G.add(*rivet(s + n * (out + .4), n, .6, .4, 10), stud)
def wraps(G, k, mat='wrap', deep=.35, turns=2.6):
    a, b = V3(70 * k, -12.5, 179), V3(90 * k, -7.4, 163.5); u = (b - a) / np.linalg.norm(b - a); lo, hi = np.minimum((54 * k, -32, 148), (104 * k, 12, 200)), np.maximum((54 * k, -32, 148), (104 * k, 12, 200)); p, q = belt_shell(B.body, lambda P: np.maximum.reduce([-((P - a) @ u), (P - a) @ u - 25, 50 - P[:, 0] * k]), .9, -.2, lo, hi, .38); s = Skin(p, q); t = (s.p - a) @ u + .8 * np.sin(np.arctan2(s.p[:, 1] + 10, s.p[:, 2] - 172)); s.push(deep * ((t / turns) % 1) + fbm(s.p, 2, 6, 3) * .2); G.add(s.p, s.q, mat)
def knee(G, k, mat, strap):
    G.on({f'Bip01 {"R" if k > 0 else "L"} Calf': .6, f'Bip01 {"R" if k > 0 else "L"} Thigh': .4}); m = V3(k, 1, 1); lo, hi = np.minimum((2 * k, -34, 44), (36 * k, 18, 82)), np.maximum((2 * k, -34, 44), (36 * k, 18, 82))
    shield = lambda P: np.maximum(nrm(np.maximum(np.abs(P * m - V3(18, 0, 62.5)) * V3(1, 0, 1) - V3(4.2 , 0, 5.0), 0)) - 3.6 + .10 * (P[:, 2] - 62.5) * np.sign(62.5 - P[:, 2]) * (P[:, 2] < 62.5), -(P[:, 1] + 6))
    layer(G, B.legs, shield, 1.7, .3, mat, .42, lo, hi, .35, 9); layer(G, B.legs, lambda P: np.maximum(shield(P), -shield(P) - 1.3), 2.3, .2, 'iron', .4, lo, hi); layer(G, B.legs, lambda P: np.maximum(shield(P) + .6, np.abs(P[:, 2] - 62.5) - 1.1), 2.4, .8, 'iron', .4, lo, hi)
    for z in (55, 69): layer(G, B.legs, lambda P: np.maximum(np.abs(P[:, 2] - z - .12 * P[:, 1]) - 1.5, 4 - P[:, 0] * k), 1.1, -.4, strap, .42, lo, hi)
    for x, z in ((12.3, 67), (23.7, 67), (12.3, 58), (23.7, 58), (18, 62.5)): c, n = touch(lambda P: B.legs(P) - 2.2, (x * 1.05 * k, 40, z), (x * k, -12, z)); G.add(*rivet(c, n, .8, .5, 12), 'steel')
    G.on(None)
def legwear(G, cap_, strap, patches):
    """Boots with iron toes, straps and buckles, and what has been sewn on the trousers. patches: side, (x, z), half size, stuff."""
    for k in (1, -1):
        s, m = 'R' if k > 0 else 'L', V3(k, 1, 1); boot = lambda P: B.boot(P * m); lo, hi = np.minimum((2 * k, -36, 0), (36 * k, 30, 52)), np.maximum((2 * k, -36, 0), (36 * k, 30, 52)); G.on({f'Bip01 {s} Foot': .55, f'Bip01 {s} Toe0': .45})
        layer(G, boot, lambda P: np.maximum(nrm((P * m - V3(19.8, 18, 3)) / V3(13, 11, 14)) * 6 - 6, 2.2 - P[:, 2]), 1.0, -.2, cap_, .4, lo, hi, .3, 4); [G.add(*rivet(c + n * .9, n, .6, .4, 10), 'steel') for c, n in (touch(boot, (x * k, 9.5, 40), (x * k, 9.5, 4)) for x in (14.5, 20, 25.5))]
        for z, y, bone in ((14.5, .55, 'Foot'), (27, 0, 'Calf'), (39, 0, 'Calf')):
            G.on({f'Bip01 {s} {bone}': 1.}); layer(G, boot, lambda P: np.abs(P[:, 2] - z + y * (P[:, 1] + 10)) - 1.6 if y else np.abs(P[:, 2] - z - .08 * P[:, 1]) - 1.6, .95, -.3, strap, .4, lo, hi); c, n = touch(boot, (60 * k, -4, z - y * 6), (19 * k, -12, z - y * 4)); R = R3(np.stack([np.cross([0, 0, 1.], n), [0, 0, 1.], n], 1)); [G.add(*block(c + n * 1.2 + R @ V3(a, 0, 0), (.3, 2.1, .25), .1, R), 'steel') for a in (-1.6, 1.6)]; [G.add(*block(c + n * 1.2 + R @ V3(0, a, 0), (1.8, .3, .25), .1, R), 'steel') for a in (-1.9, 1.9)]
    G.on(None)
    for i, (k, (x, z), (w, h), m_) in enumerate(patches):
        layer(G, B.legs, lambda P: np.maximum.reduce([np.abs(P[:, 0] * k - x) - w, np.abs(P[:, 2] - z) - h, -(P[:, 1] + 8)]) + .7 * noise(P, 3., 30 + i), .8, -.3, m_, .42, np.minimum((0, -14, z - h - 4), (44 * k, 24, z + h + 4)), np.maximum((0, -14, z - h - 4), (44 * k, 24, z + h + 4)), .3, 60 + i)
def marcus_body(H):
    G = Rig(); b = B.body; x_ = lambda P: np.abs(P[:, 0])
    # breastplate of an old boiler: two halves on a hinge, a rim all round, two lames for the belly
    face = lambda P: np.maximum.reduce([x_(P) - 27 + .02 * (P[:, 2] - 180) ** 2 * .35, P[:, 2] - 199.5 - .012 * P[:, 0] ** 2 + np.maximum(0, 12 - x_(P)) * .45, 160.5 - P[:, 2] + .006 * P[:, 0] ** 2, -(P[:, 1] - 1)]); G.on(CHEST)
    layer(G, b, face, 2.2, .7, 'greyplate', dents=.5); layer(G, b, lambda P: np.maximum(face(P), -face(P) - 1.9), 2.9, .5, 'iron', .4); layer(G, b, lambda P: np.maximum(x_(P) - 1.5, face(P) + 1), 2.9, 1.2, 'iron', .4)
    G.on(SPINE); lame = lambda z, h: (lambda P: np.maximum.reduce([np.abs(P[:, 2] - z + .008 * P[:, 0] ** 2) - h, x_(P) - 23.5, -(P[:, 1] - 1)])); layer(G, b, lame(157.5, 5.6), 1.7, .4, 'greyplate', dents=.4, seed=2); layer(G, b, lame(148.5, 5.6), 1.3, .1, 'greyplate', dents=.4, seed=3)
    out = lambda P: b(P) - 2.7; G.on(CHEST); studs(G, out, [(x * s, z) for s in (1, -1) for x, z in ((5, 162.5), (13, 163), (20.5, 164.5), (24.6, 172), (25.4, 181), (24, 190), (17.5, 200.5), (9.5, 197))], .85, .55); G.on(SPINE); studs(G, lambda P: b(P) - 1.6, [(x * s, z) for s in (1, -1) for x, z in ((20, 155.5), (20, 146.5))], .8, .5, 'brass')
    # pressure gauge, relief cock, a riveted patch
    G.on(CHEST); c, n = touch(out, (-15, 60, 184), (-10, 0, 184)); R = frame(n); G.add(*turned([(4.0, -1.5), (4.5, -1.), (4.5, 1.6), (4.1, 2.), (3.7, 2.), (3.6, 1.4), (.001, 1.4)], c, n, 48, .2), 'brass'); G.add(*turned([(3.6, 1.45), (.001, 1.5)], c, n, 40, .02), 'dial')
    for i in range(11): t = np.radians(-40 + 26 * i); G.add(*block(c + R @ V3(np.cos(t) * 2.9, np.sin(t) * 2.9, 1.55), (.42, .09, .05), .02, R3(R @ turn(0, 0, np.degrees(t)))), 'black')
    G.add(*block(c + R @ V3(.7, .8, 1.68), (1.6, .13, .06), .03, R3(R @ turn(0, 0, 48))), 'red'); G.add(*rivet(c + n * 1.6, n, .4, .3, 10), 'steel')
    c, n = touch(out, (17, 60, 174), (13, 0, 174)); Rp = R3(frame(n) @ turn(0, 0, 7)); G.add(*block(c + n * .25, (5.2, 4.2, .5), .2, Rp), 'steel'); [G.add(*rivet(c + n * .7 + Rp @ V3(x, y, 0), n, .5, .35, 10), 'iron') for x in (-4.2, 0, 4.2) for y in (-3.2, 3.2)]
    # shoulder straps, side straps
    G.on(None)
    for k in (1, -1): layer(G, b, lambda P: np.maximum(on_line(P, (k * 23, 232), (k * 16, 196)) - 2.8, -(P[:, 1] + 6)), 1.0, -.3, 'leather'); layer(G, b, lambda P: np.maximum(on_line(P, (k * 23, 232), (k * 13, 150)) - 2.8, P[:, 1] + 5), .9, -.3, 'leather')
    for z in (172, 154): layer(G, b, lambda P: np.maximum.reduce([np.abs(P[:, 2] - z - .05 * P[:, 1]) - 2.2, P[:, 1] - 5, x_(P) - 46]), .9, -.3, 'leather')
    G.on('rigid'); [buckle(G, b, k * 29, z, 90, 1.0, .85) for k in (1, -1) for z in (172, 154)]; G.on(None)
    # his right: one half of a gas bottle, painted orange, with clamps still biting its lip and a pipe that crosses it
    at = shoulder(G, 1, (43, -4, 206), (27, 27.5, 25), 10, 'orange', 'iron', 'leather', 'steel', 21, bands=(7, -11), dome=1.2); G.on(SHOULDER(1))
    p, n = at(-13, 5, 17); clamp(G, p, n, (-.6, .5, .3), 1.25, 'steel'); p, n = at(12, 25, 1); clamp(G, p, n, (.35, .1, .9), 1.15, 'iron')
    pipe_ = np.array([at(x, y, z, 2.6)[0] for x, y, z in bez([(-15, -14, 16), (-3, -13, 20), (9, -5, 20), (17, 4, 15), (19, 13, 6)], 34)]); G.add(*pipe(pipe_, 1.35, 14), 'pipe'); w = np.gradient(pipe_, axis=0)
    for i in (2, 15, 27): G.add(*turned([(1.3, -1.1), (1.95, -1.1), (1.95, 1.1), (1.3, 1.1)], pipe_[i], w[i], 8 if i == 15 else 22, .15), 'brass')
    tap(G, pipe_[-1], w[-1] * 1, .85, 'blue'); p, n = at(22, -8, 9); G.add(*block(p + n * .3, (3.4, 2.4, .5), .2, R3(frame(n))), 'steel')
    for (a, b_, c_, d_), r_, m, o in ((((-17, 2, 9), (-13, 27, 25), (15, 32, 16), (19, 13, -4)), 2.3, 'hose', 3.4), (((-12, 15, 12), (0, 26, 4), (10, 24, -2), (20, 14, -1)), .55, 'rubber', 1.2)):
        l = np.array([at(x, y, z, o + (4.2 * np.sin(i / 43 * np.pi) ** 2 if r_ > 1 else 0))[0] for i, (x, y, z) in enumerate(bez([a, b_, c_, d_], 44))]); (ribbed(G, l, r_, m, m, 2) if r_ > 1 else G.add(*pipe(l, r_, 10), m)); w = np.gradient(l, axis=0)
        if r_ > 1: [G.add(*turned([(r_ * 1.02, -.8), (r_ * 1.34, -.8), (r_ * 1.34, .8), (r_ * 1.02, .8)], l[i], w[i], 20, .12), 'steel') for i in (9, 24, 36)]
    p, n = at(3, 22, 11); clamp(G, p, n, (-.8, .2, .4), .85, 'iron')
    # his left: a smaller green cap under a rack of pipes, with the tap he opens when it hisses
    at = shoulder(G, -1, (40, -5, 206), (25, 24, 19), 16, 'slate', 'iron', 'leatherdark', 'steel', 33, (3.6, 17.), bands=(-9,), dome=1.0); G.on(SHOULDER(-1))
    for j, (o, r_, m) in enumerate(((3.4, 1.7, 'copper'), (3.0, 1.35, 'pipe'))):
        y0 = 7.5 - 6.4 * j; l = np.array([at(x, y, z, o)[0] for x, y, z in bez([(-14, y0 - 3, 15), (-4, y0, 18), (7, y0 + 1, 17), (16, y0 + 1, 11), (21, y0 + 1, 2)], 34)]); G.add(*pipe(l, r_, 16), m); w = np.gradient(l, axis=0)
        for i in (1, 11, 21, -2): G.add(*turned([(r_ * .95, -1.2), (r_ * 1.38, -1.2), (r_ * 1.38, 1.2), (r_ * .95, 1.2)], l[i], w[i], 22, .15), 'brass' if (abs(i) + j) % 2 else 'steel')
        if j == 0: p, n = at(2, y0, 18, o); tap(G, p + n * 1.2, n, 1.0, 'red')
    for x, z in ((-6, 17.), (12, 13.5)): p, n = at(x, 4.6, z, 1.2); G.add(*block(p + n * .6, (1.2, 7.5, .8), .3, R3(np.stack([np.cross([0, 1, 0], n), [0, 1, 0], n], 1))), 'iron')
    # the pump on his back that feeds it all, and the hoses
    G.on({'Bip01 Spine2': 1.}); G.add(*rough(*mesh_of(lambda P: box(P, (0, -45, 180), (16, 7.5, 19), 2.4), (-20, -56, 158), (20, -34, 202), .5), 7, .5, 4), 'greyplate'); G.add(*turned([(.001, -15), (6.2, -14.4), (7.4, -12), (7.4, 12), (6.2, 14.4), (.001, 15)], (0, -48, 204), (1, 0, 0), 44, .9), 'slate'); [G.add(*turned([(7.4, -.9), (8.1, -.9), (8.1, .9), (7.4, .9)], (x, -48, 204), (1, 0, 0), 44, .2), 'iron') for x in (-9, 0, 9)]
    for x, z, r_ in ((-6.5, 187, 5.2), (7.5, 172, 4.2)): G.add(*turned([(.001, -.5), (r_ + 1, -.5), (r_ + 1, .8), (r_, 1.4), (r_ * .8, 1.4), (r_ * .7, .6), (.001, .6)], (x, -52.4, z), (0, -1, 0), 40, .2), 'steel'); [G.add(*rivet((x + (r_ + .4) * np.cos(t), -53.1, z + (r_ + .4) * np.sin(t)), (0, -1, 0), .4, .3, 8), 'iron') for t in np.arange(0, 6.2, .785)]
    G.add(*block((0, -38.5, 200), (17, 2, 1.8), .4), 'iron'); G.add(*block((0, -38.5, 166), (17, 2, 1.8), .4), 'iron'); tap(G, (11, -52, 190), (0, -1, 0), .8, 'red'); G.on(None)
    ribbed(G, bez([(12, -48, 210), (18, -44, 217), (26, -33, 218), (32, -20, 214), (35, -10, 211)], 48), 1.7, 'hose', 'hose', 2); ribbed(G, bez([(-12, -48, 210), (-18, -44, 216), (-26, -32, 216), (-32, -20, 212), (-35, -11, 209)], 48), 1.7, 'hose', 'hose', 2); ribbed(G, bez([(15, -44, 170), (27, -34, 163), (31, -16, 162), (27, 2, 166), (21, 13, 171)], 56), 1.35, 'rubber', 'rubber', 3)
    collar(G, H, ('leatherdark', 'wrap'), .8, 3.4, 40, .35); belt(G, ((-17, 131, (4.8, 2.6, 5.6)), (18, 131, (4.4, 2.4, 4.8)), (26.5, 131, (2.2, 3.8, 5.2))))
    # tools: a pipe wrench and a hammer through loops on the belt
    G.on({'Bip01 Pelvis': .55, 'Bip01 L Thigh': .45}); c, n = touch(WAIST, (-60, -4, 130), (0, -12, 130)); o = c + n * 2.2; G.add(*mesh_of(lambda P: box(P, o + V3(0, 0, -9), (.8, 1.5, 12), .5), o - V3(4, 6, 23), o + V3(4, 6, 5), .3), 'red'); G.add(*block(o + V3(0, .6, 5.5), (1., 2.7, 2.8), .3), 'steel'); G.add(*block(o + V3(0, 2.6, 9.), (.95, 1.4, 1.2), .25), 'steel'); G.add(*torus(o + V3(0, .3, 1.6), (0, 0, 1), 1.9, .5, 20, 8), 'steel')
    G.on(None); forearm(G, -1, 'greyplate', 'leather', 'steel'); wraps(G, 1); knee(G, -1, 'greyplate', 'leather'); legwear(G, 'iron', 'leather', ((1, (18, 92), (8.5, 11), 'leather'), (-1, (19, 98), (7, 6.5), 'leatherdark')))
    # half an apron against sparks, and a satchel of small parts on the thigh
    G.on({'Bip01 Pelvis': .5, 'Bip01 R Thigh': .5}); hip = lambda P: su(WAIST(P), box(P, (0, -8, 112), (12, 13, 18), 8), 5); layer(G, hip, lambda P: np.maximum.reduce([np.abs(P[:, 0] - 13) - 10.5, P[:, 2] - 131, 98 - P[:, 2] + .06 * (P[:, 0] - 13) ** 2 * .6, -(P[:, 1] + 4)]), 1.7, .6, 'leather', .44, (-24, -40, 90), (40, 24, 140), .5, 6); studs(G, lambda P: hip(P) - 1.8, [(5, 126), (13, 126), (21, 126), (6, 104), (13, 101), (20, 104)], .6, .4, 'brass')
    G.on({'Bip01 L Thigh': 1.}); c, n = touch(B.legs, (-60, -8, 104), (-18, -12, 104)); R = R3(np.stack([np.cross(n, [0, 0, 1.]), n, [0, 0, 1.]], 1)); G.add(*rough(*mesh_of(lambda P: box(P, c + n * 2.8, (6.2, 3.2, 7.4), 1.4, R), c - 13, c + 13, .42), 4, .5, 90), 'leatherdark'); G.add(*block(c + n * 3.2 + V3(0, 0, 4.6), (6.6, 3.5, 3.6), .8, R), 'leather'); G.add(*rivet(c + n * 6.6 + V3(0, 0, 2.6), n, .9, .5, 12), 'brass')
    layer(G, B.legs, lambda P: np.maximum(np.abs(P[:, 2] - 101 - .1 * P[:, 1]) - 1.7, P[:, 0] + 3), 1., -.3, 'leather', .42, (-46, -44, 90), (0, 24, 112)); G.on(None); return G
def chain(G, line, big=1.9, thick=.48, mat='rustrim', bones=None):
    """Links that hang in one another, every second one turned across."""
    l = np.asarray(line, F); d = np.r_[0, np.cumsum(nrm(np.diff(l, axis=0)))]; pitch = big * 1.62; n = int(d[-1] / pitch); u = np.array([[np.interp(t, d, l[:, a]) for a in range(3)] for t in np.linspace(0, d[-1], n)]); w = np.gradient(u, axis=0)
    for i in range(n):
        t = w[i] / np.linalg.norm(w[i]); s = np.cross(t, [0, 1, .2]); s /= np.linalg.norm(s); v = np.cross(t, s); side = (s + v if i % 2 else s - v) / 1.414; a = np.linspace(0, 2 * np.pi, 19); G.on(bones(i / (n - 1)) if bones else None)
        G.add(*pipe([u[i] + t * (np.cos(x) * big * .52 + np.sign(np.cos(x)) * big * .55) + side * np.sin(x) * big * .66 for x in a], thick, 8, caps=False), mat, .30)
    G.on(None)
def harry_body(H):
    G = Rig(); b = B.body; x_ = lambda P: np.abs(P[:, 0]); rag = lambda P, a: a * noise(P, 3.2, 12) + a * .6 * noise(P, 1.1, 13)
    # a jerkin of raw hide, open over the chest and torn at the hem
    layer(G, b, lambda P: np.maximum.reduce([P[:, 2] - 204 - .1 * x_(P), 143 - P[:, 2] + rag(P, 5), x_(P) - 34 + .012 * (P[:, 2] - 176) ** 2, np.where(P[:, 1] > 0, 10 - .10 * (P[:, 2] - 150) - x_(P) + rag(P, 1.6), -9.)]), 1.0, -.3, 'leatherdark', .46, dents=.55)
    for k in (1, -1):
        layer(G, b, lambda P: np.maximum(on_line(P, (k * 27, 232), (-k * 21, 146)) - 3.0, -(P[:, 1] + 4)), 1.9 + .6 * (k > 0), .4, 'leather'); layer(G, b, lambda P: np.maximum(on_line(P, (k * 27, 232), (-k * 21, 146)) - 3.0, P[:, 1] + 1), 1.9 + .6 * (k > 0), .4, 'leather')
        for t in (.36, .50, .82): x, z = k * 27 - k * 48 * t, 232 - 86 * t; studs(G, b, [(x, z)], 1.1, .7, 'steel', 2.0 + .6 * (k > 0))
    G.on('rigid'); buckle(G, b, -13.4, 160, 29, 4.3, 1.05); buckle(G, b, 13.4, 160, -29, 3.7, 1.05); G.on(CHEST); c, n = touch(b, (0, 60, 182), (0, 0, 182)); G.add(*turned([(.001, 2.0), (6.6, 1.8), (7.2, 2.6), (6.8, 3.5), (5.6, 3.6), (4.8, 4.4), (.001, 5.2)], c - n * .2, n, 52, .35), 'rust'); G.add(*torus(c + n * 3.2, n, 6.3, .75, 40, 10), 'rustrim'); G.add(*rivet(c + n * 4.9, n, 1.7, 1.2, 18), 'steel'); [G.add(*rivet(c + n * 3.7 + frame(n) @ V3(4.9 * np.cos(t), 4.9 * np.sin(t), 0), n, .6, .4, 10), 'steel') for t in np.arange(0, 6.2, .785)]
    # two halves of a boiler end on his shoulders, not quite alike, each on a ring as thick as a thumb
    rings = []
    for k, C, r0, tilt, seed in ((1, (44, -4, 209), (33, 30, 24.5), 14, 51), (-1, (43.5, -4, 208), (31.5, 29, 23), 18, 77)):
        at = shoulder(G, k, C, r0, tilt, 'rust', 'rustrim', 'leather', 'steel', seed, (5.0, 22.), bands=(8, -10) if k > 0 else (-1,), dome=2.0); G.on(SHOULDER(k))
        for x, y, z, rz, s in ((14, 17, 11, 12, 1.), (20, -14, 9, -20, .8)) if k > 0 else ((6, 20, 9, -14, 1.1),):
            p, n = at(x, y, z, .7); R = R3(frame(n) @ turn(0, 0, rz)); G.add(*block(p + n * .1, (5.4 * s, 4.2 * s, .5), .2, R), 'rustrim'); [G.add(*rivet(p + n * .5 + R @ V3(a * 4.3 * s, c_ * 3.1 * s, 0), n, .75, .5, 10), 'steel') for a in (-1, 1) for c_ in (-1, 1)]
        p, n = at(-13, 23, 0, .8); e = p + n * 2.4 + V3(0, .5, -2.4); G.add(*turned([(.8, -.6), (2.0, -.6), (2.0, .5), (.8, .5)], p, n, 24, .2), 'steel'); G.add(*torus(e, (.75 * k, .35, .25), 3.5, .78, 36, 12), 'rustrim'); rings.append(e + V3(-k * 1.2, .9, -3.2))
    skin = lambda x, z: (lambda c, n: c + n * 3.6)(*touch(b, (x * 1.1, 60, z), (x * .8, 0, z))); (r1, r2) = rings; G.on(None)
    hang = lambda depth: bez([r1, skin(15, 187 - depth), skin(7, 179 - depth), skin(-6, 178 - depth), skin(-15, 187 - depth), r2], 70); share = lambda t: {'Bip01 Spine2': 1 - .5 * abs(2 * t - 1) ** 2, f'Bip01 {"R" if t < .5 else "L"} Clavicle': .5 * abs(2 * t - 1) ** 2}
    chain(G, hang(4), 2.1, .55, 'rustrim', share); chain(G, hang(13), 1.7, .44, 'iron', share)
    collar(G, H, ('leatherdark', 'wrap'), .8, 3.4, 60, .35); belt(G, ((-18.5, 130, (5.4, 3.2, 6.2)),), 'rust')
    # an apron of hide before and behind, a chain slung from the belt, and what he keeps on it
    G.on({'Bip01 Pelvis': 1.}); hip = lambda P: su(WAIST(P), box(P, (0, -8, 112), (12, 13, 18), 8), 5)
    layer(G, hip, lambda P: np.maximum.reduce([x_(P) - 11 + .05 * (131 - P[:, 2]), P[:, 2] - 132, 97 - P[:, 2] + rag(P, 5), -(P[:, 1] - 1)]), 1.9, .7, 'leatherdark', .46, (-24, -40, 88), (24, 24, 140), .7, 6)
    layer(G, hip, lambda P: np.maximum.reduce([x_(P) - 13 + .05 * (131 - P[:, 2]), P[:, 2] - 132, 92 - P[:, 2] + rag(P, 5), P[:, 1] + 26]), 1.9, .7, 'leatherdark', .46, (-24, -46, 84), (24, 24, 140), .7, 7)
    w_ = lambda x, z: (lambda c, n: c + n * 3.2)(*touch(WAIST, (x * 1.6, 50, z), (x * .8, -8, z))); chain(G, bez([w_(25, 131), w_(19, 123), w_(11, 120), w_(5, 128)], 40), 1.5, .4, 'steel', lambda t: {'Bip01 Pelvis': 1.})
    G.on(None); wraps(G, 1, 'leather', .55, 3.4); forearm(G, -1, 'rust', 'rustrim', 'steel', 1.5); knee(G, 1, 'rust', 'leather'); legwear(G, 'rust', 'strap', ((-1, (18, 72), (9, 9), 'leather'), (1, (20, 95), (8, 8), 'leatherdark'), (-1, (20, 104), (6, 6), 'leatherdark')))
    # the jerkin's sewn edge, patches and thongs
    for k in (1, -1):
        layer(G, b, lambda P: np.maximum.reduce([np.abs(P[:, 0] * k - (11.6 - .10 * (P[:, 2] - 150))) - 1.3, 149 - P[:, 2], P[:, 2] - 196, -(P[:, 1] - 2)]), 1.6, .3, 'leather')
        for z in range(153, 176, 6): x = 11.6 - .10 * (z - 150); studs(G, b, [(k * x, z)], .55, .35, 'brass', 1.5)
    for x, z, r_, m_ in ((22, 162, 6., 'leather'), (-23, 176, 5., 'ragged')): layer(G, b, lambda P: np.maximum.reduce([np.abs(P[:, 0] - x) - r_, np.abs(P[:, 2] - z) - r_ * .9, -(P[:, 1] - 1)]) + .5 * noise(P, 2.4, 6), 1.55, .4, m_, dents=.25)
    return G
BODYGEAR = {'marcus': marcus_body, 'harry': harry_body}
MORE = {'marcus': [(lambda P: ell(P, (0, -7, 153), (27, 20.5, 17)), 5)], 'harry': [(lambda P: both(P, lambda q: ell(q, (24, -12, 212), (13, 11, 9)), 3), 5), (lambda P: ell(P, (0, -6, 146), (27.5, 21.5, 15)), 6)]}
WEARS = {'marcus': 'trouser', 'harry': 'ragged'}
