"""Three long thin claws that spring out of a dark steel cuff over the back of the hand; a fingerless glove under it. Worn on the right hand."""
from glove_kit import *
solid(cuffed(-13.0), (-15, -6.5, -6.5), (8.6, 7.4, 7.6), .19, 8000, 'leather')
def shell(p):
    """The cuff: smooth and bulging like the back of a beetle, open below."""
    q = p * (1, 1.05, 1)
    d = np.maximum(ellipsoid(q, (-9.0, -.6, 0), (6.6, 4.9, 5.2)), -ellipsoid(q, (-9.0, -.2, 0), (8.4, 4.15, 4.5)))
    d = np.maximum(d, p[:, 1] - 2.2)
    return np.maximum(d, -(p[:, 0] + 14.6))


solid(shell, (-15.5, -6.5, -6.5), (-1.5, 3.2, 6.5), .17, 5000, 'shell')
for x, r in ((-13.4, 4.4), (-6.2, 4.0)):
    hoop(x, r, .9, .24, 'strap')
block((-1.0, -3.7, 0), (2.6, .7, 2.9), 'steel', .3, 2)                         # the housing the claws come out of
for z in (-1.9, 0, 1.9):
    with At((1.5, -3.9, z), upon((1, -.12, 0))):
        lathe([(.62, -.6), (.62, .7), (.45, .95), (.3, .7)], 'steel', 14, 40, False, True)
    q = curve([(1.0, -3.9, z), (6, -4.7, z * 1.05), (13, -5.0, z * 1.12), (20, -4.2, z * 1.18), (27, -2.0, z * 1.22)], 1.4)
    u = np.linspace(0, 1, len(q))
    claw(q, .46 * (1 - u ** 3) ** .8 + .015, .13 * (1 - .75 * u), 'blade')
rivets([(x, -4.42, z) for x in (-2.8, .4) for z in (-2.3, 2.3)], (0, -1, 0), .28, 'steel')
for s in (-1, 1):
    pipe([(-3.4, -4.0, s * 1.4), (-5.4, -5.2, s * 1.6), (-8.4, -5.5, s * 1.4), (-9.4, -5.0, s * 1.3)], .3, 'steel', 7, 1.2, 4)
strap([(-3.2, -3.8, 0), (-6, -5.0, 0), (-10.4, -5.5, 0), (-13.6, -4.6, 0)], 1.2, .2, 'steel', [(0, -1, 0)] * 4)
a = np.linspace(0, 2 * np.pi, 37)[:-1]
strap(np.c_[np.full(36, .9), np.cos(a) * 3.2 - .5, np.sin(a) * 5.0 + .1], 1.1, .22, 'strap', np.c_[0 * a, np.cos(a), np.sin(a)], closed=True)
STUFF = dict(leather=worn_leather('4b4130', 1, '7a6b52'), shell=metal(rgb('3a3b3c'), .24, .7, 3, .9), strap=leather(rgb('23201c'), 5, .8, worn=rgb('5a5044')), steel=metal(rgb('6b6c6e'), .32, .7, 7), blade=metal(rgb('b9bbc0'), .16, .4, 9, .4))
finish('long_claws', STUFF, 1024, sight=(2., .7, .3), lower=False, centre=False)
photograph('long_claws', {'a': ((22, -48, 22), (5, 0, 0), 42, SIZE), 'b': ((26, 44, 18), (5, 0, 0), 42, SIZE)})
