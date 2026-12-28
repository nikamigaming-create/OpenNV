"""The scurry robot: a copper-shelled mite as long as a table, one dark red eye, two short barrels for a mouth, six legs with a pod for a thigh
and a steel claw below it. Faces -Y, its left is +X."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from metal import *
mix = lambda a, b, t: a + (b - a) * t
EXTRA = {'rose': dict(kind='metal', tone='a3705d', alt='5b392d', bright='ecc0ac', rough=.30, rust=.45, rot='2a1710'), 'pale': dict(kind='metal', tone='b0966c', alt='695638', bright='efe0b4', rough=.32, rust=.42, rot='2b2211'), 'moss': dict(kind='metal', tone='7a806b', alt='4a5042', bright='c4c8b4', rough=.40, rust=.50, rot='2b2417'),
    'eye': dict(tone='5a0508', glow=.55, dark='2a0306'), 'pupil': dict(tone='ff5a3c', glow=3.2, dark='7a1408')}
R = lambda y: np.interp(y, [-.47, -.45, -.41, -.33, -.22, -.08, .06, .20, .32, .42, .48, .505], [.120, .132, .150, .182, .218, .246, .258, .246, .206, .146, .084, .010])
ZC = lambda y: .425 + .035 * np.cos((np.asarray(y) - .05) * 2.6) - .050 * np.clip(-np.asarray(y) - .1, 0, 1) - .02 * np.clip(np.asarray(y) - .2, 0, 1)
def skin(y, d, out=0.):
    """d degrees: 0 on top, 90 its left, 180 below, where it is flatter."""
    d = np.radians(d); r = R(y) + out; c = np.cos(d); y = np.broadcast_to(y, np.shape(r)) * np.ones_like(d); return np.stack([r * 1.03 * np.sin(d), np.where(y > 0, y * .87, y), ZC(y) + r * np.where(c > 0, c * .98, c * .76)], -1)
# where each leg is hung, which way it points (degrees out from the side, + to the back), and its place in the gait
HANG = {'fl': (.215, -.270, .385, -34), 'ml': (.245, .015, .390, 3), 'bl': (.200, .290, .385, 38), 'fr': (-.215, -.270, .385, -31), 'mr': (-.245, .020, .390, -2), 'br': (-.200, .285, .385, 35)}
D = .050      # how far it is let down between its legs
KNEE, FOOT = np.array((.282, 0, .208)), np.array((.440, 0, D - .385))
def seat(k):
    x, y, z, a = HANG[k]; s = 1 if x > 0 else -1; return move(x, y, z) @ (np.eye(4) if s > 0 else np.diag([-1., 1, 1, 1])) @ turn('Z', a)
def joints():
    j = {'hips': (None, (0, 0, .42)), 'eye': ('hips', (0, -.44, .375)), 'gun_l': ('hips', (.040, -.43, .222)), 'gun_r': ('hips', (-.040, -.43, .222))}
    for k in HANG: M = seat(k); j['thigh_' + k] = ('hips', put(M, np.zeros(3))); j['shin_' + k] = ('thigh_' + k, put(M, KNEE))
    return {b: (p, tuple(np.array(q, float) - (0, 0, D))) for b, (p, q) in j.items()}
LEGS = {k: ('thigh_' + k, 'shin_' + k, tuple(put(seat(k), FOOT) - (0, 0, D))) for k in HANG}

def body(m):
    H = 'hips'; C = (0, 0, .42)
    # what the shells hide, and what shows between them
    m.sheet(lambda t, s: skin(mix(.47, -.45, t), s * 360, -.024), 'iron', H, 30, 36, None, 0, True, C)
    def shell(y0, y1, lift, mat, seed, draw, rows, a=180., thick=.009, turn_=0.):
        """One of the overlapping hoops; its rear edge stands off and covers the next."""
        w = abs(y1 - y0); f = lambda t, s: skin(mix(y0, y1, t) + .020 * np.cos(np.radians((s - .5) * 720)) * 0, (s - .5) * 2 * a + turn_, lift * (1 - t) + .004 + .017 * np.sin(np.pi * np.clip(t, 0, 1)) ** .7); m.sheet(f, mat, H, rows, 64, m.chart(w * 1.12, 1.55 * a / 180, draw, seed), thick, a > 179, C); return f
    def slashes(c, k, n, deep=.0045):       # the cuts across the hoops, all slanting back, none quite like the last
        r = np.random.default_rng(c.seed); w, h = c.wide, c.high
        for i in range(n):
            x = w * (.12 + .76 * (i + .5) / n) + r.uniform(-.02, .02); e = r.uniform(.020, .045) * k
            if r.random() < .82: seam(c, [(x, h * .20), (x + e, h * r.uniform(.66, .86))], .0042, deep); c.height += .0016 * np.exp(-((away(c, [(x + .010, h * .2), (x + e + .010, h * .8)])[0]) / .005) ** 2)
    def cap(c): w, h = c.wide, c.high; rim(c, .008, .0024, left=False, right=False, bottom=False); seam(c, [(0, h * .55), (w, h * .55)], .002, .003); rivets(c, (.03, h * .10), (w * .42, h * .10), .045, r=.0052, high=.0028); rivets(c, (w * .50, h * .10), (w - .03, h * .10), .045, r=.0052, high=.0028); dent(c, w * .62, h * .38, .050, .016); dent(c, w * .35, h * .30, .024, .006); weld(c, [(w * .70, h * .10), (w * .68, h * .30), (w * .72, h * .52)]); panel(c, [(w * .42, h * .20), (w * .57, h * .20), (w * .55, h * .46), (w * .44, h * .46)], .0030); screws(c, [(w * .435, h * .24), (w * .555, h * .24), (w * .545, h * .42)])
    shell(.200, .503, .020, 'rose', 1, cap, 26)
    def hoop1(c): w, h = c.wide, c.high; rim(c, .007, .0022, left=False, right=False); slashes(c, 1, 9); dent(c, w * .44, h * .5, .030, .009); hole(c, w * .60, h * .40, .006); hole(c, w * .615, h * .52, .0048)
    def hoop2(c): w, h = c.wide, c.high; rim(c, .007, .0022, left=False, right=False); slashes(c, -1, 8); rivets(c, (w * .3, h * .90), (w * .7, h * .90), .04, r=.0044); panel(c, [(w * .53, h * .22), (w * .60, h * .22), (w * .60, h * .74), (w * .53, h * .74)], -.0040); slots(c, w * .565, h * .48, .060, .007, 4, .006)
    def hoop3(c): w, h = c.wide, c.high; rim(c, .007, .0022, left=False, right=False); slashes(c, 1, 7); dent(c, w * .58, h * .6, .026, .008); stencil(c, '05', w * .40, h * .26, .045)
    shell(.070, .235, .028, 'rose', 2, hoop1, 16); shell(-.065, .100, .028, 'pale', 3, hoop2, 16)
    shell(-.190, -.040, .027, 'rose', 4, hoop3, 15)
    def dome(c): w, h = c.wide, c.high; rim(c, .008, .0024, left=False, right=False); seam(c, [(0, h * .42), (w, h * .42)], .002, .003); [seam(c, [(w * k, h * .42), (w * k, h)], .002, .003) for k in (.22, .36, .64, .78)]; rivets(c, (.03, h * .52), (w - .03, h * .52), .055, r=.0048); dent(c, w * .40, h * .25, .036, .011); dent(c, w * .67, h * .7, .018, .006); weld(c, [(w * .55, h * .02), (w * .57, h * .20), (w * .54, h * .40)])
    shell(-.165, -.452, .026, 'pale', 5, dome, 24)
    # a plate riveted over a hole in its left flank, of other metal
    def patch(c): w, h = c.wide, c.high; weld(c, [(.005, .005), (w - .005, .008), (w - .008, h - .005), (.008, h - .008)], .0045, .0032, True); [rivet(c, x, y, .0068, .0034) for x, y in ((.022, .022), (w - .024, .024), (w - .022, h - .024), (.026, h - .022), (w * .5, .022))]; dent(c, w * .45, h * .6, .026, .006)
    m.sheet(lambda t, s: skin(mix(.205, .075, t), mix(46, 82, s) + 5 * t, .046 - .022 * t), 'moss', H, 14, 16, m.chart(.14, .16, patch, 6), .005, centre=C)
    # the belly: a tray of works between the legs
    m.sheet(lambda t, s: np.stack([(s - .5) * mix(.25, .22, t), mix(.24, -.30, t), .262 - .055 * np.sin(np.pi * np.clip(t, 0, 1)) ** .5 * np.cos((s - .5) * np.pi) ** .6], -1), 'iron', H, 20, 16, None, .010, centre=(0, 0, .5)); [m.part(round_box(x, y, .05, .010), q, H, move(a, b, .205)) for x, y, a, b, q in ((.10, .13, .02, .10, 'iron'), (.07, .09, -.045, -.06, 'bolt'), (.05, .12, .055, -.10, 'moss'))]
    for x, q in ((-.075, 'copper'), (.085, 'rubber'), (.10, 'rubber')): m.part(pipe([(x, -.28, .245), (x * 1.15, -.12, .205), (x * .9, .06, .198), (x * 1.1, .22, .245)], .010, 9, None, 0 if q == 'copper' else 24, .22), q, H)
    # an exhaust on one side of the back, a lifting eye, a cut stub of cable
    m.lathe((-.080, .330, .575), (-.105, .400, .680), [(0, -.02), (.034, -.02), (.034, .008), (.024, .014), (.024, .060), (.031, .066), (.031, .088), (.022, .088), (.019, .070), (0, .068)], 'iron', H, 22, .003); m.lathe((-.028, .372, .570), (-.045, .440, .650), [(0, -.02), (.026, -.02), (.026, .006), (.018, .012), (.018, .038), (.023, .042), (.023, .056), (.016, .056), (.014, .044), (0, .042)], 'bolt', H, 18, .003); m.part(hoop(.030, .0075, 22, 8, 360), 'bolt', H, move(.015, -.110, .735) @ turn('X', 90)); m.part(round_box(.050, .030, .020, .005), 'iron', H, move(.015, -.110, .712))
    m.part(pipe([(.085, .200, .655), (.120, .260, .665), (.150, .330, .610), (.120, .400, .520), (.085, .410, .470)], .0100, 9, None, 30, .22), 'rubber', H); m.part(pipe([(.105, .200, .640), (.150, .250, .640), (.185, .300, .560), (.170, .360, .470)], .0068, 8), 'copper', H)

def face(m):
    E = 'eye'; a, b = np.array((0, -.425, .378)), np.array((0, -1., .345)); F = frame(a, b, (0, 0, 1)) @ np.diag([1.24, 1.24, 1.1, 1])
    m.part(turned([(0, -.03), (.132, -.03), (.139, .010), (.136, .036), (.122, .050), (.108, .052), (.100, .046), (.097, .020), (0, .018)], 44, .004), 'iron', 'hips', F); m.part(turned([(.099, .018), (.111, .050), (.107, .062), (.096, .062), (.090, .046), (.090, .018)], 44, .003), 'pale', 'hips', F)
    m.part(turned([(.088, .016), (.082, .046), (.066, .068), (.040, .083), (.018, .089), (0, .090)], 36, 0), 'eye', E, F @ np.diag([.86, 1.0, 1, 1])); m.part(turned([(0, .080), (.030, .0815), (.026, .0895), (.012, .0945), (0, .0955)], 22, 0), 'pupil', E, F @ np.diag([.62, 1.25, 1, 1]) @ move(-.012, .004, .0))
    for i, q in enumerate((18, 74, 131, 180, 236, 292, 340)): t = math.radians(q); m.bolt((.128 * math.cos(t), .128 * math.sin(t), .048), (0, 0, 1), 'hips', (.0075, .0060, .0075, .0085, .0075, .0060, .0075)[i], ('bolt', 'steel', 'bolt', 'brass', 'bolt', 'bolt', 'copper')[i], F, head='hex' if i in (3, 6) else 'dome')
    lid = lambda t, s: put(F, np.stack([(.112 + .004 * np.sin(np.pi * t)) * np.cos(np.radians(mix(25, 155, s))), (.112 + .004 * np.sin(np.pi * t)) * np.sin(np.radians(mix(25, 155, s))) + .002, mix(.036, .098, t)], -1).reshape(-1, 3)).reshape(*np.shape(t), 3); m.sheet(lid, 'rose', 'hips', 10, 26, m.chart(.065, .26, lambda c: (rim(c, .005, .0018), dent(c, c.wide * .3, c.high * .6, .014, .005)), 11), .006, centre=put(F, np.array((0, 0, .06))))
    # the mouth: two barrels in one block, one longer
    m.part(round_box(.150, .120, .052, .012), 'iron', 'hips', move(0, -.400, .222) @ turn('X', -6)); m.sheet(lambda t, s: np.stack([(s - .5) * mix(.17, .13, t), mix(-.33, -.475, t),   .258 + .012 * np.cos((s - .5) * np.pi) - .02 * t], -1), 'rose', 'hips', 10, 14, m.chart(.15, .16, lambda c: (rim(c, .005, .0018), slots(c, c.wide / 2, c.high * .55, .07, .006, 3)), 12), .007, centre=(0, -.4, .2))
    for g, x, L in (('gun_l', .040, .135), ('gun_r', -.040, .118)):
        p, q = np.array((x, -.445, .222)), np.array((x, -1., .210)); m.lathe(p, q, [(0, 0), (.027, 0), (.029, .010), (.029, .034), (.022, .040), (.0165, .046), (.0165, L - .030), (.0215, L - .026), (.0225, L - .004), (.0195, L), (.0125, L), (.0115, L - .03), (0, L - .03)], 'steel' if x > 0 else 'dull', g, 22, .0018); m.part(hoop(.0195, .0035, 18, 6), 'brass', g, frame(p + (q - p) * .11, q))
        for k in range(3): m.part(slab([(-.009, -.003), (.009, -.003), (.009, .003), (-.009, .003)], .050, .001), 'iron', g, frame(p, q, (0, 0, 1)) @ move(0, 0, .058 + k * .014))

def leg(m, k):
    x = HANG[k][0]; M = seat(k); T, S = 'thigh_' + k, 'shin_' + k; sd = 100 + 10 * list(HANG).index(k); odd = {'mr': 'moss', 'fl': 'pale'}.get(k, 'rose'); r = np.random.default_rng(sd)
    # socket in the flank and the ball that turns in it
    m.lathe((-.055, 0, -.004), (.2, 0, .010), [(0, 0), (.085, 0), (.088, .018), (.078, .032), (.064, .036), (.060, .026), (0, .024)], 'pale' if odd != 'pale' else 'rose', 'hips', 30, .004, M); [m.bolt((-.020 + .0, .073 * math.cos(q), -.002 + .073 * math.sin(q)), (1, 0, .05), 'hips', .0062, at=M) for q in np.radians([30, 105, 170, 250, 318])[: 5 if k != 'br' else 4]]
    m.part(turned([(0, -.054), (.020, -.050), (.038, -.038), (.050, -.020), (.054, 0), (.050, .020), (.038, .038), (.020, .050), (0, .054)], 26, 0), 'rose', T, M); ax = KNEE / np.linalg.norm(KNEE); L = np.linalg.norm(KNEE); F = M @ frame(np.zeros(3), KNEE, (0, 0, -1)); LF = np.linalg.inv(F)
    m.part(turned([(.030, .040), (.040, .050), (.040, .064), (.030, .070), (.030, .084), (.043, .090), (.043, .102), (.030, .106)], 22, .002), 'iron', T, F)
    # the pod: a six-sided thigh, fat in the middle, with plates let into its sides. Local Z runs outwards, +Y is its top
    def pod(t, s, out=0.):
        d = s * 2 * np.pi; w = np.interp(t, [0, .10, .30, .62, .86, 1], [.040, .066, .092, .101, .084, .056]) + out; h = np.interp(t, [0, .10, .30, .62, .86, 1], [.038, .064, .086, .094, .080, .054]) + out; six = np.cos(np.pi / 6) / np.cos((np.mod(d, np.pi / 3)) - np.pi / 6); q = .72 * six + .28; return np.stack([w * q * np.cos(d), h * q * np.sin(d), mix(.080, .325, t)], -1)
    def podded(c): w, h = c.wide, c.high; rim(c, .006, .002, left=False, right=False); c.height -= .003 * np.exp(-((c.y - h * .14) / .002) ** 2) + .003 * np.exp(-((c.y - h * .88) / .002) ** 2); rivets(c, (0, h * .07), (w, h * .07), .030, r=.0036); dent(c, w * r.uniform(.1, .9), h * r.uniform(.3, .7), .026, .009); dent(c, w * r.uniform(.1, .9), h * .5, .014, .005); seam(c, [(w * .75, h * .14), (w * .75, h * .88)], .002, .003)
    m.sheet(pod, odd, T, 22, 42, m.chart(.25, .46, podded, sd), .008, True, (0, 0, .2), F)
    def let(a, b, z0, z1, seed, mat, gone=False):
        """A plate in one flank; where it is gone the works show."""
        f = lambda t, s: pod(mix(z0, z1, t), (mix(a, b, s) + (.010 * np.sin(np.pi * t))) / 360, .0045 + .004 * np.sin(np.pi * s) ** .5)
        def lettered(c): w, h = c.wide, c.high; rim(c, .0045, .0016); slots(c, w * .5, h * .34, w * .5, .0055, 4, .005); screws(c, [(w * .16, h * .08), (w * .84, h * .08), (w * .16, h * .92), (w * .84, h * .92)][: 3 + seed % 2]); seam(c, [(w * .1, h * .62), (w * .9, h * .62)], .0016, .0024)
        if not gone: m.sheet(f, mat, T, 14, 9, m.chart(.16, .072, lettered, seed), .006, centre=(0, 0, .2), at=F); return
        m.sheet(lambda t, s: pod(mix(z0, z1, t), mix(a, b, s) / 360, .0016), 'inside', T, 8, 8, None, .002, centre=(0, 0, .2), at=F); [m.part(pipe([put(np.eye(4), pod(np.array(z0 + .02), np.array(q / 360), .004)), pod(np.array(mix(z0, z1, .5)), np.array((q + 7) / 360), .010), pod(np.array(z1 - .02), np.array((q - 3) / 360), .004)], .0055, 7), w, T, F) for q, w in ((mix(a, b, .25), 'copper'), (mix(a, b, .5), 'rubber'), (mix(a, b, .72), 'brass'))]
    for i, (a, b) in enumerate(((66, 114), (6, 52), (128, 174))): let(a, b, .18, .86, sd + 1 + i, 'moss' if (i + sd // 10) % 4 else 'dull', (k, i) in (('ml', 1), ('br', 0)))
    # a ram under the pod
    m.piston((.012, -.078, .098), (-.006, -.084, .300), .0125, T, at=F, sleeve='brass' if x > 0 else 'iron'); m.part(pipe([(-.055, .030, .088), (-.100, .046, .150), (-.106, .040, .250), (-.056, .026, .326)], .0072, 8, None, 18 if k[0] == 'f' else 0, .22), 'rubber' if k[0] != 'm' else 'copper', T, F)
    # knee: an axle between two cheeks
    K = M @ move(*KNEE); m.part(put_(turned([(0, -.062), (.030, -.062), (.034, -.056), (.034, -.040), (.026, -.036), (.026, .036), (.034, .040), (.034, .056), (.030, .062), (0, .062)], 22, .002), turn('X', 90)), 'iron', T, K); [m.bolt((0, y, 0), (0, y, 0), T, .013, 'brass' if y > 0 else 'bolt', K, head='hex') for y in (-.062, .062)]
    # the shin: a channel of bright steel over the knee, and the claw that comes out of it
    path = curve([(-.022, 0, .034), (.040, 0, .036), (.098, 0, -.020), (.132, 0, -.120), (.140, 0, -.215)], 30)
    def channel(t, s):
        i = np.clip(t, 0, 1) * 29; p = np.stack([np.interp(i, range(30), path[:, j]) for j in range(3)], -1); g = np.gradient(path, axis=0); g /= np.linalg.norm(g, axis=1)[:, None]; g = np.stack([np.interp(i, range(30), g[:, j]) for j in range(3)], -1); n = np.stack([-g[..., 2], 0 * i, g[..., 0]], -1); w = np.interp(t, [0, .25, .6, 1], [.034, .040, .034, .022]); e = 2 * s - 1; side_ = np.sign(e) * np.minimum(np.abs(e) * 1.9, 1) * w; down = np.clip(np.abs(e) - .5, 0, 1) * 2 * np.interp(t, [0, .3, 1], [.026, .036, .024]); return p + n * (.014 - down + .005 * np.cos(e * np.pi / 2))[..., None] + np.stack([0 * w, side_, 0 * w], -1)
    def plated(c): w, h = c.wide, c.high; rim(c, .005, .0018); panel(c, [(w * .36, h * .10), (w * .64, h * .10), (w * .61, h * .52), (w * .39, h * .52)], .0030); screws(c, [(w * .5, h * .06), (w * .5, h * .58)]); dent(c, w * r.uniform(.3, .7), h * r.uniform(.6, .85), .016, .006); seam(c, [(w * .2, h * .66), (w * .8, h * .66)], .0018, .003)
    m.sheet(channel, 'steel' if k != 'br' else 'dull', S, 24, 18, m.chart(.32, .14, plated, sd + 6), .006, centre=(.02, 0, -.12), at=K)
    end = FOOT - KNEE; cut = .90 if k == 'mr' else 1.; claw = curve([(.050, 0, .008), (.106, 0, -.060), (.138, 0, -.190), (.146, 0, -.330), (.140, 0, -.450), end], 40)[:int(40 * cut)]
    m.part(swept(claw, lambda t: (lambda w, h: np.array([(-w, -h * .3), (-w * .62, h * .7), (0, h), (w * .62, h * .7), (w, -h * .3), (w * .4, -h), (-w * .4, -h)]))(np.interp(t * cut, [0, .3, .5, .8, 1], [.020, .024, .019, .012, .0022]), np.interp(t * cut, [0, .3, .5, .8, 1], [.020, .026, .021, .014, .0024])), (1, 0, .3)), 'steel', S, K, dense=1.1)
    m.lathe((.137, 0, -.196), (.143, 0, -.30), [(0, 0), (.031, 0), (.034, .007), (.034, .020), (.028, .027), (.0, .027)], 'iron', S, 20, .002, K); m.part(hoop(.030, .0045, 20, 6), 'brass' if x > 0 else 'copper', S, K @ move(.1385, 0, -.226)); m.piston((.030, .0, -.036), (.116, 0, -.205), .0095, S, at=K, sleeve='iron'); m.bolt((.150, .024, -.12), (.3, 1, 0), S, .006, at=K)
def put_(vfu, M): return put(M, vfu[0]), vfu[1], vfu[2]

def make():
    m = Machine('scurry_robot'); body(m); face(m); [leg(m, k) for k in HANG]
    for q in m.parts: q['v'] = q['v'] - (0, 0, D)
    return m
A, B = ('fl', 'mr', 'bl'), ('fr', 'ml', 'br')
def step(u, stride, lift):
    """A foot's way: on the ground from u 0 to .5, carried forward from .5 to 1. Forward is -Y."""
    u = u % 1
    if u < .5: return (0, stride * (2 * u - .5), 0)
    v = (u - .5) * 2; return (0, stride * (.5 - (v * v * (3 - 2 * v))), lift * math.sin(math.pi * v) ** .8)
