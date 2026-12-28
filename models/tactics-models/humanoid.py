"""The Calculator's man of steel: burnt-orange shells over black works, a small ribbed head sunk between silver shoulders,
a scythe at each elbow and a claw for each foot. Cut to the people's bones (facing +Y, right is +X), so it plays the people's motions."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from metal import *
import metal; metal.FINE = .655
BN = Bones(); STAND = BN.moves('stand'); FLIP = np.diag([-1., 1, 1, 1]); REST = {k: v[:3, 3] * .0142875 for k, v in BN.rest.items()}
bn = lambda name: 'Bip01 ' + name
mix = lambda a, b, t: a + (b - a) * t
def stands(w):
    """Something drawn as it hangs on the standing body, brought back to where that lies at rest."""
    w = {w: 1.} if isinstance(w, str) else w; t = sum(w.values()); return np.linalg.inv(sum(STAND[b] * x / t for b, x in w.items()))
def ease(a, b, x): return smooth(a, b, np.asarray(x, float))
def rings(deg, *rows):
    """A value that changes with the direction, given at some directions round the whole circle."""
    a = np.array([r[0] for r in rows], float); y = np.array([r[1] for r in rows], float); a3 = np.r_[a - 360, a, a + 360]; y3 = np.r_[y, y, y]; g = np.gradient(y3, a3); d = np.mod(np.asarray(deg, float), 360); i = np.clip(np.searchsorted(a3, d, 'right') - 1, 0, len(a3) - 2); h = a3[i + 1] - a3[i]; t = (d - a3[i]) / h
    return y3[i] * (2 * t ** 3 - 3 * t ** 2 + 1) + g[i] * h * (t ** 3 - 2 * t ** 2 + t) + y3[i + 1] * (-2 * t ** 3 + 3 * t ** 2) + g[i + 1] * h * (t ** 3 - t ** 2)
TORSO = Loft([(1.590, .070, .066, .000, 2.0), (1.566, .128, .108, -.006, 2.2), (1.52, .180, .148, -.012, 2.4), (1.46, .208, .176, -.004, 2.4), (1.38, .216, .190, .004, 2.3), (1.30, .198, .176, .008, 2.3), (1.20, .152, .132, .010, 2.3), (1.10, .142, .114, .010, 2.3)])
THIGH = Loft([(1.06, .088, .118, .004, 2.3, .128), (.96, .110, .142, .005, 2.4, .125), (.86, .112, .143, .009, 2.4, .127), (.74, .102, .127, .013, 2.3, .121), (.64, .086, .102, .020, 2.2, .112), (.550, .076, .086, .026, 2.1, .105)])
CALF = Loft([(.500, .078, .084, .012, 2.2, .108), (.44, .098, .108, .002, 2.3, .114), (.365, .107, .122, -.008, 2.3, .121), (.28, .101, .114, -.013, 2.4, .120), (.20, .092, .099, -.017, 2.4, .115), (.115, .084, .088, -.020, 2.3, .110)])
SPINE = lambda v: (lambda a, b, c: {bn('Pelvis'): 1 - a, bn('Spine'): a * (1 - b), bn('Spine1'): a * b * (1 - c), bn('Spine2'): a * b * c})(ease(1.0, 1.07, v[:, 2]), ease(1.09, 1.17, v[:, 2]), ease(1.20, 1.29, v[:, 2]))

def trunk(m):
    S2, S1, S0, PE = bn('Spine2'), bn('Spine1'), bn('Spine'), bn('Pelvis'); C = (0, 0, 1.40)
    # the great back shell, with its lip
    a0 = 142
    def carapace(t, s):
        d = mix(-a0, a0, s); f = np.abs(d) / a0; low = 1.318 + .055 * f ** 3 + .010 * np.cos(np.radians(d * 3)); return TORSO(mix(1.572, low, t), d, .004 + .012 * ease(.86, .97, t))
    def drawn(c):
        w, h = c.wide, c.high; mid = w / 2; rim(c, .008, .0022, top=True, bottom=True); seam(c, [(mid, .0), (mid, h * .52)], .0022, .0035); seam(c, [(mid + .03, h * .52), (mid - .03, h * .52)], .002, .003); seam(c, [(0, h * .70), (w * .30, h * .72), (w * .36, h * .62), (w * .64, h * .62), (w * .70, h * .72), (w, h * .70)], .0022, .0030)
        for k in (-1, 1):
            panel(c, [(mid + k * .040, h * .16), (mid + k * .17, h * .13), (mid + k * .185, h * .30), (mid + k * .13, h * .40), (mid + k * .045, h * .40)], .0030 if k > 0 else .0022); screws(c, [(mid + k * x, h * y) for x, y in ((.056, .20), (.158, .175), (.168, .29), (.056, .365))][: 4 if k > 0 else 3])
        slots(c, mid + .105, h * .30, .07, .006, 4); rivets(c, (.02, h * .90), (w * .42, h * .90), .034, r=.0042, high=.0022); rivets(c, (w * .47, h * .90), (w - .02, h * .90), .034, r=.0042, high=.0022); dent(c, mid - .13, h * .52, .034, .011); dent(c, mid + .21, h * .56, .020, .007); dent(c, mid - .30, h * .35, .026, .008)
        weld(c, [(mid - .20, h * .20), (mid - .185, h * .34), (mid - .205, h * .47), (mid - .19, h * .60)]); hole(c, mid - .095, h * .80, .0052); hole(c, mid - .068, h * .775, .0045); stencil(c, 'C-07', mid + .055, h * .74, .030)
    m.sheet(carapace, 'rust', S2, 34, 76, m.chart(.30, 1.02, drawn, 11), .010, centre=C, atlas='trunk'); m.trim(carapace, 'bottom', .0062, 'rust', S2, atlas='trunk', lift=.001, n=60, centre=C)
    # the shell below it, open in front, darker
    def lower(t, s): d = mix(-118, 118, s); f = np.abs(d) / 118; return TORSO(mix(1.345, 1.150 + .06 * f ** 2, t), d, -.007 + .006 * ease(.85, .97, t))
    def drawn2(c): w, h = c.wide, c.high; rim(c, .007, .002, top=False); [seam(c, [(w * k, h * .28), (w * (k + .02 * np.sign(k - .5)), h)], .002, .003) for k in (.2, .36, .64, .8)]; slots(c, w * .28, h * .62, .045, .006, 5); slots(c, w * .72, h * .62, .045, .006, 5); rivets(c, (w * .40, h * .86), (w * .60, h * .86), .025, r=.0036); panel(c, [(w * .42, h * .30), (w * .58, h * .30), (w * .56, h * .70), (w * .44, h * .70)], .002)
    m.sheet(lower, 'rust', {S1: .7, S2: .3}, 22, 56, m.chart(.20, .72, drawn2, 12), .008, centre=(0, 0, 1.25), atlas='trunk')
    # knobs and thorns on the back and round the collar: no two alike, one broken off
    for d, z, r in ((-27, 1.408, .021), (31, 1.402, .021)):
        p = TORSO(z, d, .012); q = TORSO(z, d, .05); m.lathe(p, q, [(0, -.006), (r * 1.25, -.006), (r * 1.25, .004), (r, .007), (r * .86, .016), (r * .5, .022), (0, .022)], 'brass' if d < 0 else 'gold', S2, 18, .002, atlas='trunk'); m.bolt(p + (q - p) * .55, q - p, S2, .006, atlas='trunk')
    for d, z, L, r in ((-128, 1.548, .040, .010), (-104, 1.553, .055, .011), (-78, 1.556, .030, .012), (-46, 1.560, .050, .011), (-16, 1.563, .036, .010), (19, 1.563, .052, .011), (52, 1.560, .012, .012), (81, 1.556, .058, .012), (107, 1.553, .034, .010), (131, 1.548, .046, .010)):
        p = TORSO(z, d, .0); q = TORSO(z + .012, d, .1); m.lathe(p, q, [(0, 0), (r * 1.3, 0), (r * 1.3, .012), (r, .015), (r * .72, .015 + L * .55), (.0012 if L > .02 else r * .7, .015 + L), (0, .015 + L)], 'rust' if L % .02 > .01 else 'bolt', S2, 10, .0012, atlas='trunk')
    # the silver collar over a black bed, from both shoulders down to the breastbone
    def collar(t, s, w=.058, up=0., crown=.013):
        q = np.abs(2 * s - 1); z = 1.378 + .172 * q ** 1.25 + up; d = 180 - np.sign(s - .5) * (4 + 62 * q ** .9) * np.where(s == .5, 0, 1); a = (t - .5) * w * (1 - .22 * q); return TORSO(z + a * -.95, d, .010 + crown * np.sin(np.pi * np.clip(t, 0, 1)) ** .7)
    def drawn3(c): w, h = c.wide, c.high; rim(c, .005, .0016); seam(c, [(w * .5, 0), (w * .5, h)], .002, .003); [seam(c, [(w * k, 0), (w * (k + .02), h)], .0014, .002) for k in (.18, .33, .69, .84)]; screws(c, [(w * k, h * .5) for k in (.10, .26, .42, .58, .90)]); dent(c, w * .74, h * .4, .014, .005)
    m.sheet(collar, 'steel', S2, 12, 64, m.chart(.062, .46, drawn3, 13), .010, centre=(0, 0, 1.44), atlas='trunk'); m.sheet(lambda t, s: collar(t, s, .092, -.002, .002), 'iron', S2, 8, 52, None, .012, centre=(0, 0, 1.44), atlas='trunk')
    m.sheet(lambda t, s: (lambda d: np.stack([np.sin(np.radians(d)) * -mix(.074, .165, t), .004 + mix(.070, .150, t ** .8) * -np.cos(np.radians(d)), mix(1.575, 1.400, t ** 1.3) + .06 * np.abs(2 * s - 1) ** 2 * t], -1))(mix(100, 260, s)), 'iron', S2, 12, 28, None, .008, centre=(0, -.05, 1.42), atlas='trunk')
    for i, z in enumerate((1.545, 1.515, 1.487, 1.459)): r = .082 + i * .017; m.part(pipe([(-r, .055, z + .030), (-r * .62, .080 + i * .012, z + .006), (0, .090 + i * .016, z), (r * .62, .080 + i * .012, z + .006), (r, .055, z + .030)], .0085, 8, 22), 'rubber' if i % 2 else 'copper', S2, atlas='trunk')
    # the breast: three plates of brass, one over the other, with jagged edges
    def lame(z0, z1, wide, out, teeth):
        def f(t, s): d = 180 - (s - .5) * 2 * wide * (1 - .10 * t); e = np.abs(2 * s - 1); jag = teeth * (np.abs(((s * 7) % 1) - .5) * 2 - .5) * ease(.6, 1, t); return TORSO(mix(z0 + .050 * e ** 1.6, z1 + .022 * e ** 2, t) + jag, d, out + .008 * np.cos(e * np.pi / 2) ** .6 + .004 * ease(.8, 1, t))
        return f
    def drawn4(c):
        w, h = c.wide, c.high; rim(c, .005, .0016); mid = w / 2; panel(c, [(mid - .055, h * .30), (mid - .02, h * .16), (mid + .02, h * .16), (mid + .055, h * .30), (mid + .040, h * .80), (mid - .040, h * .80)], .0045)
        for k in (-1, 1): panel(c, [(mid + k * .070, h * .22), (mid + k * .125, h * .12), (mid + k * .135, h * .45), (mid + k * .10, h * .55), (mid + k * .095, h * .78), (mid + k * .062, h * .78)], .0034); seam(c, [(mid + k * .15, h * .1), (mid + k * .13, h * .9)], .0016, .002); rivet(c, mid + k * .115, h * .30, .0045)
        d = np.hypot(c.x - mid, c.y - h * .50); c.height += .002 * smooth(.024, .022, d) - .003 * np.exp(-((d - .017) / .0016) ** 2); slots(c, mid, h * .50, .020, .0032, 3)
    m.sheet(lame(1.432, 1.290, 80, .024, .012), 'gold', S2, 22, 56, m.chart(.15, .48, drawn4, 14), .008, centre=C, atlas='trunk')
    def drawn5(c): w, h = c.wide, c.high; rim(c, .0045, .0014, top=False); [seam(c, [(w * k, h * .25), (w * (.5 + (k - .5) * .9), h)], .0016, .0024) for k in (.22, .40, .60, .78)]; rivets(c, (w * .12, h * .62), (w * .88, h * .62), w * .126, r=.0034)
    m.sheet(lame(1.312, 1.226, 74, .015, .009), 'gold', {S1: .5, S2: .5}, 14, 46, m.chart(.09, .41, drawn5, 15), .007, centre=(0, 0, 1.3), atlas='trunk'); m.sheet(lame(1.246, 1.152, 66, .010, .008), 'gold', S1, 12, 38, m.chart(.08, .30, drawn5, 16), .007, centre=(0, 0, 1.25), atlas='trunk')
    # the soft belly and what works in it
    B = Loft([(1.30, .150, .118, .004, 2.2), (1.20, .126, .100, .008, 2.2), (1.10, .104, .084, .010, 2.1), (1.00, .126, .096, .010, 2.3), (.95, .125, .09, .008, 2.3)])
    m.sheet(lambda t, s: B(mix(1.27, .97, t), s * 360, .006 * np.abs(np.sin(t * np.pi * 9)) ** .7), 'rubber', SPINE, 60, 36, None, 0, True, (0, 0, 1.1), atlas='trunk')
    at = frame((0, .098, 1.106), (0, .3, 1.088), (0, 0, 1)) @ np.diag([1.25, .9, 1, 1]); m.part(turned([(0, -.02), (.052, -.02), (.056, .006), (.050, .013), (.041, .011), (.037, .002), (0, .002)], 32, .0025), 'iron', {S0: .6, S1: .4}, at, 'trunk')
    for k in (-.024, -.008, .008, .024): m.part(round_box(.078 - abs(k) * 1.1, .008, .007, .0025), 'steel' if k > 0 else 'bolt', {S0: .6, S1: .4}, move(0, .112 + k * -.05, 1.105 + k * .9), 'trunk')
    for z0, z1, wide, who, sd in ((1.158, 1.098, 62, {S0: .6, S1: .4}, 41), (1.106, 1.046, 54, {S0: .7, PE: .3}, 42)): m.sheet(lambda t, s, z0=z0, z1=z1, wide=wide: B(mix(z0, z1, t) + .016 * np.abs(2 * s - 1) ** 2, 180 - (s - .5) * 2 * wide, .020 + .006 * np.sin(t * np.pi)), 'gold' if sd == 41 else 'brass', who, 8, 28, m.chart(.06, .24, drawn5, sd), .006, centre=(0, 0, 1.1), atlas='trunk')
    # the back's bare column: four knuckles, struts on both sides, one of them newer
    for i, z in enumerate((1.172, 1.125, 1.078, 1.031)):
        y = -.108 - .006 * math.sin(i); who = ({S1: 1}, {S0: .6, S1: .4}, {S0: 1}, {S0: .4, PE: .6})[i]; m.part(round_box(.052, .044, .030, .007), 'iron', who, move(0, y, z), 'trunk'); m.part(slab([(-.012, -.012), (.012, -.014), (.007, .016), (-.007, .016)], .032, .003), 'iron', who, move(0, y - .026, z), 'trunk'); m.bolt((.021, y - .021, z), (0, -1, 0), S0 if i > 1 else S1, .005, atlas='trunk')
    for x, r in ((-.058, .010), (.060, .0085)): m.piston((x * .9, -.106, 1.195), (x, -.110, 1.005), r, S1, PE, atlas='trunk', sleeve='brass' if x < 0 else 'steel')
    for p, q, r, s in (((.098, .098, 1.215), (.112, .088, 1.040), .0125, 'brass'), ((-.100, .096, 1.215), (-.116, .084, 1.040), .0105, 'iron'), ((-.128, .028, 1.215), (-.138, .022, 1.040), .0125, 'steel'), ((.128, -.030, 1.215), (.136, -.034, 1.040), .0095, 'copper')): m.piston(p, q, r, S1, PE, atlas='trunk', sleeve=s)
    # the polished disc on the breast, held by odd screws; it has been knocked in on one side
    dc = np.array((0, .224, 1.372)); dn = np.array((0, 1, .10)); fr = frame(dc, dc + dn, (0, 0, 1))
    def disc(t, s): r = mix(.004, .066, t); a = s * 2 * np.pi; return np.stack([r * np.cos(a), r * np.sin(a), .014 * np.sqrt(np.clip(1 - (t * .96) ** 2, 0, 1)) + .004], -1)
    def turnedface(c): w, h = c.wide, c.high; c.height -= .0014 * np.exp(-((c.y - h * .74) / .0012) ** 2); c.height += .0014 * smooth(h * .90, h * .93, c.y); dent(c, w * .30, h * .66, .015, .007)
    m.sheet(disc, 'gold', S2, 14, 48, m.chart(.068, .40, turnedface, 21), .006, True, (0, 0, -.1), fr, 'trunk'); m.part(turned([(0, -.012), (.078, -.012), (.080, .002), (.074, .007), (.068, .006), (.066, .002), (0, .002)], 44, .002), 'iron', S2, fr, 'trunk')
    for i, a in enumerate((12, 71, 128, 192, 247, 305)): m.bolt((.0735 * math.cos(math.radians(a)), .0735 * math.sin(math.radians(a)), .005), (0, 0, 1), S2, (.0048, .0062, .0048, .0040, .0048, .0070)[i], ('bolt', 'gold', 'bolt', 'steel', 'bolt', 'copper')[i], fr, 'trunk', 'hex' if i in (1, 5) else 'dome')
    # the hips: a cast girdle, a bar in front, a boss and a tongue behind
    G = Loft([(1.062, .114, .098, .010, 2.6), (1.010, .144, .116, .008, 2.8), (.965, .146, .114, .008, 2.8), (.925, .100, .088, .008, 2.4), (.895, .052, .060, .008, 2.0)])
    def drawn6(c): w, h = c.wide, c.high; rim(c, .006, .002, left=False, right=False, bottom=False); [panel(c, [(w * k - .03, h * .30), (w * k + .03, h * .30), (w * k + .024, h * .62), (w * k - .024, h * .62)], .003) for k in (.12, .38, .5, .62, .88)]; rivets(c, (0, h * .2), (w, h * .2), .032, r=.004)
    m.sheet(lambda t, s: G(mix(1.062, .895, t), s * 360), 'iron', PE, 20, 48, m.chart(.18, .80, drawn6, 17), .008, True, (0, 0, .97), atlas='trunk')
    m.part(swept([(-.108, .102, 1.018), (-.062, .134, 1.022), (0, .146, 1.024), (.062, .134, 1.022), (.108, .102, 1.018)], lambda t: circle(.0250, 14, .8) * (1 - .35 * abs(2 * t - 1) ** 4), n=26), 'gold', PE, atlas='trunk'); [m.lathe((x - .009, .1455 - abs(x) * .08, 1.0235), (x + .009, .1455 - abs(x + .004) * .08, 1.0235), [(0, 0), (.019, 0), (.0205, .004), (.0205, .013), (.019, .017), (0, .017)], 'iron', PE, 16, .0015, atlas='trunk') for x in (-.040, .034)]
    def tongue(y, k): return lambda t, s: np.stack([(s - .5) * mix(.082, .026, t ** .8), y + k * (.016 * np.cos((s - .5) * np.pi) + .012 * np.sin(t * np.pi) - .030 * t ** 2), mix(.998, .872, t)], -1)
    def drawn7(c): w, h = c.wide, c.high; rim(c, .005, .0016); panel(c, [(w * .25, h * .15), (w * .75, h * .15), (w * .60, h * .80), (w * .40, h * .80)], .0022); rivet(c, w * .5, h * .30, .005)
    m.sheet(tongue(.116, 1), 'gold', PE, 18, 14, m.chart(.13, .08, drawn7, 18), .008, centre=(0, 0, .94), atlas='trunk'); m.sheet(tongue(-.106, -1), 'gold', PE, 18, 14, m.chart(.13, .08, drawn7, 19), .008, centre=(0, 0, .94), atlas='trunk')
    m.lathe((0, -.100, 1.000), (0, -.2, 1.012), [(0, 0), (.048, 0), (.050, .010), (.044, .016), (.040, .028), (.030, .040), (.016, .047), (0, .048)], 'gold', PE, 28, .003, atlas='trunk'); [m.bolt((.040 * math.cos(a), -.116, 1.002 + .040 * math.sin(a)), (0, -1, 0), PE, .0045, 'iron', atlas='trunk') for a in np.radians([20, 92, 160, 232, 304])]
    for k in (-1, 1): m.lathe((k * .098, .006, .972), (k * .17, .006, .972), [(0, 0), (.062, 0), (.064, .012), (.052, .020), (.046, .040), (.030, .046), (0, .046)], 'iron', PE, 24, .003, atlas='trunk')
    # neck, and pipes that differ from side to side
    NK = lambda v: (lambda a: {S2: 1 - a, bn('Neck1'): a * .5, bn('Head'): a * .5})(ease(1.53, 1.60, v[:, 2]))
    m.part(pipe([(0, -.004, 1.50), (0, .002, 1.555), (0, .012, 1.625)], .062, 24, None, 7, .16, False), 'rubber', NK, atlas='trunk'); m.part(hoop(.072, .011, 32, 10), 'iron', S2, move(0, -.002, 1.583) @ np.diag([1.08, 1., 1, 1]), 'trunk')
    m.part(pipe([(.052, .125, 1.592), (.086, .142, 1.575), (.094, .150, 1.530), (.080, .162, 1.470), (.074, .166, 1.425)], .0098, 10), 'gold', S2, atlas='trunk'); [m.lathe(p, q, [(0, 0), (.0145, 0), (.0145, .014), (0, .014)], 'iron', S2, 12, .0012, atlas='trunk') for p, q in (((.088, .1445, 1.566), (.092, .148, 1.545)), ((.079, .163, 1.462), (.077, .164, 1.44)))]
    m.part(pipe([(-.030, -.060, 1.640), (-.058, -.118, 1.625), (-.072, -.150, 1.575), (-.070, -.162, 1.520)], .0105, 10, None, 11, .24), 'rubber', NK, atlas='trunk'); m.part(pipe([(.004, -.070, 1.640), (.002, -.128, 1.632), (-.022, -.160, 1.590), (-.030, -.166, 1.535)], .0075, 8), 'rubber', NK, atlas='trunk'); m.lathe((-.070, -.150, 1.522), (-.070, -.19, 1.505), [(0, -.01), (.017, -.01), (.017, .008), (.012, .012), (0, .012)], 'iron', S2, 14, .001, atlas='trunk')
    for k, pts in ((1, [(.108, .095, 1.245), (.140, .115, 1.18), (.128, .118, 1.09), (.100, .100, 1.03)]), (-1, [(-.110, .090, 1.240), (-.148, .098, 1.17), (-.120, .105, 1.06), (-.092, .098, 1.03)]), (-1, [(-.120, .070, 1.235), (-.150, .070, 1.14), (-.118, .080, 1.045)])): m.part(pipe(pts, .0072, 8, None, 16 if k > 0 else 0, .22), 'rubber' if k > 0 or len(pts) > 3 else 'copper', SPINE, atlas='trunk')

def head(m):
    H = bn('Head'); first = len(m.parts); A = move(0, .012, 1.628) @ turn('X', -13); at = 'trunk'
    def dome(t, s, out=0.):
        th = t * math.radians(97); d = s * 2 * np.pi; x, y = np.sin(d), np.cos(d); fr = np.where(y > 0, y, 0); a = .091 + out; b = np.where(y > 0, .128, .102) + out; h = .112 + out; r = np.sin(th) ** .86; return np.stack([a * r * x * (1 - .16 * fr * r), b * r * y, h * np.cos(th) + .012 * fr * r - .018 * fr * t ** 2], -1)
    def drawn(c):
        w, h = c.wide, c.high; rim(c, .005, .002, left=False, right=False, top=False); c.height -= .0024 * np.exp(-((c.y - h * .74) / .0018) ** 2)
        for u in (.25, .75): d = rect(c.x, c.y, w * u, h * .85, .075, .018, .008); c.height -= .003 * smooth(.001, -.001, d)
        rivets(c, (w * .06, h * .92), (w * .20, h * .92), .02, r=.0028, high=.0014); rivets(c, (w * .56, h * .92), (w * .94, h * .92), .024, r=.0028, high=.0014); dent(c, w * .64, h * .55, .016, .006)
    m.sheet(lambda t, s: dome(mix(.012, 1, t), s), 'iron', H, 26, 56, m.chart(.17, .66, drawn, 31, .0007), .007, True, (0, 0, .02), A, at)
    # the ribs that run from the nape over the crown to the brow: one broad, two narrow, worn bright
    def over(x, wide, out, a, b, crown):
        def f(t, s):
            q = mix(a, b, t); X = x + (s - .5) * wide * (1 - .35 * np.abs(2 * t - 1) ** 3); th = q * math.radians(94); k = np.sqrt(np.clip(1 - (X / .098) ** 2, .02, 1)); y = np.sin(th); up = out + crown * np.cos((s - .5) * np.pi)
            return np.stack([X * (1 - .10 * np.clip(y, 0, 1)), np.where(y > 0, .128, .102) * np.sign(y) * np.abs(y) ** .86 * k + np.sign(y) * up * np.abs(y), (.112 * np.cos(th) + .012 * np.clip(y, 0, 1)) * k + up * np.cos(th)], -1)
        return f
    def ribbed(c): w, h = c.wide, c.high; rim(c, .0035, .0012); [seam(c, [(0, h * k), (w, h * k)], .0012, .0018) for k in (.16, .80)]; screws(c, [(w * .5, h * k) for k in (.08, .90)], .0032)
    m.sheet(over(0, .050, .007, -.80, .94, .007), 'gold', H, 34, 12, m.chart(.33, .052, ribbed, 32, .0007), .008, centre=(0, 0, 0), at=A, atlas=at)
    for k in (-1, 1): m.sheet(over(k * .046, .024, .004, -.62 if k > 0 else -.70, .88, .005), 'gold' if k > 0 else 'brass', H, 30, 8, m.chart(.30, .026, ribbed, 33 + k, .0007), .007, centre=(0, 0, 0), at=A, atlas=at)
    # the face: a black slot under the brow, two red eyes that do not match, a jaw of brass
    F = Loft([(1.625, .070, .080, .030, 2.4), (1.590, .074, .092, .034, 2.6), (1.555, .066, .092, .034, 2.6), (1.520, .048, .074, .030, 2.4)]); m.sheet(lambda t, s: F(mix(1.625, 1.520, t), mix(60, 300, s)), 'iron', H, 12, 30, None, .006, centre=(0, .02, 1.58), atlas=at)
    for x, r, g in ((-.031, .0125, 'eye'), (.030, .0095, 'eye2')):
        a, b = np.array((x, .112, 1.594)), np.array((x * 1.15, .2, 1.585)); m.lathe(a, b, [(0, -.012), (r * 1.5, -.012), (r * 1.55, .008), (r * 1.25, .012), (r * 1.08, .006), (0, .006)], 'bolt', H, 20, .0012, atlas=at); m.lathe(a, b, [(r * 1.08, .004), (r * .8, .0085), (r * .4, .0108), (0, .0115)], g, H, 18, 0, atlas=at)
    jaw = lambda t, s: np.stack([(s - .5) * mix(.112, .066, t), .064 + mix(.070, .062, t) * np.cos((s - .5) * np.pi * .86) ** .55 + .010 * np.sin(t * np.pi), mix(1.572, 1.507, t) + .012 * np.abs(2 * s - 1) ** 2 * (1 - t)], -1)
    def drawn2(c): w, h = c.wide, c.high; rim(c, .004, .0014); [seam(c, [(w * (.5 + k), h * .22), (w * (.5 + k * .8), h * .82)], .0024, .0040) for k in (-.20, -.10, 0, .10, .20)]; screws(c, [(w * .12, h * .3), (w * .88, h * .3), (w * .16, h * .75)], .0032)
    m.sheet(jaw, 'gold', H, 14, 28, m.chart(.07, .17, drawn2, 36, .0007), .007, centre=(0, .04, 1.54), atlas=at)
    for k in (-1, 1):
        a = np.array((k * .078, .022, 1.612)); m.lathe(a, a + (k, 0, -.08), [(0, 0), (.034, 0), (.036, .012), (.030, .019), (.024, .019), (.021, .014), (0, .014)], 'bolt', H, 26, .002, atlas=at); m.lathe(a + (k * .013, 0, 0), a + (k, 0, -.08), [(0, 0), (.015, 0), (.013, .008), (0, .009)], 'brass' if k > 0 else 'copper', H, 16, .0015, atlas=at)
        m.part(pipe([(k * .092, .040, 1.602), (k * .088, .090, 1.575), (k * .060, .118, 1.545)], .0052, 8), 'iron', H, atlas=at)
    # the aerial, bent once and straightened badly, and the stump of its twin
    m.lathe((.052, -.040, 1.706), (.075, -.075, 1.78), [(0, -.012), (.014, -.012), (.014, .006), (.010, .010), (.010, .024), (.007, .028), (0, .028)], 'iron', H, 14, .0012, atlas=at); m.part(pipe([(.060, -.052, 1.725), (.072, -.070, 1.765), (.082, -.082, 1.795), (.104, -.108, 1.852)], [.0052, .0044, .0038, .0026], 8, 20), 'iron', H, atlas=at); m.part(pipe([(.0600, -.052, 1.727), (.0712, -.067, 1.766)], .0072, 8, 34, 8, .3), 'copper', H, atlas=at)
    m.part(turned([(0, 0), (.0052, .001), (.0052, .009), (0, .010)], 10, .0015), 'gold', H, frame((.103, -.107, 1.850), (.12, -.125, 1.89)), at); m.lathe((-.050, -.050, 1.700), (-.066, -.080, 1.75), [(0, -.01), (.011, -.01), (.011, .008), (.0045, .011), (.0040, .026), (0, .025)], 'iron', H, 12, .001, atlas=at)
    down = move(0, .030, -.036) @ move(0, 0, 1.6) @ turn('X', -7) @ np.diag([1.13, 1.10, 1.10, 1]) @ move(0, 0, -1.6)
    for q in m.parts[first:]: q['v'] = put(down, q['v'])

def side(m, k):
    """An arm and a leg. They are drawn as the right ones; the left ones are their mirror, with a history of their own."""
    R = k > 0; L_ = 'R' if R else 'L'; b = lambda n: bn(f'{L_} {n}'); right = lambda n: bn(f'R {n}'); sd = 100 if R else 200
    def hang(w):
        """The place at rest for something drawn on the standing right arm."""
        i = stands(right(w) if isinstance(w, str) else {right(a): x for a, x in w.items()}); return i if R else FLIP @ i
    own = np.eye(4) if R else FLIP; UA, FA, HA, TH, CA, FO, TO = [b(n) for n in ('UpperArm', 'Forearm', 'Hand', 'Thigh', 'Calf', 'Foot', 'Toe0')]
    # ---- shoulder: a bright dome, held between collarbone and arm
    PW = {'Clavicle': .55, 'UpperArm': .45}; pw = {b(n): x for n, x in PW.items()}; pa = hang(PW)
    def pad(t, s, out=0.):
        th = mix(.05, 1.0, t) * math.radians(104); d = s * 2 * np.pi; c, n = np.cos(d), np.sin(d); e = 2.35 if R else 3.3; q = (np.abs(c) ** e + np.abs(n) ** e) ** (-1 / e); r = np.sin(np.minimum(th, np.pi / 2)) ** .82; a = np.where(c > 0, .150, .112) + out; low = np.where(th > np.pi / 2, (th - np.pi / 2) * .16, 0)
        return np.stack([.262 + a * r * q * c, -.006 + (.112 + out) * r * q * n, 1.478 + ((.080 if R else .066) + out) * np.cos(np.minimum(th, np.pi / 2)) - low * .9 - .030 * (r * c * q) ** 2 * np.sign(c) - .035 * np.clip(c, 0, 1) * r ** 2], -1)
    def padded(c):
        w, h = c.wide, c.high; rim(c, .008, .0024, left=False, right=False, top=False); c.height -= .0026 * np.exp(-((c.y - h * .70) / .0018) ** 2); c.height += .0012 * smooth(h * .70, h * .69, c.y); rivets(c, (.02, h * .85), (w * (.46 if R else .30), h * .85), .036, r=.0045); rivets(c, (w * (.52 if R else .44), h * .85), (w - .02, h * .85), .036, r=.0045); seam(c, [(w * .25, h * .2), (w * .25, h * .7)], .0015, .002); seam(c, [(w * .75, h * .2), (w * .75, h * .7)], .0015, .002)
        if R: dent(c, w * .06, h * .5, .032, .013); dent(c, w * .12, h * .62, .016, .006); hole(c, w * .93, h * .55, .005)
        else: weld(c, [(w * .02, h * .30), (w * .07, h * .52), (w * .05, h * .70), (w * .10, h * .97)]); dent(c, w * .92, h * .50, .040, .018); dent(c, w * .04, h * .40, .022, .008); stencil(c, '7', w * .16, h * .34, .036, True); panel(c, [(w * .56, h * .30), (w * .72, h * .34), (w * .71, h * .68), (w * .57, h * .64)], .0036); rivets(c, (w * .575, h * .36), (w * .70, h * .39), .028, r=.004); rivets(c, (w * .585, h * .59), (w * .70, h * .63), .028, r=.004)
    m.sheet(pad, 'steel', pw, 26, 60, m.chart(.20, .72, padded, sd + 1), .010, True, (.25, 0, 1.44), pa, 'arms'); m.lathe((.262, -.006, 1.553 if R else 1.539), (.262, -.006, 1.7), [(0, 0), (.020, 0), (.020, .008), (.013, .012), (0, .012)], 'bolt', pw, 18, .002, pa, 'arms')
    m.trim(pad, lambda q: (.985, q), .0052, 'iron' if R else 'bolt', pw, pa, 'arms', n=70)
    m.lathe((.172, -.002, 1.448), (.3, -.004, 1.43), [(0, 0), (.066, 0), (.070, .012), (.058, .022), (.052, .040), (.058, .050), (.050, .072), (0, .080)], 'iron', {b('Clavicle'): .6, b('UpperArm'): .4}, 26, .003, hang({'Clavicle': .6, 'UpperArm': .4}), 'arms')
    arm0 = len(m.parts)
    # ---- upper arm: black core, two orange cuffs with a gap, brass ring
    ua = hang('UpperArm'); S = np.array((.232, -.004, 1.440)); E = np.array((.262, -.022, 1.199)); LU = np.linalg.norm(E - S); UF = frame(S, E, (0, -1, 0))
    m.lathe(S, E, [(0, 0), (.046, 0), (.050, .02), (.044, .04), (.044, .17), (.052, .178), (.052, .196), (.040, .204), (.036, LU), (0, LU)], 'iron', UA, 20, .003, ua, 'arms'); m.lathe(S, E, [(.044, .176), (.0585, .178), (.0585, .188), (.044, .190)], 'gold', UA, 26, .002, ua, 'arms')
    def cuff(z0, z1, r0, r1, a0, a1, cut):
        def f(t, s): d = np.radians(mix(a0, a1, s)); c, n = np.cos(d), np.sin(d); e = 2.5; g = (np.abs(c) ** e + np.abs(n) ** e) ** (-1 / e); r = (mix(r0, r1, t) + .006 * np.sin(t * np.pi)) * g; return np.stack([r * c, r * 1.05 * n, mix(z0, z1, t) + cut * np.cos(d - .6)], -1)
        return f
    def cuffed(c): w, h = c.wide, c.high; rim(c, .0055, .0018); seam(c, [(w * .33, 0), (w * .33, h)], .0016, .0022); panel(c, [(w * .44, h * .28), (w * .72, h * .28), (w * .70, h * .74), (w * .46, h * .74)], .0022); screws(c, [(w * .08, h * .5), (w * .92, h * .5), (w * .25, h * .5)]); dent(c, w * (.6 if R else .2), h * .5, .016, .007)
    m.sheet(cuff(.050, .118, .064, .068, -150, 170, .010), 'orange', UA, 14, 40, m.chart(.07, .40, cuffed, sd + 2), .008, centre=(0, 0, .08), at=ua @ UF, atlas='arms'); m.sheet(cuff(.128, .168, .064, .057, -165, 150, .006), 'orange' if R else 'rust', UA, 10, 36, m.chart(.045, .37, cuffed, sd + 3), .007, centre=(0, 0, .15), at=ua @ UF, atlas='arms')
    # ---- elbow and forearm
    fa = hang('Forearm'); E2 = np.array((.258, -.024, 1.199)); W = np.array((.267, .012, .944)); FF = frame(E2, W, (0, -1, 0)); LF = np.linalg.norm(W - E2); Q = lambda x, y, z: (FF @ np.array([x, y, z, 1.]))[:3]
    m.lathe(Q(-.066, 0, 0), Q(.066, 0, 0), [(0, 0), (.036, 0), (.040, .006), (.040, .020), (.032, .026), (.032, .106), (.040, .112), (.040, .126), (.036, .132), (0, .132)], 'iron', {UA: .5, FA: .5}, 22, .002, hang({'UpperArm': .5, 'Forearm': .5}), 'arms')
    def lobe(sign):
        """One of the two swollen halves round the elbow; between them the joint shows."""
        def f(t, s): z = mix(-.050, .098, t); d = np.radians(sign * mix(-62, 64, s) + (0 if sign > 0 else 180)); r = np.interp(t, [0, .12, .3, .55, .8, 1], [.054, .072, .084, .082, .068, .052]); r = r * (1 - .10 * np.abs(2 * s - 1) ** 3); pinch = .020 * np.abs(2 * s - 1) ** 2.5; return np.stack([sign * .008 + r * np.cos(d) * .98, r * 1.16 * np.sin(d), z + pinch * np.where(t < .5, 1, -1) * np.abs(2 * t - 1)], -1)
        return f
    def lobed(c): w, h = c.wide, c.high; rim(c, .006, .0022); panel(c, [(w * .28, h * .22), (w * .66, h * .16), (w * .74, h * .50), (w * .55, h * .82), (w * .30, h * .70)], .0028); screws(c, [(w * .36, h * .32), (w * .63, h * .27), (w * .54, h * .70)]); seam(c, [(0, h * .55), (w * .28, h * .50)], .0016, .0022); seam(c, [(w * .74, h * .50), (w, h * .58)], .0016, .0022)
    for g, sign in enumerate((1, -1)):
        f = lobe(sign); m.sheet(f, 'orange', FA, 24, 28, m.chart(.16, .20, lobed, sd + 5 + g), .008, centre=(0, 0, .03), at=fa @ FF, atlas='arms')
        for e in ('left', 'right'): m.trim(f, e, .0052, 'gold', FA, fa @ FF, 'arms', n=34, a=.06, b=.94)
    def cup(t, s): d = s * 2 * np.pi; r = np.interp(t, [0, .15, .45, .8, 1], [.054, .064, .067, .056, .045]); return np.stack([r * np.cos(d), r * 1.08 * np.sin(d), mix(.086, .186, t) + .016 * np.cos(d - 1.6) * t], -1)
    def cupped(c): w, h = c.wide, c.high; rim(c, .005, .0018, left=False, right=False); panel(c, [(w * .16, h * .24), (w * .34, h * .20), (w * .32, h * .80), (w * .19, h * .76)], -.0036); slots(c, w * .25, h * .5, .040, .005, 3); seam(c, [(w * .5, 0), (w * .5, h)], .0016, .0024); seam(c, [(w * .85, 0), (w * .85, h)], .0016, .0024); rivets(c, (w * .54, h * .15), (w * .81, h * .15), .02, r=.003, high=.0014); dent(c, w * .68, h * .55, .020, .008)
    m.sheet(cup, 'steel', FA, 20, 40, m.chart(.11, .42, cupped, sd + 8), .008, True, (0, 0, .13), fa @ FF, 'arms')
    m.lathe(E2, W, [(0, .03), (.044, .03), (.044, .165), (.032, .180), (.030, .200), (.036, .204), (.036, .214), (.029, .218), (.029, .238), (.038, .243), (.038, LF), (0, LF)], 'iron', FA, 22, .0022, fa, 'arms'); m.lathe(E2, W, [(.030, .220), (.0355, .221), (.0355, .229), (.030, .230)], 'brass', FA, 22, .001, fa, 'arms')
    for a in (40, 165, 285): c, n = math.cos(math.radians(a)), math.sin(math.radians(a)); m.rod(Q(.040 * c, .040 * n, .150), Q(.034 * c, .034 * n, .244), .0052, 'steel' if a != 165 else 'copper', FA, 8, fa, 'arms')
    for q in m.parts[arm0:]:        # heavier than a man's arm, and carried a little further out
        wide = lambda F, a, k, o: a @ move(o, 0, 0) @ F @ np.diag([k, k, 1, 1]) @ np.linalg.inv(F) @ np.linalg.inv(a)
        if q['bone'] == UA: q['v'] = put(wide(UF, ua, 1.34, .014), q['v'])
        elif q['bone'] == FA: q['v'] = put(wide(FF, fa, 1.50, .026), q['v'])
    # ---- the scythe behind the elbow; the left one has lost its point
    base = [(.326, -.040, 1.052), (.352, -.112, 1.044), (.376, -.196, 1.090), (.392, -.264, 1.180), (.398, -.300, 1.295), (.394, -.306, 1.400)]; end = 1. if R else .74; line = curve(base, 60)[:int(60 * end)]
    def edge(t): w = .027 * (1 - (t * end) ** 1.7) + .0012; w = w * (1 if R or t < .97 else .6); h = .0046 * (1 - .75 * t * end) + .0004; return np.array([(-h, -w * .55), (-h * .8, .1 * w), (0, w), (h * .8, .1 * w), (h, -w * .55), (0, -w * .75)])
    m.part(swept(line, edge, (0, .3, -1.)), 'steel', FA, fa, 'arms', 1.3); mt = frame((.318, -.012, 1.056), (.338, -.075, 1.045), (1, 0, 0)); m.part(round_box(.030, .046, .070, .006), 'iron', FA, fa @ mt @ move(0, 0, .03), 'arms'); m.part(round_box(.020, .030, .034, .005), 'rust', FA, fa @ mt @ move(0, 0, .070), 'arms'); [m.bolt((.3365, y, z), (1, 0, 0), FA, .0062, at=fa, atlas='arms', head='hex') for y, z in ((-.020, 1.066), (-.024, 1.040), (-.055, 1.062))[: 3 if R else 2]]
    # ---- a line down the arm
    whole = lambda v: (lambda a: {UA: 1 - a, FA: a})(ease(-.02, .05, (np.c_[v, np.ones(len(v))] @ np.linalg.inv(fa @ FF).T)[:, 2]))
    hose = [(.226, .052, 1.380), (.222, .078, 1.310), (.226, .090, 1.215), (.244, .104, 1.150), (.262, .088, 1.075)] if R else [(.290, -.052, 1.360), (.318, -.075, 1.290), (.352, -.100, 1.200), (.346, -.086, 1.120), (.336, -.050, 1.080)]
    m.part(pipe(hose, .0085 if R else .0068, 9, None, 26 if R else 0, .24), 'rubber' if R else 'copper', whole, ua, 'arms'); [m.lathe(p, p + d, [(0, 0), (.013, 0), (.013, .016), (0, .016)], 'bolt', w, 12, .001, a, 'arms') for p, d, w, a in ((np.array(hose[0]), np.array((0, -.3, .3)), UA, ua), (np.array(hose[-1]), np.array((0, -.3, -.3)), FA, fa))]
    # ---- the hand, on its own bones at rest
    J = lambda n: REST[right(n)]; wr = J('Hand'); kn = np.mean([J(f'Finger{i}') for i in (1, 2, 3, 4)], 0); d = kn - wr; LH = np.linalg.norm(d); d /= LH; sp = J('Finger1') - J('Finger4'); sp -= d * (sp @ d); sp /= np.linalg.norm(sp); up = np.cross(sp, d); up *= np.sign(up[2]); x = np.cross(up, d); sx = np.sign(x @ sp); HF = np.eye(4); HF[:3, 0], HF[:3, 1], HF[:3, 2], HF[:3, 3] = x * 1.42, up * 1.75, d, wr
    m.lathe(wr - d * .016, kn, [(0, 0), (.036, 0), (.041, .008), (.041, .020), (.030, .028), (0, .03)], 'iron', HA, 18, .002, own, 'arms'); m.part(round_box(.070, .024, LH * .86, .008), 'iron', HA, own @ HF @ move(sx * .006, 0, LH * .52), 'arms')
    back = lambda t, s: np.stack([(s - .5) * mix(.052, .084, t ** .7) + sx * .006, .014 + .010 * np.cos((s - .5) * np.pi) + .003 * np.sin(t * np.pi), mix(.010, LH + .004, t) - .010 * np.abs(2 * s - 1) ** 2 * t], -1)
    def handed(c): w, h = c.wide, c.high; rim(c, .0035, .0012); [seam(c, [(w * q, h * .35), (w * (.5 + (q - .5) * 1.1), h)], .0014, .0022) for q in (.26, .5, .74)]; raised(c, rect(c.x, c.y, w * .5, h * .22, w * .5, h * .16, .003), .0018); screws(c, [(w * .36, h * .22), (w * .64, h * .22)], .0028)
    m.sheet(back, 'gold', HA, 14, 18, m.chart(.10, .09, handed, sd + 9, .0008), .005, centre=(sx * .006, -.02, LH / 2), at=own @ HF, atlas='arms')
    def finger(names, tip, r0, odd):
        pts = [J(n) for n in names]; e = pts[2] - pts[1]; pts.append(pts[2] + e / np.linalg.norm(e) * tip)
        for j in range(3):
            a, z = pts[j], pts[j + 1]; L = np.linalg.norm(z - a); fr = own @ frame(a, z, -up); w = b(names[j]); r = r0 * (1 - .07 * j); last = j == 2
            m.part(turned([(0, -r * .82), (r * .82, -r * .82), (r * .82, r * .82), (0, r * .82)], 12, .0015), 'iron', w, fr @ turn('Y', 90), 'arms')      # the hinge
            o = np.array([(-1, -.62), (-.72, -.95), (.72, -.95), (1, -.62), (1, .55), (.62, 1), (-.62, 1), (-1, .55)]) * r
            m.part(swept([(0, 0, r * .55), (0, 0, r * .75), (0, 0, L * .5), (0, 0, L - r * (.10 if last else .75)), (0, 0, L - r * (0 if last else .55))], lambda t: o * ((1 - .55 * t ** 2.2) if last else (1 - .10 * t)), (0, 1, 0)), 'steel' if j == odd else 'gold', w, fr, 'arms'); m.part(round_box(r, r * .5, L * .42, .0012, 1), 'iron', w, fr @ move(0, -r * .98, L * .52), 'arms')
    for i in range(1, 5): finger([f'Finger{i}', f'Finger{i}1', f'Finger{i}2'], .046 if i < 4 else .040, .0166 if i < 4 else .0148, 1 if (i, R) == (3, True) else 0 if (i, R) == (1, False) else -1)
    finger(['Thumb1', 'Thumb11', 'Thumb12'], .046, .0190, -1)
    # ---- thigh: the largest shell, scooped out behind where it rises to the hip
    def top(deg): return rings(deg, (0, .848), (50, .905), (92, 1.030), (135, 1.000), (180, .945), (232, .905), (272, .885), (315, .860))
    def thigh(t, s, out=0.): d = s * 360 + 270; return THIGH(mix(top(d), .568 + .010 * np.cos(np.radians(d)), t), d, out + .005 * ease(.93, 1, t) + .004 * ease(.07, 0, t))
    def thighed(c):
        w, h = c.wide, c.high; at = lambda deg: ((deg - 270) % 360) / 360 * w; rim(c, .008, .0024, left=False, right=False); c.height -= .003 * np.exp(-((c.y - h * .86) / .002) ** 2); c.height += .0018 * smooth(h * .86, h * .87, c.y); seam(c, [(at(92), 0), (at(92), h * .86)], .002, .003); seam(c, [(at(20), h * .1), (at(28), h * .86)], .002, .003)
        panel(c, [(at(110), h * .40), (at(160), h * .36), (at(166), h * .60), (at(140), h * .74), (at(114), h * .66)], .0030); screws(c, [(at(118), h * .45), (at(152), h * .42), (at(156), h * .58), (at(122), h * .62)]); rivets(c, (at(200), h * .93), (at(269), h * .93), .026, r=.0038); rivets(c, (at(95), h * .93), (at(180), h * .93), .026, r=.0038); slots(c, at(60), h * .52, .05, .006, 5)
        if R: dent(c, at(190), h * .30, .036, .012); dent(c, at(130), h * .22, .018, .006); stencil(c, '113', at(62), h * .20, .034)
        else: hole(c, at(178), h * .44, .0055); hole(c, at(188), h * .52, .0048); weld(c, [(at(196), h * .18), (at(186), h * .30), (at(200), h * .40)]); dent(c, at(215), h * .55, .03, .010)
    m.sheet(thigh, 'orange', TH, 40, 64, m.chart(.42, .72, thighed, sd + 11), .010, True, (.11, .01, .78), own, 'legs'); m.trim(thigh, lambda q: (.003, q), .0056, 'rust', TH, own, 'legs', n=90)
    inset = lambda t, s: (lambda d: THIGH(mix(top(d) - .022, mix(.845, .800, s) + .03 * np.abs(2 * s - 1) ** 2, t), d, .003 + .007 * np.sin(np.pi * np.clip(s, 0, 1)) ** .5))(mix(108, 156, s) + 6 * t)
    def insets(c): w, h = c.wide, c.high; rim(c, .005, .0016); slots(c, w * .5, h * .42, w * .5, .006, 5); screws(c, [(w * .2, h * .12), (w * .8, h * .12), (w * .5, h * .85)])
    m.sheet(inset, 'gold' if R else 'brass', TH, 16, 16, m.chart(.17, .10, insets, sd + 12), .007, centre=(.11, .01, .9), at=own, atlas='legs')
    if not R:       # a repair: a grey plate, welded and bolted over whatever went through here
        patch = lambda t, s: (lambda d: THIGH(mix(.800, .690, t) + .010 * s * (1 - t), d, .004))(mix(203, 252, s) - 7 * t)
        def patched(c): w, h = c.wide, c.high; weld(c, [(.004, .004), (w - .004, .004), (w - .004, h - .004), (.004, h - .004)], .004, .003, True); [rivet(c, x, y, .006, .003) for x, y in ((.016, .018), (w - .016, .016), (w - .018, h - .016), (.018, h - .018), (w * .5, .015))]; dent(c, w * .4, h * .6, .02, .006)
        m.sheet(patch, 'steel', TH, 14, 16, m.chart(.112, .092, patched, sd + 13), .004, centre=(.11, .01, .75), at=own, atlas='legs')
    m.lathe((.118, .004, 1.000), (.100, .026, .56), [(0, 0), (.060, .004), (.070, .03), (.070, .060), (.056, .075), (.050, .20), (.058, .30), (.052, .44), (0, .44)], 'iron', TH, 22, .004, own, 'legs'); m.lathe((.050, .004, .972), (.2, .004, .972), [(0, 0), (.056, 0), (.060, .010), (.060, .105), (.052, .125), (0, .125)], 'iron', TH, 24, .003, own, 'legs')
    m.piston((.085, -.098, .985), (.112, -.092, .800), .0135, bn('Pelvis'), TH, own, own, 'legs'); m.part(pipe([(.142, -.075, .955), (.160, -.112, .905), (.150, -.108, .845), (.138, -.080, .800)], .0085, 9, None, 14, .24), 'rubber', TH, own, 'legs')
    # ---- knee
    KW = {TH: .45, CA: .55}; m.lathe((.026, .028, .513), (.2, .028, .513), [(0, 0), (.040, 0), (.048, .006), (.048, .026), (.038, .032), (.038, .112), (.048, .118), (.048, .140), (.042, .147), (0, .147)], 'iron', KW, 26, .003, own, 'legs'); m.lathe((.170, .028, .513), (.3, .028, .513), [(0, 0), (.028, 0), (.030, .006), (.022, .012), (.012, .013), (0, .013)], 'gold', KW, 18, .002, own, 'legs')
    m.sheet(lambda t, s: THIGH(mix(.590, .430, t), s * 360, -.010 + .008 * np.abs(np.sin(t * np.pi * 6)) ** .7), 'rubber', lambda v: (lambda a: {TH: 1 - a, CA: a})(ease(.555, .485, v[:, 2])), 32, 28, None, 0, True, (.10, .02, .52), own, 'legs')
    kc = np.array((.106, .112, .517)); ko = kc + (.0, 1, .12)
    m.part(round_box(.106, .050, .100, .014), 'iron', KW, own @ move(.106, .088, .515), 'legs'); m.lathe(kc, ko, [(0, .010), (.058, .010), (.062, .014), (.062, .022), (.056, .026), (.048, .025), (.044, .030), (.030, .037), (0, .040)], 'orange' if R else 'steel', KW, 36, .003, own, 'legs'); m.part(hoop(.0585, .0072, 44, 10), 'gold', KW, own @ frame(kc + (0, .022, .0026), ko, (0, 0, 1)), 'legs'); m.bolt(kc + (0, .040, .005), (0, 1, .12), KW, .010, at=own, atlas='legs', head='hex')
    for x in (-.060, .060): m.part(slab([(-.012, -.040), (.012, -.040), (.012, .034), (0, .046), (-.012, .034)], .014, .003), 'iron', KW, own @ move(.106 + x * 1.12, .068, .512) @ turn('Z', 90), 'legs'); m.bolt((.106 + x * 1.24, .068, .520), (np.sign(x), 0, 0), KW, .0055, at=own, atlas='legs')
    # ---- calf
    ctop = lambda deg: rings(deg, (0, .462), (60, .470), (120, .486), (180, .474), (240, .486), (300, .470)); calf = lambda t, s: (lambda d: CALF(mix(ctop(d), .124 + .022 * np.cos(np.radians(d * 2)), t), d, .004 * ease(.94, 1, t)))(s * 360 + 270)
    def calfed(c):
        w, h = c.wide, c.high; at = lambda deg: ((deg - 270) % 360) / 360 * w; rim(c, .007, .0022, left=False, right=False); [seam(c, [(at(a), 0), (at(a + .1), h)], .002, .003) for a in (70, 112, 248, 290)]; c.height -= .0026 * np.exp(-((c.y - h * .84) / .002) ** 2); slots(c, at(90), h * .60, .040, .0055, 6, .005); panel(c, [(at(340), h * .52), (at(359), h * .52), (at(355), h * .78), (at(344), h * .78)], .002); rivets(c, (at(120), h * .92), (at(240), h * .92), .024, r=.0035)
        if R: dent(c, at(130), h * .4, .026, .010)
        else: weld(c, [(at(236), h * .30), (at(228), h * .44), (at(236), h * .58)]); dent(c, at(55), h * .4, .028, .011)
    m.sheet(calf, 'rust', CA, 34, 56, m.chart(.32, .60, calfed, sd + 15), .009, True, (.10, 0, .32), own, 'legs')
    shin = lambda t, s: CALF(mix(.452 - .016 * np.abs(2 * s - 1) ** 2, .186 + .030 * np.abs(2 * s - 1) ** 2, t), mix(147, 213, s), .006 + .012 * np.cos((s - .5) * np.pi) ** 2.2 * (.4 + .6 * np.sin(np.pi * np.clip(t * .8 + .1, 0, 1))))
    def shinned(c): w, h = c.wide, c.high; rim(c, .0055, .0018); panel(c, [(w * .22, h * .12), (w * .78, h * .12), (w * .66, h * .44), (w * .34, h * .44)], .0030); seam(c, [(0, h * .56), (w * .5, h * .50), (w, h * .56)], .0018, .0028); screws(c, [(w * .12, h * .06), (w * .88, h * .06), (w * .14, h * .92), (w * .86, h * .92)]); dent(c, w * .6, h * .7, .016, .007)
    m.sheet(shin, 'rust', CA, 28, 20, m.chart(.26, .12, shinned, sd + 16), .008, centre=(.10, 0, .32), at=own, atlas='legs')
    heart = lambda t, s: (lambda d, e: CALF(mix(.470 - .020 * np.cos(e * np.pi * .5), mix(.300, .372, e ** 1.2), t), d, .006 + .006 * np.sin(np.pi * np.clip(s, 0, 1)) ** .6))(mix(-66, 66, s) * (1 - .34 * t), np.abs(2 * s - 1))
    def hearted(c): w, h = c.wide, c.high; rim(c, .0055, .0018); seam(c, [(w * .5, 0), (w * .5, h)], .002, .003); panel(c, [(w * .60, h * .20), (w * .82, h * .18), (w * .78, h * .50), (w * .60, h * .66)], .002); panel(c, [(w * .40, h * .20), (w * .18, h * .18), (w * .22, h * .50), (w * .40, h * .66)], .002)
    m.sheet(heart, 'orange', CA, 20, 32, m.chart(.16, .20, hearted, sd + 17), .008, centre=(.10, 0, .38), at=own, atlas='legs'); m.trim(heart, 'bottom', .0062, 'gold', CA, own, 'legs', n=36)
    for a, on in ((90, True), (270, R)):          # brass at the sides; one is gone and shows the works
        if on:
            f = lambda t, s, a=a: CALF(mix(.352, .216, t) + .012 * s, a + mix(-19, 17, s) * (1 - .35 * t), .005 + .004 * np.sin(np.pi * s)); m.sheet(f, 'gold', CA, 14, 10, m.chart(.14, .06, insets, sd + 18 + a), .007, centre=(.10, 0, .28), at=own, atlas='legs')
        else: m.part(block(.010, .050, .110, .003), 'inside', CA, own @ move(.024, -.012, .285), 'legs'); [m.part(pipe([(.020, y, .335), (.014, y + .006, .285), (.022, y - .004, .235)], .0048, 7), q, CA, own, 'legs') for y, q in ((-.026, 'copper'), (-.010, 'rubber'), (.004, 'rubber'))]
    for z, a, L in (((.300, 126, .030), (.250, 236, .038), (.205, 122, .034), (.315, 240, .022), (.180, 238, .026)) if R else ((.305, 128, .034), (.255, 234, .004), (.200, 124, .026), (.325, 238, .030))): p, o = CALF(z, a, .0), CALF(z, a, .1); m.lathe(p, o, [(0, 0), (.0135, 0), (.0135, .010), (.0095, .013), (.0014 if L > .01 else .0085, .013 + L), (0, .013 + L)], 'gold' if L > .03 else 'bolt', CA, 10, .001, own, 'legs')
    # ---- ankle
    AK = np.array((.094, -.026, .100)); m.lathe((.094, -.022, .175), AK, [(0, 0), (.050, 0), (.050, .014), (.040, .020), (.040, .034), (.046, .040), (.046, .048), (.030, .056), (0, .06)], 'iron', CA, 22, .002, own, 'legs'); m.lathe((.048, -.026, .100), (.2, -.026, .100), [(0, 0), (.034, 0), (.036, .010), (.030, .016), (.030, .076), (.036, .082), (.034, .092), (0, .092)], 'iron', FO, 22, .002, own, 'legs')
    for p, q, r in (((.094, -.092, .208), (.094, -.098, .066), .0125), ((.152, -.018, .200), (.150, -.012, .066), .0100), ((.036, -.018, .200), (.040, -.010, .066), .0100), ((.128, .036, .190), (.128, .052, .070), .0085), ((.062, .036, .190), (.066, .052, .070), .0085)): m.piston(p, q, r, CA, FO, own, own, 'legs', .56, 'gold' if r > .009 else 'brass')
    # ---- foot: a black block with a great claw, lesser ones about it, and spurs
    def body(t, s): d = s * 2 * np.pi; y = mix(-.098, .092, t); e = 2.8; c, n = np.cos(d), np.sin(d); g = (np.abs(c) ** e + np.abs(n) ** e) ** (-1 / e); a = np.interp(t, [0, .10, .4, .8, 1], [.030, .052, .064, .062, .046]); h = np.interp(t, [0, .12, .45, .8, 1], [.024, .044, .056, .044, .028]); z = np.interp(t, [0, .4, 1], [.046, .060, .040]); return np.stack([.097 + .012 * t + a * g * c, y, np.maximum(z + h * g * n, .004)], -1)
    def footed(c): w, h = c.wide, c.high; [seam(c, [(0, h * k), (w, h * k)], .002, .0034) for k in (.26, .52, .76)]; rivets(c, (0, h * .64), (w, h * .64), .024, r=.0036); [panel(c, [(w * q - .02, h * .32), (w * q + .02, h * .32), (w * q + .016, h * .47), (w * q - .016, h * .47)], .003) for q in (.25, .08, .5)]
    m.sheet(body, 'iron', lambda v: (lambda a: {FO: 1 - a, TO: a})(ease(.05, .085, v[:, 1])), 26, 36, m.chart(.20, .30, footed, sd + 20), 0, True, (.10, 0, .04), own, 'legs'); m.part(round_box(.060, .020, .036, .007), 'iron', FO, own @ move(.096, -.096, .040), 'legs')
    for a, r, z, x in ((20, .074, .098, .030), (75, .070, .104, .034), (128, .076, .096, .028), (182, .078, .092, .034), (236, .076, .100, .028), (292, .070, .104, .032), (335, .075, .096, .026)):
        c, n = math.sin(math.radians(a)), -math.cos(math.radians(a)); at = own @ move(.098 + r * c, -.012 + r * 1.05 * n, z) @ turn('Z', a + 4) @ turn('X', 14); m.part(round_box(x, .026, .044, .006, 2), 'iron', FO, at, 'legs'); m.bolt((0, -.012, .006), (0, -1, 0), FO, .0068 if a != 128 else .0045, 'gold' if a in (75, 182, 292) else 'bolt', at, 'legs')
    def claw(root, way, L, w, h, mat, bone, drop, collar=1.25):
        r, y = np.array(root, float), np.array(way, float); y /= np.linalg.norm(y); pts = [r - y * .014, r + y * L * .25 + (0, 0, h * .22), r + y * L * .62 + (0, 0, -.18 * drop), r + y * L * .90 + (0, 0, -.66 * drop), r + y * L + (0, 0, -drop)]
        m.part(swept(pts, lambda t: np.array([(-w, -h * .7), (w, -h * .7), (w * .94, h * .15), (w * .42, h * .92), (0, h * 1.08), (-w * .42, h * .92), (-w * .94, h * .15)]) * max(1 - t ** 1.9, .05), (0, 0, 1), 18), mat, bone, own, 'legs', 1.2); fr = frame(r - y * .020, r + y, (0, 0, 1)); m.part(round_box(w * 2 * collar, h * 2 * collar, .030, min(w, h) * .5), 'iron', bone, own @ fr @ move(0, 0, .010), 'legs')
        n = np.cross(y, (0, 0, 1)); [m.bolt(r + n * q * w * collar - y * .010, n * q, bone, .0048, at=own, atlas='legs') for q in (-1, 1)]
    claw((.110, .088, .040), (.10, 1, 0), .196, .0300, .0270, 'steel', TO, .036); claw((.146, .062, .034), (.62, .80, 0), .116, .0185, .0175, 'steel', TO, .028); claw((.070, .066, .034), (-.42, .90, 0), .106, .0180, .0170, 'steel', TO, .028); claw((.150, .000, .036), (1, .12, 0), .084, .0160, .0155, 'steel', FO, .030)
    claw((.120, -.092, .040), (.45, -.9, 0), .082, .0165, .0155, 'steel', FO, .034); claw((.072, -.092, .040), (-.35, -.94, 0), .076 if R else .034, .0165, .0155, 'steel', FO, .034 if R else .008)

def make():
    m = Machine('robot_man'); trunk(m); head(m); side(m, 1); side(m, -1); return m
LIGHTS = {'eye': dict(tone='ff2a12', glow=5., dark='5a0a04'), 'eye2': dict(tone='c81a0a', glow=2.2, dark='3a0804'),
    'orange': dict(kind='paint', tone='ea8a34', alt='a85a1e', pale='ffcf8a', under='2e1a10', metal=.62, rough=.24), 'gold': dict(kind='metal', tone='e8c266', alt='a57f38', bright='fff0bd', rough=.24, rust=.24, rot='33250f'), 'steel': dict(kind='metal', tone='eceeec', alt='c2c5c3', bright='ffffff', rough=.20, rust=.12), 'dull': dict(kind='metal', tone='babdb7', alt='82847e', bright='eeefe9', rough=.28, rust=.42), 'iron': dict(kind='metal', tone='3b3832', alt='201e1a', bright='8a867b', rough=.38, rust=.30)}
# How it stands in the original: legs apart, hands off the hips. Degrees about the body's own axes (X right, Y forward, Z up), on top of 'stand'.
STANCE = {'Spine': (-2, 0, 0), 'Spine1': (-3, 2, 0), 'Spine2': (-2, 0, 3), 'R Clavicle': (0, 7, 0), 'R Thigh': (6, -21, -6), 'L Thigh': (4, 21, 8), 'R Calf': (-10, 19, 0), 'L Calf': (-8, -19, 0), 'R Foot': (4, 2, -4), 'L Foot': (4, -2, 6), 'R UpperArm': (12, -24, 0), 'L UpperArm': (16, 17, 0), 'R Forearm': (10, 8, 0), 'L Forearm': (20, -8, 0), 'Head': (2, 0, -4)} | {f'{k} Finger{i}{j}': (0, (q + 4 * i) * (1 if k == 'R' else -1), 0) for k in 'RL' for i in (1, 2, 3, 4) for j, q in (('', 14), ('1', 26), ('2', 20))}
def poses(): return {k: BN.moves(*v) for k, v in dict(stand=['stand'], walk=['stand', 'walk1'], walk2=['stand', 'walk2'], rifle=['stand', 'rifle'], heavy=['stand', 'heavy'], launch=['stand', 'launch'], punch=['stand', 'punch'], sneak=['stand', 'sneak'], auto=['stand', 'auto']).items()} | {'stance': BN.turned(STANCE, 'stand')}
if __name__ == '__main__':
    what = sys.argv[sys.argv.index('--') + 1:] or ['clay']; clean(); t0 = time.time(); m = make(); lo = np.min([q['v'].min(0) for q in m.parts], 0); hi = np.max([q['v'].max(0) for q in m.parts], 0); count(m); print('triangles', m.triangles(), 'parts', len(m.parts), 'from', lo.round(3), 'to', hi.round(3), '%.0f s' % (time.time() - t0), flush=True); P = poses(); stage()
    if what[0] in ('clay', 'colour'):
        mats = clay(m) if what[0] == 'clay' else stuffs(m, LIGHTS); assemble(m, mats, pose=P['stance'])
        for n, d in (('a', 180), ('b', 135), ('c', 45)): look(f'{OUT}/c_{n}.png', (0, 0, .92), d, 0, 0, (700, 900), 60, 14, 2.2, True)
        look(f'{OUT}/c_e.png', (0, 0, .90), 146, 4.6, 1.5, (720, 960), 62, 18)
    if what[0] == 'near':
        which = what[1] if len(what) > 1 else 'abcd'
        mats = stuffs(m, LIGHTS); assemble(m, mats, pose=P['stance'])
        for n, at, d, far, h in [r for r in (('a', (0, .05, 1.48), 150, 1.7, 1.62), ('b', (.2, 0, 1.1), 120, 1.7, 1.25), ('c', (.05, 0, .35), 145, 1.8, .8), ('d', (0, 0, 1.4), -20, 1.8, 1.7)) if r[0] in which]: look(f'{OUT}/c_{n}.png', at, d, far, h, (760, 860), 55, 12)
        beside([f'{OUT}/c_{n}.png' for n in which], f'{OUT}/man_near.jpg', 860)
    if what[0] == 'poses':
        mats = clay(m)
        for i, p in enumerate(('walk', 'walk2', 'rifle', 'heavy', 'launch', 'punch', 'sneak')): assemble(m, mats, pose=P[p], offset=(-i * 1.15, 0, 0), tag=p)
        look(f'{OUT}/man_poses.jpg', (-3.45, 0, .85), 160, 11, 1.7, (2200, 760), 48, 10)
    if what[0] == 'bake':
        used = {b for q in m.parts for b in shares(q['bone'], q['v'][:1])} | {b for q in m.parts if callable(q['bone']) for b in shares(q['bone'], q['v'])}; up = {n: p for n, p, _ in BN.bones}
        for b in list(used):
            while up[b] and up[b] != 'Scene Root': b = up[b]; used.add(b)
        arm = rig('humanoid_robot', {n: (p if p in used else None, tuple(REST[n])) for n, p, _ in BN.bones if n in used})
        for o in [o for o in bpy.data.objects if o.name.startswith('floor')]: o.hide_render = True
        made = assemble(m, stuffs(m, LIGHTS), arm=arm); drawn_on(list(made.values())); show = [posed(o, P['stance']) for o in made.values()]; [setattr(o, 'hide_render', True) for o in made.values()]
        for n, d in (('a', 180), ('b', 135), ('c', 45)): look(f'{OUT}/c_{n}.png', (0, 0, .92), d, 0, 0, (700, 900), 60, 24, 2.2, True)
        look(f'{OUT}/c_e.png', (0, 0, .90), 146, 4.6, 1.5, (720, 960), 62, 32); [bpy.data.objects.remove(o) for o in show]; [setattr(o, 'hide_render', False) for o in made.values()]; deliver(arm, list(made.values()), 'humanoid_robot', False)
    if what[0] == 'bake':      # the finished one in the poses it will really take
        bpy.ops.wm.open_mainfile(filepath=f'{metal.ROOT}/art/tactics/robots/humanoid_robot.blend'); stage(); made = [o for o in bpy.data.objects if o.type == 'MESH' and o.vertex_groups]; [setattr(o, 'hide_render', True) for o in made]
        for i, p in enumerate(('walk', 'walk2', 'rifle', 'heavy', 'launch', 'punch', 'sneak')): [posed(o, P[p], (-i * 1.15, 0, 0)) for o in made]
        look(f'{OUT}/man_poses.png', (-3.45, 0, .85), 160, 11, 1.7, (2200, 760), 48, 16)
