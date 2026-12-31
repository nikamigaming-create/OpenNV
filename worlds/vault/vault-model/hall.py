"""The hall below the roadside stop. Every part of contract.md, in metres."""
import json, os, sys, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shapes import *
from neon import script
from bulbs import SIGN
W, H, TOP, HOLE = 6.86, 4.3, 7.2, 1.5; TAN = math.tan(math.pi / 8); HALF = W * TAN
A = Room(); rnd = np.random.default_rng(4)
def wall(k): return turn('Z', 45 * k) @ move(0, W, 0)
def arch(t): a = np.clip(t, 0, 1) * math.pi / 2; return HOLE + (W - HOLE) * np.cos(a), H + (TOP - H) * np.sin(a)
N, NW, WEST, SW, S, SE, EAST, NE = range(8)

# ---- shell -----------------------------------------------------------------------------------------------------------
OPEN = {NW: (.80, 2.3), WEST: (.72, 2.35), EAST: (.95, 2.45), NE: (1.4, 2.75), S: (1.25, 2.6)}     # half width and height of each doorway
def shell():
    for k in range(8):
        A.at = wall(k); concrete = 'concrete'
        if k == N:                                                          # a round hole, the wall fans out from it to its corners
            a = np.linspace(0, 2 * math.pi, 65); c, s = np.cos(a), np.sin(a); far = np.minimum(HALF / np.maximum(abs(c), 1e-9), np.where(s > 0, (H - 1.95) / np.maximum(s, 1e-9), 1.98 / np.maximum(-s, 1e-9)))
            A(grid(np.array([np.c_[1.76 * c, 0 * a, 1.95 + 1.76 * s], np.c_[(1.76 + far) / 2 * c, 0 * a, 1.95 + (1.76 + far) / 2 * s], np.c_[far * c, 0 * a, 1.95 + far * s]])), concrete, way='room'); continue
        wide, high = OPEN.get(k, (0, 0)); xs, zs = ([-HALF, -wide, wide, HALF], [0, high, H]) if wide else ([-HALF, 0, HALF], [0, H])
        for i in range(len(xs) - 1):
            for j in range(len(zs) - 1):
                if wide and i == 1 and j == 0: continue
                A(grid(np.array([[(xs[i], 0, z), (xs[i + 1], 0, z)] for z in (zs[j], zs[j + 1])])), concrete, way='room')
        if wide:                                                            # the doorway's cheeks, head and floor
            deep = 1.7 if k == S else .42
            for a, b, c, d in (((-wide, 0, 0), (-wide, deep, 0), (-wide, 0, high), (-wide, deep, high)), ((wide, deep, 0), (wide, 0, 0), (wide, deep, high), (wide, 0, high)), ((-wide, 0, high), (-wide, deep, high), (wide, 0, high), (wide, deep, high)), ((-wide, 0, 0), (-wide, deep, 0), (wide, 0, 0), (wide, deep, 0))): A((np.array([a, b, d, c], float), [(0, 1, 2, 3)]), concrete, way='room', dense=.8)
            A((np.array([(-wide, deep, 0), (wide, deep, 0), (wide, deep, high), (-wide, deep, high)], float), [(0, 1, 2, 3)]), 'dark', way='room', dense=.4)
            for a, b, f in (((-wide, 0, 0), (-wide, 0, high), 1), ((wide, 0, 0), (wide, 0, high), 1)): A(box(.16, .05, high + .16, .008), 'iron', move(a[0] + math.copysign(.07, a[0]), -.02, high / 2 + .08))
            A(box(2 * wide + .30, .05, .16, .008), 'iron', move(0, -.02, high + .08))
            for x in np.linspace(-wide - .05, wide + .05, 7): A(bolt((x, -.045, high + .08), (0, -1, 0), .013), 'rivet')
            for z in np.arange(.35, high, .42): [A(bolt((x * (wide + .08), -.045, z), (0, -1, 0), .013), 'rivet') for x in (-1, 1)]
        ends = [(-HALF, -wide - .16), (wide + .16, HALF)] if wide else [(-HALF, HALF)]
        for a, b in ends:                                                   # a kerb of concrete, chamfered
            A(swept([[(x, .02, 0), (x, -.13, 0), (x, -.13, .34), (x, -.05, .42), (x, .02, .42)] for x in (a, b)]), 'concrete')
    for k in range(8):                                                      # a rolled channel where wall and vault meet
        A.at = wall(k); s = [(0, -.02), (.16, -.02), (.16, .02), (.05, .02), (.05, .20), (.16, .20), (.16, .24), (0, .24)]
        A(swept([[(x, -y, H - .12 + z) for y, z in s] for x in (-HALF, HALF)]), 'iron')
        for x in np.arange(-HALF + .3, HALF, .47): A(bolt((x, -.05, H - .01), (0, -1, 0), .017), 'rivet')
    # The vault: cast panels with flanges, bolted to one another.
    rows = [(0, .17, 4), (.17, .345, 4), (.345, .53, 3), (.53, .75, 2), (.75, 1., 1)]
    for k in range(8):
        A.at = turn('Z', 45 * k)
        for r, (t0, t1, n) in enumerate(rows):
            for c in range(n):
                def at(u, t, out, t0=t0, t1=t1, c=c, n=n):
                    gap = .003; q = t0 + (t1 - t0) * np.clip(t, .004, .996); r_, z = arch(q); a = q * math.pi / 2; nr, nz = -(TOP - H) * math.cos(a), -(W - HOLE) * math.sin(a); L = math.hypot(nr, nz); w = r_ * TAN * (2 * (c + np.clip(u, gap, 1 - gap)) / n - 1)
                    return (w, r_ + nr / L * out, z + nz / L * out)
                size = 2 * arch((t0 + t1) / 2)[0] * TAN / n; long = 1.15; A(panel(at, .085 / size, .085 / long, .10, .0, 3), 'segment', way='room', dense=.8)
                for u, t in [(.042 / size, q) for q in (.25, .75)] + [(1 - .042 / size, q) for q in (.25, .75)] + [(q, .04) for q in (.3, .7)] + [(q, .96) for q in (.3, .7)]:
                    p, q = np.array(at(u, t, .10)), np.array(at(u, t, .2)); A(bolt(p, q - p, .017, False), 'rivet', dense=.7)
                p, q = np.array(at(.5, .5, .0)), np.array(at(.5, .5, .1)); A(put(frame(p, q, (0, 0, -1) if r < 3 else (0, -1, 0)), lathe([(.075, 0), (.066, .03), (.036, .032), (0, .010)], 10, 0, 1)[0]), 'cast', dense=.7) if False else A((put(frame(p, q, (1, 0, 0)), lathe([(.075, 0), (.066, .03), (.036, .032), (0, .010)], 10, 0, 1)[0]), lathe([(.075, 0), (.066, .03), (.036, .032), (0, .010)], 10, 0, 1)[1]), 'segment', dense=.7)

