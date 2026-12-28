"""A black glove, its fingers spread; every finger ends in a long steel claw held by a plated thimble. Worn on the right hand."""
from glove_kit import *
tips = []
solid(cuffed(-12.4, 'open', tips=tips), (-14.5, -6.5, -7), (13.5, 8.4, 8.4), .19, 9500, 'leather')
for k, (p, d) in enumerate(tips):
    r = (.98, 1.02, .98, .88, 1.08)[k]
    with At(p - d * 1.5, upon(d)):                                            # the thimble in three rings
        lathe([(r * 1.12, -.5), (r * 1.2, -.3), (r * 1.2, .3), (r * 1.08, .4), (r * 1.14, .55), (r * 1.14, 1.2), (r * 1.0, 1.3), (r * 1.04, 1.45), (r * .98, 2.1), (r * .62, 2.7), (.02, 2.9)], 'steel', 20, 40, False, False)
    side = np.array([0, 0, 1.]) if k < 4 else np.array([-.45, .1, .89])
    side = side - d * (side @ d)
    side /= np.linalg.norm(side)
    inward = np.cross(side, d)
    if inward[0] > 0:
        inward = -inward
    n = 5.6 if k < 4 else 5.0
    q = curve([p - d * .4, p + d * n * .35 + inward * -.25, p + d * n * .7 + inward * .5, p + d * n * .95 + inward * 1.9], .5)
    u = np.linspace(0, 1, len(q))
    claw(q, .78 * (1 - u ** 1.6) ** .85 + .02, .34 * (1 - .85 * u), 'blade', side)
for z, x, r in FINGERS:                                                       # plates over the knuckles and first joints
    block((x + .1, -3.1, z), (1.15, .34, .82), 'steel', .22, 2)
    block((x + 2.6, -2.9, z * 1.13), (.85, .3, .72), 'steel', .2, 2)
    tube([(x + 1.2, -3.15, z * 1.04), (x + 1.8, -3.1, z * 1.09)], .2, 'steel', 6)
for k in range(3):
    hoop(-7.4 - k * 2.1, 3.3 + k * .24, 1.0, .24, 'strap', y=-.1)
    with At((-7.4 - k * 2.1, -3.15 - k * .2, .4), FRONT):
        slab([rounded(1.6, 1.5, .3, 3), rounded(1.0, .9, .2, 3)], 0, .3, 'steel', .07)
STUFF = dict(leather=worn_leather('1b1a1a', 1, '4e4a46'), strap=leather(rgb('141313'), 5, .8, worn=rgb('453f3a')), steel=metal(rgb('7d8084'), .26, .7, 7, .8), blade=metal(rgb('c2c5c9'), .17, .5, 9, .4))
finish('finger_claws', STUFF, 1024, sight=(2., .7, .3), lower=False, centre=False)
photograph('finger_claws', {'a': ((16, -40, 20), (0, 0, 0), 38, SIZE), 'b': ((26, 32, 16), (1, 0, 0), 38, SIZE)})
