"""An egg of the great claws: a leathery shell set with horn scales, stuck to the ground by dried strands, split along one side over a wet skin that something pushes against from inside. Our own design. claw_egg.py x look|move|probe|bake"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flesh import *
ARG = sys.argv[sys.argv.index('--') + 1:]; NAME = 'claw_egg'; rng = np.random.default_rng(17); B = Body(NAME); KICK = V(.055, -.135, .245)
JOINTS = {'hips': (None, V(0, 0, .03)), 'mid': ('hips', V(0, .01, .13)), 'top': ('mid', V(0, .0, .30)), 'kick': ('mid', KICK), 'claw': ('mid', KICK + V(0, .06, -.01)), 'ooze1': ('hips', V(.05, -.06, .012)), 'ooze2': ('hips', V(-.06, -.04, .012)), 'ooze3': ('hips', V(.02, .05, .012))}
F = Flesh(.05, wet=.12, raw=0., shell=0., fold=.35); C_, O_ = F.chain, F.blob; rad = lambda z: .180 * np.sqrt(np.clip(1 - ((z - .205) / np.where(z < .205, .235, .262)) ** 2, 0, 1)) ** .92; lean = lambda z: V(.012 * math.sin(z * 9), .010 - .03 * z, 0)
# the body: rings of volume laid one on another, leaning a little
for z, b in ((.075, 'hips'), (.135, 'mid'), (.205, 'mid'), (.275, 'mid'), (.335, 'top'), (.385, 'top')): r = float(rad(z)); O_(lean(z) + V(0, 0, z), (r, r * .97, .085 if z < .36 else .072), b, k=.06)
O_((0, .0, .20), (.165, .160, .185), 'mid', k=.05, share=.5)
# the split, down one side and forking, its lips turned out, wet skin in it
path = [(.020, -.13, .405), (.045, -.166, .345), (.030, -.186, .285), (.062, -.180, .225), (.050, -.176, .165), (.075, -.150, .110)]; W4 = [(0, 'top'), (.25, 'top'), (.5, 'mid'), (1, 'mid')]
C_(path, [.010, .024, .034, .038, .027, .008], W4, k=.018, cut=True, raw=1.6, wet=1.5, fold=.3, melt=.010); C_([(.034, -.186, .285), (-.012, -.180, .262), (-.050, -.172, .268), (-.082, -.155, .250)], [.024, .018, .012, .004], 'mid', k=.014, cut=True, raw=1.6, wet=1.5, fold=.3, melt=.008)
for off, r in ((.040, .0135), (-.038, .0125)): C_([V(*p) + V(off * w, .004 + .010 * abs(off) / .04, 0) for p, w in zip(path, (.35, .72, .98, 1.1, .85, .3))], [r * .5, r, r * 1.1, r * 1.1, r, r * .5], W4, k=.022, fold=1.2, wet=.45, raw=.25)
O_(KICK + V(-.008, .020, 0), (.036, .036, .060), 'kick', k=.022, raw=1.7, wet=1.7, fold=.2, melt=.014); O_(KICK + V(-.035, .022, .035), (.026, .030, .034), 'kick', k=.02, raw=1.7, wet=1.6, melt=.014)
# folds of the leather, blisters, and strands that hold it down
for i in range(7): a = rng.uniform(0, 6.28); z = np.linspace(.10, .36, 7)[i]; T = np.linspace(a, a + rng.uniform(1.2, 2.4), 6); C_([lean(z) + V(rad(z) * .985 * math.sin(t), rad(z) * .96 * math.cos(t), z + .018 * math.sin(3 * t)) for t in T], [.003, .009, .012, .011, .008, .003], 'mid' if z < .3 else 'top', k=.022, fold=1.1)
for i in range(26):
    a = rng.uniform(.6, 5.7) if i % 3 else rng.uniform(0, 6.28); z = rng.uniform(.07, .40); u = V(math.sin(a + math.pi), math.cos(a + math.pi), 0)
    if u[1] < -.72 and .10 < z < .39: continue
    e = rng.uniform(.010, .022); O_(lean(z) + u * float(rad(z)) * .97 + V(0, 0, z), (e, e, e * 1.1), 'mid' if z < .3 else 'top', k=.020, raw=.5 if i % 4 == 0 else 0., wet=.9 if i % 4 == 0 else .2, fold=.2)
for i in range(13):
    a = i * 2 * math.pi / 13 + rng.uniform(-.18, .18); u = V(math.sin(a), math.cos(a), 0); s = np.cross(u, (0, 0, 1)); w = rng.uniform(-.05, .05); L = rng.uniform(.215, .262); z = rng.uniform(.10, .18)
    C_([u * float(rad(z)) * .97 + V(0, 0, z), u * (.17 + .01) + s * w * .3 + V(0, 0, .055), u * .200 + s * w * .7 + V(0, 0, .016), u * L + s * w + V(0, 0, .003)], [.007, .014, .013, .004], 'hips', k=.030, fold=1., wet=.6, raw=.35)
    if i % 2: C_([u * .196 + s * w * .7 + V(0, 0, .016), u * .222 + s * (w + .035) + V(0, 0, .007), u * .238 + s * (w + .060) + V(0, 0, .002)], [.010, .008, .003], 'hips', k=.02, fold=1., wet=.6, raw=.35)
O_((0, 0, .020), (.185, .180, .026), 'hips', k=.05, fold=.8, wet=.5, raw=.3)
O_((0, 0, -.055), (.5, .5, .050), 'hips', k=.006, cut=True, share=0., wet=.3)                                                                                          # flat where it stands
def shape(v, n, L): x, y, z = v.T; return .0022 * np.sin(38 * x + 4 * np.sin(19 * z)) * np.sin(35 * y + 5 * np.sin(17 * x)) * np.sin(31 * z) * (1 - .5 * L['raw'])
F.onto(B, 'hide', 'body', .0052, 15000, shape, lambda c: np.where((c[:, 1] < -.10) & (c[:, 2] > .08), 1.5, 1.)); from mathutils.bvhtree import BVHTree; SKIN = BVHTree.FromPolygons(B.parts[0]['v'].tolist(), B.parts[0]['f'])
# ooze: three flat pools, kept inside until it dies
for b, r in (('ooze1', .082), ('ooze2', .070), ('ooze3', .062)):
    p = JOINTS[b][1]; G = Flesh(.03, raw=1.3, wet=2., fold=0., shell=0.); G.blob(p + V(0, 0, -.004), (r, r * .85, .0115), b, k=.02); [G.blob(p + V(r * .75 * math.cos(a), r * .65 * math.sin(a), -.005), (r * .42, r * .36, .0085), b, k=.02) for a in rng.uniform(0, 6.28, 4)]; G.blob(p + V(0, 0, -.045), (.4, .4, .040), b, k=.004, cut=True, share=0.); G.onto(B, 'hide', 'body', .0045, 420, dense=.6)
def H_(vf, bone, mat='hide', wet=.3): B.add(vf, mat, bone, 'body'); v = B.parts[-1]['v']; B.parts[-1]['attrs'] = {'shell': 1.4, 'wet': wet, 'along': np.linalg.norm(v - v[0], axis=1), 'raw': 0., 'fold': 0.}
def scale(p, n, up, w, h, t, bone):
    """A horn scale: a domed leaf, fixed at its lower end, its tip lifted off the shell."""
    n = n / np.linalg.norm(n); x = np.cross(up, n); x /= np.linalg.norm(x); y = np.cross(n, x); T, U = np.meshgrid(np.linspace(0, 1, 7), np.linspace(-1, 1, 7), indexing='ij'); g = w * np.sqrt(np.clip(1 - (1.12 * T - .28) ** 2 * 1.0, 0, 1)) * (1 - .35 * T ** 3) * (1 - T ** 7); P = p + (U * g)[..., None] * x + (h * (T - .25))[..., None] * y + (t * (1 - U ** 2) * (1 - .4 * T) - .004 + .010 * T ** 2)[..., None] * n
    v, f = grid(P); k = len(v); lower = v - n * .0045; rimv = [i for i in range(7)] + [7 * j + 6 for j in range(1, 7)] + [42 + i for i in range(5, -1, -1)] + [7 * j for j in range(5, 0, -1)]; q = [(rimv[i], rimv[(i + 1) % len(rimv)], rimv[(i + 1) % len(rimv)] + k, rimv[i] + k) for i in range(len(rimv))]; H_(outward((np.vstack([v, lower]), f + [tuple(i + k for i in g)[::-1] for g in f] + q)), bone, wet=rng.uniform(.1, .5))
def onto(a, z):
    c = lean(z) + V(0, 0, z); d = V(math.sin(a), -math.cos(a), 0); hit_ = SKIN.ray_cast(Vector(c + d * .4), Vector(-d), .4); return (np.array(hit_[0]), np.array(hit_[1])) if hit_[0] is not None else None
for row, (z, count, w, h) in enumerate(((.085, 13, .036, .070), (.135, 13, .034, .066), (.185, 12, .031, .060), (.235, 11, .027, .052), (.285, 10, .022, .044), (.330, 8, .018, .036))):
    for i in range(count):
        a = (i + .5 * (row % 2)) * 2 * math.pi / count + rng.uniform(-.06, .06); g = (a + math.pi) % (2 * math.pi) - math.pi
        if (-.62 < g < .72 and z > .1) or rng.random() < .04 + .07 * row: continue                                                                            # bare round the split
        r = onto(a, z + rng.uniform(-.008, .008))
        if r: s = rng.uniform(.86, 1.14); scale(r[0], r[1] + V(0, 0, .10), V(rng.uniform(-.15, .15), 0, 1), w * s, h * s, .007, 'hips' if z < .1 else 'mid' if z < .30 else 'top')
for i in range(5): a = i * 1.257 + .3; H_(horn([lean(.42) + V(.030 * math.sin(a), .030 * math.cos(a), .435), lean(.44) + V(.044 * math.sin(a), .044 * math.cos(a), .458), lean(.45) + V(.040 * math.sin(a), .040 * math.cos(a), .482)], [.0095, .0065, .0007], 8, 7), 'top')        # a crown of small thorns
c = KICK; H_(horn([c + V(-.004, .050, -.030), c + V(-.002, .012, -.010), c + V(.002, -.022, .008), c + V(.006, -.032, -.022)], [.012, .012, .009, .0006], 10, 14, .7, .3), 'claw', wet=1.2)                             # what is inside has claws
bpy.ops.wm.read_factory_settings(use_empty=True); mats = {'hide': hide('hide', '8d7f60', '4e4634', 'a4604a', '6d3038', '3a3022', '7c6a48', pebble=210., dust='a8946c', dusty=.5)}
arm = rig(NAME, JOINTS); made = build(B, mats, arm); P = np.vstack([q['v'] for q in B.parts]); print(NAME, 'triangles', B.triangles(), 'from', P.min(0).round(3), 'to', P.max(0).round(3))
if 'count' in ARG: sys.exit()

M = Mover(arm, JOINTS); M.moving = ('hips', 'mid', 'top', 'kick', 'claw', 'ooze1', 'ooze2', 'ooze3'); O = (0, 0, 0); S = lambda t, k=1, o=0.: math.sin(2 * math.pi * (k * t + o)); bump = lambda t, a, w: math.exp(-(((t - a + .5) % 1 - .5) / w) ** 2)
def idle(t):
    """It breathes; twice something shifts inside, and once it kicks."""
    b = S(t, 3); s = bump(t, .30, .05); g = bump(t, .70, .016) + .7 * bump(t, .76, .016); r = bump(t, .725, .045)
    return {'mid': (1.2 * S(t, 1) + 3 * s, .8 * S(t, 1, .25) - 2.5 * r, 5 * s * S(t, 6)), 'top': (-1.5 * S(t, 1, -.1) - 3 * s + 5 * g, 1.2 * S(t, 1, .2) + 4 * r, 0), 'claw': (26 * g, 0, 0), 'kick': (0, 0, 14 * s)}, {'mid': (0, 0, .0022 * b), 'top': (0, 0, .0045 * b + .004 * s), 'kick': (-.014 * s, -.004 * b - .010 * s - .020 * g, .012 * s), 'claw': (0, .010 - .026 * g, 0)}, None
def hit(t): k = lambda *r: key(t, *r); return {'mid': k((0, O), (.18, (-9, 5, 0)), (.45, (6, -3, 0)), (.72, (-2, 1, 0)), (1, O)), 'top': k((0, O), (.22, (-12, 7, 0)), (.50, (8, -4, 0)), (.78, (-3, 0, 0)), (1, O)), 'claw': k((0, O), (.3, (30, 0, 0)), (.6, (-10, 0, 0)), (1, O))}, {'top': k((0, O), (.16, (0, .008, -.024)), (.42, (0, 0, .010)), (1, O)), 'kick': k((0, O), (.16, (0, .018, 0)), (.36, (0, -.022, 0)), (.7, O), (1, O)), 'claw': k((0, (0, .010, 0)), (.32, (0, -.016, 0)), (1, (0, .010, 0)))}, None
def death(t):
    """What is in it strikes once at the split, the shell gives, folds in over the wound, and what it held runs out."""
    k = lambda *r: key(t, *r); return {'mid': k((0, O), (.12, (-7, 0, 0)), (.24, (5, 3, 0)), (.60, (19, 12, 0)), (1, (22, 14, 0))), 'top': k((0, O), (.12, (-9, 0, 0)), (.26, (7, 5, 0)), (.60, (40, 20, 0)), (.70, (37, 19, 0)), (1, (46, 23, 0))), 'claw': k((0, O), (.14, (36, 0, 0)), (.22, (-16, 0, 0)), (.30, (30, 0, 0)), (.55, (52, 0, 0)), (1, (62, 0, 0))), 'kick': k((0, O), (.5, (14, 0, 0)), (1, (20, 0, 0)))}, {'mid': k((0, O), (.12, (0, 0, .008)), (.60, (0, -.006, -.045)), (1, (0, -.008, -.062))), 'top': k((0, O), (.12, (0, 0, .012)), (.28, (0, 0, -.02)), (.60, (0, -.030, -.082)), (.70, (0, -.028, -.074)), (1, (0, -.034, -.096))), 'kick': k((0, O), (.14, (0, -.030, 0)), (.24, (0, .004, 0)), (.32, (0, -.030, 0)), (.60, (0, -.024, -.040)), (1, (0, -.026, -.058))), 'claw': k((0, (0, .010, 0)), (.14, (0, -.030, 0)), (.24, (0, 0, 0)), (.32, (0, -.030, 0)), (.60, (.01, -.034, -.05)), (1, (.012, -.036, -.066))), 'ooze1': k((0, O), (.26, O), (.62, (.045, -.135, 0)), (1, (.055, -.175, 0))), 'ooze2': k((0, O), (.34, O), (.70, (-.055, -.125, 0)), (1, (-.075, -.155, 0))), 'ooze3': k((0, O), (.42, O), (.80, (.150, -.150, 0)), (1, (.175, -.165, 0)))}, None
def lowest():
    d = bpy.context.evaluated_depsgraph_get(); r = 9.
    for o in made.values(): me = o.evaluated_get(d).data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); r = min(r, float(v[2::3].min()))
    return r
CLIPS = {'idle': (180, idle), 'hit': (18, hit), 'death': (54, death)}
def views():
    for n, d in (('front', 0), ('three', -38), ('left', 90), ('back', 150)): shoot(f'{NAME}-{n}', (0, 0, .22), d, 1.25, .55, (640, 600), samples=16)
    shoot(f'{NAME}-face', (.02, -.1, .25), 14, .72, .40, (640, 600), samples=20); shoot(f'{NAME}-flank', (0, 0, .30), -70, .80, .62, (640, 600), samples=16)
def moves(which, size, samples):
    for name, shots in which.items():
        for t in shots: M.show(*CLIPS[name][1](t)); print(name, t, 'lowest %.3f' % lowest(), flush=True); shoot(f'{NAME}-m-{name}{round(t * 100)}', (0, -.05, .18), -30, 1.35, .62, size, 50, samples)
    M.clear()
if 'look' in ARG: daylight(); views()
if 'move' in ARG: daylight(); moves({'idle': (.3, .7), 'hit': (.2,), 'death': (.14, .4, 1)}, (420, 340), 8)
if 'bake' in ARG:
    bake(list(made.values()), 2048, 6)
    for name, (n, pose) in CLIPS.items(): M.clip(name, n, pose)
    save(arm, list(made.values()), NAME); daylight(); views(); moves({'idle': (.7,), 'death': (.4, 1)}, (460, 380), 10)
