"""Dead towers and streets for the backdrops: frames of piers and beams that broke off along a wound, floors that hang out
of them, heaps at their feet. Built from few faces, for things that stand far away."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from setkit import *                                                          # noqa: E402,F403

DICE = [dice(5)]


def slab_box(p, material, tone=1.):
    """Eight corners: four below counter-clockwise, four above."""
    STONES['GRIME'] = tone
    PARTS.append((np.asarray(p, float), [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], material, 20, tone))
    STONES['GRIME'] = 1.


def cuboid(low, high, material, tone=1., jag=None):
    a, b = np.asarray(low, float), np.asarray(high, float)
    p = np.array([(x, y, z) for z in (a[2], b[2]) for x, y in ((a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1]))])
    if jag is not None:
        p = p + jag
    slab_box(p, material, tone)


def bites(cuts, holes=(), jag=3., lump=9., seed=0.):
    """A wound: planes it was cut off along (a height, how it falls along x and y) and round holes. Above nought is what stands."""
    def d(p):
        p = np.asarray(p, float)
        out = np.full(p.shape[:-1], 99.)
        for h, sx, sy in cuts:
            out = np.minimum(out, (h + p[..., 0] * sx + p[..., 1] * sy - p[..., 2]) / math.sqrt(1 + sx * sx + sy * sy))
        for c, r in holes:
            q = (p - np.asarray(c, float)) / np.asarray(r, float)
            out = np.minimum(out, (np.sqrt((q * q).sum(-1)) - 1) * min(r))
        return out + jag * rough(p, lump, 3, seed)
    return d


def runs(values, places):
    """The stretches where a row of values stays above nought, with their exact ends."""
    out, start = [], None
    for i, v in enumerate(values):
        if v > 0 and start is None:
            start = places[i] if i == 0 else places[i - 1] + (places[i] - places[i - 1]) * (-values[i - 1]) / (v - values[i - 1])
            whole_a = i == 0
        if v <= 0 and start is not None:
            end = places[i - 1] + (places[i] - places[i - 1]) * values[i - 1] / (values[i - 1] - v)
            out.append((start, end, whole_a, False))
            start = None
    if start is not None:
        out.append((start, places[-1], whole_a, True))
    return out


def tower(at, half, storeys, d, turn=0., bay=3.4, storey=3.6, material='stone', trim='stone_pale', level=1, tiers=None, glazed=.10, base=0., steel=True, low_wall=1.05, roof=True):
    """A gutted building. d is its wound in its own directions: x and y from its middle, z from its foot. Tiers: for a height
    share, how much narrower it is above. Level 0 is near, 2 far."""
    pick = DICE[0]
    m = turned(z=turn)
    mark = len(PARTS)
    tiers = tiers or [(0., 1.)]
    high = storeys * storey
    hx, hy = half
    pier, deep = .85 if level < 2 else 1.1, .55
    for t, (share, narrow) in enumerate(tiers):
        z0, z1 = round(share * storeys) * storey, round((tiers[t + 1][0] if t + 1 < len(tiers) else 1.) * storeys) * storey
        ax, ay = hx * narrow, hy * narrow
        for s, (o, a, n, long, wide) in enumerate((((-ax, -ay), (1, 0), (0, -1), 2 * ax, 2 * ay), ((ax, -ay), (0, 1), (1, 0), 2 * ay, 2 * ax), ((ax, ay), (-1, 0), (0, 1), 2 * ax, 2 * ay), ((-ax, ay), (0, -1), (-1, 0), 2 * ay, 2 * ax))):
            o, a, n = np.array([*o, 0.]), np.array([*a, 0.]), np.array([*n, 0.])
            bays = max(2, int(round(long / bay)))
            zs = np.arange(z0, z1 + .01, storey / (2 if level == 0 else 1))
            for b in range(bays + 1):                                         # piers
                u = long * b / bays
                corner_ = b in (0, bays)
                w = pier * (1.5 if corner_ else 1.)
                u_ = min(max(u, w / 2), long - w / 2)
                line = o + a * u_ + np.array([0, 0, 1.]) * zs[:, None]
                v = d(line) + pick.normal(0, .5)
                for lo, hi, whole_a, whole_b in runs(v, zs):
                    if hi - lo < 1.2 or (lo > z0 + .1 and pick.random() < .55):
                        continue
                    cuts = [lo, hi] if level else [*np.arange(lo, hi - storey * .6, storey), hi]
                    for q0, q1 in zip(cuts[:-1], cuts[1:]):
                        jag = np.zeros((8, 3))
                        if q1 == hi and not whole_b:
                            jag[4:, 2] = pick.uniform(-1.1, .6, 4)
                        if q0 == lo and not whole_a:
                            jag[:4, 2] = pick.uniform(-.3, .8, 4)
                        c = [o + a * (u_ + i * w / 2) + n * j + (0, 0, q) for q in (q0, q1) for i, j in ((-1, .22), (1, .22), (1, -deep), (-1, -deep))]
                        slab_box(np.array(c) + jag, material, pick.uniform(.82, 1.))
                    if not whole_b and level < 2 and pick.random() < .7:
                        bars(o + a * u_ - n * .15 + (0, 0, hi), (0, 0, 1.), 2, .9)
            us = np.linspace(0, long, bays * (2 if level == 0 else 1) + 1)
            for k, z in enumerate(np.arange(z0, z1 + (.01 if roof else -.01), storey)):           # the wall under each row of windows
                line = o + a * us[:, None] + (0, 0, z)
                v = d(line + (0, 0, .5)) + pick.normal(0, .25, len(us))
                top = z + (low_wall if z < z1 - .1 else (.9 if t == len(tiers) - 1 else .5))
                bottom = max(z0 - .2, z - .75)
                if k == 0 and t == 0:
                    bottom = z - 1.5
                for lo, hi, whole_a, whole_b in runs(v, us):
                    if hi - lo < 1.:
                        continue
                    jag = np.zeros((8, 3))
                    for whole, idx in ((whole_a, (0, 3, 4, 7)), (whole_b, (1, 2, 5, 6))):
                        if not whole:
                            for i in idx:
                                jag[i] = a * pick.uniform(-.9, .9)
                    c = [o + a * u + n * j + (0, 0, q) for q in (bottom, top) for u, j in ((lo, .0), (hi, .0), (hi, -deep * .7), (lo, -deep * .7))]
                    slab_box(np.array(c) + jag, material if k % 7 else trim, pick.uniform(.78, 1.))
                    if level < 2 and (k == 0 or z > z1 - .1 or k % 5 == 0):   # a ledge
                        c = [o + a * u + n * j + (0, 0, q) for q in (top - .06, top + .28) for u, j in ((lo, .42), (hi, .42), (hi, -.1), (lo, -.1))]
                        slab_box(np.array(c) + jag, trim, pick.uniform(.85, 1.))
            if level < 2:                                                     # what is left in the windows
                for b in range(bays):
                    for k in range(int(round((z1 - z0) / storey))):
                        z = z0 + k * storey
                        u = long * (b + .5) / bays
                        c = o + a * u + (0, 0, z + 2.)
                        if d(c) < 1.2 or pick.random() > .55:
                            continue
                        w, y0, y1 = long / bays / 2 - pier / 2, z + low_wall, z + storey - .75
                        back_ = n * -.30
                        if pick.random() < glazed:
                            q = [o + a * (u - w) + back_ + (0, 0, y0), o + a * (u + w) + back_ + (0, 0, y0), o + a * (u + w) + back_ + (0, 0, y1), o + a * (u - w * pick.uniform(.2, 1)) + back_ + (0, 0, y1 - pick.uniform(0, 1.2))]
                            put(q + [p - n * .02 for p in q], [(0, 1, 2, 3), (7, 6, 5, 4)], 'glass_dark')
                        if level == 0 or pick.random() < .5:
                            tube([o + a * u + back_ + (0, 0, y0), o + a * (u + pick.normal(0, .1)) + back_ + n * pick.normal(0, .1) + (0, 0, y1)], .045, 'rust_dark', 3)
                            tube([o + a * (u - w) + back_ + (0, 0, y0 + 1.1), o + a * (u + w) + back_ + (0, 0, y0 + 1.1 + pick.normal(0, .1))], .045, 'rust_dark', 3)
        for k in range(int(round((z1 - z0) / storey)) + roof):                 # floors
            z = z0 + k * storey
            e = .45
            grid = np.stack(np.meshgrid(np.linspace(-ax, ax, 5), np.linspace(-ay, ay, 5), [z], indexing='ij'), -1).reshape(-1, 3)
            v = d(grid)
            if v.max() < 0:
                continue
            if v.min() > 1.5:
                cuboid((-ax + e, -ay + e, z - .42), (ax - e, ay - e, z), 'stone', .8)
                continue
            f = lambda q: d(np.concatenate([q, np.full((*q.shape[:-1], 1), z)], -1)) + .9
            for q in contours(f, -ax + e, ax - e, -ay + e, ay - e, 1.5 if level == 0 else 2.6, 4.):
                q = fewer(q, .22 if level == 0 else .5)
                q = q + pick.normal(0, .28 if level == 0 else .4, q.shape) * (np.abs(np.abs(q) - (ax - e, ay - e)).min(1) > .1)[:, None]
                w_, f_ = spread_over([q], None)
                n_ = len(w_)
                if not len(f_):
                    continue
                edge = [(i, (i + 1) % len(q)) for i in range(len(q))]
                area = .5 * np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])
                sag = -.5 * np.clip(1.2 - f(w_), 0, 1.2)
                put(np.r_[np.c_[w_, z + sag], np.c_[w_, z - .42 + sag]], [tuple(i) for i in f_.tolist()] + [tuple(i[::-1]) for i in (f_ + n_).tolist()], 'stone', crease=20)
                if n_ == len(q):
                    put(np.r_[np.c_[w_, z + sag], np.c_[w_, z - .42 + sag]], [((i, i + n_, j + n_, j) if area > 0 else (j, j + n_, i + n_, i)) for i, j in edge], 'stone_pale', crease=20)
                if level < 2:
                    mid = (q + np.roll(q, -1, 0)) / 2
                    broken = np.abs(np.abs(mid) - (ax - e, ay - e)).min(1) > .3
                    way = np.roll(q, -1, 0) - q
                    out = np.c_[way[:, 1], -way[:, 0]] * np.sign(area)
                    for i in np.flatnonzero(broken):
                        if pick.random() < (.8 if level == 0 else .3):
                            bars(np.array([*mid[i], z - .4]), np.array([*(out[i] / (np.linalg.norm(out[i]) + 1e-9)), 0]), 2 if level == 0 else 1, 1.3)
        inner = np.array([ax * .28, ay * .34])                                # stairs and lifts
        zs = np.arange(z0, z1 + storey, storey)
        for lo, hi, _, whole_b in runs(d(np.c_[np.zeros(len(zs)), np.full(len(zs), ay * .15), zs]) + 3.5, zs)[:1]:
            jag = np.zeros((8, 3))
            jag[4:, 2] = pick.uniform(-2, 1, 4) if not whole_b else 0
            cuboid((-inner[0], ay * .15 - inner[1], lo), (inner[0], ay * .15 + inner[1], hi), 'stone', .7, jag)
        if steel and level < 2:                                               # girders that stand out of the break
            for _ in range(5 if level == 0 else 3):
                x, y = pick.uniform(-.85, .85) * ax, pick.uniform(-.85, .85) * ay
                z = zs[np.argmin(np.abs(d(np.c_[np.full(len(zs), x), np.full(len(zs), y), zs])))]
                if z < z0 + storey or z > z1 - storey:
                    continue
                lean = pick.normal(0, .35, 2)
                h = pick.uniform(3, 8)
                pts = np.array([(x, y, z - 1), (x + lean[0] * h * .3, y + lean[1] * h * .3, z + h * .55), (x + lean[0] * h, y + lean[1] * h, z + h * .95)])
                girder(pts, .34)
    bent(mark, lambda p: p @ m.T + np.asarray(at, float))
    return mark


def bars(at, out, count, long):
    pick = DICE[0]
    for _ in range(count):
        way = np.asarray(out, float) + pick.normal(0, .35, 3)
        h = long * pick.uniform(.4, 1.3)
        tube([at + pick.normal(0, .12, 3), at + way * h * .55, at + way * h + (0, 0, -h * pick.uniform(.1, .5))], .035, 'rust_dark', 3)


def girder(points, wide):
    p = np.asarray(points, float)
    h, l = wide / 2, wide * .10
    section = ((-h, -h), (h, -h), (h, -h + l), (l / 2, -h + l), (l / 2, h - l), (h, h - l), (h, h), (-h, h), (-h, h - l), (-l / 2, h - l), (-l / 2, -h + l), (-h, -h + l))
    way = np.gradient(p, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    side = np.cross(way, (0, 1., .01))
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    top = np.cross(side, way)
    loft([[a + s * u + t * v for u, v in section] for a, s, t in zip(p, side, top)], 'rust_dark', crease=20)


CHUNKS = {}


def debris(at, spread_, count, size, height, materials=('stone', 'stone_pale', 'brick', 'stone_dark'), flat=.6):
    """Broken pieces strewn round a place."""
    pick = DICE[0]
    if not CHUNKS:
        for i in range(12):
            CHUNKS[i] = shard((1, .75, .5), 700 + i, 4, 0)
    for _ in range(count):
        c = np.array([at[0], at[1]]) + pick.normal(0, .55, 2) * spread_
        z = height(c[None])[0]
        s = size * pick.uniform(.25, 1.) ** 1.7
        v, f = CHUNKS[int(pick.integers(12))]
        turn = turned(*pick.uniform(-35, 35, 2), pick.uniform(0, 360))
        PARTS.append((v * s * (1, 1, flat * pick.uniform(.4, 1.3)) @ turn.T + (*c, z + s * .08), f, materials[pick.integers(len(materials))], 20, pick.uniform(.7, 1.)))


def heap_field(spots):
    """The lie of the land: mounds of what came down. A spot: a centre, two radii, a height."""
    spots = [(np.array(c, float), np.array(r, float), h) for c, r, h in spots]

    def height(p):
        p = np.asarray(p, float)[..., :2]
        out = np.zeros(p.shape[:-1])
        for c, r, h in spots:
            k = np.sqrt((((p - c) / r) ** 2).sum(-1))
            near = k < 1.6
            if near.any():
                q = p[near]
                out[near] = np.maximum(out[near], h * (np.clip(1 - k[near], 0, 1) ** 1.2 * 1.1) * (1 + .5 * rough(q, max(r) * .45, 4, c[0] * .01)))
        return out
    return height


def car(at, turn, material='rust', z=0., tilt=0., seed=0):
    """A burnt-out saloon of no known make: rounded wings, a small roof, no glass."""
    pick = dice(seed + 900)
    with Moved((*at, z), turned(z=turn) @ turned(x=tilt)):
        xs = np.array([-2.45, -2.38, -2.0, -1.5, -1.0, -.4, .4, 1.0, 1.4, 1.9, 2.3, 2.42])
        top = np.array([.62, .82, .92, .96, .97, .98, .98, .98, .96, .90, .78, .58])
        half = np.array([.74, .86, .92, .93, .92, .90, .90, .92, .93, .92, .84, .70])
        rings = []
        for x, t, h in zip(xs, top, half):
            low = .34 + .12 * (abs(abs(x) - 1.5) < .3)
            rings.append([(x, -h * .94, low), (x, -h, low + .16), (x, -h * .97, t - .10), (x, -h * .80, t), (x, h * .80, t), (x, h * .97, t - .10), (x, h, low + .16), (x, h * .94, low)])
        loft(np.array(rings) + pick.normal(0, .015, (len(xs), 8, 3)), material, crease=35)
        roof = [(-1.35, .70, .97), (-.85, .62, 1.36), (-.2, .60, 1.44), (.45, .60, 1.40), (1.0, .70, .97)]
        for a, b in zip(roof[:-1], roof[1:]):
            if a[2] > 1.3 and b[2] > 1.3:
                loft([[(p[0], -p[1], p[2]), (p[0], p[1], p[2]), (p[0], p[1] * .96, p[2] - .06), (p[0], -p[1] * .96, p[2] - .06)] for p in (a, b)], material, crease=20)
            else:
                for s in (-1, 1):
                    tube([(a[0], s * a[1], a[2] - .02), (b[0], s * b[1], b[2] - .02)], .045, material, 4)
        for s in (-1, 1):
            tube([(.0, s * .60, 1.42), (.02, s * .88, .96)], .04, material, 4)
            for x in (-1.5, 1.45):
                with Moved((x, s * .80, .33), turned(x=90)):
                    turned_shaft((0, 0), [(.22, -.10), (.33, -.09), (.33, .09), (.22, .10)], 12, 'rubber' if pick.random() < .4 else 'rust_dark', start=True, crease=35)


def pole(at, high, lean, z=0., arms=2, kind='wood_dark'):
    """A telegraph pole that leans, its wires gone."""
    with Moved((*at, z), turned(x=lean[0], y=lean[1])):
        tube([(0, 0, -.5), (0, 0, high)], [.16, .10], kind, 6)
        for k in range(arms):
            tube([(-1.1, 0, high - .5 - k * .7), (1.1, 0, high - .5 - k * .7)], .065, kind, 4)
            for x in (-.95, -.45, .45, .95):
                tube([(x, 0, high - .45 - k * .7), (x, 0, high - .26 - k * .7)], .05, 'porcelain', 4)


def street_lamp(at, turn, bend_, z=0.):
    path = np.array([(0, 0, 0), (0, 0, 4), (0, 0, 7.6), (.5, 0, 8.3), (1.6, 0, 8.5)])
    path = path + np.array([(0, 0, 0), (0, 0, 0), (1, .2, -.3), (2, .4, -.9), (2.4, .4, -1.6)]) * bend_
    with Moved((*at, z), turned(z=turn)):
        tube(path, [.13, .10, .08, .06, .06], 'steel_dark', 6)
        box(path[-1] + (.3, 0, -.05), (.42, .16, .09), 'steel_dark', chamfer=.03)


STREET = -11.2                                                                # how far the streets lie below the room


def cost(what, mark):
    print('COST', what, sum(len(q) - 2 for p in PARTS[mark:] for q in p[1]), flush=True)


def sunset_city():
    """What is seen from the broken room: a street that runs off between gutted fronts, towers behind them, a low sun."""
    pick = DICE[0] = dice(17)
    spots = []
    T = []
    # x, y, half sizes, storeys, turn, wound, looks, level
    near = [((-20., 34.), (9., 11.), 5, 3., bites([(13.5, -.35, .10)], [((8, -8, 11), (8, 8, 5))], 2.2, 6., 1.), 'brick', 0, None),
            ((27., 31.), (8.5, 10.), 4, -4., bites([(10.5, .45, .1)], [((-7, -7, 9), (6, 7, 4))], 2.2, 6., 2.), 'stone', 0, None),
            ((33., 66.), (9., 13.), 6, -2., bites([(17, .5, -.1)], [((-9, -6, 13), (7, 9, 5))], 2.6, 7., 3.), 'brick', 0, None),
            ((-21., 76.), (9., 14.), 7, 2., bites([(23, -.6, .2)], [((9, 0, 15), (7, 9, 6))], 2.8, 7., 4.), 'stone', 1, None)]
    mid = [((58., 205.), (12., 12.), 21, 6., bites([(62, .8, .3)], [((-13, -10, 40), (10, 13, 10))], 5., 12., 5.), 'stone', 1, [(0., 1.), (.5, .80), (.78, .58)]),
           ((-14., 232.), (12., 14.), 17, -3., bites([(48, 1.1, 0)], [((11, -12, 36), (9, 12, 9))], 5., 12., 6.), 'stone_pale', 1, None),
           ((104., 190.), (12., 13.), 13, 3., bites([(40, -.6, .2)], [], 4., 11., 7.), 'brick', 1, None),
           ((26., 330.), (14., 14.), 30, -7., bites([(92, -.9, .2)], [((12, -14, 62), (13, 14, 14))], 6., 15., 8.), 'stone', 1, [(0., 1.), (.35, .84), (.6, .66), (.82, .46)]),
           ((-72., 214.), (13., 12.), 18, 8., bites([(56, -.5, 0)], [((13, -10, 38), (11, 12, 10))], 5., 13., 9.), 'stone', 1, [(0., 1.), (.6, .74)]),
           ((-46., 340.), (13., 13.), 27, 0., bites([(88, .7, 0)], [((12, -12, 60), (10, 9, 12))], 6., 14., 10.), 'stone_dark', 1, [(0., 1.), (.45, .8), (.75, .56)]),
           ((92., 330.), (13., 13.), 24, 12., bites([(80, .5, .4)], [((-13, -13, 50), (10, 12, 12))], 6., 14., 11.), 'stone', 1, [(0., 1.), (.66, .7)]),
           ((-128., 330.), (15., 15.), 26, 4., bites([(86, .4, .2)], [((14, -14, 56), (14, 12, 14))], 6., 15., 12.), 'stone', 1, [(0., 1.), (.5, .8), (.8, .55)])]
    for (x, y), half, storeys, turn, d, kind, level, tiers in near + mid:
        tower((x, y, STREET), half, storeys, d, turn, material=kind, level=level, tiers=tiers)
        spots += [((x + pick.uniform(-1, 1) * half[0], y - half[1] * pick.uniform(.5, 1.05)), (half[0] * 1.15, 6.), 4.2), ((x - np.sign(x) * half[0], y), (6., half[1] * 1.0), 3.8)]
    cost('near and mid', 0)
    far = []
    mark = len(PARTS)
    for i in range(46):                                                       # and on to the horizon
        a, r = pick.uniform(-42, 42), pick.uniform(390, 980)
        x, y = -math.sin(math.radians(a)) * r + 12, math.cos(math.radians(a)) * r
        w = pick.uniform(11, 24)
        n = int(max(5, (11.2 + r * math.tan(math.radians(pick.uniform(1.5, 6.5) if pick.random() < .6 else pick.uniform(6.5, 12.)))) / 4.8 * 1.18))
        if any(math.hypot(x - q[0], y - q[1]) < 34 for q in far):
            continue
        far.append((x, y))
        h = n * 4.8
        tilt = pick.uniform(-1.4, 1.4)
        d = bites([(h * pick.uniform(.62, .98), tilt, pick.uniform(-.5, .5))], [((np.sign(tilt) * w, -w, h * .6), (w, w, h * .16))] if n > 15 else [], 6., 16., i + 20.)
        tower((x, y, STREET), (w, w * pick.uniform(.8, 1.2)), n, d, pick.uniform(-14, 14), storey=4.8, bay=pick.uniform(7., 9.5), material=('stone', 'stone', 'stone_dark', 'brick')[pick.integers(4)], level=2,
              tiers=[(0., 1.), (pick.uniform(.4, .6), .8), (pick.uniform(.7, .85), .55)] if n > 17 and pick.random() < .7 else None)
    cost('far', mark)
    mark = len(PARTS)
    placed = [(x, y) for (x, y), *_ in near + mid] + far
    for _ in range(700):                                                      # low houses that fill the blocks between them
        x, y = pick.uniform(-190, 200), pick.uniform(34, 330)
        if abs(x - 4.5 - y * .015) < 19 or abs(x) > 40 + y * .75 or any(math.hypot(x - a, y - b) < 27 for a, b in placed):
            continue
        placed.append((x, y))
        n = int(pick.uniform(2, 5) + max(0, y - 120) / 80)
        h, tilt = n * 3.6, pick.uniform(-.9, .9)
        w = pick.uniform(7, 12)
        tower((x, y, STREET), (w, pick.uniform(7, 12)), n, bites([(h * pick.uniform(.45, .95), tilt, pick.uniform(-.6, .6))], [], 3.5, 9., len(placed) + 50.), pick.choice((0, 90)) + pick.normal(0, 4), bay=4.4, material=('brick', 'brick', 'stone', 'stone_pale')[pick.integers(4)], level=2)
        spots.append(((x, y), (w * 1.5, w * 1.5), pick.uniform(1.5, 3.5)))
    cost('houses', mark)
    keep('city', reach=9., narrow=.5)
    land(spots, far)
    keep('city_ground', reach=6., narrow=.3)


def land(spots, far):
    pick = DICE[0]
    road = lambda p: np.abs(p[..., 0] - 4.5 - p[..., 1] * .015) - 6.2          # distance to the edge of the street
    for _ in range(60):
        x, y = pick.uniform(-90, 110), pick.uniform(14, 230)
        if abs(x - 4.5) > 9:
            spots.append(((x, y), (pick.uniform(5, 13), pick.uniform(5, 13)), pick.uniform(.8, 3.6)))
    for x, y in far:
        spots.append(((x, y - 12), (26, 16), 7))
    mounds_ = heap_field(spots)

    def height(p):
        p = np.asarray(p, float)
        r = road(p)
        rise = .16 * (r > 0) + .5 * np.clip(r / 6, 0, 1) * (rough(p[..., :2], 7., 4, 3.) + .4) + .05 * rough(p[..., :2], 2.2, 3, 8.)
        return mounds_(p) * np.clip(.18 + r / 5, .10, 1) + rise + STREET

    def patch(x0, x1, y0, y1, each, material='dirt', skip=None):
        xs, ys = np.linspace(x0, x1, int((x1 - x0) / each) + 1), np.linspace(y0, y1, int((y1 - y0) / each) + 1)
        gx, gy = np.meshgrid(xs, ys, indexing='ij')
        p = np.stack([gx, gy], -1)
        n = len(ys)
        z = height(p)
        r = road(p[:-1, :-1] + each / 2)
        q3 = np.concatenate([p, z[..., None]], -1).reshape(-1, 3)
        faces = {}
        for i in range(len(xs) - 1):
            for j in range(n - 1):
                if skip and skip[0] <= xs[i] and xs[i + 1] <= skip[1] and skip[2] <= ys[j] and ys[j + 1] <= skip[3]:
                    continue
                faces.setdefault('stone_dark' if r[i, j] < 0 else 'stone' if r[i, j] < 3 else material, []).append((i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1))
        for m, f in faces.items():
            PARTS.append((q3, f, m, 30, 1.))
        half = {(a, b) for f in faces.values() for q in f for a, b in zip(q, q[1:] + q[:1])}
        rim = [(a, b) for a, b in half if (b, a) not in half]                  # every open edge gets a hem that reaches down
        c = sorted({i for e in rim for i in e})
        at = {i: k for k, i in enumerate(c)}
        PARTS.append((np.r_[q3[c], q3[c] - (0, 0, 7)], [(at[a], at[a] + len(c), at[b] + len(c), at[b]) for a, b in rim], material, 30, 1.))
    patch(-60, 75, -24, 111, 1.5)
    patch(-210, 225, -99, 336, 7.5, skip=(-60, 75, -24, 111))
    patch(-960, 960, -900, 1200, 60., skip=(-210, 210, -60, 300))
    cost('ground', 0)
    for (c, r, h) in spots[:24]:
        debris(c, max(r) * .9, int(26 * h ** .5), 1.5, height)
    for _ in range(420):
        x, y = pick.uniform(-30, 40), pick.uniform(8, 90)
        debris((x, y), .5, 1, .8, height)
    cost('and debris', 0)
    for i in range(22):
        y = 12 + i * 7.5 + pick.uniform(-2, 2)
        x = 4.5 + y * .015 + pick.choice((-1, 1)) * pick.uniform(1.4, 5.0)
        car((x, y), 90 + pick.normal(0, 24), ('rust', 'rust_dark', 'rust', 'steel_dark', 'tin', 'paint_green')[pick.integers(6)], height(np.array([[x, y]]))[0] - .05, 0., i)
    for i in range(12):
        s = 1 if i % 2 else -1
        y = 10 + i * 12
        x = 4.5 + y * .015 + s * 7.
        street_lamp((x, y), 90 + 90 * s + pick.normal(0, 8), pick.uniform(0, 1.) ** 2, height(np.array([[x, y]]))[0])
    for i in range(6):
        x, y = -5.2 + i * .3, 20 + i * 19
        pole((x, y), 9.5, pick.normal(0, 7, 2), height(np.array([[x, y]]))[0])


if __name__ == '__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    LARGE[0] = 2.2
    sunset_city()

    def smoke(corners, n, kind, shade, worn, light, node):
        streak = ruinkit.noise3(corners * (1, 1, .16) + 9, 3.2) * .6 + ruinkit.noise3(corners + 70, 11.) * .5
        return shade * (1 - .5 * np.clip(streak * 1.6, 0, 1)), worn
    finish('city', weather=smoke, rays=16)
    hd = (1920, 1080)
    for name in list(FINISHES):
        FINISHES[name]['Wear'] = FINISHES[name].get('Wear', 0) * .4
    shoot('city', {'window': ((.45, 3.05, 11.4), (.38, 2.0, 0), 37, hd), 'near': ((2, 1.7, -1.2), (6, -2., -30), 45, hd), 'wide': ((0, 60, 60), (10, 10, -120), 45, hd), 'mid': ((8, 4, -40), (20, 22, -120), 40, hd)},
          [], (.30, .26, .36), .9, .2, 24, ((2.0, .9, -3.), 4., (1., .55, .28)))
