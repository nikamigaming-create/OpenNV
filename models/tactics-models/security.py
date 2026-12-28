"""The security robot: a round body of copper pods under a ribbed silver cap, carried two metres up on four jointed stilts; one dark red eye in front,
a gun drum on each side. Faces -Y, its left is +X."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from metal import *
mix = lambda a, b, t: a + (b - a) * t
EXTRA = {'rose': dict(kind='metal', tone='8a5a48', alt='4a2c22', bright='d9a48e', rough=.32, rust=.50, rot='28150e'), 'bark': dict(kind='metal', tone='5b3b2d', alt='35211a', bright='a87c64', rough=.42, rust=.60, rot='21120c'), 'moss': dict(kind='metal', tone='6d7360', alt='41463a', bright='b4b8a4', rough=.40, rust=.50, rot='2b2417'), 'silver': dict(kind='metal', tone='a9ab9c', alt='6c6f62', bright='e9eadc', rough=.30, rust=.38, rot='4a4230'),
    'eye': dict(tone='5a0508', glow=.55, dark='2a0306'), 'pupil': dict(tone='ff5a3c', glow=3.2, dark='7a1408'), 'amber': dict(kind='metal', tone='c79a2c', alt='7c5a16', bright='f6da80', rough=.30, rust=.25, rot='3a2a10')}
H = 'hips'
# hip, knee, ankle of each leg; the two in front step out, the two behind stand nearly straight
LEG = {'fl': ((.385, -.215, 1.650), (.392, -.500, 1.010), (.372, -.310, .150)), 'fr': ((-.385, -.215, 1.650), (-.390, -.478, 1.000), (-.366, -.290, .150)), 'bl': ((.385, .195, 1.650), (.390, .275, .960), (.366, .215, .150)), 'br': ((-.385, .195, 1.650), (-.394, .290, .965), (-.372, .225, .150))}
def joints():
    j = {'hips': (None, (0, 0, 1.95)), 'head': ('hips', (0, .02, 2.20)), 'eye': ('hips', (0, -.24, 2.150)), 'pod_l': ('hips', (.20, -.02, 2.06)), 'pod_r': ('hips', (-.20, -.02, 2.06))}
    for k, (a, b, c) in LEG.items(): j['thigh_' + k] = ('hips', a); j['shin_' + k] = ('thigh_' + k, b); j['foot_' + k] = ('shin_' + k, c)
    return j
LEGS = {k: ('thigh_' + k, 'shin_' + k, LEG[k][2]) for k in LEG}; LEVEL = {'foot_' + k: k for k in LEG}

def pod(m, at, r, long, bone, mat, seed, rings=(), draw=None, seg=44, front=1.):
    """A copper bulb, turned about local Z, its open end at the top. Drawn as one sheet."""
    prof = lambda t: (np.interp(t, np.linspace(0, 1, 9), np.array([.10, .55, .82, .96, 1, .97, .90, .78, .62]) * r), mix(-long * .55, long * .45, t))
    def f(t, s): a, z = prof(t); d = s * 2 * np.pi; return np.stack([a * np.cos(d), a * np.sin(d), z], -1)
    def base(c):
        w, h = c.wide, c.high; q = np.random.default_rng(seed); [seam(c, [(0, h * y), (w, h * y)], .0022, .0032) for y in rings]; rim(c, .007, .0024, left=False, right=False, top=False); [dent(c, w * q.uniform(.05, .95), h * q.uniform(.3, .8), r * q.uniform(.14, .3), r * q.uniform(.03, .08)) for _ in range(4)]; draw and draw(c)
    m.sheet(f, mat, bone, 22, seg, m.chart(long * 1.25, 2 * math.pi * r * .94, base, seed), .007, True, (0, 0, 0), at)

def body(m):
    # the dish it all stands on, with a silver rim and works hanging under it
    m.lathe((0, 0, 1.66), (0, 0, 3), [(0, 0), (.150, .000), (.235, .030), (.292, .062), (.306, .066), (.310, .078), (.306, .092), (.286, .098), (.270, .092), (0, .092)], 'silver', H, 56, .004); [m.bolt((.2985 * math.cos(q), .2985 * math.sin(q), 1.754), (0, 0, 1), H, .0075, ('bolt', 'bolt', 'amber')[i % 3 if i != 4 else 0], head='hex' if i % 4 == 0 else 'dome') for i, q in enumerate(np.radians([4, 27, 52, 74, 96, 121, 146, 171, 215, 238, 262, 288, 310, 334]))]
    m.lathe((.0, .02, 1.70), (.0, .02, 1.4), [(0, 0), (.115, 0), (.115, .050), (.100, .060), (.094, .085), (.070, .094), (.066, .128), (0, .130)], 'iron', H, 28, .004)
    for x, y, a, b, h, q in ((.13, .10, .09, .07, .06, 'iron'), (-.12, .08, .06, .11, .08, 'moss'), (-.09, -.13, .08, .06, .05, 'bark'), (.12, -.10, .05, .08, .07, 'iron')): m.part(round_box(a, b, h, .010), q, H, move(x, y, 1.655) @ turn('Z', x * 90))
    # torso: a copper bowl between the dish and the cap, closed by two unlike plates
    L = Loft([(1.735, .262, .262, 0, 2.1), (1.80, .272, .290, 0, 2.2), (1.88, .240, .275, 0, 2.2), (2.02, .200, .240, .005, 2.1), (2.14, .180, .210, .015, 2), (2.24, .165, .175, .02, 2)])
    def bowl(c): w, h = c.wide, c.high; [seam(c, [(w * x, 0), (w * x, h)], .0022, .0035) for x in (.12, .31, .5, .69, .88)]; seam(c, [(0, h * .62), (w, h * .62)], .002, .003); rivets(c, (0, h * .67), (w, h * .67), .045, r=.0055, high=.003); [dent(c, w * x, h * y, r_, d) for x, y, r_, d in ((.2, .82, .05, .016), (.43, .4, .035, .010), (.78, .8, .06, .018), (.93, .5, .03, .009))]; slots(c, w * .215, h * .42, .10, .010, 5, .008); panel(c, [(w * .55, h * .2), (w * .65, h * .2), (w * .65, h * .55), (w * .55, h * .55)], .0035); screws(c, [(w * .56, h * .24), (w * .64, h * .24), (w * .56, h * .51)]); weld(c, [(w * .72, h * .64), (w * .74, h * .8), (w * .71, h * .98)])
    m.sheet(lambda t, s: L(mix(2.24, 1.735, t), s * 360), 'rose', H, 30, 56, m.chart(.56, 1.75, bowl, 1, .0013), .008, True, (0, 0, 1.95))
    # a silver arch over each shoulder, from the dish up to the cap: the bright line in every view of it
    for x in (1, -1):
        A = lambda t, s, x=x: (lambda a, w: np.stack([x * (.245 + .055 * np.sin(np.radians(a)) + .004 * np.sin(s * np.pi)), -.265 * np.cos(np.radians(a)) * 1.0, 1.86 + .275 * np.sin(np.radians(a)) * 1.0], -1) * np.array([1, 1, 1]) + np.stack([-x * w * .30, w * 0, 0 * w], -1) + np.stack([0 * w, -w * np.cos(np.radians(a)), w * np.sin(np.radians(a))], -1))(mix(-18, 198, t), (s - .5) * .062)
        m.sheet(A, 'silver' if x > 0 else 'dull', H, 40, 9, m.chart(.92, .064, lambda c: (rim(c, .006, .0026), rivets(c, (c.wide * .5, .03), (c.wide * .5, c.high - .03), .075, r=.006), dent(c, c.wide * .4, c.high * .36, .03, .009), dent(c, c.wide * .7, c.high * .7, .02, .006), seam(c, [(0, c.high * .52), (c.wide, c.high * .53)], .002, .004)), 3 + x), .012, centre=(0, 0, 1.95))
    # rear pod, with a filler cap and its own strap
    P = frame((0, .290, 2.050), (0, 1, 2.16), (0, 0, 1)) @ np.diag([1.08, 1., 1.12, 1]); pod(m, P, .152, .30, H, 'rose', 11, (.35, .7)); m.part(turned([(0, .06), (.088, .06), (.092, .118), (.080, .128), (.062, .130), (.058, .118), (0, .116)], 34, .003), 'moss', H, P); m.part(turned([(0, .11), (.034, .11), (.036, .142), (.026, .150), (0, .150)], 6, .003), 'amber', H, P); m.part(hoop(.151, .0075, 44, 6), 'silver', H, P @ move(0, 0, -.012)); [m.bolt((.076 * math.cos(q), .076 * math.sin(q), .129), (0, 0, 1), H, .0065, at=P) for q in np.radians([20, 88, 160, 232, 300])]

def cap(m):
    """The ribbed silver head, a lamp slot at its brow; it can turn."""
    E = 'head'; C = np.array((0, .02, 2.20)); m.lathe(C + (0, 0, -.03), C + (0, 0, 1), [(0, 0), (.158, 0), (.166, .012), (.166, .030), (.150, .040), (0, .040)], 'iron', E, 44, .003)
    def dome(t, s): a = mix(8, 92, t); d = s * 2 * np.pi; r = .180 * np.sin(np.radians(a)) ** .85; rib = .0085 * np.clip(np.sin(d * 7 + .4), -.35, 1) * np.clip((t - .14) * 4, 0, 1) * np.clip((1 - t) * 7, 0, 1); r = r + rib; return np.stack([r * np.cos(d), r * np.sin(d) + .02, 2.205 + .185 * np.cos(np.radians(a)) + rib * .5], -1)
    def ribbed(c): w, h = c.wide, c.high; [seam(c, [(w * ((i + .92) / 14 % 1), h * .2), (w * ((i + .92) / 14 % 1), h * .92)], .0024, .004) for i in range(14)]; rim(c, .007, .0025, left=False, right=False, top=False); dent(c, w * .31, h * .5, .034, .012); dent(c, w * .66, h * .72, .024, .008); dent(c, w * .87, h * .35, .02, .006); hole(c, w * .43, h * .66, .006); weld(c, [(w * .1, h * .4), (w * .13, h * .66), (w * .11, h * .9)])
    m.sheet(dome, 'silver', E, 26, 98, m.chart(.24, 1.0, ribbed, 21, .0009), .006, True, (0, .02, 2.2)); m.lathe((0, .02, 2.378), (0, .02, 3), [(0, 0), (.048, 0), (.050, .010), (.036, .018), (.020, .020), (.018, .030), (0, .031)], 'moss', E, 26, .002)
    # brow lamp and a small aerial stub on one side
    B = move(0, -.128, 2.268) @ turn('X', -24); m.part(round_box(.112, .050, .048, .010), 'iron', E, B); m.part(round_box(.076, .012, .022, .004), 'pupil', E, B @ move(.0, -.024, .002)); [m.bolt((x, -.026, z), (0, -1, 0), E, .0052, at=B) for x, z in ((.047, .013), (-.047, .013), (.047, -.014))]
    m.lathe((-.085, .09, 2.325), (-.115, .135, 2.60), [(0, 0), (.016, 0), (.016, .016), (.009, .022), (.009, .050), (.004, .056), (.003, .100), (0, .100)], 'bolt', E, 12, .001)
    m.part(pipe([(.10, .12, 2.24), (.155, .175, 2.235), (.175, .215, 2.15), (.120, .250, 2.10)], .011, 9, None, 24, .22), 'rubber', H); m.part(pipe([(.07, .145, 2.235), (.10, .205, 2.215), (.085, .235, 2.14)], .0070, 8), 'copper', H)

def eye(m):
    E = 'eye'; F = frame((0, -.300, 2.155), (0, -1.0, 2.115), (0, 0, 1)) @ np.diag([1.15, 1.12, 1.08, 1])
    def iris(c): w, h = c.wide, c.high; [seam(c, [(w * x, h * .45), (w * x, h)], .002, .003) for x in (.06, .30, .47, .71, .9)]; rivets(c, (0, h * .52), (w, h * .52), .05, r=.0050); weld(c, [(w * .8, h * .1), (w * .83, h * .42)])
    pod(m, F, .172, .27, E, 'rose', 31, (.45,), iris, 52)
    m.part(turned([(.080, .085), (.112, .108), (.118, .124), (.110, .138), (.094, .140), (.086, .126), (.080, .098)], 44, .003), 'silver', E, F); m.part(turned([(.110, .098), (.121, .110), (.110, .118)], 44, .002), 'iron', E, F); [m.bolt((.103 * math.cos(q), .103 * math.sin(q), .137), (0, 0, 1), E, .0058, ('bolt', 'amber')[i == 3], F) for i, q in enumerate(np.radians([12, 60, 118, 170, 226, 282, 335]))]
    m.part(turned([(0, .03), (.092, .03), (.092, .10), (.078, .070), (0, .066)], 36, .002), 'inside', E, F); m.part(turned([(.074, .066), (.070, .096), (.054, .116), (.030, .127), (0, .131)], 32, 0), 'eye', E, F); m.part(turned([(0, .1235), (.028, .1235), (.022, .1325), (0, .1355)], 20, 0), 'pupil', E, F @ np.diag([1.3, .7, 1, 1]))
    m.sheet(lambda t, s: put(F, np.stack([(.119 + .012 * t) * np.cos(np.radians(mix(28, 152, s))), (.119 + .012 * t) * np.sin(np.radians(mix(28, 152, s))), mix(.110, .172, t)], -1).reshape(-1, 3)).reshape(*np.shape(t), 3), 'bark', E, 8, 26, m.chart(.065, .28, lambda c: (rim(c, .005, .002), dent(c, c.wide * .7, c.high * .5, .014, .005)), 33), .006, centre=put(F, np.array((0, 0, .13))))
    # the small ball under it, on a bracket: a second, blind sensor
    m.part(turned([(0, -.058), (.036, -.046), (.056, -.018), (.058, .004), (.046, .036), (.030, .050), (.028, .060), (.016, .062), (.014, .052), (0, .052)], 30, .002), 'rose', E, frame((0, -.315, 1.965), (0, -1, 1.80), (0, 0, 1))); m.part(turned([(0, .048), (.016, .048), (.010, .057), (0, .058)], 14, 0), 'eye', E, frame((0, -.315, 1.965), (0, -1, 1.80), (0, 0, 1))); m.part(slab([(-.034, -.10), (.034, -.10), (.026, .06), (-.026, .06)], .012, .002), 'moss', E, move(0, -.268, 2.01) @ turn('X', 6)); m.part(pipe([(.030, -.285, 1.950), (.075, -.275, 1.90), (.090, -.250, 1.82), (.070, -.235, 1.76)], .0075, 8), 'copper', H)

def drum(m, x):
    """The gun drum on its side: a copper bulb, a silver ring round a slotted yellow boss, and three short barrels in a jacket under it, looking ahead."""
    B = 'pod_l' if x > 0 else 'pod_r'; s = 1 if x > 0 else -1; sd = 40 + (s > 0) * 10; F = frame((s * .235, -.010, 2.045), (s * 1., -.03, 2.02), (0, 0, 1)) @ np.diag([1.14, 1.10, 1.05, 1]); pod(m, F, .150 if s > 0 else .146, .24, B, 'rose', sd, (.3, .62), lambda c: (rivets(c, (0, c.high * .70), (c.wide, c.high * .70), .05, r=.0052), panel(c, [(c.wide * .15, c.high * .34), (c.wide * .29, c.high * .34), (c.wide * .29, c.high * .58), (c.wide * .15, c.high * .58)], .003)), 48)
    m.part(turned([(.050, .080), (.092, .086), (.098, .098), (.092, .114), (.076, .118), (.066, .108), (.050, .104)], 40, .003), 'silver', B, F); m.part(turned([(0, .07), (.066, .07), (.066, .096), (.048, .104), (.046, .122), (.036, .130), (0, .130)], 32, .003), 'bark', B, F); m.part(round_box(.058, .018, .012, .004), 'amber', B, F @ turn('Z', 12 * s) @ move(0, 0, .132)); [m.bolt((.084 * math.cos(q), .084 * math.sin(q), .116), (0, 0, 1), B, .0062, at=F) for q in np.radians([10, 70, 135, 200, 255, 318][: 6 if s > 0 else 5])]
    # the gun
    G = frame((s * .255, -.060, 1.925), (s * .262, -1., 1.905), (0, 0, 1)); L = .215 if s > 0 else .200; m.part(round_box(.092, .080, .150, .014), 'bark', B, G @ move(0, 0, -.005)); m.part(turned([(.050, .06), (.050, .085), (.040, .092), (.040, L - .05), (.046, L - .046), (.046, L - .020), (.040, L - .016), (.034, L - .016), (.034, .06)], 26, .002), 'dull' if s > 0 else 'moss', B, G)
    for i in range(3): q = math.radians(90 + 120 * i + 14 * s); m.part(turned([(0, .02), (.0135, .02), (.0135, L), (.0085, L), (.0080, L - .025), (0, L - .025)], 12, .0012), 'steel', B, G @ move(.019 * math.cos(q), .019 * math.sin(q), 0))
    [m.part(slab([(-.006, 0), (.006, 0), (.006, .036), (-.006, .036)], .004, .001), 'iron', B, G @ move(.041 * math.cos(q), .041 * math.sin(q), .105) @ turn('Z', math.degrees(q) + 90) @ turn('X', 0)) for q in np.radians(np.arange(0, 360, 45))]
    m.part(pipe([(s * .235, .00, 1.90), (s * .22, .07, 1.86), (s * .235, .12, 1.90), (s * .245, .11, 1.98)], .0145, 9, None, 20, .25), 'brass' if s > 0 else 'rubber', B)
    m.part(slab([(-.020, -.07), (.020, -.07), (.028, .05), (-.028, .05)], .014, .002), 'iron', B, move(s * .285, -.03, 1.955) @ turn('Z', 90))

def leg(m, k):
    a, b, c = [np.array(q) for q in LEG[k]]; s = 1 if a[0] > 0 else -1; T, S, F_ = 'thigh_' + k, 'shin_' + k, 'foot_' + k; front = k[0] == 'f'; sd = 100 + 20 * list(LEG).index(k); r = np.random.default_rng(sd); fy = -1 if front else 1
    # the arm from the dish to the hip: a copper drum with a yellow boss at its outer end
    i = np.array((s * .225, a[1] * .80, 1.715)); m.lathe(i, a + (0, 0, .03), [(0, -.03), (.040, -.03), (.046, 0), (.046, .070), (.056, .078), (.056, .100), (.044, .108), (.044, .2), (0, .2)], 'bark', H, 24, .003); X = frame(a + (-s * .064, 0, 0), a + (s, 0, 0), (0, 0, 1)) @ np.diag([1.18, 1.18, 1.12, 1])
    m.part(turned([(0, 0), (.058, 0), (.069, .012), (.072, .040), (.072, .078), (.064, .100), (.050, .110), (.040, .112), (0, .112)], 32, .004), 'rose', H, X); m.part(turned([(0, .108), (.034, .108), (.036, .122), (.024, .132), (0, .134)], 22, .002), 'amber', H, X); m.part(hoop(.0715, .005, 32, 6), 'silver', H, X @ move(0, 0, .058)); [m.bolt((.052 * math.cos(q), .052 * math.sin(q), .106), (0, 0, 1), H, .0055, at=X) for q in np.radians([30, 100, 190, 275])]
    # upper joint: the eye of the thigh, hung just below the drum
    m.part(turned([(0, -.052), (.044, -.052), (.056, -.042), (.056, .042), (.044, .052), (0, .052)], 28, .003), 'iron', T, frame(a + (0, 0, -.062), a + (s, 0, -.062), (0, 0, 1))); m.part(turned([(0, .05), (.030, .05), (.032, .062), (.018, .070), (0, .071)], 18, .002), 'amber', T, frame(a + (0, 0, -.062), a + (s, 0, -.062), (0, 0, 1)))
    L = np.linalg.norm(b - a); A = frame(a, b, (0, -1, 0))       # local Z down the thigh, -Y forward, X to its left or right
    # core, two rams, and the copper shell that covers its front
    m.lathe(a, b, [(0, .08), (.030, .08), (.034, .11), (.028, .13), (.028, .34), (.036, .36), (.036, .42), (.026, .44), (.026, L - .05), (0, L - .05)], 'iron', T, 18, .002)
    m.piston((-.040, .034, .100), (-.036, .038, L - .075), .0165, T, at=A, sleeve='bark' if r.random() < .5 else 'moss'); m.piston((.042, .030, .110), (.036, .036, L - .080), .0140, T, at=A, sleeve='brass' if k != 'br' else 'iron')
    def shell(t, u): d = np.radians(mix(-98, 98, u)); w = np.interp(t, [0, .08, .5, .9, 1], [.050, .066, .070, .060, .046]); h = np.interp(t, [0, .1, .5, 1], [.052, .066, .066, .050]); return np.stack([w * np.sign(np.sin(d)) * np.abs(np.sin(d)) ** .62, -h * np.sign(np.cos(d)) * np.abs(np.cos(d)) ** .62 - .002, mix(.105, L - .105, t)], -1)
    def plated(c):
        w, h = c.wide, c.high; rim(c, .006, .0022); panel(c, [(w * .36, h * .09), (w * .64, h * .09), (w * .61, h * .58), (w * .39, h * .58)], -.0045); [seam(c, [(w * .43, h * y), (w * .57, h * y)], .0022, .003) for y in (.18, .26, .34)]; seam(c, [(0, h * .70), (w, h * .70)], .002, .0034); rivets(c, (.012, h * .75), (w - .012, h * .75), .036, r=.0046); rivets(c, (.012, h * .05), (w - .012, h * .05), .036, r=.0046); dent(c, w * r.uniform(.2, .8), h * r.uniform(.6, .95), .034, .012); dent(c, w * r.uniform(.1, .9), h * r.uniform(.1, .5), .020, .006)
        if k == 'fr': weld(c, [(w * .15, h * .3), (w * .25, h * .45), (w * .18, h * .62)]); hole(c, w * .72, h * .83, .006)
    m.sheet(shell, {'fl': 'rose', 'fr': 'moss', 'bl': 'rose', 'br': 'rose'}[k], T, 26, 24, m.chart(L - .2, .25, plated, sd), .007, centre=(0, .03, L / 2), at=A)
    m.part(slab([(-.013, .15), (.013, .15), (.017, L - .16), (-.017, L - .16)], .014, .002), 'silver' if k != 'bl' else 'dull', T, A @ move(0, -.066, 0))
    # knee: a silver ball between two cheeks, yellow pin on the outside
    K = frame(b + (-s * .07, 0, 0), b + (s, 0, 0), (0, 0, 1)); m.part(turned([(0, -.062), (.024, -.057), (.046, -.042), (.059, -.020), (.063, 0), (.059, .020), (.046, .042), (.024, .057), (0, .062)], 28, 0), 'silver', S, move(*b)); [m.part(turned([(0, z), (.050, z), (.054, z + .006), (.054, z + .016), (.046, z + .022), (0, z + .022)], 26, .002), 'iron', T, K) for z in (-.004, .122)]; m.part(turned([(0, .142), (.026, .142), (.028, .154), (.018, .164), (0, .165)], 18, .002), 'amber' if k != 'bl' else 'bolt', T, K); m.part(hoop(.0605, .0042, 30, 6), 'iron', S, move(*b) @ turn('X', 90))
    # shin: a long case of dark copper, flaring to the ankle
    N = np.linalg.norm(c - b); Q = frame(b, c, (0, -1, 0)); m.lathe(b, c, [(0, .02), (.030, .02), (.034, .08), (.026, .10), (.026, N - .02), (0, N - .02)], 'iron', S, 16, .002)
    def case(t, u): d = u * 2 * np.pi; w = np.interp(t, [0, .06, .35, .8, .95, 1], [.040, .058, .064, .078, .074, .060]); h = np.interp(t, [0, .06, .3, .8, .95, 1], [.044, .062, .076, .078, .072, .060]); sq = lambda q: np.sign(q) * np.abs(q) ** .66; return np.stack([w * sq(np.sin(d)), -h * sq(np.cos(d)) + .012 * np.sin(np.pi * t), mix(.075, N - .055, t) - .020 * np.cos(d) * np.clip(t * 8 - 7, 0, 1)], -1)
    def cased(c):
        w, h = c.wide, c.high; rim(c, .007, .0025, left=False, right=False); [seam(c, [(w * x, 0), (w * x, h)], .0022, .0036) for x in (.25, .75)]; seam(c, [(0, h * .24), (w, h * .24)], .002, .0034); seam(c, [(0, h * .80), (w, h * .80)], .002, .0034); rivets(c, (0, h * .20), (w, h * .20), .04, r=.0046); rivets(c, (0, h * .85), (w, h * .85), .04, r=.005); panel(c, [(w * .06, h * .32), (w * .19, h * .32), (w * .19, h * .66), (w * .06, h * .70)], .0034); panel(c, [(w * .82, h * .30), (w * .95, h * .30), (w * .95, h * .60), (w * .82, h * .60)], -.004); slots(c, w * .885, h * .45, .05, .006, 5, .006); screws(c, [(w * .075, h * .34), (w * .175, h * .34), (w * .175, h * .64), (w * .075, h * .67)][: 3 + (sd // 20) % 2])
        for _ in range(4): dent(c, w * r.uniform(.05, .95), h * r.uniform(.1, .9), r.uniform(.018, .045), r.uniform(.005, .015))
        if k in ('bl', 'fr'): hole(c, w * r.uniform(.3, .7), h * r.uniform(.3, .7), .0065); weld(c, [(w * .42, h * .3), (w * .47, h * .4), (w * .43, h * .55)])
        stencil(c, {'fl': '1', 'fr': '2', 'bl': '3', 'br': '4'}[k], w * .10, h * .40, .07)
    m.sheet(case, 'bark', S, 34, 40, m.chart(N - .13, .43, cased, sd + 3), .007, True, (0, 0, N / 2), Q)
    if k == 'fr': m.sheet(lambda t, u: np.stack([mix(-.060, .056, u) + .004 * t, -.083 - .005 * np.sin(np.pi * u) + 0 * t, mix(.33, .50, t) + .012 * u], -1), 'dull', S, 12, 12, m.chart(.17, .118, lambda c: ([rivet(c, x, y, .0066, .0034) for x, y in ((.015, .016), (.10, .018), (.102, .15), (.017, .152), (.06, .014))], weld(c, [(.006, .006), (c.wide - .006, .006), (c.wide - .006, c.high - .006), (.006, c.high - .006)], .004, .003, True), dent(c, .06, .09, .03, .010)), sd + 5), .006, centre=(0, 0, .4), at=Q)
    # ankle works, silver, and a foot of three dark claws that close to a ring, as a crane's grab
    m.part(turned([(0, -.05), (.052, -.05), (.056, -.040), (.056, -.012), (.044, -.002), (.044, .014), (0, .014)], 28, .003), 'silver', F_, move(*c)); [m.lathe(c + np.array((.058 * math.cos(q), .058 * math.sin(q), .045)), c + np.array((.062 * math.cos(q), .062 * math.sin(q), -1.)), [(0, 0), (.011, 0), (.011, .040), (.015, .044), (.015, .066), (.009, .070), (.009, .10), (0, .10)], ('silver', 'amber', 'steel', 'silver')[n], F_, 12, .0015) for n, q in enumerate(np.radians([35, 130, 220, 310]))]
    for n, q in enumerate((-90, 25, 155) if front else (90, -25, 205)):
        q += r.uniform(-6, 6); D_ = move(c[0], c[1], 0) @ turn('Z', q); z = np.array; cut = 24 if not (k == 'bl' and n == 1) else 17; p = curve([(.022, 0, .120), (.060, 0, .108), (.080, 0, .066), (.074, 0, .026), (.046, 0, .004)], 24)[:cut]; m.part(swept(p, lambda t: (lambda w, h: np.array([(-w, -h), (w, -h), (w, h * .5), (w * .5, h), (-w * .5, h), (-w, h * .5)]))(np.interp(t, [0, .5, 1], [.022, .020, .009]), np.interp(t, [0, .5, 1], [.013, .013, .005])), (0, 0, 1)), 'iron', F_, D_); m.bolt((.056, 0, .124), (.2, 0, 1), F_, .009, 'bolt', D_, head='hex'); m.part(slab([(.028, .098), (.060, .092), (.066, .070), (.030, .074)], .012, .002), 'dull', F_, D_)
    # cables: a bright one from the drum down to the thigh that hangs out in a loop, a dark one round the knee
    o = np.array((s * .045, 0, 0)); 
    if k != 'br': m.part(pipe([(s * .300, a[1] * .55, 1.930), a + (s * .035, fy * .115, .165), a + (s * .070, fy * .165, -.03), a + o + (0, fy * .110, -.19), (a + (b - a) * .42) + o + (0, fy * .04, 0)], .0085, 8, 30), 'silver', lambda v, a=a, T=T: {H: smooth(a[2] - .20, a[2] + .05, v[:, 2]), T: 1 - smooth(a[2] - .20, a[2] + .05, v[:, 2])})
    w = lambda v, b=b: {T: smooth(b[2] - .10, b[2] + .10, v[:, 2]), S: 1 - smooth(b[2] - .10, b[2] + .10, v[:, 2])}
    m.part(pipe([a + (b - a) * .72 + (-s * .050, .03, 0), b + (-s * .092, .055 if front else -.055, .06), b + (-s * .094, .055 if front else -.05, -.07), b + (c - b) * .22 + (-s * .052, .02, 0)], .0100 if k[1] == 'l' else .0125, 9, None, 30, .22), 'rubber', w)
    if k[1] == 'r': m.part(pipe([b + (c - b) * .60 + (s * .066, .03, 0), b + (c - b) * .78 + (s * .108, .05 * fy, 0), c + (s * .098, .055 * fy, .03), c + (s * .046, .02, -.02)], .0065, 8), 'copper', lambda v, c=c: {S: smooth(c[2] - .01, c[2] + .06, v[:, 2]), F_: 1 - smooth(c[2] - .01, c[2] + .06, v[:, 2])})

def make():
    m = Machine('security_robot', .0011); body(m); cap(m); eye(m); drum(m, 1); drum(m, -1); [leg(m, k) for k in LEG]; return m
A = ('fl', 'br')
def step(u, stride, lift):
    u = u % 1
    if u < .5: return (0, stride * (2 * u - .5), 0)
    v = (u - .5) * 2; return (0, stride * (.5 - (v * v * (3 - 2 * v))), lift * math.sin(math.pi * v) ** .8)
def moves(mv, objs):
    still = {k: (0, 0, 0) for k in LEG}
    def idle(t): return {H: (.6 * wave(t), .9 * wave(t, 1, .2), 1.0 * wave(t, 1, .6)), 'head': (0, 0, key(t, (0, 0), (.12, 0), (.30, 48), (.44, 48), (.66, -52), (.80, -52), (.95, 0), (1, 0))), 'eye': (3 * wave(t, 2), 0, key(t, (0, 0), (.15, 10), (.42, 10), (.50, -12), (.76, -12), (.9, 0), (1, 0))), 'pod_l': (2 * wave(t, 1, .1), 0, 0), 'pod_r': (2 * wave(t, 1, .55), 0, 0)}, {H: (.006 * wave(t, 1, .2), 0, .012 * wave(t) - .012)}, still
    mv.clip('idle', 120, idle)
    def walk(t): return {H: (1.5 * wave(t, 2, .1), 2.0 * wave(t), 1.6 * wave(t, 1, .25)), 'eye': (1.5 * wave(t, 2, .4), 0, -1.6 * wave(t, 1, .25)), 'pod_l': (2.5 * wave(t, 2, .5), 0, 0), 'pod_r': (2.5 * wave(t, 2, .6), 0, 0)}, {H: (.016 * wave(t), 0, .022 * wave(t, 2, .1) - .045)}, {k: step(t + (0 if k in A else .5), .56, .17) for k in LEG}
    mv.clip('walk', 24, walk)
    def turning(t):
        F = {}
        for k in LEG: x, y, _ = LEG[k][2]; u = step(t + (0 if k in A else .5), 1, .10); q = -.5 * u[1]; F[k] = (x * (math.cos(q) - 1) - y * math.sin(q), x * math.sin(q) + y * (math.cos(q) - 1), u[2])
        return {H: (0, 1.0 * wave(t), 0)}, {H: (0, 0, -.03 + .01 * wave(t, 2))}, F
    mv.clip('turn', 24, turning)
    def attack(t):
        low = key(t, (0, 0), (.16, 1), (.86, 1), (1, 0)); n = 5; l = sum(key(t, (0, 0), (.20 + .12 * i, 0), (.225 + .12 * i, 1), (.29 + .12 * i, 0), (1, 0)) for i in range(n)); r = sum(key(t, (0, 0), (.26 + .12 * i, 0), (.285 + .12 * i, 1), (.35 + .12 * i, 0), (1, 0)) for i in range(n)); return {H: (4 * low - .7 * (l + r), 0, 1.3 * (l - r)), 'eye': (-4 * low, 0, 0), 'pod_l': (-3 * l, 0, 0), 'pod_r': (-3 * r, 0, 0)}, {H: (0, .030 * low + .010 * (l + r), -.055 * low), 'pod_l': (0, .030 * l, 0), 'pod_r': (0, .030 * r, 0)}, still
    mv.clip('attack', 40, attack)
    def hit(t): k = key(t, (0, 0), (.16, 1), (.42, -.3), (.7, .12), (1, 0)); return {H: (-8 * k, 5 * k, 7 * k), 'head': (0, 0, 14 * k), 'eye': (-5 * k, 0, 5 * k), 'pod_l': (8 * k, 0, 0), 'pod_r': (-6 * k, 0, 0)}, {H: (.02 * k, .10 * k, -.05 * abs(k))}, {**still, 'fr': (0, .10 * key(t, (0, 0), (.2, 0), (.4, 1), (.7, 1), (1, 0)), .06 * key(t, (0, 0), (.2, 0), (.3, 1), (.4, 0), (1, 0)))}
    mv.clip('hit', 16, hit)
    # a leg goes first, it reels, the stilts slide apart and the body comes down between its own knees; the cap flies off, one gun hangs
    far = {'fl': (.26, -.30, 0), 'bl': (.34, .22, 0), 'br': (-.20, .34, 0)}
    def death(t):
        w = key(t, (0, 0), (.08, 1), (.18, -.8), (.30, .4), (.36, 0), (1, 0)); d = key(t, (0, 0), (.28, .06), (.40, .30), (.56, 1), (.61, .955), (.67, 1), (1, 1)); s = key(t, (0, 0), (.20, 0), (.56, 1), (1, 1)); off = key(t, (0, 0), (.54, 0), (.78, 1), (1, 1)); up = math.sin(math.pi * off); b = key(t, (0, 0), (.16, 0), (.46, 1), (1, 1))
        T = {H: (-6 * w + 9 * d, 7 * w - 17 * d, 12 * d), 'head': (75 * off, 40 * off, 150 * off), 'eye': (26 * off, 0, 16 * off), 'pod_l': (34 * off, 0, 0), 'pod_r': (0, 24 * off, -30 * off), 'thigh_fr': (-62 * b, 34 * b, 0), 'shin_fr': (-40 * b, 0, 20 * b), 'foot_fr': (30 * b, 0, 0)}
        return T, {H: (.05 * w - .04 * d, .06 * w, -1.52 * d), 'head': (.62 * off, .44 * off, .22 * up), 'thigh_fr': (-.10 * b, -.10 * b, 0), 'pod_l': (.03 * off, 0, -.05 * off), 'eye': (0, -.03 * off, -.03 * off)}, {k: tuple(q * s for q in far[k]) for k in far}
    come = lambda a: lambda t: key(t, (0, 0), (a, 0), (a + .24, 1), (1, 1)) ** 2; mv.clip('death', 60, settle(mv, objs, death, {'thigh_fr': come(.22), 'head': come(.54)}))
if __name__ == '__main__':
    what = (sys.argv[sys.argv.index('--') + 1:] or ['clay'])[0]
    finish(make(), 'security_robot', joints(), LEGS, moves, EXTRA, (0, -45, -90), None, (0, 0, 1.18), 2.2, (H, 'head', 'eye', 'pod_l', 'pod_r', 'thigh_fr'), .30, .20, what=what, muzzle=('hips', (0, -.30, 1.915)), eye=((0, -.05, 1.25), 34, 4.9, 1.75, 52), level=LEVEL)
