from person import *
from styles import *
import wear

class Ghoul(Head):
    """Flesh that has dried and torn: no nose to speak of, one cheek open over the teeth, one eye sunk."""
    def nose(self, d, P, q):
        b = self.base_z; d = su(d, ell(P, (0, 8.4, -1.3), (1.05, 1.7, 2.3), turn(-14, 0, 0)), .9); d = su(d, tube(P, [(0, 8.6, 1.4), (.05, 9.3, -.4), (.1, 9.9, -1.9)], [.45, .42, .30], .2), .5)
        d = su(d, ell(q, (1.15, 8.9, b + .9), (.55, .9, .85)), .5); d = ss(d, ell(P, (.42, 9.9, b + 1.1), (.46, 1.6, 1.05), turn(14, 0, 8)), .16); return ss(d, ell(P, (-.45, 9.8, b + .95), (.42, 1.5, .90), turn(14, 0, -8)), .16)
    def solid(self, P):
        d = super().solid(P); x, y, z = P.T; m = self.mouth_z
        tear = np.maximum(ell(P, (-1.35, 9.0, m + .10), (2.5, 2.4, .88), turn(0, 0, 0) @ turn(0, -10, 0)), 5.6 - y); d = ss(d, tear, .18)                 # the lips are gone on his left side
        for c, r in (((-4.9, 5.0, -4.6), (.9, 1.4, 1.5)), ((4.6, 6.4, -3.7), (.8, 1.0, 1.3)), ((3.7, 7.6, -6.0), (.55, 1.0, .9)), ((5.6, 3.4, -5.8), (.7, 1.2, 1.2)), ((2.9, 8.2, 4.6), (.8, .6, .6)), ((-3.4, 8.0, 5.4), (.7, .6, .9))): d = ss(d, ell(P, c, r), .5)
        return d

def strings(p, along, across, long, size, seed):
    """Dried sinews that run in one direction, with gaps between them."""
    w = .5 * np.stack([noise(p, 2.2, seed + 1), noise(p, 2.2, seed + 2), noise(p, 2.2, seed + 3)], 1); q = p + w; a = float(np.linalg.norm(along)); b = float(np.linalg.norm(across)); Q = np.stack([(q @ V3(*across)) / b, q[:, 1] * .7, (q @ V3(*along)) / a / long], 1).astype(F); return smooth01(ridged(Q, size, seed, 2), .05, .95)

def folds(s, h):
    """Large forms first: a brow like a knuckle, sinews from cheekbone to jaw with holes between them, one long fold from the nose to the chin; pocked skin only where it is stretched over bone."""
    p = s.p; x, y, z = p.T; ax = np.abs(x); K = s.stroke; even = np.stack([ax, y, z], 1).astype(F); D = np.zeros(len(p), F); face = smooth01(y, -1, 3); eye = smooth01(nrm(even - h.eye), 1.45, 2.4); lipless = 1 - .85 * np.exp(-((z - h.mouth_z) / 1.) ** 2) * (ax < 3.2) * (y > 5)
    cheek = face * smooth01(ax, 1.6, 2.8) * smooth01(-z, .6, 2.) * smooth01(z, -10.5, -8.) * eye * lipless; D += cheek * (1.0 * strings(even, (.42, 0, -.9), (.9, 0, .42), 4.2, 1.35, 7) - .62)
    neck = smooth01(-z, 9.5, 12) * smooth01(z, -24, -19); D += neck * (.75 * strings(even, (.12, 0, -1), (1, 0, .12), 6., 1.5, 9) - .45)
    top = face * smooth01(z, 1.2, 2.4) * (1 - smooth01(z, 6.5, 7.5)); D += top * eye * (.34 * fbm(p, 1.7, 6, 2) - .55 * smooth01(.34 - cells(p + .3 * noise(p, 1., 8)[:, None], 1.35, 5)[0], 0, .22) * smooth01(noise(p, 2.2, 11), -.1, .2))
    chin = face * smooth01(-z, 8.2, 9.2) * (ax < 3) * smooth01(z, -13, -11.5); D -= (.12 * chin + .05) * eye * lipless * smooth01(.34 - cells(p, .55, 15)[0], 0, .2); D += .06 * fbm(p, 1.2, 16, 3) * eye
    D += K([(1.0, -.4), (2.2, -3.4), (2.75, -6.8), (2.1, -10.2)], .34, .95, .45); D += K([(-1.2, -.6), (-2.4, -3.8), (-3.3, -6.6)], .30, .75, .45); D += K([(3.4, 4.8), (1.5, 3.2), (.35, 1.2)], .38, .85, .5); D += K([(-3.2, 4.6), (-1.4, 3.1), (-.35, 1.2)], .36, .85, .5); D += K([(0, 5.6), (.1, 3.6), (-.05, 2.2)], .25, .55, .4)
    return D

