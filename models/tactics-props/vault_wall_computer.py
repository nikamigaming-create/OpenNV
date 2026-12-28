"""A vault's computer for a wall: a heavy cream hood round a leaning blue screen, three conduits to the floor and a bar of red figures across them."""
from prop_kit import *
UNIT[0] = 2.5                                                                 # 1.25 x 2.5 x .5 m is 50 x 100 x 20
side = np.array([(9.0, 58), (9.0, 97), (6.0, 99.6), (-3.0, 99.6), (-5.0, 98.0), (-9.6, 62.5), (-8.4, 59), (-5.2, 58)])   # y (back is +), z
lean = math.degrees(math.atan2(4.6, 35.5))
with At((0, 0, 0), RIGHT):
    slab([side], -24.8, 24.8, 'shell', 1.3, crease=40)
    for s in (-1, 1):
        slab([inset(ccw(side), 3.0)], 24.2 if s > 0 else -25.3, 25.3 if s > 0 else -24.2, 'shell', .35)
        for k in range(5):
            slab([rounded(8.4, 1.3, .55, 3, (2.4, 70 + k * 2.6))], 24.9 if s > 0 else -25.7, 25.7 if s > 0 else -24.9, 'grey', .2)
with At((0, -7.35, 80.0), FRONT @ turned(x=-lean)):
    slab([rounded(46.6, 34.4, 2.4, 4), rounded(40.8, 28.6, 2.0, 4)], -.6, 1.7, 'grey', .7)
    slab([rounded(41.2, 29.0, 2.0, 4), rounded(38.4, 26.2, 1.6, 4)], -.6, .9, 'black', .4)
    loft([np.c_[rounded(38.6, 26.4, 1.8, 4) * f, np.full(20, .15 + .75 * (1 - f * f))] for f in (1, .8, .55, .3, .02)], 'screen', False, True, 60)
    PARTS[-2]['own'] = (PARTS[-2]['v'] - FRAME[-1][0]) @ FRAME[-1][1]
    for s in (-1, 1):
        for t in (-1, 1):
            screw((s * 21.9, t * 15.8, 1.7), r=.55, high=.35, material='rivet')
    for i in range(4):
        with At((13 + i * 2.6, -15.6, 1.6)):
            lathe([(.8, 0), (.8, .5), (.5, .7), (.02, .75)], 'red' if i == 3 else 'grey', 12, 40, False, False)
with At((0, 1.6, 99.4)):                                                      # vents on top
    for i in range(4):
        x = -15 + i * 10
        slab([rounded(7.4, 8.6, 1.0, 3, (x, 0)), rounded(5.6, 6.8, .7, 3, (x, 0))], -.2, .8, 'shell', .25)
        for k in range(5):
            with At((x, -2.6 + k * 1.3, .3), turned(x=35)):
                block((0, 0, 0), (2.8, .5, .1), 'grey', .04, 0)
for x in (-9, 0, 9):                                                          # conduits
    tube([(x, 5.2, 0), (x, 5.2, 59)], 1.7, 'pipe', 16, start=False, end=False)
    with At((x, 5.2, 0)):
        lathe([(3.2, 0), (3.2, .7), (2.4, 1.2), (2.2, 2.6), (1.7, 2.9)], 'pipe', 18, 35, False, False)
    for z in (55.4, 45.6, 25.4):
        with At((x, 5.2, z)):
            lathe([(1.7, -1.3), (2.3, -1.1), (2.3, 1.1), (1.7, 1.3)], 'pipe', 18, 35, False, False)
            for a in (-1, 1):
                screw((a * .9, -2.2, 0), (0, -1, 0), r=.32, high=.2, material='rivet')
for z in (12, 50.5):
    block((0, 7.4, z), (13, .5, 1.3), 'grey', .2, 1)
    for x in (-4.5, 4.5, -12, 12):
        screw((x, 6.9, z), (0, -1, 0), r=.45, high=.3, material='rivet')
with At((0, 0, 35.5), RIGHT):                                                 # the bar of figures
    bar = np.array([(5.0, -6.4), (5.0, 6.4), (2.6, 8.2), (-3.2, 8.2), (-6.6, 6.2), (-7.4, 3.0), (-7.4, -5.0), (-5.8, -7.4), (2.6, -7.4)])
    slab([bar], -21.2, 21.2, 'shell', 1.2, crease=40)
with At((0, -7.35, 35.0), FRONT):
    slab([rounded(37.6, 9.8, 1.6, 4), rounded(34.6, 6.8, 1.0, 4)], -.5, .9, 'grey', .35)
    slab([rounded(35, 7.2, 1.0, 4)], -.5, .12, 'red_bar', .05)
    PARTS[-1]['own'] = None
    for s in (-1, 1):
        screw((s * 18.0, 0, .9), r=.5, high=.3, material='rivet')
