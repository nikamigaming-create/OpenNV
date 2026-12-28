"""A sentry on a post: three cast feet, a column with a rubber boot where it can buckle, a yoke, and a long plated gun with six turning barrels, two unequal eyes under one brow. Our own design. post_turret.py x look|move|probe|bake"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boss_kit import *
ARG = sys.argv[sys.argv.index('--') + 1:]; NAME = 'post_turret'; rng = np.random.default_rng(9); B = Body(NAME)
def A(shape, *a, **k): return B.add(outward(shape), *a, **k)
AX = V(0, 0, 1.035); BORE = AX + V(0, 0, -.035); EYE = V(-.0, -.20, 1.185)
JOINTS = {'hips': (None, V(0, 0, .10)), 'mast': ('hips', V(0, 0, .47)), 'turn': ('mast', V(0, 0, .80)), 'gun': ('turn', AX), 'spin': ('gun', BORE + V(0, -.40, 0)), 'eye': ('gun', EYE + V(0, .06, 0)), 'lid': ('eye', EYE + V(0, 0, .005))}
def around(n, off=0.): return [(math.cos(a), math.sin(a), math.degrees(a)) for a in (np.arange(n) + off) * 2 * math.pi / n]
def bolts(n, r, z, bone, atlas='upper', size=.011, at=None, off=0., hexed=True): [B.bolt((r * c, r * s, z), (0, 0, 1), bone, atlas, size, at, hexed=hexed) for c, s, _ in around(n, off)]
def sweep(path, sect, sizes):
    """A bar of one section, laid along a line in the X-Z plane of its frame; sizes: (width, height) at each place."""
    p = curve(path, len(sizes)); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; o = np.cross(t, (0, 1, 0)); n = len(sect); k = len(p)
    v = np.vstack([p[i] + np.outer(sect[:, 0] * sizes[i][0], (0, 1, 0)) + np.outer(sect[:, 1] * sizes[i][1], o[i]) for i in range(k)]); return v, [(a * n + j, (a + 1) * n + j, (a + 1) * n + (j + 1) % n, a * n + (j + 1) % n) for a in range(k - 1) for j in range(n)] + [tuple(range(n)), tuple(range((k - 1) * n, k * n))[::-1]]

# ---- the foot ----------------------------------------------------------------------------------------------------------------
A(lathe([(0, .035), (.150, .035), (.165, .050), (.165, .110), (.145, .130), (.118, .150), (.112, .200), (0, .200)], 40, .010), 'iron', 'hips', 'base'); bolts(6, .140, .128, 'hips', 'base', .012, None, .5)
sect = rounded([(-1, -1), (1, -1), (.62, 1), (-.62, 1)], .30, 3, True)
for i, d in enumerate((-90, 38, 142)):
    m = turn('Z', d); W = np.linspace(0, 1, 12); A(sweep([(.12, 0, .100), (.22, 0, .108), (.33, 0, .078), (.44, 0, .040)], sect, [(.058 - .016 * w, .046 - .022 * w) for w in W]), 'paint', 'hips', 'base', m)
    A(lathe([(0, 0), (.072, 0), (.072, .016), (.060, .028), (.036, .034), (0, .034)], 28, .005), 'iron', 'hips', 'base', m @ move(.435, 0, 0)); B.bolt((.435, 0, .055 if i else .055), (0, 0, 1), 'hips', 'base', .021, m, hexed=True); A(lathe([(.034, .030), (.034, .056), (0, .058)], 18, .004), 'steel', 'hips', 'base', m @ move(.435, 0, 0))
    v = np.array([(.105, y, .19) for y in (-.009, .009)] + [(.105, y, .345) for y in (-.009, .009)] + [(.135, y, .345) for y in (-.009, .009)] + [(.33, y, .098) for y in (-.009, .009)] + [(.30, y, .085) for y in (-.009, .009)]); k = 5; A((v, [tuple(range(0, 10, 2)), tuple(range(1, 10, 2))[::-1]] + [(2 * j, 2 * j + 1, 2 * ((j + 1) % k) + 1, 2 * ((j + 1) % k)) for j in range(k)]), 'paint', 'hips', 'base', m, bevel=.003)     # a gusset
# ---- the column: a plated shaft, the boot, the neck ------------------------------------------------------------------------------
A(lathe([(.095, .16), (.095, .400), (.112, .405), (.112, .430), (.09, .430)], 36, .005), 'paint', 'hips', 'base'); A(lathe([(.113, .345), (.122, .345), (.122, .375), (.113, .375)], 36, .003), 'pale', 'hips', 'base'); A(lathe([(.094, .215), (.106, .215), (.106, .243), (.094, .243)], 36, .003), 'steel', 'hips', 'base')
bend = lambda v: (lambda t: {'mast': t, 'hips': 1 - t})(np.clip((np.asarray(v)[:, 2] - .425) / .09, 0, 1)); R = [(.106 if k % 2 else .082, .420 + k * .0070) for k in range(15)]; A(lathe([(.08, .415)] + R + [(.08, .525)], 36, 0, 1), 'rubber', bend, 'base')
for z, b in ((.424, 'hips'), (.516, 'mast')): A(lathe([(.094, z - .009), (.1125, z - .009), (.1125, z + .009), (.094, z + .009)], 36, .002), 'steel', b, 'base'); A(box(.030, .022, .020, .003), 'steel', b, 'base', move(.0, -.118, z)); B.bolt((.017, -.118, z), (1, 0, 0), b, 'base', .007, hexed=True)
A(lathe([(.09, .525), (.112, .525), (.112, .550), (.098, .560), (.098, .690), (.118, .700), (.118, .735), (.100, .750), (.060, .752), (.060, .80)], 36, .005), 'paint', 'mast', 'base'); A(lathe([(.0985, .585), (.104, .590), (.104, .612), (.0985, .617)], 36, .002), 'pale', 'mast', 'base'); bolts(8, .109, .734, 'mast', 'base', .008)
# on it: a box with a dial and a switch, conduits held by clamps, one loose loop of cable
m = move(0, .142, .30); A(box(.150, .085, .190, .010, 2), 'pale', 'hips', 'base', m); A(box(.120, .010, .155, .004), 'pale', 'hips', 'base', m @ move(0, .046, 0)); g = m @ move(-.022, .050, .030) @ turn('X', -90); A(lathe([(.031, 0), (.031, .012), (.026, .015), (.023, .013), (.023, .006), (0, .006)], 22, .002), 'brass', 'hips', 'base', g); A(box(.003, .022, .002, 0), 'red', 'hips', 'base', g @ turn('Z', 35) @ move(0, .008, .009))
for x, z in ((.052, .068), (-.052, .068), (.052, -.068), (-.052, -.068)): B.bolt((x, .051, z), (0, 1, 0), 'hips', 'base', .006, m)
A(tube([(.036, .191, .27), (.036, .210, .275), (.036, .222, .300)], .0055, 8, 8), 'steel', 'hips', 'base'); A(ball(.010, 10, 6), 'red', 'hips', 'base', move(.036, .224, .305))
A(tube([(.052, .125, .39), (.060, .150, .46), (.058, .158, .53), (.050, .125, .60), (.045, .100, .665)], .014, 12, 24, 20, .14), 'rubber', bend, 'base'); A(tube([(-.05, .14, .39), (-.075, .155, .45), (-.088, .150, .53), (-.080, .105, .60), (-.070, .080, .66)], .010, 10, 22), 'copper', bend, 'base'); A(tube([(-.03, .14, .39), (-.10, .20, .43), (-.155, .16, .53), (-.135, .06, .63), (-.115, .015, .715)], .0075, 8, 24), 'rubber', bend, 'base')
for x, y, z in ((.045, .102, .655), (-.071, .083, .648)): A(lathe([(.014, -.012), (.022, -.012), (.022, .012), (.014, .012)], 14, .003), 'steel', 'mast', 'base', move(x, y, z))
A(tube([(.06, .10, .205), (.10, .13, .14), (.13, .21, .075), (.16, .30, .020)], .017, 12, 18, 18, .15), 'rubber', 'hips', 'base')
# ---- the yoke ----------------------------------------------------------------------------------------------------------------------
A(lathe([(.05, .775), (.112, .775), (.120, .785), (.120, .815), (.100, .830), (0, .832)], 40, .005), 'steel', 'turn', 'yoke')
for c, s, d in around(44): A(box(.012, .009, .026, .0015), 'steel', 'turn', 'yoke', turn('Z', d) @ move(.122, 0, .800))
sq = rounded([(-1, -1), (1, -1), (1, 1), (-1, 1)], .34, 3, True)
for s in (1, -1):
    A(sweep([(s * .02, 0, .845), (s * .12, 0, .850), (s * .185, 0, .900), (s * .192, 0, 1.0), (s * .192, 0, 1.075)], sq, [(.080 - .022 * w, .030 - .010 * w) for w in np.linspace(0, 1, 16)]), 'paint', 'turn', 'yoke'); q = move(s * .200, 0, AX[2]) @ turn('Y', s * 90)
    A(lathe([(0, -.03), (.066, -.03), (.066, .014), (.054, .022), (.040, .022), (.034, .016), (.026, .016), (.022, .034), (0, .036)], 30, .004), 'steel', 'turn', 'yoke', q); bolts(6, .053, .020, 'turn', 'yoke', .007, q)
    a, b = V(s * .150, .060, .865), V(s * .128, .200, 1.000); L = np.linalg.norm(b - a); m = frame(a, b); A(lathe([(0, 0), (.018, 0), (.018, L * .55), (.013, L * .58), (0, L * .58)], 16, .003), 'iron', 'turn', 'yoke', m); A(lathe([(.009, L * .3), (.009, L), (0, L)], 12, .002), 'steel', 'gun', 'yoke', m)
# ---- the gun ------------------------------------------------------------------------------------------------------------------------
H = move(*AX) @ turn('X', 90)                                       # its Z runs forward, its -Y is down
hull = Loft([(-.31, .070, .070, .010, 2.6), (-.27, .100, .096, .008, 2.8), (-.12, .122, .112, .0, 3.0), (.08, .124, .110, -.002, 3.0), (.22, .108, .092, -.014, 2.8), (.32, .080, .074, -.030, 2.4), (.355, .066, .062, -.035, 2.2)])
v, f = grid(hull.skin(-.31, .355, 16, 40), True); f += [tuple(range(40))[::-1], tuple(range(len(v) - 40, len(v)))]; A((v, f), 'iron', 'gun', 'gun', H)
def patch(z0, z1, a0, a1, out=.014, rows=9, cols=12, cut=0., skew=0.): T, U = np.meshgrid(np.linspace(0, 1, rows), np.linspace(0, 1, cols), indexing='ij'); return hull(z0 + (z1 - z0) * T + cut * (2 * U - 1) ** 2 * (1 - T) + skew * U, a0 + (a1 - a0) * U, out)
K = dict(flush=True, thick=.015, bevel=.004, step=.055, boltr=.0060, inset=.016, at=H)
for s in (1, -1):
    B.plate(patch(-.115, .200, s * 52, s * 128, .016, skew=0), 'paint', 'gun', 'gun', bolts='tb', **K); B.plate(patch(-.285, -.125, s * 48, s * 132, .013), 'pale', 'gun', 'gun', bolts='tb', **K); B.plate(patch(.205, .335, s * 40, s * 138, .014), 'paint', 'gun', 'gun', bolts='t', **K); B.plate(patch(-.24, .16, s * 6, s * 44, .012), 'pale', 'gun', 'gun', bolts='lr', **(K | dict(step=.09)))
B.plate(patch(-.265, .10, 136, 224, .015, 9, 18), 'paint', 'gun', 'gun', bolts='tb', **K); B.plate(patch(.115, .325, 144, 216, .013, 8, 14), 'pale', 'gun', 'gun', bolts='b', **K)
A(box(.012, .30, .022, .003), 'steel', 'gun', 'gun', move(0, .085, AX[2] + .137)); [A(box(.030, .014, .013, .002), 'steel', 'gun', 'gun', move(0, y, AX[2] + .146)) for y in np.linspace(-.05, .22, 11)]          # a rail along the top
A(tube([(0, .035, AX[2] + .14), (0, .045, AX[2] + .195), (0, .10, AX[2] + .207), (0, .165, AX[2] + .195), (0, .175, AX[2] + .14)], .012, 10, 24), 'rubber', 'gun', 'gun')
A(lathe([(0, 0), (.060, 0), (.066, .010), (.066, .115), (.050, .135), (.022, .142), (0, .143)], 32, .006), 'iron', 'gun', 'gun', move(0, .285, AX[2] - .005) @ turn('X', -90))                                             # the motor behind
for c, s, d in around(20): A(box(.012, .0045, .082, .001), 'iron', 'gun', 'gun', move(0, .285, AX[2] - .005) @ turn('X', -90) @ turn('Z', d) @ move(.070, 0, .064))
A(tube([(.03, .40, AX[2] - .02), (.075, .44, AX[2] - .07), (.105, .34, AX[2] - .135), (.09, .20, AX[2] - .150), (.06, .11, AX[2] - .135)], .012, 12, 28, 26, .15), 'rubber', 'gun', 'gun')
F = move(*BORE) @ turn('X', 90)                                                                                                                                        # six barrels in their clamps
A(lathe([(.052, .345), (.078, .345), (.084, .352), (.084, .385), (.074, .396), (.052, .396)], 32, .004), 'steel', 'gun', 'gun', F); bolts(6, .068, .393, 'gun', 'gun', .006, F)
for c, s, d in around(6): m = F @ move(.036 * c, .036 * s, 0); A(lathe([(.0145, .37), (.0145, .62), (.0125, .625), (.0125, .865), (.0155, .868), (.0155, .895), (.0075, .895), (.0075, .84)], 14, .0015), 'steel', 'spin', 'gun', m); A(lathe([(.0075, .842), (0, .842)], 8, 0, 1), 'soot', 'spin', 'gun', m)
A(lathe([(.015, .37), (.015, .80), (0, .802)], 14, .002), 'iron', 'spin', 'gun', F)
for z, h, r in ((.415, .020, .058), (.600, .013, .055), (.760, .011, .053), (.846, .010, .054)):
    t = np.arange(48) * 2 * math.pi / 48; w = r + .0045 * np.cos(6 * t); k = 48; q = np.vstack([np.c_[w * g * np.cos(t), w * g * np.sin(t), np.full(k, y)] for y, g in ((z - h, .94), (z - h + .002, 1), (z + h - .002, 1), (z + h, .94))]); A((q, [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for i in range(3) for j in range(k)] + [tuple(range(k))[::-1], tuple(range(3 * k, 4 * k))]), 'iron', 'spin', 'gun', F); [B.bolt((.015 * c * 1.6, .015 * s * 1.6, z + h), (0, 0, 1), 'spin', 'gun', .004, F) for c, s, _ in around(3)]
T_, U = np.meshgrid(np.linspace(.395, .59, 7), np.radians(np.linspace(35, 145, 14)), indexing='ij'); B.plate(put(F, np.stack([.082 * np.cos(U), .082 * np.sin(U), T_], -1).reshape(-1, 3)).reshape(7, 14, 3), 'paint', 'gun', 'gun', .008, .002, bolts='lr', step=.05, boltr=.0045, inset=.010, away=BORE + V(0, -.5, 0))        # a shroud over them
# ---- the box it feeds from -----------------------------------------------------------------------------------------------------------
m = move(.345, .035, .930); A(box(.150, .300, .235, .016, 2), 'paint', 'turn', 'yoke', m); A(box(.160, .310, .030, .006), 'paint', 'turn', 'yoke', m @ move(0, 0, .105)); A(box(.040, .16, .04, .006), 'iron', 'turn', 'yoke', move(.250, .02, .88)); A(box(.030, .11, .10, .006), 'iron', 'turn', 'yoke', move(.226, .0, .92))
for y in (-.095, 0, .095): A(box(.006, .018, .19, .002), 'paint', 'turn', 'yoke', m @ move(.077, y, -.012))
for y in (-.10, .10): A(box(.014, .030, .055, .003), 'steel', 'turn', 'yoke', m @ move(.083, y, .078)); A(tube([put(m, V(.090, y - .010, .055)), put(m, V(.098, y - .010, .035)), put(m, V(.098, y + .010, .035)), put(m, V(.090, y + .010, .055))], .0028, 6, 10), 'steel', 'turn', 'yoke')
A(tube([put(m, V(0, -.045, .120)), put(m, V(0, -.040, .150)), put(m, V(0, .040, .150)), put(m, V(0, .045, .120))], .007, 8, 18), 'steel', 'turn', 'yoke')
belt = curve([(.330, -.115, .985), (.325, -.170, 1.035), (.260, -.195, 1.060), (.180, -.195, 1.045), (.115, -.190, 1.020)], 24); t = np.gradient(belt, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]
for i in range(24):
    z = t[i]; x = np.cross(V(0, 1, 0), z); x /= np.linalg.norm(x); y = np.cross(z, x); m = np.eye(4); m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, y, z, belt[i]; share = i / 23.; w = {'gun': share, 'turn': 1 - share}
    A(box(.026 if i % 2 else .021, .070 if i % 2 else .064, .0125, .002), 'steel' if i % 2 else 'iron', (lambda w: lambda v: {b: np.full(len(v), x) for b, x in w.items()})(w), 'yoke', m)
A(box(.055, .085, .075, .008), 'iron', 'turn', 'yoke', move(.330, -.105, .955)); A(box(.030, .085, .060, .006), 'iron', 'gun', 'gun', move(.122, -.190, 1.018))
# ---- the eyes ---------------------------------------------------------------------------------------------------------------------------
E = move(*EYE); A(box(.075, .10, .050, .010, 2), 'iron', 'gun', 'gun', move(0, -.145, 1.140)); A(lathe([(.028, -.05), (.028, .01), (0, .012)], 18, .003), 'steel', 'gun', 'gun', move(0, -.14, 1.165))
body = rounded([(-.088, -.034), (.070, -.040), (.088, -.012), (.080, .036), (-.070, .042), (-.092, .012)], .012, 3, True); k = len(body); v = np.vstack([np.c_[body[:, 0] * g, np.full(k, y), body[:, 1] * g] for y, g in ((.095, .72), (.075, .92), (.03, 1), (-.045, 1), (-.052, .95))]); A((v, [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for i in range(4) for j in range(k)] + [tuple(range(k))[::-1], tuple(range(4 * k, 5 * k))]), 'paint', 'eye', 'gun', E)
def lens(x, z, r):
    m = E @ move(x, -.045, z) @ turn('X', 90); A(lathe([(r * 1.30, -.01), (r * 1.30, .018), (r * 1.18, .024), (r * 1.02, .024), (r, .006)], 28, .002), 'steel', 'eye', 'gun', m); A(lathe([(r, .006), (r * .8, .013), (r * .4, .018), (0, .020)], 24, 0, 1), 'lens', 'eye', 'glow', m); A(lathe([(r * .42, .016), (r * .3, .020), (0, .0225)], 16, 0, 1), 'core', 'eye', 'glow', m); A(ring([(r * .70 * c, r * .70 * s, .0148) for c, s, _ in around(20)], r * .04, 6), 'iron', 'eye', 'gun', m)
lens(.036, .000, .0285); lens(-.044, .006, .0175); A(lathe([(.007, .0), (.007, .006), (0, .008)], 10, .001), 'lamp', 'eye', 'glow', E @ move(-.044, -.050, -.024) @ turn('X', 90))
T_, U = np.meshgrid(np.linspace(0, 1, 6), np.linspace(-1, 1, 16), indexing='ij'); B.plate(np.stack([EYE[0] + U * .100, EYE[1] - .035 - T_ * (.060 - .020 * U ** 2), EYE[2] + .050 - .018 * np.abs(U) ** 3 - .010 * T_], -1), 'pale', 'eye', 'gun', .006, .002, bolts='b', step=.05, boltr=.004, inset=.010, away=EYE)
T_, U = np.meshgrid(np.radians(np.linspace(55, 100, 6)), np.linspace(-1, 1, 14), indexing='ij'); B.plate(np.stack([EYE[0] + U * .080, EYE[1] - .020 - .060 * np.cos(T_), EYE[2] + .005 + .050 * np.sin(T_)], -1), 'iron', 'lid', 'gun', .003, .0008, away=EYE + V(0, 0, .005))
A(tube([(.06, -.125, 1.19), (.075, -.07, 1.21), (.060, -.02, 1.19), (.045, .0, 1.165)], .006, 8, 16), 'rubber', 'gun', 'gun'); A(tube([(-.075, .16, 1.13), (-.078, .165, 1.22), (-.082, .172, 1.30)], .0030, 6, 6), 'steel', 'gun', 'gun'); A(lathe([(.011, -.01), (.011, .012), (.006, .024), (0, .024)], 12, .002), 'rubber', 'gun', 'gun', move(-.075, .16, 1.128))

# ---- surfaces, bones -----------------------------------------------------------------------------------------------------------------------
if 'count' in ARG: print('all', B.triangles()); sys.exit()
bpy.ops.wm.read_factory_settings(use_empty=True)
LOOKS |= {'paint': dict(kind='paint', tone='3f5158', alt='324248', under='5a4636'), 'pale': dict(kind='paint', tone='9a927c', alt='857c66', under='5b4a35'), 'red': dict(kind='paint', tone='8a2a1c', alt='6e2217', under='5b3a28'), 'soot': dict(kind='soft', tone='0b0908', alt='060505', rough=.95)}
mats = {k: surface(k, LOOKS[k], .30) for k in {q['mat'] for q in B.parts} if k in LOOKS}; mats['lens'] = glow(f'{NAME}_lens', 'c4650c', .8, '2a1203'); mats['core'] = glow(f'{NAME}_core', 'ffb347', 6., '6a3a10'); mats['lamp'] = glow(f'{NAME}_lamp', 'ff2a12', 2.5, '6a1208')
arm = rig(NAME, JOINTS); made = build(B, mats, arm); print(NAME, 'triangles', {k: sum(len(p.vertices) - 2 for p in o.data.polygons) for k, o in made.items()}, B.triangles())
P = np.vstack([q['v'] for q in B.parts]); print('from', P.min(0).round(2), 'to', P.max(0).round(2))
M = Mover(arm, JOINTS); M.moving = ('hips', 'gun'); O = (0, 0, 0); S = lambda t, k=1, o=0.: math.sin(2 * math.pi * (k * t + o))
def idle(t):
    """It looks along the horizon, tips its head at what it finds, and the barrels creep round by one."""
    k = lambda *r: key(t, *r); b = k((0, 0), (.14, -34), (.165, -31.5), (.19, -32), (.40, -32), (.58, 30), (.605, 27.5), (.63, 28), (.86, 28), (.985, -1), (1, 0)); lid = max(math.exp(-((t - c) / .007) ** 2) for c in (.27, .285, .70, .93))
    return {'mast': (.5 * S(t, 2), .5 * S(t, 1, .2), 0), 'turn': (0, 0, b), 'gun': (k((0, 0), (.20, 0), (.27, 7), (.38, 7), (.48, -2), (.66, -2), (.72, -9), (.82, -9), (.94, 0), (1, 0)) + .3 * S(t, 5), 0, 0), 'eye': (k((0, 0), (.24, 0), (.29, 6), (.36, 6), (.42, 0), (1, 0)), k((0, 0), (.24, 0), (.28, 14), (.36, 14), (.42, 0), (.70, 0), (.74, -11), (.82, -11), (.88, 0), (1, 0)), k((0, 0), (.08, -20), (.17, 0), (.42, 0), (.50, 22), (.60, 0), (1, 0))), 'lid': (58 * lid, 0, 0), 'spin': (0, k((0, 0), (.48, 0), (.54, 63), (.57, 60), (1, 60)), 0)}, {}, None
def walk(t): return {'mast': (S(t, 2), S(t), 0), 'turn': (0, 0, 9 * S(t)), 'gun': (2 * S(t, 2), 0, 0), 'eye': (0, 0, 10 * S(t, 1, .12) - 6 * S(t))}, {}, None
def attack(t):
    """The barrels wind up, the post braces, and while they run it shakes from the foot to the brow; then they run down."""
    k = lambda *r: key(t, *r); run = np.clip((t - .30) / .02, 0, 1) * np.clip((.76 - t) / .02, 0, 1); r = 5 * max(0, t - .06) ** 2 / .5 * 360 / 5 if t < .30 else None; W = np.linspace(0, t, 60); speed = np.interp(W, [0, .06, .30, .76, 1], [0, 0, 1, 1, 0]); total = np.trapezoid(np.interp(np.linspace(0, 1, 400), [0, .06, .30, .76, 1], [0, 0, 1, 1, 0]), dx=1 / 399); a = np.trapezoid(speed, W) / total * 1080
    q = math.sin(t * 48 * 2.2); w = math.sin(t * 48 * 1.7 + 1)
    return {'mast': (k((0, 0), (.24, 4), (.34, -2.2), (.74, -2.6), (.86, 1), (1, 0)) + run * .5 * q, run * .4 * w, 0), 'turn': (0, 0, run * .7 * w + k((0, 0), (.14, 4), (.24, 0), (1, 0))), 'gun': (k((0, 0), (.12, -7), (.26, 1), (.34, -1.6), (.74, -1.8), (.88, 3), (1, 0)) + run * .6 * q, 0, 0), 'spin': (0, a, 0), 'eye': (run * 1.2 * w, 0, 0), 'lid': (k((0, 0), (.18, 24), (.80, 24), (1, 0)), 0, 0)}, {'gun': (0, .016 * run * (.7 + .3 * q), 0)}, None
def hit(t): k = lambda *r: key(t, *r); return {'mast': k((0, O), (.16, (-10, 6, 0)), (.40, (5, -3, 0)), (.66, (-2, 1, 0)), (1, O)), 'turn': k((0, O), (.17, (0, 0, 17)), (.42, (0, 0, -7)), (.7, (0, 0, 2)), (1, O)), 'gun': k((0, O), (.20, (12, 0, 0)), (.45, (-6, 0, 0)), (1, O)), 'eye': k((0, O), (.13, (-14, 12, -18)), (.40, (6, -5, 9)), (1, O)), 'lid': k((0, O), (.12, (60, 0, 0)), (.34, (60, 0, 0)), (.55, O), (1, O))}, {}, None
FALL = [104., 12.]
def death(t):
    """The post gives in the boot: it staggers, folds over forward and to one side, the gun strikes the ground, and the barrels run out."""
    k = lambda *r: key(t, *r); a, g = FALL; return {'mast': k((0, O), (.10, (-13, 5, 0)), (.24, (6, -4, 0)), (.32, (10, -5, 0)), (.54, (a, -8, 0)), (.60, (a - 5, -8, 0)), (.67, (a, -8, 0)), (1, (a, -8, 0))), 'turn': k((0, O), (.12, (0, 0, 20)), (.30, (0, 0, 9)), (.54, (0, 0, -16)), (1, (0, 0, -18))), 'gun': k((0, O), (.12, (-16, 0, 0)), (.30, (-12, 0, 0)), (.54, (-g - 14, 0, 0)), (.60, (-g + 3, 0, 0)), (.67, (-g, 0, 0)), (1, (-g, 0, 0))), 'eye': k((0, O), (.10, (-18, 15, 18)), (.26, (8, -12, -16)), (.54, (14, -10, -8)), (.64, (22, -18, -14)), (1, (22, -18, -14))), 'lid': k((0, O), (.08, (55, 0, 0)), (.14, O), (.22, (60, 0, 0)), (.30, (10, 0, 0)), (.66, (16, 0, 0)), (.88, (82, 0, 0)), (1, (82, 0, 0))), 'spin': (0, k((0, 0), (.5, 40), (.62, 170), (.85, 250), (1, 260)), 0)}, {}, None
def lowest(skip=()):
    d = bpy.context.evaluated_depsgraph_get(); r = 9.
    for k_, o in made.items():
        if k_ in skip: continue
        me = o.evaluated_get(d).data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); r = min(r, float(v[2::3].min()))
    return r
if any(k in ARG for k in ('move', 'bake', 'probe')):                       # how far it can fall before the gun meets the ground
    lo, hi = 60., 150.
    for _ in range(14):
        FALL[0] = (lo + hi) / 2; M.show(*death(1.))
        if lowest(('base',)) > 0: lo = FALL[0]
        else: hi = FALL[0]
    FALL[0] = lo; M.clear(); print('it falls through %.1f degrees' % lo)
CLIPS = {'idle': (240, idle), 'walk': (40, walk), 'attack': (48, attack), 'hit': (18, hit), 'death': (44, death)}
def views():
    for n, d in (('front', 0), ('three', -38), ('left', 90), ('back', 150)): shoot(f'{NAME}-{n}', (0, -.15, .64), d, 3.3, 1.35, (640, 600), samples=16)
    shoot(f'{NAME}-face', (0, -.25, 1.05), -28, 1.55, 1.30, (640, 600), samples=20); shoot(f'{NAME}-flank', (.1, 0, .98), 62, 1.6, 1.35, (640, 600), samples=16)
def moves(which, size, samples):
    for name, shots in which.items():
        for t in shots: M.show(*CLIPS[name][1](t)); print(name, t, 'lowest %.3f' % lowest(), flush=True); shoot(f'{NAME}-m-{name}{round(t * 100)}', (0, -.25, .60), -58, 3.6, 1.4, size, 50, samples)
    M.clear()
if 'look' in ARG: daylight(); views()
if 'probe' in ARG:
    for name in CLIPS: print(name, 'lowest', [(round(float(t), 2), (M.show(*CLIPS[name][1](t)), round(lowest(), 3))[1]) for t in np.linspace(0, 1, 13)])
if 'move' in ARG: daylight(); moves({'idle': (.3, .76), 'attack': (.13, .5), 'hit': (.17,), 'death': (.12, .46, 1)}, (420, 340), 6)
if 'bake' in ARG:
    bake([o for k_, o in made.items() if k_ != 'glow'], 2048, 6)
    for name, (n, pose) in CLIPS.items(): M.clip(name, n, pose)
    save(arm, list(made.values()), NAME); daylight(); views(); moves({'attack': (.5,), 'death': (1,)}, (460, 380), 10)
