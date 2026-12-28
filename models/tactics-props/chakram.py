"""A chakram: a ring of steel ground sharp outside, thick inside, engraved all round, with three finger holds bound in leather on its inner side."""
from prop_kit import *
a = np.linspace(0, 2 * np.pi, 97)[:-1]


def ring(r, y):
    """It is held at its lower rim: the ring stands upright over the hand."""
    return np.c_[np.sin(a) * r, np.full(96, y), 11.6 - np.cos(a) * r]


rows = [ring(12.5, 0), ring(11.9, -.24), ring(10.7, -.52), ring(10.3, -.62), ring(9.9, -.5), ring(9.55, -.42), ring(9.4, 0), ring(9.55, .42), ring(9.9, .5), ring(10.3, .62), ring(10.7, .52), ring(11.9, .24), ring(12.5, 0)]
loft(rows, 'steel', False, False, 24)
for k in range(-2, 3):                                                        # a binding for the hand
    t = np.linspace(0, 2 * np.pi, 25)
for k in range(26):
    u = (k - 12.5) * .055
    c = np.array([math.sin(u) * 10.75, 0, 11.6 - math.cos(u) * 10.75])
    e, f = np.array([math.sin(u), 0, -math.cos(u)]), np.array([0, 1., 0])
    t = np.linspace(0, 2 * np.pi, 15)[:-1]
    tube([c + e * math.cos(q) * 1.42 + f * math.sin(q) * .70 + np.array([math.cos(u), 0, math.sin(u)]) * .10 * math.sin(q) for q in t], .33, 'leather', 6, closed=True)


def steel(d):
    metal(rgb('a9a698'), .26, .7, 1, .8)(d)
    x, z = d.p[:, 0], d.p[:, 2] - 11.6
    r, t = np.hypot(x, z), np.arctan2(z, x)
    band = ramp(r, 10.0, 10.15) * ramp(r, 11.75, 11.6)
    v = (r - 10.9) / .8
    cell = t * 24 / (2 * np.pi)
    u = (cell % 1 - .5) * 2.9 / .8
    s = np.where(np.floor(cell) % 2 > 0, 1, -1)
    q, w = np.hypot(u - .3, v * s - .1), np.arctan2(v * s - .1, u - .3)
    scroll = ramp(np.abs(((q * 1.7 - w / (2 * np.pi)) % 1) - .5), .20, .30) * ramp(q, 1.25, 1.1)
    leaf = ramp(np.abs(v * s + .55 * np.sin(u * 1.8)), .10, .2)
    cut = np.maximum(1 - leaf, scroll * .9) * band
    line = np.maximum(ramp(np.abs(r - 10.0), .07, .03), ramp(np.abs(r - 11.72), .07, .03))
    d.h -= np.maximum(cut, line) * .05
    d.lay(rgb('2b2822'), np.maximum(cut, line) * .85, .7, .4)
    d.lay(rgb('d2d2cc'), ramp(r, 11.9, 12.1) * .7, .14, 1.)
    d.lay(rgb('6b4a2e'), ramp(d.fuzz(1.6, 5, 5) + .4 * d.fuzz(.4, 7, 3), .55, .85) * .5, .8, .2)


STUFF = dict(steel=steel, leather=leather(rgb('4a2f1c'), 9, .7))
finish('chakram', STUFF, 1024, sight=(2., .6, .25), lower=False, centre=False)
photograph('chakram', {'a': ((-16, -40, 24), (0, 0, 11.5), 38, SIZE), 'n': ((-3, -15, 7), (2, 0, 3), 44, SIZE)})
