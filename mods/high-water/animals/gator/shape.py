"""The body of a gator of High Water, 5.4 metres long, and the drawing of its skin.

What the water has made of an alligator: it stands high and hunched over its shoulders. The lower jaw is split into two halves that open
to the sides. A second, half-grown head sits on the left shoulder. Six legs, no two alike: a great right arm, a thin left one in the
middle that still walks, and a withered right one that only hangs. The tail is forked. On the hump the bony plates have been burst
apart by growths, with raw flesh between them and a light that has no business there.
"""
import numpy as np

from kit.sculpt import Limb, Shape, Swell, chance, ease, mix, noise, patchwork, pebbles, rough, tiles

BACK = [(.06, 1.22, .99, .21, .19, .22), (.05, .98, 1.04, .31, .29, .33), (.03, .70, 1.08, .41, .40, .43), (.02, .42, 1.09, .44, .44, .47), (0, .10, 1.00, .385, .34, .42),
        (-.02, -.26, .87, .29, .23, .29), (-.02, -.60, .77, .25, .19, .24), (0, -.90, .71, .26, .19, .26), (.01, -1.25, .62, .20, .18, .21), (.01, -1.60, .50, .155, .16, .165), (0, -1.95, .39, .12, .13, .125), (0, -2.10, .355, .10, .11, .10)]
NECK = [(.05, 1.05, 1.00, .23, .20, .24), (.09, 1.28, .985, .205, .165, .20), (.13, 1.50, .955, .19, .135, .165), (.15, 1.62, .94, .185, .12, .14)]
NECK_2 = [(-.14, .62, 1.10, .20, .18, .20), (-.31, .82, 1.24, .150, .135, .145), (-.45, .98, 1.385, .118, .108, .115), (-.54, 1.12, 1.455, .104, .094, .102), (-.60, 1.23, 1.475, .102, .088, .094)]
TAIL_R = [(.02, -1.95, .385, .09, .10, .10), (.10, -2.20, .325, .078, .095, .085), (.21, -2.48, .235, .062, .082, .066), (.31, -2.78, .150, .044, .066, .048), (.36, -3.06, .090, .027, .048, .030), (.36, -3.30, .060, .010, .022, .014)]
TAIL_L = [(-.02, -1.95, .385, .08, .10, .09), (-.13, -2.16, .345, .066, .080, .072), (-.25, -2.36, .330, .052, .064, .056), (-.35, -2.54, .350, .036, .046, .038), (-.41, -2.68, .395, .016, .022, .018)]

# Heads are said in their own small measure, as if they looked straight ahead, and then put in their places.
SKULL = [(0, .74, .350, .112, .070, .050, 2.4), (0, .84, .358, .132, .074, .042, 2.8), (0, .94, .358, .126, .060, .036, 3.), (0, 1.03, .350, .120, .043, .032, 3.),
         (0, 1.13, .344, .116, .036, .029, 3.), (0, 1.21, .344, .118, .037, .027, 2.8), (0, 1.255, .347, .106, .038, .026, 2.5), (0, 1.285, .345, .074, .027, .020, 2.2), (0, 1.297, .343, .030, .010, .010, 2.)]
HALF_JAW = [(.080, -.06, -.012, .038, .032, .050, 2.2), (.086, .04, -.014, .040, .026, .050, 2.4), (.086, .15, -.013, .038, .021, .044, 2.4), (.081, .26, -.010, .036, .019, .038, 2.4),
            (.071, .36, -.006, .034, .018, .032, 2.4), (.058, .435, .000, .029, .017, .026, 2.2), (.046, .478, .008, .016, .012, .014, 2.)]     # the right half
SKULL_2 = [(0, .74, .350, .108, .080, .062, 2.2), (0, .84, .366, .128, .092, .046, 2.2), (.012, .94, .364, .114, .070, .036, 2.5), (.032, 1.03, .348, .092, .045, .032, 2.7),
           (.056, 1.11, .334, .082, .037, .028, 2.7), (.075, 1.165, .328, .066, .033, .024, 2.4), (.084, 1.198, .327, .028, .013, .012, 2.)]
JAW_2 = [(0, -.05, -.010, .100, .028, .052, 2.4), (0, .05, -.012, .106, .020, .050, 2.6), (-.004, .16, -.012, .098, .016, .044, 2.8), (-.004, .27, -.008, .086, .015, .036, 2.8), (.004, .36, .000, .074, .015, .030, 2.6),
         (.012, .43, .010, .056, .013, .024, 2.3), (.016, .462, .016, .022, .006, .009, 2.)]
# One tongue for a mouth in two halves: thick, forked, too long, hanging out through the gap.
TONGUE = [(0, .79, .292, .046, .024, .030), (.002, .89, .270, .052, .023, .028), (0, .99, .226, .049, .021, .025), (-.006, 1.09, .168, .045, .019, .022), (.002, 1.175, .104, .041, .016, .019), (.010, 1.225, .055, .036, .013, .016)]
TIPS = {'tongue R': [(.018, 1.205, .075, .020, .012, .014), (.032, 1.250, .020, .018, .010, .012), (.045, 1.285, -.030, .013, .008, .009), (.050, 1.320, -.060, .003, .002, .002)],
        'tongue L': [(-.006, 1.205, .072, .020, .012, .014), (-.016, 1.240, .010, .017, .010, .012), (-.022, 1.252, -.055, .012, .008, .009), (-.034, 1.250, -.105, .003, .002, .002)]}
HINGE = np.array((0, .80, .315))          # where a lower jaw turns
GAPE, SPREAD, GAPE_2 = 24., 11., 26.      # degrees: how far the jaw hangs open in the model, how far its halves stand apart, and the small one
EYE, EYE_SIZE = np.array((.071, .930, .426)), .0205
BLIND, BLIND_SIZE = np.array((.104, .915, .424)), .046                      # the one eye of the second head, on its left side. The other is overgrown
TEETH_APART = .0245

BLACK, OLIVE, ASH = (.085, .088, .070), (.215, .220, .145), (.48, .47, .38)
SICK, PALE, MUD = (.56, .51, .35), (.66, .52, .42), (.125, .105, .080)
RAW, DEEP, FAT, BRUISE = (.43, .165, .13), (.17, .048, .045), (.72, .52, .37), (.30, .15, .20)
BONE, OLD_BONE = (.62, .56, .43), (.23, .195, .145)
BOIL, VEIN = (.62, .40, .25), (.27, .07, .08)
MOUTH, GUM, LICK = (.50, .31, .27), (.40, .20, .185), (.47, .27, .26)
SHELL, SCAR, WEED = (.62, .60, .53), (.50, .40, .36), (.095, .135, .065)
LIGHT = np.float32((.74, .95, .16))       # the sick light


