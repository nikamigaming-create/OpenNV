"""A hovering guard built like a deep-water fish: a plated hull between two ducted fans, one great eye under a brow, a scoop of a jaw with steel teeth and a spark in its throat, and a hose of a tail with vanes. Our own design. jaw_robot.py x look|move|probe|bake"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flesh import *
ARG = sys.argv[sys.argv.index('--') + 1:]; NAME = 'jaw_robot'; rng = np.random.default_rng(21); B = Body(NAME)
def A(shape, *a, **k): return B.add(outward(shape), *a, **k)
C0 = V(0, 0, .86); H = move(*C0) @ turn('X', 90); at = lambda x, y, z: put(H, V(x, y, z))                 # in H: x to its left, y up, z forward
EYE = at(0, .088, .345); HINGE = at(0, -.010, .020); FAN = V(.243, .055, .905)
JOINTS = {'hips': (None, V(*C0)), 'jaw': ('hips', HINGE), 'eye': ('hips', EYE), 'lid': ('eye', EYE), 'pod_l': ('hips', V(.150, .055, .905)), 'pod_r': ('hips', V(-.150, .055, .905)), 'fan_l': ('pod_l', FAN), 'fan_r': ('pod_r', FAN * [-1, 1, 1]), 'tail1': ('hips', at(0, .012, -.40)), 'tail2': ('tail1', at(0, .018, -.56)), 'tail3': ('tail2', at(0, .022, -.68))}
swap = lambda b: b[:-1] + {'l': 'r', 'r': 'l'}[b[-1]] if b[-2:] in ('_l', '_r') else b
def around(n, off=0.): return [(math.cos(a), math.sin(a), math.degrees(a)) for a in (np.arange(n) + off) * 2 * math.pi / n]
def bolts(n, r, z, bone, atlas='hull', size=.007, at=None, off=0.): [B.bolt((r * c, r * s, z), (0, 0, 1), bone, atlas, size, at, hexed=True) for c, s, _ in around(n, off)]
SQ = rounded([(-1, -1), (1, -1), (1, 1), (-1, 1)], .36, 3, True)
def rail(path, wide, high, sect=SQ, side=(1, 0, 0)):
    """A bar of one section along any line; side: what stays level across it."""
    p = np.array(path, float); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; k = len(p); n = len(sect); wide, high = [np.broadcast_to(np.asarray(q, float), k) for q in (wide, high)]; v = []
    for i in range(k): x = np.array(side, float); x = x - t[i] * (x @ t[i]); x /= np.linalg.norm(x); y = np.cross(t[i], x); v.append(p[i] + np.outer(sect[:, 0] * wide[i], x) + np.outer(sect[:, 1] * high[i], y))
    return np.vstack(v), [(a * n + j, a * n + (j + 1) % n, (a + 1) * n + (j + 1) % n, (a + 1) * n + j) for a in range(k - 1) for j in range(n)] + [tuple(range(n))[::-1], tuple(range((k - 1) * n, k * n))]

# ---- the hull ---------------------------------------------------------------------------------------------------------------------------
hull = Loft([(-.42, .060, .058, -.012, 2.), (-.34, .092, .098, -.010, 2.2), (-.18, .140, .152, -.004, 2.4), (.0, .162, .160, -.012, 2.5), (.16, .160, .128, -.052, 2.5), (.30, .142, .100, -.082, 2.5), (.40, .108, .076, -.092, 2.3), (.445, .070, .050, -.092, 2.1)])       # its middle rises towards the brow; negative is up here
v, f = grid(hull.skin(-.42, .445, 24, 48), True); f += [tuple(range(48))[::-1], tuple(range(len(v) - 48, len(v)))]; v[:, 1] *= -1; A((v, f), 'iron', 'hips', 'hull', H)
def patch(z0, z1, a0, a1, out=.011, rows=9, cols=12, cut=0., skew=0.):
    """deg 0 is the crown, 90 its left, 180 the belly."""
    T, U = np.meshgrid(np.linspace(0, 1, rows), np.linspace(0, 1, cols), indexing='ij'); return hull(z0 + (z1 - z0) * T + cut * (2 * U - 1) ** 2 * (1 - T) + skew * U, a0 + (a1 - a0) * U, out) * [1, -1, 1]
K = dict(flush=True, thick=.010, bevel=.0028, step=.045, boltr=.0046, inset=.012, at=H)
for s in (1, -1):
    B.plate(patch(-.335, -.150, s * 12, s * 78, .011, skew=.0), 'red', 'hips', 'hull', bolts='tb', **K); B.plate(patch(-.140, .105, s * 13, s * 72, .014), 'red', 'hips', 'hull', bolts='tblr', **K); B.plate(patch(.115, .275, s * 26, s * 84, .012), 'red', 'hips', 'hull', bolts='tb', **K)
    B.plate(patch(-.300, -.070, s * 84, s * 148, .010), 'pale', 'hips', 'hull', bolts='tb', **K); B.plate(patch(-.055, .030, s * 122, s * 172, .010), 'pale', 'hips', 'hull', bolts='tb', **K)
    for k in range(5): B.plate(patch(-.285 + k * .030, -.268 + k * .030, s * 100, s * 134, .020, 3, 8), 'iron', 'hips', 'hull', flush=True, thick=.008, bevel=.002, at=H)       # gills
B.plate(patch(-.36, .100, -9, 9, .020, 14, 6), 'pale', 'hips', 'hull', bolts='lr', **(K | dict(step=.06)))
for z in (-.345, -.145, .110): U = np.linspace(-180, 180, 57); B.plate(np.stack([hull(np.full(57, q), U, .010) * [1, -1, 1] for q in (z - .008, z, z + .008)]), 'steel', 'hips', 'hull', flush=True, thick=.012, bevel=.003, at=H)
# a fin on its back, of ribs with sheet between them, and a grab rail
fin = [(-.30, .150), (-.22, .300), (-.12, .345), (-.06, .325), (.02, .170)]
q = rounded(fin, .025, 4, True); v = np.vstack([np.c_[np.full(len(q), x), q[:, 1] * (1 if abs(x) < .005 else .985), q[:, 0]] for x in (-.0045, .0045)]); n = len(q); A((v, [tuple(range(n)), tuple(range(n, 2 * n))[::-1]] + [(k, k + n, (k + 1) % n + n, (k + 1) % n) for k in range(n)]), 'red', 'hips', 'hull', H, bevel=.002)
for a, b in (((-.255, .15), (-.205, .305)), ((-.185, .15), (-.125, .338)), ((-.105, .15), (-.070, .322))): A(rail([at(0, a[1], a[0]), at(0, (a[1] + b[1]) / 2, (a[0] + b[0]) / 2), at(0, b[1], b[0])], .011, [.010, .008, .005]), 'steel', 'hips', 'hull'); [B.bolt(at(s * .011, a[1] + (b[1] - a[1]) * u, a[0] + (b[0] - a[0]) * u), (s, 0, 0), 'hips', 'hull', .0042) for s in (1, -1) for u in (.45, .75)]
A(tube([at(0, .330, -.115), at(0, .372, -.135), at(0, .40, -.19)], .0022, 6, 8), 'steel', 'hips', 'hull'); A(lathe([(.008, 0), (.008, .010), (0, .014)], 12, .002), 'lamp', 'hips', 'glow', move(*at(0, .340, -.10)))
# underneath: a cell in a cradle, and the coil that keeps it up
m = move(*at(0, -.185, -.085)) @ turn('X', 90); A(lathe([(0, -.145), (.030, -.145), (.052, -.128), (.058, -.115), (.058, .115), (.052, .128), (.030, .145), (0, .145)], 30, .004), 'pale', 'hips', 'hull', m)
for z in (-.085, 0, .085): A(lathe([(.057, z - .009), (.065, z - .009), (.065, z + .009), (.057, z + .009)], 30, .002), 'steel', 'hips', 'hull', m); A(box(.10, .016, .06, .004), 'iron', 'hips', 'hull', move(*at(0, -.145, z - .085)))
for s in (1, -1): A(tube([at(s * .03, -.185, .058), at(s * .055, -.180, .095), at(s * .075, -.120, .110), at(s * .080, -.075, .060)], .0095, 10, 22, 16, .16), 'rubber', 'hips', 'hull')
for r, x in ((.092, .0), (.070, -.020)): A(ring([(r * c, .02 + r * s, .655 + x) for c, s, _ in around(40)], .0100, 10), 'copper', 'hips', 'hull'); 
for c, s, d in around(4, .5): A(rail([V(.030 * c, .02 + .030 * s, .690), V(.070 * c, .02 + .070 * s, .650), V(.092 * c, .02 + .092 * s, .648)], .006, .005, side=(-s, c, 0)), 'iron', 'hips', 'hull')
A(lathe([(.048, 0), (.030, -.012), (0, -.014)], 24, 0, 1), 'coil', 'hips', 'glow', move(0, .02, .648)); A(lathe([(.034, .010), (.056, .010), (.056, -.008), (.046, -.012), (.046, .004), (.034, .004)], 28, .002), 'iron', 'hips', 'hull', move(0, .02, .650))
# ---- the fans, each in its duct ------------------------------------------------------------------------------------------------------------
n0 = len(B.parts); m = move(*FAN)
A(lathe([(.086, -.040), (.092, -.048), (.098, -.044), (.101, -.010), (.100, .024), (.094, .034), (.086, .030), (.083, .0)], 44, .003, full=False), 'red', 'pod_l', 'fans', m); A(lathe([(.100, -.006), (.106, -.006), (.106, .008), (.100, .008)], 44, .002), 'steel', 'pod_l', 'fans', m)
for c, s, d in around(3, .25): A(rail([put(m, V(.016 * c, .016 * s, -.030)), put(m, V(.05 * c, .05 * s, -.034)), put(m, V(.088 * c, .088 * s, -.030))], .0035, .010, side=(-s, c, 0)), 'iron', 'pod_l', 'fans')
A(lathe([(0, -.050), (.012, -.046), (.018, -.030), (.018, -.012), (0, -.012)], 20, .002), 'iron', 'pod_l', 'fans', m); A(lathe([(.019, -.010), (.019, .008), (.012, .020), (0, .024)], 22, .002), 'steel', 'fan_l', 'fans', m)
for c, s, d in around(7): R = np.linspace(.015, .080, 7); w = np.interp(R, [.015, .05, .080], [.011, .019, .015]); tw = np.radians(np.interp(R, [.015, .080], [48, 20])); U = np.linspace(-1, 1, 5); P = np.stack([np.stack([np.full(5, r) + 0 * U, U * w[i] * math.cos(tw[i]) + .10 * r, U * w[i] * math.sin(tw[i]) + .003 * (1 - U ** 2)], -1) for i, r in enumerate(R)]); B.plate(P, 'steel', 'fan_l', 'fans', .0022, 0, at=m @ turn('Z', d), away=(.05, 0, -5))
A(rail([V(.125, .055, .905), V(.142, .055, .905), V(.150, .055, .905)], .036, .030, side=(0, 1, 0)), 'iron', 'pod_l', 'fans'); A(lathe([(0, -.042), (.024, -.042), (.024, .042), (0, .042)], 22, .003), 'steel', 'pod_l', 'fans', move(.144, .055, .905) @ turn('X', 90)); A(tube([(.120, .10, .935), (.140, .125, .950), (.160, .130, .930), (.172, .118, .918)], .0065, 8, 16, 14, .15), 'rubber', lambda v: (lambda t: {'pod_l': t, 'hips': 1 - t})(np.clip((np.asarray(v)[:, 0] - .125) / .03, 0, 1)), 'fans')
U = np.linspace(-1, 1, 7); B.plate(np.stack([np.stack([.243 + .088 * np.sin(U * .9) * k, .055 + .100 * np.cos(U * .9) * k + g, np.full(7, .905 + z)], -1) for k, g, z in ((1.0, .004, -.030), (1.03, .020, -.004), (.95, .046, .018))]), 'pale', 'pod_l', 'fans', .004, .001, away=(.243, .055, .905))                      # a trim tab behind it
B.mirrored(n0, swap)
# ---- the jaw: a scoop on two arms -------------------------------------------------------------------------------------------------------------
wide = lambda t: np.interp(t, [0, .35, .75, .92, 1], [.158, .160, .138, .098, .050]); deep = lambda t: np.interp(t, [0, .3, .7, .92, 1], [.070, .118, .112, .082, .040]); far = lambda t: .035 + .455 * t; RIM = lambda t: -.032 + .030 * t ** 2
def scoop(t, a, out=0.): S_, C_ = np.sin(a), np.cos(a); return np.stack([(wide(t) + out) * np.sign(S_) * np.abs(S_) ** .72, RIM(t) - (deep(t) + out) * np.abs(C_) ** .72, far(t) + out * np.maximum(t - .8, 0) * 4], -1)
T_, U = np.meshgrid(np.sin(np.linspace(0, 1, 18) * math.pi / 2), np.linspace(-math.pi / 2, math.pi / 2, 30), indexing='ij'); mid_ = at(0, .3, .20); P = scoop(T_, U); B.plate(put(H, P.reshape(-1, 3)).reshape(P.shape), 'steel', 'jaw', 'jaw', .010, .002, away=mid_)
for s in (1, -1):
    for t0, t1, a0, a1 in ((.10, .52, .30, 1.38), (.56, .86, .34, 1.30)): T_, U = np.meshgrid(np.linspace(t0, t1, 8), np.linspace(a0, a1, 10), indexing='ij'); P = scoop(T_, s * U, .009); B.plate(put(H, P.reshape(-1, 3)).reshape(P.shape), 'red', 'jaw', 'jaw', .008, .002, flush=True, bolts='lrtb', step=.045, boltr=.0044, inset=.011, away=mid_)
    A(rail([HINGE + V(s * .172, 0, 0), at(s * .174, -.030, .070), at(s * .166, -.062, .150)], [.011, .012, .008], [.034, .030, .018]), 'iron', 'jaw', 'jaw'); m = move(*(HINGE + V(s * .176, 0, 0))) @ turn('Y', s * 90); A(lathe([(.040, -.030), (.040, .008), (.030, .016), (.020, .016), (.016, .010), (0, .010)], 26, .003), 'steel', 'jaw', 'jaw', m); bolts(6, .030, .013, 'jaw', 'jaw', .0048, m)
    a, b = at(s * .186, .062, -.120), at(s * .182, -.052, .085); L = np.linalg.norm(b - a); m = frame(a, b); A(lathe([(0, -.012), (.014, -.012), (.016, 0), (.016, L * .56), (.011, L * .60), (0, L * .60)], 16, .002), 'iron', 'hips', 'jaw', m); A(lathe([(.0075, L * .35), (.0075, L), (0, L)], 12, .001), 'steel', 'jaw', 'jaw', m); A(ball(.014, 12, 8), 'steel', 'hips', 'jaw', move(*a)); A(ball(.014, 12, 8), 'steel', 'jaw', 'jaw', move(*b))
B.plate(put(H, scoop(*np.meshgrid(np.linspace(.12, .93, 14), np.linspace(-.17, .17, 5), indexing='ij'), .012).reshape(-1, 3)).reshape(14, 5, 3), 'pale', 'jaw', 'jaw', .008, .002, bolts='lr', step=.06, boltr=.0044, inset=.010, away=mid_)          # a keel
def tooth(p, d, tilt, L, w, bone):
    m = frame(p, p + d, tilt); sect = np.array([(-1, -.5), (1, -.5), (1, .5), (-1, .5)]); v = np.vstack([np.c_[sect * [w * a, w * b], np.full(4, z)] for z, a, b in ((-.012, 1, 1.0), (L * .35, 1, .95), (L, .30, .10))]); A((v, [(i * 4 + k, i * 4 + (k + 1) % 4, (i + 1) * 4 + (k + 1) % 4, (i + 1) * 4 + k) for i in range(2) for k in range(4)] + [(0, 1, 2, 3), (8, 9, 10, 11)]), 'tooth', bone, 'jaw', m, bevel=.0012); A(box(w * 2.3, w * 1.5, .012, .002), 'iron', bone, 'jaw', m @ move(0, 0, -.008))
def rim(u, out=0.):
    """Along the mouth's edge, from its right hinge round the front to its left: -1 .. 1."""
    s = np.sign(u) or 1; t = np.interp(1 - abs(u), [0, .62, .86, 1], [.12, .80, .965, 1.]); x = wide(t) if abs(u) > .14 else wide(1.) * abs(u) / .14; return at(s * (x + out), RIM(t), far(t) + (.004 if t >= 1 else 0)), t
