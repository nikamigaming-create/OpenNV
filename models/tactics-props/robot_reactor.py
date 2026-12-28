"""The robots' reactor: a polished dome with ribs and blue lamps, sunk in a square steel frame; round drums and hoses at its sides, eight tall needles round it."""
from prop_kit import *
UNIT[0] = 5.                                                                  # 3 x 3 x 3 m is 60
slab([rounded(60, 60, 1, 2), rounded(51, 51, .8, 2)], 0, 2.4, 'frame', .5)
slab([rounded(52, 52, .6, 2)], 0, .5, 'pit', .1)
for f in (FRONT, BACK, LEFT, RIGHT):
    with At((0, 0, 0), f):
        for x in np.linspace(-22, 22, 12):
            block((x, .95, 24.2), (.9, .5, 1.6), 'pit', .1, 0)
        rivets([(x, 1.2, 30) for x in np.linspace(-26, 26, 9)], (0, 0, 1), .45)
        slab([rounded(9, 1.4, .4, 2, (0, 1.2))], 29.8, 30.5, 'steel', .15)
for sx in (-1, 1):
    for sy in (-1, 1):
        block((sx * 27, sy * 27, 2.6), (3.0, 3.0, .7), 'steel', .3, 1)
        rivets([(sx * 27 + a, sy * 27 + b, 3.3) for a in (-2, 2) for b in (-2, 2)], (0, 0, 1), .42)
# dome: a skirt, a collar with a dark groove, the cap
dome = [(21.4, .4), (21.4, 2.0), (20.4, 2.8), (20.2, 4.6), (21.0, 5.2)]
dome += [(20.4 * math.cos(a), 5.2 + 7.0 * math.sin(a)) for a in np.linspace(.12, .62, 5)]
lathe(dome + [(17.0, 9.8), (17.4, 10.4), (17.4, 11.6), (16.6, 12.0)], 'dome', 64, 28, False, False)
lathe([(16.6, 11.9), (15.8, 12.1), (15.8, 13.0), (16.2, 13.2)], 'dark', 64, 28, False, False)
cap = [(16.6 * math.cos(a), 13.0 + 10.2 * math.sin(a)) for a in np.linspace(.0, 1.30, 12)]
lathe([(16.2, 13.0)] + cap + [(4.0, 23.2), (3.4, 24.2), (.02, 24.5)], 'dome', 64, 28, False, False)
for k in range(8):                                                            # ribs over the cap
    a = math.radians(k * 45 + 22.5)
    c, s = math.cos(a), math.sin(a)
    q = [(c * (r + .15), s * (r + .15), z + .15) for r, z in cap[:-1]]
    strap(q, 1.3, .7, 'steel', [(c * math.cos(t), s * math.cos(t), math.sin(t)) for t in np.linspace(.05, 1.25, len(q))])
    with At((c * 17.6, s * 17.6, 11.0), upon((c, s, .2))):
        lathe([(1.5, -.4), (1.5, .4), (1.0, .8), (.02, .8)], 'steel', 14, 35, False, False)
for k in range(4):                                                            # blue lamps in the collar
    a = math.radians(k * 90 + 45)
    c, s = math.cos(a), math.sin(a)
    with At((c * 17.8, s * 17.8, 13.2), upon((c, s, .5))):
        lathe([(2.0, -1), (2.0, .6), (1.6, .9), (1.4, .5)], 'steel', 18, 35, False, False)
        lathe([(1.45, .4), (1.2, 1.2), (.7, 1.7), (.02, 1.9)], 'lamp', 16, 60, False, False)
        for t in range(4):
            u = t * 1.571
            pipe([(math.cos(u) * 1.8, math.sin(u) * 1.8, .4), (math.cos(u) * 1.5, math.sin(u) * 1.5, 2.0), (0, 0, 2.6)], .2, 'steel', 5, .8, 3)
tube([(math.cos(t) * 19.4, math.sin(t) * 19.4, 9.2) for t in np.linspace(0, 2 * np.pi, 65)[:-1]], .55, 'copper', 7, closed=True)
for k in range(16):
    t = k * math.pi / 8 + .1
    block((math.cos(t) * 19.2, math.sin(t) * 19.2, 9.2), (.7, .4, .9), 'steel', .1, 0, turned(z=math.degrees(t)))
