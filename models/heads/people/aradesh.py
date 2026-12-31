from person import *
from styles import *
from skin import blob
from anatomy import lobe
from gear import Parts, pipe, lathe

def folds(s, h):
    """Few and strong: the fan of folds over the nose, the pouches, the lines from the nose, the cheeks drawn in."""
    K = s.stroke; D = np.zeros(len(s.p), F)
    for k in (1, -1):
        D += K([(k * 1.9, -3.6), (k * 3.1, -4.7), (k * 3.9, -6.3)], .30, .46, .6)
        D += K([(k * 2.0, -1.55), (k * 3.1, -2.15), (k * 4.7, -1.6)], .20, .30, .5); D += K([(k * 3.4, -2.75), (k * 4.7, -3.2), (k * 5.8, -2.7)], .22, .10, .4)
        for i in range(3): D += K([(k * 4.95, .2 - .45 * i), (k * 5.9, .5 - .85 * i)], .10, .07)
        D += K([(k * .55, 5.2), (k * .45, 4.0), (k * .32, 2.4)], .22, .30, .5); D += K([(k * 2.6, 6.1), (k * 1.5, 4.9), (k * .95, 3.3)], .24, .26, .5); D += K([(k * 4.6, 5.3), (k * 3.2, 4.9), (k * 1.9, 3.9)], .22, .16, .5)
        D += K([(k * 5.2, -3.8), (k * 4.7, -5.6), (k * 4.5, -7.2)], .6, .26, .5)
    D += K([(-1.1, 1.3), (0, 1.0), (1.1, 1.3)], .16, .28, .5); D += K([(-1.6, -8.2), (0, -8.5), (1.6, -8.2)], .3, .18)
    return D + fbm(s.p, 3., 5, 3) * .07 + fbm(s.p, .9, 6, 3) * .025

BROW = [(.25, 1.75), (1.7, 2.15), (3.4, 2.75), (5.0, 2.45), (6.1, 1.35)]
EDGE = ([0, 7, 16, 28, 42, 54, 64, 73, 80, 90, 100, 112, 130, 180], [7.0, 7.7, 8.5, 9.0, 8.0, 6.0, 3.6, 1.4, -1.2, -1.0, 1.7, .4, -4.5, -6.5])

def slick(R, s, h, rng):
    """Black hair combed straight back from a peak."""
    P = s.p; m = grows(P, h, EDGE, .45, -4.6)
    def comb(p, n): return V3(0, -1, .10) + V3(0, 0, -.9) * smooth01(-p[:, 1], 0, 7)[:, None] + V3(0, 0, .5) * smooth01(p[:, 1], 5, 8)[:, None]
    m = smooth01(hairline(P, EDGE), -.05, .35) * (1 - on_ear(P, h)) * (P[:, 2] > -4.6)
    tufts(R, s, h, rng, m, ((.58, 2.8, .0), (.62, 3.2, .0), (.70, 3.4, .01)), comb, .025, .0, (.02, .07), wide=(1.2, 1.8), cells_=(0, 3, 0, 3), roll=5, edge=.8, fine=False, segments=6, hug=.05)
    bushy(R, s, h, rng, BROW, 1.25, .50, 1.5, 330); lashes(R, h, rng, .5, .25)

def under_hair(s): return .92 * smooth01(hairline(s.p, EDGE) + .2 * noise(s.p, .6, 3), -.2, .5) * (1 - on_ear(s.p, person.head)) * (s.p[:, 2] > -6.5)

def earring(h):
    G = Parts(); c = lobe(h) + V3(.05, 0, -.42); a = np.linspace(0, 2 * np.pi, 25); G.add(*pipe([c + V3(.15 * np.cos(t), .75 * np.cos(t), .75 * np.sin(t)) for t in a], .085, 8, caps=False), 'gold'); b = np.linspace(.01, np.pi - .01, 10); G.add(*lathe([(.27 * np.sin(t), .27 * np.cos(t)) for t in b], c + V3(0, .1, -.85), (0, 0, 1), 16), 'pearl')
    return G, dict(gold=looks.metal('ar_gold', (.80, .50, .16), (.22, .11, .03), .22, worn=.95, rusty=0.), pearl=looks.bone('ar_pearl', (.72, .70, .66), (.5, .46, .42)))

person = Sitter('aradesh', dict(widths=(7.5, 7.2, 6.4, 3.7), wide=1.02, crown=1.03, jaw_wide=1.06, jaw_heavy=1.06, chin_wide=1.05, chin_down=1.15, chin_out=.2, cleft=.4, brow=1.55, brow_z=.85, brow_in=.25, eye_r=1.52, eye_x=3.25, eye_y=7.15, slit_up=.16, slit_low=.58, slit_w=1.62, lid_heavy=.15, bag=1., under_eye=0., tilt=-.08, bulge=.24,
    nose_long=.60, tip_up=-.55, nose_out=.85, bridge=1.2, hump=.5, tip=1.02, wing=1.28, nose_wide=1.32, nose_soft=.45, crooked=.12, mouth_w=2.95, mouth_z=-7.9, lip_up=.75, lip_low=1.05, corners=-.18, ear=1.14, ear_out=.4, cheekbone=1.1, neck=.98), folds,
    dict(pale=(.47, .220, .108), deep=(.27, .115, .054), grime=.45, red=(.40, .095, .045), warm=(.50, .27, .14), socket=(.085, .040, .030), shadow=2.5, crease=(.13, .050, .028), blotch=.9, stubble=.5, beard=(.095, .070, .055), lip=(.20, .095, .070), spots=.35, shine=.26, brow=(BROW, 1.0, (.030, .019, .014), 0.6), scalp=((.012, .008, .007), under_hair)), slick,
    dict(hair=[((.012, .009, .008), .6), ((.030, .022, .018), .3), ((.055, .042, .036), .1)], brow=[((.012, .009, .008), .7), ((.040, .032, .028), .3)], rough=.68), gaze=(.06, 1, -.12), iris=((.022, .018, .008), (.070, .058, .024)), extras=earring, white=(.58, .50, .38))
person.head.grim = 0.28
person.pile = .3
