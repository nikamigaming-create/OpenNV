"""A square rusty tank with a ribbed lid, a taller round-topped column behind it, a lying boiler at its left side, all in a tray; a small pump with a wheel."""
from prop_kit import *
UNIT[0] = 5.                                                                  # 2.5 x 3 x 2.5 m is 50 x 60 x 50
at = lambda q, z: np.c_[q, np.full(len(q), z)]
box = lambda w, d, r, x, y, n=5: rounded(w, d, r, n, (x, y))
loft([at(box(49, 49, 7, 0, 0), 0), at(box(50, 50, 7, 0, 0), .8), at(box(50, 50, 7, 0, 0), 3.6), at(box(48.4, 48.4, 6.4, 0, 0), 4.2), at(box(46, 46, 5.6, 0, 0), 4.2), at(box(45.4, 45.4, 5.4, 0, 0), 2.8)], 'tray', True, True, 35)
# the square tank: three belts of plate, each a little wider than that above
X, Y = 6.5, -7.5
for z0, z1, w, d in ((2.8, 16, 33, 30), (15.4, 29, 32.4, 29.4), (28.4, 40.6, 33.2, 30.2)):
    loft([at(box(w - .6, d - .6, 4.6, X, Y), z0), at(box(w, d, 5, X, Y), z0 + .6), at(box(w, d, 5, X, Y), z1 - .5), at(box(w - .7, d - .7, 4.6, X, Y), z1)], 'tank', False, True, 35)
loft([at(box(34.6, 31.6, 5.6, X, Y), 40.2), at(box(35.2, 32.2, 5.8, X, Y), 40.9), at(box(35.2, 32.2, 5.8, X, Y), 42.3), at(box(33.0, 30, 5.2, X, Y), 43.6), at(box(29, 26, 4, X, Y), 44.4)], 'tank', True, True, 40)
for k in range(5):                                                            # pressed ribs across the lid
    y = Y - 9.6 + k * 4.8
    slab([rounded(26 - (k == 4) * 5, 2.6, 1.2, 4, (X + 1, y))], 44.0, 45.9, 'tank', .8)
for x, y in ((X - 16.4, Y), (X + 16.6, Y)):                                   # angle iron up the sides and round the edges
    block((x, y - 7.5, 22), (.5, 1.1, 19), 'edge', .2, 1)
    block((x, y + 7.5, 22), (.5, 1.1, 19), 'edge', .2, 1)
for z in (9.6, 22.2, 35):
    for s in (-1, 1):
        rivets([(X + s * 8, Y - 15.0, z), (X + s * 12, Y - 15.0, z), (X, Y - 15.0, z)] if s > 0 else [(X - 8, Y - 15.0, z), (X - 12, Y - 15.0, z)], (0, -1, 0), .5, 'bolt')
        rivets([(X + s * 16.4, Y + v, z) for v in (-11, -3.7, 3.7, 11)], (s, 0, 0), .5, 'bolt')
with At((X + 2, Y - 14.6, 23), FRONT):                                        # a hanging sheet that has come loose, a gauge, a plate
    slab([np.array([(-11, 2), (-4, 2.6), (5, 2.2), (13, 2.6), (13, 17), (-11, 17)])], .3, .9, 'sheet', .12)
    rivets([(x, 15.4, .9) for x in (-9, -2, 5, 11.4)], (0, 0, 1), .45, 'bolt')
    slab([rounded(9, 6.4, .8, 3, (-4, -8))], .2, .9, 'edge', .2)
    rivets([(-4 + s * 3.6, -8 + t * 2.3, .9) for s in (-1, 1) for t in (-1, 1)], (0, 0, 1), .36, 'bolt')
    with At((8, -7.4, .2)):
        lathe([(3.0, 0), (3.0, 1.5), (2.6, 1.8), (2.4, 1.4)], 'edge', 24, 35, False, False)
        lathe([(2.45, 1.35), (.02, 1.36)], 'dial', 24, 35, False, False)
        PARTS[-1]['own'] = (PARTS[-1]['v'] - FRAME[-1][0]) @ FRAME[-1][1]
        block((.5, .5, 1.5), (1.4, .10, .05), 'red', .03, 1, turned(z=40))
