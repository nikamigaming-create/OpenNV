"""The Stoker: a walking boiler, our own design. Furnace in the chest, a mask of three unequal lenses, a ram for a right
fist and a grapple for a left one.
stoker.py look|bake [torso]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boss_kit import *
ARG = sys.argv[sys.argv.index('--') + 1:]; HALF = 'torso' in ARG; NAME = 'stoker_torso' if HALF else 'stoker'
rng = np.random.default_rng(5)
SH, EL, WR = V(1.08, .0, 2.54), V(1.36, .10, 1.84), V(1.42, -.24, 1.22)
HI, KN, AN = V(.40, .02, 1.46), V(.50, -.10, .90), V(.54, .04, .30)
m_ = lambda p: p * [-1, 1, 1]
JOINTS = {'hips': (None, V(0, .02, 1.50)), 'spine': ('hips', V(0, .03, 1.70)), 'chest': ('spine', V(0, .04, 1.95)), 'head': ('chest', V(0, -.48, 2.76))}
for s, f in (('l', lambda p: p), ('r', m_)):
    JOINTS |= {f'uarm_{s}': ('chest', f(SH)), f'farm_{s}': (f'uarm_{s}', f(EL)), f'hand_{s}': (f'farm_{s}', f(WR))}
    if not HALF: JOINTS |= {f'thigh_{s}': ('hips', f(HI)), f'shin_{s}': (f'thigh_{s}', f(KN)), f'foot_{s}': (f'shin_{s}', f(AN))}
FL = frame(EL, WR); FR = frame(m_(EL), m_(WR)); UL = frame(SH, EL); LEN = np.linalg.norm(WR - EL); UP = np.linalg.norm(EL - SH)
for i in range(3): a = math.radians(90 + i * 120); JOINTS[f'claw_{i + 1}'] = ('hand_l', put(FL, V(.15 * math.cos(a), .15 * math.sin(a), LEN + .16)))
swap = lambda b: b[:-1] + {'l': 'r', 'r': 'l'}[b[-1]] if b[-2:] in ('_l', '_r') else b
B = Body(NAME); A = B.add

def blend(rows, axis=2):
    """Weights that pass from bone to bone along an axis: (place, bone) rows."""
    def g(v):
        t = np.asarray(v)[:, axis]; X = [r[0] for r in rows]; return {b: np.interp(t, X, np.eye(len(rows))[i]) for i, (_, b) in enumerate(rows)}
    return g

# ---- the boiler ---------------------------------------------------------------------------------------------------------
shell = Loft([(1.80, .46, .40, .03, 2.2), (1.96, .66, .55, .01, 2.3), (2.20, .82, .66, -.02, 2.5), (2.48, .92, .70, .0, 2.5), (2.74, .90, .66, .06, 2.4), (2.92, .70, .52, .12, 2.2), (3.02, .40, .32, .15, 2.0)])
v, f = grid(shell.skin(1.80, 3.02, 18, 48), True); f += [tuple(range(48))[::-1], tuple(range(len(v) - 48, len(v)))]; A((v, f), 'iron', 'chest')
def patch(z0, z1, a0, a1, out=.035, rows=12, cols=16, cut=0., skew=0.):
    """A plate on the boiler; cut draws its lower corners in, skew lifts its far edge."""
    T, U = np.meshgrid(np.linspace(0, 1, rows), np.linspace(0, 1, cols), indexing='ij'); Z = z0 + (z1 - z0) * T + cut * (1 - T) * (2 * U - 1) ** 2 + skew * U * (1 - T); return shell(Z, a0 + (a1 - a0) * U, out)
for s in (1, -1):
    B.plate(patch(2.20, 2.86, s * 27, s * 84, .050, cut=.07), 'green', 'chest', flush=True, thick=.05, bevel=.012, bolts='tbr', step=.13)      # breast
    B.plate(patch(1.90, 2.23, s * 34, s * 92, .030, cut=.03), 'green', 'chest', flush=True, thick=.035, bolts='b', step=.12)                     # below it
    B.plate(patch(1.92, 2.62, s * 95, s * 128, .040), 'bone', 'chest', flush=True, thick=.04, bevel=.01, bolts='tb', step=.11)                   # under the arm
    B.plate(patch(2.06, 2.90, s * 131, s * 172, .045), 'green', 'chest', flush=True, thick=.045, bevel=.01, bolts='tbl', step=.13)               # back
    for k in range(4): z = 2.42 + k * .055; B.plate(patch(z, z + .026, s * 101, s * 122, .055, 3, 8), 'iron', 'chest', flush=True, thick=.02, bevel=.005)
for z, o in ((1.885, .035), (2.90, .055)):                                                                                          # iron hoops
    B.plate(np.concatenate([shell(np.full((3, 57), zz)[i:i + 1] if False else np.full((1, 57), zz), np.linspace(-180, 180, 57)[None], o) for i, zz in enumerate((z - .032, z, z + .032))]), 'iron', 'chest', flush=True, thick=.03, bevel=.008)
    for d in np.arange(0, 360, 12): p = shell(z, d, o); B.bolt(p, p - shell(z, d, 0), 'chest', r=.014)

# ---- the furnace -----------------------------------------------------------------------------------------------------------
FY = -.70; hood = lambda w, h, y, r: rounded([(-w, -h), (w, -h), (w, h * .55), (w * .62, h), (-w * .62, h), (-w, h * .55)], r, 3, True)
def frame_ring(w, h, t, y0, y1, mat, bone='chest', z=2.13, r=.05):
    """A cast frame round an opening, from y0 (back) to y1 (front)."""
    a, b = hood(w, h, 0, r), hood(w - t, h - t, 0, r); n = len(a); e = .012
    rows = [(a, y0), (a, y1 + e), (a * (1 - e / w), y1), (b * (1 + e / w), y1), (b, y1 + e), (b, y0)]; v = np.vstack([np.c_[q[:, 0], np.full(n, y), q[:, 1] + z] for q, y in rows]); f = [(i * n + k, i * n + (k + 1) % n, ((i + 1) % 6) * n + (k + 1) % n, ((i + 1) % 6) * n + k) for i in range(6) for k in range(n)]; A((v, f), mat, bone)
frame_ring(.335, .245, .06, -.50, -.80, 'iron'); frame_ring(.372, .282, .045, -.52, -.735, 'bone'); frame_ring(.280, .190, .03, -.50, -.785, 'steel')
for p in [(x, z) for x in (-.305, .305) for z in (1.93, 2.06, 2.20)] + [(-.17, 1.915), (0, 1.915), (.17, 1.915), (-.13, 2.345), (0, 2.345), (.13, 2.345)]: B.bolt((p[0], -.80, p[1]), (0, -1, 0), 'chest', r=.015, hexed=True)
for x in np.linspace(-.19, .19, 5): A(tube([(x, -.755, 1.93), (x * 1.03, -.800, 2.02), (x * 1.03, -.805, 2.16), (x * .96, -.755, 2.33)], .017, 10, 12), 'iron', 'chest')
A(tube([(-.26, -.765, 2.09), (0, -.785, 2.09), (.26, -.765, 2.09)], .014, 8, 8), 'iron', 'chest')
A((lambda q: (q[0] * [.29, 1, .21] + [0, -.60, 2.13], q[1]))(box(2, .04, 2, 0)), 'soot', 'chest')
for i in range(38):                                                                                                               # coals, heaped below
    v, f = ball(1, 7, 4); d = rng.normal(size=(len(v), 3)) * .10; x = rng.uniform(-.24, .24); z = 1.95 + rng.uniform(0, .17) * (1 - (x / .30) ** 2); r = rng.uniform(.026, .052); A(((v + d) * r * [1.2, 1, .9] + [x, -.655 + rng.uniform(-.02, .03), z], f), 'ember' if rng.random() < .62 else 'coal', 'chest')
B.plate(np.stack([np.stack([np.linspace(-w, w, 12), np.full(12, y), z - .10 * np.abs(np.linspace(-1, 1, 12)) ** 2.4], -1) for w, y, z in ((.37, -.60, 2.475), (.36, -.76, 2.455), (.33, -.90, 2.405))]), 'bone', 'chest', thick=.028, bevel=.008, bolts='t', step=.12)  # a hood against the glare
for z in (2.02, 2.24): A(lathe([(0, -.05), (.026, -.05), (.026, .05), (0, .05)], 14, .008), 'steel', 'chest', at=move(.375, -.715, z)); A(box(.09, .03, .05, .008), 'iron', 'chest', at=move(.41, -.70, z))
A(tube([(-.36, -.76, 2.03), (-.40, -.84, 2.06), (-.40, -.85, 2.20), (-.36, -.76, 2.24)], .013, 8, 14), 'steel', 'chest')

for s in (1, -1):
    A(tube([shell(z, s * d, .045) for z, d in ((2.36, 17), (2.48, 17), (2.62, 18), (2.76, 15), (2.88, 12))], .030, 12, 16), 'copper', 'chest')
    for z in (2.50, 2.70): p, q = shell(z, s * 17.6, .045), shell(z + .02, s * 17.6, .045); A(lathe([(.030, -.028), (.046, -.028), (.046, .028), (.030, .028)], 16, .006), 'steel', 'chest', at=frame(p, q))
B.plate(patch(2.46, 2.70, -11, 11, .045, 6, 8), 'iron', 'chest', flush=True, thick=.035, bevel=.010, bolts='tblr', step=.07, boltr=.012, inset=.035)
# ---- gorget and mask ----------------------------------------------------------------------------------------------------------
T, U = np.meshgrid(np.linspace(0, 1, 10), np.linspace(-1, 1, 36), indexing='ij'); ang = np.radians(180 + U * 122); lift = np.cos(U * math.pi / 2 * .92) ** .8
B.plate(np.stack([(.50 + .13 * T) * np.sin(ang), -.17 - (.46 + .13 * T) * np.cos(ang), 2.80 + T * (.10 + .31 * lift)], -1), 'bone', 'chest', thick=.045, bevel=.012, trim=.020, bolts='t', step=.12, inset=.06)
A(lathe([(.36, -.08), (.36, .02), (.31, .06), (.25, .06), (.25, -.08)], 36, .014), 'iron', 'chest', at=move(0, -.40, 2.77) @ turn('X', 24))
A(tube([(0, -.22, 2.68), (0, -.40, 2.82), (0, -.56, 2.90)], .21, 20, 18, 5, .10), 'rubber', blend([(-.46, 'head'), (-.28, 'chest')], 1))
H = move(0, -.60, 2.86) @ turn('X', 9); skull = Loft([(-.20, .15, .17, -.03, 2.6), (-.12, .20, .22, -.03, 2.7), (0, .235, .255, -.01, 2.6), (.11, .225, .24, .01, 2.4), (.19, .165, .175, .03, 2.2), (.232, .05, .055, .04, 2.0)])
v, f = grid(skull.skin(-.20, .232, 16, 40), True); f += [tuple(range(40))[::-1], tuple(range(len(v) - 40, len(v)))]; A((v, f), 'iron', 'head', 'fine', H)
def onskull(z0, z1, a0, a1, out=.014, rows=9, cols=14, cut=0.): T, U = np.meshgrid(np.linspace(0, 1, rows), np.linspace(0, 1, cols), indexing='ij'); return skull(z0 + (z1 - z0) * T + cut * (1 - T) * (2 * U - 1) ** 2, a0 + (a1 - a0) * U, out)
for s in (1, -1): B.plate(onskull(.10, .205, s * 10, s * 172, .016, 7, 20), 'green', 'head', 'fine', .018, .005, H, flush=True, bolts='b', step=.055, boltr=.0065, inset=.018); B.plate(onskull(-.15, .085, s * 78, s * 165, .016), 'green', 'head', 'fine', .018, .005, H, flush=True, bolts='tbl', step=.055, boltr=.0065, inset=.018)
B.plate(np.stack([np.stack([np.full(18, x), y, z], -1) for x in (-.022, .022) for y, z in [(lambda c: (c[:, 0], c[:, 1]))(curve([(-.245, .10), (-.19, .215), (-.02, .275), (.14, .235), (.235, .09)], 18))]]), 'bone', 'head', 'fine', .03, .006, H)   # a keel over the crown
def lens(x, z, r, y, yaw, pitch):
    m = H @ move(x, y, z) @ turn('Z', yaw) @ turn('X', 90 + pitch); A(lathe([(r * 1.36, -.07), (r * 1.36, .012), (r * 1.18, .040), (r * 1.02, .040), (r * .98, .012), (r * .98, -.02)], 32, .006), 'copper', 'head', 'fine', m)
    A(lathe([(r, -.004), (r * .82, .004), (r * .5, .012), (0, .016)], 28, 0, 1), 'lens', 'head', 'glow', m); A(lathe([(r * .46, .006), (r * .40, .018), (0, .021)], 20, 0, 1), 'core', 'head', 'glow', m); A(ring([(r * .72 * math.cos(a), r * .72 * math.sin(a), .010) for a in np.linspace(0, 2 * math.pi, 20, endpoint=False)], r * .045, 6), 'iron', 'head', 'fine', m)
    for k in range(4): a = k * math.pi / 2 + .78; A(box(r * .30, r * .07, .008, 0), 'iron', 'head', 'fine', m @ turn('Z', math.degrees(a)) @ move(r * .86, 0, .010))
    for k in range(8): a = k * math.pi / 4 + .2; B.bolt((r * 1.27 * math.cos(a), r * 1.27 * math.sin(a), .024), (math.cos(a) * .5, math.sin(a) * .5, 1), 'head', 'fine', max(r * .085, .005), m)
lens(-.088, .012, .064, -.252, -13, 0); lens(.080, .040, .040, -.252, 14, 4); lens(.140, -.026, .030, -.236, 26, -2)
for s in (1, -1):                                                                                                                 # the brow: two heavy hoods that fall towards the middle
    T, U = np.meshgrid(np.linspace(0, 1, 7), np.linspace(0, 1, 12), indexing='ij'); a = s * (3 + 72 * U); base = skull(.135 + .035 * U - .02 * T, a, .020); push = np.stack([np.sin(np.radians(a)), -np.cos(np.radians(a)), 0 * a], -1); B.plate(base + push * (.105 * T * (1 - .35 * U))[..., None] + np.stack([0 * T, 0 * T, -(.050 * (1 - U) ** 1.3 + .012) * T ** 1.5], -1), 'iron', 'head', 'fine', .022, .006, H, bolts='b', step=.05, boltr=.0065, inset=.016)
    B.plate(onskull(-.19, -.045, s * 26, s * 76, .018, 7, 10, .03), 'bone', 'head', 'fine', .020, .006, H, flush=True, bolts='lr', step=.045, boltr=.0065, inset=.018)                                      # cheeks
A(lathe([(.118, -.09), (.118, .03), (.100, .055), (.084, .055), (.080, .035), (0, .035)], 32, .010), 'steel', 'head', 'fine', H @ move(.0, -.225, -.125) @ turn('X', 104))                            # breather
for k in range(5): z = -.046 + k * .023; w = math.sqrt(.080 ** 2 - z * z); A(box(2 * w, .012, .016, .004), 'iron', 'head', 'fine', H @ move(0, -.225, -.125) @ turn('X', 104) @ move(0, z, .046) @ turn('X', 62))
for s in (1, -1):
    A(lathe([(.045, -.03), (.045, .03), (.036, .045), (0, .045)], 18, .008), 'copper', 'head', 'fine', H @ move(s * .165, -.175, -.125) @ turn('Y', s * 62) @ turn('X', 24))
    A(tube([put(H, V(s * .19, -.20, -.13)), (s * .33, -.86, 2.62), (s * .43, -.84, 2.53), (s * .52, -.72, 2.50), (s * .53, -.58, 2.54)], .036, 10, None, 20, .22), 'rubber', lambda v: (lambda t: {'head': t, 'chest': 1 - t})(np.clip((v[:, 2] - 2.58) / .14, 0, 1)))
    A(lathe([(.060, -.05), (.060, .02), (.045, .04), (.036, .04)], 16, .008), 'copper', 'chest', at=frame(V(s * .53, -.60, 2.54), V(s * .515, -.74, 2.50)))

# ---- on the back: pressure vessel, flues, valve ---------------------------------------------------------------------------------
drum = [(0, -.56), (.12, -.55), (.21, -.50), (.25, -.42), (.25, .42), (.21, .50), (.12, .55), (0, .56)]; D = move(0, .80, 2.26) @ turn('Y', 90)
A(lathe(drum, 40, .04, 4), 'copper', 'chest', at=D)
for x in (-.36, -.12, .12, .36): A(lathe([(.248, -.026), (.272, -.026), (.272, .026), (.248, .026)], 40, .007), 'iron', 'chest', at=D @ move(0, 0, x)); A(box(.055, .06, .10, .010), 'iron', 'chest', at=D @ move(-.285, 0, x)); B.bolt((-.285, .032, x), (0, 1, 0), 'chest', r=.013, at=D, hexed=True)
for x in (-.36, .36): A(box(.13, .26, .16, .02), 'iron', 'chest', at=move(x, .66, 2.26))
for s in (1, -1):
    F = move(s * .40, .64, 2.42) @ turn('Y', s * 7) @ turn('X', -9)
    A(lathe([(.10, -.05), (.10, .10), (.125, .14), (.125, .62), (.112, .66), (.112, .98), (.150, 1.00), (.150, 1.06), (.118, 1.08), (.098, 1.08), (.098, .80)], 28, .014), 'iron', 'chest', at=F)
    A(lathe([(.098, .82), (0, .82)], 28, 0, 1), 'soot', 'chest', at=F)
    for z in (.20, .56): A(lathe([(.124, z - .022), (.139, z - .022), (.139, z + .022), (.124, z + .022)], 28, .006), 'steel', 'chest', at=F)
    for a in range(0, 360, 30): q = math.radians(a); A(box(.012, .034, .30, .004), 'iron', 'chest', at=F @ turn('Z', a) @ move(0, -.137, .385))
    A(tube([(s * .40, .62, 2.40), (s * .42, .60, 2.28), (s * .36, .56, 2.16)], .085, 16, 10), 'iron', 'chest')
    A(tube([(s * .55, .80, 2.26), (s * .70, .80, 2.28), (s * .82, .66, 2.36), (s * .84, .46, 2.40)], .045, 14, 18), 'copper', 'chest'); A(lathe([(.045, -.03), (.066, -.03), (.066, .03), (.045, .03)], 18, .008), 'steel', 'chest', at=frame(V(s * .63, .815, 2.262), V(s * .72, .80, 2.29)))
W = move(0, 1.05, 2.30) @ turn('X', -90); A(ring([(.115 * math.cos(a), .115 * math.sin(a), .05) for a in np.linspace(0, 2 * math.pi, 28, endpoint=False)], .014, 10), 'red', 'chest', at=W); A(lathe([(.034, -.02), (.034, .06), (.022, .075), (0, .075)], 14, .006), 'steel', 'chest', at=W)
for a in range(0, 180, 60): A(box(.23, .018, .014, .004), 'red', 'chest', at=W @ turn('Z', a) @ move(0, 0, .05))
G = move(.24, 1.035, 2.33) @ turn('X', -90); A(lathe([(.062, -.03), (.062, .022), (.054, .030), (.046, .030), (.046, .014), (0, .014)], 24, .005), 'copper', 'chest', at=G); A(box(.007, .040, .004, .001), 'red', 'chest', at=G @ turn('Z', 40) @ move(0, .014, .018))

# ---- waist --------------------------------------------------------------------------------------------------------------------------
waist = blend([(1.56, 'hips'), (1.72, 'spine'), (1.90, 'chest')])
def bellows(r, z0, z1, n, deep=.045): return [(r - deep * (.5 - .5 * math.cos(2 * math.pi * k / 4 + .0)) if k % 4 else r, z0 + (z1 - z0) * k / (4 * n)) for k in range(4 * n + 1)]
A((lambda q: (q[0] * [1.12, .95, 1] + [0, .03, 0], q[1]))(lathe([(0, 1.52)] + bellows(.42, 1.52, 1.93, 5) + [(0, 1.93)], 40, 0, 1)), 'rubber', waist)
for s in (1, -1):
    for y, x in ((-.33, .33), (.36, .30)):
        a, b = V(s * x, y, 1.58), V(s * (x + .10), y * 1.18, 1.96); L = np.linalg.norm(b - a); m = frame(a, b); A(lathe([(0, 0), (.040, 0), (.040, L * .52), (.030, L * .55), (0, L * .55)], 16, .006), 'iron', 'hips', at=m); A(lathe([(.021, L * .3), (.021, L), (0, L)], 14, .004), 'steel', 'chest', at=m)

# ---- arms ----------------------------------------------------------------------------------------------------------------------------
PIN = move(SH[0] + .03, 0, SH[2] + .02) @ turn('Y', 12) @ move(0, 0, .40)
def shoulder(big):
    A(ball(.27, 28, 14), 'iron', 'uarm_l', at=move(*SH)); A(lathe([(.17, -.24), (.21, -.20), (.21, .02), (.17, .05)], 28, .015), 'steel', 'chest', at=move(*SH) @ turn('Y', -90) @ move(0, 0, .05) if False else move(.80, .02, 2.54) @ turn('Y', 90))
    # three lames, each lying over the next, turning with the arm
    for k, (r, lo, hi, mat) in enumerate(((.41, 42, 80, 'green'), (.44, 20, 56, 'green'), (.475, -6, 32, 'bone'))):
        r += big; T, U = np.meshgrid(np.radians(np.linspace(lo, hi, 10)), np.radians(np.linspace(-112, 112, 30)), indexing='ij'); drop = .035 * np.abs(U / 1.95) ** 2.5
        P = np.stack([r * 1.02 * np.cos(T) * np.cos(U), r * 1.08 * np.cos(T) * np.sin(U), r * 1.0 * np.sin(T) - drop], -1) @ turn('Y', 12)[:3, :3].T + SH + V(.03, 0, .02 - k * .03)
        B.plate(P, mat, 'uarm_l', flush=k < 2, thick=.035, bevel=.010, trim=.014 if k == 2 else None, bolts='b', step=.12, inset=.045)
    A(lathe([(.13, -.05), (.13, .02), (.095, .045), (0, .045)], 24, .010), 'steel', 'uarm_l', at=PIN)
    for a in range(0, 360, 60): q = math.radians(a); B.bolt((.070 * math.cos(q), .070 * math.sin(q), .045), (0, 0, 1), 'uarm_l', r=.013, at=PIN, hexed=True)
def upper():
    A(lathe([(0, .12)] + bellows(.20, .12, UP - .04, 6, .035) + [(0, UP - .04)], 28, 0, 1), 'rubber', 'uarm_l', at=UL)
    T, U = np.meshgrid(np.linspace(.24, .56, 6), np.radians(np.linspace(-150, 60, 24)), indexing='ij'); B.plate(put(UL, np.stack([.245 * np.cos(U), .245 * np.sin(U), T], -1).reshape(-1, 3)).reshape(6, 24, 3), 'green', 'uarm_l', thick=.03, bevel=.008, bolts='tb', step=.12, inset=.035)
    m = frame(EL, EL + V(1, 0, 0)); A(lathe([(0, -.24), (.12, -.24), (.165, -.20), (.165, -.10), (.150, -.09), (.150, .09), (.165, .10), (.165, .20), (.12, .24), (0, .24)], 32, .012), 'iron', 'farm_l', at=m)
    for s in (1, -1):
        A(lathe([(.085, 0), (.085, .025), (.055, .040), (0, .040)], 24, .008), 'steel', 'farm_l', at=m @ (move(0, 0, .235) if s > 0 else move(0, 0, -.235) @ turn('X', 180)))
        for a in range(0, 360, 60): q = math.radians(a); B.bolt((.125 * math.cos(q), .125 * math.sin(q), s * .222), (math.cos(q) * .5, math.sin(q) * .5, s), 'farm_l', r=.013, at=m)
n0 = len(B.parts); shoulder(0.); upper(); B.mirrored(n0, swap)
# right: the ram
A(lathe([(0, .02), (.15, .02), (.21, .08), (.235, .12), (.235, .20), (.215, .22), (.215, .50), (.245, .52), (.245, .62), (.19, .64), (0, .64)], 40, .014), 'green', 'farm_r', at=FR)
for z in (.16, .57): 
    A(lathe([(.236, z - .035), (.262, z - .035), (.262, z + .035), (.236, z + .035)], 40, .009), 'iron', 'farm_r', at=FR)
    for a in range(0, 360, 30): q = math.radians(a + 15); B.bolt((.262 * math.cos(q), .262 * math.sin(q), z), (math.cos(q), math.sin(q), 0), 'farm_r', r=.013, at=FR)
for k in range(6): a = math.radians(k * 60); m = FR @ move(.275 * math.cos(a), .275 * math.sin(a), 0); A(lathe([(0, .12), (.034, .12), (.034, .44), (.026, .46), (0, .46)], 14, .006), 'copper', 'farm_r', at=m); A(lathe([(.017, .30), (.017, LEN + .16)], 12, 0, 1), 'steel', 'hand_r', at=m)
A(lathe([(.105, .35), (.105, LEN + .10)], 28, 0, 1), 'steel', 'hand_r', at=FR)
A(lathe([(0, .04), (.20, .04), (.315, .10), (.315, .17), (.285, .19), (.285, .40), (.315, .42), (.315, .50), (.27, .55), (0, .55)], 40, .016), 'iron', 'hand_r', at=FR @ move(0, 0, LEN - .02))
A(lathe([(.20, .215), (.299, .215), (.299, .375), (.20, .375)], 40, .004), 'red', 'hand_r', at=FR @ move(0, 0, LEN - .02))
for x, y in [(0, 0)] + [(.17 * math.cos(math.radians(k * 60)), .17 * math.sin(math.radians(k * 60))) for k in range(6)]: A(lathe([(.075, .52), (.070, .56), (.028, .635), (0, .64)], 6, .010), 'steel', 'hand_r', at=FR @ move(x, y, LEN - .02))
A(tube([put(FR, V(-.10, .22, .16)), put(FR, V(-.16, .36, -.02)), m_(EL) + V(-.10, .36, .22), m_(SH) + V(.05, .42, -.10), (-.80, .48, 2.40)], .040, 10, None, 26, .22), 'rubber', lambda v: (lambda t: {'farm_r': np.clip(1 - t * 2, 0, 1), 'uarm_r': np.clip(1 - np.abs(t - .5) * 2, 0, 1), 'chest': np.clip(t * 2 - 1, 0, 1)})(np.clip((v[:, 2] - 1.88) / .50, 0, 1)))
# left: the grapple
A(lathe([(0, .02), (.13, .02), (.17, .08), (.17, .52), (.14, LEN), (0, LEN)], 32, .014), 'iron', 'farm_l', at=FL)
for a0, a1, mat in ((-165, -15, 'green'), (-5, 175, 'bone')):
    T, U = np.meshgrid(np.linspace(.10, .54, 7), np.radians(np.linspace(a0, a1, 20)), indexing='ij'); r = .225 + .035 * np.sin(np.linspace(0, math.pi, 7))[:, None] - .03 * T; B.plate(put(FL, np.stack([r * np.cos(U), r * np.sin(U), T], -1).reshape(-1, 3)).reshape(7, 20, 3), mat, 'farm_l', flush=True, thick=.035, bevel=.010, bolts='tb', step=.11, inset=.04)
A(lathe([(0, -.02), (.15, -.02), (.19, .03), (.19, .09), (.16, .11), (.16, .15), (.215, .17), (.215, .23), (.13, .25), (.06, .22), (0, .22)], 36, .010), 'steel', 'hand_l', at=FL @ move(0, 0, LEN))
for i in range(3):
    c = f'claw_{i + 1}'; m = FL @ move(0, 0, LEN + .16) @ turn('Z', 90 + i * 120)          # +X of this frame points outwards
    A(lathe([(0, -.075), (.055, -.075), (.055, .075), (0, .075)], 20, .010), 'steel', c, at=m @ move(.19, 0, 0) @ turn('X', 90))
    path = curve([(.19, 0, 0), (.31, 0, .13), (.33, 0, .30), (.25, 0, .46), (.12, 0, .56)], 14); w = np.interp(np.linspace(0, 1, 14), [0, .3, .7, 1], [.062, .070, .050, .010]); h = np.interp(np.linspace(0, 1, 14), [0, .3, .7, 1], [.055, .062, .042, .008]); t = np.gradient(path, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; o = np.cross((0, 1, 0), t)
    sect = rounded([(-1, -.55), (1, -.55), (.62, 1), (-.62, 1)], .35, 2, True); v = np.vstack([p + np.outer(sect[:, 0] * w[k], (0, 1, 0)) + np.outer(sect[:, 1] * h[k], o[k]) for k, p in enumerate(path)]); n = len(sect); f = [(a * n + k, a * n + (k + 1) % n, (a + 1) * n + (k + 1) % n, (a + 1) * n + k) for a in range(13) for k in range(n)] + [tuple(range(n))[::-1], tuple(range(13 * n, 14 * n))]; A((v, f), 'iron', c, at=m)
    e = np.vstack([p + np.outer(sect[:, 0] * w[k + 8] * 1.12, (0, 1, 0)) + np.outer(sect[:, 1] * h[k + 8] * 1.12, o[k + 8]) for k, p in enumerate(path[8:])]); f = [(a * n + k, a * n + (k + 1) % n, (a + 1) * n + (k + 1) % n, (a + 1) * n + k) for a in range(5) for k in range(n)] + [tuple(range(n))[::-1], tuple(range(5 * n, 6 * n))]; A((e, f), 'steel', c, at=m)      # a bright tip
    A(lathe([(.020, 0), (.020, .17), (0, .17)], 10, .003), 'steel', c, at=m @ frame(V(.10, 0, .02), V(.29, 0, .17)))
for s in (1, -1): A(tube([put(FL, V(s * .10, .17, .50)), put(FL, V(s * .15, .25, .62)), put(FL, V(s * .11, .20, LEN + .06))], .022, 10, None, 14, .2), 'rubber', lambda v: (lambda t: {'farm_l': 1 - t, 'hand_l': t})(np.clip((put(np.linalg.inv(FL), v)[:, 2] - .52) / .14, 0, 1)))

if not HALF:
    # ---- hips -------------------------------------------------------------------------------------------------------------------------
    pelvis = Loft([(1.20, .20, .22, .03, 2.4), (1.32, .40, .34, .03, 2.6), (1.46, .50, .42, .03, 2.8), (1.60, .47, .40, .03, 2.6)]); v, f = grid(pelvis.skin(1.20, 1.60, 9, 40), True); f += [tuple(range(40))[::-1], tuple(range(len(v) - 40, len(v)))]; A((v, f), 'iron', 'hips', 'lower')
    B.plate(np.concatenate([pelvis(np.full((1, 57), z), np.linspace(-180, 180, 57)[None], .045) for z in (1.50, 1.545, 1.59)]), 'bone', 'hips', 'lower', .045, .012)
    for d in np.arange(0, 360, 15): p = pelvis(1.545, d, .045); B.bolt(p, p - pelvis(1.545, d, 0), 'hips', 'lower', .017)
    def flap(w0, w1, z0, z1, y0, y1, n=12): T, U = np.meshgrid(np.linspace(0, 1, 9), np.linspace(-1, 1, n), indexing='ij'); return np.stack([U * (w0 + (w1 - w0) * T), y0 + (y1 - y0) * T + np.sign(-y0) * .05 * U ** 2 - np.sign(-y0) * .03 * np.sin(T * math.pi), z0 + (z1 - z0) * T + .07 * U ** 2 * (1 - T)], -1)
    B.plate(flap(.13, .21, .98, 1.51, -.48, -.46), 'green', 'hips', 'lower', .035, .010, trim=.013, bolts='t', step=.10); B.plate(flap(.17, .25, 1.00, 1.51, .56, .50), 'green', 'hips', 'lower', .035, .010, trim=.013, bolts='t', step=.10)
    A(lathe([(.085, 0), (.085, .02), (.060, .035), (0, .035)], 28, .007), 'copper', 'hips', 'lower', at=move(0, -.475, 1.36) @ turn('X', 90))
    # ---- legs -------------------------------------------------------------------------------------------------------------------------
    n0 = len(B.parts); TL = frame(HI, KN); SL = frame(KN, AN); tl, sl = np.linalg.norm(KN - HI), np.linalg.norm(AN - KN)
    A(ball(.21, 24, 12), 'iron', 'thigh_l', 'lower', at=move(*HI)); A(lathe([(0, .08)] + bellows(.205, .08, tl - .02, 5, .035) + [(0, tl - .02)], 28, 0, 1), 'rubber', 'thigh_l', 'lower', at=TL)
    def tubeplate(m, prof, a0, a1, mat, bone, cols=26, **k): U = np.radians(np.linspace(a0, a1, cols)); q = curve([(r, z, d) for r, z, d in prof], 9); P = np.stack([np.stack([r * np.cos(U), d + r * np.sin(U), np.full(cols, z)], -1) for r, z, d in q]); B.plate(put(m, P.reshape(-1, 3)).reshape(P.shape), mat, bone, 'lower', **k)
    tubeplate(TL, [(.235, .06, 0), (.275, .20, -.01), (.255, .42, 0)], -205, 42, 'green', 'thigh_l', flush=True, thick=.04, bevel=.011, bolts='tb', step=.12, inset=.045); tubeplate(TL, [(.292, .10, -.01), (.300, .20, -.01), (.290, .31, -.01)], -60, 38, 'bone', 'thigh_l', 14, flush=True, thick=.035, bevel=.010, bolts='lr', step=.09, inset=.04)
    m = frame(KN, KN + V(1, 0, 0)); A(lathe([(0, -.23), (.12, -.23), (.170, -.18), (.170, -.09), (.150, -.08), (.150, .08), (.170, .09), (.170, .18), (.12, .23), (0, .23)], 32, .012), 'iron', 'shin_l', 'lower', at=m)
    for s in (1, -1): A(lathe([(.08, 0), (.08, .025), (.050, .040), (0, .040)], 24, .008), 'steel', 'shin_l', 'lower', at=m @ (move(0, 0, .225) if s > 0 else move(0, 0, -.225) @ turn('X', 180)))
    T, U = np.meshgrid(np.linspace(-1, 1, 11), np.linspace(-1, 1, 14), indexing='ij'); B.plate(np.stack([KN[0] + U * .165 * (1 - .22 * T ** 2), KN[1] - .235 - .045 * (1 - U ** 2) * (1 - .5 * T ** 2) + .07 * U ** 2 + .035 * T ** 2, KN[2] + .02 + T * .185 - .02 * U ** 2 * T], -1), 'bone', 'shin_l', 'lower', .04, .012, bolts='tb', step=.09, inset=.04)
    A(lathe([(0, .08), (.15, .08), (.19, .16), (.21, sl - .06), (.15, sl), (0, sl)], 32, .015), 'iron', 'shin_l', 'lower', at=SL)
    tubeplate(SL, [(.225, .15, .0), (.275, .30, .015), (.320, .44, .01), (.350, .545, -.01)], -215, 35, 'green', 'shin_l', 34, thick=.04, bevel=.011, trim=.016, bolts='tb', step=.12, inset=.05)
    tubeplate(SL, [(.235, .20, .02), (.262, .32, .03), (.285, .44, .03)], 62, 118, 'bone', 'shin_l', 10, thick=.035, bevel=.010, bolts='tb', step=.09, inset=.04)
    for x in (-.16, .16): m = SL @ move(x, .27, 0); A(lathe([(0, .10), (.045, .10), (.045, .36), (.034, .38), (0, .38)], 16, .007), 'copper', 'shin_l', 'lower', at=m); A(lathe([(.022, .30), (.022, .56), (0, .56)], 12, .003), 'steel', 'shin_l', 'lower', at=m)
    # ---- feet -------------------------------------------------------------------------------------------------------------------------
    A(ball(.17, 24, 12), 'iron', 'foot_l', 'lower', at=move(*AN)); fx = AN[0] + .02
    A(box(.50, .86, .075, .016), 'rubber', 'foot_l', 'lower', at=move(fx, -.10, .0375))
    for y in np.linspace(-.46, .26, 8): 
        for s in (1, -1): A(box(.05, .055, .07, .010), 'rubber', 'foot_l', 'lower', at=move(fx + s * .245, y, .036))
    A(box(.47, .82, .07, .018), 'iron', 'foot_l', 'lower', at=move(fx, -.10, .10))
    sole = Loft([(.12, .215, .30, .03, 3.2), (.22, .205, .26, .04, 3.0), (.33, .165, .19, .05, 2.6), (.40, .12, .14, .05, 2.2)]); v, f = grid(sole.skin(.12, .40, 9, 32), True); f += [tuple(range(32))[::-1], tuple(range(len(v) - 32, len(v)))]; A((v + [fx, 0, 0], f), 'iron', 'foot_l', 'lower')
    for k in range(3):                                                                                                               # lames over the toes, each under the one behind
        T, U = np.meshgrid(np.linspace(0, 1, 7), np.linspace(-1, 1, 18), indexing='ij'); y = -.515 + k * .15 + T * .21; h = (.215 * np.sqrt(1 - (1 - T) ** 2) + .004) if k == 0 else .165 + .055 * k + .045 * T; c = np.abs(U) ** 3.2; P = np.stack([fx + U * (.225 + .006 * k), y + .03 * U ** 2, .12 + h * (1 - c)], -1); B.plate(P, 'bone' if k == 0 else 'green', 'foot_l', 'lower', .03, .009, flush=True, bolts='t' if k else None, step=.11, inset=.04)
    P = np.stack([np.stack([fx + .235 * np.sin(np.linspace(-1.5, 1.5, 18)), .10 + .25 * np.cos(np.linspace(-1.5, 1.5, 18)) * (1 - .1 * z), np.full(18, .13 + .17 * z)], -1) for z in np.linspace(0, 1, 6)]); B.plate(P, 'green', 'foot_l', 'lower', .03, .009, bolts='t', step=.11, inset=.04)
    B.mirrored(n0, swap)
else:
    # torn off at the waist: rags of the bellows, bent pipes and hanging hoses
    for k in range(11):
        a = k * 2 * math.pi / 11 + rng.uniform(-.1, .1); T, U = np.meshgrid(np.linspace(0, 1, 7), np.linspace(-1, 1, 6), indexing='ij'); L = rng.uniform(.10, .26); w = .10 * (1 - .8 * T ** 1.5); t = a + U * w / .42; r = .43 + .10 * T + .03 * np.sin(T * 9 + k); B.plate(np.stack([r * 1.1 * np.sin(t), .03 - r * .95 * np.cos(t), 1.55 - T * L + .02 * U ** 2], -1), 'rubber', waist, thick=.014, bevel=.003)
    for k in range(7):
        a = rng.uniform(0, 2 * math.pi); r = rng.uniform(.08, .28); x, y = r * math.sin(a), .03 - r * math.cos(a); e = rng.uniform(-.12, .12, 2); L = rng.uniform(.16, .34); q = k % 3; A(tube([(x, y, 1.58), (x + e[0] * .3, y + e[1] * .3, 1.52 - L * .4), (x + e[0], y + e[1], 1.52 - L)], (.030, .045, .022)[q], 12, None, (0, 0, 16)[q], .2), ('copper', 'iron', 'rubber')[q], 'spine')
    A(lathe([(0, 1.53), (.30, 1.53), (.33, 1.56), (0, 1.60)], 24, .01), 'iron', 'spine')

# ---- surfaces, bones ---------------------------------------------------------------------------------------------------------------
for q in B.parts:                                                                                                                      # the arms have pictures of their own
    if q['atlas'] == 'upper' and isinstance(q['bone'], str) and q['bone'][:4] in ('uarm', 'farm', 'hand', 'claw'): q['atlas'] = 'arms'
def weights(q): return {q['bone']: np.ones(len(q['v']))} if isinstance(q['bone'], str) else {b: np.broadcast_to(x, len(q['v'])) for b, x in q['bone'](q['v']).items()}
if HALF:
    # What is left sits on its rags, elbows out, both fists on the ground. That is its shape at rest, so it is turned here and not by a motion.
    low = min(q['v'][:, 2].min() for q in B.parts if set(weights(q)) <= {'spine', 'chest', 'hips', 'head'})
    for q in B.parts: q['w'] = weights(q)
    def turned(side, up, fore):
        """Where shoulder, elbow and hand go, and how they are turned, for an upper arm and a forearm turned so far."""
        g = -1 if side == 'l' else 1; a, e, h = (np.array(JOINTS[f'{b}_{side}'][1], float) for b in ('uarm', 'farm', 'hand')); R1 = (turn('Y', g * 30) @ turn('X', up))[:3, :3]; R2 = (turn('Z', g * 14) @ turn('X', fore))[:3, :3]; e2 = a + R1 @ (e - a); h2 = e2 + R2 @ (h - e); return {f'uarm_{side}': (R1, a, a), f'farm_{side}': (R2, e, e2), f'hand_{side}': (R2, h, h2)} | ({f'claw_{i}': (R2, np.array(JOINTS[f'claw_{i}'][1], float), h2 + R2 @ (JOINTS[f'claw_{i}'][1] - h)) for i in (1, 2, 3)} if side == 'l' else {})
    def posed(q, G): return sum(np.asarray(x)[:, None] * ((q['v'] - G[b][1]) @ G[b][0].T + G[b][2] if b in G else q['v']) for b, x in q['w'].items())
    G = {}
    for side in 'lr':
        mine = [q for q in B.parts if any(b in q['w'] for b in (f'farm_{side}', f'hand_{side}', 'claw_1' if side == 'l' else '-'))]; lo, hi = -95., 10.       # the further the forearm is lifted, the higher the fist
        for _ in range(24):
            mid = (lo + hi) / 2; g = turned(side, 6, mid)
            if min(posed(q, g)[:, 2].min() for q in mine) > low: lo = mid
            else: hi = mid
        G |= turned(side, 6, lo)
    for q in B.parts: q['v'] = posed(q, G) - [0, 0, low]; q['bone'] = (lambda w: lambda v: w)(q['w'])
    RAM = G['farm_r'][0] @ FR[:3, 2]; JOINTS = {b: (p, (G[b][2] if b in G else at) - V(0, 0, low)) for b, (p, at) in JOINTS.items()}
else: RAM = FR[:3, 2]
if 'count' in ARG:
    import collections; c = collections.Counter(); n = collections.Counter()
    for q in B.parts: k = (q['atlas'], q['mat'], len(q['v'])); c[k] += sum(len(g) - 2 for g in q['f']); n[k] += 1
    [print(k, n[k], x) for k, x in c.most_common(30)]; print('all', B.triangles()); sys.exit()
bpy.ops.wm.read_factory_settings(use_empty=True)
LOOKS['red'] = dict(kind='paint', tone='8a2a1c', alt='6e2217', under='5b3a28'); LOOKS['soot'] = dict(kind='soft', tone='0b0908', alt='060505', rough=.95); LOOKS['coal'] = dict(kind='soft', tone='15110e', alt='241a14', rough=.95)
mats = {k: surface(k, q, 0. if HALF else .55, (2.95, 3.5) if k == 'iron' and not HALF else None) for k, q in LOOKS.items()}; mats['ember'] = glow('stoker_ember', 'ff5a14', 5., '5a1a08'); mats['lens'] = glow('stoker_lens', 'c2410a', .9, '2a0d04'); mats['core'] = glow('stoker_core', 'ffb347', 7., '6a3a10')
for q in B.parts:
    if q['mat'] in ('ember', 'lens', 'core'): q['atlas'] = 'glow'
    if q['atlas'] == 'fine': q['dense'] = 1.
arm = rig(NAME, JOINTS); made = build(B, mats, arm); print(NAME, 'triangles', {k: sum(len(p.vertices) - 2 for p in o.data.polygons) for k, o in made.items()}, B.triangles())
P = np.vstack([q['v'] for q in B.parts]); print('from', P.min(0).round(2), 'to', P.max(0).round(2))
if 'look' in ARG:
    daylight(); z = 1.7 if not HALF else 1.0
    for n, d in (('front', 0), ('left', 90), ('back', 180), ('three', -38)): shoot(f'{NAME}-{n}', (0, 0, z), d, 7.2, 2.3, samples=16)
    shoot(f'{NAME}-face', (0, -.6, P[:, 2].max() - .68), -22, 1.75, P[:, 2].max() - .6, samples=24)

# ---- motions ------------------------------------------------------------------------------------------------------------------------
M = Mover(arm, JOINTS); S, C = (lambda t, k=1, o=0.: math.sin(2 * math.pi * (k * t + o))), (lambda t, k=1, o=0.: math.cos(2 * math.pi * (k * t + o)))
FLAT = {'l': ((0, 0, 0), (0, 0, 0)), 'r': ((0, 0, 0), (0, 0, 0))}
def claws(a): return {'claw_1': (a, 0, 0), 'claw_2': (-a * .5, a * .87, 0), 'claw_3': (-a * .5, -a * .87, 0)}
def stand(t):
    """Two slow breaths of the bellows; the weight goes from one leg to the other and the arms hang after it."""
    b, w = S(t, 2), S(t); return {'hips': (1.0 * b * .3, 1.2 * w, 1.5 * S(t, 1, -.08)), 'spine': (-1.2 * b, -1.4 * w, 0), 'chest': (-1.6 * S(t, 2, -.06), -.6 * w, -1.0 * w), 'head': (2.2 * S(t, 2, -.15), 0, 7 * S(t, 1, .12) + 2 * S(t, 3)), 'uarm_l': (2.0 * S(t, 2, -.12), -1.2 * S(t, 2, -.1), 0), 'uarm_r': (1.6 * S(t, 2, -.16), 1.2 * S(t, 2, -.1), 0), 'farm_l': (-3 - 2.5 * S(t, 2, -.22), 0, 0), 'farm_r': (-2 - 2.0 * S(t, 2, -.25), 0, 0), 'hand_l': (0, 0, 5 * S(t, 1, -.2))} | claws(5 * S(t, 2, -.3)), {'hips': (.035 * w, 0, -.030 - .014 * b)}, FLAT
def step(t):
    """One foot's way through a stride of a metre: on the ground for the longer part."""
    p, a = tread(t); d = math.radians(a[0]); return ((p[0], p[1], p[2] + max(.57 * math.sin(d), -.29 * math.sin(d), 0) - .3 * (1 - math.cos(d))), a)
