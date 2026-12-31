"""A lidded cup with two handles on a stepped foot of dark wood with a black step and a plate."""
from item_kit import *
from stuffs import *
# ----- the foot: a sloping block of wood, a black step
sq = lambda s, r, z, n=3: np.c_[rounded(2 * s, 2 * s, r, n), np.full(4 * (n + 1), z)]
loft([sq(6.6, .25, .0), sq(6.8, .35, .15), sq(6.8, .35, 1.0), sq(6.55, .3, 1.15), sq(6.45, .3, 1.2), sq(5.35, .25, 4.0), sq(5.2, .22, 4.1)], 'wood', True, True, 32)
loft([sq(4.75, .2, 4.08), sq(4.85, .25, 4.2), sq(4.85, .25, 5.0), sq(4.7, .2, 5.12)], 'black', False, True, 32)
block((0, 0, -.02), (6.0, 6.0, .06), 'felt', .03, 0)
Z = 5.1
# ----- the cup, turned in one piece with beads and a gadrooned foot
prof = [(3.7, 0), (3.85, .12), (3.85, .38), (3.6, .52), (3.3, .56), (3.0, .78), (2.0, 1.28), (1.15, 1.62), (.82, 1.95), (.74, 2.35), (.98, 2.52), (1.12, 2.62), (1.16, 2.74), (1.10, 2.86), (.96, 2.96), (.66, 3.1), (.60, 3.6), (.70, 3.95), (1.25, 4.15), (1.34, 4.3), (1.25, 4.45),
        (1.5, 4.7), (2.5, 5.5), (3.25, 6.6), (3.75, 8.0), (4.05, 9.8), (4.22, 11.8), (4.3, 13.2), (4.42, 13.3), (4.46, 13.5), (4.42, 13.7), (4.32, 13.8), (4.36, 14.6), (4.52, 15.0), (4.62, 15.15), (4.60, 15.35), (4.4, 15.42)]
