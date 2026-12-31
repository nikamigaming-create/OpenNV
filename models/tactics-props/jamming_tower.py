"""The jamming tower: a rusty tracked foot, a leaning body with two drums at its sides, a square lattice dish held up behind on a frame, two rods, and a small vane that turns."""
from prop_kit import *
UNIT[0] = 5.                                                                  # 3 x 4 x 2.5 m is 60 x 80 x 50
at = lambda q, z: np.c_[q, np.full(len(q), z)]
oct_ = lambda w, d, c: np.array([(w - c, -d), (w, -d + c), (w, d - c), (w - c, d), (-w + c, d), (-w, d - c), (-w, -d + c), (-w + c, -d)], float)
# the foot between its tracks
loft([at(oct_(17, 18, 5), 1.6), at(oct_(18, 19, 5), 3), at(oct_(18, 19, 5), 11.4), at(oct_(16, 16.6, 5), 15.0), at(oct_(12.6, 13, 4.4), 17.6), at(oct_(10.6, 11, 3.6), 18.2)], 'hull', True, True, 30)
for s in (-1, 1):                                                             # tracks: a belt of plates round five wheels
    x = s * 19.4
    path = [(-19.6, 8.0), (-17.6, 3.4), (-13.0, 1.2), (13.0, 1.2), (17.6, 3.4), (19.6, 8.0), (18.2, 13.0), (12.6, 16.2), (-12.6, 16.2), (-18.2, 13.0)]
    line = curve([(0, y, z) for y, z in path], 1.0, True)
    girth = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[line, line[:1]], axis=0), axis=1))]
    m = 40
    spots = np.stack([np.interp(np.linspace(0, girth[-1], m + 1)[:-1], girth, np.r_[line[:, k], line[:1, k]]) for k in range(3)], 1)
    ways = np.roll(spots, -1, 0) - np.roll(spots, 1, 0)
    strap(line, 6.2, .8, 'rubber', np.cross((1., 0, 0), np.roll(line, -1, 0) - np.roll(line, 1, 0)), closed=True)
    PARTS[-1]['v'][:, 0] += x
    for q, w in zip(spots, ways):
        with At(q + (x, 0, 0), along=(1, 0, 0), up=np.cross(w, (1., 0, 0))):
            block((0, 0, .5), (3.7, .95, .45), 'track', .2, 1)
            block((0, 0, 1.05), (3.3, .28, .35), 'track', .12, 1)
    slab_y = np.array([(-17.6, 7.6), (-15.6, 3.8), (-12.4, 2.4), (12.4, 2.4), (15.6, 3.8), (17.6, 7.6), (16.4, 12), (12, 14.6), (-12, 14.6), (-16.4, 12)])
    with At((x, 0, 0), RIGHT):
        slab([slab_y], -2.4, 2.4, 'hull', .4)
        for y in (-13, -6.5, 0, 6.5, 13):
            with At((y, 6.0, s * 2.3), np.diag([1., 1, 1]) if s > 0 else turned(x=180)):
                lathe([(3.3, 0), (3.3, .7), (2.8, 1.0), (2.4, .5), (1.2, .5), (1.0, 1.2), (.02, 1.3)], 'wheel', 20, 35, False, False)
    # a hood over the track with ribs
    strap([(x, y, z) for y, z in ((-21.4, 11.0), (-19.6, 15.2), (-14, 18.6), (14, 18.6), (19.6, 15.2), (21.4, 11.0))], 8.4, .8, 'hood', [(0, -1, .3), (0, -.8, .7), (0, -.2, 1), (0, .2, 1), (0, .8, .7), (0, 1, .3)])
    for y in np.linspace(-13, 13, 9):
        block((x, y, 19.1), (4.0, .55, .35), 'grey', .2, 1)
    rivets([(x + s * 3.4, y, 19.0) for y in (-11.4, -4.9, 1.6, 8.1)], (0, 0, 1), .45, 'bolt')
