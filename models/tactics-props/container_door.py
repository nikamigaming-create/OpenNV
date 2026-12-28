"""One leaf of a freight container: corrugated sheet in a frame of channel, two lock bars with cams and handles, hinges on its left; smooth inside."""
from prop_kit import *
LOOK = globals().get('LOOK', 'blue')
UNIT[0] = 5.                                                                  # 1.5 x 3 x .25 m is 30 x 60 x 5
seed = dict(blue=0, brown=40, red=80)[LOOK]
with Node('leaf', (-14.6, 0, 30)):
    for x in (-13.9, 13.9):
        block((x, 0, 30), (.9, 1.1, 29.4), 'paint', .2, 1)
    for z in (1.6, 58.4):
        block((0, 0, z), (13.6, 1.1, 1.1), 'paint', .2, 1)
    # the pressed sheet: seven flat-bottomed waves
    n = 7
    w = 26. / n
    xs, ys = [], []
    for k in range(n):
        x = -13 + k * w
        for u, y in ((.06, -.75), (.42, -.75), (.56, .55), (.92, .55)):
            xs.append(x + u * w)
            ys.append(y)
    xs, ys = np.r_[-13.2, xs, 13.2], np.r_[-.75, ys, -.75]
    zs = np.linspace(2.4, 57.6, 12)
    pick = np.random.default_rng(seed + 3)
    dents = [(pick.uniform(-10, 10), pick.uniform(8, 50), pick.uniform(3, 7), pick.uniform(.3, .9)) for _ in range(5)]
    grid = np.array([[(x, y + sum(d * math.exp(-((x - a) ** 2 + (z - b) ** 2) / r ** 2) for a, b, r, d in dents), z) for x, y in zip(xs, ys)] for z in zs])
    m = len(xs)
    f = [(i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j) for i in range(len(zs) - 1) for j in range(m - 1)]
    run = np.r_[0, np.cumsum(np.hypot(np.diff(xs), np.diff(ys)))]
    put(grid.reshape(-1, 3), f, 'paint', 30, chart=[[(run[q % m], zs[q // m]) for q in g] for g in f])
    slab_ = At((0, .9, 30), BACK)
    with slab_:                                                               # smooth inside, two boards across
        slab([rounded(26.6, 56, .3, 2)], -.2, .2, 'inside', .05)
        for y in (-18, 0, 18):
            slab([rounded(26, 2.6, .4, 2, (0, y))], .1, .7, 'inside', .15)
            rivets([(x, y, .7) for x in np.linspace(-11.6, 11.6, 6)], (0, 0, 1), .3, 'bolt')
    for x in (3.0, 10.4):                                                     # lock bars
        tube([(x, -2.3, z) for z in np.linspace(.7, 59.3, 9)], .48, 'bar', 10)
        for z in (5, 17, 43, 55):
            block((x, -1.6, z), (1.25, .9, .75), 'bar', .2, 1)
            rivets([(x + s * .95, -2.45, z) for s in (-1, 1)], (0, -1, 0), .25, 'bolt')
        for z, s in ((1.3, -1), (58.7, 1)):
            block((x - .5, -2.3, z), (1.1, .75, .5), 'bar', .2, 1)
            block((x, -1.4, z + s * .4), (1.8, .45, .5), 'bar', .15, 1)
        h = 23.5 if x > 5 else 21.0                                           # its handle, hooked into a keeper
        pipe([(x, -2.6, h), (x - 1.2, -3.0, h), (x - 5.6, -3.0, h + .5), (x - 6.8, -2.8, h + .3)], .42, 'bar', 8, 1.0, 3)
        block((x, -2.6, h), (.7, .6, .9), 'bar', .2, 1)
        block((x - 5.4, -2.2, h - .6), (.6, 1.0, .9), 'bar', .2, 1)
        slab_ = At((x - 5.4, -3.1, h + 1.3), FRONT)
        with slab_:
            slab([rounded(1.7, 2.6, .5, 3), ring_(.4, 10, (0, .5))], -.15, .15, 'bar', .05)
    for z in (6, 22, 38, 54):                                                 # hinges
        with At((-14.6, -1.0, z)):
            lathe([(.62, -2), (.62, 2), (.35, 2.3), (.02, 2.35)], 'bar', 12, 35, True, False)
            block((1.6, 0, 0), (1.5, .32, 1.5), 'bar', .12, 1)
            rivets([(1.0, -.32, s * .8) for s in (-1, 1)] + [(2.4, -.32, s * .8) for s in (-1, 1)], (0, -1, 0), .28, 'bolt')
    for f_, y in ((FRONT, 1.05),):                                            # rubber all round
        for x in (-14.9, 14.9):
            block((x, .5, 30), (.18, .7, 29.2), 'rubber', .08, 1)
    with At((-6.6, -1.35, 46), FRONT):                                        # a plate of the maker, scratched blank
        slab([rounded(5.6, 3.4, .3, 2)], -.7, .2, 'bar', .08)
        rivets([(s * 2.4, t * 1.3, .2) for s in (-1, 1) for t in (-1, 1)], (0, 0, 1), .16, 'bolt')
LOOSE.add('leaf')
for clip, way in (('open', -95), ('open_in', 95)):                                # out over the hinge side, or into the container
    CLIPS[clip] = {'leaf': [(t * .8 / 6, (0, 0, 0), (0, 0, way * (t / 6) ** .8), 1) for t in range(7)]}
colour, share = dict(blue=('66727e', .42), brown=('77604a', .52), red=('8c3a2c', .40))[LOOK]
base = rusted(rgb(colour), share, 1 + seed, .8, .6, big=10., run=1.)


def paint(d):
    base(d)
    low = ramp(d.p[:, 2] + 5 * d.fuzz(6., 71 + seed, 4), 13, 3)
    d.lay(rgb('6b4a2a') * (.8 + .5 * (d.fuzz(1., 73, 3)[:, None] * .5 + .5)), low * .75, .9)
    s = ramp(np.abs(d.p[:, 0] - 5.5 + .5 * np.sin(d.p[:, 2])), 7, 5) * ramp(np.abs(d.p[:, 2] - 24), 3.2, 1.6) * d.scratches(3., 77 + seed, many=.7)
    d.lay(rgb('a09a90'), s * .8, .4, .6)


STUFF = dict(paint=paint, inside=rusted(rgb('55534c'), .45, 21 + seed, .9, .7, big=12.), bar=rusted(rgb('7a756c'), .45, 31 + seed, .7, .5, big=4., metal_=.5), bolt=rusted(rgb('8a857a'), .4, 41, .6, big=2.), rubber=rubber(seed=51))
finish('container_door_' + LOOK, STUFF, 2048, sight=(5., .9, .4), centre=False)
V = SIZE
photograph('container_door_' + LOOK, {'a': ((-60, -120, 70), (0, 0, 29), 32, V), 'b': ((60, 110, 60), (0, 0, 29), 34, V), 'n': ((-6, -34, 30), (4, 0, 24), 44, V)})