def moves(mv, objs):
    still = {k: (0, 0, 0) for k in HANG}
    def idle(t): return {'hips': (.8 * wave(t), 1.0 * wave(t, 1, .2), 1.2 * wave(t, 1, .6)), 'eye': (3 * wave(t, 2), 0, key(t, (0, 0), (.15, 9), (.38, 9), (.46, -12), (.70, -12), (.80, 0), (1, 0)))}, {'hips': (0, 0, .006 * wave(t) - .004)}, {**still, 'fr': (0, 0, .035 * max(0, math.sin(math.pi * key(t, (0, 0), (.50, 0), (.56, 1), (.62, 2), (.68, 3), (.74, 4), (1, 4)))))}
    mv.clip('idle', 90, idle)
    def walk(t): return {'hips': (1.2 * wave(t, 2), 1.8 * wave(t), 2.0 * wave(t, 1, .25)), 'eye': (0, 0, -1.8 * wave(t, 1, .25))}, {'hips': (.008 * wave(t), 0, .010 * wave(t, 2, .1) - .010)}, {k: step(t + (0 if k in A else .5) + {'f': .03, 'm': 0, 'b': -.04}[k[0]], .40, .10) for k in HANG}
    mv.clip('walk', 17, walk)
    def turning(t): return {'hips': (0, 0, 0)}, {'hips': (0, 0, -.006)}, {k: (lambda q, f: (f[0] * (math.cos(q) - 1) - f[1] * math.sin(q), f[0] * math.sin(q) + f[1] * (math.cos(q) - 1), step(t + (0 if k in A else .5), 1, .08)[2]))(-.5 * step(t + (0 if k in A else .5), 1, .08)[1], LEGS[k][2]) for k in HANG}
    mv.clip('turn', 18, turning)
    def attack(t):
        k1, k2 = key(t, (0, 0), (.20, 0), (.23, 1), (.34, 0), (.52, 0), (.55, 1), (.68, 0), (1, 0)), key(t, (0, 0), (.36, 0), (.39, 1), (.50, 0), (.68, 0), (.71, 1), (.84, 0), (1, 0)); low = key(t, (0, 0), (.16, 1), (.84, 1), (1, 0)); kick = k1 + k2; return {'hips': (3.5 * low - 1.6 * kick, 0, .9 * (k1 - k2)), 'eye': (-3 * low, 0, 0)}, {'hips': (0, .012 * kick, -.030 * low), 'gun_l': (0, .034 * k1, 0), 'gun_r': (0, .034 * k2, 0)}, still
    mv.clip('attack', 36, attack)
    def hit(t): k = key(t, (0, 0), (.18, 1), (.45, -.25), (.7, .1), (1, 0)); return {'hips': (-7 * k, 5 * k, 6 * k), 'eye': (0, 0, 8 * k)}, {'hips': (.012 * k, .055 * k, -.030 * abs(k))}, {**still, 'fl': (.03 * k, -.02 * k, .07 * max(k, 0)), 'fr': (0, 0, .03 * max(k, 0))}
    mv.clip('hit', 14, hit)
    # its legs give way on one side, it drops on its belly, jumps once more, and lies with two legs torn off and the eye hanging out
    far = {'fl': (.16, -.12, .02), 'ml': (.20, .02, .02), 'bl': (.12, .16, .02), 'fr': (-.10, -.16, .02), 'mr': (-.20, .05, .02), 'br': (-.13, .14, .02)}
    def death(t):
        d = key(t, (0, 0), (.12, .10), (.34, 1), (.42, .90), (.50, 1), (1, 1)); j = key(t, (0, 0), (.50, 0), (.56, 1), (.64, 0), (1, 0)); s = key(t, (0, 0), (.10, 0), (.40, 1), (1, 1)); off = key(t, (0, 0), (.50, 0), (.60, .55), (.72, 1), (1, 1)); up = math.sin(math.pi * min(1, off)) if off < 1 else 0
        T = {'hips': (-5 * d + 4 * j, 11 * d - 5 * j, 9 * s), 'eye': (62 * key(t, (0, 0), (.52, 0), (.66, 1), (.74, .8), (.82, 1), (1, 1)), 0, 14 * off), 'gun_l': (24 * off, 0, 0), 'thigh_ml': (0, 70 * off, 35 * off), 'shin_ml': (0, -50 * off, 0), 'thigh_fr': (30 * off, 40 * off, -50 * off), 'shin_fr': (0, 25 * off, 0)}
        return T, {'hips': (.03 * s, .02 * s, -.150 * d + .05 * j), 'eye': (0, -.030 * off, -.045 * off), 'thigh_ml': (.26 * off, .06 * off, -.02 * off + .22 * up), 'thigh_fr': (-.24 * off, -.16 * off, -.04 * off + .28 * up)}, {k: tuple(q * s for q in far[k]) for k in HANG if k not in (('ml', 'fr') if off > 0 else ())}
    come = lambda t: key(t, (0, 0), (.50, 0), (.74, 1), (1, 1)) ** 2; mv.clip('death', 48, settle(mv, objs, death, {'thigh_ml': come, 'thigh_fr': come}))
if __name__ == '__main__':
    what = (sys.argv[sys.argv.index('--') + 1:] or ['clay'])[0]
    finish(make(), 'scurry_robot', joints(), LEGS, moves, EXTRA, (0, -45, -90), None, (0, 0, .33), 1.42, ('hips', 'gun_l', 'gun_r', 'eye', 'thigh_ml', 'thigh_fr'), .30, .20, what=what, muzzle=('hips', (0, -.62, .168)), eye=((0, -.05, .33), 34, 2.6, 1.05, 60))
