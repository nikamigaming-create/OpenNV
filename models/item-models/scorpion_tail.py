"""A great scorpion's tail, cut off: seven swollen rings of dark shell in a bow, the sting at one end, torn flesh at the other."""
from item_kit import *
from stuffs import *
sys.path.insert(1, os.path.join(os.path.dirname(HERE), 'sea-models'))
from nave_kit import blend, carve, overlap, limb, ellipsoid, vec, length      # noqa: E402
from ruinkit import noise3                                                    # noqa: E402

# the bow as it lies: from the cut end at the front right, round the left, to the sting at the back right
LANK = 1.24                                                                  # the original is slender
LINE = curve(np.array([(56, -30, 9.4), (38, -36, 9.8), (14, -40, 9.6), (-12, -38, 9.2), (-36, -29, 8.8), (-52, -10, 8.4), (-54, 12, 8.0), (-42, 30, 7.8), (-22, 40, 8.2), (0, 43, 8.8), (20, 42, 8.6), (38, 38, 7.8), (54, 34, 7.2)]) * (LANK, LANK, 1), 1.)
LONG = np.r_[0, np.cumsum(np.linalg.norm(np.diff(LINE, axis=0), axis=1))]
LINE[:, 2] = np.interp(LONG, np.array([18, 48, 78, 110, 139, 165, 190]) * LANK, [10.1, 9.7, 9.3, 8.7, 7.9, 6.8, 6.2])      # all of it lies on the ground
CUTS = [q * LANK for q in (4, 33, 63, 94, 125, 153, 178)]                                         # where one ring begins, along the line; then the sting
FAT = [10.4, 10.0, 9.7, 9.1, 8.2, 7.1]
place = lambda s: np.array([np.interp(s, LONG, LINE[:, k]) for k in range(3)])