def tread(t):
    t %= 1; on = .62; L = .50
    if t < on: return ((0, -L + 2 * L * t / on, 0), (key(t / on, (0, -9), (.14, 0), (.72, 0), (1, 16)), 0, 0))
    u = (t - on) / (1 - on); e = u * u * (3 - 2 * u); return ((0, L - 2 * L * e, .24 * math.sin(math.pi * u) ** 1.2), (key(u, (0, 16), (.45, 12), (1, -9)), 0, 0))
def walk(t):
    l, r = step(t), step(t + .5); jolt = lambda o: math.exp(-(((t * 2 + o) % 1) / .16)) ; j = jolt(0.) ; s = S(t, 1, .06)
    return {'hips': (2, 4.0 * s, 7 * C(t)), 'spine': (4 + 1.5 * j, -3.0 * s, -5 * C(t)), 'chest': (3 + 2.5 * j, -2.4 * s, -8 * C(t, 1, -.04)), 'head': (-7 - 3.5 * j, 1.5 * s, 6 * C(t, 1, -.02)), 'uarm_l': (17 * C(t, 1, -.05), -3 - 2 * j, 0), 'uarm_r': (-14 * C(t, 1, -.08), 3 + 2 * j, 0), 'farm_l': (-9 + 8 * C(t, 1, -.14), 0, 0), 'farm_r': (-7 - 7 * C(t, 1, -.17), 0, 0), 'hand_l': (4 * C(t, 1, -.2), 0, 0)} | claws(3 + 4 * j), {'hips': (.075 * s, 0, -.085 - .030 * C(t, 2, -.12))}, {'l': l, 'r': r}
