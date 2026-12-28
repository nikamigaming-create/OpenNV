"""Two pincers of a great scorpion, hollowed out to be worn: open at the wrist, lined with hide, a cuff of straps with a buckle on each."""
from item_kit import *
from stuffs import *
sys.path.insert(1, os.path.join(os.path.dirname(HERE), 'sea-models'))
from nave_kit import blend, carve, overlap, limb, ellipsoid, vec, length      # noqa: E402
from ruinkit import noise3                                                    # noqa: E402


def claw(origin, turn, size, mirror, seed, spread_):
    """Its own y runs to the tips, z up; the thumb that moves lies on the mirror's side. Size one is 80 cm long."""
    m = mirror
    palm, half = np.array([0, 0, 0.]), 13.5
    fixed = curve([(-6 * m, 12, 0), (-10.5 * m, 24, .5), (-11.0 * m, 36, .8), (-7.0 * m, 47, .4), (-1.5 * m, 53.5, -.6)], 2.)
    moving = curve([(8 * m, 13, 0), ((13 + spread_) * m, 24, .6), ((13.5 + spread_) * m, 34, .9), ((9 + spread_) * m, 44, .5), ((3.0 + spread_ * .8) * m, 50.5, -.6)], 2.)
    flat = vec(1, 1, 1 / .74)                                                 # it is flatter than wide

    def finger(p, line, r0, side):
        t = np.linspace(0, 1, len(line))
        r = np.interp(t, [0, .25, .6, .9, 1], [r0, r0 * .92, r0 * .62, r0 * .22, .25])
        d = np.full(len(p), 99., np.float32)
        at = np.zeros(len(p), np.float32)
        for k in range(len(line) - 1):
            e = limb(p, line[k], line[k + 1], r[k], r[k + 1])
            at = np.where(e < d, (k + .5) / (len(line) - 1), at)
            d = blend(d, e, 1.0)
        c = np.interp(at, t, line[:, 0])
        inner = np.exp(-(((p[:, 0] - c) * side * m - np.interp(at, t, r) * .85) / 1.3) ** 2) * np.exp(-(p[:, 2] / 1.6) ** 2)
        teeth = (.5 + .5 * np.cos(at * 58)) ** 2 * ramp(at, .12, .3) * ramp(at, .98, .85)
        ridge = np.exp(-((p[:, 2] - np.interp(at, t, r) * .93) / .9) ** 2) * (.6 + .4 * np.sin(at * 70))
        return d - inner * teeth * 2.1 - ridge * .85

    def bumps(p):
        return .34 * noise3(p + seed * 9, 5.) + .16 * noise3(p + seed, 1.6)

    def body(p):
        q = p * flat
        d = blend(ellipsoid(q, (0, 1, 0), (13.0, 19., 13.0)), ellipsoid(q, (-4.5 * m, 8, 0), (11.5, 14, 12.0)), 4.)
        d = blend(d, limb(q, (1. * m, -8, 0), (.5 * m, -25, 0), 9.4, 7.2), 5.)
        a = np.arctan2(q[:, 0], q[:, 2])
        for at, high in ((0., 1.1), (.75, .9), (-.75, .9), (1.5, .8), (-1.5, .8)):       # keels from the wrist to the fingers
            e = np.abs((a - at + np.pi) % (2 * np.pi) - np.pi)
            d = d - 1.5 * high * np.exp(-(e / .09) ** 2) * (.7 + .3 * np.sin(p[:, 1] * 1.5 + at)) * ramp(p[:, 1], -20, -6) * ramp(p[:, 1], 22, 10)
        d = blend(d, finger(q, fixed, 7.4, 1), 3.)
        d = d - bumps(p)
        socket_ = length(q - vec(8.4 * m, 13, 0)) - 6.7                       # room for the joint of the thumb
        d = carve(d, socket_, .8)
        hole = limb(q, (.8 * m, -8, 0), (.5 * m, -40, 0), 7.2, 6.2) + .25 * noise3(p, 3.)
        rim = np.maximum(d, -(p[:, 1] + 23.5 + 1.0 * noise3(p, 3.0)))
        return carve(rim, hole, .5) / 1.15

    def thumb(p):
        q = p * flat
        d = blend(ellipsoid(q, (8.2 * m, 12.5, 0), (6.6, 6.6, 6.6)), finger(q, moving, 6.0, -1), 2.)
        return (d - bumps(p)) / 1.15

    with At(origin, turn):
        mark = len(PARTS)
        with At((0, 0, 0), np.eye(3) * size):
            solid(body, (-19, -26, -11), (19, 57, 11), .92, 5200, 'shell')
            solid(thumb, (min(m * 1.0, m * 24) - 1, 4, -9), (max(m * 1.0, m * 24) + 1, 54, 9), .80, 2300, 'shell')
            # the lining, turned out over the edge, and sewn
            n = 26
            c = round_(n)
            rows = []
            for y, r in ((-9, 6.0), (-16, 6.6), (-23.4, 6.5), (-24.7, 6.9), (-24.9, 7.7), (-24.0, 8.3), (-21.5, 8.6), (-20.9, 8.35)):
                w = np.array([float(noise3(np.array([[a * 3, b * 3, y * .3]]), 1.)[0]) for a, b in c])
                rr = r + .3 * w
                rows.append(np.c_[c[:, 0] * rr + .5 * m, np.full(n, y) + (w * .5 if r > 7 else 0), c[:, 1] * rr * .76])
            loft(rows, 'lining', False, False, 60)
            lid_ = np.array(rows[0])
            put(lid_, [tuple(range(n))] , 'dark', 40)
            for k in range(20):
                a = k * 2 * np.pi / 20
                p0 = np.array([math.cos(a) * 8.4 + .5 * m, -21.6, math.sin(a) * 8.4 * .77])
                n_ = np.array([math.cos(a), 0, math.sin(a)])
                tube([p0 + (0, .3, 0) - n_ * .1, p0 + n_ * .28 + (0, .8, 0), p0 + (0, 1.6, 0) - n_ * .2], .14, 'thread', 4, start=False, end=False)
            # two straps round the wrist, the outer one with a buckle and a long loose end
            for y, r, wide in ((-14.2, 9.9, 2.6), (-19.0, 9.1, 2.2)):
                a = np.linspace(0, 2 * np.pi, 33)[:-1]
                p = np.c_[np.cos(a) * (r + .1) + .5 * m, np.full(32, y), np.sin(a) * (r + .1) * .78]
                strap(p, wide, .34, 'hide', np.c_[np.cos(a), np.zeros(32), np.sin(a)], True)
                top = np.array([.5 * m, y, r * .78 + .42])
                with At(top, turned(z=0)):
                    q = rounded(wide * 1.3, wide * 1.45, .4, 3)
                    tube(np.c_[q, np.full(len(q), .2)], .22, 'steel', 7, True)
                    tube([(0, -wide * .72, .15), (0, wide * .72, .15)], .17, 'steel', 6)
                    tube([(0, 0, .2), (wide * .6, 0, .42)], .14, 'steel', 6)
                end = curve([top + (.6 * m, 0, .15), top + (4.4 * m, -.4, -.4), top + (8.6 * m, -1.2, -2.4), top + (12.4 * m, -2.4, -6.4), top + (15.6 * m, -3.6, -10.6)], 1.2) if y > -15 else curve([top + (.6 * m, 0, .15), top + (3.4 * m, 0, -.3), top + (5.6 * m, -.2, -1.2)], 1.)
                strap(end, wide * .92, .30, 'hide', np.linspace(0, 1, len(end))[:, None] * np.array([[m * 1.0, 0, .3]]) + np.array([[0, 0, 1.]]) * np.linspace(1, .2, len(end))[:, None])
            # the grip and a loop that ties to the forearm
            tube([(-6.2 + .5 * m, -20.0, 0), (6.2 + .5 * m, -20.0, 0)], .85, 'grip', 12)
            loop = curve([(-6.6 + .5 * m, -20.5, 3.4), (-7.0, -27, 5.2), (-3.0, -33, 6.0), (3.0, -33.4, 5.8), (7.6, -27, 5.0), (7.0 + .5 * m, -20.5, 3.4)], 1.4)
            strap(loop, 1.9, .3, 'hide', loop * (1, 0, 0) + (0, -.0, 0) + np.c_[np.zeros(len(loop)), np.interp(np.arange(len(loop)), [0, len(loop) / 2, len(loop)], [0, -9, 0]), np.full(len(loop), 1.0)])
        for p in PARTS[mark:]:
            p['own'] = p['own'] * size
        low = min(p['v'][:, 2].min() for p in PARTS[mark:])
        for p in PARTS[mark:]:
            p['v'][:, 2] -= low


