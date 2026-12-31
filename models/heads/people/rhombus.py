from person import *
from styles import *
import wear

EDGE = ([0, 14, 28, 42, 55, 66, 74, 82, 90, 100, 112, 130, 180], [7.4, 7.4, 7.8, 7.0, 5.0, 2.8, .4, -2.4, -2.0, 1.6, .4, -4.2, -6.0])

def folds(s, h): return lines(s, h, nose_fold=.34, crow=.08, under=.16, forehead=.10, frown=.30, chin=.12, rough=.06, fine=.028, rows=3) + scowl(s, h, .5, .3)

def hair_of(R, s, h, rng):
    """Short black curls, a moustache that hangs at the corners and a pointed beard."""
    P = s.p; m = grows(P, h, EDGE, .3, -4.)
    def bend(p, t): return .9 * np.stack([noise(p, 1.1, 41), noise(p, 1.1, 42), noise(p, 1.1, 43)], 1) * 1.6
    tufts(R, s, h, rng, m, ((.50, 1.9, .7), (.52, 2.3, 1.1)), lambda p, n: p - V3(0, -5, 10), .6, .10, (.06, .4), wide=(.55, .95), cells_=(2, 6, 1, 5), bend=bend, scale=lambda p: .55 + .6 * smooth01(p[:, 2], 2, 8), roll=45)
    brows(R, s, h, rng, [(.75, 1.10), (2.4, 1.60), (4.1, 1.95), (5.6, 1.35)], 1.0, 300, .95, .5, .10, .22); lashes(R, h, rng, .45, .2)
    x, y, z = P.T; ax = np.abs(x); hang = smooth01(.55 - np.abs(ax - h.mouth_w - .30), 0, .3) * smooth01(h.mouth_z + .5 - z, 0, .3) * smooth01(z - h.mouth_z + 1.7, 0, .4) * (y > 5); point = smooth01(1.75 - ax, 0, .6) * smooth01(h.lip_bottom(x) - .35 - z, 0, .3) * smooth01(z + 13, 0, 1.) * (y > 4)
    beard(R, s, h, rng, lip_beard(P, h) * 1.6, .95, .26, .22, .5); beard(R, s, h, rng, hang * 2, 1.1, .24, .2, .5); beard(R, s, h, rng, point, 2.0, .34, .22, .65); beard(R, s, h, rng, .4 * jaw_mask(P, h, -.2), .35, .45, .4, .45)

def under_hair(s): return np.maximum(.93 * smooth01(hairline(s.p, EDGE) + .2 * noise(s.p, .6, 3), -.2, .5) * (1 - on_ear(s.p, person.head)) * (s.p[:, 2] > -4.6), .5 * lip_beard(s.p, person.head))

person = Sitter('rhombus', dict(widths=(7.5, 7.4, 6.8, 4.0), wide=1.04, jaw_wide=1.08, jaw_heavy=1.08, chin_wide=1.1, chin_out=.15, brow=1.6, shelf=.50, brow_z=-.25, brow_in=.42, socket=1.65, slit_up=.38, slit_low=.33, eye_r=1.24, eye_y=6.8, lid_heavy=.35, bag=.12,
    nose_long=.05, nose_out=.35, bridge=1.15, hump=.15, tip=1.08, wing=1.15, nose_wide=1.16, mouth_w=2.7, mouth_z=-7.0, lip_up=.8, lip_low=1.0, corners=-.22, ear=.98, neck=1.12, cheekbone=1.3), folds,
    dict(pale=(.40, .225, .125), deep=(.28, .140, .072), red=(.40, .115, .062), warm=(.42, .245, .13), socket=(.040, .020, .012), shadow=2., stubble=1.1, beard=(.075, .058, .046), lip=(.29, .115, .085), blotch=1.2, spots=.15, brow=([(.75, 1.10), (2.4, 1.60), (4.1, 1.95), (5.6, 1.35)], 0.8, (.035, .021, .014), 0.65), scalp=((.012, .008, .007), under_hair)), hair_of,
    dict(hair=[((.016, .010, .008), .6), ((.040, .025, .018), .3), ((.080, .050, .034), .1)], brow=[((.016, .010, .008), .8), ((.045, .03, .02), .2)], beard=[((.018, .011, .008), .6), ((.055, .034, .022), .4)], rough=.62), worn=0.15, iris=((.022, .010, .005), (.070, .032, .013)))
person.head.grim = 0.25
