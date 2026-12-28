"""The little world on the map, built like a model railway: towns with lit windows, street lamps, a railway with bridges and tunnels.

Everything is in game units (70 to a metre), at the scale of the trucks: one unit is about two and a half metres.
"""
import math
import numpy as np
from land import lay

M, KT, MID = 70., .5, (-.10, -.05)
EYE = np.array((0., -422., 140.))                     # where somebody on the stand looks from
WARM, COOL, PINK, TEAL, RED, GREEN = (1., .74, .36), (.70, .86, 1.), (1., .30, .42), (.25, .95, .85), (1., .16, .08), (.35, 1., .40)
BRICK, STONE, SAND, PLASTER, RUST, WOOD, IRON, ROOF, GLASS, GREY = (.40, .19, .13), (.42, .40, .36), (.56, .45, .31), (.58, .55, .47), (.36, .17, .08), (.30, .20, .12), (.20, .20, .20), (.17, .13, .11), (.055, .065, .075), (.30, .30, .29)


def on_map(lon, lat):
    x, y = lay(lon, lat); return (float(x) * KT + MID[0]) * M, (float(y) * KT + MID[1]) * M


class Ground:
    """How high the land stands, from the finished land itself."""
    def __init__(self, v, t):
        self.low = v[:, :2].min(0) - 2; size = np.ceil((np.ptp(v[:, :2], axis=0) + 4) / .5).astype(int); self.h = np.full(size, -1.)
        a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
        for i in range(9):
            for j in range(9 - i):
                p = a + (b - a) * i / 8 + (c - a) * j / 8; k = ((p[:, :2] - self.low) / .5).astype(int); np.maximum.at(self.h, (k[:, 0], k[:, 1]), p[:, 2])
        for _ in range(3):
            near = np.max([np.roll(self.h, s, (0, 1)) for s in ((1, 0), (-1, 0), (0, 1), (0, -1))], axis=0); self.h = np.where(self.h < 0, near, self.h)

    def at(self, x, y):
        k = ((np.stack([np.asarray(x, float), np.asarray(y, float)], -1) - self.low) / .5).astype(int); k = np.clip(k, 0, np.array(self.h.shape) - 1); return self.h[k[..., 0], k[..., 1]]


class Kit:
    """Flat-sided pieces in two heaps: painted ones, and ones that shine."""
    def __init__(self): self.painted, self.shining, self.m = [], [], np.eye(4)

    def stand(self, x, y, z, turn=0., size=1.):
        c, s = math.cos(turn) * size, math.sin(turn) * size; self.m = np.array([[c, -s, 0, x], [s, c, 0, y], [0, 0, size, z], [0, 0, 0, 1.]])

    def faces(self, polygons, colour, light=False, tell=None):
        heap = self.shining if light else self.painted
        for p in polygons:
            p = np.asarray(p, float); q = p @ self.m[:3, :3].T + self.m[:3, 3]; n = np.cross(q[1] - q[0], q[2] - q[0]); L = np.linalg.norm(n)
            if L < 1e-9: continue
            n /= L; a = q[1] - q[0]; a /= max(np.linalg.norm(a), 1e-9); b = np.cross(n, a); uv = np.c_[q @ a, q @ b] / 9.; shade = 1. if light else .80 + .20 * n[2] + .07 * n[1]
            heap.append((q, n, uv, np.asarray(colour if tell is None else tell(p), float) * shade))

    def box(self, lo, hi, colour, light=False, top=None):
        (x0, y0, z0), (x1, y1, z1) = lo, hi; a, b, c, d = (x0, y0), (x1, y0), (x1, y1), (x0, y1)
        self.faces([[(*p, z0), (*q, z0), (*q, z1), (*p, z1)] for p, q in ((a, b), (b, c), (c, d), (d, a))], colour, light); self.faces([[(*p, z1) for p in (a, b, c, d)]], top or colour, light)

    def round(self, rows, colour, n=10, x=0., y=0., light=False):
        """Something turned: rows of (radius, height) from below."""
        a = np.arange(n) * 2 * math.pi / n; ring = [[(x + r * math.cos(k), y + r * math.sin(k), z) for k in a] for r, z in rows]
        for low, high in zip(ring[:-1], ring[1:]):
            for i in range(n):
                j = (i + 1) % n; self.faces([[p for k, p in enumerate((low[i], low[j], high[j], high[i])) if k == 0 or np.linalg.norm(np.subtract(p, (low[i], low[j], high[j], high[i])[k - 1])) > 1e-6]] , colour, light)
        if rows[-1][0] > 1e-6: self.faces([ring[-1]], colour, light)

    def rod(self, a, b, r, colour, light=False):
        a, b = np.asarray(a, float), np.asarray(b, float); d = (b - a) / max(np.linalg.norm(b - a), 1e-9); s = np.cross(d, (0, 0, 1.) if abs(d[2]) < .9 else (1., 0, 0)); s /= np.linalg.norm(s); u = np.cross(d, s); c = [s * r, u * r, -s * r, -u * r]
        self.faces([[a + c[(i + 1) % 4], a + c[i], b + c[i], b + c[(i + 1) % 4]] for i in range(4)] + [[b + q for q in c[::-1]]], colour, light)

    def out(self, light=False):
        v, n, u, c, t, at = [], [], [], [], [], 0
        for q, m, uv, colour in (self.shining if light else self.painted):
            k = len(q); v.append(q); n.append(np.tile(m, (k, 1))); u.append(uv); c.append(np.tile(colour, (k, 1))); t += [(at, at + i, at + i + 1) for i in range(1, k - 1)]; at += k
        return np.vstack(v), np.vstack(n), np.vstack(u), np.clip(np.vstack(c), 0, 1), np.array(t)


# ---------------------------------------------------------------- what stands in the towns; each stands on z = 0 and has a plinth below

def windows(k, g, w, d, low, high, lit=.35, light=WARM, step=1.25, wide=.55, tall=.62):
    """Rows of windows on all four walls: some with somebody home, most of them dark."""
    for wall in range(4):
        long, off = (w, d / 2) if wall % 2 == 0 else (d, w / 2); c, s = ((1, 0), (0, 1), (-1, 0), (0, -1))[wall]; n = max(1, int((long - .5) / 1.05)); at = (np.arange(n) - (n - 1) / 2) * (long - .3) / n
        for z in np.arange(low + .42, high - tall, step):
            for x in at:
                on = g.random() < lit; o = off + .035; p = [(x - wide / 2, z), (x + wide / 2, z), (x + wide / 2, z + tall), (x - wide / 2, z + tall)]
                k.faces([[(c * a + s * o, s * a - c * o, b) for a, b in p]], np.array(light) * g.uniform(.62, 1.) if on else GLASS, light=on)
                if not on and g.random() < .5: a, b, o = x, z - .06, off + .09; k.faces([[(c * (a - wide * .6) + s * o, s * (a - wide * .6) - c * o, b), (c * (a + wide * .6) + s * o, s * (a + wide * .6) - c * o, b), (c * (a + wide * .6) + s * off, s * (a + wide * .6) - c * off, b + .10), (c * (a - wide * .6) + s * off, s * (a - wide * .6) - c * off, b + .10)]], PLASTER)