def ring_of(i):
    """One ring: waisted at both ends, swollen past its middle, with keels along it."""
    a, b = CUTS[i] - 1.5, CUTS[i + 1] + 2.0
    s = np.linspace(a, b, 9)
    mid = np.array([place(q) for q in s], np.float32)
    way = np.gradient(mid, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    t = np.linspace(0, 1, 9)
    big = FAT[i] * np.interp(t, [0, .07, .25, .55, .80, .92, 1], [.46, .62, .90, 1.05, .99, .74, .44])

    def shape(p):
        d = np.full(len(p), 99., np.float32)
        best = np.zeros(len(p), np.float32)
        for k in range(8):
            u, v = mid[k], mid[k + 1]
            w = v - u
            q = np.clip((p - u) @ w / float(w @ w), 0, 1)
            r = big[k] + (big[k + 1] - big[k]) * q
            e = length(p - u - q[:, None] * w) - r
            best = np.where(e < d, (k + q) / 8, best)
            d = np.minimum(d, e)
        c = np.stack([np.interp(best, t, mid[:, k]) for k in range(3)], 1).astype(np.float32)
        z = np.stack([np.interp(best, t, way[:, k]) for k in range(3)], 1).astype(np.float32)
        side = np.cross(z, vec(0, 0, 1.))
        side /= np.maximum(length(side)[:, None], 1e-6)
        up = np.cross(side, z)
        off = p - c
        ang = np.arctan2((off * side).sum(1), (off * up).sum(1))
        middle = np.clip(1 - np.abs(best * 2 - 1) ** 3, 0, 1)
        for at, high in ((.42, 1.0), (-.42, 1.0), (1.25, .75), (-1.25, .75), (2.2, .5), (-2.2, .5)):       # the keels, beaded
            e = np.abs((ang - at + np.pi) % (2 * np.pi) - np.pi)
            bead = .72 + .28 * np.sin(best * 58 + at * 5)
            d = d - high * bead * middle * np.exp(-(e / .13) ** 2) * (FAT[i] / 10)
        d = d + .35 * middle * np.exp(-((np.abs(ang) - .85) / .30) ** 2)      # and the hollows between them
        d = d - .22 * noise3(p, 3.2) - .10 * noise3(p, 1.1)
        return d
    return shape, mid, big.max()


for i in range(6):
    shape, mid, r = ring_of(i)
    if i == 0:                                                                # torn off, ragged
        way = mid[1] - mid[0]
        way = way / np.linalg.norm(way)
        whole = shape

        def shape(p, whole=whole, at=mid[0], way=way):
            s = (p - at) @ way
            hollow = (whole(p) + 1.0)
            body = np.maximum(whole(p), 3.0 + 1.6 * noise3(p, 5.) + 1.1 * noise3(p, 1.8) - s)
            return np.maximum(body, -np.maximum(hollow, s - 7.5))
    solid(shape, mid.min(0) - r - 3, mid.max(0) + r + 3, .62 if i < 4 else .52, 2300 if i < 4 else 1800, 'shell')
# ----- skin between the rings
for s in CUTS[1:]:
    p = np.array([place(s + k) for k in (-3.0, -1, 1, 3.0)])
    i = min(CUTS.index(s), 5)
    tube(p, FAT[i] * np.array([.62, .60, .60, .58]), 'fold', 20)
# ----- the sting: a bulb that runs out into a hooked spine
S = CUTS[-1]
bulb = np.array([place(S + k) for k in (0, 5, 11, 16)])
tip = place(S + 16)
hook = curve([bulb[2], tip + (3, -1.2, 1.6), tip + (9, -3.4, 2.2), tip + (15.5, -5.0, .4), tip + (20, -5.6, -3.6)], 1.2)
hr = np.interp(np.linspace(0, 1, len(hook)), [0, .25, .55, .85, 1], [5.4, 3.4, 1.9, .8, .12])


def sting(p):
    d = blend(ellipsoid(p - vec(*bulb[1]), (0, 0, 0), (11.0, 6.6, 6.6), np.stack([w_, b_, a_], 1)), limb(p, bulb[0] - w_ * 1.5, bulb[1], 4.0, 5.5), 3.)
    for k in range(len(hook) - 1):
        d = blend(d, limb(p, hook[k], hook[k + 1], hr[k], hr[k + 1]), 1.2)
    return d - .20 * noise3(p, 2.6) - .13 * np.maximum(noise3(p, 1.0), 0)


w_ = (bulb[2] - bulb[0]) / np.linalg.norm(bulb[2] - bulb[0])
b_ = np.cross((0, 0, 1.), w_)
b_ /= np.linalg.norm(b_)
a_ = np.cross(w_, b_)
every = np.r_[bulb, hook]
solid(sting, every.min(0) - 8, every.max(0) + 8, .55, 2600, 'sting')
# ----- the wound: a mass of flesh, sinews and a few threads that hang out
o, way = place(CUTS[0] + 2.), place(CUTS[0]) - place(CUTS[0] + 3)
way = way / np.linalg.norm(way)
turn = upon(way)


def flesh(p):
    q = (p - vec(*o)) @ np.float32(turn)
    d = ellipsoid(q, (0, 0, -1.5), (8.6, 8.6, 6.0))
    for x, y, z, r in ((-3.2, 2.4, 2.8, 3.3), (3.0, 3.2, 2.2, 3.0), (.4, -3.2, 3.0, 3.6), (4.4, -2.0, 1.4, 2.4), (-4.6, -2.4, 1.2, 2.7), (0, .8, 4.0, 2.4)):
        d = blend(d, ellipsoid(q, (x, y, z), (r, r * .8, r * 1.1)), 1.1)
    return d - .55 * noise3(p, 2.2) - .28 * noise3(p, .9) - .5 * np.maximum(0, np.sin(np.arctan2(q[:, 1], q[:, 0]) * 9)) * .5


solid(flesh, o - 13, o + 13, .55, 2400, 'flesh')
pick = np.random.default_rng(4)
for k in range(15):
    q, r = k * 2 * np.pi / 15 + pick.uniform(-.2, .2), pick.uniform(3, 7.6)
    with At(o, turn):
        n = pick.uniform(2.5, 7.5)
        a = np.array([r * math.cos(q), r * math.sin(q), 1.5])
        out = np.array([math.cos(q), math.sin(q), 0]) * pick.uniform(-.1, .5)
        pts = [a, a + (out + (0, 0, 1)) * n * .5 + pick.uniform(-.6, .6, 3), a + (out * 1.4 + (0, 0, 1)) * n + pick.uniform(-1.4, 1.4, 3)]
        world = np.array(pts) @ turn.T
        world[:, 2] -= np.array([0, .22, .75]) * n
        world[:, 2] = np.maximum(world[:, 2] + o[2], .4) - o[2]
        c = curve(world @ turn, 1.0)
        tube(c, np.linspace(pick.uniform(.6, 1.15), .22, len(c)) * (1 + .25 * np.sin(np.arange(len(c)) * 2.1 + k)), 'sinew', 7)
# ----- stiff hairs on the shell
for i in range(6):
    for k in range(10):
        s = pick.uniform(CUTS[i] + 6, CUTS[i + 1] - 4)
        m, w = place(s), place(s + 1) - place(s - 1)
        w = w / np.linalg.norm(w)
        side = np.cross(w, (0, 0, 1.))
        side /= np.linalg.norm(side)
        q = pick.uniform(-1.9, 1.9)
        n = side * math.sin(q) + np.cross(side, w) * math.cos(q)
        r = FAT[i] * .90
        ln = pick.uniform(2.4, 4.6)
        tube([m + n * r, m + n * (r + ln * .6) + w * ln * .15, m + n * (r + ln) + w * ln * .5], [.13, .09, .02], 'hair', 4, start=False)


def shell(base, light, seed):
    def paint(d):
        big, mid_, fine = d.fuzz(16, seed, 4), d.fuzz(4., seed + 2, 4), d.fuzz(1.0, seed + 4, 3)
        d.c[:] = base
        d.tone(big * .30 + mid_ * .20)
        high = np.clip(d.edge * 1.1 + ramp(d.open, .55, .95) * .35, 0, 1)
        d.lay(light, ramp(mid_ + high * .9, .30, 1.30) * .75)
        pits = cells(d.p, .55, seed)
        d.h -= ramp(pits, .22, 0) * .030
        d.lay(base * .45, ramp(pits, .16, 0) * .45)
        bumps = ramp(cells(d.p, 1.5, seed + 1), .55, .95)
        d.h += bumps * .055
        d.lay(np.minimum(light * 1.25, 1), bumps * .35)
        d.r[:] = .34 + .18 * fine + .12 * mid_
        s = d.scratches(9., seed + 6, thin=.02, many=.40)
        d.lay(rgb('8a6a48'), s * .30, .6)
        d.h -= s * .010
        d.lay(rgb('6e2a18'), ramp(big - .2 * d.open, .1, .8) * .35)
        dirt(d, .65, rgb('1a120c'), seed + 50)
        dust(d, .22, rgb('8a7457'), seed + 60)
    return paint


def flesh_paint(d):
    lumps, fine = d.fuzz(3., 301, 4), d.fuzz(.9, 303, 3)
    d.c[:] = rgb('6e1a16')
    d.tone(lumps * .28)
    d.lay(rgb('9a4038'), ramp(fine, .1, .9) * .5)
    d.lay(rgb('d8b08c'), ramp(lumps + fine * .5, .35, .95) * .60)
    d.lay(rgb('38080a'), ramp(d.deep, .15, .7) * .85)
    d.r[:] = .26 + .15 * fine
    grain = d.noise(.35, 305, (1, 1, 4))
    d.h += grain * .03


STUFF = dict(shell=shell(rgb('3a2618'), rgb('7d5836'), 311), sting=shell(rgb('30201a'), rgb('6d4a30'), 321), fold=leather(rgb('4a2c1c'), 331, .8, .5, .03), flesh=flesh_paint, sinew=lambda d: flesh_paint(d), hair=plastic(rgb('4a3524'), .5, 341, .2))
finish('scorpion_tail', STUFF, 1024, sight=(14., 2.4, 1.2))
V = (900, 720)
photograph('scorpion_tail', {'a': ((-70, -190, 150), (0, 0, 4), 44, V), 'b': ((120, -110, 60), (30, -25, 8), 40, V), 'c': ((110, 90, 60), (30, 25, 8), 40, V), 'n': ((-20, -95, 48), (-6, -36, 8), 40, V)})
