"""The load lifter: a silver torso that turns on a rubber neck over a copper hull with two triangular tracks; each arm ends in a long fluted spike,
and a flat sensor sits on a thin crooked neck over its left shoulder. Faces -Y, its left is +X."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from metal import *
import metal; metal.FINE = .60
mix = lambda a, b, t: a + (b - a) * t
EXTRA = {'rose': dict(kind='metal', tone='8a5943', alt='4a2c20', bright='e2b596', rough=.30, rust=.45, rot='28150e'), 'sand': dict(kind='metal', tone='a88467', alt='6a4a35', bright='efcfae', rough=.30, rust=.42, rot='36200f'), 'bark': dict(kind='metal', tone='58372a', alt='33201a', bright='a87c64', rough=.42, rust=.60, rot='21120c'), 'moss': dict(kind='metal', tone='62645a', alt='3b3d35', bright='b0b2a4', rough=.42, rust=.50, rot='2b2417'), 'silver': dict(kind='metal', tone='adaca0', alt='706f64', bright='f0efe4', rough=.27, rust=.32, rot='4a4230'),
    'tread': dict(kind='metal', tone='5d5d57', alt='34342f', bright='c4c4ba', rough=.46, rust=.55, rot='2a2118'), 'lamp': dict(tone='fff6e4', glow=1.3, dark='9a968c'), 'lens': dict(tone='ff3a20', glow=2.6, dark='4a0806'), 'amber': dict(kind='metal', tone='c79a2c', alt='7c5a16', bright='f6da80', rough=.30, rust=.25, rot='3a2a10')}
H, TO = 'hips', 'torso'
WHEELS = [(-.520, .185, .125), (.520, .185, .125), (-.115, .855, .062), (.115, .855, .062)]; TR = {'l': Track('track_l', .505, .400, WHEELS, .100, .030), 'r': Track('track_r', -.505, .400, WHEELS, .100, .030)}
SH = lambda x: np.array((x * .575, .0, 1.730)); EL = lambda x: np.array((x * .690, -.020, 1.335)); WR = lambda x: np.array((x * .800, -.800, .930)); TIP = lambda x: np.array((x * (1.02 if x > 0 else .985), -1.93 if x > 0 else -1.86, .42))
def joints():
    j = {H: (None, (0, 0, .70)), TO: (H, (0, 0, 1.30)), 'neck': (TO, (.350, .06, 2.07)), 'head': ('neck', (.350, -.03, 2.325))}
    for k, x in (('l', 1), ('r', -1)): j['arm_' + k] = (TO, SH(x)); j['fore_' + k] = ('arm_' + k, EL(x)); j['spike_' + k] = ('fore_' + k, WR(x)); j['wheel_' + k] = (H, (x * .505, 0, .345)); j['front_' + k] = (H, (x * .505, -.52, .185)); j['rear_' + k] = (H, (x * .505, .52, .185))
    for t in TR.values(): j |= t.joints()
    return j

def link(m, bone, M, i):
    w = .400; p = TR['l'].p; m.part(block(w * .985, p * .86, .018, 0), 'tread', bone, M @ move(0, 0, -.006), dense=.6); odd = i % 2
    for j, x in enumerate((-.150, -.050, .050, .150)):
        if (i, j, bone[6]) in ((7, 2, 'l'), (19, 0, 'r'), (20, 0, 'r')): continue          # pads that have come off
        m.part(block(.074, p * (.46 if (j + odd) % 2 else .34), .026, .006, (.80, .72)), 'tread', bone, M @ move(x, (.012 if (j + odd) % 2 else -.014), .013), dense=.55)
    m.part(turned([(0, -w / 2 - .006), (.012, -w / 2 - .006), (.012, w / 2 + .006), (0, w / 2 + .006)], 8, 0), 'iron', bone, M @ move(0, p * .5, -.006) @ turn('Y', 90), dense=.5); m.part(block(.030, p * .55, .040, 0, (.6, .6)), 'iron', bone, M @ move(0, 0, -.034) @ turn('X', 180), dense=.4)

def undercarriage(m, k):
    x = 1 if k == 'l' else -1; X = x * .505; TR[k].build(m, link); out = lambda y, z, d=0.: frame((X + x * d, y, z), (X + x * 9, y, z), (0, 0, 1)); r = np.random.default_rng(5 + x)
    # frame plates between the runs of the belt, with holes and a big bearing
    q = [(-.52, .09), (.52, .09), (.58, .20), (.20, .82), (-.20, .82), (-.58, .20)]
    for d in (-.150, .118): m.part(slab([(-b * x if False else b, c) for b, c in q], .020, .004), 'bark', H, move(X + x * d, 0, 0) @ turn('Z', 90))
    m.part(slab([(-.17, .10), (.17, .10), (.25, .30), (.10, .70), (-.10, .70), (-.25, .30)], .030, .006), 'iron', H, move(X + x * .140, 0, 0) @ turn('Z', 90))
    [m.bolt((X + x * .156, y, z), (x, 0, 0), H, .012, head='hex') for y, z in ((-.13, .60), (.12, .62), (-.02, .66), (-.20, .33), (.21, .31))]
    # the big hub, polished by its own dust, five holes round it
    B = 'wheel_' + k; F = out(0, .345); m.part(turned([(0, -.17), (.235, -.17), (.262, -.160), (.268, -.10), (.268, .150), (.262, .172), (.250, .182), (.232, .180), (.222, .166), (.216, .128), (.140, .118), (.120, .150), (.095, .170), (.090, .186), (.060, .192), (.056, .204), (.020, .206), (0, .206)], 60, .004), 'moss', B, F)
    for i in range(6): t = math.radians(60 * i); m.part(turned([(.034, .116), (.040, .134), (.030, .137), (.027, .122)], 18, .002), 'iron', B, F @ move(.178 * math.cos(t), .178 * math.sin(t), 0)); m.part(turned([(0, .118), (.029, .118), (.029, .1235), (0, .1235)], 14, .001), 'inside', B, F @ move(.178 * math.cos(t), .178 * math.sin(t), 0)); (i, k) != (4, 'l') and m.bolt((.076 * math.cos(t + .5), .076 * math.sin(t + .5), .1875), (0, 0, 1), B, .010, ('bolt', 'steel', 'bolt', 'brass', 'bolt', 'bolt')[i], F, head='hex')
    m.part(hoop(.240, .0060, 52, 6), 'silver', B, F @ move(0, 0, .182)); m.part(turned([(0, .20), (.013, .20), (.013, .232), (0, .234)], 10, .002), 'brass', B, F)
    for n, y in (('front_', -.52), ('rear_', .52)):
        F = out(y, .185); m.part(turned([(0, -.16), (.112, -.16), (.125, -.150), (.125, .140), (.116, .156), (.100, .158), (.092, .140), (.056, .134), (.048, .166), (.030, .174), (0, .176)], 40, .004), 'tread', n + k, F); [m.part(turned([(0, .13), (.013, .13), (.013, .1405), (0, .1405)], 10, .001), 'inside', n + k, F @ move(.074 * math.cos(t), .074 * math.sin(t), 0)) for t in np.radians(np.arange(0, 360, 60))]
    for y in (-.115, .115): m.part(turned([(0, -.17), (.052, -.17), (.062, -.16), (.062, .15), (.054, .162), (.022, .166), (.018, .180), (0, .180)], 26, .003), 'iron', H, out(y, .855))
    for y, z, R_ in ((-.300, .52, .070), (.295, .53, .070)): m.part(turned([(0, -.13), (R_ * .8, -.13), (R_, -.12), (R_, .120), (R_ * .85, .140), (.030, .146), (.026, .165), (0, .167)], 30, .003), 'tread', H, out(y, z))
    for y in (-.23, .02, .25): m.part(turned([(0, -.15), (.048, -.15), (.058, -.14), (.058, .13), (.048, .144), (0, .146)], 24, .003), 'tread', H, out(y, .092))
    m.piston((X + x * .172, -.17, .60), (X + x * .172, -.42, .30), .018, H, sleeve='brass' if x > 0 else 'iron'); m.part(pipe([(X + x * .165, .16, .60), (X + x * .182, .26, .52), (X + x * .180, .33, .38), (X + x * .165, .42, .28)], .012, 9, None, 24, .22), 'rubber', H)

def fender(m, k):
    """The copper cover over the track: a long slope behind, a flat top, a short lip in front."""
    x = 1 if k == 'l' else -1; X = x * .505; W = .440; s = 7 + x; C = (X, .1, .7); r = np.random.default_rng(s)
    line = [(X, .640, .450), (X, .600, .515), (X, .290, 1.035), (X, .230, 1.075), (X, -.235, 1.075), (X, -.400, .935), (X, -.480, .800)]
    def drawn(c):
        w, h = c.wide, c.high; rim(c, .008, .0028); [seam(c, [(0, h * y), (w, h * y)], .0026, .0045) for y in (.115, .515, .885)]; [seam(c, [(w * q, h * .115), (w * q, h * .515)], .0024, .0042) for q in (.16, .84)]
        panel(c, [(w * .22, h * .15), (w * .78, h * .15), (w * .78, h * .48), (w * .22, h * .48)], .0045); slots(c, w * .50, h * .175, .13, .012, 1, .008); panel(c, [(w * .36, h * .25), (w * .64, h * .25), (w * .64, h * .36), (w * .36, h * .36)], -.0055); slots(c, w * .50, h * .43, .20, .010, 4, .007)
        rivets(c, (.022, h * .075), (w - .022, h * .075), .05, r=.007, high=.0035); rivets(c, (.022, h * .54), (w - .022, h * .54), .055, r=.0065); rivets(c, (.022, h * .86), (w - .022, h * .86), .055, r=.0065); panel(c, [(w * .20, h * .60), (w * .80, h * .60), (w * .80, h * .80), (w * .20, h * .80)], .0035); screws(c, [(w * .24, h * .62), (w * .76, h * .62), (w * .76, h * .78), (w * .24, h * .78)][: 4 if x > 0 else 3], .006)
        for _ in range(6): dent(c, w * r.uniform(.05, .95), h * r.uniform(.05, .95), r.uniform(.03, .075), r.uniform(.008, .022))
        if x > 0: weld(c, [(w * .10, h * .60), (w * .16, h * .70), (w * .08, h * .82)]); stencil(c, '08', w * .30, h * .655, .085)
        else: hole(c, w * .70, h * .45, .009); hole(c, w * .76, h * .47, .008); hole(c, w * .66, h * .57, .008); weld(c, [(w * .22, h * .06), (w * .5, h * .09), (w * .78, h * .05)])
    g = folded(m, line, (W, 0, 0), 'sand', H, drawn, s, .030, None, 46, 20, .012, centre=C, px=.0014)
    # cheeks close it to the outside and the inside
    for d, q in ((x * W / 2, 'rose'), (-x * W / 2, 'bark')):
        P = np.array([(y, z) for _, y, z in line]); m.sheet(lambda t, s, d=d: (lambda p, n: np.stack([np.full(np.shape(t), X + d * (1.0 - .012 * t)), p[..., 1] - n[..., 0] * t * .062, p[..., 2] - n[..., 1] * t * .062], -1))(bent(line, .03)[0](s), np.stack([np.interp(s, [0, .1, .5, .58, .9, 1], [.86, .86, .86, 0, 0, -.6]), np.interp(s, [0, .1, .5, .58, .9, 1], [.51, .51, .51, 1, 1, .8])], -1)), q, H, 6, 44, m.chart(.064, 1.5, lambda c: (rim(c, .006, .0022), rivets(c, (.03, c.high * .5), (c.wide - .03, c.high * .5), .07, r=.0065)), s + 20), .008, centre=C)
    # things bolted on it: a box with a latch and a handle on the slope, a lifting eye, a silver dome on top
    M = frame((X, .47, .755), (X, .47 + .86, .755 + .51), (0, 0, 1)); m.part(round_box(.090, .120, .050, .010), 'moss', H, M @ move(0, -.012, .010)); m.part(round_box(.060, .040, .066, .006), 'iron', H, M @ move(0, .030, .010)); m.part(pipe([(-.060, .130, .012), (-.060, .130, .052), (.060, .130, .052), (.060, .130, .012)], .0085, 8, 18), 'silver', H, M); m.part(turned([(0, 0), (.040, 0), (.044, .008), (.038, .032), (.022, .046), (0, .050)], 26, .003), 'silver', H, move(X - x * .02, .17, 1.074)); m.part(round_box(.130, .160, .040, .012), 'rose', H, move(X, -.06, 1.085)); m.part(round_box(.080, .060, .030, .007), 'iron', H, move(X, -.07, 1.108)); m.part(hoop(.030, .008, 20, 7), 'steel', H, move(X + x * .12, -.16, 1.095) @ turn('Y', 90))
    for y, z in ((.625, .470), (.33, .97)): m.part(slab([(-.03, -.02), (.03, -.02), (.02, .03), (-.02, .03)], .02, .003), 'iron', H, move(X + x * .222, y, z) @ turn('Z', 90))

def hull(m):
    r = np.random.default_rng(3); w = .580; C = (0, 0, .6)
    m.part(round_box(w * .96, 1.02, .16, .02), 'bark', H, move(0, 0, .215)); m.part(round_box(w * .93, .92, .56, .02), 'iron', H, move(0, .0, .55))
    # front: two tall doors, a sloping board with three lamps
    for x in (1, -1):
        def door(c, x=x): a, h = c.wide, c.high; rim(c, .009, .0035); panel(c, [(a * .12, h * .10), (a * .88, h * .10), (a * .88, h * .90), (a * .12, h * .90)], -.0035); dent(c, a * (.55 if x > 0 else .3), h * (.35 if x > 0 else .7), .07, .016); dent(c, a * .7, h * .8, .03, .007); rivets(c, (.012, .015), (a - .012, .015), .05, r=.006); rivets(c, (.012, h - .015), (a - .012, h - .015), .05, r=.006); x < 0 and weld(c, [(a * .2, h * .3), (a * .5, h * .42), (a * .45, h * .6)])
        folded(m, [(x * .138, -.545, .665), (x * .138, -.560, .45), (x * .138, -.548, .275)], (.252, 0, 0), 'sand', H, door, 30 + x, .05, None, 16, 14, .016, centre=(0, 0, .45)); [m.lathe((x * .262, -.562, z - .028), (x * .262, -.562, 2), [(0, 0), (.012, 0), (.012, .056), (0, .056)], 'iron', H, 12, .002) for z in (.33, .60)]
    m.part(pipe([(.022, -.562, .52), (.022, -.592, .52), (.022, -.592, .42), (.022, -.562, .42)], .008, 8, 16), 'steel', H); m.part(round_box(w, .05, .075, .012), 'bark', H, move(0, -.535, .225)); m.part(round_box(w, .055, .030, .008), 'rose', H, move(0, -.535, .690)); [m.bolt((q, -.562, .690), (0, -1, 0), H, .008, head='hex') for q in (-.25, -.13, .01, .12, .25)]
    def board(c): a, h = c.wide, c.high; rim(c, .009, .003); [seam(c, [(0, h * y), (a, h * y)], .002, .0035) for y in (.30, .86)]; dent(c, a * .3, h * .2, .05, .012); dent(c, a * .8, h * .75, .04, .010); rivets(c, (.03, h * .93), (a - .03, h * .93), .06, r=.006); slots(c, a * .5, h * .17, .20, .009, 3, .006)
    folded(m, [(0, -.245, .985), (0, -.300, .960), (0, -.545, .710)], (w, 0, 0), 'rose', H, board, 33, .03, None, 18, 20, .012, centre=C); n = np.array((0, -.71, .70))
    for x in (-.17, 0, .17): p = np.array((x, -.430, .822)); F = frame(p, p + n, (0, 0, 1)); m.part(round_box(.098, .092, .034, .010), 'iron', H, F @ move(0, 0, .012)); m.part(round_box(.066, .060, .020, .006), 'lamp' if x < .1 else 'steel', H, F @ move(0, 0, .026)); [m.part(round_box(.070, .0075, .012, .002), 'silver', H, F @ move(0, y, .038)) for y in (-.018, .018)]
    # rear: a pale hatch over two narrow doors, a long pipe on each side
    def back(c): a, h = c.wide, c.high; rim(c, .008, .003); panel(c, [(a * .28, h * .06), (a * .72, h * .06), (a * .72, h * .44), (a * .28, h * .44)], .005); [panel(c, [(a * q, h * .50), (a * (q + .19), h * .50), (a * (q + .19), h * .86), (a * q, h * .86)], .004) for q in (.30, .51)]; [slots(c, a * q, h * .30, .07, .010, 6, .008) for q in (.14, .86)]; dent(c, a * .62, h * .25, .07, .018); dent(c, a * .2, h * .8, .05, .012); screws(c, [(a * q, h * y) for q in (.31, .69) for y in (.09, .41)][:3], .006); rivets(c, (.02, h * .92), (a - .02, h * .92), .05, r=.006); stencil(c, '08', a * .39, h * .15, .080)
    folded(m, [(0, .27, .985), (0, .340, .950), (0, .555, .480), (0, .555, .265)], (w, 0, 0), 'rose', H, back, 34, .04, None, 26, 22, .012, centre=C)
    for x, q in ((.205, 'silver'), (-.205, 'dull')): m.part(pipe([(x, .285, .985), (x, .36, .965), (x, .575, .500), (x, .595, .300), (x, .555, .265)], .0165, 11, 34), q, H); [m.part(hoop(.021, .006, 18, 6), 'iron', H, frame(a, b, (1, 0, 0))) for a, b in (((x, .43, .815), (x, .52, .625)), ((x, .590, .37), (x, .597, .2)))]
    m.lathe((-.10, .565, .36), (-.10, .70, .33), [(0, 0), (.042, 0), (.042, .05), (.034, .058), (.030, .10), (.022, .10), (.022, .06), (0, .06)], 'iron', H, 24, .003); m.part(pipe([(.10, .560, .30), (.12, .605, .32), (.10, .612, .40), (.06, .585, .44)], .012, 9), 'copper', H)
    # deck and the ring the torso turns on
    m.part(round_box(w, .58, .040, .010), 'bark', H, move(0, .01, .975)); m.lathe((0, 0, .985), (0, 0, 3), [(0, 0), (.215, 0), (.215, .035), (.195, .045), (.190, .120), (0, .120)], 'iron', H, 52, .005); [m.bolt((.203 * math.cos(q), .203 * math.sin(q), 1.029), (0, 0, 1), H, .010, head='hex') for q in np.radians([15, 58, 95, 141, 187, 224, 268, 330])]
    m.lathe((0, 0, 1.095), (0, 0, 3), [(0, 0), (.190, 0), (.236, .022), (.252, .062), (.246, .104), (.214, .134), (.150, .140), (0, .14)], 'tread', TO, 56, .006); m.part(hoop(.250, .0055, 52, 6), 'silver', TO, move(0, 0, 1.158))
    rub = [(0, 0), (.150, 0)]
    for i in range(4): rub += [(.166 - .004 * i, .012 + .052 * i), (.166 - .004 * i, .030 + .052 * i), (.132 - .004 * i, .040 + .052 * i), (.132 - .004 * i, .050 + .052 * i)]
    m.lathe((0, 0, 1.225), (0, 0, 3), rub + [(0, .206)], 'rubber', TO, 46, .005); m.part(pipe([(.10, -.17, 1.18), (.145, -.175, 1.28), (.150, -.150, 1.40), (.12, -.13, 1.47)], .015, 10, None, 22, .2), 'rubber', TO); m.part(pipe([(-.11, .15, 1.20), (-.165, .16, 1.30), (-.15, .13, 1.44)], .011, 9), 'copper', TO); m.piston((-.13, -.14, 1.20), (-.17, -.13, 1.47), .014, TO); m.piston((.15, .13, 1.20), (.19, .12, 1.48), .014, TO, sleeve='iron')

def torso(m):
    # a bowl of silver plates, wide at the shoulders and drawn in to the neck of rubber; its front opens in a V
    L = Loft([(1.415, .150, .150, 0, 2.2), (1.48, .235, .195, 0, 2.5), (1.62, .345, .235, -.005, 3.0), (1.78, .420, .255, 0, 3.3), (1.880, .425, .255, 0, 3.3)]); C = (0, 0, 1.7)
    top = lambda deg: 1.880 - .225 * np.clip(1 - np.abs(np.mod(deg + 180, 360) - 180) / 44, 0, 1) - .10 * np.exp(-((np.mod(deg, 360) - 180) / 40) ** 2)
    f = lambda t, s: L(mix(top(s * 360), 1.415, t), s * 360)
    def plates(c):
        w, h = c.wide, c.high; rim(c, .012, .0045, left=False, right=False)
        for q in (0, 1): V = [(w * (q + e * .105), 0) for e in (1, -1)]; [seam(c, [(w * (q + e * .135), h * .02), (w * (q + e * .012), h * .74), (w * (q + e * .012), h)], .0030, .0060) for e in (1, -1)]
        [seam(c, [(w * q, 0), (w * (q + (.5 - q) * .10), h)], .0028, .0055) for q in (.21, .36, .64, .79)]; seam(c, [(w * .36, h * .52), (w * .64, h * .52)], .0026, .005); [rivets(c, (w * a, h * .12), (w * b, h * .12), .055, r=.008, high=.004) for a, b in ((.23, .345), (.38, .62), (.655, .775))]; [rivets(c, (w * a, h * .88), (w * b, h * .88), .05, r=.007, high=.0035) for a, b in ((.04, .20), (.24, .46), (.56, .74), (.8, .96))]; slots(c, w * .285, h * .5, .10, .012, 5, .009); slots(c, w * .715, h * .5, .10, .012, 5, .009)
        dent(c, w * .13, h * .45, .075, .022); dent(c, w * .42, h * .3, .05, .013); dent(c, w * .90, h * .4, .045, .012); dent(c, w * .68, h * .8, .06, .014); weld(c, [(w * .87, h * .2), (w * .92, h * .5), (w * .89, h * .75)], .006, .003); hole(c, w * .16, h * .26, .010); panel(c, [(w * .45, h * .60), (w * .55, h * .60), (w * .55, h * .74), (w * .45, h * .74)], .004)
    m.sheet(f, 'silver', TO, 30, 84, m.chart(.56, 2.15, plates, 41, .0014), .012, True, C); m.trim(f, 'top', .010, 'steel', TO, n=110, centre=C); m.part(round_box(.060, .016, .045, .006), 'copper', TO, move(0, .243, 1.60))
    # what is in the bowl: a dark well with pipes, seen through the V
    m.lathe((0, 0, 1.56), (0, 0, 3), [(0, 0), (.24, 0), (.25, .10), (.20, .20), (.165, .26), (.160, .36), (0, .36)], 'iron', TO, 40, .008)
    for a, q, rr in ((-24, 'rubber', .020), (-8, 'copper', .012), (7, 'iron', .017), (22, 'rubber', .015), (168, 'rubber', .018), (190, 'brass', .011)): t = math.radians(a); d = lambda R, z: (R * math.sin(t), -R * math.cos(t) * .92, z); m.part(pipe([d(.225, 1.62), d(.252, 1.70), d(.235, 1.80), d(.17, 1.88)], rr, 9, None, 14 if q == 'rubber' else 0, .2), q, TO)
    # the cap: a silver dome with a copper lid on it
    m.lathe((0, 0, 1.885), (0, 0, 3), [(0, 0), (.185, 0), (.206, .012), (.210, .030), (.200, .042), (.188, .046), (0, .046)], 'silver', TO, 52, .004)
    def dome(t, s): a = mix(20, 90, t); d = s * 2 * np.pi; return np.stack([.198 * np.sin(np.radians(a)) * np.sin(d), -.198 * np.sin(np.radians(a)) * np.cos(d), 1.925 + .128 * np.cos(np.radians(a))], -1)
    m.sheet(dome, 'silver', TO, 18, 52, m.chart(.23, 1.2, lambda c: (rim(c, .008, .003, left=False, right=False), [seam(c, [(c.wide * q, c.high * .2), (c.wide * q, c.high)], .002, .0035) for q in (.09, .34, .60, .84)], rivets(c, (0, c.high * .84), (c.wide, c.high * .84), .055, r=.006), dent(c, c.wide * .22, c.high * .55, .055, .017), dent(c, c.wide * .7, c.high * .5, .035, .010), weld(c, [(c.wide * .45, c.high * .3), (c.wide * .47, c.high * .75)])), 42), .008, True, (0, 0, 1.9))
    m.lathe((0, 0, 2.030), (0, 0, 3), [(0, 0), (.098, 0), (.104, .008), (.104, .026), (.092, .036), (.070, .040), (0, .042)], 'rose', TO, 40, .004); [m.bolt((.084 * math.cos(q), .084 * math.sin(q), 2.066), (0, 0, 1), TO, .0065, ('bolt', 'brass')[i == 2]) for i, q in enumerate(np.radians([10, 80, 155, 215, 290]))]; [m.bolt((.206 * math.cos(q), .206 * math.sin(q), 1.915), (math.cos(q), math.sin(q), 0), TO, .009, 'amber' if i in (1, 4) else 'bolt') for i, q in enumerate(np.radians([-90, -35, 20, 80, 140, 200, 250]))]
    # copper guards over the shoulders, falling down behind in long ribs
    for x in (1, -1):
        def guard(c, x=x):
            w, h = c.wide, c.high; rim(c, .009, .003); [groove(c, np.abs(c.x - w * q) - .004, .0055, .0022) if False else seam(c, [(w * q, h * .06), (w * q, h * .52)], .0045, .007) for q in (.20, .35, .50, .65, .80)]; seam(c, [(0, h * .56), (w, h * .56)], .0026, .005); panel(c, [(w * .24, h * .64), (w * .76, h * .64), (w * .76, h * .86), (w * .24, h * .86)], .0045); rivets(c, (.02, h * .60), (w - .02, h * .60), .05, r=.0065); rivets(c, (.02, h * .95), (w - .02, h * .95), .05, r=.0065); dent(c, w * (.7 if x > 0 else .3), h * (.3 if x > 0 else .75), .06, .020); dent(c, w * .4, h * .5, .035, .010); x < 0 and (hole(c, w * .62, h * .70, .009), weld(c, [(w * .1, h * .2), (w * .3, h * .26), (w * .5, h * .19)]))
        folded(m, [(x * .350, .345, 1.600), (x * .350, .325, 1.690), (x * .350, .170, 1.985), (x * .350, .110, 2.025), (x * .350, -.130, 2.025), (x * .350, -.205, 1.955), (x * .350, -.225, 1.885)], (.200 if x > 0 else .206, 0, 0), 'sand' if x > 0 else 'rose', TO, guard, 50 + x, .03, None, 34, 16, .014, centre=(x * .35, 0, 1.7)); m.part(round_box(.150, .36, .24, .03), 'iron', TO, move(x * .350, .02, 1.865)); m.part(round_box(.176, .012, .10, .004), 'moss', TO, move(x * .35, -.196, 1.90) @ turn('X', 14))
        m.lathe((x * .40, 0, 1.745), (x * 2, 0, 1.735), [(0, 0), (.115, 0), (.120, .014), (.120, .050), (.105, .062), (0, .062)], 'iron', TO, 36, .004)
        if x > 0: m.part(turned([(0, 0), (.036, 0), (.040, .010), (.030, .030), (.022, .034), (0, .034)], 24, .003), 'silver', TO, move(.350, .06, 2.030))
        else: m.part(turned([(0, 0), (.030, 0), (.034, .010), (.026, .036), (0, .044)], 24, .003), 'silver', TO, move(-.350, .10, 2.026)); m.part(turned([(0, 0), (.016, 0), (.016, .020), (.007, .026), (.006, .11), (0, .11)], 10, .001), 'bolt', TO, move(-.31, -.05, 2.03) @ turn('Y', -12))

def head(m):
    """A flat sensor on a thin bar bent like a spring."""
    m.part(pipe([(.350, .060, 2.060), (.350, .075, 2.110), (.350, .150, 2.175), (.350, .155, 2.205), (.350, .02, 2.255), (.350, -.03, 2.300)], .0145, 10, 40), 'dull', 'neck'); m.part(pipe([(.368, .075, 2.070), (.374, .165, 2.165), (.372, .17, 2.215), (.366, .03, 2.275), (.36, .04, 2.31)], .0075, 8, 34, 0), 'rubber', 'neck'); m.lathe((.32, .152, 2.19), (.4, .152, 2.19), [(0, 0), (.022, 0), (.022, .06), (0, .06)], 'iron', 'neck', 16, .003)
    B = move(.350, -.060, 2.375) @ turn('X', 5) @ turn('Z', 6); q = [(-.105, -.150), (-.060, -.185), (.060, -.185), (.105, -.150), (.115, .09), (.075, .150), (-.075, .150), (-.115, .09)]
    m.part(put_(slab([(a, -b) for a, b in q], .058, .010), turn('X', 90)), 'bark', 'head', B)
    def lid(t, s): y = mix(-.180, .146, t); w = np.interp(y, [-.185, -.150, .09, .150], [.062, .105, .115, .076]) - .004; return np.stack([(s - .5) * 2 * w, y, .034 + .022 * np.cos((s - .5) * np.pi) * np.sin(np.pi * np.clip(t, .02, .98)) ** .5], -1)
    m.sheet(lid, 'rose', 'head', 18, 16, m.chart(.33, .22, lambda c: (rim(c, .006, .0022), panel(c, [(c.wide * .25, c.high * .30), (c.wide * .75, c.high * .30), (c.wide * .70, c.high * .66), (c.wide * .30, c.high * .66)], .0035), slots(c, c.wide * .5, c.high * .80, .09, .007, 3, .006), dent(c, c.wide * .75, c.high * .5, .03, .009), screws(c, [(c.wide * .28, c.high * .33), (c.wide * .72, c.high * .33), (c.wide * .32, c.high * .63)])), 60, .0008), .008, centre=(0, 0, -.05), at=B); [m.part(turned([(0, 0), (.017, 0), (.017, .012), (.010, .018), (0, .018)], 14, .002), 'silver', 'head', B @ move(a, b, .052)) for a, b in ((-.045, -.095), (.05, -.10))]
    E = B @ frame((.030, -.175, .0), (.030, -1, .0), (0, 0, 1)); m.part(turned([(0, 0), (.028, 0), (.030, .008), (.030, .046), (.024, .052), (.020, .044), (0, .042)], 26, .002), 'silver', 'head', E); m.part(turned([(0, .040), (.020, .040), (.014, .052), (0, .055)], 18, 0), 'lens', 'head', E); E = B @ frame((-.045, -.175, -.004), (-.045, -1, -.004), (0, 0, 1)); m.part(turned([(0, 0), (.019, 0), (.019, .028), (.013, .030), (.012, .020), (0, .020)], 18, .002), 'iron', 'head', E); m.part(round_box(.05, .06, .03, .006), 'iron', 'head', B @ move(0, .06, -.040))

def arm(m, k):
    x = 1 if k == 'l' else -1; S, E, W, T = SH(x), EL(x), WR(x), TIP(x); A, F, P = 'arm_' + k, 'fore_' + k, 'spike_' + k; sd = 70 + 9 * x; r = np.random.default_rng(sd); out = lambda p, d=0.: frame(p + (x * d, 0, 0), p + (x * 9, 0, 0), (0, 0, 1))
    # shoulder ball of silver, split by a dark band, a copper cap at its side
    def ball_(t, s): a = np.radians(mix(14, 166, t)); d = s * 2 * np.pi; R_ = .134; return np.stack([-R_ * np.cos(a), R_ * np.sin(a) * np.sin(d) , R_ * np.sin(a) * np.cos(d)], -1) + S
    m.sheet(ball_, 'silver', A, 24, 44, m.chart(.36, .84, lambda c: (seam(c, [(0, c.high * .5), (c.wide, c.high * .5)], .0035, .006), seam(c, [(0, c.high * .24), (c.wide, c.high * .24)], .0022, .004), rivets(c, (0, c.high * .56), (c.wide, c.high * .56), .06, r=.007), [dent(c, c.wide * r.uniform(.05, .95), c.high * r.uniform(.2, .8), r.uniform(.03, .06), r.uniform(.008, .018)) for _ in range(4)]), sd), .010, True, S); m.lathe(S - (x * .125, 0, 0), S + (x, 0, 0), [(0, 0), (.062, 0), (.062, .252), (.048, .262), (0, .262)], 'iron', A, 30, .004); m.part(turned([(0, .120), (.060, .120), (.064, .134), (.054, .146), (.030, .150), (0, .150)], 28, .003), 'rose', A, out(S)); m.part(round_box(.018, .050, .012, .003), 'amber', A, out(S, .150))
    # upper arm: a silver sleeve with dark works at its inner side
    U = frame(S, E, (0, -1, 0)); L = np.linalg.norm(E - S); m.lathe(S, E, [(0, .05), (.052, .05), (.052, .16), (.062, .17), (.062, .24), (.046, .25), (.046, L), (0, L)], 'iron', A, 24, .003)
    m.sheet(lambda t, s: (lambda d, w, h: np.stack([w * np.sign(np.sin(d)) * np.abs(np.sin(d)) ** .75, -h * np.sign(np.cos(d)) * np.abs(np.cos(d)) ** .75, mix(.085, L - .085, t)], -1))(np.radians(mix(-150, 150, s) + (45 if x > 0 else -45)), np.interp(t, [0, .3, .8, 1], [.108, .106, .088, .070]), np.interp(t, [0, .3, .8, 1], [.108, .104, .090, .072])), 'silver' if x > 0 else 'dull', A, 16, 34, m.chart(L - .17, .56, lambda c: (rim(c, .008, .003), seam(c, [(0, c.high * .62), (c.wide, c.high * .62)], .0024, .0045), rivets(c, (.02, c.high * .72), (c.wide - .02, c.high * .72), .045, r=.006), dent(c, c.wide * .4, c.high * .4, .05, .014), panel(c, [(c.wide * .55, c.high * .12), (c.wide * .8, c.high * .12), (c.wide * .8, c.high * .5), (c.wide * .55, c.high * .5)], .004)), sd + 1), .010, centre=(0, 0, L / 2), at=U)
    m.piston((-.074 * x, .050, .10), (-.060 * x, .055, L - .02), .015, A, at=U, sleeve='brass')
    # elbow: a dark drum with a yellow slot
    m.part(turned([(0, -.082), (.060, -.082), (.070, -.070), (.070, .070), (.060, .082), (.044, .084), (.040, .096), (0, .097)], 34, .004), 'iron', F, out(E)); m.part(round_box(.018, .062, .014, .004), 'amber', F, out(E, .098) @ turn('Z', 25)); m.part(hoop(.070, .006, 34, 6), 'silver', F, out(E, .040)); m.part(hoop(.070, .006, 34, 6), 'silver', F, out(E, -.040))
    # forearm: a long six-sided copper case, ribbed on top, bellied below
    Q = frame(E, W, (0, 0, -1)); N = np.linalg.norm(W - E); m.lathe(E, W, [(0, .04), (.042, .04), (.046, .10), (.040, .12), (.040, .17), (0, .17)], 'iron', F, 20, .003)
    def case(t, s, o=0.):
        d = s * 2 * np.pi; w = np.interp(t, [0, .10, .30, .78, .93, 1], [.055, .086, .104, .108, .088, .050]) + o; up = np.interp(t, [0, .1, .3, .8, 1], [.050, .074, .084, .078, .046]) + o; dn = np.interp(t, [0, .1, .45, .80, .93, 1], [.050, .074, .104, .132, .104, .048]) + o; six = np.cos(np.pi / 6) / np.cos(np.mod(d, np.pi / 3) - np.pi / 6); q = .85 * six + .15; return np.stack([w * q * np.cos(d), np.where(np.sin(d) > 0, up, dn) * q * np.sin(d) * 1.08, mix(.125, N - .055, t)], -1)
    def cased(c):
        w, h = c.wide, c.high; rim(c, .008, .003, left=False, right=False); [seam(c, [(w * q, h * .14), (w * q, h * .80)], .0050, .0075) for q in (.185, .215, .25, .285, .315)]; [seam(c, [(0, h * y), (w, h * y)], .0025, .0048) for y in (.10, .86)]; [seam(c, [(w * q, h * .10), (w * q, h * .86)], .0022, .004) for q in (.0, .5, .667, .833)]; rivets(c, (0, h * .06), (w, h * .06), .045, r=.0062); rivets(c, (0, h * .92), (w, h * .92), .045, r=.0062)
        panel(c, [(w * .36, h * .22), (w * .47, h * .22), (w * .47, h * .70), (w * .36, h * .70)], .0045); panel(c, [(w * .03, h * .25), (w * .14, h * .25), (w * .14, h * .60), (w * .03, h * .60)], -.005); slots(c, w * .085, h * .42, .055, .010, 6, .008); [dent(c, w * r.uniform(.05, .95), h * r.uniform(.1, .9), r.uniform(.03, .065), r.uniform(.009, .022)) for _ in range(5)]
        if x < 0: weld(c, [(w * .40, h * .30), (w * .55, h * .42), (w * .48, h * .66)], .006, .003); hole(c, w * .60, h * .3, .009)
    m.sheet(case, 'sand' if x > 0 else 'rose', F, 34, 54, m.chart(N - .16, .66, cased, sd + 2), .012, True, (0, 0, N / 2), Q)
    if x < 0: m.sheet(lambda t, s: case(mix(.52, .76, t), mix(.30, .47, s) + .01 * t, .010), 'moss', F, 12, 14, m.chart(.18, .12, lambda c: ([rivet(c, a, b, .0075, .004) for a, b in ((.014, .016), (.104, .014), (.106, .164), (.016, .166), (.013, .09))], weld(c, [(.005, .005), (c.wide - .005, .005), (c.wide - .005, c.high - .005), (.005, c.high - .005)], .005, .003, True)), sd + 3), .008, centre=(0, 0, N * .6), at=Q)
    m.piston((-.050, .098, .150), (-.030, .070, N - .010), .015, F, at=Q, sleeve='iron'); m.part(pipe([E + (0, .07, .02), E + (x * .02, .09, -.07), put(Q, np.array((.03, -.115, .20))), put(Q, np.array((.03, -.125, .36)))], .016, 10, None, 26, .2), 'rubber', F)
    # wrist: silver collar, a copper cross bar, and the spike in its chuck
    V = frame(W, T, (0, 0, -1)); R_ = np.linalg.norm(T - W); m.part(turned([(0, -.070), (.036, -.070), (.036, -.020), (.050, -.012), (.054, .004), (.050, .022), (.036, .030), (.036, .054), (.056, .062), (.060, .080), (.052, .096), (0, .096)], 32, .003), 'silver', P, V); m.part(round_box(.235 if x > 0 else .222, .034, .034, .008), 'rose', P, V @ move(0, 0, .040)); [m.part(turned([(0, 0), (.022, 0), (.022, .016), (.012, .022), (0, .022)], 14, .002), 'steel', P, V @ move(a * .116, 0, .040) @ turn('Y', 90 * a)) for a in (1, -1)]; [m.bolt((.054 * math.cos(q), .054 * math.sin(q), .078), (math.cos(q), math.sin(q), 0), P, .007, at=V, head='hex') for q in np.radians([30, 120, 210, 300])]
    # long flutes, a point; one of the two has lost its tip and been struck sideways
    def cut(t): a = np.arange(16) * 2 * np.pi / 16; q = 1 - .20 * (np.arange(16) % 2); return np.c_[np.cos(a), np.sin(a)] * (q * np.interp(t, [0, .04, .10, 1], [.040, .058, .062, .004 if x > 0 else .010]))[:, None]
    path = [W + (T - W) * q + (np.array((0, 0, 0)) if x > 0 else np.array((-.010, 0, .026)) * math.sin(math.pi * q)) for q in np.linspace(.095 / R_, 1 if x > 0 else .965, 26)]; m.part(swept(path, cut, (0, 0, 1), turns=46 * x), 'steel' if x > 0 else 'silver', P); m.part(hoop(.060, .006, 30, 6), 'brass', P, V @ move(0, 0, .185) @ np.diag([1, 1, 1, 1]))
def put_(vfu, M): return put(M, vfu[0]), vfu[1], vfu[2]

def make():
    m = Machine('load_lifter', .0012); torso(m); head(m); [arm(m, k) for k in 'lr']; m.now = 'lower'; hull(m); [(undercarriage(m, k), fender(m, k)) for k in 'lr']; return m
def rolling(t, left, right):
    """Both belts run by so many links; the wheels go round by whole parts of their pattern."""
    w = {}
    for k, n in (('l', left), ('r', right)):
        d = n * TR[k].p
        for b, r in (('wheel_', .298), ('front_', .155), ('rear_', .155)): a = math.degrees(d / r); w[b + k] = (round(a / 60) * 60 * t, 0, 0)
    return together(TR['l'].moves(left, t), TR['r'].moves(right, t), (w, {}))
def moves(mv, objs):
    def on(T, S, base): return {**base[0], **T}, {**base[1], **S}, None
    def idle(t): return {TO: (.8 * wave(t), .8 * wave(t, 1, .3), key(t, (0, 0), (.14, 0), (.30, 9), (.50, 9), (.66, -7), (.84, -7), (1, 0))), 'neck': (5 * wave(t, 2), 0, key(t, (0, 0), (.10, 24), (.40, 24), (.52, -30), (.80, -30), (.92, 0), (1, 0))), 'head': (-6 * wave(t, 2, .1), 5 * wave(t), 0), 'arm_l': (-3 + 3 * wave(t, 1, .1), 0, 0), 'arm_r': (4 - 3 * wave(t, 1, .4), 0, 0), 'fore_l': (3 * wave(t, 1, .3), 0, 0), 'fore_r': (-6 + 3 * wave(t, 1, .7), 0, 0), 'spike_l': (0, 0, 2 * wave(t))}, {}, None
    mv.clip('idle', 120, idle)
    n = 8; T0 = TR['l'].p * n / 1.4 * 30
    def walk(t): return on(*rolling(t, n, n), ({H: (.5 * wave(t, 2), .4 * wave(t), 0), TO: (-1.2 * wave(t, 2, .15), .9 * wave(t, 1, .1), 1.5 * wave(t)), 'neck': (3 * wave(t, 2, .3), 0, 0), 'head': (-3 * wave(t, 2, .45), 0, 0), 'arm_l': (2 * wave(t, 2, .2), 0, 0), 'arm_r': (3 + 2 * wave(t, 2, .5), 0, 0), 'fore_r': (-4, 0, 0)}, {H: (0, 0, .006 * wave(t, 2))}))
    mv.clip('walk', int(round(T0)), walk)
    def turning(t): return on(*rolling(t, -5, 5), ({H: (0, .5 * wave(t, 2), 0), TO: (0, 0, 5)}, {H: (0, 0, .004 * wave(t, 3))}))
    mv.clip('turn', 20, turning)
    # it swings its torso back, then drives one spike home, the other after it
    def attack(t):
        a = key(t, (0, 0), (.20, -1), (.34, 1), (.46, .8), (.62, 0), (1, 0)); b = key(t, (0, 0), (.36, 0), (.52, -1), (.66, 1), (.76, .8), (1, 0)); return {TO: (6 * max(a, 0) + 6 * max(b, 0), 0, 26 * a * -1 + 26 * b), 'arm_r': (-38 * max(a, 0) + 32 * max(-a, 0), 0, 0), 'fore_r': (14 * max(a, 0) - 26 * max(-a, 0), 0, 0), 'arm_l': (-38 * max(b, 0) + 32 * max(-b, 0), 0, 0), 'fore_l': (14 * max(b, 0) - 26 * max(-b, 0), 0, 0), 'neck': (-5 * (max(a, 0) + max(b, 0)), 0, 14 * a - 14 * b)}, {H: (0, .02 * (a + b), 0), 'spike_r': (0, -.05 * max(a, 0), 0), 'spike_l': (0, -.05 * max(b, 0), 0)}, None
    mv.clip('attack', 40, attack)
    def hit(t): k = key(t, (0, 0), (.16, 1), (.44, -.35), (.7, .12), (1, 0)); return {H: (-1.5 * k, 0, 0), TO: (-10 * k, 5 * k, 14 * k), 'neck': (-24 * k, 0, 0), 'head': (18 * k, 0, 0), 'arm_l': (-14 * k, 0, 0), 'arm_r': (-18 * k, 0, 0), 'fore_l': (10 * k, 0, 0)}, {H: (0, .035 * k, 0)}, None
    mv.clip('hit', 16, hit)
    # the torso breaks from its neck and hangs over the front of the hull; one arm comes off, both spikes in the dirt, a belt runs off its wheels
    def death(t):
        w = key(t, (0, 0), (.08, 1), (.18, -.7), (.28, .3), (.34, 0), (1, 0)); d = key(t, (0, 0), (.30, 0), (.56, 1), (.62, .93), (.68, 1), (1, 1)) ; o = key(t, (0, 0), (.40, 0), (.66, 1), (1, 1)); up = math.sin(math.pi * o)
        return {H: (-1.5 * w + 1.0 * d, 2 * w - 3.0 * d, 0), TO: (-5 * w + 52 * d, 7 * w + 13 * d, 16 * w - 24 * d), 'neck': (58 * d, 0, 20 * d), 'head': (40 * d, 24 * d, 0), 'arm_l': ('world', (5, 0, 14), d) if d else (-10 * w, 0, 0), 'fore_l': (3 * d, 0, 0), 'arm_r': ('world', (4, 78, 26), o) if o else (0, 0, 0), 'fore_r': (0, 0, 10 * o), 'spike_r': (0, 0, 5 * o)}, {H: (.0, .02 * w, 0), TO: (0, -.09 * d, .05 * d), 'arm_r': (-.45 * o, -.20 * o, .25 * up)}, None
    mv.clip('death', 48, settle(mv, objs, death, {'arm_r': lambda t: key(t, (0, 0), (.40, 0), (.66, 1), (1, 1)) ** 2}))
if __name__ == '__main__':
    what = (sys.argv[sys.argv.index('--') + 1:] or ['clay'])[0]; J = joints()
    finish(make(), 'load_lifter', J, {}, moves, EXTRA, (0, -45, -90), None, (0, -.45, 1.05), 2.85, tuple(b for b in J if b.startswith('track_')) + (H, TO, 'arm_r', 'spike_l', 'spike_r'), .42, .34, what=what, muzzle=('spike_r', tuple(TIP(-1))), eye=((0, -.35, 1.10), 36, 6.0, 1.75, 50))