def attack(t):
    """The ram is drawn back over a loaded leg, thrown with the whole body behind it, and the blow runs back through him."""
    k = lambda *r: key(t, *r); ram = k((0, 0), (.30, .10), (.40, .12), (.50, -.20), (.62, -.16), (1, 0))
    f = {'l': ((0, k((0, 0), (.30, 0), (.46, -.34), (.78, -.34), (.94, 0), (1, 0)), k((0, 0), (.30, 0), (.38, .13), (.46, 0), (.78, 0), (.86, .10), (.94, 0), (1, 0))), (0, 0, 0)), 'r': FLAT['r']}
    return {'hips': k((0, (0, 0, 0)), (.32, (-3, 0, -16)), (.50, (8, 0, 20)), (.66, (6, 0, 16)), (1, (0, 0, 0))), 'spine': k((0, (0, 0, 0)), (.33, (-5, 0, -14)), (.50, (10, 0, 16)), (.66, (8, 0, 13)), (1, (0, 0, 0))), 'chest': k((0, (0, 0, 0)), (.34, (-6, 0, -16)), (.51, (10, 0, 20)), (.57, (6, 0, 17)), (.68, (9, 0, 15)), (1, (0, 0, 0))), 'head': k((0, (0, 0, 0)), (.34, (4, 0, 34)), (.50, (-14, 0, -30)), (.68, (-10, 0, -24)), (1, (0, 0, 0))),
            'uarm_r': k((0, (0, 0, 0)), (.33, (44, 10, 0)), (.50, (-66, 0, 8)), (.58, (-60, 0, 8)), (.68, (-62, 0, 6)), (1, (0, 0, 0))), 'farm_r': k((0, (0, 0, 0)), (.33, (-72, 0, 0)), (.42, (-60, 0, 0)), (.51, (2, 0, 0)), (.60, (-8, 0, 0)), (1, (0, 0, 0))), 'uarm_l': k((0, (0, 0, 0)), (.33, (-26, -8, 0)), (.52, (34, -14, 0)), (.70, (28, -10, 0)), (1, (0, 0, 0))), 'farm_l': k((0, (0, 0, 0)), (.35, (-34, 0, 0)), (.55, (-46, 0, 0)), (1, (0, 0, 0)))} | claws(k((0, 0), (.3, -10), (.5, 16), (1, 0))), {'hips': k((0, (0, 0, -.03)), (.32, (-.05, .10, -.12)), (.50, (.04, -.26, -.13)), (.68, (.03, -.22, -.11)), (1, (0, 0, -.03))), 'hand_r': tuple(Vector(RAM) * -ram)}, f