class Frame:
    """The place of a head: its own measure to the world and back."""
    def __init__(self, base, at, size, yaw, pitch, roll):
        """``base`` of the head comes to ``at``. ``yaw``: degrees to its left, ``pitch``: up, ``roll``: over to its right."""
        a, b, c = np.radians((yaw, pitch, roll))
        z = np.array(((np.cos(a), -np.sin(a), 0), (np.sin(a), np.cos(a), 0), (0, 0, 1)))
        x = np.array(((1, 0, 0), (0, np.cos(b), -np.sin(b)), (0, np.sin(b), np.cos(b))))
        y = np.array(((np.cos(c), 0, np.sin(c)), (0, 1, 0), (-np.sin(c), 0, np.cos(c))))
        self.turn, self.base, self.at, self.size = z @ x @ y, np.array(base, float), np.array(at, float), size

    def out(self, p): return self.at + self.size * (np.asarray(p, float) - self.base) @ self.turn.T
    def home(self, p): return ((p - self.at.astype('f4')) @ self.turn.astype('f4') / self.size + self.base.astype('f4')).astype('f4')
    def way(self, v): return self.turn @ np.asarray(v, float)

    def limb(self, name, rows, blend, up=(0, 0, 1)):
        return Limb(name, [(*self.out(row[:3]), *(v * self.size for v in row[3:6]), *row[6:]) for row in rows], self.way(up), blend)


HEAD = Frame((0, .74, .35), (.155, 1.50, .985), 1.62, -5, -7, 0)
HEAD_2 = Frame((0, .74, .35), (-.585, 1.17, 1.48), 1.16, 27, 7, -24)


def hung(rows, gape, spread=0., side=1):
    """Rows of a jaw, said from its hinge along +Y, opened downwards and to its side."""
    c, s, a = np.cos(np.radians(gape)), np.sin(np.radians(gape)), np.radians(spread) * side
    out = []
    for x, y, z, *rest in rows:
        x, y = x * side, y
        x, y = x + y * np.sin(a), y * np.cos(a)
        out.append((x + HINGE[0], y * c + z * s + HINGE[1], -y * s + z * c + HINGE[2], *rest))
    return out


# Legs: shoulder or hip, elbow or knee, wrist or heel, the root of the toes on the ground; then how thick, how large the foot, and how
# many toes. The withered one ends in the air.
LEGS = {
    'front R': ((.27, .66, .98), (.66, .42, .66), (.61, .69, .245), (.63, 1.02, .058), (.200, .160, .122, .112), 2.9, 4),
    'front L': ((-.27, .52, .94), (-.60, .30, .58), (-.53, .56, .125), (-.55, .67, .035), (.140, .100, .078, .060), 1.2, 5),
    'mid L': ((-.27, -.06, .80), (-.63, -.20, .55), (-.60, -.02, .085), (-.62, .07, .025), (.092, .058, .040, .034), .82, 3),
    'mid R': ((.30, .04, .86), (.52, -.10, .70), (.55, .08, .55), (.55, .14, .51), (.062, .040, .027, .022), .55, 3),
    'hind R': ((.17, -.88, .70), (.55, -.62, .47), (.50, -1.00, .150), (.52, -.80, .035), (.195, .150, .078, .066), 1.35, 4),
    'hind L': ((-.17, -.90, .70), (-.53, -.68, .46), (-.49, -1.04, .145), (-.51, -.85, .035), (.180, .135, .074, .062), 1.25, 4)}
FAN = {5: (-40, -18, 2, 23, 46), 4: (-32, -9, 14, 38), 3: (-24, 2, 28)}


def leg(name):
    """A leg and its toes."""
    hip, knee, heel, root, (a, b, c, d), size, many = LEGS[name]
    hip, knee, heel, root = map(np.array, (hip, knee, heel, root))
    side = 1 if name[-1] == 'R' else -1
    between = lambda p, q, t: tuple(p + (q - p) * t)
    inside = hip * (.55, 1, 1) + (0, 0, .02)
    rows = [(*inside, a, a, a), (*between(hip, knee, .25), a * .98, a, a), (*between(hip, knee, .70), b * 1.05, b * 1.12, b * 1.05), (*knee, b * .88, b * .95, b * .92),
            (*between(knee, heel, .30), b * .86, b * .95, b * .86), (*between(knee, heel, .75), c * .85, c * .92, c * .88), (*heel, c * 1.02, c * .98, c * .95), (*between(heel, root, .55), (c + d) * .56, (c + d) * .46, (c + d) * .40), (*root, d * 1.15, d * .72, d * .56)]
    limbs = [Limb(name, rows, up=(side * .7, 0, .7), blend=.055 if a > .1 else .035)]
    flat = heel[2] < .3
    for n, turn in enumerate(FAN[many]):
        c_, s_ = np.cos(np.radians(turn)), np.sin(np.radians(turn))
        far, thick = size * (.105 - .012 * abs(n - 1.4)), size * .0155
        drop = (0, -.10, -.26, -.36) if not flat else (0, 0, 0, 0)
        z = root[2] - .004 if flat else root[2]
        low = [z, z * .92, thick * 1.05, thick * .75] if flat else [z + d_ * far for d_ in drop]
        at = lambda u: (root[0] + side * s_ * u, root[1] + c_ * u)
        limbs.append(Limb(f'{name} toe {n}', [(*at(-.03 * size), low[0], thick * 1.35, thick * 1.2, thick), (*at(far * .38), low[1], thick * 1.25, thick * 1.2, thick), (*at(far * .72), low[2], thick * 1.1, thick * 1.1, thick * .9),
                                              (*at(far), low[3], thick * .85, thick * .8, thick * .7), (*at(far + .009 * size), low[3], thick * .4, thick * .4, thick * .4)], blend=.024 * size))
    return limbs


