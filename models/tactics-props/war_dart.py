"""A heavy dart for the hand: a barbed bone point, a grip bound with copper wire, three feather vanes. Held at the grip, the point upward."""
from prop_kit import *
lathe([(.10, -9.6), (.34, -9.4), (.36, -8.8), (.30, -8.4), (.30, -3.4), (.42, -2.8), (.62, -1.4), (.70, .2), (.66, 2.2), (.5, 3.6), (.42, 4.0)], 'shaft', 16, 40, True, True)
t = np.arange(17 * 12 + 1) / 12 * 2 * np.pi
z = -2.6 + t / (34 * np.pi) * 6.2
r = np.interp(z, (-2.8, -1.4, .2, 2.2, 3.6), (.42, .62, .70, .66, .5)) + .05
tube(np.c_[np.cos(t) * r, np.sin(t) * r, z], .11, 'wire', 5)
lathe([(.44, 3.7), (.56, 3.8), (.56, 4.5), (.42, 4.7)], 'steel', 16, 40, True, True)
rows = []
for k, (w, h, zz) in enumerate(((.40, .36, 4.5), (.44, .38, 5.0), (.40, .34, 5.5), (.78, .34, 5.4), (.44, .32, 6.3), (.36, .3, 6.7), (.68, .3, 6.6), (.38, .26, 7.4), (.3, .24, 7.8), (.52, .22, 7.7), (.26, .18, 8.5), (.14, .1, 9.4), (.02, .02, 10.1))):   # barbs one over the other
    a = np.linspace(0, 2 * np.pi, 13)[:-1]
    rows.append(np.c_[np.cos(a) * w, np.sin(a) * h, np.full(12, zz)])
loft(rows, 'bone', True, True, 40)
for k in range(3):
    a = k * 2.094
    with At((0, 0, 0), np.stack([(math.cos(a), math.sin(a), 0), (0, 0, 1.), (math.sin(a), -math.cos(a), 0)], 1)):
        n = 14
        zs = np.linspace(-9.2, -4.0, n)
        wide = 1.75 * np.sin(np.linspace(.5, 2.95, n)) ** .7
        v = [(x, y + (0 if x < .3 else .8 * (1 - x / 1.8)) * -1., 0) for y, w in zip(zs, wide) for x in (.26, .26 + w * .4, .26 + w * .75, .26 + w * (1 - .12 * (int(y * 7) % 2)))]
        v = np.array(v) + (0, 0, .03)
        f = [(i * 4 + j, i * 4 + j + 1, i * 4 + j + 5, i * 4 + j + 4) for i in range(n - 1) for j in range(3)]
        put(v, f, 'vane', 60)
        put(v - (0, 0, .06), [q[::-1] for q in f], 'vane', 60)
        tube([(.3, y, 0) for y in (-9.4, -7, -3.8)], .09, 'bone', 5)
for zz in (-9.0, -4.1):
    s = np.arange(5 * 10 + 1) / 10 * 2 * np.pi
    tube(np.c_[np.cos(s) * .42, np.sin(s) * .42, zz + s / 31.4 * .5], .06, 'cord', 5)


def vane(d):
    d.c[:], d.r[:] = rgb('9a6a45'), .75
    r = np.hypot(d.p[:, 0], d.p[:, 1])
    s = np.sin((d.p[:, 2] + r * 1.1) * 26)
    d.tone(s * .16 + d.fuzz(.8, 1, 3) * .2)
    d.h += s * .006
    d.lay(rgb('4a2a1a'), ramp(np.abs((d.p[:, 2] + r + .3 * d.fuzz(1, 3)) % 1.5 - .75), .26, .16) * .7)
    dirt(d, .4, seed=5)


STUFF = dict(shaft=wood(rgb('49301c'), 1, (9, 9, 1), .5, .7), wire=metal(rgb('a8683a'), .3, .7, 3, .8), steel=metal(rgb('9a968c'), .35, .7, 5), bone=plastic(rgb('b9ac84'), .55, 7, .9), vane=vane, cord=plastic(rgb('2c2119'), .8, 9))
finish('war_dart', STUFF, 1024, sight=(2., .6, .25), lower=False, centre=False)
photograph('war_dart', {'a': ((-9, -26, 6), (0, 0, .4), 40, SIZE), 'n': ((-5, -13, 7), (0, 0, 4.6), 40, SIZE)})