def hit(t):
    k = lambda *r: key(t, *r); return {'hips': k((0, (0, 0, 0)), (.22, (-4, 0, 7)), (.55, (2, 0, -2)), (1, (0, 0, 0))), 'spine': k((0, (0, 0, 0)), (.24, (-8, 3, 8)), (.58, (3, -1, -2)), (1, (0, 0, 0))), 'chest': k((0, (0, 0, 0)), (.26, (-10, 4, 12)), (.62, (4, -1, -3)), (1, (0, 0, 0))), 'head': k((0, (0, 0, 0)), (.18, (10, 0, -8)), (.36, (-14, 6, 14)), (.70, (5, 0, -3)), (1, (0, 0, 0))), 'uarm_l': k((0, (0, 0, 0)), (.30, (-24, -16, 0)), (.66, (6, -2, 0)), (1, (0, 0, 0))), 'uarm_r': k((0, (0, 0, 0)), (.34, (-18, 14, 0)), (.70, (5, 2, 0)), (1, (0, 0, 0))), 'farm_l': k((0, (0, 0, 0)), (.36, (-30, 0, 0)), (1, (0, 0, 0))), 'farm_r': k((0, (0, 0, 0)), (.40, (-20, 0, 0)), (1, (0, 0, 0)))} | claws(k((0, 0), (.3, 14), (1, 0))), {'hips': k((0, (0, 0, -.03)), (.24, (0, .11, -.09)), (.6, (0, -.02, -.04)), (1, (0, 0, -.03)))}, FLAT