# handle and seam on the left side
with At((X - 16.3, Y, 0), LEFT):
    pipe([(-3.6, 24.6, 0), (-3.6, 24.6, 2.8), (5.4, 24.6, 2.8), (5.4, 24.6, 0)], .75, 'edge', 10, 1.8, 4)
    for x in (-3.6, 5.4):
        slab([rounded(2.8, 3.6, .6, 3, (x, 24.6))], 0, .6, 'edge', .15)
    slab([rounded(11, 14, 1, 3, (1, 32.6))], 0, .6, 'sheet', .15)
    rivets([(1 + s * 4.7, 32.6 + t * 6, .6) for s in (-1, 1) for t in (-1, 0, 1)], (0, 0, 1), .4, 'bolt')
# the column behind with its round top
cx, cy = -6, 14.5
loft([at(box(20.6, 17.6, 7, cx, cy, 7), 2.8), at(box(20.6, 17.6, 7, cx, cy, 7), 47.5)], 'tank', False, False, 35)
for z in (18, 33, 47.6):
    loft([at(box(20.6 + g, 17.6 + g, 7 + g / 2, cx, cy, 7), z + dz) for g, dz in ((0, -.9), (.8, -.6), (.8, .6), (0, .9))], 'edge', False, False, 40)
rows = [(22.6, 19.6, 47.6), (23.6, 20.6, 48.6), (23.8, 20.8, 51.0), (23.0, 20, 53.4), (20.8, 17.8, 55.6), (17, 14, 57.2), (11, 8.6, 58.2), (4, 3, 58.6)]
loft([at(box(w, d, min(w, d) * .42, cx, cy, 7), z) for w, d, z in rows], 'dome', True, True, 60)
strap([(cx, cy + math.cos(t) * 10.9, 48.4 + max(0, math.sin(t)) ** .8 * 10.4) for t in np.radians(np.linspace(0, 180, 19))], 1.6, .5, 'edge', [(0, math.cos(t), math.sin(t) + .02) for t in np.radians(np.linspace(0, 180, 19))])
with At((cx + 1, cy, 58.3)):
    lathe([(2.2, -.4), (2.2, .6), (1.4, .8), (1.4, 1.5), (.02, 1.7)], 'edge', 16, 35, False, False)
# the lying boiler and its pump
bx, bz, br = -17.6, 11.2, 6.6
with At((bx, -3, bz), upon((0, -1., 0))):
    prof = [(.02, 19.6), (3.2, 19.2), (5.4, 17.8), (6.4, 15.6), (br, 13)]
    lathe([(r, -z) for r, z in prof] + [(br, 0)] + prof[::-1], 'tank', 32, 40, False, False)
    for z in (-12.6, 0, 12.6):
        lathe([(br - .05, z - .8), (br + .4, z - .6), (br + .4, z + .6), (br - .05, z + .8)], 'edge', 32, 40, False, False)
for y in (-13, 7):
    with At((bx, y, 0), RIGHT @ turned(y=90)):
        slab([np.array([(-6, 2.8), (6, 2.8), (5, 6.4), (3.4, 5.6), (0, 4.9), (-3.4, 5.6), (-5, 6.4)])], -.8, .8, 'edge', .2)
pipe([(bx, -8, bz + br - .3), (bx, -8, 22), (bx + 2, -8, 24), (X - 16, -8, 24)], 1.0, 'edge', 12, 2.2, 4)
pipe([(bx - 1, 5, bz + br - .3), (bx - 1, 5, 28), (bx - 1, 9, 33), (cx - 9, 11, 33)], .85, 'edge', 10, 2.6, 4)
with At((bx + .3, -8, 20)):
    lathe([(1.7, -1), (1.9, -.6), (1.9, .6), (1.7, 1)], 'edge', 14, 35, False, False)