TRUNK = Limb('back', BACK, blend=.09)
# The burst plates: metres along the back, how far round it, how high, half as wide, how much it leans back, how much is broken off.
PLATES = ((.33, .34, .15, .075, .5, .3), (.40, -.30, .11, .055, .7, .5), (.52, .66, .27, .080, .1, 0), (.58, .06, .17, .110, .6, .7), (.72, 1.00, .26, .095, -.1, .3), (.74, .40, .50, .120, .05, 0),
          (.80, -.24, .30, .150, .50, .8), (.93, .76, .22, .125, .7, .7), (.97, .10, .56, .135, .55, .25), (1.03, -.64, .38, .095, .1, 0), (1.17, -.14, .24, .140, .9, .8), (1.22, .52, .43, .105, .8, 0),
          (1.38, -.74, .17, .085, .5, .6), (1.45, .14, .37, .100, 1.1, 0), (1.62, -.34, .13, .100, .8, .8), (1.70, .36, .24, .075, 1.2, 0), (2.02, -.16, .20, .070, 1.3, 0), (2.46, .10, .10, .065, 1., .6),
          (2.80, -.06, .15, .050, 1.4, 0))
# The growths: along, round, how large, how far out of the body.
BOILS = ((.62, -.54, .090, .03), (.76, 1.30, .130, .06), (.92, 1.14, .190, .10), (1.02, 1.54, .115, .05), (1.10, .98, .100, .08), (.88, -.44, .120, .08), (.90, .22, .130, .09), (1.08, .32, .165, .12), (1.12, -.38, .120, .07),
         (1.28, -1.02, .120, .06), (1.38, -1.28, .080, .03), (1.34, .86, .095, .04), (.44, 1.00, .085, .04), (1.55, .02, .110, .06), (1.78, -.08, .075, .04), (2.22, .72, .080, .04), (2.32, .98, .052, .02))
CLUSTERS = (0, 1, 1, 1, 1, 0, 2, 2, 2, 3, 3, 1, 1, 2, 2, 4, 4)                 # which growths beat together


def upright(s, round_):
    """The place on the back and the way straight out of it."""
    at = TRUNK.point(s, round_ * np.pi / 2)
    way = TRUNK.point(s, round_ * np.pi / 2, .1) - at
    return at, way / np.linalg.norm(way)


def plate(n, s, round_, high, wide, back, broken):
    at, out = upright(s, round_)
    lean = out + np.array((0, -back, 0))
    lean /= np.linalg.norm(lean)
    curl = np.array((0, -.22 * high, 0))
    top = 1 - broken * .55
    rows = [(*(at - out * .10), wide * .80, .030, .030), (*(at + lean * high * .10), wide, .026, .026), (*(at + lean * high * .42 + curl * .15), wide * .92, .021, .021)]
    if broken: rows += [(*(at + lean * high * top * .9 + curl * .4), wide * .66, .017, .017), (*(at + lean * high * top + curl * .45), wide * .46, .013, .013)]
    else: rows += [(*(at + lean * high * .76 + curl * .55), wide * .55, .015, .015), (*(at + lean * high + curl), wide * .07, .006, .006)]
    return Limb(f'plate {n}', rows, up=np.cross(lean, (0, 1, 0)) + (.001, 0, 0), blend=.022)


def boil(n, s, round_, size, out_):
    """A growth that leans to one side, and the small ones that sit on its flank."""
    at, out = upright(s, round_)
    luck = np.random.default_rng(300 + n)
    lean = out + luck.normal(0, .28, 3)
    lean /= np.linalg.norm(lean)
    middle = at + out * (out_ - size * .32)
    lump = lambda name, where, r, blend: Limb(name, [(*(where + lean * r * k), r * a, r * b, r * c) for k, a, b, c in ((-.75, .80, .78, .74), (-.35, 1.02, .92, .97), (0, 1.06, .95, 1.), (.40, .88, .90, .94), (.70, .56, .62, .60), (.86, .20, .22, .20))], blend=blend)
    limbs = [lump(f'boil {n}', middle, size, .055)]
    for k in range(3 if size > .1 else 2 if size > .08 else 1):
        aside = np.cross(lean, luck.normal(0, 1, 3))
        way = aside / np.linalg.norm(aside) * .86 + lean * luck.uniform(-.1, .5)
        limbs.append(lump(f'boil {n} {k}', middle + way * size, size * luck.uniform(.30, .52), .035))
    return limbs


# Horns on the skull: where they stand, where they point (both in the head's own measure), how long, how thick, how flat.
HORNS = (((.072, .845, .405), (.35, -.75, .62), .150, .022, .8), ((-.070, .850, .405), (-.45, -.80, .42), .105, .024, .8), ((.105, .800, .385), (.75, -.70, .25), .095, .017, .8), ((-.110, .790, .370), (-.8, -.6, .1), .125, .017, .8),
         ((.012, .800, .412), (.05, -.70, .75), .110, .030, .5), ((-.014, .905, .405), (-.1, -.60, .85), .055, .024, .5), ((.010, 1.000, .388), (.1, -.55, .9), .042, .020, .5), ((-.008, 1.090, .372), (-.1, -.5, .9), .034, .017, .6),
         ((.030, 1.160, .366), (.3, -.4, .9), .030, .013, .8), ((.128, .905, .372), (.95, -.4, .15), .050, .014, .8), ((-.126, .930, .368), (-.95, -.3, .25), .044, .013, .8))


def horn(n, at, way, long, thick, flat):
    way = np.array(way) / np.linalg.norm(way)
    rows = [(*(np.array(at) + way * long * k + np.array((0, -.20, .10)) * long * k * k), thick * w, thick * w * flat, thick * w * flat) for k, w in ((-.35, 1.2), (.05, 1.1), (.40, .80), (.75, .45), (1., .10))]
    return HEAD.limb(f'horn {n}', rows, .018 * HEAD.size)


def wound_places():
    """Where the skin has burst: (place, how far). At every plate and growth, at the root of the second neck, and where the jaw is split."""
    rows = [(*upright(p[0], p[1])[0], .055 + p[3] * .55) for p in PLATES[:17]] + [(*upright(b[0], b[1])[0], b[2] * 1.22) for b in BOILS]
    # Its flanks are flayed down to the ribs, and so are a hip and the side of the neck.
    rows += [(.40, .16, .92, .23), (.36, -.06, .84, .17), (-.38, .02, .95, .20), (-.31, -.22, .82, .15), (.27, -.70, .80, .13), (.27, 1.22, 1.03, .12), (-.10, 1.36, 1.10, .09), (-.17, -1.30, .66, .08)]
    rows += [(-.24, .74, 1.27, .13), (-.33, .72, 1.18, .12), (-.17, .92, 1.27, .11), (-.32, 1.00, 1.18, .09), (.53, .30, .98, .10), (-.05, -2.07, .44, .09), (.03, -2.12, .43, .07)]
    return np.array(rows, 'f4')


