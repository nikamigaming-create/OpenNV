"""A round tin basin let into the ground: a dented dish with a grate at its bottom and a small hand pump beside the grate."""
from prop_kit import *
UNIT[0] = 2.5                                                                 # 1.75 m is 70
pick = np.random.default_rng(3)
dents = [(pick.uniform(8, 27), pick.uniform(0, 6.28), pick.uniform(2, 5), pick.uniform(-.7, .5)) for _ in range(16)]


def ring(r, z, n=72, dent=0.):
    t = np.linspace(0, 2 * np.pi, n + 1)[:-1]
    x, y = np.cos(t) * r, np.sin(t) * r
    h = sum(d * np.exp(-((x - a * math.cos(b)) ** 2 + (y - a * math.sin(b)) ** 2) / w ** 2) for a, b, w, d in dents)
    return np.c_[x, y, z + dent * h]


loft([ring(7.0, .5), ring(7.6, .9), ring(12, 1.1, dent=.6), ring(17, 1.7, dent=1), ring(22, 2.8, dent=1), ring(26.5, 4.6, dent=1), ring(30, 7.0, dent=.8), ring(32, 9.2, dent=.2), ring(32.8, 9.9), ring(33.8, 10.2), ring(34.7, 9.8), ring(35, 9.0), ring(34.4, 8.2), ring(33.6, 6), ring(31.4, 2.4), ring(29, 0)], 'tin', False, True, 40)
block((0, 0, .15), (6, 6, .15), 'black', .05, 0)
with At((0, 0, 1.0)):                                                         # the grate
    lathe([(5.9, -.4), (5.9, .3), (6.4, .55), (7.4, .5), (7.7, .1), (7.7, -.4)], 'iron', 40, 35, False, False)
    for x in np.linspace(-4.6, 4.6, 7):
        block((x, 0, .1), (.32, math.sqrt(36 - x * x), .28), 'iron', .08, 0)
    block((0, 0, -.1), (5.8, .4, .25), 'iron', .08, 0)
    for a in range(4):
        screw((math.cos(a * 1.57 + .7) * 6.9, math.sin(a * 1.57 + .7) * 6.9, .5), r=.42, high=.25, material='rivet')
with At((-9.4, 3.4, 1.0)):                                                    # the pump
    lathe([(3.0, -.4), (3.0, .5), (2.4, .9), (1.6, 1.1), (1.45, 1.8), (1.45, 7.6), (1.9, 8.0), (1.9, 9.2), (1.3, 9.8), (.9, 10.4), (.4, 10.8), (.4, 12.8), (.02, 12.9)], 'iron', 20, 35, False, False)
    rivets([(math.cos(a) * 2.5, math.sin(a) * 2.5, .8) for a in np.arange(6) * 1.047], (0, 0, 1), .32, 'rivet')
    pipe([(1.0, -.2, 7.0), (4.6, -.8, 7.2), (6.6, -1.4, 6.8), (6.9, -1.5, 4.6)], .75, 'iron', 10, 1.6, 4)
    lathe_ = At((6.9, -1.5, 4.0))
    with lathe_:
        lathe([(.95, .9), (1.05, .6), (1.05, 0), (.8, 0), (.7, .6)], 'iron', 14, 35, False, False)
    pipe([(0, 0, 12.4), (-2.6, 1.0, 12.8), (-6.2, 2.4, 11.6), (-7.4, 2.8, 8.2)], .45, 'iron', 8, 1.6, 4)
    with At((-7.4, 2.8, 7.4), upon((-.28, .1, .9))):
        lathe([(.02, -.8), (.75, -.6), (.85, .3), (.6, 1.1), (.4, 1.2)], 'wood', 12, 45, False, False)
    block((0, 0, 11.6), (.9, .5, 1.0), 'iron', .15, 1)
for a in np.arange(12) * 30:                                                  # bolted to the ground
    t = math.radians(a)
    rivets([(math.cos(t) * 33.8, math.sin(t) * 33.8, 10.15)], (0, 0, 1), .5, 'rivet')


def tin(d):
    r = np.hypot(d.p[:, 0], d.p[:, 1])
    d.c[:], d.r[:], d.k[:] = rgb('8e938c'), .42, .75
    a, b, c = d.fuzz(5., 1, 5), d.fuzz(1.3, 3, 4), d.fuzz(.4, 5, 3)
    d.tone(a * .22 + b * .14 + c * .08)
    spangle = d.fuzz(1.8, 7, 2)
    d.r += .12 * spangle
    line = ramp(np.abs(r - 21 + 1.4 * a), .7, .2)                             # where the water stood
    d.lay(rgb('5d5846'), ramp(r + 2.2 * a, 22, 12) * .55, .7, .2)
    d.lay(rgb('cfcbb8'), line * .5, .8, .1)
    d.lay(rgb('6a4327'), ramp(b + d.edge * .5 + .4 * a, .55, .85) * .75, .85, .1)
    d.lay(rgb('b98f78'), ramp(r, 33.4, 34.6) * .45, .5, .6)
    d.lay(rgb('2a2a22'), ramp(r + a * 1.5, 11, 8) * .6, .4)
    d.h += c * .01 - ramp(b, .55, .85) * .03
    d.lay(rgb('cfd2cc'), d.scratches(6., 9, many=.6) * .5, .35, .8)
    dirt(d, .6, seed=11)


STUFF = dict(tin=tin, iron=rusted(rgb('55564f'), .4, 21, .8, .5, big=2.5, metal_=.5), black=plastic(rgb('050505'), .9, 23), rivet=metal(rgb('8d8478'), .45, .8, 25), wood=wood(rgb('5a3c26'), 27, (1, 1, 6)))
finish('drain_basin', STUFF, 2048, sight=(7., .9, .4), centre=False)
V = SIZE
photograph('drain_basin', {'a': ((-50, -95, 78), (0, 0, 2), 38, V), 'n': ((-24, -34, 24), (-4, 0, 4), 40, V)})
