"""A computer that stands chest high: a louvred box, a sloped keyboard above it, a leaning face with three green windows and two red buttons. New grey, scorched, or rusted."""
from prop_kit import *
LOOK = globals().get('LOOK', 'grey')
NAME = 'computer_pedestal' + ('' if LOOK == 'grey' else '_' + LOOK)
UNIT[0] = 2.5                                                                 # .75 x 1.5 x .75 m is 30 x 60 x 30
at = lambda q, z: np.c_[q, np.full(len(q), z)]
lit = LOOK == 'grey'
for sx in (-1, 1):                                                            # skids of bent rod
    pipe([(sx * 13.4, -14.4, .7), (sx * 13.4, 14.4, .7)], .7, 'steel', 8)
    pipe([(sx * 13.4, -14.4, .7), (sx * 10, -14.4, 2.6)], .6, 'steel', 8)
pipe([(-13.4, -14.2, .7), (13.4, -14.2, .7)], .6, 'steel', 8)
pipe([(-13.4, 14.2, .7), (13.4, 14.2, .7)], .6, 'steel', 8)
loft([at(rounded(25, 25, 1.2, 3), 1.2), at(rounded(25.6, 25.6, 1.4, 3), 2.2), at(rounded(25.6, 25.6, 1.4, 3), 28.4), at(rounded(24.8, 24.8, 1.2, 3), 29.2)], 'dark', True, True, 35)
with At((0, -12.8, 15), FRONT):                                               # louvres in front in a pale frame
    slab([rounded(25.4, 27.4, 1.2, 3), rounded(21.8, 23.6, .8, 3)], -.2, .9, 'shell', .25)
    for y in np.linspace(-10.6, 10.6, 13):
        with At((0, y, .15), turned(x=-32)):
            block((0, 0, 0), (10.9, .85, .16), 'steel', .05, 0)
    for x in (-3.7, 3.7):
        block((x, 0, .25), (.3, 11.6, .5), 'steel', .1, 0)
with At((-12.8, 0, 15), LEFT):                                                # a door on the left with a lock and hinges
    slab([rounded(22, 24, 1.2, 3)], -.2, .6, 'dark', .25)
    with At((-8.4, 1, .6)):
        lathe([(1.2, 0), (1.2, .5), (.9, .7), (.02, .75)], 'steel', 16, 35, False, False)
        block((0, 0, .9), (.25, .9, .2), 'steel', .06, 0)
    for y in (-8, 8):
        block((10.6, y, .5), (.5, 1.8, .5), 'steel', .15, 1)
with At((12.8, 0, 15), RIGHT):
    slab([rounded(22, 24, 1.2, 3)], -.2, .5, 'dark', .25)
    for y in (3, 5, 7, 9):
        slab([rounded(14, .8, .35, 3, (0, y))], .4, 1.0, 'steel', .15)
with At((0, 12.8, 15), BACK):
    slab([rounded(21, 23, 1.2, 3)], -.2, .5, 'dark', .25)
    rivets([(s * 9.4, t * 10.2, .5) for s in (-1, 1) for t in (-1, 0, 1)], (0, 0, 1), .35)
    pipe([(4, -8, .4), (4, -8, 2.0), (4, -13.6, 2.2), (7, -14.4, 2.0)], .7, 'cable', 8, 2, 4)
loft([at(rounded(26.4, 26.0, 1.4, 3), 28.8), at(rounded(27, 26.6, 1.6, 3), 29.6), at(rounded(27, 26.6, 1.6, 3), 31.2), at(rounded(24, 23.6, 1.2, 3), 32.2)], 'shell', True, True, 35)
# the head, cut from its side: keyboard slope, face, roof, back
side = ccw(np.array([(-14.6, 32.0), (-15.0, 34.6), (-14.4, 35.6), (-5.6, 40.4), (-1.2, 58.2), (-.4, 59.2), (.8, 59.6), (9.6, 59.6), (11.2, 58.0), (11.4, 44), (10, 40), (10, 32.0)]))
with At((0, 0, 0), RIGHT):
    slab([side], -13.2, 13.2, 'shell', .55, crease=40)
    for s in (-1, 1):                                                         # cheeks
        rim = inset(side, 1.6)
        slab([rim], 13.0 if s > 0 else -13.7, 13.7 if s > 0 else -13.0, 'dark', .2)
