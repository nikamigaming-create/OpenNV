from person import *
from styles import *
import wear

EDGE = ([0, 14, 28, 42, 55, 66, 74, 82, 90, 100, 112, 130, 180], [8.8, 9.0, 8.8, 7.6, 5.8, 3.8, 2.0, .8, 1.0, 1.8, .4, -4.8, -7.0])

def folds(s, h):
    """A face like a dry river bed: large folds, and between them a net of small ones."""
    K = s.stroke; D = lines(s, h, small=.85, nose_fold=.50, mouth_fold=.55, crow=.24, under=.46, forehead=.20, frown=.28, cheek=.34, chin=.26, lips=.10, neck=.46, rough=.11, fine=.05, rows=6); r = np.random.default_rng(6)
    for k in (1, -1):
        for i in range(8): D += K([(k * (2.7 + .42 * i), -2.6 - .30 * i), (k * (3.7 + .36 * i), -4.0 - .42 * i), (k * (4.0 + .26 * i), -6.2 - .40 * i)], .09, .10, .4)
        for i in range(5): D += K([(k * (3.2 + .3 * i), -7.0 - .2 * i), (k * (3.9 + .3 * i), -8.2 - .2 * i), (k * (3.6 + .3 * i), -9.4)], .10, .10, .4)
    a, b, _ = cells(s.p * V3(1, 1, 1.25), .55, 9); c, d, _ = cells(s.p, .26, 12); f = smooth01(s.p[:, 1], -2, 2); return D - (.050 * np.exp(-((b - a) / .075) ** 2) + .020 * np.exp(-((d - c) / .045) ** 2)) * f

def hair_of(R, s, h, rng):
    """Thin grey hair that has not seen a comb for years."""
    m = grows(s.p, h, EDGE, .9, -5.)
    def bend(p, t): return 2.2 * np.stack([noise(p, 1.5, 41), noise(p, 1.5, 42), noise(p, 1.5, 43)], 1)
    tufts(R, s, h, rng, m, ((.62, 2.6, .8), (.66, 3.6, 1.3)), lambda p, n: p - V3(0, -4, 11), .7, .06, (.06, .5), wide=(.7, 1.3), cells_=(5, 7, 4, 7), bend=bend, roll=60)
    tufts(R, s, h, rng, m * smooth01(-s.p[:, 2], -3, 3), ((1.2, 6.0, .5),), lambda p, n: np.tile(V3(0, -.2, -1), (len(p), 1)), .6, .1, (.1, .5), wide=(.5, .9), cells_=(7,), bend=bend, seed=31, segments=7)
    brows(R, s, h, rng, [(1.0, 1.65), (2.4, 2.1), (4.0, 2.2), (5.2, 1.5)], .40, 40, .7, .4, .15, .35); lashes(R, h, rng, .3, 0)

def under_hair(s): return .35 * smooth01(hairline(s.p, EDGE) + .5 * noise(s.p, .6, 3), -.3, 1.2) * (1 - on_ear(s.p, person.head)) * (s.p[:, 2] > -6)

person = Sitter('shtandi', dict(widths=(7.2, 6.8, 5.3, 2.9), wide=1.0, long=.96, crown=1.0, jaw_wide=.88, jaw_heavy=.86, chin_wide=.95, chin_down=-.05, brow=.8, brow_z=.2, socket=1.1, eye_r=1.27, slit_up=.42, slit_low=.40, tilt=-.05, lid_heavy=.7, bag=.7, under_eye=.3, jowl=.7,
    nose_long=.15, nose_out=-.05, bridge=.95, tip=1.10, wing=1.15, nose_wide=1.12, crooked=.08, mouth_w=2.75, mouth_z=-7.05, lip_up=.4, lip_low=.6, corners=-.40, parted=.8, cheekbone=1.2, cheek_full=-.3, neck=.88, cords=1.7, adam=-.2, ear=1.15), folds,
    dict(pale=(.46, .335, .215), deep=(.31, .205, .125), red=(.40, .155, .10), warm=(.47, .345, .21), socket=(.15, .080, .055), shadow=1.3, blotch=2., spots=1.5, flush=.8, crease=(.11, .058, .034), lip=(.30, .155, .115), rough=.64, scalp=((.26, .24, .21), under_hair)), hair_of,
    dict(hair=[((.42, .42, .39), .5), ((.62, .62, .58), .25), ((.13, .12, .11), .25)], brow=[((.34, .32, .28), .7), ((.12, .10, .09), .3)], lash=(.06, .045, .035), rough=.6), broad=0.5, stern=0.4, iris=((.10, .070, .010), (.36, .28, .055)), white=(.60, .52, .40))
person.head.grim = 0.25