def ribs():
    for k in range(8):
        A.at = turn('Z', 45 * k + 22.5); T = np.linspace(0, 1, 15); r, z = arch(T); up = [(W / math.cos(math.pi / 8), q) for q in (.18, 2.2)]; way = np.array(up + [(a / math.cos(math.pi / 8), b) for a, b in zip(r, z)])
        d = np.gradient(way, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]; inward = np.c_[-d[:, 1], d[:, 0]]
        s = [(-.03, -.05), (-.03, .30), (-.17, .30), (-.17, .335), (.17, .335), (.17, .30), (.03, .30), (.03, -.05)]
        A(swept([[(x, p[0] + n[0] * q, p[1] + n[1] * q) for x, q in s] for p, n in zip(way, inward)]), 'iron', dense=.9)
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1))]
        def at(l): return np.array([np.interp(l, L, way[:, i]) for i in (0, 1)]), np.array([np.interp(l, L, inward[:, i]) for i in (0, 1)])
        for l in np.arange(.55, L[-1] - .1, .37):
            p, n = at(l)
            for x in (-.12, .12): A(bolt((x, p[0] + n[0] * .335, p[1] + n[1] * .335), (0, *n), .016, False), 'rivet', dense=.8)
        for l in np.arange(.9, L[-1] - .2, .92):
            p, n = at(l); m = frame((0, *p), (0, *(p + n)), (1, 0, 0))
            for x in (-1, 1): v, f = box(.016, .13, .30, .003); A((put(m @ move(0, x * .10, .15), v), f), 'iron', dense=.7)
        # foot: a cast shoe on a plinth
        y = W / math.cos(math.pi / 8); A(box(.70, .74, .2, .03), 'concrete', move(0, y - .25, .1)); A(box(.50, .56, .05, .008), 'iron', move(0, y - .20, .225)); A(box(.42, .40, .42, .02, taper=(.86, .9)), 'cast', move(0, y - .17, .45))
        for x in (-.21, .21):
            A(bolt((x, y - .42, .25), (0, 0, 1), .024), 'rivet')
        for x in (-.1, .1): A(swept([[(x + o, y - .36, .25), (x + o, y - .46, .25), (x + o, y - .36, .55)] for o in (-.012, .012)]), 'cast')
        # caged lamp on the inner flange
        if k not in (0, 7):
            m = move(0, y - .335, 2.75) @ turn('X', 90); A(lathe([(0, 0), (.085, 0), (.085, .035), (.065, .05), (0, .05)], 18, .006, 1), 'iron', m); A(lathe([(.045, .05), (.05, .10), (.044, .15), (.02, .175), (0, .178)], 14, .01, 1), 'lamp_warm', m, g='glow'); A(put_(m @ move(0, 0, .045), cage(.068, .16)), 'steel', dense=.6)
            A(pipe([(.06, y - .345, 2.75), (.11, y - .345, 2.75), (.11, y - .345, 4.1)], .011, .04, 6), 'iron', dense=.6)
def put_(m, vf): return put(m, vf[0]), vf[1]

def crown():
    A.at = np.eye(4); A(lathe([(1.30, 7.02), (1.62, 7.02), (1.66, 7.06), (1.66, 7.30), (1.30, 7.30), (1.30, 7.02)], 48, 0, 1, full=True), 'cast', dense=.7)
    for k in range(24): a = k * math.pi / 12; A(bolt((1.48 * math.cos(a), 1.48 * math.sin(a), 7.02), (0, 0, -1), .024), 'rivet', dense=.7)
    A(lathe([(1.32, 7.25), (1.32, 9.0)], 32, 0, 1, full=True), 'concrete', way='room', dense=.6)
    A(lathe([(1.32, 9.0), (0, 9.0)], 32, 0, 1, full=True), 'daylight', g='glow', way='room')
    for k in range(2): A(put_(turn('Z', 90 * k + 20), box(2.66, .09, .16, .01)), 'iron', move(0, 0, 7.18 + .16 * k), dense=.7)
    A(lathe([(0, 7.0), (.13, 7.0), (.17, 7.04), (.17, 7.45), (.10, 7.5), (0, 7.5)], 20, .02), 'green', dense=.7)
    for k in range(6):                                                      # blades, twisted
        m = turn('Z', 60 * k); P = np.array([[(x * (1 if x < .4 else 1), (q - .5) * (.20 + .22 * min(x, 1)), 7.74 + (q - .5) * .20 * (1.25 - x * .6)) for q in np.linspace(0, 1, 5)] for x in np.linspace(.12, 1.20, 7)]); v, f = grid(P); u, g_ = grid(P + (0, 0, .012)); A(merge((v, f), (u, [q[::-1] for q in g_])), 'steel', m, g='fan', way='none')
    A(lathe([(0, 7.62), (.12, 7.62), (.16, 7.68), (.16, 7.82), (0, 7.86)], 18, .02), 'iron', g='fan')
    # twelve truck headlamps on a wheel hoop, hung from the ring
    q = np.arange(40) * 2 * math.pi / 40; R, z0 = 1.28, 5.35
    A(ring(np.c_[R * np.cos(q), R * np.sin(q), 0 * q + z0], .034, 8), 'steel', dense=.8); A(ring(np.c_[(R - .10) * np.cos(q), (R - .10) * np.sin(q), 0 * q + z0 + .05], .013, 6), 'rubber', dense=.6)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2; c, s = math.cos(a), math.sin(a); A(chain((R * c, R * s, z0 + .04), (1.42 * c, 1.42 * s, 7.02), .017), 'iron', dense=.4); A(rod((R * c, R * s, z0), (0, 0, z0 + .02), .012, 8), 'steel', dense=.6)
    A(lathe([(0, z0 - .06), (.07, z0 - .06), (.09, z0 - .02), (.09, z0 + .08), (.05, z0 + .12), (0, z0 + .12)], 18, .01), 'iron'); A(tube([(.05, 0, z0 + .1), (.18, .1, 6.0), (.10, .05, 6.6), (.04, 0, 7.05)], .014, 6, 14), 'rubber', dense=.5)
    for k in range(12):
        a = 2 * math.pi * (k + .5) / 12; c, s = math.cos(a), math.sin(a); p = np.array((R * c, R * s, z0 - .06)); d = np.array((-.36 * c, -.36 * s, -1)); m = frame(p, p + d, (c, s, 0))
        A(lathe([(0, -.05), (.05, -.05), (.10, .0), (.125, .07), (.13, .10), (.142, .10), (.142, .135), (.122, .14)], 20, .008, 1), ('green', 'orange', 'iron', 'cream')[(k * 7) % 4], m); A(lathe([(.143, .10), (.147, .125), (.120, .145)], 20, .004, 1), 'chrome', m, way='none'); A(lathe([(.124, .13), (.08, .15), (0, .158)], 18, 0, 1), 'headlamp', m, g='glow'); A(box(.05, .03, .1, .006), 'iron', move(*(p + (0, 0, .04))) @ turn('Z', math.degrees(a)))

