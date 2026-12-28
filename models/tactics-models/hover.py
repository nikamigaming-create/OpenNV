"""The hover robot: three copper lobes swept back to a point like the wing cases of a beetle, a lit eye, three horns below and a small gun under its chin;
it hangs in the air on a fan. Faces -Y, its left is +X."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from metal import *
mix = lambda a, b, t: a + (b - a) * t
EXTRA = {'rose': dict(kind='metal', tone='a5705a', alt='62412f', bright='f0c8a8', rough=.27, rust=.38, rot='25130c'), 'bark': dict(kind='metal', tone='6d4738', alt='402921', bright='a87c64', rough=.40, rust=.55, rot='21120c'), 'silver': dict(kind='metal', tone='b8b6a4', alt='7a7b6c', bright='e9e8d8', rough=.30, rust=.42, rot='4a4230'), 'moss': dict(kind='metal', tone='67675a', alt='3d3d33', bright='b4b4a0', rough=.42, rust=.55, rot='2b2417'),
    'eye': dict(tone='c8201a', glow=1.5, dark='3c0505'), 'pupil': dict(tone='ffb09a', glow=4., dark='a01c10'), 'lamp': dict(tone='e8dcc0', glow=.55, dark='8c8a80'), 'coil': dict(tone='ff3216', glow=3.5, dark='5a0a04')}
H, Z = 'hips', 1.050
def joints(): return {'hips': (None, (0, 0, Z + .10)), 'lobe_l': ('hips', (.075, .270, Z + .06)), 'lobe_r': ('hips', (-.075, .270, Z + .06)), 'gun': ('hips', (0, -.12, Z - .035)), 'fan': ('hips', (0, .03, Z - .05)), 'eye': ('hips', (0, -.262, Z + .118))}
Y = lambda t: mix(-.300, .345, t)
def lobe(t, s, axis, w, h, out=0., lean=0., keel=0.):
    """One lobe: t from its nose to its tail, s over it from its right edge to its left. axis: x at nose and tail."""
    q = np.clip(t, 0, 1); full = np.where(q < .30, np.clip(1 - (1 - q / .30) ** 2.4, 0, 1) ** .52, (1 - .52 * np.clip((q - .30) / .62, 0, 1) ** 2.2) * np.clip(1 - np.clip((q - .82) / .185, 0, 1) ** 2.6, 0, 1) ** .55) * .98 + .02; d = np.radians(mix(-98, 98, s)); a = w * full + out; b = h * full + out; x = a * np.sin(d); z = b * np.cos(d) ** 1.0 if False else b * np.cos(d); crest = np.interp(q, [0, .1, .35, .6, 1], [.018, .010, 0, .010, .045]) 
    ridge = keel * np.exp(-((s - .5) / .055) ** 2) * np.sin(np.pi * q) ** .5; return np.stack([mix(axis[0], axis[1], q ** 1.15) + x * math.cos(lean) + z * math.sin(lean), Y(q) * 1.0 + 0 * x, Z + crest + z * math.cos(lean) - x * math.sin(lean) * .55 + ridge], -1)
def creased(seed, marks, extra):
    def draw(c):
        w, h = c.wide, c.high; r = np.random.default_rng(seed)
        # long creases drawn together at nose and tail, each a step as if one strake lay under the next
        for x in marks:
            line = w * .5 + (x - .5) * w * (.35 + .65 * np.sin(np.pi * np.clip(c.y / h, .02, .98)) ** .6); d = c.x - line; keep = np.interp(c.y / h, [0, .06, .16, .9, 1], [0, .2, 1, 1, .3]); c.height -= keep * .0070 * np.exp(-(d / .0036) ** 2); c.height += keep * (.0044 * np.exp(-np.clip(d, 0, 9) / .022) * (d > 0) - .0022 * np.exp(-np.clip(-d, 0, 9) / .016) * (d < 0))
        for y in (.30, .66): d = c.y - h * y - .014 * np.cos((c.x / w - .5) * np.pi); c.height -= .0028 * np.exp(-(d / .0019) ** 2); c.height += .0012 * np.exp(-((d - .0075) / .003) ** 2)
        for y in (.335, .695): rivets(c, (w * .08, h * y - .004), (w * .92, h * y - .004), .034, r=.0036)
        rim(c, .006, .0022, top=False, bottom=False)
        for _ in range(6): dent(c, w * r.uniform(.1, .9), h * r.uniform(.12, .85), r.uniform(.009, .022), r.uniform(.003, .007))
        extra(c)
    return draw
def make():
    m = Machine('hover_robot', .0008); C = (0, 0, Z + .05)
    def middle(c):
        w, h = c.wide, c.high; [panel(c, rect(w * (.5 + .062 * i) - .011, h * (.36 + .062 * j) - .009, .020, .017) if False else [(w * (.5 + .066 * i) - .0105, h * (.375 + .058 * j) - .0085), (w * (.5 + .066 * i) + .0105, h * (.375 + .058 * j) - .0085), (w * (.5 + .066 * i) + .0105, h * (.375 + .058 * j) + .0085), (w * (.5 + .066 * i) - .0105, h * (.375 + .058 * j) + .0085)], -.0060) for i in (-1, 0, 1) for j in range(4) if (i, j) != (1, 3)]; weld(c, [(w * .72, h * .48), (w * .69, h * .57), (w * .73, h * .64)]); stencil(c, '4', w * .30, h * .44, .040); hole(c, w * .35, h * .74, .0055)
    mid = lambda t, s: lobe(t, s, (0, 0), .190, .295, 0, 0, .004); m.sheet(mid, 'rose', H, 46, 52, m.chart(.80, .70, creased(1, (.13, .27, .73, .87), middle), 1), .007, centre=C)
    for x, k, q in ((1, 'lobe_l', 'rose'), (-1, 'lobe_r', 'rose')):
        f = lambda t, s, x=x: lobe(t, s, (x * .222, x * .150), .152, .182, 0, x * .32); g = lambda c, x=x: (dent(c, c.wide * (.6 if x > 0 else .35), c.high * .45, .036, .012), panel(c, [(c.wide * .40, c.high * .36), (c.wide * .60, c.high * .36), (c.wide * .58, c.high * .60), (c.wide * .42, c.high * .60)], .0032) if x < 0 else hole(c, c.wide * .40, c.high * .52, .0065), screws(c, [(c.wide * .42, c.high * .38), (c.wide * .58, c.high * .38), (c.wide * .56, c.high * .58)]) if x < 0 else weld(c, [(c.wide * .30, c.high * .40), (c.wide * .37, c.high * .50), (c.wide * .33, c.high * .60)]))
        m.sheet(f, q, k, 44, 40, m.chart(.74, .50, creased(5 + x, (.20, .42, .66) if x > 0 else (.22, .45, .70), g), 4 + x), .007, centre=(x * .16, 0, Z + .04))
        # a pale strip along the front of each lobe, next to the eye's shell, and a small vent in the flank
        S = lambda t, s, x=x: lobe(mix(.045, .24, t), mix(.185, .222, s) if x > 0 else mix(.778, .815, s), (x * .222, x * .150), .152, .182, .0065, x * .32); m.sheet(S, 'lamp', k, 14, 6, None, .003, centre=(x * .16, 0, Z)); m.sheet(lambda t, s, x=x: lobe(mix(.03, .26, t), mix(.168, .240, s) if x > 0 else mix(.760, .832, s), (x * .222, x * .150), .152, .182, .0035, x * .32), 'iron', k, 14, 8, None, .003, centre=(x * .16, 0, Z))
        for i in range(3 if x > 0 else 2): m.part(round_box(.012, .062 - .010 * i, .012, .004), 'silver', k, frame(lobe(np.array(.46 + .05 * i), np.array(.80 if x > 0 else .20), (x * .222, x * .150), .152, .182, -.002, x * .32), lobe(np.array(.46 + .05 * i), np.array(.80 if x > 0 else .20), (x * .222, x * .150), .152, .182, .2, x * .32), (0, -1, 0)))
        # what the lobe hides: a red-hot coil gun beside the eye, seen only when the lobe swings out
        G = frame((x * .150, -.02, Z + .072), (x * .158, -1., Z + .060), (0, 0, 1)); m.part(turned([(0, 0), (.036, 0), (.036, .06), (.028, .066), (.028, .168), (.036, .172), (.036, .190), (.020, .190), (.020, .15), (0, .15)], 24, .002), 'iron', H, G); [m.part(hoop(.0305, .0052, 26, 7), 'coil', H, G @ move(0, 0, .080 + .020 * i)) for i in range(4 if x > 0 else 5)]
    # the rim: a silver lip that follows the three lobes, and the dark belly inside it
    a = np.linspace(0, 2 * np.pi, 72, endpoint=False); ring = np.c_[.336 * np.sign(np.sin(a)) * np.abs(np.sin(a)) ** .82 * (1 - .50 * np.clip(-np.cos(a) * -1, 0, 1) ** 1.6 * 0 - .30 * np.clip(-np.cos(a), 0, 1) ** 1.8), .010 - .285 * np.cos(a) * np.where(np.cos(a) > 0, 1 - .10 * np.abs(np.sin(2 * a)), 1.10)]
    R = lambda u: np.stack([np.interp(np.mod(u, 1) * 72, range(73), np.r_[ring[:, i], ring[0, i]]) for i in (0, 1)], -1)
    def lip(t, s): p = R(s); k = mix(1.005, .955, t)[..., None]; return np.concatenate([p * k, (Z + .012 - .032 * t + .012 * np.clip(p[..., 1], 0, 1) * 3)[..., None]], -1)
    m.sheet(lip, 'silver', H, 8, 90, m.chart(.036, 1.9, lambda c: (rivets(c, (0, .018), (c.wide, .018), .036, r=.0042), [dent(c, c.wide * q, .02, .020, .006) for q in (.13, .37, .52, .81)]), 21), .012, True, C)
    def belly(t, s): p = R(s) * mix(.97, .30, t)[..., None]; return np.concatenate([p, (Z - .016 - .050 * np.sin(np.pi / 2 * np.clip(t * 1.25, 0, 1)) + .0 * t)[..., None]], -1)
    m.sheet(belly, 'bark', H, 18, 72, m.chart(.22, 1.6, lambda c: ([seam(c, [(c.wide * q, 0), (c.wide * q, c.high)], .002, .003) for q in (.08, .21, .33, .46, .58, .71, .83, .95)], rivets(c, (0, c.high * .3), (c.wide, c.high * .3), .04, r=.0042), dent(c, c.wide * .3, c.high * .6, .03, .010)), 22), .006, True, (0, 0, Z + .2))
    F = move(0, .030, 0); m.lathe((0, .030, Z - .035), (0, .030, 0), [(.090, 0), (.128, 0), (.132, .012), (.132, .046), (.124, .054), (.112, .054), (.106, .044), (.104, .006)], 'iron', H, 48, .003); m.lathe((0, .03, Z - .038), (0, .03, 0), [(0, 0), (.030, 0), (.032, .020), (.022, .034), (0, .038)], 'silver', 'fan', 22, .003)
    for i in range(7): q = math.radians(i * 360 / 7); m.part(slab([(.024, -.012), (.100, -.018), (.100, .016), (.024, .010)], .004, .001), 'dull', 'fan', move(0, .03, Z - .056) @ turn('Z', math.degrees(q)) @ turn('X', 62))
    for i in range(3): m.part(round_box(.236, .010, .006, .002), 'iron', H, move(0, .03, Z - .084) @ turn('Z', 60 * i + 15))
    # horns: two in front, one behind, not quite alike
    for x, y, L, seed in ((.272, -.105, .215, 1), (-.272, -.110, .200, 2), (0, .262, .205, 3)):
        o = np.array((x, y, Z - .010)); d = np.array((x * .03, -.030 if y < 0 else .030, -L)); P = curve([o, o + d * .4 + (x * .06, 0, 0), o + d], 14); m.part(swept(P, lambda t: (lambda w, h: np.array([(-w, -h * .6), (-w * .5, -h), (w * .5, -h), (w, -h * .6), (w * .8, h * .7), (0, h), (-w * .8, h * .7)]))(np.interp(t, [0, .5, 1], [.044, .036, .011]), np.interp(t, [0, .5, 1], [.034, .028, .008])), (0, 1, 0)), 'bark', H); m.lathe(o + (0, 0, .012), o + d + (0, 0, .012), [(0, 0), (.052, 0), (.055, .008), (.055, .022), (.046, .030), (0, .030)], 'silver', H, 26, .003); m.lathe(o + d * .52, o + d * 1.2, [(0, 0), (.0385, 0), (.0395, .010), (.0345, .018), (0, .018)], 'silver' if seed != 2 else 'copper', H, 20, .002); [m.bolt(o + (.0545 * math.cos(q), .0545 * math.sin(q), -.003), (math.cos(q), math.sin(q), 0), H, .0048) for q in np.radians([20, 100, 190, 280])]
    m.part(pipe([(.262, -.075, Z - .025), (.225, -.035, Z - .085), (.16, -.02, Z - .078), (.12, .0, Z - .055)], .0075, 8, None, 22, .2), 'rubber', H); m.part(pipe([(-.262, -.080, Z - .025), (-.22, -.05, Z - .075), (-.15, -.04, Z - .070), (-.115, .0, Z - .052)], .0062, 8), 'copper', H)
    # the eye in its silver ring, and three lit slits over it like a brow
    e = np.array((0, -.262, Z + .112)); E = frame(e, e + (0, -1, .16), (0, 0, 1)); m.part(turned([(0, -.03), (.066, -.03), (.071, .006), (.071, .030), (.063, .040), (.053, .040), (.049, .024), (0, .022)], 40, .003), 'silver', H, E); [m.bolt((.060 * math.cos(q), .060 * math.sin(q), .039), (0, 0, 1), H, .0040, at=E) for q in np.radians([30, 92, 150, 212, 268, 330])]; m.part(turned([(.049, .020), (.045, .036), (.030, .047), (.014, .052), (0, .053)], 32, 0), 'eye', 'eye', E); m.part(turned([(0, .0475), (.019, .0475), (.014, .054), (0, .056)], 18, 0), 'pupil', 'eye', E @ move(-.006, .006, 0))
    for i, u in enumerate((.405, .50, .595)): m.sheet(lambda t, s, u=u, i=i: mid(mix(.165 - .012 * (i == 1), .275, t), u + (s - .5) * .015) + np.array((0, -.004, .004)), 'lamp', H, 8, 6, None, .003, centre=C); m.sheet(lambda t, s, u=u, i=i: mid(mix(.150 - .012 * (i == 1), .290, t), u + (s - .5) * .032) + np.array((0, -.002, .002)), 'iron', H, 8, 6, None, .003, centre=C)
    # the small gun under the chin, in a yoke
    G = frame((0, -.150, Z - .060), (0, -1., Z - .085), (0, 0, 1)); m.part(round_box(.185, .075, .140, .012), 'iron', 'gun', G @ move(0, 0, -.010)); m.part(round_box(.200, .018, .055, .004), 'silver', 'gun', G @ move(0, .020, -.012)); [m.part(slab([(-.03, -.03), (.03, -.03), (.022, .045), (-.022, .045)], .010, .002), 'iron', H, move(x, -.145, Z - .052) @ turn('Z', 90)) for x in (.104, -.104)]; [m.bolt((x, -.145, Z - .060), (x, 0, 0), H, .010, 'brass', head='hex') for x in (.110, -.110)]
    for x, L in ((.022, .125), (-.022, .112)): m.part(turned([(0, .04), (.0165, .04), (.0165, .070), (.0115, .076), (.0115, L - .018), (.0150, L - .016), (.0150, L), (.0085, L), (.008, L - .025), (0, L - .025)], 18, .0012), 'steel' if x > 0 else 'dull', 'gun', G @ move(x, -.004, 0))
    m.part(pipe([(.05, -.10, Z - .062), (.085, -.055, Z - .082), (.080, -.01, Z - .080), (.06, .02, Z - .07)], .0095, 8, None, 18, .25), 'brass', H)
    # tail: a joint where the lobes meet, with a plug and a whip of cable end
    m.lathe((0, .325, Z + .070), (0, .44, Z + .065), [(0, 0), (.046, 0), (.050, .010), (.050, .026), (.036, .036), (.030, .052), (.018, .056), (0, .056)], 'silver', H, 30, .003); m.part(pipe([(.018, .355, Z + .05), (.050, .395, Z + .005), (.070, .350, Z - .035), (.040, .300, Z - .04)], .0070, 8), 'rubber', H)
    return m
def moves(mv, objs):
    spin = lambda t, k: (0, 0, 360 * k * t)
    def idle(t): return {H: (2.2 * wave(t, 1, .2), 3.0 * wave(t, 1, .55), 2.5 * wave(t)), 'gun': (4 * wave(t, 2), 0, 0), 'lobe_l': (0, 0, .8 * wave(t, 2)), 'lobe_r': (0, 0, -.8 * wave(t, 2, .1)), 'fan': spin(t, 12)}, {H: (.022 * wave(t, 1, .3), .012 * wave(t, 2), .030 * wave(t, 2, .15))}, None
    mv.clip('idle', 100, idle)
    def walk(t): return {H: (11 + 1.6 * wave(t, 2), 3.2 * wave(t), 1.6 * wave(t, 1, .25)), 'gun': (-9, 0, 0), 'fan': spin(t, 5)}, {H: (.018 * wave(t), 0, .020 * wave(t, 2, .1) - .01)}, None
    mv.clip('walk', 40, walk)
    def turning(t): return {H: (2, 7 + 1.5 * wave(t), 0), 'fan': spin(t, 3)}, {H: (0, 0, .012 * wave(t))}, None
    mv.clip('turn', 24, turning)
    def attack(t):
        o = key(t, (0, 0), (.20, 1), (.84, 1), (1, 0)); k = sum(key(t, (0, 0), (.30 + .13 * i, 0), (.32 + .13 * i, 1), (.40 + .13 * i, 0), (1, 0)) for i in range(4)); return {H: (6 * o - 3.0 * k, 0, 0), 'lobe_l': (0, -5 * o, 17 * o + 2 * k), 'lobe_r': (0, 5 * o, -17 * o - 2 * k), 'gun': (-3 * o, 0, 0), 'fan': spin(t, 5)}, {H: (0, .030 * k, -.02 * o), 'gun': (0, .016 * k, 0)}, None
    mv.clip('attack', 42, attack)
    def hit(t): k = key(t, (0, 0), (.16, 1), (.45, -.4), (.7, .15), (1, 0)); return {H: (-16 * k, 13 * k, 18 * k), 'lobe_l': (0, 0, 5 * abs(k)), 'fan': spin(t, 2)}, {H: (.03 * k, .13 * k, -.10 * abs(k))}, None
    mv.clip('hit', 18, hit)
    # the fan dies, it swings round, drops, bounces on its nose and lies on one side with a lobe off
    def death(t):
        f = key(t, (0, 0), (.14, .0), (.44, 1), (1, 1)) ** 2; j = key(t, (0, 0), (.44, 0), (.54, 1), (.64, 0), (.70, .22), (.76, 0), (1, 0)); r = key(t, (0, 0), (.44, .55), (.64, .9), (.78, 1), (1, 1)); o = key(t, (0, 0), (.44, 0), (.70, 1), (1, 1)); up = math.sin(math.pi * o)
        return {H: (22 * key(t, (0, 0), (.2, -.5), (.44, 1), (.64, .35), (1, .3)), 34 * r, 130 * key(t, (0, 0), (.44, .8), (.70, 1), (1, 1))), 'lobe_r': ('world', (172, 14, 40), o) if o else (0, 0, 0), 'lobe_l': (0, 0, 9 * o), 'gun': (28 * o, 0, 10 * o), 'fan': (0, 0, 720 * key(t, (0, 0), (.44, .9), (1, 1))), 'eye': (0, 0, 0)}, {H: (.10 * f, -.05 * f, -.95 * f + .16 * j), 'lobe_r': (-.30 * o, -.34 * o, .12 * up)}, None
    mv.clip('death', 48, settle(mv, objs, death, {'lobe_r': lambda t: key(t, (0, 0), (.44, 0), (.74, 1), (1, 1)) ** 2}, .44))
if __name__ == '__main__':
    what = (sys.argv[sys.argv.index('--') + 1:] or ['clay'])[0]
    finish(make(), 'hover_robot', joints(), {}, moves, EXTRA, (0, -45, -90), None, (0, 0, Z + .10), .78, (H, 'lobe_l', 'lobe_r', 'gun'), .12, .0, what=what, muzzle=('hips', (0, -.32, Z - .02)), eye=((0, 0, Z + .08), 34, 1.65, Z + .42, 60))
