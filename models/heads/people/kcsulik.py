from person import *
from styles import *
import wear

def spiral(x, z, r, turns, start, way):
    a = np.linspace(0, 1, 26); t = np.radians(start) + way * a * turns * 2 * np.pi; q = r * (1 - .82 * a); return [(x + b * np.cos(c), z + b * np.sin(c)) for b, c in zip(q, t)]

def ink(s, h, c):
    """Marks of his tribe: from between the brows two arms rise and curl over the forehead, two smaller ones inside them, spikes at the crown."""
    D = np.full(len(s.p), 9., F)
    for k in (1, -1):
        arm = [(.35, 2.2), (1.4, 2.5), (3.2, 2.7), (4.6, 3.5), (5.1, 5.0), (4.7, 6.6), (3.7, 7.5)]; curl = spiral(3.25, 6.55, .95, 1.15, 80, 1); inner = [(.45, 2.5), (1.1, 3.1), (1.55, 4.1), (1.5, 4.9)]; hook = spiral(1.05, 4.9, .48, 1.0, 0, 1)
        for l, a0, a1 in ((arm, .42, .30), (curl, .28, .10), (inner, .26, .16), (hook, .16, .07), ([(5.0, 3.6), (5.9, 2.4), (6.2, 1.2)], .26, .05), ([(4.9, 4.9), (6.1, 4.6), (6.6, 3.8)], .20, .04), ([(4.2, -2.6), (5.2, -3.2), (6.0, -2.7)], .20, .05), ([(4.0, -3.4), (5.0, -4.2), (5.8, -4.0)], .16, .04)):
            line = bez([(k * p[0], p[1], 0) for p in l], 40)[:, :2]; d, al = s.dist(s.on(line), .7); D = np.minimum(D, d - (a0 + (a1 - a0) * al) * .5)
    x, y, z = s.p.T; wedge = np.maximum(np.abs(x) - .62 * smooth01(z, 6.6, 10.2) * (y > 0), 6.7 - z); D = np.where((y > -3) & (z > 6), np.minimum(D, wedge), D)
    return skin.blend(c, (.020, .012, .010), .93 * smooth01(-D, -.05, .035) * (y > -3.5))

def folds(s, h): return lines(s, h, nose_fold=.42, crow=.10, under=.28, frown=.30, chin=.12, rough=.07, fine=.03) - .02 * smooth01(.12 - cells(s.p, .5, 9)[0], 0, .1)

def hair_of(R, s, h, rng):
    m = smooth01(.62 * smooth01(s.p[:, 2], 6.6, 10.2) - np.abs(s.p[:, 0]), -.05, .1) * (s.p[:, 2] > 7) * (s.p[:, 1] > -3); tufts(R, s, h, rng, m * 2, ((.24, .6, .8),), lambda p, n: np.tile(V3(0, -1, 0), (len(p), 1)), .3, .0, (.03, .1), wide=(.35, .6), cells_=(1, 2), segments=3)
    brows(R, s, h, rng, [(.9, 1.25), (2.4, 1.55), (4.0, 1.75), (5.2, 1.1)], .4, 55, .6, .4, .06, .15); lashes(R, h, rng, .4, .15)

def worn(h):
    G = Parts(); z = h.base_z + .30; y = 9.9 + .5 * h.nose_out
    for k in (1, -1):                                                                                         # a jaw bone through the nose, thin in the middle, knuckled at the ends
        l = bez([(k * .15, y + .35, z), (k * 1.6, y + .45, z + .12), (k * 3.2, y - .1, z + .30), (k * 5.0, y - 1.35, z - .05), (k * 6.2, y - 2.5, z - .55)], 26); r = np.interp(np.linspace(0, 1, len(l)), [0, .22, .5, .72, .9, 1], [.24, .27, .52, .60, .42, .20]); G.add(*pipe(l, r, 12), 'bone', 420)
        G.add(*pipe(bez([l[13], l[13] + V3(k * .4, .1, .65), l[13] + V3(k * 1.1, -.35, .95)], 8), [.30, .28, .24, .20, .16, .13, .10, .08][:len(bez([l[13]] * 3, 8))], 9), 'bone', 120)
        c = lobe(h, k) + V3(k * .1, .1, .45); G.add(*lathe(rounded_([(.02, -.5), (.62, -.5), (.72, -.2), (.55, .1), (.68, .45), (.02, .55)]), c, (k, .25, 0), 18), 'jade', 260); t = bez([c + V3(k * .5, .1, 0), c + V3(k * 1.3, .3, -.35), c + V3(k * 2.1, .4, -1.05), c + V3(k * 2.9, .5, -1.35)], 16); G.add(*pipe(t, np.linspace(.42, .07, len(t)), 10), 'jade', 200)
    return G, dict(bone=looks.bone('su_bone', (.62, .52, .36), (.22, .13, .06)), jade=looks.bone('su_jade', (.10, .22, .14), (.03, .075, .045)))
from gear import rounded as rounded_

person = Sitter('kcsulik', dict(widths=(7.4, 7.3, 6.2, 3.6), wide=1.0, crown=1.05, forehead=.1, jaw_wide=1.0, jaw_heavy=1.02, chin_wide=1.05, brow=1.25, brow_z=-.05, brow_in=.2, socket=1.1, slit_up=.26, slit_low=.24, slit_w=1.4, eye_r=1.24, tilt=.04, lid_heavy=.75, bag=.35,
    nose_long=-.25, nose_out=.0, bridge=1.3, tip=1.22, wing=1.4, nose_wide=1.5, nostril=1.1, mouth_w=2.95, mouth_z=-7.0, lip_up=1.35, lip_low=1.45, lips_out=.2, corners=-.02, cheekbone=1.45, neck=1.2, cords=1.3, ear=1.08, ear_out=.5), folds,
    dict(pale=(.36, .190, .100), deep=(.24, .110, .054), red=(.36, .100, .052), warm=(.42, .235, .12), socket=(.070, .030, .020), shadow=1.3, crease=(.070, .026, .015), lip=(.27, .115, .080), blotch=1.2, stubble=.3, beard=(.07, .05, .04), shine=.2, rough=.52, marks=ink), hair_of,
    dict(hair=[((.014, .009, .007), 1.)], brow=[((.016, .010, .008), 1.)], rough=.6), iris=((.018, .008, .004), (.055, .024, .010)), white=(.55, .46, .36), extras=worn)
person.pile = 0.
