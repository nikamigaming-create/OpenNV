from person import *
from styles import *
import wear

class Hooded(Sitter): clothed = True

TOP = V3(.6, -2.5, 11)

def folds(s, h): return lines(s, h, nose_fold=.07, under=.05, rough=.03, fine=.010)

def hair_of(R, s, h, rng):
    """Long fair hair, a few strands over the forehead, falling out of the hood on both sides."""
    P = s.p; m = grows(P, h, WOMAN, .5, -3.) * smooth01(P[:, 1], -4, -1); front = lambda p: smooth01(p[:, 1], 3, 7) * smooth01(p[:, 2], 4, 7) * (np.abs(p[:, 0]) < 3.2)
    def comb(p, n): f = front(p)[:, None]; side = np.sign(p[:, :1] + .4); return (p - TOP) * V3(1, .35, 1) + side * V3(1.6, 0, 0) * (1 - f) + V3(0, .4, 0)
    def bend(p, t): return np.c_[-np.sign(p[:, 0]) * .10 * smooth01(-p[:, 2], 2, 8) * smooth01(np.abs(p[:, 0]), 5.5, 7.5), .10 * smooth01(-p[:, 2], 5, 12), np.zeros(len(p))] + .16 * np.stack([noise(p, 3.5, 31), noise(p, 3.5, 32) * .6, np.zeros(len(p))], 1)
    side = m * (1 - .75 * front(P)); tufts(R, s, h, rng, side, ((.80, 17., .10), (.92, 21., .22)), comb, .07, .34, (.10, .55), wide=(1.1, 1.8), cells_=(0, 3, 1, 4), bend=bend, segments=10, roll=14, scale=lambda p: .75 + .25 * smooth01(p[:, 1], -2, 4), over_ears=True)
    tufts(R, s, h, rng, m * front(P), ((.95, 5.0, .22),), lambda p, n: np.c_[p[:, 0] * .35, np.ones(len(p)) * .5, -np.ones(len(p))], .16, .22, (.08, .35), wide=(.9, 1.4), cells_=(5, 7, 4, 2), seed=9, segments=6)
    brows(R, s, h, rng, [(1.1, 1.85), (2.4, 2.25), (3.9, 2.45), (5.1, 1.85)], .34, 70, .65, .36, .05, .10); lashes(R, h, rng, .6, .25, 13)

def under_hair(s): return .7 * smooth01(hairline(s.p, WOMAN) + .2 * noise(s.p, .6, 3), -.2, .8) * (1 - on_ear(s.p, person.head)) * (s.p[:, 2] > -6)

def hood(h):
    G = Parts(); s = wear.Hood([(0, 9.4), (3.6, 9.0), (6.6, 5.4), (7.7, -1.), (7.6, -8), (6.4, -14.), (5.4, -19.5), (5.2, -23)], (10.4, 11.9, 11.2), (0, -2.0, 3.0), neck=(10.6, 12.), band=.9, roll=.30, seed=5).skin(.17); G.add(s.p, s.q, 'cloth_hood', 8200, **s.m)
    return G, dict(cloth_hood=wear.hood_cloth('la_hood', (.165, .085, .040), (.085, .042, .020), (.030, .014, .010), (.028, .016, .012)))

person = Hooded('laura', dict(widths=(6.9, 6.7, 5.9, 3.7), lips_out=-.35, wide=.95, long=.95, crown=.97, jaw_wide=.88, jaw_heavy=.90, chin_wide=.84, chin_down=-.45, brow=.45, brow_z=.35, socket=.68, young=0.85, nose_soft=0.9, eye_r=1.27, eye_x=3.15, slit_up=.40, slit_low=.36, slit_w=1.44, tilt=.06, lid_heavy=0., bulge=.17,
    nose_long=-.40, nose_out=-.40, bridge=.78, tip=.92, tip_up=.10, wing=.92, nose_wide=.92, mouth_w=2.60, mouth_z=-6.25, lip_up=.70, lip_low=.90, pit=.3, corners=.02, cheekbone=.9, under_eye=1.3, cheek_full=.05, neck=.78, adam=-1.2, cords=.2, ear=.88), folds,
    dict(pale=(.72, .50, .385), deep=(.58, .355, .25), red=(.62, .24, .17), warm=(.72, .51, .37), socket=(.36, .19, .15), shadow=.55, crease=(.28, .12, .08), lip=(.56, .29, .24), blotch=.8, freckles=.8, pores=.6, flush=.8, brow=([(1.1, 1.85), (2.4, 2.25), (3.9, 2.45), (5.1, 1.85)], 0.34, (.36, .22, .11), 0.6), scalp=((.34, .23, .11), under_hair)), hair_of,
    dict(hair=[((.46, .31, .135), .45), ((.62, .46, .235), .35), ((.27, .165, .065), .2)], brow=[((.36, .23, .10), .7), ((.24, .14, .06), .3)], lash=(.13, .08, .045), rough=.5), broad=0.45, stern=0.2, worn=0.05, iris=((.045, .075, .050), (.17, .25, .16)), extras=hood)
person.pile = 0.
person.head.grim = 0.0
