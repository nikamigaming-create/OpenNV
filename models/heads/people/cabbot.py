from person import *
from styles import *
import wear

class Hooded(Sitter): clothed = True

def folds(s, h): return lines(s, h, nose_fold=.55, mouth_fold=.40, crow=.12, under=.30, forehead=.16, frown=.34, cheek=.34, chin=.2, neck=.1, rough=.09, fine=.04, rows=4) + scowl(s, h, .4, .3)

def hair_of(R, s, h, rng): brows(R, s, h, rng, [(.8, 1.15), (2.4, 1.35), (4.1, 1.40), (5.4, .75)], .70, 200, .85, .5, .08, .22); lashes(R, h, rng, .4, .15)

def coif(h):
    G = Parts(); s = wear.Coif(h, [(0, 6.9), (3.0, 6.7), (5.2, 4.8), (6.0, .5), (5.9, -4.), (5.2, -8.2), (3.2, -11.2), (0, -12.4)], band=.55, roll=.10, folds=.18, front=1.2, seed=9, low=-22.).skin(.15); G.add(s.p, s.q, 'cloth_coif', 7600, **s.m)
    return G, dict(cloth_coif=wear.hood_cloth('ca_coif', (.022, .135, .150), (.009, .062, .072), (.016, .090, .100), (.006, .03, .035), weave=.16))

person = Hooded('cabbot', dict(widths=(7.6, 7.4, 6.7, 4.3), with_ears=False, wide=1.0, jaw_wide=1.0, jaw_heavy=1.02, chin_wide=1.15, chin_down=.35, chin_out=.05, brow=1.5, shelf=.75, brow_z=-.25, brow_in=.10, socket=1.65, slit_up=.32, slit_low=.31, eye_r=1.2, eye_y=6.8, lid_heavy=.7, bag=.35, under_eye=.8,
    nose_long=.15, nose_out=.45, bridge=1.25, hump=.28, tip=1.22, wing=1.18, nose_wide=1.2, crooked=.14, mouth_w=2.85, mouth_z=-7.1, lip_up=.5, lip_low=.75, corners=-.42, cheekbone=1.3, cheek_full=-.3, jowl=.2, neck=1.1), folds,
    dict(pale=(.50, .30, .19), deep=(.36, .19, .115), red=(.46, .14, .085), warm=(.52, .325, .195), shadow=1.3, blotch=1.4, spots=.35, stubble=.7, beard=(.19, .155, .125), lip=(.34, .15, .115)), hair_of,
    dict(hair=[((.06, .04, .025), 1.)], brow=[((.075, .045, .025), .7), ((.17, .115, .07), .3)], rough=.6), broad=0.7, stern=0.6, iris=((.028, .020, .012), (.085, .060, .032)), extras=coif)
person.pile = 0.
person.head.grim = 0.32