for f in (FRONT, BACK):                                                       # steps and hooks at both ends, hatches between
    with At((0, 0, 0), f):
        for x in (-8.4, 0, 8.4):
            pipe([(x - 1.6, 9.6, 18.8), (x - 1.6, 9.6, 21), (x - 1.6, 5.4, 21.8), (x + 1.6, 5.4, 21.8), (x + 1.6, 9.6, 21), (x + 1.6, 9.6, 18.8)], .55, 'copper', 8, 1.2, 3)
        slab([rounded(22, 3.4, .8, 3, (0, 3.6))], 18.7, 19.8, 'hood', .3)
        for x in (-12, 12):
            strap([(x, 2.0, 18.9), (x, 11, 19.6), (x * .92, 15, 17.2), (x * .8, 17.6, 13.6)], 1.8, .8, 'copper', (0, .5, 1))
        for x in (-5.4, 5.4):
            slab([rounded(6.4, 4.0, .6, 3, (x, 7.6))], 18.7, 19.5, 'hull', .2)
        rivets([(x, y, 19.2) for x in (-9, 9) for y in (4, 11)], (0, 0, 1), .5, 'bolt')
# the turning ring and the leaning body
lathe([(9.6, 17.6), (9.8, 18.6), (9.0, 19.6), (8.2, 20.0), (8.0, 23.4), (8.8, 24.0), (8.8, 25.2), (8.0, 25.8)], 'copper', 36, 35, False, True)
for k in range(12):
    q = k * np.pi / 6
    nut((9.0 * math.cos(q), 9.0 * math.sin(q), 19.4), r=.6, high=.5, material='bolt')
LEAN = turned(x=-9)
with At((0, 0, 24.6), LEAN):
    r4 = lambda w, d, r=2.: rounded(w, d, r, 4)
    loft([at(r4(15, 14), 0), at(r4(17, 17), 3.6), at(r4(17.4, 18), 6), at(r4(16, 15.4), 21), at(r4(13, 12), 25.4), at(r4(10.6, 9.6), 26.6)], 'hull', True, True, 35)
    with At((0, -9.3, 12.8), FRONT @ turned(x=-5)):                           # a radiator of four ribs in front
        slab([rounded(15.4, 18.6, 1, 3)], -1.4, .8, 'hood', .4)
        for x in (-5.2, -1.75, 1.75, 5.2):
            loft([np.c_[rounded(w, h, min(w, h) * .45, 4) + (x, 0), np.full(20, z)] for w, h, z in ((2.7, 17, .6), (2.5, 16.6, 1.8), (1.5, 15.4, 2.7))], 'copper', False, True, 50)
        for s in (-1, 1):
            rivets([(s * 7.1, y, .8) for y in (-8, 0, 8)], (0, 0, 1), .45, 'bolt')
    with At((0, 8.9, 12), BACK @ turned(x=-5)):
        slab([rounded(12.4, 15, 1, 3)], -1.2, .8, 'hood', .3)
        for y in (-5, -2.5, 0, 2.5, 5):
            slab([rounded(9.4, 1.0, .4, 3, (0, y))], .7, 1.4, 'grey', .2)
        rivets([(s * 5.5, y, .8) for s in (-1, 1) for y in (-6.6, 6.6)], (0, 0, 1), .45, 'bolt')
    for s, z, y in ((-1, 9.4, -2.2), (1, 14.6, 1.2)):                         # the two drums
        with At((s * 8.2, y, z), upon((s, 0, 0))):
            lathe([(4.2, -1), (4.4, 1.0), (5.4, 1.4), (5.6, 2.2), (5.6, 10.6), (6.3, 11.0), (6.3, 12.6), (5.5, 13.0), (4.9, 13.2), (4.9, 14.6), (4.4, 15.4)], 'copper', 30, 35, False, False)
            lathe([(4.4, 15.4), (4.0, 14.6), (3.6, 16.2), (2.6, 17.4), (1.3, 18.0), (.02, 18.2)], 'cap', 30, 50, False, False)
            lathe([(5.0, 13.3), (5.2, 13.7), (5.0, 14.2)], 'grey', 30, 35, False, False)
            for k in range(10):
                q = k * np.pi / 5
                block((6.6 * math.cos(q), 6.6 * math.sin(q), 11.8), (.75, .6, .6), 'copper', .2, 1, turned(z=math.degrees(q)))
            for k in range(6):
                q = k * np.pi / 3 + .3
                block((5.7 * math.cos(q), 5.7 * math.sin(q), 6.2), (.3, .8, 3.6), 'hood', .15, 1, turned(z=math.degrees(q)))
        with At((s * 16.4, y, z + 5.4)):                                      # a rod on each
            lathe([(1.7, -.6), (1.5, .8), (1.0, 1.4), (.9, 4.6), (.5, 5.4), (.42, 14 if s < 0 else 22), (.18, 17 if s < 0 else 32), (.02, 17.2 if s < 0 else 32.2)], 'copper', 12, 35, False, False)
        if s > 0:
            with At((s * 12.0, y + 1, z + 5.2)):
                lathe([(1.2, -.4), (1.1, 1), (.5, 1.6), (.36, 14), (.14, 22), (.02, 22.1)], 'copper', 10, 35, False, False)
        pipe([(s * 12, y - 1, z - 5.2), (s * 12.4, y - 1, z - 8), (s * 9, y - 1, z - 9.4), (s * 6, y, z - 9.4)], .7, 'cable', 8, 2, 4)
    with At((0, -1.5, 26.4)):                                                 # the turret plate where the vane sits
        lathe([(4.8, 0), (4.8, 1.0), (4.2, 1.6), (2.4, 1.8), (2.0, 2.4)], 'copper', 24, 35, False, True)
        for k in range(8):
            q = k * np.pi / 4
            rivets([(4.0 * math.cos(q), 4.0 * math.sin(q), 1.6)], (0, 0, 1), .4, 'bolt')
    pipe([(3.4, 2.4, 26.2), (3.4, 2.4, 29), (5.6, 3.4, 29.6), (6.0, 3.6, 26)], .5, 'copper', 8, 1.6, 4)
