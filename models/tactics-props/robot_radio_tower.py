"""The robots' radio tower: a stepped bronze spire with rungs, two horns, bent pipes at its foot, whips beside it and a ladder of hooks on top."""
from prop_kit import *
UNIT[0] = 5.                                                                  # 2 x 4.5 x 1.25 m is 40 x 90 x 25
at = lambda q, z: np.c_[q, np.full(len(q), z)]
loft([at(rounded(40, 25, 1.4, 3), 0), at(rounded(40, 25, 1.4, 3), 2.2), at(rounded(37.6, 22.6, 1.2, 3), 3.4), at(rounded(37, 22, 1.2, 3), 3.4)], 'bronze', True, True, 30)
for f, w, d in ((FRONT, 37, 12.0), (BACK, 37, 12.0), (LEFT, 22, 19.5), (RIGHT, 22, 19.5)):
    with At((0, 0, 0), f):
        rivets([(x, 1.2, d + (.5 if d < 15 else .5)) for x in np.linspace(-w / 2 + 2, w / 2 - 2, 9)], (0, 0, 1), .4)
X = 3.0                                                                       # the spire stands to the right of the middle
steps = [(19, 17, 3.2, 14), (15.4, 14, 14, 27), (12.6, 11.6, 27, 42), (10.2, 9.4, 42, 56), (7.6, 7.0, 56, 64)]
for k, (w, d, z0, z1) in enumerate(steps):
    n = steps[k + 1] if k + 1 < len(steps) else (4.6, 4.4, 0, 0)
    loft([at(rounded(w, d, 1.0, 2, (X, 0)), z0 - .4), at(rounded(w - .6, d - .6, 1.0, 2, (X, 0)), z1 - 2.6), at(rounded(w + .5, d + .5, 1.0, 2, (X, 0)), z1 - 2.0), at(rounded(w + .5, d + .5, 1.0, 2, (X, 0)), z1 - .9), at(rounded(n[0] + .3, n[1] + .3, .8, 2, (X, 0)), z1)], 'bronze', True, True, 30)
    for f, wide, deep in ((FRONT, w, d), (BACK, w, d), (RIGHT, d, w), (LEFT, d, w)):
        o = X if f is FRONT else -X if f is BACK else 0
        dd = deep / 2 + (X if f is RIGHT else -X if f is LEFT else 0)
        with At((0, 0, 0), f):
            h = z1 - z0 - 4.6
            slab([rounded(wide * .62, h, .5, 2, (o, z0 + h / 2 + .8)), rounded(wide * .62 - 1.3, h - 1.3, .3, 2, (o, z0 + h / 2 + .8))], dd - .6, dd + .45, 'copper', .2)
            m = max(2, int(h / 2.1))
            for j in range(m):                                                # rungs, a ladder up each face
                slab([rounded(wide * .62 - 1.7, .75, .3, 2, (o, z0 + 2.0 + j * (h - 2.2) / (m - 1)))], dd - .4, dd + .35, 'copper', .15)
            rivets([(o + s * (wide / 2 - 1.1), z, dd + .1) for s in (-1, 1) for z in (z0 + 1.6, z1 - 4.2)], (0, 0, 1), .35)
for s, z, y in ((-1, 57.5, -1), (1, 52.0, 1)):                                # two horns, one a disc to the front left, one to the back
    with At((X + s * 3.4, y * 3.8, z), upon((s * .55, y, .12))):
        lathe([(1.2, -1.6), (1.2, .6), (1.8, 1.0), (4.2, 2.4), (4.6, 3.0), (4.3, 3.3), (3.9, 2.9), (1.6, 1.9), (.02, 1.8)], 'pale', 28, 40, False, False)
        lathe([(.7, 1.7), (.7, 3.2), (.02, 3.5)], 'copper', 12, 40, False, False)
        for t in range(3):
            u = t * 2.094
            tube([(math.cos(u) * 3.9, math.sin(u) * 3.9, 2.9), (0, 0, 3.3)], .2, 'copper', 5)
