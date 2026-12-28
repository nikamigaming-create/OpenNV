"""The hotels of the drowned beach. Each is drawn for itself: round corners, brows over the windows, fins with names, stepped tops.

Metres, the water at 0. A house stands round its own middle; HOTELS says where each belongs.
"""
import numpy as np

from kit.building import Build, turn
from kit.surfaces import MATERIALS
from street import chair, lettering, machine, stairhouse

DEEP, FLOOR = -14., 3.4


# ---- outlines, against the clock as seen from above ----

def box(wide, deep, round_=(0, 0, 0, 0)):
    """A block whose corners (south-west, south-east, north-east, north-west) may be round with these radii."""
    x, y, line = wide / 2, deep / 2, []
    for k, ((cx, cy), r) in enumerate(zip(((-x, -y), (x, -y), (x, y), (-x, y)), round_)):
        if not r: line.append((cx, cy)); continue
        middle = cx - np.sign(cx) * r, cy - np.sign(cy) * r
        for a in np.radians(np.linspace(180 + 90 * k, 270 + 90 * k, max(4, int(r * 2.2)))): line.append((middle[0] + r * np.cos(a), middle[1] + r * np.sin(a)))
    return np.array(line)


class Front:
    """The walls all round a house. A place on them is (metres along the outline, height, metres before the wall)."""

    def __init__(self, b, line, paint, trim, chance, grain=1.7):
        self.b, self.line, self.paint, self.trim, self.chance, self.grain = b, np.asarray(line, float), paint, trim, chance, grain
        way = np.roll(self.line, -1, 0) - self.line
        long = np.linalg.norm(way, axis=1)
        out = np.stack([way[:, 1], -way[:, 0]], 1) / long[:, None]
        before = np.roll(out, 1, 0)
        self.mitre = (out + before) / (1 + (out * before).sum(1, keepdims=True))
        self.ends = np.r_[0, np.cumsum(long)]
        self.long, self.luck, self.pile = self.ends[-1], chance.uniform(0, 1, 2), {}
        self.stains = chance.uniform(0, 6, 4)

    def at(self, s, z, out=0.):
        s = np.clip(s, 0, self.long - 1e-9)
        k = np.searchsorted(self.ends, s, 'right') - 1
        t, m = (s - self.ends[k]) / (self.ends[k + 1] - self.ends[k]), (k + 1) % len(self.line)
        a, c = self.line[k] + self.mitre[k] * out, self.line[m] + self.mitre[m] * out
        return np.array((*(a + (c - a) * t), z))

    def side(self, name):
        """From where to where a straight side runs: s, e, n or w."""
        axis, sign = {'s': (1, -1), 'e': (0, 1), 'n': (1, 1), 'w': (0, -1)}[name]
        far = (self.line[:, axis] * sign).max()
        for k in range(len(self.line)):
            a, c = self.line[k], self.line[(k + 1) % len(self.line)]
            if min(a[axis] * sign, c[axis] * sign) > far - .01 and np.linalg.norm(c - a) > 2: return self.ends[k], self.ends[k + 1]
        raise ValueError(f'No straight side {name}')

    def steps(self, s0, s1): return [s0, *(e for e in self.ends if s0 + .01 < e < s1 - .01), s1]

    def dirt(self, s, z, high):
        """Broad stains that no picture repeats, dark runs below the roof, and black where the sea stands."""
        p, q, r, t = self.stains
        broad = .5 + .25 * np.sin(s * .37 + p + 1.3 * np.sin(z * .31 + q)) + .25 * np.sin(z * .43 + r + 1.7 * np.sin(s * .17 + t))
        return (.62 + .42 * broad) * (.50 + .50 * np.clip((z - .3) / 2.6, 0, 1)) * (.78 + .22 * np.clip((high - z) / 1.6, 0, 1))

    def quad(self, material, corners, shade=1., uv=None):
        if uv is None:
            corners = np.asarray(corners, float)
            uv = np.zeros((4, 2))
            uv[1:3, 0], uv[2:, 1] = np.linalg.norm(corners[1] - corners[0]), -np.linalg.norm(corners[3] - corners[0])
            uv = uv / MATERIALS[material][1] + self.chance.uniform(0, 1, 2)
        self.pile.setdefault(material, []).append((corners, np.broadcast_to(shade, 4), uv))

    def flat(self, material, s0, s1, z0, z1, out=0., shade=1.):
        """A piece of a surface that runs along the wall."""
        for a, c in zip(self.steps(s0, s1), self.steps(s0, s1)[1:]): self.quad(material, [self.at(a, z0, out), self.at(c, z0, out), self.at(c, z1, out), self.at(a, z1, out)], shade)

    def band(self, material, s0, s1, z, thick, out, shade=1.):
        """A ledge that runs along the wall, round corners too."""
        steps, whole = self.steps(s0, s1), s1 - s0 > self.long - .01
        for a, c in zip(steps, steps[1:]):
            p = lambda s, h, o: self.at(s, z + h, o)
            self.quad(material, [p(a, 0, out), p(c, 0, out), p(c, thick, out), p(a, thick, out)], shade)
            self.quad(material, [p(a, thick, out), p(c, thick, out), p(c, thick, -.02), p(a, thick, -.02)], shade)
            self.quad(material, [p(a, 0, -.02), p(c, 0, -.02), p(c, 0, out), p(a, 0, out)], shade * .45)
        if not whole:
            for s, back in ((s0, False), (s1, True)):
                corners = [self.at(s, z, -.02), self.at(s, z, out), self.at(s, z + thick, out), self.at(s, z + thick, -.02)]
                self.quad(material, corners[::-1] if back else corners, shade * .8)

    def wall(self, low, high, openings, gone=()):
        """Everything between two heights, with holes for ``openings``: (from, to, bottom, top). ``gone``: pieces that have fallen out."""
        holes = [*openings, *gone]
        xs = np.unique(np.round([*self.ends, *(v for o in holes for v in o[:2]), *np.arange(0, self.long, 4.)], 4))
        zs = np.unique(np.round([low, high, *(v for v in (0., 1.2, high - 1.) if low < v < high), *(v for o in holes for v in o[2:])], 4))
        metres = MATERIALS[self.paint][1] * self.grain
        for x0, x1 in zip(xs, xs[1:]):
            here = [o for o in holes if o[0] < x1 - .001 and x0 + .001 < o[1]]
            for z0, z1 in zip(zs, zs[1:]):
                if any(o[2] < z1 - .001 and z0 + .001 < o[3] for o in here): continue
                p = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
                self.quad(self.paint, [self.at(s if s < x1 or x1 < self.long else self.long, z) for s, z in p], [self.dirt(s, z, high) for s, z in p], np.array([(s, -z) for s, z in p]) / metres + self.luck)

    def scars(self, low, high, holes, many=None):
        """Plaster that has come off: ragged places of every size between the windows. None is drawn on the picture of the paint, which repeats."""
        chance, holes = self.chance, np.array(holes).reshape(-1, 4)
        for _ in range(many or int(self.long * (high - low) / 26)):
            s, z = chance.uniform(.2, self.long - .2), chance.uniform(low + .3, high - .9)
            gap = np.hypot(np.maximum(0, np.maximum(holes[:, 0] - s, s - holes[:, 1])), np.maximum(0, np.maximum(holes[:, 2] - z, z - holes[:, 3]))).min() if len(holes) else 3.
            size = min(gap - .08, chance.uniform(.3, 2.4), s, self.long - s)
            if size < .22: continue
            a = np.linspace(0, 2 * np.pi, 17)[:-1]
            r = size * (.72 + .13 * np.sin(2 * a + chance.uniform(0, 6)) + .10 * np.sin(5 * a + chance.uniform(0, 6)) + chance.uniform(-.09, .05, 16))
            rim = np.c_[s + r * np.cos(a), np.clip(z + r * np.sin(a) * chance.uniform(.8, 1.), low, high)]
            for (p, q), (u, v) in zip(rim, np.roll(rim, -1, 0)):
                self.quad(self.paint, [self.at(s, z, .008), self.at(p, q, .018), self.at(u, v, .018), self.at(s, z, .008)], .62, np.zeros((4, 2)) + self.luck)
                inner = lambda x, y: (s + (x - s) * .955, z + (y - z) * .955)
                p, q, u, v = *inner(p, q), *inner(u, v)
                self.quad('concrete', [self.at(s, z, .024), self.at(p, q, .024), self.at(u, v, .024), self.at(s, z, .024)], [self.dirt(*w, high) * .95 for w in ((s, z), (p, q), (u, v), (s, z))], np.array(((s, -z), (p, -q), (u, -v), (s, -z))) / 5.)

    def drowned(self):
        """Below the sea: it grows darker until nothing is left to see. On top a ragged beard of weed, higher where the wall is rough."""
        steps = np.unique(np.r_[self.ends, np.arange(0, self.long, .4)])
        top = .22 + .20 * np.sin(steps * 1.9 + self.stains[0]) * np.sin(steps * .61 + self.stains[1]) + .07 * np.sin(steps * 4.7 + self.stains[2]) + self.chance.uniform(-.05, .06, len(steps)) + .75 * self.chance.random(len(steps)) ** 7 * (np.sin(steps * .43 + self.stains[3]) > -.2)
        top[-1] = top[0]
        for a, c, h, g in zip(steps, steps[1:], top, top[1:]):
            self.quad('slime', [self.at(a, -1.2, .03), self.at(c, -1.2, .03), self.at(c, g, .03), self.at(a, h, .03)], (.5, .5, .9, .9))
            for z0, z1, dark, light in ((-3.5, -1.2, .34, .5), (DEEP, -3.5, .2, .34)): self.quad('slime', [self.at(a, z0, .03), self.at(c, z0, .03), self.at(c, z1, .03), self.at(a, z1, .03)], (dark, dark, light, light))

    def window(self, o, kind, frame=None, deep=.24, panes=2, sill=True):
        """One hole with what time has left in it."""
        s0, s1, z0, z1 = o
        frame, chance = frame or self.trim, self.chance
        for s, back in ((s0, True), (s1, False)):
            corners = [self.at(s, z0), self.at(s, z0, -deep), self.at(s, z1, -deep), self.at(s, z1)]
            self.quad('concrete', corners[::-1] if back else corners, .55)
        for a, c in zip(self.steps(s0, s1), self.steps(s0, s1)[1:]):
            self.quad('concrete', [self.at(a, z0), self.at(c, z0), self.at(c, z0, -deep), self.at(a, z0, -deep)], .75), self.quad('concrete', [self.at(a, z1, -deep), self.at(c, z1, -deep), self.at(c, z1), self.at(a, z1)], .35)
        wide, high = s1 - s0, z1 - z0
        if kind == 'lit':
            k = chance.integers(4)
            cuts = self.steps(s0, s1)
            for a, c in zip(cuts, cuts[1:]):
                u0, u1, v0 = k % 2 * .5 + .5 * (a - s0) / wide, k % 2 * .5 + .5 * (c - s0) / wide, k // 2 * .5
                self.quad('rooms', [self.at(a, z0, -deep), self.at(c, z0, -deep), self.at(c, z1, -deep), self.at(a, z1, -deep)], 1., np.array([(u0, v0 + .497), (u1, v0 + .497), (u1, v0 + .003), (u0, v0 + .003)]))
        elif kind in ('glass', 'curtain'): self.flat('glass', s0, s1, z0, z1, -deep, chance.uniform(.6, 1.5))
        else: self.flat('rubber', s0, s1, z0, z1, -deep, .22)
        if kind == 'curtain':                                              # a rag of a curtain on one side
            cut, left = chance.uniform(.25, .55) * wide, chance.random() < .5
            a, c = (s0, s0 + cut) if left else (s1 - cut, s1)
            self.quad('awning', [self.at(a, z0 + chance.uniform(0, .5) * high, -deep + .03), self.at(c, z0 + chance.uniform(0, .5) * high, -deep + .03), self.at(c, z1, -deep + .03), self.at(a, z1, -deep + .03)], .5)
        if kind == 'broken':                                               # teeth of glass along the frame
            for n in range(5):
                a = s0 + wide * (n + chance.uniform(0, .5)) / 5
                c, h = min(a + wide * .22, s1), chance.uniform(.1, .5) * high
                up = chance.random() < .55
                p = [self.at(a, z0, -.12), self.at(c, z0, -.12), self.at(a + (c - a) * chance.random(), z0 + h, -.12)] if up else [self.at(c, z1, -.12), self.at(a, z1, -.12), self.at(a + (c - a) * chance.random(), z1 - h, -.12)]
                self.quad('glass', [*p, p[2]], 1.2)
        if kind == 'boards':
            for n in range(chance.integers(2, 5)):
                z, tilt = z0 + high * chance.uniform(.08, .85), chance.uniform(-.2, .2)
                self.quad('planks', [self.at(s0 - .12, z, .03), self.at(s1 + .12, z + tilt, .03), self.at(s1 + .12, z + tilt + .2, .03), self.at(s0 - .12, z + .2, .03)], chance.uniform(.6, 1.))
        elif kind != 'gone':
            bar = lambda a, c, low, top: self.flat(frame, a, c, low, top, -.10, .8)
            for n in range(panes + 1):
                s = s0 + (wide - .06) * n / panes
                bar(s, s + .06, z0, z1)
            for z in (z0, z0 + high * .64, z1 - .06): bar(s0, s1, z, z + .06)
        if sill: self.band('concrete', s0 - .1, s1 + .1, z0 - .11, .10, .12)

    def puddles(self, material, rim, hub, steps=9):
        """A roof in rings, so that dark places of any size can lie on it, never twice the same: the picture of tar repeats, they do not."""
        rim = np.array([p + (q - p) * t for p, q in zip(rim, np.roll(rim, -1, 0)) for t in np.arange(0, 1, 1 / max(1, np.ceil(np.linalg.norm(q - p) / 1.6)))])
        rings = hub + (rim - hub) * np.linspace(0, 1, steps + 1)[:, None, None]
        turns = self.chance.uniform(0, 6.3, (5, 3))
        waves = sum(np.sin(rings[..., 0] * (.35 + .27 * n) + a) * np.sin(rings[..., 1] * (.42 + .23 * n) + c) + .4 * np.sin((rings[..., 0] - rings[..., 1]) * (.5 + .3 * n) + e) for n, (a, c, e) in enumerate(turns)) / 3
        shade = np.clip(.80 + .28 * waves, .42, 1.)
        near, far = rings[:-1], rings[1:]
        turned = lambda grid: np.roll(grid, -1, 1)
        self.b.faces(material, np.stack([near, far, turned(far), turned(near)], 2).reshape(-1, 4, 3)[len(rim):], np.stack([shade[:-1], shade[1:], turned(shade[1:]), turned(shade[:-1])], 2).reshape(-1, 4)[len(rim):])
        self.b.faces(material, np.stack([near[0], far[0], turned(far)[0]], 1), np.stack([shade[0], shade[1], turned(shade)[1]], 1))

    def roof(self, z, high=.8, material='tar', gaps=()):
        """A floor of tar behind a low wall. ``gaps``: from where to where along the outline that wall is gone."""
        middle = self.line.mean(0)
        inner = [self.at(s, z, -.25) for s in self.ends[:-1]]
        self.puddles(material, np.array(inner), np.array((*middle, z)))
        cuts = np.unique([*self.ends, *(v for g in gaps for v in g)])
        for a, c in zip(cuts, cuts[1:]):
            if any(g[0] <= a and c <= g[1] for g in gaps): continue
            self.quad(self.paint, [self.at(a, z, .0), self.at(c, z, .0), self.at(c, z + high, .0), self.at(a, z + high, .0)], .95) if gaps else None
            self.quad(self.paint, [self.at(c, z, -.25), self.at(a, z, -.25), self.at(a, z + high, -.25), self.at(c, z + high, -.25)], .7)
            self.quad('concrete', [self.at(a, z + high, .05), self.at(c, z + high, .05), self.at(c, z + high, -.30), self.at(a, z + high, -.30)], .95)
        if not gaps: self.band('concrete', 0, self.long, z + high - .10, .10, .05)

    def done(self):
        for material, rows in self.pile.items():
            corners, shade, uv = (np.array(v) for v in zip(*rows))
            n = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            many = np.arange(len(corners))[:, None, None] * 4
            self.b.points(material, corners.reshape(-1, 3), np.repeat(n, 4, 0), uv.reshape(-1, 2), (many + np.array(((0, 1, 2), (0, 2, 3)))).reshape(-1, 3), shade.reshape(-1))
        self.pile = {}


