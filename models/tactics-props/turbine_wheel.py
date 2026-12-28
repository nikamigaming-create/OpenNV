"""Half of an old turbine: a rusted wheel that stands up out of a square pit, ribs over its rim, blades in its face, a shaft with a bearing in front."""
from prop_kit import *
UNIT[0] = 10.                                                                 # 5 x 1.75.. x 4.5 m is 50 x 45; it rises 30 out of the floor
pick = np.random.default_rng(6)
slab([rounded(50, 45, .8, 2), rounded(43, 38, .5, 2)], 0, 1.4, 'frame', .35)
slab([rounded(44, 39, .5, 2)], 0, .3, 'pit', .05)
for f, w, d in ((FRONT, 50, 22.5), (BACK, 50, 22.5), (LEFT, 45, 25), (RIGHT, 45, 25)):
    with At((0, 0, 0), f):
        for x in np.linspace(-w / 2 + 3, w / 2 - 3, 12):
            slab([rounded(1.8, 1.4, .3, 2, (x, 0))], 0, 0, 'pit', 0) if False else None
        rivets([(x, .7, d) for x in np.linspace(-w / 2 + 2, w / 2 - 2, 10)], (0, 0, 1), .35)
for s in (-1, 1):
    for k in range(9):                                                        # slots along the frame
        block((s * 23.2, -17 + k * 4.25, 1.45), (.7, 1.3, .12), 'pit', .04, 0)
        block((-18 + k * 4.5, s * 20.7, 1.45), (1.3, .7, .12), 'pit', .04, 0)
R = 28.0
Z0 = 1.0                                                                      # its middle lies near the floor: we see the upper half
ALONG = np.stack([(1., 0, 0), (0, 0, 1.), (0, -1., 0)], 1)                    # local z to the front
arc = np.linspace(0, math.pi, 49)


def half(profile, material, crease=30, a=arc):
    """A half turn of a profile (radius, forward) about the shaft, standing on the floor."""
    rows = [np.c_[np.cos(a) * r, np.full(len(a), y), np.sin(a) * r + Z0] * (1, -1, 1) for r, y in profile]
    loft(rows, material, False, False, crease, around=False)


# the drum: two shells with a groove between them, drawn as a closed skin so that it is right from inside too
half([(22.5, -13), (25.4, -13), (26.4, -11.4), (27.4, -5), (28.0, -1.0), (28.0, -.6), (27.0, -.4), (27.0, .4), (28.0, .6), (28.0, 1.2), (26.8, 6), (24.8, 9.0), (22.6, 9.4), (22.6, 8.2), (24, 7.8), (26, 5.2), (27.0, 0), (26.4, -5), (24.4, -11.8), (22.5, -12.2), (22.5, -13)], 'rust')
half([(22.4, -12.8), (12, -13.4), (4, -13.6), (4, -12.6), (12, -12.4), (22.4, -11.8)], 'rust')           # its back wall
for k in range(25):                                                           # ribs over the rim
    a = math.radians(4 + k * 172 / 24)
    c, s = math.cos(a), math.sin(a)
    q = [(c * (r + .25), -y, s * (r + .25) + Z0) for r, y in ((27.2, 2.2), (26.0, 6.2), (24.6, 9.2), (22.0, 10.0))]
    strap(q, 1.5, .8, 'rust', [(c, -t, s) for t in (.1, .3, .8, 1.4)])
    if k % 2 == 0:
        q = [(c * (r + .2), -y, s * (r + .2) + Z0) for r, y in ((27.6, -2), (27.0, -6.4), (26.0, -11.2))]
        strap(q, 1.1, .6, 'rust', [(c, 0, s)] * 3)
half([(21.6, 9.0), (22.8, 9.0), (22.8, 10.6), (21.6, 10.6), (21.6, 9.0)], 'dark')
half([(11.0, 10.4), (12.6, 10.4), (13.0, 11.0), (12.6, 12.0), (11.0, 12.0), (11.0, 10.4)], 'dark')
gone = {5, 6, 11, 17}
for k in range(26):                                                           # blades between the two rings, some missing
    if k in gone:
        continue
    a = math.radians(3.5 + k * 173 / 25)
    bend = pick.uniform(-.05, .05) + (.35 if k in (7, 18) else 0)
    rows = []
    for u in np.linspace(0, 1, 6):
        r = 12.2 + 10.2 * u
        w, t = 1.05 + 1.25 * u, .55 - .25 * u
        rad, tan = np.array([math.cos(a), 0, math.sin(a)]), np.array([-math.sin(a), 0, math.cos(a)])
        out = np.array([0, -1., 0])
        d = tan * math.cos(t + bend) + out * math.sin(t + bend)
        nn = np.cross(rad, d)
        c = rad * r + (0, -10.6 + .5 * u, Z0) + out * bend * 3 * u
        rows.append(np.array([c - d * w, c + nn * .32, c + d * w, c - nn * .05]))
    loft(rows, 'blade', True, True, 40)
