"""A grandfather clock of dark wood: a hood with a cornice, a narrow case with a glass door and the pendulum behind it, a panelled foot; it stopped long ago."""
from prop_kit import *
UNIT[0] = 5.                                                                  # .75 x 3 x .5 m is 15 x 60 x 10
at = lambda q, z: np.c_[q, np.full(len(q), z)]
def moulding(rows, x=0, y=0, material='wood'):
    loft([at(rounded(w, d, .12, 1, (x, y)), z) for w, d, z in rows], material, True, True, 25)


for sx in (-1, 1):                                                            # bracket feet
    with At((sx * 6.0, -3.9, 0), FRONT):
        slab([ccw(np.array([(-1.3 * sx, 0), (1.3 * sx, 0), (1.3 * sx, 3.2), (-3.2 * sx, 3.2), (-2.4 * sx, 2.2), (-1.5 * sx, 1.6)]))], -.6, .5, 'wood', .1)
    with At((sx * 6.7, 0, 0), RIGHT if sx > 0 else LEFT):
        for k in (-1, 1):
            slab([ccw(np.array([(4.4 * k, 0), (2.6 * k, 0), (2.2 * k, 1.6), (1.0 * k, 2.4), (1.0 * k, 3.2), (4.4 * k, 3.2)]))], -.5, .6, 'wood', .1)
moulding([(14.6, 9.4, 3.0), (14.8, 9.6, 3.3), (14.8, 9.6, 3.9), (14.0, 8.8, 4.5), (13.2, 8.2, 4.8)])
block((0, 0, 11.4), (6.4, 4.0, 6.8), 'wood', .15, 1)
with At((0, -4.0, 11.6), FRONT):                                              # panel with a raised field
    slab([rounded(11.4, 11.6, .2, 2), rounded(8.8, 9.0, .15, 2)], -.1, .45, 'wood', .2)
    slab([rounded(8.0, 8.2, .15, 2)], -.1, .35, 'burl', .35)
moulding([(13.0, 8.2, 18.0), (14.0, 9.0, 18.7), (14.2, 9.2, 19.3), (13.2, 8.4, 19.8), (11.2, 7.2, 20.6)])
# the case: sides and back, open in front behind a glass door
for s in (-1, 1):
    block((s * 4.9, .3, 31.4), (.5, 3.2, 11.2), 'wood', .1, 1)
    lathe_ = At((s * 5.0, -3.1, 0))
    with lathe_:                                                              # quarter columns
        lathe([(.62, 20.8), (.62, 21.4), (.45, 21.7), (.45, 41.0), (.62, 41.3), (.62, 41.9)], 'wood', 12, 35, False, False)
block((0, 3.3, 31.4), (4.9, .35, 11.2), 'inside', .1, 1)
with At((0, -2.9, 31.4), FRONT):
    slab([rounded(9.0, 21.6, .15, 1), rounded(5.8, 17.4, .8, 4)], -.35, .35, 'wood', .15)
    slab([rounded(5.8, 17.4, .8, 4)], -.12, -.02, 'glass', .02)
    with At((3.7, 1, .35)):
        lathe([(.42, 0), (.42, .1), (.2, .15), (.2, .4), (.38, .5), (.3, .8), (.02, .85)], 'brass', 12, 40, False, False)
for s in (-1, 1):                                                             # weights on chains
    with At((s * 1.7, .8, 0)):
        lathe([(.02, 30.8 + s * 2.2), (.75, 31 + s * 2.2), (.8, 31.3 + s * 2.2), (.8, 35.4 + s * 2.2), (.6, 35.8 + s * 2.2), (.2, 36.2 + s * 2.2)], 'brass', 16, 35, False, True)
        tube([(0, 0, 36 + s * 2.2), (0, 0, 43)], .10, 'brass', 5)
tube([(.35, -.6, 43), (-.2, -.6, 26.2)], .16, 'brass', 6)                     # the pendulum hangs a little aslant
with At((-.24, -.6, 25.2), upon((0, -1, 0))):
    lathe([(.02, -.3), (1.3, -.25), (1.75, 0), (1.3, .28), (.02, .4)], 'brass', 26, 50, False, False)
moulding([(11.2, 7.2, 42.2), (12.6, 8.4, 43.0), (13.4, 9.0, 43.8), (13.4, 9.0, 44.3)])
# the hood
for s in (-1, 1):
    block((s * 5.9, .2, 49.6), (.45, 3.8, 5.6), 'wood', .1, 1)
    with At((s * 5.6, -4.1, 0)):
        lathe([(.7, 44.2), (.7, 45.0), (.42, 45.4), (.5, 49.6), (.42, 53.8), (.7, 54.2), (.7, 55.0)], 'wood', 14, 35, False, False)
