"""What grows in the swamp: cypresses of many shapes, dead ones, bushes, reeds, ferns, vines, moss and foxfire.

Metres. A tree stands with its foot at 0 and reaches down below it, because the ground under water is uneven.
"""
import numpy as np

from kit.building import Build, lattice, turn
from kit.surfaces import MATERIALS


def unit(v): return np.asarray(v, float) / max(np.linalg.norm(v), 1e-9)


def around(angle, rise=0.): return np.array((np.cos(angle), np.sin(angle), rise))


# ---- leaves and wood ----

def card(b, material, foot, up, across, places=(0, 0, 1, 1), bend=0., rows=3, shade=(1., 1.), light=(0, 0, 1.)):
    """A leaf picture on a sheet that begins at ``foot`` and goes along ``up``; ``across`` is its half width. Seen from both sides, and
    lit from the direction ``light``, because leaves take light from everywhere. ``shade``: at its foot and at its end."""
    foot, up, across = (np.asarray(v, float) for v in (foot, up, across))
    out = unit(np.cross(across, up))
    t = np.linspace(0, 1, rows)[:, None]
    middle = foot + up * t + out * bend * t ** 2
    points = np.stack([middle - across, middle + across], 1).reshape(-1, 3)
    u0, v0, u1, v1 = places
    uv = np.stack([np.tile((u0, u1), rows), np.repeat(v1 + (v0 - v1) * t[:, 0], 2)], 1)
    normal = np.tile(unit(light), (len(points), 1))
    faces = lattice(rows, 2)
    dark = np.repeat(shade[0] + (shade[1] - shade[0]) * t[:, 0], 2)
    b.points(material, np.r_[points, points], np.r_[normal, normal], np.r_[uv, uv], np.r_[faces, faces[:, ::-1] + len(points)], np.r_[dark, dark * .92])


