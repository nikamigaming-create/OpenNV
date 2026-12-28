"""How these heads speak and blink: the mouth moves as Gizmo's does, the lids slide over the eye to where they meet."""
from kit import *
import talk

class Speech:
    def __init__(self, h):
        self.h = h; f = talk.Face(h.line, h.mouth_w, 9.5 + h.lips_out, (-.6, -1.9), 13., .05, (), 3.4, .95, .78); f.under = -(h.chin_z - h.mouth_z) + 1.6; self.face = f

    def shut(self, P):
        """The lips are sculpted a hair apart so that they stay two lips; at rest they touch."""
        P = self.h.straight(P); x, y, z = P.T; h = self.h; d = z - h.line(x); near = np.exp(-(np.maximum(np.abs(d) - .12, 0) / .35) ** 2) * smooth01(h.mouth_w * 1.05 - np.abs(x), 0, .5) * smooth01(y, 5.5, 7.5); q = np.zeros_like(P); q[:, 2] = -np.sign(d) * near * .072 * (1 - h.parted); return q

    def blink(self, P, side):
        h = self.h; e = (P * V3(side, 1, 1)) - h.eye; x, y, z = e.T; u, l = h.slit(x); r = h.eye_r + h.bulge * .6; yy = np.sqrt(np.maximum(r * r - np.minimum(x * x, 1.05 ** 2), .2)); up, low = np.degrees(np.arctan2(u, yy)), np.degrees(np.arctan2(l, yy)); meet = low + .20 * (up - low)
        el = np.degrees(np.arctan2(z, np.maximum(y, .02))); on = smooth01(h.slit_w + .55 - np.abs(x), 0, .55) * (y > .05) * smooth01(h.eye_r + 1.35 - nrm(e), 0, .7) * (nrm(e) > h.eye_r * .9)
        half = .5 * (up + low); a = np.where(el > half, -(up + 1.5 - meet) * (1 - smooth01(el, up + 8, up + 48)), (meet - low) * (1 - smooth01(-el, -low + 5, -low + 30))) * on; t = np.radians(a); q = P.copy(); q[:, 1] += y * np.cos(t) - z * np.sin(t) - y; q[:, 2] += y * np.sin(t) + z * np.cos(t) - z
        # a closed lid stands clear of the eye it slides over
        n = q * V3(side, 1, 1) - h.eye; d = nrm(n); want = h.eye_r + .12; low_ = (d < want) & (d > h.eye_r * .9) & (on > .2) & (np.abs(a) > 1); n[low_] *= (want / d[low_])[:, None]; return np.where(low_[:, None], (n + h.eye) * V3(side, 1, 1), q)

    def brow(self, P, dz, dx, raise_out=.5):
        x, y, z = P.T; h = self.h; k = np.exp(-((np.abs(x) - h.eye_x * .8) / 2.1) ** 2 - ((z - 2.1 - h.brow_z) / 1.35) ** 2) * (y > h.eye_y - 3); q = np.zeros_like(P); q[:, 2] = dz * k * np.where(np.abs(x) < h.eye_x, 1.2, raise_out); q[:, 0] = -np.sign(x) * dx * k; return q

    def moves(self, P, fixed=None):
        """Every shape as a movement away from the sculpted place."""
        if fixed is None: P = self.h.straight(P)                                                               # a crooked mouth still opens along its own line
        S = {k: v - P for k, v in self.face.shapes(P, fixed).items() if not k.startswith('Blink')}
        if fixed is None:
            for name, side in (('BlinkLeft', -1), ('BlinkRight', 1)): S[name] = self.blink(P, side) - P
            up = self.face.lips(P)[0][:, None] * V3(0, 0, 1); S['Aah'] = S['Aah'] + .14 * up; S['Th'] = S['Th'] + .10 * up; S['Ee'] = S['Ee'] + .12 * up
            S['Anger'] = S['Anger'] + self.brow(P, -.38, .22) + .22 * (S['BlinkLeft'] + S['BlinkRight']); S['Happy'] = S['Happy'] + self.brow(P, .16, 0) + .15 * (S['BlinkLeft'] + S['BlinkRight'])
            if self.h.parted: x, y, z = P.T; d = z - self.h.line(x); near = np.exp(-(np.maximum(np.abs(d) - .12, 0) / .35) ** 2) * smooth01(self.h.mouth_w * 1.05 - np.abs(x), 0, .5) * smooth01(y, 5.5, 7.5); S['BMP'] = S['BMP'] + (-np.sign(d) * near * .072 * self.h.parted)[:, None] * V3(0, 0, 1)     # b, m and p still close it
            x, y, z = P.T; h = self.h; corner = np.exp(-((np.abs(x) - h.mouth_w) / .85) ** 2 - ((z - h.line(h.mouth_w)) / 1.) ** 2) * smooth01(y, 3.5, 6)             # whoever frowns keeps the corners of the mouth down while speaking
            for name, much in (('Aah', 1.), ('DST', .8), ('Ee', .9), ('FV', .8), ('Th', .9), ('BMP', .5), ('Oh', .9), ('OohQ', .6), ('Anger', 1.)): S[name] = S[name] - (much * getattr(h, 'grim', .10) * corner)[:, None] * V3(0, 0, 1)
        else:
            for name in ('BlinkLeft', 'BlinkRight'): S[name] = np.zeros_like(P)
        return S

ORDER = ('Aah', 'DST', 'Ee', 'FV', 'Th', 'BMP', 'Oh', 'OohQ', 'BlinkLeft', 'BlinkRight', 'Anger', 'Happy')