face = np.array([0, 4.4, 17.8]) / math.hypot(4.4, 17.8)
out = np.array([0, -17.8, 4.4]) / math.hypot(4.4, 17.8)
FACE = np.stack([(1., 0, 0), face, out], 1)
with At((0, -3.4, 49.3), FACE):
    slab([rounded(24.4, 16.6, 1.2, 3)], -.3, .45, 'plate', .2)
    for x, w, h, k in ((-8.6, 4.2, 6.2, 1), (0, 8.4, 12.6, 0), (8.6, 4.2, 6.2, 2)):
        y = 3.6 if k else .4
        slab([rounded(w + 1.4, h + 1.4, .8, 3, (x, y)), rounded(w - .2, h - .2, .5, 3, (x, y))], .3, 1.0, 'dark', .2)
        loft([np.c_[rounded(w, h, .6, 3) * f + (x, y), np.full(16, .50 + .25 * (1 - f * f))] for f in (1, .5, .02)], 'glass_a' if not k else 'glass_b', False, True, 60)
        PARTS[-2]['own'] = (PARTS[-2]['v'] - FRAME[-1][0]) @ FRAME[-1][1] - (x, y, 0)
    for x in (-8.6, 8.6):
        with At((x, -4.6, .4)):
            lathe([(1.7, 0), (1.7, .5), (1.4, .7), (1.35, .6), (1.3, 1.3), (1.0, 1.7), (.02, 1.8)], 'red', 20, 40, False, False)
            lathe([(1.35, .5), (1.75, .5), (1.75, .1)], 'steel', 20, 40, False, False)
    for s in (-1, 1):
        for y in (-7.2, 7.2):
            screw((s * 11.2, y, .45), r=.45, high=.3, material='rivet')
key = np.array([0, 8.8, 4.8]) / math.hypot(8.8, 4.8)
KEY = np.stack([(1., 0, 0), key, np.array([0, -4.8, 8.8]) / math.hypot(8.8, 4.8)], 1)
with At((0, -10.0, 38.0), KEY):
    slab([rounded(24, 8.4, .8, 3)], -.3, .4, 'plate', .15)
    for j, y in enumerate((-2.6, -.9, .8, 2.5)):
        for i in range(9 if j else 4):
            x, w = (-9.6 + i * 1.72, .72) if j else ((-9.4, -4.6, 1.2, 4.4)[i], (.9, 3.4, 1.0, 1.0)[i])
            block((x, y, .65), (w, .68, .35), 'key', .06, 0)
    for k in range(3):
        with At((8.8, -2.2 + k * 2.3, .4)):
            lathe([(.95, 0), (.9, .7), (.6, .9), (.02, .95)], 'steel' if k else 'red', 14, 40, False, False)
with At((0, 11.3, 50), BACK):
    for y in (-3, -1, 1, 3, 5):
        slab([rounded(16, .9, .4, 3, (0, y))], -.2, .6, 'steel', .15)
CLEAR['dummy'] = ((0, 0, 0), 1, .5, 0, 0)
g = rgb('26c830')
if LOOK == 'grey':
    shell, plate, dark = rusted(rgb('77828f'), .08, 1, .7, .42, big=8.), rusted(rgb('8d8f92'), .06, 3, .7, .45, big=7.), rusted(rgb('3f4042'), .16, 5, .8, .5, big=7.)
elif LOOK == 'black':
    shell, plate, dark = rusted(rgb('34312e'), .26, 1, 1., .8, big=6.), rusted(rgb('3b3733'), .24, 3, 1., .8, big=6.), rusted(rgb('1f1d1b'), .24, 5, 1., .85, big=6.)
else:
    shell, plate, dark = rusted(rgb('7b6a52'), .66, 1, .8, .6, big=7.), rusted(rgb('867a66'), .56, 3, .8, .6, big=6.), rusted(rgb('544436'), .62, 5, .9, .6, big=7.)


def ash(paint):
    """Fire went over it: soot from below, bare burnt metal at the edges."""
    def go(d):
        paint(d)
        d.lay(rgb('120f0d'), ramp(d.fuzz(6., 91, 5) + (30 - d.p[:, 2]) * .012, -.1, .7) * .75, .95, 0)
        d.lay(rgb('7a756c'), ramp(d.fuzz(1.4, 93, 4) + d.edge * .4, .62, .9) * .45, .9, 0)
    return go


def dead(k):
    """Glass gone dark, cracked."""
    def go(d):
        d.c[:], d.r[:] = rgb('16271a'), .16
        crack = ramp(np.abs(d.fuzz(2.4, k, 3)), .035, .01)
        d.lay(rgb('a9c0ae'), crack * .8, .5)
        d.h -= crack * .04
        d.lay(rgb('0b0d0a'), ramp(d.fuzz(2., k + 2, 4), 0, .6) * .8, .7)
        d.shine(rgb('0c3a12'), .4)
    return go


if LOOK == 'black':
    shell, plate, dark = ash(shell), ash(plate), ash(dark)
STUFF = dict(shell=shell, plate=plate, dark=dark, steel=steel_of(rgb('85888a' if LOOK != 'rusty' else '7d6a55'), 7, .42, .8, share=.05 if lit else .35), rivet=metal(rgb('9a958c'), .4, .7, 9), cable=rubber(seed=11), key=plastic(rgb('b3aa94' if lit else '4a4238'), .5, 13, .8),
             red=glows(rgb('f0201a'), 15, 0, .5) if lit else plastic(rgb('6a1d16'), .5, 15, .9), glass_a=glows(g, 21, 1.05, .8) if LOOK != 'black' else dead(21), glass_b=glows(g, 23, .7, .7) if LOOK != 'black' else dead(25))
finish(NAME, STUFF, 2048, sight=(5., .9, .4), centre=False)
V = SIZE
photograph(NAME, {'a': ((-70, -110, 86), (0, 0, 29), 32, V), 'b': ((80, 90, 70), (0, 0, 29), 34, V), 'n': ((-16, -44, 60), (0, -4, 46), 44, V)})
