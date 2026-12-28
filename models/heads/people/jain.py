from person import *
from styles import *
import wear

class Hooded(Sitter): clothed = True

def folds(s, h): return lines(s, h, nose_fold=.16, under=.08, crow=.03, rough=.035, fine=.012)

def hair_of(R, s, h, rng):
    m = grows(s.p, h, WOMAN, .3, -3.); tufts(R, s, h, rng, m, ((.80, 4., .05),), lambda p, n: np.tile(V3(0, -1, .05), (len(p), 1)), .05, .08, (.05, .18), wide=(1.1, 1.6), cells_=(0, 3), roll=8, segments=4)
    brows(R, s, h, rng, [(1.0, 1.35), (2.3, 2.05), (3.9, 2.75), (5.3, 2.15)], .42, 130, .75, .34, .04, .07); lashes(R, h, rng, .65, .25, 13)

def under_hair(s): return .92 * smooth01(hairline(s.p, WOMAN) + .2 * noise(s.p, .6, 3), -.2, .5) * (1 - on_ear(s.p, person.head)) * (s.p[:, 2] > -6)

def hood(h):
    G = Parts(); s = wear.Hood([(0, 9.0), (3.0, 8.7), (5.8, 6.6), (7.0, 1.5), (7.2, -5), (6.0, -11.), (3.4, -15.5), (0, -18.)], (10.2, 11.8, 11.8), (0, -1.9, 3.5), neck=(9.8, 11.2), band=.70, roll=.36, seed=11, front=3.6).skin(.17); G.add(s.p, s.q, 'cloth_hood', 8200, **s.m)
    return G, dict(cloth_hood=wear.hood_cloth('ja_hood', (.066, .010, .100), (.026, .004, .044), (.30, .165, .020), (.012, .006, .014)))

person = Hooded('jain', dict(widths=(6.7, 6.7, 5.4, 3.1), lips_out=-.2, wide=.94, long=.96, jaw_wide=.82, jaw_heavy=.84, chin_wide=.80, chin_down=-.05, brow=.6, brow_z=.25, brow_in=.15, socket=.95, young=0.45, nose_soft=0.7, eye_r=1.24, eye_x=3.1, slit_up=.36, slit_low=.30, slit_w=1.46, tilt=.18, lid_heavy=0., bulge=.18,
    nose_long=.05, nose_out=-.05, bridge=.80, hump=.05, tip=.82, wing=.88, nose_wide=.88, mouth_w=2.65, mouth_z=-6.8, lip_up=.85, lip_low=1.05, pit=.35, corners=-.10, cheekbone=1.45, under_eye=1.1, cheek_full=-.5, neck=.80, adam=-1.2, cords=.3), folds,
    dict(pale=(.34, .165, .100), deep=(.235, .100, .058), red=(.36, .100, .062), warm=(.36, .18, .105), socket=(.075, .030, .026), shadow=1.1, crease=(.085, .028, .018), lip=(.23, .072, .058), blotch=.7, pores=.6, flush=.7, brow=([(1.0, 1.35), (2.3, 2.05), (3.9, 2.75), (5.3, 2.15)], 0.26, (.025, .013, .010), 0.75), scalp=((.010, .007, .006), under_hair)), hair_of,
    dict(hair=[((.012, .008, .007), .7), ((.030, .020, .016), .3)], brow=[((.014, .009, .007), 1.)], rough=.6), broad=0.35, stern=0.6, worn=0.1, iris=((.026, .012, .005), (.085, .042, .016)), extras=hood)
person.pile = 0.
