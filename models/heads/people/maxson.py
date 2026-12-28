from person import *
from styles import *

EDGE = ([0, 40, 62, 72, 82, 92, 102, 115, 130, 150, 180], [14, 14, 11, 7, 3.6, 2.4, 2.2, 2.0, 1.5, .5, 0.])

def folds(s, h):
    K = s.stroke; D = lines(s, h, small=.85, nose_fold=.50, mouth_fold=.30, crow=.16, under=.40, frown=.55, cheek=.26, chin=.2, lips=.05, neck=.22, rough=.11, fine=.055)
    for k in (1, -1):                                                                                         # the brow of a worried old man: folds fan up from the root of the nose
        D += K([(k * .30, 2.4), (k * .9, 4.1), (k * 2.3, 5.7)], .24, .32, .5); D += K([(k * .75, 2.9), (k * 1.9, 4.4), (k * 3.6, 5.2)], .16, .30, .5); D += K([(k * 1.6, 3.2), (k * 2.9, 4.0), (k * 4.6, 4.2)], .15, .24, .5); D += K([(k * .15, 4.6), (k * .8, 6.3), (k * 1.9, 7.4)], .16, .20, .5)
        D += K([(k * 5.9, 1.2), (k * 6.0, 3.0), (k * 5.6, 5.0)], .16, -.10, .2)                                # a vein at the temple
    return D + scowl(s, h, .5, .45, 1.5)

def hair_of(R, s, h, rng):
    """Bald but for a white fringe over the ears; wild white brows."""
    tufts(R, s, h, rng, smooth01(EDGE_OF(s.p) * -1, -.2, .8) * (s.p[:, 2] > -4.5) * (s.p[:, 1] < .4) * (1 - on_ear(s.p, h)), ((.50, 1.3, .22),), lambda p, n: np.tile(V3(0, -.6, -1), (len(p), 1)), .2, .1, (.04, .20), wide=(.6, 1.), cells_=(4, 5, 1, 7))
    bushy(R, s, h, rng, [(.7, 1.55), (2.2, 2.35), (4.0, 2.80), (5.7, 1.9)], .95, .60, 1.6, 180); lashes(R, h, rng, .35, 0)

def EDGE_OF(P):
    az = np.abs(np.degrees(np.arctan2(P[:, 0], P[:, 1]))); top = np.interp(az, [0, 78, 88, 100, 130, 180], [-9, -9, 3.4, 4.2, 4.0, 3.2]); return P[:, 2] - top
def under_hair(s): return .40 * smooth01(-EDGE_OF(s.p) + .4 * noise(s.p, .7, 3), -.3, 1.) * (s.p[:, 2] > -5) * (1 - on_ear(s.p, person.head))

person = Sitter('maxson', dict(widths=(7.5, 7.0, 5.9, 3.4), wide=.96, crown=1.04, jaw_wide=.90, jaw_heavy=.92, chin_down=.75, chin_wide=.95, chin_out=.05, brow=1.1, brow_z=.30, socket=1.15, eye_r=1.42, eye_y=7.0, slit_up=.42, slit_low=.52, slit_w=1.55, tilt=-.06, lid_heavy=.75, bag=.85, under_eye=.3,
    nose_long=.75, nose_out=.55, bridge=1.1, hump=.30, tip=1.12, wing=1.12, nose_wide=1.12, crooked=-.10, mouth_w=2.7, mouth_z=-7.5, lip_up=.5, lip_low=.8, corners=.05, ear=1.22, ear_out=.45, neck=.96, cords=1.3, adam=1.5), folds,
    dict(pale=(.50, .325, .22), deep=(.36, .21, .135), red=(.46, .15, .10), warm=(.52, .345, .215), socket=(.20, .10, .085), shadow=1.5, blotch=1.8, spots=1., flush=1.2, stubble=.35, beard=(.32, .28, .24), lip=(.38, .17, .13), scalp=((.38, .33, .27), under_hair)), hair_of,
    dict(hair=[((.62, .62, .60), .6), ((.78, .78, .76), .2), ((.36, .35, .33), .2)], brow=[((.62, .62, .58), .7), ((.36, .34, .31), .3)], lash=(.2, .16, .13), rough=.6), iris=((.030, .026, .014), (.10, .085, .045)), white=(.60, .50, .40))
person.pile = 0.
person.head.grim = 0.2