def stem(b, material, rows, shade=1., grain=1.):
    """A trunk out of rings: rows of places round it, the last place of a ring on the first. ``shade``: one, one for each ring, or one for
    each place. ``grain``: how much coarser the bark is than its picture; old trunks have coarse bark."""
    rows = np.asarray(rows, float)
    n = np.cross(np.gradient(np.concatenate([rows[:, -2:-1], rows, rows[:, 1:2]], 1), axis=1)[:, 1:-1], np.gradient(rows, axis=0))
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    metres = MATERIALS[material][1] * grain
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(rows.mean(1), axis=0), axis=1))] / metres
    round_ = max(1, round(np.linalg.norm(np.diff(rows[len(rows) // 3], axis=0), axis=1).sum() / metres))
    uv = np.stack(np.broadcast_arrays(np.linspace(0, round_, rows.shape[1])[None], -along[:, None]), -1)
    shade = np.asarray(shade, float)
    if shade.ndim == 1: shade = shade[:, None]
    b.points(material, rows.reshape(-1, 3), n.reshape(-1, 3), uv.reshape(-1, 2), lattice(*rows.shape[:2]), np.broadcast_to(shade, rows.shape[:2]).reshape(-1))


def drape(b, at, way, chance, long):
    """Spanish moss: one ragged bunch that is caught on a branch and falls from there. ``way``: that of the branch, in degrees."""
    turned, bunch = np.radians(way + chance.normal(0, 40)), chance.integers(4)
    long = max(long, .8)
    wide = long * chance.uniform(.16, .34) + .16
    card(b, 'beard', np.asarray(at) + (0, 0, .05), (chance.normal(0, .10), chance.normal(0, .10), -long), around(turned) * wide, (bunch / 4, 1, (bunch + 1) / 4, 0), chance.normal(0, .15), 4, (.80, 1.12), (.3, .2, .9))


def spray(b, at, aim, size, chance, light):
    """A tuft at the end of a twig: plumes that go apart, each arched and hanging at its tip."""
    first = chance.uniform(0, 6.28)
    for n in range(3):
        aside = around(first + 2.1 * n) * chance.uniform(.35, .85)
        leaf = unit(aim + aside + (0, 0, chance.normal(-.05, .22))) * size * chance.uniform(.75, 1.35)
        flat = unit(np.cross(leaf, (0, 0, 1.) + chance.normal(0, .35, 3))) * np.linalg.norm(leaf) * .27
        half = .5 * chance.integers(2)
        card(b, 'needles', at, leaf, flat, (half, 0, half + .5, 1), bend=chance.uniform(.12, .42) * size * (-1 if np.cross(flat, leaf)[2] > 0 else 1), shade=(.45, 1.08), light=light)


# ---- trees ----

def softened(heights, line, new, reach=1.5):
    """A crooked line through a few heights, given at ``new`` ones without its kinks. ``reach``: metres over which it is rounded."""
    fine = np.arange(heights[0], heights[-1] + .1, .1)
    many = int(reach / .1) | 1
    rounded = lambda row: np.convolve(np.pad(row, many // 2, 'edge'), np.ones(many) / many, 'valid')
    return np.stack([np.interp(new, fine, rounded(rounded(np.interp(fine, heights, row)))) for row in line.T], 1)


def trunk(b, chance, high, foot, lean=(0., 0.), broken=False, sides=41, grain=1.):
    """A foot that spreads into ridges, and a shaft above it. Gives its middle and its half width at every height."""
    heights = np.r_[np.linspace(-2.6, 0, 6)[:-1], np.linspace(0, 1, 9)[:-1] ** 1.3 * 3.4, np.linspace(3.4, high, 11)]
    angle, shaft = np.linspace(0, 2 * np.pi, sides), .30 * foot
    folds, phase, size = chance.integers(6, 9), chance.uniform(0, 6, 5), chance.uniform(.6, 1.2, 3)
    wander = np.cumsum(chance.normal(0, .10, (len(heights), 2)), 0) * np.clip(heights / 6, 0, 1.4)[:, None]
    part = np.clip(heights / high, 0, 1)[:, None]
    line = wander + np.asarray(lean) * (part * 1.25 - .25 * part ** 3)     # it bends back up towards the light
    crooked, heights = heights, np.r_[heights[heights < 3.4], np.linspace(3.4, high, max(11, int((high - 3.4) / .55)))]
    line = softened(crooked, line, heights)
    thick = shaft * (1 - .86 * np.clip(heights / high, 0, 1) ** 1.15)
    rows, shade = [], []
    for z, off, r in zip(heights, line, thick):
        down = np.exp(-max(z, 0) / (1.17 * foot))
        ridge = np.abs(np.sin(folds / 2 * angle + phase[0] + .25 * np.sin(2 * angle + phase[1]))) ** .8 * size[0] + .35 * np.sin(3 * angle + phase[2])
        r = r * (1 + .06 * np.sin(5 * angle + z)) + (foot - shaft) * down * (.55 + .55 * ridge) * (1 + .18 * max(0, -z))
        rows.append(np.c_[off[0] + r * np.cos(angle), off[1] + r * np.sin(angle), np.full(sides, z)])
        damp = .50 + .45 * np.clip(z / 2.6, 0, 1) - .34 * np.clip(-z / .5, 0, 1)                          # the foot stands in the wet
        shade.append(damp * (1 + .16 * np.sin(2 * angle + .8 * z + phase[3]) * np.sin(1.3 * z + phase[4]) + .07 * np.sin(5 * angle - 1.9 * z)))
    if broken:                                                             # the wind has taken its top: splinters
        rows[-1][:, 2] += chance.uniform(-.9, .9, sides) * np.r_[np.ones(sides - 1), 0]
        rows[-1][-1] = rows[-1][0]
    stem(b, 'bark', rows, np.array(shade), grain)
    ring = np.linspace(0, 2 * np.pi, 9)[:-1]                               # people and gators bump against a plain post
    for low, top, wide in ((-2.6, .9, foot * .82), (.9, 5., shaft * 1.25)):
        x, y = (np.interp((low + top) / 2, heights, line[:, k]) for k in (0, 1))
        p = np.r_[np.c_[x + wide * np.cos(ring), y + wide * np.sin(ring), np.full(8, low)], np.c_[x + wide * np.cos(ring) * .8, y + wide * np.sin(ring) * .8, np.full(8, top)]]
        b.solids.append((p, np.array([f for k in range(8) for f in ((k, (k + 1) % 8, k + 8), ((k + 1) % 8, (k + 1) % 8 + 8, k + 8))] + [(8, 8 + k, 9 + k) for k in range(1, 7)])))
    b.middle = lambda z: np.array((*(np.interp(z, heights, line[:, k]) for k in (0, 1)), z))
    return b.middle, (lambda z: float(np.interp(z, heights, thick)))


def grown(b, line, thick, wide, sides, shade):
    """A limb that has grown out of the wood behind it: where it leaves the bark it is swollen, and as light as the bark is there.
    ``line`` begins in the middle of that wood, ``wide`` is half the width of it, ``thick`` one number for each place."""
    line, thick = np.asarray(line, float), np.asarray(thick, float)
    far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    first = thick[0]
    s = np.unique(np.r_[far, [d for d in (wide * .5, wide * .95, wide + .5 * first, wide + 1.2 * first, wide + 2.3 * first, wide + 4 * first) if d < far[-1] * .9]])
    places, half = np.stack([np.interp(s, far, line[:, k]) for k in range(3)], 1), np.interp(s, far, thick)
    collar = np.exp(-np.maximum(s - wide * .9, 0) / (1.5 * first))
    places[:, 2] -= .45 * first * collar                                   # more of it below than above
    b.rod('bark', places, np.where(s < wide, np.minimum(half * (1 + 1.1 * collar), max(wide * .96, first)), half * (1 + 1.1 * collar)), sides, np.repeat(shade + (.96 - shade) * collar, sides + 1), caps=False)


def branch(b, at, way, long, thick, chance, rise=.25, moss=2, tuft=1.15, full=1., wide=.1):
    """A living branch: it rises, sinks under its own weight, forks, and carries leaves only on its outer part."""
    aim, t = around(way), np.linspace(0, 1, 8)
    bow = rise * long * t - (rise + chance.uniform(.02, .22)) * long * t ** 2.4
    line = np.asarray(at) + aim * (t * long)[:, None] + np.c_[np.zeros((8, 2)), bow] + np.r_[[(0, 0, 0)], np.cumsum(chance.normal(0, .045, (7, 3)), 0)] * long / 3
    grown(b, line, thick * (1 - .86 * t), wide, 6 if thick < .09 else 9, .74)
    aside = np.cross((0, 0, 1.), aim)
    light = aim * .4 + (0, 0, 1)
    for n in range(2, 8):
        for side in (-1, 1):
            if chance.random() > full * (.45 + .09 * n): continue
            twig = unit(aim * chance.uniform(.3, 1.) + aside * side * chance.uniform(.5, 1.1) + (0, 0, chance.uniform(-.3, .45))) * long * chance.uniform(.12, .30)
            b.rod('bark', [line[n], line[n] + twig * .55 - (0, 0, .03), line[n] + twig], (.018, .012, .005), 4, .6, caps=False)
            spray(b, line[n] + twig * .55, unit(twig), tuft * chance.uniform(.75, 1.2), chance, light)
    spray(b, line[-2], aim, tuft, chance, light)
    for _ in range(moss):
        n = chance.integers(2, 8)
        drape(b, line[n], np.degrees(way), chance, chance.beta(1.5, 2.6) * 3.4 + .5)


def cypress(seed, high=17., foot=1.15, bare=.42, many=17, reach=(1.6, 4.2), crown='loose', lean=(0., 0.), rise=.25, thick=.085, moss=3, sides=41, tuft=1.15, full=1., grain=1.):
    """A living bald cypress. ``bare``: the part of it without branches. ``crown``: 'cone' is wide below, 'flat' wide above, 'loose' neither."""
    b, chance = Build(seed), np.random.default_rng(seed)
    middle, wide = trunk(b, chance, high, foot, lean, sides=sides, grain=grain)
    way = chance.uniform(0, 6.28)
    for n, part in enumerate(np.sort(chance.uniform(0, 1, many) ** (.6 if crown == 'flat' else 1.))):
        z = high * (bare + (.98 - bare) * part)
        way += 2.4 + chance.normal(0, .6)                                  # never two above each other
        long = chance.uniform(*reach) * {'cone': 1.1 - .75 * part, 'flat': .55 + .6 * part, 'loose': 1. - .45 * part ** 3}[crown]
        branch(b, middle(z), way, long, max(thick * (1 - .5 * part), .02), chance, rise if crown != 'flat' else rise * (1.6 - part), moss if part < .85 else 1, tuft, full, wide(z))
    for _ in range(5): spray(b, middle(high * chance.uniform(.955, .995)), unit(chance.normal(0, .5, 3) + (0, 0, 1.)), tuft, chance, (0, 0, 1))
    return b


def twins(seed, others=((14.5, 1.05, (-1.3, 1.9), (-.75, .35)),)):
    """Several that have grown out of one foot. ``others``: height, foot, lean and place of each beside the first."""
    b = cypress(seed, 18., 1.25, .5, 12, (1.8, 4.), 'loose', (2.8, 1.1), sides=33)
    for n, (high, foot, lean, at) in enumerate(others): b.add(cypress(seed + 1 + n, high, foot, .38, 10, (1.4, 3.4), 'loose', lean, sides=25), (*at, 0))
    return b


def limb(b, at, aim, long, thick, chance, forks=2, wide=.05):
    """A bare branch that claws upward and splits again and again."""
    line = [np.asarray(at, float)]
    for _ in range(6):
        aim = unit(aim + chance.normal(0, .17, 3) + (0, 0, .07))
        line.append(line[-1] + aim * long / 6)
    half = thick * np.linspace(1, .45 if forks else .06, 7)
    grown(b, line, half, wide, 9 if forks > 1 else 5, .74)
    if not forks: return line
    for n, off in zip((3, 5, 6), (1, -1, .3)):
        aside = unit(np.cross(aim, chance.normal(0, 1, 3)))
        limb(b, line[n], aim + aside * off * chance.uniform(.7, 1.2), long * chance.uniform(.45, .68), half[n] * (.62 if n < 6 else .92), chance, forks - 1, half[n])
    return line


def claw(seed, high=13., foot=1.5, arms=9, long=(2.4, 4.6), lean=.8):
    """A cypress that has been dead for a hundred years and still stands: no leaf, only arms."""
    b, chance = Build(seed), np.random.default_rng(seed)
    middle, wide = trunk(b, chance, high, foot, chance.normal(0, lean, 2), broken=True)
    way = chance.uniform(0, 6.28)
    for z in np.sort(chance.uniform(high * .34, high * .90, arms)):
        way += 2.4 + chance.normal(0, .5)
        line = limb(b, middle(z), around(way, chance.uniform(.1, .7)), chance.uniform(*long), min(.15, wide(z) * .62), chance, wide=wide(z))
        if chance.random() < .5: drape(b, line[chance.integers(2, 5)], np.degrees(way), chance, chance.uniform(.6, 1.6))
    return b


def snag(seed, high=8., foot=1., stubs=4):
    """What a storm has left of one: a splintered post with a few stubs."""
    b, chance = Build(seed), np.random.default_rng(seed)
    middle, wide = trunk(b, chance, high, foot, chance.normal(0, .5, 2), broken=True)
    for z in chance.uniform(high * .4, high * .9, stubs): limb(b, middle(z), around(chance.uniform(0, 6.28), .5), chance.uniform(.6, 1.7), wide(z) * .5, chance, 1, wide(z))
    return b


def fallen_giant(seed):
    """One that a storm has pulled out of the mud. Its roots stand taller than a man, and its trunk is a bridge along x."""
    b, chance = Build(seed), np.random.default_rng(seed)
    angle, x = np.linspace(0, 2 * np.pi, 41), np.r_[np.linspace(-.3, 2.4, 7), np.linspace(3.4, 21., 14)]
    folds, phase = chance.integers(6, 9), chance.uniform(0, 6, 3)
    r = .52 - .30 * np.clip(x / 21, 0, 1) + 1.15 * np.exp(-np.maximum(x, 0) / .95)
    bend = .55 * np.sin(x / 21 * 2.4 + phase[0]) * np.clip(x / 5, 0, 1)
    sink = 1.05 - .058 * x                                                 # it slopes down until its end lies under water
    ridge = np.abs(np.sin(folds / 2 * angle + phase[1])) ** .8
    rows = [np.c_[np.full(41, a), side + w * (1 + (.42 * ridge - .2) * np.exp(-max(a, 0) / 2)) * np.cos(angle), up + w * (1 + (.42 * ridge - .2) * np.exp(-max(a, 0) / 2)) * np.sin(angle)] for a, w, side, up in zip(x, r, bend, sink)]
    moss = np.clip(.55 + .45 * np.sin(angle), .45, 1)                      # light from above
    stem(b, 'bark', np.array(rows)[:, ::-1], np.tile(moss[::-1], (len(x), 1)) * (1 + .12 * np.sin(1.7 * x + phase[2]))[:, None], 1.7)
    clod(b, (-.25, 0, 1.05), chance)
    for n in range(70):                                                    # fine ones, that hang down
        a, w = chance.uniform(-.3, 3.4), chance.uniform(.6, 1.75)
        at = np.array((-.85 + .25 * w + chance.normal(0, .08), w * np.cos(a), 1.05 + w * np.sin(a)))
        drop = chance.uniform(.25, .95)
        b.rod('bark', [at, at + (-.16, chance.normal(0, .10), -.10 - .1 * drop), at + (-.22 + chance.normal(0, .07), chance.normal(0, .16), -.6 * drop), at + (-.20 + chance.normal(0, .12), chance.normal(0, .2), -drop)], (.014, .011, .007, .002), 4, .5, caps=False)
    for n in range(64):                                                    # over the whole face of it: roots as thick as arms, running out past the rim
        a, far = chance.uniform(0, 2 * np.pi), chance.uniform(1.5, 3.0)
        t = np.linspace(chance.uniform(.08, .5), 1, 8)
        bent = a + chance.normal(0, .35) * t + .22 * np.sin(5 * t + chance.uniform(0, 6))
        out = -.98 - .14 * chance.random() + .30 * t ** 2 - chance.uniform(0, .45) * np.maximum(t - .6, 0)
        line = np.c_[out, far * t * np.cos(bent), 1.05 + far * t * np.sin(bent)]
        if line[-1][2] < -.4: continue
        b.rod('bark', line, chance.uniform(.035, .13) * (1.05 - t) ** .6, 6, chance.uniform(.45, .85), caps=False)
    for n in range(22):                                                    # the roots, with earth still between them
        a = 2 * np.pi * n / 22 + chance.normal(0, .22)
        aim = np.array((-chance.uniform(.0, 1.1), np.cos(a) + chance.normal(0, .3), np.sin(a) + chance.normal(0, .3)))
        if np.sin(a) < -.45: continue
        limb(b, (chance.uniform(-.45, .1), 1.2 * np.cos(a), 1.05 + 1.2 * np.sin(a)), aim, chance.choice((.9, 1.4, 2.7)) * chance.uniform(.8, 1.2), chance.uniform(.04, .17), chance, 1 + (n % 3 == 0))
    for a in chance.uniform(7, 19, 7):                                     # what is left of its branches
        limb(b, (a, np.interp(a, x, bend), np.interp(a, x, sink) + .1), np.array((.5, chance.normal(0, .8), chance.uniform(.4, 1))), chance.uniform(1.4, 3.4), .10, chance)
    for a in chance.uniform(1.5, 17, 9): drape(b, (a, np.interp(a, x, bend) + chance.choice((-1, 1)) * (np.interp(a, x, r) + .10), np.interp(a, x, sink) + .1), 0, chance, chance.uniform(.4, 1.1))
    for a in chance.uniform(1.5, 15, 13): fern(b, (a, np.interp(a, x, bend) + chance.normal(0, .12), np.interp(a, x, sink) + np.interp(a, x, r) * .95), chance, .6)
    for n in range(9): shelf(b, (2.2 + .33 * n + chance.normal(0, .06), np.interp(2.2 + .33 * n, x, bend) - np.interp(2.2 + .33 * n, x, r) * .93, .95 + chance.normal(0, .12)), -np.pi / 2, chance.uniform(.08, .2))
    for a, c in zip(np.linspace(0, 18, 7)[:-1], np.linspace(0, 18, 7)[1:]):   # one can walk on it
        m = (a + c) / 2
        w, side, up = (np.interp(m, x, v) for v in (r, bend, sink))
        b.solid_box((a, side - w * .7, up - w), (c, side + w * .7, up + w * .97))
    b.solid_box((-.8, -1.5, -.6), (.2, 1.5, 2.7))
    return b


def clod(b, middle, chance):
    """The wall of earth that came up with the roots of a thrown tree: lumpy, torn at its rim."""
    angle, t = np.linspace(0, 2 * np.pi, 49), np.linspace(0, 1, 15)
    waves = [(chance.integers(2, 9), chance.integers(1, 7), *chance.uniform(0, 6.28, 2)) for _ in range(9)]
    rough = sum(np.sin(p * angle + a) * np.sin(q * np.pi * t[:, None] + c) / (1 + .12 * p) for p, q, a, c in waves) / 3
    torn = sum(np.sin(p * angle + a) for p, a in zip((5, 8, 13, 19), chance.uniform(0, 6.28, 4))) / 4
    wide = 1.55 * np.sin(np.pi * t[:, None]) ** .4 * (1 + .20 * rough + .26 * torn * np.sin(np.pi * t[:, None]))
    deep = -.50 * np.cos(np.pi * t[:, None]) - .30 * rough * np.sin(np.pi * t[:, None])
    points = np.stack([middle[0] + np.broadcast_to(deep, wide.shape), middle[1] + wide * np.cos(angle), middle[2] + wide * np.sin(angle)], -1)
    points[:, -1] = points[:, 0]
    n = np.cross(np.gradient(points, axis=1), np.gradient(points, axis=0))
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    n *= np.sign((n * (points - middle)).sum(2, keepdims=True))
    p, n, uv = points.reshape(-1, 3), n.reshape(-1, 3), (points[..., 1:] * .8 + points[..., :1] * .5).reshape(-1, 2)
    faces, shade = lattice(15, 49), np.clip(.42 + .30 * rough, .16, .8).reshape(-1)
    b.points('mud', np.r_[p, p], np.r_[n, n], np.r_[uv, uv], np.r_[faces, faces[:, ::-1] + len(p)], np.r_[shade, shade])


# ---- lower things ----

def shelf(b, at, way, wide):
    """Foxfire: a fungus that grows on dead wood like a small shelf, and glows."""
    a, r = np.radians(np.linspace(-90, 90, 8)) + way, np.array((0., .7, 1., .8, 0.))
    lift = np.array((.52, .40, .04, -.22, -.16)) * wide                    # thick, or it is a mere dash from the side
    ring = 1 + .10 * np.sin(5 * a + at[2] * 9)
    points = np.stack([at[0] + wide * r[:, None] * ring * np.cos(a), at[1] + wide * r[:, None] * ring * np.sin(a), at[2] + np.repeat(lift[:, None], 8, 1)], -1)
    normal = np.stack([np.cos(a) * r[:, None], np.sin(a) * r[:, None], np.repeat(np.sign(lift + 1e-6)[:, None], 8, 1)], -1)
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    b.points('foxfire', points.reshape(-1, 3), normal.reshape(-1, 3), (points[..., :2] / .4).reshape(-1, 2), lattice(5, 8), np.repeat((.30, .42, .95, 1.1, .8), 8))


def knee(b, at, high, chance):
    """A root that comes up for air: a gnarled stump, wide where it leaves the mud."""
    angle, t = np.linspace(0, 2 * np.pi, 9), np.array((0, .12, .30, .55, .80, .95, 1.))
    wide = (high * chance.uniform(.10, .19) + .04) * np.array((4.2, 3.0, 1.9, 1.15, .86, .60, .05))
    lean, bumps = chance.normal(0, .20, 2) * high, chance.uniform(0, 6, 2)
    knot = lambda s: 1 + .30 * np.sin(3 * angle + bumps[0] + 5 * s) * (1 - .4 * s) + .20 * np.sin(4 * angle + bumps[1] - 7 * s)
    rows = [np.c_[at[0] + lean[0] * s ** 2 + r * knot(s) * np.cos(angle), at[1] + lean[1] * s ** 2 + r * knot(s) * np.sin(angle), np.full(9, at[2] - .32 + (high + .32) * s)] for s, r in zip(t, wide)]
    stem(b, 'bark', rows, (.34 + .42 * t) * np.clip(1 + (at[2] - .32 + (high + .32) * t) * 1.6, .25, 1))


def tuft(b, material, at, high, chance, wide=(.42, .55), planes=3):
    """Grass or reeds: a few sheets that cross each other. What stands deep in water begins a hand below its surface."""
    at = np.array((at[0], at[1], max(at[2] - .16, -.30)))
    for way in np.linspace(0, np.pi, planes + 1)[:-1] + chance.uniform(0, 1):
        side = around(way) * high * chance.uniform(*wide)
        card(b, material, at + around(way + 1.57) * chance.normal(0, .08), (chance.normal(0, .10), chance.normal(0, .10), high - at[2]), side, ((0, 0, 1, 1), (1, 0, 0, 1))[chance.integers(2)], bend=chance.normal(0, .22), shade=(.40, 1.1), light=(.25, -.2, 1))


def fern(b, at, chance, size=1.):
    """Leaves that arch out of one foot."""
    long, first, side = chance.uniform(.55, 1.35) * size, chance.uniform(0, 6.28), chance.uniform(.0, .8)
    for n in range(chance.integers(4, 12)):
        a, rise = first + 2.4 * n + chance.normal(0, .35), chance.uniform(.5, 2.6)
        aim = unit(around(a, rise)) * long * chance.uniform(.6, 1.15) * (1 + side * np.cos(a - first))
        card(b, 'fern', np.asarray(at) - (0, 0, .04), aim, unit(around(a - 1.5708, chance.normal(0, .35))) * long * chance.uniform(.17, .25), (.22, 0, .78, 1), bend=-chance.uniform(.45, .8) * long, rows=6, shade=(.38, 1.1), light=(.2, -.2, 1))


def bush(b, at, high, chance):
    """Wax myrtle and pond apple: crooked stems from one foot, leaves all over, open below."""
    first = chance.uniform(0, 6.28)
    for n in range(chance.integers(4, 7)):
        way = first + 2.4 * n + chance.normal(0, .3)
        t, tall = np.linspace(0, 1, 6)[:, None], high * chance.uniform(.65, 1.05)
        line = np.asarray(at) - (0, 0, .25) + around(way) * t ** 1.4 * tall * chance.uniform(.25, .62) + (0, 0, tall + .25) * t + np.r_[[(0, 0, 0)], np.cumsum(chance.normal(0, .035, (5, 3)), 0)] * tall
        b.rod('bark', line, .030 * (1 - .8 * t[:, 0]) * (.6 + .3 * high), 5, .6, caps=False)
        for k in range(2, 6):
            for _ in range(2):
                leaf = unit(around(chance.uniform(0, 6.28), chance.uniform(-.2, .9))) * chance.uniform(.45, .8) * (.6 + .2 * high)
                card(b, 'broad', line[k], leaf, unit(np.cross(leaf, chance.normal(0, 1, 3) + (0, 0, .6))) * np.linalg.norm(leaf) * .45, bend=-chance.uniform(.0, .2), shade=(.40 + .06 * k, .62 + .09 * k), light=(.2, -.2, 1))


def vine(b, start, end, chance):
    """A creeper that sags from one trunk to another, with moss and leaves on it."""
    start, end = np.asarray(start, float), np.asarray(end, float)
    t = np.linspace(0, 1, 25)
    far = np.linalg.norm(end - start)
    line = start + (end - start) * t[:, None] - np.c_[np.zeros((25, 2)), chance.uniform(.22, .5) * far * 4 * t * (1 - t) * .5] + sum(np.sin(np.outer(t, np.full(3, k * np.pi))) * chance.normal(0, .22 / k, 3) for k in (2, 3, 5, 7))
    line[:, 2] = .25 + np.logaddexp(0, (line[:, 2] - .25) * 5) / 5
    b.rod('bark', line, chance.uniform(.012, .028), 5, .62, caps=False)
    way = np.degrees(np.arctan2(*(end - start)[1::-1]))
    for n in range(4, 21):
        if chance.random() < .33: drape(b, line[n], way, chance, chance.beta(1.5, 3) * 2.2 + .3)
        elif chance.random() < .3: card(b, 'broad', line[n], (chance.normal(0, .2), chance.normal(0, .2), -.5), around(chance.uniform(0, 6)) * .22, shade=(.6, .9))


def lies(b, material, at, half, chance, ground, shade=1.):
    """A flat picture that follows the ground it lies on."""
    a, line = chance.uniform(0, 2 * np.pi), np.linspace(-1, 1, 4)
    s, t = np.meshgrid(line, line)
    x, y = at[0] + half * (s * np.cos(a) - t * np.sin(a)), at[1] + half * (s * np.sin(a) + t * np.cos(a))
    p = np.stack([x, y, ground(x, y) + .028], -1).reshape(-1, 3)
    b.points(material, p, np.tile((0, 0, 1.), (16, 1)), np.stack([(s + 1) / 2, (1 - t) / 2], -1).reshape(-1, 2), lattice(4, 4), shade)


def floats(b, material, at, half, chance, z, places=(0, 0, 1, 1), shade=1.):
    a = chance.uniform(0, 2 * np.pi)
    up, side = around(a) * half, around(a - 1.5708) * half
    card(b, material, np.array((*at, z)) - up, up * 2, side, places, rows=2, shade=(shade, shade))
