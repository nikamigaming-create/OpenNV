"""The controls of the brain extractor: a tall leaning panel in a frame of cast corners; screens, a drum of dials, rods, valves and bent pipes, a ribbed foot."""
from prop_kit import *
UNIT[0] = 5.                                                                  # 1.75 x 2.75 x 1 m is 35 x 55 x 20
at = lambda q, z: np.c_[q, np.full(len(q), z)]
loft([at(rounded(34, 19, 1.4, 3), 0), at(rounded(34, 19, 1.4, 3), 2.6), at(rounded(31.6, 16.6, 1.2, 3), 4.0)], 'cast', True, True, 30)
for k in range(15):                                                           # a ribbed step in front
    slab([rounded(1.1, 5.4, .4, 2, (-9.0 + k * 1.75, -8.4))], 2.3, 3.3, 'pale', .25)
prof = np.array([(8.4, 3.6), (8.4, 50), (5.6, 53.4), (-1.6, 53.4), (-3.6, 51.4), (-3.2, 34), (-6.0, 22), (-6.0, 3.6)])   # y, z from the right
with At((0, 0, 0), RIGHT):
    slab([prof], -14.2, 14.2, 'dark', .5, crease=30)
    for s in (-1, 1):                                                         # side walls that stand forward like cheeks
        a, b = (13.0, 15.2) if s > 0 else (-15.2, -13.0)
        slab([np.array([(8.8, 3.4), (8.8, 50.6), (5.8, 54), (-2.6, 54), (-5.4, 51), (-4.6, 34), (-7.6, 22), (-7.6, 3.4)])], a, b, 'brown', .4, crease=30)
for s in (-1, 1):
    for z, h, y in ((5.0, 3.8, -4.6), (50.2, 3.6, -2.0)):                       # cast corners with pins
        block((s * 14.9, y, z), (2.4, 4.0, h), 'cast', .8, 2)
        block((s * 14.9, 6.4, z), (2.4, 3.0, h), 'cast', .8, 2)
        with At((s * 17.1, y, z), upon((s, 0, 0))):
            lathe([(1.7, -.3), (1.7, .6), (1.2, .9), (1.0, .6), (.02, .6)], 'pale', 18, 35, False, False)
        for t in (-1, 1):
            pipe([(s * 12.6 + t * 1.1, y - 4.1, z + 2), (s * 12.6 + t * 1.1, y - 5.0, z + 1.2), (s * 12.6 + t * 1.1, y - 5.0, z - 2.6)], .55, 'bright', 8, .8, 3)
    with At((s * 15.2, 0, 0), RIGHT if s > 0 else LEFT):                        # outside: louvres, a lever, braces
        k = 1 if s > 0 else -1
        slab([rounded(8.6, 13.6, .7, 3, (k * 2.4, 39)), rounded(7.2, 12.2, .5, 3, (k * 2.4, 39))], -.4, .8, 'cast', .2)
        for j in range(9):
            slab([rounded(7.0, .8, .3, 2, (k * 2.4, 33.8 + j * 1.3))], -.4, .5, 'pale', .15)
        pipe([(k * 5.6, 29, .4), (k * 5.6, 29, 1.6), (k * -1.0, 15.0, 1.8), (k * -1.0, 13.6, .4)], .75, 'pale', 9, 1.2, 4)
        pipe([(k * 1.6, 29, .4), (k * 1.6, 29, 1.4), (k * -4.0, 17, 1.6), (k * -4.0, 16, .4)], .55, 'copper', 9, 1.2, 4)
        slab([rounded(11, 6.0, .8, 3, (0, 12.0))], -.3, .9, 'cast', .3)
        rivets([(a * 4.4, 12 + b * 2.0, .9) for a in (-1, 1) for b in (-1, 1)], (0, 0, 1), .4)
tube([(-13, -3.6, 52.0), (13, -3.6, 52.0)], 1.0, 'cast', 12)
tube([(-13, 1.6, 53.6), (13, 1.6, 53.6)], 1.2, 'pale', 12)
for x in (-8, 0, 8):
    with At((x, -3.6, 52), upon((1, 0, 0))):
        lathe([(1.0, -.9), (1.5, -.7), (1.5, .7), (1.0, .9)], 'pale', 14, 35, False, False)
