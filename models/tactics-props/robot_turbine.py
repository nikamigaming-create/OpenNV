"""The robots' turbine: a long polished cylinder in a cradle of ribbed grey steel, blue lamps along it, a square hood leaning over its hot end."""
from prop_kit import *
UNIT[0] = 5.                                                                  # 5.5 x 1.75 x 2.75 m is 110 x 35 x 55
AX = upon((1., 0, 0))
# the cradle: a long trough, seen from its end
side = np.array([(-22, 0), (22, 0), (23, 1.2), (23, 7.6), (20.6, 10.4), (13.4, 11.6), (9.6, 9.6), (-9.6, 9.6), (-13.4, 11.6), (-20.6, 10.4), (-23, 7.6), (-23, 1.2)])
def trough(x0, x1, material, grow=0.):
    with At((0, 0, 0), RIGHT):
        slab([side * (1 + grow / 23, 1 + grow / 14)], x0, x1, material, .5)


trough(-52, -34, 'cradle', .5)
trough(-34.5, 14.5, 'dark', -1.0)
trough(14, 32, 'cradle', .5)
with At((0, 0, 0), RIGHT):
    slab([side * (.8, .9)], -54.6, -51.8, 'dark', .5)
for x in np.linspace(-31, 11, 13):                                            # round ribs along the middle of it
    with At((x, 0, 0), RIGHT):
        slab([side * (1 + (.2 if int(x) % 2 else 0) / 23, 1)], -1.0, 1.0, 'cradle', .5)
for f, sx in ((FRONT, 1), (BACK, -1)):
    with At((0, 0, 0), f):
        for x0, x1 in ((-51, -35), (15, 31)):                                 # louvres in the end blocks
            m = sx * (x0 + x1) / 2
            slab([rounded(13.4, 5.6, .6, 3, (m, 4.4))], 23.0, 23.9, 'plate', .2)
            for y in np.linspace(2.6, 6.2, 5):
                slab([rounded(11.6, .5, .2, 2, (m, y))], 23.7, 24.3, 'dark', .1)
            rivets([(m + s * 6.0, y, 23.9) for s in (-1, 1) for y in (2.4, 6.4)], (0, 0, 1), .35, 'bolt')
        pipe([(sx * -50, 11.8, 17.0), (sx * 30, 11.8, 17.0)], .75, 'pipe', 10)
        pipe([(sx * -34, 12.2, 14.4), (sx * 14, 12.2, 14.4)], .5, 'copper', 8)
        for x in (-42, -12, 20):                                              # blue lamps on little posts
            with At((sx * x, 12.0, 17.0), upon((0, 1, .1))):
                lathe([(1.5, 0), (1.5, 1.4), (1.1, 1.7), (1.0, 1.5)], 'plate', 16, 35, False, False)
                lathe([(1.0, 1.4), (.95, 2.2), (.55, 2.8), (.02, 2.95)], 'blue', 16, 60, False, False)
        for x in (-46, -38, 18, 27):                                          # big bolts
            with At((sx * x, 10.8, 18.6), upon((0, 1, .2))):
                lathe([(2.5, -.4), (2.5, .8), (2.1, 1.2), (1.9, 1.2), (1.9, 2.6), (1.5, 3.1), (.02, 3.2)], 'copper', 18, 35, False, False)
for x in (-40, -14, 13):                                                      # saddles under the cylinder
    with At((x, 0, 0), RIGHT):
        t = np.radians(np.linspace(205, 335, 15))
        slab([ccw(np.r_[[(-13.5, 9), (13.5, 9)], np.c_[np.cos(t) * 10.0, 22 + np.sin(t) * 10.0][::-1]])], -1.6, 1.6, 'dark', .3)