def house(k, g, light=WARM):
    w, d, h = g.uniform(2.6, 3.4), g.uniform(2.1, 2.6), g.uniform(1.4, 2.3); wall = [PLASTER, WOOD, SAND, (.34, .40, .38), (.46, .30, .22)][g.integers(5)]; r = g.uniform(.9, 1.3); e = .28; roof = [ROOF, RUST, (.20, .22, .21)][g.integers(3)]
    k.box((-w / 2 - .15, -d / 2 - .15, -2), (w / 2 + .15, d / 2 + .15, .12), GREY); k.box((-w / 2, -d / 2, 0), (w / 2, d / 2, h), wall); windows(k, g, w, d, .1, h + .1, .55, light)
    k.faces([[(s * w / 2, -s * d / 2, h), (s * w / 2, s * d / 2, h), (s * w / 2, 0, h + r)] for s in (1, -1)], wall)
    for s in (1, -1):
        low, slope = h - e * r / (d / 2), [(-s * (w / 2 + e), -s * (d / 2 + e)), (s * (w / 2 + e), -s * (d / 2 + e))]; k.faces([[(*slope[0], low), (*slope[1], low), (s * (w / 2 + e), 0, h + r), (-s * (w / 2 + e), 0, h + r)]], roof); k.faces([[(*slope[1], low - .1), (*slope[0], low - .1), (-s * (w / 2 + e), 0, h + r - .1), (s * (w / 2 + e), 0, h + r - .1)]], WOOD)
    k.box((w * .2, .2, h), (w * .2 + .45, .65, h + r + .5), BRICK); k.box((-.3, -d / 2 - .06, .1), (.3, -d / 2, 1.05), RUST)


def block(k, g, floors, light=WARM, lit=.30, wall=None, whole=None):
    """A town building; the taller ones have lost corners, with their iron showing."""
    w, d, h = g.uniform(3., 4.6), g.uniform(2.8, 4.), floors * 1.25; wall = wall or [BRICK, STONE, SAND, PLASTER, GREY][g.integers(5)]; dim = tuple(.72 * c for c in wall); whole = g.random() < .45 if whole is None else whole
    k.box((-w / 2 - .25, -d / 2 - .25, -2.5), (w / 2 + .25, d / 2 + .25, .15), GREY)
    if whole or floors < 4:
        k.box((-w / 2, -d / 2, 0), (w / 2, d / 2, h), wall, top=ROOF); windows(k, g, w, d, .1, h, lit, light); k.box((-w / 2 - .14, -d / 2 - .14, h - .1), (w / 2 + .14, d / 2 + .14, h + .16), dim, top=dim); k.box((-w / 2 + .15, -d / 2 + .15, h + .1), (w / 2 - .15, d / 2 - .15, h + .17), ROOF)
        if floors > 3: k.box((-w / 2 - .08, -d / 2 - .08, 1.3), (w / 2 + .08, d / 2 + .08, 1.45), dim)
        if g.random() < .5: tank(k, .55, 1.0, w * .2, d * .1, h + .1)
        else: k.box((-w * .3, -d * .2, h), (0, d * .2, h + .75), GREY); k.rod((w * .3, 0, h), (w * .3, 0, h + 1.9), .05, IRON)
        return h
    sx, sy, low = g.choice((-1, 1)), g.choice((-1, 1)), h * g.uniform(.45, .7); cut = g.uniform(.0, .15)
    for i, (x0, x1, y0, y1) in enumerate(((-w / 2, w * cut, -d / 2, d / 2), (w * cut, w / 2, -d / 2, d * cut), (w * cut, w / 2, d * cut, d / 2))):      # three parts of a tower, each broken off elsewhere
        top = (h, low + (h - low) * .5, low)[i]; at = np.array(((x0 + x1) / 2 * sx, (y0 + y1) / 2 * sy, 0)); old = k.m; k.m = old @ np.block([[np.eye(3), at[:, None]], [np.zeros((1, 3)), 1.]]); a, b = x1 - x0, y1 - y0
        k.box((-a / 2, -b / 2, 0), (a / 2, b / 2, top), wall, top=(.10, .09, .08)); windows(k, g, a, b, .1, top - .2, lit * (1 if i == 0 else .4), light)
        for _ in range(7): x, y, z = g.uniform(-a / 2, a / 2 - .5), g.uniform(-b / 2, b / 2 - .4), g.uniform(.15, .8); k.box((x, y, top - .1), (x + g.uniform(.25, .6), y + g.uniform(.2, .5), top + z), dim)
        for _ in range(4): x, y = g.uniform(-a / 2, a / 2) * .9, g.uniform(-b / 2, b / 2) * .9; k.rod((x, y, top), (x + g.normal(0, .25), y + g.normal(0, .25), top + g.uniform(.6, 1.5)), .035, RUST)
        k.m = old
    for _ in range(9): x, y, r = g.uniform(-w, w) * .75, g.uniform(-d, d) * .75, g.uniform(.15, .45); k.box((x, y, -.8), (x + r, y + r, r * .8), dim)
    return h


def tank(k, r, h, x=0., y=0., z=0.):
    for a in range(4): c, s = math.cos(a * math.pi / 2 + .78) * r * .8, math.sin(a * math.pi / 2 + .78) * r * .8; k.rod((x + c, y + s, z), (x + c, y + s, z + .5), .05, WOOD)
    k.round([(r, z + .5), (r, z + .5 + h), (0, z + 1.0 + h)], WOOD, 8, x, y)


def water_tower(k, g):
    for a in range(4): c, s = math.cos(a * math.pi / 2 + .78), math.sin(a * math.pi / 2 + .78); k.rod((c * 1.5, s * 1.5, -1.5), (c * .95, s * .95, 5.), .10, IRON); c2, s2 = math.cos(a * math.pi / 2 + 2.35), math.sin(a * math.pi / 2 + 2.35); k.rod((c * 1.3, s * 1.3, 1.2), (c2 * 1.1, s2 * 1.1, 3.4), .05, IRON)
    k.round([(.3, 4.4), (1.5, 5.2), (1.6, 5.4), (1.6, 7.2), (1.75, 7.25), (0, 8.4)], RUST, 12); k.rod((0, 0, -1), (0, 0, 4.6), .16, IRON); k.box((-.12, -.12, 8.3), (.12, .12, 8.6), RED, light=True)


def fuel_stop(k, g, light=RED):
    k.box((-4.2, -3.2, -2), (4.2, 3., .1), (.24, .235, .225)); k.box((-3.4, 1., .1), (1.6, 2.7, 1.9), PLASTER, top=ROOF); k.box((-3.55, .85, 1.75), (1.75, 2.85, 2.05), RUST, top=ROOF); k.box((-3.1, .94, .5), (.3, 1.02, 1.4), WARM, light=True); k.box((.6, .94, .1), (1.2, 1.02, 1.4), GLASS)
    for x in (-2.4, 1.4):
        k.rod((x, -1.5, .1), (x, -1.5, 2.5), .11, GREY); k.box((x - .3, -1.8, .1), (x + .3, -1.2, .95), RUST); k.box((x - .2, -1.83, .6), (x + .2, -1.79, .85), WARM, light=True)
    k.box((-3.4, -2.8, 2.45), (2.4, -.2, 2.75), PLASTER, top=ROOF); k.box((-3.45, -2.86, 2.52), (2.45, -2.80, 2.66), light, light=True); k.box((-3.2, -2.6, 2.41), (2.2, -.4, 2.45), WARM, light=True)
    k.rod((3.4, -2.4, .1), (3.4, -2.4, 4.8), .10, IRON); k.box((2.6, -2.5, 3.6), (4.2, -2.3, 5.0), IRON); k.box((2.7, -2.56, 3.75), (4.1, -2.5, 4.85), light, light=True)