# engines at the foot: drums and bent pipes
for x, y, r in ((-7.6, -5.6, 3.0), (-8.4, 4.8, 2.6)):
    with At((x, y, 3.2)):
        lathe([(r + .5, 0), (r + .5, 1.0), (r, 1.4), (r, 7), (r + .3, 7.3), (r + .3, 8.1), (r, 8.4), (r, 13.2), (r * .7, 14.6), (r * .4, 15.0), (.02, 15.1)], 'bronze', 22, 30, False, False)
        rivets([(math.cos(t) * (r + .1), math.sin(t) * (r + .1), 7.7) for t in np.arange(8) * .785], (0, 0, 1), .3)
        pipe([(0, 0, 14.6), (0, 0, 18.4), (6.4, -y * .25, 18.6)], 1.1, 'copper', 12, 2.6, 5)
    pipe([(x - 1, y * 1.45, 9.4), (x - 3.4, y * 1.75, 9.2), (x - 3.8, y * 1.75, 4.6), (x + 5, y * 1.8, 4.6), (x + 8.6, y * 1.5, 7.6)], 1.0, 'copper', 12, 2.2, 5)
pipe([(12.0, -5, 16.4), (17.0, -5.4, 16.8), (17.4, -5.4, 24), (13, -3.0, 27.6), (9, -2, 27.6)], 1.7, 'pale', 14, 3.2, 6)
for z in (17.6, 22.0):
    with At((17.2, -5.4, z)):
        lathe([(1.7, -.6), (2.2, -.4), (2.2, .4), (1.7, .6)], 'copper', 16, 35, False, False)
for k in range(5):                                                            # ribbed hoses along the front of the foot
    pipe([(-1 + k * 2.5, -8.0, 6.8), (-1 + k * 2.5, -9.8, 6.4), (-1 + k * 2.5, -10.4, 3.4)], .85, 'pale' if k % 2 else 'copper', 9, 1.6, 4)
block((-14.6, 0, 5.4), (3.2, 7.6, 2.0), 'bronze', .5, 2)
for y in (-5, -2.5, 0, 2.5, 5):
    with At((-14.6, y, 7.3)):
        lathe([(.9, 0), (.9, .7), (.6, 1.0), (.02, 1.1)], 'red' if y == 0 else 'pale', 12, 40, False, False)
for x, y, z0, h, r in ((-17.4, -9.6, 3, 33, .34), (-4.6, 9.2, 3.2, 40, .34), (12.2, -9.4, 3.2, 74, .42), (14.6, 8.4, 3.2, 56, .38), (6.6, -4.0, 63, 22, .28)):   # whips
    with At((x, y, z0)):
        lathe([(1.5, 0), (1.5, 1.4), (.9, 2.0), (.8, 4.6), (r * 1.5, 5.2), (r, 5.4), (r * .8, h * .6), (r * .35, h - .4)], 'dark', 9, 35, True, True)
for z in (24, 40, 54):
    block((10.8, -7.6, z), (1.8, .5, .5), 'copper', .15, 0, turned(z=-50))
with At((X, 0, 63.4)):                                                        # the mast with its hooks
    lathe([(2.6, 0), (2.6, 1.2), (1.5, 1.8), (1.4, 12), (1.0, 12.4), (.9, 24.4), (.5, 25), (.4, 26.4), (.02, 26.6)], 'bronze', 16, 30, False, False)
    lathe([(1.45, 5.4), (1.9, 5.6), (1.9, 7.4), (1.45, 7.6)], 'lamp', 16, 40, False, False)
    for k in range(6):
        z, s = 9.6 + k * 2.7, 1 if k % 2 else -1
        pipe([(0, 0, z), (s * 3.2, 0, z), (s * 4.0, 0, z + 1.6), (s * 2.6, 0, z + 2.0)], .36, 'copper', 7, 1.0, 4)
        with At((0, 0, z)):
            lathe([(1.0, -.7), (1.45, -.5), (1.45, .5), (1.0, .7)], 'copper', 14, 35, False, False)
rust = rgb('5a3420')
STUFF = dict(bronze=steel_of(rgb('6a4a2e'), 1, .42, .95, rust, .12, 8), copper=steel_of(rgb('8f6238'), 3, .34, .85, rgb('43522f'), .05, 5), pale=steel_of(rgb('a58a5c'), 5, .32, .8), dark=steel_of(rgb('3a3029'), 7, .46, .9), lamp=glows(rgb('ff2a18'), 9, 0, 1.2), red=glows(rgb('ff3018'), 11, 0, .5), rivet=metal(rgb('a58a63'), .4, .7, 13))
finish('robot_radio_tower', STUFF, 2048, sight=(6., .9, .4), centre=False)
V = (720, 900)
photograph('robot_radio_tower', {'a': ((-110, -170, 100), (0, 0, 44), 34, V), 'n': ((-50, -60, 40), (0, 0, 22), 40, V)})
