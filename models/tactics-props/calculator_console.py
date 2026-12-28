"""The Calculator's console: a brown cabinet on a riveted plate; a green screen and a dial, a sloped desk, open works below it with valves, coils and red wires."""
from prop_kit import *
import radio_parts as rp
UNIT[0] = 2.5                                                                 # 1.5 x 1.25 x 1.5 m is 60 x 50 x 60
pick = np.random.default_rng(4)
at = lambda q, z: np.c_[q, np.full(len(q), z)]
loft([at(rounded(59, 59, 1, 2), 0), at(rounded(60, 60, 1, 2), .8), at(rounded(60, 60, 1, 2), 5.6), at(rounded(59, 59, 1, 2), 6.4)], 'plate', True, True, 35)
for f in (FRONT, BACK, LEFT, RIGHT):
    with At((0, 0, 0), f):
        rivets([(x, 3.2, 30) for x in np.linspace(-26, 26, 9)], (0, 0, 1), .75)
for sx in (-1, 1):
    for sy in (-1, 1):
        slab([rounded(11, 11, .8, 2, (sx * 23.6, sy * 23.6))], 6.2, 7.0, 'plate', .2)
        rivets([(sx * 23.6 + a, sy * 23.6 + b, 7.0) for a in (-3.6, 3.6) for b in (-3.6, 3.6)], (0, 0, 1), .6)
# the cabinet from its side: open below the desk in front
X0, X1 = -17., 17.
prof = [(-15, 24.6), (-15.4, 26.0), (-4.6, 31.4), (-.4, 47.6), (.6, 49.0), (2.2, 49.4), (6.6, 49.4), (7.6, 48.4), (7.6, 6.2), (-12, 6.2), (-12, 9.0), (-3, 9.0), (-3, 24.0)]
for s in (-1, 1):                                                             # cheeks
    with At((s * 16.2, 0, 0), RIGHT):
        cheek = ccw(np.array([(-15, 23.4), (-15.4, 26.2), (-4.6, 31.8), (-.4, 47.8), (.6, 49.4), (6.8, 49.8), (8, 48.6), (8, 6.2), (-13.4, 6.2), (-13.4, 9.4), (-11.0, 12.0), (-11.0, 21.4)]))
        slab([cheek], -.9, .9, 'wood', .3)
slab([rounded(31, 22, .5, 2, (0, -2.6))], 6.2, 8.8, 'dark', .3)
with At((0, 0, 0), RIGHT):
    slab([ccw(np.array([(-15, 24.4), (-15.2, 26.0), (-4.7, 31.4), (-.6, 47.4), (.6, 49.1), (6.8, 49.4), (7.6, 48.4), (7.6, 8.4), (-2.6, 8.4), (-2.6, 24.0)]))], -15.4, 15.4, 'wood', .25)
face = np.array([0, 4.1, 16.2]) / math.hypot(4.1, 16.2)
FACE = np.stack([(1., 0, 0), face, np.array([0, -16.2, 4.1]) / math.hypot(4.1, 16.2)], 1)
with At((0, -2.65, 39.3), FACE):
    slab([rounded(30.4, 15.8, .8, 2)], -.3, .35, 'bronze', .15)
    slab([rounded(19, 14, 1.2, 4, (-4.8, 0)), rounded(16.2, 11.2, .9, 4, (-4.8, 0))], .2, 1.5, 'dark', .35)
    loft([np.c_[rounded(16.8, 11.8, 1.0, 4) * f + (-4.8, 0), np.full(20, .6 + .5 * (1 - f * f))] for f in (1, .66, .33, .02)], 'screen', False, True, 60)
    PARTS[-2]['own'] = (PARTS[-2]['v'] - FRAME[-1][0]) @ FRAME[-1][1] - (-4.8, 0, 0)
    with At((10.4, 1.4, .3)):                                                 # a dial, half cream half red
        lathe([(4.2, 0), (4.3, 1.2), (3.8, 1.7), (3.5, 1.3)], 'pale', 28, 35, False, False)
        lathe([(3.55, 1.2), (.02, 1.22)], 'dial', 28, 35, False, False)
        PARTS[-1]['own'] = (PARTS[-1]['v'] - FRAME[-1][0]) @ FRAME[-1][1]
        block((-.6, .9, 1.4), (1.5, .13, .06), 'black', .03, 0, turned(z=125))
        lathe([(.5, 1.2), (.45, 1.7), (.02, 1.75)], 'pale', 10, 35, False, False)
    for x in (8.2, 10.4, 12.6):
        with At((x, -5.4, .3)):
            lathe([(.85, 0), (.85, .5), (.6, .7), (.55, 1.3), (.02, 1.5)], 'red' if x > 12 else 'pale', 12, 40, False, False)