for i, u in enumerate(np.linspace(-.93, .93, 17)): p, t = rim(u); g = np.array(rim(min(u + .02, 1))[0]) - np.array(rim(max(u - .02, -1))[0]); tooth(p, V(0, .10, 1) / 1.005, g, (.052 if i % 4 == 0 else .036) * (1.1 if t > .8 else .9), .0105, 'jaw')
def lip(u): s = np.sign(u) or 1; a = abs(u); z = np.interp(1 - a, [0, .62, .86, 1], [.10, .36, .428, .440]); q = hull(z, 180 - s * 58 if a > .14 else 180 - s * 58 * a / .14, -.004) * [1, -1, 1]; return put(H, q), z
for i, u in enumerate(np.linspace(-.90, .90, 16)): p, z = lip(u); g = lip(min(u + .02, 1))[0] - lip(max(u - .02, -1))[0]; tooth(p + V(0, 0, .010), V(0, .05, -1), g, (.044 if i % 3 == 1 else .030), .0095, 'hips')
A(tube([lip(u)[0] + V(0, 0, .006) for u in np.linspace(-1, 1, 31)], .0075, 8, 60), 'steel', 'hips', 'jaw')
# in the throat: a grille, two rods, and what jumps between them
v, f = grid(hull.skin(.02, .10, 3, 32, -.02)); A(box(.24, .012, .15, .004), 'soot', 'hips', 'jaw', move(*at(0, -.075, .040)))
for k in range(9): x = -.100 + k * .025; A(box(.007, .010, .135, .002), 'iron', 'hips', 'jaw', move(*at(x, -.075, .052)))
for s in (1, -1):
    A(tube([at(s * .040, -.080, .050), at(s * .044, -.074, .150), at(s * .036, -.070, .230), at(s * .020, -.068, .262)], .0060, 10, 24), 'copper', 'hips', 'jaw'); A(ball(.0095, 14, 8), 'steel', 'hips', 'jaw', move(*at(s * .018, -.068, .266)))
    for z in (.085, .105, .125, .145): A(lathe([(.006, -.005), (.0145, -.004), (.0145, .004), (.006, .005)], 18, .001), 'bone', 'hips', 'jaw', move(*at(s * .043, -.076, z)) @ turn('X', 90))
