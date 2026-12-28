"""A floor gun: a cast ring bolted down, a plated turret turning on a toothed race, twin guns in open jackets that kick in turn, fed from a drum at its side, and one hooded eye. Our own design. drum_turret.py x look|move|probe|bake"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boss_kit import *
ARG = sys.argv[sys.argv.index('--') + 1:]; NAME = 'drum_turret'; rng = np.random.default_rng(4); B = Body(NAME)
def A(shape, *a, **k): return B.add(outward(shape), *a, **k)
AX = V(0, -.30, .70); EYE = V(.185, -.19, 1.03)
JOINTS = {'hips': (None, V(0, 0, .16)), 'turn': ('hips', V(0, 0, .34)), 'gun': ('turn', AX), 'eye': ('turn', EYE), 'lid': ('eye', EYE + V(0, -.02, .012)), 'barrel_l': ('gun', AX + V(.095, -.30, 0)), 'barrel_r': ('gun', AX + V(-.095, -.30, 0))}
def around(n, off=0.): return [(math.cos(a), math.sin(a), math.degrees(a)) for a in (np.arange(n) + off) * 2 * math.pi / n]
def bolts(n, r, z, bone, size=.013, at=None, off=0., hexed=True):
    for c, s, _ in around(n, off): B.bolt((r * c, r * s, z), (0, 0, 1), bone, r=size, at=at, hexed=hexed)

# ---- what is bolted to the floor --------------------------------------------------------------------------------------------
foot = rounded([(.62 * math.cos(math.radians(22.5 + 45 * k)), .62 * math.sin(math.radians(22.5 + 45 * k))) for k in range(8)], .06, 3, True); n = len(foot)
v = np.vstack([np.c_[foot * k, np.full(n, z)] for k, z in ((1, 0), (1, .030), (.985, .042), (0.5, .042))]); A((v, [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(3) for k in range(n)]), 'iron', 'hips', 'base')
for c, s, _ in around(8, .5): m = move(.545 * c, .545 * s, .042); A(lathe([(.046, 0), (.046, .010), (.026, .012)], 18, .003), 'steel', 'hips', 'base', m); B.bolt((0, 0, .010), (0, 0, 1), 'hips', 'base', .024, m, hexed=True); A(lathe([(.011, .02), (.011, .046), (0, .048)], 10, .002), 'steel', 'hips', 'base', m)
A(lathe([(.50, .040), (.50, .062), (.475, .075), (.455, .11), (.425, .20), (.420, .235), (.450, .250), (.450, .275), (.40, .275)], 56, .010), 'paint', 'hips', 'base')
for c, s, d in around(16): 
    p = np.array([(.42, .235), (.445, .235), (.462, .17), (.490, .10), (.505, .066), (.44, .066)]); v = np.vstack([np.c_[p[:, 0], np.full(6, y), p[:, 1]] for y in (-.011, .011)]); A((v, [tuple(range(6)), tuple(range(6, 12))[::-1]] + [(k, k + 6, (k + 1) % 6 + 6, (k + 1) % 6) for k in range(6)]), 'paint', 'hips', 'base', turn('Z', d), bevel=.003)
A(lathe([(.39, .272), (.428, .272), (.428, .318), (.39, .318)], 72, .003), 'steel', 'hips', 'base')
for c, s, d in around(72): A(box(.024, .017, .040, .003), 'steel', 'hips', 'base', turn('Z', d) @ move(.438, 0, .295))
m = move(-.33, .43, .10) @ turn('Z', 128); A(box(.17, .11, .13, .014, 2), 'iron', 'hips', 'base', m); A(lathe([(.034, 0), (.034, .035), (.026, .045)], 18, .004), 'copper', 'hips', 'base', m @ move(0, .055, .01) @ turn('X', -90))       # where its current comes in
A(tube([put(m, V(0, .09, .01)), put(m, V(0, .17, .0)), put(m, V(.03, .24, -.05)), put(m, V(.09, .27, -.068))], .022, 12, 16, 14, .16), 'rubber', 'hips', 'base')
G = V(.445, -.10, .295); A(lathe([(.030, -.022), (.056, -.022), (.056, .022), (.030, .022)], 20, .004), 'copper', 'hips', 'base', move(.482, -.10, .295))
for c, s, d in around(14): A(box(.016, .013, .036, .002), 'copper', 'hips', 'base', move(.482, -.10, .295) @ turn('Z', d) @ move(.060, 0, 0))
A(lathe([(0, -.13), (.062, -.13), (.070, -.12), (.070, -.02), (.05, -.012), (.02, -.012), (.02, .04), (0, .045)], 24, .005), 'iron', 'hips', 'base', move(.482, -.10, .285)); bolts(4, .055, -.014, 'hips', .007, move(.482, -.10, .285), .5)

# ---- the turret ------------------------------------------------------------------------------------------------------------
A(lathe([(.30, .315), (.405, .315), (.415, .325), (.415, .365), (.39, .385), (.30, .385)], 56, .006), 'iron', 'turn')
shell = Loft([(.37, .385, .37, .05, 2.5), (.44, .425, .40, .06, 2.8), (.62, .440, .41, .07, 3.0), (.80, .405, .39, .08, 2.8), (.92, .320, .33, .09, 2.5), (.965, .24, .25, .10, 2.3)])
v, f = grid(shell.skin(.37, .965, 14, 52), True); f += [tuple(range(52))[::-1], tuple(range(len(v) - 52, len(v)))]; A((v, f), 'iron', 'turn')
def patch(z0, z1, a0, a1, out=.03, rows=9, cols=12, cut=0., skew=0.): T, U = np.meshgrid(np.linspace(0, 1, rows), np.linspace(0, 1, cols), indexing='ij'); return shell(z0 + (z1 - z0) * T + cut * (1 - T) * (2 * U - 1) ** 2 + skew * U * (1 - T), a0 + (a1 - a0) * U, out)
for s in (1, -1):
    B.plate(patch(.60, .90, s * 36, s * 98, .036, cut=.015), 'paint', 'turn', flush=True, thick=.032, bevel=.007, bolts='tb', step=.085, boltr=.0095, inset=.028)
    B.plate(patch(.42, .625, s * 34, s * 100, .026), 'paint', 'turn', flush=True, thick=.024, bevel=.006, bolts='b', step=.085, boltr=.0095, inset=.026)
    B.plate(patch(.44, .88, s * 103, s * 146, .030, cut=.02), 'pale', 'turn', flush=True, thick=.028, bevel=.007, bolts='tblr', step=.085, boltr=.0095, inset=.028)
for k in range(6): z = .52 + k * .052; P = patch(z, z + .040, 151, 209, .030, 4, 12); P[:, :, 1] += np.linspace(.030, 0, 4)[:, None]; B.plate(P, 'iron', 'turn', thick=.007, bevel=.002)                               # louvres at the back
B.plate(np.concatenate([patch(z, z + .001, 149, 211, .040, 2, 14)[:1] for z in (.475, .490, .505)]), 'pale', 'turn', flush=True, thick=.02, bevel=.004); B.plate(np.concatenate([patch(z, z + .001, 149, 211, .040, 2, 14)[:1] for z in (.840, .855, .870)]), 'pale', 'turn', flush=True, thick=.02, bevel=.004)
B.plate(np.concatenate([shell(np.full((1, 61), z), np.linspace(-180, 180, 61)[None], .034) for z in (.905, .920, .935)]), 'iron', 'turn', flush=True, thick=.026, bevel=.005)
# its lid: a round hatch with a wheel, and two eyes to lift it by
T = move(-.055, .135, .955); A(lathe([(.205, -.02), (.205, .012), (.185, .024), (.150, .030), (.142, .042), (.05, .052), (0, .053)], 40, .006), 'paint', 'turn', 'upper', T); bolts(12, .176, .024, 'turn', .008, T)
A(ring([(.058 * c, .058 * s, .088) for c, s, _ in around(24)], .0085, 8), 'red', 'turn', 'upper', T); A(lathe([(.018, .04), (.018, .088), (.010, .096), (0, .096)], 14, .003), 'steel', 'turn', 'upper', T)
for k in range(3): A(box(.112, .010, .009, .002), 'red', 'turn', 'upper', T @ turn('Z', 60 * k + 12) @ move(0, 0, .087))
for x, y in ((-.235, .02), (.21, .235)): A(tube([(x, y - .042, .935), (x, y - .036, .985), (x, y, 1.003), (x, y + .036, .985), (x, y + .042, .935)], .011, 10, 16), 'steel', 'turn')
# ---- the cheeks that carry the guns -------------------------------------------------------------------------------------------
side = rounded([(-.10, -.235), (.115, -.245), (.215, -.10), (.215, .085), (.125, .195), (-.10, .215)], .045, 4, True)      # forward, up
for s in (1, -1):
    k = len(side); v = np.vstack([np.c_[np.full(k, s * x), AX[1] - side[:, 0] * g, AX[2] + side[:, 1] * g] for x, g in ((.212, .985), (.212, 1), (.252, 1), (.262, .965))]); f = [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for i in range(3) for j in range(k)] + [tuple(range(k))[::-1], tuple(range(3 * k, 4 * k))]; A((v, f if s < 0 else [g[::-1] for g in f]), 'paint', 'turn')
    m = move(s * .262, AX[1], AX[2]) @ turn('Y', s * 90); A(lathe([(.098, -.01), (.098, .016), (.080, .026), (.062, .026), (.055, .018), (.040, .018), (.034, .040), (0, .043)], 32, .004), 'steel', 'turn', 'upper', m); bolts(8, .080, .024, 'turn', .0085, m)
    for y, z in ((.165, .055), (.165, -.06), (.085, -.175), (.02, .165), (-.04, -.185)): B.bolt((s * .262, AX[1] - y, AX[2] + z), (s, 0, 0), 'turn', r=.011, hexed=True)
# ---- what tips: the shield, the breech, the guns --------------------------------------------------------------------------------
T_, U = np.meshgrid(np.radians(np.linspace(-62, 66, 16)), np.linspace(-1, 1, 14), indexing='ij'); r = .225 + .016 * (1 - U ** 4); B.plate(np.stack([U * .200, AX[1] - r * np.cos(T_), AX[2] + r * np.sin(T_)], -1), 'pale', 'gun', thick=.030, bevel=.007, bolts='lr', step=.075, boltr=.0085, inset=.022, away=AX)
A(lathe([(0, -.198), (.135, -.198), (.135, .198), (0, .198)], 32, .010), 'iron', 'gun', at=move(*AX) @ turn('Y', 90)); A(box(.33, .34, .20, .020, 2), 'iron', 'gun', at=move(0, AX[1] + .10, AX[2] + .01))
A(lathe([(.030, 0), (.042, 0), (.042, .018), (.034, .024), (.026, .024), (.024, .004), (0, .004)], 20, .003), 'soot', 'gun', at=move(0, AX[1] - .236, AX[2] + .088) @ turn('X', 80))
for s, bone in ((1, 'barrel_l'), (-1, 'barrel_r')):
    m = move(s * .095, AX[1] - .20, AX[2] - .012) @ turn('X', 90)                                                          # its Z runs down the bore
    A(lathe([(.078, -.01), (.078, .050), (.066, .066), (.050, .068), (.050, .0)], 28, .005), 'iron', 'gun', at=m); bolts(6, .066, .060, 'gun', .0065, m)
    A(lathe([(.0455, .05), (.0455, .115), (.050, .119), (.050, .131), (.0455, .135), (.0455, .135)], 24, .002), 'steel', bone, at=m)
    for c, q, d in around(9): A(box(.0065, .020, .300, .002), 'iron', bone, at=m @ turn('Z', d) @ move(.047, 0, .275))
    for z in (.135, .235, .330, .420): A(lathe([(.040, z - .010), (.0535, z - .010), (.0535, z + .010), (.040, z + .010)], 26, .003), 'steel', bone, at=m)
    A(lathe([(.0235, .06), (.0235, .47), (.040, .480), (.043, .490), (.043, .505), (.032, .511), (.032, .522), (.043, .528), (.043, .543), (.032, .549), (.032, .560), (.043, .566), (.043, .588), (.036, .594), (.0195, .594), (.0195, .47)], 24, .002), 'steel', bone, at=m); A(lathe([(.0195, .48), (0, .48)], 12, 0, 1), 'soot', bone, at=m)
    A(lathe([(.017, -.03), (.017, .20), (.012, .205), (.012, .245), (0, .247)], 14, .002), 'copper', 'gun', at=move(s * .095, AX[1] - .215, AX[2] - .118) @ turn('X', 90))                                                      # the brake that takes the kick
A(tube([(-.045, AX[1] - .215, AX[2] - .125), (0, AX[1] - .26, AX[2] - .14), (.045, AX[1] - .215, AX[2] - .125)], .010, 8, 10), 'copper', 'gun')
# ---- the drum it feeds from, on its right ------------------------------------------------------------------------------------------
D = move(-.560, .10, .655) @ turn('Y', 90); A(lathe([(0, -.082), (.150, -.082), (.158, -.070), (.205, -.070), (.214, -.060), (.214, .060), (.205, .070), (.158, .070), (.150, .082), (0, .082)], 48, .005), 'paint', 'turn', 'fine', D)
for c, s, d in around(12): A(box(.018, .010, .120, .003), 'paint', 'turn', 'fine', D @ turn('Z', d) @ move(.217, 0, 0)); A(box(.052, .013, .008, .003), 'pale', 'turn', 'fine', D @ turn('Z', d) @ move(.112, 0, -.084))
A(lathe([(.040, -.080), (.040, -.100), (.030, -.110), (0, -.110)], 20, .004), 'steel', 'turn', 'fine', D); A(tube([put(D, V(-.09, -.05, -.082)), put(D, V(-.09, -.05, -.118)), put(D, V(-.09, .05, -.118)), put(D, V(-.09, .05, -.082))], .0085, 8, 18), 'steel', 'turn', 'fine')
A(box(.11, .20, .05, .010), 'iron', 'turn', 'fine', move(-.47, .10, .435)); A(box(.05, .16, .10, .010), 'iron', 'turn', 'fine', move(-.465, .10, .50))
belt = curve([(-.555, -.02, .855), (-.545, -.115, .905), (-.455, -.225, .905), (-.330, -.270, .845), (-.215, -.265, .775)], 24); t = np.gradient(belt, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]
for i in range(1, 23):
    z = t[i]; x = np.cross(V(0, 0, 1), z); x /= np.linalg.norm(x); y = np.cross(z, x); m = np.eye(4); m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, y, z, belt[i]; w = lambda i: (lambda v: v)
    A(box(.104 if i % 2 else .096, .040 if i % 2 else .034, .019, .003), 'steel' if i % 2 else 'iron', 'turn', 'fine', m)
A(box(.12, .055, .045, .008), 'iron', 'turn', 'fine', move(-.557, .0, .846) @ turn('X', 24)); A(box(.075, .125, .075, .010), 'iron', 'turn', 'fine', move(-.225, -.268, .775) @ turn('Y', 18))
# ---- on its left: the works that turn it, and their pipes ----------------------------------------------------------------------------
m = move(.505, .09, .60); A(box(.13, .27, .25, .022, 2), 'pale', 'turn', 'fine', m); A(box(.014, .21, .19, .006), 'pale', 'turn', 'fine', m @ move(.068, 0, 0))
for y in (-.085, .085):
    for z in (-.075, .075): B.bolt((.074, y, z), (1, 0, 0), 'turn', 'fine', .0085, m, hexed=True)
for k in range(5): A(box(.010, .120, .010, .002), 'iron', 'turn', 'fine', m @ move(.076, 0, -.045 + k * .0225))
for k, (y, r) in enumerate(((.045, .017), (.0, .017), (-.045, .013))): P = [(.505, .09 + y, .72), (.505 - .01 * k, .085 + y, .80), (.455 - .015 * k, .06 + y, .885), (.35, .045 + y * .8, .925), (.25, .03 + y * .7, .915)]; A(tube(P, r, 12, None, (22, 22, 0)[k], .14), ('rubber', 'rubber', 'copper')[k], 'turn', 'fine'); A(lathe([(r, -.012), (r * 1.6, -.012), (r * 1.6, .016), (r, .016)], 14, .003), 'steel', 'turn', 'fine', frame(V(*P[0]), V(*P[1])))
# ---- the eye ---------------------------------------------------------------------------------------------------------------------
A(lathe([(.062, -.10), (.062, -.075), (.040, -.062), (.034, -.035), (0, -.035)], 24, .004), 'iron', 'turn', 'fine', move(*EYE)); E = move(*EYE) @ turn('X', 90)
A(lathe([(0, -.115), (.045, -.110), (.062, -.085), (.066, -.04), (.066, .045), (.076, .050), (.076, .078), (.062, .080), (.060, .040), (.052, .034)], 32, .004), 'paint', 'eye', 'fine', E)
for z in (-.075, -.055, -.035): A(lathe([(.060, z - .005), (.074, z - .005), (.074, z + .005), (.060, z + .005)], 28, .0015), 'iron', 'eye', 'fine', E)
A(lathe([(.058, .036), (.045, .052), (.025, .062), (0, .066)], 28, 0, 1), 'lens', 'eye', 'glow', E); A(lathe([(.022, .055), (.016, .064), (0, .0685)], 20, 0, 1), 'core', 'eye', 'glow', E); A(ring([(.040 * c, .040 * s, .0545) for c, s, _ in around(24)], .0022, 6), 'iron', 'eye', 'fine', E)
T_, U = np.meshgrid(np.linspace(0, 1, 5), np.radians(np.linspace(18, 162, 16)), indexing='ij'); B.plate(np.stack([EYE[0] + .080 * np.cos(U), EYE[1] - .05 - T_ * (.030 + .060 * np.sin(U) ** 2), EYE[2] + .080 * np.sin(U)], -1), 'pale', 'eye', 'fine', thick=.007, bevel=.002, away=EYE)                  # a brow against the sun
LID = EYE + V(0, -.02, .012); T_, U = np.meshgrid(np.radians(np.linspace(28, 118, 9)), np.linspace(-1, 1, 14), indexing='ij'); B.plate(np.stack([LID[0] + U * .0585, LID[1] - .0665 * np.cos(T_) * np.sqrt(1 - .28 * U ** 2), LID[2] + .0665 * np.sin(T_) * np.sqrt(1 - .28 * U ** 2)], -1), 'iron', 'lid', 'fine', thick=.005, bevel=.001, away=LID)
A(lathe([(.026, -.02), (.026, .008), (.020, .012)], 18, .003), 'iron', 'turn', 'fine', move(.10, .30, .955)); A(lathe([(.019, .006), (.019, .036), (.012, .050), (0, .054)], 18, .004), 'lamp', 'turn', 'glow', move(.10, .30, .955)); [A(tube([(.10 + .023 * c, .30 + .023 * s, .962), (.10 + .024 * c, .30 + .024 * s, .995), (.10, .30, 1.014)], .0022, 6, 8), 'steel', 'turn', 'fine') for c, s, _ in around(4)]

# ---- surfaces, bones ----------------------------------------------------------------------------------------------------------------
if 'count' in ARG: print('all', B.triangles()); sys.exit()
bpy.ops.wm.read_factory_settings(use_empty=True)
LOOKS |= {'paint': dict(kind='paint', tone='8c6a26', alt='775820', under='5b4a35'), 'pale': dict(kind='paint', tone='4d5650', alt='3f4843', under='5a4636'), 'red': dict(kind='paint', tone='8a2a1c', alt='6e2217', under='5b3a28'), 'soot': dict(kind='soft', tone='0b0908', alt='060505', rough=.95)}
mats = {k: surface(k, LOOKS[k], .30) for k in {q['mat'] for q in B.parts} | {'rivet'} if k in LOOKS}; mats['lens'] = glow(f'{NAME}_lens', 'b01208', .8, '2a0503'); mats['core'] = glow(f'{NAME}_core', 'ff3a1a', 6., '6a1208'); mats['lamp'] = glow(f'{NAME}_lamp', 'ff8a1a', 1.6, '7a3208')
arm = rig(NAME, JOINTS); made = build(B, mats, arm); print(NAME, 'triangles', {k: sum(len(p.vertices) - 2 for p in o.data.polygons) for k, o in made.items()}, B.triangles())
P = np.vstack([q['v'] for q in B.parts]); print('from', P.min(0).round(2), 'to', P.max(0).round(2))
M = Mover(arm, JOINTS); M.moving = ('hips', 'turn', 'barrel_l', 'barrel_r'); O = (0, 0, 0); S = lambda t, k=1, o=0.: math.sin(2 * math.pi * (k * t + o)); hold = lambda *r: (lambda t: key(t, *r))
def idle(t):
    """It sweeps: the eye goes first, the guns come after it, and each stop is felt."""
    k = lambda *r: key(t, *r); e = k((0, 0), (.08, 26), (.30, 26), (.36, 34), (.44, 34), (.56, -30), (.78, -30), (.84, -20), (.90, -20), (1, 0)); b = k((0, 0), (.06, 0), (.20, 21), (.23, 19.4), (.26, 20), (.50, 20), (.68, -22), (.71, -20.4), (.74, -21), (.88, -21), (.985, .8), (1, 0)); g = k((0, 0), (.24, 0), (.29, -5), (.42, -5), (.50, 1), (.72, 1), (.76, 4), (.88, 4), (1, 0))
    lid = max(math.exp(-((t - c) / .008) ** 2) for c in (.14, .40, .415, .80)); return {'turn': (0, 0, b), 'eye': (k((0, 0), (.32, -6), (.46, -6), (.58, 7), (.8, 7), (1, 0)), 0, e - b), 'gun': (g + .25 * S(t, 6), 0, 0), 'lid': (62 * lid, 0, 0)}, {}, None
def walk(t): return {'turn': (0, 0, 9 * S(t)), 'eye': (0, 0, 14 * S(t, 1, .12) - 9 * S(t)), 'gun': (2 * S(t, 2), 0, 0)}, {}, None
SHOTS = [(.24 + i * .062, i % 2) for i in range(9)]
def attack(t):
    """The lid narrows, the guns drop onto the mark, and they fire in turn; each round pushes the turret back on its race."""
    kick = [0., 0.]; jolt = 0.; side = 0.
    for c, b in SHOTS:
        if t >= c: d = (t - c) / .040; x = math.exp(-d * 1.3) * min(d * 6, 1); kick[b] = max(kick[b], x); jolt += x; side += x * (1 if b else -1)
    k = lambda *r: key(t, *r); g = k((0, 0), (.10, -5), (.19, 1.5), (.78, 1.5), (1, 0))
    return {'hips': (-.35 * jolt, 0, 0), 'turn': (-.8 * jolt, .3 * side, 1.1 * side + k((0, 0), (.12, 3), (.2, 0), (1, 0))), 'gun': (g - 1.6 * jolt, 0, 0), 'eye': (k((0, 0), (.14, 5), (.8, 5), (1, 0)), 0, -1.1 * side), 'lid': (k((0, 0), (.12, 26), (.82, 26), (1, 0)), 0, 0)}, {'barrel_l': (0, .062 * kick[0], 0), 'barrel_r': (0, .062 * kick[1], 0), 'turn': (0, .004 * jolt, 0)}, None
def hit(t): k = lambda *r: key(t, *r); return {'turn': k((0, O), (.16, (-4.5, 3, 11)), (.38, (2, -1.2, -5)), (.62, (-.8, .4, 2)), (1, O)), 'gun': k((0, O), (.18, (13, 0, 0)), (.42, (-6, 0, 0)), (.68, (2, 0, 0)), (1, O)), 'eye': k((0, O), (.14, (-16, 0, -26)), (.40, (8, 0, 14)), (.7, (-3, 0, -4)), (1, O)), 'lid': k((0, O), (.12, (66, 0, 0)), (.36, (66, 0, 0)), (.55, O), (1, O))}, {}, None
def death(t):
    """The race gives way: it is thrown up on one side, comes down off its ring, and lies tipped on its guns with the lid shut."""
    k = lambda *r: key(t, *r); return {'turn': k((0, O), (.10, (-9, 5, -7)), (.22, (-4, 3, -16)), (.44, (22, -9, -24)), (.52, (18.5, -8, -25)), (.60, (21, -9, -25)), (1, (21, -9, -25))), 'gun': k((0, O), (.12, (-17, 0, 0)), (.30, (-10, 0, 0)), (.50, (17, 0, 0)), (.58, (12, 0, 0)), (.68, (16, 0, 0)), (1, (16, 0, 0))), 'eye': k((0, O), (.10, (-22, 0, 26)), (.24, (10, 0, -30)), (.40, (-6, 0, 12)), (.62, (26, 9, 16)), (.72, (21, 9, 16)), (1, (23, 9, 16))), 'lid': k((0, O), (.08, (60, 0, 0)), (.14, (5, 0, 0)), (.22, (70, 0, 0)), (.30, (12, 0, 0)), (.64, (20, 0, 0)), (.86, (88, 0, 0)), (1, (88, 0, 0)))}, {'turn': k((0, O), (.12, (0, .02, .055)), (.24, (0, .01, .045)), (.44, (0, -.115, -.015)), (.52, (0, -.12, .004)), (.60, (0, -.12, -.015)), (1, (0, -.12, -.015))), 'barrel_l': (0, .045 * k((0, 0), (.45, 0), (.52, 1), (1, 1)), 0)}, None
CLIPS = {'idle': (240, idle), 'walk': (40, walk), 'attack': (48, attack), 'hit': (18, hit), 'death': (44, death)}
def lowest():
    d = bpy.context.evaluated_depsgraph_get(); r = 9.
    for o in made.values(): me = o.evaluated_get(d).data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); r = min(r, float(v[2::3].min()))
    return r
def views():
    for n, d in (('front', 0), ('three', -38), ('left', 90), ('back', 150)): shoot(f'{NAME}-{n}', (0, -.12, .58), d, 3.5, 1.35, (640, 600), samples=16)
    shoot(f'{NAME}-face', (0, -.35, .82), -28, 1.7, 1.15, (640, 600), samples=20); shoot(f'{NAME}-flank', (.1, 0, .72), 62, 1.8, 1.25, (640, 600), samples=16)
def moves(which, size, samples):
    for name, shots in which.items():
        for t in shots: M.show(*CLIPS[name][1](t)); print(name, t, 'lowest %.3f' % lowest(), flush=True); shoot(f'{NAME}-m-{name}{round(t * 100)}', (0, -.2, .55), -58, 3.4, 1.4, size, 50, samples)
    M.clear()
if 'look' in ARG: daylight(); views()
if 'probe' in ARG:
    for name in CLIPS: print(name, 'lowest', [(round(float(t), 2), (M.show(*CLIPS[name][1](t)), round(lowest(), 3))[1]) for t in np.linspace(0, 1, 13)])
if 'move' in ARG: daylight(); moves({'idle': (.3, .7), 'attack': (.13, .26, .34), 'hit': (.17,), 'death': (.12, .46, 1)}, (420, 340), 6)
if 'bake' in ARG:
    bake([o for k_, o in made.items() if k_ != 'glow'], 2048, 6)
    for name, (n, pose) in CLIPS.items(): M.clip(name, n, pose)
    save(arm, list(made.values()), NAME); daylight(); views(); moves({'attack': (.34,), 'death': (1,)}, (460, 380), 10)