def death(t):
    """Pressure goes: he sinks onto his knees, stays there for a breath, and falls on his face with his arms beside him."""
    k = lambda *r: key(t, *r); O = (0, 0, 0)
    q = {'hips': k((0, O), (.14, (-6, 0, 4)), (.42, (4, 2, 2)), (.58, (10, 2, 2)), (.84, (80, 4, 0)), (.90, (75, 4, 0)), (.96, (79, 4, 0)), (1, (79, 4, 0))), 'spine': k((0, O), (.14, (-6, 0, 3)), (.42, (10, 0, 0)), (.58, (10, 0, 0)), (.84, (3, 0, 0)), (1, (3, 0, 0))), 'chest': k((0, O), (.14, (-8, 0, 4)), (.44, (12, 0, 0)), (.58, (8, 0, 0)), (.84, (0, 0, 0)), (1, (2, 0, 0))), 'head': k((0, O), (.14, (-12, 0, 8)), (.46, (20, 0, 0)), (.60, (8, 0, 0)), (.84, (-24, 0, 14)), (1, (-18, 0, 20))),
         'uarm_l': k((0, O), (.16, (-22, -20, 0)), (.46, (16, -14, 0)), (.62, (14, -18, 0)), (.86, (AL, -26, 0)), (1, (AL, -26, 0))), 'uarm_r': k((0, O), (.16, (-16, 18, 0)), (.46, (18, 16, 0)), (.62, (16, 18, 0)), (.86, (AR, 22, 0)), (1, (AR, 22, 0))), 'farm_l': k((0, O), (.2, (-24, 0, 0)), (.45, (-74, 0, 0)), (.62, (-66, 0, 0)), (.86, (6, 0, 0)), (1, (8, 0, 0))), 'farm_r': k((0, O), (.2, (-20, 0, 0)), (.45, (-80, 0, 0)), (.62, (-72, 0, 0)), (.86, (6, 0, 0)), (1, (8, 0, 0)))}
    for s, d in (('l', 0), ('r', .02)): q[f'thigh_{s}'] = k((0, (-3, 0, 0)), (.14, (2, 0, 0)), (.42 + d, (-4, 0, 0)), (.58, (-8, 0, 0)), (.86, (-6, 0, 0)), (1, (-4, 0, 0))); q[f'shin_{s}'] = k((0, (5, 0, 0)), (.14, (8, 0, 0)), (.42 + d, (82, 0, 0)), (.58, (80, 0, 0)), (.86, (16, 0, 0)), (1, (10, 0, 0))); q[f'foot_{s}'] = k((0, (-2, 0, 0)), (.14, (-4, 0, 0)), (.42 + d, (-14, 0, 0)), (.58, (-10, 0, 0)), (.86, (24, 0, 0)), (1, (30, 0, 0)))
    return q | claws(k((0, 0), (.2, 16), (.6, 4), (1, 12))), {'hips': k((0, (0, 0, 0)), (.14, (0, .06, 0)), (.42, (0, -.10, 0)), (.58, (0, -.12, 0)), (.86, (0, -.55, 0)), (1, (0, -.55, 0)))}, None
