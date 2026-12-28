"""A thing held up by its own gas: bladders under thin skin, a maw that hangs forward, two tongues that lash, a tail coiled on the ground to stand and spring from. Our own design. floater.py x look|move|probe|bake"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flesh import *
from mathutils.bvhtree import BVHTree
ARG = sys.argv[sys.argv.index('--') + 1:]; NAME = 'floater'; rng = np.random.default_rng(8); B = Body(NAME); m_ = lambda p: np.asarray(p, float) * [-1, 1, 1]
COIL = [V(-.30, -.10, .050), V(-.21, .10, .056), V(.02, .22, .064), V(.23, .12, .074), V(.25, -.10, .086), V(.09, -.23, .100), V(-.10, -.16, .122), V(-.13, .02, .165), V(-.02, .13, .245), V(.01, .15, .42), V(0, .11, .62), V(0, .02, .80), V(0, -.07, .97)]
HEAD = V(0, -.14, 1.05)
JOINTS = {'hips': (None, V(0, .12, .20)), 'stem1': ('hips', V(0, .15, .38)), 'stem2': ('stem1', V(0, .11, .60)), 'neck': ('stem2', V(0, .01, .82)), 'head': ('neck', HEAD), 'jaw': ('head', V(0, -.20, 1.00)), 'tail1': ('hips', V(.10, -.21, .10)), 'tail2': ('tail1', V(.02, .22, .064)), 'tail3': ('tail2', V(-.24, .04, .055)), 'gas_top': ('neck', V(0, .10, 1.10)),
          'tongue1_l': ('head', V(.030, -.36, 1.02)), 'tongue2_l': ('tongue1_l', V(.045, -.62, .97)), 'tongue3_l': ('tongue2_l', V(.06, -.82, .88))}
JOINTS |= {k[:-1] + 'r': (p[:-1] + 'r' if p.endswith('_l') else p, m_(q)) for k, (p, q) in JOINTS.items() if k.endswith('_l')}
for s, f in (('l', V), ('r', lambda *a: m_(V(*a)))): JOINTS |= {f'gas_{s}': ('neck', f(.14, .06, 1.02)), f'feel1_{s}': ('jaw', f(.10, -.40, .90)), f'feel2_{s}': (f'feel1_{s}', f(.13, -.46, .74))}

# ---- the body --------------------------------------------------------------------------------------------------------------------------------
F = Flesh(.045, wet=.20, raw=.0, shell=0., fold=.4); C_, O_ = F.chain, F.blob
C_(COIL, [.012, .036, .056, .070, .080, .086, .092, .100, .108, .104, .092, .098, .110], [(0, 'tail3'), (.13, 'tail3'), (.20, 'tail2'), (.31, 'tail2'), (.38, 'tail1'), (.47, 'tail1'), (.56, 'hips'), (.68, 'hips'), (.75, 'stem1'), (.80, 'stem1'), (.86, 'stem2'), (.92, 'neck'), (1, 'neck')], k=.022, n=60, fold=[.5, .8, .9, .9, .8, .7, .6], wet=[.5, .35, .25, .2, .2, .25, .3])
for s in (1, -1): C_([(s * .055, .20, .30), (s * .080, .15, .52), (s * .085, .05, .72), (s * .10, -.05, .92)], [.022, .044, .046, .030], [(0, 'hips'), (.35, 'stem1'), (.7, 'stem2'), (1, 'neck')], k=.035, fold=.4)
C_([(0, .235, .30), (0, .20, .50), (0, .115, .72)], [.020, .036, .030], [(0, 'hips'), (.5, 'stem1'), (1, 'stem2')], k=.03, fold=.4)
C_([(0, .06, .34), (0, .015, .56), (0, -.07, .75), (0, -.17, .90)], [.050, .066, .076, .070], [(0, 'hips'), (.35, 'stem1'), (.7, 'stem2'), (1, 'neck')], k=.04, raw=.75, wet=.7, fold=1.)                    # its belly, bare and folded
# what makes a body of the hose: scutes down its back, a pleated flap along each side, warts, a swallowed meal
for i, t in enumerate(np.linspace(.50, .955, 13)): p = curve(COIL, 200)[int(t * 199)]; q = curve(COIL, 200)[int(t * 199) - 2]; d = (p - q) / np.linalg.norm(p - q); n = V(0, 1, 0) if t > .72 else V(.10, .35, .9) if t < .62 else V(0, .75, .65); n = n - d * (n @ d); n /= np.linalg.norm(n); u = np.cross(d, n); m = np.eye(4); m[:3, 0] = u; m[:3, 1] = d; m[:3, 2] = n; r = .095; e = .75 + .35 * math.sin((t - .5) / .455 * math.pi); O_(p + n * (r + .006), (.050 * e, .036 * e, .017), 'hips' if t < .72 else 'stem1' if t < .80 else 'stem2' if t < .89 else 'neck', m @ turn('X', 16), k=.010, shell=1., fold=0., wet=.2, share=.5)
f0 = len(F.p)
for i, z in enumerate(np.linspace(.34, .86, 11)):
    y = np.interp(z, [.30, .42, .62, .80, .97], [.14, .145, .11, .02, -.07]); L = .050 * math.sin((i + .8) / 11.4 * math.pi) + .016; b = 'stem1' if z < .52 else 'stem2' if z < .74 else 'neck'; C_([(.075, y + .01, z), (.098 + L * .55, y + .006, z - .010), (.092 + L, y + .016, z - .034 - L * .25)], [.021, .015, .006], b, k=.024, fold=.9, raw=[.1, .35, .9], wet=[.2, .4, .8], n=7, share=.5)
F.mirror(f0); O_((0, -.015, .555), (.098, .088, .105), 'stem2', k=.07, fold=.8, raw=.6, wet=.6)
for i in range(46): t = rng.uniform(.10, .93); p = curve(COIL, 200)[int(t * 199)]; u = rng.normal(size=3); u /= np.linalg.norm(u); r = np.interp(t, np.linspace(0, 1, 13), [.012, .036, .056, .070, .080, .086, .092, .100, .108, .104, .092, .098, .110]); e = rng.uniform(.007, .014); O_(p + u * r * .97, (e, e, e), 'tail3' if t < .17 else 'tail2' if t < .35 else 'tail1' if t < .52 else 'hips' if t < .72 else 'stem1' if t < .80 else 'stem2' if t < .89 else 'neck', k=.010, share=.3, shell=.35)
# bladders: one great one behind the skull, lobes at both sides, small ones budding between them
G = dict(raw=1.05, wet=.9, fold=0., melt=.03, share=1.5)
O_((0, .13, 1.14), (.150, .215, .165), 'gas_top', turn('X', -20), k=.05, **G); f0 = len(F.p); O_((.165, .06, 1.045), (.108, .165, .120), 'gas_l', turn('Z', -14), k=.045, **G); O_((.140, .185, .955), (.074, .098, .082), 'gas_l', k=.035, **G); O_((.115, .02, 1.205), (.066, .082, .062), 'gas_l', k=.03, **G); O_((.205, -.075, .960), (.048, .058, .046), 'gas_l', k=.025, **G); O_((.100, .285, 1.055), (.050, .058, .054), 'gas_l', k=.025, **G)
F.mirror(f0)
# straps of hide that hold them
for y, z, r in ((.02, 1.285, .014), (.155, 1.315, .013)): C_([(0, y, z)] + [(.243 * math.sin(t), y + .01 * math.cos(3 * t), 1.05 + (z - 1.065) * math.cos(t) - .035 * math.sin(t)) for t in (.55, 1.05, 1.5)] + [(.14, y + .02, .89)], [r * 1.9, r * 1.6, r * 1.4, r * 1.6, r * 2.2], [(0, 'gas_top'), (.4, 'gas_l'), (.8, 'gas_l'), (1, 'neck')], k=.045, fold=.7, wet=.1, share=.7)
F.mirror(len(F.p) - 2)
# the head: a pitcher of muscle lying forward, thick lips all round a wide mouth
C_([(0, -.02, 1.02), (0, -.22, 1.075), (0, -.42, 1.070), (0, -.56, 1.035)], [.130, .152, .142, .110], 'head', k=.05, flat=((0, 0, 1), .88), fold=.35); C_([(0, -.08, .93), (0, -.26, .925), (0, -.44, .900), (0, -.54, .885)], [.095, .108, .098, .072], [(0, 'neck'), (.3, 'jaw'), (1, 'jaw')], k=.05, flat=((0, 0, 1), .72), fold=.7, raw=.35, wet=.5)
for s in (1, -1): C_([(s * .100, -.24, 1.03), (s * .118, -.36, .985), (s * .122, -.47, .975)], [.050, .046, .034], [(0, 'head'), (1, 'head')], k=.05, raw=.7, wet=.8, fold=1.); C_([(s * .095, -.26, .945), (s * .114, -.38, .930), (s * .118, -.48, .925)], [.045, .040, .030], [(0, 'jaw'), (1, 'jaw')], k=.05, raw=.7, wet=.8, fold=1.)
lip = lambda a, r=1.: V(.158 * r * math.sin(a), -.560 + .100 * math.sin(a) ** 2 + (.030 if math.cos(a) < 0 else 0) * abs(math.cos(a)), .975 + (.098 if math.cos(a) > 0 else .108) * r * math.cos(a))
C_([lip(a) for a in np.linspace(-1.60, 1.60, 13)], [.024, .030, .038, .041, .038, .030, .024], 'head', k=.03, raw=.9, wet=1.05, fold=.9); C_([lip(a) for a in np.linspace(1.54, 2 * math.pi - 1.54, 13)], [.024, .030, .037, .040, .037, .030, .024], 'jaw', k=.03, raw=.9, wet=1.05, fold=.9)
O_((0, -.500, .975), (.100, .235, .076), 'head', k=.03, cut=True, raw=1.5, wet=1.5, fold=1.); O_((0, -.30, .985), (.085, .16, .055), 'head', k=.03, cut=True, raw=1.6, wet=1.5, fold=1.)
# brow of plates; under it a row of small dark eyes on each side; ears it has none
for i, y in enumerate(np.linspace(-.50, .0, 6)): O_((0, y, (1.154, 1.186, 1.207, 1.219, 1.217, 1.206)[i]), ((.050, .078, .098, .108, .104, .090)[i], .064, .020), 'head', turn('X', (24, 20, 17, 14, 10, 6)[i]), k=.010, shell=1., fold=0., wet=.3)
EYES = [(V(.122, -.500, 1.098), .017), (V(.139, -.430, 1.112), .021), (V(.146, -.350, 1.110), .015)]; f0 = len(F.p)
for p, r in EYES: O_(p + V(-.004, 0, .006), (r * 1.35, r * 1.75, r * 1.55), 'head', k=.020, fold=1.2, wet=.6); O_(p + V(.012, 0, -.002), (r * 1.02,) * 3, 'head', k=.007, cut=True, raw=1., wet=1.4, fold=0.)
C_([(.09, -.40, .89), (.125, -.44, .83), (.128, -.465, .74), (.150, -.445, .64), (.143, -.475, .56)], [.030, .021, .017, .013, .005], [(0, 'jaw'), (.12, 'feel1_l'), (.42, 'feel1_l'), (.60, 'feel2_l'), (1, 'feel2_l')], k=.025, raw=.6, wet=.7, fold=.9); C_([(.045, -.46, .86), (.062, -.50, .79), (.052, -.515, .70), (.066, -.50, .635)], [.022, .014, .011, .004], [(0, 'jaw'), (.2, 'feel1_l'), (1, 'feel1_l')], k=.02, raw=.6, wet=.7, fold=.9); F.mirror(f0)
def shape(v, n, L): x, y, z = v.T; q = np.sin(33 * x + 5 * np.sin(17 * y)) * np.sin(29 * y + 4 * np.sin(23 * z)) * np.sin(27 * z + 3 * x); return .0032 * q * (1 - .6 * L['shell']) + .0016 * np.sin(150 * y) * L['shell']
F.onto(B, 'hide', 'body', .0085, 27000, shape, lambda c: np.where((c[:, 1] < -.18) & (c[:, 2] > .80), 1.5, np.where(c[:, 2] < .30, .8, 1.))); SKIN = BVHTree.FromPolygons(B.parts[0]['v'].tolist(), B.parts[0]['f'])
# tongues: their own skin, so that they slide past each other
for s in (1, -1):
    T_ = Flesh(.03, raw=1.1, wet=1.3, fold=.8, shell=0.); x = lambda *a: V(*a) * [s, 1, 1]; b = 'l' if s > 0 else 'r'; T_.chain([x(.022, -.24, .985), x(.034, -.40, 1.000), x(.048, -.56, .985), x(.058, -.68, .945), x(.064, -.80, .885), x(.074, -.88, .815), x(.078, -.90, .735)], [.026, .027, .025, .021, .017, .014, .010], [(0, 'head'), (.12, f'tongue1_{b}'), (.42, f'tongue1_{b}'), (.56, f'tongue2_{b}'), (.68, f'tongue2_{b}'), (.80, f'tongue3_{b}'), (1, f'tongue3_{b}')], k=.01, n=40, flat=((1, 0, 0), .82))
    for i in range(5): T_.blob(x(.076, -.895 + .004 * i, .800 - .018 * i), (.0165 - .001 * i, .0165 - .001 * i, .0075), f'tongue3_{b}', k=.006)
    T_.onto(B, 'hide', 'body', .005, 1700)
# ---- hard and wet things ------------------------------------------------------------------------------------------------------------------------
def H_(vf, bone, mat='tooth', wet=.5, at=None): B.add(vf, mat, bone, 'body', at); v = B.parts[-1]['v']; B.parts[-1]['attrs'] = {'shell': 1., 'wet': wet, 'along': np.linalg.norm(v - v[0], axis=1), 'raw': 0., 'fold': 0.}
for i, a in enumerate(np.linspace(0, 2 * math.pi, 30, endpoint=False)):                                                                        # a ring of hooks inside the lips, every third long
    up = math.cos(a) > 0; c = V(0, -.520 + .055 * math.sin(a) ** 2, .975); d = V(math.sin(a), 0, math.cos(a) * .8); d /= np.linalg.norm(d); hit_ = SKIN.ray_cast(Vector(c), Vector(d), .3)[0]
    if hit_ is None: continue
    p = np.array(hit_); L = (.062 if i % 3 == 0 else .038) * rng.uniform(.85, 1.15); r = .0088 if i % 3 == 0 else .0062; H_(horn([p + d * .014, p - d * L * .5 + V(0, -.010, 0), p - d * L + V(0, .014, 0)], [r, r * .75, .0006], 8, 7), 'head' if up else 'jaw')
for i, a in enumerate(np.linspace(0, 2 * math.pi, 20, endpoint=False)):                                                                        # and a second ring deeper in
    c = V(0, -.375, .980); d = V(math.sin(a), 0, math.cos(a) * .7); d /= np.linalg.norm(d); hit_ = SKIN.ray_cast(Vector(c), Vector(d), .3)[0]
    if hit_ is None: continue
    p = np.array(hit_); L = .030 * rng.uniform(.8, 1.2); H_(horn([p + d * .010, p - d * L * .6 + V(0, .006, 0), p - d * L + V(0, .018, 0)], [.0055, .004, .0005], 7, 6), 'head' if math.cos(a) > 0 else 'jaw')
for s in (1, -1):
    for p, r in EYES: q = (p + V(.007, 0, -.002)) * [s, 1, 1]; m = move(*q); B.add(ball(r * .98, 20, 12), 'eye', 'head', 'glow', m); g = q + V(s * .86, -.42, .30) / np.linalg.norm([.86, .42, .30]) * r * .955; B.add(ball(r * .15, 8, 5), 'glint', 'head', 'glow', move(*g))
bpy.ops.wm.read_factory_settings(use_empty=True)
mats = {'hide': hide('hide', '6f6c4c', '34382f', 'a06e5c', '693b45', '2f2c22', '6e6448', pebble=110.), 'tooth': surface('tooth', dict(kind='soft', tone='c9b88f', alt='8a7250', rough=.22, grime=.25), .0), 'eye': glow('floater_eye', '1a0c06', 0., '100806'), 'glint': glow('floater_glint', 'ffe9c4', .7, 'ffe9c4')}; mats['eye'].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .05
arm = rig(NAME, JOINTS); made = build(B, mats, arm); P = np.vstack([q['v'] for q in B.parts]); print(NAME, 'triangles', B.triangles(), 'from', P.min(0).round(2), 'to', P.max(0).round(2), 'bones', len(JOINTS))

# ---- motions -----------------------------------------------------------------------------------------------------------------------------------
M = Mover(arm, JOINTS); M.moving = ('hips', 'gas_top', 'gas_l', 'gas_r'); S = lambda t, k=1, o=0.: math.sin(2 * math.pi * (k * t + o)); C = lambda t, k=1, o=0.: math.cos(2 * math.pi * (k * t + o)); O = (0, 0, 0); pulse = lambda t, at, w: math.exp(-((((t - at + .5) % 1) - .5) / w) ** 2)
def swell(x, y=None): y = x if y is None else y; return {'gas_top': (0, .004 * x, .017 * x), 'gas_l': (.015 * y, .003 * y, .002 * y), 'gas_r': (-.015 * y, .003 * y, .002 * y)}
def limp(t, k, a, lag=.12):
    """What hangs from it: tongues and feelers, each length later than the one before."""
    q = {}
    for s, x, o in ((1, 'l', 0.), (-1, 'r', .37)):
        for i in range(3): q[f'tongue{i + 1}_{x}'] = (a * (.5 + .4 * i) * S(t, k, o - lag * i), 0, s * a * (.4 + .5 * i) * S(t, k, o + .2 - lag * i))
        for i in range(2): q[f'feel{i + 1}_{x}'] = (a * (.6 + .4 * i) * S(t, k, o + .1 - lag * i), s * a * .5 * S(t, k, o + .3 - lag * i), 0)
    return q
def coil(t, a, k=1): return {'tail1': (0, 0, a * .35 * S(t, k)), 'tail2': (0, 0, a * .6 * S(t, k, -.15)), 'tail3': (0, 0, a * 1.4 * S(t, k, -.3))}
def idle(t):
    """The bladders fill and sink; the whole neck sways above the coil like something under water, and the head keeps its aim."""
    b = S(t, 2); a, c = S(t), C(t); return {'hips': (0, 0, 2 * a), 'stem1': (2.5 * c, 3.5 * a, 0), 'stem2': (-3.5 * S(t, 1, .16), 2.5 * S(t, 1, -.08), 3 * a), 'neck': (2 * S(t, 1, .1) - 1.5 * b, -3 * S(t, 1, -.14), 0), 'head': (2.5 * S(t, 2, -.12), -3.5 * S(t, 1, -.2), 9 * S(t, 1, -.1) - 3 * a), 'jaw': (5 + 5 * S(t, 2, -.16) + 13 * pulse(t, .62, .035), 0, 0)} | limp(t, 2, 9) | coil(t, 5), {'hips': (0, 0, 0)} | swell(b), None
def walk(t):
    """It lets itself fall forward and draws the coil after it, one wave through the body for each pull."""
    c, s = C(t), S(t); return {'hips': (1.5 * s, 0, 4 * S(t, 1, .1)), 'stem1': (12 + 11 * S(t, 1, -.08), 2 * c, 0), 'stem2': (-3 - 11 * S(t, 1, -.20), 0, 0), 'neck': (-3 - 8 * S(t, 1, -.32), 0, 2 * c), 'head': (-5 + 8 * S(t, 1, -.45), -3 * c, 3 * s), 'jaw': (7 + 6 * S(t, 1, -.5), 0, 0)} | limp(t, 1, 17, .1) | {'tail1': (0, 0, 6 * s), 'tail2': (0, 0, 9 * S(t, 1, -.15)), 'tail3': (0, 0, 18 * S(t, 1, -.3))}, {'hips': (0, -.030 * S(t, 1, -.1), 0)} | swell(1.1 * S(t, 1, -.1)), None
def attack(t):
    """It swells, draws the neck back into an S with the maw closing, then throws the whole head out and both tongues crack after it."""
    k = lambda *r: key(t, *r); q = {'stem1': k((0, O), (.36, (-28, 0, 5)), (.52, (36, 0, -3)), (.70, (24, 0, -2)), (1, O)), 'stem2': k((0, O), (.37, (-14, 0, 0)), (.53, (22, 0, 0)), (.71, (14, 0, 0)), (1, O)), 'neck': k((0, O), (.38, (30, 0, -4)), (.54, (-24, 0, 3)), (.72, (-15, 0, 2)), (1, O)), 'head': k((0, O), (.38, (16, 0, 0)), (.54, (-30, 0, 0)), (.74, (-18, 0, 0)), (1, O)), 'jaw': k((0, (5, 0, 0)), (.30, (-2, 0, 0)), (.46, (34, 0, 0)), (.62, (30, 0, 0)), (.76, (4, 0, 0)), (1, (5, 0, 0)))}
    for s, x, d in ((1, 'l', 0.), (-1, 'r', .04)): q |= {f'tongue1_{x}': k((0, O), (.38, (26, 0, 0)), (.55 + d, (-32, 0, s * 12)), (.72, (8, 0, -s * 4)), (1, O)), f'tongue2_{x}': k((0, O), (.40, (44, 0, 0)), (.57 + d, (-44, 0, s * 16)), (.75, (16, 0, 0)), (1, O)), f'tongue3_{x}': k((0, O), (.42, (52, 0, 0)), (.60 + d, (-58, 0, s * 10)), (.78, (24, 0, 0)), (1, O)), f'feel1_{x}': k((0, O), (.40, (26, 0, 0)), (.56, (-52, s * 14, 0)), (.74, (18, 0, 0)), (1, O)), f'feel2_{x}': k((0, O), (.42, (24, 0, 0)), (.60, (-46, 0, 0)), (.78, (18, 0, 0)), (1, O))}
    return q | {'tail1': k((0, O), (.36, (0, 0, -7)), (.54, (0, 0, 8)), (1, O)), 'tail2': k((0, O), (.40, (0, 0, -9)), (.58, (0, 0, 12)), (1, O)), 'tail3': k((0, O), (.44, (0, 0, -16)), (.62, (0, 0, 26)), (1, O))}, {'hips': k((0, O), (.36, (0, .03, 0)), (.53, (0, -.10, 0)), (.72, (0, -.07, 0)), (1, O))} | swell(k((0, 0), (.36, 2.3), (.54, -1.7), (1, 0))), None
def hit(t): k = lambda *r: key(t, *r); return {'stem1': k((0, O), (.22, (-13, 7, 6)), (.58, (5, -3, 0)), (1, O)), 'stem2': k((0, O), (.27, (-12, 6, 6)), (.62, (5, -2, 0)), (1, O)), 'neck': k((0, O), (.30, (-9, 7, 8)), (.64, (4, 0, 0)), (1, O)), 'head': k((0, O), (.20, (13, 0, -9)), (.44, (-15, 9, 16)), (.74, (4, 0, 0)), (1, O)), 'jaw': k((0, (5, 0, 0)), (.24, (30, 0, 0)), (.6, (9, 0, 0)), (1, (5, 0, 0)))} | {f'{b}_{x}': k((0, O), (.26 + d, (a, s * 10, 0)), (.55 + d, (-a * .6, 0, 0)), (1, O)) for b, a, d in (('tongue1', -22, 0), ('tongue2', -26, .05), ('tongue3', -30, .10), ('feel1', -24, .02), ('feel2', -28, .08)) for s, x in ((1, 'l'), (-1, 'r'))}, {'hips': k((0, O), (.24, (0, .05, 0)), (1, O))} | swell(k((0, 0), (.16, -2.2), (.5, 1.2), (1, 0))), None
def death(t):
    """The gas goes out of it: the bladders fall in, the neck folds down over the coil, the maw strikes the ground and rolls, and the coil comes undone."""
    k = lambda *r: key(t, *r); q = {'stem1': k((0, O), (.15, (-15, 0, 4)), (.52, (48, 6, 0)), (.60, (45, 6, 0)), (1, (50, 9, 0))), 'stem2': k((0, O), (.16, (-13, 0, 4)), (.52, (30, 5, 0)), (.60, (27, 5, 0)), (1, (32, 7, 0))), 'neck': k((0, O), (.17, (14, 0, 0)), (.50, (6, 0, 0)), (.60, (-6, 4, 0)), (1, (-4, 9, 0))), 'head': k((0, O), (.18, (-20, 0, 9)), (.46, (-26, 0, 0)), (.55, (-60, 3, 0)), (.66, (-52, 13, 5)), (.82, (-60, 22, 7)), (1, (-58, 21, 7))), 'jaw': k((0, (5, 0, 0)), (.18, (34, 0, 0)), (.50, (14, 0, 0)), (.58, (-3, 0, 0)), (.80, (15, 0, 0)), (1, (11, 0, 0)))}
    for s, x, d in ((1, 'l', 0.), (-1, 'r', .04)): q |= {f'tongue1_{x}': k((0, O), (.2, (-20, 0, s * 9)), (.56, (-18, 0, s * 12)), (.80 + d, (-22, 0, s * 26)), (1, (-20, 0, s * 26))), f'tongue2_{x}': k((0, O), (.24, (-24, 0, 0)), (.60, (-22, 0, s * 12)), (.84 + d, (-28, 0, s * 26)), (1, (-26, 0, s * 26))), f'tongue3_{x}': k((0, O), (.28, (-28, 0, 0)), (.64, (-38, 0, 0)), (.88, (-50, 0, s * 20)), (1, (-48, 0, s * 20))), f'feel1_{x}': k((0, O), (.24, (-24, 0, 0)), (.60, (-46, s * 20, 0)), (1, (-58, s * 26, 0))), f'feel2_{x}': k((0, O), (.28, (-20, 0, 0)), (.66, (-24, 0, 0)), (1, (-28, 0, 0)))}
    return q | {'tail1': k((0, O), (.3, (0, 0, -5)), (.86, (0, 0, 9)), (1, (0, 0, 9))), 'tail2': k((0, O), (.34, (0, 0, -10)), (.90, (0, 0, 20)), (1, (0, 0, 20))), 'tail3': k((0, O), (.38, (0, 0, -18)), (.94, (0, 0, 42)), (1, (0, 0, 42)))}, {'hips': O} | swell(k((0, 0), (.12, 1.8), (.55, -2.6), (1, -3.6))), None
def lowest():
    d = bpy.context.evaluated_depsgraph_get(); r = 9.
    for o in made.values(): me = o.evaluated_get(d).data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); r = min(r, float(v[2::3].min()))
    return r
FREE = {'stem1': 26, 'stem2': 26, 'neck': 26, 'head': 34, 'jaw': 8, 'tail1': 6, 'tail2': 8, 'tail3': 12} | {f'{b}_{x}': a for b, a in (('tongue1', 40), ('tongue2', 40), ('tongue3', 40), ('feel1', 45), ('feel2', 45)) for x in 'lr'}
if any(k in ARG for k in ('move', 'bake', 'end')): death = comes_to(death, settle(M, B, death(1.), FREE, 1400, floor=True), .17, .60)
CLIPS = {'idle': (120, idle), 'walk': (36, walk), 'attack': (32, attack), 'hit': (20, hit), 'death': (50, death)}
def views():
    for n, d in (('front', 0), ('three', -38), ('left', 90), ('back', 150)): shoot(f'{NAME}-{n}', (0, -.18, .70), d, 3.5, 1.15, (640, 600), samples=14)
    M.show({'jaw': (22, 0, 0)}, {}, None); shoot(f'{NAME}-face', (0, -.50, 1.0), -26, 1.15, 1.05, (640, 600), samples=20); shoot(f'{NAME}-flank', (.1, 0, 1.0), 62, 1.3, 1.25, (640, 600), samples=16); M.clear()
if 'look' in ARG: daylight(); views()
if 'end' in ARG:
    daylight(); f = M.grounded(death, lowest, 0., 20); [(M.show(*f(t)), shoot(f'{NAME}-m-end{i}', (0, -.35, .2), d, 3.4, 1.4, (520, 360), 50, 8)) for i, (t, d) in enumerate(((.60, -58), (.8, -58), (1, -58), (1, 30), (1, 122)))]
if 'probe' in ARG:
    for name in CLIPS: print(name, 'lowest', [(round(float(t), 2), (M.show(*CLIPS[name][1](t)), round(lowest(), 3))[1]) for t in np.linspace(0, 1, 13)])
    sys.exit()
if 'move' in ARG:
    daylight(); CLIPS['death'] = (CLIPS['death'][0], M.grounded(death, lowest, 0., 20))
    for name, shots in {'idle': (.2,), 'walk': (0, .3, .6), 'attack': (.36, .56), 'hit': (.3,), 'death': (.3, .56, 1)}.items():
        for t in shots: M.show(*CLIPS[name][1](t)); print(name, t, 'lowest %.3f' % lowest(), flush=True); shoot(f'{NAME}-m-{name}{round(t * 100)}', (0, -.25, .55), -58, 4.0, 1.4, (420, 340), 50, 6)
if 'bake' in ARG:
    CLIPS = {k_: (c[0], M.grounded(c[1], lowest, 0. if k_ == 'death' else 2)) for k_, c in CLIPS.items()}
    bake([o for k_, o in made.items() if k_ != 'glow'], 2048, 6)
    for name, (n, pose) in CLIPS.items(): M.clip(name, n, pose)
    save(arm, list(made.values()), NAME); daylight(); views()
    for name, t in (('idle', .2), ('walk', .3), ('attack', .36), ('attack', .56), ('death', 1)): M.show(*CLIPS[name][1](t)); shoot(f'{NAME}-m-{name}{round(t * 100)}', (0, -.25, .55), -58, 3.6, 1.4, (460, 380), 50, 10)
