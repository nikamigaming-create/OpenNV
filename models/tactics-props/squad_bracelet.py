"""A bracelet of the Brotherhood: a brown leather band with a buckle, a dark case with a striped plate that machines read, two small keys below it and a coloured cloth tab."""
from prop_kit import *
LOOK = globals().get('LOOK', 'blue')
a = np.linspace(-.62, 2 * math.pi - 1.30, 49) - math.pi / 2 + .34               # open at one side: the ends pass each other
q = np.c_[np.cos(a) * 3.5 * (1 + .10 * np.linspace(1, 0, 49) ** 3), np.sin(a) * 2.9 * (1 + .12 * np.linspace(0, 1, 49) ** 3), np.full(49, 1.25)]
d = np.gradient(q, axis=0)
strap(q, 2.2, .26, 'leather', np.c_[d[:, 1], -d[:, 0], 0 * a])
top = np.array([0, 2.98, 1.25])
UPW = np.stack([(-1., 0, 0), (0, 0, 1.), (0, 1., 0)], 1)
with At(top, UPW):
    slab([rounded(4.4, 2.7, .3, 3), rounded(3.7, 1.9, .15, 2)], -.12, .62, 'case', .1)
    slab([rounded(3.8, 2.0, .15, 2)], -.12, .42, 'plate', .03)
    PARTS[-1]['own'] = None
    for x in (-.75, .75):                                                     # keys on small rings
        with At((x, -1.42, .2)):
            t = np.linspace(0, 2 * np.pi, 13)[:-1]
            tube(np.c_[np.cos(t) * .2, np.sin(t) * .2 - .1, 0 * t], .06, 'steel', 6, closed=True)
            block((0, -.5, 0), (.17, .26, .09), 'steel', .05, 1)
            block((.10, -.72, 0), (.10, .06, .09), 'steel', .02, 0)
    for s in (-1, 1):
        for t in (-1, 1):
            screw((s * 2.02, t * 1.12, .62), r=.12, high=.06, material='steel')
        slab([rounded(.5, 2.5, .15, 2, (s * 2.35, 0))], -.2, .3, 'case', .06)
for k0, k1 in ((14, 19), (31, 35)):                                           # cloth tabs in the colour of the squad
    strap(np.array([p + np.array([math.cos(b), math.sin(b), 0]) * .16 for p, b in zip(q[k0:k1], a[k0:k1])]), 1.5, .12, 'tab', np.c_[np.cos(a[k0:k1]), np.sin(a[k0:k1]), 0 * a[k0:k1]])
e, t = q[-1], d[-1] / np.linalg.norm(d[-1])                                   # the buckle at one end
with At(e + t * .25, np.stack([t, np.array([0, 0, 1.]), np.cross(t, (0, 0, 1.))], 1)):
    slab([rounded(1.1, 2.7, .25, 3), rounded(.6, 2.2, .15, 3)], -.12, .12, 'steel', .05)
    tube([(-.35, 0, .1), (.55, 0, .16)], .07, 'steel', 6)
for k in range(5):                                                            # holes with rings at the other
    p, b = q[1 + k * 2], a[1 + k * 2]
    w = np.array([math.cos(b), math.sin(b), 0])
    with At(p + w * .12, upon(w)):
        lathe([(.2, 0), (.2, .06), (.11, .07), (.10, .02), (.02, .02)], 'steel', 10, 40, False, False)
hide = leather(rgb('6b3420'), 1, .7, worn=rgb('a06444'))


def band(d):
    hide(d)
    s = np.abs(np.abs(d.p[:, 2] - 1.25) - .88)
    k = (np.arctan2(d.p[:, 1], d.p[:, 0]) * 11) % 1 < .6
    d.h += ramp(s, .06, .03) * k * .012
    d.lay(rgb('b08a5c'), ramp(s, .06, .03) * k * .8, .8)


def plate(d):
    d.c[:], d.r[:], d.k[:] = rgb('c9ccd0'), .25, .5
    x = d.p[:, 0] + 2
    bars = np.sin(x * 23) + np.sin(x * 14.3 + 1) + np.sin(x * 37 + 2) > .4
    d.lay(rgb('6b6f75'), bars * (np.abs(d.p[:, 2] - 1.25) < .8) * .75, .4)
    dirt(d, .3, seed=3)


STUFF = dict(leather=band, case=plastic(rgb('26282a'), .4, 5), plate=plate, steel=metal(rgb('a3a19a'), .3, .7, 7), tab=plastic(rgb(dict(blue='1c2fb0', green='1f7a30', red='a81c18', white='c9c9c2', yellow='c4a020')[LOOK]), .85, 9))
finish('squad_bracelet_' + LOOK, STUFF, 512, sight=(1., .5, .15))
photograph('squad_bracelet_' + LOOK, {'a': ((-7, 11, 9), (0, .4, 1.2), 40, SIZE), 'b': ((6, -14, 8), (0, 0, 1.2), 40, SIZE)})