# ---- the way out --------------------------------------------------------------------------------------------------------
def way_out():
    g, C = 'door', move(0, 0, 1.95); A.at = wall(N) @ C @ turn('X', 90)
    def pol(r, deg, z): a = math.radians(deg); return (r * math.cos(a), r * math.sin(a), z)
    for k in range(20):                                                     # the collar: cast segments, bolted
        a0, a1 = k * 18 + 9, k * 18 + 27
        if math.sin(math.radians(k * 18 + 18)) < -.93: continue
        def at(u, t, out): q = math.radians(a0 + (a1 - a0) * np.clip(u, .006, .994)); r = 1.78 + .60 * t; return (r * math.cos(q), r * math.sin(q), out)
        A(panel(at, .11, .15, .15, .05, 1, 5), 'cast', g=g, way='room', dense=1.1)
        for u in (.055, .945): [A(bolt(at(u, t, .15), (0, 0, 1), .021), 'rivet', g=g) for t in (.3, .7)]
        for u in (.3, .7): A(bolt(at(u, .925, .15), (0, 0, 1), .021), 'rivet', g=g)
        q = np.linspace(a0, a1, 7); A(swept([[pol(2.37, x, -.02), pol(2.37, x, .15), pol(2.46, x, .06), pol(2.46, x, -.02)] for x in q]), 'grout', g=g, dense=.8)
    A(lathe([(1.785, .15), (1.77, .10), (1.75, -.35)], 72, 0, 1, full=True), 'steel', g=g, way='none')
    A(lathe([(1.76, -.3), (1.71, .08), (1.66, .15), (1.52, .15), (1.505, .135), (1.03, .135), (1.0, .15), (.96, .29), (.90, .315), (.70, .36), (.67, .34), (.655, .30), (.44, .30), (.42, .33), (.40, .41), (.30, .44), (.262, .44), (.25, .40), (.245, .36)], 96, .012, 2, full=True), 'door', g=g, dense=1.3)
    A(lathe([(.25, .37), (.13, .40), (0, .41)], 32, 0, 1), 'eye', g='glow')
    A(lathe([(.242, .37), (.242, .46), (.262, .475), (.335, .475), (.345, .46), (.345, .42)], 40, .006, 2, full=True), 'brass', g=g, dense=1.4)
    for k in range(12): A(bolt(pol(.302, k * 30 + 15, .475), (0, 0, 1), .014), 'brass', g=g)
    for x in (-.085, .085): A(rod((x, -.22, .465), (x, .22, .465), .010, 8), 'steel', g=g)          # guard bars over the glass
    for k in range(16):
        if 0 < k * 22.5 + 11 < 180: continue
        A(bolt(pol(.80, k * 22.5 + 11, .337), (.22 * math.cos(math.radians(k * 22.5 + 11)), .22 * math.sin(math.radians(k * 22.5 + 11)), 1), .026), 'rivet', g=g)
    for k in range(30): A(rivet(pol(1.59, k * 12, .15), (0, 0, 1), .019), 'rivet', g=g)
    # locking ring: toothed, bare steel, with an eye for every bolt
    A(gear(1.07, 1.225, 1.285, 84, .10), 'steel', move(0, 0, .155), g=g, dense=1.5); A(lathe([(1.08, .255), (1.085, .275), (1.15, .275), (1.16, .255)], 84, .004, 1, full=True), 'brass', g=g, way='none')
    for k in range(10):
        a = 18 + 36 * k; m = turn('Z', a)
        A(rod((1.115, .0, .25), (1.115, 0, .335), .030, 12), 'steel', m, g=g); A(box(.30, .060, .030, .012), 'steel', m @ move(1.24, 0, .30), g=g, dense=1.3)
        A(box(.15, .24, .17, .022, taper=(.86, .84)), 'orange', m @ move(1.425, 0, .23), g=g, dense=1.4); [A(bolt((1.425 + x, y, .165), (0, 0, 1), .015), 'rivet', m, g=g) for x in (-.095, .095) for y in (-.09, .09)]; A(box(.24, .25, .02, .005), 'iron', m @ move(1.425, 0, .155), g=g)
        A(rod((1.28, 0, .27), (1.90, 0, .27), .058, 18), 'steel', m, g=g, dense=1.5); A(ringed(1.515, .27, .058, .078, .035), 'brass', m, g=g)
        A(box(.24, .34, .30, .03, taper=(.9, .82)), 'cast', m @ move(1.95, 0, .26), g=g, dense=1.3); A(ringed(1.83, .27, .058, .092, .04), 'steel', m, g=g); [A(bolt((1.95 + x, y, .412), (0, 0, 1), .020), 'rivet', m, g=g) for x in (-.06, .06) for y in (-.085, .085)]
    # motor, gearbox and pinion, in the teeth between two bolts
    m = turn('Z', -36); A(gear(.03, .105, .15, 13, .11), 'steel', m @ move(1.41, 0, .155) @ turn('Z', 14), g=g, dense=1.5)
    A(lathe([(0, .28), (.17, .28), (.19, .30), (.19, .44), (.15, .47), (.06, .48), (.05, .51), (0, .51)], 28, .012), 'green2', m @ move(1.40, 0, 0), g=g, dense=1.3); [A(bolt((1.40 + .165 * math.cos(q), .165 * math.sin(q), .452), (0, 0, 1), .011), 'rivet', m, g=g) for q in np.arange(8) * math.pi / 4]
    A(box(.16, .17, .15, .02), 'green2', m @ move(1.22, 0, .39), g=g); body = turn('Y', -90)
    A(lathe([(0, 0), (.10, 0), (.135, .02), (.135, .44), (.12, .47), (.05, .48), (0, .48)], 28, .01), 'green2', m @ move(1.15, 0, .43) @ body, g=g, dense=1.3)
    for q in np.linspace(.07, .39, 9): A(lathe([(.13, q), (.158, q), (.158, q + .012), (.13, q + .012)], 28, .002, 1), 'green2', m @ move(1.15, 0, .43) @ body, g=g)
    A(box(.16, .10, .08, .012), 'iron', m @ move(.93, 0, .60), g=g); A(box(.30, .22, .10, .015), 'cast', m @ move(.93, 0, .30), g=g)
    A.at = wall(N)
    A(tube([(.62, -.66, 1.42), (.75, -.78, 1.05), (1.35, -.62, .62), (2.1, -.42, .52), (2.55, -.20, .75)], .024, 9, 40, ribs=70, deep=.18), 'rubber', g=g)
    # the big handwheel round the glass
    w = A.at @ C @ turn('X', 90); keep = A.at; A.at = w; q = np.arange(48) * 2 * math.pi / 48; A(ring(np.c_[.53 * np.cos(q), .53 * np.sin(q), 0 * q + .60], .026, 10), 'steel', g=g, dense=1.6)
    for k in range(5): a = math.radians(72 * k + 90); c, s = math.cos(a), math.sin(a); A(tube([(.37 * c, .37 * s, .45), (.43 * c, .43 * s, .55), (.53 * c, .53 * s, .60)], .021, 8, 7), 'steel', g=g, dense=1.4); A(rod((.53 * math.cos(a + .6), .53 * math.sin(a + .6), .60), (.53 * math.cos(a + .6), .53 * math.sin(a + .6), .74), .020, 12), 'wood', g=g) if k == 0 else None
    A(lathe([(.345, .42), (.405, .42), (.405, .50), (.36, .52), (.345, .50)], 40, .006, 1, full=True), 'steel', g=g, dense=1.4)
    A.at = keep
    # hinge post in three bearings, two crane arms, a strut between them
    px, pd = -2.52, -.34; A(rod((px, pd, .02), (px, pd, 3.95), .085, 20), 'steel', g=g, dense=1.2)
    for z in (.42, 1.95, 3.55): A(box(.34, .40, .30, .03), 'cast', move(px, -.17, z), g=g); A(lathe([(.085, -.17), (.15, -.17), (.15, .17), (.085, .17)], 22, .012, 1), 'cast', move(px, pd, z), g=g); [A(bolt((px + x, -.371, z + y), (0, -1, 0), .02), 'rivet', g=g) for x in (-.12, .12) for y in (-.1, .1)]
    A(lathe([(0, 0), (.24, 0), (.24, .05), (.14, .10), (.12, .22), (0, .22)], 22, .012), 'cast', move(px, pd, 0), g=g)
    for z in (1.30, 2.60):
        a, b = np.array((px, pd, z)), np.array((-.52, -.60, 1.95 + (z - 1.95) * .86)); T = np.linspace(0, 1, 9); way = a + (b - a) * T[:, None]; hi = .23 - .10 * T; d = (b - a) / np.linalg.norm(b - a); out = np.array((d[1], -d[0], 0)); out /= np.linalg.norm(out); out = out if out[1] < 0 else -out; upw = np.cross(d, out); upw = upw if upw[2] > 0 else -upw
        s = [(-.075, -1), (.075, -1), (.075, -.76), (.022, -.68), (.022, .68), (.075, .76), (.075, 1), (-.075, 1), (-.075, .76), (-.022, .68), (-.022, -.68), (-.075, -.76)]
        A(swept([[p + out * x + upw * y * h for x, y in s] for p, h in zip(way, hi)]), 'orange', g=g, dense=1.3)
        A(lathe([(.09, -.24), (.165, -.24), (.165, .24), (.09, .24)], 24, .014, 1), 'orange', move(px, pd, z), g=g); [A(lathe([(.09, q), (.185, q), (.185, q + .02), (.09, q + .02)], 24, .004, 1), 'steel', move(px, pd, z), g=g) for q in (-.265, .245)]
        for t in (.22, .45, .68): p = way[0] + (b - a) * t; h = .23 - .10 * t; [A(beam(p - upw * h * .7 + out * x, p + upw * h * .7 + out * x, .012, .10, .003, out), 'orange', g=g) for x in (0,)]
        for t in np.linspace(.12, .9, 8): p = way[0] + (b - a) * t; h = .23 - .10 * t; [A(bolt(p + out * .076 + upw * h * j, out, .013), 'rivet', g=g) for j in (-.88, .88)]
        e = b; A(rod(e + (0, .28, 0), e + (0, -.13, 0), .075, 20), 'steel', g=g); A(rod(e + (0, .10, 0), e + (0, -.09, 0), .15, 24), 'orange', g=g, dense=1.3); A(rod(e + (0, .30, 0), e + (0, .10, 0), .19, 24, .14), 'cast', g=g); A(bolt(e + (0, -.13, 0), (0, -1, 0), .042), 'rivet', g=g)
    A(beam((-1.72, -.48, 1.42), (-1.72, -.48, 2.46), .07, .09, .01), 'orange', g=g); A(beam((-2.36, -.40, 1.45), (-1.76, -.48, 2.42), .05, .07, .008), 'orange', g=g)
    # rams from the wall to the arms, with chromed rods; a valve block and hoses
    for a, b in (((-2.62, -.16, 3.72), (-1.30, -.58, 2.62)), ((-2.66, -.16, .16), (-1.30, -.58, 1.28))):
        a, b = np.array(a), np.array(b); d = b - a; L = np.linalg.norm(d); d = d / L; p = lambda t: a + d * L * t
        A(rod(p(.06), p(.62), .072, 20), 'green2', g=g, dense=1.3); [A(rod(p(t), p(t + .035), .088, 20), 'iron', g=g) for t in (.06, .585)]; A(rod(p(.6), p(.95), .036, 16), 'chrome', g=g, dense=1.3)
        for e, o in ((a, 0), (b, 0)): A(rod(e + (0, .07, 0), e + (0, -.07, 0), .065, 16), 'steel', g=g); A(box(.14, .16, .14, .015), 'cast', move(*(e + (0, .06, 0))), g=g)
        for t in (.12, .56): q = p(t) + (0, -.08, 0); A(lathe([(0, 0), (.022, 0), (.022, .05), (0, .05)], 8, .002, 1), 'brass', move(*q) @ turn('X', 90), g=g); A(tube([q + (0, -.05, 0), q + (-.10, -.16, -.05), (-2.2, -.34, (q[2] + 1.95) / 2 + .1), (-2.05, -.13, 1.98 + (.05 if t < .3 else -.05))], .016, 7, 18), 'rubber', g=g)
    # to the right: pressure bottles, pump block, gauge
    for x in (2.28, 2.60):
        A(lathe([(0, 0), (.10, .01), (.135, .06), (.135, 1.15), (.11, 1.26), (.05, 1.31), (.05, 1.36), (.035, 1.37), (.035, 1.44), (0, 1.44)], 24, .02), 'cream', move(x, -.36, .50), g=g, dense=1.2); [A(lathe([(.136, z), (.147, z), (.147, z + .05), (.136, z + .05)], 24, .003, 1), 'iron', move(x, -.36, 0), g=g) for z in (.85, 1.45)]
        A(tube([(x, -.36, 1.93), (x, -.36, 2.06), (x - .08, -.33, 2.16), (2.30, -.24, 2.28)], .012, 7, 14), 'copper', g=g)
    A(box(.72, .34, .05, .008), 'iron', move(2.44, -.36, .475), g=g); [A(beam((x, -.36, 0), (x, -.36, .46), .06, .06), 'iron', g=g) for x in (2.14, 2.74)]; [A(box(.74, .03, .05, .004), 'iron', move(2.44, -.205, z), g=g) for z in (.875, 1.475)]
    A(box(.26, .20, .30, .02), 'green2', move(2.30, -.16, 2.42), g=g); gauge(A, move(2.30, -.265, 2.47) @ turn('X', 90), .065, g)
    A(pipe([(2.30, -.16, 2.56), (2.30, -.16, 3.70), (1.55, -.16, 4.02), (-1.55, -.16, 4.42), (-2.05, -.16, 3.8), (-2.05, -.12, 2.1)], .020, .15, 8), 'copper', g=g); A(box(.22, .12, .34, .015), 'brass', move(-2.05, -.10, 1.98), g=g)
    # sill: a steel ramp up to the lowest part of the collar, chequered
    A(swept([[(x, -1.15, .0), (x, -1.10, .025), (x, -.42, .10), (x, -.14, .10), (x, -.14, 0)] for x in (-1.25, 1.25)]), 'tread', g=g, dense=1.2)
    for x in (-1.0, -.35, .35, 1.0): A(bolt((x, -.24, .10), (0, 0, 1), .018), 'rivet', g=g)

