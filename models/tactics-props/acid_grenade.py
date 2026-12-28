"""A grenade of acid: an old copper can with red bands, a domed top with a striker and a long safety lever down its side."""
from prop_kit import *
lathe([(.02, .3), (3.0, .25), (3.3, 0), (3.9, .1), (4.1, .6), (3.95, 1.1), (3.8, 1.3), (3.8, 11.3), (3.95, 11.5), (4.1, 11.9), (3.95, 12.4), (3.5, 12.7), (3.2, 12.6), (2.8, 13.3), (1.9, 14.0), (1.35, 14.2)], 'can', 40, 32, False, True)
lathe([(1.7, 14.0), (1.8, 14.3), (1.8, 14.8), (1.25, 15.0), (1.25, 15.8)], 'steel', 20, 40, False, True)
block((.2, 0, 16.7), (1.45, .95, 1.05), 'steel', .22, 2)
with At((-1.0, 0, 16.9), upon((0, -1, 0))):
    lathe([(.02, -1.25), (.45, -1.2), (.45, 1.2), (.02, 1.25)], 'brass', 12, 40, False, False)
q = curve([(-1.2, 0, 17.7), (.6, 0, 18.3), (2.6, 0, 17.6), (4.4, 0, 15.2), (4.85, 0, 11.5), (4.75, 0, 7.5), (5.3, 0, 4.6)], .6)
d = np.gradient(q, axis=0)
strap(q, 1.5, .22, 'lever', np.c_[d[:, 2], 0 * d[:, 0], -d[:, 0]])
for s in (-1, 1):
    strap([p + (0, s * .74, 0) for p in q[:len(q) * 2 // 3]], .22, .55, 'lever', np.c_[d[:, 2], 0 * d[:, 0], -d[:, 0]][:len(q) * 2 // 3])
tube([(.7, -1.5, 16.6), (.7, 1.6, 16.6)], .16, 'steel', 7)
a = np.linspace(0, 2 * np.pi, 29)[:-1]
tube(np.c_[.7 + np.cos(a) * 1.3, np.full(28, -1.6) - .25 * np.cos(a), 15.4 + np.sin(a) * 1.3], .14, 'steel', 7, closed=True)
with At((-2.2, -1.2, 13.2), upon((-.6, -.35, .8))):                           # a filler cap
    lathe([(.85, -.4), (.85, .5), (.65, .7), (.02, .72)], 'brass', 14, 40, False, False)
    block((0, 0, .8), (.55, .12, .14), 'brass', .04, 0)


def can(d):
    metal(rgb('7a5238'), .38, .8, 1, .9)(d)
    a, b = d.fuzz(2.2, 3, 5), d.fuzz(.6, 5, 4)
    z = d.p[:, 2]
    side = (z > 1.5) & (z < 11.2)
    paint = ramp(b + .5 * a + d.edge * .6, .5, .42) * side
    d.lay(rgb('4c5542') * (1 + .12 * a[:, None]), paint * .92, .5, .1)
    for lo, hi in ((7.6, 8.8), (5.6, 6.8), (9.6, 10.1)):
        d.lay(rgb('7e2027'), paint * (z > lo) * (z < hi), .5, .1)
    t = np.arctan2(d.p[:, 1], d.p[:, 0])
    s = (t + 1.9) * 3.8                                                       # a drop that eats a bar, our own warning
    drop = (np.hypot(s, (z - 3.7)) < .62) | ((np.abs(s) < (4.9 - z) * .5) & (z > 3.8) & (z < 4.9))
    bar = (np.abs(s) < 1.3) & (np.abs(z - 2.35) < .2) & (np.abs(s) > .28)
    d.lay(rgb('c7ab3a'), paint * (drop | bar), .5, 0)
    d.lay(rgb('5f8f74'), ramp(a - .6 * b + d.deep * .8, .5, .95) * .75, .85, 0)     # verdigris where it leaked
    s = ramp(d.fuzz(.8, 9, 4, (1, 1, 8)), .35, .8) * ramp(z, 4, 12.6)
    d.lay(rgb('7fa58a'), s * .4, .85, 0)
    dirt(d, .8, seed=11)


STUFF = dict(can=can, steel=metal(rgb('6d6a62'), .42, .8, 13), brass=metal(rgb('a08345'), .34, .8, 15), lever=metal(rgb('8c7430'), .4, .8, 17, .9))
finish('acid_grenade', STUFF, 1024, sight=(3., .7, .3))
photograph('acid_grenade', {'a': ((-16, -42, 20), (.6, 0, 9), 34, SIZE), 'n': ((10, -22, 21), (.8, 0, 14), 38, SIZE)})