WOUNDS = wound_places()
# On the heads, in their own measure: cheeks torn open to the teeth, bare bone on the crown of the small one.
FIRST_WOUNDS = np.array(((.115, .845, .335, .060), (-.118, 1.10, .352, .046), (.090, 1.205, .362, .030), (-.020, .845, .420, .040)), 'f4')
SECOND_WOUNDS = np.array(((-.110, .850, .350, .062), (.100, .885, .420, .070), (.080, .960, .352, .048), (-.010, 1.02, .388, .034), (.02, .80, .43, .045)), 'f4')


def torn(p, places=WOUNDS, grain=.07):
    """0 where the skin is whole, 1 in the middle of a wound."""
    near = np.full(len(p), 9., 'f4')
    for x, y, z, far in places: near = np.minimum(near, np.sqrt(((p - np.float32((x, y, z))) ** 2).sum(1)) / far)
    return 1 - ease(near + .30 * rough(p, grain, 3, 131), .72, 1.12)


def opened(w):
    """The same for every place of the animal, but not on what is grown out of the wounds."""
    first = np.clip(w.of('skull')[0] + w.of('jaw R')[0] + w.of('jaw L')[0], 0, 1)
    second = np.clip(w.of('skull 2')[0] + w.of('jaw 2')[0], 0, 1)
    hard = ease(np.clip(w.among('plate') + w.among('horn'), 0, 1), .35, .7)
    whole = torn(w.p) * (1 - ease(first + second, .3, .6))
    for share, frame, places in ((first, HEAD, FIRST_WOUNDS), (second, HEAD_2, SECOND_WOUNDS)):
        there = np.nonzero(share > .3)[0]
        if len(there): whole[there] = np.maximum(whole[there], torn(frame.home(w.p[there]), places, .035) * ease(share[there], .3, .6))
    return whole * (1 - hard) * (1 - ease(np.clip(w.among('boil'), 0, 1), .4, .8))


def ribs_of(w):
    """Where ribs lie under the flesh of the flanks."""
    share, s, arc, girth = w.of('back')
    over = np.abs(arc) / np.maximum(girth, .02)
    bar = np.exp(-((((s + .22 * np.abs(arc)) / .098) % 1 - .5) / .17) ** 2)
    return bar * share * ease(over, .32, .48) * (1 - ease(over, .72, .86)) * ease(s, .75, .95) * (1 - ease(s, 1.55, 1.80))


HEADS = ('skull', 'jaw R', 'jaw L', 'skull 2', 'jaw 2')


def drawing(w):
    """The skin at each place: how far it stands out, its colour, its gloss."""
    heads = np.clip(sum(w.of(n)[0] for n in HEADS), 0, 1)
    second = np.clip(w.of('skull 2')[0] + w.of('jaw 2')[0], 0, 1)
    legs = np.clip(w.among('front') + w.among('mid') + w.among('hind'), 0, 1)
    plates, boils = np.clip(w.among('plate') + w.among('horn'), 0, 1), np.clip(w.among('boil'), 0, 1)
    sac, tongue = w.of('sac')[0], np.clip(w.among('tongue'), 0, 1)
    rest = np.clip(1 - heads - legs - plates - boils - sac - tongue, 0, 1)
    lift, tone, gloss = patchwork(w, ((rest, body_skin), (legs, leg_skin), (heads - second, first_head), (second, second_head), (plates, plate_skin), (boils, boil_skin), (sac, sac_skin), (tongue, tongue_skin)))
    # Raw flesh wherever the skin has burst, with a torn edge that stands up round it.
    open_ = opened(w)
    some = np.nonzero(open_ > .003)[0]
    if len(some):
        t = open_[some]
        l, c, g, _ = flesh(w.p[some])
        rib = ribs_of(w.only(some))
        bare = ease(rib + .25 * noise(w.p[some], .03, 133), .45, .75)
        l, c, g = l + .026 * rib, mix(c, BONE, bare * .85), g - .25 * bare
        rim = np.exp(-((t - .22) / .15) ** 2)
        lift[some] = mix(lift[some], l - .012, ease(t, .25, .7)) + .009 * rim
        tone[some] = mix(mix(tone[some], BRUISE, ease(t, .0, .3) * .8), c, ease(t, .28, .55))
        gloss[some] = mix(gloss[some], g, ease(t, .2, .55))
    return lift, tone, gloss


def flesh(p):
    """Muscle without skin: strands, beads of fat, deep cracks. Also gives the cracks alone."""
    bend = p + .03 * np.stack([noise(p, .10, 141), noise(p, .10, 142), noise(p, .10, 143)], 1)
    strand = noise((bend * (1, .22, 1)).astype('f4'), .010, 145) * .6 + noise((bend * (1, .22, 1)).astype('f4'), .0045, 146) * .4
    edge, number = pebbles(bend, .062, 147)
    crack = 1 - ease(edge, .02, .20)
    bead, which = pebbles(p, .017, 148)
    fat = ease(bead, .2, .8) * (which > .80) * (1 - crack)
    lift = .0030 * strand + .0050 * fat - .0110 * crack + .0035 * rough(p, .03, 2, 149)
    tone = mix(np.tile(np.float32(RAW), (len(p), 1)), DEEP, np.clip(.45 - .55 * strand, 0, 1) * .75)
    tone = mix(mix(tone, FAT, fat * .8), DEEP, crack)
    return lift, tone, np.full(len(p), .82, 'f4') - .1 * fat, crack


def ground_tone(p, lump, dark):
    """Black and olive in clouds, with sick pale patches."""
    tone = mix(np.tile(np.float32(OLIVE), (len(p), 1)), BLACK, np.clip(dark + .55 * lump, 0, 1))
    return mix(tone, SICK, ease(rough(p, .22, 3, 151), .12, .60) * .55)


ALONG = ('back', 'neck', 'neck 2', 'tail R', 'tail L')