def ringed(x, z, r0, r1, wide): v, f = lathe([(r0, 0), (r1, 0), (r1, wide), (r0, wide)], 20, .005, 1); return put(move(x - wide / 2, 0, z) @ turn('Y', 90), v), f
def gauge(A, m, r, g):
    """A dial facing along local z."""
    A(lathe([(0, -.03), (r * .9, -.03), (r, -.01), (r * 1.12, .0), (r * 1.12, .018), (r * .98, .022), (r * .94, .008)], 22, .003, 1), 'chrome', m, g=g, way='none'); A(lathe([(r * .96, .006), (0, .006)], 22, 0, 1), 'dial', m, g=g, way='none', dense=2.5)
    a = rnd.uniform(-1.2, 1.2); A(put_(turn('Z', math.degrees(a)), box(.004, r * .8, .003, 0)), 'black', m @ move(0, 0, .011) , g=g)

# ---- the sign -------------------------------------------------------------------------------------------------------------
def sign():
    g = 'sign'; A.at = move(0, 5.22, 4.42) @ turn('X', 7); wide, high = 4.12, 1.72; hw = wide / 2                    # leans a little towards whoever reads it
    n = 60; x = np.linspace(-hw + .05, hw - .05, n * 2 + 1); y = .035 + .012 * np.where(np.arange(len(x)) % 4 < 2, 1, -1); A(grid(np.array([np.c_[x, y, 0 * x + z] for z in (.08, high - .08)])), 'sheet', g=g, way='room', dense=1.1)
    for z in (.0, .47, high): A(angle_iron((-hw, .10, z), (hw, .10, z), .06, .007, (0, 1, 0)), 'rusty', g=g); A(box(wide, .012, .06, .002), 'rusty', move(0, .012, z), g=g)
    for x in (-hw, -hw / 3, hw / 3, hw): A(box(.06, .014, high + .06, .002), 'rusty', move(x, .008 if abs(x) > 1 else .10, high / 2), g=g)
    for x in (-hw, hw):
        for z in (0, .47, high): A(box(.18, .010, .18, .002), 'rusty', move(x * .985, -.003, z), g=g); [A(rivet((x * .985 + i, -.008, z + j), (0, -1, 0), .012), 'rivet', g=g) for i in (-.055, .055) for j in (-.055, .055)]
    for a, b in (((-hw, .13, 0), (-hw / 3, .13, high)), ((hw, .13, 0), (hw / 3, .13, high)), ((-hw / 3, .13, high), (hw / 3, .13, 0))): A(beam(a, b, .045, .008, .001), 'rusty', g=g)
    # letters, each from another sign
    spots = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out', 'bulbs.json'))); paints = ['tin_red', 'tin_cream', 'tin_teal', 'tin_mustard', 'tin_red', 'tin_cream']; shapes_, total = [], 0
    for (letter, font), kind in zip(SIGN, paints):
        v, f, loops = outlines(letter, font); lo, hi = v.min(0), v.max(0); cap = {'p': .86, 'e': .66, 'n': .64}.get(letter, .92); k = cap / (hi[1] - lo[1]); squeeze = {'N': 1.22, 'O': .88}.get(letter, 1.); shapes_.append((letter, v, f, loops, lo, hi, k, squeeze, kind)); total += (hi[0] - lo[0]) * k * squeeze
    fit = (3.86 - 5 * .055) / total; gap = .055; x = -1.93
    for (letter, v, f, loops, lo, hi, k, squeeze, kind), places in zip(shapes_, spots):
        inside = {'O': 'in_cream', 'p': 'in_mustard', 'e': 'in_teal', 'n': 'in_cream', 'N': 'in_red', 'V': 'in_cream'}[letter]
        k *= max(fit, .88); squeeze *= fit / max(fit, .88); S_ = np.array((k * squeeze, k)); base = .74 - (.86 - .64) * k / (.86 / (hi[1] - lo[1])) * (letter == 'p'); lift = {'O': .0, 'p': .0, 'e': .015, 'n': -.01, 'N': .02, 'V': -.01}[letter]; tilt = {'O': 0, 'p': -1.5, 'e': 2, 'n': 0, 'N': -1, 'V': 2.5}[letter]; w = (hi[0] - lo[0]) * S_[0]; m = move(x + w / 2, 0, base + lift) @ turn('Y', -tilt); F = lambda p: (np.asarray(p) - lo) * S_ - (w / 2, 0)
        q = F(v); A((np.c_[q[:, 0], np.full(len(q), -.035), q[:, 1]], f), inside, m, g=g, way='none', dense=1.6)
        for line in loops:
            c = F(line); L = len(c); A(swept([[(p[0], -.02, p[1]), (p[0], -.17, p[1])] for p in c], closed=False, loop=True), kind, m, g=g, way='none', dense=1.2)
            t = np.roll(c, -1, 0) - np.roll(c, 1, 0); t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]; inn = np.c_[-t[:, 1], t[:, 0]] * .007
            A(swept([[(p[0] + i[0], -.17, p[1] + i[1]), (p[0] + i[0], -.036, p[1] + i[1])] for p, i in zip(c, inn)], closed=False, loop=True), inside, m, g=g, way='none', dense=1.2)
            A(swept([[(p[0] + i[0] * j, -.170 - h, p[1] + i[1] * j) for j, h in ((-.6, -.004), (-.6, .005), (1.7, .005), (1.7, -.004))] for p, i in zip(c, inn)], loop=True), kind, m, g=g, dense=1.4)
        for s, t in places:
            p = ((s - .5) * w, t * (hi[1] - lo[1]) * k); u = m @ move(p[0], -.036, p[1]) @ turn('X', 90); A(lathe([(.024, 0), (.022, .02), (.015, .024)], 10, 0, 1), 'brass', u, g=g); A(lathe([(.013, .02), (.028, .045), (.032, .068), (.022, .092), (0, .10)], 12, .004, 1), 'bulb_dead' if rnd.random() < .06 else 'bulb', u, g='bulbs')
        x += w + gap
    # neon: our own hand
    rows, w = script('by Filthy Casuals'); k = 3.35 / w
    for line in rows:
        p = np.c_[line[:, 0] * k, np.full(len(line), -.085), .165 + line[:, 1] * k * .90]; A(sw(p, .0125), 'neon', g='neon')
        for e, o in ((p[0], 1), (p[-1], -1)): A(rod(e, e + (0, .075, 0), .012, 8), 'black', g=g)
        for i in range(6, len(p) - 4, 14): A(rod(p[i] + (0, .012, 0), p[i] + (0, .085, 0), .0055, 6), 'glassy', g=g, dense=.6)
    A(box(.34, .12, .20, .012), 'green2', move(-1.86, -.03, .20), g=g); [A(tube([(-1.75, -.10, .12 + .04 * i), (-1.66, -.16, .02 - .05 * i), (-1.58, -.06, .10)], .008, 6, 10), 'rubber', g=g) for i in range(2)]
    A(box(.26, .10, .30, .012), 'iron', move(1.90, -.03, .24), g=g); A(tube([(1.9, -.02, .1), (1.95, .05, -.18), (1.5, .16, -.24), (.7, .14, -.05), (.2, .14, -.20), (-.6, .14, -.03), (-1.4, .15, -.19), (-1.86, .06, .1)], .013, 7, 44), 'rubber', g=g)
    for a, b in (((-1.3, .1, 1.70), (-.4, .12, 1.45)), ((.3, .1, 1.70), (1.2, .12, 1.52))): A(tube([a, ((a[0] + b[0]) / 2, .03, 1.38), b], .009, 6, 12), 'rubber', g=g)
    M = np.linalg.inv(A.at); A.at = np.eye(4); O = np.linalg.inv(M)
    for x in (-1.75, 1.75):                                                 # cables to the vault, struts to the wall
        p = put(O, [[x, .08, high]])[0]; A(rod(p, (x * 1.02, 5.72, 6.02), .014, 8), 'steel', g=g); A(rod(p, (x * .82, 4.95, 6.42), .012, 8), 'steel', g=g); A(lathe([(0, 0), (.03, 0), (.03, .16), (0, .16)], 8, .004, 1), 'iron', frame(p, p + ((x * .82 - p[0]), 4.95 - p[1], 6.42 - p[2])) @ move(0, 0, .12), g=g)
        q = put(O, [[x * 1.05, .10, .05]])[0]; A(beam(q, (x * 1.12, 6.84, 4.32), .05, .05, .006), 'rusty', g=g); A(beam(put(O, [[x * 1.05, .1, 1.2]])[0], (x * 1.12, 6.30, 5.2), .04, .04, .006), 'rusty', g=g)

