from person import *
from styles import *
import wear

EDGE = ([0, 14, 28, 42, 55, 66, 74, 82, 90, 100, 112, 130, 180], [9.6, 9.4, 9.0, 8.0, 6.2, 4.0, 1.6, -1.2, -1.0, 1.8, .4, -4.6, -6.5])

def folds(s, h): return lines(s, h, nose_fold=.36, mouth_fold=.30, crow=.12, under=.32, forehead=.09, frown=.18, cheek=.16, chin=.16, lips=.04, neck=.26, rough=.07, fine=.028, rows=5)

def hair_of(R, s, h, rng):
    """Thin silver hair combed over from the side, scalp showing through."""
    P = s.p; m = grows(P, h, EDGE, .9, -4.); top = smooth01(P[:, 2], 7.5, 9.5); m = m * (1 - .35 * top)
    def comb(p, n): f = smooth01(p[:, 2], 6, 9)[:, None]; return f * V3(-1.2, -1.0, .1) + (1 - f) * V3(0, -.8, -.7)
    tufts(R, s, h, rng, m, ((.62, 3.2, .05), (.72, 3.8, .12)), comb, .09, .08, (.05, .22), wide=(.7, 1.1), cells_=(4, 5, 0, 7), roll=12)
    brows(R, s, h, rng, [(.9, 1.45), (2.3, 1.85), (4.0, 1.95), (5.3, 1.3)], .42, 70, .75, .45, .10, .2); lashes(R, h, rng, .35, .1)

def under_hair(s): return .30 * smooth01(hairline(s.p, EDGE) + .3 * noise(s.p, .6, 3), -.3, 1.4) * (1 - on_ear(s.p, person.head)) * (s.p[:, 2] > -5)

person = Sitter('qhprzrch', dict(widths=(7.4, 6.9, 6.0, 3.4), wide=.99, crown=1.03, forehead=.1, jaw_wide=.98, jaw_heavy=1.0, chin_wide=1.0, chin_down=.05, brow=1.1, brow_z=.0, socket=1.1, slit_up=.32, slit_low=.30, eye_r=1.2, tilt=-.08, lid_heavy=.9, bag=.45, under_eye=.7, jowl=.55,
    nose_long=.1, nose_out=.1, bridge=1.15, tip=1.12, wing=1.08, nose_wide=1.10, mouth_w=2.65, mouth_z=-7.0, lip_up=.42, lip_low=.6, corners=-.22, cheekbone=1.05, cheek_full=.2, neck=1.02, ear=1.14, ear_out=.4), folds,
    dict(pale=(.58, .405, .295), deep=(.43, .27, .185), red=(.50, .19, .13), warm=(.59, .42, .29), socket=(.27, .15, .12), shadow=1., blotch=1.2, spots=.7, flush=.9, stubble=.25, beard=(.34, .30, .26), crease=(.20, .10, .065), lip=(.44, .22, .175), scalp=((.36, .33, .29), under_hair)), hair_of,
    dict(hair=[((.56, .56, .54), .6), ((.74, .74, .72), .25), ((.32, .31, .29), .15)], brow=[((.42, .40, .36), .7), ((.24, .21, .18), .3)], lash=(.12, .09, .07), rough=.52), broad=0.7, stern=0.6, iris=((.035, .045, .050), (.13, .17, .185)))
person.pile = .3
person.head.grim = 0.2
