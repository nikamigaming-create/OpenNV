"""The white, shaggy deathclaw of the Midwest, our own design: a bald brown brute under a white mane, four forked horns swept back, tusks that curl up past its nose. white_claw.py grown|young clay|look|move|probe|bake"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flesh import *
ARG = sys.argv[sys.argv.index('--') + 1:]; KID = 'young' in ARG; NAME = 'white_deathclaw_young' if KID else 'white_deathclaw'; rng = np.random.default_rng(8 if KID else 4); B = Body(NAME); m_ = lambda p: np.asarray(p, float) * [-1, 1, 1]
if KID: HIPS, HI, KN, AN, BA, CH, SH, EL, WR, NE, HEAD, b, hs = V(0, .15, .385), V(.125, .12, .37), V(.230, -.10, .305), V(.180, .09, .140), V(.190, -.015, .032), V(0, .03, .57), V(.215, -.15, .67), V(.335, -.06, .45), V(.265, -.27, .315), V(0, -.16, .72), V(0, -.285, .715), .56, .98
else: HIPS, HI, KN, AN, BA, CH, SH, EL, WR, NE, HEAD, b, hs = V(0, .12, 1.12), V(.175, .10, 1.08), V(.270, -.19, .69), V(.245, .15, .315), V(.255, -.06, .058), V(0, .05, 1.42), V(.365, -.08, 1.71), V(.560, .07, 1.29), V(.500, -.30, 1.05), V(0, -.14, 1.79), V(0, -.33, 1.81), 1., 1.42
if KID: GROW = 1.44; HIPS, HI, KN, AN, BA, CH, SH, EL, WR, NE, HEAD, b, hs = (x * GROW for x in (HIPS, HI, KN, AN, BA, CH, SH, EL, WR, NE, HEAD, b, hs))
TAIL = [HIPS + V(0, .12, -.03) * b, HIPS + V(0, .40, -.24) * b, HIPS + V(0, .70, -.42) * b, HIPS + V(0, 1.02, -.47) * b, HIPS + V(0, 1.32, -.34) * b]; h_ = lambda x, y, z: HEAD + V(x * 1.06, y if y > -.12 else -.12 + (y + .12) * .64, z) * hs; hand = lambda *p: WR + V(*p) * b * (1.2 if KID else 1.34)
JOINTS = {'hips': (None, HIPS), 'chest': ('hips', CH), 'neck': ('chest', NE), 'head': ('neck', HEAD), 'jaw': ('head', h_(0, -.02, -.07)), 'tail1': ('hips', TAIL[0]), 'tail2': ('tail1', TAIL[1]), 'tail3': ('tail2', TAIL[2]), 'tail4': ('tail3', TAIL[3])}
for s, g in (('l', np.array), ('r', m_)): JOINTS |= {f'rib_{s}': ('chest', g(CH + V(.17, -.02, .06) * b)), f'arm_{s}': ('chest', g(SH)), f'fore_{s}': (f'arm_{s}', g(EL)), f'hand_{s}': (f'fore_{s}', g(WR)), f'claws_{s}': (f'hand_{s}', g(hand(0, -.10, -.045))), f'thigh_{s}': ('hips', g(HI)), f'shin_{s}': (f'thigh_{s}', g(KN)), f'foot_{s}': (f'shin_{s}', g(AN))}

# ---- the body --------------------------------------------------------------------------------------------------------------------------------
F = Flesh(.05 * b, wet=.08, raw=0., shell=0., fold=.35, white=0.); R = lambda *r: [x * b for x in r]
def C_(p, r, bones, k=.04, scale=None, **w): return F.chain(p, [x * (scale or b) for x in r], bones, k * (scale or b), **w)
def O_(p, r, bone, t=None, k=.05, scale=None, **w): return F.blob(p, [x * (scale or b) for x in r], bone, t, k * (scale or b), **w)
back = lambda *p: V(*p) * b
C_([HIPS + back(0, .05, -.06), HIPS + back(0, .0, .10), CH + back(0, .02, .06), CH + back(0, -.02, .24), NE + back(0, .05, -.06)], [x * (1.52 if KID else 1.06) for x in (.185, .212, .270, .285, .215)], [(0, 'hips'), (.30, 'hips'), (.55, 'chest'), (.9, 'chest'), (1, 'neck')], k=.08, n=18, flat=((0, 1, 0), .90))
O_(CH + back(0, .13, .22), (.290, .185, .200), 'chest', turn('X', 24), k=.12); O_(HIPS + back(0, -.06, .13), (.235, .235, .235) if KID else (.180, .150, .190), 'hips', k=.09, fold=.9); O_(CH + back(0, -.075, .02), (.205, .150, .20), 'chest', k=.08)
f0 = len(F.p)
O_(CH + back(.105, -.165, .215), (.140, .070, .096), 'chest', turn('Y', 14), k=.05); O_(CH + back(.185, .07, .10), (.075, .115, .17), 'chest', turn('X', 12), k=.07)              # breast, broad of the back
for i in range(5): C_([CH + back(.215, .06, .09 - .062 * i), CH + back(.225, -.045, .06 - .066 * i), CH + back(.145, -.165, .045 - .062 * i), CH + back(.05, -.205, .055 - .055 * i)], [.014, .020, .017, .008], [(0, 'chest'), (.3, 'rib_l'), (1, 'rib_l')], k=.030, share=1.2)
for i in range(3): O_(HIPS + back(.058, -.178 + .012 * i, .245 - .085 * i), (.050, .026, .040), 'hips' if i else 'chest', k=.03, fold=.7)
# neck strings and shoulders
C_([NE + back(.10, .10, -.02), NE + back(.085, .0, .05), h_(.07, .07, -.01)], [.105, .105, .080], [(0, 'chest'), (.5, 'neck'), (1, 'head')], k=.06); C_([CH + back(.05, -.16, .30), NE + back(.05, -.05, -.02), h_(.055, .02, -.08)], [.026, .030, .024], [(0, 'chest'), (.5, 'neck'), (1, 'head')], k=.03, fold=.8)
C_([NE + back(.07, .11, -.03), CH + back(.20, .06, .35), SH + back(-.02, .03, .03)], [.120, .135, .125], [(0, 'neck'), (.4, 'chest'), (1, 'arm_l')], k=.07)
C_([SH + back(-.07, .01, -.01), SH + back(.015, 0, -.02), SH * .5 + EL * .5 + back(.012, .012, 0), EL], [.150, .168, .120, .084], [(0, 'chest'), (.22, 'arm_l'), (.88, 'arm_l'), (1, 'fore_l')], k=.06, fold=[.6, .1, .2, 1.2])
C_([SH + back(.035, -.05, .015), SH * .55 + EL * .45 + back(.03, -.055, .0), EL + back(.0, -.030, .03)], [.068, .080, .032], 'arm_l', k=.03); C_([SH + back(.03, .065, -.01), SH * .5 + EL * .5 + back(.02, .072, .0), EL + back(.0, .035, .015)], [.060, .074, .034], 'arm_l', k=.03)
C_([EL, EL * .68 + WR * .32 + back(.008, 0, .005), WR], [.088, .120, .066], [(0, 'arm_l'), (.14, 'fore_l'), (.9, 'fore_l'), (1, 'hand_l')], k=.04, fold=[1.2, .1, 1.]); C_([EL + back(.030, .0, .025), EL * .6 + WR * .4 + back(.038, .0, .030), WR + back(.016, .02, .015)], [.040, .060, .024], 'fore_l', k=.025); C_([EL + back(-.02, .02, -.02), EL * .6 + WR * .4 + back(-.028, .0, -.026), WR + back(-.012, .01, -.012)], [.040, .062, .024], 'fore_l', k=.025); O_(EL + back(.0, .040, .006), (.034, .038, .044), 'fore_l', k=.02, fold=1.)
# hands: a broad palm, three long fingers and a thumb
O_(hand(0, -.055, -.022), (.080, .100, .042), 'hand_l', turn('X', 24), k=.03, fold=.7)
FING = [([hand(.052 - .050 * i, -.095, -.034), hand(.074 - .066 * i, -.185, -.050 + .010 * (i == 1)), hand(.076 - .068 * i, -.250, -.110), hand(.070 - .064 * i, -.275, -.165)], 'claws_l') for i in range(3)] + [([hand(-.045, -.035, -.030), hand(-.105, -.085, -.050), hand(-.120, -.145, -.090)], 'hand_l')]
for p, bone in FING: C_(p, [.037, .034, .029, .022] if len(p) == 4 else [.039, .033, .024], [(0, 'hand_l'), (.22, bone), (1, bone)], k=.016, fold=1.2); [O_(q, (.0365, .0365, .0365), bone, k=.016, fold=1.3) for q in p[1:-1]]
# legs, folding at a high hock
C_([HI + back(-.05, .03, .0), HI * .55 + KN * .45 + back(.018, .01, 0), KN], [.205, .190, .102], [(0, 'hips'), (.16, 'thigh_l'), (.86, 'thigh_l'), (1, 'shin_l')], k=.07, flat=((1, 0, 0), .84)); C_([HI + back(.03, .12, -.01), (HI + KN) / 2 + back(.02, .125, -.02), KN + back(-.005, .085, -.02)], [.090, .100, .038], 'thigh_l', k=.05); C_([HI + back(.03, -.10, .03), (HI + KN) / 2 + back(.02, -.085, .03), KN + back(0, -.025, .02)], [.055, .068, .034], 'thigh_l', k=.04)
C_([KN, KN * .66 + AN * .34 + back(0, .038, 0), AN], [.086, .096, .050], [(0, 'thigh_l'), (.12, 'shin_l'), (.9, 'shin_l'), (1, 'foot_l')], k=.04, fold=[1., .1, .8]); C_([KN + back(0, .08, -.03), (KN + AN) / 2 + back(0, .062, .05), AN + back(0, .038, .035)], [.036, .038, .016], 'shin_l', k=.03); O_(AN + back(0, .024, .008), (.040, .048, .046), 'foot_l', k=.03, fold=1.)
C_([AN, (AN + BA) / 2 + back(0, -.012, .012), BA + back(0, 0, .026)], [.054, .054, .068], [(0, 'shin_l'), (.15, 'foot_l'), (1, 'foot_l')], k=.03, fold=.9)
TOES = ((-.066, -20, .16), (0, 0, .195), (.066, 20, .16))
for x, yaw, L in TOES: d = V(math.sin(math.radians(yaw)), -math.cos(math.radians(yaw)), 0) * b; p = BA + back(x, -.03, 0); C_([BA + back(x * .5, .02, .014), p + back(0, 0, .032) + d * L * .35, p + back(0, 0, -.012) + d * L], [.049, .047, .035], 'foot_l', k=.020, fold=1.1)
C_([BA + back(-.035, .05, .02), BA + back(-.05, .11, -.012)], [.027, .021], 'foot_l', k=.02, n=6)
# head: a long flat skull like a boar's and a lizard's, brows that hang over the eyes, a nose with folds
H = dict(scale=hs)
C_([h_(.028, -.185, .070), h_(.090, -.140, .092), h_(.128, -.03, .076)], [.026, .041, .028], 'head', k=.020, fold=1., **H); O_(h_(.090, -.045, -.030), (.056, .090, .074), 'head', k=.04, **H); C_([h_(.112, -.09, .010), h_(.098, -.22, -.012), h_(.078, -.34, -.024)], [.028, .029, .022], 'head', k=.025, fold=1.1, **H)
C_([h_(.092, -.10, -.045), h_(.088, -.26, -.058), h_(.052, -.40, -.056), h_(.0, -.470, -.050)], [.026, .029, .029, .026], 'head', k=.018, fold=1.1, raw=.35, wet=.4, **H); O_(h_(.036, -.455, .012), (.036, .030, .032), 'head', k=.018, fold=.8, wet=.5, raw=.2, **H)
C_([h_(.105, .040, -.005), h_(.170, .055, -.030), h_(.215, .070, -.085)], [.026, .038, .008], 'head', k=.02, flat=((0, .75, .65), .34), fold=.6, **H)
C_([h_(.086, .0, -.070), h_(.090, -.15, -.114), h_(.074, -.30, -.122), h_(.006, -.440, -.112)], [.052, .048, .043, .038], 'jaw', k=.03, fold=.7, **H); C_([h_(.090, .005, -.03), h_(.086, -.07, -.065), h_(.072, -.14, -.088)], [.036, .030, .018], [(0, 'head'), (.55, 'head'), (1, 'jaw')], k=.028, raw=.5, wet=.4, fold=1., **H)
for z, y, r0 in ((.064, -.154, .0120), (.027, -.156, .0100)): C_([h_(.076, y - .026, z - .004), h_(.108, y - .010, z), h_(.122, y + .032, z - .002)], [r0 * .7, r0, r0 * .7], 'head', k=.010, fold=1.2, **H)
F.mirror(f0)
O_(h_(0, -.005, .035), (.118, .150, .095), 'head', k=.05, **H); O_(h_(0, .085, .0), (.095, .10, .095), 'head', k=.05, **H); C_([h_(0, -.10, .020), h_(0, -.23, -.004), h_(0, -.365, -.032)], [.114, .106, .086], 'head', k=.035, fold=.9, flat=((0, 0, 1), .92), **H); C_([h_(0, -.12, .112), h_(0, -.24, .100), h_(0, -.38, .070)], [.026, .024, .020], 'head', k=.03, fold=1.2, **H)
O_(h_(0, -.15, -.112), (.078, .13, .032), 'jaw', turn('X', 4), k=.035, raw=.4, wet=.4, fold=.8, **H)
O_(h_(0, -.215, -.083), (.128, .178, .0150), 'head', turn('X', 4), k=.012, cut=True, raw=1.4, wet=1.3, **H); f0 = len(F.p); O_(h_(.100, -.156, .046), (.027, .026, .022), 'head', k=.012, cut=True, wet=.6, **H); O_(h_(.036, -.505, .010), (.013, .022, .014), 'head', turn('Z', -18), k=.008, cut=True, raw=.8, wet=1.2, **H); F.mirror(f0)
C_(TAIL, [.115, .075, .052, .034, .012], [(0, 'hips'), (.08, 'tail1'), (.25, 'tail1'), (.36, 'tail2'), (.50, 'tail2'), (.60, 'tail3'), (.75, 'tail3'), (.85, 'tail4'), (1, 'tail4')], k=.07, n=30, fold=.7)
for i, t in enumerate(np.linspace(.03, .55, 9)): p = curve(TAIL, 60)[int(t * 59)]; O_(p + back(0, .02, .085 - .07 * t), (.014, .030, .020), 'tail1' if t < .3 else 'tail2', k=.02, shell=.6, fold=0., share=.4)
def shape(v, n, L):
    """Skin that is nowhere quite even: slack folds on belly and neck, warts on brow, shoulder and arm."""
    x, y, z = v.T; q = np.sin(31 * x + 5 * np.sin(17 * y)) * np.sin(27 * y + 4 * np.sin(23 * z)) * np.sin(29 * z + 3 * x); w = np.maximum(np.sin(88 * x + 3 * np.sin(41 * z)) * np.sin(83 * y + 2 * np.sin(37 * x)) * np.sin(79 * z), 0) ** 3; belly = np.exp(-((z - HIPS[2] - .12 * b) / (.14 * b)) ** 2) * (n[:, 1] < -.2)
    return b * (.0035 * q + (.007 if not KID else .004) * w * (L['fold'] < .6) + .0045 * np.sin(z / b * 88 + 3 * np.sin(9 * x / b)) * belly)
F.onto(B, 'hide', 'body', .0090 if KID else .010, 17000 if KID else 28000, shape, lambda c: np.where((c[:, 1] < HEAD[1] + .02) & (c[:, 2] > HEAD[2] - .20 * hs), 1.7, 1.))
BODY = B.parts[0]

# ---- horn: horns, tusks, claws, teeth ---------------------------------------------------------------------------------------------------------
def H_(vf, bone, mat='blade', wet=.15, base=.0):
    B.add(vf, mat, bone, 'body'); v = B.parts[-1]['v']; B.parts[-1]['attrs'] = {'shell': 1., 'wet': wet, 'along': np.linalg.norm(v - v[0], axis=1), 'raw': 0., 'fold': 0., 'white': 0.}
first = len(B.parts); hh = lambda pts, r, *a: horn([h_(*p) for p in pts], [x * hs for x in r], *a)
if KID: H_(hh([(.062, .0, .10), (.090, .07, .175), (.110, .16, .20)], [.026, .019, .002], 10, 10), 'head'); H_(hh([(.105, .035, .065), (.150, .09, .10), (.170, .16, .10)], [.020, .014, .002], 9, 9), 'head')
else:
    H_(hh([(.060, -.02, .095), (.090, .09, .215), (.130, .27, .275), (.165, .43, .330), (.150, .56, .450)], [.040, .035, .026, .017, .001], 14, 26), 'head'); H_(hh([(.118, .22, .262), (.105, .30, .350), (.075, .37, .450)], [.020, .014, .001], 10, 12), 'head')
    H_(hh([(.105, .035, .062), (.190, .14, .120), (.285, .28, .130), (.345, .43, .190), (.340, .53, .300)], [.034, .029, .021, .013, .001], 12, 24), 'head'); H_(hh([(.262, .24, .128), (.340, .31, .085), (.410, .40, .090)], [.017, .011, .001], 9, 11), 'head')
H_(hh([(.080, -.31, -.118), (.122, -.40, -.112), (.150, -.47, -.030), (.136, -.49, .062), (.098, -.455, .125)] if not KID else [(.078, -.30, -.118), (.128, -.37, -.125), (.168, -.43, -.060), (.166, -.45, .035), (.118, -.41, .100)], [.026, .026, .021, .013, .001], 12, 20), 'jaw', wet=.4)
turns_ = np.linspace(0, 1, 26); ring_ = [h_(.118 + .150 * t ** .7, .030 + (.120 - .055 * t) * math.sin(7.2 * t - .25), -.030 + (.120 - .055 * t) * math.cos(7.2 * t - .25)) for t in turns_]; H_(tube(ring_, [hs * x * (.72 if KID else 1.) for x in np.interp(turns_, (0, .25, .7, 1), (.040, .038, .024, .002))], 12, 60, 24, .10), 'head')
for p, bone in FING: a, z_ = p[-2], p[-1]; d = (z_ - a) / np.linalg.norm(z_ - a); q = z_ - d * .008 * b; L = b * (.235 if len(p) == 4 else .165); H_(horn([q, q + d * L * .45 + back(0, -.014, .0), q + d * L * .95 + back(0, .030, -.004)], [.0260 * b, .0215 * b, .0008], 10, 14, .72, .3), bone)
for x, yaw, L in TOES: d = V(math.sin(math.radians(yaw)), -math.cos(math.radians(yaw)), 0) * b; p = BA + back(x, -.03, -.008) + d * (L - .006); H_(horn([p, p + d * .050 + back(0, 0, .010), p + d * .095 + back(0, 0, -.043)], [.032 * b, .024 * b, .001], 10, 9, .8), 'foot_l')
p = BA + back(-.05, .11, -.010); H_(horn([p, p + back(-.005, .03, .004), p + back(-.01, .058, -.034)], [.018 * b, .012 * b, .001], 8, 7), 'foot_l')
for i, t in enumerate(np.linspace(0, 1, 7)):
    y = -.455 + .28 * t; x = .034 + .052 * math.sin(min(t * 1.3, 1) * math.pi / 2); L = rng.uniform(.026, .036) * (1.35 if i == 1 else 1)
    H_(hh([(x, y, -.066), (x + .004, y, -.066 - L * .5), (x + .001, y + .006, -.066 - L)], [.0085, .0065, .0005], 7, 6), 'head', 'tooth', .7)
    if i not in (1, 2): H_(hh([(x - .006, y + .012, -.098), (x - .003, y + .012, -.098 + L * .45), (x - .004, y + .016, -.098 + L * .85)], [.0085, .0065, .0005], 7, 6), 'jaw', 'tooth', .7)
e = h_(.0905, -.150, .046); B.add(ball(.0215 * hs, 16, 10), 'eye', 'head', 'body', move(*e)); B.add(ball(1., 10, 6), 'pupil', 'head', 'body', move(*(e + V(.0112, -.0158, .001) * hs)) @ turn('Z', 32) @ np.diag([.0030 * hs, .0045 * hs, .0095 * hs, 1.]))
for q in B.parts[-2:]: q['attrs'] = {}
for q in list(B.parts[first:]): B.parts.append(dict(q, v=q['v'] * [-1, 1, 1], f=[g[::-1] for g in q['f']], bone=q['bone'][:-1] + 'r' if q['bone'][-2:] == '_l' else q['bone']))

# ---- the coat: locks of hair on cards, laid from below upwards ----------------------------------------------------------------------------------
su = lambda x, a, c: np.clip((x - a) / (c - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (c - a), 0, 1))
def furry(v, n):
    """How thick the coat is, how long, and which way it lies."""
    W, _ = F.looks(v); w = lambda *k: sum(W.get(i, 0.) + W.get(i + '_l', 0.) + W.get(i + '_r', 0.) for i in k); x, y, z = v.T; u = (v - HEAD) / hs; behind = su(n[:, 1], -.05, .45); trunk = w('hips', 'chest', 'neck', 'rib')
    mane = trunk * np.maximum(behind, su(n[:, 2], .35, .8) * su(y, NE[1] - .02 * b, NE[1] + .10 * b) * su(z, CH[2] + .05 * b, CH[2] + .15 * b)); cape = .8 * w('arm') * su(z, EL[2] + .27 * b, EL[2] + .40 * b) * su(n[:, 2] * .7 + n[:, 1] * .7 + np.abs(n[:, 0]) * .25, .15, .55)
    ruff = w('head') * np.maximum(su(u[:, 1], .035, .085) * (u[:, 2] < .10), su(np.abs(u[:, 0]), .085, .115) * su(u[:, 1], -.06, .0) * (u[:, 2] < .02)); shank = (w('shin') * su(-z, -KN[2] - .02 * b, -KN[2] + .08 * b) + w('foot') * su(z, .10 * b, .15 * b)); thigh = w('thigh') * np.maximum(su(-z, -HI[2] + .10 * b, -HI[2] + .32 * b) * su(np.abs(x) + .5 * np.abs(y), HI[0] * .8, HI[0]), behind * .9, su(np.abs(x), HI[0] * .9, HI[0] * 1.35) * .9)
    sleeve = w('fore') * su(n[:, 1] - n[:, 2] * .3, .25, .7) * .8; rump = w('tail1') * su(n[:, 2], -.2, .4) * su(-y, -TAIL[1][1], -TAIL[1][1] + .10 * b)
    if KID: mane, cape, thigh, sleeve, rump = mane * su(z, NE[2] - .02, NE[2] + .06) * su(-y, -NE[1] - .14, -NE[1] - .05) * .8, cape * 0, thigh * 0, sleeve * 0, rump * 0
    parts = np.stack([mane, cape, ruff, shank, thigh, sleeve, rump]); long_ = np.array([.185, .15, .125, .135, .15, .09, .14]); m = np.clip(parts.max(0), 0, 1); L = (parts * long_[:, None]).sum(0) / np.maximum(parts.sum(0), 1e-6)
    flow = np.stack([x * .5, np.where(parts[2] > .3, .9, .28) * np.ones(len(v)), -np.ones(len(v))], 1); return m, L * b * (1. if not KID else 1.1), flow, W
def coat(count):
    v, f = BODY['v'], np.array([(g[0], g[i], g[i + 1]) for g in BODY['f'] for i in range(1, len(g) - 1)]); A = v[f]; n = np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]); area = np.linalg.norm(n, axis=1); n /= np.maximum(area, 1e-12)[:, None]; c = A.mean(1); m, *_ = furry(c, n); m = m * (m > .12); pick = rng.choice(len(f), count, p=area * m / (area * m).sum()); r = rng.dirichlet((1, 1, 1), count); p = (A[pick] * r[:, :, None]).sum(1); n = n[pick]
    near = np.array([np.argmin(((v - q) ** 2).sum(1)) for q in p]); vn = np.zeros_like(v); [np.add.at(vn, f[:, k], np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0])) for k in range(3)]; vn /= np.maximum(np.linalg.norm(vn, axis=1), 1e-9)[:, None]; n = vn[near]; m, L, flow, W = furry(p, n); names = sorted(W); W = np.stack([W[k] for k in names], 1); W[W < np.maximum(np.sort(W, 1)[:, -4], .02)[:, None]] = 0; W /= W.sum(1, keepdims=True)
    L = L * rng.uniform(.65, 1.25, count) * (.55 + .45 * m); wide = L * rng.uniform(.22, .36, count) + .012 * b; flow = flow + rng.normal(0, .22, (count, 3)); T = flow - n * (flow * n).sum(1)[:, None]; T /= np.maximum(np.linalg.norm(T, axis=1), 1e-9)[:, None]; S = np.cross(n, T); rows = []; norm = []; ROW = 3
    lift = rng.uniform(.25, .80, count); sway = rng.normal(0, .55, count); q = p - n * .006 * b
    for i in range(ROW):
        t = i / (ROW - 1); d = T * np.cos(lift * (1 - 1.35 * t))[:, None] + n * np.sin(lift * (1 - 1.35 * t))[:, None] + V(0, 0, -.45 * t) + S * (sway * (t - .35))[:, None]; d /= np.linalg.norm(d, axis=1)[:, None]
        if i: q = q + d * (L / (ROW - 1))[:, None]
        w = wide * (.62 + .55 * t - .62 * t * t) * .5; up = np.cross(d, S); up *= np.sign((up * n).sum(1))[:, None]
        for x in (-1, 0, 1): rows.append(q + S * (x * w)[:, None] + up * (.30 * w * (1 - x * x))[:, None]); norm.append(n * .55 + up * .35 + S * x * .35 + V(0, 0, .12))
    P = np.stack(rows, 1).reshape(-1, 3); N = np.stack(norm, 1).reshape(-1, 3); N /= np.linalg.norm(N, axis=1)[:, None]; k = ROW * 3; quads = [(i * 3 + x, i * 3 + x + 1, i * 3 + x + 4, i * 3 + x + 3) for i in range(ROW - 1) for x in (0, 1)]; faces = [tuple(a + k * j for a in g) for j in range(count) for g in quads]
    A, B_, C = P[faces[0][0]], P[faces[0][1]], P[faces[0][2]]
    if np.cross(B_ - A, C - A) @ N[faces[0][0]] < 0: faces = [g[::-1] for g in faces]
    me = bpy.data.meshes.new(NAME + '_coat'); me.from_pydata(P.tolist(), [], faces); me.polygons.foreach_set('use_smooth', [True] * len(faces)); card = rng.integers(0, 8, count); flip = rng.choice([-1, 1], count); uv = np.zeros((len(P), 2))
    for i in range(ROW):
        for x in (-1, 0, 1): j = np.arange(count) * k + i * 3 + x + 1; uv[j, 0] = (card % 4 + .5 + .47 * x * flip) / 4; uv[j, 1] = (card // 4 + .985 - .97 * i / (ROW - 1)) / 2
    li = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', li); me.uv_layers.new(name='UV').data.foreach_set('uv', uv[li].astype(np.float32).ravel()); o = bpy.data.objects.new(NAME + '_coat', me); bpy.context.collection.objects.link(o)
    for a, name in enumerate(names):
        g = None
        for j in np.nonzero(W[:, a] > 0)[0]: g = g or o.vertex_groups.new(name=name); g.add(list(range(j * k, j * k + k)), float(W[j, a]), 'REPLACE')
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.to_mesh(me); bm.free(); me.normals_split_custom_set_from_vertices(N.tolist()); o.parent = arm; o.modifiers.new('bones', 'ARMATURE').object = arm; print('coat', count, 'locks', len(me.polygons), 'triangles'); return o
def hair_picture(size=1024):
    """Eight locks, drawn hair by hair: dark and matted at the root, frayed at the tip."""
    r = np.random.default_rng(2); C = np.zeros((size, size, 4), np.float32); w, h = size // 4, size // 2; yy = np.arange(h); C[..., :3] = rgb('8f877a')[:3]; pale, dun, dark = (np.array(rgb(c)[:3]) for c in ('d9d3c6', 'a89b85', '5c5042'))
    for card in range(8):
        ox, oy = card % 4 * w, card // 4 * h; tips = r.uniform(.10, .90, 9) * w; tint = r.uniform(.72, 1.05)
        for s in range(150):
            t = yy / h; x0 = r.uniform(.05, .95) * w; g = tips[np.argmin(np.abs(tips - x0) + r.uniform(0, 24, 9))]; end = r.uniform(.30, 1.) * (1 - .25 * abs(x0 / w - .5)); x = x0 + (g + r.normal(0, 9) - x0) * t ** .9 * .92 + r.uniform(5, 13) * np.sin(t * r.uniform(7, 17) + r.uniform(0, 6)) * (.3 + t); thick = r.uniform(1.4, 3.4) * np.clip((end - t) / .35, 0, 1) ** .6; hue = (pale * (1 - (k := r.uniform(0, .55))) + dun * k) * tint * r.uniform(.72, 1.12); order = .5 + .5 * s / 150
            for y in np.nonzero(t < end)[0]:
                a, c = int(max(x[y] - thick[y], 1)), int(min(x[y] + thick[y] + 1, w - 2))
                if c <= a: continue
                q = 1 - ((np.arange(a, c) - x[y]) / max(thick[y], .6)) ** 2 * .55; root = np.clip(1 - t[y] / .42, 0, 1); C[oy + y, ox + a:ox + c, :3] = np.clip(q, .3, 1)[:, None] * order * (hue * (1 - .72 * root) + dark * .72 * root); C[oy + y, ox + a:ox + c, 3] = 1
    # rows run from the root down; the picture's first row lies below
    out = np.zeros_like(C)
    for row in (0, 1): out[row * h:(row + 1) * h] = C[row * h:(row + 1) * h][::-1]
    solid = out[..., 3] > 0; fill = out[..., :3].copy()
    for _ in range(12):                                                                                             # colour runs out past the hairs, so that no dark rim shows from afar
        n = np.zeros_like(fill); c = np.zeros(solid.shape, np.float32)
        for d, a in ((1, 0), (-1, 0), (1, 1), (-1, 1)): q = np.roll(solid, d, a); n += np.roll(fill, d, a) * q[..., None]; c += q
        new = ~solid & (c > 0); fill[new] = n[new] / c[new][:, None]; solid |= new
    out[..., :3] = np.clip(fill, 0, 1) ** (1 / 2.2); i = bpy.data.images.new(NAME + '_hair', size, size, alpha=True); i.pixels.foreach_set(out.ravel()); i.filepath_raw = f'{OUT}/{NAME}_hair.png'; i.file_format = 'PNG'; i.save(); i.source = 'FILE'; i.filepath = i.filepath_raw; i.reload(); i.pack(); os.remove(i.filepath_raw); return i
def hair_stuff(clay):
    m = bpy.data.materials.new(NAME + '_coat'); m.use_nodes = True; t = m.node_tree; q = t.nodes['Principled BSDF']; i = t.nodes.new('ShaderNodeTexImage'); i.image = hair_picture(); q.inputs['Roughness'].default_value = .82; k = t.nodes.new('ShaderNodeMath'); k.operation = 'ROUND'; t.links.new(i.outputs[1], k.inputs[0]); t.links.new(k.outputs[0], q.inputs['Alpha'])
    if clay: q.inputs['Base Color'].default_value = (.42, .42, .42, 1)
    else: t.links.new(i.outputs[0], q.inputs['Base Color'])
    return m

bpy.ops.wm.read_factory_settings(use_empty=True); CLAY = 'clay' in ARG
def undercoat(m):
    """Skin under the hair is pale and dull."""
    t = m.node_tree; a = t.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'white'; x = t.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; src = t.nodes['normal'].inputs['Base Color'].links[0].from_socket; t.links.new(a.outputs['Fac'], x.inputs[0]); t.links.new(src, x.inputs[6]); x.inputs[7].default_value = rgb('6f675a'); [t.links.new(x.outputs[2], s) for s in (t.nodes['normal'].inputs['Base Color'], t.nodes['base'].inputs[0])]; return m
def dull(m):
    """Old horn has no varnish."""
    t = m.node_tree; b_ = t.nodes['normal']; src = b_.inputs['Roughness'].links[0].from_socket; k = t.nodes.new('ShaderNodeMath'); k.operation = 'ADD'; k.use_clamp = True; k.inputs[1].default_value = .24; t.links.new(src, k.inputs[0]); t.links.new(k.outputs[0], b_.inputs['Roughness']); q = t.nodes['orm'].inputs[0].links[0].from_node; t.links.new(k.outputs[0], q.inputs[1]); return m
mats = {'hide': undercoat(hide('hide', '96603a', '5a3620', '8a5242', '5f362c', '3d2d20', '6a5238', pebble=70. / b, dust='b08a5e', dusty=.5)), 'blade': dull(hide('blade', '4a3826', '2a1f16', 'a8584a', '7c3436', '7d684c', 'c9b591', dusty=.3)), 'tooth': surface('tooth', dict(kind='soft', tone='bfa878', alt='7d6440', rough=.26, grime=.35), .0), 'eye': surface('eye', dict(kind='soft', tone='c07a18', alt='6a3208', rough=.06, grime=.0), .0), 'pupil': surface('pupil', dict(kind='soft', tone='060403', alt='060403', rough=.05, grime=.0), .0)}
if CLAY:
    g = bpy.data.materials.new('clay'); g.use_nodes = True; g.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.30, .30, .30, 1); g.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .7; mats = {k: g for k in mats}
bn = np.zeros_like(BODY['v']); ff = np.array([(g[0], g[i], g[i + 1]) for g in BODY['f'] for i in range(1, len(g) - 1)]); fn = np.cross(BODY['v'][ff[:, 1]] - BODY['v'][ff[:, 0]], BODY['v'][ff[:, 2]] - BODY['v'][ff[:, 0]]); [np.add.at(bn, ff[:, k], fn) for k in range(3)]; bn /= np.maximum(np.linalg.norm(bn, axis=1), 1e-9)[:, None]; BODY.setdefault('attrs', {})['white'] = su(furry(BODY['v'], bn)[0], .15, .6) * .85
arm = rig(NAME, JOINTS); made = build(B, mats, arm); COAT = coat(3000 if KID else 9000); COAT.data.materials.append(hair_stuff(CLAY)); P = np.vstack([q['v'] for q in B.parts]); print(NAME, 'triangles', B.triangles() + len(COAT.data.polygons), 'from', P.min(0).round(2), 'to', P.max(0).round(2), 'bones', len(JOINTS), flush=True)
if 'cut' in ARG: sys.exit()

# ---- motions -----------------------------------------------------------------------------------------------------------------------------------
M = Mover(arm, JOINTS); M.moving = ('hips', 'rib_l', 'rib_r'); S = lambda t, k=1, o=0.: math.sin(2 * math.pi * (k * t + o)); C = lambda t, k=1, o=0.: math.cos(2 * math.pi * (k * t + o)); O = (0, 0, 0); FLAT = {'l': (O, O), 'r': (O, O)}; pulse = lambda t, at, w: math.exp(-((((t - at + .5) % 1) - .5) / w) ** 2); mix = lambda *a: {k: tuple(sum(np.array(d.get(k, O), float) for d in a)) for k in {k for d in a for k in d}}; low = -.035 * b
def tail(t, a, k=1, lag=.13, lift=0.): return {f'tail{i + 1}': (lift * (1 - .2 * i) + 2.0 * S(t, k * 2, -lag * i), 0, a * (1 + .4 * i) * S(t, k, -lag * i)) for i in range(4)}
def breath(x): return {'rib_l': (.012 * x * b, -.004 * x * b, .004 * x * b), 'rib_r': (-.012 * x * b, -.004 * x * b, .004 * x * b)}
HANG = {'arm_l': (4, 4, 0), 'arm_r': (4, -4, 0), 'claws_l': (-6, 0, 0), 'claws_r': (-6, 0, 0)}
if KID: HANG = {**HANG, 'arm_l': (-9, 6, 0), 'arm_r': (-9, -6, 0), 'fore_l': (-18, 0, 0), 'fore_r': (-18, 0, 0)}
bow = .4 if KID else 1.                                    # the cub is low already and bends less
def idle(t):
    """It stands and smells the wind: the nose goes up in short pulls, the head turns after what it found, weight goes over to the other leg, the claws open and close."""
    r = S(t, 3); w = S(t); look = key(t, (0, 0), (.10, 0), (.20, 24), (.40, 20), (.52, -22), (.70, -26), (.84, 0), (1, 0)); up = key(t, (0, 0), (.12, 0), (.22, -13), (.36, -11), (.44, 4), (.58, 8), (.72, 5), (.86, 0), (1, 0)); sniff = sum(pulse(t, a, .009) for a in (.23, .26, .29, .32, .345)); roll = key(t, (0, 0), (.45, 0), (.60, -9), (.72, 6), (.84, 0), (1, 0))
    return mix(HANG, {'hips': (.5 * r, 2.2 * w, 2 * S(t, 1, .1)), 'chest': (-1.8 * r + .15 * up, -2.4 * w, .22 * look), 'neck': (.4 * up + 1.2 * S(t, 3, -.06), 0, .35 * look), 'head': (.6 * up - 3.5 * sniff + S(t, 3, -.1), roll, .45 * look), 'jaw': (3 + 2 * S(t, 3, -.1) + 9 * pulse(t, .56, .035), 0, 0), 'arm_l': (2.5 * r, -1.5 * r, 0), 'arm_r': (2.5 * S(t, 3, -.05), 1.5 * r, 0), 'fore_l': (-3 * S(t, 3, -.12), 0, 3 * w), 'fore_r': (-3 * S(t, 3, -.16), 0, 3 * w), 'claws_l': (16 * pulse(t, .47, .05) - 8 * pulse(t, .60, .04), 0, 0), 'claws_r': (18 * pulse(t, .76, .05), 0, 0), 'hand_l': (4 * S(t, 2, .2), 0, 0), 'hand_r': (4 * S(t, 2), 0, 0)}, tail(t, 9)), {'hips': (.030 * b * w, 0, low - .006 * b * r)} | breath(S(t, 3, .04) + .8 * sniff), FLAT
rb = AN - BA - V(0, -.255, -.056) * b                                    # it rolls off over the tips of its toes
def tread(t, on, L, lift, push):
    t %= 1
    if t < on: u = t / on; y, z, a = -L + 2 * L * u, 0., key(u, (0, -5), (.14, 0), (.55, 0), (1, push))
    else: u = (t - on) / (1 - on); e = u * u * (3 - 2 * u); y, z, a = L - 2 * L * e, lift * math.sin(math.pi * u), key(u, (0, push), (.4, push + 8), (1, -5))
    d = math.radians(a); return (0, y + rb[1] * math.cos(d) - rb[2] * math.sin(d) - rb[1], z + rb[1] * math.sin(d) + rb[2] * math.cos(d) - rb[2]), (a, 0, 0)
def walk(t):
    s, c = S(t, 1, .06), C(t); L = .30 * b
    return mix(HANG, {'hips': (5, 4 * s, 8 * c), 'chest': (4 + 2.5 * C(t, 2, -.05), -5 * s, -12 * C(t, 1, -.04)), 'neck': (-3, 0, 2 * c), 'head': (-5 + 3 * C(t, 2, -.14), 2 * s, 4 * C(t, 1, -.02)), 'jaw': (4 + 3 * C(t, 2, -.2), 0, 0), 'arm_l': (19 * C(t, 1, -.05), 0, 0), 'arm_r': (-19 * C(t, 1, -.05), 0, 0), 'fore_l': (-9 + 9 * C(t, 1, -.14), 0, 0), 'fore_r': (-9 - 9 * C(t, 1, -.14), 0, 0), 'hand_l': (9 * C(t, 1, -.22), 0, 0), 'hand_r': (-9 * C(t, 1, -.22), 0, 0)}, tail(t, 12, 1, .15)), {'hips': (.040 * b * s, 0, -.055 * b - .024 * b * C(t, 2, .0))} | breath(.6 * S(t, 2)), {'l': tread(t, .58, L, .17 * b, 25), 'r': tread(t + .5, .58, L, .17 * b, 25)}
def run(t):
    """Bent low, long bounds, the arms thrown."""
    s, c = S(t, 1, .06), C(t); L = .46 * b
    return mix(HANG, {'hips': (17 * bow, 5 * s, 11 * c), 'chest': (13 * bow + 5 * C(t, 2, -.05), -6 * s, -17 * C(t, 1, -.04)), 'neck': (-11 * bow, 0, 3 * c), 'head': (-14 * bow + 5 * C(t, 2, -.14), 2 * s, 5 * C(t, 1, -.02)), 'jaw': (15 + 6 * C(t, 2, -.2), 0, 0), 'arm_l': (6 + 27 * C(t, 1, -.05), 8, 0), 'arm_r': (6 - 27 * C(t, 1, -.05), -8, 0), 'fore_l': (-26 + 14 * C(t, 1, -.14), 0, 0), 'fore_r': (-26 - 14 * C(t, 1, -.14), 0, 0), 'hand_l': (14 * C(t, 1, -.22), 0, 0), 'hand_r': (-14 * C(t, 1, -.22), 0, 0)}, tail(t, 13, 1, .15, 12)), {'hips': (.030 * b * s, -.04 * b, -.085 * b - .050 * b * C(t, 2, -.10))} | breath(S(t, 2)), {'l': tread(t, .40, L, .30 * b, 34), 'r': tread(t + .5, .40, L, .30 * b, 34)}
def attack(t):
    """It opens itself wide, then the right claw comes over and down with a step behind it, and the left rips back up across."""
    k = lambda *r: key(t, *r); go = .26 * b
    q = {'hips': k((0, O), (.24, (-8, 0, -14)), (.42, (12 * bow, 0, 16)), (.60, (8 * bow, 0, -14)), (.76, (5, 0, -8)), (1, O)), 'chest': k((0, O), (.25, (-15, 0, -20)), (.43, (18 * bow, 0, 26)), (.61, (4, 0, -26)), (.78, (2, 0, -12)), (1, O)), 'neck': k((0, O), (.25, (8, 0, 8)), (.43, (-10, 0, -12)), (.62, (-6, 0, 12)), (1, O)), 'head': k((0, O), (.24, (10, 0, 14)), (.42, (-16, 0, -16)), (.62, (-10, 0, 16)), (1, O)), 'jaw': k((0, (4, 0, 0)), (.20, (16, 0, 0)), (.40, (32, 0, 0)), (.64, (26, 0, 0)), (.80, (8, 0, 0)), (1, (4, 0, 0))),
         'arm_r': k((0, O), (.26, (-105, 38, 10)), (.43, (-58, -16, 24)), (.60, (-6, -4, 6)), (1, O)), 'fore_r': k((0, O), (.27, (-58, 0, 0)), (.44, (-6, 0, 0)), (.60, (-14, 0, 0)), (1, O)), 'hand_r': k((0, O), (.28, (-26, 0, 0)), (.45, (24, 0, 0)), (.64, (6, 0, 0)), (1, O)), 'claws_r': k((0, O), (.28, (-24, 0, 0)), (.45, (12, 0, 0)), (1, O)),
         'arm_l': k((0, O), (.26, (12, -28, 0)), (.44, (16, -18, 0)), (.62, (-92, 20, -22)), (.78, (-50, 0, -8)), (1, O)), 'fore_l': k((0, O), (.30, (-20, 0, 0)), (.46, (-10, 0, 0)), (.63, (-34, 0, 0)), (1, O)), 'hand_l': k((0, O), (.46, (18, 0, 0)), (.62, (-22, 0, 0)), (1, O)), 'claws_l': k((0, O), (.46, (-18, 0, 0)), (.64, (12, 0, 0)), (1, O))}
    q |= {f'tail{i + 1}': k((0, O), (.26 + .02 * i, (8, 0, 14)), (.46 + .03 * i, (-6, 0, -16)), (.66 + .03 * i, (0, 0, 12)), (1, O)) for i in range(4)}
    return mix(HANG, q), {'hips': k((0, (0, 0, low)), (.25, (0, .10 * b, low * 2.4)), (.43, (0, -go, low * 3)), (.64, (0, -go * .9, low * 2)), (1, (0, 0, low)))} | breath(k((0, 0), (.25, 1.8), (.44, -1), (1, 0))), {'l': ((0, k((0, 0), (.27, 0), (.41, -go * 1.25), (.76, -go * 1.25), (.92, 0), (1, 0)), k((0, 0), (.27, 0), (.34, .11 * b), (.41, 0), (.76, 0), (.84, .08 * b), (.92, 0), (1, 0))), O), 'r': FLAT['r']}
def hit(t): k = lambda *r: key(t, *r); return mix(HANG, {'hips': k((0, O), (.22, (-6, 3, 8)), (1, O)), 'chest': k((0, O), (.24, (-15, 5, 16)), (.6, (4, 0, -2)), (1, O)), 'neck': k((0, O), (.2, (8, 0, 6)), (.5, (-6, 0, 0)), (1, O)), 'head': k((0, O), (.18, (15, 0, -12)), (.42, (-16, 11, 18)), (.72, (4, 0, -3)), (1, O)), 'jaw': k((0, (4, 0, 0)), (.24, (30, 0, 0)), (.6, (8, 0, 0)), (1, (4, 0, 0)))} | {f'{n}_{x}': k((0, O), (.27 + d, (-a, -s * 12, 0)), (1, O)) for n, a in (('arm', 30), ('fore', 28), ('hand', 16)) for s, x, d in ((1, 'l', 0), (-1, 'r', .05))} | {f'tail{i + 1}': k((0, O), (.26 + .06 * i, (4, 0, -16)), (1, O)) for i in range(4)}), {'hips': k((0, (0, 0, low)), (.24, (0, .09 * b, low * 2)), (1, (0, 0, low)))} | breath(k((0, 0), (.2, -1.6), (.6, .8), (1, 0))), FLAT
def death(t):
    """It rears, the knees go, it comes down on them and falls over its shoulder on its side."""
    k = lambda *r: key(t, *r); q = {'hips': k((0, O), (.13, (-8, 0, 6)), (.38, (12, 5, 3)), (.50, (18, 14, 3)), (.76, (10, 84, 10)), (.84, (10, 78, 10)), (1, (10, 81, 10))), 'chest': k((0, O), (.14, (-17, 0, 10)), (.40, (16, 0, 0)), (.78, (10, 5, -5)), (1, (12, 6, -6))), 'neck': k((0, O), (.14, (-10, 0, 0)), (.42, (12, 0, 0)), (.80, (6, 4, 4)), (1, (8, 6, 5))), 'head': k((0, O), (.15, (-20, 0, 12)), (.36, (4, 0, 0)), (.50, (12, 0, 0)), (.80, (-6, 7, 9)), (1, (-1, 8, 10))), 'jaw': k((0, (4, 0, 0)), (.16, (34, 0, 0)), (.46, (6, 0, 0)), (.84, (20, 0, 0)), (1, (16, 0, 0)))}
    for s, x in ((1, 'l'), (-1, 'r')): q |= {f'arm_{x}': k((0, O), (.16, (-50, -s * 26, 0)), (.44, (-20, -s * 8, 0)), (.82, (-52, 26 + s * 14, s * 8)), (1, (-56, 26 + s * 14, s * 10))), f'fore_{x}': k((0, O), (.18, (-36, 0, 0)), (.45, (-16, 0, 0)), (.86, (-38, 0, 0)), (1, (-44, 0, 0))), f'hand_{x}': k((0, O), (.5, (12, 0, 0)), (1, (20, 0, 0))), f'claws_{x}': k((0, O), (.18, (-20, 0, 0)), (.6, (10, 0, 0)), (1, (22, 0, 0))), f'thigh_{x}': k((0, O), (.12, (-4, 0, 0)), (.40, (-40, -s * 7, 0)), (.80, (-44 - 10 * s, 10 + 8 * s, 0)), (1, (-50 - 10 * s, 10 + 8 * s, 0))), f'shin_{x}': k((0, O), (.40, (74, 0, 0)), (.80, (58, 0, 0)), (1, (64, 0, 0))), f'foot_{x}': k((0, O), (.40, (-24, 0, 0)), (.84, (14, 0, 0)), (1, (18, 0, 0)))}
    return q | {f'tail{i + 1}': k((0, O), (.18, (6, 0, 9)), (.44 + .03 * i, (-6 + 5 * i, 0, 9)), (.84 + .03 * i, (-3, 0, 13)), (1, (-3, 0, 12))) for i in range(4)}, {'hips': k((0, (0, 0, low)), (.40, (0, -.06 * b, 0)), (1, (-.10 * b, -.05 * b, 0)))} | breath(k((0, 0), (.15, 1.5), (.5, -1.), (1, -1.6))), None
def lowest():
    d = bpy.context.evaluated_depsgraph_get(); r = 9.
    for o in made.values(): me = o.evaluated_get(d).data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); r = min(r, float(v[2::3].min()))
    return r
FREE = {'hips': 14, 'chest': 14, 'neck': 14, 'head': 22, 'tail1': 22, 'tail2': 24, 'tail3': 26, 'tail4': 28} | {f'{n}_{x}': a for n, a in (('arm', 60), ('fore', 45), ('hand', 30), ('thigh', 46), ('shin', 34), ('foot', 26)) for x in 'lr'}
if any(k in ARG for k in ('move', 'bake', 'end')): death = comes_to(death, settle(M, B, death(1.), FREE), .50, .82)
CLIPS = {'idle': (180, idle), 'walk': (30 if KID else 36, walk), 'run': (15 if KID else 19, run), 'attack': (34 if KID else 40, attack), 'hit': (20, hit), 'death': (48 if KID else 56, death)}
mid = HEAD[2] * .52; far = 4.0 if KID else 4.9
def views():
    for n, d in (('front', 0), ('three', -38), ('left', -90), ('back', 150)): shoot(f'{NAME}-{n}', (0, .16 * b, mid * 1.06), d, far, HEAD[2] * .95, (640, 640), samples=14)
    M.show({'jaw': (20, 0, 0)}, {}, FLAT); shoot(f'{NAME}-face', h_(0, -.12, .02), -34, 1.45 * hs, HEAD[2] + .10, (640, 600), samples=20); shoot(f'{NAME}-flank', CH, 70, 1.9 * b, CH[2] + .3 * b, (640, 600), samples=16); M.clear()
if CLAY: daylight(); M.show(*idle(0)); [shoot(f'{NAME}-c{i}', (0, .16 * b, mid * 1.08), d, far * 1.02, HEAD[2] * 1.15, (640, 700), samples=16) for i, d in enumerate((-90, -40))]
if 'look' in ARG: daylight(); views()
if 'move' in ARG:
    if 'look' not in ARG: daylight()
    CLIPS['death'] = (CLIPS['death'][0], M.grounded(death, lowest, 0., 20))
    for name, shots in {'idle': (.25, .66), 'walk': (0, .3), 'run': (.05, .3, .55), 'attack': (.26, .43, .62), 'hit': (.3,), 'death': (.42, .72, 1)}.items():
        for t in shots: M.show(*CLIPS[name][1](t)); print(name, t, 'lowest %.3f' % lowest(), flush=True); shoot(f'{NAME}-m-{name}{round(t * 100)}', (0, .15 * b, mid), -58, far * 1.15, HEAD[2] * 1.1, (420, 360), 50, 6)
if 'probe' in ARG:
    for name in CLIPS: print(name, 'lowest', [(round(t, 2), (M.show(*CLIPS[name][1](t)), round(lowest(), 3))[1]) for t in np.linspace(0, 1, 15)])
    sys.exit()
if 'bake' in ARG:
    CLIPS['death'] = (CLIPS['death'][0], M.grounded(death, lowest)); [CLIPS.__setitem__(k_, (CLIPS[k_][0], M.grounded(CLIPS[k_][1], lowest, 2))) for k_ in ('idle', 'walk', 'run', 'attack', 'hit')]
    bake(list(made.values()), 2048, 6)
    for name, (n, pose) in CLIPS.items(): M.clip(name, n, pose)
    save(arm, list(made.values()) + [COAT], NAME, '../tactics/creatures'); daylight(); views()
    for name, t in (('idle', .25), ('walk', .3), ('run', .3), ('attack', .43), ('death', 1)): M.show(*CLIPS[name][1](t)); shoot(f'{NAME}-m-{name}{round(t * 100)}', (0, .1, mid), -58, far * 1.15, HEAD[2], (460, 400), 50, 10)