A(ball(.0085, 12, 8), 'arc', 'hips', 'glow', move(*at(0, -.068, .268))); A(tube([at(x, -.068 + y, .268 + z) for x, y, z in ((-.018, 0, 0), (-.010, .006, .004), (-.004, -.005, 0), (.005, .006, -.003), (.011, -.004, .003), (.018, 0, 0))], .0018, 5, 10), 'arc', 'hips', 'glow')
# ---- the eye -------------------------------------------------------------------------------------------------------------------------------------
E = move(*EYE) @ turn('X', 90); r = .062
A(lathe([(.074, -.06), (.080, -.02), (.086, .030), (.086, .050), (.076, .054), (.070, .040), (.068, .0)], 40, .003), 'iron', 'hips', 'hull', E @ turn('X', 0)); bolts(10, .081, .050, 'hips', 'hull', .0048, E, .5)
A(ball(r, 36, 20), 'dark', 'eye', 'hull', E); A(lathe([(.050, .032), (.052, .048), (.045, .055), (.040, .052), (.040, .040)], 36, .002), 'copper', 'eye', 'hull', E); A(lathe([(.041, .046), (.030, .060), (.015, .067), (0, .069)], 30, 0, 1), 'lens', 'eye', 'glow', E); A(lathe([(.017, .0650), (.012, .070), (0, .0725)], 22, 0, 1), 'iris', 'eye', 'glow', E); A(lathe([(.0065, .0712), (0, .0745)], 14, 0, 1), 'core', 'eye', 'glow', E); A(ring([(.0275 * c, .0275 * s, .0625) for c, s, _ in around(28)], .0013, 6), 'iron', 'eye', 'hull', E)
T_, U = np.meshgrid(np.radians(np.linspace(50, 104, 8)), np.radians(np.linspace(-80, 80, 18)), indexing='ij'); g = r + .013; B.plate(np.stack([EYE[0] + g * np.sin(U), EYE[1] - g * np.cos(U) * np.cos(T_), EYE[2] + g * np.cos(U) * np.sin(T_)], -1), 'steel', 'lid', 'hull', .004, .001, away=EYE)
T_, U = np.meshgrid(np.linspace(0, 1, 7), np.linspace(-1, 1, 18), indexing='ij'); B.plate(np.stack([at(0, 0, 0)[0] + U * (.108 + .014 * T_), EYE[1] + .035 - T_ * (.120 - .030 * U ** 2), EYE[2] + .098 - .048 * np.abs(U) ** 2.4 - .022 * T_ ** 2], -1), 'pale', 'hips', 'hull', .009, .0025, bolts='tb', step=.045, boltr=.0045, inset=.011, away=EYE - V(0, 0, .05))                     # the brow
for s, r2, y, z in ((1, .017, .058, .372), (-1, .017, .058, .372), (1, .011, .046, .335), (-1, .011, .046, .335)): p = at(s * (.112 if r2 > .012 else .134), y, z); m = frame(p, p + V(s * .55, -.80, .05), (0, 0, 1)); A(lathe([(r2 * 1.35, -.025), (r2 * 1.35, .006), (r2 * 1.1, .010), (r2, .006)], 22, .0015), 'copper', 'hips', 'hull', m); A(lathe([(r2, .004), (r2 * .6, .009), (0, .011)], 18, 0, 1), 'lens2', 'hips', 'glow', m)
# ---- the tail ---------------------------------------------------------------------------------------------------------------------------------------
way = [(0, .012, -.38), (0, .015, -.48), (0, .019, -.58), (0, .022, -.68), (0, .022, -.76)]; TW = lambda v: (lambda z: {'hips': np.interp(z, [-.43, -.40], [0, 1]), 'tail1': np.interp(z, [-.58, -.54, -.43, -.40], [0, 1, 1, 0]), 'tail2': np.interp(z, [-.70, -.66, -.58, -.54], [0, 1, 1, 0]), 'tail3': np.interp(z, [-.70, -.66], [1, 0])})(-(np.asarray(v)[:, 1] - C0[1]))
A(tube([at(*p) for p in way], (lambda p: p)(.034), 20, 90, 24, .20), 'rubber', TW, 'fans')
for z, r2, b in ((-.418, .056, 'hips'), (-.500, .046, 'tail1'), (-.605, .042, 'tail2'), (-.715, .040, 'tail3')): A(lathe([(.030, -.014), (r2, -.012), (r2, .012), (.030, .014)], 26, .003), 'steel', b, 'fans', move(*at(0, .019, z)) @ turn('X', 90)); bolts(5, r2 - .009, .012, b, 'fans', .0038, move(*at(0, .019, z)) @ turn('X', -90))
A(lathe([(.030, -.03), (.036, -.02), (.034, .02), (.014, .050), (0, .052)], 24, .003), 'iron', 'tail3', 'fans', move(*at(0, .022, -.755)) @ turn('X', -90))
for d, L in ((0, .150), (128, .115), (232, .115)):
    m = move(*at(0, .022, -.725)) @ turn('X', 90) @ turn('Z', d); q = rounded([(.028, .030), (L * .62, -.005), (L, -.060), (L * .92, -.090), (L * .45, -.055), (.028, -.040)], .010, 3, True); n = len(q); v = np.vstack([np.c_[np.full(n, x), q[:, 0], q[:, 1]] for x in (-.003, .003)]); A((v, [tuple(range(n)), tuple(range(n, 2 * n))[::-1]] + [(k, k + n, (k + 1) % n + n, (k + 1) % n) for k in range(n)]), 'red', 'tail3', 'fans', m, bevel=.0014)
    A(rail([put(m, V(0, .026, .012)), put(m, V(0, L * .5, -.018)), put(m, V(0, L * .9, -.066))], .0060, [.007, .005, .003], side=m[:3, 0]), 'steel', 'tail3', 'fans')

