from person import *
from styles import *

EDGE = ([0, 14, 28, 42, 55, 66, 74, 82, 90, 100, 112, 130, 180], [7.3, 7.4, 7.9, 7.6, 5.6, 3.2, .6, -2.4, -2.0, 1.6, .4, -4.6, -6.6])
TOP = V3(-3., -5., 10)

def folds(s, h): return lines(s, h, nose_fold=.22, crow=.06, under=.12, forehead=.05, frown=.16, chin=.12, rough=.05, fine=.02, rows=3) + scowl(s, h, .38, .2)

def hair_of(R, s, h, rng):
    """Brown hair, thick and tidy, swept from one side over to the other."""
    m = grows(s.p, h, EDGE, .3, -4.4); high = lambda p: .55 + .75 * smooth01(p[:, 2], 2, 8)
    def comb(p, n): f = smooth01(p[:, 1], 1, 7)[:, None] * smooth01(p[:, 2], 4, 8)[:, None]; return (p - TOP) * (1 - .75 * f) + f * V3(5.5, -2.2, 1.5)
    tufts(R, s, h, rng, m, ((.60, 2.6, .18), (.62, 3.0, .32)), comb, .13, .08, (.06, .34), wide=(.8, 1.3), cells_=(0, 1, 3, 1), scale=high, roll=14)
    brows(R, s, h, rng, [(.95, 1.15), (2.3, 1.80), (3.9, 2.85), (5.4, 2.20)], .60, 200, .85, .45, .08, .18); lashes(R, h, rng, .5, .2); beard(R, s, h, rng, .55 * np.maximum(jaw_mask(s.p, h, -.4), .8 * lip_beard(s.p, h)), .34, .40, .4, .5)

def under_hair(s): return .9 * smooth01(hairline(s.p, EDGE) + .2 * noise(s.p, .6, 3), -.2, .6) * (1 - on_ear(s.p, person.head)) * (s.p[:, 2] > -5)

person = Sitter('loxley', dict(widths=(7.1, 6.8, 6.0, 3.9), wide=.98, jaw_wide=1.02, jaw_heavy=1.02, chin_wide=1.1, chin_out=.15, chin_down=.1, cleft=.05, brow=1.15, brow_z=.05, brow_in=.50, shelf=.20, socket=1.1, slit_up=.44, slit_low=.36, tilt=.10, lid_heavy=.15, eye_r=1.24,
    nose_long=.15, nose_out=.25, bridge=1.05, tip=1.0, wing=1.0, nose_wide=1.0, mouth_w=2.55, mouth_z=-6.85, lip_up=.8, lip_low=.95, corners=.08, smirk=.12, ear=1.0, neck=1.0, cheekbone=1.15, under_eye=1.2), folds,
    dict(pale=(.52, .325, .20), deep=(.38, .215, .125), red=(.44, .135, .085), warm=(.54, .345, .20), stubble=1.25, beard=(.13, .11, .09), lip=(.36, .15, .11), brow=([(.95, 1.15), (2.3, 1.85), (3.9, 2.65), (5.4, 2.05)], 0.48, (.10, .055, .03), 0.65), scalp=((.040, .022, .012), under_hair)), hair_of,
    dict(hair=[((.065, .034, .017), .5), ((.125, .068, .033), .3), ((.030, .016, .009), .2)], brow=[((.055, .028, .013), .8), ((.12, .06, .03), .2)], rough=.58), worn=0.18, iris=((.022, .075, .085), (.085, .25, .28)))
