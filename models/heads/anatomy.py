"""A human head as one soft solid, shaped by a description of the person. Centimetres: x to their right, y forward, z up,
the line of the eyes at z = 0, the middle of the skull at y = 0."""
from kit import *

DEFAULT = dict(
    # skull
    widths=None,                                    # half the width of the face at the temples, the cheekbones, the corners of the jaw and the chin
    wide=1., long=1., crown=1., forehead=0., forehead_slope=0., temple=0.,
    # eyes
    eye_x=3.2, eye_y=6.95, eye_r=1.25, slit_w=1.36, slit_up=.42, slit_low=.36, tilt=.06, socket=1., young=.45, lid_heavy=0., bag=0., bulge=.21,
    # brow
    brow=1., brow_z=0., brow_in=0., shelf=0., cock=0.,
    # nose
    nose_long=0., nose_out=0., bridge=1., hump=0., tip=1., tip_up=0., wing=1., nose_wide=1., nose_soft=.4, nostril=1., crooked=0.,
    # cheeks, jaw, chin
    cheekbone=1., cheek_full=0., under_eye=1., jaw_wide=1., jaw_heavy=1., chin_out=0., chin_wide=1., chin_down=0., cleft=0., jowl=0.,
    # mouth
    mouth_z=-6.75, mouth_w=2.55, lip_up=1., lip_low=1., corners=0., lips_out=0., smirk=0., pit=.6, parted=0.,
    # neck, ears
    neck=1., adam=1., cords=1., ear=1., ear_out=0., ear_z=0., with_ears=True,
)


