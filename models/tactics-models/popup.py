"""The pop-up turret: a riveted copper drum under a hammered dome, on a column in a round well; two barrels in a slot, an eye beside them. It sinks and two
leaves close over it. Faces -Y, its left is +X. What stands below the ground is meant to be hidden by it."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from metal import *
mix = lambda a, b, t: a + (b - a) * t
EXTRA = {'ochre': dict(kind='metal', tone='9c6a42', alt='553520', bright='e6b583', rough=.40, rust=.62, rot='39200f'), 'umber': dict(kind='metal', tone='6d4a32', alt='3a2618', bright='b98c68', rough=.46, rust=.70, rot='26150b'), 'silver': dict(kind='metal', tone='a6a596', alt='6b6a5d', bright='eae9dc', rough=.32, rust=.45, rot='4a4230'), 'blue': dict(kind='metal', tone='5e7480', alt='35434c', bright='c4d4da', rough=.24, rust=.25, rot='2a2620'), 'lens': dict(tone='ff3a20', glow=2.4, dark='4a0806')}
H, L_, T_, G_ = 'hips', 'lift', 'drum', 'gun'; DROP = 1.02
GB = [(-.060, .455, .0170), (.010, .405, .0145)]
def joints(): return {H: (None, (0, 0, .02)), L_: (H, (0, 0, .20)), T_: (L_, (0, 0, .40)), G_: (T_, (-.02, -.08, .730)), 'barrel_a': (G_, (GB[0][0], -.12, .735)), 'barrel_b': (G_, (GB[1][0], -.12, .748)), 'eye': (T_, (-.195, -.105, .640)), 'lid_a': (H, (0, 0, -.55)), 'lid_b': (H, (0, 0, -.55))}

def ring(m):
    # the collar in the ground: a broad riveted lip of eight cast pieces, a skirt outside, a well inside with one wall worn bright
    def lip(t, s): d = s * 2 * np.pi; r = np.interp(t, [0, .06, .14, .22, .74, .86, 1], [.500, .502, .514, .528, .608, .625, .640]); z = np.interp(t, [0, .06, .14, .22, .74, .86, 1], [.030, .082, .098, .102, .094, .078, .000]); return np.stack([r * np.sin(d), -r * np.cos(d), z], -1)
    def cast(c):
        w, h = c.wide, c.high; q = np.random.default_rng(2)
        for i in range(8): x = w * (i + .3 + q.uniform(-.06, .06)) / 8; seam(c, [(x, 0), (x + .008, h)], .003, .0065); i in (2, 5) and weld(c, [(x + .012, h * .3), (x + .016, h * .75)], .006, .0035)
        for i in range(24):
            x = w * (i + .5) / 24
            if i in (7, 17): hole(c, x, h * .50, .010); continue
            rivet(c, x, h * .50, .0125, .0065)
        seam(c, [(0, h * .30), (w, h * .30)], .0025, .004); [dent(c, w * q.uniform(0, 1), h * q.uniform(.3, .8), q.uniform(.03, .08), q.uniform(.006, .018)) for _ in range(12)]
    m.sheet(lip, 'ochre', H, 18, 110, m.chart(.24, 3.7, cast, 1, .0017), .010, True, (0, 0, -.2))
    def well(t, s): d = s * 2 * np.pi; r = mix(.504, .400, t); return np.stack([r * np.sin(d), -r * np.cos(d), mix(.080, .012, t ** .8)], -1)
    m.sheet(well, 'umber', H, 8, 80, m.chart(.13, 2.9, lambda c: ([seam(c, [(c.wide * q, 0), (c.wide * q, c.high)], .003, .006) for q in np.linspace(.03, .97, 14)], rivets(c, (0, c.high * .2), (c.wide, c.high * .2), .07, r=.006)), 2, .0017), .008, True, (0, 0, -.6)); m.sheet(lambda t, s: well(mix(.06, .95, t), .14 + s * .075) * np.array((.992, .992, 1)) + np.array((0, 0, .004)), 'silver', H, 6, 12, m.chart(.12, .24, lambda c: (rim(c, .007, .003), dent(c, .1, .06, .04, .01), screws(c, [(.02, .02), (.22, .02), (.02, .10)], .006)), 3), .005, centre=(0, 0, -.6))
    for a in (38, 160, 262): m.part(round_box(.070, .045, .050, .008), 'iron', H, turn('Z', a) @ move(0, -.462, .060) @ turn('X', -28)); m.part(turned([(0, 0), (.014, 0), (.014, .02), (.008, .024), (0, .024)], 12, .002), 'silver', H, turn('Z', a) @ move(0, -.455, .085))
    m.part(pipe([(.36, .29, .030), (.31, .22, .055), (.25, .17, .050), (.19, .10, .075)], .015, 9, None, 26, .2), 'rubber', H)
    # the two leaves that close the well, cut a little off the middle; they wait under the ground
    for k, sgn in (('lid_a', 1), ('lid_b', -1)):
        def leaf(t, s, sgn=sgn): cut = .085; a = np.arcsin(cut / .492); lo = -.492 * np.cos(np.linspace(0, 1, 1)); x = mix(-1, 1, s); X = x * math.sqrt(.492 ** 2 - cut ** 2) if False else x * .4845; edge = np.sqrt(np.clip(.492 ** 2 - X ** 2, 0, 1)); y0, y1 = (-np.minimum(cut, edge) if sgn > 0 else -edge), (edge if sgn > 0 else -np.minimum(cut, edge)); return np.stack([X, mix(y0, y1, t), -.55 + .018 * np.sqrt(np.clip(1 - (X ** 2 + mix(y0, y1, t) ** 2) / .30, 0, 1))], -1)
        m.sheet(leaf, 'ochre', k, 18, 34, m.chart(.58 if sgn > 0 else .40, .97, lambda c, sgn=sgn: (rim(c, .008, .003), [dent(c, c.wide * a, c.high * b, r, d) for a, b, r, d in ((.3, .4, .10, .02), (.7, .6, .07, .016), (.5, .8, .05, .012), (.8, .25, .05, .01))], rivets(c, (c.wide * .08, .03 if sgn > 0 else c.high - .03), (c.wide * .92, .03 if sgn > 0 else c.high - .03), .075, r=.009, high=.005), seam(c, [(c.wide * .5, c.high * .1), (c.wide * .5, c.high * .9)], .003, .005)), 5 + sgn, .0016), .014, centre=(0, 0, -1.5))

def drum(m):
    m.part(turned([(0, .008), (.392, .008), (.396, .014), (.392, .022), (0, .022)], 64, .002), 'iron', L_)
    def col(t, s): d = s * 2 * np.pi; r = np.interp(t, [0, .05, .08, .92, .95, 1], [.235, .235, .206, .206, .222, .222]); return np.stack([r * np.sin(d), -r * np.cos(d), mix(.02, .36, t)], -1)
    m.sheet(col, 'umber', L_, 18, 48, m.chart(.36, 1.32, lambda c: ([seam(c, [(c.wide * q, c.high * .08), (c.wide * q, c.high * .92)], .003, .006) for q in (.05, .21, .37, .55, .71, .88)], [rivets(c, (0, c.high * y), (c.wide, c.high * y), .055, r=.0075, high=.004) for y in (.14, .86)], slots(c, c.wide * .46, c.high * .5, .10, .012, 7, .01), dent(c, c.wide * .8, c.high * .4, .05, .014)), 10, .0013), .010, True, (0, 0, .2)); [m.piston((.225 * math.sin(a), -.225 * math.cos(a), .03), (.225 * math.sin(a), -.225 * math.cos(a), .37), .018, L_, sleeve='iron' if i != 1 else 'brass') for i, a in enumerate(np.radians([25, 118, 200, 300]))]; m.part(pipe([(.24, .10, .03), (.27, .11, .16), (.265, .06, .28), (.24, .05, .37)], .016, 10, None, 34, .2), 'rubber', L_)
    # drum: riveted belt of plates, bulging and dented; a step under it
    m.lathe((0, 0, .335), (0, 0, 9), [(0, 0), (.262, 0), (.300, .016), (.312, .030), (0, .030)], 'umber', T_, 60, .005)
    front = lambda d: np.exp(-((np.mod(d + np.pi, 2 * np.pi) - np.pi) / .42) ** 2)
    def belt(t, s): d = s * 2 * np.pi; r = .342 + .006 * np.sin(np.pi * t) + .003 * np.sin(3 * d + 1) + .040 * front(d) * np.sin(np.pi * np.clip(t, 0, 1)) ** .5; return np.stack([r * np.sin(d), -r * np.cos(d), mix(.600, .355, t)], -1)
    def plated(c):
        w, h = c.wide, c.high; q = np.random.default_rng(11); xs = (.045, .17, .31, .43, .57, .70, .85, .955); [seam(c, [(w * x, 0), (w * x, h)], .003, .007) for x in xs]; [(rivets(c, (w * x + .018, .02), (w * x + .018, h - .02), .042, r=.0075, high=.0045), rivets(c, (w * x - .018, .02), (w * x - .018, h - .02), .042, r=.0075, high=.0045)) for x in xs[::2]]; rivets(c, (0, h * .93), (w, h * .93), .052, r=.008, high=.0045); rivets(c, (0, h * .07), (w, h * .07), .052, r=.008, high=.0045); [dent(c, w * q.uniform(0, 1), h * q.uniform(.2, .8), q.uniform(.03, .08), q.uniform(.008, .022)) for _ in range(9)]; [hole(c, w * a, h * b, .010) for a, b in ((.62, .4), (.64, .62), (.23, .55))]; slots(c, w * .5, h * .5, .16, .012, 5, .009); weld(c, [(w * .36, h * .2), (w * .38, h * .8)], .006, .0035); stencil(c, '3', w * .76, h * .32, .09)
    m.sheet(belt, 'umber', T_, 18, 84, m.chart(.25, 2.2, plated, 11, .0013), .012, True, (0, 0, .48)); m.part(hoop(.348, .0085, 80, 7), 'ochre', T_, move(0, 0, .600)); m.part(hoop(.344, .0085, 80, 7), 'ochre', T_, move(0, 0, .357))
    # dome: hammered in panels, open in front where the barrels come out
    def dome_(t, s): a = mix(4, 90, t); d = s * 2 * np.pi; r = .350 * np.sin(np.radians(a)) ** .93; z = .600 + .205 * np.cos(np.radians(a)) ** .95; x, y = r * np.sin(d), -r * np.cos(d); dip = .070 * np.exp(-((x + .030) / .075) ** 4) * smooth(-.02, -.22, y); recess = .040 * np.exp(-(((x + .205) / .062) ** 2 + ((y + .115) / .062) ** 2) ** 2); return np.stack([x + .055 * recess, y + .03 * recess, z - dip * .72 - recess * .55 + .0035 * np.sin(4 * d + .8) * np.sin(np.radians(2 * a))], -1)
    def beaten(c):
        w, h = c.wide, c.high; q = np.random.default_rng(12); [seam(c, [(w * x, h * .12), (w * x, h)], .0028, .0055) for x in (.09, .24, .39, .52, .66, .81, .94)]; seam(c, [(0, h * .47), (w, h * .47)], .0025, .0045); rivets(c, (0, h * .93), (w, h * .93), .055, r=.0085, high=.0045); rivets(c, (0, h * .52), (w, h * .52), .065, r=.007); [dent(c, w * q.uniform(0, 1), h * q.uniform(.25, .95), q.uniform(.025, .085), q.uniform(.006, .022)) for _ in range(20)]; hole(c, w * .60, h * .70, .010); hole(c, w * .585, h * .62, .009); weld(c, [(w * .44, h * .5), (w * .47, h * .7), (w * .44, h * .9)], .006, .0035); panel(c, [(w * .69, h * .58), (w * .775, h * .58), (w * .785, h * .86), (w * .68, h * .86)], .005)
    m.sheet(dome_, 'ochre', T_, 40, 92, m.chart(.40, 2.2, beaten, 12, .0013), .010, True, (0, 0, .5)); m.part(turned([(0, 0), (.040, 0), (.044, .008), (.036, .018), (.014, .022), (0, .022)], 26, .003), 'umber', T_, move(.02, .04, .796)); m.part(hoop(.026, .0075, 20, 7), 'steel', T_, move(.02, .04, .822) @ turn('X', 90))
    # the slot: iron cheeks and a shield that rises with the barrels
    for x in (-.110, .055): m.part(slab([(-.17, -.055), (.08, -.055), (.06, .045), (-.08, .050), (-.17, .0)], .014, .003), 'iron', T_, move(x, -.150, .715) @ turn('Z', 90) @ np.diag([1., 1, 1, 1]))
    m.part(round_box(.150, .150, .075, .012), 'iron', G_, move(-.026, -.085, .728)); m.part(round_box(.165, .060, .030, .008), 'umber', G_, move(-.026, -.120, .772)); [m.bolt((x, -.08, .730), (x + .026, 0, 0), G_, .013, 'brass', head='hex') for x in (-.103, .051)]
    for n, (x, L, r) in enumerate(GB):
        z = .735 + .013 * n; F = frame((x, -.12, z), (x, -1., z + .045), (0, 0, 1)); B = 'barrel_a' if n == 0 else 'barrel_b'; m.part(turned([(0, 0), (r * 1.6, 0), (r * 1.6, .045), (r * 1.15, .055), (r, .065), (r, L - .075), (r * 1.35, L - .07), (r * 1.35, L - .012), (r * 1.2, L), (r * .62, L), (r * .58, L - .05), (0, L - .05)], 22, .0018), 'copper' if n == 0 else 'dull', B, F); m.part(hoop(r * 1.12, .0035, 20, 6), 'brass', B, F @ move(0, 0, .16)); [m.part(turned([(0, 0), (.005, 0), (.005, .0025), (0, .0025)], 8, 0), 'inside', B, F @ turn('Z', q) @ move(0, -r * 1.35, L - .04 + e) @ turn('X', 90)) for q in (0, 90, 180, 270) for e in (-.015, .010)]
    m.part(turned([(0, 0), (.014, 0), (.016, .008), (.012, .020), (0, .024)], 14, .002), 'silver', 'barrel_b', move(GB[1][0], -.315, .772)); m.part(pipe([(.04, -.05, .745), (.075, -.02, .770), (.085, .035, .765), (.06, .075, .742)], .011, 9, None, 20, .2), 'rubber', T_)
    # the eye: a blue steel ball in a socket of the dome with a copper band over it; its smaller brother low on the drum
    c = np.array((-.205, -.118, .655)); n = np.array((-.62, -.62, .42)); n /= np.linalg.norm(n); F = frame(c, c + n, (0, 0, 1)); m.part(turned([(0, -.055), (.034, -.044), (.050, -.024), (.055, 0), (.050, .024), (.038, .040), (.028, .048), (.020, .046), (0, .046)], 32, .002), 'blue', 'eye', F); m.part(turned([(0, .045), (.021, .045), (.013, .054), (0, .057)], 20, 0), 'lens', 'eye', F); m.part(turned([(.056, -.006), (.066, -.006), (.068, 0), (.066, .008), (.056, .008)], 36, .002), 'umber', T_, F); m.part(swept([put(F, np.array((.060 * math.cos(a), .012, .060 * math.sin(a)))) for a in np.linspace(.15, 2.99, 16)], lambda t: np.array([(-.011, -.004), (.011, -.004), (.011, .004), (-.011, .004)]), tuple(F[:3, 1] * .3 + F[:3, 2])), 'copper', T_)
    c = np.array((-.262, -.262, .475)); n = np.array((-.7, -.7, .05)); F = frame(c, c + n, (0, 0, 1)); m.part(turned([(0, -.03), (.050, -.03), (.054, -.008), (.054, .012), (.044, .020), (0, .020)], 30, .003), 'umber', T_, F); m.part(turned([(0, .010), (.036, .012), (.036, .024), (.028, .040), (.014, .048), (0, .050)], 26, 0), 'blue', T_, F); [m.bolt((.049 * math.cos(q), .049 * math.sin(q), .016), (0, 0, 1), T_, .006, at=F) for q in np.radians([20, 110, 200, 290])]
def make(): m = Machine('popup_turret', .0011); ring(m); drum(m); return m
def moves(mv, objs):
    UP = .55 + .062      # how far a leaf rises to lie in the ring
    def base(turns, shift): return turns, shift, None
    def idle(t): return base({T_: (0, 0, key(t, (0, 0), (.08, 0), (.30, 34), (.44, 34), (.74, -38), (.88, -38), (1, 0))), G_: (3 * wave(t, 1, .2), 0, 0), 'eye': (0, 0, key(t, (0, 0), (.1, 14), (.34, 14), (.42, -12), (.78, -12), (.9, 8), (1, 0)))}, {})
    mv.clip('idle', 150, idle)
    def attack(t):
        a, b = [sum(key(t, (0, 0), (.14 + q * .19 + o, 0), (.155 + q * .19 + o, 1), (.25 + q * .19 + o, 0), (1, 0)) for q in range(4)) for o in (0, .095)]; low = key(t, (0, 0), (.12, 1), (.9, 1), (1, 0)); return base({T_: (0, 0, .7 * (a - b)), G_: (-2 * low + .8 * (a + b), 0, 0)}, {'barrel_a': (0, .070 * a, 0), 'barrel_b': (0, .060 * b, 0), T_: (0, .004 * (a + b), 0)})
    mv.clip('attack', 40, attack)
    def hit(t): k = key(t, (0, 0), (.16, 1), (.42, -.35), (.7, .12), (1, 0)); return base({T_: (-5 * k, 4 * k, 13 * k), G_: (7 * k, 0, 0)}, {T_: (0, .008 * k, 0)})
    mv.clip('hit', 14, hit)
    def turning(t): return base({T_: (0, 0, 360 * t)}, {})
    mv.clip('turn', 90, turning)
    def down(t):       # 0 up, 1 shut
        s = key(t, (0, 0), (.12, -.012), (.66, 1), (1, 1)); a, b = key(t, (0, 0), (.62, 0), (.88, 1), (1, 1)), key(t, (0, 0), (.68, 0), (.96, 1), (1, 1)); return base({G_: (-3 * min(1, max(0, s * 6)), 0, 0), 'lid_a': (-72 * (1 - a), 0, 0), 'lid_b': (72 * (1 - b), 0, 0)}, {L_: (0, 0, -DROP * s), 'lid_a': (0, .0, UP * a), 'lid_b': (0, .0, UP * b)})
    mv.clip('sink', 36, down); mv.clip('rise', 30, lambda t: down(1 - t)); mv.clip('sunk', 30, lambda t: down(1.))
    def death(t):
        j = key(t, (0, 0), (.08, 1), (.18, -.5), (.28, .2), (.34, 0), (1, 0)); d = key(t, (0, 0), (.22, 0), (.42, .8), (.48, .74), (.70, 1), (1, 1)); return base({T_: (15 * d + 6 * j, -11 * d - 5 * j, 74 * d), G_: (18 * d, 0, 5 * d), 'eye': (30 * d, 0, 0)}, {L_: (0, 0, -.155 * d), T_: (.02 * d, -.02 * d, .02 * j), 'barrel_a': (0, .10 * d, 0), 'eye': (-.030 * d, -.03 * d, -.045 * d)})
    mv.clip('death', 44, death)
if __name__ == '__main__':
    what = (sys.argv[sys.argv.index('--') + 1:] or ['clay'])[0]
    finish(make(), 'popup_turret', joints(), {}, moves, EXTRA, (-90, -112, -135), None, (0, 0, .34), 1.32, (L_, T_, 'barrel_a', 'barrel_b', 'eye', 'lid_a', 'lid_b'), .40, .12, what=what, muzzle=('barrel_a', (GB[0][0], -.58, .76)), eye=((0, 0, .40), -34, 2.5, .95, 52))