def farm(k, g):
    k.box((-2., -1.4, -2), (2., 1.4, 2.), (.36, .10, .07)); k.box((-.6, -1.46, 0), (.6, -1.4, 1.5), WOOD)
    k.faces([[(s * 2., -s * 1.4, 2.), (s * 2., s * 1.4, 2.), (s * 2., s * .8, 3.), (s * 2., 0, 3.4), (s * 2., -s * .8, 3.)] for s in (1, -1)], (.36, .10, .07))
    for s in (1, -1): k.faces([[(-s * 2.2, -s * 1.5, 1.9), (s * 2.2, -s * 1.5, 1.9), (s * 2.2, -s * .85, 3.05), (-s * 2.2, -s * .85, 3.05)], [(-s * 2.2, -s * .85, 3.05), (s * 2.2, -s * .85, 3.05), (s * 2.2, 0, 3.5), (-s * 2.2, 0, 3.5)]], ROOF)
    k.round([(.8, -2), (.8, 3.4), (.55, 4.), (0, 4.2)], GREY, 10, 3.1, .3); k.rod((-3.4, 0, -1), (-3.4, 0, 4.2), .08, IRON); k.box((-.25, -1.5, 1.65), (.25, -1.44, 1.95), WARM, light=True)
    for a in range(8): c, s = math.cos(a * math.pi / 4), math.sin(a * math.pi / 4); k.faces([[(-3.4, -.12, 4.2), (-3.4 + c * 1.1 - s * .16, -.12, 4.2 + s * 1.1 + c * .16), (-3.4 + c * 1.1 + s * .16, -.12, 4.2 + s * 1.1 - c * .16)], [(-3.4, -.11, 4.2), (-3.4 + c * 1.1 + s * .16, -.11, 4.2 + s * 1.1 - c * .16), (-3.4 + c * 1.1 - s * .16, -.11, 4.2 + s * 1.1 + c * .16)]], PLASTER)


def oil(k, g):
    k.box((-1.6, -.5, -1.5), (1.4, .5, .12), GREY); k.rod((0, .3, 0), (0, 0, 1.7), .09, IRON); k.rod((0, -.3, 0), (0, 0, 1.7), .09, IRON); lean = g.uniform(-.35, .35); c, s = math.cos(lean), math.sin(lean)
    k.rod((-1.5 * c, 0, 1.7 - 1.5 * s), (1.5 * c, 0, 1.7 + 1.5 * s), .11, RUST); k.box((1.5 * c - .15, -.14, 1.2 + 1.5 * s), (1.5 * c + .15, .14, 2.05 + 1.5 * s), RUST); k.rod((1.5 * c, 0, 0), (1.5 * c, 0, 1.3 + 1.5 * s), .03, IRON); k.round([(.45, .5), (.45, .75)], IRON, 8, -1.4 * c)


def palm(k, g):
    h, bend = g.uniform(2.2, 3.6), g.uniform(-.7, .7); p = [(bend * (i / 3) ** 2, 0, h * i / 3 - (.6 if i == 0 else 0)) for i in range(4)]; turn = g.uniform(0, 6)
    for a, b in zip(p[:-1], p[1:]): k.rod(a, b, .10, WOOD)
    x, _, z = p[-1]
    for i in range(7):
        a = turn + i * .9; c, s = math.cos(a), math.sin(a); L = 1.25; q = [(x, 0, z), (x + c * L * .5 - s * .26, s * L * .5 + c * .26, z + .30), (x + c * L, s * L, z - .28), (x + c * L * .5 + s * .26, s * L * .5 - c * .26, z + .30)]
        k.faces([q, q[::-1]], (.17, .27, .10))


def lamp(k, light=WARM):
    k.rod((0, 0, -.8), (0, 0, 2.3), .05, IRON); k.rod((0, 0, 2.3), (.62, 0, 2.42), .04, IRON); k.box((.42, -.12, 2.28), (.82, .12, 2.38), light, light=True); k.box((.40, -.14, 2.38), (.84, .14, 2.46), IRON)


def shack(k, g):
    w = g.uniform(1.8, 2.6); z = 1.0
    for x in (-1, 1):
        for y in (-1, 1): k.rod((x * w * .42, y * .8, -2.5), (x * w * .42, y * .8, z), .08, WOOD)
    k.box((-w / 2 - .5, -1.3, z), (w / 2 + .2, 1.1, z + .12), WOOD); k.box((-w / 2, -.8, z + .1), (w / 2, .9, z + 1.4), [RUST, WOOD, (.25, .32, .30)][g.integers(3)]); k.faces([[(-w / 2 - .25, -1.1, z + 1.35), (w / 2 + .25, -1.1, z + 1.35), (w / 2 + .25, 1.1, z + 1.85), (-w / 2 - .25, 1.1, z + 1.85)]], RUST); k.box((-.6, -.86, z + .5), (0, -.8, z + 1.05), WARM, light=True); k.box((-w / 2 - .45, -1.25, z + 1.), (-w / 2 - .25, -1.05, z + 1.25), WARM, light=True); k.rod((-w / 2 - .35, -1.15, z), (-w / 2 - .35, -1.15, z + 1.), .03, WOOD)


def tent(k, g):
    r, h = g.uniform(1., 1.35), g.uniform(2.2, 2.8); k.round([(r * 1.05, -1), (r, 0), (.16, h)], (.52, .38, .23), 8); k.round([(r * .86, h * .15), (r * .74, h * .27)], RUST, 8)
    for a in range(5): c, s = math.cos(a * 1.257), math.sin(a * 1.257); k.rod((c * .05, s * .05, h - .3), (-c * .35, -s * .35, h + .7), .035, WOOD)
    k.box((-.2, -r - .02, .05), (.2, -r * .75, .8), WARM, light=True)


# ---------------------------------------------------------------- the landmarks, one of each

def station(k, g):
    """A small railway station: the two lands are joined by train."""
    k.box((-3.6, -1.9, -2), (3.6, 1.3, .3), GREY); k.box((-2.2, -.3, .3), (2.2, 1.2, 1.9), BRICK); k.box((-.7, -.45, .3), (.7, 1.25, 2.9), BRICK, top=ROOF); k.box((-3.3, -1.7, 1.95), (3.3, 1.35, 2.12), RUST, top=ROOF); k.box((-.42, -.52, 2.2), (.42, -.45, 2.75), WARM, light=True)
    for x in (-3., -1., 1., 3.): k.rod((x, -1.5, .3), (x, -1.5, 1.95), .07, IRON); k.box((x - .14, -1.6, 1.78), (x + .14, -1.4, 1.93), WARM, light=True)
    for x in (-1.7, 1.2): k.box((x, -.34, .8), (x + .5, -.3, 1.5), WARM, light=True)


def casino(k, g):
    """A lone tower with a crown of light over a strip of neon."""
    k.round([(2.6, -2), (2.6, .8), (2.2, .9), (.85, 1.6), (.62, 9.), (.75, 13.)], PLASTER, 14); k.round([(.8, 13.), (2.3, 14.), (2.5, 14.3), (2.5, 15.), (2.1, 15.3), (1.4, 16.), (.4, 16.4), (.12, 19.6)], (.44, .32, .20), 14); k.round([(2.54, 14.35), (2.56, 14.6), (2.54, 14.9)], WARM, 14, light=True); k.round([(2.64, .3), (2.64, .6)], PINK, 14, light=True); k.round([(.16, 19.5), (.16, 19.8), (0, 20.)], RED, 6, light=True)
    for a in range(7): t = a * .9; k.rod((math.cos(t) * .8, math.sin(t) * .8, 2), (math.cos(t) * .72, math.sin(t) * .72, 12.6), .05, (WARM, PINK)[a % 2], light=True)


