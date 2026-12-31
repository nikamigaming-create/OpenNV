from person import *
from styles import *

EDGE = ([0, 7, 16, 28, 42, 54, 64, 73, 80, 90, 100, 112, 130, 180], [5.7, 6.3, 7.1, 7.4, 6.4, 4.6, 2.6, .4, -1.9, -1.6, 1.6, .4, -4.2, -6.0])
TOP = V3(0, -6, 10)

def folds(s, h):
    K = s.stroke; D = lines(s, h, nose_fold=.55, mouth_fold=.38, crow=.12, under=.24, forehead=.10, frown=.30, cheek=.34, chin=.2, neck=.12, rough=.09, fine=.05, rows=3)
    D += K([(4.7, -1.9), (5.2, -3.0), (5.0, -3.9)], .16, .30, .7)                                             # an old scar on the cheekbone
    D += scowl(s, h, .5, .35); return D - .045 * smooth01(.17 - cells(s.p, .75, 9)[0], 0, .14) * (s.p[:, 1] > 3) * (np.abs(s.p[:, 0]) > 1.6) * (s.p[:, 2] < 0)

def hair_of(R, s, h, rng):
    """Dark hair cropped short, combed forward into a blunt peak."""
    m = grows(s.p, h, EDGE, .3, -4.); high = lambda p: .62 + .55 * smooth01(p[:, 2], 2, 8)
    tufts(R, s, h, rng, m, ((.52, 1.7, .30), (.54, 2.0, .5)), lambda p, n: p - TOP + smooth01(p[:, 1], 0, 6)[:, None] * V3(.25, .1, 0), .24, .12, (.05, .30), wide=(.7, 1.15), cells_=(1, 2, 0, 1), scale=high)
    brows(R, s, h, rng, [(.8, 1.05), (2.4, 1.25), (4.1, 1.45), (5.5, .8)], .75, 260, .9, .5, .10, .25); lashes(R, h, rng, .4, .15)

def under_hair(s): return .93 * smooth01(hairline(s.p, EDGE) + .2 * noise(s.p, .5, 3), -.2, .45) * (1 - on_ear(s.p, person.head)) * (s.p[:, 2] > -4.6)

def cuff(h):
    G = Parts(); at = V3(6.85 * h.wide + .45 + .3 * h.ear_out, -2.5, 1.0); a = np.linspace(0, 2 * np.pi, 21)
    for z in (0, -.75): c = at + V3(.45, -.35, z); G.add(*pipe([c + V3(.34 * np.cos(t), .10 * np.cos(t), .34 * np.sin(t)) for t in a], .075, 8, caps=False), 'steel')
    return G, dict(steel=looks.metal('dk_steel', (.62, .62, .60), (.2, .2, .2), .25, worn=.95, rusty=0.))

person = Sitter('decker', dict(widths=(7.5, 7.1, 6.0, 3.4), wide=1.06, crown=.97, forehead=.3, jaw_wide=1.17, jaw_heavy=1.2, chin_wide=1.45, chin_out=.25, chin_down=.45, cleft=.10, brow=1.75, brow_z=-.35, brow_in=.45, shelf=.65, socket=1.6, slit_up=.30, slit_low=.30, slit_w=1.3, eye_r=1.18, lid_heavy=.6, bag=.15,
    nose_long=-.15, nose_out=.45, bridge=1.45, hump=.30, tip=1.28, wing=1.3, nose_wide=1.38, crooked=.35, mouth_w=3.35, mouth_z=-6.5, lip_up=.75, lip_low=.95, corners=-.30, ear=1.12, ear_out=.75, neck=1.22, cheekbone=1.35, jowl=.15), folds,
    dict(pale=(.56, .335, .19), deep=(.40, .215, .115), red=(.46, .15, .085), warm=(.58, .36, .19), stubble=1.15, beard=(.24, .22, .20), blotch=1.7, spots=.3, pores=1.3, lip=(.42, .185, .125), brow=([(.8, 1.05), (2.4, 1.25), (4.1, 1.45), (5.5, .8)], 0.72, (.13, .075, .04), 0.6), scalp=((.045, .028, .016), under_hair)), hair_of,
    dict(hair=[((.060, .036, .020), .5), ((.115, .070, .038), .3), ((.028, .017, .010), .2)], brow=[((.075, .045, .022), .7), ((.16, .10, .05), .3)], rough=.6), iris=((.045, .055, .060), (.16, .20, .21)), extras=cuff)
person.crooked = 6
person.pile = 1.0
person.head.grim = 0.3
