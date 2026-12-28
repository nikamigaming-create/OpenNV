"""Tiger claws: a ribbed guard on the wrist, a steel band across the palm side of the hand with four short hooked claws. Worn on the right hand over a thin glove."""
from glove_kit import *
solid(cuffed(-14.5), (-16, -6.5, -6.5), (8.6, 7.4, 7.6), .19, 8500, 'leather')
for k in range(6):                                                            # plates of the guard overlap like a lobster's
    hoop(-7.6 - k * 1.15, 3.36 + k * .16, 1.35, .26, 'steel', y=-.1)
    hoop(-7.05 - k * 1.15, 3.44 + k * .16, .28, .22, 'steel', y=-.1)
hoop(-14.3, 4.2, .8, .22, 'strap')
hoop(-7.0, 3.32, .7, .3, 'strap', y=-.1)
a = np.linspace(0, 2 * np.pi, 41)[:-1]                                        # the band round the hand
w = np.c_[0 * a, np.cos(a), np.sin(a)]
strap(np.c_[np.full(40, 1.7), np.cos(a) * 3.25 - .55, np.sin(a) * 5.05 + .1], 1.7, .3, 'steel', w, closed=True)
block((1.9, -3.9, 0), (.95, .38, 4.0), 'steel', .2, 2)
for z in (-3.0, -1.0, 1.0, 3.0):
    with At((1.9, -4.3, z)):
        block((0, 0, 0), (.8, .45, .42), 'steel', .15, 1)
        tube([(0, 0, -.62), (0, 0, .62)], .22, 'bolt', 8)
    q = curve([(1.6, -4.4, z), (3.8, -5.6, z), (6.6, -5.4, z), (8.9, -3.7, z), (10.0, -1.4, z)], .5)
    u = np.linspace(0, 1, len(q))
    claw(q, .52 * (1 - u ** 2.2) ** .8 + .02, .17 * (1 - .8 * u), 'blade')
with At((-9.8, -3.6, 1.2), FRONT):
    slab([rounded(2.2, 1.9, .4, 3), rounded(1.4, 1.1, .25, 3)], 0, .5, 'steel', .1)
    tube([(0, -.85, .5), (0, .85, .52)], .11, 'steel', 6)
for s in (-1, 1):
    strap([(-7.2, -2.7, s * 2.0), (-3.4, -3.35, s * 2.6), (.9, -3.75, s * 2.4)], .95, .2, 'strap', [(0, -1, 0)] * 3)
    rivets([(-6.8, -2.95, s * 2.0), (.6, -3.92, s * 2.4)], (0, -1, 0), .3, 'bolt')
STUFF = dict(leather=worn_leather('4a3524', 1, '7d6148'), strap=leather(rgb('1d1b1a'), 5, .8, worn=rgb('4f4842')), steel=metal(rgb('4c4d50'), .34, .8, 7, 1.), blade=metal(rgb('a9a9a6'), .22, .6, 9, .5), bolt=metal(rgb('8f8a80'), .35, .7, 11))
finish('tiger_claws', STUFF, 1024, sight=(2., .7, .3), lower=False, centre=False)
photograph('tiger_claws', {'a': ((20, -36, 18), (-1, 0, 0), 38, SIZE), 'b': ((14, 34, 16), (-1, 0, 0), 38, SIZE)})