CLIPS = {'idle': (120, stand), 'walk': (40, walk), 'attack': (33, attack), 'hit': (20, hit), 'death': (52, death)}
if HALF:
    # the half that is left: it props itself on its arms, drags itself, strikes and gives out
    PROP = {'spine': (3, 0, 0), 'chest': (3, 0, 0), 'head': (-5, 0, 0)}
    def over(base, more, share=1.): return {b: tuple(share * x + y for x, y in zip(base.get(b, (0, 0, 0)), more.get(b, (0, 0, 0)))) for b in {**base, **more}}
    arms = lambda p: {b: q for b, q in p.items() if b[:4] not in ('thig', 'shin', 'foot')}
    def h_idle(t): q, _, _ = stand(t); q = arms(q); return over(PROP, over(q, {'chest': (1.5 * S(t, 5) * max(0, S(t, 1, .3)) ** 3, 0, 0)})), {}, None
    def h_walk(t): c = C(t); return over(PROP, {'hips': (3 + 3 * c, 4 * S(t), 6 * S(t)), 'chest': (6 + 5 * c, 0, 8 * S(t)), 'head': (-6 - 5 * c, 0, -8 * S(t)), 'uarm_l': (-10 - 18 * S(t), 5 * max(c, 0), 0), 'uarm_r': (-10 + 18 * S(t), -5 * max(-c, 0), 0), 'farm_l': (-6 - 10 * max(c, 0), 0, 0), 'farm_r': (-6 - 10 * max(-c, 0), 0, 0)}), {'hips': (0, .05 * c, .02 + .02 * S(t, 2))}, None
    def h_attack(t):
        q = arms(attack(t)[0]); k = lambda *r: key(t, *r); O = (0, 0, 0); q |= {'uarm_r': k((0, O), (.33, (34, 8, 0)), (.50, (-52, 0, 6)), (.68, (-48, 0, 5)), (1, O)), 'farm_r': k((0, O), (.33, (-40, 0, 0)), (.51, (14, 0, 0)), (.62, (8, 0, 0)), (1, O)), 'uarm_l': k((0, O), (.33, (-14, 0, 0)), (.52, (10, 0, 0)), (1, O)), 'farm_l': (0, 0, 0)}; q['hips'] = tuple(.5 * a for a in q['hips']); return over(PROP, q), {'hand_r': attack(t)[1]['hand_r'], 'hips': (0, 0, key(t, (0, 0), (.5, .05), (1, 0)))}, None
    def h_hit(t): return over(PROP, arms(hit(t)[0])), {}, None
    def h_death(t):
        k = lambda *r: key(t, *r); return over(PROP, {'hips': k((0, (0, 0, 0)), (.2, (-10, 0, 6)), (.62, (48, 6, 4)), (.70, (44, 6, 4)), (.80, (48, 6, 4)), (1, (48, 6, 4))), 'spine': k((0, (0, 0, 0)), (.2, (-6, 0, 4)), (.62, (4, 0, 0)), (1, (6, 0, 0))), 'chest': k((0, (0, 0, 0)), (.2, (-10, 0, 6)), (.64, (2, 0, 0)), (1, (4, 0, 0))), 'head': k((0, (0, 0, 0)), (.2, (-14, 0, -8)), (.62, (-10, 0, 12)), (1, (2, 0, 20))), 'uarm_l': k((0, (0, 0, 0)), (.2, (-20, -10, 0)), (.62, (AL, -12, 0)), (1, (AL, -12, 0))), 'uarm_r': k((0, (0, 0, 0)), (.2, (-14, 10, 0)), (.62, (AR, 10, 0)), (1, (AR, 10, 0))), 'farm_l': k((0, (0, 0, 0)), (.3, (-26, 0, 0)), (.7, (0, 0, 0)), (1, (4, 0, 0)))}, k((0, 1), (.5, .4), (1, .2))), {'hips': k((0, (0, 0, 0)), (.62, (0, .05, .12)), (1, (0, .05, .10)))}, None
    CLIPS = {'idle': (120, h_idle), 'walk': (45, h_walk), 'attack': (33, h_attack), 'hit': (20, h_hit), 'death': (48, h_death)}