# rods down the left of the panel
for k in range(4):
    x = -11.4 + k * 1.45
    tube([(x, -4.6 - .2 * (k % 2), 47.6), (x, -5.0, 34.6), (x, -7.0, 21.6), (x, -7.0, 8.6)], .55, 'bright' if k % 2 else 'pale', 9)
for z, y in ((46.6, -4.6), (34.4, -5.0), (21.6, -7.0), (9.6, -7.0)):
    block((-9.2, y + .4, z), (3.0, .9, .8), 'cast', .2, 1)
for z in (5.0, 6.4, 7.8):                                                     # rings at their foot
    slab([rounded(9.0, 6.0, 2.4, 5, (-9.4, -7.4))], z - .5, z + .5, 'pale', .25)
PANEL = FRONT @ turned(x=.7)
with At((0, -3.3, 43.6), PANEL):                                              # upper part: screens
    slab([rounded(18, 13.6, .8, 3, (2.8, 0))], -.6, .4, 'cast', .2)
    for x, y, w, h, m in ((-1.6, 2.2, 6.6, 5.0, 'blue'), (6.4, 2.8, 6.0, 3.6, 'teal')):
        slab([rounded(w + 1.4, h + 1.4, .7, 3, (x, y)), rounded(w, h, .5, 3, (x, y))], .1, 1.5, 'pale', .25)
        loft([np.c_[rounded(w + .1, h + .1, .5, 3) * f + (x, y), np.full(16, .55 + .25 * (1 - f * f))] for f in (1, .5, .02)], m, False, True, 60)
        PARTS[-2]['own'] = (PARTS[-2]['v'] - FRAME[-1][0]) @ FRAME[-1][1] - (x, y, 0)
    for j in range(2):
        for i in range(5):
            m = ('red', 'pale', 'pale', 'teal', 'pale')[(i * 2 + j) % 5]
            block((-4.4 + i * 1.5, -3.4 - j * 1.6, .6), (.5, .5, .35), m, .1, 0)
    for i in range(3):
        with At((5.0 + i * 2.7, -3.8, .3)):
            lathe([(1.15, 0), (1.15, .6), (.9, .8), (.85, .5), (.02, .55)], 'pale', 18, 35, False, False)
            block((0, .3, .7), (.08, .5, .05), 'red', .02, 0, turned(z=30 - 40 * i))
    rivets([(2.8 + s * 8.3, t * 6.1, .4) for s in (-1, 1) for t in (-1, 0, 1)], (0, 0, 1), .35)
pipe([(12.2, -5.4, 47.4), (12.6, -7.0, 47.0), (12.4, -7.6, 36), (9.6, -7.4, 33.6), (-3, -7.0, 33.6), (-3.4, -4, 33.4)], .8, 'copper', 10, 2.2, 5)
with At((3.6, -4.8, 31.4), PANEL):                                            # middle: a drum of dials between brackets
    with At((0, -.6, .6), np.stack([(0, 0, -1.), (0, 1., 0), (1., 0, 0)], 1)):
        lathe([(.02, -7.6), (2.2, -7.6), (2.6, -7.0), (2.6, 7.0), (2.2, 7.6), (.02, 7.6)], 'pale', 24, 30, False, False)
        for z in (-4.6, -1.6, 1.6, 4.6):
            lathe([(2.6, z - .5), (2.95, z - .3), (2.95, z + .3), (2.6, z + .5)], 'cast', 24, 35, False, False)
    for x in (-8.2, 8.2):
        block((x, -.4, .6), (.7, 3.2, 2.4), 'cast', .3, 1)
    for i in range(3):
        slab([rounded(1.9, 1.5, .3, 2, (-3.1 + i * 3.1, -.4))], 2.6, 3.5, 'white_' if False else 'blue_', .1)
with At((-9.0, -7.6, 28.0), FRONT):                                           # a small lit plate on the rods
    slab([rounded(6.0, 4.0, .6, 3), rounded(4.4, 2.4, .4, 3)], -.8, .9, 'pale', .25)
    slab([rounded(4.6, 2.6, .4, 3)], -.8, .35, 'blue_', .05)
