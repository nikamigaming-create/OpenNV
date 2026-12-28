"""What belongs to the head's picture but is not flesh: hoods, caps, glasses. All in the head's own centimetres."""
from kit import *
from gear import Parts, pipe, lathe, block
import looks

def bent(P, a, rx=0): return (P - V3(*a)) @ turn(rx, 0, 0)

class Hood:
    """A cloth hood standing round the head. ``mouth`` is the line of its opening seen from the front, right half, top to bottom."""
    def __init__(self, mouth, size=(9.6, 11.3, 10.6), at=(0, -2.3, 2.9), lean=0., neck=(9.2, 10.4), thick=.42, band=1.5, roll=.30, folds=1., peak=0., low=-20.5, front=3.2, seed=3, hang=0.):
        self.mouth, self.size, self.at, self.lean, self.neck, self.thick, self.band, self.roll, self.folds, self.peak, self.low, self.front, self.seed, self.hang = mouth, size, at, lean, neck, thick, band, roll, folds, peak, low, front, seed, hang

    def body(self, P):
        a = self.at; d = ell(P, a, self.size, turn(self.lean, 0, 0)); d = su(d, cone(P, (0, -2.2, -5), (0, -.6, -19), *self.neck), 4.)
        d = su(d, ell(P, (0, 3.2, -3.5), (7.9, 6.6, 9.2)), 3.)                                              # drawn forward beside the cheeks
        if self.peak: d = su(d, cone(P, (0, -8, 8), (0, -13, 9.5), 4., 1.6), 3.)
        return d

    def edge(self, P):
        """How far outside the opening a place is, as seen from the front; negative within it."""
        x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]; m = np.array(self.mouth, F); line = bez([(a, 0, b) for a, b in m], 60)[:, [0, 2]]; best = np.full(len(P), 1e9, F); side = np.zeros(len(P), F); q = np.stack([x, z], 1)
        for a, b in zip(line, line[1:]):
            v = b - a; t = np.clip((q - a) @ v / max(v @ v, 1e-9), 0, 1); e = q - a - t[:, None] * v; d = np.sqrt((e * e).sum(1)); near = d < best; best[near] = d[near]; side[near] = (e[near, 0] * v[1] - e[near, 1] * v[0])
        return np.where(side < 0, best, -best)

    def solid(self, P):
        d = self.body(P); e = self.edge(P); f = P[:, 1] > self.front; roll = self.roll * np.exp(-((e - .35) / .5) ** 2) * f
        shell = np.maximum(d - roll, -(d + self.thick + roll)); hole = np.maximum(e, self.front - P[:, 1])
        return np.maximum(si(shell, -hole, .25), self.low - P[:, 2])

    def skin(self, step=.16):
        p, q = mesh_of(self.solid, (-13.5, -16.5, self.low - .5), (13.5, 13, 16.5), step); s = Skin(p, q); x, y, z = s.p.T; e = self.edge(s.p); f = smooth01(y, self.front - 1.5, self.front + 1.); band = smooth01(self.band - e, -.05, .05) * f * (e > -.6)
        a = np.arctan2(x, -y - 1); w = noise(s.p, 7, self.seed) * 1.6; hang = smooth01(ridged(np.stack([a * 6. + w, z * .16, np.zeros(len(z))], 1), 2.3, self.seed, 2), .45, 1.); low = smooth01(-z, -4, 9); D = hang * .75 * low * self.folds
        ring = smooth01(ridged(np.stack([x * .30, y * .22 + z * .15, z * .85 + w], 1), 3.4, self.seed + 4, 2), .5, 1.); D = D + ring * .42 * smooth01(z, -13, 6) * self.folds + fbm(s.p, 4., self.seed, 3) * .22; D *= 1 - .85 * band
        D += .10 * band * smooth01(self.band - e, 0, .25) - .13 * np.exp(-((e - self.band) / .10) ** 2) * f - .07 * np.exp(-((e - self.band * .80) / .05) ** 2) * f
        s.push(D * smooth01(np.einsum('ij,ij->i', s.n, s.p - V3(0, -1, 0)), -2, 2)); s.m['cup'] = s.cup(5); s.m['band'] = band; s.m['inside'] = smooth01(-np.einsum('ij,ij->i', s.n, s.p - V3(0, -1, 0)), -.5, 2.5); return s