def body_skin(w):
    """Bony plates on the back, lumps and scales on the sides, stretched skin under the hump and a creased pale belly."""
    p = w.p
    best, s, arc, girth, own = (np.zeros(len(p), 'f4') for _ in range(5))
    for n, name in enumerate(ALONG):
        share, along, over, whole = w.of(name)
        more = share >= best
        best, s, arc, girth, own = (np.where(more, new, old) for new, old in ((share, best), (along, s), (over, arc), (whole, girth), (n, own)))
    girth = np.maximum(girth, .02)
    over, lump = np.abs(arc), rough(p, .13, 3, 3)
    small = np.interp(girth, (.04, .20, .60), (.42, .75, 1.)).astype('f4')
    young = own == 2                                                       # the second neck has hardly any scales
    wobble = .14 * noise(p, .07, 6)
    wide, deep = .070 * small, .082 * small
    _, x, along, cell = tiles(s / deep + wobble, arc / wide + wobble, .5)
    luck, more = chance(cell, 5), chance(cell, 8)
    reach = (np.abs(x) / (.41 + .07 * more)) ** 2.6 + (np.abs(along) / (.43 + .05 * luck)) ** 3.
    bony = (1 - ease(over / girth + .07 * lump, .30, .46)) * (1 - .85 * young)
    scute = 1 - ease(reach, .55, 1.15)
    keel = np.clip(1 - np.abs(x + .1 * (more - .5)) * 3.2, 0, 1) ** 1.1 * (.25 + .75 * ease(along, -.40, .34)) * (1 - ease(np.abs(along), .36, .47))
    between, _ = pebbles(np.stack([s, arc], 1), .011, 4)
    back = (scute * (.0085 + .0016 * rough(p, .015, 2, 15)) + keel * .030 * (.35 + .8 * luck)) * small + (1 - scute) * ease(between, .1, .7) * .0018
    # A saw of blades runs over both tails.
    tail = own >= 3
    blade = np.clip(1 - over / .013, 0, 1) ** .7 * tail * (.030 + .045 * ease(girth, .06, .2)) * (.25 + .75 * np.abs(((s / .052) % 1) - .1))

    q = np.stack([s * .8, arc], 1)
    big, number = pebbles(q, .048, 2)
    fine, other = pebbles(q, .017, 7)
    large = number > .52
    side = np.where(large, ease(big, .10, .80) ** .8 * .0125 * (.5 + number), ease(fine, .05, .7) * .0034) * np.where(young, .25, 1)
    belly = ease(over, girth * .66, girth * .80) * (~young)
    edge, _, by, _ = tiles(s / .062, arc / .055, 0.)
    under = ease(edge, .01, .08) * .0034 + .0008 * by
    # Ribs show under the stretched skin, and it hangs in creases before the hips and under the necks.
    ribs = np.exp(-((((s + .25 * over) / .098) % 1 - .5) / .20) ** 2) * ease(over / girth, .34, .50) * (1 - ease(over / girth, .70, .84)) * ease(s, .75, .95) * (1 - ease(s, 1.55, 1.75)) * (own == 0)
    creases = (.0065 * np.sin(s * 74 + 3 * lump + over * 11) * ease(over, .10, .22) * (own != 0) + .0050 * np.sin(over * 60 + 3 * lump) * ease(over, .22, .34) * (own == 0)) * small
    lift = mix(mix(side, under, belly), back, bony) + blade + .017 * ribs + creases * (1 - belly) + .006 * lump

    tone = ground_tone(p, lump, .50)
    tone = mix(tone, SICK, ease(over, girth * .40, girth * .70) * .55 * (1 - bony))
    tone = mix(tone, BRUISE, ease(rough(p, .11, 3, 161), .15, .55) * .55 * (1 - bony))
    tone = mix(tone, PALE, belly * .75)
    tone = mix(tone, PALE, young * (.50 + .25 * lump))
    veins = 1 - ease(np.abs(noise(p, .055, 163) + .35 * noise(p, .022, 164)), .0, .10)
    tone = mix(tone, BRUISE, veins * (.25 + .55 * young) * (1 - bony))
    worn = np.clip(bony * keel * 1.2 + blade * 14, 0, 1)
    tone = mix(tone, ASH, worn * (.3 + .5 * luck) * .8)
    low = np.where(bony > .5, 1 - scute, np.where(belly > .5, 1 - ease(edge, 0, .05), 1 - ease(np.where(large, big, fine), 0, .3)))
    tone = mix(tone, MUD, low * np.where(young, .2, .65))
    tone = tone * (1 + .24 * (np.where(bony > .5, luck, other) - .5))[:, None]
    gloss = .46 + .20 * worn - .20 * low + .12 * belly + .16 * young
    return lift + noise(p, .005, 9) * .0003, tone, gloss


def leg_skin(w):
    """Round scales that grow into knobs towards the elbows, rings on the toes. The thin legs are nearly bare."""
    p = w.p
    lump = rough(p, .11, 3, 3)
    scale, number = pebbles((p * (1, 1, 1.2)).astype('f4'), .026, 21)
    knob, high = pebbles(p, .070, 23)
    best, up, toe, ring, knees = (np.zeros(len(p), 'f4') for _ in range(5))
    bare = w.among('mid')
    for name, k in w.shape.index.items():
        if not name.startswith(('front', 'mid', 'hind')): continue
        more = w.share[k] > best
        up, best = np.where(more, np.cos(w.angle[k]), up), np.maximum(best, w.share[k])
        if ' toe ' in name:
            toe += w.share[k]
            ring += w.share[k] * np.abs(((w.s[k] / .019) % 1) - .5) * 2
        else: knees += w.share[k] * np.exp(-((w.s[k] / w.shape.limbs[k].length - .55) / .17) ** 2)
    toe = np.clip(toe * 1.5, 0, 1)
    knobs = ease(knob, .15, .85) * (high > .35) * np.clip(knees * 1.2, 0, 1) * (1 - bare)
    lift = mix(ease(scale, .08, .7) * (.0036 + .0034 * number) * (1 - .7 * bare) + .020 * knobs, ease(ring, .08, .5) * .0024 + .0003, toe)
    sinew = np.abs(noise((p * (1, 1, .16)).astype('f4'), .020, 27))
    lift = lift + bare * (1 - toe) * .0045 * (1 - ease(sinew, 0, .35))
    groove = mix(1 - ease(scale, 0, .28), 1 - ease(ring, 0, .3), toe) * (1 - .6 * bare)
    tone = mix(ground_tone(p, lump, .55), SICK, ease(-up, .1, .8) * .45)
    tone = mix(tone, PALE, bare * .60)
    tone = mix(tone, BRUISE, ease(rough(p, .09, 3, 171), .1, .5) * (.35 + .4 * bare))
    tone = mix(mix(tone, ASH, knobs * .4), MUD, groove * .6) * (1 + .25 * (number - .5))[:, None]
    return lift + noise(p, .005, 9) * .0003, tone, .44 - .15 * groove + .2 * bare