# ---- the rhythm of the windows ----

def row(s0, s1, wide, gap, edge=1.2):
    """Windows in one row, evenly between two places."""
    many = int((s1 - s0 - 2 * edge + gap) // (wide + gap))
    start = (s0 + s1 - many * (wide + gap) + gap) / 2
    return [(start + n * (wide + gap), start + n * (wide + gap) + wide) for n in range(max(many, 0))]


FATES, ODDS = ('glass', 'broken', 'boards', 'curtain', 'gone'), (.46, .20, .10, .14, .10)


class House:
    """One hotel while it is built: tiers of walls, and what sticks out of them."""

    def __init__(self, seed, paint, trim, grain=1.7):
        self.b, self.chance, self.paint, self.trim, self.grain = Build(seed), np.random.default_rng(seed), paint, trim, grain

    def tier(self, line, low, high, holes, lit=(), gone=(), panes=2, frame=None):
        """Walls round ``line`` from ``low`` to ``high``. ``holes``: windows, those with a number in ``lit`` have a light in them."""
        front = Front(self.b, line, self.paint, self.trim, self.chance, self.grain)
        whole = [h for h in holes if not any(h[0] < g[1] and g[0] < h[1] and h[2] < g[3] and g[2] < h[3] for g in gone)]
        front.wall(max(low, 0), high, whole, gone), front.scars(max(low, 0), high, [*holes, *gone])
        if low <= 0: front.drowned()
        for n, hole in enumerate(whole): front.window(hole, 'lit' if n in lit else self.chance.choice(FATES, p=ODDS), frame, panes=panes)
        self.b.solids += [solid(front.line, DEEP if low <= 0 else low, high)]
        return front

    def fin(self, at, way, wide, deep, low, high, name='', steps=2, size=1.1):
        """A tower that carries the name from top to bottom, with shoulders that step back from it."""
        part = Build(5)
        for n in range(steps): part.box(self.trim if n % 2 else self.paint, (-wide / 2 - .5 * (n + 1), -deep * .55 + .12 * n, low), (wide / 2 + .5 * (n + 1), deep * .4, high - 1.7 * (n + 1)), .05, .85)
        part.box(self.paint, (-wide / 2, -deep, low), (wide / 2, deep * .4, high), .06)
        for x in (-wide / 2 - .05, wide / 2 - .05): part.box(self.trim, (x, -deep - .06, low + .4), (x + .10, -deep + .02, high - .3), .02)
        part.box('concrete', (-wide / 2 + .3, -deep + .3, high - .1), (wide / 2 - .3, deep * .4 - .25, high + .6), .02, .5)
        for n in range(3): part.box(self.trim, (-wide / 2 - .08, -deep - .08, high + .12 + .22 * n), (wide / 2 + .08, deep * .4 + .05, high + .22 + .22 * n), .02)
        for n, letter in enumerate(name):
            z = high - 1.0 - (n + 1) * size * 1.28
            hang = self.chance.choice((-17, 15)) if self.chance.random() < .16 else self.chance.normal(0, 1.5)
            for _, line in lettering(letter, size):
                p = np.c_[line[:, 0], np.full(len(line), -.09), line[:, 1] - size / 2] @ turn('y', hang).T + (0, -deep - .05, z + size / 2)
                part.rod('rust', p, .075, 6), part.rod('glass', p - (0, .09, 0), .022, 5)
        self.b.add(part, (*at, 0), turn('z', way))
        self.b.solids.append(solid((box(wide, deep * 1.4) + (0, -deep * .3)) @ turn('z', way)[:2, :2].T + at, low, high))

    def balcony(self, front, s0, s1, z, out=1.35):
        """A slab with a rail of three pipes. Some rails hang."""
        front.band(self.paint, s0, s1, z, .18, out)
        ends = front.steps(s0, s1)
        fallen = self.chance.random() < .22
        for h in (.38, .68, .98):
            line = [front.at(s0 + .05, z + .18 + h, .05), *(front.at(s, z + .18 + h, out - .08) for s in (s0 + .06, *ends[1:-1], s1 - .06)), front.at(s1 - .05, z + .18 + h, .05)]
            if fallen: line = [p - (0, 0, 1.1 * h * n / len(line)) for n, p in enumerate(line)]
            self.b.rod(self.trim, line, .028, 5, .8)
        for s in np.linspace(s0 + .06, s1 - .06, 4): self.b.rod(self.trim, [front.at(s, z + .16, out - .08), front.at(s, z + 1.1, out - .08)], .024, 5, .8)

    def junk(self, z, *spots):
        """What stands on a roof: (what, x, y, turn)."""
        for what, x, y, way in spots: {'machine': lambda: machine(self.b, (x, y, z), way, 1.3), 'stairs': lambda: stairhouse(self.b, x - 1.9, y - 1.7, x + 1.9, y + 1.7, z, 2.6, self.paint, 's'), 'tank': lambda: tank(self.b, (x, y, z)),
                                       'mast': lambda: mast(self.b, (x, y, z), way), 'light': lambda: skylight(self.b, (x, y, z), way), 'vent': lambda: vent(self.b, (x, y, z)), 'chair': lambda: chair(self.b, (x, y, z), way, False)}[what]()


def solid(line, low, high):
    """What stops people and boats, as a hull of an outline."""
    line = np.asarray(line, float)[:: max(1, len(line) // 10)]
    k = len(line)
    points = np.r_[np.c_[line, np.full(k, low)], np.c_[line, np.full(k, high)]]
    return points, np.array([f for n in range(k) for f in ((n, (n + 1) % k, n + k), ((n + 1) % k, (n + 1) % k + k, n + k))] + [(k, k + n, k + n + 1) for n in range(1, k - 1)])


def tank(b, at):
    x, y, z = at
    for p in (-1, 1):
        for q in (-1, 1): b.rod('red', [(x + p * 1.2, y + q * 1.2, z), (x + p, y + q, z + 2.6)], .06, 6)
        b.rod('red', [(x + p * 1.15, y - 1.15, z + .4), (x + p, y + 1, z + 2.4)], .025, 5), b.rod('red', [(x - 1.15, y + p * 1.15, z + .4), (x + 1, y + p, z + 2.4)], .025, 5)
    b.turned('planks', [(0, 2.6), (1.5, 2.6), (1.55, 3.7), (1.5, 4.9)], at, sides=22), b.turned('rust', [(1.5, 4.9), (1.68, 4.9), (.9, 5.5), (0, 5.8)], at, sides=22)
    for h in (2.8, 3.4, 4.1, 4.7): b.rod('rust', [(x + 1.55 * np.cos(a), y + 1.55 * np.sin(a), z + h) for a in np.linspace(0, 2 * np.pi, 23)[:-1]], .016, 5, closed=True)


def mast(b, at, high):
    top = np.add(at, (.3, .1, high))
    b.rod('steel', [at, top], np.array((.09, .03)), 6)
    for part, long in ((.95, .9), (.85, 1.3), (.72, 1.7)): b.rod('steel', [np.add(at, (.3 * part - long / 2, .1 * part, high * part)), np.add(at, (.3 * part + long / 2, .1 * part, high * part))], .02, 5)
    for a in (.4, 2.5, 4.6): b.rod('rubber', [np.add(at, (.21, .07, high * .7)), np.add(at, (np.cos(a) * high * .3, np.sin(a) * high * .3, 0))], .012, 4)


def skylight(b, at, way):
    part = Build(6)
    part.box('concrete', (-1.6, -1.1, 0), (1.6, 1.1, .35), .03)
    for s in (-1, 1): part.faces('glass', [(-1.5, s * 1., .35), (1.5, s * 1., .35), (1.5, 0, 1.05), (-1.5, 0, 1.05)][::s], .9)
    for x in np.linspace(-1.5, 1.5, 6): part.rod('rust', [(x, -1., .36), (x, 0, 1.07), (x, 1., .36)], .03, 5)
    b.add(part, at, turn('z', way))


def vent(b, at): b.turned('rust', [(.22, 0), (.22, .9), (.42, .95), (.42, 1.1), (.1, 1.35), (0, 1.36)], at, sides=14)


# ---- the houses ----

def levels(low, high): return np.arange(low, high - FLOOR + .8, FLOOR)


def commodore():
    """A house that would rather be a ship: round bow to the street, portholes, a bridge with a mast, and a funnel."""
    h = House(601, 'cream', 'turquoise')
    line = box(24, 15, (0, 7, 7, 0))
    span = Front(h.b, line, 'cream', 'turquoise', h.chance).long
    holes = [(a, c, z + 1.0, z + 2.5) for z in levels(0, 10.4) for a, c in row(0, span, 2.6, .45, .8)]
    f = h.tier(line, 0, 10.4, holes, lit=(17,), panes=3)
    for z in levels(0, 10.4): f.band('cream', 0, f.long, z + 2.62, .14, .60)
    for z in (.55, 9.75, 10.0, 10.25): f.band('turquoise', 0, f.long, z, .10, .06)
    f.roof(10.4, .9), f.done()
    upper = box(13, 9.5, (0, 4.6, 4.6, 0)) + (-1.5, 0)
    g = h.tier(upper, 10.4, 14.4, [(a, c, 11.6, 13.1) for a, c in row(0, 38, 2., .4, .8)], panes=3)
    g.band('cream', 0, g.long, 13.25, .16, .9), g.band('turquoise', 0, g.long, 14.0, .12, .06), g.roof(14.4, .5), g.done()
    s0, s1 = f.side('s')
    for n in range(4):                                                     # portholes on the blind side
        x, z = -9.2 + 1.7 * n, 12.2
        ring = np.linspace(0, 2 * np.pi, 19)[:-1]
        h.b.rod('steel', np.c_[x + 3.5 + .42 * np.cos(ring), np.full(18, -4.80), z + .42 * np.sin(ring)], .06, 6, closed=True)
    h.b.turned('red', [(1.5, 0), (1.45, 3.6)], (-7.8, 0, 14.0), turn('y', -9), 26), h.b.turned('rubber', [(1.46, 3.6), (1.5, 4.3), (1.3, 4.3), (1.25, 3.2), (0, 3.1)], (-7.8, 0, 14.0), turn('y', -9), 26)
    h.b.rod('steel', [(3.2, 0, 14.4), (3.4, 0, 21.5)], np.array((.12, .05)), 8), h.b.rod('steel', [(3.3, -1.6, 19.), (3.3, 1.6, 19.)], .04, 6)
    for x in (9.8, -6): h.b.rod('rubber', [(3.36, 0, 21.), (x, 0, 11.4 if x > 0 else 16.5)], .014, 4)
    for z in (10.9, 11.3): h.b.rod('steel', [f.at(s, z + .3, .0) for s in np.linspace(s1 - 6, s1 + 22, 26)], .025, 5)
    h.junk(10.4, ('chair', 8.2, 1.5, 70), ('chair', 8.6, -.6, 95), ('vent', -10.4, 5.4, 0))
    return h.b


def paradise():
    """The Paradise Arms. One corner has come off, and one looks into the rooms of its last guests."""
    h = House(602, 'pink', 'mint')
    wide, deep, high = 17., 19., 13.6
    line = box(wide, deep, (0, 0, 2.6, 0))
    f0 = Front(h.b, line, 'pink', 'mint', h.chance)
    e0, e1 = f0.side('e')
    s0, s1 = f0.side('s')
    holes = [(a, c, z + 1.0, z + 2.6) for z in levels(0, high) for side in 'senw' for a, c in row(*f0.side(side), 1.9, 1.35)]
    torn = [(s1 - 4.6, s1, 3.4, 6.8), (s1 - 5.4, s1, 6.8, high + .8), (e0, e0 + 4.2, .9, 3.4), (e0, e0 + 5.6, 3.4, 6.8), (e0, e0 + 7.4, 6.8, high + .8)]
    f = h.tier(line, 0, high, holes, lit=(9,), gone=torn)
    for z in levels(0, high):
        for a, c in ((s0, s1 - 5.6), (e0 + 7.6, f.long)): f.band('pink', a, c, z + 2.78, .13, .62)
    for a, c in ((s0, s1 - 5.6), (e0 + 7.6, f.long)):
        for z in (12.5, 12.8, 13.1): f.band('mint', a, c, z, .11, .07)
    f.done()
    b, chance = h.b, h.chance
    x1, y0 = wide / 2, -deep / 2                                           # the broken corner
    edge = lambda reach, z: [(x1 - .25 - reach[0] * t ** .8 - chance.uniform(0, .35), y0 + .25 + reach[1] * (1 - t) ** .8 - chance.uniform(0, .3), z) for t in np.linspace(0, 1, 9)]
    for z, bite, back in ((3.4, (1.6, 1.4), 'cream'), (6.8, (2.9, 2.6), 'mint'), (10.2, (4.6, 5.4), 'cream'), (high, (5.2, 6.9), None)):
        rim = edge(bite, z)
        hub = (x1 - 7.6, y0 + 7.9, z)
        ring = [(x1 - 7.6, y0 + .2, z), *rim[::-1], (x1 - .2, y0 + 7.9, z)]
        for a, c in zip(ring, ring[1:]):
            b.faces('tar' if back is None else 'planks', [hub, a, c], .75), b.faces('concrete', [np.subtract(hub, (0, 0, .28)), np.subtract(c, (0, 0, .28)), np.subtract(a, (0, 0, .28))], .4)
            b.faces('concrete', [np.subtract(a, (0, 0, .28)), np.subtract(c, (0, 0, .28)), c, a], .7)
        for p in rim[1:-1]:                                                # iron that held the floor
            if chance.random() < .7: b.rod('rust', [np.subtract(p, (.2, -.2, .14)), np.add(p, (.35, -.35, -.20)), np.add(p, (.5 + chance.uniform(0, .3), -.5, -.5 - chance.uniform(0, .5)))], .016, 5)
    for z, paint in ((0., 'mint'), (3.4, 'cream'), (6.8, 'mint'), (10.2, 'cream')):      # the walls behind, each room in its own colour
        b.box(paint, (x1 - 7.8, y0 + .3, z), (x1 - 7.6, y0 + 8., z + 3.12), .02, .55), b.box(paint, (x1 - 7.6, y0 + 7.9, z), (x1 - .3, y0 + 8.1, z + 3.12), .02, .6)
        b.box('planks', (x1 - 7.62, y0 + 3.2, z), (x1 - 7.54, y0 + 4.2, z + 2.1), .01, .5)
    bed(b, (x1 - 2.6, y0 + 4.9, 6.8), 128, tilt=9), bed(b, (x1 - 5.8, y0 + 5.6, 3.4), 0)
    bath(b, (x1 - 4.9, y0 + 5.9, 10.2), 20)
    b.rod('steel', [(x1 - 7.5, y0 + 6.8, 11.3), (x1 - 5.6, y0 + 6.9, 11.3), (x1 - 5.6, y0 + 6.3, 11.1)], .025, 6)
    b.rod('steel', [(x1 - 6.9, y0 + 7.2, 3.4), (x1 - 6.9, y0 + 7.2, 4.8)], .02, 6), b.turned('lamplight', [(.26, 0), (.14, .34)], (x1 - 6.9, y0 + 7.2, 4.72), sides=14)      # somebody still lives here
    line_ = [(x1 - 6.5, y0 + .6, 5.9), (x1 - 3.4, y0 + 2.4, 5.55), (x1 - .5, y0 + 7.2, 5.9)]
    b.rod('rubber', line_, .010, 4)
    for t in (.2, .42, .66, .84):                                          # and hangs up the washing
        k = min(int(t * 2), 1)
        p = np.array(line_[k]) + (np.array(line_[k + 1]) - line_[k]) * (t * 2 - k)
        way = np.subtract(line_[k + 1], line_[k])[:2]
        way = np.array((*(way / np.linalg.norm(way)), 0)) * chance.uniform(.25, .42)
        b.sheet('awning', [[p - way, p, p + way], [p - way * .9 - (0, 0, .5), p + (.08, 0, -.55), p + way - (0, 0, .5)], [p - way - (.05, 0, .95), p - (0, .06, .85), p + way * .9 - (0, 0, 1.)]], .85)
    for n in range(26):                                                    # what fell lies in the water before it
        a, r, size = chance.uniform(-1.9, .5), chance.uniform(.5, 5.2), chance.uniform(.3, 1.5)
        b.box(chance.choice(('pink', 'concrete', 'concrete')), np.array((-.8, -.6, -.18)) * size, np.array((.8, .6, .18)) * size, .03, .6, turned=turn('z', chance.uniform(0, 360)) @ turn('x', chance.uniform(-40, 40)) @ turn('y', chance.uniform(-30, 30)), at=(x1 + r * np.cos(a), y0 + r * np.sin(a), .35 - .22 * r + chance.normal(0, .15)))
    n0, n1 = f.side('n')
    whole = box(wide, deep, (0, 0, 2.6, 0))
    b.faces('tar', [(-wide / 2 + .2, y0 + .2, high), (x1 - 7.6, y0 + .2, high), (x1 - 7.6, deep / 2 - .2, high), (-wide / 2 + .2, deep / 2 - .2, high)], .8), b.faces('tar', [(x1 - 7.6, y0 + 7.9, high), (x1 - .2, y0 + 7.9, high), (x1 - .2, deep / 2 - 2.6, high), (x1 - 2.6, deep / 2 - .2, high), (x1 - 7.6, deep / 2 - .2, high)], .8)
    f.band('pink', e0 + 7.6, f.long, high, .8, .0), f.band('pink', s0, s1 - 5.6, high, .8, .0), f.band('concrete', e0 + 7.6, f.long, high + .8, .1, .06), f.done()
    h.fin((-3.2, -deep / 2), 0, 2.2, 1.1, 0, high + 4.6, 'PARADISE', 2, 1.25)
    h.junk(high, ('stairs', -5.6, 5.2, 0), ('machine', 2.2, 6.4, 12), ('vent', -2.5, -4.4, 0))
    return b


def vista():
    """A tower in steps, like a cake for somebody important, with a lantern on top that once turned."""
    h = House(603, 'mint', 'cream')
    f = None
    for n, (wide, deep, low, high) in enumerate(((20, 22, 0, 13.6), (15.4, 16.6, 13.6, 20.4), (10.4, 11.2, 20.4, 27.2))):
        line = box(wide, deep, (1.6,) * 4)
        front = Front(h.b, line, 'mint', 'cream', h.chance)
        holes = [(a, c, low + 1.2, high - 1.6) for side in 'senw' for a, c in row(*front.side(side), 1.1, 1.5, .6)]       # slots that run through all floors
        f = h.tier(line, low, high, [], ())
        for a, c, z0, z1 in holes:
            for z in np.arange(z0, z1 - 1.4, FLOOR):
                top = min(z + 2.3, z1)
                f.window((a, c, z, top), 'lit' if (n, round(z)) == (1, 18) and a < 6 else h.chance.choice(FATES, p=ODDS), panes=1, deep=.02, sill=False)
                f.flat('cream', a, c, top, min(z + FLOOR, z1), .03, .7)
            for s in (a - .24, c + .06): f.band('mint', s, s + .18, z0 - .4, z1 - z0 + 1.1, .28)
        for k in range(3): f.band('cream', 0, f.long, high - .9 + .27 * k, .13, .10)
        f.roof(high, .7), f.done()
    top = 27.2
    h.b.turned('cream', [(3.2, 0), (3.2, 2.6), (3.5, 2.6), (3.5, 2.9), (2.6, 2.9), (2.6, 3.2)], (0, 0, top), sides=30), h.b.turned('glass', [(2.2, 3.2), (2.2, 5.0)], (0, 0, top), sides=16), h.b.turned('turquoise', [(2.7, 5.0), (2.6, 5.3), (1.6, 6.3), (.3, 6.9), (.12, 9.6), (0, 9.7)], (0, 0, top), sides=26)
    for a in np.linspace(0, 2 * np.pi, 9)[:-1]: h.b.rod('turquoise', [(2.25 * np.cos(a), 2.25 * np.sin(a), top + 3.2), (2.25 * np.cos(a), 2.25 * np.sin(a), top + 5.)], .06, 6)
    h.junk(13.6, ('machine', 8.7, -9.2, 0), ('chair', 8.6, 3, 80), ('vent', -8.8, 9.2, 0)), h.junk(20.4, ('vent', 6.2, 6.6, 0), ('machine', -6.4, -6.8, 90))
    return h.b


def coral():
    """Round at the corner where the street turned, with balconies all the way, and its name over the bend."""
    h = House(604, 'pink', 'cream')
    line = box(22, 18, (0, 6.5, 0, 0))
    f0 = Front(h.b, line, 'pink', 'cream', h.chance)
    s0, s1 = f0.side('s')
    e0, e1 = f0.side('e')
    high = 17.
    holes = [(a, c, z + 1., z + 2.6) for z in levels(0, high) for a, c in (*row(s0, s1, 2.2, 1.7), *row(s1, e0, 2.1, .7, .3), *row(e0, e1, 2.2, 1.7), *row(*f0.side('n'), 1.5, 2.4), *row(*f0.side('w'), 1.5, 2.4))]
    f = h.tier(line, 0, high, holes, lit=(31,))
    for z in levels(0, high)[1:]: h.balcony(f, s1 - 3.4, e0 + 3.4, z - .1)
    for z in levels(0, high):
        f.band('cream', s0 + .8, s1 - 3.8, z + 2.75, .13, .55), f.band('cream', e0 + 3.8, e1 - .8, z + 2.75, .13, .55)
    f.band('cream', s1 - 4., e0 + 4., high - .5, .5, 1.7), f.band('pink', s1 - 4., e0 + 4., high, 1.5, .12), f.band('cream', s1 - 4.2, e0 + 4.2, high + 1.5, .16, .3)
    for n, letter in enumerate('CORAL'):
        s = s1 + (e0 - s1) * (.12 + .19 * n)
        for _, stroke in lettering(letter, 1.15): h.b.rod('rust', [f.at(s + u, high + .15 + v, .22) for u, v in stroke], .07, 6), h.b.rod('glass', [f.at(s + u, high + .15 + v, .32) for u, v in stroke], .022, 5)
    f.roof(high, .8), f.done()
    h.junk(high, ('tank', -6.5, 4.5, 0), ('stairs', .5, 5.4, 0), ('machine', -7, -5.2, 90), ('mast', 7.2, 6.2, 5.5))
    return h.b


def floridian():
    """The tallest near the pool, thin as a card, with its name down the corner, and a cradle that a window cleaner has left."""
    h = House(605, 'cream', 'red')
    line, high = box(20, 24, (3., 0, 3., 0)), 34.
    f0 = Front(h.b, line, 'cream', 'red', h.chance)
    holes = []
    for z in levels(0, high):
        for side, wide, gap in (('s', 3.4, .5), ('e', 1.5, 1.9), ('n', 3.4, .5), ('w', 1.5, 1.9)): holes += [(a, c, z + 1.1, z + 2.5) for a, c in row(*f0.side(side), wide, gap, 1.6)]
    holes, slabs = doors(holes, f0.side('w')[0] + np.array((7., 11.5)), levels(0, high))
    f = h.tier(line, 0, high, holes, lit=(44, 87), panes=2)
    s0, s1 = f.side('s')
    n0, n1 = f.side('n')
    for z in levels(0, high):
        for a, c in ((s0, s1 - .2), (n0, n1 - .2)): f.band('red', a, c, z + .72, .20, .07), f.band('cream', a, c, z + 2.62, .12, .42)
    for n, (a, c, z) in enumerate(slabs):
        if n not in (2, 6): h.balcony(f, a, c, z - .1, 1.5)
    f.roof(high, 1.1), f.done()
    h.fin((9.2, -10.8), 45, 2., 1.4, 0, high + 6., 'FLORIDIAN', 1, 1.9)
    x = -10.9                                                              # the cradle, on the side of the street
    for y in (-6.2, -3.4): h.b.rod('rubber', [(x, y, 34.6), (x + .02, y, 2.4 + (.4 if y > -4 else 0))], .014, 4), h.b.rod('rust', [(x + 1.6, y, 35.1), (x - .1, y, 35.1), (x - .1, y, 34.7)], .05, 6)
    h.b.box('planks', (x - .45, -6.6, 2.0), (x + .35, -3.0, 2.08), .01, .9, turned=turn('x', 6), at=(0, 0, .55)), h.b.rod('red', [(x - .45, -6.5, 1.95), (x - .45, -6.5, 2.9), (x - .45, -3.1, 3.3), (x - .45, -3.1, 2.3)], .025, 5)
    h.junk(high, ('tank', 3.5, 5.5, 0), ('stairs', -3.6, 6, 0), ('mast', -6.2, -7.5, 9.), ('light', 2.2, -3, 0))
    return h.b


def ragged(front, gone):
    """Broken masonry round a hole in the wall: teeth of plaster and brick that reach into it, so that none of its edges is straight."""
    chance = front.chance
    def teeth(place, long, reach):
        steps = np.sort(np.r_[0, long, chance.uniform(0, long, int(long / .32))])
        deep = chance.beta(1.3, 2.6, len(steps)) * reach
        for a, c, p, q in zip(steps, steps[1:], deep, deep[1:]):
            corners = [place(a, -.05), place(c, -.05), place(c, q), place(a, p)]
            facing = np.cross(np.subtract(corners[1], corners[0]), np.subtract(corners[2], corners[0]) + 1e-9)
            outward = front.at(front_s, 5., 1.) - front.at(front_s, 5., 0.)
            back = [np.subtract(v, outward * .22) for v in corners]
            if facing @ outward < 0: corners, back = corners[::-1], back[::-1]
            shade = front.dirt(front_s, corners[0][2], 40.)
            front.quad(front.paint, corners, shade), front.quad('concrete', back[::-1], .5)
            inner = [place(a, p), place(c, q), np.subtract(place(c, q), outward * .22), np.subtract(place(a, p), outward * .22)]
            front.quad('concrete', inner, .75), front.quad('concrete', inner[::-1], .75)
    corner = max(o[1] for o in gone[::2])
    for s0, s1, z0, z1 in gone:
        front_s, east = (s0 + s1) / 2, s0 >= corner - .01
        side, way = (s1, -1) if east else (s0, 1)
        teeth(lambda t, d: front.at(side + way * d, z0 + t, .012), z1 - z0, 1.1)
        if z0 == min(o[2] for o in gone): teeth(lambda t, d: front.at(s0 + t, z0 + d, .012), s1 - s0, .7)
        if z1 == max(o[3] for o in gone): teeth(lambda t, d: front.at(s0 + t, z1 - d, .012), s1 - s0, .9)


def doors(holes, column, floors):
    """Where balconies hang, doors take the place of the windows. Gives the holes and the balconies: (from, to, height of the floor)."""
    s0, s1 = column
    kept = [o for o in holes if o[1] < s0 - .1 or o[0] > s1 + .1]
    return kept + [(s0 + .7, s1 - .7, z + .18, z + 2.55) for z in floors[1:]] + [(s0 + .7, s1 - .7, .95, 2.5)], [(s0, s1, z) for z in floors[1:]]


def wound(h, x1, y0, low, high):
    """Rooms behind a corner that is gone: their floors broken off, their walls in the colours somebody once chose."""
    b, chance = h.b, h.chance
    floors = np.arange(low, high + .1, FLOOR)
    for n, z in enumerate(floors):
        reach = 1.2 + 2.2 * (n / max(1, len(floors) - 1)) if n < len(floors) - 1 else .1
        rim = [(x1 - .2 - reach * t ** .8 - chance.uniform(0, .4), y0 + .2 + reach * (1 - t) ** .8 + chance.uniform(0, .4), z) for t in np.linspace(0, 1, 7)]
        hub, ring = (x1 - 6.5, y0 + 6.5, z), [(x1 - 6.5, y0 + .2, z), *rim[::-1], (x1 - .2, y0 + 6.5, z)]
        for a, c in zip(ring, ring[1:]):
            under = lambda p: np.subtract(p, (0, 0, .26))
            b.faces('planks', [hub, a, c], .7), b.faces('concrete', [under(hub), under(c), under(a)], .4), b.faces('concrete', [under(a), under(c), c, a], .7)
        for p in rim[1:-1]: b.rod('rust', [np.subtract(p, (.2, -.2, .13)), np.add(p, (.4, -.4, -.25)), np.add(p, (.6, -.6, -.5 - chance.uniform(0, .6)))], .017, 5)
    for n, z in enumerate(floors[:-1]):
        paint = ('pink', 'cream', 'mint')[n % 3]
        b.box(paint, (x1 - 6.7, y0 + .3, z), (x1 - 6.5, y0 + 6.7, z + FLOOR - .26), .02, .6), b.box(paint, (x1 - 6.5, y0 + 6.5, z), (x1 - .3, y0 + 6.7, z + FLOOR - .26), .02, .7), b.box('planks', (x1 - 6.52, y0 + 2.6, z), (x1 - 6.44, y0 + 3.6, z + 2.1), .01, .5)
    bed(b, (x1 - 3.6, y0 + 5.4, floors[0]), 0)
    if len(floors) > 2: bath(b, (x1 - 5.2, y0 + 5.2, floors[1]), 70)
    if len(floors) > 3: bed(b, (x1 - 4.4, y0 + 5.2, floors[2]), 24, 6)


def plain_tower(seed, wide, deep, high, paint, trim, rhythm, corners=(0, 0, 0, 0), brow='all', top='flat', name='', lit=(), rails=None, bite=None):
    """Houses further off. They share their means, not their looks. ``rhythm``: width of a window, gap, its bottom and its top.
    ``rails``: (side, from, to) of a row of balconies above each other. ``bite``: (from, to) in metres, where the south-east corner is torn open."""
    h = House(seed, paint, trim, 2.1)
    line = box(wide, deep, corners)
    f0 = Front(h.b, line, paint, trim, h.chance)
    w, gap, low, up = rhythm
    around = row(0, f0.long, w, gap, .2) if min(corners) else [p for side in 'senw' for p in row(*f0.side(side), w, gap)]
    holes = [(a, c, z + low, z + up) for z in levels(0, high) for a, c in around]
    if rails: holes, slabs = doors(holes, f0.side(rails[0])[0] + np.array(rails[1:]), levels(0, high))
    gone = []
    if bite:
        s1, e0 = f0.side('s')[1], f0.side('e')[0]
        gone = [piece for n, z in enumerate(np.arange(*bite, FLOOR)) for size in (3.0 + 1.9 * np.sin(1.1 * n + .8),) for piece in ((s1 - size, s1, z, z + FLOOR), (e0, e0 + size * 1.25, z, z + FLOOR))]
    f = h.tier(line, 0, high, holes, lit=lit, panes=1 if w < 1.6 else 2, gone=gone)
    if rails:
        for n, (s0, s1, z) in enumerate(slabs):
            if n % 5 != 3: h.balcony(f, s0, s1, z - .1)
    if bite: wound(h, wide / 2, -deep / 2, *bite), ragged(f, gone)
    if brow == 'all':
        for z in levels(0, high):
            if not bite or not bite[0] - 1 < z + up < bite[1]: f.band(trim, 0, f.long, z + up + .14, .13, .5)
    if brow == 'ribs':
        for (a, c), (d, e) in zip(around, around[1:]):
            if 0 < d - c < 3 and not any(g[0] < d and c < g[1] for g in gone): f.band(paint, (c + d) / 2 - .16, (c + d) / 2 + .16, -1.5, high + .9, .42)
    if brow == 'stripes':
        for z in levels(0, high):
            if not bite or not bite[0] - 1 < z + low < bite[1]: f.band(trim, 0, f.long, z + low - .42, .22, .06), f.band(trim, 0, f.long, z + low - .82, .22, .06)
    f.roof(high, .9)
    f.done()
    if top == 'steps':
        for n in range(1, 4): h.b.box(paint if n % 2 else trim, (-wide / 2 * (1 - .24 * n), -deep / 2 * (1 - .24 * n), high + 2.2 * (n - 1)), (wide / 2 * (1 - .24 * n), deep / 2 * (1 - .24 * n), high + 2.2 * n), .06, .8)
        h.b.rod('steel', [(0, 0, high + 6.6), (0, 0, high + 13.)], np.array((.16, .04)), 7)
    if top == 'crown':                                                     # stone feathers that grow out of the ribs and end in steps
        for side in 'senw':
            s0, s1 = f.side(side)
            for n, s in enumerate(np.linspace(s0 + 2, s1 - 2, 7)): f.band(trim if n == 3 else paint, s - .5, s + .5, high - 4, 4.8 + (0, 1., 2.2, 4., 2.2, 1., 0)[n], .55 + .12 * (3 - abs(n - 3)))
        f.done(), h.b.box(paint, (-wide * .27, -deep * .27, high), (wide * .27, deep * .27, high + 4.2), .1, .85), h.b.box(trim, (-wide * .29, -deep * .29, high + 4.2), (wide * .29, deep * .29, high + 4.6), .05)
        h.b.turned(trim, [(1.6, 0), (1.3, 1.5), (.35, 2.4), (.2, 6.), (0, 6.2)], (0, 0, high + 4.6), sides=18)
    if top == 'drum': h.b.turned(paint, [(4.4, 0), (4.4, 3.4), (4.8, 3.4), (4.8, 3.8), (0, 4.4)], (0, 0, high), sides=30)
    if top == 'arch':
        for y in (-deep / 2 + .3, deep / 2 - .3): h.b.box(paint, (-3.4, y - .25, high), (3.4, y + .25, high + 3.4), .05), h.b.box(trim, (-2.2, y - .3, high + 3.4), (2.2, y + .3, high + 4.6), .05)
    if name: h.fin((0, -deep / 2), 0, 2., 1.2, 0, high + 5., name, 2, min(1.5, (high + 2) / len(name) / 1.35))
    spots = [('machine', wide * .28, deep * .26, 0), ('vent', -wide * .3, deep * .3, 0), ('stairs', -wide * .22, -deep * .2, 0), ('tank', wide * .24, -deep * .2, 0), ('light', wide * .02, deep * .3, 20)]
    if top == 'flat': h.junk(high, *spots[seed % 3:seed % 3 + 3])
    return h.b


def bed(b, at, way, tilt=0):
    part = Build(7)
    for x in (-1., 1.): part.rod('steel', [(x, -.72, 0), (x, -.72, .95 if x < 0 else .7), (x, .72, .95 if x < 0 else .7), (x, .72, 0)], .028, 6)
    part.box('steel', (-1., -.7, .32), (1., .7, .36), .01, .6), part.box('awning', (-.98, -.70, .37), (.98, .70, .56), .05, .8), part.box('cream', (-.95, -.42, .56), (-.55, .42, .68), .05, .9)
    part.sheet('awning', [[(-.2 + .4 * i, y, .59 + .03 * np.sin(5 * i + 4 * y)) if abs(y) < .75 else (-.2 + .4 * i, y, .25 + .05 * i) for i in range(4)] for y in (-.82, -.6, 0, .6, .82)], .7)
    b.add(part, at, turn('z', way) @ turn('y', tilt))


def bath(b, at, way):
    part = Build(8)
    t = np.linspace(0, 2 * np.pi, 25)
    ring = lambda x, y, z: np.c_[x * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** .8, y * np.sign(np.sin(t)) * np.abs(np.sin(t)) ** .8, np.full(25, z)]
    part.sheet('cream', np.array([ring(.55, .25, .12), ring(.72, .34, .25), ring(.84, .40, .55), ring(.90, .44, .60), ring(.80, .36, .58), ring(.66, .28, .28), ring(.1, .05, .24)]), 1.)
    for x in (-.5, .5):
        for y in (-.24, .24): part.rod('steel', [(x, y, .2), (x * 1.1, y * 1.2, 0)], .04, 6)
    b.add(part, at, turn('z', way))


def bus():
    """The roof of a city bus, just out of the water. Somebody has made it a place to sit, and put up a board for those who are lost."""
    b = Build(610)
    b.box('turquoise', (-5.4, -1.25, -.9), (5.4, 1.25, -.05), .16, .8), b.box('cream', (-5.3, -1.2, -.10), (5.3, 1.2, .24), .15, .85), b.box('turquoise', (-5.4, -1.25, -3.), (5.4, 1.25, -1.9), .1, .3)
    for x in np.arange(-4.9, 5., 1.4):
        for y in (-1.22, 1.22): b.box('steel', (x - .05, y - .03, -2.), (x + .05, y + .03, -.8), .01, .5)
    for x in (-3.2, 1.6): b.box('steel', (x - .5, -.45, .23), (x + .5, .45, .33), .03, .8)
    b.solid_box((-5.3, -1.2, -2), (5.3, 1.2, .24))
    b.box('planks', (-1.3, -1.15, .25), (.9, 1.1, .30), .01, .9)
    chair(b, (-.3, .1, .30), 100, False)
    b.box('planks', (-1.25, .55, .30), (-.75, 1.0, .72), .01, .8)          # a crate, a bottle, the lantern
    b.turned('glass', [(.035, 0), (.035, .16), (.012, .21), (.012, .27)], (-.9, .68, .72), sides=10)
    b.turned('rust', [(.10, 0), (.10, .05), (.05, .06)], (-1.1, .84, .72), sides=12), b.turned('lamplight', [(.055, .06), (.07, .14), (.045, .22)], (-1.1, .84, .72), sides=12), b.turned('rust', [(.08, .22), (.05, .28), (0, .29)], (-1.1, .84, .72), sides=12)
    part = Build(611)
    for z in (0, .30, .60): part.box('planks', (0, 0, z), (2.6, .035, z + .28), .008, h_shade(z), turned=turn('y', 1.5 * np.sin(9 * z)))
    part.faces('planks', [(2.6, .0, -.12), (3.25, .0, .44), (2.6, .0, 1.0)], .9, two_sided=True)
    for word, foot, size in (('POOL', .42, .40), ('NOT THIS WATER', .10, .15)):
        for _, line in lettering(word, size): part.rod('letters', np.c_[line[:, 0] + 1.32, np.full(len(line), -.008), line[:, 1] + foot], .020 if size > .2 else .009, 6)
    for x in (.5, 2.1): part.rod('steel', [(x, .06, -1.3), (x, .06, .95)], .03, 6)
    b.add(part, (1.6, -.4, 1.5), turn('z', -6) @ turn('y', -3))
    return b


# ---- the causeway, and what drifts ----

SPAN, ROAD = 24., 8.6                      # metres from pier to pier, and how high the road runs


def pier(b, x):
    for y in (-3.3, 3.3):
        b.turned('concrete', [(.62, -1.2), (.62, 7.0)], (x, y, 0), sides=20, shade=.8), b.turned('slime', [(.66, -1.2), (.67, .3), (.64, .34)], (x, y, 0), sides=20, shade=.7)
        for z0, z1, shade in ((-3.5, -1.2, .45), (DEEP, -3.5, .25)): b.turned('slime', [(.66, z0), (.66, z1)], (x, y, 0), sides=14, shade=shade)
        b.solid_box((x - .5, y - .5, DEEP), (x + .5, y + .5, 7.))
    b.box('concrete', (x - .85, -4.9, 6.7), (x + .85, 4.9, 7.55), .08, .8)


def road(b, x0, x1, torn=(0, 0)):
    """Some metres of the road on its beams. ``torn``: which end has been broken off (west, east)."""
    chance = b.chance
    ends = lambda y: (x0 + (chance.uniform(0, 1.7) if torn[0] else 0), x1 - (chance.uniform(0, 1.7) if torn[1] else 0))
    for y in (-3.6, -1.2, 1.2, 3.6):
        a, c = ends(y)
        b.box('concrete', (a, y - .28, 7.55), (c, y + .28, 8.35), .03, .55)
    lanes = np.linspace(-4.9, 4.9, 8)
    for y0, y1 in zip(lanes, lanes[1:]):
        a, c = ends(y0)
        b.box('concrete', (a, y0, 8.3), (c, y1, ROAD), .01, .8), b.faces('asphalt', [(a, y0, ROAD + .01), (c, y0, ROAD + .01), (c, y1, ROAD + .01), (a, y1, ROAD + .01)], .8)
        for end, broken, side in ((a, torn[0], -1), (c, torn[1], 1)):
            if broken:
                for _ in range(3): b.rod('rust', [(end - side * .1, chance.uniform(y0, y1), 8.45), (end + side * chance.uniform(.4, .9), chance.uniform(y0, y1), 8.4), (end + side * chance.uniform(.6, 1.3), chance.uniform(y0, y1), 8.4 - chance.uniform(.2, 1.3))], .018, 5)
    for n, x in enumerate(np.arange(x0 + .8, x1 - 3., 6.)):                 # what is left of the paint
        if chance.random() < .85: b.faces('yolk', [(x, -.09, ROAD + .02), (x + chance.uniform(1.6, 2.6), -.09, ROAD + .02), (x + 2.4, .07, ROAD + .02), (x + .1, .08, ROAD + .02)], .62)
    for y in (-4.25, 4.25): b.faces('letters', [(x0 + 2 * torn[0], y - .06, ROAD + .02), (x1 - 2 * torn[1], y - .06, ROAD + .02), (x1 - 2 * torn[1], y + .06, ROAD + .02), (x0 + 2 * torn[0], y + .06, ROAD + .02)], .5)
    for y in (-4.8, 4.8):                                                  # a rail with gaps, as the storms left it
        a, c = ends(y)
        for n, x in enumerate(np.arange(np.ceil(a / 2.4) * 2.4, c - .3, 2.4)):
            b.box('concrete', (x - .13, y - .1, ROAD), (x + .13, y + .1, ROAD + .85), .02, .85)
            if x + 2.4 < c and chance.random() > .22: b.box('concrete', (x, y - .07, ROAD + .62), (x + 2.4, y + .07, ROAD + .84), .02, .95), b.rod('steel', [(x, y, ROAD + .34), (x + 1.2, y, ROAD + .34 - chance.uniform(0, .12)), (x + 2.4, y, ROAD + .34)], .03, 5)
    b.solid_box((x0, -5., 7.6), (x1, 5., ROAD))


def lamp_post(b, x, y, side, lean=0.):
    top = np.array((x + lean, y, ROAD + 7.))
    b.rod('steel', [(x, y, ROAD), top, top + (0, side * .6, .5), top + (0, side * 2.2, .62)], (.10, .065, .05, .045), 8)
    b.box('steel', top + (-.14, side * 1.9 - .3, .52), top + (.14, side * 1.9 + .35, .68), .03)


def span():
    b = Build(640)
    pier(b, -SPAN / 2), road(b, -SPAN / 2, SPAN / 2), lamp_post(b, -4., 4.7, -1)
    return b


def torn_span():
    """The last piece before a gap: its end hangs over the water on its irons."""
    b = Build(644)
    pier(b, -SPAN / 2), road(b, -SPAN / 2, SPAN / 2 - 5., (0, 1)), lamp_post(b, -4., 4.7, -1, .5)
    return b


def broken_span():
    """The road ends here. What was its other half lies in the water before it."""
    b = Build(641)
    pier(b, -SPAN / 2), road(b, -SPAN / 2, -3.5, (0, 1)), lamp_post(b, -9., 4.7, -1, .9)
    part = Build(642)
    road(part, -9., 9., (1, 0))
    b.add(part, (3.2, 0, -5.4), turn('y', 34) @ turn('x', 4))
    return b


def gate_span():
    """Where the boat goes through. The sign over the lane still says where the beach is."""
    b = span()
    for x in (-4.4, 4.4): b.box('steel', (x - .09, -5.35, 6.6), (x + .09, -5.15, 9.6), .02, .8)
    b.box('steel', (-4.4, -5.3, 9.2), (4.4, -5.2, 9.35), .02, .8)
    part = Build(643)                                                      # it hangs by one corner
    part.box('mint', (-3.6, -.05, -2.9), (3.6, .02, 0), .03, .8)
    for low, high in (((-3.5, -.07, -.16), (3.5, -.05, -.08)), ((-3.5, -.07, -2.82), (3.5, -.05, -2.74)), ((-3.5, -.07, -2.82), (-3.42, -.05, -.08)), ((3.42, -.07, -2.82), (3.5, -.05, -.08))): part.box('letters', low, high, .004)
    for _, line in lettering('BEACH', 1.12): part.rod('letters', np.c_[line[:, 0] - .70, np.full(len(line), -.06), line[:, 1] - 2.05], .075, 6)
    part.rod('letters', [(2.75, -.06, -.55), (2.75, -.06, -2.3)], .085, 6), part.rod('letters', [(2.2, -.06, -1.75), (2.75, -.06, -2.42), (3.3, -.06, -1.75)], .085, 6)
    b.add(part, (.1, -5.45, 9.05), turn('y', 5.5))
    for x, z in ((-3.4, 9.3), (3.4, 8.95)): b.rod('rust', [(x, -5.4, z + .2), (x, -5.45, z - .5)], .03, 5)
    for x in (-8.2, 6.8, 9.5):                                             # weed and cables hang down
        drop = b.chance.uniform(2., 4.6)
        b.rod('rubber', [(x, -4.9, 8.2), (x + .1, -5., 8.2 - drop * .6), (x + .3, -4.9, 8.2 - drop)], .022, 5)
    return b


CAUSEWAY = -82.                            # how far north it runs, from west to east
SPANS = ('Span', 'BrokenSpan', None, 'Span', 'Span', 'Span', 'BrokenSpan', 'GateSpan', 'Span', 'TornSpan', None, 'Span', 'BrokenSpan', 'Span', 'TornSpan')


def spans():
    """(which, x, y, turn) of every piece of the road that still stands."""
    return [(name, 3. + SPAN * (n - 7), CAUSEWAY, 0) for n, name in enumerate(SPANS) if name]


KINDS = 11                                 # of what drifts; the last three are only boards and weed


def wrack(kind):
    """What drifts in the streets: boards and weed, and with some of it a thing that was somebody's."""
    b = Build(650 + kind)
    chance, thing = b.chance, kind < KINDS - 3
    for _ in range(3 if thing else (5, 9, 3)[kind - KINDS]):
        way, long, wide = chance.uniform(0, 180), chance.uniform(.4, 1.9), chance.uniform(.05, .13)
        b.box('planks', (-long, -wide, -.025), (long, wide, .025), .008, chance.uniform(.55, .95), turned=turn('z', way) @ turn('x', chance.normal(0, 9)) @ turn('y', chance.normal(0, 3)), at=(*chance.normal(0, .55 if thing else 1.1, 2), chance.uniform(-.01, .05)))
    lean = chance.uniform(0, 6.28)                                         # sargasso: long strings that the current has combed
    for n in range(26 if thing else 48):
        x, y = chance.normal(0, 1.2, 2)
        t = np.linspace(0, chance.uniform(.5, 1.7), 6)
        turnings = lean + .5 * np.sin(2.2 * t + chance.uniform(0, 6)) + chance.normal(0, .25)
        b.rod('slime', np.c_[x + np.cumsum(np.cos(turnings)) * t[1], y + np.cumsum(np.sin(turnings)) * t[1], .012 + .012 * np.sin(5 * t + n)], (.012, .028, .034, .030, .022, .006), 4, chance.uniform(.7, 1.3))
    for n in range(4 if thing else 6):
        a, half = chance.uniform(0, 6.28), chance.uniform(.35, .8)
        x, y = chance.normal(0, .8, 2)
        s, c, z = half * np.sin(a), half * np.cos(a), .010 + .003 * n
        b.points('litter', np.array([(x - c + s, y - s - c, z), (x + c + s, y + s - c, z), (x + c - s, y + s + c, z), (x - c - s, y - s + c, z)]), np.tile((0, 0, 1.), (4, 1)), np.array([(0, 1), (1, 1), (1, 0), (0, 0)]), np.array([(0, 1, 2), (0, 2, 3)]), .30)
    if thing: (drums, duck, cool_box, deck_chair, door, surfboard, rowing_boat, life_ring)[kind](b)
    return b


def drums(b): b.turned('rust', [(0, -.44), (.28, -.44), (.29, 0), (.28, .44), (0, .44)], (.3, -.4, .06), turn('z', 40) @ turn('y', 88), 18, .85), b.turned('red', [(0, -.44), (.28, -.44), (.29, 0), (.28, .44), (0, .44)], (-1.2, .8, -.04), turn('z', -30) @ turn('y', 82), 18, .8)


def duck(b):
    """A rubber ring with a duck's head."""
    t = np.linspace(0, 2 * np.pi, 25)[:-1]
    b.rod('yolk', np.c_[.42 * np.cos(t), .42 * np.sin(t), np.full(24, .10)], .15, 12, closed=True)
    b.rod('yolk', [(.42, 0, .15), (.50, 0, .36), (.47, 0, .54)], (.10, .075, .09), 10), b.turned('yolk', [(0, -.15), (.11, -.11), (.155, 0), (.11, .11), (0, .15)], (.48, 0, .62), sides=16)
    b.turned('red', [(.055, 0), (.07, .05), (.02, .14), (0, .15)], (.60, 0, .60), turn('y', 90), 12)
    for side in (-1, 1): b.turned('rubber', [(0, -.022), (.022, 0), (0, .022)], (.56, side * .115, .68), sides=8)


def cool_box(b):
    lies = dict(turned=turn('z', 24) @ turn('x', 9), at=(.5, .3, 0))
    b.box('turquoise', (-.38, -.24, -.12), (.38, .24, .24), .05, .9, **lies), b.box('cream', (-.41, -.27, .24), (.41, .27, .33), .04, .9, **lies)
    for x, y, way in ((-.6, -.2, 20), (-.9, .5, 130), (.1, -.9, 250)): b.turned('glass', [(0, -.13), (.036, -.13), (.036, .04), (.012, .09), (.012, .15), (0, .15)], (x, y, .02), turn('z', way) @ turn('y', 82), 10)


def deck_chair(b):
    part = Build(3)
    chair(part, (0, 0, 0), 0, False)
    b.add(part, (.2, .1, .42), turn('z', 60) @ turn('x', 163), solid=False)


def door(b):
    """The door of room 6. It swims better than most."""
    lies = dict(turned=turn('z', 24) @ turn('x', 3), at=(.1, .1, .05))
    b.box('mint', (-1.05, -.44, -.03), (1.05, .44, .03), .01, .9, **lies)
    for x0, x1 in ((-.92, -.10), (.08, .92)): b.box('mint', (x0, -.32, .028), (x1, .32, .044), .012, .7, **lies)
    part = Build(4)
    t = np.linspace(0, 2 * np.pi, 17)
    part.rod('yolk', np.c_[.055 * np.cos(t), .055 * np.sin(t) - .04, np.full(17, .06)], .012, 6), part.rod('yolk', [(-.055, -.04, .06), (-.045, .05, .06), (.0, .12, .06), (.04, .13, .06)], .012, 6)
    b.add(part, (.72, .30, .03), turn('z', -66)), b.rod('steel', [(-.42, .24, .07), (-.42, .24, .15), (-.52, .28, .16)], .022, 8)


def surfboard(b):
    """Something has taken a mouthful out of it."""
    t = np.linspace(-1, 1, 25)
    half = .29 * (1 - np.abs(t) ** 3.2) ** .7
    left = half - .24 * np.exp(-((t - .28) / .13) ** 4) - .025 * np.abs(np.sin(24 * t)) * (np.abs(t - .28) < .17)
    top = np.stack([np.c_[1.25 * t, -half, np.full(25, .05) + .12 * t ** 4], np.c_[1.25 * t, 0 * t, .085 + .12 * t ** 4], np.c_[1.25 * t, left, np.full(25, .05) + .12 * t ** 4]])
    part = Build(5)
    part.sheet('cream', top, 1.), part.sheet('cream', (top - (0, 0, .07))[::-1], .5), part.rod('red', top[1][2:-2] + (0, 0, .002), .012, 5)
    b.add(part, (.1, -.2, .0), turn('z', 35) @ turn('x', 5))


def rowing_boat(b):
    """Keel up, one oar still in it."""
    t = np.linspace(-1, 1, 19)
    wide = .62 * (1 - np.clip(np.abs(t + .12), 0, 1) ** 2.6) ** .8 * np.where(t < -.7, .9, 1)
    a = np.linspace(-1, 1, 9)
    grid = np.array([[(1.7 * x, w * s, .42 * (1 - abs(s) ** 2.4) - .05) for s in a] for x, w in zip(t, wide)])
    part = Build(6)
    part.sheet('planks', grid, .9), part.rod('planks', [(-1.6, 0, .39), (0, 0, .42), (1.55, 0, .30)], .035, 6), part.rod('red', grid[:, 0], .03, 6), part.rod('red', grid[:, -1], .03, 6)
    part.rod('planks', [(-.6, .7, .03), (.9, 1.25, .02)], .025, 7), part.box('planks', (.9, 1.17, .0), (1.45, 1.36, .025), .008, .9)
    b.add(part, turned=turn('z', 15) @ turn('x', 7))


def life_ring(b):
    t = np.linspace(0, 2 * np.pi, 33)[:-1]
    b.rod('cream', np.c_[.33 * np.cos(t), .33 * np.sin(t), .05 + .03 * np.sin(t)], .085, 12, closed=True)
    for a in (0, 1.57, 3.14, 4.71): b.rod('red', [(.33 * np.cos(q), .33 * np.sin(q), .05 + .03 * np.sin(q)) for q in np.linspace(a, a + .42, 5)], .090, 12)
    b.rod('planks', np.c_[.47 * np.cos(t), .47 * np.sin(t), .05 + .03 * np.sin(3 * t)], .012, 5, closed=True)


# ---- something to steer by, where there are no houses ----

def wheel():
    """The big wheel of the amusement pier, up to its hub in the sea. Two gondolas are gone, one hangs by a bolt."""
    b, middle, wide = Build(670), 3.4, 13.
    spot = lambda a, r, y=0.: (r * np.sin(a), y, middle + r * np.cos(a))
    turns = np.linspace(0, 2 * np.pi, 65)[:-1]
    for y in (-1.1, 1.1):
        for r, thick in ((wide, .11), (wide - 1.1, .07)): b.rod('red', [spot(a, r, y) for a in turns], thick, 6, .9, closed=True)
        for n in range(16):
            a, c = 2 * np.pi * n / 16, 2 * np.pi * (n + 1) / 16
            b.rod('steel', [spot(a, .5, y * .8), spot(a, wide, y)], .06, 6), b.rod('steel', [spot(a, wide - 1.1, y), spot(c, wide, y)], .035, 5)
        for x in (-6.4, 6.4): b.rod('turquoise', [(x, y * 2.6, -14), (x * .06, y * 1.7, middle)], (.34, .22), 10)
        b.rod('turquoise', [(-3.1, y * 2.05, -3.2), (3.1, y * 2.05, -3.2)], .12, 8)
    for n in range(16): b.rod('steel', [spot(2 * np.pi * n / 16, wide, -1.1), spot(2 * np.pi * n / 16, wide, 1.1)], .06, 6)
    b.turned('red', [(0, -2.2), (.7, -2.2), (.8, -1.9), (.45, -1.6), (.45, 1.6), (.8, 1.9), (.7, 2.2), (0, 2.2)], (0, 0, middle), turn('x', 90), 20)
    for n in range(16):
        x, _, z = spot(2 * np.pi * n / 16, wide)
        if z < -2 or n in (3, 13): continue
        part = Build(671)
        paint = ('mint', 'pink', 'cream')[n % 3]
        part.turned(paint, [(0, -2.35), (.62, -2.3), (.86, -1.9), (.90, -1.45), (.84, -1.45), (.80, -1.85), (0, -2.1)], sides=18), part.turned(paint, [(.98, -.42), (.62, -.12), (0, 0)], sides=18, shade=.9)
        for a in (.5, 2.1, 3.6, 5.2): part.rod('steel', [(.84 * np.cos(a), .84 * np.sin(a), -1.5), (.84 * np.cos(a), .84 * np.sin(a), -.36)], .03, 5)
        b.add(part, (x, 0, z), turn('y', 38 if n == 2 else b.chance.normal(0, 4)))
    for x in (-6.4, 6.4): b.solid_box((x * .5 - 1.6, -3, -14), (x * .5 + 1.6, 3, 2.))
    return b


def yacht():
    """The good ship SOLVENT lies on her side where the storm put her down."""
    b = Build(675)
    t = np.linspace(0, 1, 23)
    half = 2.35 * np.minimum(1, (t * 2.2 + .72)) * (1 - np.clip((t - .42) / .58, 0, 1) ** 2.3)
    sheer = 1.75 + .95 * t ** 2
    rows = lambda side: np.array([[(-9 + 18.5 * x + .8 * k * x ** 3, side * w * (.12 + .88 * k ** .62), -1.05 * (1 - x ** 3) + (h + 1.05 * (1 - x ** 3)) * k) for k in np.linspace(0, 1, 9)] for x, w, h in zip(t, half, sheer)])
    left, right = rows(1), rows(-1)
    b.sheet('cream', left, .95), b.sheet('cream', right[::-1], .95)
    b.faces('cream', [left[0][-1], left[0][4], left[0][0], right[0][4], right[0][-1]], .8, two_sided=True)
    for side in (left, right): b.rod('red', side[:, -1], .08, 7), b.rod('turquoise', side[:, 5] + (0, .02, 0), .05, 6)
    b.sheet('planks', np.stack([left[:, -1] - (0, 0, .18), right[:, -1] - (0, 0, .18)]), .85)
    for x0, x1, w, z0, z1 in ((-4.6, 4.2, 1.7, 1.7, 3.5), (-3.8, 1.8, 1.4, 3.5, 4.75)):
        b.box('cream', (x0, -w, z0), (x1, w, z1), .16, .95), b.box('cream', (x0 - .3, -w - .22, z1 - .02), (x1 + .5, w + .22, z1 + .12), .05, .9), b.box('turquoise', (x0 - .32, -w - .24, z1 + .02), (x1 + .52, w + .24, z1 + .07), .01, .9)
        for side in (-1, 1):
            for x in np.arange(x0 + .5, x1 - .9, 1.35): b.box('rubber', (x, side * w - .03, z0 + .72), (x + .95, side * w + .03, z1 - .35), .02, .5), b.rod('steel', [(x, side * (w + .03), z0 + .72), (x + .95, side * (w + .03), z0 + .72), (x + .95, side * (w + .03), z1 - .35), (x, side * (w + .03), z1 - .35)], .025, 5, closed=True)
    b.rod('steel', [(-1.2, 0, 4.8), (-1.5, 0, 8.6)], np.array((.09, .04)), 7), b.rod('steel', [(-1.9, -1.1, 7.4), (-1.0, 1.1, 7.4)], .03, 5)
    for side in (left, right):
        line = side[8:, -1]
        for h in (.45, .85): b.rod('steel', line + (0, 0, h), .022, 5)
        for p in line[::2]: b.rod('steel', [p, p + (0, 0, .87)], .022, 5)
    for _, line in lettering('SOLVENT', .95): b.rod('red', [(-1.2 + v, -u * .62, 4.90) for u, v in line], .05, 6)      # on her roof, for the helicopter
    whole = Build(676)
    whole.add(b, (0, 0, .35), turn('x', 54) @ turn('y', 7))
    beard = whole.chance
    for x in np.linspace(-7, 7, 22): whole.rod('slime', [(x, 1.6 + beard.uniform(-.3, .3), .55), (x + .1, 1.7, .1), (x + beard.uniform(-.3, .3), 1.7, -.7)], (.05, .04, .01), 5)
    whole.solid_box((-8.5, -2.5, -2), (8., 2.5, 2.6))
    return whole


def hut():
    """A lifeguard's hut on its long legs. The water has come to the floor; the board says who is on duty."""
    b = Build(680)
    for x in (-1.7, 1.7):
        for y in (-1.5, 1.5): b.rod('planks', [(x * 1.25, y * 1.25, -9), (x, y, 1.1)], .13, 8, .8)
        b.rod('planks', [(x * 1.1, -1.7, -2.4), (x, 1.5, .8)], .06, 6, .7)
    for n in range(13): b.box('planks', (-2.5 + .385 * n, -2.5, 1.1), (-2.5 + .385 * n + .36, 2.4 - .5 * (n == 9), 1.17), .01, .7 + .3 * b.chance.random())
    for n in range(9):                                                     # striped boards
        z = 1.17 + .25 * n
        for low, high in (((-1.6, 1.36, z), (1.6, 1.42, z + .24)), ((-1.6, -1.3, z), (-1.54, 1.4, z + .24)), ((1.54, -1.3, z), (1.6, 1.4, z + .24))):
            if not (n in (4, 5, 6) and low[0] > 1): b.box('red' if n % 2 else 'cream', low, high, .008, .75 + .25 * b.chance.random())
    for low, high in (((-1.6, -1.36, 1.17), (-.9, -1.3, 3.4)), ((.5, -1.36, 1.17), (1.6, -1.3, 3.4)), ((-.9, -1.36, 3.05), (.5, -1.3, 3.4))): b.box('cream', low, high, .01, .85)
    roof = np.array([[(-2.1, -2.2, 3.30), (0, -2.2, 4.25), (2.1, -2.2, 3.30)], [(-2.1, 1.9, 3.30), (0, 1.9, 4.25), (2.1, 1.9, 3.30)]])
    b.sheet('tin', roof, 1.), b.sheet('planks', (roof - (0, 0, .06))[::-1], .5)
    for x in (-2.4, 2.4): b.rod('planks', [(x, -2.4, 1.15), (x, -2.4, 2.1), (x, 2.3, 2.05)], .045, 6)
    b.box('cream', (.62, -1.42, 1.95), (1.5, -1.37, 2.75), .01, 1.)
    for word, z in (('ON DUTY', 2.52), ('NOBODY', 2.18)):
        for _, line in lettering(word, .115): b.rod('rubber', np.c_[line[:, 0] + 1.06, np.full(len(line), -1.43), line[:, 1] + z], .009, 5)
    b.rod('steel', [(-1.9, -2.2, 1.1), (-1.95, -2.2, 5.6)], .035, 6), b.sheet('red', [[(-1.93, -2.2, 5.5), (-1.94, -2.2, 4.9)], [(-1.4, -2.32, 5.3), (-1.42, -2.3, 4.75)], [(-1.05, -2.15, 5.0), (-.9, -2.2, 4.7)]], .8)
    whole = Build(681)
    whole.add(b, (0, 0, -.35), turn('x', 5) @ turn('y', -7))
    whole.solid_box((-2.2, -2.2, -8), (2.2, 2.2, 1.0))
    return whole


def drifting():
    """(kind, x, y, turn): most of it lies against walls and in corners, some in the open street."""
    chance, found = np.random.default_rng(655), []
    walls = [(x, y, 12.) for _, (x, y), *_ in HOTELS.values()] + [(-21., 32., 14.5), (23., 37., 11.5), (3., 81., 17.)]
    kinds = [k for k, many in enumerate((6, 2, 3, 3, 3, 3, 3, 2, 11, 11, 10)) for _ in range(many)]
    chance.shuffle(kinds)
    while len(found) < len(kinds):
        if chance.random() < .7:
            x, y, r = walls[chance.integers(len(walls))]
            a, off = chance.uniform(0, 6.28), r + chance.uniform(-1.5, 4)
            x, y = x + off * np.cos(a), y + off * np.sin(a)
        else: x, y = chance.uniform(-70, 70), chance.uniform(-100, 90)
        if any(np.hypot(x - a, y - c) < 9 for _, a, c, _ in found) or -8 < x < 10 and 20 < y < 48 or abs(x - 3) < 3 and y < 0: continue
        found.append((kinds[len(found)], x, y, chance.uniform(0, 360)))
    return found


def h_shade(z): return .8 + .2 * np.sin(17 * z + 1)


# Name: (how it is made, place, turn, lean). Nobody lives in the tower that leans: it holds on to its neighbour, and boats go under it.
HOTELS = {
    'Paradise': (paradise, (-58., 6.), 0, 0), 'Vista': (vista, (-62., 52.), 0, 0), 'Coral': (coral, (-24., 74.), 0, 0), 'Commodore': (commodore, (46., 10.), 180, 0), 'Floridian': (floridian, (52., 60.), 0, 0),
    'Tower': (lambda: plain_tower(620, 24, 24, 44, 'cream', 'pink', (1.3, 1.1, .9, 2.7), (4, 4, 4, 4), 'ribs', 'crown', 'EMPRESS'), (-44., 112.), 0, 0),
    'Leaning': (lambda: plain_tower(621, 22, 19, 30, 'mint', 'cream', (4.4, .5, 1., 2.4), (0, 0, 0, 0), 'all', 'flat', 'REGAL', (40,), ('e', 5., 9.)), (20., 124.), 12, -9),
    'Biscayne': (lambda: plain_tower(622, 26, 22, 37, 'pink', 'mint', (1.5, 1.9, .9, 2.5), (0, 5, 0, 5), 'stripes', 'drum', 'BISCAYNE', (30,), ('e', 8., 13.)), (-90., 98.), 0, 0),
    'Sirena': (lambda: plain_tower(623, 22, 20, 22, 'mint', 'cream', (2.6, 1.1, 1., 2.5), (0, 0, 0, 6), 'stripes', 'arch', 'SIRENA', (12,), ('w', 4., 9.)), (84., 34.), -14, 0),
    'Royal': (lambda: plain_tower(624, 28, 24, 51, 'cream', 'turquoise', (1.2, 2., .8, 2.8), (0, 0, 0, 0), 'ribs', 'crown', 'ROYAL', (50,), None, (13.6, 27.2)), (92., 98.), 0, 0),
    'Dune': (lambda: plain_tower(625, 18, 16, 6.8, 'mint', 'pink', (2.3, 1.2, 1., 2.5), (5, 0, 0, 5), 'all', 'flat', 'DUNE'), (-30., -34.), 24, 0),
    'Tides': (lambda: plain_tower(626, 20, 18, 13.6, 'cream', 'red', (1.7, 1.2, 1., 2.5), (0, 0, 5, 0), 'all', 'arch', 'TIDES', (8,)), (36., -32.), -8, 0),
    'Majestic': (lambda: plain_tower(627, 22, 20, 20.4, 'pink', 'cream', (3.2, .6, 1.1, 2.4), (0, 6, 6, 0), 'stripes', 'steps', 'MAJESTIC', (22,), ('w', 6., 11.)), (-74., -42.), 0, 0),
    'Atlantic': (lambda: plain_tower(628, 24, 22, 27.2, 'mint', 'red', (1.4, 1.5, .9, 2.6), (3, 0, 3, 0), 'ribs', 'drum', 'ATLANTIC', (19,), None, (6.8, 17.)), (80., -46.), 6, 0)}
# The rest of the city, only outlines in the haze: (one of the towers above, place, turn).
FARTHER = (('Biscayne', (-136., 20.), 80), ('Tower', (-140., 140.), 30), ('Atlantic', (-128., -60.), 95), ('Majestic', (-118., 60.), 170), ('Royal', (10., 172.), 60), ('Vista', (-100., 160.), 45), ('Coral', (66., 150.), 120), ('Biscayne', (140., 130.), 20), ('Tower', (138., 60.), 100),
           ('Majestic', (132., 0.), 80), ('Vista', (146., -44.), 10), ('Tides', (-104., -128.), 60), ('Sirena', (112., -124.), 150), ('Dune', (52., -120.), 100), ('Royal', (-168., 80.), 90), ('Atlantic', (168., 30.), 200), ('Tides', (-50., 158.), 200), ('Floridian', (100., 164.), 90))
# What stands where there is no house: something to steer by in every empty corner.
SIGHTS = (('Wheel', (-118., -14.), 32), ('Yacht', (129., -108.), 118), ('Hut', (34., -122.), 200), ('Hut', (-84., -112.), 20))
BUS = (14., -62., 12.)
LAMPS = (-51.4, 3.7, 5.2), (12.9, -61.4, 1.3)               # where somebody still has a light: a room of the Paradise, the bus


def all_hotels():
    b = Build()
    for make, (x, y), way, lean in HOTELS.values(): b.add(make(), (x, y, 0), turn('z', way) @ turn('y', lean))
    b.add(bus(), (*BUS[:2], 0), turn('z', BUS[2]))
    return b


def models():
    """{name: how it is made} of everything here, in the order of its forms."""
    def leaning(make, lean):
        b = Build()
        b.add(make(), turned=turn('y', lean))
        return b
    return {**{name: (lambda make=make, lean=lean: leaning(make, lean)) for name, (make, _, _, lean) in HOTELS.items()}, 'Bus': bus, 'Span': span, 'BrokenSpan': broken_span, 'GateSpan': gate_span, 'TornSpan': torn_span, 'Wheel': wheel, 'Yacht': yacht, 'Hut': hut, **{f'Wrack{n}': (lambda n=n: wrack(n)) for n in range(KINDS)}}


def standing():
    """(name, place, turn) of everything here, in the order of its forms."""
    return [*((name, (*at, 0), way) for name, (_, at, way, _) in HOTELS.items()), *((name, (*at, 0), way) for name, at, way in (*FARTHER, *SIGHTS)), ('Bus', (*BUS[:2], 0), BUS[2]),
            *((name, (x, y, 0), way) for name, x, y, way in spans()), *((f'Wrack{kind}', (x, y, 0), way) for kind, x, y, way in drifting())]


def lineup():
    """The nearest ones side by side, to look at."""
    b = Build()
    for n, make in enumerate((commodore, paradise, vista, coral, floridian)): b.add(make(), (n * 34, 0, 0))
    b.add(bus(), (20, -22, 0), turn('z', 12))
    return b


def flotsam():
    """What drifts and what one steers by, side by side, to look at."""
    b = Build()
    for n in range(KINDS): b.add(wrack(n), (n % 6 * 4.4, -(n // 6) * 4.6, 0))
    b.add(hut(), (34, 4, 0), turn('z', 20)), b.add(yacht(), (54, 6, 0), turn('z', -20)), b.add(wheel(), (90, 20, 0), turn('z', 20))
    return b


def towers():
    """The high ones side by side, to look at."""
    b = Build()
    for n, name in enumerate(('Tower', 'Royal', 'Atlantic', 'Biscayne', 'Majestic', 'Sirena')): b.add(HOTELS[name][0](), (n * 40, 0, 0), turn('z', (0, -35, -35, -50, 40, 40)[n]))
    return b