# the cylinder: stepped at its left end, a band round its middle, narrow before the hood
with At((0, 0, 22), AX):
    prof = [(.02, -53), (3.0, -52.8), (3.4, -52), (3.4, -49.6), (4.2, -49.4), (4.2, -47.4), (5.4, -47.2), (5.4, -44.8), (6.6, -44.4), (6.8, -41), (7.8, -40.6), (8.4, -39.6), (8.4, -25.4), (9.2, -24.8), (9.4, -23.8), (9.4, -9.4), (9.4, 4), (9.4, 14.4), (8.8, 15.2), (8.0, 15.4),
            (7.6, 16.4), (7.6, 27), (6.0, 27.6), (5.4, 28.4), (5.4, 31), (6.4, 31.4), (6.4, 33), (5.4, 33.4), (5.4, 37)]
    lathe(prof, 'bright', 52, 28, False, False)
    lathe([(9.3, -8.6), (10.4, -8.2), (10.6, -7.6), (10.6, 1.0), (10.4, 1.6), (9.3, 2.0)], 'copper', 52, 30, False, False)
    for z in (-6.8, .2):
        lathe([(10.55, z - .5), (11.0, z - .3), (11.0, z + .3), (10.55, z + .5)], 'dark', 52, 35, False, False)
    for k in range(16):
        q = k * np.pi / 8
        rivets([(10.6 * math.cos(q), 10.6 * math.sin(q), -3.3)], (math.cos(q), math.sin(q), 0), .5, 'bolt')
    for z in (-32, 9, 21.5):
        lathe([(7.4 if z > 15 else 8.3 if z < 0 else 9.3, z - .5), (8.0 if z > 15 else 8.75 if z < 0 else 9.8, z - .3), (8.0 if z > 15 else 8.75 if z < 0 else 9.8, z + .3), (7.4 if z > 15 else 8.3 if z < 0 else 9.3, z + .5)], 'plate', 52, 35, False, False)
# the hood: a square box that leans back, its mouth over the end of the cylinder
with At((36, 0, 19.6), turned(y=17) @ RIGHT):
    slab([rounded(29, 29, 2.6, 4)], -.5, 7.4, 'hood', .7)
    slab([rounded(31, 31, 3, 4), rounded(24.6, 24.6, 1.6, 4)], -2.4, .3, 'hood', .5)
    slab([rounded(24, 24, 1.6, 4)], -.8, -.2, 'dark', .2)
    slab([rounded(22, 22, 2, 4)], 7.2, 9.6, 'dark', .6)
    for y in np.linspace(-8, 8, 7):
        slab([rounded(18, 1.2, .5, 3, (0, y))], 9.4, 10.3, 'plate', .3)
    for s in (-1, 1):
        rivets([(s * 13.9, y, .3 - 2.7) for y in (-10, 0, 10)], (0, 0, -1), .5, 'bolt')
        rivets([(y, s * 13.9, .3 - 2.7) for y in (-10, 0, 10)], (0, 0, -1), .5, 'bolt')
        for y in (-9, -3, 3, 9):                                              # ribs over its top and sides
            block((s * 14.7, y, 3.4), (.45, .8, 3.0), 'copper', .2, 1)
            block((y, s * 14.7, 3.4), (.8, .45, 3.0), 'copper', .2, 1)
        pipe([(s * 6, 5, 9.4), (s * 6, 5, 13.2), (s * 6, -3, 14.6), (s * 6, -9, 12.4), (s * 6, -9, 9.0)], 1.5, 'pipe', 12, 3.0, 5)
for k, y in enumerate((-9, -6.4, -3.8, 4, 7)):                                # cables that hang out behind
    e = 50.5 + (k * 7 % 5)
    tube(curve([(42, y, 12), (47, y - 1, 10), (e, y - 2 + k, 4), (e + 1, y - 3 + k * 1.4, .7), (e - 5, y - 6 + k * 2, .6), (38, y - 4 + k, .8), (31, y * .8, 3)], 1.6), .5, ('cable', 'blue_wire', 'red_wire', 'cable', 'blue_wire')[k], 7)
trough(31.5, 45, 'dark', -4)
grey = rgb('85867d')
STUFF = dict(cradle=rusted(grey, .16, 1, .9, .5, big=11., run=.5, metal_=.55), dark=steel_of(rgb('3a3733'), 3, .5, .85, worn=2.), plate=steel_of(rgb('94938b'), 5, .38, .8, share=.06), bright=steel_of(rgb('b4aeab'), 7, .22, .55, big=12, plates=.03), pipe=steel_of(rgb('a5a09a'), 9, .28, .7),
             copper=steel_of(rgb('7c5040'), 11, .38, .8, share=.12), hood=steel_of(rgb('6e4c3c'), 13, .44, .85, rgb('8a5a34'), .22, 10), bolt=metal(rgb('8d857a'), .4, .7, 15), blue=glows(rgb('2c9cff'), 17), cable=rubber(seed=19), blue_wire=plastic(rgb('26425e'), .5, 21),
             red_wire=plastic(rgb('6a2a20'), .5, 23))
finish('robot_turbine', STUFF, 2048, sight=(8., .9, .4), centre=False)
V = SIZE
photograph('robot_turbine', {'a': ((-130, -170, 100), (0, 0, 14), 34, V), 'b': ((150, 120, 80), (0, 0, 14), 36, V), 'n': ((-6, -60, 46), (10, 0, 18), 46, V)})