def dome(k, g):
    k.box((-7, -2.4, -3), (7, 2.4, .4), STONE)
    for s in (-1, 1): k.box((s * 4.6 - 1.9, -1.9, .4), (s * 4.6 + 1.9, 1.9, 3.), PLASTER, top=ROOF); old = k.m; k.m = old @ np.array([[1, 0, 0, s * 4.6], [0, 1, 0, 0], [0, 0, 1, .4], [0, 0, 0, 1.]]); windows(k, g, 3.8, 3.8, .1, 2.6, .3); k.m = old
    k.box((-2.8, -2.2, .4), (2.8, 2.2, 3.4), PLASTER)
    for x in np.linspace(-2.3, 2.3, 7): k.round([(.17, .4), (.14, 3.)], PLASTER, 6, x, -2.55)
    k.box((-2.8, -2.85, 3.), (2.8, -2.2, 3.5), PLASTER); k.round([(2.1, 3.4), (2.1, 5.2), (2.3, 5.3)], PLASTER, 16); k.round([(2.0, 5.3), (1.92, 6.3), (1.6, 7.2), (1.05, 7.9), (.5, 8.2), (.45, 9.), (0, 9.6)], (.50, .50, .46), 16)
    for a in range(16): t = (a + .5) * math.pi / 8; k.box((math.cos(t) * 2.12 - .1, math.sin(t) * 2.12 - .1, 3.9), (math.cos(t) * 2.12 + .1, math.sin(t) * 2.12 + .1, 4.8), WARM if a % 3 else GLASS, light=bool(a % 3))
    k.faces([[(1.0, -1.72, 6.0), (1.7, -1.02, 6.1), (1.2, -1.2, 7.2)]], (.05, .05, .05))


def obelisk(k, g):
    k.box((-1.3, -1.3, -2), (1.3, 1.3, .2), STONE); k.faces([[(a[0] * .75, a[1] * .75, .2), (b[0] * .75, b[1] * .75, .2), (b[0] * .5, b[1] * .5, 11.), (a[0] * .5, a[1] * .5, 11.)] for a, b in zip(((-1, -1), (1, -1), (1, 1), (-1, 1)), ((1, -1), (1, 1), (-1, 1), (-1, -1)))], PLASTER); k.faces([[(a[0] * .5, a[1] * .5, 11.), (b[0] * .5, b[1] * .5, 11.), (0, 0, 12.)] for a, b in zip(((-1, -1), (1, -1), (1, 1), (-1, 1)), ((1, -1), (1, 1), (-1, 1), (-1, -1)))], PLASTER); k.box((-.1, -.1, 11.9), (.1, .1, 12.2), RED, light=True)


def red_bridge(k, g):
    """Two red towers, cables, and a deck with a hole in it."""
    red = (.50, .11, .06); L = 11.
    for x in (-5.2, 5.2):
        for y in (-.75, .75): k.box((x - .3, y - .18, -9), (x + .3, y + .18, 7.4), red)
        for z in (1.6, 3.8, 6., 7.2): k.box((x - .22, -.75, z), (x + .22, .75, z + .35), red)
        k.box((x - .12, -.12, 7.5), (x + .12, .12, 7.8), RED, light=True)
    for x0, x1 in ((-L, 1.2), (2.9, L)): k.box((x0, -1., .8), (x1, 1., 1.15), red, top=IRON)
    for y in (-.95, .95):
        p = [(x, y, 1.6 + 5.7 * ((abs(x) / 5.2) ** 2 if abs(x) < 5.2 else (L - abs(x)) / (L - 5.2))) for x in np.linspace(-L, L, 23)]
        for a, b in zip(p[:-1], p[1:]): k.rod(a, b, .07, red)
        for a in p[1:-1]:
            if not 1.2 < a[0] < 2.9: k.rod((a[0], y, 1.1), a, .025, red)


def canyon(k, side, end, back, low, top, seed=0):
    """The canyon's wall that one end of a dam runs into: ledges of layered rock, each broken in its own way, wide at the foot and as high as the road."""
    g = np.random.default_rng(seed + (side > 0)); layers = [(.44, .25, .16), (.54, .36, .23), (.36, .21, .14), (.58, .44, .30), (.48, .29, .18)]
    ledges, corners = 9, 26; angle = np.arange(corners) * 2 * math.pi / corners; middle = end + .75
    crag = sum(g.uniform(.03, .09) * np.cos(n * angle + g.uniform(0, 6.3)) for n in (2, 3, 5, 7, 9))      # gullies run down through all the ledges
    def ring(z, wide):
        """Never closer than the dam's end needs, so that the rock always holds it."""
        r = (1 + crag + g.normal(0, .022, corners)) * wide; x, y = np.cos(angle) * r * 1.05, np.sin(angle) * r * 1.75
        return [(side * (middle + max(u, -.95 - .1 * wide)), back + v, z + g.uniform(-.035, .035)) for u, v in zip(x, y)]
    heights = low + (top - low) * np.r_[0, np.sort(np.linspace(.13, .89, ledges - 1) + g.uniform(-.035, .035, ledges - 1)), 1]
    wide = np.linspace(1.42, 1.08, ledges + 1)
    for n in range(ledges):
        foot, head = ring(heights[n], wide[n]), ring(heights[n + 1], wide[n] - .035); paint = np.array(layers[n % len(layers)])
        for i in range(corners):
            j = (i + 1) % corners; quad = (foot[i], foot[j], head[j], head[i]); k.faces([t if side > 0 else t[::-1] for t in (quad[:3], (quad[0], quad[2], quad[3]))], None, tell=lambda q: paint * g.uniform(.82, 1.14))
        inner = [(side * middle, back, heights[n + 1] + .01)]                # what one can stand on, up to the next ledge
        k.faces([(head[i], head[(i + 1) % corners], inner[0])[::side] for i in range(corners)], None, tell=lambda q: np.array((.55, .37, .24)) * g.uniform(.85, 1.1))


def vault_hill(k, seed=5):
    """A hillside with a round concrete collar in its face, for a vault's door of three lengths across. One looks at it from the south."""
    g = np.random.default_rng(seed); ledges, corners = 7, 28; angle = np.arange(corners) * 2 * math.pi / corners; face = -.05
    crag = sum(g.uniform(.03, .08) * np.cos(n * angle + g.uniform(0, 6.3)) for n in (2, 3, 5, 8))
    def ring(z, wide):
        r = (1 + crag + g.normal(0, .025, corners)) * wide; x, y = np.cos(angle) * r * 4.3, 1.9 + np.sin(angle) * r * 3.1
        return [(u, max(v, face) if abs(u) < 2.4 else v, z + g.uniform(-.05, .05)) for u, v in zip(x, y)]                 # cut straight where the door sits
    heights, wide = np.array([-1.5, .75, 1.6, 2.5, 3.25, 3.9, 4.4, 4.7]), np.array([1.12, 1.04, .98, .93, .84, .70, .50, .24])
    stone = [(.30, .28, .24), (.36, .34, .29), (.27, .26, .21), (.34, .33, .30)]
    for n in range(ledges):
        foot, head = ring(heights[n], wide[n]), ring(heights[n + 1], wide[n + 1] + .02); paint = np.array(stone[n % len(stone)])
        for i in range(corners):
            j = (i + 1) % corners; k.faces([(foot[i], foot[j], head[j]), (foot[i], head[j], head[i])], None, tell=lambda q: paint * g.uniform(.84, 1.14))
        k.faces([(head[i], head[(i + 1) % corners], (0, 1.9, heights[n + 1] + .02)) for i in range(corners)], None, tell=lambda q: np.array((.22, .27, .13)) * g.uniform(.8, 1.2))      # grass on every ledge
    turns = np.arange(21) * 2 * math.pi / 20; at = lambda r, y, a: (r * math.cos(a), y, 1.51 + r * math.sin(a))
    for a, b in zip(turns[:-1], turns[1:]):
        k.faces([(at(1.66, -.42, a), at(2.12, -.42, a), at(2.12, -.42, b), at(1.66, -.42, b)), (at(2.12, -.42, a), at(2.12, .9, a), at(2.12, .9, b), at(2.12, -.42, b)), (at(1.66, .9, a), at(1.66, -.42, a), at(1.66, -.42, b), at(1.66, .9, b))], PLASTER)
    k.faces([[at(1.66, -.06, a) for a in turns[:-1]]], (.05, .05, .05))