def wrap(angle): return (angle + np.pi) % (2 * np.pi) - np.pi


def first_head(w): return head_skin(w, HEAD, 'skull', ('jaw R', 'jaw L'), 0.)
def second_head(w): return head_skin(w, HEAD_2, 'skull 2', ('jaw 2',), 1.)


def in_mouth(w, frame, skull, jaws):
    """Which places are inside the mouth, which belong to a lower jaw, how far round they are and how far along."""
    share, s, arc, girth = w.of(skull)
    over = np.abs(arc) / np.maximum(girth, .01)
    inside, best, lower = ease(over, .70, .77) * ease(s / frame.size, .08, .14), share, np.zeros(len(w.p), bool)
    for name in jaws:
        n = w.shape.index[name]
        part, js, jarc, jgirth = w.of(name)
        more = part > best
        # A whole jaw is open on top, a half one also on the side where the other half was.
        middle, wide = {'R': (-.95, 1.35), 'L': (.95, 1.35)}.get(name[-1], (0., .72))
        here = (1 - ease(np.abs(wrap(w.angle[n] - middle)), wide - .12, wide + .10)) * ease(js / frame.size, .06, .12)
        inside, over, s = np.where(more, here, inside), np.where(more, np.abs(jarc) / np.maximum(jgirth, .01), over), np.where(more, js, s)
        lower, best = lower | more, np.maximum(best, part)
    return np.clip(inside, 0, 1).astype('f4'), lower, over, s / frame.size


def head_skin(w, frame, skull, jaws, young):
    """Bone with skin grown to it, split by scars, small scales on the cheeks, and the mouth. ``young``: 1 for the half-grown head."""
    p, k = frame.home(w.p), frame.size
    x, lump = np.abs(p[:, 0]), rough(p, .09, 3, 3)
    inside, lower, over, s = in_mouth(w, frame, skull, jaws)
    pits, _ = pebbles(p, .013, 31)
    cracks = np.abs(noise(p, .034, 41))
    cheek, number = pebbles(p, .012, 51)
    bony = (~lower) * (1 - ease(over, .42, .56))
    horns = pebbles(p, .030, 53)
    top = .0040 * rough(p, .024, 3, 61) - .0022 * (1 - ease(cracks, .0, .09)) - .0018 * ease(pits, .45, .95) + .0075 * ease(horns[0], .2, .9) * (horns[1] > .62) * (1 - ease(p[:, 1], .92, 1.05))
    flank = .0024 * ease(cheek, .06, .6) + .0018 * rough(p, .02, 2, 71)
    lift = mix(flank, top, bony) * (1 - .55 * young)
    tooth = np.abs(((s / TEETH_APART + .5 * lower) % 1) - .5) * 2
    lip = np.exp(-((over - .66) / .06) ** 2) * (~lower) + np.exp(-((inside - .5) / .33) ** 2) * lower * .8
    lift = lift + lip * (.0035 + .0030 * tooth)
    ridges = .0016 * np.sin(p[:, 1] * 230 + 9 * noise(p, .03, 81)) + .0012 * rough(p, .012, 2, 83)
    lift = mix(lift, ridges, inside)

    tone = mix(ground_tone(w.p, lump, .55), ASH, bony * ease(rough(p, .03, 3, 91), .0, .7) * .50)
    tone = mix(tone, SICK, (1 - bony) * .50)
    tone = mix(tone, PALE, np.full(len(p), .62 * young))
    veins = 1 - ease(np.abs(noise(p, .045, 163) + .35 * noise(p, .018, 164)), .0, .10)
    tone = mix(tone, BRUISE, veins * (.18 + .6 * young))
    tone = mix(tone, GUM, np.clip(lip, 0, 1) * .75)
    tone = mix(tone, MUD, np.where(bony > .5, 1 - ease(cracks, 0, .07), 1 - ease(cheek, 0, .25)) * (.55 - .3 * young))
    # Deep in the mouth it gets dark, but for the light.
    wet = mix(np.tile(np.float32(MOUTH), (len(p), 1)), GUM, np.clip(ease(x, .05, .085) + .45 * noise(p, .02, 17), 0, 1))
    wet = mix(wet, DEEP, (1 - ease(p[:, 1], .84, 1.02)) * .8)
    tone = mix(tone, wet, inside)
    lift, tone = eyes(p, lift, tone, young)
    # Where the jaw is split the bone of both halves has healed badly, and flesh shows.
    if not young:
        split = lower * inside * ease(np.abs(rough(p, .03, 3, 181)), .10, .35)
        tone = mix(tone, DEEP, split * .5)
    return lift * k, tone, np.clip(.46 + .10 * bony + .40 * inside + .12 * young, 0, 1)


def eyes(p, lift, tone, young):
    """Lids round the eyes. The young head has one that is far too large, and only a scar on the other side."""
    if young: rows = ((BLIND, BLIND_SIZE, BRUISE),)
    else: rows = ((EYE, EYE_SIZE, BLACK), (EYE * (-1, 1, 1), EYE_SIZE, BLACK))
    for at, size, rim in rows:
        at = at * ((-1, 1, 1) if young else (1, 1, 1))
        around = np.linalg.norm((p - np.float32(at)) / (1, 1.2, 1), axis=1) / size
        lift = lift + .0045 * np.exp(-((around - 1.32) / .22) ** 2) + .0022 * np.exp(-((around - 1.95) / .2) ** 2)
        tone = mix(tone, rim, (1 - ease(around, 1.0, 1.8)) * .85)
    return lift, tone


def plate_skin(w):
    """Bone that has grown in layers and broken: rings, splinters along its edges, stained at its root, bleached at its top."""
    p = w.p
    best, t = np.zeros(len(p), 'f4'), np.zeros(len(p), 'f4')
    for name, k in w.shape.index.items():
        if not name.startswith(('plate', 'horn')): continue
        more = w.share[k] > best
        best, t = np.where(more, w.share[k], best), np.where(more, w.s[k] / w.shape.limbs[k].length, t)
    grain = noise((p * (1, 1, .20)).astype('f4'), .012, 191)
    rings = np.sin(t * 46 + 4 * noise(p, .05, 192))
    splits = 1 - ease(np.abs(noise((p * (1, 1, .28)).astype('f4'), .034, 193)), 0, .09)
    chips = rough(p, .040, 3, 194)
    lift = .0028 * grain + .0016 * rings - .0075 * splits * ease(t, .25, .6) + .0120 * chips * ease(t, .30, .75) + .010 * (1 - ease(t, .22, .40))
    tone = mix(np.tile(np.float32(OLD_BONE), (len(p), 1)), BONE, np.clip(ease(t, .30, .92) * .8 + .22 * grain, 0, 1))
    tone = mix(tone, MUD, splits * .8)
    tone = mix(tone, RAW, (1 - ease(t + .08 * chips, .24, .40)) * .85)
    return lift, tone, .36 + .25 * (1 - ease(t, .2, .4)) + .08 * grain


