"""One of the Calculator's walls: a thick slab of riveted brown steel with an old winged sign of ours beaten into its lower half; it sinks into the floor."""
from prop_kit import *
UNIT[0] = 5.                                                                  # 1.5 x 3 x .5 m is 30 x 60 x 10
with Node('wall'):
    block((0, 0, 30), (14.7, 4.3, 29.8), 'core', .5, 2)
    for f in (FRONT, BACK):
        with At((0, 0, 0), f):
            slab([rounded(29.8, 59.8, .7, 2, (0, 30)), rounded(25.0, 28.6, .7, 3, (0, 42.6)), rounded(25.0, 21.8, .7, 3, (0, 14.4))], 4.0, 4.95, 'frame', .2)
            slab([rounded(24.6, 28.2, .7, 3, (0, 42.6))], 4.0, 4.55, 'panel', .1)
            slab([rounded(24.6, 21.4, .7, 3, (0, 14.4))], 4.0, 4.55, 'panel', .1)
            for x in (-13.7, 13.7):
                rivets([(x, y, 4.95) for y in np.linspace(2.0, 58.0, 25)], (0, 0, 1), .42)
            for y in (1.7, 26.8, 58.3):
                rivets([(x, y, 4.95) for x in np.linspace(-11.4, 11.4, 11)], (0, 0, 1), .42)
            # the sign: a wheel with five spokes between two wings of four feathers
            with At((0, 14.4, 4.5)):
                lathe([(3.5, 0), (3.5, .55), (3.2, .8), (2.7, .8), (2.4, .5), (2.4, 0)], 'sign', 30, 35, False, False)
                for k in range(5):
                    with At((0, 0, 0), turned(z=90 + 72 * k)):
                        block((1.5, 0, .3), (1.2, .34, .32), 'sign', .12, 1)
                lathe([(1.0, 0), (1.0, .7), (.7, 1.0), (.02, 1.05)], 'sign', 16, 40, False, False)
                for s in (-1, 1):
                    for k in range(4):
                        a = math.radians(24 - k * 17)
                        n = 11.2 - k * 1.5
                        t = np.linspace(0, 1, 9)
                        x = s * (3.6 + t * (n - 3.6)) * np.cos(a * (1 - .5 * t))
                        y = (3.6 + t * (n - 3.6)) * np.sin(a) - .9 * t ** 2 * 1.4 + .5 - k * .15
                        strap(np.c_[x, y, .35 + .15 * np.sin(t * 3)], 1.25 * (1 - .75 * t ** 3), .5, 'sign', (0, 0, 1))
    for f in (LEFT, RIGHT):                                                   # the narrow sides: a sunk channel with ribs
        with At((0, 0, 0), f):
            slab([rounded(8.9, 59.6, .6, 2, (0, 30)), rounded(4.6, 54, .6, 3, (0, 30))], 14.0, 14.95, 'frame', .2)
            for y in np.linspace(6, 54, 9):
                block((0, y, 14.3), (2.4, .7, .4), 'core', .15, 1)
            rivets([(x, y, 14.95) for x in (-3.4, 3.4) for y in np.linspace(3, 57, 13)], (0, 0, 1), .32)
    slab([rounded(29.6, 9.6, .6, 2)], 59.2, 60.0, 'frame', .25)
CLIPS['open'] = {'wall': [(0, (0, 0, 0), (0, 0, 0), 1), (1.6, (0, 0, -60.2), (0, 0, 0), 1)]}
rust = rgb('5a3a1c')
flat = steel_of(rgb('5b4d2e'), 5, .50, .95, rust, .26, 12)


def panel(d):
    """Knocked and scraped by what was driven past it, with runs below the rivets."""
    flat(d)
    d.h += d.fuzz(4.5, 41, 3) * .05 - ramp(d.noise(1.6, 43), .62, .85) * .07
    x, z = d.p[:, 0], d.p[:, 2]
    run = ramp(d.fuzz(.8, 45, 4, (1, 1, 14)) + ramp(z % 28, 12, 27) * .4, .55, 1.0)
    d.lay(rgb('8a7a4a'), run * .45, .6, .5)
    scrape = ramp(np.abs(z - 38 - .25 * x + 1.2 * d.fuzz(5., 47, 3)), 1.6, .4) * ramp(d.noise(.5, 49, (9, 1, 1)), .1, .5)
    d.lay(rgb('b3a47c'), scrape * .7, .3, 1)
    d.h -= scrape * .02


STUFF = dict(core=steel_of(rgb('3f351f'), 1, .55, .9, rust, .2), frame=steel_of(rgb('6a5a35'), 3, .46, .9, rust, .16, 10), panel=panel, sign=steel_of(rgb('6f5c3c'), 7, .40, .9, rust, .14, worn=1.8), rivet=metal(rgb('a39a80'), .38, .7, 9))
finish('calculator_wall', STUFF, 2048, sight=(5., .9, .4), centre=False)
V = SIZE
photograph('calculator_wall', {'a': ((-60, -120, 74), (0, 0, 29), 32, V), 'n': ((-12, -36, 24), (0, 0, 15), 42, V)})
