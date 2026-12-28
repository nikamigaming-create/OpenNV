"""The flattened city below the hills.

    bash run.sh film_flattened_city.py [final] [renders [views]]

The origin lies on the road that leads into the city, which stretches away along +Y (-Z in the game) toward the hills.
Whole blocks lie flat round the place where it struck; the nearer the edge, the more still stands.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import city                                                                   # noqa: E402
from city import *                                                            # noqa: E402,F403
from room_pictures import *                                                   # noqa: E402,F403

TITLE = 'film_flattened_city'
bpy.ops.wm.read_factory_settings(use_empty=True)
LARGE[0] = 2.2
pick = DICE[0] = dice(31)
STRUCK = np.array([70., 330.])                                                # where it came down
EAST, NORTH = 78., 62.                                                        # from street to street
MAIN, SIDE = 7.5, 4.6                                                         # half the width of the main road and of the others
X0, X1, Y0, Y1 = -5 * EAST - 20, 5 * EAST + 20, -84., 9 * NORTH + 26          # what was built on
NEAR = (-66., 66., -44., 128.)
HEAPS, HOLES = [], []


def road(p):
    """How far a place lies from the edge of the nearest street; below nought on it."""
    x, y = p[..., 0], p[..., 1]
    a = np.where(np.abs(x) < EAST / 2, np.abs(x) - MAIN, np.abs((x + EAST / 2) % EAST - EAST / 2) - SIDE)
    return np.minimum(a, np.abs((y + NORTH / 2) % NORTH - NORTH / 2) - SIDE)


def gone(p):
    """One where nothing at all is left, nought at the edge of the city."""
    return np.clip(1.15 - np.hypot(p[0] - STRUCK[0], (p[1] - STRUCK[1]) * .95) / 400., 0, 1)


def hills(p):
    x, y = p[..., 0], p[..., 1]
    wander = 70 * rough(p, 520., 3, 4.)
    behind = ease(570, 1050, y + wander)
    beside = ease(430, 980, np.abs(x) + wander * .8) * ease(-900, 300, y)
    ridge = 1 - np.abs(rough(p, 430., 5, 11., .5))                            # sharp backs, worn gullies
    gully = 1 - np.abs(rough(p * (1., .62), 150., 4, 23., .5))
    tall = 120 + 115 * ridge ** 2 + 60 * rough(p, 800., 2, 31.) + 34 * gully ** 2
    foot = np.maximum(behind, beside * .72)
    return np.clip(foot, 0, 1) ** 1.35 * tall + foot * 9 * rough(p, 60., 3, 41.)


class Land:
    """Heights, once every heap and hole is known."""

    def __init__(self):
        self.heaps = heap_field(HEAPS)

    def __call__(self, p):
        p = np.asarray(p, float)[..., :2]
        r = road(p)
        z = self.heaps(p) * np.clip(.10 + r / 4., .07, 1)
        z = z + .15 * (r > 0) + np.clip(r / 6, 0, 1) * .45 * (rough(p, 9., 4, 3.) + .3) + .05 * rough(p, 2.4, 3, 8.) + .28 * rough(p, 60., 2, 9.) * np.clip(np.hypot(p[..., 0], p[..., 1]) / 60, 0, 1)
        for c, wide, deep in HOLES:
            k = np.hypot(p[..., 0] - c[0], p[..., 1] - c[1]) / wide * (1 + .12 * rough(p, wide * .7, 3, wide))
            z = np.where(k < 1.9, z * np.clip(k - .5, 0, 1) + deep * np.where(k < 1, k * k * 1.28 - 1, .28 * np.clip((1.9 - k) / .9, 0, 1) ** 2), z)
        return z + hills(p)


def lines(a, b, each, cuts):
    """Places along one way, with one exactly on every cut."""
    marks = sorted({a, b, *[c for c in cuts if a < c < b]})
    out = [a]
    for p, q in zip(marks[:-1], marks[1:]):
        out += list(np.linspace(p, q, max(1, int(round((q - p) / each))) + 1)[1:])
    return np.array(out)


def ground(land, xs, ys, name, box_, skip=None, hem=6., crease=60):
    """A piece of land that carries a picture; every open edge gets a hem that reaches down."""
    gx, gy = np.meshgrid(xs, ys, indexing='ij')
    p = np.stack([gx, gy], -1)
    q = np.concatenate([p, land(p)[..., None]], -1).reshape(-1, 3)
    n = len(ys)
    mid = (p[:-1, :-1] + p[1:, 1:]) / 2
    out = np.ones(mid.shape[:2], bool)
    if skip:
        out = ~((skip[0] < mid[..., 0]) & (mid[..., 0] < skip[1]) & (skip[2] < mid[..., 1]) & (mid[..., 1] < skip[3]))
    f = [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1) for i, j in zip(*np.nonzero(out))]
    x0, x1, y0, y1 = box_
    uv = np.c_[(q[:, 0] - x0) / (x1 - x0), (q[:, 1] - y0) / (y1 - y0)]
    put_uv(q, f, name, uv, crease)
    half = {(a, b) for k in f for a, b in zip(k, k[1:] + k[:1])}
    rim = [(a, b) for a, b in half if (b, a) not in half]
    c = sorted({i for e in rim for i in e})
    at = {i: k for k, i in enumerate(c)}
    put_uv(np.r_[q[c], q[c] - (0, 0, hem)], [(at[a], at[a] + len(c), at[b] + len(c), at[b]) for a, b in rim], name, np.r_[uv[c], uv[c]], 30)


# ---------------------------------------------------------------------------------------------------------------------
# The ground as it is painted.
# ---------------------------------------------------------------------------------------------------------------------

def bare(x, y):
    """Dust and ash, the same everywhere."""
    c = np.ones((*x.shape, 3)) * rgb('84705a')
    c = over(c, rgb('6a5543'), .8 * np.clip(cloud(x, y, 90., 5, 1) * 2.6 - .9, 0, 1))
    c = over(c, rgb('a09381'), .6 * np.clip(cloud(x, y, 55., 5, 2) * 3 - 1.35, 0, 1))
    return c * (.80 + .40 * cloud(x, y, 9., 5, 3))[..., None]


def city_paint(houses, near):
    def paint(x, y, x0, y0, dots):
        x, y = x + x0, y + y0
        p = np.stack([x, y], -1)
        r = road(p)
        c = bare(x, y)
        grit = cloud(x, y, .9, 3, 4)
        soft = 1.2 / dots
        # broken stuff everywhere, thick where the houses fell
        thick = .16 + .12 * cloud(x, y, 20., 3, 5)
        shade = np.ones(x.shape)
        for at, half, turn, g, close in houses:
            m = max(half) * 1.9
            a, b = np.searchsorted(x[0], (at[0] - m, at[0] + m)), sorted((int((y0_ - y[0, 0]) / (y[-1, 0] - y[0, 0]) * (len(y) - 1)) for y0_ in (at[1] - m, at[1] + m)))
            s = (slice(max(b[0], 0), max(b[1], 0)), slice(a[0], a[1]))
            if x[s].size == 0:
                continue
            q = (p[s] - at) @ turned(z=turn)[:2, :2]
            d = np.maximum(np.abs(q[..., 0]) - half[0], np.abs(q[..., 1]) - half[1])
            thick[s] = np.maximum(thick[s], np.where(d < 0, .66, .60 * np.exp(-np.maximum(d, 0) / 3.2)) * (1.1 - .55 * g))
            shade[s] *= 1 - .50 * np.exp(-np.abs(d) / .7) - .22 * (d < 0)
        thick = np.where(r < 0, thick * .45, thick)
        small = .42 if near else 1.
        for k, (size, tint) in enumerate(((1.7, '57483c'), (1.2, '7d5a49'), (.95, '9a8d7b'), (.7, '463c33'), (.55, '86614f'), (.42, 'a69a88'))):
            v = cloud(x, y, size * small, 3, 30 + k)
            beside = cloud(x + .16 * size * small, y + .16 * size * small, size * small, 3, 30 + k)
            on = np.clip((v - (1 - thick * .60) * .76) * 16, 0, 1)
            c = over(c, rgb(tint) * (.80 + .4 * grit[..., None]) * (1 + np.clip((v - beside) * 5, -.45, .45))[..., None], .72 * on)
        # streets under drifted dust
        asphalt = np.ones((*x.shape, 3)) * rgb('46443f') * (.80 + .4 * cloud(x, y, 6., 5, 6))[..., None] * (.88 + .24 * grit)[..., None]
        crack = np.abs(cloud(x, y, 5., 5, 7, .6) - .5)
        asphalt = over(asphalt, rgb('1f1c19'), .8 * np.clip(1 - crack / .008, 0, 1))
        asphalt = over(asphalt, rgb('2d2b28'), .6 * (cloud(x, y, 7., 2, 8) > .62))
        drift = np.clip((cloud(x, y, 16., 5, 9) - .50 + .10 * np.clip(1 + r / 3., 0, 1)) * 5, 0, 1)
        whole = np.ones(x.shape)
        for q, wide, _ in HOLES:
            whole *= np.clip((np.hypot(x - q[0], y - q[1]) / wide - 1.05 + .5 * (cloud(x, y, wide * .6, 4, 60) - .5)) * 4, 0, 1)
        street = np.clip(.5 - r / soft / 2, 0, 1) * (1 - .88 * drift) * whole
        c = over(c, asphalt, street)
        walk = np.ones((*x.shape, 3)) * rgb('928a7b') * (.8 + .4 * cloud(x, y, 3., 5, 10))[..., None]
        joint = np.minimum(np.abs((x % 1.6) - .8), np.abs((y % 1.6) - .8))
        walk = over(walk, rgb('4b443b'), .7 * np.clip(1 - joint / max(.03, soft * .6), 0, 1) * (1. if near else .25))
        side = whole * np.clip(r / soft + .5, 0, 1) * np.clip((2.6 - r) / soft + .5, 0, 1)
        c = over(c, walk, side * np.clip((.60 - cloud(x, y, 7., 5, 11)) * 6, 0, 1))
        shade *= 1 - .35 * np.exp(-np.abs(r) / .35) * whole
        # what the blast drew over it: rays out from where it struck, black round the holes
        dx, dy = x - STRUCK[0], y - STRUCK[1]
        far, a = np.hypot(dx, dy), np.arctan2(dy, dx)
        ray = cloud(np.cos(a) * 60, np.sin(a) * 60 + far * .02, 9., 5, 12)
        c = over(c, rgb('2a241f'), .78 * np.clip(ray * 2.6 - .95, 0, 1) * np.clip(1.25 - far / 260., 0, 1) ** 1.1)
        c = over(c, rgb('b1a797'), .45 * np.clip(.55 - ray, 0, 1) * 2 * np.clip(1.1 - far / 300., 0, 1))
        for q, wide, _ in HOLES:
            k = np.hypot(x - q[0], y - q[1]) / wide
            near_ = k < 4
            v = cloud(x[near_], y[near_], wide * .5, 5, wide)
            k = k[near_] * (.8 + .4 * v)
            c[near_] = over(c[near_], rgb('1d1916'), .88 * np.clip(1.5 - k, 0, 1) ** .6)
            c[near_] = over(c[near_], rgb('75614c'), .55 * np.exp(-((k - 1.12) / .16) ** 2))
        return c * shade[..., None]
    return paint


def hill_paint(land):
    def paint(x, y, x0, y0, dots):
        x, y = x + x0, y + y0
        z = hills(np.stack([x, y], -1)) + 7 * (cloud(x, y, 38., 5, 50) - .5) * np.clip(hills(np.stack([x, y], -1)) / 40, 0, 1)
        gy, gx = np.gradient(z, 1 / dots)
        steep = np.hypot(gx, gy)
        c = bare(x, y)
        band = cloud(x * .02, z + 6 * cloud(x, y, 120., 3, 51), 11., 4, 52)
        rock = rgb('5d4a3b') * (.62 + .85 * band)[..., None] * (.85 + .3 * cloud(x, y, 14., 4, 53))[..., None]
        c = over(c, rock, np.clip((steep - .30) * 3.2, 0, 1))
        broad = z
        for _ in range(3):                                                    # hollows are dark, backs are pale
            broad = sum(np.roll(broad, s, a) for s in (-6, 0, 6) for a in (0, 1)) / 6
        fold = np.clip((z - broad) / 5., -1, 1)
        c = c * (1 + .55 * np.minimum(fold, 0) + .22 * np.maximum(fold, 0))[..., None]
        scrub = np.clip((cloud(x, y, 5., 3, 54) - .62) * 8, 0, 1) * np.clip(1 - steep * 1.4, 0, 1)
        return over(c, rgb('3d3428'), .55 * scrub)
    return paint


WILD = (-1600., 1600., -740., 1940.)


def pictures(houses, land):
    for name, (x0, x1, y0, y1), dots, paint in (('ground_near', NEAR, 18., city_paint(houses, True)), ('ground_city', (X0, X1, Y0, Y1), 4., city_paint(houses, False)), ('ground_hills', WILD, 1., hill_paint(land))):
        old = remembered(name)
        if not old:
            wide, high, lap = int((x1 - x0) * dots), int((y1 - y0) * dots), 24    # in strips, which need little memory
            whole = np.zeros((high, wide, 3), np.float32)
            for row in range(0, high, 300):
                low, top = max(row - lap, 0), min(row + 300 + lap, high)
                x, y = np.meshgrid((np.arange(wide) + .5) / dots, (np.arange(low, top) + .5) / dots)
                whole[row:row + 300] = paint(x, y, x0, y0, dots)[row - low:row - low + 300]
            old = [picture(name, whole[::-1], quality=80)]
            clock(name)
        PAINTED[name] = dict(colour=old[0], rough=.96)


# ---------------------------------------------------------------------------------------------------------------------
# What is left of the houses.
# ---------------------------------------------------------------------------------------------------------------------

def broken_wall(a, b, tops, thick, material, base, tone, steps=False):
    """A wall between two places on the ground whose top goes up and down."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    along = np.linspace(0, 1, len(tops))
    if steps:                                                                 # it broke along its courses
        along = np.repeat(np.linspace(0, 1, len(tops) + 1), 2)[1:-1]
        along[1:-1] += np.repeat(pick.uniform(-.2, .2, len(tops) - 1), 2) / len(tops)
        tops = np.repeat(base + np.round((np.asarray(tops) - base) / .27) * .27, 2) + pick.uniform(-.10, .10, 2 * len(tops))
    n = len(tops)
    way = (b - a) / np.linalg.norm(b - a)
    side = np.array([way[1], -way[0]]) * thick / 2
    c = a + (b - a) * along[:, None]
    p = np.concatenate([np.c_[c + side, np.full(n, base)], np.c_[c + side, tops], np.c_[c - side, tops], np.c_[c - side, np.full(n, base)]])
    f = [(k * n + i, k * n + i + 1, (k + 1) * n + i + 1, (k + 1) * n + i) for k in range(3) for i in range(n - 1) if k == 1 or along[i + 1] - along[i] > 1e-6] + [(0, n, 2 * n, 3 * n), (n - 1, 4 * n - 1, 3 * n - 1, 2 * n - 1)]
    PARTS.append((p, f, material, 20, tone))