def bulging(w):
    """For the growths: how far from their top towards their root (0 to 1), and their veins."""
    p = w.p
    best, t = np.zeros(len(p), 'f4'), np.zeros(len(p), 'f4')
    for name, k in w.shape.index.items():
        if not name.startswith('boil'): continue
        more = w.share[k] > best
        best, t = np.where(more, w.share[k], best), np.where(more, 1 - w.s[k] / w.shape.limbs[k].length, t)
    lines = np.abs(noise(p, .048, 201) + .40 * noise(p, .020, 202))
    return t, 1 - ease(lines, .0, .13)


def boil_skin(w):
    """The animal's own skin, stretched until its scales part and light comes through, with dark veins and a sore at the top."""
    t, veins = bulging(w)
    p = w.p
    scale, number = pebbles(p, .022, 203)
    kept = ease(t + .22 * rough(p, .06, 3, 206), .42, .78)                  # scales are left at the root
    wet = rough(p, .055, 3, 204)
    lift = .0055 * veins + .020 * rough(p, .11, 2, 207) + .006 * wet + kept * ease(scale, .1, .7) * .0050 * (.4 + number)
    tone = mix(np.tile(np.float32(BOIL), (len(p), 1)), RAW, np.clip(.45 + .7 * wet, 0, 1) * .75)
    tone = mix(tone, SICK, ease(rough(p, .08, 2, 208), .1, .6) * .5)
    tone = mix(tone, VEIN, veins * .75)
    sore = (1 - ease(t + .10 * noise(p, .03, 205), .02, .20))
    tone, lift = mix(tone, DEEP, sore * .8), lift - .010 * sore
    tone = mix(tone, mix(np.tile(np.float32(OLIVE), (len(p), 1)), BLACK, 1 - ease(scale, .0, .4)), kept * ease(scale, .0, .25) * .85)
    return lift, tone, .80 - .30 * kept


def sac_skin(w):
    """The throat: thin folded skin that fills with air and light."""
    p = w.p
    _, s, arc, girth = w.of('sac')
    folds = np.sin(arc * 130 + 5 * noise(p, .06, 211))
    veins = 1 - ease(np.abs(noise(p, .045, 212) + .4 * noise(p, .02, 213)), 0, .12)
    tone = mix(mix(np.tile(np.float32(PALE), (len(p), 1)), RAW, .45 + .25 * folds), VEIN, veins * .8)
    return .0045 * folds + .0030 * veins, tone, np.full(len(p), .72, 'f4')


def tongue_skin(w):
    """Wet and knobbly, with a furrow down its middle, blue veins, and white sores."""
    p = w.p
    _, s, arc, _ = w.of('tongue')
    bud, number = pebbles(p, .011, 231)
    furrow = np.exp(-(arc / .012) ** 2) * w.of('tongue')[0]
    waves = np.sin(s * 95 + 4 * noise(p, .05, 232))
    sore = ease(rough(p, .045, 2, 233), .30, .50)
    veins = 1 - ease(np.abs(noise(p, .050, 234)), 0, .10)
    tone = mix(np.tile(np.float32(LICK), (len(p), 1)), GUM, np.clip(.45 - .35 * waves + .5 * furrow, 0, 1))
    tone = mix(mix(tone, BRUISE, veins * .55), FAT, sore * .5)
    return .0028 * ease(bud, .1, .7) * (.3 + number) + .0032 * waves - .0090 * furrow - .0040 * sore, tone, np.full(len(p), .90, 'f4')


def glow(w):
    """What shines by itself: cracks in the flesh, the growths, the throat, deep in both mouths."""
    p = w.p
    light = np.zeros(len(p), 'f4')
    boils = np.clip(w.among('boil'), 0, 1)
    bone = ease(ribs_of(w), .35, .6)
    light += flesh(p)[3] * ease(opened(w), .4, .9) * .55 * (1 - bone)
    t, veins = bulging(w)
    kept = ease(t + .22 * rough(p, .06, 3, 206), .42, .78)
    light += ease(boils, .4, .8) * (1 - .85 * veins) * (1 - .95 * kept) * (.10 + .40 * ease(rough(p, .10, 2, 221), -.25, .55)) * (1 - ease(t, .35, .8))
    folds = .5 + .5 * np.sin(w.of('sac')[2] * 130 + 5 * noise(p, .06, 211))
    light += w.of('sac')[0] * (.10 + .30 * folds)
    for frame, skull, jaws, much in ((HEAD, 'skull', ('jaw R', 'jaw L'), .75), (HEAD_2, 'skull 2', ('jaw 2',), .55)):
        mine = np.clip(w.of(skull)[0] + sum(w.of(j)[0] for j in jaws), 0, 1)
        q = frame.home(p)
        light += mine * in_mouth(w, frame, skull, jaws)[0] * (1 - ease(q[:, 1] + .05 * rough(q, .05, 3, 223), .80, .98)) * much * (.12 + .88 * ease(np.abs(noise(q, .030, 224) + .5 * noise(q, .013, 225)), .0, .42))
    light = np.clip(light, 0, 1)[:, None]
    return light * (LIGHT * (1 - light) + np.float32((1., 1., .55)) * light)