def flesh(s, h, c):
    p = s.p; x, y, z = p.T; cup = s.m['cup']; b = skin.blend; c = b(c, (.66, .50, .27), .7 * np.clip(-cup, 0, 1)); c = b(c, (.030, .014, .009), .85 * np.clip(cup - .05, 0, 1)); raw = smooth01(fbm(p, 2.4, 61, 4), .18, .42) * .75 + .95 * smooth01(z + .8 * noise(p, 1.4, 8), 7.2, 8.6) * smooth01(noise(p, 4, 12), -.15, .25)
    c = b(c, (.30, .035, .018), np.clip(raw, 0, 1) * .85); c = b(c, (.13, .012, .009), np.clip(raw, 0, 1) * np.clip(cup, 0, 1)); c = b(c, (.085, .092, .040), .5 * smooth01(fbm(p, 3.2, 63, 3), .15, .45)); gum = np.exp(-(np.maximum(nrm((p - V3(-1.9, 8.6, h.mouth_z + .15)) / V3(2.3, 2.6, 1.25)) - .75, 0) / .3) ** 2); return b(c, (.20, .035, .026), .7 * gum)

def hair_of(R, s, h, rng):
    m = smooth01(noise(s.p, 2.6, 5), .12, .3) * smooth01(s.p[:, 2], 5, 7) + .5 * smooth01(-s.p[:, 1], 3, 6) * (s.p[:, 2] > -3) * smooth01(noise(s.p, 2.2, 6), .05, .3); tufts(R, s, h, rng, m, ((.55, 2.4, .8),), lambda p, n: p - V3(0, -2, 11), .6, .12, (.05, .4), wide=(.5, .9), cells_=(7, 5, 4), roll=60)

