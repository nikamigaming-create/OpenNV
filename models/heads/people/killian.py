from person import *
from styles import *

def folds(s, h):
    """Clean big planes: a soft line from nose to mouth, a little slack under the eye, nothing on the forehead but one trace."""
    K = s.stroke; D = np.zeros(len(s.p), F)
    for k in (1, -1): D += K([(k * 1.8, -4.1), (k * 2.8, -5.3), (k * 3.5, -6.7)], .32, .16, .6); D += K([(k * 2.2, -1.5), (k * 3.2, -1.9), (k * 4.4, -1.6)], .22, .04)
    D += K([(-3.4, 4.5), (0, 4.65), (3.4, 4.5)], .2, .03, .5); D += K([(-1.5, -8.6), (0, -8.8), (1.5, -8.6)], .3, .12)
    return D + fbm(s.p, 3., 5, 3) * .05 + fbm(s.p, .9, 6, 3) * .015

BROW = [(.70, .86), (2.3, 1.05), (4.2, 1.10), (6.0, .48)]
TOP = V3(.6, -7., 9.)
EDGE = ([0, 14, 28, 42, 54, 64, 73, 80, 90, 100, 112, 130, 180], [6.5, 6.5, 6.5, 6.2, 5.0, 3.2, 1.0, -1.4, -1.2, 1.5, .4, -4.5, -6.5])

def crop(R, s, h, rng):
    m = grows(s.p, h, EDGE, .7, -4.2); high = lambda p: smooth01(p[:, 2], 2, 8); front = lambda p: smooth01(p[:, 1], 2, 7) * high(p)
    def wave(q, t): return 3.0 * np.stack([noise(q, .95, 41), noise(q, .95, 42), noise(q, .95, 43) * .6], 1)              # woolly waves that lie together, dark below and fair at the tips
    def wave(q, t): return 3.0 * np.stack([noise(q, .95, 41), noise(q, .95, 42), noise(q, .95, 43) * .6], 1)              # woolly waves that lie together, dark below and fair at the tips
    tufts(R, s, h, rng, m, ((.56, 2.0, .04), (.60, 2.6, .12), (.66, 2.9, .18)), lambda p, n: (p - TOP) * (.8 + .5 * front(p))[:, None], .16, lambda p: .10 + .22 * front(p), (.12, .75), wide=(.95, 1.5), segments=6, cells_=(1, 2, 1, 2), roll=14, scale=lambda p: .5 + .6 * high(p), bend=wave, fine=False, hug=.55)
    brows(R, s, h, rng, BROW, 1.15, 330, 1.05, .5, .08); lashes(R, h, rng, .62, .34, 14)

def under_hair(s): return .94 * smooth01(hairline(s.p, EDGE) + .3 * noise(s.p, .6, 3), -.3, .8) * (1 - on_ear(s.p, person.head))

person = Sitter('killian', dict(widths=(7.3, 7.1, 7.1, 5.0), wide=1.03, jaw_wide=1.0, jaw_heavy=1.06, chin_wide=1.3, chin_down=.25, chin_out=.35, cleft=.05, cheek_full=-1.1, brow=1.5, brow_z=-.60, brow_in=.12, socket=1.55, slit_up=.25, slit_low=.28, lid_heavy=.6,
    nose_long=.60, nose_out=.3, bridge=1.12, hump=.05, tip=.78, lips_out=-.30, nose_wide=1.04, nose_soft=.15, wing=.92, mouth_w=3.2, mouth_z=-6.95, lip_up=.30, lip_low=.52, smirk=.08, corners=.02, forehead=.1, neck=1.2, ear_out=.25, bag=.05, shelf=.35, cheekbone=1.45, under_eye=1.3), folds,
    dict(pale=(.56, .37, .175), deep=(.36, .215, .10), socket=(.030, .016, .010), shadow=1.9, rough=.60, grime=.35, red=(.42, .125, .07), warm=(.50, .30, .15), stubble=2.2, beard=(.13, .095, .06), lip=(.33, .185, .115), spots=.08, blotch=.35, shine=.13, brow=(BROW, 1.05, (.022, .013, .008), 1.0), scalp=((.13, .075, .034), under_hair)), crop,
    dict(roots=.80, hair=[((.26, .155, .062), .36), ((.46, .30, .135), .32), ((.13, .072, .029), .14), ((.68, .49, .25), .18)], brow=[((.022, .012, .007), .8), ((.055, .030, .015), .2)]), broad=.8, stern=.3, worn=.12, iris=((.010, .005, .003), (.030, .014, .006)), white=(.36, .30, .23))
person.pile = 2.3
person.head.grim = 0.12
person.coat = (.16, .155, .14)
