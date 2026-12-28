from person import *
from styles import *

def folds(s, h):
    K = s.stroke; D = np.zeros(len(s.p), F)
    for k in (1, -1): D += K([(k * 1.6, -3.4), (k * 2.4, -4.5)], .3, .04, .5)
    return D + fbm(s.p, 3., 5, 3) * .03

TOP = V3(.8, -3.0, 11)

def shag(R, s, h, rng):
    """Layers cut with a knife: close on the crown, ends that stand away round the jaw, a fringe swept to one side."""
    m = grows(s.p, h, WOMAN, .5, -6.5); front = lambda p: smooth01(p[:, 1], 1.5, 6.5) * smooth01(p[:, 2], 3, 7)
    def bend(q, t): return unit((q - V3(0, -1, 2)) * V3(1, 1, .25)) * (1.15 * (1 + noise(q, 1.3, 9)) * smooth01(t, .45, 1.) * (1 - .85 * front(q)))[:, None]
    tufts(R, s, h, rng, m, ((.74, 5.6, .10), (.84, 7.6, .20), (.98, 9.0, .32)), lambda p, n: p - TOP + 6 * front(p)[:, None] * V3(-.35, .2, -.1), .12, .22, (.10, .60), (0, -1, 2), 16, bend=bend, wide=(1.1, 1.8), cells_=(1, 2, 2, 6, 5, 1), segments=6, scale=lambda p: (1 - .20 * front(p)) * (1 - .45 * smooth01(-p[:, 2], -3, 5)), loose=.3, over_ears=True)
    brows(R, s, h, rng, [(1.05, 1.50), (2.4, 1.90), (3.9, 2.08), (5.2, 1.50)], .52, 150, .80, .42, .05, .06); lashes(R, h, rng, .72, .3, 13)

def under_hair(s): return .9 * smooth01(hairline(s.p, WOMAN) + .2 * noise(s.p, .6, 3), -.2, .6) * (1 - on_ear(s.p, person.head)) * (s.p[:, 2] > -7)

person = Sitter('tandi', dict(widths=(6.8, 6.6, 5.9, 3.7), lips_out=-.45, wide=.95, long=.96, crown=.97, jaw_wide=.86, jaw_heavy=.90, chin_wide=.90, chin_down=-.55, chin_out=.05, brow=.42, brow_z=.45, socket=.62, young=0.9, nose_soft=0.9, eye_r=1.33, eye_x=3.12, slit_up=.43, slit_low=.34, slit_w=1.46, tilt=.12, lid_heavy=0., bulge=.17,
    nose_long=-.62, nose_out=-.75, bridge=.80, hump=-.12, tip=.92, tip_up=.26, wing=.92, nose_wide=.80, nostril=.85, mouth_w=2.70, mouth_z=-6.0, lip_up=.62, lip_low=.90, pit=.25, corners=.26, smirk=.06, cheek_full=-.25, cheekbone=.8, under_eye=1.1, neck=.84, adam=-1.2, cords=.1, ear=.9), folds,
    dict(pale=(.47, .245, .165), deep=(.30, .135, .088), red=(.36, .075, .04), warm=(.44, .23, .13), socket=(.085, .034, .024), shadow=1.3, crease=(.075, .025, .017), lip=(.28, .105, .080), blotch=.7, freckles=.35, pores=.6, rough=.60, shine=.20, flush=.75, brow=([(1.05, 1.50), (2.4, 1.90), (3.9, 2.08), (5.2, 1.50)], 0.5, (.030, .014, .010), 0.8), scalp=((.010, .007, .006), under_hair)), shag,
    dict(hair=[((.010, .007, .006), .55), ((.022, .012, .009), .33), ((.055, .022, .013), .12)], brow=[((.014, .009, .007), 1.)], rough=.72), broad=0.45, stern=0.1, worn=0.05, iris=((.028, .011, .005), (.085, .036, .014)))
person.pile = 1.6
person.head.grim = 0.0