def sw(p, r, seg=6):
    """A bent glass tube through close points, with round ends."""
    t = np.gradient(p, axis=0); t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]; u = np.array((0., 1., 0.)); a = np.arange(seg) * 2 * math.pi / seg; rows = []
    for q, d in zip(p, t): e = u - d * (u @ d); e /= np.linalg.norm(e); w = np.cross(d, e); rows.append(q + r * (np.cos(a)[:, None] * e + np.sin(a)[:, None] * w))
    return swept(rows)

# ---- floor, table, step -----------------------------------------------------------------------------------------------------
CX, CY = .08, .04                                                            # the map's own middle
def slab():
    A.at = np.eye(4); g = 'floor'; ix, iy = 3.86, 2.90; a = np.unique(np.r_[np.linspace(0, 2 * math.pi, 65), np.arange(8) * math.pi / 4 + math.pi / 8, [math.atan2(sy * iy, sx * ix) % (2 * math.pi) for sx in (1, -1) for sy in (1, -1)]]); c, s = np.cos(a), np.sin(a)
    inner = np.minimum(ix / np.maximum(abs(c), 1e-9), iy / np.maximum(abs(s), 1e-9)); q = (a + math.pi / 8) % (math.pi / 4) - math.pi / 8; outer = W / np.cos(q)
    A(grid(np.array([np.c_[r * c + CX * (1 - i / 2), r * s + CY * (1 - i / 2), 0 * a] for i, r in enumerate((inner, (inner + outer) / 2, outer + .02))])), 'floor', g=g, way='room', dense=1.1)
    # the trench round the table under grating
    A.at = move(CX, CY, 0); tx, ty = 3.28, 2.32
    for (x0, y0, x1, y1) in ((-ix, ty, ix, iy), (-ix, -iy, ix, -ty), (-ix, -ty, -tx, ty), (tx, -ty, ix, ty)):
        long = x1 - x0 > y1 - y0; n = int(((x1 - x0) if long else (y1 - y0)) / .045)
        for i in range(n + 1):
            t = i / n; a, b = ((x0 + (x1 - x0) * t, y0, -.03), (x0 + (x1 - x0) * t, y1, -.03)) if long else ((x0, y0 + (y1 - y0) * t, -.03), (x1, y0 + (y1 - y0) * t, -.03)); a, b = np.array(a), np.array(b); d = np.array((.0035, 0, 0)) if long else np.array((0, .0035, 0)); h = np.array((0, 0, .03))
            A((np.array([a - d - h, a - d + h, a + d + h, a + d - h, b - d - h, b - d + h, b + d + h, b + d - h]), [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6)]), 'grate', g=g, way='none', dense=1.1)
        for t in (.12, .5, .88):
            a, b = ((x0, y0 + (y1 - y0) * t, -.012), (x1, y0 + (y1 - y0) * t, -.012)) if long else ((x0 + (x1 - x0) * t, y0, -.012), (x0 + (x1 - x0) * t, y1, -.012)); A(beam(a, b, .008, .012, 0, (0, 0, 1)), 'grate', g=g)
        for t in np.linspace(0, 1, 7 if long else 4)[1:-1]: a, b = ((x0 + (x1 - x0) * t, y0, -.02), (x0 + (x1 - x0) * t, y1, -.02)) if long else ((x0, y0 + (y1 - y0) * t, -.02), (x1, y0 + (y1 - y0) * t, -.02)); A(beam(a, b, .03, .05, .003, (0, 0, 1)), 'grate', g=g)
    for x, y in ((ix, iy), (tx, ty)): A(along([(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0)], [(-.03, -.07), (.03, -.07), (.03, .006), (-.03, .006)], loop=True), 'grate', g=g)
    P = lambda x, y, z: [(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z), (-x, -y, z)]
    A(grid(np.array([P(ix, iy, 0), P(ix, iy, -.75), P(tx - .1, ty - .1, -.75), P(tx - .1, ty - .1, 0)])), 'concrete', g=g, way='none', dense=.6)
    for i, r in ((3.45, .05), (3.66, .035)): A(pipe([(-i, -i + .95, -.45), (i, -i + .95, -.45), (i, i - .95, -.45), (-i, i - .95, -.45), (-i, -i + 1.2, -.45)], r, .15, 8), 'rusty', g=g, dense=.6)
    for sx, sy, lx in ((0, 1, 6.6), (0, -1, 6.6), (1, 0, 0), (-1, 0, 0)): A(box(lx or .03, .03 if lx else 3.8, .03, 0), 'under', move(sx * 3.72, sy * 2.76, -.66), g='glow')

