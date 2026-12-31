from person import *
from styles import *

EDGE = ([0, 14, 28, 42, 55, 66, 74, 82, 90, 100, 112, 130, 180], [7.3, 7.3, 7.1, 6.5, 5.2, 3.6, 1.8, .6, .8, 1.6, .4, -4.0, -6.0])
BROW = [(.40, 1.12), (1.8, 1.24), (3.6, 1.34), (5.4, 1.32), (6.9, 1.10)]
TOP = V3(.8, -5., 11)

def folds(s, h):
    K = s.stroke; D = lines(s, h, nose_fold=.09, under=.02, forehead=.05, neck=.15, rough=.05, fine=.03, rows=2) + K([(-.35, 4.9), (.02, 3.0), (-.05, 1.35)], .30, .42, .5) + K([(.75, 4.0), (.62, 3.0), (.5, 1.6)], .20, .14, .4) + K([(-1.15, .85), (-.2, .5), (1.1, .85)], .16, .42, .5)
    for k in (1, -1): D += K([(k * 2.3, -1.6), (k * 3.9, -2.35), (k * 5.6, -1.9)], 1.*.30, .04, .5); D += K([(k * 3.2, -3.1), (k * 4.7, -3.5), (k * 6.0, -2.9)], .7, -.20, .4)     # pouches, and the cheeks standing out below them
    return D

def beard_mask(P, h):
    """Along the jaw and round the chin only, from the height of the mouth's corners down."""
    x, y, z = P.T; ax = np.abs(x); edge = h.mouth_z + np.interp(ax, [0, 1.4, 2.8, 4.2, 6.0, 7.5], [-1.35, -1.5, -1.05, -.35, -.35, -3.]); return smooth01(edge + .45 * noise(P, .8, 19) - z, -.3, 1.7) * smooth01(z, -13., -11.8) * smooth01(y + .9 * noise(P, 1.1, 23), 1.2, 3.4)

def hair_of(R, s, h, rng):
    """A bowl of short ragged white locks, brows like a hedge drawn down into a frown, a short beard along the jaw."""
    P = s.p; m = grows(P, h, EDGE, low=-4.); front = lambda p: smooth01(p[:, 1], 1.5, 6.5) * smooth01(p[:, 2], 3, 7)
    tufts(R, s, h, rng, m, ((.62, 2.9, .05), (.66, 3.5, .10), (.74, 3.9, .16)), lambda p, n: p - TOP + front(p)[:, None] * V3(.35, .3, 0), .15, .24, (.06, .30), wide=(1.15, 1.9), cells_=(1, 2, 2, 6, 5), roll=11, edge=.85, scale=lambda p: 1 + .22 * front(p))
    bushy(R, s, h, rng, BROW, 1.15, .62, 1.6, 220, hang=.12); lashes(R, h, rng, .4, 0)
    z, m = P[:, 2], beard_mask(P, h); chin = smooth01(h.mouth_z - .6 - z, 0, 2.4) * smooth01(4.6 - np.abs(P[:, 0]), 0, 2.4)     # close at the cheeks, two centimetres at the chin
    beard(R, s, h, rng, m * (.5 + .5 * chin), 1.25, .36, .12, .72, cells_=(6, 7, 7)); beard(R, s, h, rng, m * chin, 2.4, .42, .30, .72, cells_=(6, 6, 7))

def thin_mask(P, h):
    """Single hairs above the beard, up to the ears."""
    x, y, z = P.T; ax = np.abs(x); edge = h.mouth_z + np.interp(ax, [0, 1.4, 2.8, 4.2, 6.0, 7.5], [-1.3, -1.4, -.6, .6, 1.9, 3.2]); return smooth01(edge + .8 * noise(P, 1.1, 21) - z, -.2, 2.2) * smooth01(z, -13., -11.8) * smooth01(y, -1.2, 1.2)

def under_hair(s): return np.maximum(.95 * smooth01(hairline(s.p, EDGE) + .2 * noise(s.p, .6, 3), -.2, .6) * (1 - on_ear(s.p, person.head)) * (s.p[:, 2] > -4.6), .80 * beard_mask(s.p, person.head) + .34 * thin_mask(s.p, person.head) + .22 * lip_beard(s.p, person.head))

person = Sitter('over', dict(widths=(8.3, 8.5, 8.3, 5.7), wide=1.10, crown=.98, jaw_wide=1.16, jaw_heavy=1.1, chin_wide=1.35, chin_out=.1, brow=1.8, shelf=1.05, brow_z=-.22, brow_in=.22, socket=1.7, eye_x=3.35, slit_up=.26, slit_low=.27, lid_heavy=1., bag=.32, eye_r=1.2, eye_y=6.55, young=.15,
    nose_long=-.5, nose_out=.1, bridge=1.35, tip=1.28, wing=1.2, nose_wide=1.30, nostril=.8, nose_soft=.5, mouth_w=3.12, mouth_z=-6.3, lip_up=.50, lip_low=.95, corners=.10, parted=1., pit=.3, cheek_full=.7, cheekbone=1.4, ear=1.28, ear_out=.9, neck=1.15, jowl=.4, crooked=-.08), folds,
    dict(pale=(.51, .365, .195), deep=(.265, .195, .100), red=(.48, .10, .060), warm=(.52, .34, .155), shadow=2., socket=(.022, .014, .009), shine=.36, blotch=1.7, spots=.7, flush=1.35, beard=(.15, .14, .11), stubble=1.5, brow=(BROW, 1.2, (.12, .105, .08), .9), lip=(.30, .165, .10), marks=lambda s, h, c: skin.blend(skin.blend(c, (.36, .055, .035), .50 * skin.blob(s.p, (5.0, 6., -1.6), (2.0, 3., 1.5))), (.30, .05, .035), .5 * skin.blob(s.p, (3.4, 7.5, -1.2), (2.0, 2., .8))), scalp=((.46, .44, .36), under_hair)), hair_of,
    dict(hair=[((.64, .63, .52), .5), ((.80, .79, .68), .38), ((.42, .43, .33), .12)], brow=[((.66, .65, .53), .85), ((.40, .39, .31), .15)], lash=(.10, .08, .06), beard=[((.68, .70, .57), .5), ((.84, .86, .73), .40), ((.42, .43, .33), .10)], roots=.15, rough=.78), broad=.6, stern=0., worn=.25, iris=((.030, .034, .034), (.10, .12, .12)))
person.pile = 1.2
person.head.grim = 0.34