ARMS = {x: [f'uarm_{x}', f'farm_{x}', f'hand_{x}'] + (['claw_1', 'claw_2', 'claw_3'] if x == 'l' else []) for x in 'lr'}; OWNER = {}
for k, o in made.items():
    names = [g.name for g in o.vertex_groups]; OWNER[k] = np.array([names[max(v.groups, key=lambda g: g.weight).group] for v in o.data.vertices])
def lowest(only=None, without=()):
    """The lowest place of the body, or of some of its bones."""
    d = bpy.context.evaluated_depsgraph_get(); r = 9.
    for k, o in made.items():
        me = o.evaluated_get(d).data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); z = v[2::3]; m = np.isin(OWNER[k], only) if only else ~np.isin(OWNER[k], without)
        if m.any(): r = min(r, float(z[m].min()))
    return r
def land(pose):
    """The angles of the upper arms with which both fists lie on the ground at the end of a fall."""
    global AL, AR
    for x in 'lr':
        lo, hi = -70., 60.
        for _ in range(16):
            mid = (lo + hi) / 2
            if x == 'l': AL = mid
            else: AR = mid
            M.show(*pose(1)); ground = lowest(without=ARMS['l'] + ARMS['r'])
            if lowest(ARMS[x][1:]) < ground: lo = mid
            else: hi = mid
    M.clear(); print('arms lie at', round(AL), round(AR))