def table():
    A.at = move(CX, CY, 0); g = 'table'; hx, hy, r = 2.80, 1.84, .22; c = []
    for sx, sy, a0 in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
        for a in np.radians(np.linspace(a0, a0 + 90, 6)): c.append((sx * (hx - r) + r * math.cos(a), sy * (hy - r) + r * math.sin(a), 0))
    A(along(c, [(0, -.30), (.42, -.30), (.42, .10), (.38, .16), (.10, .19), (.07, .175), (.055, .135), (.055, .04), (.03, .025), (.03, -.05), (0, -.07)], loop=True), 'cast', g=g, dense=1.6)
    A(along(c, [(.105, .188), (.135, .186), (.135, .198), (.105, .20)], loop=True), 'brass', g=g, dense=1.6)      # a worn brass strip where hands rest
    runs = [((-hx + r, -hy), (hx - r, -hy), (0, -1)), ((hx, -hy + r), (hx, hy - r), (1, 0)), ((hx - r, hy), (-hx + r, hy), (0, 1)), ((-hx, hy - r), (-hx, -hy + r), (-1, 0))]
    for (ax, ay), (bx, by), (ox, oy) in runs:
        a, b, o = np.array((ax, ay, 0.)), np.array((bx, by, 0.)), np.array((ox, oy, 0.)); L = np.linalg.norm(b - a); d = (b - a) / L; A(rack(a + o * .20 + (0, 0, .176), b + o * .20 + (0, 0, .176), pitch=.036, wide=.045, high=.022), 'steel', g=g, dense=1.6)
        n = round(L / .66); f_ = a + o * .012; A(beam(a + o * .048 + (0, 0, .085), b + o * .048 + (0, 0, .085), .012, .055, .002, o), 'brass', g=g, dense=1.5)
        for i in range(int(L / .05) + 1): p = a + d * (i * .05) + o * .040 + (0, 0, .085); A(box(.005, .006, .040 if i % 5 == 0 else .020, 0), 'black', frame(p, p + (0, 0, 1), o), g=g, way='none', dense=.8)
        for i in range(n):
            p = a + d * L * (i + .5) / n + o * .325 + (0, 0, .150); m = frame(p, p + (0, 0, 1), -o)                                             # a truck's marker lamp in a hood, looking at the map
            A(box(.17, .085, .025, .006), 'iron', m @ move(0, 0, .02), g=g); A(lathe([(.040, 0), (.040, .03), (.026, .045), (0, .048)], 14, .004, 1), 'marker', m @ move(0, -.005, .045), g='glow'); v, f = lathe([(.052, 0), (.052, .055), (.040, .07), (0, .075)], 16, .004, 1); A((v, [q for q in f if v[list(q)].mean(0)[1] > -.012 or v[list(q)].mean(0)[2] > .058]), 'chrome', m @ move(0, 0, .035), g=g, way='none', dense=1.4)
        for i in range(n + 1):
            p = a + d * L * i / n; m = frame(p + o * .27 + (0, 0, .165), p + o * .27 + (0, 0, 1.165), -o); A(box(.075, .30, .016, .004), 'cast', m @ turn('X', -3) @ move(0, .0, .004), g=g, dense=1.3); [A(bolt((0, y, .012), (0, 0, 1), .013), 'rivet', m @ turn('X', -3), g=g) for y in (-.12, .12)]
            A(box(.09, .03, .26, .008), 'cast', m @ move(0, .155, -.17), g=g)
    for sx in (-1, 1):
        for sy in (-1, 1): A(lathe([(0, 0), (.07, 0), (.07, .02), (.045, .035), (0, .035)], 16, .004, 1), 'brass', move(sx * (hx + .15), sy * (hy + .15), .165), g=g)
    # rail on three sides: posts in cast feet, two tubes
    ox, oy = hx + .52, hy + .52; path = [(-ox, -oy + .3, .84), (-ox, oy, .84), (ox, oy, .84), (ox, -oy + .3, .84)]
    A(pipe(path, .026, .22, 12), 'railing', g=g, dense=1.5); A(pipe([(x, y, .50) for x, y, z in path], .016, .22, 8), 'railing', g=g, dense=1.2)
    posts = [(-ox, y) for y in np.linspace(-oy + .3, oy - .35, 4)] + [(x, oy) for x in np.linspace(-ox + .45, ox - .45, 5)] + [(ox, y) for y in np.linspace(-oy + .3, oy - .35, 4)]
    for x, y in posts: A(lathe([(0, 0), (.065, 0), (.065, .018), (.036, .03), (.030, .09), (.020, .10), (.020, .47), (.030, .475), (.030, .525), (.020, .53), (.020, .79), (.036, .805), (.040, .84), (.034, .875), (0, .885)], 10, 0, 1), 'railing', move(x, y, .004), g=g, dense=1.3)
    for x, n in ((-1.3, 3), (.9, 2)): q = np.linspace(0, n * 2 * math.pi, n * 9); A(tube(np.c_[x + np.linspace(-.12, .12, len(q)), oy + .032 * np.cos(q), .84 + .032 * np.sin(q)], .012, 6, len(q) * 2), 'leather', g=g)