def shell_of(land, at, half, turn, high, near):
    """The four walls of a house that fell in, one corner or side higher than the rest."""
    m = turned(z=turn)[:2, :2]
    at = np.asarray(at, float)
    base = float(land(at[None])[0])
    material = ('brick', 'brick', 'stone', 'brick', 'brick', 'stone', 'stone_pale')[pick.integers(7)]
    corners = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) * np.asarray(half) @ m.T + at
    proud = pick.uniform(0, 2 * math.pi)
    step = .95 if near else 3.4
    tone = pick.uniform(.6, 1.)
    for i in range(4):
        a, b = corners[i], corners[(i + 1) % 4]
        long = np.linalg.norm(b - a)
        n = max(3, int(long / step) + 1)
        c = a + (b - a) * np.linspace(0, 1, n)[:, None]
        q = c - at
        lift = np.clip(.5 + .8 * np.cos(np.arctan2(q[:, 1], q[:, 0]) - proud), 0, 1) ** 1.6
        tops = base + .25 + high * lift * (.75 + .55 * rough(c, 3.2, 3, at[0])) + pick.uniform(-.12, .25, n) * (1 + lift)
        if near:                                                              # windows that lost their heads
            for k in range(2, n - 3, 6):
                if pick.random() < .7:
                    tops[k:k + 2] = np.minimum(tops[k:k + 2], base + pick.uniform(.8, 1.2))
        if pick.random() < .16 and not near:
            continue
        broken_wall(a, b, np.maximum(tops, base + .1), .38, material, base - 1.2, tone, near)
    if near or pick.random() < .35:                                           # a wall inside
        s = pick.uniform(-.4, .4)
        a, b = np.array([(s * half[0], -half[1]), (s * half[0], half[1])]) @ m.T + at
        n = 8 if near else 4
        broken_wall(a, b, base + .2 + high * .45 * np.abs(rough(np.linspace(a, b, n), 4., 3, at[1])) + pick.uniform(0, .3, n), .26, material, base - 1., tone)
    return base, m