def dam(k, g):
    rows = []
    for i in range(13):
        a = (i - 6) / 6 * .95; rows.append((math.sin(a) * 6.4, math.cos(a) * 6.4 - 6.4))
    # Front at the foot, front at the road, back at the road, back at the foot.
    across = lambda x, y: [(x, y - .1, -4.), (x * .97, y + .9, 4.), (x * .95, y + 1.7, 4.), (x * .95, y + 1.7, -4.)]
    for low, high in zip(rows[:-1], rows[1:]):
        near, far = across(*low), across(*high); k.faces([[near[n], far[n], far[n + 1], near[n + 1]] for n in range(3)], PLASTER)
    k.faces([across(*rows[0])[::-1], across(*rows[-1])], PLASTER)
    for side in (-1, 1): canyon(k, side, 5.05, rows[0][1] + 1.2, -4., 4.02, seed=3)
    k.faces([[(x * .95, y + 1.65, 3.2), (u * .95, v + 1.65, 3.2), (u * .8, 5., 3.2), (x * .8, 5., 3.2)] for (x, y), (u, v) in zip(rows[:-1], rows[1:])], (.10, .24, .28))
    for x in (-1.6, 1.6): k.round([(.4, 3.), (.4, 5.2), (.5, 5.3)], PLASTER, 8, x, 1.9); k.box((x - .2, 1.4, 4.7), (x + .2, 1.5, 5.), WARM, light=True)
    for i in range(1, 12, 2): x, y = rows[i]; k.rod((x * .96, y + 1.2, 4.), (x * .96, y + 1.2, 4.32), .03, IRON); k.box((x * .96 - .1, y + 1.1, 4.3), (x * .96 + .1, y + 1.3, 4.5), WARM, light=True)


def rocket(k, g):
    k.box((-3.4, -2.2, -2), (2.4, 2.2, .3), GREY); k.round([(.9, .8), (.9, 6.4), (.75, 7.6), (.4, 8.8), (0, 9.8)], PLASTER, 12); k.round([(.93, 5.2), (.93, 5.9)], (.45, .09, .05), 12); k.round([(.93, 2.), (.93, 2.4)], IRON, 12)
    for a in range(4): c, s = math.cos(a * math.pi / 2 + .5), math.sin(a * math.pi / 2 + .5); q = [(c * .85, s * .85, 1.2), (c * 1.8, s * 1.8, .3), (c * 1.8, s * 1.8, 1.), (c * .85, s * .85, 2.8)]; k.faces([q, q[::-1]], (.45, .09, .05))
    for x in (-2.9, -1.7):
        for y in (-.6, .6): k.rod((x, y, 0), (x, y, 9.6), .08, RUST)
    for z in np.arange(.8, 9.6, 1.1):
        for y in (-.6, .6): k.rod((-2.9, y, z), (-1.7, y, z + 1.), .04, RUST)
        k.rod((-2.9, -.6, z), (-2.9, .6, z), .04, RUST); k.rod((-1.7, -.6, z), (-1.7, .6, z), .04, RUST)
    k.box((-1.7, -.25, 6.8), (-.8, .25, 7.05), RUST); k.box((-2.4, -.1, 9.6), (-2.2, .1, 9.9), RED, light=True)
    for x, y in ((1.9, -1.8), (1.9, 1.8), (-3., 1.8), (-3., -1.8)): k.rod((x, y, 0), (x, y, 1.5), .05, IRON); k.box((x - .2, y - .2, 1.4), (x + .2, y + .2, 1.7), COOL, light=True)


def hotel(k, g, light):
    pastel = [(.50, .34, .31), (.30, .44, .42), (.55, .48, .32)][g.integers(3)]; w, h = 3.6, 5 * 1.25; k.box((-w / 2 - .2, -1.7, -2), (w / 2 + .2, 1.7, .12), GREY); k.box((-w / 2, -1.4, 0), (w / 2, 1.4, h), pastel, top=ROOF); windows(k, g, w, 2.8, .1, h, .5); k.box((-.5, -1.62, 0), (.5, -1.4, h + 1.4), PLASTER); k.box((-.09, -1.70, .8), (.09, -1.62, h + 1.2), light, light=True)
    for z in (1.35, 2.6, 3.85, 5.1): k.box((-w / 2 - .12, -1.52, z), (w / 2 + .12, 1.52, z + .1), PLASTER)
    k.box((-w / 2 - .02, -1.46, h - .1), (w / 2 + .02, -1.42, h), light, light=True)


def vault_door(k, g):
    """A round door in a hillside, light behind it."""
    k.box((-3., -.4, -2), (3., 5., 4.6), (.26, .23, .20)); k.box((-3.2, -2.6, -2), (3.2, -.4, .1), GREY); a = np.arange(48) * 2 * math.pi / 48; r = np.where(np.arange(48) % 4 < 2, 1.85, 1.6)
    k.faces([[(math.cos(t) * 2.1, -.45, 2.1 + math.sin(t) * 2.1) for t in a[::2]]], WARM, light=True); disc = [(math.cos(t) * q, -.75, 2.1 + math.sin(t) * q) for t, q in zip(a, r)]; k.faces([[disc[i], disc[(i + 1) % 48], (0, -.75, 2.1)] for i in range(48)], (.33, .31, .26)); k.faces([[(p[0], -.45, p[2]), (q[0], -.45, q[2]), q, p] for p, q in zip(disc, disc[1:] + disc[:1])], IRON)
    ring = lambda q, y: [(math.cos(t) * q, y, 2.1 + math.sin(t) * q) for t in a[::3]]; k.faces([ring(.8, -.80)], (.42, .36, .16)); k.faces([ring(.35, -.85)], IRON)
    for x in (-2.7, 2.7): k.rod((x, -2., 0), (x, -2., 1.8), .06, IRON); k.box((x - .18, -2.18, 1.7), (x + .18, -1.82, 2.), WARM, light=True)


def bunker(k, g):
    grey = (.33, .34, .31); k.faces([[(-3.6, -2.4, -1), (3.6, -2.4, -1), (2.8, -1.7, 2.), (-2.8, -1.7, 2.)], [(3.6, -2.4, -1), (3.6, 2.4, -1), (2.8, 1.7, 2.), (2.8, -1.7, 2.)], [(3.6, 2.4, -1), (-3.6, 2.4, -1), (-2.8, 1.7, 2.), (2.8, 1.7, 2.)], [(-3.6, 2.4, -1), (-3.6, -2.4, -1), (-2.8, -1.7, 2.), (-2.8, 1.7, 2.)], [(-2.8, -1.7, 2.), (2.8, -1.7, 2.), (2.8, 1.7, 2.), (-2.8, 1.7, 2.)]], grey)
    k.box((-.9, -2.6, -1), (.9, -1.6, 1.6), IRON); k.box((-.6, -2.66, .0), (.6, -2.6, 1.3), WARM, light=True); k.round([(1.1, 2.), (1.0, 2.7), (.4, 3.)], grey, 10, 1.2, 0); k.rod((1.2, -.5, 2.5), (1.2, -2.6, 2.7), .10, IRON); k.rod((-2., .8, 2.), (-2., .8, 7.6), .06, IRON)
    for z in (4.2, 5.6, 7.): k.rod((-2.7, .8, z), (-1.3, .8, z), .04, IRON)
    k.box((-2.12, .68, 7.5), (-1.88, .92, 7.8), RED, light=True)