desk = np.array([0, 10.7, 5.4]) / math.hypot(10.7, 5.4)
DESK = np.stack([(1., 0, 0), desk, np.array([0, -5.4, 10.7]) / math.hypot(10.7, 5.4)], 1)
with At((0, -10.0, 28.6), DESK):
    slab([rounded(31, 12, .6, 2)], -.4, .35, 'bronze', .2)
    slab([rounded(18, 8.6, .6, 3, (-5, 0))], .2, .7, 'dark', .15)
    for j in range(4):
        for i in range(9):
            with At((-12.2 + i * 1.8 + (j % 2) * .4, 2.9 - j * 1.9, .6)):     # round keys on stalks
                lathe([(.3, 0), (.3, .5), (.68, .55), (.68, .85), (.5, .95), (.02, .85)], 'pale' if (i + j) % 7 else 'red', 9, 40, False, False)
    with At((9.6, .6, .3)):                                                   # a knob of glass
        lathe([(2.6, 0), (2.5, .7), (1.7, 1.0), (1.5, 1.6)], 'pale', 20, 35, False, True)
        lathe([(1.45, 1.4), (1.75, 2.4), (1.5, 3.6), (.8, 4.2), (.02, 4.35)], 'bulb', 18, 60, False, False)
    for y in (-3.4, 4.0):
        block((13.6, y, .7), (.5, 1.2, .5), 'pale', .15, 1)
    rivets([(s * 14.6, t * 5.0, .35) for s in (-1, 1) for t in (-1, 1)], (0, 0, 1), .4)
# the works in the open front
slab([rounded(30, 1.0, .2, 1, (0, -3.2))], 8.6, 24.4, 'dark', .1)
for x, z, r, h in ((-11.4, 17.4, 2.0, 5.4), (-7.2, 18.6, 1.6, 4.8), (-3.4, 18.0, 1.8, 5.0), (-10.6, 11.8, 1.5, 4.4)):
    with At((x, -4.2, z), upon((0, -1, -.15))):                               # valves that stick out toward you
        lathe([(r * .9, 0), (r * .95, 1.0), (r * .8, 1.2)], 'pale', 14, 35, False, True)
        lathe([(r * .8, 1.1), (r, 2.2), (r, h - 1.4), (r * .7, h - .4), (r * .25, h), (.02, h + .5)], 'valve', 16, 60, False, False)
        lathe([(r * .5, 1.2), (r * .5, h - 1.6), (.02, h - 1.5)], 'pale', 10, 40, False, False)
for x, z in ((3.0, 15.5), (7.4, 15.5), (12.0, 15.5)):                         # copper coils standing
    lathe_ = At((x, -8.4 if x > 10 else -6.4, 8.8))
    with lathe_:
        lathe([(1.2, 0), (1.2, 13.4)], 'dark', 12, 35, False, True)
        t = np.arange(11 * 10 + 1) / 10 * 2 * np.pi
        tube(np.c_[np.cos(t) * 1.75, np.sin(t) * 1.75, 1.0 + t / 6.283 * 1.05], .5, 'coil', 5, start=False, end=False)
        lathe([(2.1, 12.6), (2.2, 13.2), (1.6, 13.8), (.6, 14.0), (.6, 15.2)], 'pale', 14, 35, True, True)
for k in range(30):                                                           # red and black wires hanging out
    a = np.array([pick.uniform(-13, 2), -3.8, pick.uniform(18, 23)])
    b = np.array([a[0] + pick.uniform(-4, 6), pick.uniform(-10.5, -5), pick.uniform(8.9, 12)])
    m = (a + b) / 2 + (pick.uniform(-2, 2), pick.uniform(-4, -1), pick.uniform(-3, 1))
    tube(curve([a, m, b, b + (pick.uniform(-2, 2), 1.5, -.1)], 1.7), .24, 'wire' if k % 4 else 'cable', 5, start=False, end=False)
