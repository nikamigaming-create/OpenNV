"""The general's locket: a dented steel capsule with a threaded cap on a chain of thick links, dropped in a heap."""
from chain_kit import *
with At((-3.6, -.6, 1.12), upon((1, -.28, -.02))):
    p = [(.02, -3.0), (.85, -3.0), (1.05, -2.85), (1.12, -2.6), (1.12, -2.0), (1.0, -1.9)]
    p += [(1.02, -1.75), (1.02, .7), (1.0, .85)]
    p += [(1.12, .95), (1.15, 1.1), (1.15, 1.9), (1.05, 2.25), (.8, 2.5), (.45, 2.62), (.45, 2.75), (.02, 2.8)]
    lathe(p, 'steel', 32, 32, False, False)
    for k in range(22):
        t = k * math.pi / 11
        block((math.cos(t) * 1.14, math.sin(t) * 1.14, 1.5), (.05, .07, .36), 'steel', .02, 0, turned(z=math.degrees(t)))
    a = np.linspace(0, 2 * np.pi, 17)[:-1]
    tube(np.c_[np.cos(a) * .42, 0 * a, 3.05 + np.sin(a) * .42], .12, 'steel', 7, closed=True)
chain([(-.6, -1.5, 0), (.6, -1.6, 0), (2.2, -.4, 0), (1.5, 1.6, 0), (2.6, 2.8, 0), (5.4, 2.0, 0), (6.6, .4, 0), (4.4, -.6, 0), (1.6, -2.0, 0), (.4, -3.0, 0), (-.9, -2.2, 0)], .95, .62, .11, 'steel', 3)


def steel(d):
    metal(rgb('8c8a84'), .30, .8, 1, .9)(d)
    d.lay(rgb('4b3a2c'), ramp(d.fuzz(.9, 3, 5) + d.deep * .6, .35, .9) * .55, .7, .4)
    q = d.p - (-3.6, -.6, 1.12)
    s = q @ (np.array([1, -.28, 0]) / math.hypot(1, .28))
    line = np.maximum(ramp(np.abs(s + 1.3), .06, .02), ramp(np.abs(s - .35), .06, .02)) * (np.linalg.norm(q, axis=1) < 3.2)
    d.h -= line * .02
    d.lay(rgb('2a2620'), line * .8, .7)


finish('general_locket', dict(steel=steel), 1024, sight=(.8, .5, .12))
photograph('general_locket', {'a': ((-3, -17, 12), (1, 0, .4), 40, SIZE)})