for k in range(4):                                                            # round drums at the sides, faces outward
    a = math.radians(k * 90)
    c, s = math.cos(a), math.sin(a)
    with At((c * 19.4, s * 19.4, 6.4), upon((c, s, .35))):
        lathe([(4.6, -2), (4.6, 1.6), (4.1, 2.2), (3.7, 1.8)], 'steel', 28, 35, False, False)
        lathe([(3.75, 1.5), (.02, 1.7)], 'mesh', 28, 35, False, False)
        for t in np.linspace(-2.8, 2.8, 7):
            block((t, 0, 1.85), (.16, math.sqrt(13.2 - t * t), .14), 'steel', .03, 0)
        lathe([(1.0, 1.6), (1.0, 2.2), (.02, 2.4)], 'steel', 14, 35, False, False)
for k in range(8):                                                            # hoses from the cap down into the pit
    a = math.radians(k * 45 + 22.5 + (9 if k % 2 else -9))
    b = a + (.42 if k % 2 else -.42)
    p = lambda r, z, t: (math.cos(t) * r, math.sin(t) * r, z)
    pipe([p(7.6, 22.0, a), p(10.6, 23.8, a), p(16.6, 19.6, (a + b) / 2), p(21.8, 12.4, b), p(23.4, 5.2, b), p(24.0, .6, b)], .95 if k % 2 else .7, 'hose', 9, 4, 5)
    with At(p(7.8, 21.6, a), upon((math.cos(a) * .3, math.sin(a) * .3, 1))):
        lathe([(1.5, 0), (1.5, 1.0), (1.1, 1.4)], 'steel', 14, 35, False, True)
for s in (-1, 1):                                                             # two lit hatches on the slope behind
    a = math.radians(90 + s * 33)
    c, w = math.cos(a), math.sin(a)
    with At((c * 14.6, w * 14.6, 18.0), upon((c * .75, w * .75, .8))):
        slab([rounded(6.6, 4.6, .8, 3), rounded(4.6, 2.6, .5, 3)], -.6, 1.6, 'steel', .3)
        slab([rounded(4.8, 2.8, .5, 3)], -.4, .7, 'lamp', .05)
for k in range(5):                                                            # a knot of pipes on top
    a = k * 1.257
    pipe([(math.cos(a) * 1.2, math.sin(a) * 1.2, 24), (math.cos(a) * 1.6, math.sin(a) * 1.6, 27.4), (math.cos(a) * 4.4, math.sin(a) * 4.4, 27.2), (math.cos(a) * 5.4, math.sin(a) * 5.4, 22.6)], .7, 'hose', 8, 1.6, 4)
tall = [60, 46, 52, 48, 57, 45, 54, 47]
for k, (x, y) in enumerate(((22.4, -22.4), (0, -25.0), (-22.4, -22.4), (-25.0, 0), (-22.4, 22.4), (0, 25.0), (22.4, 22.4), (25.0, 0))):      # needles
    with At((x, y, .4)):
        lathe([(2.4, 0), (2.4, 1.0), (1.8, 1.5), (1.5, 4.0), (.95, 5.2), (.85, 6.0), (.62, 6.2), (.42, tall[k] - 6), (.7, tall[k] - 5.6), (.7, tall[k] - 5.0), (.3, tall[k] - 4.6), (.10, tall[k] - .4)], 'needle', 10, 35, False, True)
        rivets([(math.cos(t) * 2.0, math.sin(t) * 2.0, 1.0) for t in np.arange(4) * 1.571 + .4], (0, 0, 1), .3)
rust = rgb('5a3525')
STUFF = dict(frame=steel_of(rgb('767a70'), 1, .42, .9, rust, .10, 9), pit=steel_of(rgb('352621'), 3, .5, 1., rust, .3, 6), dome=steel_of(rgb('a39a94'), 5, .20, .7, rgb('5a4a42'), .05, 9), steel=steel_of(rgb('8b8c86'), 7, .32, .8), dark=steel_of(rgb('26211f'), 9, .5, .9), copper=steel_of(rgb('8f6a4c'), 11, .34, .8), mesh=steel_of(rgb('4c4d4b'), 13, .6, .8), hose=steel_of(rgb('4a4b49'), 15, .42, .9), needle=steel_of(rgb('64665f'), 17, .38, .9, rust, .08, 4), lamp=glows(rgb('28b4ff'), 19, 0, 1.2), rivet=metal(rgb('a39e94'), .4, .7, 21))
finish('robot_reactor', STUFF, 2048, sight=(7., .9, .4), centre=False)
V = SIZE
photograph('robot_reactor', {'a': ((-110, -150, 110), (0, 0, 18), 34, V), 'n': ((-30, -58, 40), (0, 0, 12), 42, V)})