class Head:
    """The solid, and the lines on it that everything else (folds, colour, hair, speech) is laid along."""

    def __init__(self, **own):
        self.d = dict(DEFAULT)
        unknown = set(own) - set(DEFAULT)
        if unknown:
            raise KeyError(unknown)
        self.d.update(own)
        for name, value in self.d.items():
            setattr(self, name, value)
        self.brow_drop = 0.
        self.eye = V3(self.eye_x, self.eye_y, 0.)
        self.tip_z = -3.3 - self.nose_long + self.tip_up
        self.base_z = -4.55 - self.nose_long
        self.chin_z = -10.1 - self.chin_down
        self.shift = None
        if self.widths: self.outline()

    # ---- lines
    def line(self, x):
        """The height at which the lips meet."""
        a = np.abs(x) / self.mouth_w
        return self.mouth_z + .10 * np.exp(-(a / .30) ** 2) * -1 + .05 * np.exp(-((a - .45) / .25) ** 2) + self.corners * a ** 2.2

    def lip_top(self, x):
        """The border of the red above: a bow with two peaks."""
        a = np.abs(x) / self.mouth_w
        bow = .80 * np.clip(1 - a ** 1.7, 0, 1) + .16 * np.exp(-((a - .22) / .13) ** 2) - .10 * np.exp(-(a / .10) ** 2)
        return self.line(x) + .92 * self.lip_up * bow

    def lip_bottom(self, x):
        a = np.abs(x) / self.mouth_w
        return self.line(x) - 1.02 * self.lip_low * np.clip(1 - a ** 2.2, 0, 1) ** .8

    def slit(self, x):
        """Upper and lower rim of the open lids, for a place measured from the middle of the eye outwards."""
        u = np.clip(x / self.slit_w, -1, 1)
        tilt = self.tilt * u
        upper = self.slit_up * np.clip(1 - np.abs(u) ** 2.3, 0, 1) * (1 - .16 * u) + tilt
        lower = -self.slit_low * np.clip(1 - np.abs(u) ** 2.6, 0, 1) * (1 + .18 * u) + tilt
        return upper, lower

    def brow_line(self, line, k=0):
        """Brow hairs are written for an even brow; they follow the bone where it was lowered."""
        return [(x, z + self.brow_drop * (1.25 if x < 1.5 else 1.) + self.cock * np.tanh(k * x / 1.2)) for x, z in line]

    # ---- the outline from the front
    def outline(self):
        """Compares how wide the soft forms came out with how wide this person is, for every height."""
        z = np.linspace(-14, 11, 76); x = np.arange(0, 10, .1); y = np.arange(-1, 9.5, .5); X, Y, Z = np.meshgrid(x, y, z, indexing='ij'); P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1).astype(F)
        d = self.lower_face(self.cheeks(self.skull(P, P), P, P), P, P).reshape(X.shape); came = np.where((d < 0).any(1), x[:, None], 0).max(0)
        a, b, c, e = self.widths; jaw = self.mouth_z - .5; want = np.interp(z, [self.chin_z + .3, jaw, -2., 3.5], [e, c, b, a]); g = came - want
        g *= smooth01(z, self.chin_z - 2.2, self.chin_z - .2) * (1 - smooth01(z, 4.5, 8.5)); k = np.exp(-(np.arange(-9, 10) / 3.6) ** 2); g = np.convolve(np.pad(g, 9, mode='edge'), k / k.sum(), 'valid')
        self.shift = (z, g, came - g)

    def widened(self, q):
        """Moves the sides of the face to where they belong; eyes, nose, mouth and ears keep their places."""
        if self.shift is None: return q
        zs, g, want = self.shift; x, y, z = q.T; ax = np.abs(x); g, w = np.interp(z, zs, g), np.interp(z, zs, want)
        still = np.interp(z, [self.chin_z, self.mouth_z, -3., 1., 4.], [.5, self.mouth_w * .85, 2.6, 3.4, 3.]); room = np.maximum(w - still, .8); g = np.maximum(g, -.55 * room)
        g = g * smooth01(ax, still, still + room) * smooth01(y + 3.2 * smooth01(-z, 4.6, 6.6), -1.4, 1.4)
        q[:, 0] = np.sign(x) * (ax + g); return q

    # ---- warping: what differs left and right
    def straight(self, P, sides=True):
        """Takes a place on the crooked face back to the even one."""
        x, y, z = P.T
        q = P.copy()
        front = smooth01(y, 5, 10)
        if self.crooked:
            q[:, 0] -= self.crooked * np.exp(-((z + 3.2) / 2.2) ** 2) * front * np.exp(-(x / 2.6) ** 2)
        if self.cock:                                                                                          # one brow up, the other down
            q[:, 2] -= self.cock * np.tanh(x / 1.2) * np.exp(-((z - 2.2 - self.brow_z) / 1.5) ** 2) * front
        if self.smirk:
            side = smooth01(x, .4, 2.6) * np.exp(-(np.maximum(np.abs(x) - 2.8, 0) / 1.4) ** 2)
            q[:, 2] -= self.smirk * side * np.exp(-((z - self.mouth_z) / 1.6) ** 2) * front
        return self.widened(q) if sides else q

    # ---- the solid
    def skull(self, P, q):
        w, l = self.wide, self.long
        d = ell(P, (0, -1.2 * l, 4.2), (7.3 * w, 9.3 * l, 7.15 * self.crown))
        rise = turn(self.forehead_slope, 0, 0)
        d = su(d, ell(P, (0, 1.9 + self.forehead, 4.1), (6.35 * w + self.temple, 6.75, 5.7 * self.crown), rise), 2.)
        narrow = P.copy(); narrow[:, 0] /= 1 - .42 * max(1 - self.jaw_wide, 0) * smooth01(-P[:, 2], 2.2, 8.)         # a slight jaw draws the lower skull in, below the cheekbones only
        d = su(d, ell(narrow, (0, 1.9, -2.8), (6.05 * w, 6.35, 6.6)), 2.)
        return d

    def lower_face(self, d, P, q):
        w = self.jaw_wide
        h = self.jaw_heavy
        z = self.chin_z
        tight = min(1., .72 + .28 * w)                                                                       # a slight jaw also swells less where its parts join
        angle = V3(4.95 * w, .1, -7.4 - .5 * self.chin_down)
        d = su(d, tube(q, [(5.7 * (.5 + .5 * w), -.5, -3.4), angle, (3.55 * w, 4.5 + .4 * self.chin_out, z + .75), (0 if not self.cleft else self.chin_wide, 6.85 + self.chin_out, z)], [1.1 * h, 1.25 * h, 1.35 * h, 1.35 * (.4 + .6 * h)], .9), 1.9 * tight)
        d = su(d, ell(q, (4.6 * (.4 + .6 * w), 1.9, -5.3), (1.55 * h, 3.0, 3.1), turn(0, 6, 0)), 1.8 * tight)                  # the chewing muscle
        d = su(d, ell(P, (0, 2.4, -7.6), (4.5 * w, 5.1, 3.1)), 2. * tight)
        d = su(d, ell(P, (0, 5.95, self.mouth_z + .15), (3.35 * tight, 3.45 + self.lips_out, 2.55)), 1.5 * tight)
        apart = .55 * self.chin_wide if self.cleft else 0.
        d = su(d, ell(q, (apart, 7.35 + self.chin_out, z + .1), (2.0 * self.chin_wide - apart, 1.65, 1.30)), 1.0)
        if self.cleft:
            d = ss(d, ell(P, (0, 9.45 + self.chin_out, z - .25), (.10, .30 + .35 * self.cleft, .8)), .5)
        if self.jowl:
            d = su(d, ell(q, (4.3 * w, 3.9, -8.6), (1.5, 2.2, 1.3 + .5 * self.jowl)), 1.2 * self.jowl + .2)
        return d

    def cheeks(self, d, P, q):
        k = self.cheekbone
        d = su(d, ell(q, (4.75 * self.wide, 4.75, -2.2), (1.9, 1.75 + .35 * (k - 1), 1.2), turn(0, 14, -25)), 1.5)
        d = su(d, cone(q, (5.3 * self.wide, 3.4, -2.0), (6.5 * self.wide, -.4, -1.2), .66 * k, .45 * k), 1.7)
        d = su(d, ell(q, (3.15, 6.35 + .25 * self.under_eye, -2.35), (2.1, 1.65, 1.15), turn(0, 0, -16)), 1.1)     # carries the lower lid into the cheek
        d = su(d, ell(q, (3.5, 5.75 + .3 * self.cheek_full, -4.3), (2.0 + .3 * self.cheek_full, 1.8 + .35 * self.cheek_full, 2.1)), 1.5)
        d = su(d, ell(q, (3.5 * (.25 + .75 * self.jaw_wide), 4.9, -7.0), (1.75 * (.3 + .7 * self.jaw_wide), 1.95 + .25 * self.cheek_full, 2.3)), 1.7)                        # beside the mouth
        return d

    def socket_and_brow(self, d, P, q):
        s = self.socket
        d = ss(d, ell(q, (self.eye_x - .15, 9.95 + .35 * (1 - s), .05), (2.0, 2.7, 1.2), turn(0, 0, 14)), 1.25)
        d = ss(d, ell(q, (1.55, 9.6, .35), (.75, 1.5, 1.0)), .8)                                        # the hollow beside the root of the nose
        b = self.brow
        z = self.brow_z
        o = self.shelf                                                                                         # bone that juts out over the eye like a roof
        d = su(d, tube(q, [(.5, 8.55 + o + .3 * (b - 1), 1.75 + z - self.brow_in), (2.7, 8.35 + o + .3 * (b - 1), 2.1 + z), (4.6, 7.0 + .8 * o, 2.0 + z), (5.6, 5.0 + .3 * o, 1.2 + z), (6.0, 3.2, .6 + z)], [.62 * b, .70 * b, .60 * b, .42, .15], .5), 1.35)
        if self.young:                                                                                          # full flesh above and below the eye instead of a hollow with a ball in it
            f = self.young; e = self.eye
            d = su(d, ell(q, e + V3(.25, .25, 1.62), (1.95, 1.12 * f + .1, .72)), .95)
            d = su(d, ell(q, e + V3(.05, .10, -1.62), (1.85, 1.18 * f + .1, .85)), .95)
        return su(d, ell(P, (0, 7.75 + .8 * o + .25 * b, 1.95 + z), (1.5, .95, 1.25)), .8)                            # between the brows

    def nose(self, d, P, q):
        n, w = self.nose_long, self.nose_wide
        tz, bz = self.tip_z, self.base_z
        o = self.nose_out
        soft = self.nose_soft; lean = 1 - .14 * soft
        mid = .5 * (1.1 + tz)
        d = su(d, ell(P, (0, 8.35 + .3 * o, -2.35 - .5 * n), (1.55 * w, 2.0 + .45 * o, 2.55 + .5 * n), turn(-14, 0, 0)), .95)
        bridge = bez([(0, 8.25, 1.5), (0, 8.95 + .35 * o + .5 * self.hump, .1), (0, 9.95 + .7 * o + self.hump, mid), (0, 10.85 + o, tz + .35)], 9)
        r = np.interp(np.linspace(0, 1, len(bridge)), [0, .35, .7, 1], [.55, .50, .56, .62])
        d = su(d, tube(P, bridge, r * self.bridge, .3), .75)
        d = su(d, ell(P, (0, 10.75 + o, tz), (.88 * self.tip * w * lean, .92 * self.tip * lean, .82 * self.tip * lean)), .5 + .45 * soft)
        wing = V3(1.24 * w, 9.30 + .5 * o, bz + .72)
        d = su(d, ell(q, wing, (.62 * self.wing * lean, 1.2, .74 * self.wing * lean), turn(-12, 0, 16)), .60 + .35 * soft)
        d = su(d, cone(P, (0, 9.5 + .3 * o, bz + .15), (0, 11.0 + o, tz - .42), .34, .40), .35)                # columella
        k = self.nostril
        d = ss(d, ell(q, (.68 * w, 9.95 + .6 * o, bz - .02), (.33 * k, .72 * k, .42), turn(12, 0, 14)), .14)
        d = ss(d, ell(q, (.70 * w, 9.7 + .5 * o, bz + .5), (.24 * k, .34 * k, .6)), .10)
        return d

    def lips(self, d, P, q):
        x, y, z = P.T
        w = self.mouth_w
        t = np.array([0., .22, .5, .78, 1.])
        front = np.array([9.62, 9.62, 9.22, 8.45, 7.55]) + self.lips_out
        up = [(a * w, f - .10, .42 * self.lip_top(a * w) + .58 * self.line(a * w)) for a, f in zip(t, front)]
        low = [(a * w, f - .22, .48 * self.lip_bottom(a * w) + .52 * self.line(a * w)) for a, f in zip(t, front)]
        u, l = self.lip_up, self.lip_low
        d = su(d, tube(q, bez(up, 12), np.interp(np.linspace(0, 1, len(bez(up, 12))), [0, .5, 1], [.37 * u ** .5, .35 * u ** .5, .16]), .08), .42)
        d = su(d, ell(P, (0, front[0] + .02, self.line(0) + .26 * u), (.42, .36, .30)), .25)                   # the bead in the middle
        d = su(d, tube(q, bez(low, 12), np.interp(np.linspace(0, 1, len(bez(low, 12))), [0, .5, 1], [.46 * l ** .5, .44 * l ** .5, .15]), .08), .42)
        if self.pit > .4: d = ss(d, ell(q, (w + .10, 8.0 + self.lips_out, self.line(w) - .05), (.42 * self.pit ** .5, .8 * self.pit, .30 * self.pit ** .5)), .5)              # the pit at the corner
        gap = .085 * np.clip(1 - (np.abs(x) / (w * .98)) ** 6, -1, 1)
        cut = np.maximum(np.maximum(np.abs(z - self.line(x)) - gap, np.abs(x) - w * .985), 3. - y)
        d = ss(d, cut, .10)
        return ss(d, ell(P, (0, 5.0, self.mouth_z - .15), (2.7, 3.55, 1.6)), .15)                       # room for tongue and teeth

    def lids(self, d, q):
        """A ball's worth of skin over the eye, a slit in it, and the fold above."""
        e, r = self.eye, self.eye_r
        p = q - e
        x, y, z = p.T
        b = nrm(p)
        d = su(d, np.maximum(b - (r + self.bulge), -y - .2), .75)
        d = su(d, ell(q, e + V3(1.75, -.85, -.30), (.70, .80, .85)), .9)                                       # no gap behind the outer corner
        h = self.lid_heavy
        up, _ = self.slit(np.linspace(-1, 1, 5) * self.slit_w)
        f = .62 - .30 * h if h >= 0 else .62 + .12 * h                                                         # a smooth lid shows one line close above the lashes
        y_ = -.22 * max(-h, 0)
        fold = [e + V3(-1.35, .95 + y_, .45 + .2 * f), e + V3(-.6, 1.30 + .1 * h + y_, up[1] + f), e + V3(.35, 1.28 + .12 * h + y_, up[2] + f), e + V3(1.25, .75 + .15 * h + y_, up[3] + f * .8 - .06), e + V3(1.95, -.35, .05 - .1 * h)]
        line = bez(fold, 14)
        d = su(d, tube(q, line, (.30 + (.10 if h > 0 else -.12) * h) * np.interp(np.linspace(0, 1, len(line)), [0, .3, .7, 1], [.45, 1, 1, .3]), .1), .34 + .35 * max(-h, 0))
        if self.bag:
            g = self.bag
            bag = [e + V3(-1.2, .95, -.75), e + V3(-.4, 1.20, -1.10 - .1 * g), e + V3(.6, 1.0, -1.12 - .1 * g), e + V3(1.55, .0, -.72)]
            line = bez(bag, 12)
            d = su(d, tube(q, line, (.28 + .16 * g) * np.interp(np.linspace(0, 1, len(line)), [0, .35, .7, 1], [.5, 1, .95, .3]), .1), .42)
        u, l = self.slit(x)
        inside = np.sqrt(np.maximum(r * r - np.minimum(x * x, 1.1 ** 2) - np.minimum(z * z, .3), .05)) - 2.2 * np.maximum(np.abs(x) - 1.1, 0) - .03
        s = np.maximum(np.maximum(z - u, l - z) * .85, np.maximum(np.abs(x) - self.slit_w, inside - y))
        d = ss(d, s, .07)
        return ss(d, np.maximum(b - (r + .035), -y - .5), .03)

    def ears(self, d, q):
        k = self.ear * .93
        at = V3(6.85 * self.wide + .1 + .3 * self.ear_out, -1.35, -1.25 + self.ear_z)
        d = su(d, ear_shape(q, at, k, self.ear_out), .32)
        return su(d, ell(q, at + V3(-.55, .5, -.2), (.6, 1.1, 1.9)), .7)

    def throat(self, d, P, q):
        n = self.neck
        d = su(d, cone(P, (0, -2.0, -8), (0, -2.9, -19), 5.15 * n, 5.35 * n), 1.7)
        d = su(d, ell(P, (0, -4.9, -6.2), (5.3 * n, 3.9, 5.5)), 2.6)                                              # the nape
        d = su(d, tube(q, [(5.0 * n, -2.9, -7.5), (4.1 * n, .2, -13.), (1.6, 2.2 * n, -19.5)], [.6 * self.cords, .8 * self.cords, .7 * self.cords], .4), 1.3)
        d = su(d, ell(P, (0, 2.1 * n + .30 * self.adam, -14.2), (.9, 1.0 + .15 * self.adam, 1.7)), 1.4)
        d = su(d, ell(q, (6.2, -4.6, -21.5), (7.5, 3.2, 3.2), turn(0, 24, 0)), 2.6)                               # where the neck runs out into the shoulders
        d = su(d, ell(P, (0, -.6, -23.), (8.5, 4.6, 3.2)), 2.4)
        return d

    def solid(self, P):
        N = self.straight(P, sides=False); n = N * V3(1, 1, 1); n[:, 0] = np.abs(n[:, 0])                          # the neck is no part of the outline of the face
        P = self.widened(N.copy())
        q = P.copy()
        q[:, 0] = np.abs(q[:, 0])
        d = self.skull(P, q)
        d = self.cheeks(d, P, q)
        d = self.lower_face(d, P, q)
        d = self.throat(d, N, n)
        d = self.socket_and_brow(d, P, q)
        d = self.nose(d, P, q)
        d = self.lids(d, q)
        d = self.lips(d, P, q)
        if self.with_ears: d = self.ears(d, q)
        return np.maximum(d, -(P[:, 2] + 23.))