def chimney(land, at, high, turn, near):
    z = float(land(np.asarray(at, float)[None])[0])
    with Moved((*at, z), turned(z=turn) @ turned(x=pick.normal(0, 2.4), y=pick.normal(0, 2.4))):
        tone = pick.uniform(.65, 1.)
        cuboid((-.85, -.45, -1.), (.85, .45, 1.9), 'brick', tone)
        jag = np.zeros((8, 3))
        jag[4:, 2] = pick.uniform(-.7, .3, 4)
        whole = pick.random() < .45
        cuboid((-.48, -.36, 1.9), (.48, .36, high), 'brick', tone, None if whole else jag)
        if whole:
            cuboid((-.58, -.46, high - .35), (.58, .46, high - .1), 'stone_pale', tone)
        if near:
            cuboid((-.42, -.48, .15), (.42, -.44, .95), 'char', .3)


def beams(land, at, spread_, count, long):
    """Charred joists that lie across each other."""
    for _ in range(count):
        c = np.asarray(at, float) + pick.normal(0, spread_ * .5, 2)
        z = float(land(c[None])[0])
        way = turned(z=pick.uniform(0, 360)) @ turned(y=-pick.uniform(2, 42)) @ np.array([1., 0, 0])
        h = long * pick.uniform(.5, 1.)
        a = np.array([*c, z + .1]) - way * h * .35
        tube([a, a + way * h], pick.uniform(.07, .12), 'wood_dark' if pick.random() < .5 else 'char', 4)


