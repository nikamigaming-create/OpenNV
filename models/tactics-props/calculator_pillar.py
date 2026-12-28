"""One of the Calculator's pillars: black, rows of red lamps down each side, a red lamp on top; it sinks into the floor."""
from prop_kit import *
UNIT[0] = 5.                                                                  # .5 x 3 x .5 m is 10 x 60 x 10
with Node('pillar'):
    slab([rounded(10, 10, .9, 3)], 0, 1.6, 'dark', .3)
    slab([rounded(9.4, 9.4, .8, 3)], 1.5, 2.3, 'edge', .2)
    block((0, 0, 28), (3.4, 3.4, 27.5), 'dark', .2, 1)
    for sx in (-1, 1):
        for sy in (-1, 1):                                                    # corner posts
            block((sx * 3.75, sy * 3.75, 28.2), (1.0, 1.0, 26.2), 'body', .35, 2)
            for z in (3.4, 15, 27, 39, 51.6):
                for w in ((0, sy, 0), (sx, 0, 0)):
                    rivets([(sx * 3.75 + w[0] * 1.0, sy * 3.75 + w[1] * 1.0, z)], w, .26)
    for f in (FRONT, BACK, LEFT, RIGHT):
        with At((0, 0, 0), f):
            for x in (-2.55, 2.55):
                block((x, 28.2, 4.0), (.22, 25.4, .45), 'edge', .1, 1)
            for k in range(36):                                               # a lamp bar in every slot
                y = 3.6 + k * 1.405
                block((0, y, 3.75), (2.1, .40, .42), 'red', .05, 0)
                PARTS[-1]['seed'] = (k * 137 % 101) / 101
                block((0, y + .70, 3.80), (2.35, .20, .62), 'body', .03, 0)
            for y in (27.6,):
                block((0, y + 1.0, 4.45), (4.6, .55, .35), 'edge', .12, 1)
            block((0, 54.0, 4.2), (3.6, .8, .5), 'edge', .2, 1)
    slab([rounded(9.8, 9.8, .9, 3)], 54.4, 55.6, 'edge', .3)
    slab([rounded(7.6, 7.6, .9, 3)], 55.5, 56.4, 'dark', .3)
    lathe([(2.6, 56.3), (2.6, 57.0), (2.2, 57.3), (1.9, 57.0)], 'edge', 24, 35, False, False)
    lathe([(1.95, 56.8), (1.95, 58.0), (1.65, 59.1), (1.0, 59.8), (.02, 60.0)], 'lamp', 24, 60, False, False)
CLIPS['open'] = {'pillar': [(0, (0, 0, 0), (0, 0, 0), 1), (1.6, (0, 0, -60.2), (0, 0, 0), 1)]}


def red(d):
    d.c[:] = rgb('3a0806')
    d.r[:] = .2
    f = np.abs(d.q)
    across = np.maximum(f[:, 0], 0)                                           # each bar is brightest where its two bulbs sit
    glow = .42 + .58 * np.maximum(np.exp(-((across - 1.05) / .55) ** 2), 0)
    d.shine(rgb('ff141c'), (.40 + .60 * d.seed) * glow)
    d.g += (glow > .9)[:, None] * rgb('401810') * d.seed[:, None]
    d.lay(rgb('1a0403'), ramp(d.open, .5, .1))


STUFF = dict(dark=steel_of(rgb('1d1b1a'), 1, .5, .7, worn=2.4), body=steel_of(rgb('453e38'), 3, .44, .8, worn=2.), edge=steel_of(rgb('57504a'), 5, .38, .8), rivet=metal(rgb('8d857a'), .4, .7, 7), red=red, lamp=glows(rgb('ff0a12'), 9, 0, .85))
finish('calculator_pillar', STUFF, 1024, sight=(4., .9, .4), centre=False)
V = SIZE
photograph('calculator_pillar', {'a': ((-60, -110, 70), (0, 0, 29), 34, V), 'n': ((-14, -26, 60), (0, 0, 51), 42, V)})
