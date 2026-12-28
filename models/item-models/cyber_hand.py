"""A hand of steel cut off at the wrist: it stands on its finger tips, cards of green circuits on its bones, torn wires where the arm was."""
from radio_parts import *
pick = np.random.default_rng(21)
WRIST = np.array([9.2, 1.6, 9.6])


def plate_of(long, a, b, hole=True):
    """The outline of a cheek: a rounded bar, wide a at the near end and b at the far one."""
    q = np.radians(np.linspace(90, 270, 6))
    one = np.c_[np.cos(q) * a, np.sin(q) * a]
    two = np.c_[long - np.cos(q) * b, -np.sin(q) * b]
    out = [np.r_[one, two]]
    if hole and long > 2.2:
        out.append(ring_(min(a, b) * .42, 8, (long * .52, 0))[::-1])
    return out


def bone(a, b, w, w2, up, tip=False, card=False):
    """One link of a finger from joint to joint."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    long = np.linalg.norm(b - a)
    with At(a, along=b - a, up=up):
        for s in (-1, 1):
            with At((0, s * w * .62, 0), np.stack([(1., 0, 0), (0, 0, 1.), (0, -1., 0)], 1)):
                slab(plate_of(long if not tip else long * .62, w * .72, w2 * (.72 if not tip else .60)), -.09, .09, 'steel', .035)
            with At((0, s * (w * .62 + .09), 0), upon((0, s, 0))):              # pins through the joint
                lathe([(w * .40, 0), (w * .40, .13), (w * .28, .2)], 'brass', 9, 32, False, False)
                screw((0, 0, .18), r=w * .2, high=.07, sides=8)
        tube([(0, -w * .56, 0), (0, w * .56, 0)], w * .56, 'dark', 12)
        block((long * .5, 0, .06 * w), (long * .34, w * .34, w * .30), 'cast', .10, 1)
        # below runs a piston, above a cord in guides
        tube([(long * .14, 0, -w * .62), (long * .55, 0, -w * .74)], w * .24, 'cast', 9)
        tube([(long * .54, 0, -w * .74), (long * .90, 0, -w * .62)], w * .13, 'chrome', 7)
        for s in (-.22, .22):
            tube([(-.1, s * w, w * .74), (long * .3, s * w, w * .64), (long * .7, s * w, w * .62), (long * (1.02 if not tip else .66), s * w, w2 * .74)], .055 + .02 * w, 'cord', 5)
        for x in (.28, .72)[:1 if tip else 2]:
            block((long * x, 0, w * .58), (.10, w * .44, .14), 'brass', .03, 0)
        if card:
            with At((long * .50, 0, w * .80)):
                slab([rounded(long * .56, w * 1.05, .08, 1)], -.04, .04, 'card', .015)
                for x in (-.16, .10):
                    block((long * x, 0, .12), (long * .07, w * .22, .09), 'chip', .02, 0)
                for x in np.linspace(-.22, .22, 4):
                    dot((long * x, w * .40), .07)
        if tip:                                                               # the last link ends in a worn rubber pad
            c = lambda x, h, k, z: np.c_[np.full(12, x), round_(12) * (w2 * h, w2 * k) + (0, z)]
            loft([c(long * .42, .55, .52, 0), c(long * .55, .72, .68, 0), c(long * .80, .66, .62, -.03), c(long * .95, .48, .46, -.08), c(long, .22, .22, -.12)], 'rubber', True, True, 50)
            loft([c(long * .50, .78, .74, 0), c(long * .60, .80, .76, 0)], 'steel', True, True, 30)


# ----- the palm: a carrier at the wrist, a shaft of knuckles, four bones between
KNUCKLES = np.array([(-3.2, -3.9, 10.4), (-4.0, -1.25, 11.0), (-3.6, 1.4, 10.9), (-2.4, 3.9, 10.2)])
ROOTS = np.array([(6.6, -1.7, 9.7), (6.5, -.1, 10.1), (6.6, 1.6, 10.2), (6.9, 3.2, 9.8)])
for k in range(4):
    a, b = ROOTS[k], KNUCKLES[k]
    long = np.linalg.norm(b - a)
    with At(a, along=b - a, up=(0, 0, 1)):
        for s in (-1, 1):
            tube([(0, s * .52, -.1), (long * .5, s * .56, .16), (long, s * .52, 0)], .20, 'steel', 8)
        tube([(-.2, 0, -.55), (long * .55, 0, -.62)], .42, 'cast', 10)
        lathe_ = At((long * .55, 0, -.62), upon((1, 0, 0)))
        with lathe_:
            lathe([(.46, -.3), (.46, .1), (.3, .2)], 'brass', 10, 32, True, True)
        tube([(long * .55, 0, -.62), (long * .97, 0, -.35)], .18, 'chrome', 8)
        for x in (.2, .5, .8):
            block((long * x, 0, .12), (.22, .80, .16), 'cast', .05, 0)
        tube([(0, .1, .42), (long * .4, .1, .5), (long + .4, .1, .85)], .09, 'cord', 5)
        if k != 3:                                                            # a card lies on each, burnt here and there
            with At((long * (.52, .40, .62)[k], 0, .62), turned(x=(-6, 3, 5)[k], y=(2, -3, 1)[k])):
                slab([rounded(4.4, 1.8, .12, 1)], -.05, .05, 'card', .02, weight=1.2)
                for x, y, u, v in ((-1.3, .1, .55, .38), (.2, -.25, .42, .3), (1.3, .2, .5, .36)):
                    block((x, y, .16), (u, v, .12), 'chip', .03, 0)
                    for i in range(3):
                        for s in (-1, 1):
                            tube([(x - u * .6 + i * u * .6, y + s * v, .16), (x - u * .6 + i * u * .6, y + s * (v + .14), .04)], .035, 'tin', 4, start=False, end=False)
                for i in range(6):
                    dot((-1.9 + i * .75, (-.72, .70)[i % 2]), .08)
                resistor((-.6, .62), (.5, .62), .09, .14, .5, sides=6)
for a, b in zip(KNUCKLES[:-1], KNUCKLES[1:]):                                 # the shaft through the knuckles
    tube([a, b], .34, 'steel', 9)
    m = (a + b) / 2
    with At(m, upon(b - a)):
        lathe([(.62, -.45), (.70, -.35), (.70, .35), (.62, .45)], 'cast', 12, 32, True, True)
c = np.array([7.3, .8, 9.8])
with At(c, along=(-1, 0, .05), up=(0, 0, 1)):                                 # the wrist: a cast block, a ring gear, a torn collar
    block((0, 0, 0), (1.3, 3.1, 1.35), 'cast', .5, 2)
    for y in (-2.2, 0, 2.2):
        screw((0, y, 1.35), r=.36, high=.2)
        block((.0, y + 1.1, 1.4), (.9, .14, .14), 'steel', .04, 0)
with At(WRIST, upon((1, .05, .02))):
    a = np.arange(40) * 2 * np.pi / 40
    k = np.where(np.arange(40) // 2 % 2 == 0, 1, .92)
    e = lambda r, z: np.c_[np.cos(a) * r * 1.0 * k, np.sin(a) * r * .72 * k, np.full(40, z)]
    loft([e(2.6, -.8), e(3.0, -.75), e(3.0, -.1), e(2.6, 0)], 'steel', True, True, 30)
    b_ = np.arange(28) * 2 * np.pi / 28
    torn = 1.3 + .55 * np.sin(b_ * 3 + 1) + .38 * np.sin(b_ * 7) + .3 * pick.uniform(-1, 1, 28)
    f = lambda r, z: np.c_[np.cos(b_) * r, np.sin(b_) * r * .74, z * np.ones(28)]
    loft([f(2.35, -.1), f(2.5, .3), f(2.52, torn * .7), f(2.7, torn), f(2.5, torn * .98), f(2.30, torn * .65), f(2.2, .1)], 'cast', False, False, 40)
    lid([f(2.25, 0)[:, :2]], .12, 'dark')
    # the wires and hoses that held it to the arm
    for n in range(34):
        q, r = pick.uniform(0, 6.283), 1.95 * math.sqrt(pick.uniform(0, 1))
        p = np.array([math.cos(q) * r, math.sin(q) * r * .7, .05])
        out = np.array([math.cos(q) * r * .55, math.sin(q) * r * .55 + .0, 1.0])
        long = pick.uniform(1.6, 5.2)
        bend = pick.normal(0, .55, 3) * (1, 1, .3)
        sag = np.array([-.03, 0, 0]) * 0
        pts = curve([p, p + out * long * .4 + bend * .3, p + out * long * .75 + bend, p + out * long * .95 + bend * 2.1 + (0, 0, -.35 * (n % 3))], .45)
        rad = pick.choice((.09, .11, .13, .20), p=(.35, .35, .2, .1))
        kind = pick.choice(('wire_red', 'wire_brown', 'copper', 'wire_green', 'wire_black'), p=(.30, .30, .2, .1, .1))
        tube(pts, rad, str(kind), 5, start=False)
        if kind != 'copper' and rad < .15:                                    # bare strands at the end
            end, way = pts[-1], pts[-1] - pts[-2]
            way = way / np.linalg.norm(way)
            for j in range(3):
                g = pick.normal(0, .3, 3)
                tube([end - way * .1, end + (way + g) * .35, end + (way + g * 2) * .62], .03, 'copper', 4, start=False)

# ----- four fingers and the thumb, no two bent alike
FINGERS = [((-7.6, -5.0, 9.0), (-10.2, -5.7, 4.9), (-10.4, -6.0, .10), 1.0), ((-8.9, -1.7, 9.8), (-12.3, -2.1, 5.5), (-12.9, -2.3, .10), 1.06), ((-8.2, 1.7, 9.6), (-11.2, 2.0, 5.2), (-12.3, 2.3, .10), 1.03), ((-6.2, 5.0, 8.8), (-8.2, 5.6, 4.6), (-8.0, 6.0, .10), .90)]
for k, (p1, p2, p3, w) in enumerate(FINGERS):
    p0 = KNUCKLES[k]
    ups = [np.array([-.4, 0, 1.]), np.array([-1., 0, .6]), np.array([-1., 0, .1])]
    bone(p0, p1, .98 * w, .86 * w, ups[0], card=k in (0, 1, 3))
    bone(p1, p2, .86 * w, .76 * w, ups[1], card=k in (1, 2))
    bone(p2, p3, .76 * w, .74 * w, ups[2], tip=True)
    root = p0 + (1.6, 0, .9)                                                  # a cable that slackens over the knuckles
    tube(curve([root, p0 + (-.3, .1, 1.5), np.add(p0, p1) / 2 + (-.4, .25, 1.35), np.add(p1, (-.9, .2, .75)), np.add(p1, p2) / 2 + (-.62, .05, .32)], .6), .10, ('wire_red', 'wire_black', 'wire_brown', 'wire_green')[k], 5)
t0, t1, t2, t3 = (5.6, -2.4, 8.6), (4.6, -6.6, 6.9), (1.9, -9.2, 3.8), (-1.3, -10.3, .10)
bone(t0, t1, 1.12, 1.0, (.3, -.4, 1))
bone(t1, t2, 1.0, .88, (.5, -1, .6), card=True)
bone(t2, t3, .88, .80, (.2, -1, .4), tip=True)
tube(curve([(5.8, -.8, 8.3), (4.2, -3.4, 7.0), (3.2, -5.6, 6.3), (3.0, -7.3, 5.3)], .6), .16, 'cord', 6)
tube(curve([(6.2, -.4, 8.4), (2.6, -1.8, 8.0), (-.8, -2.6, 8.8), (-2.8, -3.4, 9.6)], .6), .20, 'hose', 7)
tube(curve([(6.2, 2.2, 8.5), (2.2, 2.8, 7.9), (-1.0, 2.4, 9.0), (-3.0, 1.6, 10.0)], .6), .20, 'hose', 7)


def card(d):
    d.c[:] = rgb('35683d')
    d.tone(d.fuzz(1.2, 801, 4) * .25)
    a = np.abs((d.q[:, 0] / .30 + .25 * np.sign(np.sin(d.q[:, 1] * 5))) % 1 - .5)
    b = np.abs((d.q[:, 1] / .26) % 1 - .5)
    d.lay(rgb('7fb47c'), np.maximum(ramp(a, .16, .07) * (d.noise(.7, 803) > .0), ramp(b, .14, .06) * (d.noise(.7, 805) > .1)) * .8)
    d.r[:] = .36
    burnt = ramp(d.fuzz(1.3, 807, 4), .25, .75)
    d.lay(rgb('1a120c'), burnt * .85, .85)
    dirt(d, .6, seed=809)


rusty = rgb('5b3420')
STUFF = dict(RADIO, steel=metal(rgb('8c8880'), .36, .9, 811, .9, 1.45, .0012, rusty, .26), cast=metal(rgb('5a5751'), .5, .9, 813, .9, 1.6, .003, rusty, .32), dark=metal(rgb('3a3836'), .5, .8, 815, .9, 1.7), chrome=metal(rgb('b9b6af'), .2, .5, 817, .6),
             card=card, chip=plastic(rgb('1c1b1c'), .4, 819, .5), cord=metal(rgb('77726a'), .45, .6, 821, .9), hose=rubber(rgb('2a2523'), 823), rubber=rubber(rgb('2b2a29'), 825), copper=metal(rgb('a8623a'), .4, .6, 827, .5),
             wire_brown=plastic(rgb('5e3422'), .55, 829), wire_red=plastic(rgb('862418'), .5, 831))
finish('cyber_hand', STUFF, 1024, sight=(4., .5, .22))
V = (900, 720)
photograph('cyber_hand', {'a': ((-14, -46, 24), (0, 0, 5.5), 34, V), 'b': ((34, -26, 18), (1, 0, 6), 38, V), 'c': ((-34, 24, 24), (-2, 0, 6), 38, V), 'n': ((-14, -22, 20), (-4, -2, 7), 42, V)})
