"""A knife from another star: a split blade with a spear point, two curved wings at its root, an orange gilt guard and a spiked pommel."""
from prop_kit import *


def wing(points, wide, thick, material):
    """A flat curved blade along a line in the xz plane, sharp on both edges."""
    q = np.asarray(points, float)
    d = np.gradient(q, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    n = np.c_[d[:, 1], -d[:, 0]]
    rows = []
    for (x, z), (a, b), w, t in zip(q, n, wide, thick):
        rows.append([(x + a * w, 0, z + b * w), (x + a * w * .3, t, z + b * w * .3), (x - a * w * .3, t, z - b * w * .3), (x - a * w, 0, z - b * w), (x - a * w * .3, -t, z - b * w * .3), (x + a * w * .3, -t, z + b * w * .3)])
    loft(rows, material, True, True, 20)


for s in (-1, 1):                                                             # the split blade: two bars that meet in a spear point
    z = np.linspace(7.6, 21.5, 9)
    x = s * (.62 + .30 * np.sin((z - 7.6) / 13.9 * 3.1))
    wing(np.c_[x, z], np.linspace(.52, .42, 9), np.full(9, .19), 'blade')
tip = np.array([(0, 0), (.62, 0), (1.05, -.9), (2.25, -2.2), (1.7, .6), (.95, 3.4), (.35, 6.2), (0, 7.8)])
rows = []
for z, w, t in ((20.4, .95, .2), (20.0, 1.5, .1), (19.0, 2.2, .03), (20.9, 2.0, .16), (22.0, 1.55, .24), (24, 1.15, .24), (26, .72, .2), (27.6, .34, .12), (28.6, .02, .02)):
    rows.append([(w, 0, z), (w * .2, t, z), (-w * .2, t, z), (-w, 0, z), (-w * .2, -t, z), (w * .2, -t, z)])
loft(rows, 'blade', True, True, 20)
for s in (-1, 1):                                                             # wings
    u = np.linspace(0, 1, 13)
    wing(np.c_[s * (.9 + 6.6 * u ** .85), 7.0 + 8.6 * u ** 1.35 - 1.2 * np.sin(u * 3.1)], .95 * (1 - u ** 2.6) ** .8 + .02, .2 * (1 - .8 * u), 'blade')
    with At((s * 1.0, 0, 7.1), upon((0, -1, 0))):
        lathe([(.02, -.75), (.62, -.7), (.7, -.5), (.7, .5), (.62, .7), (.02, .75)], 'gilt', 18, 40, False, False)
    for y in (-1, 1):
        screw((s * 1.0, y * .75, 7.1), (0, y, 0), r=.32, high=.14, material='steel')
loft([np.c_[rounded(w, d, .5, 4), np.full(20, z)] for w, d, z in ((2.5, 1.9, 4.2), (3.2, 2.2, 4.6), (3.6, 2.2, 5.4), (3.9, 2.0, 6.6), (4.0, 1.7, 7.6), (3.0, 1.2, 8.6), (2.2, .8, 9.2))], 'gilt', True, True, 45)
for s in (-1, 1):                                                             # horns of the guard
    q = curve([(s * 1.6, 0, 5.0), (s * 2.7, 0, 5.2), (s * 3.3, 0, 6.2)], .3)
    tube(q, np.linspace(.5, .04, len(q)), 'gilt', 10)
lathe([(1.2, 4.3), (1.32, 3.8), (1.38, 1.5), (1.44, -.5), (1.38, -2.8), (1.22, -4.7), (1.15, -5.2)], 'grip', 24, 60, True, True)
t = np.arange(12 * 14 + 1) / 14 * 2 * np.pi
z = -4.8 + t / (24 * np.pi) * 8.8
r = np.interp(z, (-5.2, -2.8, -.5, 1.5, 3.8, 4.3), (1.15, 1.38, 1.44, 1.38, 1.32, 1.2)) + .02
tube(np.c_[np.cos(t) * r, np.sin(t) * r, z], .13, 'wire', 5)
lathe([(1.2, -4.8), (1.55, -5.0), (1.55, -5.5), (1.2, -5.8)], 'steel', 24, 40, True, True)
lathe([(math.sin(a) * 1.75, -7.2 - math.cos(a) * 1.75) for a in np.linspace(.05, 2.5, 10)], 'gilt', 24, 70, True, False)
for way in ((0, 0, -1), (1, 0, -.1), (-1, 0, -.1), (0, 1, -.1), (0, -1, -.1)):  # spikes
    with At(np.array([0, 0, -7.2]) + np.array(way) * 1.6, upon(way)):
        lathe([(.55, -.1), (.42, .3), (.16, 1.0), (.02, 1.6)], 'gilt', 10, 50, False, False)
STUFF = dict(blade=metal(rgb('b4b6c4'), .20, .5, 1, .4), gilt=metal(rgb('c07a30'), .26, .7, 3, .8), grip=leather(rgb('2e2d30'), 5, .6), wire=metal(rgb('8f9098'), .3, .7, 7), steel=metal(rgb('a9a9ac'), .28, .6, 9))
finish('winged_knife', STUFF, 1024, sight=(2., .7, .25), lower=False, centre=False)
photograph('winged_knife', {'a': ((-16, -46, 14), (0, 0, 10), 40, SIZE), 'n': ((-8, -20, 9), (0, 0, 7), 42, SIZE)})
