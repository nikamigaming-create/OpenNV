"""A punch dagger: a broad blade, rusty near its root, on a T of worn iron with ribbed grips. Held at the origin, the blade away from the fist."""
from prop_kit import *
# the blade stands up: broad across x, thin across y
def blade(z):
    t = np.clip((z - 5.6) / 12.4, 0, 1)
    return 1.55 * (1 + .10 * np.sin(t * 2.6)) * (1 - t ** 3.2) ** .85 + .01, .30 * (1 - .75 * t)


rows = []
for z in np.r_[np.linspace(5.4, 16, 14), 16.8, 17.4, 17.8, 18.0]:
    w, h = blade(z)
    nick = .05 * np.sin(z * 5.1) * (z > 7) + .04 * np.sin(z * 11.7)
    rows.append([(w - max(0, nick), 0, z), (w * .62, h * .82, z), (w * .13, h, z), (w * .09, h * .72, z), (-w * .09, h * .72, z), (-w * .13, h, z), (-w * .62, h * .82, z), (-w + max(0, nick) * .6, 0, z),
                 (-w * .62, -h * .82, z), (-w * .13, -h, z), (-w * .09, -h * .72, z), (w * .09, -h * .72, z), (w * .13, -h, z), (w * .62, -h * .82, z)])
loft(rows, 'blade', True, True, 16)
with At((0, 0, 4.7)):                                                         # the collar with its two ears
    block((0, 0, 0), (1.15, .62, .55), 'iron', .18, 2)
    block((0, 0, .75), (1.75, .48, .32), 'iron', .16, 2)
    for s in (-1, 1):
        block((s * 1.75, 0, .95), (.30, .42, .42), 'iron', .16, 2)
        rivets([(s * .62, -.62, 0)], (0, -1, 0), .20, 'pin')
        rivets([(s * .62, .62, 0)], (0, 1, 0), .20, 'pin')
loft([np.c_[rounded(w, d, .28, 3), np.full(16, z)] for w, d, z in ((1.7, 1.0, .9), (1.15, .85, 1.7), (.98, .78, 2.8), (1.08, .8, 3.9), (1.5, .95, 4.3))], 'iron', False, False, 45)
# the grip across the hand: iron with two scales, fingers' hollows on its lower side
def bar(x):
    u = abs(x) / 5.4
    return .98 + .20 * math.cos(x * 2 * math.pi / 2.35) * .5 + .34 * max(0, u - .72) * 2.2, .80 + .12 * max(0, u - .7) * 3


rows = []
for x in np.linspace(-5.4, 5.4, 34):
    hz, hy = bar(x)
    low = .18 * math.cos(x * 2 * math.pi / 2.35)
    c = round_(18, .17)
    k = 1 if abs(x) < 5.2 else .86
    rows.append(np.c_[np.full(18, x), c[:, 0] * hy * k, c[:, 1] * hz * k - np.where(c[:, 1] < 0, low, 0) * 1.0])
loft(rows, 'grip', True, True, 50)
for s in (-1, 1):
    for x in (s * 4.55, s * 1.75):
        for y in (-1, 1):
            rivets([(x, y * bar(x)[1] * .97, .1)], (0, y, 0), .26, 'pin')
    strap([(s * 5.05, math.cos(t) * 1.02, math.sin(t) * 1.26) for t in np.linspace(0, 2 * np.pi, 21)[:-1]], .55, .16, 'iron', [(0, math.cos(t), math.sin(t)) for t in np.linspace(0, 2 * np.pi, 21)[:-1]], closed=True)


def steel(d):
    metal(rgb('b9b8b2'), .26, .5, 1, .5)(d)
    z = d.p[:, 2]
    d.h += d.noise(.05, 5, (1, 1, 12)) * .0014
    near = ramp(z, 12.5, 6.2) + .55 * d.fuzz(2.2, 7, 5)
    r = ramp(near, .45, .85)
    d.lay(rgb('7a421f') * (.8 + .5 * (d.fuzz(.4, 9, 3)[:, None] * .5 + .5)), r * .92, .88, .1)
    d.lay(rgb('a8602c'), ramp(d.fuzz(.8, 11, 4), .35, .8) * r * .7, .9, 0)
    d.h += r * .012 * d.noise(.10, 13)
    w = 1.55
    d.lay(rgb('e4e4e0'), ramp(np.abs(d.p[:, 0]), w * .66, w * .86) * (1 - r) * .6, .16, 1)


STUFF = dict(blade=steel, iron=rusted(rgb('5e5a55'), .42, 21, .8, .45, big=2.4, metal_=.7), grip=rusted(rgb('54524e'), .40, 31, .9, .5, big=2.6, metal_=.6), pin=metal(rgb('9a8f7e'), .4, .7, 41))
finish('push_dagger', STUFF, 1024, sight=(2., .6, .3), lower=False, centre=False)
P = SIZE
photograph('push_dagger', {'a': ((-22, -44, 22), (0, 0, 7), 32, P), 'n': ((10, -20, 12), (0, 0, 4), 40, P)})