top = np.array([0, 0, 24.6]) + LEAN @ (0, -1.5, 28.2)
with Node('vane', tuple(top)):                                                # a bar with slats, on a post of its own
    with At(top):
        lathe([(1.7, -.6), (1.7, 1), (1.4, 1.3), (1.4, 5.2), (2.0, 5.4), (2.0, 6.0), (.02, 6.1)], 'copper', 18, 35, False, False)
        with At((0, 0, 6.6), turned(z=-24)):
            block((0, 0, 0), (9.4, 1.9, .45), 'hood', .2, 1)
            for x in np.linspace(-8.2, 8.2, 12):
                block((x, 0, .6), (.42, 1.6, .3), 'grey', .12, 1)
            for y in (-2.0, 2.0):
                pipe([(-9.6, y, .1), (9.6, y, .1)], .42, 'copper', 8)
            for s in (-1, 1):
                block((s * 9.5, 0, 0), (.5, 2.2, .7), 'copper', .2, 1)
CLIPS['idle'] = {'vane': [(k * 1.6 / 8, (0, 0, 0), (0, 0, 45 * k), 1) for k in range(9)]}
LOOSE.add('vane')
# the dish: a square of lattice in a pipe frame, leaning back over two struts from the rear of the foot
D = np.array([-6., 9.5, 60.])
DISH = FRONT @ turned(x=-20)
for s in (-1, 1):
    a = np.array([0, 0, 24.6]) + LEAN @ (s * 5, 8.4, 16)
    strap(curve([a, a + (s * .4, 4.2, 5), D + DISH @ (s * 6, -12, -1.4)], 2.), 1.9, 1.7, 'copper', (0, 1, .1))