with At((bx, -16.8, 0)):                                                      # the pump: a snail, its motor and a wheel
    with At((0, -4.4, 8.6), upon((0, -1, 0))):
        lathe([(4.2, -2.4), (4.4, -2), (4.4, 1.0), (3.8, 1.6), (1.8, 1.9), (1.8, 2.8), (.02, 2.9)], 'pump', 26, 35, False, False)
        for k in range(6):
            q = k * np.pi / 3
            nut((3.6 * math.cos(q), 3.6 * math.sin(q), 1.5), r=.42, high=.4, material='bolt')
    pipe([(3.4, -5.2, 8.6), (3.9, -5.2, 13), (3.0, -3, 16)], 1.05, 'edge', 10, 2.2, 4)
    with At((5.8, -4.2, 5.4), upon((1, 0, 0))):
        t = np.linspace(0, 2 * np.pi, 25)[:-1]
        tube(np.c_[np.cos(t) * 2.6, np.sin(t) * 2.6, 0 * t + 1.4], .38, 'red', 8, True)
        for k in range(5):
            tube([(0, 0, 1.2), (2.6 * math.cos(k * 1.257), 2.6 * math.sin(k * 1.257), 1.4)], .26, 'red', 6)
        lathe([(.6, -2.4), (.6, 1.6), (.02, 1.8)], 'bolt', 10, 35, False, False)
for s, y in ((1, -14), (1, 4), (1, 12)):                                      # behind and to the right: a ladder of rungs, a filler
    pass
for z in np.arange(9, 42, 5.2):
    pipe([(X + 16.2, 1.4, z), (X + 18.0, 1.4, z), (X + 18.0, -5.4, z), (X + 16.2, -5.4, z)], .42, 'edge', 8, .9, 3)
with At((14, 15.8, 2.8)):
    lathe([(5.6, 0), (5.6, 22), (5.2, 23), (3.2, 23.8), (3.0, 25.4), (.02, 25.6)], 'pump', 28, 35, False, False)
    for z in (3, 12, 20.6):
        lathe([(5.55, z - .6), (5.95, z - .4), (5.95, z + .4), (5.55, z + .6)], 'edge', 28, 40, False, False)
    pipe([(0, 0, 25), (0, 0, 29), (-6, 0, 31), (-10.6, 0, 31)], .9, 'edge', 10, 2.4, 4)
deep, orange, light = rgb('3a2013'), rgb('67391d'), rgb('8f5528')
R = lambda p, s, k, **q: rusted(p, s, k, .85, big=q.pop('big', 11.), rust=orange, light=light, dark=deep, run=1., **q)


def dial(d):
    d.c[:], d.r[:] = rgb('b9b096'), .3
    x, y = d.q[:, 0], d.q[:, 1]
    r, t = np.hypot(x, y), np.degrees(np.arctan2(y, x))
    d.lay(rgb('1c1916'), (np.abs(t / 22.5 - np.round(t / 22.5)) < .07) * (r > 1.6) * (r < 2.2) * (np.abs(t + 90) > 40))
    dirt(d, .8, seed=3)


STUFF = dict(tray=R(rgb('4d4436'), .5, 1), tank=R(rgb('857b68'), .62, 11), sheet=R(rgb('8c8370'), .5, 21), dome=R(rgb('7c7264'), .66, 31), edge=R(rgb('5a4d3e'), .6, 41, big=6.), pump=R(rgb('4c5a50'), .42, 51, big=6.), bolt=rusted(rgb('77706a'), .55, 61, .7, big=2.5),
             red=rusted(rgb('8e2a1c'), .35, 71, .6, big=3.), dial=dial)
finish('pump_tank', STUFF, 2048, sight=(8., .9, .4), centre=False)
V = SIZE
photograph('pump_tank', {'a': ((-100, -120, 96), (0, 0, 26), 34, V), 'b': ((110, 100, 80), (0, 0, 26), 34, V), 'n': ((-60, -60, 34), (-10, -10, 20), 40, V)})
