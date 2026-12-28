from person import *
from styles import *
import wear

EDGE = ([0, 14, 28, 42, 55, 66, 74, 82, 90, 100, 112, 130, 180], [8.4, 8.3, 7.8, 6.9, 5.4, 3.6, 2.0, .6, .8, 1.8, .4, -4.8, -7.0])

def folds(s, h):
    K = s.stroke; D = lines(s, h, small=.85, nose_fold=.46, mouth_fold=.50, crow=.20, under=.30, forehead=.20, frown=.24, cheek=.26, chin=.2, lips=.07, neck=.22, rough=.10, fine=.05, rows=5)
    for k in (1, -1):
        for i in range(6): D += K([(k * (3.0 + .45 * i), -3.0 - .35 * i), (k * (3.9 + .42 * i), -4.2 - .4 * i), (k * (4.1 + .35 * i), -5.8 - .45 * i)], .10, .10, .4)
    a, b, _ = cells(s.p, .42, 9); return D - .016 * np.exp(-((b - a) / .055) ** 2) * (s.p[:, 1] > 1)

def tame(R, s, h, rng):
    """Short white hair drawn back; a hood goes over it."""
    P = s.p; m = grows(P, h, EDGE, .3, -5.); tufts(R, s, h, rng, m, ((.62, 2.4, .04), (.66, 3.0, .07)), lambda p, n: np.tile(V3(0, -1, .15), (len(p), 1)) + V3(0, 0, -.7) * smooth01(-p[:, 1], 1, 7)[:, None], .10, .05, (.05, .24), wide=(.8, 1.3), cells_=(0, 3, 1, 4), roll=12)
    brows(R, s, h, rng, [(1.0, 1.75), (2.4, 2.25), (4.0, 2.35), (5.2, 1.7)], .30, 40, .7, .4, .12, .25); lashes(R, h, rng, .35, 0)

def hair_of(R, s, h, rng):
    """Thin wiry hair behind a band, standing off wildly at the temples and sides, more on one side than the other."""
    P = s.p; x, y, z = P.T; m = grows(P, h, EDGE, .3, -5.); curl = lambda q, t: 1.1 * np.stack([noise(q, 1.6, 41), noise(q, 1.6, 42), noise(q, 1.6, 43)], 1)
    tufts(R, s, h, rng, m * .8, ((.70, 3.2, .10), (.74, 4.0, .22)), lambda p, n: V3(0, -1, .25) + V3(0, 0, -.7) * smooth01(-p[:, 1], 1, 7)[:, None], .16, .03, (.05, .5), wide=(.7, 1.2), cells_=(4, 5, 0, 7), roll=16, bend=curl)
    side = m * smooth01(np.abs(x), 3.6, 5.6) * smooth01(z, -4.5, -1.) * np.where(x < 0, 1., .5); wild = lambda p, n: np.c_[p[:, 0] * .45, -.55 * np.ones(len(p)), .16 * (p[:, 2] - 1.5)]
    tufts(R, s, h, rng, side, ((.62, 3.6, .7), (.66, 4.6, 1.1)), wild, .55, .10, (.1, 1.8), wide=(.7, 1.2), cells_=(5, 7, 4, 7), seed=21, roll=60, segments=6, bend=curl, over_ears=True, fine=False)
    brows(R, s, h, rng, [(1.0, 1.75), (2.4, 2.25), (4.0, 2.35), (5.2, 1.7)], .30, 40, .7, .4, .12, .25); lashes(R, h, rng, .35, 0)

def under_hair(s): return .55 * smooth01(hairline(s.p, EDGE) + .2 * noise(s.p, .6, 3), -.2, .7) * (1 - on_ear(s.p, person.head)) * (s.p[:, 2] > -6)

def tattoo(s, h, c):
    """Old ink on the throat: branches climbing from the collar."""
    D = np.full(len(s.p), 9., F)
    for l in ([(-.4, -20.5), (-.2, -17), (.4, -14.2), (.2, -12.6)], [(-.2, -17), (-1.6, -15.2), (-1.9, -13.6)], [(.2, -15.4), (1.7, -14.0), (2.4, -12.9)], [(-.3, -18.6), (1.6, -17.2), (2.7, -15.6)], [(-.3, -19.3), (-2., -17.9), (-3.0, -16.2)]): d, a = s.dist(s.on(bez([(*p, 0) for p in l])[:, :2]), .5); D = np.minimum(D, d - .10 * (1 - .6 * a))
    return skin.blend(c, (.05, .055, .05), .6 * smooth01(-D, -.05, .04))

