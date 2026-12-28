"""The swamp west of Miami: black water, cypresses with moss, sawgrass, the boat stand on stilts, and the nest of the gators.

Metres; x is east, y is north, the water stands at 0. The nest is in the middle.
"""
import numpy as np

import airboat
from kit.building import Build, lattice, turn
from kit.surfaces import MATERIALS

HALF = 117.                               # from the middle to the edge of what is built
NEST, HUT, HUT_TURN = np.array((0., 14.)), np.array((25., -13.)), 24.
CAMP = np.array((27., -34.))               # a dry hummock where the skinners sleep
DECK = 1.15                               # height of the boards of the stand
WAY_IN = np.array(((-20., -117.), (-12., -84.), (-2., -58.), (6., -36.), (4., -18.), (-14., -7.), (-36., -2.), (-62., 10.), (-90., 4.), (-117., 12.)))      # the deep channel
CHANNEL = np.vstack([(-20., -500.), WAY_IN, (-500., 12.)])           # and how it goes on, out of sight


# ---- the ground ----

LUCK = np.random.default_rng(404).random((64, 64))


def lumps(x, y, wide, seed=0):
    """Soft hills, -1 to 1, about ``wide`` metres across."""
    x, y = np.asarray(x) / wide + 31.7 + seed * 5.3, np.asarray(y) / wide + 17.2 + seed * 9.1
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    f, g = x - i, y - j
    f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g)
    at = lambda a, b: LUCK[a % 64, b % 64]
    return 2 * ((at(i, j) * (1 - f) + at(i + 1, j) * f) * (1 - g) + (at(i, j + 1) * (1 - f) + at(i + 1, j + 1) * f) * g) - 1


def beside(x, y, line):
    """How far a place is from a line."""
    far = np.full(np.shape(x), 1e9)
    for a, b in zip(line, line[1:]):
        t = np.clip(((x - a[0]) * (b - a)[0] + (y - a[1]) * (b - a)[1]) / ((b - a) ** 2).sum(), 0, 1)
        far = np.minimum(far, np.hypot(x - a[0] - t * (b - a)[0], y - a[1] - t * (b - a)[1]))
    return far