def wreck(at, turn, material, z, over_, seed):
    """A burnt-out saloon for the front of the picture: rounded wings, arches over the wheels, its cabin gutted."""
    mine = dice(seed + 900)
    with Moved((*at, z), turned(z=turn) @ turned(x=over_ + mine.normal(0, 1.2), y=mine.normal(0, 1.))):
        xs = np.linspace(-2.45, 2.42, 34)
        at_ = lambda pairs: np.interp(xs, *zip(*pairs))
        ends = np.sqrt(np.clip(1 - np.abs(xs / 2.47) ** 7, 0, 1))
        top = at_(((-2.45, .74), (-2.2, .90), (-1.9, .95), (-1.0, .97), (1.0, .97), (1.7, .93), (2.2, .84), (2.42, .72)))
        half = .93 * (.80 + .20 * ends) - .03 * np.exp(-(xs / .8) ** 2)
        sill = np.full(len(xs), .30)
        for w in (-1.5, 1.45):
            sill = np.maximum(sill, .30 + np.sqrt(np.clip(.47 ** 2 - (xs - w) ** 2, 0, 1)) * .82)
        dent = .03 * rough(np.c_[xs * 2, xs * 0 + seed], 1.1, 3, 2.)
        rings = []
        for x, t, h, low, e in zip(xs, top, half, sill, dent):
            up = t - (t - .55) * .12
            side = [(-h * .90, low), (-h * .97, low + .04), (-h + e, .5 * (max(low, .42) + up)), (-h * .985, up - .10), (-h * .93, up - .02), (-h * .80, t), (-h * .55, t + .012)]
            rings.append([(x, a, b) for a, b in side] + [(x, -a, b) for a, b in side[::-1]])
        loft(rings, material, crease=48)
        put([(-1.2, -.70, .986), (.95, -.70, .986), (.95, .70, .986), (-1.2, .70, .986)], [(0, 1, 2, 3)], 'char')
        for s in (-1, 1):                                                     # what is left of the seats
            box((-.15 + .1 * s, s * .38, 1.06), (.07, .24, .14), 'rust_dark', turned(y=-12), .03)
        plan_ = [(-.92, .52, 1.36), (-.70, .58, 1.415), (-.2, .60, 1.445), (.25, .60, 1.43), (.50, .55, 1.385)]
        loft([[(x, -w * u, h + .035 * (1 - u * u) - d) for u, d in ((1, .03), (1, 0), (.8, 0), (.4, 0), (0, 0), (-.4, 0), (-.8, 0), (-1, 0), (-1, .03))] for x, w, h in plan_], material, crease=50)
        for s in (-1, 1):
            for path in ([(-1.42, .74, .95), (-1.15, .64, 1.22), (-.88, .54, 1.37)], [(1.08, .76, .95), (.80, .67, 1.20), (.46, .56, 1.385)], [(-.12, .80, .95), (-.14, .70, 1.25), (-.15, .59, 1.43)]):
                tube(curve([(a, s * b, c) for a, b, c in path], .15), .032, material, 6)
            for x in (-1.5, 1.45):
                flat_ = mine.random() < .6
                with Moved((x, s * .80, .30 if flat_ else .34), turned(x=90)):
                    turned_shaft((0, 0), [(.10, -.10), (.20, -.09), (.24, -.10), (.33, -.085), (.345, 0), (.33, .085), (.24, .10), (.20, .09), (.10, .10)], 16, 'rust_dark' if flat_ else 'rubber', start=True, crease=40)
            with Moved((2.36, s * .62, .66), turned(y=90)):
                turned_shaft((0, 0), [(.10, -.02), (.115, .02), (.10, .05), (.085, .03), (.07, -.01)], 18, 'steel', crease=40)
        for x, w in ((2.47, .42), (-2.50, .44)):
            loft([[(x + .05 * a - .10 * (u * u) * np.sign(x), u * .90, w + b) for a, b in ((-.6, -.07), (.5, -.06), (.9, 0), (.5, .06), (-.6, .07))] for u in np.linspace(-1, 1, 9)], 'steel_dark', crease=50)


