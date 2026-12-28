"""A small lying tank for petrol on four feet, a handle on top, a pressed cap at its left end and a mark of red paint."""
from prop_kit import *
UNIT[0] = 2.5                                                                 # 1.75 x 1 x 1 m is 70 x 40 x 40
R, C, L = 13.4, 19.6, 33.5
with At((0, 0, C), upon((1., 0, 0))):
    prof = [(.02, -L), (4.6, -L + .1), (8.4, -L + 1.5), (11.2, -L + 4.2), (12.8, -L + 7.6), (R, -L + 11)]
    lathe(prof + [(R, z) for z in np.linspace(-18, 18, 7)] + [(r, -z) for r, z in prof[::-1]], 'tank', 44, 40, False, False)
    for z in (-21.6, 21.6):
        lathe([(R - .1, z - 1.2), (R + .35, z - 1.0), (R + .42, z + 1.0), (R - .1, z + 1.2)], 'tank', 44, 40, False, False)
with At((-L + .4, 0, C), LEFT):                                               # the cap with its ring of holes
    lathe([(6.2, -1.6), (6.4, -.2), (6.0, .6), (4.9, .8), (4.6, .3), (1.6, .3), (1.4, 1.1), (.02, 1.2)], 'cap', 32, 35, False, False)
    for k in range(9):
        q = k * 2 * np.pi / 9
        with At((3.1 * math.cos(q), 3.1 * math.sin(q), .3)):
            lathe([(.78, 0), (.78, .22), (.55, .22), (.5, .02), (.02, 0)], 'dark', 12, 35, False, False)
    for k in range(6):
        q = k * np.pi / 3 + .3
        nut((5.45 * math.cos(q), 5.45 * math.sin(q), .7), r=.45, high=.4, material='bolt')
with At((L - .4, 0, C), RIGHT):
    lathe([(4.2, -1.2), (4.2, .4), (3.4, .9), (1.4, 1.0), (1.4, 2.2), (.02, 2.3)], 'cap', 24, 35, False, False)
for x in (-19, 19):                                                           # feet: angle iron bent under a strap
    t = np.radians(np.linspace(200, 340, 19))
    strap(np.c_[0 * t + x, np.cos(t) * (R + .3), C + np.sin(t) * (R + .3)], 3.4, .6, 'leg', np.c_[0 * t, np.cos(t), np.sin(t)])
    for s in (-1, 1):
        y = s * 9.6
        block((x, y, 6.2), (1.5, .3, 5.7), 'leg', .12, 1)
        block((x + 1.3 * (1 if x > 0 else -1), y - s * 1.2, 6.2), (.3, 1.3, 5.7), 'leg', .12, 1)
        block((x, y - s * .5, .4), (2.3, 2.4, .4), 'leg', .15, 1)
        nut((x - .6, y - s * 1.6, .8), r=.5, high=.4, material='bolt')
        rivets([(x + dx, y + s * .3, 10.4) for dx in (-.8, .8)], (0, s, 0), .32, 'bolt')
# the handle: a flat bow of pipe held by two sockets
pipe([(-17, 0, C + R - .6), (-17, 0, C + R + 5.4), (-1.5, 0, C + R + 5.4), (-1.5, 0, C + R - .6)], 1.0, 'cap', 12, 4.2, 6)
for x in (-17, -1.5):
    with At((x, 0, C + R - .5)):
        lathe([(2.5, -.4), (2.4, .5), (1.5, .8), (1.5, 1.8), (1.1, 2.0)], 'cap', 18, 35, False, False)
with At((10, 0, C + R - .4)):                                                 # filler neck with a wing cap
    lathe([(3.4, -.5), (3.3, .6), (2.4, .8), (2.4, 2.0), (2.8, 2.1), (2.8, 3.4), (2.4, 3.8), (.02, 4.0)], 'cap', 24, 35, False, False)
    block((0, 0, 4.4), (2.2, .4, .8), 'cap', .25, 2)
with At((4, -3.0, C - R + 1.0)):                                              # tap below, painted yellow
    lathe([(1.4, 1), (1.4, -1.0), (.9, -1.2), (.9, -3.0), (1.2, -3.2), (1.2, -3.8), (.02, -3.8)][::-1], 'yellow', 14, 35, False, False)
    pipe([(0, 0, -2.2), (0, -3.6, -2.2), (0, -4.4, -3.6)], .7, 'yellow', 10)
    block((0, 1.4, -2.2), (1.6, .3, .45), 'red', .12, 1)
with At((-9, -R - .05, C - 1.4), FRONT):
    slab([rounded(7.4, 4.2, .5, 3)], -.6, .25, 'cap', .1)
    rivets([(s * 3.1, t_ * 1.5, .25) for s in (-1, 1) for t_ in (-1, 1)], (0, 0, 1), .22, 'bolt')
grey = rusted(rgb('77736a'), .30, 1, .8, .5, big=10., run=.7)


def tank(d):
    grey(d)
    x, y = d.p[:, 0] - 7.4, d.p[:, 2] - C - 1.6                               # a flame daubed in red paint on the front, and once more on the back
    wob = d.fuzz(2.2, 61, 4) * .9
    f = np.maximum(np.hypot(x / 4.6, (y + 1.8) / 4.8) - 1, -9)
    for u, v, r, h in ((-2.4, 2.6, 1.6, 4.6), (.6, 4.4, 1.7, 5.4), (3.0, 2.0, 1.2, 3.6)):
        f = np.minimum(f, np.hypot((x - u - .12 * (y - v)) / r, (y - v) / h) - 1)
    on = ramp(f * 3 + wob * .5, .15, -.10) * (np.abs(d.n[:, 1]) > .3)
    on = on * ramp(d.fuzz(1.6, 63, 4), .95, .55)
    d.lay(rgb('7e1512'), on * .94, .55)
    d.h += on * .015
    run = ramp(np.abs(x - np.round(x / 1.9) * 1.9 + .3 * wob), .22, .10) * ramp(y, -13 + 4 * np.sin(x * 2.2), -5) * ramp(y, -4, -6) * (np.abs(x) < 3.8) * (np.abs(d.n[:, 1]) > .3)
    d.lay(rgb('701210'), run * .8, .55)


STUFF = dict(tank=tank, cap=rusted(rgb('8b8a7c'), .28, 5, .7, .45, big=5.), leg=rusted(rgb('4d4a44'), .35, 11, .9, big=5.), dark=steel_of(rgb('26231f'), 13, .6, .9), bolt=metal(rgb('8d857a'), .45, .8, 15),
             yellow=rusted(rgb('b27c1a'), .3, 17, .8, big=4.), red=painted(rgb('8e2318'), seed=19))
finish('petrol_tank', STUFF, 1024, sight=(7., .9, .4), centre=False)
V = SIZE
photograph('petrol_tank', {'a': ((-90, -130, 80), (0, 0, 19), 34, V), 'n': ((-30, -52, 34), (-2, 0, 20), 44, V)})