def ease(v, a, b):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ground(x, y):
    """Height of the ground. Most of it lies a little under water; hummocks stand out, and the channel is deep."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    high = -.62 + .85 * lumps(x, y, 21) + .30 * lumps(x, y, 8, 1) + .08 * lumps(x, y, 3, 2)
    bank = np.hypot((x - NEST[0]) / 1.35, y - NEST[1] - 1) + 1.6 * lumps(x, y, 7, 3)
    high = high + (.95 + .14 * lumps(x, y, 4, 4) - high) * (1 - ease(bank, 8.5, 16.))
    stand = np.hypot(x - HUT[0], y - HUT[1])
    high = high + (-.95 - high) * (1 - ease(stand, 6, 11))
    camp = np.hypot(x - CAMP[0], y - CAMP[1]) + 1.2 * lumps(x, y, 6, 12)
    high = high + (.52 + .08 * lumps(x, y, 4, 13) - high) * (1 - ease(camp, 5.2, 11.5))
    deep = beside(x, y, CHANNEL) + .8 * lumps(x, y, 6, 5)
    return high + (-2.35 - high) * (1 - ease(deep, 3.2, 9.5))


# ---- what grows ----

def card(b, material, foot, up, across, places=(0, 0, 1, 1), bend=0., rows=3, shade=(1., 1.), light=(0, 0, 1.)):
    """A leaf picture on a sheet that begins at ``foot`` and goes along ``up``; ``across`` is its half width. Seen from both sides, and
    lit from the direction ``light``, because leaves take light from everywhere. ``shade``: at its foot and at its end."""
    foot, up, across = (np.asarray(v, float) for v in (foot, up, across))
    out = np.cross(across, up)
    out /= np.linalg.norm(out)
    t = np.linspace(0, 1, rows)[:, None]
    middle = foot + up * t + out * bend * t ** 2
    points = np.stack([middle - across, middle + across], 1).reshape(-1, 3)
    u0, v0, u1, v1 = places
    uv = np.stack([np.tile((u0, u1), rows), np.repeat(v1 + (v0 - v1) * t[:, 0], 2)], 1)
    normal = np.tile(np.asarray(light) / np.linalg.norm(light), (len(points), 1))
    faces = lattice(rows, 2)
    dark = np.repeat(shade[0] + (shade[1] - shade[0]) * t[:, 0], 2)
    b.points(material, np.r_[points, points], np.r_[normal, normal], np.r_[uv, uv], np.r_[faces, faces[:, ::-1] + len(points)], np.r_[dark, dark * .92])


def stem(b, material, rows, shade=1.):
    """A trunk out of rings: rows of places round it, the last place of a ring on the first."""
    rows = np.asarray(rows, float)
    n = np.cross(np.gradient(np.concatenate([rows[:, -2:-1], rows, rows[:, 1:2]], 1), axis=1)[:, 1:-1], np.gradient(rows, axis=0))
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    metres = MATERIALS[material][1]
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(rows.mean(1), axis=0), axis=1))] / metres
    round_ = max(1, round(np.linalg.norm(np.diff(rows[len(rows) // 3], axis=0), axis=1).sum() / metres))
    uv = np.stack(np.broadcast_arrays(np.linspace(0, round_, rows.shape[1])[None], -along[:, None]), -1)
    b.points(material, rows.reshape(-1, 3), n.reshape(-1, 3), uv.reshape(-1, 2), lattice(*rows.shape[:2]), np.broadcast_to(np.asarray(shade).reshape(-1, 1) if np.ndim(shade) else shade, rows.shape[:2]).reshape(-1))


def limb(b, at, aim, long, thick, chance, forks=2):
    """A bare branch that claws upward and splits again and again."""
    line = [np.asarray(at, float)]
    for _ in range(6):
        aim = aim + chance.normal(0, .17, 3) + (0, 0, .07)
        aim = aim / np.linalg.norm(aim)
        line.append(line[-1] + aim * long / 6)
    b.rod('bark', line, thick * np.linspace(1, .5 if forks else .12, 7), 7 if forks > 1 else 5, .72, caps=False)
    if not forks: return
    for n, off in zip((3, 5, 6), (1, -1, .3)):
        aside = np.cross(aim, chance.normal(0, 1, 3))
        limb(b, line[n], aim + aside / np.linalg.norm(aside) * off * chance.uniform(.7, 1.2), long * chance.uniform(.45, .68), thick * .5, chance, forks - 1)


def claw(seed, high=13., foot=1.5):
    """A cypress that has been dead for a hundred years and still stands: no leaf, no bark to speak of, only arms."""
    b, chance = cypress(seed, high, foot, dead=True), np.random.default_rng(seed + 1)
    for z in np.linspace(high * .36, high * .93, 9):
        way = chance.uniform(0, 2 * np.pi)
        limb(b, (0, 0, z), np.array((np.cos(way), np.sin(way), chance.uniform(.1, .6))), chance.uniform(2.8, 4.6), .15, chance)
    return b


def shelf(b, at, way, wide):
    """Foxfire: a fungus that grows on dead wood like a small shelf, and glows."""
    a, r = np.radians(np.linspace(-90, 90, 8)) + way, np.array((0., .7, 1., .8, 0.))
    lift = np.array((.30, .24, .03, -.05, 0.)) * wide
    ring = 1 + .10 * np.sin(5 * a + at[2] * 9)
    points = np.stack([at[0] + wide * r[:, None] * ring * np.cos(a), at[1] + wide * r[:, None] * ring * np.sin(a), at[2] + np.repeat(lift[:, None], 8, 1)], -1)
    normal = np.stack([np.cos(a) * r[:, None], np.sin(a) * r[:, None], np.repeat(np.sign(lift + 1e-6)[:, None], 8, 1)], -1)
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    b.points('foxfire', points.reshape(-1, 3), normal.reshape(-1, 3), (points[..., :2] / .4).reshape(-1, 2), lattice(5, 8), np.repeat((.55, .7, 1.1, 1.1, .7), 8))


def drape(b, at, way, chance, long):
    """Moss that hangs from a branch."""
    turned = np.radians(way + chance.normal(0, 25))
    wide = chance.uniform(.35, .8)
    left = chance.uniform(0, 1 - wide)
    card(b, 'beard', at, (chance.normal(0, .08), chance.normal(0, .08), -long), np.array((np.cos(turned), np.sin(turned), 0)) * wide * .8, (left, 1, left + wide, 0), chance.normal(0, .15), 4, (.72, 1.05), (.3, .2, .9))


def cypress(seed, high=17., foot=1.15, dead=False):
    """A bald cypress: a foot that spreads into ridges, a flat crown, and moss on every branch."""
    b, chance = Build(seed), np.random.default_rng(seed)
    heights = np.r_[np.linspace(-2.6, 0, 6)[:-1], np.linspace(0, 1, 9)[:-1] ** 1.3 * 3.4, np.linspace(3.4, high, 11)]
    angle = np.linspace(0, 2 * np.pi, 41)
    trunk = .30 * foot                                                     # its half width above the foot
    folds, phase, size = chance.integers(6, 9), chance.uniform(0, 6, 3), chance.uniform(.6, 1.2, 3)
    lean = np.cumsum(chance.normal(0, .10, (len(heights), 2)), 0) * np.clip(heights / 6, 0, 1.4)[:, None]
    rows = []
    for z, off in zip(heights, lean):
        down = np.exp(-max(z, 0) / (1.17 * foot))
        ridge = np.abs(np.sin(folds / 2 * angle + phase[0] + .25 * np.sin(2 * angle + phase[1]))) ** .8 * size[0] + .35 * np.sin(3 * angle + phase[2])
        r = (trunk * (1 - .72 * max(z, 0) / high) + .02 * np.sin(5 * angle + z)) + (foot - trunk) * down * (.55 + .55 * ridge) * (1 + .18 * max(0, -z))
        rows.append(np.c_[off[0] + r * np.cos(angle), off[1] + r * np.sin(angle), np.full(41, z)])
    if dead:                                                               # the wind has broken it off: splinters
        rows[-1][:, 2] += chance.uniform(-.9, .9, 41) * np.r_[np.ones(40), 0]
        rows[-1][-1] = rows[-1][0]
    stem(b, 'bark', rows, np.clip(.62 + .16 * np.maximum(heights, -1), .45, 1))
    middle = lambda z: np.array((*(np.interp(z, heights, lean[:, k]) for k in (0, 1)), z))
    for z in np.linspace(high * (.34 if dead else .40), high * .97, 7 if dead else round(high)):
        way, part = chance.uniform(0, 360), z / high
        long = chance.uniform(1.0, 2.6) if dead else chance.uniform(2.6, 4.2) * (.75 + .5 * part)
        t = np.linspace(0, 1, 7)
        aim = np.array((np.cos(np.radians(way)), np.sin(np.radians(way)), 0))
        line = middle(z) + aim * (t * long)[:, None] + np.c_[np.zeros((7, 2)), .30 * long * t - .42 * long * t ** 2] + np.r_[[(0, 0, 0)], np.cumsum(chance.normal(0, .05, (6, 3)), 0)] * long / 3
        b.rod('bark', line, .074 * foot * (1 - .8 * t) * (1.2 - .4 * part), 6, .8, caps=False)
        aside = np.cross((0, 0, 1.), aim)
        if not dead:
            for n in range(1, 7):
                for side in (-1, 1):
                    long_ = chance.uniform(1.1, 1.75) * (1 - .25 * abs(n - 4) / 3)
                    leaf = aim * .55 + aside * side * chance.uniform(.55, 1.) + (0, 0, chance.uniform(-.35, .18))
                    leaf *= long_ / np.linalg.norm(leaf)
                    flat = np.cross(leaf, (chance.normal(0, .35), chance.normal(0, .35), 1.))
                    card(b, 'needles', line[n], leaf, flat / np.linalg.norm(flat) * long_ * .46, bend=-chance.uniform(.05, .35), shade=(.6, 1.05), light=(aim[0] * .4, aim[1] * .4, 1))
        for _ in range(2 if dead else 4):
            n = chance.integers(1, 7)
            drape(b, line[n] - (0, 0, .02), way, chance, chance.uniform(.8, 2.7))
    ring = np.linspace(0, 2 * np.pi, 9)[:-1]                               # people and gators bump against a plain post
    for low, top, wide in ((-2.6, .9, foot * .82), (.9, 5., trunk * 1.25)):
        p = np.r_[np.c_[wide * np.cos(ring), wide * np.sin(ring), np.full(8, low)], np.c_[wide * np.cos(ring) * .8, wide * np.sin(ring) * .8, np.full(8, top)]]
        b.solids.append((p, np.array([f for k in range(8) for f in ((k, (k + 1) % 8, k + 8), ((k + 1) % 8, (k + 1) % 8 + 8, k + 8))] + [(8, 8 + k, 9 + k) for k in range(1, 7)])))
    return b


def knee(b, at, high, chance):
    """A root that comes up for air beside a cypress."""
    angle, t = np.linspace(0, 2 * np.pi, 13), np.array((0, .15, .4, .7, .88, .97, 1.))
    wide = high * chance.uniform(.20, .30) * np.array((1.5, 1.1, .75, .55, .45, .26, .02))
    lean, bumps = chance.normal(0, .10, 2) * high, chance.uniform(0, 6)
    rows = [np.c_[at[0] + lean[0] * s + r * (1 + .22 * np.sin(3 * angle + bumps + s)) * np.cos(angle), at[1] + lean[1] * s + r * (1 + .22 * np.sin(3 * angle + bumps + s)) * np.sin(angle), np.full(13, at[2] - .25 + (high + .25) * s)] for s, r in zip(t, wide)]
    stem(b, 'bark', rows, .55 + .5 * t)


def sawgrass(b, at, high, chance):
    for way in np.linspace(0, 180, 4)[:-1] + chance.uniform(0, 60):
        a = np.radians(way)
        side = np.array((np.cos(a), np.sin(a), 0)) * high * chance.uniform(.42, .55)
        card(b, 'blades', np.asarray(at) - (0, 0, .12), (chance.normal(0, .10), chance.normal(0, .10), high), side, bend=chance.normal(0, .22), shade=(.45, 1.1), light=(.25, -.2, 1))


def fern(b, at, chance):
    """Leaves that arch out of one foot."""
    long, first = chance.uniform(.55, 1.15), chance.uniform(0, 360)
    for n in range(chance.integers(5, 9)):
        a, rise = np.radians(first + 47 * n + chance.normal(0, 9)), chance.uniform(.55, 1.25)
        aim = np.array((np.cos(a), np.sin(a), rise)) * long / np.hypot(1, rise)
        side = np.array((np.sin(a), -np.cos(a), 0)) * long * .26
        card(b, 'fern', np.asarray(at) - (0, 0, .04), aim, side, (.22, 0, .78, 1), bend=chance.uniform(.22, .5) * long, rows=5, shade=(.45, 1.1), light=(.2, -.2, 1))


def floats(b, material, at, half, chance, z, places=(0, 0, 1, 1), shade=1.):
    a = chance.uniform(0, 2 * np.pi)
    up, side = np.array((np.cos(a), np.sin(a), 0)) * half, np.array((np.sin(a), -np.cos(a), 0)) * half
    card(b, material, np.array((*at, z)) - up, up * 2, side, places, rows=2, shade=(shade, shade))


def trees():
    """Where the cypresses stand: (which, x, y, turn, size). Thick towards the edge, with a clearing round the nest and the stand."""
    chance, found = np.random.default_rng(77), [(0, -9.8, 21.5, 40, 1.15), (1, 11.2, 23.4, 200, 1.05), (2, -13.6, 9.2, 90, .95), (3, 13.9, 11.6, 10, 1.), (0, 2.4, 28.2, 300, 1.2), (1, 33.4, -4.6, 120, 1.)]
    for _ in range(6000):
        x, y = chance.uniform(-HALF + 4, HALF - 4, 2)
        z, far = ground(x, y), np.hypot(x, y - 5)
        if len(found) >= 260: break
        if not -1.4 < z < .75 or far < 17 or np.hypot(x - HUT[0], y - HUT[1]) < 12 or np.hypot(x - CAMP[0], y - CAMP[1]) < 7: continue
        kind = int(chance.choice(6, p=(.27, .24, .20, .08, .11, .10)))
        if beside(x, y, WAY_IN) < 6.5 or min(np.hypot(x - t[1], y - t[2]) - (2.2 if 4 in (kind, t[0]) else 0) for t in found) < (4.6 if far > 45 else 6.): continue
        if lumps(x, y, 26, 7) < -.25 and far < 80: continue
        found.append((kind, x, y, chance.uniform(0, 360), chance.uniform(.8, 1.25)))
    return found


def trees_beyond():
    """The same swamp goes on past the edge of what is walked, thinner, as only outlines in the haze are seen of it."""
    chance, found, end = np.random.default_rng(78), [], HALF + 58
    near = [t for t in trees() if max(abs(t[1]), abs(t[2])) > HALF - 15]
    for _ in range(4000):
        x, y = chance.uniform(-end, end, 2)
        if len(found) == 210: break
        if max(abs(x), abs(y)) < HALF or not -1.4 < ground(x, y) < .75 or beside(x, y, CHANNEL) < 7: continue
        if min(np.hypot(x - t[1], y - t[2]) for t in near + found) < 5.5: continue
        found.append((int(chance.choice((0, 1, 2, 4, 5))), x, y, chance.uniform(0, 360), chance.uniform(.8, 1.25)))
    return found


CYPRESSES = (301, 17., 1.15), (302, 14.5, .95), (303, 19., 1.3), (304, 9., 1., True), (305, 26., 2.7)      # the last is the grandmother; after her comes the claw


def kinds(): return [cypress(*kind) for kind in CYPRESSES] + [claw(306)]


def fallen():
    """Where dead trunks lie, between those that stand: (x, y, turn, size)."""
    chance, found = np.random.default_rng(79), []
    for _, x, y, _, _ in trees()[6:]:
        p, q = x + chance.normal(0, 3), y + chance.normal(0, 3)
        if len(found) < 26 and chance.random() < .16 and -.7 < ground(p, q) < .5 and beside(p, q, WAY_IN) > 7 and np.hypot(p - CAMP[0], q - CAMP[1]) > 8: found.append((p, q, chance.uniform(0, 360), chance.uniform(.65, 1.5)))
    return found


TILES = 12                                # undergrowth lies in so many pieces along each side


def undergrowth():
    """Everything low, in square pieces that follow the ground: {(column, row): Build}. Places in metres from the middle of all."""
    chance, made = np.random.default_rng(91), {}
    wide = 2 * HALF / TILES
    piece = lambda x, y: made.setdefault((int((x + HALF) // wide), int((y + HALF) // wide)), Build(1))
    inside = lambda x, y: abs(x) < HALF - 1 and abs(y) < HALF - 1
    clear = lambda x, y: np.hypot((x - NEST[0]) / 1.2, y - NEST[1] + 2) > 6.5 and np.hypot(x - HUT[0], y - HUT[1]) > 6.2 and np.hypot(x - CAMP[0], y - CAMP[1]) > 5.6
    for kind, x, y, _, size in trees():
        foot = size * (CYPRESSES[kind][2] if kind < 5 else 1.5)
        if chance.random() < (.8 if kind in (3, 5) else .16) and inside(x, y):       # foxfire winds up a trunk, on dead ones most
            way, high = chance.uniform(0, 2 * np.pi), float(ground(x, y)) + chance.uniform(.7, 1.2)
            for n in range(chance.integers(5, 15)):
                up = high + .19 * n + chance.normal(0, .05)
                out = foot * (.30 + .50 * np.exp(-(up - ground(x, y)) / (1.17 * foot)))
                turned = way + .22 * n + chance.normal(0, .25)
                shelf(piece(x, y), (x + out * np.cos(turned), y + out * np.sin(turned), up), turned, chance.uniform(.07, .19))
        for _ in range(chance.integers(6, 14)):                            # ferns in its shade
            a, r = chance.uniform(0, 2 * np.pi), foot + chance.uniform(.2, 3.2)
            p, q = x + r * np.cos(a), y + r * np.sin(a)
            if inside(p, q) and ground(p, q) > -.06 and clear(p, q): fern(piece(p, q), (p, q, float(ground(p, q))), chance)
        for _ in range(chance.integers(4, 11)):
            a, r = chance.uniform(0, 2 * np.pi), foot + chance.uniform(.2, 2.5) * size
            p, q = x + r * np.cos(a), y + r * np.sin(a)
            z = float(ground(p, q))
            if inside(p, q) and z > -1.1 and clear(p, q): knee(piece(p, q), (p, q, z), max(.22, -z) + chance.uniform(.15, .75), chance)
        for _ in range(3):
            p, q = x + chance.normal(0, 1.8), y + chance.normal(0, 1.8)
            z = float(ground(p, q))
            if inside(p, q) and z > .05: floats(piece(p, q), 'litter', (p, q), chance.uniform(.8, 1.4), chance, z + .03, shade=.9)
    count = 0
    while count < 1500:                                                    # sawgrass grows in stands
        x, y = chance.uniform(-HALF + 1, HALF - 1, 2)
        z = float(ground(x, y))
        if chance.random() > .25 + .75 * np.exp(-np.hypot(x, y) / 45): continue
        if lumps(x, y, 9, 6) < .05 or not -.75 < z < .7 or not clear(x, y): continue
        count += 1
        sawgrass(piece(x, y), (x, y, z), max(0, -z) + chance.uniform(.9, 1.9), chance)
    for x, y in chance.uniform(-70, 70, (2600, 2)):
        z = float(ground(x, y))
        if z > -.18: continue
        if lumps(x, y, 11, 8) > .12:                                       # lilies in quiet water
            quarter = int(chance.choice((0, 1, 2, 3), p=(.36, .30, .22, .12)))
            u, v = (quarter % 2) / 2, .5 - (quarter // 2) / 2
            floats(piece(x, y), 'pads', (x, y), chance.uniform(.16, .34) * (.6 if quarter == 3 else 1), chance, .025 + chance.uniform(0, .02), (u, 1 - v - .5, u + .5, 1 - v))
        elif lumps(x, y, 14, 9) > .15: floats(piece(x, y), 'weed', (x, y), chance.uniform(.9, 1.8), chance, .017 + chance.uniform(0, .006))
    return made


def log():
    """A fallen cypress, hollow, half in the mud. Gators lie on it."""
    b, chance = Build(5), np.random.default_rng(5)
    angle = np.linspace(0, 2 * np.pi, 29)
    line = np.c_[np.linspace(-3.6, 3.6, 13), .12 * np.sin(np.linspace(0, 4, 13)), .26 + .05 * np.sin(np.linspace(0, 7, 13))]
    r = np.linspace(.50, .34, 13)[:, None] * (1 + .07 * np.sin(5 * angle + 1) + .05 * np.sin(9 * angle)) * (1 + .05 * chance.normal(0, 1, (13, 1)))
    ring = lambda r: np.stack([np.repeat(line[:, :1], 29, 1), line[:, 1:2] + r * np.cos(angle), line[:, 2:3] + r * np.sin(angle)], -1)
    outer, inner = ring(r), ring(r * .72)
    outer[0, :, 0] += np.r_[chance.uniform(-.25, .25, 28), 0]
    outer[0, -1], inner[0, :, 0] = outer[0, 0], outer[0, :, 0]
    stem(b, 'bark', outer[:, ::-1], .9), stem(b, 'bark', inner[:4], (.8, .5, .3, .1))
    b.points('planks', np.r_[outer[0], inner[0]], np.tile((-1., 0, 0), (58, 1)), np.r_[outer[0], inner[0]][:, 1:], lattice(2, 29), .8)
    b.points('planks', np.r_[outer[-1], [line[-1]]], np.tile((1., 0, 0), (30, 1)), np.r_[outer[-1], [line[-1]]][:, 1:], [(k, k + 1, 29) for k in range(28)], .8)
    for x, way in ((-1.2, 50), (.9, 110), (2.1, 75)):
        a = np.radians(way)
        t = np.linspace(0, 1, 7)                                           # a stump of a branch, bent and broken off
        long = chance.uniform(.45, .8)
        way_out = np.c_[x + .30 * t ** 2 * long + chance.normal(0, .012, 7), np.cos(a) * t * long, .42 + np.sin(a) * t * long + chance.normal(0, .010, 7)]
        b.rod('bark', way_out, .105 * (1 - .55 * t) * np.r_[1.35, np.ones(5), .35], 12, .9)
    for _ in range(3): drape(b, (chance.uniform(-2.5, 2.5), chance.choice((-.42, .42)), .55), 0, chance, .55)
    b.solid_box((-3.5, -.36, -.3), (3.5, .36, .62))
    return b


def nest():
    """Where the gators breed: a mound of reeds and boards, the bones of those they ate, and eggs that shine from inside.
    Gives the mound and the eggs apart, because the eggs glow."""
    b, eggs, chance = Build(9), Build(10), np.random.default_rng(9)
    angle, t = np.linspace(0, 2 * np.pi, 49), np.linspace(0, 1, 13)
    height = .85 * np.array([0, .12, .28, .45, .61, .76, .88, .96, 1., .94, .82, .74, .70])
    r = 2.7 * (1 - t) ** .8 * (1 + .08 * np.sin(4 * angle[:, None] + 1) + .05 * np.sin(9 * angle[:, None]))
    rows = np.stack([r.T * np.cos(angle), r.T * np.sin(angle), np.repeat(height[:, None], 49, 1) - .08 + .05 * np.sin(11 * angle + 9 * t[:, None])], -1)
    rows[:, -1] = rows[:, 0]
    stem(b, 'mud', rows, .85)
    for n in range(230):                                                   # reeds and sticks, laid round
        a, at = chance.uniform(0, 2 * np.pi), chance.uniform(.05, .82)
        r, z = 2.7 * (1 - at) ** .8, np.interp(at, t, height)
        way = np.array((-np.sin(a), np.cos(a), 0)) + np.array((np.cos(a), np.sin(a), 0)) * chance.normal(0, .5) + (0, 0, chance.normal(0, .16))
        long, middle = chance.uniform(.35, 1.0), np.array((r * np.cos(a), r * np.sin(a), z + .02))
        b.rod('planks' if n % 3 else 'bark', middle + way * np.linspace(-long, long, 4)[:, None] - np.c_[np.zeros((4, 2)), .22 * np.linspace(-1, 1, 4) ** 2 * long], chance.uniform(.010, .030), 5, chance.uniform(.6, 1.05))
    for _ in range(26):                                                    # dead sawgrass
        a, r = chance.uniform(0, 2 * np.pi), chance.uniform(1.3, 2.7)
        floats(b, 'litter', (r * np.cos(a), r * np.sin(a)), .55, chance, np.interp(1 - (r / 2.7) ** 1.25, t, height) + .05)
    for n in range(11):                                                    # eggs as long as an arm, in a hollow
        a, r = n * 2.4, .13 * np.sqrt(n) * 1.25
        profile = [(.115 * np.sin(v) * (1 + .10 * np.cos(v)), .165 * (1 - np.cos(v))) for v in np.linspace(0, np.pi, 13)]
        eggs.turned('egg', profile, (r * np.cos(a), r * np.sin(a), .60), turn('x', chance.normal(0, 22)) @ turn('y', chance.normal(0, 22)), 20, 1.)
    ribs(b, (2.9, -1.6, 0), 35, chance), ribs(b, (-3.2, -.6, -.03), 160, chance, .8)
    for x, y, way in ((1.9, -2.7, 20), (-2.2, -2.5, 75), (3.6, .6, 130), (-1.0, -3.1, 160)):
        a, long = np.radians(way), chance.uniform(.2, .3)
        d = np.array((np.cos(a), np.sin(a), 0))
        b.rod('bone', np.array((x, y, .05)) + d * np.array((-1, -.85, -.5, .5, .85, 1))[:, None] * long, (.018, .032, .018, .018, .034, .020), 8)
    b.solids.append((np.concatenate([np.c_[r * np.cos(angle[:-1:4]), r * np.sin(angle[:-1:4]), np.full(12, z)] for r, z in ((2.6, -.2), (1.5, .55), (.4, .8))]),
                     np.array([f for k in range(2) for n in range(12) for f in ((k * 12 + n, k * 12 + (n + 1) % 12, k * 12 + 12 + n), (k * 12 + (n + 1) % 12, k * 12 + 12 + (n + 1) % 12, k * 12 + 12 + n))] + [(24, 24 + n, 25 + n) for n in range(1, 11)])))
    return b, eggs


def ribs(b, at, way, chance, size=1.):
    """The chest of something large, on its back."""
    part, line = Build(3), np.linspace(-.65, .65, 11)
    part.rod('bone', np.c_[line, .03 * np.sin(line * 5), np.full(11, .05)], .035 * (1 + .25 * (np.arange(11) % 2)), 8)
    for n, x in enumerate(np.linspace(-.5, .5, 7)):
        for side in (-1, 1):
            if chance.random() < .16: continue
            a, big = np.linspace(-.35, np.pi * chance.uniform(.62, .78), 11), .34 * np.sin(np.pi * (n + 2) / 10)
            part.rod('bone', np.c_[x + .10 * np.sin(a), side * big * (1 - np.cos(a + .35)) * .85, .05 + big * 1.35 * np.sin(np.clip(a, 0, 3)) * 1.1], np.linspace(.017, .009, 11), 6)
    b.add(part, at, turn('z', way), size)


# ---- the stand of the airboats ----

def stand():
    """A shop on stilts whose owner is long gone: boards round a tin-roofed room, a ladder into the water, and a hand-painted sign."""
    b, chance = Build(71), np.random.default_rng(71)
    for x in (-4.3, -1.45, 1.45, 4.3):
        for y in (-3.6, -.6, 3.4):
            b.turned('bark', [(.17, -3.2), (.15, DECK - .18), (.15, DECK + (1.05 if y == -3.6 else 0))], (x + chance.normal(0, .03), y, 0), sides=12, shade=.8)
        b.box('planks', (x - .06, -3.7, DECK - .28), (x + .06, 3.5, DECK - .10), .01, .7)
    for n, x in enumerate(np.arange(-4.6, 4.6, .235)):                     # the floor
        if n in (7, 26): continue
        b.box('planks', (x, -3.75 + chance.normal(0, .04), DECK - .05), (x + .222, 3.6, DECK + chance.uniform(-.004, .010)), .008, chance.uniform(.75, 1.), turned=turn('y', chance.normal(0, .35)))
    b.solid_box((-4.6, -3.75, DECK - .2), (4.6, 3.6, DECK))
    x0, y0, x1, y1, high = -3.2, -.6, 4.2, 3.3, 2.35                       # the room
    def boards(a, c, low, top, gaps=()):
        a, c = np.array(a, float), np.array(c, float)
        long = np.linalg.norm(c - a)
        m = turn('z', np.degrees(np.arctan2(*(c - a)[::-1])))
        for s in np.arange(0, long - .05, .19):
            for low_, top_ in ([(low, top)] if not any(g[0] - .12 < s < g[1] - .05 for g in gaps) else [(low, g[2]) for g in gaps if g[0] - .12 < s < g[1] - .05 and g[2] > low] + [(g[3], top) for g in gaps if g[0] - .12 < s < g[1] - .05]):
                if chance.random() < .045: continue
                b.box('planks', (s, -.012, low_ + chance.uniform(0, .02)), (min(s + .182, long), .012, top_ - chance.uniform(0, .05)), .004, chance.uniform(.7, 1.), turned=m @ turn('x', chance.normal(0, .3)), at=(*a, 0))
        for z in (low + .3, top - .3): b.box('planks', (0, .012, z), (long, .07, z + .09), .006, .6, turned=m, at=(*a, 0))
        cut = [0, *(v for g in gaps if g[2] <= low for v in g[:2]), long]
        for s0, s1 in zip(cut[::2], cut[1::2]): b.solid_box((s0, -.05, low), (s1, .05, top), m, (*a, 0))
    top = DECK + high
    boards((x0, y0), (x1, y0), DECK, top, [(1.0, 2.0, DECK, DECK + 2.0), (3.6, 6.2, DECK + .95, DECK + 1.95)])
    boards((x1, y0), (x1, y1), DECK, top, [(1.4, 2.4, DECK + 1., DECK + 1.7)]), boards((x1, y1), (x0, y1), DECK, top), boards((x0, y1), (x0, y0), DECK, top, [(1.3, 2.3, DECK + 1., DECK + 1.7)])
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)): b.box('planks', (x - .07, y - .07, DECK), (x + .07, y + .07, top + .1), .01, .8)
    b.box('planks', (x0 + 3.4, y0 - .42, DECK + .90), (x0 + 6.4, y0 + .1, DECK + .95), .01, .95)      # the counter
    for x in (x0 + 3.6, x0 + 6.2): b.rod('planks', [(x, y0 - .36, DECK + .9), (x, y0 - .02, DECK + .5)], .025, 6)
    shutter = turn('x', 28)
    for n in range(14): b.box('planks', (n * .19, -.95, 0), (n * .19 + .18, 0, .022), .004, chance.uniform(.7, .95), turned=shutter, at=(x0 + 3.55, y0 - .04, DECK + 2.0))
    # The tin roof, in waves, with a sheet that has slipped.
    for sheet, (u0, u1, slip, tilt) in enumerate(((-3.9, -1.9, 0, 0), (-1.95, .1, .12, .8), (.05, 2.1, 0, -.5), (2.05, 4.9, .05, .4))):
        u, v = np.linspace(u0, u1, 65), np.linspace(-2.0 - slip, 3.9 - slip, 9)
        height = lambda x, y: top + .82 - .155 * (y + 2.0) + .022 * np.sin(2 * np.pi * x / .125) + np.radians(tilt) * (x - u0) + .03 * np.sin(1.7 * y + sheet)
        b.sheet('tin', np.stack([np.repeat(u[None], 9, 0), np.repeat(v[:, None], 65, 1), height(u[None], v[:, None])], -1), 1. - .08 * (sheet % 2), at=(.37 * sheet, .61 * sheet))
    for y in (-1.8, .6, 3.5): b.box('planks', (-3.9, y - .05, top + .60 - .155 * (y + 2)), (4.8, y + .05, top + .74 - .155 * (y + 2)), .01, .6)
    for x in (-3.6, 4.2): b.rod('bark', [(x, -1.8, DECK), (x, -1.8, top + .66)], .055, 8, .85)
    b.solid_box((-3.9, -2.0, top + .5), (4.9, 3.9, top + .6), turn('x', -8.8))
    # Rail, ladder, and what hangs and stands about.
    for z in (DECK + .5, DECK + .98): b.rod('planks', [(-4.3, -3.6, z), (-1.45, -3.6, z + .02), (1.45, -3.6, z - .02)], .032, 6)
    for x in (2.2, 2.75): b.rod('steel', [(x, -3.80, -1.6), (x, -3.80, DECK + .95), (x, -3.60, DECK + 1.05)], .022, 8)
    for z in np.arange(-1.4, DECK, .30): b.rod('steel', [(2.2, -3.80, z), (2.75, -3.80, z)], .016, 6)
    for x, y, m in ((-3.9, 2.9, 'red'), (-3.95, 2.2, 'rust'), (-3.8, .1, 'turquoise')):
        b.turned(m, [(0, 0), (.285, 0), (.292, .03), (.285, .29), (.297, .30), (.285, .31), (.285, .58), (.297, .59), (.285, .60), (.292, .86), (.285, .88), (.27, .87), (0, .86)], (x, y, DECK), sides=26, shade=.95)
        b.solid_box((x - .25, y - .25, DECK), (x + .25, y + .25, DECK + .88))
    tyre = np.linspace(0, 2 * np.pi, 33)[:-1]
    for x in (-3.2, -.2): b.rod('rubber', np.c_[x + .27 * np.cos(tyre), np.full(32, -3.86), DECK - .35 + .27 * np.sin(tyre)], .085, 10, closed=True), b.rod('rubber', [(x, -3.80, DECK - .1), (x, -3.70, DECK + .1)], .012, 5)
    for x, long in ((x0 + .3, .9), (x0 + .55, .7), (x0 + 6.7, .8)): b.rod('steel', [(x, y0 - .06, DECK + 1.95), (x, y0 - .07, DECK + 1.95 - long), (x + .05, y0 - .10, DECK + 1.9 - long), (x + .08, y0 - .08, DECK + 1.98 - long)], .007, 6)
    lantern(b, (-3.6, -2.0, top + .20))
    sign(b, (-3.45, -2.12, top + .62), chance)
    return b


def lantern(b, at):
    x, y, z = at
    b.rod('steel', [(x, y + .2, z + .32), (x, y, z + .32), (x, y, z + .22)], .010, 6)
    b.turned('rust', [(.07, -.02), (.09, 0), (.09, .03), (.05, .04)], at, sides=14), b.turned('rust', [(.10, .18), (.03, .24), (0, .24)], at, sides=14)
    for a in np.linspace(0, 2 * np.pi, 5)[:-1]: b.rod('steel', [(x + .07 * np.cos(a), y + .07 * np.sin(a), z + .03), (x + .07 * np.cos(a), y + .07 * np.sin(a), z + .18)], .004, 5)
    b.turned('flame', [(0, .035), (.045, .045), (.055, .10), (.03, .165), (0, .18)], at, sides=14)


WORDS = (('AIRBOATS', .62, .46), ('SEE THE GATORS', .16, .27))


def sign(b, at, chance):
    """Painted by hand on two boards over the roof's edge."""
    from street import lettering
    part = Build(2)
    for z in (.02, .30, .58, .86): part.box('turquoise', (0, 0, z), (4.3, .035, z + .27), .01, chance.uniform(.8, 1.), turned=turn('y', chance.normal(0, .3)))
    for x in (.3, 4.0): part.rod('steel', [(x, .05, -.35), (x, .05, 1.1)], .025, 8)
    for word, foot, size in WORDS:
        for _, line in lettering(word, size): part.rod('letters', np.c_[line[:, 0] + 2.15, np.full(len(line), -.004), line[:, 1] + foot], .021 if size > .4 else .013, 6)
    b.add(part, at, turn('y', 2.6))


def boat():
    """An airboat that has sunk at its rope."""
    b, loose = airboat.airboat()
    for where, part in loose.values(): b.add(part, where)
    return b


# ---- pictures of it all ----

def everything():
    b = Build(1)
    stand_of = kinds()
    for which, x, y, way, size in trees():
        if np.hypot(x, y) < 60: b.add(stand_of[which], (x, y, float(ground(x, y)) + .15), turn('z', way), size)
    for part in undergrowth().values(): b.add(part)
    line = np.linspace(-60, 60, 81)
    x, y = np.meshgrid(line, line)
    b.sheet('mud', np.stack([x, y, ground(x, y)], -1), both=False)
    mound, eggs = nest()
    at = (*NEST, float(ground(*NEST)) + .02)
    b.add(mound, at), b.add(eggs, at), b.add(stand(), (*HUT, 0), turn('z', HUT_TURN)), b.add(log(), (-6.5, 6.6, float(ground(-6.5, 6.6))), turn('z', 25))
    b.add(boat(), (*SUNK, -.42), turn('z', 200) @ turn('y', 9) @ turn('x', -7))
    return b


SUNK = (18.4, -16.6)
