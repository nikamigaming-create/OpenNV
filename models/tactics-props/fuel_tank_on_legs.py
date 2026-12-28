"""A lying fuel tank on four legs: white once, orange with rust now; a manhole on top, a gauge and a filling pipe at its left end."""
from prop_kit import *
UNIT[0] = 5.                                                                  # 4 x 1.75 x 1.5 m is 80 x 35 x 30
R, C, L = 11.6, 20.2, 37.5
END = upon((1., 0, 0))
with At((0, 0, C), END):
    prof = [(.02, -L), (4, -L + .35), (7.4, -L + 1.3), (9.8, -L + 2.9), (11.1, -L + 5), (R, -L + 7.6)]
    body = prof + [(R, z) for z in np.linspace(-26, 26, 9)] + [(r, -z) for r, z in prof[::-1]]
    lathe(body, 'tank', 48, 40, False, False)
    for z in (-29.9, -10, 10, 29.9):                                          # the seams where its rings are welded
        lathe([(R - .1, z - .5), (R + .22, z - .28), (R + .28, z), (R + .22, z + .28), (R - .1, z + .5)], 'weld', 48, 50, False, False)
for x in (-22.5, 22.5):                                                       # saddles, legs, feet of concrete
    t = np.radians(np.linspace(196, 344, 21))
    strap(np.c_[0 * t + x, np.cos(t) * (R + .45), C + np.sin(t) * (R + .45)], 4.6, .9, 'leg', np.c_[0 * t, np.cos(t), np.sin(t)])
    for s in (-1, 1):
        y = s * 9.6
        for dx in (-1.6, 1.6):                                                # an H of three plates
            block((x + dx, y, 9.4), (.28, 1.7, 8.0), 'leg', .1, 1)
        block((x, y, 9.4), (1.5, .28, 8.0), 'leg', .1, 1)
        block((x, y, 17.2), (2.4, 2.2, .45), 'leg', .15, 1)
        with At((x, y, 14.8), RIGHT):
            slab([ccw(np.array([(-s * 1.6, -2.4), (-s * 1.6, 2.2), (-s * 5.6, -1.6 - 3.4), (-s * 5.0, -5.4)]))], -.25, .25, 'leg', .08)
        loft([np.c_[rounded(w, w, .5, 2) + (x, y), np.full(12, z)] for w, z in ((7.6, 0), (7.4, 1.5), (6.4, 2.2), (4.2, 2.4))], 'foot', True, True, 30)
        for dx in (-2.4, 2.4):
            nut((x + dx, y - 1.9, 2.2), r=.5, high=.5, material='bolt')
        rivets([(x + dx, y + s * .1, z) for dx in (-1.9, 1.9) for z in (15.6, 4.2)], (1 if dx > 0 else -1, 0, 0), .32, 'bolt')
    pipe([(x, -8.0, 6.2), (x, 8.0, 6.2)], .55, 'leg', 8)
with At((4, 0, C + R - .5)):                                                  # the manhole with its bolted lid and a vent
    lathe([(5.6, -.8), (5.6, .5), (5.2, .8), (4.4, .9), (4.4, 2.0), (5.4, 2.1), (5.5, 2.7), (5.2, 3.0), (3.4, 3.1), (3.2, 2.5), (2.2, 2.4), (2.2, 3.4), (1.7, 3.6), (1.6, 3.1), (.02, 3.0)], 'lid', 32, 35, False, False)
    for k in range(10):
        q = k * 2 * np.pi / 10
        nut((4.65 * math.cos(q), 4.65 * math.sin(q), 3.0), r=.42, high=.45, material='bolt')
with At((-14, 0, C + R - .3)):
    lathe([(1.6, -.4), (1.6, .8), (1.0, 1.0), (1.0, 2.6), (1.5, 2.8), (1.5, 3.5), (.02, 3.6)], 'lid', 16, 35, False, False)
for x in (-26, 26):                                                           # lifting eyes
    with At((x, 0, C + R - .2), FRONT):
        slab([np.r_[[(-1.8, -.6), (1.8, -.6)], np.c_[np.cos(np.radians(np.linspace(10, 170, 9))) * 1.3, .9 + np.sin(np.radians(np.linspace(10, 170, 9))) * 1.3]], ring_(.6, 12, (0, .95))], -.35, .35, 'leg', .1)