def tree(land, at, high):
    """A burnt trunk with the stubs of its boughs."""
    z = float(land(np.asarray(at, float)[None])[0])
    lean = pick.normal(0, .10, 2)
    trunk = lambda t: np.array([at[0] + lean[0] * high * t + .25 * math.sin(t * 5 + at[0]), at[1] + lean[1] * high * t, z - .4 + high * t])
    tube([trunk(t) for t in np.linspace(0, 1, 6)], np.linspace(.26, .05, 6) * high / 8, 'char', 6)
    for k in range(5):
        t = pick.uniform(.35, .92)
        a = pick.uniform(0, 2 * math.pi)
        s = high * (1.05 - t) * pick.uniform(.35, .7)
        o = np.array([math.cos(a), math.sin(a), 0])
        tube([trunk(t), trunk(t) + o * s * .5 + (0, 0, s * .3), trunk(t) + o * s * .8 + (0, 0, s * .8)], [.10 * high / 8, .06 * high / 8, .025], 'char', 4)


def stack(land, at, high, broken):
    """A works chimney."""
    z = float(land(np.asarray(at, float)[None])[0])
    n = 20
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    rings = []
    for t in (0, .12, .121, .5, 1.):
        r = (2.3 if t < .12 else 2.0) - .8 * t
        zz = np.full(n, z - 1 + high * t)
        if t == 1. and broken:
            zz = zz + 5 * rough(np.c_[np.cos(a), np.sin(a)] * 2, 2.4, 3, at[0]) - 2 * np.cos(a + 1)
        rings.append(np.c_[at[0] + r * np.cos(a), at[1] + r * np.sin(a), zz])
    rings.append(rings[-1] * (1, 1, 1) + np.c_[-.35 * np.cos(a), -.35 * np.sin(a), 0 * a])
    rings.append(rings[-1] - (0, 0, 6.))
    loft(rings, 'brick', True, False, crease=34)


def church(land, at, turn):
    """The front of a church: a gable with a tall pointed window and nothing behind it."""
    z = float(land(np.asarray(at, float)[None])[0])
    with Moved((*at, z), turned(z=turn)):
        with On((0, 0, 0), (1, 0, 0), (0, 0, 1)):
            arch_ = lambda w, h0, h1: np.array([(-w, h0), (-w, h1), *[(-w + 2 * w * (1 - math.cos(t)) * 1., h1 + 2 * w * math.sin(t)) for t in np.radians((20, 40, 58))], (0, h1 + 1.74 * w), *[(w - 2 * w * (1 - math.cos(t)), h1 + 2 * w * math.sin(t)) for t in np.radians((58, 40, 20))], (w, h1), (w, h0)])
            outline = np.array([(-8.2, -1.5), (8.2, -1.5), (8.0, 6.1), (7.2, 7.4), (6.0, 7.1), (4.7, 10.6), (3.2, 12.4), (2.6, 14.1), (.7, 16.9), (-.8, 18.3), (-3.6, 13.9), (-6.1, 10.0), (-8.2, 6.9)])
            sheet([outline, arch_(1.7, 5.4, 9.2), arch_(1.25, .1, 2.9)], -.9, 0, 'stone', 20)
            for w, h0, h1, d in ((1.7, 5.4, 9.2, .3), (1.25, .1, 2.9, .4)):
                p = arch_(w + .12, h0, h1)
                tube(np.c_[p, np.full(len(p), .05)], .20, 'stone_pale', 6)
            tube([(0, 5.4, -.4), (0, 11.4, -.4)], .13, 'stone_pale', 6)
            for s in (-1, 1):
                box((s * 5.1, 4., .5), (.55, 5.4, .6), 'stone', chamfer=.08)
                box((s * 5.1, 9.5, .3), (.62, .16, .5), 'stone_pale', chamfer=.05)
        for s, long in ((-1, 9.), (1, 5.)):
            n = 9
            broken_wall((s * 7.7, 1.), (s * 7.7, 1. + long * 2), np.linspace(6.2, .6, n) + pick.uniform(-.9, .9, n), .8, 'stone', -1.5, .9)


