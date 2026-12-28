from person import *
from styles import *
import wear

class Hooded(Sitter): clothed = True

EDGE = ([0, 8, 18, 30, 42, 54, 64, 73, 80, 90, 100, 112, 130, 180], [8.0, 8.8, 9.6, 9.6, 8.4, 6.2, 3.8, 1.6, -1.6, -1.4, 1.6, .4, -4.6, -6.5])

def folds(s, h):
    D = lines(s, h, nose_fold=.52, mouth_fold=.30, crow=.12, under=.28, forehead=.20, frown=.48, cheek=.30, chin=.18, lips=.03, neck=.2, rough=.08, fine=.035, vee=True, rows=5); return D + scowl(s, h, .5, .35)

def hair_of(R, s, h, rng):
    """Black hair combed back, one curl on the forehead, and two small tufts at the corners of the mouth."""
    m = grows(s.p, h, EDGE, .3, -3.); tufts(R, s, h, rng, m, ((.72, 3.2, .06),), lambda p, n: np.tile(V3(0, -1, .1), (len(p), 1)), .06, .05, (.05, .2), wide=(1., 1.5), cells_=(0, 3, 1), roll=9)
    for i in range(7):
        a = np.linspace(0, 1, 7); x = .1 + .12 * i; l = np.stack([.55 * x + .55 * np.sin(a * 3.4) + .1 * i, 7.9 + .55 * np.sin(a * 2.6), 8.6 - 2.5 * a + .55 * np.sin(a * 4.) * a], 1).astype(F)[None]; t = unit(np.gradient(l, axis=1)); ac = unit(np.cross(t, np.tile(V3(0, 1, 0), (1, 7, 1)))); R.add(l, np.full((1, 7), .42) * np.linspace(1, .5, 7), ac, np.tile(unit(V3(0, 1, .3)), (1, 7, 1)), np.array([4 if i % 2 else 2]), 0)
    x, y, z = s.p.T; t = smooth01(.55 - np.abs(np.abs(x) - h.mouth_w - .15), 0, .3) * smooth01(.45 - np.abs(z - h.mouth_z - .05), 0, .25) * (y > 5); beard(R, s, h, rng, t * 2, 1.0, .16, .15, .4)
    brows(R, s, h, rng, [(.75, 1.25), (2.3, 1.60), (4.0, 2.05), (5.3, 1.75)], .50, 95, .85, .45, .07, .16); lashes(R, h, rng, .45, .2)

def under_hair(s): return .9 * smooth01(hairline(s.p, EDGE) + .2 * noise(s.p, .6, 3), -.2, .5) * (1 - on_ear(s.p, person.head)) * (s.p[:, 2] > -5)

def hood(h):
    G = Parts(); s = wear.Hood([(0, 9.5), (3.2, 9.7), (5.9, 7.8), (7.1, 3.), (7.3, -3.5), (6.4, -9.), (3.9, -14.), (0, -17.6)], (10.3, 11.7, 11.4), (0, -2.1, 3.3), neck=(9.8, 11.2), band=1.55, roll=.42, seed=7).skin(.17); G.add(s.p, s.q, 'cloth_hood', 8200, **s.m)
    return G, dict(cloth_hood=wear.hood_cloth('mo_hood', (.120, .010, .105), (.050, .004, .046), (.42, .195, .022), (.018, .008, .014)))

person = Hooded('morph', dict(widths=(7.2, 6.7, 5.3, 3.1), wide=.97, crown=1.02, forehead=.15, jaw_wide=.90, jaw_heavy=.92, chin_wide=.9, chin_down=.45, chin_out=.1, brow=1.15, shelf=.25, brow_z=-.05, brow_in=.28, socket=1.05, slit_up=.52, slit_low=.40, eye_r=1.26, lid_heavy=.1, bag=.35, under_eye=.7,
    nose_long=.5, nose_out=.45, bridge=1.0, hump=.25, tip=.96, wing=1.05, nose_wide=1.02, crooked=.10, mouth_w=2.85, mouth_z=-7.3, lip_up=.55, lip_low=.75, corners=-.30, cheekbone=1.25, cheek_full=-.4, ear=1.05, neck=.95, cords=1.2), folds,
    dict(pale=(.50, .31, .20), deep=(.36, .20, .12), red=(.45, .14, .09), warm=(.52, .33, .20), shadow=1.3, blotch=1.4, spots=.35, stubble=.55, beard=(.16, .13, .105), lip=(.33, .15, .115), brow=([(.75, 1.25), (2.3, 1.60), (4.0, 2.05), (5.3, 1.75)], 0.5, (.13, .065, .035), 0.6), scalp=((.018, .013, .010), under_hair)), hair_of,
    dict(hair=[((.020, .013, .010), .6), ((.050, .034, .026), .3), ((.10, .075, .06), .1)], brow=[((.070, .036, .018), .7), ((.14, .075, .04), .3)], rough=.6), broad=0.6, stern=0.7, iris=((.010, .060, .022), (.035, .22, .075)), extras=hood)
person.pile = 0.
person.head.grim = 0.26