def temple(k, g):
    for i, r in enumerate((3., 2.3, 1.6)): k.box((-r, -r * .8, i * 1.1 - (2 if i == 0 else 0)), (r, r * .8, i * 1.1 + 1.1), (.38, .31, .22))
    k.box((-.6, -2.6, 0), (.6, -2.4, 1.6), (.10, .07, .05)); k.box((-.35, -2.64, .1), (.35, -2.58, 1.2), WARM, light=True)
    for x in (-2.2, 2.2): k.round([(.3, 0), (.2, 1.5)], STONE, 6, x, -3.2); k.round([(.3, 1.5), (.24, 1.8), (0, 2.5)], (1., .5, .12), 6, x, -3.2, light=True)


# ---------------------------------------------------------------- where it all stands

# lon, lat, reach in units, how many, tallest in floors, light, share of whole buildings
CITIES = [(-118.1, 34.1, 12, 24, 11, WARM), (-87.9, 41.6, 11, 22, 12, WARM), (-74.6, 41.1, 9, 18, 13, WARM), (-77.3, 39.2, 9, 12, 6, WARM), (-104.9, 39.7, 8, 12, 8, WARM), (-97., 32.9, 10, 16, 10, WARM), (-95.6, 30.1, 8, 12, 8, WARM), (-83.6, 42., 8, 12, 7, COOL),
          (-121.6, 37.3, 8, 12, 8, WARM), (-112.1, 33.7, 8, 11, 6, WARM), (-121.8, 47.3, 9, 13, 9, COOL), (-84.4, 33.8, 9, 15, 9, WARM), (-93.4, 45.1, 8, 12, 7, COOL), (-97.5, 35.4, 7, 9, 5, WARM), (-90.6, 38.7, 7, 9, 7, WARM), (-94.8, 39.1, 7, 9, 6, WARM), (-115.0, 36.4, 13, 20, 6, PINK),
          (-111.9, 40.7, 7, 9, 5, WARM), (-80.9, 35.3, 7, 9, 6, WARM), (-86.6, 36., 7, 9, 5, WARM), (-80.2, 40.5, 7, 9, 6, WARM), (-90.2, 30.3, 7, 8, 4, WARM), (-82.2, 27.9, 6, 9, 5, TEAL)]
VILLAGES = [(-106.6, 35.2, 8), (-101.9, 35.2, 6), (-108.5, 45.8, 6), (-96.8, 46.8, 6), (-100.8, 46.8, 5), (-116.2, 43.6, 6), (-96., 41.2, 6), (-98.4, 29.6, 6), (-81.7, 30.4, 6), (-78.7, 35.9, 6), (-106.4, 32., 5), (-119.9, 36.8, 6), (-90.1, 35.1, 6), (-93.6, 41.6, 6), (-83., 40., 6), (-73.4, 42.7, 6), (-70.6, 43.8, 5), (-122.7, 45.4, 6), (-105., 41.2, 5), (-92.3, 34.8, 6), (-86.8, 33.5, 6), (-117.4, 47.6, 5)]
SINGLE = [(station, -117.0, 37.2, 0), (station, -78.6, 38.6, 0), (casino, -115.0, 35.75, 0), (dam, -111.6, 36.7, .1), (dome, -77.0, 38.6, 0), (obelisk, -78.4, 38.2, 0), (red_bridge, -122.6, 38.4, 1.2), (rocket, -81.4, 28.8, 0), (vault_door, -118.3, 35.6, 0), (bunker, -88.7, 40.1, 0), (temple, -121.1, 43.3, 0), (fuel_stop, -89.7, 37.6, 0), (fuel_stop, -104., 34.6, 0), (fuel_stop, -99.2, 35.9, 0), (fuel_stop, -109.6, 34.6, 0), (fuel_stop, -103., 47.3, 0), (fuel_stop, -84., 38.9, 0), (fuel_stop, -96.5, 30.9, 0), (fuel_stop, -111.0, 42.6, 0)]
SPREAD = [(farm, 26, (-101, -86), (37.4, 46.2)), (oil, 14, (-102.5, -95.5), (30.6, 34.6)), (oil, 5, (-105, -101), (46.5, 48.3)), (palm, 60, (-82.8, -80.0), (25.4, 30.6)), (palm, 12, (-119, -117), (33.2, 34.6)), (palm, 8, (-91, -88.5), (29.8, 30.8)), (shack, 14, (-92.5, -88.6), (29.8, 31.6)), (tent, 9, (-122.6, -120.2), (42.4, 44.2)), (water_tower, 16, (-112, -80), (31.5, 47)), (house, 34, (-98, -78), (33, 45)), (hotel, 7, (-80.9, -80.1), (25.6, 28.2))]
RAILS = [(-117.6, 34.6), (-114.2, 33.2), (-110.2, 32.5), (-106.2, 32.6), (-101.5, 32.0), (-97.6, 31.8), (-94., 31.2), (-91., 31.4), (-87.6, 32.4), (-84.9, 32.9), (-82., 34.5), (-79.4, 36.6), (-78.2, 39.6), (-76.4, 41.2), (-79.6, 41.6), (-83.2, 41.0), (-87., 40.9), (-90.4, 42.4), (-94.6, 42.6), (-98.6, 41.8), (-103., 41.8), (-107., 41.6), (-111., 41.6), (-114.6, 41.0), (-118., 40.0), (-117., 38.2), (-117.2, 36.3)]


def smooth_ring(places, step):
    """An even walk along a closed smooth line through places."""
    q = np.array([on_map(*p) for p in places]); n = len(q); fine = []
    for i in range(n):
        a, b, c, d = (q[(i + s) % n] for s in (-1, 0, 1, 2)); t = np.linspace(0, 1, 60, endpoint=False)[:, None]; fine.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    f = np.vstack(fine); f = np.vstack([f, f[:1]]); s = np.r_[0, np.cumsum(np.hypot(*np.diff(f, axis=0).T))]; m = int(s[-1] / step); at = np.arange(m) * s[-1] / m; return np.c_[np.interp(at, s, f[:, 0]), np.interp(at, s, f[:, 1])]


def ring_soft(z, wide):
    k = np.exp(-.5 * (np.arange(-3 * wide, 3 * wide + 1) / wide) ** 2); k /= k.sum(); p = len(k) // 2; return np.convolve(np.r_[z[-p:], z, z[:p]], k, 'valid')