# ---- surfaces, bones ----------------------------------------------------------------------------------------------------------------------------------
if 'count' in ARG: print('all', B.triangles()); sys.exit()
bpy.ops.wm.read_factory_settings(use_empty=True)
LOOKS |= {'red': dict(kind='paint', tone='6e2a1c', alt='572016', under='8a7a5c'), 'pale': dict(kind='paint', tone='a89c7c', alt='8c8062', under='5b4a35'), 'dark': dict(kind='metal', tone='1c1d1e', alt='121314', bright='55565a', rough=.35, rust=.0), 'tooth': dict(kind='metal', tone='8a867c', alt='625e55', bright='d8d2c4', rough=.30, rust=.45), 'soot': dict(kind='soft', tone='0b0908', alt='060505', rough=.95)}
mats = {k: surface(k, LOOKS[k], .0) for k in {q['mat'] for q in B.parts} if k in LOOKS}; mats |= {'lens': glow(f'{NAME}_lens', '3a0a04', .4, '1a0402'), 'iris': glow(f'{NAME}_iris', 'ff4a12', 3., '6a1a08'), 'core': glow(f'{NAME}_core', 'ffd08a', 7., '8a5a20'), 'lens2': glow(f'{NAME}_lens2', 'c42a08', .9, '2a0804'), 'lamp': glow(f'{NAME}_lamp', 'ff8a1a', 1.6, '7a3208'), 'arc': glow(f'{NAME}_arc', '8ac8ff', 9., '6a9ad0'), 'coil': glow(f'{NAME}_coil', '58b0ff', 2.5, '16344e')}
arm = rig(NAME, JOINTS); made = build(B, mats, arm); print(NAME, 'triangles', {k: sum(len(p.vertices) - 2 for p in o.data.polygons) for k, o in made.items()}, B.triangles())
P = np.vstack([q['v'] for q in B.parts]); print('from', P.min(0).round(2), 'to', P.max(0).round(2))
M = Mover(arm, JOINTS); M.moving = ('hips',); O = (0, 0, 0); S = lambda t, k=1, o=0.: math.sin(2 * math.pi * (k * t + o)); STEP = 360 / 7 * 1.36
def spin(t, frames, share=1.): n = round(frames * STEP / (360 / 7)) * 360 / 7; return {'fan_l': (0, 0, n * t * share), 'fan_r': (0, 0, -n * t * share)}
def tail(t, k, a, o=0., side=1.): return {f'tail{i + 1}': (a * .35 * S(t, 2 * k, o - .1 * i), 0, side * a * (1 + .5 * i) * S(t, k, o - .13 * i)) for i in range(3)}
def idle(t):
    """It hangs and noses about like a fish holding its place in a stream; the jaw works a little; the eye goes before the head."""
    k = lambda *r: key(t, *r); look = k((0, 0), (.10, 20), (.32, 20), (.42, -24), (.66, -24), (.76, 0), (1, 0)); body = k((0, 0), (.08, 0), (.24, 14), (.36, 14), (.56, -17), (.70, -17), (.88, 0), (1, 0)); blink = max(math.exp(-((t - x) / .010) ** 2) for x in (.09, .37, .72, .74)); b = S(t, 2)
    return {'hips': (2.2 * S(t, 2, .15), 2.5 * S(t, 1, .1) - .25 * body, body), 'eye': (k((0, 0), (.16, 8), (.30, 8), (.46, -7), (.62, -7), (.8, 0), (1, 0)), 0, look - .6 * body), 'lid': (74 * blink, 0, 0), 'jaw': (3 + 2.5 * S(t, 2, -.2) + 15 * max(math.exp(-((t - x) / .016) ** 2) for x in (.50, .545)), 0, 0), 'pod_l': (5 * S(t, 2, .3) + .25 * body, 0, 0), 'pod_r': (5 * S(t, 2, .3) - .25 * body, 0, 0)} | spin(t, 180) | tail(t, 3, 7), {'hips': (.010 * S(t, 1, .3), .008 * S(t, 2), .024 * b)}, None