pipe([(-15.0, -7, 14.6), (-9, -9.4, 14.6), (-5, -9.4, 13.4), (-5, -4, 13.4)], .8, 'pale', 10, 2, 4)
# pipes down the right cheek, a tank and red caps behind
for y, z in ((3.4, 38), (-6.6, 23)):
    pipe([(16.6, y, z), (19.4, y, z), (19.4, y, 6.6)], .95, 'pale', 12, 2.6, 5)
    with At((19.4, y, 6.4)):
        lathe([(2.0, 0), (2.0, .7), (1.3, 1.0)], 'pale', 14, 35, False, False)
    with At((16.8, y, z), upon((1, 0, 0))):
        lathe([(1.8, 0), (1.8, .7), (1.2, 1.0)], 'pale', 14, 35, False, False)
loft([at(rounded(25, 17, 1.4, 3, (0, 16.2)), 6.2), at(rounded(25, 17, 1.4, 3, (0, 16.2)), 33.6), at(rounded(23.6, 15.6, 1.2, 3, (0, 16.2)), 34.6)], 'wood', False, True, 35)
for z in (12, 27):
    strap([(-12.7, 8, z), (-12.7, 24.7, z), (12.7, 24.7, z), (12.7, 8, z)], 2.2, .5, 'bronze', [(-1, .3, 0), (-1, 1, 0), (1, 1, 0), (1, .3, 0)])
for x, y, m in ((8, 12.4, 'red'), (8, 19.8, 'red'), (0, 16, 'pale')):
    with At((x, y, 34.4)):
        lathe([(2.9, 0), (2.9, 2.0), (2.4, 2.6)], m, 18, 35, False, True)
        lathe([(1.6, 2.5), (1.9, 3.8), (1.9, 6.6), (1.2, 8.0), (.02, 8.6)], 'valve', 16, 60, False, False)
        lathe([(.9, 2.5), (.9, 6.0), (.02, 6.1)], 'pale', 10, 40, False, False)
pipe([(-7, 4.6, 49), (-7, 4.6, 52.2), (2, 4.6, 52.2), (2, 4.6, 49)], .55, 'pale', 8, 2.0, 4)
with At((0, 24.8, 20), BACK):
    for y in (-6, -3, 0, 3, 6):
        slab([rounded(16, 1.2, .5, 3, (0, y))], -.2, .5, 'bronze', .2)
CLEAR['valve'] = (rgb('d8e2dc'), .34, .06, 0, .15)
CLEAR['bulb'] = (rgb('f4f6ea'), .8, .1, 0, .5)
brown = rgb('4e3a22')


def dial(d):
    d.c[:], d.r[:] = rgb('dcd3a8'), .3
    x, y = d.q[:, 0], d.q[:, 1]
    r, t = np.hypot(x, y), np.degrees(np.arctan2(y, x))
    d.lay(rgb('b0201a'), (y < -.5) * 1.)
    d.lay(rgb('1c1916'), (np.abs(t / 22.5 - np.round(t / 22.5)) < .08) * (r > 2.3) * (r < 3.1) * (y > -.4))
    d.shine(rgb('fff0b0'), .28)
    dirt(d, .4, seed=3)


STUFF = dict(plate=steel_of(rgb('57452f'), 1, .52, .95, share=.2, big=9), wood=rusted(brown, .16, 3, .9, .5, big=9., metal_=.4), bronze=steel_of(rgb('8a6d43'), 5, .42, .85, share=.1), dark=steel_of(rgb('2a2520'), 7, .55, .9), pale=steel_of(rgb('b8b5aa'), 9, .30, .7),
             rivet=metal(rgb('8d7a5c'), .4, .7, 11), screen=glows(rgb('24e030'), 13, 1.25, .85), dial=dial, red=painted(rgb('a01c14'), seed=15, gloss=.3), black=plastic(rgb('141210'), .4, 17), coil=steel_of(rgb('b0703a'), 19, .32, .7), wire=plastic(rgb('8c1a12'), .45, 21, .6), cable=rubber(seed=23))
finish('calculator_console', STUFF, 2048, sight=(5., .9, .4), centre=False)
V = SIZE
photograph('calculator_console', {'a': ((-90, -130, 90), (0, 0, 24), 32, V), 'b': ((110, 100, 80), (0, 0, 24), 34, V), 'n': ((-16, -56, 40), (0, -4, 26), 42, V)})