def hood_cloth(name, base, dark, band, lining, weave=.11, knit=False):
    """Woven stuff with a band of another colour round the opening."""
    m = Mat(name); b = m.attr('band'); cup = m.attr('cup'); ins = m.attr('inside'); big = m.noise(6, 5, .62); mid = m.noise(1.2, 5, .66); w = 0.
    geo = m.new('NewGeometry'); way = m.new('SeparateXYZ'); m.lk(geo.outputs['Normal'], way.inputs[0])                    # threads run along the cloth: no rings where it faces an axis
    for ax in ('X', 'Y', 'Z'):
        t = m.new('TexWave', wave_type='BANDS', bands_direction=ax); m.lk(m.co, t.inputs['Vector']); t.inputs['Scale'].default_value = 100 / weave / 6.28 * 2; t.inputs['Distortion'].default_value = 1.1; t.inputs['Detail'].default_value = 1.; n_ = way.outputs[ax]; w = m.add(w, m.mul(t.outputs['Fac'], m.mul(m.math('SUBTRACT', 1, m.mul(n_, n_)), .5)))
    c = m.mix(m.ramp(m.add(m.mul(big, .55), m.mul(mid, .45)), .34, .66), dark, base); g = m.mix(m.ramp(mid, .3, .7), tuple(v * .55 for v in band), band); c = m.mix(m.mul(ins, m.math('SUBTRACT', 1, b)), c, lining); c = m.mix(b, c, g); c = m.mix(m.mul(m.math('SUBTRACT', 1, w), .55), c, tuple(v * .25 for v in dark)); c = m.mix(m.mul(m.ramp(cup, .05, .8), .7), c, tuple(v * .20 for v in dark)); c = m.mix(m.mul(m.ramp(cup, -.6, -.15, 1, 0), .20), c, tuple(min(1, v * 1.7) for v in base)); c = m.mix(m.mul(m.ramp(m.noise(3.5, 6, .7, warp=.8), .56, .72), .35), c, (.035, .026, .018))
    n = m.bump(w, .022); n = m.bump(m.noise(.4, 3), .018, n); m.done(c, .90, 0., n); return m.m

def glasses(h, rim, wire=.055, front=1.35, bar=.35, half=False, arms=True, low=0., wrap=.18, mat='wire'):
    """``rim``: the outline of one glass round its middle; ``low`` sets it down the nose."""
    G = Parts(); e = h.eye; c = V3(h.eye_x + .10, h.eye_y + front + .9, low); rim = np.array(rim, float)
    for k in (1, -1):
        r = np.vstack([rim, rim[:1]]) if not half else rim; l = bez([(a, -wrap * max(a, 0) ** 1.4 * .45, b) for a, b in r], 44); G.add(*pipe([(c + v) * V3(k, 1, 1) for v in l], wire, 8, caps=half), mat)
        if arms: x = rim[:, 0].max(); z = rim[np.argmax(rim[:, 0]), 1]; a = c + V3(x, -wrap * x ** 1.4 * .45, z); G.add(*pipe([v * V3(k, 1, 1) for v in bez([a, a + V3(.55, -.25, .05), V3(6.9 * h.wide, 3.2, a[2] * .6 + .35), V3(7.05 * h.wide, -.6, .95), V3(6.95 * h.wide, -2.6, .3), V3(6.75 * h.wide, -3.3, -1.0)], 30)], wire * 1.05, 8), mat)
        fan = bez([(a, -wrap * max(a, 0) ** 1.4 * .45, b) for a, b in np.vstack([rim, rim[:1]])], 36); mid = fan.mean(0) + V3(0, .10, 0); p = np.vstack([fan, mid[None]]); n = len(fan); q = np.array([(i, (i + 1) % n, n, n) for i in range(n - 1)]); q = q[:, ::-1] if k > 0 else q; q = np.c_[q[:, [0, 1, 2]], q[:, 2:3]] if False else q; G.add((c + p) * V3(k, 1, 1), np.array([(i, (i + 1) % n, n, n) if k < 0 else ((i + 1) % n, i, n, n) for i in range(n - 1)]), 'lens')
    x = rim[:, 0].min(); z = rim[np.argmin(rim[:, 0]), 1]; a = c + V3(x, 0, z); G.add(*pipe(bez([a, V3(a[0] * .5, a[1] + .15, a[2] + bar), V3(0, a[1] + .2, a[2] + bar * 1.2), V3(-a[0] * .5, a[1] + .15, a[2] + bar), a * V3(-1, 1, 1)], 16), wire, 8), mat); return G

class Coif(Hood):
    """A knitted cap drawn tight round a head, chin and neck."""
    def __init__(self, head, mouth, thick=.30, **own):
        super().__init__(mouth, thick=thick, **own); self.bare = type(head)(**{**head.d, 'with_ears': False, 'neck': head.neck * 1.0, 'cords': .4, 'adam': 0.})
    def body(self, P): return self.bare.solid(P) - .38
