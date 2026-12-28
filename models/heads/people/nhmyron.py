from person import *
from styles import *
import wear

EDGE = ([0, 14, 28, 42, 55, 66, 74, 82, 90, 100, 112, 130, 180], [7.0, 6.9, 6.6, 5.8, 4.4, 2.8, .8, -1.2, -.8, 1.8, .2, -4.0, -5.6])

def folds(s, h):
    D = lines(s, h, nose_fold=.10, under=.14, rough=.035, fine=.012); r = np.random.default_rng(12)
    for _ in range(26): i = r.choice(np.where((s.p[:, 1] > 4.5) & (np.abs(s.p[:, 0]) > 1.7) & (np.abs(s.p[:, 0]) < 5.6) & (s.p[:, 2] < -2.2) & (s.p[:, 2] > -9.5))[0]); D += .05 * r.uniform(.5, 1.2) * np.exp(-(nrm(s.p - s.p[i]) / .13) ** 2)
    return D

def spots(s, h, c): return skin.blend(c, (.50, .12, .07), .55 * smooth01(.16 - cells(s.p, 1.0, 71)[0], 0, .12) * (cells(s.p, 1.0, 71)[2] > .45) * smooth01(-s.p[:, 2], 2., 3.) * smooth01(s.p[:, 1], 3, 5) * (np.abs(s.p[:, 0]) > 1.4))

def hair_of(R, s, h, rng):
    """A blond bowl: combed down from the crown and cut off in one line."""
    m = grows(s.p, h, EDGE, .25, -3.6); T = V3(0, -4.5, 11.); front = lambda p: smooth01(p[:, 1], 0, 6)
    tufts(R, s, h, rng, m, ((.62, 4.6, .10), (.64, 5.2, .18), (.72, 5.4, .26)), lambda p, n: p - T, .07, .22, (.08, .42), wide=(.9, 1.4), cells_=(0, 3, 0, 1), roll=10, scale=lambda p: np.clip((np.linalg.norm(p - T, axis=1) * .0 + (p[:, 2] - np.interp(np.abs(np.degrees(np.arctan2(p[:, 0], p[:, 1]))), [0, 40, 70, 95, 130, 180], [4.8, 4.6, 1.6, -.5, -4.8, -6.])) / 4.6), .22, 1.) )
    brows(R, s, h, rng, [(1.0, 1.95), (2.4, 2.75), (4.0, 2.95), (5.2, 2.1)], .36, 70, .7, .36, .06, .12); lashes(R, h, rng, .45, .2)

def under_hair(s): return .75 * smooth01(hairline(s.p, EDGE) + .2 * noise(s.p, .6, 3), -.2, .5) * (1 - on_ear(s.p, person.head)) * (s.p[:, 2] > -4.4)

person = Sitter('nhmyron', dict(widths=(6.9, 6.2, 4.6, 2.5), wide=.95, long=.97, crown=1.02, jaw_wide=.88, jaw_heavy=.88, chin_wide=.80, chin_down=-.05, chin_out=-.25, brow=.5, brow_z=.75, socket=.8, young=0.4, nose_soft=0.3, eye_r=1.42, eye_x=3.2, slit_up=.64, slit_low=.52, slit_w=1.50, tilt=.0, lid_heavy=-.2, bag=.30, bulge=.18,
    nose_long=.25, nose_out=-.05, bridge=.80, tip=.92, wing=.92, nose_wide=.92, mouth_w=2.35, mouth_z=-6.95, lip_up=.75, lip_low=.9, pit=.4, corners=.02, cheekbone=.8, cheek_full=-.25, neck=.80, adam=.6, cords=.4, ear=1.18, ear_out=.75), folds,
    dict(pale=(.58, .405, .265), deep=(.44, .28, .17), red=(.52, .19, .12), warm=(.60, .42, .25), socket=(.26, .14, .11), shadow=1.1, crease=(.20, .09, .055), lip=(.50, .24, .185), blotch=1.1, freckles=.3, shine=.2, rough=.52, flush=.9, brow=([(1.0, 1.95), (2.4, 2.75), (4.0, 2.95), (5.2, 2.1)], 0.36, (.26, .15, .07), 0.55), scalp=((.27, .17, .06), under_hair), marks=spots), hair_of,
    dict(hair=[((.42, .27, .085), .5), ((.58, .41, .16), .3), ((.23, .135, .038), .2)], brow=[((.24, .14, .055), .7), ((.36, .23, .10), .3)], lash=(.09, .055, .03), rough=.5), broad=0.1, stern=0, worn=0.08, iris=((.015, .10, .035), (.05, .36, .12)))
