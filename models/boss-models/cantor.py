"""The Cantor: something that grew through a ruined organ and learned to speak with it. Our own design.
A great fired mask with a hinged jaw, four lesser ones on stalks, bellows for lungs, pipes for a crown, roots for feet.
cantor.py look|move|bake"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boss_kit import *
OLD = ('idle', 'armed', 'walk', 'attack', 'hit', 'death')   # the motions the game asks for
ARG = sys.argv[sys.argv.index('--') + 1:]; NAME = 'cantor'; rng = np.random.default_rng(11); B = Body(NAME); A = B.add
HEAD = V(0, -.74, 2.30); S_ = 1.22
JOINTS = {'root': (None, V(0, 0, .30)), 'neck_1': ('root', V(0, -.20, 1.42)), 'neck_2': ('neck_1', V(0, -.36, 1.86)), 'head': ('neck_2', HEAD)}
def under(b, v, z0, z1, a='root'): t = np.clip((v[:, 2] - z0) / (z1 - z0), 0, 1); return {a: 1 - t, b: t}

# ---- a mask ---------------------------------------------------------------------------------------------------------------
g = lambda x, c, s: np.exp(-((x - c) / s) ** 2)
wid = lambda z: .255 * (1 - .30 * np.clip((-.02 - z) / .34, 0, 1) ** 1.5) * (1 - .10 * np.clip((z - .12) / .26, 0, 1) ** 2)
def face(x, z, old=0.):
    """How far the clay stands forward at a place of the mask; the mask is .5 wide and .72 high."""
    a = np.abs(x); y = .20 * (1 - np.clip(a / (wid(z) * 1.028), 0, 1) ** 2.5) ** .62 * (1 - np.clip(np.abs(z) / .385, 0, 1) ** 3.0) ** .55
    y = y + .030 * g(z, .165 + .16 * a, .030) * g(a, .095, .085) - .052 * g(a, .098, .050) * g(z, .083, .036) - .012 * g(x, 0, .035) * g(z, .155, .030)      # brow, sockets
    down = np.clip((.15 - z) / .235, 0, 1); y = y + (.012 + .078 * down ** 1.25) * g(x, 0, .017 + .017 * down) * np.clip((z + .098) / .016, 0, 1) * np.clip((.19 - z) / .05, 0, 1) + .022 * g(a, .034, .015) * g(z, -.078, .017)     # nose
    y = y + .020 * g(a, .150, .050) * g(z, .005, .050) - (.016 + .012 * old) * g(a, .135, .040) * g(z, -.125, .065) - .010 * g(a - .055 - .30 * np.clip(-.06 - z, 0, .2), 0, .010) * g(z, -.120, .045)                             # cheeks, the furrow beside the mouth
    y = y + .020 * g(z, -.158 + .010 * g(x, 0, .012) - .10 * a ** 1.4, .011) * g(a, 0, .062) + .022 * g(z, -.200 + .5 * a ** 2, .013) * g(a, 0, .052) - .012 * g(z, -.232, .016) * g(a, 0, .06) + .032 * g(z, -.292, .042) * g(a, 0, .055)     # lips and chin
    for k, zz in enumerate((.225, .252, .279)): y = y - (.0035 + .003 * old) * g(z, zz + .10 * a ** 1.6, .0045) * g(a, 0, .11)                                    # lines of the forehead
    for k in range(3): y = y - .003 * g(z, .060 - .020 * k + (.5 - .35 * k) * (a - .15), .0035) * g(a, .175, .020)
    return y
MOUTH = -.180; jaw_edge = lambda z: .078 + .020 * np.clip((MOUTH - z) / .20, 0, 1)
def mask(m, s, head, jaw, lids, mat, dens, old=0., crown=True):
    """m puts the middle of the mask; its looks go along -Y."""
    m = m @ np.diag([s, s, s, 1.]); fine = dens
    def sheet(X, Z): return np.stack([X, -face(X, Z, old), Z], -1)
    def piece(X, Z, bone): P = put(m, sheet(X, Z).reshape(-1, 3)).reshape(*X.shape, 3); B.plate(P, mat, bone, 'faces', thick=.022, bevel=.0035 * s, flush=True)
    U, T = np.meshgrid(np.linspace(-1, 1, int(74 * fine)), np.linspace(0, 1, int(78 * fine)), indexing='xy'); Z = MOUTH + .003 + (.372 - MOUTH) * T; X = U * (wid(Z) * (1 - np.clip(np.abs(Z) / .385, 0, 1) ** 4) ** .5); piece(X, Z, head)
    for d in (1, -1):
        U, T = np.meshgrid(np.linspace(0, 1, int(24 * fine)), np.linspace(0, 1, int(26 * fine)), indexing='xy'); Z = MOUTH - .003 - .150 * T; outer = wid(Z) * (1 - np.clip(np.abs(Z) / .385, 0, 1) ** 4) ** .5; a = jaw_edge(Z) + .005; piece(d * (a + (outer - a) * U), Z, head)
    U, T = np.meshgrid(np.linspace(-1, 1, int(36 * fine)), np.linspace(0, 1, int(34 * fine)), indexing='xy'); Z = MOUTH - .006 - .172 * T; piece(U * jaw_edge(Z) * (1 - .30 * np.clip((T - .75) / .25, 0, 1) ** 2), Z, jaw)
    for d in (1, -1):                                                                                                                       # eyes of dark glass, lids of clay
        c = m @ move(d * .098, -.128, .083); n = 28 if fine > .7 else 16; A(lathe([(.040 * math.sin(t), .040 * math.cos(t)) if t < 3.1 else (0, -.04) for t in np.linspace(.62, math.pi, 10)] , n, 0, 1, True), 'glass', head, 'glow', c @ turn('X', 90)); A(lathe([(.040 * math.sin(t), .040 * math.cos(t)) for t in np.linspace(.62, .24, 4)], n, 0, 1, True), 'iris', head, 'glow', c @ turn('X', 90)); A(lathe([(.0095, .0389), (0, .0402)], n, 0, 1, True), 'glass', head, 'glow', c @ turn('X', 90))
        for up in (1, 0):
            E, P = np.meshgrid(np.radians(np.linspace(-82, 82, 14)), np.radians(np.linspace(20 if up else -66, 80 if up else -24, 5)), indexing='xy'); P = P - (.26 if up else -.22) * (E / 1.4) ** 2; r = .0455; Q = np.stack([r * np.cos(P) * np.sin(E), -r * np.cos(P) * np.cos(E), r * np.sin(P)], -1); B.plate(put(c, Q.reshape(-1, 3)).reshape(Q.shape), mat, lids if up else head, 'faces', thick=.006 * s, bevel=.0015 * s)
    # behind the clay: the box of the voice, reeds for teeth, a cap over the back
    A(box(.150, .10, .012, .004), 'brass', head, 'faces', m @ move(0, -.075, MOUTH + .016)); A(box(.130, .085, .012, .004), 'brass', jaw, 'faces', m @ move(0, -.080, MOUTH - .040))
    for k in range(9):
        x = (k - 4) * .0155; y = -face(np.array(x), np.array(MOUTH)) + .034; A(box(.0115, .007, .030, .0022, taper=(.9, .8)), 'bonekey', head, 'faces', m @ move(x, y, MOUTH + .004) @ turn('X', 180)); A(box(.0115, .007, .026, .0022, taper=(.9, .8)), 'bonekey', jaw, 'faces', m @ move(x, y + .002, MOUTH - .020))
    A(box(.19, .02, .17, .01), 'soot', head, 'faces', m @ move(0, -.030, MOUTH - .02))
    cap = Loft([(-.300, .10, .055, .015, 2.2), (-.17, .185, .115, .02, 2.3), (.05, .243, .165, .02, 2.3), (.24, .20, .130, .015, 2.2), (.345, .09, .050, .0, 2.0)]); v, f = grid(cap.skin(-.300, .345, 14, 30), True); f += [tuple(range(30))[::-1], tuple(range(len(v) - 30, len(v)))]; A((v * [1, .92, 1] + [0, .045, 0], f), 'iron', head, 'faces', m)
    if crown:
        for a in np.linspace(-78, 78, 13):                                                                                                # small pipes standing round the brow like a crown
            q = math.radians(a); L = .20 + .11 * math.cos(q * 1.15) + .02 * (round(a) % 2); A(lathe([(.012, 0), (.021, .05), (.021, L), (.0165, L), (.0165, L - .03), (0, L - .03)], 12, .002, 1, True), 'brass', head, 'faces', m @ move(.215 * math.sin(q), .03, .150 + .185 * math.cos(q)) @ turn('Y', a * .62))
        P = np.stack([np.stack([(.222 + .012 * k) * np.sin(q), np.full(30, -.035 + .11 * k), .150 + (.192 + .012 * k) * np.cos(q)], -1) for k in (0, .5, 1) for q in [np.radians(np.linspace(-84, 84, 30))]]); B.plate(put(m, P.reshape(-1, 3)).reshape(P.shape), 'brass', head, 'faces', thick=.010 * s, bevel=.003 * s, bolts='b', step=.045 * s, boltr=.006 * s, inset=.012 * s)

MM = move(*(HEAD + V(0, -.10, .20))) @ turn('X', 7); JOINTS['jaw'] = ('head', put(MM, V(0, .02, MOUTH) * S_)); JOINTS['lids'] = ('head', put(MM, V(0, -.128, .083) * S_)); mask(MM, S_, 'head', 'jaw', 'lids', 'glaze', .84)
CHOIR = [('a', V(.80, -.66, 2.02), .62, -20, 4), ('b', V(-.84, -.60, 2.10), .62, 22, -5), ('c', V(.60, -.84, 1.38), .46, -14, -8), ('d', V(-.56, -.86, 1.34), .46, 12, 10)]
for n, at, s, yaw, roll in CHOIR:
    m = move(*at) @ turn('Z', -yaw) @ turn('Y', roll) @ turn('X', 5); base = V(np.sign(at[0]) * (.52 if s > .5 else .40), -.30, 1.30 if s > .5 else 1.05); back = put(m, V(0, .06, -.02) * s)
    JOINTS[f'stalk_{n}'] = ('root', base); JOINTS[f'mask_{n}'] = (f'stalk_{n}', back); JOINTS[f'jaw_{n}'] = (f'mask_{n}', put(m, V(0, .02, MOUTH) * s)); JOINTS[f'lids_{n}'] = (f'mask_{n}', put(m, V(0, -.128, .083) * s)); mask(m, s, f'mask_{n}', f'jaw_{n}', f'lids_{n}', 'glaze', .46, .8, False)
    path = [base + V(0, .06, -.16), base + V(np.sign(at[0]) * .10, -.10, .16), (base * .35 + back * .65) + V(np.sign(at[0]) * .10, .12, -.10), back + V(0, .04, 0)]; L = np.linalg.norm(back - base)
    w = lambda v, b=base, k=back, n=n: (lambda t: {'root': np.clip(1 - 4 * t, 0, 1), f'stalk_{n}': np.clip(np.minimum(4 * t, (1 - t) * 5), 0, 1), f'mask_{n}': np.clip(1 - (1 - t) * 5, 0, 1)})(np.clip(((v - b) @ (k - b)) / ((k - b) @ (k - b)), 0, 1))
    A(tube(path, .034 * s / .6, 8, None, 14, .24), 'brass', w, 'case')
    for k in range(2): o = rng.normal(size=3) * .035; A(tube([p + o * (1.6 - .4 * i) + rng.normal(size=3) * .014 for i, p in enumerate(path)], [.018, .015, .013, .010], 6, 12), 'root', w, 'case')
# ---- the neck: a braid of roots and wind-pipes -------------------------------------------------------------------------------------
spine = curve([(0, -.06, 1.20), (0, -.20, 1.46), (0, -.36, 1.86), (0, -.56, 2.16), (0, -.72, 2.42)], 30); nw = lambda v: {b: np.interp(v[:, 2], [1.36, 1.54, 1.80, 1.98, 2.20, 2.36], y) for b, y in (('root', [1, 0, 0, 0, 0, 0]), ('neck_1', [0, 1, 1, 0, 0, 0]), ('neck_2', [0, 0, 0, 1, 1, 0]), ('head', [0, 0, 0, 0, 0, 1]))}
for k in range(9):
    t = np.linspace(0, 1, 30); a = k * 2 * math.pi / 9 + t * 4.2; r = .150 - .055 * t; A(tube(spine + np.stack([r * np.cos(a), r * np.sin(a) * .8, .25 * r * np.sin(a)], -1), [.058, .050, .044] if k % 3 else [.040, .036, .034], 9, 26, 20 if k % 3 == 0 else 0, .22, lobes=0 if k % 3 == 0 else 3), 'brass' if k % 3 == 0 else 'root', nw, 'case')
A(tube(spine, .105, 14, 26), 'leather', nw, 'case')

# ---- the case --------------------------------------------------------------------------------------------------------------------
def block(w, d, h, at, mat='lacquer', bevel=.02, taper=None, bone='root', atlas='case'): A(box(w, d, h, bevel, 2, taper), mat, bone, atlas, move(*at))
block(1.62, 1.16, .16, (0, .10, .08)); block(1.50, 1.04, .10, (0, .10, .20)); block(1.34, .90, .92, (0, .10, .70), taper=(.94, .92)); block(1.46, 1.00, .07, (0, .10, 1.19)); block(1.36, .92, .06, (0, .10, 1.25))
for s in (1, -1):
    for x in (.62, .20): A(lathe([(.075, .25), (.075, .31), (.050, .34), (.044, .62), (.052, .90), (.044, 1.06), (.072, 1.10), (.072, 1.16)], 24, .010, 2, True), 'brass', 'root', 'case', move(s * x, -.375, 0))
    B.plate(np.stack([np.stack([np.full(8, s * .675 - s * .03 * t), np.linspace(-.26, .46, 8), np.full(8, .30 + .80 * t)], -1) for t in np.linspace(0, 1, 5)]), 'lacquer', 'root', 'case', thick=.03, bevel=.012, trim=.012, trimmat='brass')
A(box(1.16, .02, .74, .004), 'soot', 'root', 'case', move(0, -.352, .70))
for i, x in enumerate(np.linspace(-.11, .11, 5)): A(tube([(x, -.40, .36), (x * 1.3, -.42, .70), (x, -.40, 1.06)], .010, 8, 10), 'brass', 'root', 'case')
for s in (1, -1):                                                                                                                        # carved leaves of the front, broken by roots
    for k in range(3):
        c = V(s * .41, -.385, .44 + .24 * k); A(ring([c + [.135 * math.cos(a), 0, .095 * math.sin(a)] for a in np.linspace(0, 2 * math.pi, 28, endpoint=False)], .012, 6), 'brass', 'root', 'case')
        for a in range(0, 360, 60): q = math.radians(a); A((lambda q_: (q_[0] * [.030, .012, .055], q_[1]))(ball(1, 10, 6)), 'brass', 'root', 'case', move(*(c + [.066 * math.sin(q), 0, .048 * math.cos(q)])) @ turn('Y', a))
keyw = .0335                                                                                                                              # the keys, worn and some gone, like a row of teeth
A(box(1.18, .30, .05, .012), 'lacquer', 'root', 'case', move(0, -.50, .965)); 
for s in (1, -1): A(tube([(s * .52, -.36, .62), (s * .54, -.44, .74), (s * .53, -.58, .93)], [.045, .032, .040], 12, 14), 'brass', 'root', 'case')
for i in range(33):
    if i in (4, 11, 12, 20, 27): continue
    sag = rng.choice([0, 0, 0, -5, 4]) + rng.uniform(-.8, .8); A(box(keyw * .90, .215, .022, .004), 'bonekey', 'root', 'case', move((i - 16) * keyw, -.535, 1.004 + (.004 if sag > 2 else 0)) @ turn('X', sag))
    if i % 7 not in (2, 6): A(box(keyw * .48, .130, .020, .004), 'soot', 'root', 'case', move((i - 15.5) * keyw, -.485, 1.024) @ turn('X', sag * .6))

# ---- pipes behind, tallest in the middle, and what holds them -------------------------------------------------------------------------
def pipe(at, L, r, lean, face_=True, atlas='pipes', yaw=0.):
    m = move(*at) @ turn('Y', lean) @ turn('Z', yaw); A(lathe([(r * .28, 0), (r * .98, r * 3.4), (r * .98, r * 3.9)], 16, .003, 1, True), 'brass', 'root', atlas, m); lip = r * 5.2; zz = [(r, r * 3.9), (r, L - .05), (r * 1.09, L - .045), (r * 1.09, L), (r * .90, L), (r * .90, L - .035), (0, L - .035)]; A(lathe(zz, 16, .004, 1, True), 'brass', 'root', atlas, m)
    if face_:
        A(box(r * 1.15, r * .30, r * .62, r * .08), 'soot', 'root', atlas, m @ move(0, -r * .90, r * 4.35)); h = np.linspace(0, 1, 7); P = np.stack([np.stack([U * r * .78 * (1 - .75 * t ** 1.4), -r * (1.02 + .22 * (1 - t) * (1 - U ** 2)), np.full(9, r * (4.7 + 2.2 * t))], -1) for t in h for U in [np.linspace(-1, 1, 9)]]); B.plate(put(m, P.reshape(-1, 3)).reshape(P.shape), 'brass', 'root', atlas, thick=r * .10, bevel=r * .04, flush=True)
        for s in (1, -1): A(box(r * .16, r * .55, r * 1.5, r * .05), 'brass', 'root', atlas, m @ move(s * r * .72, -r * .95, r * 4.5))
N = 15
for i in range(N):
    u = (i - (N - 1) / 2) / ((N - 1) / 2); top = 3.50 - .95 * abs(u) ** 1.25 - (.17 if i % 2 else 0); r = .078 - .022 * abs(u); y = .12 + .20 * (1 - u * u); pipe((u * .84, y, 1.26), top - 1.26, r, u * 13)
for i in range(10): u = (i - 4.5) / 4.5; pipe((u * .66, .46, 1.26), 1.55 - .5 * abs(u) + .12 * (i % 2), .050, u * 8, True, 'pipes', 180)
for z, w, dy in ((1.72, .98, -.05), (2.34, 1.14, -.04)):
    U = np.linspace(-1, 1, 34); P = np.stack([np.stack([U * w, .03 + .20 * (1 - U * U) + dy, np.full(34, z + d + .05 * np.cos(U * 7.8))], -1) for d in (-.045, -.015, .015, .045)]); B.plate(P, 'lacquer', 'root', 'pipes', thick=.030, bevel=.008, trim=.009, trimmat='brass', bolts=None)
block(1.10, .34, .50, (0, .62, .95), atlas='pipes'); block(1.18, .40, .05, (0, .62, 1.22), atlas='pipes')
for s in (1, -1): A(tube([(s * .30, .80, .95), (s * .55, .92, .80), (s * .80, .74, .72), (s * .86, .50, .72)], .085, 18, 22, 0), 'brass', 'root', 'pipes'); [A(lathe([(.084, -.022), (.102, -.022), (.102, .022), (.084, .022)], 24, .006, 2, True), 'iron', 'root', 'pipes', frame(V(*p), V(*q))) for p, q in (((s * .36, .84, .915), (s * .46, .90, .86)), ((s * .78, .76, .722), (s * .82, .69, .72)))]

# ---- lungs: a pair of wedge bellows, hinged below --------------------------------------------------------------------------------------
for s, side in ((1, 'l'), (-1, 'r')):
    H = V(s * .74, .22, .34); b = f'lung_{side}'; JOINTS[b] = ('root', H); open_ = 34.; board = lambda deg: move(*H) @ turn('Y', s * deg)
    for deg, bone in ((3, 'root'), (open_, b)):
        A(box(.045, .66, .98, .014, 2, (1, .86)), 'lacquer', bone, 'pipes', board(deg) @ move(0, 0, .50)); 
        for z in (.20, .50, .80): A(box(.062, .60 - .06 * z, .045, .008), 'iron', bone, 'pipes', board(deg) @ move(0, 0, z))
    n, F = 29, 6; T = np.linspace(0, 1, 4 * F + 1); R = []
    for t in T:                                                                                                                             # folds of leather run round three sides
        k = .5 - .5 * math.cos(2 * math.pi * F * t); inn = .055 * k; loop = rounded([(-.31 + inn, .04), (-.27 + inn, .97 - inn), (.27 - inn, .97 - inn), (.31 - inn, .04)], .05, 5); c = np.r_[0, np.cumsum(np.linalg.norm(np.diff(loop, axis=0), axis=1))]; q = np.linspace(0, c[-1], n); R.append(put(board(3 + (open_ - 3) * t), np.stack([np.zeros(n), np.interp(q, c, loop[:, 0]), np.interp(q, c, loop[:, 1])], -1)))
    def lw(v, H=H, s=s, b=b): a = np.degrees(np.arctan2(s * (v[:, 0] - H[0]), v[:, 2] - H[2])); t = np.clip((a - 3) / (open_ - 3), 0, 1); return {'root': 1 - t, b: t}
    B.plate(np.array(R), 'leather', lw, 'pipes', thick=.008, bevel=0, flush=True)
    A(lathe([(.030, -.34), (.030, .34)], 14, 0, 1), 'steel', 'root', 'pipes', move(*H) @ turn('X', 90))

# ---- two long arms with bell hammers ------------------------------------------------------------------------------------------------------
for s, side in ((1, 'l'), (-1, 'r')):
    a, e, h = V(s * .70, -.12, 1.36), V(s * 1.30, .02, 1.98), V(s * 1.42, -.70, 1.36); JOINTS |= {f'uarm_{side}': ('root', a), f'farm_{side}': (f'uarm_{side}', e), f'hand_{side}': (f'farm_{side}', h)}
    A(ball(.105, 24, 12), 'iron', f'uarm_{side}', 'case', move(*a)); A(lathe([(.13, -.05), (.13, .02), (.10, .05)], 24, .008, 2, True), 'brass', 'root', 'case', frame(a - V(0, 0, .06), a))
    for p, q, b, r in ((a, e, f'uarm_{side}', .046), (e, h, f'farm_{side}', .038)):
        m = frame(p, q); L = np.linalg.norm(q - p); A(lathe([(r, .05), (r * 1.5, .09), (r * 1.5, .15), (r, .19), (r * .85, L * .5), (r, L - .19), (r * 1.4, L - .15), (r * 1.4, L - .08), (r * .8, L - .03)], 20, .006, 2, True), 'brass', b, 'case', m); A(tube([put(m, V(r * 1.5, 0, .12)), put(m, V(r * 2.6, .02, L * .35)), put(m, V(-r * 2.2, .03, L * .7)), put(m, V(r * 1.2, 0, L - .06))], [.022, .017, .015, .012], 8, 22), 'root', b, 'case')
    A(lathe([(0, -.085), (.075, -.085), (.092, -.06), (.092, .06), (.075, .085), (0, .085)], 26, .008, 2, True), 'iron', f'farm_{side}', 'case', frame(e - V(.0, .0, 0), e + V(.7, -.12, 0) * V(1, 1, 1)))
    m = frame(h, h + (h - e) * [.15, .5, 1.]); b = f'hand_{side}'; A(ball(.062, 20, 10), 'iron', b, 'case', move(*h)); A(lathe([(.028, .02), (.028, .20), (.050, .22), (.050, .26), (.100, .30), (.120, .38), (.145, .52), (.190, .60), (.190, .625), (.165, .625), (.120, .52), (.095, .38), (0, .33)], 32, .006, 2, True), 'brass', b, 'case', m); A(lathe([(0, .33), (.016, .33), (.016, .56), (.046, .59), (.052, .64), (.030, .69), (0, .70)], 18, .006, 2, True), 'iron', b, 'case', m)

# ---- roots -----------------------------------------------------------------------------------------------------------------------------------
for k in range(20):
    a = k * 2 * math.pi / 20 + rng.uniform(-.12, .12); R = rng.uniform(1.15, 1.62); d = V(math.sin(a), -math.cos(a), 0); c = V(d[0] * .72, .10 + d[1] * .50, 0); up = rng.uniform(.20, .85); r = rng.uniform(.045, .085); w = lambda: V(rng.uniform(-.10, .10), rng.uniform(-.10, .10), 0)
    path = [c * .86 + [0, .01, up], c + d * .05 + [0, 0, up * .62], c + d * .22 + [0, 0, .16] + w() * .4, c * .5 + d * R * .62 + [0, 0, r * .75 + .02] + w(), d * R + [0, .08, r * .22]]; A(tube(path, [r * .55, r, r * 1.1, r * .75, r * .16], 10, 20, lobes=3), 'root', 'root', 'case')
    if k % 2: q = path[3]; A(tube([q, q + d * .16 + w() + [0, 0, .01], q + d * .36 + w() * 1.6 - [0, 0, q[2] - .02]], [r * .55, r * .4, r * .08], 8, 10, lobes=2), 'root', 'root', 'case')
for k in range(9):                                                                                                                             # some climb the case and the pipes
    x = rng.uniform(-.66, .66); z1 = rng.uniform(1.5, 2.5); A(tube([(x, -.40, .10), (x + rng.uniform(-.1, .1), -.415, .5), (x + rng.uniform(-.14, .14), -.42, .88) if abs(x) > .60 else (np.sign(x) * .63, -.41, .92), (np.sign(x) * .68, -.28, 1.24), (np.sign(x) * rng.uniform(.3, .75), -.0, z1), (np.sign(x) * rng.uniform(.3, .8), .0, z1 + .3)], [.040, .034, .030, .026, .018, .005], 7, 24, lobes=2), 'root', 'root', 'case')

if 'count' in ARG:
    import collections; c = collections.Counter()
    for q in B.parts: c[q['atlas'], q['mat']] += sum(len(g_) - 2 for g_ in q['f'])
    [print(*x) for x in c.most_common()]; print('all', B.triangles()); sys.exit()
bpy.ops.wm.read_factory_settings(use_empty=True)
LOOKS['soot'] = dict(kind='soft', tone='0b0908', alt='060505', rough=.95); LOOKS['bonekey'] = dict(kind='soft', tone='b7a57f', alt='8f7b56', rough=.42)
mats = {k: surface(k, q, .35) for k, q in LOOKS.items()}; mats['glass'] = glow('cantor_glass', '120a06', .05, '0a0706'); mats['iris'] = glow('cantor_iris', 'c4650c', .75, '5a2c08')
arm = rig(NAME, JOINTS); made = build(B, mats, arm); print(NAME, 'triangles', {k: len(o.data.polygons) for k, o in made.items()}, sum(len(o.data.polygons) for o in made.values()), 'bones', len(JOINTS)); P = np.vstack([q['v'] for q in B.parts]); print('from', P.min(0).round(2), 'to', P.max(0).round(2))
def views():
    for n, d in (('front', 0), ('three', -38), ('left', 90), ('back', 180)): shoot(f'{NAME}-{n}', (0, -.1, 1.72), d, 7.4, 2.0, samples=16)
    shoot(f'{NAME}-face', (0, -.9, 2.48), -20, 1.6, 2.42, samples=24); shoot(f'{NAME}-choir', (.72, -.8, 1.75), 24, 1.7, 1.75, samples=20)

# ---- motions: it cannot leave its place, so everything is breath, neck and arms ----------------------------------------------------------
M = Mover(arm, JOINTS); M.moving = (); S = lambda t, k=1, o=0.: math.sin(2 * math.pi * (k * t + o)); pulse = lambda t, at, w: math.exp(-((((t - at + .5) % 1) - .5) / w) ** 2)
def over(*sets):
    out = {}
    for q in sets:
        for b, x in q.items(): out[b] = tuple(i + j for i, j in zip(out.get(b, (0, 0, 0)), x))
    return out
def lungs(l, r): return {'lung_l': (0, l, 0), 'lung_r': (0, -r, 0)}
def idle(t):
    """Three breaths, one lung after the other; the masks look about, blink, and now and then one mutters."""
    q = lungs(-7 + 7 * S(t, 3), -7 + 7 * S(t, 3, -.33)); b = S(t, 3, -.1)
    q |= {'neck_1': (1.6 * b, 1.4 * S(t), 2.5 * S(t, 1, .1)), 'neck_2': (-1.8 * b, 1.6 * S(t, 1, -.1), 3 * S(t, 1, .02)), 'head': (1.6 * S(t, 3, -.2) + 2.5 * S(t, 1, .3), 2.0 * S(t, 1, .4) + 3 * pulse(t, .62, .012), 5 * S(t, 1, -.08)), 'jaw': (1.5 + 1.5 * b, 0, 0), 'lids': (26 * (pulse(t, .17, .008) + pulse(t, .58, .008) + pulse(t, .615, .008)), 0, 0)}
    for i, n in enumerate('abcd'):
        o = i * .23 + .07; mutter = pulse(t, (.35 + i * .21) % 1, .05); q |= {f'stalk_{n}': (2.6 * S(t, 2 if i % 2 else 1, o), 2.2 * S(t, 1, o + .2), 3 * S(t, 1, o)), f'mask_{n}': (3 * S(t, 2, o) + 6 * pulse(t, (o + .4) % 1, .015), 5 * S(t, 1, o + .5) - 7 * pulse(t, (o + .15) % 1, .014), 9 * S(t, 1, o + .1)), f'jaw_{n}': (1 + 9 * mutter * (.5 + .5 * S(t, 22)), 0, 0), f'lids_{n}': (28 * (pulse(t, o % 1, .009) + pulse(t, (o + .47) % 1, .009)), 0, 0)}
    for s, x in ((1, 'l'), (-1, 'r')): q |= {f'uarm_{x}': (1.5 * S(t, 3, -.2), s * 1.5 * S(t, 1, .2 * s), 0), f'farm_{x}': (2.5 * S(t, 3, -.28 + .1 * s), 0, s * 2 * S(t, 1, .3)), f'hand_{x}': (4 * S(t, 3, -.38 + .1 * s), 3 * S(t, 2, .1 * s), 0)}
    return q, {}, None
O = (0, 0, 0)
def attack(t):
    """It draws a full breath, both arms swing up and back, and the bells come down as every mouth opens."""
    k = lambda *r: key(t, *r); air = k((0, 0), (.34, 9), (.50, -20), (.70, -16), (1, 0)); shout = k((0, 0), (.36, 3), (.48, 26), (.62, 22), (.86, 4), (1, 0)); shake = 2.2 * S(t, 14) * k((0, 0), (.46, 0), (.52, 1), (.7, .4), (1, 0))
    q = lungs(air, air) | {'neck_1': k((0, O), (.33, (-10, 0, 0)), (.50, (13, 0, 0)), (.66, (10, 0, 0)), (1, O)), 'neck_2': k((0, O), (.34, (-12, 0, 0)), (.51, (12, 0, 0)), (.68, (9, 0, 0)), (1, O)), 'head': k((0, O), (.35, (10, 0, 0)), (.50, (-20, shake, 0)), (.68, (-15, shake, 0)), (1, O)), 'jaw': (shout, 0, 0), 'lids': (k((0, 0), (.3, 12), (.48, -10), (.8, 0), (1, 0)), 0, 0)}
    for i, n in enumerate('abcd'): s = 1 if i % 2 == 0 else -1; q |= {f'stalk_{n}': k((0, O), (.32 + .02 * i, (-9, s * 5, 0)), (.50 + .02 * i, (12, -s * 4, 0)), (1, O)), f'mask_{n}': k((0, O), (.34, (6, 0, s * 10)), (.52, (-13, shake * 2, -s * 4)), (.72, (-8, shake, 0)), (1, O)), f'jaw_{n}': (shout * .9, 0, 0)}
    for s, x, d in ((1, 'l', 0), (-1, 'r', .03)): q |= {f'uarm_{x}': k((0, O), (.32 + d, (34, 0, s * 8)), (.49 + d, (-42, 0, -s * 14)), (.55 + d, (-37, 0, -s * 13)), (.66, (-38, 0, -s * 12)), (1, O)), f'farm_{x}': k((0, O), (.34 + d, (-64, 0, 0)), (.50 + d, (16, 0, 0)), (.57 + d, (8, 0, 0)), (.68, (12, 0, 0)), (1, O)), f'hand_{x}': k((0, O), (.36 + d, (-32, 0, 0)), (.51 + d, (30, 0, 0)), (.60 + d, (-10, 0, 0)), (.72, (8, 0, 0)), (1, O))}
    return q, {}, None
def hit(t):
    k = lambda *r: key(t, *r); q = lungs(k((0, 0), (.25, -16), (1, 0)), k((0, 0), (.32, -14), (1, 0))) | {'neck_1': k((0, O), (.22, (-9, 5, 8)), (.6, (3, -2, -2)), (1, O)), 'neck_2': k((0, O), (.26, (-10, 5, 9)), (.64, (4, -2, -2)), (1, O)), 'head': k((0, O), (.16, (9, 0, -6)), (.34, (-15, 9, 14)), (.70, (5, -2, -3)), (1, O)), 'jaw': k((0, O), (.28, (18, 0, 0)), (.7, (3, 0, 0)), (1, O)), 'lids': k((0, O), (.15, (30, 0, 0)), (.45, (24, 0, 0)), (.8, O), (1, O))}
    for i, n in enumerate('abcd'): s = 1 if i % 2 == 0 else -1; q |= {f'stalk_{n}': k((0, O), (.24 + .04 * i, (-11, s * 8, 0)), (.66, (4, -s * 3, 0)), (1, O)), f'mask_{n}': k((0, O), (.30 + .04 * i, (-10, 0, s * 18)), (.7, (3, 0, -s * 4)), (1, O)), f'jaw_{n}': k((0, O), (.3, (16, 0, 0)), (.75, (0, 0, 0)), (1, O)), f'lids_{n}': k((0, O), (.2, (28, 0, 0)), (.6, O), (1, O))}
    for s, x in ((1, 'l'), (-1, 'r')): q |= {f'uarm_{x}': k((0, O), (.28, (-16, -s * 7, 0)), (.68, (5, 0, 0)), (1, O)), f'farm_{x}': k((0, O), (.34, (-26, 0, 0)), (.74, (7, 0, 0)), (1, O)), f'hand_{x}': k((0, O), (.42, (24, 0, 0)), (.78, (-8, 0, 0)), (1, O))}
    return q, {}, None
def death(t):
    """The wind runs out: the lungs fold, the arms drop, the lesser masks go one after another and the great one last."""
    k = lambda *r: key(t, *r); q = lungs(k((0, 0), (.10, 5), (.55, -27), (1, -29)), k((0, 0), (.16, 6), (.66, -26), (1, -29)))
    q |= {'neck_1': k((0, O), (.14, (-9, 0, 4)), (.45, (3, 3, 0)), (.72, (16, 6, 0)), (.79, (13, 6, 0)), (1, (15, 6, 0))), 'neck_2': k((0, O), (.15, (-11, 0, 4)), (.45, (6, 3, 0)), (.74, (30, 6, 0)), (.81, (26, 6, 0)), (1, (29, 6, 0))), 'head': k((0, O), (.16, (-12, 0, 0)), (.48, (-6, 6, 8)), (.76, (26, 9, 6)), (.84, (21, 9, 6)), (1, (25, 10, 6))), 'jaw': k((0, O), (.15, (24, 0, 0)), (.50, (8, 0, 0)), (.76, (20, 0, 0)), (1, (17, 0, 0))), 'lids': k((0, O), (.2, (-8, 0, 0)), (.55, (14, 0, 0)), (.8, (40, 0, 0)), (1, (40, 0, 0)))}
    for i, n in enumerate('abcd'): s = 1 if i % 2 == 0 else -1; g_ = .22 + .11 * i; q |= {f'stalk_{n}': k((0, O), (g_ * .6, (-7, s * 4, 0)), (g_ + .18, (24, s * 12, 0)), (g_ + .25, (20, s * 11, 0)), (1, (23, s * 12, 0))), f'mask_{n}': k((0, O), (g_ * .6, (-9, 0, s * 8)), (g_ + .20, (32, s * 9, s * 14)), (g_ + .28, (26, s * 9, s * 14)), (1, (30, s * 9, s * 14))), f'jaw_{n}': k((0, O), (g_ * .7, (20, 0, 0)), (g_ + .2, (15, 0, 0)), (1, (15, 0, 0))), f'lids_{n}': k((0, O), (g_, O), (g_ + .15, (40, 0, 0)), (1, (40, 0, 0)))}
    for s, x, d in ((1, 'l', 0), (-1, 'r', .06)): q |= {f'uarm_{x}': k((0, O), (.15, (14, 0, 0)), (.48 + d, (-34, s * 6, 0)), (.55 + d, (-29, s * 6, 0)), (1, (-33, s * 6, 0))), f'farm_{x}': k((0, O), (.15, (-24, 0, 0)), (.50 + d, (30, 0, 0)), (.58 + d, (22, 0, 0)), (.68 + d, (27, 0, 0)), (1, (26, 0, 0))), f'hand_{x}': k((0, O), (.18, (-20, 0, 0)), (.52 + d, (26, 0, 0)), (.62 + d, (8, 0, 0)), (.74 + d, (18, 0, 0)), (1, (14, 0, 0)))}
    return q, {}, None
CLIPS = {'idle': (270, idle), 'attack': (39, attack), 'hit': (21, hit), 'death': (75, death)}
if 'walk' in OLD: CLIPS['walk'] = (270, idle)
if 'armed' in OLD: CLIPS['armed'] = (270, idle)
if 'look' in ARG: daylight(); views()
if 'move' in ARG:
    daylight()
    for name, shots in {'idle': (.3,), 'attack': (.34, .5), 'hit': (.3,), 'death': (.45, 1)}.items():
        for t in shots: M.show(*CLIPS[name][1](t)); z = min(min((o.matrix_world @ v.co).z for v in o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices) for o in made.values()); print(name, t, 'lowest %.3f' % z, flush=True); shoot(f'{NAME}-m-{name}{round(t * 100)}', (0, -.2, 1.65), -35, 7.6, 2.0, (400, 460), 50, 6)
if 'bake' in ARG:
    bake([made[k] for k in made if k != 'glow'], 2048, 6)
    for name, (n, pose) in CLIPS.items(): M.clip(name, n, pose)
    save(arm, list(made.values()), NAME); daylight(); views()
