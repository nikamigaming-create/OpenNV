"""A sap glove closed to a fist: black leather, pouches of lead shot sewn over the knuckles and the back, a strap at the wrist. Worn on the right hand: forward +x, thumb up, palm +y."""
from prop_kit import *
sys.path.insert(1, os.path.join(os.path.dirname(HERE), 'sea-models'))
from nave_kit import blend, carve, overlap, limb, ellipsoid, vec, length      # noqa: E402
from ruinkit import noise3                                                    # noqa: E402
FINGERS = [(3.25, 4.0, 1.18), (1.15, 4.4, 1.24), (-1.0, 4.1, 1.18), (-3.0, 3.3, 1.06)]


def finger(p, z, x, r):
    k, a, b, c = (x, -2.3, z), (x + 1.5, 1.5, z * .98), (x - 1.7, 3.5, z * .96), (x - 3.4, 2.0, z * .95)
    d = blend(limb(p, k, a, r * 1.05, r), limb(p, a, b, r, r * .94), .35)
    return blend(d, limb(p, b, c, r * .94, r * .85), .3)


def glove(p):
    d = blend(ellipsoid(p, (.4, -1.2, .1), (5.0, 2.5, 4.7)), ellipsoid(p, (-1.0, 1.0, .4), (3.6, 2.6, 4.2)), 1.2)
    d = blend(d, limb(p, (-3.4, -.4, 0), (-7.0, -.2, 0), 3.5, 3.0), 1.5)
    q = p * (1, 1.12, 1)
    d = blend(d, limb(q, (-6.4, -.2, 0), (-13.6, 0, 0), 3.05, 4.15), .9)      # the cuff widens
    folds = .16 * np.sin(p[:, 0] * 2.6 + .8 * noise3(p, 2.6) + .35 * p[:, 2]) * np.clip((-p[:, 0] - 4.2) / 1.5, 0, 1) * np.clip((p[:, 0] + 13) / 3, 0, 1)
    d = d + folds
    for f in FINGERS:
        d = blend(d, finger(p, *f), .22)
    t = blend(limb(p, (-3.0, .8, 3.6), (1.0, 3.4, 5.1), 1.75, 1.35), limb(p, (1.0, 3.4, 5.1), (4.0, 4.7, 3.0), 1.35, 1.25), .5)
    t = blend(t, limb(p, (4.0, 4.7, 3.0), (4.3, 4.8, .7), 1.25, 1.1), .4)
    d = blend(d, t, .35)
    # pouches with lead shot: one over the back, a small one over every knuckle
    pad = ellipsoid(p, (.2, -3.35, -.1), (2.9, 1.05, 3.9))
    d = blend(d, pad - .05 * noise3(p, .45), .12)
    for z, x, r in FINGERS:
        d = blend(d, ellipsoid(p, (x + .55, -2.6, z), (1.2, 1.25, .92)) - .04 * noise3(p, .4), .10)
    hole = limb(q, (-10.5, 0, 0), (-16, 0, 0), 3.1, 3.95)                     # it is open at the wrist
    d = carve(d, hole, .15)
    d = np.maximum(d, -13.4 - p[:, 0])
    return d - .10 * noise3(p, 1.6) - .045 * noise3(p, .6)


solid(glove, (-15, -6.5, -6.5), (8.6, 7.4, 7.6), .17, 11000, 'leather')
ang = np.linspace(0, 2 * np.pi, 41)[:-1]
w = np.c_[0 * ang, np.cos(ang) / 1.12, np.sin(ang)]
for x, r, wide in ((-7.2, 3.36, 1.5), (-13.2, 4.28, .7)):                     # a strap at the wrist and the hem
    strap(w * r + (x, -.1 if x > -8 else 0, 0), wide, .22, 'strap', w, closed=True)
with At((-7.2, -3.18, .4), FRONT):                                            # its buckle
    slab([rounded(2.3, 2.1, .4, 3), rounded(1.5, 1.3, .25, 3)], 0, .30, 'steel', .08)
    tube([(-.1, -.95, .30), (-.1, .95, .34)], .11, 'steel', 6)
    slab([rounded(1.3, 3.0, .35, 3, (0, -2.4))], -.12, .16, 'strap', .06)
for a in np.linspace(0, 2 * np.pi, 27)[:-1]:                                  # stitches round the pouch on the back
    pass
STUFF = dict(leather=leather(rgb('232120'), 1, .8, worn=rgb('5c5650')), strap=leather(rgb('1b1918'), 5, .8, worn=rgb('4f4842')), steel=metal(rgb('9a958c'), .36, .7, 9))
base = STUFF['leather']


def hide(d):
    base(d)
    x, y, z = d.p.T
    # seams: round the pouch, along each finger
    e = np.hypot((x - .2) / 2.75, (z + .1) / 3.75)
    seam = np.abs(e - 1.02) * 3.2
    back = y < -1.6
    line = back * ramp(seam, .16, .05)
    stitch = back * (np.abs(seam - .42) < .10) * ((np.arctan2(z, x) * 9) % 1 < .62)
    for zz in (2.2, .07, -2.0):
        s = np.abs(z - zz)
        line = np.maximum(line, (x > 2.6) * (y > -2) * ramp(s, .10, .03) * .6)
    d.h -= line * .05
    d.lay(rgb('0c0b0b'), line * .8, .8)
    d.h += stitch * .03
    d.lay(rgb('6d655a'), stitch * .8, .8)
    rub = ramp(d.edge + .4 * d.fuzz(.9, 31, 4) + .5 * (x > 4), .7, 1.3)
    d.lay(rgb('6a625a'), rub * .5, .55)


STUFF['leather'] = hide
finish('sap_glove', STUFF, 1024, sight=(2., .7, .3), lower=False, centre=False)
P = SIZE
photograph('sap_glove', {'a': ((24, -30, 16), (-3, 0, 0), 34, P), 'b': ((20, 34, 14), (-3, 0, 0), 34, P), 'c': ((-34, -14, 12), (-3, 0, 0), 32, P), 'n': ((14, -20, 9), (2, 0, 0), 40, P)})
