"""The tank robot: an olive hull on two broad tracks under copper guards, an engine house at the back with a silver dome that turns on it, and two long
arms in front that hold a steel roller hung with spiked balls on chains. Faces -Y, its left is +X."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from metal import *
import metal; metal.FINE = .60
mix = lambda a, b, t: a + (b - a) * t
EXTRA = {'rose': dict(kind='metal', tone='84523b', alt='46291d', bright='e0ae8c', rough=.30, rust=.45, rot='28150e'), 'sand': dict(kind='metal', tone='a4805a', alt='664629', bright='efcfa2', rough=.30, rust=.42, rot='36200f'), 'bark': dict(kind='metal', tone='58372a', alt='33201a', bright='a87c64', rough=.42, rust=.60, rot='21120c'), 'olive': dict(kind='metal', tone='777766', alt='4a4a3e', bright='c8c8b2', rough=.40, rust=.50, rot='33291b'), 'moss': dict(kind='metal', tone='585c50', alt='363930', bright='a6a998', rough=.44, rust=.50, rot='2b2417'), 'silver': dict(kind='metal', tone='b1b0a4', alt='76756a', bright='f3f2e8', rough=.24, rust=.30, rot='4a4230'),
    'tread': dict(kind='metal', tone='56564f', alt='30302c', bright='c0c0b6', rough=.46, rust=.52, rot='2a2118'), 'lamp': dict(tone='fff6e4', glow=1.2, dark='9a968c'), 'glass': dict(tone='3c4a3e', glow=.10, dark='1c241e'), 'lens': dict(tone='ff3a20', glow=2.6, dark='4a0806')}
H = 'hips'; X0 = .880
WHEELS = [(.780, .400, .165), (.420, .270, .190), (-.030, .270, .190), (-.490, .270, .190), (-.860, .430, .150), (-.400, .745, .065)]
TR = {'l': Track('track_l', X0, .440, WHEELS, .108, .030), 'r': Track('track_r', -X0, .440, WHEELS, .108, .030)}
PIV, BEND, AX = np.array((.560, -.450, 1.060)), np.array((.640, -1.380, 1.180)), np.array((.700, -1.880, 1.300))
CH = [(-.33, 62, .30), (-.24, -48, .36), (-.15, 14, .42), (-.05, -72, .27), (.04, 40, .38), (.13, -20, .45), (.23, 75, .31), (.32, -8, .37), (-.29, 5, .33), (.08, 88, .25)]      # place along the roller, angle from straight down (+ ahead), length
RR = .205
def root(i): x, a, _ = CH[i]; a = math.radians(a); return np.array((x, AX[1] - RR * math.sin(a), AX[2] - RR * math.cos(a)))
def joints():
    j = {H: (None, (0, 0, .60)), 'dome': (H, (0, .52, 1.42)), 'arms': (H, (0, *PIV[1:])), 'arm_r': ('arms', (-PIV[0], *PIV[1:])), 'drum': ('arms', (0, *AX[1:]))}
    for i in range(len(CH)): p = root(i); j[f'chain_{i}'] = ('drum', p); j[f'ball_{i}'] = (f'chain_{i}', p - (0, 0, CH[i][2]))
    for k, x in (('l', 1), ('r', -1)):
        for i, (y, z, r) in enumerate(WHEELS): j[f'wheel_{k}{i}'] = (H, (x * X0, y, z))
    for t in TR.values(): j |= t.joints()
    return j
def link(m, bone, M, i):
    w = .440; p = TR['l'].p; m.part(block(w * .985, p * .86, .018, 0), 'tread', bone, M @ move(0, 0, -.006), dense=.6); odd = i % 2
    for j, x in enumerate((-.165, -.055, .055, .165)):
        if (i, j, bone[6]) in ((11, 1, 'l'), (27, 3, 'l'), (4, 2, 'r')): continue
        m.part(block(.080, p * (.46 if (j + odd) % 2 else .34), .028, .006, (.80, .70)), 'tread', bone, M @ move(x, (.014 if (j + odd) % 2 else -.016), .014), dense=.55)
    m.part(turned([(0, -w / 2 - .007), (.013, -w / 2 - .007), (.013, w / 2 + .007), (0, w / 2 + .007)], 8, 0), 'iron', bone, M @ move(0, p * .5, -.006) @ turn('Y', 90), dense=.5); m.part(block(.034, p * .55, .042, 0, (.6, .6)), 'iron', bone, M @ move(0, 0, -.034) @ turn('X', 180), dense=.4)

def running(m, k):
    x = 1 if k == 'l' else -1; X = x * X0; TR[k].build(m, link)
    for i, (y, z, r) in enumerate(WHEELS):
        F = frame((X, y, z), (X + x * 9, y, z), (0, 0, 1)); B = f'wheel_{k}{i}'
        if i == 5: m.part(turned([(0, -.19), (r * .85, -.19), (r, -.18), (r, .17), (r * .85, .185), (.026, .19), (.022, .205), (0, .205)], 26, .003), 'iron', B, F); continue
        if i == 0:       # the driving wheel, with teeth and open spokes
            m.part(turned([(0, -.17), (r * .82, -.17), (r * .90, -.16), (r * .90, .10), (r * .80, .12), (r * .70, .08), (.060, .08), (.052, .15), (.030, .165), (0, .167)], 48, .004), 'olive', B, F); [m.part(block(.040, .030, .040, .006, (.7, .5)), 'tread', B, F @ turn('Z', 360 / 14 * q) @ move(0, r * .97, .0) @ turn('X', -90)) for q in range(14)]; [m.part(slab([(-.017, .05), (.017, .05), (.012, r * .76), (-.012, r * .76)], .026, .004), 'olive', B, F @ move(0, 0, .098) @ turn('Z', 72 * q) @ turn('X', 0) @ np.array([[1., 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]])) for q in range(5)]; continue
        m.part(turned([(0, -.18), (r * .90, -.18), (r, -.168), (r, -.02), (r * .80, -.01), (r * .80, .02), (r, .03), (r, .165), (r * .95, .178), (r * .84, .180), (r * .78, .165), (r * .74, .128), (r * .52, .118), (r * .42, .140), (r * .34, .172), (r * .30, .182), (r * .16, .186), (r * .14, .198), (0, .200)], 52, .004), 'olive' if (i, k) != (2, 'r') else 'bark', B, F); m.part(hoop(r * .895, .005, 46, 6), 'silver', B, F @ move(0, 0, .181))
        for q in range(6):
            t = math.radians(60 * q); (i, q, k) != (3, 2, 'l') and m.bolt((r * .25 * math.cos(t), r * .25 * math.sin(t), .182), (0, 0, 1), B, .008, ('bolt', 'steel')[(q * i) % 5 == 2], F, head='hex'); m.part(turned([(0, .118), (r * .085, .118), (r * .085, .1275), (0, .1275)], 12, .001), 'inside', B, F @ move(r * .63 * math.cos(t + .5), r * .63 * math.sin(t + .5), 0))
    # the side of the hull behind the wheels, and the swinging arms that carry them
    m.part(slab([(-.90 * 1, .30), (.80, .20), (.92, .36), (.88, .56), (.35, .68), (-.40, .76), (-.92, .50)], .035, .008), 'moss', H, move(x * .632, 0, 0) @ turn('Z', 90) @ np.diag([-1., 1, 1, 1]) if False else move(x * .632, 0, 0) @ turn('Z', 90))
    for y, z, r in WHEELS[1:4]: m.part(slab([(-.03, -.03), (.03, -.035), (.055, .19), (-.02, .20)], .034, .006), 'iron', H, move(x * .690, y + .02, z) @ turn('Z', 90) @ turn('Y', -28)); m.part(turned([(0, 0), (.045, 0), (.045, .05), (.030, .06), (0, .06)], 20, .003), 'iron', H, frame((x * .65, y - .08, z + .16), (x * 9, y - .08, z + .16), (0, 0, 1)))
    for y in (.20, -.14): m.part(turned([(0, -.16), (.050, -.16), (.058, -.15), (.058, .15), (.048, .165), (0, .167)], 24, .003), 'iron', H, frame((X, y, .565 + (.03 if y < 0 else 0)), (X + x * 9, y, .565 + (.03 if y < 0 else 0)), (0, 0, 1)))

def guard(m, k):
    """The copper guard along the inner edge of the track, a folded beam with a grille box on its nose."""
    x = 1 if k == 'l' else -1; s = 11 + x; r = np.random.default_rng(s); X = x * .705; line = [(X, 1.055, .640), (X, 1.045, .745), (X, .950, .775), (X, .06, .925), (X, -.640, .925), (X, -.760, .890), (X, -1.030, .660)]
    def drawn(c):
        w, h = c.wide, c.high; rim(c, .008, .003); L = [.055, .10, .505, .815, .87]; [seam(c, [(0, h * y), (w, h * y)], .0026, .005) for y in L]; seam(c, [(w * .26, h * .10), (w * .26, h * .815)], .0026, .0045); seam(c, [(w * .74, h * .10), (w * .74, h * .815)], .0026, .0045)
        for a, b in zip(L[1:], L[2:]): rivets(c, (w * .13, h * a + .04), (w * .13, h * b - .03), .075, r=.0075, high=.004); rivets(c, (w * .87, h * a + .04), (w * .87, h * b - .03), .075, r=.0075, high=.004)
        panel(c, [(w * .34, h * .14), (w * .66, h * .14), (w * .66, h * .30), (w * .34, h * .30)], .0045); panel(c, [(w * .34, h * .56), (w * .66, h * .56), (w * .66, h * .74), (w * .34, h * .74)], -.0045); slots(c, w * .5, h * .65, .08, .011, 6, .008); [dent(c, w * r.uniform(.05, .95), h * r.uniform(.05, .95), r.uniform(.03, .08), r.uniform(.009, .026)) for _ in range(8)]
        if x > 0: weld(c, [(w * .3, h * .40), (w * .6, h * .43), (w * .55, h * .48)], .006, .003); stencil(c, '12', w * .36, h * .335, .070)
        else: [hole(c, w * a, h * b, .010) for a, b in ((.45, .40), (.6, .425), (.38, .455))]
    folded(m, line, (.215, 0, 0), 'rose', H, drawn, s, .035, None, 70, 12, .014, centre=(X, 0, .5), px=.0016); P = np.array([(q[1], q[2]) for q in line])
    m.sheet(lambda t, u: (lambda p: np.stack([np.full(np.shape(t), X + x * .1075 - x * .008 * t), p[..., 0] - np.interp(u, [0, .06, .10, .9, 1], [.075, .07, 0, 0, -.045]) * t, p[..., 1] - np.interp(u, [0, .05, .09, .85, 1], [.0, .02, .080, .080, .055]) * t], -1))(bent(P, .03)[0](u)), 'sand', H, 6, 80, m.chart(.08, 2.4, lambda c: (rim(c, .008, .003), rivets(c, (.04, c.high * .5), (c.wide - .04, c.high * .5), .085, r=.0075), [dent(c, c.wide * r.uniform(.05, .95), c.high * .5, .03, .009) for _ in range(5)]), s + 30, .0016), .010, centre=(0, 0, .8))
    # grille box: gold frame, dark ribs
    n = np.array((0, -.42, .50)) / np.linalg.norm((.42, .50)); p = np.array((x * .735, -.905, .775)); F = frame(p, p + n, (0, -1, -.8)); m.part(round_box(.200, .300, .060, .012), 'sand', H, F @ move(0, 0, .012)); m.part(round_box(.150, .245, .012, .004), 'inside', H, F @ move(0, 0, .040)); [m.part(round_box(.016, .235, .018, .004), 'iron' if i != (2 if x > 0 else 4) else 'rose', H, F @ move(-.060 + .024 * i, 0, .046) @ turn('Z', 0 if i != 3 or x < 0 else 3)) for i in range(6)]; [m.bolt((a, b, .042), (0, 0, 1), H, .008, at=F, head='hex') for a in (.088, -.088) for b in (.135, -.135) if (a, b, x) != (.088, .135, -1)]
    m.part(hoop(.034, .010, 22, 7), 'steel', H, move(x * .70, .82, .815) @ turn('X', 9) @ turn('Y', 90)); m.part(round_box(.11, .22, .07, .012), 'moss' if x > 0 else 'bark', H, move(x * .700, .34, .905) @ turn('X', -10)); x > 0 and m.part(pipe([(.66, .24, .955), (.66, .24, .985), (.74, .24, .985), (.74, .24, .955)], .008, 8, 16), 'silver', H)

def hull(m):
    C = (0, 0, .6); m.part(round_box(1.24, 1.72, .36, .03), 'moss', H, move(0, .06, .42)); m.part(round_box(1.20, 1.45, .30, .03), 'iron', H, move(0, .17, .66))
    def deck(c):
        w, h = c.wide, c.high; rim(c, .010, .004); [seam(c, [(0, h * y), (w, h * y)], .003, .0055) for y in (.45, .60, .90)]; [seam(c, [(w * q, 0), (w * q, h * .45)], .003, .005) for q in (.22, .78)]; [panel(c, [(w * q, h * .64), (w * (q + .30), h * .64), (w * (q + .27), h * .85), (w * (q + .03), h * .85)], .005) for q in (.14, .56)]; rivets(c, (.03, h * .42), (w - .03, h * .42), .07, r=.008, high=.004); rivets(c, (.03, h * .94), (w - .03, h * .94), .06, r=.008, high=.004); rivets(c, (.03, h * .62), (w - .03, h * .62), .07, r=.007); dent(c, w * .35, h * .75, .10, .026); dent(c, w * .8, h * .55, .06, .015); dent(c, w * .6, h * .92, .07, .014); weld(c, [(w * .42, h * .63), (w * .49, h * .75), (w * .46, h * .88)], .006, .0035); hole(c, w * .70, h * .70, .010); slots(c, w * .5, h * .53, .30, .012, 3, .009); stencil(c, '12', w * .60, h * .665, .12)
    folded(m, [(0, .10, .880), (0, -.500, .860), (0, -.580, .830), (0, -.985, .475), (0, -1.000, .420), (0, -.960, .240)], (1.240, 0, 0), 'olive', H, deck, 21, .04, None, 46, 40, .014, centre=C, px=.0016)
    # things on the deck in front of the house: white fuse boxes, pipes
    for x, y, a, b, h, q in ((-.36, -.10, .16, .13, .07, 'silver'), (-.36, -.27, .13, .10, .06, 'olive'), (.38, -.16, .18, .22, .05, 'moss'), (.12, -.12, .22, .16, .04, 'olive')): m.part(round_box(a, b, h, .012), q, H, move(x, y, .885)); [m.bolt((x + e * a * .36, y + f * b * .34, .885 + h / 2), (0, 0, 1), H, .008) for e in (1, -1) for f in (1, -1)]
    m.part(pipe([(-.30, -.02, .90), (-.30, -.34, .915), (-.20, -.42, .92), (-.05, -.44, .91), (-.03, -.56, .865)], .016, 10), 'copper', H); m.part(pipe([(.27, -.02, .90), (.26, -.30, .92), (.34, -.43, .97), (.45, -.45, 1.02)], .018, 10, None, 36, .2), 'rubber', H); m.part(pipe([(.22, -.02, .90), (.20, -.28, .915), (.10, -.44, .90), (.12, -.58, .845)], .012, 9), 'rubber', H)
    # nose: a beam with two hooks, a copper lamp under it on the left, a broken stump of one on the right
    m.part(round_box(1.26, .070, .110, .016), 'sand', H, move(0, -.975, .400)); [m.bolt((q, -1.010, .400), (0, -1, 0), H, .012, head='hex') for q in (-.55, -.38, -.12, .14, .36, .54)]; [m.part(hoop(.045, .013, 24, 8), 'steel', H, move(x, -1.04, .345) @ turn('Y', 90)) for x in (.28, -.27)]
    L = frame((.43, -.985, .255), (.46, -2, .22), (0, 0, 1)); m.part(turned([(0, -.05), (.040, -.05), (.072, 0), (.078, .030), (.078, .050), (.068, .056), (.062, .040), (0, .038)], 34, .003), 'rose', H, L); m.part(turned([(0, .036), (.062, .036), (.040, .050), (0, .054)], 28, 0), 'lamp', H, L); m.part(round_box(.04, .05, .11, .008), 'iron', H, move(.43, -.955, .32)); m.part(round_box(.05, .05, .08, .008), 'iron', H, move(-.42, -.965, .325)); m.part(pipe([(-.42, -.97, .30), (-.43, -1.0, .25), (-.40, -1.02, .22)], .008, 7), 'copper', H)
    # tail: a white hatch, two copper bottles, exhausts, tow jaws
    m.part(round_box(1.22, .06, .34, .02), 'olive', H, move(0, .93, .62)); m.part(round_box(.56, .10, .30, .02), 'silver', H, move(0, .985, .555)); m.part(round_box(.40, .03, .10, .008), 'olive', H, move(0, 1.035, .60)); m.part(round_box(.16, .03, .05, .008), 'iron', H, move(0, 1.04, .49))
    for x in (1, -1): m.lathe((x * .21, 1.055, .50), (x * .21, 1.055, 2), [(0, 0), (.036, 0), (.042, .010), (.042, .135), (.034, .158), (.016, .166), (.016, .190), (0, .190)], 'rose' if x > 0 else 'copper', H, 26, .003); m.part(hoop(.044, .005, 26, 6), 'iron', H, move(x * .21, 1.055, .555)); m.part(slab([(-.035, -.05), (.035, -.05), (.045, .06), (-.045, .06)], .10, .010), 'olive', H, move(x * .13, 1.03, .375)); m.lathe((x * .46, .96, .60), (x * .47, 1.8, .66), [(0, 0), (.055, 0), (.055, .05), (.046, .06), (.046, .13 if x > 0 else .10), (.052, .135 if x > 0 else .105), (.038, .137 if x > 0 else .107), (.036, .05), (0, .05)], 'bark', H, 28, .003)

def house(m):
    """The engine house: a stepped olive box with ribbed cylinders lashed to its sides by copper straps, two dark ports in front."""
    B = Loft([(1.400, .300, .330, .52, 5), (1.360, .345, .400, .52, 6), (1.250, .375, .440, .52, 6), (1.05, .400, .500, .50, 6), (.860, .410, .520, .50, 6)]); C = (0, .5, 1.1)
    def walls(c):
        w, h = c.wide, c.high; [seam(c, [(0, h * y), (w, h * y)], .003, .006) for y in (.20, .55)]; [seam(c, [(w * q, h * .2), (w * q, h)], .003, .0055) for q in (.10, .245, .39, .61, .755, .90)]; rivets(c, (0, h * .26), (w, h * .26), .065, r=.0075, high=.004); rivets(c, (0, h * .94), (w, h * .94), .07, r=.0075, high=.004); slots(c, w * .5, h * .42, .24, .014, 5, .010); slots(c, w * .5, h * .75, .3, .012, 5, .009); panel(c, [(w * .02, h * .30), (w * .08, h * .30), (w * .08, h * .5), (w * .02, h * .5)], .005); dent(c, w * .05, h * .8, .08, .02); dent(c, w * .95, h * .4, .06, .016); dent(c, w * .56, h * .3, .05, .012); weld(c, [(w * .42, h * .6), (w * .44, h * .78), (w * .41, h * .92)], .006, .0032)
    m.sheet(lambda t, s: B(mix(1.400, .865, t), s * 360), 'olive', H, 26, 84, m.chart(.56, 2.75, walls, 41, .0017), .012, True, C); m.part(round_box(.58, .62, .03, .012), 'moss', H, move(0, .52, 1.392))
    for x in (1, -1):
        s = 45 + x; r = np.random.default_rng(s); y0, y1 = .06, .98
        def tank_(t, u): R_ = .150 * np.interp(t, [0, .04, .10, .9, .96, 1], [.45, .84, 1, 1, .84, .45]) + .006 * np.sin(t * 2 * np.pi * 9) * ((t > .12) & (t < .88)); d = u * 2 * np.pi; return np.stack([x * .435 + R_ * np.sin(d), mix(y0, y1, t), 1.095 + R_ * 1.10 * np.cos(d)], -1)
        m.sheet(tank_, 'olive' if x > 0 else 'moss', H, 60, 40, m.chart(.98, .95, lambda c: (seam(c, [(0, c.high * .07), (c.wide, c.high * .07)], .003, .005), seam(c, [(0, c.high * .93), (c.wide, c.high * .93)], .003, .005), [dent(c, c.wide * r.uniform(0, 1), c.high * r.uniform(.15, .85), r.uniform(.04, .09), r.uniform(.012, .028)) for _ in range(5)], weld(c, [(c.wide * .93, c.high * .1), (c.wide * .94, c.high * .9)], .005, .0028)), s, .0014), .010, True, (x * .435, .52, 1.095))
        for i, y in enumerate((.26, .47, .68) if x > 0 else (.27, .465, .70)):
            if (i, x) == (2, -1): m.part(pipe([(x * .30, y, 1.225), (x * .42, y + .01, 1.275), (x * .52, y + .035, 1.255), (x * .60, y + .05, 1.21)], .012, 7, 16), 'rose', H); continue         # one strap has snapped
            m.part(swept([(x * (.435 + .172 * math.sin(a)), y, 1.095 + .182 * math.cos(a)) for a in np.linspace(-.9, 3.0, 22)], lambda t: np.array([(-.019, -.005), (.019, -.005), (.019, .005), (-.019, .005)]), (0, 0, 1) if False else (x * -1, 0, .3)), 'rose', H); m.part(round_box(.030, .046, .030, .005), 'copper', H, move(x * .610, y, 1.075)); m.bolt((x * .626, y, 1.075), (x, 0, 0), H, .008, head='hex')
        m.part(round_box(.018, .56, .030, .004), 'rose', H, move(x * .622, .47, 1.015)); m.piston((x * .55, .03, .92), (x * .47, .03, 1.18), .016, H, sleeve='iron')
        # the ports: a ring of steel round a dark lens; the right one is a gun
        P = frame((x * .300, .085, 1.235), (x * .305, -3, 1.215), (0, 0, 1)); m.part(turned([(0, -.02), (.070, -.02), (.078, .010), (.078, .055), (.068, .066), (.056, .062), (.052, .030), (0, .028)], 36, .003), 'silver' if x > 0 else 'olive', H, P); m.part(turned([(0, .026), (.052, .026), (.036, .044), (0, .050)], 28, 0), 'glass' if x > 0 else 'iron', H, P)
        if x < 0: [m.part(turned([(0, 0), (.013, 0), (.013, .120), (.0085, .120), (.008, .09), (0, .09)], 14, .0015), 'steel', H, P @ move(a, b, .02)) for a, b in ((.018, .012), (-.018, .012), (0, -.020))]
        else: m.part(turned([(0, .046), (.018, .046), (.012, .054), (0, .056)], 16, 0), 'lens', H, P)
    m.part(round_box(.40, .10, .060, .012), 'silver', H, move(0, .055, 1.120)); m.part(round_box(.52, .14, .050, .012), 'olive', H, move(0, .03, 1.030)); m.part(round_box(.30, .05, .11, .010), 'silver', H, move(0, .070, 1.250)); [m.part(round_box(.012, .012, .10, .003), 'iron', H, move(q, .040, 1.250)) for q in (-.10, -.05, 0, .05, .10)]
    # lamps on stalks at the corners, copper boxes and pipes at the rear
    for x, y, h, q in ((.44, .02, .10, 1), (-.44, .06, .07, 1), (.36, .99, .12, 0)): m.part(pipe([(x, y, 1.18), (x * 1.06, y - .02, 1.24 + h * .5), (x * 1.06, y - .03, 1.26 + h)], .010, 8), 'dull', H); E = frame((x * 1.06, y - .02, 1.28 + h), (x * 1.06, y - .02 + (-1 if q else 1), 1.26 + h), (0, 0, 1)); m.part(turned([(0, -.045), (.026, -.04), (.044, -.010), (.046, .012), (.040, .016), (0, .012)], 24, .002), 'silver', H, E); m.part(turned([(0, .010), (.039, .010), (.026, .022), (0, .025)], 20, 0), 'lamp', H, E)
    for x, z, a in ((.16, 1.20, .11), (-.18, 1.16, .13), (.02, 1.02, .15)): m.part(round_box(a, .07, .10, .012), 'rose', H, move(x, 1.035, z)); m.part(pipe([(x, 1.05, z - .04), (x + .03, 1.10, z - .10), (x + .05, 1.06, z - .18)], .014, 9), 'copper', H)
    # two aerials, one of them bent
    for x, L, b in ((.150, .62, .01), (-.150, .56, .07)): m.part(turned([(0, 0), (.034, 0), (.036, .012), (.026, .030), (.026, .062), (.014, .070), (.012, .100), (0, .100)], 20, .002), 'rose', H, move(x, .985, 1.345)); m.part(round_box(.09, .09, .05, .01), 'olive', H, move(x, .965, 1.325)); m.part(pipe([(x, .985, 1.44), (x + b * .3, .99, 1.44 + L * .5), (x + b * 1.6, 1.0, 1.44 + L)], (.0085, .0065, .0035), 6, 14), 'iron', H)

def dome(m):
    D_ = 'dome'; c0 = np.array((0, .52, 0)); m.lathe(c0 + (0, 0, 1.40), c0 + (0, 0, 9), [(0, 0), (.260, 0), (.265, .020), (.225, .034), (.205, .044), (.200, .110), (0, .110)], 'iron', D_, 48, .004); m.lathe(c0 + (0, 0, 1.495), c0 + (0, 0, 9), [(0, 0), (.300, 0), (.385, .020), (.398, .034), (.398, .062), (.388, .068), (.388, .078), (.402, .086), (.402, .104), (.392, .112), (0, .112)], 'moss', D_, 76, .004)
    def top(t, s): a = mix(26, 90, t); d = s * 2 * np.pi; return np.stack([.394 * np.sin(np.radians(a)) ** .92 * np.sin(d), .52 - .394 * np.sin(np.radians(a)) ** .92 * np.cos(d), 1.600 + .165 * np.cos(np.radians(a)) ** .9], -1)
    def shell(c): w, h = c.wide, c.high; rim(c, .009, .0035, left=False, right=False); [seam(c, [(w * q, h * .12), (w * q, h)], .0026, .0045) for q in (.06, .19, .33, .47, .60, .74, .87)]; seam(c, [(0, h * .50), (w, h * .50)], .0022, .004); rivets(c, (0, h * .90), (w, h * .90), .08, r=.008, high=.004); dent(c, w * .27, h * .55, .085, .026); dent(c, w * .69, h * .6, .055, .015); dent(c, w * .95, h * .7, .05, .014); weld(c, [(w * .40, h * .2), (w * .42, h * .5), (w * .39, h * .8)], .006, .003); hole(c, w * .53, h * .68, .010); hole(c, w * .555, h * .60, .009)
    m.sheet(top, 'silver', D_, 26, 76, m.chart(.36, 2.42, shell, 61, .0014), .010, True, (0, .52, 1.55)); m.part(turned([(.150, 1.742), (.190, 1.742), (.196, 1.752), (.190, 1.764), (.166, 1.768), (.150, 1.760)], 52, .003), 'dull', D_, move(0, .52, 0)); m.part(turned([(0, 1.745), (.160, 1.745), (.150, 1.760), (.09, 1.772), (0, 1.777)], 44, 0), 'glass', D_, move(0, .52, 0))
    for q in (0, 60, 120): m.part(round_box(.31, .012, .010, .003), 'moss', D_, move(0, .52, 1.772) @ turn('Z', q + 12))
    [m.bolt((.178 * math.sin(a), .52 - .178 * math.cos(a), 1.766), (0, 0, 1), D_, .008) for a in np.radians([12, 60, 110, 165, 205, 260, 320])]; m.part(round_box(.10, .06, .055, .010), 'rose', D_, move(.0, .118, 1.562)); m.part(turned([(0, 0), (.020, 0), (.020, .030), (.012, .034), (0, .036)], 18, .002), 'lens', D_, frame((.015, .09, 1.565), (.015, -1, 1.55), (0, 0, 1)))

def arms(m):
    A = 'arms'; p = PIV
    # the shaft the arms turn on: silver, with copper collars, in two olive brackets
    m.part(turned([(0, -.60), (.034, -.60), (.034, -.52), (.050, -.51), (.050, -.40), (.038, -.39), (.038, -.30), (.062, -.29), (.062, -.22), (.044, -.21), (.044, .12), (.058, .13), (.058, .20), (.044, .21), (.044, .33), (.060, .34), (.060, .39), (.038, .40), (.038, .51), (.050, .52), (.050, .62), (.030, .63), (0, .63)], 32, .003), 'silver', A, move(0, *p[1:]) @ turn('Y', 90)); [m.part(turned([(.036, z), (.066, z), (.069, z + .008), (.069, z + .040), (.066, z + .048), (.036, z + .048)], 32, .003), q, A, move(0, *p[1:]) @ turn('Y', 90)) for z, q in ((-.470, 'rose'), (-.17, 'copper'), (.06, 'rose'), (.445, 'rose'))]
    for x in (.255, -.255): m.part(slab([(-.09, -.20), (.09, -.20), (.055, .05), (-.055, .05)], .050, .008), 'olive', H, move(x, *p[1:]) @ turn('Z', 90)); m.part(turned([(0, -.036), (.074, -.036), (.080, -.028), (.080, .028), (.074, .036), (0, .036)], 34, .003), 'olive', H, move(x, *p[1:]) @ turn('Y', 90)); m.piston((x * .62, p[1] + .05, .885), (x * .62, p[1] - .02, 1.02), .020, H)
    for x in (1, -1):
        B = A if x > 0 else 'arm_r'; r = np.random.default_rng(70 + x); f = lambda q: np.array((x * q[0], q[1], q[2])); P, Q, R_ = f(PIV), f(BEND), f(AX); pts = [P, P + (Q - P) * .12, P + (Q - P) * .75, Q, Q + (R_ - Q) * .5, R_ - (R_ - Q) * .06]
        # a box beam, deep at the shaft and slender in front, its top a bright rail
        def beam(t, s, o=0.):
            g, _ = bent(pts, .10); c = g(np.clip(t, 0, 1)); d = g(np.clip(t + .02, 0, 1)) - g(np.clip(t - .02, 0, 1)); d /= np.linalg.norm(d, axis=-1, keepdims=True); up = np.stack([0 * t, -d[..., 2], d[..., 1]], -1) * -1; up *= np.sign(up[..., 2:]); sd = np.cross(d, up); a = s * 2 * np.pi; sq = lambda v: np.sign(v) * np.abs(v) ** .45; w = np.interp(t, [0, .1, .6, 1], [.046, .046, .040, .036]) + o; h = np.interp(t, [0, .06, .22, .7, 1], [.050, .092, .098, .058, .048]) + o; return c + up * (h * sq(np.cos(a)))[..., None] + sd * (w * sq(np.sin(a)))[..., None]
        L = bent(pts, .1)[1]
        def drawn(c): w, h = c.wide, c.high; [seam(c, [(w * q, h * .06), (w * q, h * .97)], .0026, .005) for q in (.13, .37, .63, .87)]; [seam(c, [(0, h * y), (w, h * y)], .0026, .005) for y in (.10, .56, .68)]; rivets(c, (0, h * .13), (w, h * .13), .05, r=.007); rivets(c, (0, h * .535), (w, h * .535), .05, r=.007); rivets(c, (0, h * .70), (w, h * .70), .05, r=.007); [panel(c, [(w * q, h * .18), (w * (q + .16), h * .18), (w * (q + .13), h * .48), (w * (q + .03), h * .48)], -.007) for q in (.17, .67)]; [dent(c, w * r.uniform(.05, .95), h * r.uniform(.1, .95), r.uniform(.03, .06), r.uniform(.009, .02)) for _ in range(6)]; weld(c, [(0, h * .62), (w, h * .625)], .006, .0035)
        m.sheet(beam, 'rose' if x > 0 else 'bark', B, 62, 32, m.chart(L, .42, drawn, 70 + x, .0013), .010, True, (P + Q) / 2 if False else None, puff=1.); rail = lambda a, b: [beam(np.array(t), np.array(0.)) + (0, 0, .010) for t in np.linspace(a, b, 14)]; m.part(swept(rail(.12, .66), lambda t: np.array([(-.020, -.010), (.020, -.010), (.020, .008), (.012, .014), (-.012, .014), (-.020, .008)]), (0, 0, 1)), 'silver', B); m.part(swept(rail(.72, .95), lambda t: np.array([(-.018, -.010), (.018, -.010), (.018, .010), (-.018, .010)]), (0, 0, 1)), 'silver' if x > 0 else 'dull', B)
        m.part(turned([(0, -.055), (.086, -.055), (.094, -.044), (.094, .044), (.086, .055), (.050, .058), (.046, .078), (0, .080)], 40, .004), 'rose', B, frame(P, P + (x, 0, 0), (0, 0, 1))); m.part(turned([(0, .07), (.040, .07), (.046, .084), (.036, .104), (.018, .110), (0, .110)], 24, .003), 'silver', B, frame(P, P + (x, 0, 0), (0, 0, 1)))
        m.part(turned([(0, -.050), (.058, -.050), (.066, -.040), (.066, .040), (.058, .050), (.030, .054), (.028, .088), (.018, .094), (0, .094)], 34, .003), 'rose', B, frame(R_, R_ + (x, 0, 0), (0, 0, 1))); [m.bolt(R_ + (x * .052, .046 * math.cos(a), .046 * math.sin(a)), (x, 0, 0), B, .008, head='hex') for a in np.radians([20, 100, 170, 250, 320])]
        m.piston(P + (-x * .075, -.02, -.115), P + (Q - P) * .56 + (-x * .06, 0, -.075), .024, B, sleeve='olive'); m.part(pipe([P + (x * .055, -.05, .085), P + (Q - P) * .3 + (x * .062, 0, .03), P + (Q - P) * .7 + (x * .064, 0, -.02), Q + (x * .058, -.04, .0), R_ + (x * .02, .07, -.03)], .013, 9, None, 60 if x > 0 else 0, .2), 'rubber' if x > 0 else 'copper', B)

def drum(m):
    D_ = 'drum'; M = move(0, *AX[1:]) @ turn('Y', 90); m.part(turned([(0, -.63), (.030, -.63), (.030, .63), (0, .63)], 18, .003), 'steel', D_, M)
    def skin_(t, s): d = s * 2 * np.pi; return np.stack([mix(-.40, .40, t), AX[1] - RR * np.sin(d), AX[2] - RR * np.cos(d)], -1)
    def drawn(c):
        w, h = c.wide, c.high; q = np.random.default_rng(9); [seam(c, [(0, h * y), (w, h * y)], .003, .0055) for y in (.12, .5, .88)]; [seam(c, [(w * a, h * .12), (w * a, h * .88)], .003, .005) for a in (.22, .72)]; [rivets(c, (0, h * y), (w, h * y), .06, r=.008, high=.004) for y in (.07, .93)]; rivets(c, (0, h * .465), (w, h * .465), .07, r=.007); rivets(c, (0, h * .535), (w, h * .535), .07, r=.007)
        for _ in range(12): dent(c, w * q.uniform(0, 1), h * q.uniform(.1, .9), q.uniform(.02, .07), q.uniform(.008, .022))
        for _ in range(6): a, b = w * q.uniform(.1, .9), h * q.uniform(.15, .85); seam(c, [(a, b), (a + q.uniform(-.06, .06), b + q.uniform(-.08, .08))], .003, .006)
    m.sheet(skin_, 'steel', D_, 34, 60, m.chart(.80, 1.29, drawn, 81, .0013), .010, True, (0, *AX[1:]))
    for x in (1, -1): m.part(turned([(0, .385), (.232, .385), (.252, .394), (.256, .410), (.256, .425), (.248, .432), (.248, .452), (.256, .460), (.256, .490), (.246, .502), (.214, .506), (.204, .492), (.200, .455), (.085, .448), (.078, .480), (.060, .505), (0, .507)], 64, .004), 'rose' if x > 0 else 'sand', D_, move(0, *AX[1:]) @ turn('Y', 90 * x)); [m.bolt((x * .456, AX[1] + .150 * math.cos(a), AX[2] + .150 * math.sin(a)), (x, 0, 0), D_, .014, head='hex') for a in np.radians(np.arange(0, 360, 60) + 8 * x)]; m.part(turned([(0, .44), (.196, .44), (.198, .452), (.090, .452), (0, .452)], 44, .001), 'moss', D_, move(0, *AX[1:]) @ turn('Y', 90 * x))
    # chains and their balls
    for i, (x, a, L) in enumerate(CH):
        p = root(i); n = np.array((0, -math.sin(math.radians(a)), -math.cos(math.radians(a)))); m.part(round_box(.040, .034, .030, .006), 'iron', D_, frame(p - n * .006, p + n, (1, 0, 0))); m.part(hoop(.018, .0055, 14, 6), 'steel', D_, frame(p + n * .016, p + n, (1, 0, 0)) @ turn('X', 90)); k = int((L - .03) / .0265); q = np.random.default_rng(90 + i)
        for j in range(k): m.part(link_(.0125, .0195, .0042), 'steel' if q.random() < .8 else 'bark', f'chain_{i}', move(*(p - (0, 0, .020 + .0265 * j))) @ turn('Z', 90 * (j % 2) + q.uniform(-14, 14)) @ turn('X', 90), dense=.6)
        c = p - (0, 0, L + .045); s = q.uniform(.9, 1.12); B = f'ball_{i}'; m.part(turned([(.052 * s * math.sin(t), -.052 * s * math.cos(t)) if 0 < t < math.pi else (0, -.052 * s * math.cos(t)) for t in np.linspace(0, math.pi, 11)], 22, 0), 'steel' if i % 3 else 'dull', B, move(*c)); m.part(hoop(.012, .005, 12, 6), 'steel', B, move(*(c + (0, 0, .058 * s))) @ turn('X', 90))
        g = [np.array((math.cos(t * 2.39996) * math.sqrt(1 - (1 - (2 * t + 1) / 17) ** 2), math.sin(t * 2.39996) * math.sqrt(1 - (1 - (2 * t + 1) / 17) ** 2), 1 - (2 * t + 1) / 17)) for t in range(17)]
        for t, d in enumerate(g):
            if d[2] > .86 or q.random() < .05: continue
            h = .040 * q.uniform(.75, 1.1); m.part(turned([(.0115, 0), (.0100, .006), (.0015, h), (0, h + .002)], 6, 0), 'steel', B, frame(c + d * .048 * s, c + d, (0, 1, .1) if abs(d[1]) < .9 else (1, 0, 0)), dense=.7)
def link_(w, h, r):
    """One oval link of a chain, in the XY plane."""
    a = np.linspace(0, 2 * np.pi, 13); c = np.arange(6) * np.pi / 3; P = np.array([[((w + r * math.cos(q)) * math.cos(t), (h + r * math.cos(q)) * math.sin(t), r * math.sin(q)) for q in c] for t in a]); f, uv = strips(P, True); return (P.reshape(-1, 3), *outward(P.reshape(-1, 3), f, uv))

def make():
    m = Machine('tank_robot', .0014); house(m); dome(m); arms(m); drum(m); m.now = 'lower'; hull(m); [(running(m, k), guard(m, k)) for k in 'lr']; return m
def rolling(t, left, right):
    w = {}
    for k, n in (('l', left), ('r', right)):
        for i, (y, z, r) in enumerate(WHEELS): a = math.degrees(n * TR[k].p / (r + .03)); u = 72 if i == 0 else 60; w[f'wheel_{k}{i}'] = (round(a / u) * u * t, 0, 0)
    return together(TR['l'].moves(left, t), TR['r'].moves(right, t), (w, {}))
def hung(drum_, k, sway, lift=0.):
    """The roller turned by drum_ degrees; chains hang by their own weight at k 0 and stand straight out at k 1. lift: how the arms are turned."""
    T = {'drum': (drum_ - lift, 0, 0)}
    for i, (x, a, L) in enumerate(CH): T[f'chain_{i}'] = (-drum_ + (drum_ - a) * k + sway(i), 0, .3 * sway(i + 3)) if k < 1 else (-a + sway(i), 0, 0); T[f'ball_{i}'] = (.8 * sway(i + 1), 0, 0)
    return T
def moves(mv, objs):
    def idle(t): return {**hung(0, 0, lambda i: 3.5 * wave(t, 1 + i % 2, .13 * i), 1.2 * wave(t)), 'arms': (1.2 * wave(t), 0, 0), 'dome': (0, 0, key(t, (0, 0), (.10, 0), (.32, 55), (.46, 55), (.74, -48), (.88, -48), (1, 0))), H: (.25 * wave(t, 6), .2 * wave(t, 5), 0)}, {H: (0, 0, .002 * wave(t, 8))}, None
    mv.clip('idle', 150, idle)
    n = 8
    def walk(t): T, S = rolling(t, n, n); b = 1.5 * wave(t, 2, .2); return {**T, **hung(0, 0, lambda i: 9 * wave(t, 1 + i % 2, .17 * i), b), 'arms': (b, 0, 0), 'dome': (0, 0, 2.5 * wave(t)), H: (.7 * wave(t, 2), .5 * wave(t), 0)}, {**S, H: (0, 0, .006 * wave(t, 2, .3))}, None
    mv.clip('walk', int(round(TR['l'].p * n / 1.4 * 30)), walk)
    def turning(t): T, S = rolling(t, -6, 6); return {**T, **hung(0, 0, lambda i: 7 * wave(t, 1, .17 * i)), 'dome': (0, 0, 6), H: (0, .8 * wave(t, 2), 0)}, {**S, H: (0, 0, .004 * wave(t, 3))}, None
    mv.clip('turn', 24, turning)
    # the roller spins up, the chains stand out, the arms come down on what is in front
    def attack(t):
        d = 360 * 6 * key(t, (0, 0), (.14, .03), (.30, .16), (.78, .84), (.92, .985), (1, 1)); k = key(t, (0, 0), (.08, 0), (.26, 1), (.80, 1), (.97, 0), (1, 0)); a = key(t, (0, 0), (.26, -20), (.42, 17), (.52, 11), (.62, 19), (.74, 13), (1, 0)); return {**hung(d, k, lambda i: (1 - k) * 0 + 7 * k * wave(t, 5, .21 * i), a * (1 - k)), 'arms': (a, 0, 0), 'dome': (0, 0, 0), H: (1.2 * key(t, (0, 0), (.36, -1), (.44, 1), (.56, 0), (1, 0)), .4 * k * wave(t, 9), 0)}, {H: (0, .012 * k * wave(t, 11), 0)}, None
    mv.clip('attack', 60, attack)
    def hit(t): k = key(t, (0, 0), (.16, 1), (.44, -.35), (.7, .12), (1, 0)); return {**hung(0, 0, lambda i: 22 * key(t, (0, 0), (.3, 1), (.6, -.6), (.85, .25), (1, 0)) * (.7 + .06 * i), -5 * k), 'arms': (-5 * k, 0, 0), 'dome': (-3 * k, 0, 18 * k), H: (-2.2 * k, 1.4 * k, 0)}, {H: (0, .05 * k, .01 * abs(k))}, None
    mv.clip('hit', 18, hit)
    # the dome is blown off its ring and lies beside the house, the arms drop, one breaks at the shaft and lets the roller fall askew
    def death(t):
        j = key(t, (0, 0), (.10, 1), (.22, -.4), (.34, .15), (.42, 0), (1, 0)); a = key(t, (0, 0), (.16, 0), (.44, 1), (.52, .93), (.60, 1), (1, 1)); o = key(t, (0, 0), (.08, 0), (.50, 1), (1, 1)); up = math.sin(math.pi * o); b = key(t, (0, 0), (.40, 0), (.62, 1), (1, 1))
        return {**hung(0, 0, lambda i: 14 * (1 - b) * wave(t, 4, .2 * i) + (a > .5) * 60 * b * (1 if i % 2 else -1), 28 * a), 'arms': (28 * a, 0, 0), 'arm_r': (4 * b, 0, -13 * b), 'dome': (34 * o + 24 * up, 58 * o, 70 * o), H: (-3 * j, 2.5 * j - 2.5 * b, 0)}, {H: (0, .04 * j, .02 * abs(j)), 'dome': (.34 * o, .10 * o, -.20 * o + .75 * up), 'drum': (0, 0, -.05 * b)}, None
    mv.clip('death', 60, death)
if __name__ == '__main__':
    what = (sys.argv[sys.argv.index('--') + 1:] or ['clay'])[0]; J = joints()
    finish(make(), 'tank_robot', J, {}, moves, EXTRA, (0, -45, -90), None, (0, -.45, .95), 3.5, tuple(b for b in J if b.startswith('track_')) + (H, 'dome', 'arms', 'arm_r', 'drum'), .45, .36, what=what, muzzle=('hips', (-.303, -.06, 1.225)), eye=((0, -.45, .85), 38, 6.6, 1.95, 48))