for i in range(4):                                                            # valves on stalks and a nest of pipes below
    x = -2.6 + i * 3.7
    with At((x, -6.0, 23.6), upon((0, -1, .35))):
        lathe([(1.1, -.8), (1.1, .8), (.6, 1.1), (.6, 2.4), (1.35, 2.6), (1.35, 3.2), (.02, 3.4)], 'bright' if i % 2 else 'copper', 14, 35, False, False)
    pipe([(x, -6.4, 22.4), (x, -8.2, 21.4), (x + (.8 if i % 2 else -.8), -8.2, 14 - i), (x + (2 if i < 2 else -1.6), -7.0, 9.4), (x + (2 if i < 2 else -1.6), -7.0, 4)], .62, 'pale' if i % 2 else 'dark_pipe', 9, 1.6, 4)
block((3.0, -7.2, 13.4), (4.4, 1.7, 3.6), 'brown', .4, 2)
with At((3.0, -8.9, 13.4), FRONT):
    slab([rounded(7.4, 5.6, .6, 3)], -.2, .4, 'cast', .2)
    for y in (-1.6, 0, 1.6):
        slab([rounded(5.6, .8, .3, 2, (0, y))], .3, .8, 'dark', .15)
    rivets([(s * 3.2, t * 2.3, .4) for s in (-1, 1) for t in (-1, 1)], (0, 0, 1), .3)
with At((11.0, -6.0, 13), FRONT):
    lathe([(2.2, -.4), (2.2, .8), (1.8, 1.1), (1.6, .8), (.02, .8)], 'cast', 20, 35, False, False)
    for a in range(5):
        t = a * 1.2566
        tube([(0, 0, 2.2), (math.cos(t) * 2.4, math.sin(t) * 2.4, 2.2)], .26, 'red', 6)
    tube([(math.cos(t) * 2.4, math.sin(t) * 2.4, 2.2) for t in np.linspace(0, 6.283, 25)[:-1]], .36, 'red', 7, closed=True)
    lathe([(.5, .8), (.5, 2.6), (.02, 2.7)], 'pale', 12, 35, False, False)
pipe([(12, -6, 26), (13.0, -8.2, 26), (12.6, -8.6, 18.4), (9.4, -8.2, 17.6)], .9, 'bright', 10, 2, 5)
with At((0, 8.5, 28), BACK):                                                  # the back
    for y in (-14, 0, 14):
        slab([rounded(24, 12, 1, 3, (0, y))], -.3, .7, 'brown', .3)
        for x in (-8, -4, 0, 4, 8):
            slab([rounded(1.4, 9, .6, 3, (x, y))], .5, 1.2, 'cast', .25)
        rivets([(s * 11, y + t * 5, .7) for s in (-1, 1) for t in (-1, 1)], (0, 0, 1), .4)
rust = rgb('5c3525')
STUFF = dict(cast=steel_of(rgb('82827a'), 1, .40, .85, rust, .06, 8), brown=steel_of(rgb('4a352e'), 3, .46, .9, rust, .12, 8), dark=steel_of(rgb('2d2a29'), 5, .5, .9), pale=steel_of(rgb('98968c'), 7, .32, .75), bright=steel_of(rgb('bab6ab'), 9, .22, .6), copper=steel_of(rgb('8f5a42'), 11, .34, .8), dark_pipe=steel_of(rgb('4a4744'), 13, .4, .9),
             blue=glows(rgb('2f86ff'), 15, .8, .9), teal=glows(rgb('22d6c0'), 17, .8, .9), blue_=glows(rgb('36a4ff'), 19, 0, .8), red=painted(rgb('98261a'), seed=21, gloss=.35), rivet=metal(rgb('a39c90'), .4, .7, 23))
finish('extractor_controls', STUFF, 2048, sight=(6., .9, .4), centre=False)
V = SIZE
photograph('extractor_controls', {'a': ((-76, -140, 74), (0, 0, 26), 32, V), 'b': ((90, 110, 74), (0, 0, 26), 34, V), 'n': ((-14, -50, 40), (0, 0, 32), 42, V)})