def tank(land, at, turn):
    """A water tower that lost two of its legs and lies on its side."""
    z = float(land(np.asarray(at, float)[None])[0])
    with Moved((*at, z + 3.2), turned(z=turn) @ turned(y=68)):
        rim, t = 3.6 * math.sin(math.radians(64)), np.linspace(0, 2 * math.pi, 40, endpoint=False)
        cutout([rim * np.c_[np.cos(t), np.sin(t)]], 0., 0., 'rust_dark', .75, back=False, crease=60, lift=lambda q: 2.5 + 2.1 * np.sqrt(1 - (q ** 2).sum(1) / 3.6 ** 2))
        turned_shaft((0, 0), [*[(3.6 * math.sin(t), 2.5 + 2.1 * math.cos(t)) for t in np.radians((64, 78, 90))], (3.75, 2.44), (3.75, 2.36), (3.6, 2.32), (3.6, 0), (3.6, -2.2), (3.72, -2.26), (3.72, -2.34), *[(3.6 * math.cos(t), -2.4 - 1.9 * math.sin(t)) for t in np.radians((0, 14, 28, 42, 56, 70, 82))], (.5, -7.)], 40, "rust_dark", crease=50)
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            c, s = math.cos(a), math.sin(a)
            tube([(3.5 * c, 3.5 * s, -1.6), (4.0 * c, 4.0 * s, -8 + k), (4.4 * c + (k % 2), 4.4 * s, -13 + 2.5 * k)], .16, 'rust_dark', 6)
        for k in range(3):
            a, b = math.pi / 4 + k * math.pi / 2, math.pi / 4 + (k + 1) * math.pi / 2
            tube([(3.9 * math.cos(a), 3.9 * math.sin(a), -7), (3.9 * math.cos(b), 3.9 * math.sin(b), -7)], .09, 'rust_dark', 5)


def billboard(land, at, turn):
    """A hoarding by the road whose advertisement hangs in rags."""
    z = float(land(np.asarray(at, float)[None])[0])
    w, h = 4.2, 3.15
    with Moved((*at, z), turned(z=turn) @ turned(x=4, y=-3)):
        for x in (-3.2, 0, 3.2):
            tube([(x, .16, -1), (x + .02 * x, .16, 5.7)], .11, 'rust_dark', 6)
            tube([(x, .2, 3.4), (x, 2.6, -.4)], .07, 'rust_dark', 5)
        for k in range(7):                                                    # boards, some gone
            if k in (5,):
                continue
            a, b = -w, w - (2.6 if k == 6 else 0)
            cuboid((a, .02, 2.1 + k * .52), (b, .07, 2.1 + k * .52 + .49), 'wood_dark', pick.uniform(.7, 1.))
        with On((0, 0, 2.05), (1, 0, 0), (0, 0, 1)):
            t = np.linspace(0, 1, 15)
            right = np.c_[w - .3 - 2.6 * ease(.45, 1, t) + .22 * rough(np.c_[t * 9, t * 0], 1.2, 3, 2.), t * h * 1.1]
            loop = np.r_[[(-w, .28), (-w + 1.2, .05), (-w + 2.3, .24)], right, [(-w + 2.4, h * 1.13), (-w, h * 1.12)]]
            cutout([loop], .0, .0, 'hoarding', .4, None, lambda q: np.stack([(q[:, 0] + w) / (2 * w), q[:, 1] / (h * 1.14)], -1), back=False,
                   lift=lambda q: .02 + .35 * np.clip((q[:, 0] - (w - 2.4 + .0 - 1.8 * ease(.45, 1, q[:, 1] / h))) / 1.6, 0, 1) ** 2)
        tube([(-w - .1, -.02, 2.0), (w + .1, -.02, 2.0)], .06, 'rust_dark', 5)


def strewn(land, c, sizes, materials=('stone', 'stone_pale', 'brick', 'stone_dark', 'brick')):
    """Broken pieces at many places at once."""
    if not CHUNKS:
        for i in range(12):
            CHUNKS[i] = shard((1, .75, .5), 700 + i, 3, 0)
    z = land(c)
    for (x, y), s, h in zip(c, sizes, z):
        v, f = CHUNKS[int(pick.integers(12))]
        turn = turned(*pick.uniform(-35, 35, 2), pick.uniform(0, 360))
        PARTS.append((v * s * (1, 1, .6 * pick.uniform(.4, 1.3)) @ turn.T + (x, y, h + s * .08), f, materials[pick.integers(len(materials))], 20, pick.uniform(.7, 1.)))


# ---------------------------------------------------------------------------------------------------------------------

def plan():
    """Decides what stands where: first the land has to know, then the ruins can be set on it."""
    houses, towers = [], []
    HOLES.append((STRUCK, 46., 11.))
    HOLES.extend([(np.array([-128., 214.]), 15., 4.5), (np.array([31., 92.]), 7.5, 2.6), (np.array([196., 120.]), 12., 3.6), (np.array([-250., 420.]), 17., 5.)])
    for bx in range(-5, 5):
        for by in range(-1, 9):
            for ix in range(4):
                for iy in range(3):
                    inset = MAIN if (bx, ix) in ((0, 0), (-1, 3)) else SIDE
                    w, h = (EAST - 2 * SIDE - 5) / 4, (NORTH - 2 * SIDE - 5) / 3
                    c = np.array([bx * EAST + SIDE + 2.5 + w * (ix + .5) + (3 if (bx, ix) == (0, 0) else -3 if (bx, ix) == (-1, 3) else 0), by * NORTH + SIDE + 2.5 + h * (iy + .5)])
                    g = gone(c)
                    if any(np.hypot(*(c - q)) < r * 1.35 + 4 for q, r, _ in HOLES):
                        continue
                    close = NEAR[0] < c[0] < NEAR[1] and NEAR[2] < c[1] < NEAR[3]
                    half = (w / 2 * pick.uniform(.66, .9), h / 2 * pick.uniform(.66, .92))
                    HEAPS.append((c + pick.normal(0, 2, 2), (half[0] * pick.uniform(1., 1.6), half[1] * pick.uniform(1., 1.6)), pick.uniform(.6, 2.7) * (1.15 - g * .75)))
                    if pick.random() < .9 - g * .45:
                        houses.append((c, half, pick.normal(0, 1.5), g, close))
    return houses, towers