block((0, 3.6, 49.6), (5.6, .35, 5.6), 'wood', .1, 1)
with At((0, -3.6, 49.6), FRONT):
    slab([rounded(11.0, 10.8, .15, 1), ring_(4.3, 32)], -.3, .35, 'wood', .12)
    lathe([(4.3, .3), (4.5, .55), (4.2, .7), (4.05, .35)], 'brass', 36, 35, False, False)
    lathe([(4.25, -.05), (.02, -.04)], 'face', 36, 35, False, False)
    PARTS[-1]['own'] = (PARTS[-1]['v'] - FRAME[-1][0]) @ FRAME[-1][1]
    for turn, n, w in ((40, 2.0, .2), (-128, 3.1, .14)):                      # hands
        with At((0, 0, .08), turned(z=turn)):
            slab([np.array([(-w, -.5), (w, -.5), (w * .8, n * .6), (w * 1.7, n * .72), (0, n), (-w * 1.7, n * .72), (-w * .8, n * .6)])], 0, .07, 'black', .01)
    lathe([(.3, 0), (.3, .25), (.02, .3)], 'brass', 10, 35, False, False)
moulding([(13.0, 8.8, 55.0), (13.6, 9.2, 55.5), (14.8, 10.0, 56.2), (15.0, 10.0, 56.9), (14.2, 9.4, 57.3), (12, 8, 57.6)])
with At((0, -3.2, 57.4), FRONT):                                              # the crest: two scrolls and an urn
    for s in (-1, 1):
        t = np.linspace(0, 1, 13)
        strap(np.c_[s * (6.2 - 5.0 * t), .3 + 1.7 * t ** .7 - .5 * np.sin(t * 3.1) * .4, 0 * t], .9, 1.2, 'wood', (0, 1, 0))
        lathe_ = At((s * 1.35, 1.75, 0))
        with lathe_:
            lathe([(.02, -.7), (.55, -.65), (.62, 0), (.55, .65), (.3, .75), (.02, .7)], 'wood', 14, 40, False, False)
    with At((0, 0, 0), np.stack([(1., 0, 0), (0, 0, -1.), (0, 1., 0)], 1)):
        lathe([(.5, 0), (.5, .5), (.25, .7), (.55, 1.2), (.45, 1.7), (.15, 2.1), (.02, 2.5)], 'brass', 12, 40, False, False)
slab([rounded(12, 8, .15, 1)], 57.2, 57.9, 'wood', .1)
CLEAR['glass'] = (rgb('a8b4a8'), .22, .05, 0, 0)
NUM = ('XII', 'I', 'II', 'III', 'IIII', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI')
if not os.path.exists(os.path.join(WORK, 'clock_face.npy')):
    raise SystemExit('run labels.py first')
FACE_ = np.load(os.path.join(WORK, 'clock_face.npy'))


def face(d):
    d.c[:], d.r[:], d.k[:] = rgb('b59a58'), .38, .75
    x, y = d.q[:, 0], d.q[:, 1]
    n = len(FACE_)
    on = FACE_[np.clip(((.5 - y / 8.6) * n).astype(int), 0, n - 1), np.clip(((x / 8.6 + .5) * n).astype(int), 0, n - 1)]
    d.lay(rgb('d8cba4'), ((np.hypot(x, y) > 2.2) & (np.hypot(x, y) < 3.8)) * .9, .5, .1)
    d.lay(rgb('17130e'), on * .95, .5, 0)
    d.tone(d.fuzz(1.5, 1, 4) * .2)
    dirt(d, .7, seed=3)


old = wood(rgb('4a2c1a'), 1, (9, 9, 1), .36, .8, rgb('24130b'))


def dusty(d):
    old(d)
    s = d.scratches(4., 31, many=.4)
    d.lay(rgb('8a5f3c'), np.maximum(s * .5, ramp(d.edge + .3 * d.fuzz(1., 33, 4), .5, 1.) * .6), .6)
    dust(d, .3)


STUFF = dict(wood=dusty, burl=wood(rgb('5e3820'), 7, (3, 3, 1), .34, .7, rgb('2c170d')), inside=wood(rgb('2a1a10'), 9, (9, 9, 1), .7, .9), brass=metal(rgb('a5823e'), .34, .8, 11, .8), face=face, black=metal(rgb('1c1a18'), .5, .6, 13))
finish('grandfather_clock', STUFF, 2048, sight=(4., .9, .4), centre=False)
V = SIZE
photograph('grandfather_clock', {'a': ((-55, -115, 66), (0, 0, 29), 34, V), 'n': ((-10, -30, 54), (0, 0, 49), 40, V)})