def aged(w):
    """The same skin after sixty years more, for Old Glory: worn down, barnacles in clusters, long scars and a coat of weed."""
    lift, tone, gloss = drawing(w)
    p = w.p
    _, s, arc, girth = w.of('back')
    girth = np.maximum(girth, .02)
    trunk = np.clip(w.of('back')[0] + w.of('neck')[0] + w.of('skull')[0], 0, 1) * (1 - torn(p))
    scars = np.zeros(len(p), 'f4')
    for start in (-.62, -.74, -.86, -.98, -1.10):
        off = (p[:, 1] - start - .9 * arc + .014 * noise(p, .07, 43)) / .011
        scars = np.maximum(scars, np.exp(-off ** 2) * (1 - ease(np.abs(arc + .02), .10, .15)))
    scars *= trunk
    lift, tone = lift - .008 * scars, mix(tone, SCAR, scars * .75)
    top = trunk * (1 - ease(np.abs(arc) / girth, .50, .72))
    weed = ease(rough(p, .10, 4, 51), -.10, .45) * top
    strands = noise(np.stack([s / .07, arc / .009, 0 * s], 1).astype('f4'), 1., 53)
    lift, tone = lift + weed * (.0024 + .0020 * strands), mix(tone, WEED, weed * (.62 + .2 * strands))
    where = ease(rough(p, .08, 3, 61), .22, .50) * trunk * (1 - ease(np.abs(arc) / girth, .66, .80)) * (1 - scars)
    for size, seed in ((.022, 63), (.013, 67)):
        cone, number = pebbles(np.stack([s, arc], 1).astype('f4'), size, seed)
        grown = where * (number > .45)
        shell, crater = ease(cone, .04, .34) * grown, ease(cone, .70, .90) * grown
        lift = lift + size * (.42 * shell - .34 * crater)
        tone = mix(mix(tone, SHELL, shell * (.75 + .25 * number)), BLACK, crater * .8)
        gloss = gloss * (1 - .5 * shell)
    return lift, tone, np.clip(gloss - .16 * weed, .05, 1)


def swells():
    """Lumps and hollows that no limb gives."""
    out = [Swell((.38, .64, 1.18), (.22, .28, .22), .060), Swell((-.34, .46, 1.12), (.18, .22, .18), .040), Swell((.56, .56, .86), (.16, .20, .20), .030),        # shoulders
           Swell((.24, -.86, .80), (.17, .24, .16), .040), Swell((-.24, -.88, .80), (.16, .24, .16), .035),        # hips
           Swell((0, -.36, .53), (.24, .30, .14), -.050), Swell((.02, .46, .60), (.30, .34, .12), .030)]           # drawn-in belly, deep chest
    k = HEAD.size
    for s in (-1, 1):
        at = lambda *p: tuple(HEAD.out(p))
        out += [Swell(at(s * .056, .920, .414), (.042 * k, .058 * k, .046 * k), .040 * k),            # bony roof over the eye
                Swell(at(s * .066, .855, .418), (.044 * k, .050 * k, .034 * k), .020 * k),            # horns of the skull behind it
                Swell(at(s * .024, 1.246, .386), (.022 * k, .026 * k, .018 * k), .013 * k),           # nostrils on their cushion
                Swell(at(s * .023, 1.252, .399), (.008 * k, .013 * k, .011 * k), -.014 * k),
                Swell(at(s * .112, 1.195, .350), (.030 * k, .036 * k, .030 * k), .012 * k),           # the snout widens over the great teeth
                Swell(at(s * .112, 1.045, .345), (.030 * k, .050 * k, .030 * k), .009 * k),
                Swell(at(s * .118, .80, .325), (.050 * k, .080 * k, .065 * k), .026 * k)]             # the muscle of the jaw
    k = HEAD_2.size
    at = lambda *p: tuple(HEAD_2.out(p))
    out += [Swell(at(-.074, .905, .412), (.055 * k,) * 3, .030 * k), Swell(at(.060, .895, .428), (.060 * k,) * 3, .034 * k),       # the bulging eye, and the lump that grew over the other
            Swell(at(.095, .86, .395), (.035 * k,) * 3, .022 * k), Swell(at(.060, 1.150, .368), (.024 * k,) * 3, .012 * k),
            Swell(at(.0, .80, .325), (.10 * k, .06 * k, .05 * k), .012 * k)]
    return out


def shape(skin=drawing):
    limbs = [TRUNK, Limb('neck', NECK, blend=.09), Limb('neck 2', NECK_2, blend=.09), Limb('tail R', TAIL_R, blend=.045), Limb('tail L', TAIL_L, blend=.045)]
    for n, row in enumerate(BOILS): limbs += boil(n, *row)
    limbs += [plate(n, *row) for n, row in enumerate(PLATES)]
    sac = [(0, .60, .245, .070, .05, .060), (0, .70, .232, .100, .05, .098), (0, .79, .235, .092, .05, .090), (0, .87, .245, .055, .03, .045)]
    limbs += [HEAD.limb('sac', sac, .05), HEAD.limb('skull', SKULL, .055)]
    for name, side in (('jaw R', 1), ('jaw L', -1)): limbs.append(HEAD.limb(name, hung(HALF_JAW, GAPE, SPREAD, side), .035))
    limbs += [HEAD_2.limb('skull 2', SKULL_2, .060), HEAD_2.limb('jaw 2', hung(JAW_2, GAPE_2), .028)]
    limbs += [HEAD.limb('tongue', TONGUE, .022)] + [HEAD.limb(name, rows, .018) for name, rows in TIPS.items()]
    for name in LEGS: limbs += leg(name)
    limbs += [horn(n, *row) for n, row in enumerate(HORNS)]
    whole = Shape(limbs, swells(), skin)
    whole.glow = glow
    return whole


# How it is cast: the size of the finest cubes in metres and how many triangles are kept, the space it fills, where the skin is cut
# round, and what is drawn finer than the rest.
FINISHED = .0055, 56000
BOX = (-1.08, -3.40, -.02), (1.02, 2.54, 2.12)
CUTS = {'back': (.32, .66, 1.0, 1.34, 1.70, 2.1, 2.6), 'neck': (.25,)}
LARGER = {'skull': 1.6, 'jaw R': 1.5, 'jaw L': 1.5, 'skull 2': 1.8, 'jaw 2': 1.7, 'sac': 1.3, 'tongue': 1.4}


def wanted(p):
    """The heads, the feet and the burst back need their points, the belly does not."""
    head = ease(p[:, 1], 1.45, 1.65)
    second = 1 - ease(np.linalg.norm((p - np.float32((-.68, 1.36, 1.50))) / (1, 1.3, 1), axis=1), .30, .42)
    feet = (1 - ease(p[:, 2], .10, .20)) * (np.abs(p[:, 0]) > .3)
    top = ease(p[:, 2], 1.10, 1.30) * .62
    bends = .30 * ((p[:, 2] > .60) | (p[:, 1] < -1.2) | (np.abs(p[:, 0]) > .36))        # flanks, tail and legs
    return np.clip(np.maximum.reduce([head * .95, second, feet * .85, top + .12, bends]), 0, 1)