def ear_shape(P, at, size=1., out=0.):
    """A right ear: rim, inner fold, bowl, little flap in front, lobe."""
    T = turn(0, 0, -13 - 18 * out) @ turn(10, 0, 0)
    q = (P - at) @ T / size
    d = ell(q, (.15, -.35, .15), (.42, 1.45, 2.75), turn(-6, 0, 0))
    rim = bez([(.15, 1.05, .1), (.35, .95, 1.5), (.62, .25, 2.75), (.85, -1.1, 2.85), (1.0, -2.0, 1.7), (.95, -2.05, .2), (.7, -1.45, -1.3), (.45, -.6, -2.3)], 26)
    d = su(d, tube(q, rim * V3(1, .93, .95) - V3(.36, 0, 0), .34, .12), .22)                                       # the rim stands on the plate: no way through behind it
    d = su(d, tube(q, rim, np.interp(np.linspace(0, 1, len(rim)), [0, .3, .7, 1], [.20, .30, .30, .24]), .12), .20)
    d = su(d, ell(q, (.42, -.15, -2.45), (.36, .72, .85)), .35)
    d = ss(d, ell(q, (.95, -1.25, 1.2), (.42, .62, 1.35), turn(-8, 0, 0)), .16)                                   # groove behind the rim
    d = su(d, tube(q, [(.55, -.05, 2.0), (.72, -.85, 1.1), (.80, -1.05, -.2), (.62, -.6, -1.35)], [.20, .26, .26, .24], .12), .2)
    d = ss(d, ell(q, (.95, -.15, -.35), (.80, .72, 1.05)), .2)                                                   # the bowl
    d = su(d, ell(q, (.42, .72, -.45), (.26, .34, .50)), .2)
    return d * size


def lobe(h, k=1):
    """The lowest point of an ear: where a ring hangs."""
    size = h.ear * .93; T = turn(0, 0, -13 - 18 * h.ear_out) @ turn(10, 0, 0)
    return (V3(6.85 * h.wide + .1 + .3 * h.ear_out, -1.35, -1.25 + h.ear_z) + (V3(.42, -.15, -2.95) * size) @ T.T) * V3(k, 1, 1)