def step():
    A.at = np.eye(4); g = 'step'; hx, y0, y1, z = 1.72, -5.62, -3.30, .57
    for i in range(3):
        a, b = -hx + 2 * hx * i / 3, -hx + 2 * hx * (i + 1) / 3; A(box(b - a - .008, y1 - y0, .016, .004), 'tread', move((a + b) / 2, (y0 + y1) / 2, z - .008), g=g, dense=1.5); [A(bolt((x, y, z), (0, 0, 1), .013, False), 'rivet', g=g) for x in (a + .05, b - .05) for y in (y0 + .06, (y0 + y1) / 2, y1 - .06)]
    for y, s in ((y1, 1), (y0, -1)): A(swept([[(x, y - s * .02, z - .15), (x, y + s * .012, z - .15), (x, y + s * .012, z - .004), (x, y, z + .005), (x, y - s * .05, z + .005)] for x in (-hx - .01, hx + .01)]), 'orange', g=g, dense=1.5)
    for x, s in ((-hx, -1), (hx, 1)):
        A(swept([[(x - s * .02, y, z - .15), (x + s * .012, y, z - .15), (x + s * .012, y, z - .004), (x, y, z + .005), (x - s * .05, y, z + .005)] for y in (y0, y1)]), 'iron', g=g); [A(beam((x, y, 0), (x, y, z - .02), .08, .08), 'iron', g=g) for y in (y0 + .05, (y0 + y1) / 2, y1 - .05)]
        for a, b in ((y0 + .05, (y0 + y1) / 2), ((y0 + y1) / 2, y1 - .05)): A(beam((x, a, .05), (x, b, z - .16), .03, .012, .002, (1, 0, 0)), 'iron', g=g); A(beam((x, b, .05), (x, a, z - .16), .03, .012, .002, (1, 0, 0)), 'iron', g=g)
    A(grid(np.array([[(-hx + .06, y, q) for q in (0, z - .02)] for y in (y0 + .06, y1 - .06)])), 'dark', g=g, way='none', dense=.4); A(grid(np.array([[(hx - .06, y, q) for q in (0, z - .02)] for y in (y0 + .06, y1 - .06)])), 'dark', g=g, way='none', dense=.4)
    for i, (d, h) in enumerate(((.62, .19), (.31, .38))):
        for y, s in ((y1, 1), (y0, -1)):
            A(box(1.5, .33, .018, .004), 'tread', move(0, y + s * (d - .165), h), g=g, dense=1.5); A(box(1.5, .014, .19, .003), 'iron', move(0, y + s * (d - .02), h - .10), g=g); A(box(1.5, .02, .035, .004), 'steel', move(0, y + s * d, h - .004), g=g)
    for y, s in ((y1, 1), (y0, -1)): A(box(3.42, .012, .42, .002), 'dark', move(0, y - s * .06, .21), g=g, dense=.4)
