"""Cord wound round things, feathers, beads: what a tribe hangs on what it holds dear."""
from kit import *
from surfaces import *


def windings(path, around, radius, turns, mat, sides=4, wob=.0012):
    """Cord wound round a stretch of something; path is its middle line."""
    turns = turns or length(np.diff(np.asarray(path, float), axis=0)).sum() / (2.02 * radius); path = smooth_path(path, max(10, int(turns * 7))); t, a, b = frames(path); n = len(path); g = np.linspace(0, turns * 2 * math.pi, n)
    line = path + (around + radius * .85 + wob * CHANCE.standard_normal(n))[:, None] * (np.cos(g)[:, None] * a + np.sin(g)[:, None] * b)
    return tube(line, radius, sides, mat)


def feather(mat, long=.22, wide=.034, bend=.03):
    """A flat quill with a vane that has split in places."""
    n = 15; u = np.linspace(0, 1, n); path = np.stack([bend * np.sin(u * 2.2), u * 0, -u * long], 1); w = wide / 2 * np.interp(u, [0, .16, .22, .5, .85, 1], [.03, .05, .7, 1, .72, .08])
    v, f, rest = [], [], []
    for s in (-1, 1):
        k = len(v); e = w * (.8 if s < 0 else 1.1) * (1 - .35 * (CHANCE.random(n) > .8))
        for i in range(n): v += [path[i], path[i] + np.array([s * e[i], .004 * math.sin(i), -.35 * e[i]])]; rest += [(0, 0, u[i] * long), (s * e[i], 0, u[i] * long)]
        f += [[k + 2 * i, k + 2 * i + 1, k + 2 * i + 3, k + 2 * i + 2][::s] for i in range(n - 1)]
    vane = Part(v, f, mat, rest); vane.extra = np.repeat(np.tile(u, 2), 2).astype(np.float32)
    return [vane, tube(path - np.array([0, .0008, 0]), np.linspace(.0016, .0005, n), 4, plain('quill', (srgb('cbb98f'), srgb('8c754c'))))]


def feather_surface():
    def build(t):
        x, y, z = t.xyz(t.rest); barb = ((z + x.abs() * .8) * 900).sin(); bar = t.step(((z * 17 + t.noise(50, 2) * .35).fract() - .5).abs(), .2, .3); big = t.noise(30, 3)
        c = t.mix(srgb('a58a63'), srgb('3b2817'), bar * .85); c = t.mix(c, srgb('1d130b'), t.step(t.extra + (big - .5) * .2, .78, .86) * .9); c = t.mix(c, srgb('d8c7a3'), t.step(t.extra, .32, .2) * .6)
        t.done(t.times(c, .75 + barb * .12 + big * .4), .7, 0., barb * .0002)
    return surface('feather', build)


def beads(path, size, mats, gap=1.05):
    out = []; path = smooth_path(path, gap=size * 2 * gap); t, a, b = frames(path)
    for i in range(1, len(path) - 1):
        r = size * CHANCE.uniform(.8, 1.15); pr = [(r * .35, -r * .8), (r * .95, -r * .45), (r, .1 * r), (r * .8, r * .6), (r * .35, r * .8)]
        p = lathe(pr, 6, mats[int(CHANCE.integers(len(mats)))]); p.v = p.v @ np.stack([a[i], b[i], t[i]]) + path[i].astype(np.float32); out.append(p)
    return out


HIDE = lambda: leather('rawhide', srgb('6f4c2b'), srgb('2f1c0d'), srgb('a88455'))


def aim(part, a, b, size, roll=0.):
    """Turns something that stands along Z so that it runs from a to b."""
    a, b = np.array(a, float), np.array(b, float); w = (b - a) / length(b - a); u = np.cross((0, 1, 0), w) if abs(w[1]) < .9 else np.cross((0, 0, 1), w); u /= length(u); v = np.cross(w, u); R = np.stack([u, v, w], 1) @ turned(z=roll); return part.move(a, R)


def bound(at, way, around, long, radius=.0042, mat=None, steps=9, sides=5):
    """A lashing of wet hide that has dried hard."""
    way = np.array(way, float); way /= length(way); at = np.array(at, float); turns = max(2, int(long / (radius * 2.05))); n = turns * steps; g = np.linspace(0, turns * 2 * math.pi, n); u = np.cross(way, (0, .3, 1.)); u /= length(u); v = np.cross(way, u); a, b = (around, around) if np.ndim(around) == 0 else around
    line = at + np.linspace(-long / 2, long / 2, n)[:, None] * way + ((a + radius * .8) * np.cos(g))[:, None] * u + ((b + radius * .8) * np.sin(g))[:, None] * v + CHANCE.normal(0, .0007, (n, 3)); return tube(line, radius, sides, mat or HIDE(), flat=.8)


def crossing(p1, w1, r1, p2, w2, r2, mat=None, turns=4, cord=.0044):
    """A lashing over two poles that touch: turns both ways round the pair of them."""
    out = []; w1, w2 = np.array(w1, float), np.array(w2, float); w1 /= length(w1); w2 /= length(w2); n = np.cross(w1, w2); n /= length(n); gap = (np.array(p2, float) - np.array(p1, float)) @ n; n = n if gap > 0 else -n; gap = abs(gap); mid = np.array(p1, float) + n * (gap - r1 + r2) / 2; half = (gap + r1 + r2) / 2 + cord * .8; m = turns * 14
    for s in (-1, 1):
        d = w1 + s * w2; d /= length(d); e = np.cross(n, d); k = np.linspace(0, turns * 2 * math.pi, m); wide = max(r1, r2) * 1.42 + cord; sq = lambda v: np.sign(v) * np.abs(v) ** .72; line = mid + (sq(np.cos(k)) * half * (1 + .03 * (s > 0)))[:, None] * n + (sq(np.sin(k)) * wide)[:, None] * d + (np.linspace(-1, 1, m) * cord * turns * .95)[:, None] * e; out.append(tube(line, cord, 5, mat or HIDE(), flat=.8))
    return out