with At((0, 0, Z)):
    lathe(prof, 'gold', 48, 38, False, False)
    lathe([(4.36, 15.3), (4.7, 15.44), (4.74, 15.62), (4.55, 15.74), (4.2, 15.8), (3.7, 16.3), (2.7, 17.1), (1.6, 17.6), (1.0, 17.75), (.74, 18.0), (.55, 18.3), (.50, 18.6), (.80, 18.85), (.98, 19.12), (1.04, 19.42), (.98, 19.75), (.82, 20.0), (.58, 20.18), (.25, 20.32), (.20, 20.5), (.01, 20.62)], 'gold', 40, 38, False, False)
    for k in range(20):                                                       # leaves that hold the bowl from below
        q = k * 2 * np.pi / 20
        pts = [(1.45, 4.62), (2.35, 5.28), (3.12, 6.3), (3.5, 7.3)] if k % 2 else [(1.45, 4.62), (2.35, 5.28), (2.95, 6.0)]
        p = np.array([((r + .04) * math.cos(q), (r + .04) * math.sin(q), z) for r, z in pts])
        tube(curve(p, .5), np.interp(np.linspace(0, 1, len(curve(p, .5))), [0, .55, .85, 1], [.16, .36, .30, .05]), 'gold', 6, flat=.45, up=(math.cos(q), math.sin(q), .4))
    for s in (-1, 1):                                                         # the handles: a swan's curve with a leaf and a scroll
        h = curve([(s * 4.2, 0, 13.9), (s * 5.0, 0, 15.0), (s * 6.3, 0, 15.3), (s * 7.2, 0, 14.4), (s * 7.25, 0, 12.6), (s * 6.4, 0, 10.4), (s * 5.2, 0, 8.6), (s * 4.5, 0, 7.4), (s * 4.55, 0, 6.6), (s * 5.1, 0, 6.35), (s * 5.45, 0, 6.8), (s * 5.2, 0, 7.15)], .28)
        t = np.linspace(0, 1, len(h))
        tube(h, np.interp(t, [0, .08, .3, .6, .85, 1], [.42, .30, .46, .36, .30, .26]), 'gold', 10, up=(0, 1, 0))
        with At((s * 4.25, 0, 13.8), upon((s, 0, .3))):
            lathe([(.62, -.1), (.70, .12), (.50, .35), (.3, .4)], 'gold', 14, 40, False, False)
        with At((s * 3.95, 0, 7.6), upon((s, 0, -.1))):
            lathe([(.55, -.35), (.62, .1), (.42, .4), (.3, .9)], 'gold', 14, 40, False, False)
        tip = h[len(h) // 5]
        tube([tip, tip + (s * .15, 0, .45), tip + (s * .5, 0, .85), tip + (s * .95, 0, .95)], [.34, .30, .18, .03], 'gold', 8, flat=.5, up=(0, 0, 1))
        with At(h[-1], turned(x=90)):
            lathe([(.01, -.42), (.38, -.3), (.42, 0), (.38, .3), (.01, .42)], 'gold', 12, 50, False, False)
# ----- the plate on the foot's front
n = np.array([0, -2.8, 1.1])
n = n / np.linalg.norm(n)
with At((0, -5.95 - .02, 2.55), np.stack([np.array([1., 0, 0]), np.cross(n, (1., 0, 0)), n], 1)):
    slab([rounded(7.4, 2.3, .15, 2)], 0, .14, 'plate', .04, weight=1.8)
    for s in (-1, 1):
        screw((s * 3.45, 0, .13), r=.15, high=.08, sides=8)
        for p in PARTS[-1:]:
            pass
plate = Label(os.path.join(WORK, 'cup_plate.npy'))


def gold(d):
    metal(rgb('c79a3e'), .20, .5, 261, .35, 1.2, .0004)(d)
    z = d.p[:, 2] - 5.1
    line = (ramp(np.abs(z - 12.1), .07, .03) + ramp(np.abs(z - 11.75), .05, .02) + ramp(np.abs(z - 8.6), .05, .02))
    line = line * (np.hypot(d.p[:, 0], d.p[:, 1]) < 4.45) * (np.hypot(d.p[:, 0], d.p[:, 1]) > 3.6)
    a = np.arctan2(d.p[:, 1], d.p[:, 0])
    wave = np.sin(a * 24) * .42 + 10.2
    vine = ramp(np.abs(z - wave), .10, .04) + ramp(np.hypot((a * 24 / np.pi % 2 - 1) * .55, z - 10.2 - .0), .22, .15)
    cut = np.clip(line + vine * (np.hypot(d.p[:, 0], d.p[:, 1]) > 3.7) * (np.hypot(d.p[:, 0], d.p[:, 1]) < 4.45), 0, 1)
    d.h -= cut * .012
    d.lay(rgb('4a3212'), cut * .65, .5, .8)
    tarnish = ramp(d.fuzz(3.2, 263, 5) + d.deep * .9 - d.edge * .25, .15, 1.0)
    d.lay(rgb('5a4418'), tarnish * .72, .42, .9)
    d.lay(rgb('2f2412'), ramp(d.deep, .25, .8) * .7, .6, .6)
    d.lay(rgb('8e5c2a'), ramp(d.fuzz(1.2, 265, 4), .7, 1.2) * .4, .35)


def plated(d):
    metal(rgb('c8b27a'), .28, .5, 267, .4)(d)
    m = plate.at(d.q[:, 0] / 7.0 + .5, d.q[:, 1] / 2.3 + .5) * ramp(d.fuzz(.8, 269, 3), 1.2, .6)
    d.h -= m * .008
    d.lay(rgb('2a1c10'), m * .9, .6, .2)


STUFF = dict(gold=gold, plate=plated, wood=wood(rgb('5a2a18'), 271, (9, 1, 1), .28, .5), black=plastic(rgb('1b1a1b'), .22, 273, .5), felt=rubber(rgb('27402a'), 275), screw=screw_head(rgb('b09040')))
finish('trophy_cup', STUFF, 1024, sight=(5., .6, .3))
V = (900, 720)
photograph('trophy_cup', {'a': ((-22, -58, 34), (0, 0, 12.5), 32, V), 'b': ((10, -26, 14), (1, 0, 10), 48, V), 'c': ((36, 40, 40), (0, 0, 12), 34, V), 'n': ((-6, -20, 9), (0, -3, 5), 44, V)})