def dashboards():
    # two truck dashboards on stands, one with its wheel
    g = 'step'
    for x, q in ((-2.28, 24), (2.28, -24)):
        A.at = move(x, -3.35, 0) @ turn('Z', q); m = 'cream' if x < 0 else 'green2'
        A(lathe([(0, 0), (.26, 0), (.26, .025), (.12, .05), (.075, .10), (.065, .62), (.11, .70), (0, .70)], 22, .012), 'iron', g=g); s = [(-.30, .70), (-.34, .74), (-.33, .80), (.05, .98), (.10, 1.07), (.20, 1.10), (.27, 1.07), (.29, .98), (.24, .74), (.18, .70)]; P = rounded(s, .025, 2, closed=True)
        A(swept([[(X, p[0] * k, .85 + (p[1] - .85) * k) for p in P] for X, k in ((-.52, .90), (-.50, 1.), (.50, 1.), (.52, .90))]), m, g=g, dense=1.8)
        A(along([(-.47, -.27, .835), (.47, -.27, .835), (.47, .02, .972), (-.47, .02, .972)], [(-.006, 0), (.006, 0), (.006, .008), (-.006, .008)], (0, -.43, .9), loop=True), 'chrome', g=g, dense=1.4)
        face = move(0, -.125, .908) @ turn('X', 25.3)
        for i, (gx, gy, gr) in enumerate(((-.36, .05, .062), (-.20, .05, .062), (-.05, .06, .045), (.06, .06, .045))): gauge(A, face @ move(gx, gy, .004), gr, g)
        for i in range(6): tx = -.40 + i * .075; A(lathe([(0, 0), (.013, 0), (.013, .008), (.006, .010), (.005, .035), (.008, .04), (0, .043)], 8, .001, 1), 'chrome', face @ move(tx, -.085, .003) @ turn('X', 18 if i % 3 else -18), g=g, dense=1.6)
        for i, k in enumerate(('jewel_red', 'marker', 'jewel_green')): A(lathe([(.016, 0), (.014, .010), (0, .016)], 12, .002, 1), k, face @ move(.09 + i * .055, -.085, .004), g='glow')
        if x > 0:
            u = face @ move(.29, .03, .0); A(rod((0, 0, 0), (0, 0, .15), .024, 12), 'steel', u, g=g); A(put_(move(0, 0, .19), wheel(.20, 3, .013, .045, .03)), 'rubber', u, g=g, dense=1.8)
        else:
            for i in range(3): u = face @ move(.21 + i * .10, .03, 0); A(box(.03, .16, .008, .002), 'black', u @ move(0, 0, .004), g=g); lean = (-22, 14, 24)[i]; A(put_(turn('X', lean), rod((0, 0, 0), (0, 0, .15), .007, 8)), 'steel', u, g=g, dense=1.6); A(put_(turn('X', lean) @ move(0, 0, .165), ball(.022, 14, 8)), ('knob_red', 'black', 'cream')[i], u, g=g, dense=1.6)
        A(tube([(-.2, .24, .85), (-.3, .42, .5), (-.15, .5, .12), (.0, .9, -.02)], .018, 7, 22), 'rubber', g=g)
        A(lathe([(0, 0), (.042, 0), (.046, .006), (.046, .095), (.040, .095), (.038, .02), (0, .02)], 18, .004, 1), 'in_cream', move(-.30 if x > 0 else .34, .19, 1.09), g=g, dense=2.)