def walk(t): return {'hips': (9 + 1.5 * S(t, 2), 4 * S(t), 4 * S(t, 1, .25)), 'eye': (-4, 0, -4 * S(t, 1, .25)), 'jaw': (5 + 3 * S(t, 2, .2), 0, 0), 'pod_l': (26, 0, 0), 'pod_r': (26, 0, 0)} | spin(t, 32) | tail(t, 1, 13, .1), {'hips': (0, 0, .016 * S(t, 2))}, None
def attack(t):
    """It backs off with the jaw coming open, then goes in on a stroke of the tail, and the jaw shuts and shakes what it has."""
    k = lambda *r: key(t, *r); sh = np.clip((t - .56) / .04, 0, 1) * np.clip((.80 - t) / .06, 0, 1) * math.sin((t - .56) * 2 * math.pi * 14)
    return {'hips': tuple(np.array(k((0, O), (.32, (-20, 0, 6)), (.48, (13, 0, -3)), (.60, (6, 0, 0)), (.80, (4, 0, 0)), (1, O))) + np.array([0, 7, 9]) * sh), 'jaw': k((0, (3, 0, 0)), (.30, (38, 0, 0)), (.46, (47, 0, 0)), (.545, O), (.80, (1, 0, 0)), (1, (3, 0, 0))), 'eye': k((0, O), (.30, (13, 0, -4)), (.48, (-10, 0, 0)), (.8, (-4, 0, 0)), (1, O)), 'lid': k((0, O), (.2, (22, 0, 0)), (.50, (30, 0, 0)), (.56, (72, 0, 0)), (.64, (26, 0, 0)), (1, O)), 'pod_l': k((0, O), (.28, (-32, 0, 0)), (.44, (46, 0, 0)), (.62, (-20, 0, 0)), (1, O)), 'pod_r': k((0, O), (.28, (-32, 0, 0)), (.44, (46, 0, 0)), (.62, (-20, 0, 0)), (1, O)), 'tail1': k((0, O), (.30, (-10, 0, 20)), (.44, (8, 0, -26)), (.58, (0, 0, 12)), (1, O)), 'tail2': k((0, O), (.33, (-12, 0, 26)), (.47, (10, 0, -34)), (.62, (0, 0, 16)), (1, O)), 'tail3': k((0, O), (.36, (-14, 0, 30)), (.50, (12, 0, -40)), (.66, (0, 0, 20)), (1, O))} | spin(t, 38), {'hips': k((0, O), (.32, (0, .13, .05)), (.50, (0, -.34, -.03)), (.80, (0, -.26, -.01)), (1, O))}, None