# the short one stands to the left with its tips to the front, the long one reaches from the back right to the front left
claw((-25, -2, 0), turned(z=161) @ turned(x=-3) @ np.diag([.86, 1., 1.]), .80, 1, 1., 1.5)          # the originals are slender
claw((27, 11, 0), turned(z=143) @ turned(x=-2) @ np.diag([.84, 1., 1.]), 1.0, -1, 2., 2.5)


def shell(d):
    base, light = rgb('35291c'), rgb('85663c')
    big, mid_, fine = d.fuzz(16, 401, 4), d.fuzz(4., 403, 4), d.fuzz(1., 405, 3)
    d.c[:] = base
    d.tone(big * .30 + mid_ * .2)
    d.lay(light, ramp(mid_ * .8 + np.clip(d.edge * 1.2, 0, 1) + ramp(d.open, .6, 1.) * .35, .30, 1.35) * .85)
    d.lay(rgb('5a2418'), ramp(big - mid_ * .4, .2, .9) * .45)
    pits = cells(d.p, .7, 5)
    d.h -= ramp(pits, .22, 0) * .030
    d.lay(base * .4, ramp(pits, .15, 0) * .40)
    b = ramp(cells(d.p, 2.1, 6), .60, .95)
    d.h += b * .07
    d.lay(np.minimum(light * 1.3, 1), b * .35)
    d.r[:] = .42 + .16 * fine + .12 * mid_
    s = d.scratches(10., 407, thin=.018, many=.42)
    d.lay(rgb('a0804f'), s * .28, .6)
    d.h -= s * .014
    dirt(d, .65, rgb('18110b'), 409)
    dust(d, .20, rgb('8a7457'), 411)


STUFF = dict(shell=shell, lining=leather(rgb('8a6a44'), 421, .8, .35, .02), dark=leather(rgb('1c130c'), 423, .8), thread=plastic(rgb('c2a878'), .8, 425), hide=leather(rgb('472817'), 427, .7, .22, .012), grip=braid(rgb('6a4a2c'), rgb('3a2618'), .4, 429, .8, .04),
             steel=metal(rgb('8f8a80'), .4, .8, 431, .8, 1.35, .002, rgb('5b3a2a'), .25))
finish('scorpion_pincers', STUFF, 1024, sight=(12., 2.2, 1.1))
V = (900, 720)
photograph('scorpion_pincers', {'a': ((-50, -150, 120), (0, 0, 6), 32, V), 'b': ((70, 90, 60), (12, 12, 8), 42, V), 'c': ((-95, 60, 50), (-15, 8, 6), 40, V), 'n': ((-10, -80, 46), (-6, -20, 6), 40, V)})