# left end: a filling pipe with a valve, a loop down to the drain, a slot of a gauge
with At((-L + .8, 0, C), LEFT):
    slab([rounded(1.8, 8.4, .8, 4, (3.2, 1.6))], -1.6, .9, 'lid', .25)
    slab([rounded(1.0, 7.4, .45, 4, (3.2, 1.6))], .8, 1.05, 'black', .05)
    for y in np.linspace(-1.4, 4.6, 7):
        block((3.55, y, 1.1), (.22, .07, .05), 'foot', .02, 1)
with At((-L + .4, -3.4, C - 3.4), LEFT):
    lathe([(1.8, -1.4), (1.8, -.2), (1.0, .1), (1.0, 1.6), (1.7, 1.8), (1.7, 2.4), (1.0, 2.6), (.02, 2.7)], 'lid', 18, 35, False, False)
pipe([(-L - .2, -3.4, C - 3.6), (-L - .9, -3.4, C - 8), (-L + .6, -3.6, 4.6), (-L + 6, -3.8, 3.4), (-L + 11, -3.8, 5.6), (-L + 11.4, -3.4, C - R + 1.6)], .75, 'leg', 10, 2.6, 5)
with At((-L + 4.6, -3.75, 3.5), upon((0, -1, 0))):                            # its hand wheel
    lathe([(.55, 0), (.5, 2.2), (.02, 2.3)], 'bolt', 10, 35, False, False)
    t = np.linspace(0, 2 * np.pi, 21)[:-1]
    tube(np.c_[np.cos(t) * 1.7, np.sin(t) * 1.7, 0 * t + 2.0], .28, 'red', 8, True)
    for k in range(4):
        q = k * np.pi / 2
        tube([(0, 0, 2.0), (1.7 * math.cos(q), 1.7 * math.sin(q), 2.0)], .22, 'red', 6)
with At((10.5, -1, C - R + .2)):
    lathe([(1.7, .8), (1.7, -.6), (1.1, -.9), (1.1, -2.2), (1.6, -2.4), (1.6, -3.2), (.02, -3.3)][::-1], 'lid', 16, 35, False, False)
with At((-24, -R + .2, C + 1.5), FRONT @ turned(x=4)):                        # a bent plate where a number once stood
    slab([rounded(7, 4.4, .5, 3)], -.1, .35, 'foot', .1)
    rivets([(s * 2.9, t_ * 1.6, .35) for s in (-1, 1) for t_ in (-1, 1)], (0, 0, 1), .25, 'bolt')
orange, light, deep = rgb('87441a'), rgb('b8692a'), rgb('4c2412')


def tank(d):
    rusted(rgb('b9b2a0'), .72, 1, .55, .55, big=13., run=1., rust=orange, light=light, dark=deep)(d)
    d.lay(rgb('3c2013'), ramp(-d.n[:, 2] + .3 * d.fuzz(6., 91, 4), .45, 1.) * .55)


STUFF = dict(tank=tank, weld=rusted(rgb('a89c86'), .8, 5, .6, big=6., rust=orange, light=light), leg=rusted(rgb('8f8a7e'), .55, 11, .8, big=6.), foot=painted(rgb('b5b0a2'), seed=13, gloss=.9, chips=.3), lid=rusted(rgb('8b8474'), .5, 21, .7, big=5.),
             bolt=rusted(rgb('77706a'), .5, 31, .7, big=2.5), red=rusted(rgb('8e2a1c'), .35, 41, .6, big=3.), black=plastic(rgb('14120f'), .3, 51))
finish('fuel_tank_on_legs', STUFF, 2048, sight=(7., .9, .4), centre=False)
V = SIZE
photograph('fuel_tank_on_legs', {'a': ((-110, -140, 90), (0, 0, 17), 34, V), 'b': ((110, 130, 70), (0, 0, 17), 34, V), 'c': ((-120, -40, 34), (-16, 0, 17), 32, V), 'n': ((-18, -46, 48), (-4, 0, 24), 44, V)})