def hit(t): k = lambda *r: key(t, *r); return {'hips': k((0, O), (.20, (-16, 13, 16)), (.48, (7, -7, -7)), (.76, (-2, 2, 2)), (1, O)), 'jaw': k((0, (3, 0, 0)), (.20, (30, 0, 0)), (.44, (4, 0, 0)), (.58, (12, 0, 0)), (1, (3, 0, 0))), 'eye': k((0, O), (.18, (12, 0, -20)), (.45, (-6, 0, 10)), (1, O)), 'lid': k((0, O), (.12, (76, 0, 0)), (.34, (76, 0, 0)), (.56, O), (1, O)), 'pod_l': k((0, O), (.24, (-26, 0, 0)), (.55, (14, 0, 0)), (1, O)), 'pod_r': k((0, O), (.24, (22, 0, 0)), (.55, (-12, 0, 0)), (1, O)), 'tail1': k((0, O), (.24, (10, 0, -16)), (.55, (-4, 0, 8)), (1, O)), 'tail2': k((0, O), (.29, (14, 0, -24)), (.60, (-6, 0, 12)), (1, O)), 'tail3': k((0, O), (.34, (18, 0, -30)), (.66, (-8, 0, 14)), (1, O))} | spin(t, 20), {'hips': k((0, O), (.22, (0, .12, .03)), (.55, (0, -.02, -.01)), (1, O))}, None
def death(t):
    """One fan stops: it reels round the dead side, goes in nose first, slides over onto its flank, and the jaw drops open."""
    k = lambda *r: key(t, *r); u = 1 - (1 - min(t / .75, 1)) ** 2
    return {'hips': k((0, O), (.12, (-9, 12, 12)), (.26, (6, 26, 62)), (.42, (30, 20, 122)), (.50, (32, 30, 136)), (.66, (3, 82, 146)), (.73, (2, 76, 146)), (.80, (2, 80, 146)), (1, (2, 80, 146))), 'jaw': k((0, (3, 0, 0)), (.12, (24, 0, 0)), (.30, (8, 0, 0)), (.44, (4, 0, 0)), (.54, (30, 0, 0)), (.64, (10, 0, 0)), (.84, (27, 0, 0)), (1, (27, 0, 0))), 'eye': k((0, O), (.10, (-10, 0, 20)), (.24, (10, 0, -20)), (.44, (0, 0, 10)), (.70, (14, 0, 8)), (1, (18, 0, 8))), 'lid': k((0, O), (.08, (60, 0, 0)), (.14, O), (.44, (16, 0, 0)), (.50, (70, 0, 0)), (.60, (20, 0, 0)), (.92, (84, 0, 0)), (1, (84, 0, 0))), 'pod_l': k((0, O), (.14, (30, 0, 0)), (.5, (-20, 0, 0)), (.8, (12, 0, 0)), (1, (12, 0, 0))), 'pod_r': k((0, O), (.14, (-24, 0, 0)), (.5, (24, 0, 0)), (.8, (-8, 0, 0)), (1, (-8, 0, 0))),
            'tail1': k((0, O), (.20, (-8, 0, -18)), (.40, (-12, 0, -12)), (.56, (10, 0, 14)), (.8, (4, 0, 8)), (1, (4, 0, 8))), 'tail2': k((0, O), (.24, (-10, 0, -26)), (.44, (-16, 0, -14)), (.60, (14, 0, 18)), (.84, (6, 0, 10)), (1, (6, 0, 10))), 'tail3': k((0, O), (.28, (-12, 0, -30)), (.48, (-18, 0, -16)), (.64, (16, 0, 20)), (.88, (6, 0, 12)), (1, (6, 0, 12))), 'fan_l': (0, 0, 2600 * u), 'fan_r': (0, 0, -700 * (1 - (1 - min(t / .3, 1)) ** 2))}, {'hips': k((0, O), (.12, (0, .03, .03)), (.26, (.03, .02, -.10)), (.44, (.08, -.06, -1.2)), (1, (.10, -.12, -1.2)))}, None
