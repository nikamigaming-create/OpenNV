from person import *
from styles import *
import wear

def folds(s, h): return lines(s, h, nose_fold=.16, under=.10, frown=.06, rough=.035, fine=.014)
EDGE = ([0, 14, 28, 42, 55, 66, 74, 82, 90, 100, 112, 130, 180], [7.4, 7.3, 7.0, 6.2, 4.8, 3.0, 1.2, -.2, .4, 1.8, .2, -4.4, -6.0])

def hair_of(R, s, h, rng):
    """Short twists standing up all over the head, falling a little at the edge."""
    m = grows(s.p, h, EDGE, .3, -4.5); i = scatter(s, m * .6, .68, 5); p, n = s.p[i], s.n[i]; high = smooth01(p[:, 2], 2, 9); d = n * (.6 + .7 * high)[:, None] + V3(0, .15, -.45) * (1 - high)[:, None] + rng.normal(0, .42, p.shape); L = rng.uniform(1.7, 3.2, len(i)) * (.6 + .5 * high)
    def bend(q, t): return 1.5 * np.stack([noise(q, .9, 41), noise(q, .9, 42), noise(q, .9, 43)], 1)
    l = grow(h.solid, p, n, d, L, 5, fall=.12, bend=bend, clear=(.05, .35), sink=.1)
    for turned in (0, 90): r = np.radians(turned); t = unit(np.gradient(l, axis=1)); o = np.repeat(n[:, None], 5, 1); a = unit(np.cross(t, o + 1e-3)); b = np.cross(a, t); ac = a * np.cos(r) + b * np.sin(r); R.add(l, np.full((len(l), 5), .50), ac, unit(o * .5 + (b if turned == 0 else -a) * .5), rng.choice((2, 6), len(l)), 0, rng.random(len(l)) < .5)
    tufts(R, s, h, rng, m, ((.62, 1.1, .5),), lambda p, n: p - V3(0, -3, 11), .5, .1, (.05, .2), wide=(.7, 1.1), cells_=(1, 2), segments=3, seed=9)
    brows(R, s, h, rng, [(1.0, 1.85), (2.4, 2.35), (4.0, 2.60), (5.3, 1.95)], .32, 80, .65, .35, .05, .10); lashes(R, h, rng, .55, .22, 12)

def under_hair(s): return .93 * smooth01(hairline(s.p, EDGE) + .3 * noise(s.p, .5, 3), -.2, .6) * (1 - on_ear(s.p, person.head)) * (s.p[:, 2] > -5)

def worn(h):
    G = wear.glasses(h, [(-1.85, .55), (-1.75, -.75), (-1.2, -1.20), (.6, -1.25), (1.75, -.95), (2.15, .60), (1.2, .92), (-.9, .90)], .095, 1.5, .10, low=-.30); y = h.eye_y + 2.62; G.add(*block(V3(0, y, .30), (.62, .16, .24), .07), 'tape')
    return G, dict(wire=looks.bone('ly_frame', (.10, .042, .020), (.035, .015, .009)), tape=looks.cloth('ly_tape', (.55, .52, .44), (.36, .33, .26), weave=.05))

person = Sitter('vclynett', dict(widths=(7.0, 6.9, 6.0, 3.7), wide=.96, long=.97, crown=1.0, jaw_wide=.90, jaw_heavy=.92, chin_wide=.95, chin_down=-.15, brow=.7, brow_z=.25, socket=.85, young=0.6, nose_soft=0.5, eye_r=1.28, slit_up=.50, slit_low=.40, slit_w=1.42, tilt=.05, lid_heavy=.05, bag=.12,
    nose_long=-.2, nose_out=-.20, bridge=1.05, tip=1.08, wing=1.18, nose_wide=1.28, mouth_w=2.5, mouth_z=-6.7, lip_up=1.15, lip_low=1.25, pit=.4, corners=-.04, lips_out=.15, cheekbone=1.25, neck=.86, adam=-.6, cords=.4, ear=.95), folds,
    dict(pale=(.36, .175, .082), deep=(.25, .105, .046), red=(.38, .105, .052), warm=(.38, .195, .09), socket=(.10, .040, .026), shadow=1., crease=(.085, .030, .017), lip=(.26, .088, .066), blotch=.9, shine=.16, brow=([(1.0, 1.85), (2.4, 2.35), (4.0, 2.60), (5.3, 1.95)], 0.32, (.035, .017, .010), 0.7), scalp=((.012, .008, .006), under_hair)), hair_of,
    dict(hair=[((.018, .011, .008), .6), ((.050, .030, .018), .3), ((.10, .06, .036), .1)], brow=[((.018, .011, .008), 1.)], rough=.66), broad=0.6, stern=0.3, worn=0.12, iris=((.13, .16, .17), (.38, .44, .46)), extras=worn)