STANDING = [((-30., 71.), (9., 11.), 6, 2., ((14, .55, .1), ((7, -9, 13), (8, 8, 6))), 'stone', 1), ((38., 152.), (11., 9.), 5, -2., ((10, -.5, .2), ((-9, -7, 11), (7, 8, 5))), 'brick', 1),
            ((-106., 141.), (12., 11.), 9, 3., ((24, .6, .2), ((8, -9, 20), (9, 9, 7))), 'stone', 1), ((-196., 270.), (12., 13.), 8, -4., ((19, -.6, .1), ((-9, -8, 17), (8, 9, 6))), 'stone_pale', 1),
            ((128., 70.), (13., 10.), 7, 2., ((19, -.4, .2), ((-10, -8, 15), (9, 9, 6))), 'stone', 1), ((262., 235.), (13., 13.), 10, 5., ((27, .5, .1), ((-10, -9, 22), (10, 10, 8))), 'stone', 2),
            ((-300., 150.), (14., 12.), 8, 1., ((20, -.5, 0), ()), 'brick', 2), ((-330., 470.), (13., 13.), 9, 8., ((22, .5, .2), ()), 'stone', 2), ((330., 440.), (14., 12.), 7, -6., ((16, .5, -.2), ()), 'stone_dark', 2),
            ((-58., 516.), (12., 12.), 6, 3., ((13, -.6, .1), ()), 'stone', 2), ((205., 20.), (12., 12.), 6, 0., ((14, .5, .2), ()), 'brick', 2)]


