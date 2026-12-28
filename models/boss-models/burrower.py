"""The thing in the mine and the one that laid it. Our own design: a blind hunter under a dome of horn, scythes for hands, breathing through slits in its flanks. burrower.py young|mother look|move|bake"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flesh import *
ARG = sys.argv[sys.argv.index('--') + 1:]; MUM = 'mother' in ARG; NAME = 'wanamingo_mother' if MUM else 'wanamingo'; rng = np.random.default_rng(5 if MUM else 3); B = Body(NAME); m_ = lambda p: np.asarray(p, float) * [-1, 1, 1]; wide = .09 if MUM else 0.
HI, KN, AN, BA = V(.19 + wide, .10, .86), V(.27 + wide, -.21, .54), V(.26 + wide, .17, .27), V(.265 + wide, -.02, .055); SH, EL, WR = V(.25, -.34, 1.07), V(.44, -.10, .82), V(.38, -.52, .66); HEAD = V(0, -.50, 1.14); back = .34 if MUM else 0.
TAIL = [V(0, .28, .92), V(0, .62 + back, .80), V(0, 1.00 + back, .72), V(0, 1.34 + back, .80), V(0, 1.60 + back, 1.00)]
JOINTS = {'hips': (None, V(0, .12, .90)), 'chest': ('hips', V(0, -.16, 1.04)), 'head': ('chest', HEAD), 'jaw': ('head', V(0, -.60, 1.045)), 'tail1': ('hips', TAIL[0]), 'tail2': ('tail1', TAIL[1]), 'tail3': ('tail2', TAIL[2]), 'tail4': ('tail3', TAIL[3])}
if MUM: JOINTS |= {'sac': ('hips', V(0, .20, .86))}
for s, f in (('l', V), ('r', lambda *a: m_(V(*a)))):
    JOINTS |= {f'rib_{s}': ('chest', f(.16, -.16, 1.0)), f'arm_{s}': ('chest', f(*SH)), f'fore_{s}': (f'arm_{s}', f(*EL)), f'blade_{s}': (f'fore_{s}', f(*WR)), f'thigh_{s}': ('hips', f(*HI)), f'shin_{s}': (f'thigh_{s}', f(*KN)), f'foot_{s}': (f'shin_{s}', f(*AN))}
    if MUM: JOINTS |= {f'clasp_{s}': ('chest', f(.14, -.42, .93))}

# ---- the body --------------------------------------------------------------------------------------------------------------------------------
F = Flesh(.045, wet=.12, raw=.0, shell=0., fold=.35); C_, O_ = F.chain, F.blob
C_([(0, .36, .91), (0, .12, .93), (0, -.14, 1.03), (0, -.36, 1.10)], [.12, .185, .215, .19], [(0, 'hips'), (.38, 'hips'), (.72, 'chest'), (1, 'chest')], k=.06, flat=((1, 0, 0), .88))
O_((0, -.02, .87), (.155, .30, .115), 'hips' if MUM else 'chest', turn('X', 16), k=.08, raw=.42, wet=.45, fold=.8)
C_([(0, -.28, 1.10), (0, -.46, 1.14), (0, -.62, 1.13)], [.165, .150, .135], [(0, 'chest'), (.5, 'head'), (1, 'head')], k=.06, fold=1., raw=.32, wet=.35)
# the dome, a hood of horn with its rim standing off the face
O_((0, -.75, 1.235), (.185, .375, .150), 'head', turn('X', 13), k=.045, shell=1., wet=.55, fold=0.); O_((0, -.42, 1.315), (.140, .27, .095), 'head', turn('X', -9), k=.07, shell=1., wet=.4, fold=0.); O_((0, -.18, 1.32), (.085, .20, .055), 'chest', turn('X', -14), k=.05, shell=.9, wet=.3, fold=0.)
C_([(0, -.58, 1.12), (0, -.80, 1.10), (0, -1.03, 1.065)], [.135, .115, .070], 'head', k=.035, raw=.75, wet=.75, fold=.7)
# jaw: two bars that meet, a floor of flesh between them; the mouth is hollowed out above it
f0 = len(F.p); C_([(.100, -.58, 1.045), (.094, -.76, .985), (.056, -.96, .965), (.006, -1.05, .985)], [.050, .042, .034, .030], 'jaw', k=.03, raw=.55, wet=.8, fold=.5); C_([(.115, -.50, 1.12), (.118, -.62, 1.06), (.092, -.76, .995)], [.040, .038, .022], [(0, 'head'), (.55, 'head'), (1, 'jaw')], k=.03, raw=.85, wet=.8, fold=1.); F.mirror(f0); O_((0, -.78, .985), (.075, .20, .028), 'jaw', turn('X', 7), k=.04, raw=1., wet=1., fold=.4)
O_((0, -.93, 1.022), (.074, .185, .031), 'head', turn('X', 8), k=.018, cut=True, raw=1.4, wet=1.4, fold=.8)
# along the rim of the dome, pits that feel warmth
f0 = len(F.p)
for i, a in enumerate(np.linspace(24, 106, 6)): t = math.radians(a); c = put(move(0, -.75, 1.235) @ turn('X', 13), V(.186 * math.sin(t), -.376 * math.cos(t), -.028)); O_(c, (.017, .017, .0095), 'head', turn('Z', a), k=.010, cut=True, raw=1.5, wet=1.3)
# ribs, flank muscle, and the slits it breathes through
for i, y in enumerate(np.linspace(-.38, .06, 6)): C_([(.030, y + .03, 1.225 - .12 * i / 5), (.165, y, 1.16 - .12 * i / 5), (.215, y + .03, 1.02 - .11 * i / 5), (.13, y + .07, .885 - .06 * i / 5)], [.012, .021, .019, .010], [(0, 'chest'), (.4, 'rib_l'), (1, 'rib_l')], k=.030, fold=.2, share=1.4)
for i, y in enumerate(np.linspace(-.285, -.02, 4)): O_((.222 - .004 * i, y, 1.045 - .035 * i), (.030, .0105, .050), 'rib_l', turn('X', 14) @ turn('Y', -12), k=.016, cut=True, raw=1.6, wet=1.5)
# arms: shoulder, two heads of muscle, a hard forearm, a cuff where the scythe grows out
C_([SH + V(-.10, .02, .02), SH, (SH + EL) / 2 + V(.01, .01, .01), EL], [.075, .088, .066, .046], [(0, 'chest'), (.25, 'arm_l'), (.88, 'arm_l'), (1, 'fore_l')], k=.05, fold=[.8, .2, .2, 1.2]); C_([SH + V(.02, .05, -.02), (SH + EL) / 2 + V(.02, .045, -.02), EL + V(-.01, .02, 0)], [.03, .043, .020], 'arm_l', k=.03); C_([SH + V(.02, -.05, 0), (SH + EL) / 2 + V(-.01, -.042, -.01), EL + V(0, -.02, 0)], [.03, .036, .018], 'arm_l', k=.03)
C_([EL, EL * .68 + WR * .32, WR], [.047, .062, .036], [(0, 'arm_l'), (.12, 'fore_l'), (.9, 'fore_l'), (1, 'blade_l')], k=.04, fold=[1.2, .1, 1.]); C_([EL + V(.01, .02, .03), EL * .6 + WR * .4 + V(.02, 0, .035), WR + V(.01, .02, .015)], [.018, .030, .012], 'fore_l', k=.025); C_([WR + V(0, .02, 0), WR + V(-.005, -.06, .012), WR + V(-.015, -.13, .035)], [.040, .048, .032], 'blade_l', k=.03, fold=1., raw=.5, wet=.5)
for x, dz in ((.030, -.030), (-.032, -.026)): C_([WR + V(x * .5, -.03, -.02), WR + V(x * 1.4, -.10, dz * 1.8), WR + V(x * 1.2, -.165, dz * 1.5)], [.020, .016, .010], 'blade_l', k=.018, fold=.8)
# legs that fold the other way at the hock
C_([HI + V(-.05, .03, .02), HI * .55 + KN * .45 + V(.015, .01, 0), KN], [.150, .128, .066], [(0, 'hips'), (.16, 'thigh_l'), (.86, 'thigh_l'), (1, 'shin_l')], k=.07, fold=[.6, .1, 1.2], flat=((1, 0, 0), .82)); C_([HI + V(.03, .11, .02), (HI + KN) / 2 + V(.02, .115, -.01), KN + V(-.005, .075, -.015)], [.06, .068, .026], 'thigh_l', k=.045); C_([HI + V(.03, -.10, .03), (HI + KN) / 2 + V(.02, -.085, .03), KN + V(0, -.02, .02)], [.05, .060, .028], 'thigh_l', k=.04)
C_([KN, KN * .66 + AN * .34 + V(0, .035, 0), AN], [.064, .072, .036], [(0, 'thigh_l'), (.12, 'shin_l'), (.9, 'shin_l'), (1, 'foot_l')], k=.04, fold=[1.2, .1, 1.]); C_([KN + V(0, .07, -.02), (KN + AN) / 2 + V(0, .055, .05), AN + V(0, .035, .035)], [.030, .032, .013], 'shin_l', k=.03); O_(AN + V(0, .022, .008), (.034, .042, .040), 'foot_l', k=.03, fold=1.)
C_([AN, (AN + BA) / 2 + V(0, -.012, .012), BA + V(0, 0, .022)], [.038, .036, .046], [(0, 'shin_l'), (.15, 'foot_l'), (1, 'foot_l')], k=.03, fold=.9)
for x, yaw, L in ((-.058, 20, .15), (0, 0, .19), (.058, -20, .15)):
    d = V(-math.sin(math.radians(yaw)) * -1, -math.cos(math.radians(yaw)), 0) * [-1, 1, 1]; C_([BA + V(x * .5, .02, .012), BA + V(x, -.03, .028) + d * L * .35, BA + V(x, -.03, -.012) + d * L], [.034, .032, .024], 'foot_l', k=.020, fold=1.1)
C_([BA + V(0, .05, .02), BA + V(0, .10, -.012)], [.024, .018], 'foot_l', k=.02, n=6); F.mirror(f0)
# the ridge of the back and the tail
for i, t in enumerate(np.linspace(0, 1, 9)): p = curve([(0, -.08, 1.275), (0, .10, 1.145), (0, .30, 1.045), (0, .46, .985)], 50)[int(t * 49)]; O_(p, (.024 - .008 * t, .032, .030 - .010 * t), 'chest' if t < .3 else 'hips', k=.022, shell=.75, fold=0., share=.6)
C_(TAIL, [.125, .088, .058, .034, .013], [(0, 'hips'), (.08, 'tail1'), (.25, 'tail1'), (.36, 'tail2'), (.50, 'tail2'), (.60, 'tail3'), (.75, 'tail3'), (.85, 'tail4'), (1, 'tail4')], k=.07, n=30, fold=.75, flat=((1, 0, 0), .86))
if MUM:                                                                                                                                      # the sac she drags her brood in
    O_((0, .46, .80), (.300, .46, .275), 'sac', turn('X', -8), k=.12, raw=1., wet=.95, fold=.25, share=1.6, melt=.05)
    for i in range(30):
        u = rng.normal(size=3); u /= np.linalg.norm(u); u[2] = -abs(u[2]) * .6 + .28 * u[2]; u /= np.linalg.norm(u); e = rng.uniform(.055, .085); O_(put(move(0, .46, .80) @ turn('X', -8), u * V(.287, .438, .262)), (e, e * 1.2, e), 'sac', k=.026, raw=1.1, wet=1.15, fold=0., share=1.6, melt=.05)
    f0 = len(F.p); C_([(.10, -.36, .97), (.20, -.46, .88), (.17, -.60, .82), (.09, -.68, .85)], [.042, .032, .026, .014], [(0, 'chest'), (.2, 'clasp_l'), (1, 'clasp_l')], k=.03, raw=.5, wet=.5, fold=.9); F.mirror(f0)
def shape(v, n, L):
    """Growth ridges on the dome, a seam down its middle, and a skin that is nowhere quite even."""
    x, y, z = v.T; h = L['shell']; r = .0024 * np.sin(62 * np.sqrt((x * 1.6) ** 2 + (y + .30) ** 2 + (z - 1.3) ** 2)) * h - .006 * h * np.exp(-(x / .012) ** 2) * (n[:, 2] > .2); q = np.sin(31 * x + 5 * np.sin(17 * y)) * np.sin(27 * y + 4 * np.sin(23 * z)) * np.sin(29 * z + 3 * x); return r + .0030 * q * (1 - h)
F.onto(B, 'hide', 'body', .010, 33000 if MUM else 27000, shape, lambda c: np.where((c[:, 1] < -.50) & (c[:, 2] > .93), 1.5, np.where(c[:, 1] < -.36, 1.1, .92)))

# ---- horn: scythes, claws, needles, crest -----------------------------------------------------------------------------------------------------
def H_(vf, bone, mat='blade', wet=.2, at=None):
    B.add(vf, mat, bone, 'body', at); v = B.parts[-1]['v']; B.parts[-1]['attrs'] = {'shell': 1., 'wet': wet, 'along': np.linalg.norm(v - v[0], axis=1), 'raw': 0., 'fold': 0.}
first = len(B.parts)
H_(horn([WR + V(-.010, -.10, .028), WR + V(-.022, -.24, .075), WR + V(-.055, -.42, .055), WR + V(-.10, -.555, -.055), WR + V(-.125, -.60, -.175)], [.033, .041, .033, .017, .001], 14, 26, .36, .55), 'blade_l', wet=.4)
for x, dz in ((.030, -.030), (-.032, -.026)): p = WR + V(x * 1.2, -.16, dz * 1.5); H_(horn([p, p + V(0, -.032, .002), p + V(-x * .3, -.055, -.022)], [.0105, .008, .001], 8, 7), 'blade_l')
for x, yaw, L in ((-.058, 20, .15), (0, 0, .19), (.058, -20, .15)): d = V(math.sin(math.radians(yaw)), -math.cos(math.radians(yaw)), 0) * [-1, 1, 1]; p = BA + V(x, -.03, -.010) + d * (L - .006); H_(horn([p, p + d * .045 + V(0, 0, .010), p + d * .085 + V(0, 0, -.040)], [.0225, .017, .001], 10, 9, .8), 'foot_l')
p = BA + V(0, .10, -.010); H_(horn([p, p + V(0, .03, .004), p + V(0, .055, -.030)], [.016, .011, .001], 8, 7), 'foot_l')
if MUM: p = V(.09, -.675, .85); H_(horn([p, p + V(-.03, -.035, .01), p + V(-.055, -.05, -.02)], [.013, .010, .001], 8, 7), 'clasp_l')
def tooth(p, d, L, r, bone, bend=.25): d = np.array(d, float) / np.linalg.norm(d); q = np.asarray(p, float); H_(horn([q - d * .012, q + d * L * .5 + V(0, .010 * bend, 0), q + d * L + V(0, .045 * bend, 0)], [r, r * .72, .0006], 7, 6), bone, 'tooth', .8)
from mathutils.bvhtree import BVHTree
GUM = BVHTree.FromPolygons(B.parts[0]['v'].tolist(), B.parts[0]['f'])
def gum(x, y, up):
    """Where the roof (up) or the floor of the mouth really is."""
    p, *_ = GUM.ray_cast(Vector((x, y, 1.026 - .10 * (y + .93))), Vector((0, 0, 1 if up else -1)), .12); return None if p is None else np.array(p)
for i, t in enumerate(np.linspace(.03, .97, 14)):                                                                                             # needles, long in front
    y = -1.082 + .27 * t; x = .058 * math.sin(min(t * 1.5, 1) * math.pi / 2) + .008; L = rng.uniform(.040, .058) * (1.25 - .5 * t); a, b = gum(x, y, True), gum(x + .002, y + .006, False)
    if a is not None: tooth(a, (.10, -.10, -1), L, .0068, 'head')
    if b is not None and i % 4 != 3: tooth(b, (.16, -.16, 1), L * .9, .0062, 'jaw', .1)
for q in list(B.parts[first:]): B.parts.append(dict(q, v=q['v'] * [-1, 1, 1], f=[g[::-1] for g in q['f']], bone=q['bone'][:-1] + 'r' if q['bone'][-2:] == '_l' else q['bone']))
if MUM:
    for i, (x, L) in enumerate(((0, .30), (.075, .27), (-.075, .17), (.135, .20), (-.135, .22))): p = V(x, -.42 + abs(x) * .3, 1.365 - abs(x) * .85); H_(horn([p - V(0, 0, .02), p + V(x * .5, L * .42, L * .42), p + V(x * .9, L * 1.05, L * .46)] if i != 2 else [p - V(0, 0, .02), p + V(x * .3, L * .3, L * .35), p + V(x * .4, L * .5, L * .5)], [.032, .022, .001] if i != 2 else [.032, .027, .019], 10, 12), 'head')   # one is broken off
bpy.ops.wm.read_factory_settings(use_empty=True)
pal = dict(dry='6b4a38', dark='3d2a24', raw='a06a5e', raw2='6f3d3e', shell='261b1d', shell2='4a332c') if not MUM else dict(dry='5f4a40', dark='352825', raw='b38a70', raw2='87504a', shell='221a1c', shell2='463731')
mats = {'hide': hide('hide', **pal), 'blade': hide('blade', '2b2220', '1c1614', 'a8584a', '7c3436', '3a2c24', '7d6a4e', dusty=.3), 'tooth': surface('tooth', dict(kind='soft', tone='c8b58c', alt='8d7350', rough=.24, grime=.25), .0)}
arm = rig(NAME, JOINTS); made = build(B, mats, arm); P = np.vstack([q['v'] for q in B.parts]); print(NAME, 'triangles', B.triangles(), 'from', P.min(0).round(2), 'to', P.max(0).round(2), 'bones', len(JOINTS))
if 'cut' in ARG: sys.exit()

# ---- motions -----------------------------------------------------------------------------------------------------------------------------------
M = Mover(arm, JOINTS); M.moving = ('hips', 'rib_l', 'rib_r') + (('sac',) if MUM else ()); S = lambda t, k=1, o=0.: math.sin(2 * math.pi * (k * t + o)); C = lambda t, k=1, o=0.: math.cos(2 * math.pi * (k * t + o)); O = (0, 0, 0); FLAT = {'l': (O, O), 'r': (O, O)}; pulse = lambda t, at, w: math.exp(-((((t - at + .5) % 1) - .5) / w) ** 2); slow = .6 if MUM else 1.
def tail(t, a, k=1, lag=.13, lift=0.): return {f'tail{i + 1}': (lift * (1 - .2 * i) + 2.0 * S(t, k * 2, -lag * i), 0, a * (1 + .4 * i) * S(t, k, -lag * i)) for i in range(4)}
def breath(x): return {'rib_l': (.011 * x, 0, .003 * x), 'rib_r': (-.011 * x, 0, .003 * x)} | ({'sac': (0, .004 * x, -.010 * x)} if MUM else {})
def idle(t):
    """It listens: weight goes from one leg to the other, the dome swings after a sound, stops, and swings back; the scythes tremble."""
    b = S(t, 3); look = key(t, (0, 0), (.16, 0), (.26, 17), (.44, 14), (.54, -15), (.74, -12), (.86, 0), (1, 0)); tilt = key(t, (0, 0), (.30, 0), (.38, 9), (.46, 0), (.60, -8), (.70, 0), (1, 0)); w = S(t)
    return {'hips': (.6 * b, 2.0 * w, 2.5 * S(t, 1, .1)), 'chest': (-1.8 * b, -2.0 * w, .18 * look), 'head': (1.6 * S(t, 3, -.08) + 3 * S(t, 1, .2), tilt, look), 'jaw': (4 + 2.5 * S(t, 3, -.1) + 12 * pulse(t, .36, .025) + 10 * pulse(t, .41, .02), 0, 0), 'arm_l': (2.5 * b, -1.5 * b, 0), 'arm_r': (2.5 * S(t, 3, -.05), 1.5 * b, 0), 'fore_l': (-3 * S(t, 3, -.12), 0, 3 * w), 'fore_r': (-3 * S(t, 3, -.16), 0, 3 * w), 'blade_l': (6 * S(t, 3, -.2) + 9 * pulse(t, .5, .03), 0, 4 * S(t, 2)), 'blade_r': (6 * S(t, 3, -.25) + 9 * pulse(t, .22, .03), 0, 4 * S(t, 2, .3))} | ({'clasp_l': (5 * S(t, 4), 0, 7 * S(t, 2)), 'clasp_r': (5 * S(t, 4, .3), 0, -7 * S(t, 2, .2)), 'sac': (1.2 * b, 1.5 * w, 0)} if MUM else {}) | tail(t, 6), {'hips': (.030 * w, 0, -.030 - .010 * b)} | breath(S(t, 3, -.02)), FLAT
def tread(t):
    t %= 1; on = .58; L = .30 * (.75 if MUM else 1)
    if t < on: return (0, -L + 2 * L * t / on, 0), key(t / on, (0, -6), (.14, 0), (.60, 0), (1, 30))
    u = (t - on) / (1 - on); e = u * u * (3 - 2 * u); return (0, L - 2 * L * e, .16 * math.sin(math.pi * u)), key(u, (0, 30), (.4, 34), (1, -6))
def step(t): p, a = tread(t); d = math.radians(a); return (p[0], p[1], p[2] + max(.47 * math.sin(d), 0) - .27 * (1 - math.cos(d))), (a, 0, 0)
def walk(t): s, c = S(t, 1, .06), C(t); jolt = math.exp(-((t * 2) % 1) / .2); return {'hips': (4, 4 * s, 8 * c), 'chest': (3 + 2.5 * C(t, 2, -.05), -4 * s, -11 * C(t, 1, -.04)), 'head': (-5 + 3.5 * C(t, 2, -.14), 2 * s, 5 * C(t, 1, -.02)), 'jaw': (4 + 3 * C(t, 2, -.2), 0, 0), 'arm_l': (15 * C(t, 1, -.05), 0, 0), 'arm_r': (-15 * C(t, 1, -.05), 0, 0), 'fore_l': (-6 + 9 * C(t, 1, -.14), 0, 0), 'fore_r': (-6 - 9 * C(t, 1, -.14), 0, 0), 'blade_l': (10 * C(t, 1, -.22), 0, 0), 'blade_r': (-10 * C(t, 1, -.22), 0, 0)} | ({'sac': (3 * jolt, -4 * s, -3 * C(t, 1, -.1)), 'clasp_l': (5 * c, 0, 0), 'clasp_r': (-5 * c, 0, 0)} if MUM else {}) | tail(t, 12, 1, .15), {'hips': (.040 * s, 0, -.055 - .022 * C(t, 2, -.10))} | breath(S(t, 2)), {'l': step(t), 'r': step(t + .5)}
def attack(t):
    """It gathers itself back over its hocks, both scythes go up beside the dome, and the whole weight comes down through them."""
    k = lambda *r: key(t, *r); q = {'hips': k((0, O), (.34, (-13, 0, 4)), (.50, (17, 0, -3)), (.66, (14, 0, -2)), (1, O)), 'chest': k((0, O), (.35, (-20, 0, 6)), (.51, (20, 0, -5)), (.68, (15, 0, -3)), (1, O)), 'head': k((0, O), (.34, (16, 0, -4)), (.50, (-24, 0, 4)), (.70, (-14, 0, 0)), (1, O)), 'jaw': k((0, (4, 0, 0)), (.28, (12, 0, 0)), (.44, (38, 0, 0)), (.60, (8, 0, 0)), (.72, (22, 0, 0)), (1, (4, 0, 0)))}
    for s, x, d in ((1, 'l', 0.), (-1, 'r', .045)): q |= {f'arm_{x}': k((0, O), (.33 + d, (-88, -s * 24, -s * 10)), (.48 + d, (-64, s * 8, s * 14)), (.68, (-56, s * 6, s * 10)), (1, O)), f'fore_{x}': k((0, O), (.34 + d, (-46, 0, 0)), (.49 + d, (-4, 0, 0)), (.70, (-8, 0, 0)), (1, O)), f'blade_{x}': k((0, O), (.36 + d, (-34, 0, 0)), (.50 + d, (22, 0, 0)), (.72, (12, 0, 0)), (1, O))} | ({f'clasp_{x}': k((0, O), (.4, (-24, 0, s * 26)), (.6, (18, 0, 0)), (1, O))} if MUM else {})
    q |= {f'tail{i + 1}': k((0, O), (.34 + .02 * i, (12, 0, 5)), (.54 + .03 * i, (-11, 0, -6)), (1, O)) for i in range(4)}; go = .22 * slow; return q | ({'sac': k((0, O), (.35, (-5, 0, 0)), (.56, (8, 0, 0)), (.7, (-3, 0, 0)), (1, O))} if MUM else {}), {'hips': k((0, (0, 0, -.03)), (.34, (0, .13, -.09)), (.50, (0, -go, -.13)), (.68, (0, -go * .85, -.10)), (1, (0, 0, -.03)))} | breath(k((0, 0), (.34, 1.6), (.52, -1), (1, 0))), {'l': ((0, k((0, 0), (.34, 0), (.48, -.24 * slow), (.78, -.24 * slow), (.93, 0), (1, 0)), k((0, 0), (.34, 0), (.41, .09), (.48, 0), (.78, 0), (.86, .07), (.93, 0), (1, 0))), O), 'r': FLAT['r']}
def hit(t): k = lambda *r: key(t, *r); return {'hips': k((0, O), (.22, (-7, 3, 7)), (1, O)), 'chest': k((0, O), (.24, (-13, 5, 13)), (.6, (4, 0, -2)), (1, O)), 'head': k((0, O), (.18, (15, 0, -10)), (.42, (-18, 11, 20)), (.72, (4, 0, -3)), (1, O)), 'jaw': k((0, (4, 0, 0)), (.24, (34, 0, 0)), (.6, (8, 0, 0)), (1, (4, 0, 0)))} | {f'{b}_{x}': k((0, O), (.27 + d, (-a, -s * 12, 0)), (1, O)) for b, a in (('arm', 34), ('fore', 26), ('blade', 24)) for s, x, d in ((1, 'l', 0), (-1, 'r', .05))} | {f'tail{i + 1}': k((0, O), (.26 + .06 * i, (4, 0, -16)), (1, O)) for i in range(4)}, {'hips': k((0, (0, 0, -.03)), (.24, (0, .09, -.07)), (1, (0, 0, -.03)))} | breath(k((0, 0), (.2, -1.6), (.6, .8), (1, 0))), FLAT
def death(t):
    """The hocks give first; it drops on its belly, the dome strikes the ground, and it rolls on its side with the legs drawing up."""
    k = lambda *r: key(t, *r); r1 = 40 if MUM else 84; q = {'hips': k((0, O), (.12, (-9, 0, 5)), (.36, (7, 5, 3)), (.46, (3, 9, 3)), (.76, (0, r1, 8)), (.84, (0, r1 - 6, 8)), (1, (0, r1 - 3, 8))), 'chest': k((0, O), (.13, (-15, 0, 9)), (.38, (11, 0, 0)), (.78, (6, 5, -5)), (1, (8, 6, -6))), 'head': k((0, O), (.14, (-19, 0, 13)), (.34, (4, 0, 0)), (.44, (-14, 0, 0)), (.80, (-6, 7, 9)), (.88, (-2, 5, 9)), (1, (-1, 8, 10))), 'jaw': k((0, (4, 0, 0)), (.15, (40, 0, 0)), (.44, (4, 0, 0)), (.84, (22, 0, 0)), (1, (17, 0, 0)))}
    for s, x in ((1, 'l'), (-1, 'r')): q |= {f'arm_{x}': k((0, O), (.16, (-44, -s * 16, 0)), (.42, (-14, -s * 8, 0)), (.82, (-58, 34 + s * 14, s * 8)), (1, (-62, 34 + s * 14, s * 10))), f'fore_{x}': k((0, O), (.18, (-30, 0, 0)), (.45, (-20, 0, 0)), (.86, (-44, 0, 0)), (1, (-52, 0, 0))), f'blade_{x}': k((0, O), (.45, (-20, 0, 0)), (.88, (-34, 0, 0)), (1, (-42, 0, 0))), f'thigh_{x}': k((0, O), (.12, (-4, 0, 0)), (.38, (-50, -s * 9, 0)), (.80, (-52 - 12 * s, 14 + 8 * s, 0)), (.90, (-64 - 12 * s, 14 + 8 * s, 0)), (1, (-60 - 12 * s, 14 + 8 * s, 0))), f'shin_{x}': k((0, O), (.38, (66, 0, 0)), (.80, (54, 0, 0)), (.90, (74, 0, 0)), (1, (68, 0, 0))), f'foot_{x}': k((0, O), (.38, (-20, 0, 0)), (.84, (22, 0, 0)), (1, (30, 0, 0)))} | ({f'clasp_{x}': k((0, O), (.5, (-20, 0, s * 20)), (1, (-34, 0, s * 34)))} if MUM else {})
    return q | {f'tail{i + 1}': k((0, O), (.18, (6, 0, 9)), (.44 + .03 * i, (-6 + 5 * i, 0, 9)), (.84 + .03 * i, (-3, 0, 13)), (1, (-3, 0, 12))) for i in range(4)}, {'hips': k((0, O), (.40, (0, -.05, 0)), (1, (-.08, -.04, 0)))} | breath(k((0, 0), (.15, 1.5), (.5, -1.), (1, -1.6))), None
def lowest():
    d = bpy.context.evaluated_depsgraph_get(); r = 9.
    for o in made.values(): me = o.evaluated_get(d).data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); r = min(r, float(v[2::3].min()))
    return r
FREE = {'hips': 16, 'chest': 14, 'head': 22, 'tail1': 22, 'tail2': 24, 'tail3': 26, 'tail4': 28} | {f'{b}_{x}': a for b, a in (('arm', 60), ('fore', 45), ('blade', 30), ('thigh', 46), ('shin', 34), ('foot', 26)) for x in 'lr'} | ({'clasp_l': 40, 'clasp_r': 40, 'sac': 9} if MUM else {})
if any(k in ARG for k in ('move', 'bake', 'end')): death = comes_to(death, settle(M, B, death(1.), FREE), .46, .80)
CLIPS = {'idle': (150 if MUM else 126, idle), 'walk': (40 if MUM else 33, walk), 'attack': (38 if MUM else 31, attack), 'hit': (20, hit), 'death': (58 if MUM else 48, death)}
far = 5.4 if not MUM else 6.0
def views():
    for n, d in (('front', 0), ('three', -38), ('left', 90), ('back', 150)): shoot(f'{NAME}-{n}', (0, .10, .82), d, far * .78, 1.25, (640, 600), samples=14)
    M.show({'jaw': (24, 0, 0)}, {}, FLAT); shoot(f'{NAME}-face', (0, -.80, 1.08), -30, 1.25, 1.12, (640, 600), samples=20); shoot(f'{NAME}-flank', (.2, -.05, .95), 78, 1.4, 1.2, (640, 600), samples=16); M.clear()
if 'look' in ARG: daylight(); views()
if 'move' in ARG:
    daylight(); CLIPS['death'] = (CLIPS['death'][0], M.grounded(death, lowest, 0., 20))
    for name, shots in {'idle': (.35,), 'walk': (0, .3, .6), 'attack': (.35, .51), 'hit': (.3,), 'death': (.42, .72, 1)}.items():
        for t in shots: M.show(*CLIPS[name][1](t)); print(name, t, 'lowest %.3f' % lowest(), flush=True); shoot(f'{NAME}-m-{name}{round(t * 100)}', (0, .15, .6), -58, 4.9, 1.5, (420, 340), 50, 6)
if 'end' in ARG:
    daylight(); f = M.grounded(death, lowest, 0., 20); [(M.show(*f(t)), shoot(f'{NAME}-m-end{i}', (0, .15, .3), d, 4.6, 1.6, (520, 360), 50, 8)) for i, (t, d) in enumerate(((.60, -58), (.8, -58), (1, -58), (1, 30), (1, 122)))]
if 'probe' in ARG:
    for name in CLIPS: print(name, 'lowest', [(round(t, 2), (M.show(*CLIPS[name][1](t)), round(lowest(), 3))[1]) for t in np.linspace(0, 1, 15)])
    sys.exit()
if 'bake' in ARG:
    CLIPS['death'] = (CLIPS['death'][0], M.grounded(death, lowest)); [CLIPS.__setitem__(k_, (CLIPS[k_][0], M.grounded(CLIPS[k_][1], lowest, 2))) for k_ in ('idle', 'walk', 'attack', 'hit')]
    bake(list(made.values()), 2048, 6)
    for name, (n, pose) in CLIPS.items(): M.clip(name, n, pose)
    save(arm, list(made.values()), NAME); daylight(); views()
    for name, t in (('idle', .35), ('walk', .3), ('attack', .36), ('attack', .51), ('death', 1)): M.show(*CLIPS[name][1](t)); shoot(f'{NAME}-m-{name}{round(t * 100)}', (0, .1, .6), -58, 4.6, 1.5, (460, 380), 50, 10)