def gear(h):
    """An iron band clamped round the skull, rods on one side, an old gramophone horn at the other ear."""
    G = Parts(); body = lambda Q: h.skull(Q, np.abs(Q) * V3(1, 0, 0) + Q * V3(0, 1, 1)); lift = lambda Q: Q[:, 2] - (5.0 + .10 * Q[:, 1] - .06 * Q[:, 0])
    p, q = mesh_of(lambda Q: si(si(body(Q) - 1.15, -(body(Q) - .15), .12), np.abs(lift(Q)) - 1.15, .2), (-10.5, -13.5, 2.5), (10.5, 11.5, 10.), .13); s = Skin(p, q); l = lift(s.p); s.push(fbm(p, 1.4, 5, 3) * .10 - .10 * np.exp(-((np.abs(l) - .82) / .08) ** 2)); G.add(s.p, s.q, 'iron', 2400)
    for a in np.arange(-150, 180, 30): r = np.radians(a); d = V3(np.sin(r), np.cos(r), 0); t = np.linspace(5, 13, 120); Q = (d * t[:, None] + V3(0, -1, 0)).astype(F); Q[:, 2] = 5.0 + .10 * Q[:, 1] - .06 * Q[:, 0]; c = Q[np.argmin(np.abs(body(Q) - 1.15))]; G.add(*rivet(c, d, .26, .18, 10), 'iron', 40)
    for k in (1, -1): G.add(*block(V3(k * 8.6, .8, 5.0 - .5 * k), (.95, .85, .60), .12), 'iron', 160); G.add(*pipe([V3(k * 8.9, .8, 5.0 - .5 * k), V3(k * 10.8, .8, 5.0 - .5 * k)], .30, 10), 'rust', 60)
    for x, y0, a, b in ((10.4, .3, 2.6, 9.6), (9.7, 1.4, 1.2, 7.6)): G.add(*pipe(bez([(x, y0, a), (x + .05, y0, 5.6), (x, y0, b - .5), (x - .5, y0 + .1, b), (x - 1.1, y0 + .2, b - .7), (x - 1.0, y0 + .2, b - 2.2)], 30), .13, 7), 'copper', 220)
    G.add(*pipe([V3(-10.4, .8, 5.2), V3(-10.4, .8, 8.6)], [.14, .10], 7), 'rust', 30); G.add(*pipe(bez([(-10.4, .8, 5.4), (-11.0, 1.0, 3.6), (-11.3, 1.2, 1.6), (-10.7, 1.3, .2)], 20), .13, 7), 'rust', 160)
    ax = V3(-.32, .94, .02); c = V3(-9.7, 2.0, -1.0); G.add(*lathe(rounded([(.30, -1.6), (.36, -.6), (.62, .2), (1.15, .9), (1.95, 1.45), (2.15, 1.62), (2.12, 1.74), (1.90, 1.60), (1.08, 1.02), (.52, .3), (.02, .1)], .08), c, ax, 34), 'brass', 900); G.add(*pipe(bez([c - ax * 1.5, c - ax * 2.2 + V3(.7, 0, .1), V3(-7.9, -1.0, -1.0)], 10), .26, 8), 'rust', 90)
    return G, dict(iron=looks.metal('se_iron', (.26, .21, .12), (.05, .042, .030), .6, worn=.45, rusty=.7), rust=looks.metal('se_rust', (.20, .13, .08), (.05, .03, .02), .65, worn=.3, rusty=1.), copper=looks.metal('se_copper', (.50, .20, .11), (.12, .04, .025), .42, worn=.6, rusty=.35), brass=looks.metal('se_brass', (.62, .50, .16), (.16, .12, .04), .42, worn=.7, rusty=.4))
from gear import rivet, rounded

class Dead(Sitter):
    def __init__(self, name, shape, *a, **k): super().__init__(name, shape, *a, **k); self.head = Ghoul(**self.head.d); self.head.brow_drop = 0.

person = Dead('set', dict(widths=(6.9, 6.8, 5.0, 3.1), wide=.93, crown=1.02, jaw_wide=.88, jaw_heavy=.92, chin_down=.95, chin_wide=.95, brow=1.45, brow_z=-.05, brow_in=.45, socket=1.85, eye_r=1.22, eye_y=6.7, young=0., nose_soft=0., slit_up=.42, slit_low=.36, lid_heavy=.3, bag=.2, under_eye=.1,
    shelf=.35, nose_long=.1, mouth_w=2.8, mouth_z=-7.4, smirk=.95, lip_up=.35, lip_low=.45, corners=-.15, cheekbone=1.8, cheek_full=-1.7, temple=-.6, neck=.86, cords=1.9, adam=1.4, ear=.80), folds,
    dict(pale=(.60, .43, .22), deep=(.36, .22, .10), red=(.36, .06, .03), warm=(.60, .42, .20), socket=(.018, .008, .006), shadow=2.6, crease=(.020, .009, .006), lip=(.17, .055, .04), blotch=2., rough=.55, shine=.2, marks=flesh), None,
    dict(hair=[((.10, .075, .05), .6), ((.24, .19, .13), .4)], brow=[((.05, .035, .025), 1.)], rough=.65), broad=0, stern=0, worn=0.4, iris=((.70, .015, .008), (.95, .06, .02)), white=(.62, .07, .04), extras=gear)
person.teeth_colour = ((.55, .47, .27), (.16, .10, .04)); person.crooked = 9; person.gone = ((8, 0), (1, 1))
person.hollow = (1,)
person.head.grim = 0.15