half([(12.0, 7.6), (4.4, 8.6), (4.4, 7.4), (12, 6.4), (12.0, 7.6)], 'dark')
for k in range(9):                                                            # fins that lead to the hub
    a = math.radians(10 + k * 20)
    c, s = math.cos(a), math.sin(a)
    strap([(c * 12, -11.6, s * 12 + Z0), (c * 9.0, -13.8, s * 9.0 + Z0), (c * 5.4, -14.6, s * 5.4 + Z0)], .9, 1.4, 'rust', [(c, -.6, s)] * 3)
with At((0, 0, Z0 + .8), ALONG):                                              # shaft, hub, bearing
    lathe([(4.4, 7), (6.2, 8), (6.4, 12.4), (5.6, 14.4), (4.2, 15.2), (4.2, 16.4), (3.4, 16.8), (2.7, 17.2), (2.7, 25.4), (3.4, 25.8), (3.4, 27.2), (2.0, 27.6), (.02, 27.7)], 'rust', 32, 30, False, False)
    rivets([(math.cos(t) * 5.0, math.sin(t) * 5.0, 14.8) for t in np.arange(10) * .628], (0, 0, 1), .5)
    for z in (18.4, 24.4):
        lathe([(2.7, z - .5), (3.2, z - .3), (3.2, z + .3), (2.7, z + .5)], 'dark', 24, 35, False, False)
with At((0, -21.6, 0)):
    for s in (-1, 1):
        loft([np.c_[rounded(3.0, 5.4, .5, 2, (s * 4.2, 0)), np.full(12, 0.)], np.c_[rounded(2.6, 4.8, .5, 2, (s * 3.9, 0)), np.full(12, 4.6)]], 'rust', True, True, 30)
        block((s * 4.8, 0, .5), (2.4, 3.6, .5), 'dark', .15, 1)
        rivets([(s * 5.8, y, 1.0) for y in (-2.4, 2.4)], (0, 0, 1), .5)
    a = np.linspace(0, math.pi, 15)
    q = np.r_[np.c_[np.cos(a) * 5.2, np.sin(a) * 4.6 + 1.8], np.c_[np.cos(a[::-1]) * 2.8, np.sin(a[::-1]) * 2.8 + 1.8]]
    with At((0, 0, 0), FRONT):
        slab([q], -2.3, 2.3, 'rust', .35, crease=30)
    with At((0, 0, 6.2)):                                                     # an oiler on the bearing
        lathe([(1.5, 0), (1.5, .8), (1.0, 1.1), (1.0, 2.0), (1.5, 2.3), (1.5, 4.4), (1.1, 4.8), (.5, 5.2), (.5, 5.9), (.02, 6.0)], 'red', 18, 35, False, False)
    pipe([(1.0, 0, 8.0), (4.6, 0, 8.4), (7.4, 0, 7.4), (8.0, 0, .6)], .5, 'dark', 8, 2, 4)
for s, a in ((-1, 2.55), (1, .6)):                                            # torn plates that hang from the shell
    c, w = math.cos(a), math.sin(a)
    strap([(c * 24, -10.2, w * 24 + Z0), (c * 19, -12.6, w * 19 + Z0), (c * 15.6, -13.6, w * 15.6 + Z0 - .8)], 3.4, .25, 'rust', [(c, -1, w)] * 3)
for _ in range(26):                                                           # flakes and scraps in the pit
    a = pick.uniform(0, 6.28)
    r = pick.uniform(8, 20)
    x, y = np.clip(math.cos(a) * r * 1.2, -20.5, 20.5), np.clip(math.sin(a) * r, -18, 18)
    if abs(x) < 7 and y < -14:
        continue
    block((x, y, .5), (pick.uniform(.4, 1.5), pick.uniform(.3, 1.1), pick.uniform(.08, .2)), 'rust', .04, 0, turned(pick.uniform(-25, 25), pick.uniform(-25, 25), pick.uniform(0, 180)))
deep, orange, light = rgb('38180e'), rgb('74331a'), rgb('a3552b')
STUFF = dict(rust=rusted(rgb('6d655c'), .82, 1, .8, .55, deep, orange, light, 7., .8), blade=rusted(rgb('77706a'), .55, 21, .8, .45, deep, orange, light, 5., .6, .5), dark=rusted(rgb('47413c'), .55, 31, .9, .5, deep, orange, light, 5.), frame=rusted(rgb('6f675b'), .62, 41, .9, .6, deep, orange, light, 6.), pit=rusted(rgb('2c2723'), .4, 51, 1., .8), red=rusted(rgb('9a2a1a'), .3, 61, .6, .4, big=3.), rivet=rusted(rgb('7a6e62'), .6, 71, .6, big=2.))
finish('turbine_wheel', STUFF, 2048, sight=(6., .9, .4), centre=False)
V = SIZE
photograph('turbine_wheel', {'a': ((-90, -120, 80), (0, 0, 12), 34, V), 'n': ((-24, -62, 34), (0, -6, 12), 42, V), 'b': ((60, 110, 70), (0, 0, 12), 36, V)})
