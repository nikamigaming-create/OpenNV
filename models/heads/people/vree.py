from person import *
from styles import *
import wear

def folds(s, h): return lines(s, h, nose_fold=.08, under=.04, rough=.03, fine=.010)

def hair_of(R, s, h, rng):
    """A shaved head; one long golden tail bound at the back and laid over the shoulder."""
    way = bez([(0, -9.6, 1.2), (1.8, -11.2, -1.5), (5.2, -9.8, -5.5), (8.3, -6.2, -9.5), (9.8, -2.5, -13.5), (9.6, .8, -18.), (8.9, 2.0, -21.)], 60); n = 190; t = np.linspace(0, 1, 9); L = np.stack([np.interp(t, np.linspace(0, 1, len(way)), way[:, i]) for i in range(3)], 1); T = unit(np.gradient(L, axis=0)); A = unit(np.cross(T, V3(0, 0, 1))); B = np.cross(T, A)
    a = rng.uniform(0, 6.28, n); r = np.sqrt(rng.uniform(.2, 1, n)); fat = np.interp(t, [0, .12, .45, .8, 1], [.35, .55, 1.25, 1.15, .45]); off = (np.cos(a) * r)[:, None, None] * A[None] + (np.sin(a) * r * .75)[:, None, None] * B[None]; lines_ = (L[None] + off * fat[None, :, None] + rng.normal(0, .04, (n, 9, 3))).astype(F); lay(R, lines_, rng.uniform(.6, 1., n), (0, 0, 0), rng.choice((0, 3, 1), n), 0, rng, 12, soft=.8, root_normals=None)
    brows(R, s, h, rng, [(1.1, 1.75), (2.4, 2.30), (3.9, 2.60), (5.2, 2.0)], .42, 130, .72, .34, .04, .08); lashes(R, h, rng, .65, .25, 13)

def under_hair(s): return .16 * smooth01(hairline(s.p, WOMAN), -.2, 1.5) * (1 - on_ear(s.p, person.head)) * (s.p[:, 2] > -6)

def worn(h):
    G = wear.glasses(h, [(-1.75, .10), (-1.45, -.62), (-.6, -1.02), (.5, -1.05), (1.45, -.70), (1.85, .10), (1.35, .55), (.2, .72), (-1.1, .58)], .05, 1.55, .45, low=-.75); c = lobe(h) + V3(.05, .05, -.32); a = np.linspace(0, 2 * np.pi, 21)
    for i, r in enumerate((.36, .30, .26)): b = c + V3(.12 * i, -.8 * i, 1.0 * i); G.add(*pipe([b + V3(.1 * np.cos(t), r * np.cos(t), r * np.sin(t)) for t in a], .05, 8, caps=False), 'wire')
    for k in (1, -1): G.add(*block(V3(k * (h.eye_x + 2.25), h.eye_y + 1.65, -.45), (.34, .22, .22), .06), 'wire')
    p, q = lathe([(.42, -.55), (.62, -.45), (.62, .45), (.42, .55)], (.55, -10.6, .1), (.45, -.55, -.8), 24); G.add(p, q, 'wire')
    return G, dict(wire=looks.metal('vr_gold', (.72, .44, .14), (.22, .11, .03), .22, worn=0.05, rusty=0.))

person = Sitter('vree', dict(widths=(7.0, 6.7, 5.9, 3.6), lips_out=-.2, wide=.95, long=1.0, crown=1.02, jaw_wide=.88, jaw_heavy=.90, chin_wide=.84, chin_down=-.4, brow=.5, brow_z=.3, socket=.75, young=0.75, nose_soft=0.8, eye_r=1.27, eye_x=3.15, slit_up=.42, slit_low=.34, slit_w=1.46, tilt=.12, lid_heavy=-.25, bulge=.17,
    nose_long=-.35, nose_out=-.35, bridge=.80, tip=.90, tip_up=.10, wing=.92, nose_wide=.95, mouth_w=2.65, mouth_z=-6.35, lip_up=.95, lip_low=1.15, pit=.3, corners=.04, cheekbone=1.05, under_eye=1.25, cheek_full=.05, neck=.80, adam=-1.2, cords=.2, ear=.92), folds,
    dict(pale=(.36, .165, .110), deep=(.25, .100, .064), red=(.38, .100, .066), warm=(.37, .17, .11), socket=(.13, .050, .042), shadow=.9, crease=(.095, .032, .022), lip=(.27, .115, .105), blotch=.7, pores=.6, flush=.8, shine=.14, brow=([(1.1, 1.75), (2.4, 2.30), (3.9, 2.60), (5.2, 2.0)], 0.26, (.05, .022, .015), 0.75), scalp=((.10, .06, .045), under_hair)), hair_of,
    dict(hair=[((.30, .165, .040), .5), ((.46, .29, .085), .3), ((.13, .065, .016), .2)], brow=[((.030, .015, .010), 1.)], rough=.5), broad=0.5, stern=0.25, worn=0.05, iris=((.045, .055, .035), (.15, .18, .11)), extras=worn)
person.pile = 0.
