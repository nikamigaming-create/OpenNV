from person import *
from styles import *
import wear

def folds(s, h): return lines(s, h, nose_fold=.10, under=.05, rough=.035, fine=.012)

def hair_of(R, s, h, rng):
    """A stiff dark green comb of hair over a shaved head."""
    P = s.p; x, y, z = P.T; m = smooth01(1.9 - np.abs(x), 0, .5) * smooth01(z, 6.4, 7.2) * smooth01(y, -9.5, -8.5)
    tufts(R, s, h, rng, m * 2, ((.34, 4.6, 3.), (.40, 5.6, 3.4)), lambda p, n: np.c_[p[:, 0] * .5, p[:, 1] * .10 + .3, np.ones(len(p)) * .6], .34, .02, (.1, .2), wide=(.7, 1.2), cells_=(2, 6, 1, 5), roll=60, segments=4, scale=lambda p: .72 + .28 * smooth01(p[:, 1], -8, 0))
    brows(R, s, h, rng, [(1.1, 1.55), (2.4, 2.10), (4.0, 2.55), (5.3, 1.95)], .50, 140, .80, .42, .05, .08); lashes(R, h, rng, .75, .3, 14)

def under_hair(s): e = hairline(s.p, WOMAN); return np.maximum(.42 * smooth01(e + .2 * noise(s.p, .6, 3), -.2, 1.) * (1 - on_ear(s.p, person.head)) * (s.p[:, 2] > -6), .95 * smooth01(2.0 - np.abs(s.p[:, 0]), 0, .4) * smooth01(s.p[:, 2], 6.4, 7.2))

def rings(h):
    G = Parts(); c = lobe(h) + V3(.05, .05, -.35); a = np.linspace(0, 2 * np.pi, 21)
    for i, r in enumerate((.42, .34, .30)): b = c + V3(.12 * i, -.75 * i, 1.15 * i); G.add(*pipe([b + V3(.12 * np.cos(t), r * np.cos(t), r * np.sin(t)) for t in a], .055, 8, caps=False), 'steel')
    for i in range(2): at = V3(5.35 + .18 * i, 6.35 - .30 * i, 2.55 - .75 * i * 0 - .42 * i); b = np.linspace(.01, np.pi - .01, 8); G.add(*lathe([(.15 * np.sin(t), .15 * np.cos(t)) for t in b], at, (0, 1, 0), 12), 'steel')
    return G, dict(steel=looks.metal('ni_steel', (.66, .66, .64), (.24, .24, .24), .2, worn=0.05, rusty=0.))

person = Sitter('nicole', dict(widths=(6.8, 6.7, 5.9, 3.7), lips_out=-.2, wide=.94, long=.96, crown=.98, jaw_wide=.94, jaw_heavy=.94, chin_wide=.92, chin_down=-.55, chin_out=.05, brow=.55, brow_z=.25, socket=.85, young=0.7, nose_soft=0.8, eye_r=1.27, eye_x=3.12, slit_up=.33, slit_low=.31, slit_w=1.48, tilt=.17, lid_heavy=.25, bulge=.18,
    nose_long=-.45, nose_out=-.30, bridge=.72, tip=.80, tip_up=.12, wing=.84, nose_wide=.84, mouth_w=2.75, mouth_z=-6.35, lip_up=.95, lip_low=1.1, pit=.3, corners=-.02, cheekbone=1.25, under_eye=1.25, cheek_full=-.2, neck=.80, adam=-1.2, cords=.4, ear=.92), folds,
    dict(pale=(.47, .235, .125), deep=(.33, .145, .070), red=(.42, .115, .060), warm=(.49, .26, .135), socket=(.085, .035, .035), shadow=1.25, crease=(.12, .04, .024), lip=(.25, .125, .125), blotch=.7, pores=.6, flush=.8, shine=.14, brow=([(1.1, 1.55), (2.4, 2.10), (4.0, 2.55), (5.3, 1.95)], 0.3, (.045, .020, .012), 0.75), scalp=((.055, .045, .030), under_hair)), hair_of,
    dict(hair=[((.010, .060, .022), .5), ((.020, .120, .045), .3), ((.005, .024, .010), .2)], brow=[((.020, .011, .008), 1.)], rough=.55), broad=0.45, stern=0.5, worn=0.05, iris=((.030, .034, .030), (.11, .12, .10)), extras=rings)
person.pile = 0.