AL = AR = 0.
land(CLIPS['death'][1]); CLIPS['death'] = (CLIPS['death'][0], M.grounded(CLIPS['death'][1], lowest))
if HALF: CLIPS |= {k: (n, M.grounded(q, lowest, 2)) for k, (n, q) in CLIPS.items() if k != 'death'}
if 'move' in ARG:
    daylight()
    for name, (n, pose) in CLIPS.items():
        shots = {'idle': (.12,), 'walk': (0, .3, .58, .75), 'attack': (.33, .5, .68), 'hit': (.26,), 'death': (.42, .58, .72, 1)}[name]
        for t in shots: M.show(*pose(t)); print(name, t, 'lowest %.3f' % lowest(), flush=True); shoot(f'{NAME}-m-{name}{int(t * 100)}', (0, -.3, 1.4), -55, 9, 2.4, (360, 400), 50, 6)
if 'bake' in ARG:
    size = 1024 if 'small' in ARG else 2048; bake([made[k] for k in made if k != 'glow'], size, 6)
    M.moving = tuple(b for b in ('hips', 'hand_r') if b in JOINTS)
    for name, (n, pose) in CLIPS.items(): M.clip(name, n, pose)
    save(arm, list(made.values()), NAME)
    daylight(); z = 1.0 if HALF else 1.7
    for n, d in (('front', 0), ('left', 90), ('back', 180), ('three', -38)): shoot(f'{NAME}-{n}', (0, 0, z), d, 7.2, 2.3, samples=16)
    shoot(f'{NAME}-face', (0, -.6, P[:, 2].max() - .68), -22, 1.75, P[:, 2].max() - .6, samples=24)
