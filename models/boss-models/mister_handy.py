"""A house servant that hovers: an enamelled urn with brass belts on one jet, a single great eye with lids on a goose neck, and four arms on a rail - gripper, saw, torch and brush. Our own design. mister_handy.py x look|move|probe|bake"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flesh import *
ARG = sys.argv[sys.argv.index('--') + 1:]; NAME = 'mister_handy'; rng = np.random.default_rng(12); B = Body(NAME); m_ = lambda p: np.asarray(p, float) * [-1, 1, 1]
def A(shape, *a, **k): return B.add(outward(shape), *a, **k)
EYE = V(0, -.055, 1.405)
ARMS = {'grip': [V(.350, -.255, .985), V(.625, -.430, 1.085), V(.640, -.700, .865), V(.560, -.900, .760)], 'saw': [m_(p) for p in (V(.350, -.255, .985), V(.640, -.420, 1.075), V(.665, -.690, .850), V(.590, -.880, .730))],
        'torch': [V(.360, .250, .985), V(.690, .330, 1.060), V(.770, .150, .720), V(.745, -.030, .545)], 'brush': [m_(p) for p in (V(.360, .250, .985), V(.685, .345, 1.070), V(.775, .230, .720), V(.760, .110, .520))]}
JOINTS = {'hips': (None, V(0, 0, .92)), 'neck1': ('hips', V(0, .02, 1.235)), 'neck2': ('neck1', V(0, .050, 1.320)), 'eye': ('neck2', EYE), 'lid_t': ('eye', EYE), 'lid_b': ('eye', EYE), 'jet': ('hips', V(0, 0, .43))}
for k, (s, e, w, t) in ARMS.items(): JOINTS |= {f'{k}1': ('hips', s), f'{k}2': (f'{k}1', e), f'{k}3': (f'{k}2', w)}
def around(n, off=0.): return [(math.cos(a), math.sin(a), math.degrees(a)) for a in (np.arange(n) + off) * 2 * math.pi / n]
def bolts(n, r, z, bone, atlas='hull', size=.009, at=None, off=0., hexed=True): [B.bolt((r * c, r * s, z), (0, 0, 1), bone, atlas, size, at, hexed=hexed) for c, s, _ in around(n, off)]
SQ = rounded([(-1, -1), (1, -1), (1, 1), (-1, 1)], .36, 3, True)
def bar(rows, sect=SQ):
    """A bar along Z through rounded sections; rows: (z, half width, half height[, y])."""
    r = np.array([tuple(q) + (0,) * (4 - len(q)) for q in rows], float); n = len(sect); v = np.vstack([np.c_[sect[:, 0] * w, sect[:, 1] * h + y, np.full(n, z)] for z, w, h, y in r]); return v, [(a * n + j, a * n + (j + 1) % n, (a + 1) * n + (j + 1) % n, (a + 1) * n + j) for a in range(len(r) - 1) for j in range(n)] + [tuple(range(n))[::-1], tuple(range((len(r) - 1) * n, len(r) * n))]
def passing(points, bones):
    """Weights for a hose that runs past these joints: bones[i] holds what lies between points i and i + 1."""
    p = np.array(points, float); c = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    def g(v):
        v = np.asarray(v, float); best = np.full(len(v), 9.); at = np.zeros(len(v))
        for i in range(len(p) - 1): d = p[i + 1] - p[i]; t = np.clip((v - p[i]) @ d / (d @ d), 0, 1); far = np.linalg.norm(v - p[i] - t[:, None] * d, axis=1); q = far < best; best[q] = far[q]; at[q] = (c[i] + t * (c[i + 1] - c[i]))[q]
        X = [c[0]]; I = [0]
        for i in range(1, len(p) - 1): X += [c[i] - .05, c[i] + .05]; I += [i - 1, i]
        X.append(c[-1]); I.append(len(bones) - 1); return {b: sum(np.interp(at, X, [float(j == i) for j in I]) for i, b2 in enumerate(bones) if b2 == b) for b in dict.fromkeys(bones)}
    return g

# ---- the urn -----------------------------------------------------------------------------------------------------------------------
hull = Loft([(.545, .120, .120, 0, 2.), (.60, .205, .205, 0, 2.), (.70, .305, .305, 0, 2.), (.82, .358, .358, 0, 2.), (.94, .370, .370, 0, 2.), (1.05, .345, .345, 0, 2.), (1.14, .275, .275, 0, 2.), (1.20, .190, .190, 0, 2.), (1.235, .120, .120, 0, 2.)])
v, f = grid(hull.skin(.545, 1.235, 22, 64), True); f += [tuple(range(64))[::-1], tuple(range(len(v) - 64, len(v)))]; A((v, f), 'iron', 'hips', 'hull')
def patch(z0, z1, a0, a1, out=.012, rows=9, cols=12, cut=0.): T, U = np.meshgrid(np.linspace(0, 1, rows), np.linspace(0, 1, cols), indexing='ij'); return hull(z0 + (z1 - z0) * T + cut * (2 * U - 1) ** 2 * (1 - T), a0 + (a1 - a0) * U, out)
K = dict(flush=True, thick=.012, bevel=.003, boltr=.0055, inset=.016)
for i in range(6): a = -30 + 60 * i; B.plate(patch(.635, .865, a + 1.6, a + 58.4, .013, 9, 14), 'dark', 'hips', 'hull', bolts='tb', step=.075, **K)
for a0, a1 in ((31, 88), (92, 148), (152, 208), (212, 268), (272, 329)): B.plate(patch(1.022, 1.195, a0, a1, .013, 9, 14), 'enamel', 'hips', 'hull', bolts='t', step=.075, **K)
def hoop(z, h, out, mat, thick=.018, bevel=.004): B.plate(np.concatenate([hull(np.full((1, 73), q), np.linspace(-180, 180, 73)[None], out) for q in (z - h, z, z + h)]), mat, 'hips', 'hull', flush=True, thick=thick, bevel=bevel)
hoop(.885, .013, .022, 'brass'); hoop(1.004, .013, .024, 'brass'); hoop(.619, .010, .014, 'brass'); hoop(1.206, .008, .014, 'brass')
B.plate(np.concatenate([hull(np.full((1, 73), q), np.linspace(-180, 180, 73)[None], .010) for q in (.900, .945, .990)]), 'enamel', 'hips', 'hull', flush=True, thick=.012, bevel=.002)
for c, s, d in around(24, .5): p = hull(.885, d, .022); B.bolt(p, p - hull(.885, d, 0), 'hips', 'hull', .0062)
# its shirt front: a dark panel with a brass speaker, two studs and a tie of plate
B.plate(patch(1.022, 1.195, -29, 29, .015, 9, 16), 'dark', 'hips', 'hull', bolts='', **K)
for k in range(6): z = 1.040 + k * .0145; w = 17 - .5 * k; B.plate(patch(z, z + .0065, -w, w, .023, 2, 12), 'brass', 'hips', 'hull', flush=True, thick=.008, bevel=.002)
loop = np.vstack([hull(np.full(12, 1.032), np.linspace(-19.5, 19.5, 12), .021), hull(np.linspace(1.045, 1.120, 5), np.full(5, 19.5), .021), hull(np.full(12, 1.131), np.linspace(19, -19, 12), .021), hull(np.linspace(1.120, 1.045, 5), np.full(5, -19.5), .021)]); A(ring(loop, .0050, 8), 'brass', 'hips', 'hull')
N = hull(1.172, 0, 0) - hull(1.172, 180, 0) ; TIE = frame(hull(1.168, 0, .024), hull(1.168, 0, .024) + V(0, -.70, .72), (1, 0, 0)); R = np.linalg.inv(TIE)[:3, :3]
for s in (1, -1):
    out = [(.010, .010), (.050, .030), (.066, .031), (.070, 0.), (.066, -.031), (.050, -.030), (.010, -.010)]; q = np.array([put(TIE, V(0, 0, 0)) + V(s * x, -.70 * 0 + z * .55, z * .60) for x, z in out]); n = V(0, -.72, .69); k = len(q); v = np.vstack([q + n * h for h in (-.004, .010)]); A((v, [tuple(range(k)), tuple(range(k, 2 * k))[::-1]] + [(i, i + k, (i + 1) % k + k, (i + 1) % k) for i in range(k)]), 'red', 'hips', 'hull', bevel=.0025)
A(ball(.0145, 16, 8), 'red', 'hips', 'hull', move(*(put(TIE, V(0, 0, .006)))))
for z in (.925, .965): p = hull(z, 0, .010); A(lathe([(.0125, -.002), (.0125, .004), (.007, .008), (0, .0085)], 18, .002), 'brass', 'hips', 'hull', frame(p, p + V(0, -1, 0), (0, 0, 1)))
for s, r in ((1, .036), (-1, .028)): p = hull(.945, s * 21, .010); g = frame(p, 2 * p - hull(.945, s * 21, 0), (0, 0, 1)); A(lathe([(r, -.004), (r, .010), (r * .86, .014), (r * .76, .012), (r * .76, .004), (0, .004)], 26, .002), 'brass', 'hips', 'hull', g); A(box(.003, r * .62, .002, 0), 'red', 'hips', 'hull', g @ turn('Z', 50 * s) @ move(0, r * .25, .007)); A(lathe([(.004, .003), (.004, .009), (0, .010)], 8, .001), 'steel', 'hips', 'hull', g)
# behind: a filler cap, a fuse box, two pipes
B.plate(patch(.905, .985, 158, 202, .020, 6, 12), 'brass', 'hips', 'hull', bolts='tblr', step=.05, **K); p = hull(1.09, 180, .016); g = frame(p, 2 * p - hull(1.09, 180, 0), (0, 0, 1)); A(lathe([(.052, -.006), (.052, .014), (.040, .020), (.040, .034), (.030, .040), (0, .041)], 28, .003), 'brass', 'hips', 'hull', g); A(box(.062, .012, .012, .003), 'brass', 'hips', 'hull', g @ move(0, 0, .044)); bolts(8, .046, .013, 'hips', 'hull', .0042, g)
for s in (1, -1): A(tube([hull(z, 180 + s * d, .026) for z, d in ((.66, 24), (.74, 25), (.84, 26), (.95, 30), (1.06, 26), (1.13, 14), (1.15, 9))], .0125, 12, 26), 'copper', 'hips', 'hull'); [A(lathe([(.012, -.010), (.0185, -.010), (.0185, .010), (.012, .010)], 14, .002), 'brass', 'hips', 'hull', frame(hull(z, 180 + s * d, .026), hull(z + .01, 180 + s * d, .026))) for z, d in ((.72, 24.6), (.935, 29.4))]
# the rail the arms ride on
A(ring([(.415 * c, .415 * s, .945) for c, s, _ in around(72)], .0135, 10), 'steel', 'hips', 'hull')
for c, s, d in around(8, .5): A(bar([(-.055, .012, .014), (.0, .010, .012)]), 'brass', 'hips', 'hull', move(.415 * c, .415 * s, .945) @ turn('Z', d - 90) @ turn('X', 90))
# ---- the jet -------------------------------------------------------------------------------------------------------------------------------
A(lathe([(.115, .555), (.150, .548), (.158, .530), (.158, .505), (.128, .490), (.118, .470), (.135, .420), (.158, .372), (.150, .370), (.125, .418), (.104, .465), (.095, .50), (0, .50)], 48, .004), 'steel', 'hips', 'hull'); A(lathe([(.090, .470), (.060, .485), (0, .488)], 28, 0, 1), 'heat', 'hips', 'glow')
for c, s, d in around(16): p = np.array([(.134, .485), (.168, .480), (.182, .440), (.176, .395), (.146, .405), (.125, .455)]); v = np.vstack([np.c_[p[:, 0], np.full(6, y), p[:, 1]] for y in (-.0035, .0035)]); A((v, [tuple(range(6)), tuple(range(6, 12))[::-1]] + [(k, k + 6, (k + 1) % 6 + 6, (k + 1) % 6) for k in range(6)]), 'iron', 'hips', 'hull', turn('Z', d))
A(ring([(.170 * c, .170 * s, .430) for c, s, _ in around(48)], .0065, 8), 'brass', 'hips', 'hull'); bolts(12, .146, .528, 'hips', 'hull', .006, None, .5)
A(lathe([(0, .19), (.012, .235), (.034, .31), (.052, .38), (.050, .43), (.030, .46), (0, .465)], 20, .01), 'flame', 'jet', 'glow')
# ---- the neck and the eye --------------------------------------------------------------------------------------------------------------------
A(lathe([(.125, 1.222), (.125, 1.246), (.098, 1.258), (.075, 1.258)], 36, .004), 'brass', 'hips', 'head'); bolts(8, .110, 1.250, 'hips', 'head', .0055)
NECK = [V(0, .020, 1.240), V(0, .046, 1.285), V(0, .052, 1.330), V(0, .030, 1.372), V(0, -.005, 1.395)]; A(tube(NECK, .056, 22, 70, 13, .20), 'rubber', lambda v: (lambda z: {'hips': np.interp(z, [1.25, 1.27], [1, 0]), 'neck1': np.interp(z, [1.25, 1.27, 1.30, 1.335], [0, 1, 1, 0]), 'neck2': np.interp(z, [1.30, 1.335, 1.355, 1.385], [0, 1, 1, 0]), 'eye': np.interp(z, [1.355, 1.385], [0, 1])})(np.asarray(v)[:, 2]), 'head')
E = move(*EYE) @ turn('X', 90)
A(lathe([(0, -.108), (.040, -.104), (.075, -.082), (.095, -.050), (.100, -.010), (.100, .022), (.092, .030), (.092, .018), (.086, .010)], 44, .004), 'enamel', 'eye', 'head', E); A(lathe([(.099, -.012), (.107, -.012), (.107, .008), (.099, .008)], 44, .003), 'brass', 'eye', 'head', E); A(lathe([(.090, .014), (.096, .036), (.088, .044), (.074, .046), (.070, .030)], 44, .003), 'brass', 'eye', 'head', E)
A(lathe([(.075, .026), (.055, .046), (.030, .057), (0, .061)], 36, 0, 1), 'lens', 'eye', 'glow', E); A(lathe([(.030, .056), (.024, .062), (.0, .066)], 28, 0, 1), 'iris', 'eye', 'glow', E); A(lathe([(.0125, .0635), (.009, .067), (0, .0685)], 18, 0, 1), 'core', 'eye', 'glow', E)
for c, s, d in around(8): A(box(.0024, .034, .0020, 0), 'iron', 'eye', 'head', E @ turn('Z', d) @ turn('Z', 24) @ move(0, .049, .0510) @ turn('X', -28))
for z in (-.060, -.072, -.084): r = math.sqrt(max(.108 ** 2 - (z * .95) ** 2, 0)) * .90; A(lathe([(r - .008, z - .003), (r + .003, z - .003), (r + .003, z + .003), (r - .008, z + .003)], 36, .001), 'iron', 'eye', 'head', E)
def lid(sgn, bone, lo, hi):
    T_, U = np.meshgrid(np.radians(np.linspace(lo, hi, 9)), np.radians(np.linspace(-78, 78, 20)), indexing='ij'); r = .1125; B.plate(np.stack([EYE[0] + r * np.sin(U), EYE[1] - r * np.cos(U) * np.cos(T_), EYE[2] + sgn * r * np.cos(U) * np.sin(T_)], -1), 'enamel', bone, 'head', .0055, .0014, away=EYE)
    U = np.radians(np.linspace(-78, 78, 24)); t = math.radians(lo); A(tube(np.stack([EYE[0] + r * np.sin(U), EYE[1] - r * np.cos(U) * math.cos(t), EYE[2] + sgn * r * np.cos(U) * math.sin(t)], -1), .0040, 8, 30), 'brass', bone, 'head')
lid(1, 'lid_t', 44, 100); lid(-1, 'lid_b', 48, 96)
for s in (1, -1): A(lathe([(.022, -.012), (.022, .006), (.014, .012), (0, .013)], 18, .002), 'brass', 'eye', 'head', move(EYE[0] + s * .112, EYE[1], EYE[2]) @ turn('Y', s * 90))
A(tube([(.055, .035, 1.440), (.072, .065, 1.475), (.074, .072, 1.515)], .0028, 6, 10), 'steel', 'eye', 'head'); A(ball(.0085, 10, 6), 'red', 'eye', 'head', move(.074, .072, 1.518))
# ---- arms -----------------------------------------------------------------------------------------------------------------------------------------
def pivot(p, axis, r, w, bone, mat='iron'):
    m = frame(p, p + axis); A(lathe([(0, -w), (r * .74, -w), (r, -w * .74), (r, w * .74), (r * .74, w), (0, w)], 26, .003), mat, bone, 'arms', m)
    for s in (1, -1): g = m @ (move(0, 0, w) if s > 0 else move(0, 0, -w) @ turn('X', 180)); A(lathe([(r * .56, -.002), (r * .56, .007), (r * .40, .011), (0, .011)], 20, .002), 'brass', bone, 'arms', g); B.bolt((0, 0, .010), (0, 0, 1), bone, 'arms', r * .20, g, hexed=True)
def link(a, b, up, bone, w, h, plate, gap=(.05, .05)):
    """One part of an arm: a cast bar, a shell round its middle and a ram beneath."""
    L = np.linalg.norm(b - a); m = frame(a, b, up); z0, z1 = gap[0], L - gap[1]; A(bar([(.0, w * .55, h * .8), (z0, w * .62, h * .9), (z0 + (z1 - z0) * .3, w * .72, h), (z1, w * .55, h * .72), (L, w * .5, h * .66)]), 'iron', bone, 'arms', m)
    T_, U = np.meshgrid(np.linspace(0, 1, 9), np.radians(np.linspace(-205, 25, 20)), indexing='ij'); g = 1.30 + .20 * np.sin(np.minimum(T_ * 1.5, 1) * math.pi) - .15 * T_; P = np.stack([w * g * np.cos(U), h * g * np.sin(U) * -1, z0 + (z1 - z0) * (.08 + .84 * T_)], -1); B.plate(put(m, P.reshape(-1, 3)).reshape(P.shape), plate, bone, 'arms', .007, .002, bolts='tb', step=.040, boltr=.0042, inset=.011, away=put(m, V(0, 0, L / 2)))
    y = -h * 1.35; A(lathe([(0, z0 * .8), (.013, z0 * .8), (.013, L * .56), (.010, L * .58), (0, L * .58)], 14, .002), 'brass', bone, 'arms', m @ move(0, y, 0)); A(lathe([(.0062, L * .5), (.0062, z1 + .02), (0, z1 + .02)], 10, .001), 'steel', bone, 'arms', m @ move(0, y, 0)); return m
FR = {}
for k, (s, e, w, t) in ARMS.items():
    n = np.cross(e - s, w - e); n /= np.linalg.norm(n); o = s / np.hypot(s[0], s[1]) * [1, 1, 0]; plate = 'enamel'
    c = frame(s * [.98, .98, 1] + V(0, 0, -.04), s * [.98, .98, 1] + V(0, 0, 1), o); A(bar([(-.045, .042, .030), (-.030, .052, .040), (.045, .050, .036), (.062, .032, .026)]), 'brass', 'hips', 'arms', c); [B.bolt((x, -.034 if False else .040, z), (0, 1, 0), 'hips', 'arms', .0062, c) for x in (-.034, .034) for z in (-.02, .035)]      # the carriage on the rail
    pivot(s, n, .044, .046, f'{k}1'); link(s, e, n, f'{k}1', .034, .036, plate); pivot(e, n, .042, .048, f'{k}2'); link(e, w, n, f'{k}2', .029, .031, 'dark' if k in ('torch', 'brush') else plate); pivot(w, n, .032, .040, f'{k}3')
    d = lambda p, x: p + n * .052 + V(0, 0, x); path = [s * [.90, .90, 1] + V(0, 0, .085), d(s, .055), d((s + e) / 2, .075), d(e, .060), d((e + w) / 2, .050) + (e - s) / np.linalg.norm(e - s) * .030, d(w, .020)]; A(tube(path, .0105, 10, 60, 46, .15), 'rubber', passing([s * .9, s, e, w, t], ['hips', f'{k}1', f'{k}2', f'{k}3']), 'arms')
    FR[k] = frame(w, t, n)
    A(lathe([(0, .0), (.030, .0), (.030, .034), (.042, .040), (.042, .062), (.030, .070), (0, .070)], 26, .003), 'steel', f'{k}3', 'arms', FR[k]); bolts(6, .036, .061, f'{k}3', 'arms', .0042, FR[k])
# gripper
G = FR['grip']; A(lathe([(0, .066), (.044, .066), (.056, .080), (.056, .100), (.040, .112), (0, .112)], 28, .003), 'brass', 'grip3', 'arms', G)
for i, d in enumerate((90, 210, 330)):
    b = f'finger{i + 1}'; m = G @ turn('Z', d); JOINTS[b] = ('grip3', put(m, V(.050, 0, .098))); A(lathe([(0, -.022), (.014, -.022), (.014, .022), (0, .022)], 14, .002), 'steel', b, 'arms', m @ move(.050, 0, .098) @ turn('X', 90))
    p = curve([(.050, 0, .098), (.092, 0, .125), (.104, 0, .175), (.080, 0, .222), (.040, 0, .248)], 16); t_ = np.gradient(p, axis=0); t_ /= np.linalg.norm(t_, axis=1)[:, None]; o = np.cross((0, 1, 0), t_); n = len(SQ); W = np.interp(np.linspace(0, 1, 16), [0, .35, .8, 1], [.013, .016, .013, .007]); H_ = np.interp(np.linspace(0, 1, 16), [0, .35, .8, 1], [.011, .013, .009, .004]); v = np.vstack([p[j] + np.outer(SQ[:, 0] * W[j], (0, 1, 0)) + np.outer(SQ[:, 1] * H_[j], o[j]) for j in range(16)]); A((v, [(a * n + j, a * n + (j + 1) % n, (a + 1) * n + (j + 1) % n, (a + 1) * n + j) for a in range(15) for j in range(n)] + [tuple(range(n))[::-1], tuple(range(15 * n, 16 * n))]), 'steel', b, 'arms', m)
    for j in (9, 11, 13): A(box(.026, .008, .012, .002), 'rubber', b, 'arms', frame(put(m, p[j] - o[j] * .010), put(m, p[j] - o[j] * .010 + t_[j]), G[:3, :3] @ turn('Z', d)[:3, :3] @ V(1, 0, 0)))
# saw: its disc stands upright and runs along the arm
G = FR['saw']; Y = G[:3, :3].T @ V(1, 0, 0); G = G @ turn('Z', math.degrees(math.atan2(Y[1], Y[0]))); HUB = V(0, 0, .185); JOINTS['blade'] = ('saw3', put(G, HUB)); D = G @ move(*HUB) @ turn('Y', 90)
A(bar([(.060, .034, .030), (.100, .036, .034), (.170, .030, .028), (.200, .020, .024)]), 'iron', 'saw3', 'arms', G @ move(.045, 0, 0)); A(lathe([(0, .012), (.040, .012), (.046, .020), (.046, .062), (.034, .074), (0, .075)], 28, .003), 'brass', 'saw3', 'arms', D); [A(box(.0045, .010, .040, .001), 'iron', 'saw3', 'arms', D @ turn('Z', d) @ move(.049, 0, .041) @ turn('Z', 90)) for _, _, d in around(14)]
T = 26; r0, r1 = .098, .112; q = np.array([((r1 if j % 2 else r0) * math.cos(a), (r1 if j % 2 else r0) * math.sin(a)) for j in range(2 * T) for a in [(j + (.55 if j % 2 else 0)) * math.pi / T]]); k = len(q); v = np.vstack([np.c_[q, np.full(k, z)] for z in (-.0022, .0022)] + [[(0, 0, -.0022), (0, 0, .0022)]]); A((v, [(j, (j + 1) % k, (j + 1) % k + k, j + k) for j in range(k)] + [((j + 1) % k, j, 2 * k) for j in range(k)] + [(j + k, (j + 1) % k + k, 2 * k + 1) for j in range(k)]), 'steel', 'blade', 'arms', D); A(lathe([(.030, -.014), (.030, .010), (0, .010)][::1] + [], 22, .001), 'iron', 'blade', 'arms', D); A(lathe([(0, -.016), (.028, -.016), (.028, -.002)], 22, .002), 'brass', 'blade', 'arms', D); B.bolt((0, 0, -.015), (0, 0, -1), 'blade', 'arms', .010, D, hexed=True)
T_, U = np.meshgrid(np.array([-.018, -.018, -.017, .015, .016, .016]), np.radians(np.linspace(95, 265, 24)), indexing='ij'); r = np.array([.074, .104, .1215, .1215, .104, .074])[:, None]; P = np.stack([-T_ * 0 + r * np.cos(U), r * np.sin(U), T_], -1); X = put(np.linalg.inv(D), put(G, V(0, 0, 0))[None])[0]; a = math.degrees(math.atan2(X[1], X[0])); B.plate(put(D @ turn('Z', a - 180), P.reshape(-1, 3)).reshape(P.shape), 'enamel', 'saw3', 'arms', .003, .0008, away=put(D, V(0, 0, 0)))
# torch
G = FR['torch']; A(lathe([(0, .066), (.036, .066), (.050, .078), (.050, .150), (.038, .166), (.020, .172), (.020, .215), (.030, .222), (.034, .262), (.028, .264), (.022, .226), (0, .226)], 30, .003), 'copper', 'torch3', 'arms', G); [A(lathe([(.049, z - .004), (.055, z - .004), (.055, z + .004), (.049, z + .004)], 28, .001), 'brass', 'torch3', 'arms', G) for z in (.090, .138)]; [A(lathe([(.019, z - .0025), (.030, z - .0025), (.030, z + .0025), (.019, z + .0025)], 22, .0008), 'steel', 'torch3', 'arms', G) for z in np.linspace(.180, .210, 4)]
A(lathe([(.012, .232), (.009, .262), (0, .285)], 12, .002), 'heat', 'torch3', 'glow', G); A(tube([put(G, V(.046, 0, .10)), put(G, V(.066, 0, .13)), put(G, V(.056, 0, .20)), put(G, V(.036, 0, .245))], .0050, 8, 18), 'brass', 'torch3', 'arms')
C_ = move(.30, .315, .735) ; A(lathe([(0, -.120), (.030, -.118), (.052, -.098), (.052, .080), (.036, .104), (.016, .110), (.016, .135), (0, .136)], 28, .006), 'red', 'hips', 'arms', C_); [A(lathe([(.051, z - .008), (.058, z - .008), (.058, z + .008), (.051, z + .008)], 28, .002), 'brass', 'hips', 'arms', C_) for z in (-.055, .045)]; [A(bar([(0, .010, .008), (.075, .010, .008)]), 'iron', 'hips', 'arms', frame(V(.30, .315, z), V(.22, .235, z))) for z in (.680, .780)]
A(tube([(.30, .315, .868), (.31, .33, .93), (.42, .42, .97), (.60, .42, 1.12), (.74, .38, 1.04), (.80, .24, .84), put(G, V(.056, .0, .10))], .0085, 10, 60, 44, .14), 'copper', passing([V(.30, .315, .87), ARMS['torch'][0], ARMS['torch'][1], ARMS['torch'][2], ARMS['torch'][3]], ['hips', 'torch1', 'torch2', 'torch3']), 'arms')
# brush
G = FR['brush']; A(lathe([(0, .066), (.024, .066), (.030, .080), (.020, .100), (.020, .120), (.036, .128), (.036, .140), (0, .142)], 24, .002), 'wood', 'brush3', 'arms', G); A(lathe([(.012, .13), (.010, .30), (0, .302)], 12, .002), 'wood', 'brush3', 'arms', G)
for i in range(330):
    z = .150 + .155 * rng.random(); a = rng.uniform(0, 2 * math.pi); u = V(math.cos(a), math.sin(a), 0); L = .062 * math.sqrt(max(1 - ((z - .225) / .105) ** 2, .05)) * rng.uniform(.8, 1.12); p = V(0, 0, z) + u * .008; tip = p + u * L + V(0, 0, rng.uniform(-.004, .030)); w = np.cross(u, (0, 0, 1)) * .0032; A((np.array([p - w, p + w, (p + tip) / 2 + w * 1.4 + V(0, 0, .003), tip, (p + tip) / 2 - w * 1.4 + V(0, 0, .003)]), [(0, 1, 2, 3, 4), (4, 3, 2, 1, 0)]), 'bristle', 'brush3', 'arms', G, dense=.5)

# ---- surfaces, bones -----------------------------------------------------------------------------------------------------------------------------------------
if 'count' in ARG: print('all', B.triangles()); sys.exit()
bpy.ops.wm.read_factory_settings(use_empty=True)
LOOKS |= {'enamel': dict(kind='paint', tone='d6ccb0', alt='c2b594', under='6b4a34', grime=.75), 'dark': dict(kind='paint', tone='23352f', alt='1a2925', under='6b4a34'), 'red': dict(kind='paint', tone='8a2318', alt='701c14', under='5b3a28'), 'wood': dict(kind='soft', tone='6b4526', alt='4c2f18', rough=.55), 'bristle': dict(kind='soft', tone='8d7a58', alt='5e4c33', rough=.9)}
mats = {k: surface(k, LOOKS[k], .0) for k in {q['mat'] for q in B.parts} if k in LOOKS}; mats |= {'lens': glow(f'{NAME}_lens', '1c3a4a', .25, '0c1a22'), 'iris': glow(f'{NAME}_iris', '4fb4d8', 1.8, '1c4a5e'), 'core': glow(f'{NAME}_core', 'd8f4ff', 6., '7ab0c4'), 'heat': glow(f'{NAME}_heat', 'ff7a22', 4., '6a2a0a'), 'flame': glow(f'{NAME}_flame', '9fd4ff', 6., '6a9ad0')}
arm = rig(NAME, JOINTS); made = build(B, mats, arm); print(NAME, 'triangles', {k: sum(len(p.vertices) - 2 for p in o.data.polygons) for k, o in made.items()}, B.triangles())
P = np.vstack([q['v'] for q in B.parts]); print('from', P.min(0).round(2), 'to', P.max(0).round(2))
M = Mover(arm, JOINTS); M.moving = ('hips', 'jet'); O = (0, 0, 0); S = lambda t, k=1, o=0.: math.sin(2 * math.pi * (k * t + o)); C = lambda t, k=1, o=0.: S(t, k, o + .25)
flick = lambda t, n: (0, 0, .012 * (S(t, n) + .6 * S(t, 2 * n + 3, .3)))
def fingers(a): return {'finger1': tuple(a * np.array(FIN[0])), 'finger2': tuple(a * np.array(FIN[1])), 'finger3': tuple(a * np.array(FIN[2]))}
def tangent(d): x = FR['grip'][:3, :3] @ turn('Z', d)[:3, :3] @ V(0, 1, 0); return x
FIN = [tangent(d) for d in (90, 210, 330)]                                       # each finger opens about its own hinge; for small turns the three angles add
def idle(t):
    """It bobs on its jet, looks about with raised lids, tries its gripper, and gives itself a flick with the brush."""
    k = lambda *r: key(t, *r); b, c = S(t, 3), S(t, 3, -.12); look = k((0, 0), (.10, 0), (.15, 26), (.30, 26), (.36, -20), (.52, -20), (.58, 0), (1, 0)); tip = k((0, 0), (.60, 0), (.66, -13), (.82, -13), (.90, 0), (1, 0)); blink = max(math.exp(-((t - x) / .010) ** 2) for x in (.12, .335, .56, .88)); up = k((0, 0), (.14, 0), (.18, 1), (.28, 1), (.33, 0), (1, 0)); br = k((0, 0), (.62, 0), (.68, 1), (.82, 1), (.90, 0), (1, 0)); w = S(t, 14) * br
    q = {'hips': (1.6 * S(t, 2, .1), 1.4 * S(t), 3 * S(t, 1, .3)), 'neck1': (2 * c + .3 * tip, 0, .25 * look), 'neck2': (-2 * c + .3 * tip, 0, .25 * look), 'eye': (.4 * tip - 5 * up, 9 * up * (1 if look > 0 else -1), .5 * look), 'lid_t': (46 * blink - 15 * up, 0, 0), 'lid_b': (-34 * blink + 6 * up, 0, 0)}
    for i, (n, s) in enumerate((('grip', 1), ('saw', -1), ('torch', 1), ('brush', -1))): p = -.10 - .05 * i; q |= {f'{n}1': (2.6 * S(t, 3, p), s * 2.2 * S(t, 3, p), s * 2 * S(t, 1, .2 * i)), f'{n}2': (3.5 * S(t, 3, p - .08), 0, 0), f'{n}3': (4 * S(t, 3, p - .16), 0, 0)}
    g = k((0, 0), (.36, 0), (.40, 20), (.43, -6), (.46, 18), (.50, -4), (.55, 0), (1, 0)); q['brush1'] = tuple(np.array(q['brush1']) + br * np.array([-34, 10, -18])); q['brush2'] = tuple(np.array(q['brush2']) + br * np.array([-46, 24, 0])); q['brush3'] = (q['brush3'][0] + 16 * w, 14 * br, 24 * w); q['grip3'] = (q['grip3'][0], 0, 0); q['grip2'] = (q['grip2'][0] - 1.0 * max(g, 0), 0, 0); return q | fingers(g), {'hips': (.012 * S(t, 1, .4), .008 * S(t, 2), .028 * b), 'jet': flick(t, 31)}, None
def walk(t):
    b = S(t, 2); q = {'hips': (13 + 1.5 * b, 3 * S(t), 0), 'neck1': (-6, 0, 0), 'neck2': (-6 - b, 0, 0), 'eye': (-2, -2 * S(t), 5 * S(t, 1, .2)), 'lid_t': (-4, 0, 0)}
    for i, (n, s) in enumerate((('grip', 1), ('saw', -1), ('torch', 1), ('brush', -1))): p = -.12 - .06 * i; q |= {f'{n}1': (9 + 4 * S(t, 2, p), -s * 5 + s * 2 * S(t, 1, p), 0), f'{n}2': (9 + 5 * S(t, 2, p - .08), 0, 0), f'{n}3': (8 + 6 * S(t, 2, p - .16), 0, 0)}
    return q | fingers(6), {'hips': (0, 0, .022 * b), 'jet': flick(t, 6)}, None
def attack(t):
    """The lids come down, the saw is drawn back and runs up, and the whole urn swings in behind the cut."""
    k = lambda *r: key(t, *r); W = np.linspace(0, 1, 200); sp = np.interp(W, [0, .08, .30, .74, 1], [0, .2, 1, 1, 0]); a = float(np.trapezoid(np.where(W <= t, sp, 0), W) / np.trapezoid(sp, W)) * 3600; grind = np.clip((t - .46) / .03, 0, 1) * np.clip((.70 - t) / .04, 0, 1) * math.sin(t * 190)
    q = {'hips': k((0, O), (.28, (-9, -5, -30)), (.46, (15, 7, 33)), (.66, (13, 6, 27)), (1, O)), 'neck1': k((0, O), (.28, (6, 0, 12)), (.46, (-7, 0, -12)), (.7, (-5, 0, -9)), (1, O)), 'neck2': k((0, O), (.28, (4, 0, 12)), (.46, (-6, 0, -14)), (.7, (-4, 0, -10)), (1, O)), 'eye': k((0, O), (.28, (0, -6, 6)), (.46, (-2, 8, -7)), (.7, (-2, 6, -5)), (1, O)), 'lid_t': k((0, O), (.16, (30, 0, 0)), (.72, (30, 0, 0)), (1, O)), 'lid_b': k((0, O), (.16, (-18, 0, 0)), (.72, (-18, 0, 0)), (1, O)),
         'saw1': k((0, O), (.28, (24, 14, -22)), (.46, (-22, -10, 30)), (.66, (-16, -8, 24)), (1, O)), 'saw2': k((0, O), (.28, (30, 0, -14)), (.46, (-26, 0, 8)), (.66, (-20, 0, 6)), (1, O)), 'saw3': tuple(np.array(k((0, O), (.28, (-18, 0, 0)), (.46, (24, 0, 0)), (.66, (10, 0, 0)), (1, O))) + (1.6 * grind, 0, 0)),
         'grip1': k((0, O), (.28, (-14, -10, 12)), (.48, (16, 14, -10)), (.7, (10, 8, -6)), (1, O)), 'grip2': k((0, O), (.28, (-16, 0, 0)), (.50, (18, 0, 0)), (1, O)), 'torch1': k((0, O), (.30, (8, -8, 0)), (.50, (-12, -14, 0)), (1, O)), 'torch2': k((0, O), (.32, (10, 0, 0)), (.53, (-16, 0, 0)), (1, O)), 'brush1': k((0, O), (.30, (10, 6, 0)), (.50, (-14, 12, 0)), (1, O)), 'brush2': k((0, O), (.32, (12, 0, 0)), (.53, (-18, 0, 0)), (1, O))}
    X = D[:3, 2]; q['blade'] = ('axis', X, a); return q | fingers(k((0, 0), (.3, 24), (.5, -6), (1, 0))), {'hips': k((0, O), (.28, (0, .09, .03)), (.46, (0, -.24, -.05)), (.66, (0, -.20, -.04)), (1, O)), 'jet': flick(t, 8)}, None
plain = Mover.euler
def solve_axis(M_, x=0, y=0, z=0): return Quaternion(Vector(y), math.radians(z)) if x == 'axis' else plain(M_, x, y, z)     # a turn about any line: ('axis', line, degrees)
Mover.euler = solve_axis
def hit(t):
    k = lambda *r: key(t, *r); q = {'hips': k((0, O), (.20, (-15, 7, 16)), (.48, (6, -3, -6)), (.75, (-2, 1, 2)), (1, O)), 'neck1': k((0, O), (.16, (12, 0, 0)), (.42, (-8, 0, 0)), (1, O)), 'neck2': k((0, O), (.18, (12, 0, 0)), (.44, (-8, 0, 0)), (1, O)), 'eye': k((0, O), (.18, (8, 0, -14)), (.45, (-6, 0, 6)), (1, O)), 'lid_t': k((0, O), (.12, (48, 0, 0)), (.32, (48, 0, 0)), (.46, (-16, 0, 0)), (.8, (-10, 0, 0)), (1, O)), 'lid_b': k((0, O), (.12, (-38, 0, 0)), (.32, (-38, 0, 0)), (.46, (6, 0, 0)), (1, O))}
    for i, (n, s) in enumerate((('grip', 1), ('saw', -1), ('torch', 1), ('brush', -1))): d = .02 * i; q |= {f'{n}1': k((0, O), (.24 + d, (-13, -s * 13, 0)), (.55 + d, (6, s * 5, 0)), (1, O)), f'{n}2': k((0, O), (.28 + d, (-17, 0, 0)), (.60 + d, (8, 0, 0)), (1, O)), f'{n}3': k((0, O), (.32 + d, (-14, 0, 0)), (.64, (7, 0, 0)), (1, O))}
    return q | fingers(k((0, 0), (.2, 26), (.6, -4), (1, 0))), {'hips': k((0, O), (.22, (0, .13, .03)), (.55, (0, -.03, -.02)), (1, O)), 'jet': flick(t, 5)}, None
def death(t):
    """The jet coughs twice and goes out; it turns as it drops, strikes, rolls onto its side, and the arms come down after it. The upper lid closes last."""
    k = lambda *r: key(t, *r); q = {'hips': k((0, O), (.08, (-6, 5, -10)), (.16, (5, -6, 14)), (.24, (-5, 9, 30)), (.44, (24, 34, 52)), (.52, (30, 46, 56)), (.62, (34, 74, 60)), (.68, (33, 69, 60)), (.76, (34, 73, 60)), (1, (34, 73, 60))), 'neck1': k((0, O), (.12, (-9, 0, 0)), (.40, (14, 0, 0)), (.46, (-16, 6, 0)), (.62, (14, 10, 0)), (1, (18, 12, 0))), 'neck2': k((0, O), (.12, (-8, 0, 0)), (.40, (12, 0, 0)), (.46, (-14, 6, 0)), (.64, (14, 10, 0)), (1, (18, 12, 0))), 'eye': k((0, O), (.10, (-8, 0, 16)), (.22, (6, 0, -18)), (.46, (-10, 0, 8)), (.66, (12, 6, 0)), (1, (16, 8, 0))), 'lid_t': k((0, O), (.06, (-16, 0, 0)), (.40, (-16, 0, 0)), (.48, (30, 0, 0)), (.70, (8, 0, 0)), (.94, (40, 0, 0)), (1, (40, 0, 0))), 'lid_b': k((0, O), (.06, (6, 0, 0)), (.7, (0, 0, 0)), (.94, (-16, 0, 0)), (1, (-16, 0, 0)))}
    for i, (n, s) in enumerate((('grip', 1), ('saw', -1), ('torch', 1), ('brush', -1))): d = .015 * i; q |= {f'{n}1': k((0, O), (.12, (-10, s * 8, 0)), (.38, (-16, -s * 16, 0)), (.54 + d, (14, s * 16, 0)), (.75, (8, s * 12, 0)), (1, (8, s * 12, 0))), f'{n}2': k((0, O), (.14, (-10, 0, 0)), (.40, (-18, 0, 0)), (.57 + d, (18, 0, 0)), (.78, (12, 0, 0)), (1, (12, 0, 0))), f'{n}3': k((0, O), (.42, (-14, 0, 0)), (.60 + d, (20, 0, 0)), (.80, (12, 0, 0)), (1, (12, 0, 0)))}
    return q | fingers(k((0, 0), (.3, 26), (.6, 30), (.9, -8), (1, -8))), {'hips': k((0, O), (.07, (0, 0, -.10)), (.13, (0, 0, .05)), (.20, (0, 0, -.13)), (.25, (.02, 0, -.02)), (.44, (.08, -.08, -1.3)), (1, (.10, -.12, -1.3))), 'jet': (0, 0, k((0, 0), (.05, .20), (.10, -.01), (.17, .20), (.21, .03), (.27, .27), (1, .27)))}, None
def lowest():
    d = bpy.context.evaluated_depsgraph_get(); r = 9.
    for k_, o in made.items():
        if k_ == 'glow': continue
        me = o.evaluated_get(d).data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); r = min(r, float(v[2::3].min()))
    return r
FREE = {'neck1': 14, 'neck2': 14, 'eye': 10} | {f'{n}{i}': a for n in ('grip', 'saw', 'torch', 'brush') for i, a in ((1, 50), (2, 60), (3, 40))}
CLIPS = {'idle': (240, idle), 'walk': (40, walk), 'attack': (40, attack), 'hit': (22, hit), 'death': (52, death)}
if any(k in ARG for k in ('move', 'bake', 'end')):
    q, sh, ft = death(1.); M.show(q, {**sh, 'hips': O}, ft); sh = {**sh, 'hips': (.10, -.12, -lowest() + .01)}; M.clear(); CLIPS['death'] = (52, M.grounded(comes_to(death, settle(M, B, (q, sh, ft), FREE, 1400, floor=True), .44, .80), lowest, 2., 40))
def views():
    for n, d in (('front', 0), ('three', -38), ('left', 90), ('back', 150)): shoot(f'{NAME}-{n}', (0, -.12, .86), d, 3.9, 1.35, (640, 600), samples=16)
    shoot(f'{NAME}-face', (0, -.2, 1.20), -24, 1.75, 1.42, (640, 600), samples=20); shoot(f'{NAME}-flank', (.3, -.2, .92), 40, 2.0, 1.25, (640, 600), samples=16)
def moves(which, size, samples):
    for name, shots in which.items():
        for t in shots: M.show(*CLIPS[name][1](t)); print(name, t, 'lowest %.3f' % lowest(), flush=True); shoot(f'{NAME}-m-{name}{round(t * 100)}', (0, -.2, .70), -58, 4.2, 1.5, size, 50, samples)
    M.clear()
if 'look' in ARG: daylight(); views()
if 'probe' in ARG:
    for name in CLIPS: print(name, 'lowest', [(round(float(t), 2), (M.show(*CLIPS[name][1](t)), round(lowest(), 3))[1]) for t in np.linspace(0, 1, 13)])
if 'move' in ARG: daylight(); moves({'idle': (.22, .75), 'walk': (.3,), 'attack': (.28, .48), 'hit': (.2,), 'death': (.2, .50, 1)}, (420, 340), 6)
if 'bake' in ARG:
    bake([o for k_, o in made.items() if k_ != 'glow'], 2048, 6)
    for name, (n, pose) in CLIPS.items(): M.clip(name, n, pose)
    save(arm, list(made.values()), NAME); daylight(); views(); moves({'idle': (.22,), 'attack': (.48,), 'death': (1,)}, (460, 380), 10)
