"""The great gate of the robots: two leaves of dark steel with teeth above and below and a round lock that turns, then goes with them."""
from prop_kit import *
UNIT[0] = 5.                                                                  # 6 x 3 x .5 m is 120 x 60 x 10
MID = 30.
pick = np.random.default_rng(3)
HIGH = pick.uniform(6.5, 13, 9)


def face(sx, front):
    """What one side of a leaf shows. Drawn for the right leaf, x from the middle outward."""
    def pts(q):
        q = np.asarray(q, float) * (sx, 1)
        return q
    arc = lambda r, a0, a1, n: np.c_[np.sqrt(np.maximum(r * r - 0, 0)) * np.cos(np.radians(np.linspace(a0, a1, n))), MID + r * np.sin(np.radians(np.linspace(a0, a1, n)))]
    # the rails and stiles that stand out before the panel
    slab([pts([(3.4, 55.6), (59.6, 55.6), (59.6, 59.6), (3.4, 59.6)])], 2.2, 4.6, 'rail', .35)
    slab([pts([(3.4, .4), (59.6, .4), (59.6, 3.4), (3.4, 3.4)])], 2.2, 4.6, 'rail', .35)
    slab([pts([(57.0, 3.2), (59.6, 3.2), (59.6, 55.8), (57.0, 55.8)])], 2.2, 3.9, 'rail', .3)
    pipe([(sx * 3.4, 55.0, 3.6), (sx * 57, 55.0, 3.6)], .45, 'bright', 8)
    pipe([(sx * 3.4, 4.0, 3.6), (sx * 57, 4.0, 3.6)], .45, 'bright', 8)
    # the raised panel with a round bite where the lock sits
    r, x0 = 17.2, 6.0
    a = math.degrees(math.asin(15.0 / r))
    bite = arc(r, -a, a, 19)
    panel = np.r_[[(x0, 15.0), (54, 15.0), (54, 45.0), (x0, 45.0)], bite[::-1]]
    slab([pts(panel)], 2.2, 3.3, 'panel', .35)
    inner = np.r_[[(22, 18.5), (50.5, 18.5), (50.5, 41.5), (22, 41.5)]]
    slab([pts(inner)], 3.2, 3.7, 'panel', .25)
    for u, v in ((23.4, 20), (49, 20), (49, 40), (23.4, 40), (36, 20), (36, 40)):
        rivets([(sx * u, v, 3.7)], (0, 0, 1), .45)
    # ridges round the lock
    for rad, thick in ((16.6, .62), (14.6, .85), (12.6, .55)):
        b = math.degrees(math.acos(min(1, 3.6 / rad)))
        q = arc(rad, -b, b, 25)
        tube(np.c_[pts(q), np.full(25, 3.0)], thick, 'rail' if thick > .8 else 'bright', 8)
    # teeth: claws hanging from above, threaded spikes standing below
    for k in range(9):
        x = 8.2 + k * 5.75
        with At((sx * x, 55.4, 3.6)):
            lathe_y = [(1.15, 0), (1.25, -1.0), (1.15, -3.6), (.80, -6.0), (.30, -7.7), (.02, -8.0)]
            loft([np.c_[ring_(1, 8)[:, 0] * w, np.full(8, y), ring_(1, 8)[:, 1] * w * .85 - .1] for w, y in lathe_y], 'tooth', False, False, 50)
            block((0, .2, .1), (1.7, .5, 1.3), 'rail', .05, 0)
        with At((sx * x, 3.4, 3.7)):
            h, y, prof = HIGH[k], 0., [(1.05, 0), (1.05, .5)]
            while y < h - 2.2:
                prof += [(.62, y + .55), (.95, y + 1.05)]
                y += 1.2
            prof += [(.60, y + .7), (.35, h - .5), (.02, h)]
            loft([np.c_[ring_(1, 7)[:, 0] * w, np.full(7, v), ring_(1, 7)[:, 1] * w] for w, v in prof], 'tooth', False, False, 65)
            block((0, .1, 0), (1.5, .5, 1.3), 'rail', .05, 0)
    for x in (13, 30, 47):
        rivets([(sx * x, y, 4.6) for y in (57.6, 1.9)], (0, 0, 1), .55)
    rivets([(sx * 58.3, y, 3.9) for y in np.linspace(8, 51, 7)], (0, 0, 1), .45)


for name, sx in (('left', -1), ('right', 1)):
    with Node(name):
        block((sx * 30.0, 0, 30.0), (29.9, 2.4, 29.9), 'back', .4, 1)
        # the stile at the middle: three upright bars that meet those of the other leaf, cut out for the lock
        for lo, hi in ((.4, 19.6), (40.4, 59.6)):
            block((sx * 1.88, 0, (lo + hi) / 2), (1.88, 4.2, (hi - lo) / 2), 'rail', .4, 1)
            if sx < 0:                                                        # a tongue that reaches into the other leaf
                block((0, 0, (lo + hi) / 2), (.8, 1.6, (hi - lo) / 2 - .2), 'rail', .05, 0)
            for y in (-4.3, 4.3):
                pipe([(sx * 1.1, y, lo + .3), (sx * 1.1, y, hi - .3)], .45, 'bright', 8)
                pipe([(sx * 2.8, y, lo + .3), (sx * 2.8, y, hi - .3)], .45, 'bright', 8)
        for f, s in ((FRONT, 1), (BACK, -1)):
            with At((0, 0, 0), f):
                face(sx * s, s > 0)
        block((sx * 30, 0, 59.3), (29.9, 5.0, .7), 'rail', .3, 1)
