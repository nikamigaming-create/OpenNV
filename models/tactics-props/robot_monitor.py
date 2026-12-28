"""The robots' monitor: a leaning steel frame of bent pipe with an eight-sided screen and a lamp, on a post; as an alarm its screen is red."""
from prop_kit import *
ALARM = globals().get('ALARM', False)
NAME = 'robot_alarm' if ALARM else 'robot_monitor'
UNIT[0] = 5.                                                                  # .8 x 2.25 x .8 m is 16 x 45 x 16
# the post: a foot plate, a box in two steps, wedges at its sides
slab([rounded(13, 12.5, 1.2, 3)], 0, 1.0, 'dark', .25)
slab([rounded(11.4, 10.8, 1.0, 3)], 1.0, 1.7, 'frame', .2)
for x in (-5.4, 5.4):
    for y in (-5.1, 5.1):
        nut((x, y, 1.0), r=.55, high=.5, material='rivet')
q = lambda w, d, y, z: np.c_[rounded(w, d, .8, 3) + (0, y), np.full(16, z)]
loft([q(7.6, 7.2, 1.0, 1.7), q(7.2, 6.8, 1.0, 9.0)], 'dark', False, True)
loft([q(8.4, 8.0, 1.0, 9.0), q(8.4, 8.0, 1.0, 10.2), q(7.0, 6.4, 1.2, 10.8), q(6.8, 6.4, 1.8, 19.4), q(6.4, 6.0, 1.6, 25.6)], 'frame', True, True)
for s in (-1, 1):                                                             # a yoke of two cheeks carries the head
    with At((s * 3.7, 0, 0), RIGHT):
        slab([np.array([(-2.4, 16.6), (4.6, 16.6), (6.4, 22.4), (6.6, 27.6), (1.0, 28.6), (-2.2, 23.0)])], -.45, .45, 'dark', .15)
    with At((s * 4.2, 3.0, 24.6), upon((s, 0, 0))):
        lathe([(1.5, -.2), (1.5, .5), (1.1, .8), (.8, .8), (.7, 1.2), (.02, 1.3)], 'copper', 16, 35, False, False)
    rivets([(s * 4.15, y, z) for y, z in ((-1.2, 17.8), (3.6, 17.8))], (s, 0, 0), .35)
for s in (-1, 1):                                                             # fins of cast iron
    with At((s * 4.0, 1.0, 0), RIGHT):
        slab([np.array([(-4.6, 1.7), (4.6, 1.7), (3.0, 4.0), (2.4, 8.4), (-2.4, 8.4), (-3.0, 4.0)])], -.5, .5, 'dark', .15)
for z in (3.4, 4.8, 6.2):
    with At((0, -2.6, z), FRONT):
        slab([rounded(4.6, .8, .35, 3)], -.1, .30, 'frame', .1)
for x in (-2.0, 0, 2.0):                                                      # pressed ribs up the front of the post
    with At((x, -1.55, 15.6), FRONT @ turned(x=3)):
        slab([rounded(1.0, 8.4, .48, 4)], -.3, .36, 'dark', .2)
pipe([(-2.6, 4.9, 3), (-2.6, 5.6, 6), (-2.6, 5.5, 18), (-2.4, 5.6, 23.4), (-2.2, 3.4, 27.0)], .55, 'cable', 8)
pipe([(-1.0, 4.9, 2.4), (-1.0, 5.8, 6), (-1.0, 5.5, 17), (-1.0, 5.7, 22.6), (-.8, 3.4, 26.4)], .40, 'cable', 8)
for z in (8, 14.5):
    with At((-1.8, 5.2, z)):
        block((0, .3, 0), (1.9, .7, .4), 'rivet', .15, 1)
