"""The Pilgrim: a big slate-banded monitor lizard on two legs, wrapped in patched sailcloth. Our own design: long snout, no horns.
pilgrim.py count|look|move|bake"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boss_kit import *
OLD = ('idle', 'armed', 'walk', 'attack', 'hit', 'death')
ARG = sys.argv[sys.argv.index('--') + 1:]; NAME = 'pilgrim'; rng = np.random.default_rng(23); B = Body(NAME); A = B.add; m_ = lambda p: p * [-1, 1, 1]
SH, EL, WR = V(.40, -.10, 1.78), V(.60, .02, 1.36), V(.56, -.42, 1.12); HI, KN, AN = V(.21, .08, 1.02), V(.27, -.13, .62), V(.28, .10, .24)
HEAD = V(0, -.44, 1.93)
JOINTS = {'hips': (None, V(0, .10, 1.06)), 'spine': ('hips', V(0, .12, 1.30)), 'chest': ('spine', V(0, .08, 1.60)), 'neck': ('chest', V(0, -.12, 1.92)), 'head': ('neck', HEAD), 'jaw': ('head', HEAD + V(0, -.06, -.05)),
          'tail_1': ('hips', V(0, .30, .92)), 'tail_2': ('tail_1', V(0, .58, .56)), 'tail_3': ('tail_2', V(0, .92, .28)), 'tail_4': ('tail_3', V(0, 1.32, .14))}
for s, f in (('l', lambda p: p), ('r', m_)): JOINTS |= {f'uarm_{s}': ('chest', f(SH)), f'farm_{s}': (f'uarm_{s}', f(EL)), f'hand_{s}': (f'farm_{s}', f(WR)), f'thigh_{s}': ('hips', f(HI)), f'shin_{s}': (f'thigh_{s}', f(KN)), f'foot_{s}': (f'shin_{s}', f(AN))}
swap = lambda b: b[:-1] + {'l': 'r', 'r': 'l'}[b[-1]] if b[-2:] in ('_l', '_r') else b
def ramps(rows, axis=2):
    def g(v): X = [r[0] for r in rows]; return {b: np.interp(v[:, axis], X, np.eye(len(rows))[i]) for i, (_, b) in enumerate(rows)}
    return g

# ---- the head: laid along -Y, long and flat, with a loose lower jaw --------------------------------------------------------------------
H = move(*HEAD) @ turn('X', 12)
def outward(m):
    """Turned so that it shows its face away from the middle of the ball it lies on."""
    v, f = m; g = f[len(f) // 2]; n = np.cross(v[g[1]] - v[g[0]], v[g[2]] - v[g[0]]); return (v, f if n @ v[g[0]] > 0 else [x[::-1] for x in f])
def shape(rows, n, lo, hi, cols, ridge=None):
    """Sections along the snout: (forward, half width, up, down, middle height). Angles run lo..hi, 0 is up."""
    k = curve(rows, n); T = np.radians(np.linspace(lo, hi, cols)); P = np.zeros((n, cols, 3))
    for i, (y, w, u, d, c) in enumerate(k): S, C = np.sin(T), np.cos(T); P[i] = np.stack([w * np.sign(S) * np.abs(S) ** .85, np.full(cols, -y), c + np.where(C > 0, u, d) * np.sign(C) * np.abs(C) ** .9], -1)
    return P if ridge is None else ridge(P)
def crests(P):
    x, y, z = P[..., 0].copy(), P[..., 1].copy(), P[..., 2].copy(); up = z > .0; brow = .026 * np.exp(-((y + .085) / .055) ** 2 - ((np.abs(x) - .092) / .032) ** 2) * up; canthus = .010 * np.exp(-((np.abs(x) - .062) / .014) ** 2) * np.exp(-((y + .24) / .12) ** 2) * up; nose = .014 * np.exp(-((y + .475) / .030) ** 2 - ((np.abs(x) - .028) / .020) ** 2) * up; socket = .020 * np.exp(-((y + .105) / .030) ** 2 - ((z - .035) / .026) ** 2) * (np.abs(x) > .05)
    P[..., 2] += brow + canthus + nose; P[..., 0] -= np.sign(x) * socket; return P
top = [(-.20, .100, .085, .07, .0), (-.10, .125, .095, .07, .0), (.0, .128, .092, .035, .0), (.10, .110, .080, .024, .0), (.22, .080, .054, .022, -.002), (.34, .066, .044, .020, -.006), (.44, .062, .046, .020, -.010), (.505, .046, .034, .018, -.014), (.530, .008, .008, .006, -.016)]
P = shape(top, 48, -180, 180, 41, crests)[:, :-1]; v, f = grid(P, True); f += [tuple(range(40))[::-1], tuple(range(len(v) - 40, len(v)))]; A((v, f), 'scale', 'head', 'beast', H, dense=1.7)
low = [(-.10, .098, .02, .050, -.050), (.0, .108, .012, .050, -.056), (.12, .092, .010, .040, -.056), (.26, .064, .010, .032, -.052), (.40, .054, .010, .028, -.050), (.475, .042, .010, .022, -.050), (.500, .008, .006, .006, -.050)]
P = shape(low, 34, -180, 180, 33)[:, :-1]; v, f = grid(P, True); f += [tuple(range(32))[::-1], tuple(range(len(v) - 32, len(v)))]; A((v, f), 'belly', 'jaw', 'beast', H, dense=1.7)
def half(rows, y): k = np.array(rows); return np.interp(y, k[:, 0], k[:, 1])
for s in (1, -1):
    for i, y in enumerate(np.linspace(.06, .485, 15)):                                                                                     # teeth: small, hooked, unequal, some gone
        L = rng.uniform(.020, .036) * (1.25 if i in (11, 12) else 1); x = s * (half(top, y) - .010)
        if rng.random() > .12: A(lathe([(.0075, .004), (.0062, -L * .45), (0, -L)][::-1], 7, 0, 1), 'tooth', 'head', 'beast', H @ move(x, -y, -.018) @ turn('Y', -s * 8) @ turn('X', -10))
        if i % 2 == 0 and y < .45: A(lathe([(.0068, -.004), (.0056, L * .4), (0, L * .85)], 7, 0, 1), 'tooth', 'jaw', 'beast', H @ move(s * (half(low, y) - .009), -y - .012, -.044) @ turn('Y', s * 6))
    # the eye: a dark wet ball, a round iris and a slit lying on it as thin shells, each clear of the one below, then lids that follow the ball
    c = H @ move(s * .094, -.114, .034) @ turn('Z', s * 52); q = c @ turn('X', 90); R = .0265
    cap = lambda r, lo, hi, n: outward(lathe([(r * math.sin(t), r * math.cos(t)) for t in np.linspace(hi, lo, n)], 32, 0, 1, True))
    A(lathe([(R * math.sin(t), R * math.cos(t)) if t < 3.1 else (0, -R) for t in np.linspace(.0, math.pi, 16)], 32, 0, 1, True), 'ball', 'head', 'glow', q)
    A(cap(R + .0006, 0, .74, 8), 'rim', 'head', 'glow', q); A(cap(R + .0011, 0, .62, 8), 'eye', 'head', 'glow', q)
    def lens(r, h0, w0, u0=0., v0=0., n=13): U, T_ = np.meshgrid(np.linspace(-1, 1, 7), np.linspace(-.985, .985, n), indexing='xy'); X = u0 + U * w0 * (1 - T_ ** 2) ** .8; Z_ = v0 + T_ * h0; Q = np.stack([r * np.sin(X) * np.cos(Z_), -r * np.cos(X) * np.cos(Z_), r * np.sin(Z_)], -1); return outward(grid(Q))
    A(lens(R + .0016, .50, .115), 'slit', 'head', 'glow', c); A(lens(R + .0020, .075, .075, -s * .26, .30, 9), 'glint', 'head', 'glow', c)
    for up, open_ in ((1, .60), (-1, .56)):
        E = np.radians(np.linspace(-98, 98, 25)); low_ = open_ * np.cos(E * .90) ** .8; F = up * (low_[None] + (1.62 - low_[None]) * np.linspace(0, 1, 7)[:, None]); E = np.broadcast_to(E, F.shape); r = .0325 + .0012 * np.cos(np.linspace(0, 1, 7)[:, None] * math.pi * 3); Q = np.stack([r * np.cos(F) * np.sin(E), -r * np.cos(F) * np.cos(E), r * np.sin(F)], -1)
        B.plate(put(c, Q.reshape(-1, 3)).reshape(Q.shape), 'scale', 'head', 'beast', thick=.0028, bevel=0); A(tube(put(c, Q[0] * .975), .0022, 6, 24), 'dark', 'head', 'beast')
    A(ring([(.0345 * math.cos(t), -.004 + .003 * math.cos(2 * t), .0335 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 28, endpoint=False)], .0085, 8), 'scale', 'head', 'beast', c)
    # gums: the flesh the teeth stand in
    for rows_, bone, z, out_, lo_ in ((top, 'head', -.0185, .010, .03), (low, 'jaw', -.0425, .009, -.01)):
        ys = np.linspace(lo_, .490 if bone == 'head' else .462, 40); A(tube([(s * (half(rows_, y) - out_ - .003), -y, z + (-.0012 if bone == 'head' else .0012) * math.sin(y * 210)) for y in ys], [.0070 if bone == 'head' else .0062] * 40, 7, 40), 'gum', bone, 'beast', H)
    A((lambda b: (b[0] * [.007, .013, .008], b[1]))(ball(1, 10, 6)), 'dark', 'head', 'beast', H @ move(s * .038, -.482, .030) @ turn('Z', s * 25))
# inside the mouth: a ribbed palate, a floor, a throat that closes in the dark and stretches with the jaw, and a tongue with a forked tip
def lining(rows_, side, y0, y1, bone, mat):
    Y, U = np.meshgrid(np.linspace(y0, y1, 44), np.linspace(-1, 1, 15), indexing='ij'); k = np.array(rows_); at_ = lambda i: np.interp(Y, k[:, 0], k[:, i]); wide = np.maximum(at_(1) - .011, .004)
    Z = at_(4) - at_(3) - .0022 - .0016 * np.abs(np.sin(Y * 105 + 1.2 * U ** 2)) * (1 - U ** 4) if side < 0 else at_(4) + at_(2) + .0020 + .0010 * np.sin(Y * 90) * (1 - U ** 2); v, f = grid(np.stack([U * wide, -Y, Z], -1)); n0 = np.cross(v[f[0][1]] - v[f[0][0]], v[f[0][2]] - v[f[0][0]]); A((v, f if n0[2] * side > 0 else [g[::-1] for g in f]), mat, bone, 'beast', H)
lining(top, -1, -.02, .492, 'head', 'gum'); lining(low, 1, -.02, .466, 'jaw', 'gum')
D_, A_ = np.meshgrid(np.linspace(0, 1, 10), np.linspace(0, 2 * math.pi, 33), indexing='ij'); k_ = np.sqrt(1 - (D_ * .985) ** 2); P = np.stack([.100 * k_ * np.cos(A_), -.090 + .125 * D_, -.036 + .020 * k_ * np.sin(A_)], -1); v, f = grid(P); n0 = np.cross(v[f[40][1]] - v[f[40][0]], v[f[40][2]] - v[f[40][0]]); mid_ = np.array([0, -.09, -.036]) - v[f[40][0]]; f = f if n0 @ mid_ > 0 else [g[::-1] for g in f]; jw = (.5 - .5 * np.sin(A_) * (1 - D_)).ravel()
A((v, f), 'throat', lambda q, w_=jw: {'head': 1 - w_, 'jaw': w_}, 'beast', H)
Y, U = np.meshgrid(np.linspace(-.01, .435, 40), np.linspace(-1, 1, 17), indexing='ij'); t_ = (Y + .01) / .445; wide = np.interp(t_, [0, .3, .7, .9, 1], [.050, .046, .034, .024, .017]); fork = np.clip((t_ - .86) / .14, 0, 1); X = U * wide + np.sign(U) * fork * .010 * (np.abs(U) < 2); X = np.where(np.abs(U) < .01, 0, X); arch = np.interp(t_, [0, .4, .8, 1], [.004, .010, .010, .016]); Z = -.040 + arch + .010 * np.sqrt(np.maximum(1 - U ** 2, 0)) - .006 * np.exp(-(U / .16) ** 2) * (1 - .4 * t_) - .012 * fork * np.exp(-(U / .20) ** 2)
P = np.stack([X, -Y - .010 * fork * np.abs(U) + .022 * fork * (np.abs(U) < .01), Z], -1); B.plate(put(H, P.reshape(-1, 3)).reshape(P.shape), 'tongue', 'jaw', 'beast', thick=.006, bevel=0)
nk = ramps([(-.42, 'head'), (-.24, 'neck'), (.02, 'chest')], 1); A(tube([put(H, V(0, .12, -.01)), (0, -.24, 1.94), (0, -.02, 1.78), (0, .10, 1.55)], [.115, .135, .20, .24], 20, 16), 'scale', nk, 'beast')

# ---- tail, legs, hands ------------------------------------------------------------------------------------------------------------------
TP = [(0, .16, 1.04), (0, .34, .84), (0, .58, .54), (0, .92, .27), (0, 1.32, .125), (.05, 1.72, .060), (.16, 2.02, .030)]
def tail_w(v): y = v[:, 1]; X = [.24, .46, .74, .84, 1.10, 1.22, 1.44]; return {b: np.interp(y, X, w) for b, w in (('hips', [1, 0, 0, 0, 0, 0, 0]), ('tail_1', [0, 1, .3, 0, 0, 0, 0]), ('tail_2', [0, 0, .7, 1, .3, 0, 0]), ('tail_3', [0, 0, 0, 0, .7, 1, 0]), ('tail_4', [0, 0, 0, 0, 0, 0, 1]))}
v, f = tube(TP, [.200, .180, .150, .112, .080, .048, .012], 18, 54); A((v, f), 'scale', tail_w, 'beast')
for t in np.linspace(.18, .93, 24): p = curve(TP, 101)[int(t * 100)]; r = np.interp(t, np.linspace(0, 1, 7), [.200, .180, .150, .112, .080, .048, .012]); h = .030 * (1.1 - t); A(box(.010, .062 * (1.15 - t), h, .003, taper=(.4, .35)), 'belly', (lambda q: lambda v: {b: np.full(len(v), x[0]) for b, x in tail_w(q[None]).items()})(p), 'beast', move(*(p + V(0, 0, r + h * .3))) @ turn('X', -28 * (1 - t)))
def claw(m, L, r, bone): P = curve([(0, 0, 0), (0, -L * .45, L * .10), (0, -L * .85, -L * .08), (0, -L, -L * .36)], 8); A(tube(P, [r, r * .85, r * .5, r * .06], 9, 8), 'claw', bone, 'beast', m)
n0 = len(B.parts)
A(tube([HI + V(0, 0, .04), (HI + KN) / 2 + V(.02, -.02, 0), KN], [.105, .100, .070], 16, 10), 'scale', 'thigh_l', 'beast'); A(tube([KN + V(0, 0, .03), KN * .6 + AN * .4 + V(0, .03, 0), AN], [.070, .068, .052], 16, 10), 'scale', 'shin_l', 'beast'); A(ball(.069, 16, 8), 'scale', 'shin_l', 'beast', move(*KN))
A(tube([AN + V(0, .02, .04), AN + V(0, -.04, -.10), AN + V(0, -.14, -.175)], [.054, .060, .062], 14, 8), 'scale', 'foot_l', 'beast')
for x, yaw, L in ((-.055, 14, .25), (0, 0, .29), (.055, -14, .25)): m = move(AN[0] + x * .8, AN[1] - .10, .062) @ turn('Z', yaw); A(tube([(0, .03, .01), (0, -L * .45, .012), (0, -L, -.016)], [.044, .040, .032], 12, 9), 'scale', 'foot_l', 'beast', m); claw(m @ move(0, -L + .012, -.010), .105, .024, 'foot_l')
claw(move(AN[0], AN[1] + .03, .075) @ turn('Z', 180), .08, .020, 'foot_l')
A(tube([SH + V(-.04, .02, -.06), (SH + EL) / 2, EL], [.055, .070, .062], 14, 8), 'scale', 'uarm_l', 'beast'); A(tube([EL, EL * .5 + WR * .5, WR], [.076, .070, .046], 14, 8), 'scale', 'farm_l', 'beast')
W = frame(WR, WR + (WR - EL) * [.6, 1, .7], (0, 0, 1)) @ turn('Z', 0)                                                                 # +Z runs along the hand, -Y is its back
A((lambda b: (b[0] * [.068, .040, .082], b[1]))(ball(1, 16, 10)), 'scale', 'hand_l', 'beast', W @ move(0, 0, .055))
for x, spread, L in ((-.048, -16, .130), (-.016, -5, .150), (.018, 6, .145), (.050, 18, .120)):
    m = W @ move(x, 0, .105) @ turn('Y', spread); A(tube([(0, 0, -.02), (0, -.012, L * .5), (0, .018, L)], [.026, .024, .018], 10, 8), 'scale', 'hand_l', 'beast', m); A(tube([(0, .014, L - .012), (0, .030, L + .045), (0, .066, L + .080), (0, .100, L + .088)], [.0165, .014, .008, .001], 8, 8), 'claw', 'hand_l', 'beast', m)
m = W @ move(-.060, .012, .035) @ turn('Y', -58); A(tube([(0, 0, -.01), (0, .004, .045), (0, .02, .085)], [.027, .023, .017], 10, 7), 'scale', 'hand_l', 'beast', m); A(tube([(0, .018, .075), (0, .034, .115), (0, .062, .142)], [.015, .011, .001], 8, 7), 'claw', 'hand_l', 'beast', m)
B.mirrored(n0, swap)

# ---- cloth -----------------------------------------------------------------------------------------------------------------------------------
ph = rng.uniform(0, 6.3, 8)
def folds(a, z, z1, z0):
    """Folds that begin at the shoulders and deepen towards the hem; sharp ridges, wide valleys."""
    t = np.clip((z1 - z) / (z1 - z0), 0, 1); w = np.sin(7 * a + ph[0] + .9 * np.sin(2.2 * t + ph[1])) * .5 + np.sin(11 * a + ph[2] - 1.4 * t) * .35 + np.sin(4 * a + ph[3]) * .45; return ((1.35 * np.abs(np.sin(5.5 * a + ph[0] + .8 * np.sin(2.2 * t + ph[1]))) ** .7 - .85) * .062 + np.sign(w) * np.abs(w) ** .8 * .040 + .012 * np.sin(23 * a + ph[4] + 3 * t)) * t ** .55
robe = curve([(2.02, .20, .20, .02), (1.92, .35, .31, .03), (1.74, .43, .37, .06), (1.50, .43, .39, .08), (1.24, .39, .37, .09), (1.16, .385, .365, .09), (1.05, .42, .40, .09), (.75, .50, .47, .10), (.42, .565, .54, .11), (.16, .60, .585, .12)], 160)
def rob(z, a, out=0.):
    z, a = np.broadcast_arrays(np.asarray(z, float), np.asarray(a, float)); q = -z; w, d, c = [np.interp(q, -robe[:, 0], robe[:, i]) for i in (1, 2, 3)]; pinch = .45 + .55 * np.clip(np.abs(z - 1.20) / .16, 0, 1); r = folds(a, z, 1.95, .16) * pinch + out; S, C = np.sin(a), -np.cos(a)
    back = np.clip(C, 0, 1) ** 5 * np.clip((1.02 - z) / .70, 0, 1); hump = .085 * np.exp(-((z - 1.74) / .19) ** 2) * np.clip(C, 0, 1) ** 1.5                          # the tail pushes it out behind; the hump of the back
    return np.stack([(w + r) * S * (1 - .10 * back), c + (d + r) * C + .27 * back + hump, z + .10 * back * np.clip((.60 - z) / .45, 0, 1)], -1)
def ragged(a, seed, deep): q = np.random.default_rng(seed); k = q.uniform(0, 6.3, 6); w = .5 + .22 * np.sin(5 * a + k[0]) + .18 * np.sin(13 * a + k[1]) + .14 * np.sin(29 * a + k[2]) + .12 * np.sin(47 * a + k[3]); return deep * np.clip(w, 0, 1.2) ** 1.6
n = 141; a = np.linspace(-math.pi, math.pi, n); T = np.linspace(0, 1, 40)[:, None]; hem = .13 + ragged(a, 3, .13); Z = 2.00 - (2.00 - hem) * T
def robe_w(v):
    z = v[:, 2]; side = np.clip(v[:, 0] / .20, -1, 1); fr = np.clip(-(v[:, 1] - .12) / .30, 0, 1); low_ = np.clip((.98 - z) / .55, 0, 1); leg = low_ * (.25 + .55 * fr); up = {b: np.interp(z, [1.06, 1.24, 1.34, 1.52, 1.64], w) for b, w in (('hips', [1, .5, 0, 0, 0]), ('spine', [0, .5, 1, .4, 0]), ('chest', [0, 0, 0, .6, 1]))}; bk = low_ * np.clip((v[:, 1] - .42) / .30, 0, 1) * .8; leg = leg * (1 - bk)
    up['hips'] = up['hips'] * (1 - leg - bk); down = np.clip((.62 - z) / .45, 0, 1) * .55; return up | {'tail_1': bk, 'thigh_l': leg * (1 - down) * (.5 + .5 * side), 'thigh_r': leg * (1 - down) * (.5 - .5 * side), 'shin_l': leg * down * (.5 + .5 * side), 'shin_r': leg * down * (.5 - .5 * side)}
P = rob(Z, a[None]); B.plate(P, 'sail', robe_w, 'cloth', thick=.014, bevel=0, flush=True)
for k in range(9):                                                                                                                       # patches, sewn on, each of another cloth
    a0, z0, w, h = [(.5, .72, .20, .24), (-.75, .55, .24, .20), (1.5, .85, .22, .26), (-1.7, .70, .20, .30), (-.25, 1.02 - .12, .15, .18), (2.4, .95, .22, .22), (-2.5, .62, .26, .22), (.95, 1.50, .15, .16), (-2.2, 1.55, .20, .18)][k]; U, S = np.meshgrid(np.linspace(-.5, .5, 9), np.linspace(-.5, .5, 9), indexing='xy'); tilt = rng.uniform(-.16, .16); jag = 1 + .05 * np.sin(11 * S + k) + .04 * np.sin(9 * U)
    P = rob(z0 + (S + tilt * U) * h, a0 + (U * jag - tilt * S) * w / .5, .009); B.plate(P, ('ochre', 'rust', 'sail2')[k % 3], robe_w, 'cloth', thick=.008, bevel=0, flush=True, away=(0, .08, P[..., 2].mean()))
    loop = np.vstack([P[0, ::2], P[2::2, -1], P[-1, -3::-2], P[-3:0:-2, 0]]); mid = P[4, 4]
    for q in loop: d = mid - q; d /= np.linalg.norm(d); A(tube([q - d * .012, q + d * .004 + (0, 0, 0), q + d * .020], .0019, 4, 3), 'twine', (lambda q: lambda v: {b: np.full(len(v), float(x[0])) for b, x in robe_w(q[None]).items()})(q), 'cloth')
# belt of knotted cloth, a lamp and two tubes of writing on it
bz = 1.185; ba = np.linspace(-math.pi, math.pi, 56, endpoint=False)
for k in range(2): A(ring(rob(bz + .022 * np.sin(9 * ba + k * math.pi), ba, .022 + .010 * np.cos(9 * ba + k * math.pi)), .023, 7), 'ochre', 'spine', 'cloth')
kn = rob(bz, .32, .045); A(ball(.052, 14, 8), 'ochre', 'spine', 'cloth', move(*kn))
for dx, L in ((.02, .42), (-.035, .34)): B.plate(np.stack([np.stack([kn[0] + dx * (1 + 1.5 * t) + np.linspace(-.032, .032, 5) * (1 + .3 * t), rob(bz - .02 - L * t, .32 + dx, .030)[1] + .010 * np.sin(np.linspace(-2, 2, 5) + 5 * t), np.full(5, bz - .02 - L * t)], -1) for t in np.linspace(0, 1, 10)]), 'ochre', lambda v: (lambda t: {'spine': 1 - t, 'thigh_l': t})(np.clip((1.15 - v[:, 2]) / .4, 0, .7)), 'cloth', thick=.008, bevel=0)
L_ = rob(bz, -.85, .10); lamp = move(L_[0], L_[1], .93); A(tube([L_ + V(0, .05, 0), L_, L_ - V(0, 0, .10)], .006, 6, 8), 'metal', 'hips', 'cloth'); A(lathe([(0, .0), (.052, .0), (.056, .02), (.044, .03)], 20, .004, 2, True), 'metal', 'hips', 'cloth', lamp); A(lathe([(.044, .115), (.058, .125), (.034, .158), (.012, .168), (0, .168)], 20, .004, 2, True), 'metal', 'hips', 'cloth', lamp); A(lathe([(.036, .028), (.041, .07), (.036, .117)], 18, 0, 1, True), 'flame', 'hips', 'glow', lamp)
for q in range(4): an = q * math.pi / 2 + .4; A(tube([(.047 * math.cos(an), .047 * math.sin(an), .02), (.053 * math.cos(an), .053 * math.sin(an), .07), (.047 * math.cos(an), .047 * math.sin(an), .122)], .0035, 6, 6), 'metal', 'hips', 'cloth', lamp)
for k in (0, 1): q = rob(1.10, 1.35 + .24 * k, .055); A(lathe([(0, -.17), (.030, -.17), (.030, .15), (.034, .15), (.034, .19), (0, .19)], 16, .004, 2, True), 'leather', 'hips', 'cloth', move(*q) @ turn('X', 10 + 8 * k) @ turn('Y', 8))

# sleeves: wide, hanging below the forearm
def sleeve():
    ax = curve([SH + V(-.20, .04, -.02), SH + V(-.03, .04, -.04), (SH + EL) / 2 + V(-.01, .03, -.01), EL + V(-.02, -.05, -.02), EL * .5 + WR * .5 + V(0, -.02, -.05), WR + V(0, .03, -.075)], 30); tn = np.gradient(ax, axis=0); tn = np.array([tn[max(0, i - 6):i + 7].mean(0) for i in range(30)]); tn /= np.linalg.norm(tn, axis=1)[:, None]; R = np.interp(np.linspace(0, 1, 30), [0, .2, .45, .62, .82, 1], [.10, .155, .150, .150, .185, .225]); m = 48; an = np.linspace(-math.pi, math.pi, m); rows = []
    for i in range(30):
        x = np.cross(tn[i], (0, 0, 1.)); x /= np.linalg.norm(x); y = np.cross(x, tn[i]); t = i / 29; w = 1 + (.10 * np.sin(5 * an + ph[5] + 2 * t) + .07 * np.sin(9 * an + ph[6] - 3 * t)) * (.35 + t) + .06 * math.sin(16 * t) * math.exp(-((t - .55) / .16) ** 2); hang = np.clip(-np.sin(an), 0, 1) ** 1.5 * .42 * max(0, t - .5); rows.append(ax[i] + (R[i] * (w * .5 + .5 * w) * np.cos(an))[:, None] * x * .86 + (R[i] * w * np.sin(an) * (1 + hang))[:, None] * y + tn[i] * (ragged(an, 5, .05) * (t == 1))[:, None])
    B.plate(np.array(rows), 'sail', lambda v: (lambda e, c: {'chest': c, 'uarm_l': (1 - c) * (1 - e), 'farm_l': (1 - c) * e})(np.clip((SH[2] - .30 - v[:, 2] - .55 * (v[:, 1] + .02)) / .16, 0, 1), np.clip((SH[0] - .02 - v[:, 0]) / .12, 0, 1)), 'cloth', thick=.013, bevel=0)
n0 = len(B.parts); sleeve(); B.mirrored(n0, swap)

# the cowl: a tunnel from the hump over the head, its rim turned outwards, and a torn cape below it
path = curve([(0, .32, 1.86), (0, .18, 2.09), (0, -.08, 2.21), (0, -.36, 2.20), (0, -.62, 2.115), (0, -.74, 2.045)], 34); half_w = np.interp(np.linspace(0, 1, 34), [0, .25, .5, .75, .92, 1], [.31, .31, .285, .265, .245, .250]); drop = np.interp(np.linspace(0, 1, 34), [0, .25, .5, .75, .92, 1], [.10, .26, .40, .42, .38, .35]); an = np.linspace(-1, 1, 45); rows = []
for i, p in enumerate(path):
    t = i / 33; q = an * math.pi * .62; w = half_w[i] * np.sin(q) / 1.0 * (1 + .03 * np.sin(8 * an + 6 * t)); z = p[2] - drop[i] * (1 - np.cos(q)) / 1.37 + .012 * np.sin(14 * t + 5 * an) * (1 - .5 * abs(t - .5)) - .020 * np.exp(-(an / .10) ** 2) * np.sin(math.pi * t) + .018 * np.exp(-(an / .05) ** 2); y = p[1] + .16 * np.abs(an) ** 2 * t + .014 * np.sin(9 * an + 11 * t); rows.append(np.stack([w, y, z], -1))
hood = np.array(rows); hw = ramps([(-.44, 'head'), (-.16, 'neck'), (.10, 'chest')], 1); B.plate(hood, 'sail', hw, 'cloth', thick=.016, bevel=0); A(tube(hood[-1], .013, 8, 44), 'sail', hw, 'cloth')
T, U = np.meshgrid(np.linspace(0, 1, 16), np.linspace(-math.pi, math.pi, 97), indexing='ij'); g_ = 1 - np.cos(U); tear = ragged(U, 9, .13); Z = 2.02 - T * (.36 + .06 * np.sin(3 * U + 1) - tear); wide = np.interp(2.02 - Z, [0, .08, .2, .36], [.21, .40, .60, .665]); deep_ = np.interp(2.02 - Z, [0, .08, .2, .36], [.225, .34, .43, .475]); rf = (.020 * np.sin(9 * U + ph[7]) + .013 * np.sin(17 * U)) * T
P = np.stack([(wide + rf) * np.sin(U), .03 - (deep_ + rf) * np.cos(U) + .10 * np.clip(-np.cos(U), 0, 1) ** 1.5 * T, Z], -1); cape_w = lambda v: (lambda c: {'chest': 1 - np.abs(c), 'uarm_l': np.clip(c, 0, 1), 'uarm_r': np.clip(-c, 0, 1)})(np.clip((np.abs(v[:, 0]) - .30) / .26, 0, .85) * np.sign(v[:, 0])); B.plate(P, 'sail2', cape_w, 'cloth', thick=.014, bevel=0, flush=True)
A(lathe([(0, -.008), (.040, -.008), (.044, .004), (.030, .012), (0, .016)], 20, .003, 2, True), 'metal', 'chest', 'cloth', move(0, -.375, 1.80) @ turn('X', 72))                                                          # a clasp

if 'count' in ARG:
    import collections; c = collections.Counter()
    for q in B.parts: c[q['atlas'], q['mat']] += sum(len(g) - 2 for g in q['f'])
    [print(*x) for x in c.most_common()]; print('all', B.triangles()); sys.exit()
bpy.ops.wm.read_factory_settings(use_empty=True)
TIP = tuple(put(H, V(0, -.50, -.025)))
LOOKS |= {'sail': dict(kind='cloth', tone='3f4557', alt='2c3040', pale='77788a'), 'sail2': dict(kind='cloth', tone='565a63', alt='3c3f48', pale='8c8c90'), 'ochre': dict(kind='cloth', tone='8a6a35', alt='624a26', pale='b59a63'), 'rust': dict(kind='cloth', tone='6d3b2a', alt='4a281d', pale='9a6f58'), 'twine': dict(kind='soft', tone='a08c62', alt='7a6946', rough=.85),
          'scale': dict(kind='scale', tone='4b5a63', alt='6f7f80', band='2b363e', size=78, fine=TIP, grime=.45), 'belly': dict(kind='scale', tone='a39a78', alt='857b5e', band='6a6450', size=78, fine=TIP, grime=.6), 'tooth': dict(kind='soft', tone='c9bb94', alt='a08c60', rough=.35), 'claw': dict(kind='soft', tone='2a2622', alt='4a4036', rough=.34), 'tongue': dict(kind='soft', tone='7a4a56', alt='553242', rough=.30), 'gum': dict(kind='soft', tone='8a4a48', alt='5f2f33', rough=.28), 'throat': dict(kind='soft', tone='2e0f12', alt='190809', rough=.45), 'dark': dict(kind='soft', tone='0b0908', alt='060505', rough=.6), 'metal': dict(kind='metal', tone='5a5346', alt='3b362d', bright='a89c80', rough=.45, rust=.4)}
mats = {k: surface(k, q, .75 if q['kind'] == 'cloth' else .45) for k, q in LOOKS.items()}; mats['eye'] = glow('pilgrim_eye', 'e0a81c', .55, 'c98f14'); mats['rim'] = glow('pilgrim_rim', '4a2806', .1, '3a2006'); mats['ball'] = glow('pilgrim_ball', '0b0805', 0., '1a120a'); mats['glint'] = glow('pilgrim_glint', 'fff3da', .9, 'fff3da');
mats['slit'] = glow('pilgrim_slit', '050403', 0., '050403'); mats['flame'] = glow('pilgrim_lamp', 'ff9a3c', 2.2, '6a3a10')
for k in ('eye', 'rim', 'ball', 'slit'): mats[k].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .06
arm = rig(NAME, JOINTS); made = build(B, mats, arm); print(NAME, 'triangles', {k: len(o.data.polygons) for k, o in made.items()}, sum(len(o.data.polygons) for o in made.values()), 'bones', len(JOINTS)); P = np.vstack([q['v'] for q in B.parts]); print('from', P.min(0).round(2), 'to', P.max(0).round(2))
def heads():
    M.show({'jaw': (26, 0, 0), 'head': (-4, 0, 0)}, {}, FLAT); shoot(f'{NAME}-gape', (0, -.75, 1.90), 0, 1.15, 1.93, (560, 640), 60, 28); shoot(f'{NAME}-gape3', (0, -.72, 1.90), -42, 1.05, 1.95, (560, 640), 60, 28); shoot(f'{NAME}-eye', (.10, -.55, 1.97), 14, .50, 1.98, (560, 640), 60, 28); M.show({}, {}, FLAT)
def views():
    for n, d in (('front', 0), ('three', -38), ('left', 90), ('back', 180)): shoot(f'{NAME}-{n}', (0, .15, 1.15), d, 5.4, 1.6, samples=16)
    heads()
    shoot(f'{NAME}-face', (0, -.62, 1.93), -34, 1.45, 1.86, samples=24); shoot(f'{NAME}-hand', (.55, -.45, 1.10), 34, 1.3, 1.3, samples=16)

# ---- motions -----------------------------------------------------------------------------------------------------------------------------------
M = Mover(arm, JOINTS); S = lambda t, k=1, o=0.: math.sin(2 * math.pi * (k * t + o)); C = lambda t, k=1, o=0.: math.cos(2 * math.pi * (k * t + o)); O = (0, 0, 0); FLAT = {'l': (O, O), 'r': (O, O)}; pulse = lambda t, at, w: math.exp(-((((t - at + .5) % 1) - .5) / w) ** 2)
def tail(t, a, k=1, lag=.12, lift=0.): return {f'tail_{i + 1}': (lift * (1 - .2 * i), 0, a * (1 + .35 * i) * S(t, k, -lag * i)) for i in range(4)}
def idle(t): b = S(t, 2); return {'hips': (0, 1.0 * S(t), 1.2 * S(t, 1, .1)), 'spine': (-1.1 * b, -1.0 * S(t), 0), 'chest': (-1.4 * S(t, 2, -.05), 0, 0), 'neck': (1.5 * S(t, 2, -.12) + 2 * S(t, 1, .3), 0, 6 * S(t, 1, -.1)), 'head': (1.5 * S(t, 2, -.2) - 5 * pulse(t, .45, .03), 3 * S(t, 1, .2), 8 * S(t, 1, -.05) + 3 * S(t, 3)), 'jaw': (1.5 + 1.5 * b + 7 * pulse(t, .46, .03), 0, 0), 'uarm_l': (1.5 * b, -1.2 * b, 0), 'uarm_r': (1.5 * S(t, 2, -.06), 1.2 * b, 0), 'farm_l': (-2 - 3 * S(t, 2, -.18), 0, 3 * S(t)), 'farm_r': (-2 - 3 * S(t, 2, -.22), 0, 3 * S(t, 1, .3)), 'hand_l': (5 * S(t, 2, -.3), 0, 4 * S(t, 3)), 'hand_r': (5 * S(t, 2, -.35), 0, 4 * S(t, 3, .4))} | tail(t, 5), {'hips': (.018 * S(t), 0, -.022 - .010 * b)}, FLAT
def tread(t):
    t %= 1; on = .60; L = .30
    if t < on: return (0, -L + 2 * L * t / on, 0), key(t / on, (0, -8), (.16, 0), (.68, 0), (1, 24))
    u = (t - on) / (1 - on); e = u * u * (3 - 2 * u); return (0, L - 2 * L * e, .15 * math.sin(math.pi * u)), key(u, (0, 24), (.4, 26), (1, -8))
def step(t): p, a_ = tread(t); d = math.radians(a_); return (p[0], p[1], p[2] + max(.46 * math.sin(d), -.12 * math.sin(d), 0) - .22 * (1 - math.cos(d))), (a_, 0, 0)
def walk(t): s = S(t, 1, .06); c = C(t); return {'hips': (5, 3 * s, 8 * c), 'spine': (4, -2 * s, -6 * c), 'chest': (3 + 1.5 * C(t, 2), -2 * s, -7 * C(t, 1, -.04)), 'neck': (-4 - 2.5 * C(t, 2, -.08), 0, 3 * c), 'head': (-6 + 3 * C(t, 2, -.16), 0, 3 * C(t, 1, -.05)), 'jaw': (2 + 1.5 * C(t, 2, -.2), 0, 0), 'uarm_l': (12 * C(t, 1, -.05), 0, 0), 'uarm_r': (-12 * C(t, 1, -.05), 0, 0), 'farm_l': (-6 + 7 * C(t, 1, -.14), 0, 0), 'farm_r': (-6 - 7 * C(t, 1, -.14), 0, 0), 'hand_l': (8 * C(t, 1, -.22), 0, 0), 'hand_r': (-8 * C(t, 1, -.22), 0, 0)} | tail(t, 11, 1, .14), {'hips': (.035 * s, 0, -.060 - .022 * C(t, 2, -.12))}, {'l': step(t), 'r': step(t + .5)}
def attack(t):
    """He rears, both sleeves fly up, and the claws rake down across each other while the head snaps out of the hood."""
    k = lambda *r: key(t, *r); return {'hips': k((0, O), (.30, (-7, 0, -8)), (.50, (14, 0, 10)), (.68, (10, 0, 8)), (1, O)), 'spine': k((0, O), (.31, (-8, 0, -8)), (.51, (14, 0, 10)), (.68, (10, 0, 7)), (1, O)), 'chest': k((0, O), (.32, (-10, 0, -10)), (.52, (12, 0, 12)), (.70, (9, 0, 8)), (1, O)), 'neck': k((0, O), (.32, (-10, 0, 8)), (.50, (4, 0, -10)), (1, O)), 'head': k((0, O), (.33, (6, 0, 8)), (.50, (-28, 0, -12)), (.68, (-20, 0, -8)), (1, O)), 'jaw': k((0, O), (.30, (10, 0, 0)), (.44, (34, 0, 0)), (.56, (6, 0, 0)), (.70, (14, 0, 0)), (1, O)),
        'uarm_r': k((0, O), (.32, (-120, 22, 0)), (.48, (-42, -10, 24)), (.60, (-14, -8, 26)), (1, O)), 'farm_r': k((0, O), (.34, (-30, 0, 0)), (.48, (16, 0, 0)), (.64, (10, 0, 0)), (1, O)), 'hand_r': k((0, O), (.36, (-40, 0, 0)), (.50, (32, 0, 0)), (.66, (22, 0, 0)), (1, O)), 'uarm_l': k((0, O), (.38, (-104, -20, 0)), (.56, (-34, 10, -22)), (.68, (-10, 8, -22)), (1, O)), 'farm_l': k((0, O), (.40, (-30, 0, 0)), (.56, (14, 0, 0)), (.72, (8, 0, 0)), (1, O)), 'hand_l': k((0, O), (.42, (-38, 0, 0)), (.58, (30, 0, 0)), (.74, (18, 0, 0)), (1, O))} | {f'tail_{i + 1}': k((0, O), (.32 + .03 * i, (0, 0, 13)), (.54 + .03 * i, (0, 0, -16)), (1, O)) for i in range(4)}, {'hips': k((0, (0, 0, -.02)), (.30, (0, .10, -.05)), (.50, (0, -.20, -.12)), (.68, (0, -.17, -.10)), (1, (0, 0, -.02)))}, {'l': FLAT['l'], 'r': ((0, k((0, 0), (.32, 0), (.48, -.30), (.78, -.30), (.94, 0), (1, 0)), k((0, 0), (.32, 0), (.40, .10), (.48, 0), (.78, 0), (.86, .08), (.94, 0), (1, 0))), O)}
def hit(t): k = lambda *r: key(t, *r); return {'hips': k((0, O), (.24, (-5, 0, 6)), (1, O)), 'spine': k((0, O), (.25, (-10, 4, 8)), (.6, (3, 0, 0)), (1, O)), 'chest': k((0, O), (.27, (-10, 4, 10)), (.62, (4, 0, -2)), (1, O)), 'neck': k((0, O), (.24, (10, 0, 8)), (.6, (-3, 0, 0)), (1, O)), 'head': k((0, O), (.20, (12, 0, -8)), (.42, (-14, 8, 16)), (.74, (4, 0, 0)), (1, O)), 'jaw': k((0, O), (.26, (24, 0, 0)), (.6, (4, 0, 0)), (1, O)), 'uarm_l': k((0, O), (.30, (-34, -10, 0)), (1, O)), 'uarm_r': k((0, O), (.34, (-28, 10, 0)), (1, O)), 'farm_l': k((0, O), (.36, (-26, 0, 0)), (1, O)), 'farm_r': k((0, O), (.38, (-24, 0, 0)), (1, O))} | {f'tail_{i + 1}': k((0, O), (.3 + .06 * i, (0, 0, -13)), (1, O)) for i in range(4)}, {'hips': k((0, (0, 0, -.02)), (.25, (0, .08, -.06)), (1, (0, 0, -.02)))}, FLAT
def death(t):
    """His knees give, he sits back on his tail for a moment and goes over on his side within the cloth."""
    k = lambda *r: key(t, *r); q = {'hips': k((0, O), (.14, (-6, 0, 4)), (.40, (14, 4, 4)), (.52, (16, 10, 4)), (.80, (20, 84, 6)), (.87, (20, 79, 6)), (1, (20, 82, 6))), 'spine': k((0, O), (.15, (-9, 0, 4)), (.42, (12, 0, 0)), (.80, (8, 4, 0)), (1, (8, 5, 0))), 'chest': k((0, O), (.16, (-9, 0, 5)), (.44, (10, 0, 0)), (.80, (8, 4, 0)), (1, (8, 5, 0))), 'neck': k((0, O), (.18, (-10, 0, 0)), (.46, (14, 0, 0)), (.82, (2, 8, 0)), (1, (4, 10, 0))), 'head': k((0, O), (.18, (-14, 0, 8)), (.46, (16, 0, 0)), (.82, (-4, 8, 8)), (.90, (0, 6, 8)), (1, (0, 9, 8))), 'jaw': k((0, O), (.18, (26, 0, 0)), (.5, (6, 0, 0)), (.84, (16, 0, 0)), (1, (12, 0, 0)))}
    for s, x in ((1, 'l'), (-1, 'r')): q |= {f'uarm_{x}': k((0, O), (.18, (-30, -s * 10, 0)), (.46, (-4, 0, 0)), (.82, (-26, 0, 0)), (1, (-22, 0, 0))), f'farm_{x}': k((0, O), (.2, (-26, 0, 0)), (.5, (-10, 0, 0)), (.86, (-8, 0, 0)), (1, (-4, 0, 0))), f'thigh_{x}': k((0, (-4, 0, 0)), (.14, (-6, 0, 0)), (.42, (-52, 0, 0)), (.82, (-40, 0, 0)), (1, (-36, 0, 0))), f'shin_{x}': k((0, (6, 0, 0)), (.14, (10, 0, 0)), (.42, (74, 0, 0)), (.82, (52, 0, 0)), (1, (48, 0, 0))), f'foot_{x}': k((0, (-2, 0, 0)), (.42, (-34, 0, 0)), (.82, (-10, 0, 0)), (1, (-6, 0, 0)))}
    return q | {f'tail_{i + 1}': k((0, O), (.40, (3 - 1 * i, 0, 8)), (.82 + .03 * i, (-2, 0, 10)), (1, (-2, 0, 10))) for i in range(4)}, {'hips': k((0, O), (.42, (0, .06, 0)), (1, (-.10, .04, 0)))}, None
def lowest():
    d = bpy.context.evaluated_depsgraph_get(); r = 9.
    for o in made.values(): me = o.evaluated_get(d).data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); r = min(r, float(v[2::3].min()))
    return r
def level(pose):
    """The tail stays along the ground however the hips tip."""
    def f(t): q, shift, feet = pose(t); a, b = q.get('hips', O), q.get('tail_1', O); return q | {'tail_1': (b[0] - a[0], b[1], b[2] - .5 * a[2])}, shift, feet
    return f
idle, walk, attack, hit, death = map(level, (idle, walk, attack, hit, death))
CLIPS = {'idle': (150, idle), 'armed': (150, idle), 'walk': (34, walk), 'attack': (32, attack), 'hit': (20, hit), 'death': (50, M.grounded(death, lowest))}
for k_ in ('walk', 'attack', 'hit'): CLIPS[k_] = (CLIPS[k_][0], M.grounded(CLIPS[k_][1], lowest, 2))
if 'look' in ARG: daylight(); views()
if 'head' in ARG: daylight(); heads()
if 'move' in ARG:
    daylight()
    for name, shots in {'walk': (0, .3, .6), 'attack': (.32, .5), 'hit': (.27,), 'death': (.42, .7, 1)}.items():
        for t in shots: M.show(*CLIPS[name][1](t)); print(name, t, 'lowest %.3f' % lowest(), flush=True); shoot(f'{NAME}-m-{name}{round(t * 100)}', (0, .2, 1.0), -55, 6.4, 1.7, (340, 380), 50, 6)
if 'bake' in ARG:
    bake([made[k] for k in made if k != 'glow'], 2048, 6)
    for name, (n, pose) in CLIPS.items(): M.clip(name, n, pose)
    save(arm, list(made.values()), NAME); daylight(); views()