def band(h):
    """A strap that frames the face: high over the forehead, down the temples and behind the ears; uneven slips of bone and three odd stones sewn to its front."""
    G = Parts(); r = np.random.default_rng(4)
    def body(Q): e = h.straight(Q); e = np.abs(e) * V3(1, 0, 0) + e * V3(0, 1, 1); return h.cheeks(h.skull(h.straight(Q), e), h.straight(Q), e)
    mid = lambda y: 7.1 + 1.0 * (y - 7.8)
    def strap(Q): d = body(Q); return np.maximum(si(si(d - .40, -(d - .06), .1), np.abs(Q[:, 2] - mid(Q[:, 1])) * .72 - .72, .15), -2.4 - Q[:, 2])
    p, q = mesh_of(strap, (-9.5, -4, -3), (9.5, 11, 12), .13); s = Skin(p, q); s.push(fbm(p, 1.1, 5, 3) * .10); G.add(s.p, s.q, 'hide', 1700, cup=s.cup(4))
    def at(x):
        """Where the strap runs at this place of the forehead."""
        z = 7.
        for _ in range(6): y = np.linspace(3, 12, 240); d = body(np.stack([np.full(240, x), y, np.full(240, z)], 1).astype(F)); y0 = float(y[np.argmin(np.abs(d - .40))]); z = .5 * z + .5 * mid(y0)
        return y0, z
    for x, up, lean, down in ((-3.0, 1.7, -.10, .9), (-1.75, 3.4, .12, .75), (-.9, 2.6, -.18, .6), (1.0, 3.9, .10, 1.0), (1.75, 4.6, -.06, .7), (3.9, 1.3, .2, .8)):
        y, z = at(x); l = bez([V3(x - lean * .4, y + .30, z - down), V3(x, y + .22, z + .3), V3(x + lean, y - .15, z + up * .6), V3(x + lean * 1.8, y - .9 + .2 * r.random(), z + up)], 14); G.add(*pipe(l, np.interp(np.linspace(0, 1, len(l)), [0, .06, .14, .5, .9, 1], [.16, .25, .16, .15, .13, .07]) * r.uniform(.85, 1.2), 8), 'bone')
    for x, a, b, w in ((-2.4, .34, .80, .3), (.1, .75, .55, .0), (3.0, .36, .85, -.25)): y, z = at(x); f = lambda Q: ell(Q, (x, y + .10, z - .05), (a * (1 + .45 * 0), .24, b), turn(0, np.degrees(w), 0)); p, q = mesh_of(f, (x - 1.1, y - .7, z - 1.1), (x + 1.1, y + .7, z + 1.1), .08); s = Skin(p, q); s.push(fbm(p, .55, int(9 * a), 2) * .16); G.add(s.p, s.q, 'jade', 220)
    for k in (1, -1):
        c = lobe(h, k) + V3(0, .1, .25); G.add(*pipe(bez([c, c + V3(.15 * k, .1, -.9), c + V3(.05 * k, 0, -2.0), c + V3(.25 * k, .1, -2.9)], 14), np.linspace(.10, .05, len(bez([c, c, c, c], 14))), 7), 'twig'); G.add(*pipe(bez([c + V3(.12 * k, .05, -1.3), c + V3(.45 * k, .1, -1.9), c + V3(.5 * k, .1, -2.4)], 8), .05, 6), 'twig')
    return G, dict(hide=looks.leather('ah_hide', (.115, .058, .028), (.045, .022, .012), .7), bone=looks.bone('ah_bone', (.52, .43, .28), (.17, .10, .045)), jade=looks.bone('ah_jade', (.055, .22, .19), (.018, .07, .06)), twig=looks.bone('ah_twig', (.14, .085, .045), (.045, .026, .014)))

person = Sitter('ahelder', dict(widths=(7.3, 7.2, 5.2, 2.6), wide=1.03, long=.95, crown=1.02, jaw_wide=.84, jaw_heavy=.86, chin_wide=.96, chin_down=-.60, brow=.85, brow_z=.35, socket=1.0, eye_r=1.32, eye_x=3.3, slit_up=.42, slit_low=.33, slit_w=1.46, tilt=.10, young=1., lid_heavy=.85, bag=.30, eye_y=6.7, under_eye=.5, jowl=.45,
    nose_long=-.35, nose_out=-.45, bridge=1.05, tip=.98, nose_soft=.7, wing=1.12, nose_wide=1.24, mouth_w=2.55, mouth_z=-6.75, lip_up=.35, lip_low=.62, lips_out=-.12, corners=-.6, cheekbone=1.5, cheek_full=.1, neck=.75, cords=1.7, adam=-.6, ear=.98), folds,
    dict(pale=(.52, .39, .225), deep=(.34, .235, .125), red=(.38, .125, .075), warm=(.50, .37, .21), socket=(.16, .080, .052), shadow=1.2, blotch=1.6, spots=.85, flush=.8, crease=(.12, .055, .030), lip=(.27, .155, .105), rough=.60, brow=([(1.0, 1.85), (2.4, 2.35), (4.0, 2.45), (5.2, 1.8)], .4, (.20, .14, .09), .5), scalp=((.30, .28, .25), under_hair), marks=tattoo), hair_of,
    dict(hair=[((.52, .52, .50), .55), ((.72, .72, .70), .25), ((.24, .235, .22), .2)], brow=[((.36, .34, .31), .6), ((.14, .12, .10), .4)], lash=(.05, .035, .028), rough=.55), broad=0.6, stern=0.4, iris=((.018, .010, .006), (.060, .032, .016)), white=(.46, .39, .30), extras=band)
person.milky = (1,)
person.head.grim = 0.22