SEG = dict(zip('0123456789-', ('abcdef', 'bc', 'abged', 'abgcd', 'fgbc', 'afgcd', 'afgedc', 'abc', 'abcdefg', 'abcdfg', 'g')))
BAR = {'a': (0, 1, 1), 'b': (.5, .5, 0), 'c': (.5, -.5, 0), 'd': (0, -1, 1), 'e': (-.5, -.5, 0), 'f': (-.5, .5, 0), 'g': (0, 0, 1)}
with At((0, -7.23, 35.0), FRONT):
    for i, ch in enumerate('7-0417 23 6'):
        if ch == ' ':
            continue
        x = -14.4 + i * 2.88
        for c in SEG[ch]:
            u, v, flat = BAR[c]
            block((x + u * 1.7 + v * .18, v * 1.95, .1), (.72, .19, .06) if flat else (.19, .82, .06), 'figure', .03, 0)
with At((0, 9.0, 78), BACK):
    slab([rounded(42, 34, 1.5, 3)], -.3, .7, 'grey', .3)
    rivets([(s * 19, t * 15, .7) for s in (-1, 0, 1) for t in (-1, 1)], (0, 0, 1), .5)


def screen(d):
    x, y = d.q[:, 0], d.q[:, 1]
    glow = np.zeros(len(x))
    n = np.random.default_rng(5)
    for f, a, h, off in ((.42, 3.4, .5, 1.5), (.83, 2.0, .35, 1.2), (1.9, 1.2, .3, .6)):   # traces over a grid
        w = off + a * np.sin(x * f + 3 * f) * np.exp(-((x * .06) % 1)) + .8 * np.sin(x * 2.7 * f)
        glow += ramp(np.abs(y - w), h, h * .2)
    dots = (np.sin(x * 3.1) * np.sin(x * 1.17 + 2) > .1) & (np.abs(y + 8.2) < 1.6) & (np.abs((y + 8.2) % 1.1 - .55) < .3)
    grid = ramp(np.minimum(np.abs((x / 3.2) % 1 - .5) * 3.2, np.abs((y / 3.2) % 1 - .5) * 3.2), .09, .03)
    lines = .5 + .5 * np.sin(y * 14)
    base = rgb('0d3f63') * (.75 + .25 * ramp(y, -13, 13))[:, None]
    c = base + rgb('1f7fa8') * grid[:, None] * .5 + rgb('66f0e8') * np.clip(glow + dots, 0, 1)[:, None]
    c = c * (.86 + .14 * lines)[:, None]
    d.c[:], d.r[:] = c * .25, .12
    d.shine(np.clip(c, 0, 1), 1.)
    dust(d, .15)


def red_bar(d):
    d.c[:], d.r[:] = rgb('0a0303'), .18
    d.shine(rgb('2a0402'), .6)


cream = painted(rgb('b7b2a0'), seed=1, gloss=.5)


def shell(d):
    cream(d)
    d.lay(rgb('8e866f'), ramp(d.fuzz(7., 31, 5) + .5 * d.deep, .1, .9) * .5, .7)
    e = ramp(d.edge + .4 * d.fuzz(1.2, 33, 4), .62, .82)
    d.lay(rgb('6d6a62'), e * .9, .5, .5)
    d.h -= e * .02
    s = ramp(d.fuzz(2.4, 35, 4, (1, 1, 8)), .35, .9) * ramp(1 - np.abs(d.n[:, 2]), .2, .7)
    d.lay(rgb('6b5238'), s * .4, .8)
    dirt(d, .8, seed=37)


STUFF = dict(shell=shell, grey=steel_of(rgb('6f7a78'), 3, .45, .8), black=plastic(rgb('111314'), .5, 5), pipe=steel_of(rgb('5b6468'), 7, .4, .85, rgb('5a3a26'), .1), rivet=metal(rgb('a19c90'), .4, .7, 9), red=glows(rgb('f02418'), 11, 0, .5), screen=screen, red_bar=red_bar, figure=glows(rgb('ff2014'), 13, 0, 1.4))
finish('vault_wall_computer', STUFF, 2048, sight=(6., .9, .4), centre=False)
V = SIZE
photograph('vault_wall_computer', {'a': ((-110, -190, 100), (0, 0, 50), 32, V), 'n': ((-26, -74, 70), (0, 0, 66), 44, V), 'b': ((90, 150, 110), (0, 0, 50), 32, V)})