def lowest():
    d = bpy.context.evaluated_depsgraph_get(); r = 9.
    for k_, o in made.items():
        if k_ == 'glow': continue
        me = o.evaluated_get(d).data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); r = min(r, float(v[2::3].min()))
    return r
FREE = {'jaw': 12, 'tail1': 34, 'tail2': 34, 'tail3': 34}; CLIPS = {'idle': (180, idle), 'walk': (32, walk), 'attack': (38, attack), 'hit': (20, hit), 'death': (48, death)}
if any(k in ARG for k in ('move', 'bake', 'end')):
    q, sh, ft = death(1.); M.show(q, {**sh, 'hips': O}, ft); sh = {'hips': (.10, -.12, -lowest() + .006)}; M.clear(); fin_ = settle(M, B, (q, sh, ft), FREE, 1000, floor=True); fin_ = {k_: x for k_, x in fin_.items() if k_ in FREE}
    def dying(t): q, sh, ft = death(t); u = min(max((t - .5) / .3, 0), 1); u = u * u * (3 - 2 * u); return {**q, **{k_: tuple(np.array(q.get(k_, O)) * (1 - u) + np.array(x) * u) for k_, x in fin_.items()}}, sh, ft
    CLIPS['death'] = (48, M.grounded(dying, lowest, 2., 48))