def railway(k, ground):
    """The line all round the country: even slopes, trestles over the low ground, tunnels through the high. Gives the way of the trains."""
    p = smooth_ring(RAILS, .5); g = ground.at(p[:, 0], p[:, 1]); z = ring_soft(g, 26); z = np.maximum(z, ring_soft(np.where(g > z + 3.2, z, g), 5)) + .45; way = np.c_[p, z]; d = np.roll(way, -1, 0) - np.roll(way, 1, 0); d /= np.linalg.norm(d, axis=1)[:, None]; side = np.c_[-d[:, 1], d[:, 0]]; side /= np.linalg.norm(side, axis=1)[:, None]; deep = g > z + 3.2; k.m = np.eye(4); n = len(way)
    strip = lambda i, j, a, b, low, colour: k.faces([[(*(way[i, :2] + side[i] * b), way[i, 2] + low), (*(way[j, :2] + side[j] * b), way[j, 2] + low), (*(way[j, :2] + side[j] * a), way[j, 2] + low), (*(way[i, :2] + side[i] * a), way[i, 2] + low)]], colour)
    for i in range(0, n - n % 2, 2):
        j = (i + 2) % n
        if deep[i] and deep[j]: continue
        strip(i, j, .78, -.78, -.16, (.30, .27, .23))
        for s in (1, -1): a, b = side[i] * .78 * s, side[j] * .78 * s; e, f = side[i] * 1.25 * s, side[j] * 1.25 * s; q = [(*(way[i, :2] + a), way[i, 2] - .16), (*(way[j, :2] + b), way[j, 2] - .16), (*(way[j, :2] + f), way[j, 2] - 1.1), (*(way[i, :2] + e), way[i, 2] - 1.1)]; k.faces([q[::-1] if s > 0 else q], (.25, .22, .19))
        for s in (.40, -.40): strip(i, j, s + .05, s - .05, .06, (.52, .46, .38)); q = [(*(way[i, :2] + side[i] * (s - .05)), way[i, 2] - .1), (*(way[j, :2] + side[j] * (s - .05)), way[j, 2] - .1), (*(way[j, :2] + side[j] * (s - .05)), way[j, 2] + .06), (*(way[i, :2] + side[i] * (s - .05)), way[i, 2] + .06)]; k.faces([q], RUST)
        for m in (i, i + 1): a, b = way[m, :2] - d[m, :2] * .11, way[m, :2] + d[m, :2] * .11; k.faces([[(*(a - side[m] * .66), way[m, 2] - .05), (*(b - side[m] * .66), way[m, 2] - .05), (*(b + side[m] * .66), way[m, 2] - .05), (*(a + side[m] * .66), way[m, 2] - .05)]], WOOD)
        if g[i] < z[i] - 2.2 and i % 6 == 0:                                                      # a trestle
            for s in (1, -1): k.rod((*(way[i, :2] + side[i] * 1.3 * s), g[i] - .8), (*(way[i, :2] + side[i] * .6 * s), z[i] - .3), .10, WOOD)
            k.rod((*(way[i, :2] + side[i] * 1.2), g[i]), (*(way[i, :2] - side[i] * .7), z[i] - .5), .06, WOOD); k.rod((*(way[i, :2] - side[i] * .9), way[i, 2] - .4), (*(way[i, :2] + side[i] * .9), way[i, 2] - .4), .10, WOOD)
    for i in np.flatnonzero(deep != np.roll(deep, 1)):                                             # a stone mouth at each end of a tunnel
        k.stand(*way[i], math.atan2(d[i, 1], d[i, 0])); into = 1 if deep[i] else -1
        for y in (-1.7, .95): k.box((-.6, y, -2.), (.6, y + .75, 2.6), STONE)
        k.box((-.6, -1.7, 2.3), (.6, 1.7, 3.5), STONE); k.box((-.75, -1.9, 3.4), (.75, 1.9, 3.7), PLASTER); k.box((into * .5 - .05, -.95, -.3), (into * .5 + .05, .95, 2.3), (.02, .02, .02)); k.box((-into * .7 - .1, -.15, 2.7), (-into * .7 + .1, .15, 3.), RED, light=True)
    k.m = np.eye(4); return way


def road(k, way, colour, lamps):
    """Grey road with a worn edge and a thin line in the colour of its run."""
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(way[:, :2], axis=0).T))]; m = int(s[-1] / 1.1); at = np.linspace(0, s[-1], m + 1); w = np.stack([np.interp(at, s, way[:, i]) for i in range(3)], 1); w[:, 2] -= .35; d = np.gradient(w, axis=0); side = np.c_[-d[:, 1], d[:, 0]]; side /= np.linalg.norm(side, axis=1)[:, None]; k.m = np.eye(4)
    def strip(i, a, b, up, tone, light=False): j = i + 1; k.faces([[(*(w[i, :2] + side[i] * b), w[i, 2] + up), (*(w[j, :2] + side[j] * b), w[j, 2] + up), (*(w[j, :2] + side[j] * a), w[j, 2] + up), (*(w[i, :2] + side[i] * a), w[i, 2] + up)]], tone, light)
    for i in range(m):
        tone = .165 + .025 * math.sin(i * 1.7) * math.sin(i * .61); strip(i, 1.35, -1.35, .02, (tone, tone * .98, tone * .94)); strip(i, 1.22, 1.12, .05, (.46, .43, .36)); strip(i, -1.12, -1.22, .05, (.46, .43, .36))
        for t in (1, -1): q = [(*(w[i, :2] + side[i] * 1.35 * t), w[i, 2] + .02), (*(w[i + 1, :2] + side[i + 1] * 1.35 * t), w[i + 1, 2] + .02), (*(w[i + 1, :2] + side[i + 1] * 1.9 * t), w[i + 1, 2] - 2.5), (*(w[i, :2] + side[i] * 1.9 * t), w[i, 2] - 2.5)]; k.faces([q[::-1] if t > 0 else q], (.27, .23, .18))
        if i % 3 != 2: strip(i, .13, -.13, .06, colour, True)
    for i in range(4, m - 2, 9):
        t = 1 if i % 2 else -1; lamps.append((*(w[i, :2] + side[i] * 1.62 * t), w[i, 2], math.atan2(-side[i, 1] * t, -side[i, 0] * t)))
    return w