def main():
    image = bpy.data.images.load(os.path.join(REELS, 'vault_ad-1.jpg'))
    q = np.zeros(image.size[0] * image.size[1] * 4, np.float32)
    image.pixels.foreach_get(q)
    q = q.reshape(image.size[1], image.size[0], 4)[::-1, :, :3].astype(float)
    y, x = np.mgrid[0:q.shape[0], 0:q.shape[1]] / 120.
    p = np.stack([x, y], -1)
    fade = np.clip(.45 + .5 * rough(p, 3., 5, 1.), 0, 1)[..., None]
    q = q * (1 - .55 * fade) + (np.array((.62, .56, .46)) * (.8 + .2 * rough(p, .3, 3, 2.))[..., None]) * .55 * fade
    q *= (1 - .55 * np.clip(rough(p * (1, .12), .6, 4, 3.) * 1.6 - .1, 0, 1))[..., None]
    PAINTED['hoarding'] = dict(colour=picture('hoarding', q, quality=84), rough=.95)
    bpy.data.images.remove(image)
    houses, _ = plan()
    for (at, half, *_rest) in STANDING:
        HEAPS.extend([(np.array(at) + (0, -half[1]), (half[0] * 1.5, 7.), 4.), (np.array(at) + (half[0] * np.sign(at[0]) * -1, 0), (7., half[1] * 1.3), 3.6)])
        houses = [h for h in houses if abs(h[0][0] - at[0]) > half[0] + 7 or abs(h[0][1] - at[1]) > half[1] + 6]
    CHURCH, STACKS, TANK, BOARD = (-22., 112.), ((158., 208.), (170., 214.), (-232., 330.)), (24., 60.), (13.2, 36.)
    for c, r in ((CHURCH, 12), (TANK, 9), (BOARD, 6), *[(s, 6) for s in STACKS]):
        houses = [h for h in houses if math.hypot(h[0][0] - c[0], h[0][1] - c[1]) > r]
    land = Land()
    for at, half, storeys, turn, (cut, hole), kind, level in STANDING:
        tower((*at, float(land(np.array([at]))[0]) * .3), half, storeys, bites([cut], [hole] if hole else [], 3., 8., at[0]), turn, material=kind, level=level, bay=3.6 if level == 1 else 5.)
    church(land, CHURCH, 24.)
    for i, s in enumerate(STACKS):
        stack(land, s, (38, 17, 30)[i], i != 0)
    tank(land, TANK, 205.)
    cost('what stands', 0)
    mark = len(PARTS)
    for c, half, turn, g, close in houses:
        shell_of(land, c, half, turn, pick.uniform(.7, 5.2) * (1.1 - g * .95) * (1.15 if close else 1.), close)
        if pick.random() < .38 - g * .2:
            chimney(land, c + pick.uniform(-.6, .6, 2) * half, pick.uniform(4.5, 8.5) * (1.1 - .5 * g), turn + pick.choice((0, 90)), close)
        if close or pick.random() < .35:
            beams(land, c, max(half), 8 if close else 2, 5.)
    cost('houses', mark)
    keep('ruins', reach=5., narrow=.3)
    # the main road and what stands on it
    for i in range(32):
        y = 6 + i * 8.2 + pick.uniform(-2.5, 2.5)
        x = pick.choice((-1, 1)) * pick.uniform(2.2, 6.2)
        paint_ = ('rust_dark', 'steel_dark', 'rust_dark', 'lorry_grey', 'rust_dark', 'rust_dark', 'tin')[pick.integers(7)]
        z = float(land(np.array([[x, y]]))[0]) - .03
        if i < 8:
            wreck((x, y), 90 + pick.normal(0, 30) + 180 * (x < 0), paint_, z + (1.42 if i == 5 else 0), 180. if i == 5 else 0., i + 40)
        else:
            car((x, y), 90 + pick.normal(0, 30), paint_, z, 0., i + 40)
    for i in range(14):
        y = -14 + i * 21 + pick.uniform(-2, 2)
        for s in (-1, 1):
            if pick.random() < .8:
                x = s * (MAIN + 1.)
                lean = np.array([pick.normal(4, 6), pick.normal(-2, 7)]) if pick.random() < .75 else np.array([pick.uniform(68, 84), pick.normal(0, 8)])
                if s < 0:
                    pole((x, y), 8.6, lean, float(land(np.array([[x, y]]))[0]))
                elif i % 2:
                    street_lamp((x, y), 180 + pick.normal(0, 10), pick.uniform(0, 1.), float(land(np.array([[x, y]]))[0]))
    for i in range(34):
        c = np.array([pick.uniform(-150, 150), pick.uniform(-30, 260)])
        if road(c) > 1.5 and road(c) < 7 and gone(c) < .7:
            tree(land, c, pick.uniform(4, 9))
    billboard(land, BOARD, -16.)
    for y in np.arange(-40, 150, 6.):                                         # what is left of the line down the middle
        if pick.random() < .72:
            q = np.array([(-.09, y), (.09, y), (.09, y + 2.8), (-.09, y + 2.8)])
            put(np.c_[q, land(q) + .035], [(0, 1, 2, 3)], 'ad_cream')
    for s in (-1, 1):                                                         # kerbstones, here and there knocked out
        for y in np.arange(NEAR[2], NEAR[3], 1.6):
            if road(np.array([s * (MAIN + 40.), y])) > -.2 and pick.random() < .84:
                x = s * (MAIN + .02) + pick.normal(0, .02)
                z = float(land(np.array([[s * (MAIN - .3), y + .8]]))[0])
                cuboid((x - .11, y + .02, z - .3), (x + .11, y + 1.58, z + pick.uniform(.12, .17)), 'stone_pale', pick.uniform(.7, 1.))
    cost('street', 0)
    keep('street', reach=2.5, narrow=.06)
    c, s = [], []
    for (at, r, h) in HEAPS:
        close = NEAR[0] < at[0] < NEAR[1] and NEAR[2] < at[1] < NEAR[3]
        n = 15 if close else 1
        c.append(np.asarray(at) + pick.normal(0, .55, (n, 2)) * max(r) * 1.1)
        s.append((1.1 if close else 1.7) * pick.uniform(.25, 1., n) ** 1.7)
    c.append(np.c_[pick.uniform(-16, 16, 440), pick.uniform(-38, 120, 440)])
    s.append(np.where(np.abs(c[-1][:, 0]) < MAIN - 1.5, .16, .5) * pick.uniform(.25, 1., 440) ** 1.5)
    c.append(np.c_[pick.normal(0, 7, 420), pick.uniform(-34, 34, 420)])
    s.append(pick.uniform(.02, .11, 420))
    strewn(land, np.concatenate(c), np.concatenate(s))
    cost('debris', 0)
    keep('rubble', reach=2., narrow=.1)
    pictures(houses, land)
    ex = [k * EAST + s * SIDE for k in range(-5, 6) if k for s in (-1, 1)] + [-MAIN, MAIN]
    ey = [k * NORTH + s * SIDE for k in range(-1, 10) for s in (-1, 1)]
    ground(land, lines(NEAR[0], NEAR[1], 1.7, ex), lines(NEAR[2], NEAR[3], 1.7, ey), 'ground_near', NEAR)
    ground(land, lines(X0, X1, 6.6, [*ex, NEAR[0], NEAR[1]]), lines(Y0, Y1, 6.6, [*ey, NEAR[2], NEAR[3]]), 'ground_city', (X0, X1, Y0, Y1), skip=NEAR)
    keep('ground', reach=7., narrow=.4)
    ys = np.r_[lines(-700, Y0, 40., []), lines(Y0, Y1, 26., [])[1:], lines(Y1, 1240, 13., [])[1:], lines(1240, 1900, 44., [])[1:]]
    ground(land, lines(-1560, 1560, 16., [X0, X1]), ys, 'ground_hills', WILD, skip=(X0, X1, Y0, Y1), hem=14.)
    keep('hills', reach=60., narrow=2.)

    def weather(corners, n, kind, shade, worn, light, node):
        streak = ruinkit.noise3(corners * (1, 1, .3) + 9, 13.) * .6 + ruinkit.noise3(corners + 70, 42.) * .6
        lie = np.isin(node, ('ground',))[:, None]
        high = (node == 'hills')[:, None]
        soot = np.where(lie, .62, .42) * np.clip(streak * 1.7, 0, 1)
        folds = .55 * np.clip(-ruinkit.noise3(corners * (1, .6, .25) + 5, 70.) * 1.8, 0, 1) + .25 * np.clip(ruinkit.noise3(corners * (1, 1, .2), 22.), 0, 1)
        return shade * (1 - np.where(high, folds, soot)), worn
    finish(TITLE, weather=weather, rays=24)
    hd = (1920, 1080)
    shoot(TITLE, {'above': ((-70, 95, 95), (10, 0, -190), 42, hd), 'high': ((60, 210, 240), (20, 0, -260), 40, hd), 'road': ((1.2, 1.75, 8), (2.5, 6.5, -80), 42, hd), 'low': ((-4.6, 1.1, -26), (3., 4.5, -80), 40, hd),
                  'side': ((44, 14, 6), (-24, 3, -90), 45, hd), 'hills': ((0, 40, 20), (-160, 55, -900), 38, hd), 'drift': ((90, 60, 40), (-60, 5, -170), 40, hd)},
          [], (.60, .62, .66), .75, .1, 24, ((-3.2, 1.9, -1.2), 3.6, (1., .86, .70)), haze=HAZE)


REELS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'runtime', 'assets', 'classic', 'films', 'reels')
HAZE = None
main()