with At(D, DISH):
    W, H = 13.4, 16.
    pipe([(-W, -H, 0), (-W, H, 0)], .8, 'copper', 10)
    pipe([(W, -H, 0), (W, H, 0)], .8, 'copper', 10)
    for y in (-H, -4.6, H):
        pipe([(-W, y, 0), (W, y, 0)], .7, 'copper', 10)
    for x in (-W, W):
        for y in (-H, -4.6, H):
            lathe_at = At((x, y, 0), upon((0, 1, .02)))
            with lathe_at:
                lathe([(1.1, -1.5), (1.5, -1.1), (1.5, 1.1), (1.1, 1.5)], 'copper', 12, 35, True, True)
    pipe([(-W, H, 0), (-W, H + 2.0, 3.0), (W, H + 2.0, 3.0), (W, H, 0)], .55, 'copper', 8, 2.0, 4)
    n = 7
    for k in range(8):                                                        # slats across, bars up: crossed and riveted
        y = -H + 2.0 + k * (2 * H - 4) / 7
        with At((0, y, -.3), turned(x=28)):
            slab([rounded(2 * W - 1, 2.5, .3, 2)], -.16, .16, 'mesh', .05)
    for x in np.linspace(-W + 3.4, W - 3.4, 6):
        block((x, 0, -1.2), (.45, H - .3, .3), 'mesh', .12, 1)
        rivets([(x, -H + 2.0 + k * (2 * H - 4) / 7, .9) for k in range(8)], (0, 0, 1), .42, 'bolt')
    for x in np.linspace(-W + 3.4, W - 3.4, 5):                               # teats along the top
        with At((x, H + .4, 0), upon((0, 1, 0))):
            lathe([(.7, 0), (.7, 1.4), (.3, 2.0), (.02, 2.1)], 'grey', 8, 35, False, False)
    # feed arms: two pipes that run out below to a point
    for a, b in (((-W, -H, 0), (-W - 9, -H + 1.4, 8)), ((-W, -4.6, 0), (-W - 9, -H + 1.4, 8)), ((W, -H, 0), (-W - 9, -H + 1.4, 8)), ((-W, -4.6, 0), (0, -H, 4.5)), ((W, -4.6, 0), (0, -H, 4.5))):
        pipe([a, b], .45, 'copper', 8)
    with At((-W - 9, -H + 1.4, 8), upon((-.7, 0, .7))):
        lathe([(1.0, -1.4), (1.5, -.8), (1.5, .8), (1.0, 1.4), (.02, 1.5)], 'copper', 14, 35, True, False)
    pipe([(W + .1, -4.6, -.4), (W - .2, -10, -4), (W - 6, -14, -6)], .35, 'cable', 7)
R = lambda c, s, k, **q: rusted(rgb(c), s, k, .85, .5, big=q.pop('big', 9.), rust=rgb('7a4526'), light=rgb('a8693a'), dark=rgb('3a2215'), **q)
STUFF = dict(hull=R('5a4a36', .5, 1, big=12.), hood=R('6d5238', .55, 11), copper=R('8a5638', .5, 21, big=6., metal_=.5), cap=R('a87a48', .3, 31, big=5., metal_=.6), grey=R('6f7a72', .3, 41, big=5.), mesh=R('4c564e', .4, 51, big=7.), track=steel_of(rgb('4c443b'), 61, .5, .9, share=.3),
             rubber=rubber(seed=63), wheel=R('55483a', .5, 71, big=5.), bolt=rusted(rgb('8a7c68'), .45, 81, .6, big=2.5), cable=rubber(seed=91))
finish('jamming_tower', STUFF, 2048, sight=(8., .9, .4), centre=False)
V = SIZE
photograph('jamming_tower', {'a': ((-120, -160, 110), (0, 0, 38), 34, V), 'b': ((130, 130, 90), (0, 0, 38), 36, V), 'n': ((-50, -80, 60), (-4, 0, 46), 42, V)})
