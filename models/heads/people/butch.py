from person import *
from styles import *

EDGE = ([0, 14, 28, 42, 52, 62, 71, 80, 90, 100, 112, 130, 180], [9.5, 9.6, 9.0, 7.6, 5.6, 3.4, .8, -2.4, -2.2, 1.6, .4, -4.2, -6.0])

def folds(s, h): return lines(s, h, nose_fold=.40, mouth_fold=.22, crow=.11, under=.20, forehead=.15, frown=.32, cheek=.10, chin=.18, neck=.15, rough=.09, fine=.045, rows=4) + scowl(s, h, .5, .3)

def hair_of(R, s, h, rng):
    """Ginger, worn away on top, cropped at the sides; heavy brows, a tuft under the lip."""
    P = s.p; high = smooth01(P[:, 2], 7.5, 9.5); m = grows(P, h, EDGE, .8, -4.) * (1 - .45 * high)
    tufts(R, s, h, rng, m, ((.46, 1.0, .35), (.50, 1.15, .5)), lambda p, n: np.where(p[:, 2:] > 6, V3(0, -.3, .3), V3(0, -.55, -1)) , .25, .1, (.03, .16), wide=(.55, .95), cells_=(4, 1, 5, 2))
    bushy(R, s, h, rng, [(.7, 1.15), (2.4, 1.35), (4.4, 1.42), (6.3, 1.0)], 1.0, .5, 1.4, 200); lashes(R, h, rng, .4, .2)
    x, y, z = P.T; tuft = smooth01(.75 - np.abs(x), 0, .4) * smooth01(h.lip_bottom(x) - .1 - z, 0, .2) * smooth01(z - h.mouth_z + 2.5, 0, .5) * (y > 5); beard(R, s, h, rng, tuft, 1.0, .22, .2, .5); beard(R, s, h, rng, .5 * np.maximum(lip_beard(P, h), jaw_mask(P, h)), .42, .42, .4, .5)

def under_hair(s): return .62 * smooth01(hairline(s.p, EDGE) + .3 * noise(s.p, .6, 3), -.4, 1.4) * (1 - on_ear(s.p, person.head)) * (s.p[:, 2] > -4.6) * (1 - .6 * smooth01(s.p[:, 2], 7, 9.5))

person = Sitter('butch', dict(widths=(7.6, 7.5, 6.8, 4.0), wide=1.10, crown=1.0, forehead=.25, jaw_wide=1.14, jaw_heavy=1.12, chin_wide=1.35, chin_down=-.25, brow=1.55, brow_z=-.2, brow_in=.40, shelf=.7, socket=1.5, slit_up=.36, slit_low=.31, eye_r=1.2, lid_heavy=.5, bag=.12,
    nose_long=-.25, nose_out=.15, bridge=1.4, tip=1.22, wing=1.25, nose_wide=1.36, crooked=-.18, mouth_w=3.3, mouth_z=-6.45, lip_up=.6, lip_low=.75, corners=.06, ear=1.02, ear_out=.6, neck=1.2, cheek_full=.4, jowl=.25), folds,
    dict(pale=(.52, .305, .195), deep=(.37, .195, .115), red=(.48, .14, .085), warm=(.54, .33, .19), stubble=1.1, beard=(.24, .125, .06), blotch=1.6, freckles=.6, flush=1.2, lip=(.38, .165, .12), brow=([(.75, 1.15), (2.4, 1.50), (4.2, 1.65), (5.7, .95)], 0.95, (.30, .13, .05), 0.5), scalp=((.22, .095, .04), under_hair)), hair_of,
    dict(hair=[((.26, .105, .038), .5), ((.40, .19, .075), .3), ((.13, .052, .020), .2)], brow=[((.30, .13, .045), .6), ((.44, .22, .085), .4)], lash=(.12, .055, .025), rough=.6), worn=0.15, iris=((.035, .085, .10), (.13, .27, .31)))
person.pile = .3
person.head.grim = 0.22
