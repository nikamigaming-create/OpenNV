"""A gatling gauss gun: four barrels of ribbed coils that turn round one shaft, a receiver in a white strap, a red wooden grip behind, a carrying handle and a striped cable."""
from gun_parts_kit import *
with Node('barrels', (30, 0, 2.0)):
    AX = At((0, 0, 2.0), upon((1, 0, 0)))
    with AX:
        lathe([(1.4, 24), (1.4, 92), (.02, 92.2)], 'steel', 14, 35, True, False)
        for k in range(4):
            a = k * math.pi / 2 + math.pi / 4
            with At((math.cos(a) * 4.0, math.sin(a) * 4.0, 0)):
                p = [(1.3, 25)]
                for j in range(13):
                    z = 26.5 + j * 4.3
                    p += [(1.3, z), (2.55, z + .5), (2.75, z + 1.2), (2.75, z + 2.0), (2.55, z + 2.7), (1.3, z + 3.1)]
                lathe(p + [(1.3, 84), (1.7, 84.3), (1.7, 91.4), (1.45, 91.8), (1.0, 91.8), (.95, 90), (.02, 89)], 'coil', 16, 35, False, False)
                for j in range(12):
                    lathe([(1.32, 29.9 + j * 4.3), (1.75, 30.0 + j * 4.3), (1.75, 30.5 + j * 4.3), (1.32, 30.6 + j * 4.3)], 'copper', 12, 40, False, False)
        for z, r in ((25.4, 7.4), (54, 5.2), (85.4, 7.2), (89.0, 6.8)):         # discs that hold them
            lathe([(.02, z - .7), (r - .4, z - .7), (r, z - .4), (r, z + .4), (r - .4, z + .7), (.02, z + .7)], 'dark', 32, 30, False, False)
            if r > 6:
                rivets([(math.cos(t) * (r - 1.0), math.sin(t) * (r - 1.0), z + .7) for t in np.arange(8) * .785], (0, 0, 1), .4, 'steel')
        for k in range(4):                                                    # prongs in front between the barrels
            a = k * math.pi / 2
            tube([(math.cos(a) * 4.6, math.sin(a) * 4.6, 89), (math.cos(a) * 4.4, math.sin(a) * 4.4, 95.6)], .38, 'steel', 8)
with At((0, 0, 2.0), upon((1, 0, 0))):                                        # receiver drums
    lathe([(4.0, -7.0), (6.2, -6.4), (6.9, -5.4), (6.9, 2.2), (6.4, 2.8), (6.4, 4.0), (7.6, 4.6), (7.8, 5.4), (7.8, 12), (7.4, 12.6), (6.6, 12.8), (6.6, 15.0), (8.0, 15.4), (8.2, 16.2), (8.2, 22.6), (7.8, 23.4), (6.0, 23.8)], 'dark', 40, 28, True, True)
    lathe([(6.9, -3.2), (7.25, -3.0), (7.25, -1.6), (6.9, -1.4)], 'white', 40, 40, False, False)
    lathe([(8.2, 18), (8.6, 18.2), (8.6, 20.6), (8.2, 20.8)], 'pale', 40, 40, False, False)
    for k in range(4):                                                        # white straps along and round it
        a = k * math.pi / 2
        c, s = math.cos(a), math.sin(a)
        strap([(c * 4.4, s * 4.4, -7.1), (c * 6.6, s * 6.6, -6.4), (c * 7.15, s * 7.15, -5), (c * 7.15, s * 7.15, 2.0)], 1.3, .26, 'white', [(c * .3, s * .3, -1), (c, s, -1), (c, s, 0), (c, s, 0)])
    for k in range(12):
        a = k * math.pi / 6
        block((math.cos(a) * 7.8, math.sin(a) * 7.8, 8.7), (.35, .7, 2.6), 'pale', .12, 0, turned(z=math.degrees(a)))
body([(-5.8, 1.6, 2.0, 2.6, .8), (-9.0, .6, 1.8, 2.8, .9), (-13.6, -1.6, 1.7, 3.2, 1.0), (-18.6, -5.4, 1.75, 3.0, 1.1), (-20.6, -7.4, 1.5, 2.2, 1.0)], 'wood')   # the red grip behind, the hand holds it
q = bent([(3.0, 0, 9.0), (4.6, 0, 16.4), (17.4, 0, 16.4), (18.4, 0, 9.6)], 1.6, 4)
tube(q, .8, 'steel', 9)
along(6.6, 16.4, [(1.0, 0), (1.25, .2), (1.25, 8.4), (1.0, 8.6)], 'grip', 16)
for x in (3.4, 18.2):
    block((x, 0, 9.4), (1.1, 1.0, .8), 'steel', .25, 1)
block((10, 0, -6.6), (6.0, 2.2, 1.8), 'dark', .4, 2)                           # a battery hangs below
block((10, 0, -9.6), (4.8, 1.9, 1.8), 'pale', .3, 2)
for x in (6.8, 10, 13.2):
    with At((x, 0, -11.3), upon((0, 0, -1))):
        lathe([(.8, 0), (.8, .5), (.5, .8), (.02, .8)], 'copper', 12, 40, False, False)
for s in (-1, 1):                                                             # the striped cable swings under it
    pipe([(-1.0, s * 6.2, 1.4), (-1.4, s * 7.8, -3.4), (4.0, s * 7.4, -12.0), (14.0, s * 7.0, -13.4), (21.0, s * 7.2, -8.0), (20.4, s * 7.4, -1.4)], .62, 'cable', 10, 4, 6)
    with At((20.4, s * 7.8, -.8), upon((0, s, 0))):
        lathe([(1.2, -1), (1.2, .6), (.8, .9), (.02, .9)], 'copper', 14, 40, False, False)
trigger(-3.2, -4.2)
guard(-5.6, -.8, -4.0, -7.6)


def cable(d):
    d.c[:], d.r[:] = rgb('9a8f2a'), .5
    n = np.floor(d.p[:, 0] / 1.35 + d.p[:, 2] / 1.35 * .6).astype(int) % 3
    d.c[n == 0] = rgb('2f6a2c')
    d.c[n == 1] = rgb('8f2a1c')
    dirt(d, .6, seed=3)


STUFF = dict(coil=metal(rgb('7b7c79'), .32, .8, 1, .9), copper=metal(rgb('a06a40'), .32, .7, 3), steel=metal(rgb('4f5052'), .34, .8, 5), dark=metal(rgb('2c2b2a'), .40, .8, 7, 1.), pale=metal(rgb('8d8c85'), .34, .8, 9), white=painted(rgb('c4c4ba'), seed=11), wood=painted(rgb('8a2a18'), seed=13, gloss=.35), grip=rubber(seed=15), cable=cable)
finish('coil_gatling', STUFF, 2048, sight=(3., .7, .3), lower=False, centre=False)
photograph('coil_gatling', {'a': ((0, -180, 60), (36, 0, 0), 40, SIZE), 'n': ((10, -62, 28), (10, 0, 0), 44, SIZE)})
