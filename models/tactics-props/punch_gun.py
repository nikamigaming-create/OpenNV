"""A punch gun: two short shot barrels in a clamp of blued steel over the fist, a plunger in front that fires them when it hits; on a brown leather gauntlet."""
from glove_kit import *
solid(cuffed(-14.6), (-16.4, -6.5, -6.5), (8.6, 7.4, 7.6), .19, 8000, 'leather')
hoop(-8.2, 3.5, 2.2, .3, 'strap', y=-.1)
hoop(-11.6, 3.8, 1.2, .26, 'strap')
hoop(-14.3, 4.15, .7, .22, 'strap')
rivets([(-8.2, -3.42, z) for z in (-1.6, 1.6)], (0, -1, 0), .36, 'brass')
block((1.6, -4.0, 0), (4.4, .8, 4.6), 'steel', .3, 2)                          # the plate on the back of the hand
a = np.linspace(-2.45, .55, 21)
for x in (-1.4, 3.6):
    strap(np.c_[np.full(21, x), np.sin(a) * -0 - 3.4 + 0 * a, a * 0] + np.c_[0 * a, 3.55 * (1 + np.sin(a - .62)) * .95, 5.0 * np.cos(a - .62)], 1.3, .3, 'steel', np.c_[0 * a, np.sin(a - .62), np.cos(a - .62)])
for z in (-2.15, 2.15):                                                       # barrels
    with At((-2.4, -6.1, z), upon((1, 0, 0))):
        lathe([(.02, -1.2), (1.3, -1.1), (1.75, -.6), (1.75, 2.0), (1.55, 2.3), (1.55, 9.6), (1.8, 9.8), (1.8, 11.2), (1.5, 11.4), (1.12, 11.4), (1.1, 10.6), (1.1, 4), (.02, 3.8)], 'steel', 28, 35, False, False)
        lathe([(1.76, .2), (1.95, .35), (1.95, .9), (1.76, 1.05)], 'brass', 28, 40, False, False)
    for x in (-1.6, 3.4):
        block((x, -5.0, z), (.75, .8, 1.5), 'steel', .2, 1)
        with At((x, -6.1, z), upon((1, 0, 0))):
            lathe([(1.7, -.5), (2.1, -.35), (2.1, .35), (1.7, .5)], 'steel', 28, 35, False, False)
    with At((-4.4, -6.4, z)):                                                 # hammers
        cut_ = [(-.9, -.3), (.9, -.3), (.9, .7), (-.1, 1.0), (-1.3, 1.8), (-1.6, 1.4), (-1.0, .6)]
        with At((0, 0, 0), np.stack([(1., 0, 0), (0, -1., 0), (0, 0, -1.)], 1)):
            slab([np.array(cut_)], -.38, .38, 'steel', .1)
block((3.2, -6.9, 0), (3.2, .5, .7), 'steel', .2, 1)
with At((4.8, -2.4, 0), upon((1, 0, 0))):                                     # the plunger over the knuckles
    for z in (-2.9, 2.9):
        tube([(0, 0, 0) if False else (z, 0, -1.6), (z, 0, 5.2)], .34, 'steel', 9)
        t = np.arange(6 * 10 + 1) / 10 * 2 * np.pi
        tube(np.c_[z + np.cos(t) * .62, np.sin(t) * .62, .2 + t / 37.7 * 3.6], .13, 'brass', 5)
block((10.2, -2.4, 0), (.55, 1.5, 4.4), 'steel', .3, 2)
for y in (-3.2, -1.6):
    for z in np.linspace(-3.6, 3.6, 5):
        with At((10.7, y, z), upon((1, 0, 0))):
            lathe([(.55, 0), (.45, .3), (.02, .95)], 'steel', 4, 20, False, False)
for s in (-1, 1):
    pipe([(6.2, -5.4, s * 3.0), (5.0, -6.0, s * 4.6), (1.0, -5.0, s * 5.2), (-1.4, -4.2, s * 4.8)], .28, 'brass', 7, 1.2, 4)
with At((-3.8, -4.2, 0), FRONT):
    slab([rounded(2.6, 5.4, .5, 3)], 0, .5, 'steel', .15)
    rivets([(0, y, .5) for y in (-1.8, 0, 1.8)], (0, 0, 1), .32, 'brass')
STUFF = dict(leather=worn_leather('7a4c28', 1, 'a07a52'), strap=leather(rgb('4a2d19'), 5, .8, worn=rgb('7d5a3c')), steel=metal(rgb('45483f'), .34, .8, 7, 1.), brass=metal(rgb('a47a48'), .32, .7, 9, .7))
finish('punch_gun', STUFF, 1024, sight=(2.5, .7, .3), lower=False, centre=False)
photograph('punch_gun', {'a': ((22, -38, 18), (-1, -1.5, 0), 40, SIZE), 'n': ((20, -18, 14), (2, -4, 0), 42, SIZE), 'b': ((14, 36, 16), (-1, 0, 0), 38, SIZE)})