# the head leans back: x across, y up along it, z out of the screen
HEAD = FRONT @ turned(x=-24)
with At((0, .4, 31.6), HEAD):
    slab([rounded(13.4, 21, 1.6, 4)], -2.6, -1.0, 'dark', .3)                 # the back plate and what hangs on it
    slab([rounded(9.6, 14, 1.2, 4, (0, -1))], -5.2, -2.6, 'frame', .4)
    for y in (-5.6, -3.4, -1.2, 1.0, 3.2):
        slab([rounded(7.4, .9, .4, 3, (0, y))], -5.7, -5.1, 'dark', .15)
    for x, y in ((-7.6, 5.2), (7.6, 5.2), (-7.6, -4.6), (7.6, -4.6)):         # clamps at the corners
        block((x, y, -1.4), (1.1, 1.8, 1.6), 'dark', .35, 2)
        rivets([(x, y - .8, .2), (x, y + .8, .2)], (0, 0, 1), .38)
    # the bent pipe that carries it: over the top and round the desk below
    loop = [(-7.2, -8.8, 1.5), (-7.4, -4, -.2), (-7.2, 8.4, .2), (-5.0, 11.2, 1.4), (5.0, 11.2, 1.4), (7.2, 8.4, .2), (7.4, -4, -.2), (7.2, -8.8, 1.5)]
    pipe(loop, .95, 'frame', 12, 2.6, 5)
    pipe([(-7.6, -7.0, 2.4), (-7.8, -9.8, 6.4), (7.8, -9.8, 6.4), (7.6, -7.0, 2.4)], 1.05, 'frame', 12, 2.2, 5)
    for x, y in ((-7.35, 1.4), (7.35, 1.4), (-7.4, -3.2), (7.4, -3.2)):
        with At((x, y, -.05), upon((0, 1, .02))):
            lathe([(1.0, -.8), (1.35, -.6), (1.35, .6), (1.0, .8)], 'copper', 16, 35, False, False)
    # hood under the top pipe
    loft([[(x, 9.6, 2.6), (x, 10.4, .6), (x, 9.0, -1.0), (x, 6.6, -1.0), (x, 7.2, .4), (x, 8.7, 2.3)] for x in (-6.0, 6.0)], 'dark', True, True, 30)
    pipe([(-5.4, 7.5, .5), (5.4, 7.5, .5)], .5, 'copper', 10)
    # the picture tube: a pale plate with an eight-sided window
    out = rounded(11.4, 11.6, .9, 3, (0, 1.2))
    a = np.radians(np.arange(8) * 45 + 22.5)
    hole = np.c_[np.cos(a) * 4.7, np.sin(a) * 4.9 + 1.4]
    slab([out, hole], -1.0, .5, 'plate', .22)
    loft([np.c_[(hole - (0, 1.4)) * f + (0, 1.4), np.full(8, z)] for f, z in ((1.09, .45), (1.07, 1.0), (.97, 1.0), (.90, .1), (.89, -.4))], 'frame', False, False, 20)
    n = 24
    t = np.arange(n) * 2 * np.pi / n
    edge = 1 / np.cos((t - np.pi / 8 + np.pi / 8) % (np.pi / 4) - np.pi / 8)
    base = np.c_[np.cos(t) * 4.35 * np.cos(np.pi / 8) * edge, np.sin(t) * 4.5 * np.cos(np.pi / 8) * edge]
    loft([np.c_[base * f + (0, 1.4), np.full(n, -.45 + .75 * (1 - f * f))] for f in (1, .75, .5, .25, .02)], 'screen', False, True, 60)
    PARTS[-2]['own'] = (PARTS[-2]['v'] - FRAME[-1][0]) @ FRAME[-1][1] - (0, 1.4, 0)
    rivets([(s * 5.0, y, .5) for s in (-1, 1) for y in (-4.0, -1.6, 1.2, 4.0, 6.3)], (0, 0, 1), .26)
    # the desk: it comes forward below the screen, with rows of keys
    side = [(-4.6, .4), (-8.8, 5.6), (-9.6, 5.2), (-9.4, -1.0), (-4.6, -1.0)]
    loft([[(x, y, z) for y, z in side] for x in (-6.6, 6.6)], 'dark', True, True, 25)
DESK = HEAD @ np.stack([(1., 0, 0), np.array([0, 4.2, -5.2]) / 6.684, np.array([0, 5.2, 4.2]) / 6.684], 1)
with At(np.array([0, .4, 31.6]) + HEAD @ (0, -6.7, 3.0), DESK):
    slab([rounded(11.6, 5.4, .5, 3)], -.2, .35, 'plate', .15)
    for j, y in enumerate((-1.75, -.6, .55, 1.7)):
        for i in range(8 if j else 5):
            x, w = (i - 3.5) * 1.32, .5
            if not j:
                x, w = (-4.6, -3.3, 0, 3.3, 4.6)[i], (.5, .5, 2.2, .5, .5)[i]
            red = j == 3 and i in (0, 7)
            block((x, y, .55), (w, .42, .30), 'red' if red else 'key', .14, 1)
with At((0, .4, 31.6), HEAD):                                                 # a lamp on the corner, and a dial low on the frame
    with At((5.6, 7.6, .8)):
        lathe([(1.9, -1.2), (1.9, .5), (1.55, .9), (1.45, .7)], 'copper', 20, 35, False, False)
        lathe([(1.40, .6), (1.36, 1.2), (1.05, 1.85), (.6, 2.2), (.02, 2.3)], 'lamp', 20, 60, False, False)
        for k in range(3):
            c, s_ = math.cos(k * 2.09 + .5), math.sin(k * 2.09 + .5)
            pipe([(1.62 * c, 1.62 * s_, .7), (1.55 * c, 1.55 * s_, 1.7), (.7 * c, .7 * s_, 2.55), (0, 0, 2.6)], .13, 'frame', 6)
    pipe([(5.9, 6.4, -.2), (6.3, 3.6, .6), (6.3, -1.0, .6), (6.0, -3.6, .4)], .38, 'plate', 8)
    pipe([(-6.3, 5.4, .2), (-6.3, 2, .6), (-6.3, -2.4, .6), (-6.0, -4.4, .3)], .32, 'copper', 8)
    for y in (4.0, .2):
        for s in (-1, 1):
            block((s * 6.25, y, .5), (.6, .5, .55), 'rivet', .12, 1)
CLEAR['dummy'] = ((0, 0, 0), 1, .5, 0, 0)
green, red = rgb('2ce03c'), rgb('ff2a1c')
STUFF = dict(dark=steel_of(rgb('3b3531'), 1, .48, .85, share=.14, worn=2.0), frame=steel_of(rgb('77716c'), 3, .36, .75, share=.10), plate=steel_of(rgb('a59f9a'), 5, .38, .7, share=.06, worn=1.25),
             copper=steel_of(rgb('8a6350'), 7, .36, .7), rivet=metal(rgb('8d857a'), .4, .7, 9), cable=rubber(seed=11), key=plastic(rgb('6d6962'), .5, 13, .7), red=plastic(rgb('8e2318'), .4, 15, .6),
             screen=glows(red * .85, 17, 0, .9) if ALARM else glows(green, 17, .82, .85), lamp=glows(rgb('ff3a20') if ALARM else rgb('a8ff38'), 19))
finish(NAME, STUFF, 2048, sight=(6., .9, .4))
V = SIZE
photograph(NAME, {'a': ((-46, -92, 58), (0, 0, 22), 32, V), 'b': ((60, 70, 50), (0, 0, 22), 34, V), 'c': ((90, -50, 36), (0, 0, 22), 32, V), 'n': ((-10, -30, 48), (0, -3, 32), 42, V)})