def views():
    for n, d in (('front', 0), ('three', -38), ('left', 90), ('back', 150)): shoot(f'{NAME}-{n}', (0, .05, .87), d, 2.7, 1.12, (640, 600), samples=16)
    M.show({'jaw': (26, 0, 0)}, {}, None); shoot(f'{NAME}-face', (0, -.22, .86), -26, 1.3, 1.0, (640, 600), samples=20); M.clear(); shoot(f'{NAME}-flank', (.1, .05, .86), 62, 1.9, .80, (640, 600), samples=16)
def moves(which, size, samples):
    for name, shots in which.items():
        for t in shots: M.show(*CLIPS[name][1](t)); print(name, t, 'lowest %.3f' % lowest(), flush=True); shoot(f'{NAME}-m-{name}{round(t * 100)}', (0, -.1, .55), -58, 3.2, 1.2, size, 50, samples)
    M.clear()
if 'look' in ARG: daylight(); views()
if 'probe' in ARG:
    for name in CLIPS: print(name, 'lowest', [(round(float(t), 2), (M.show(*CLIPS[name][1](t)), round(lowest(), 3))[1]) for t in np.linspace(0, 1, 13)])
if 'move' in ARG: daylight(); moves({'idle': (.5,), 'walk': (.3,), 'attack': (.32, .49), 'hit': (.2,), 'death': (.26, .48, 1)}, (420, 340), 6)
if 'bake' in ARG:
    bake([o for k_, o in made.items() if k_ != 'glow'], 2048, 6)
    for name, (n, pose) in CLIPS.items(): M.clip(name, n, pose)
    save(arm, list(made.values()), NAME); daylight(); views(); moves({'attack': (.32, .49), 'death': (1,)}, (460, 380), 10)
