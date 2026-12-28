"""A bag of powder as big as a fist: coarse sacking pulled tight over a ball, tied crosswise with leather straps, a tuft and a fuse on top."""
from prop_kit import *
rows = []
for z in np.linspace(-1, 1, 25):
    t = np.linspace(0, 2 * np.pi, 41)[:-1]
    r = max(0, 1 - abs(z) ** 2.3) ** .5
    squeeze = 1 - .055 * np.exp(-(np.sin(2 * t) / .22) ** 2) * (r > .2)       # the straps bite
    belt = 1 - .05 * math.exp(-((z + .12) / .12) ** 2)
    lump = 1 + .03 * np.sin(3 * t + 4 * z) + .02 * np.sin(5 * t - 3 * z)
    rr = 5.3 * r * squeeze * belt * lump + .02
    rows.append(np.c_[np.cos(t) * rr, np.sin(t) * rr, np.full(40, 4.6 + z * 4.6 * (1 - .06 * (z > 0)))])
loft(rows, 'sack', True, True, 80)
def skin(t, z):
    r = max(0, 1 - abs(z) ** 2.3) ** .5 * 5.3 * .965
    return np.array([math.cos(t) * r, math.sin(t) * r, 4.6 + z * 4.5])


for k in range(4):
    t = k * math.pi / 2
    q = [skin(t, z) for z in np.linspace(-.985, .985, 21)]
    strap(q, 1.05, .22, 'strap', [np.array(p) - (0, 0, 4.6) for p in q])
q = [skin(t, -.12) * (.985, .985, 1) for t in np.linspace(0, 2 * np.pi, 41)[:-1]]
strap(q, 1.25, .24, 'strap', [p - (0, 0, 4) for p in q], closed=True)
for k in range(4):                                                            # a rivet where they cross
    t = k * math.pi / 2
    c = skin(t, -.12)
    with At(c * (1.02, 1.02, 1), upon((math.cos(t), math.sin(t), 0))):
        lathe([(.42, 0), (.42, .12), (.28, .24), (.02, .27)], 'brass', 12, 45, False, False)
loft([np.c_[np.cos(a) * r * (1 + .16 * np.sin(a * 7)), np.sin(a) * r * (1 + .16 * np.sin(a * 7)), np.full(28, z)] for a in [np.linspace(0, 2 * np.pi, 29)[:-1]] for r, z in ((1.3, 8.6), (.62, 9.3), (.58, 9.7), (1.15, 10.5), (1.5, 11.1), (1.3, 11.0), (.5, 10.2))], 'sack', False, True, 70)
t = np.linspace(0, 3 * 2 * np.pi, 40)
tube(np.c_[np.cos(t) * .72, np.sin(t) * .72, 9.25 + t / 18.8 * .6], .13, 'cord', 6)
tube(curve([(0, 0, 10), (.2, -.1, 11.4), (.9, -.5, 12.4), (1.5, -.4, 12.1)], .25), .17, 'cord', 6)


def sack(d):
    d.c[:], d.r[:] = rgb('b0934f'), .93
    t = np.arctan2(d.p[:, 1], d.p[:, 0])
    u, v = t * 4.6 / .17, d.p[:, 2] / .17
    weave = np.where((np.floor(u) + np.floor(v)) % 2 > 0, np.sin((u % 1) * np.pi), np.sin((v % 1) * np.pi))
    d.h += weave * .016
    d.tone(weave * .22 - .12)
    a, b = d.fuzz(2.5, 1, 4), d.fuzz(.7, 3, 4)
    d.tone(a * .2 + b * .1)
    d.lay(rgb('5b4322'), ramp(a + b * .6, .3, 1.) * .6)
    d.lay(rgb('2a2119'), ramp(d.deep + .3 * b, .2, .9) * .6)
    d.lay(rgb('241d18'), ramp(b + a * .5, .72, .9) * .6)                      # powder has come through
    dirt(d, .4, seed=5)


STUFF = dict(sack=sack, strap=leather(rgb('50301c'), 7, .7), brass=metal(rgb('9c7d42'), .35, .7, 9), cord=plastic(rgb('6d5c40'), .9, 11))
finish('powder_bag', STUFF, 1024, sight=(3., .7, .3))
photograph('powder_bag', {'a': ((-13, -26, 17), (0, 0, 5), 34, SIZE), 'n': ((-7, -13, 11), (0, 0, 6), 40, SIZE)})