# the lock: a ring and a ball, each cut along the line where the leaves meet
for name, sx in (('lock_left', -1), ('lock_right', 1)):
    with Node(name, (0, 0, MID)):
        for f, s in ((FRONT, 1), (BACK, -1)):
            with At((0, 0, MID), f):
                t = np.radians(np.linspace(-90, 90, 19)) if sx * s > 0 else np.radians(np.linspace(90, 270, 19))
                arc = lambda r, z: np.c_[np.cos(t) * r, np.sin(t) * r, np.full(19, z)]
                for r, w, m in ((10.6, 1.1, 'bright'), (8.9, .8, 'rail')):
                    tube(arc(r, 4.6), w, m, 10)
                strap(arc(9.8, 3.5), 3.8, 1.6, 'rail', (0, 0, 1))
                for q in arc(9.8, 5.0)[2::5]:
                    rivets([q], (0, 0, 1), .42)
                # half of the ball
                a = np.radians(np.linspace(0, 90, 7))
                rows = [np.c_[np.cos(t) * 6.6 * math.cos(b), np.sin(t) * 6.6 * math.cos(b), np.full(19, 2.4 + 5.2 * math.sin(b))] for b in a[:-1]] + [np.c_[np.cos(t) * .05, np.sin(t) * .05, np.full(19, 7.6)]]
                loft(rows, 'ball', False, False, 60, around=False)
                q = PARTS[-1]
                f0 = q['v'][list(q['f'][30])]
                mid = FRAME[-1][0] + FRAME[-1][1] @ np.array([0, 0, 1.])
                if np.cross(f0[1] - f0[0], f0[2] - f0[0]) @ (f0.mean(0) - mid) < 0:
                    q['f'], q['chart'] = [g[::-1] for g in q['f']], [c[::-1] for c in q['chart']]
                # the claw that holds the other half: above on one, below on the other
                up = 1 if sx > 0 else -1
                with At((0, 0, 0), turned(z=(28 if s > 0 else -28))):
                    b = np.radians(np.linspace(35, 145, 15)) * up
                    strap(np.c_[np.cos(b) * 6.4, np.sin(b) * 6.4, 5.4 - .02 * np.abs(np.degrees(b) * up - 90)], 2.6, 1.5, 'bright', (0, 0, 1))
                    block((0, up * 7.6, 4.8), (1.8, 1.6, 1.3), 'bright', .4, 2)
                    rivets([(0, up * 7.6, 6.1)], (0, 0, 1), .7)
                with At((sx * s * 2.6, up * 1.2, 7.0), turned(y=sx * s * 22)):
                    lathe([(1.7, -.4), (1.7, .35), (1.35, .6), (1.0, .6), (.8, .2), (.02, .15)], 'bright', 18, 35, False, False)
        # the cut faces, seen when it opens
        slab_ = np.c_[np.cos(np.radians(np.linspace(0, 360, 33)[:-1])) * 6.5, np.sin(np.radians(np.linspace(0, 360, 33)[:-1])) * 6.5]
        with At((0, 0, MID), RIGHT if sx > 0 else LEFT):
            slab([np.clip(slab_, -7.0, 7.0) * (1.1, .98)], 0 if sx < 0 else 0, .8, 'rail', .1)
            for y in (-3.2, 3.2):
                lathe([(1.6, 0), (1.6, .9), (1.2, 1.1), (.02, 1.1)], 'bright', 12, 35, False, False)
CLIPS['open'] = {}
for name, sx in (('left', -1), ('right', 1)):                                 # the lock turns once, then all of it parts
    CLIPS['open'][name] = [(0, (0, 0, 0), (0, 0, 0), 1), (.9, (0, 0, 0), (0, 0, 0), 1), (2.2, (sx * 55, 0, 0), (0, 0, 0), 1)]
    CLIPS['open']['lock_' + name] = [(k * .2, (0, 0, 0), (0, 90 * k, 0), 1) for k in range(5)] + [(.9, (0, 0, 0), (0, 360, 0), 1), (2.2, (sx * 55, 0, 0), (0, 360, 0), 1)]
LOOSE.update(('left', 'right', 'lock_left', 'lock_right'))
rust = rgb('5a3520')
STUFF = dict(back=steel_of(rgb('544b3a'), 1, .5, .9, rust, .16, 14), panel=steel_of(rgb('54483a'), 3, .46, .9, rust, .18, 14), rail=steel_of(rgb('6b634b'), 5, .42, .85, rust, .12, 12), bright=steel_of(rgb('aaa595'), 7, .28, .6, plates=.06),
             tooth=steel_of(rgb('c2beb0'), 9, .30, .7, rust, .05, 5), ball=steel_of(rgb('9a968c'), 11, .24, .6, big=5), rivet=metal(rgb('8d857a'), .4, .7, 13))
finish('great_gate', STUFF, 2048, sight=(9., .9, .4), centre=False)
V = SIZE
photograph('great_gate', {'a': ((-90, -190, 90), (0, 0, 28), 34, V), 'b': ((100, 170, 70), (0, 0, 28), 36, V), 'c': ((0, -210, 32), (0, 0, 30), 33, V), 'n': ((-16, -48, 40), (0, 0, 31), 42, V)})
for name, sx in (('left', -1), ('right', 1), ('lock_left', -1), ('lock_right', 1)):
    bpy.data.objects[name].location.x += sx * .9
photograph('great_gate', {'o': ((-60, -170, 80), (0, 0, 30), 36, V)})