def world(d):
    """All of it: gives meshes, the railway, and the roads by run."""
    g = np.random.default_rng(77); ground = Ground(d['land|v'][:, :3].astype(float), d['land|t']); k, lamps, runs, ways = Kit(), [], {}, []
    colours = {'Run1': (1., .40, .08), 'Run2': (.20, .72, 1.), 'Run3': (.50, 1., .30), 'Steady': (.95, .80, .42)}
    for name, colour in colours.items():
        r, i = Kit(), 0
        while f'top {name} {i}' in d.files: ways.append(road(r, d[f'top {name} {i}'].astype(float) * M, colour, lamps)); i += 1
        runs[name] = r
    rails = railway(k, ground); taken = [np.c_[np.vstack(ways)[:, :2], np.full(sum(map(len, ways)), 2.2)], np.c_[rails[:, :2], np.full(len(rails), 1.6)]]
    plates = np.vstack([d['label plate|v'], d['label text|v']])[:, :3].astype(float); see = lambda p: np.c_[(p[:, 0] - EYE[0]) / (p[:, 1] - EYE[1]), (p[:, 2] - EYE[2]) / (p[:, 1] - EYE[1])]; seen_, away = see(plates), plates[:, 1]
    def free(x, y, r, high):
        """Room for something r wide: on fairly level ground, clear of what stands, and hiding no name."""
        t = np.vstack(taken)
        if (np.hypot(t[:, 0] - x, t[:, 1] - y) < t[:, 2] + r).any(): return None
        a = np.arange(8) * math.pi / 4; z = ground.at(x + np.cos(a) * r, y + np.sin(a) * r)
        if z.min() < 35.5 or np.ptp(z) > 2.6: return None
        low, top = see(np.array([[x - r, y, z.min()]]))[0], see(np.array([[x + r, y, z.max() + high]]))[0]
        if ((seen_[:, 0] > low[0]) & (seen_[:, 0] < top[0]) & (seen_[:, 1] > low[1]) & (seen_[:, 1] < top[1]) & (away > y)).any(): return None
        return float(np.sort(z)[5])
    def place(make, x, y, r, high, turn, *more, reach=0., tries=1):
        for n in range(tries):
            a, q = g.uniform(0, 6.283), reach * math.sqrt(g.random()) if tries > 1 else 0; z = free(x + math.cos(a) * q, y + math.sin(a) * q, r, high)
            if z is None: continue
            u, v = x + math.cos(a) * q, y + math.sin(a) * q; k.stand(u, v, z, turn); make(k, g, *more); taken.append(np.array([[u, v, r]])); return True
        return False
    done, missed = 0, []; k.free = free
    for make, lon, lat, turn in SINGLE:
        r = {dome: 5.2, red_bridge: 2.2, dam: 5., fuel_stop: 4.4, casino: 2.8, bunker: 3.8, vault_door: 3., temple: 3.4, station: 3.7}.get(make, 2.4); x, y = on_map(lon, lat); high = {casino: 20, obelisk: 12, dome: 9.6, rocket: 10}.get(make, 5)
        if make is vault_door:                                                                     # wants level ground before it and the hill behind
            t = np.vstack(taken); best = None
            for u in np.arange(x - 26, x + 27, 1.):
                for v in np.arange(y - 26, y + 27, 1.):
                    front, back = ground.at(u + np.array((-2., 0, 2.)), np.full(3, v - 2.)), ground.at(u + np.array((-2., 0, 2.)), np.full(3, v + 4.5)); rise = back.min() - front.max()
                    if front.min() > 35.5 and np.ptp(front) < 1.2 and (np.hypot(t[:, 0] - u, t[:, 1] - v) > t[:, 2] + 3.6).all() and (best is None or min(rise, 5) - .06 * math.hypot(u - x, v - y) > best[0]): best = (min(rise, 5) - .06 * math.hypot(u - x, v - y), u, v, front.max(), rise)
            print('vault door in the hill', [round(float(q), 1) for q in best]); _, x, y, z, _ = best; k.stand(x, y, z, turn); make(k, g); taken.append(np.array([[x, y, r]])); done += 1
        elif make in (red_bridge, dam):   # these belong exactly where they are, over water
            z = float(ground.at(x, y)); k.stand(x, y, max(z, 31.), turn); make(k, g); taken.append(np.array([[x, y, r]])); done += 1
        elif place(make, x, y, r, high, turn, reach=11., tries=260): done += 1
        else: missed.append(f'{make.__name__} {lon} {lat}')
    towns = 0
    for lon, lat, reach, many, tall, light in CITIES:
        x, y = on_map(lon, lat); turn = g.uniform(-.25, .25)
        for i in range(many):
            f = 1 - i / many; floors = max(2, int(round(tall * (.25 + .75 * f * g.uniform(.75, 1.))))); towns += place(lambda k, g: block(k, g, floors, light if g.random() < .7 else WARM, .34), x, y, 2.7, floors * 1.25 + 1.5, turn, reach=reach * (.45 + .75 * i / many), tries=60)
        for _ in range(5):
            if place(lambda k, g: lamp(k, light if light != PINK else WARM), x, y, .5, 2, g.uniform(0, 6), reach=reach, tries=30): pass
    for lon, lat, many in VILLAGES:
        x, y = on_map(lon, lat)
        for _ in range(many): towns += place(house, x, y, 1.9, 3.5, g.uniform(-.5, .5), reach=8., tries=40)
        place(lambda k, g: lamp(k), x, y, .5, 2, g.uniform(0, 6), reach=5., tries=30)
    loose = 0
    for make, many, lons, lats in SPREAD:
        r = {palm: .8, farm: 3.6, oil: 1.7, shack: 1.6, tent: 1.5, water_tower: 1.7, house: 1.9, hotel: 2.3}[make]; high = {water_tower: 8.6, hotel: 8, farm: 5}.get(make, 3)
        for _ in range(many):
            for _ in range(80):
                x, y = on_map(g.uniform(*lons), g.uniform(*lats)); more = ([PINK, TEAL, WARM][g.integers(3)],) if make is hotel else ()
                if place(make, x, y, r, high, g.uniform(-.6, .6), *more): loose += 1; break
    for x, y, z, turn in lamps: k.stand(x, y, z, turn); lamp(k)
    print('landmarks', done, 'missed', missed, '| in towns', towns, '| about the country', loose, '| street lamps', len(lamps), '| rails', len(rails) // 2, 'units')
    return k, runs, rails


# ---------------------------------------------------------------- what moves

def engine(k):
    k.box((-3., -.62, .1), (3., .62, .42), IRON);
    k.box((-3., -.6, .42), (-.9, .6, 2.05), (.36, .09, .05), top=ROOF); k.box((-3.15, -.7, 2.0), (-.75, .7, 2.15), ROOF); k.box((-.9, -.45, .42), (2.7, .45, 1.45), (.36, .09, .05)); k.box((-.9, -.3, 1.45), (2.5, .3, 1.62), (.30, .08, .05)); k.box((2.7, -.5, .3), (2.95, .5, 1.1), (.55, .42, .14)); k.rod((1.9, 0, 1.5), (1.9, 0, 2.35), .2, IRON); k.box((.2, -.14, 1.6), (.7, .14, 1.95), (.55, .42, .14))
    for s in (-1, 1): k.box((-2.5, s * .62 - .02, 1.25), (-1.4, s * .62 + .02, 1.75), WARM, light=True)
    k.box((2.95, -.18, .95), (3.02, .18, 1.25), (1., .95, .80), light=True)


def wagon(k, kind):
    k.box((-2.7, -.6, .1), (2.7, .6, .42), IRON)
    if kind == 'people':
        k.box((-2.6, -.6, .42), (2.6, .6, 1.95), (.14, .25, .24), top=ROOF); k.box((-2.7, -.66, 1.9), (2.7, .66, 2.08), ROOF)
        for x in np.arange(-2.2, 2.3, .74):
            for s in (-1, 1): k.box((x - .2, s * .62 - .02, 1.1), (x + .2, s * .62 + .02, 1.6), WARM, light=True)
    elif kind == 'tank': old = k.m; k.m = np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 1.12], [0, 0, 0, 1.]]) @ np.eye(4); k.round([(.2, -2.5), (.66, -2.3), (.66, 2.3), (.2, 2.5)], PLASTER, 12); k.m = old; k.round([(.3, 1.7), (.3, 2.05)], IRON, 8)
    elif kind == 'box': k.box((-2.6, -.6, .42), (2.6, .6, 1.9), RUST, top=ROOF); k.box((-.6, -.64, .5), (.6, -.6, 1.8), WOOD); k.box((-.6, .6, .5), (.6, .64, 1.8), WOOD)
    else:
        k.box((-2.6, -.6, .42), (2.6, .6, 1.1), GREY)
        for x in np.linspace(-2.1, 2.1, 7): k.round([(.55, 1.05), (.32, 1.45), (0, 1.62)], (.09, .085, .08), 6, x)


def car(k, colour):
    k.box((-1., -.42, .18), (1., .42, .58), colour); k.box((-.55, -.36, .58), (.4, .36, .92), GLASS, top=colour); k.box((1., -.34, .32), (1.04, -.12, .48), (1., .95, .8), light=True); k.box((1., .12, .32), (1.04, .34, .48), (1., .95, .8), light=True); k.box((-1.04, -.36, .36), (-1., .36, .48), RED, light=True)
    for x in (-.62, .62): k.box((x - .2, -.46, 0), (x + .2, .46, .36), (.05, .05, .05))


def ride(way, seconds, phase, ahead=2.2):
    """Keys for something that follows a closed way for ever, nose along x, up and down the slopes too."""
    full = np.vstack([way, way[:1]]); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(full, axis=0), axis=1))]; times = np.linspace(0, seconds, 900); at = (times / seconds + phase) % 1 * s[-1]
    where = lambda q: np.stack([np.interp(q % s[-1], s, full[:, i]) for i in range(3)], 1); a, b = where(at - ahead), where(at + ahead); f = b - a; yaw, pitch = np.arctan2(f[:, 1], f[:, 0]) / 2, -np.arctan2(f[:, 2], np.hypot(f[:, 0], f[:, 1])) / 2
    q = np.c_[np.cos(yaw) * np.cos(pitch), -np.sin(yaw) * np.sin(pitch), np.cos(yaw) * np.sin(pitch), np.sin(yaw) * np.cos(pitch)]
    for i in range(1, len(q)):
        if q[i] @ q[i - 1] < 0: q[i] = -q[i]
    return times, where(at), q, s[-1]


def there_and_back(way, side=.62):
    """One lane out and the other back."""
    d = np.gradient(way, axis=0); n = np.c_[d[:, 1], -d[:, 0], np.zeros(len(d))]; n /= np.linalg.norm(n, axis=1)[:, None]; return np.vstack([way + n * side, (way - n * side)[::-1]])
