"""A shelf made of what lay about: warped planks on piles of grey blocks, three loose boards on top, rusty tins and a rag left on it."""
from prop_kit import *
UNIT[0] = 2.5                                                                 # 2.25 x 1.75 x .75 m is 90 x 70 x 30
pick = np.random.default_rng(8)


def plank(x0, x1, y0, y1, z, thick, material, sag, twist, seed):
    """A sawn board that bends between its piles, its ends split."""
    r = np.random.default_rng(seed)
    xs = np.linspace(x0, x1, 15)
    ys = np.linspace(y0, y1, 5)
    ragged = r.uniform(-.9, .9, (2, 5))
    top, low = [], []
    for i, x in enumerate(xs):
        u = 2 * (x - x0) / (x1 - x0) - 1
        for j, y in enumerate(ys):
            v = 2 * (y - y0) / (y1 - y0) - 1
            xx = x + (ragged[0, j] if i == 0 else ragged[1, j] if i == 14 else 0)
            h = z - sag * math.cos(u * 1.57) ** 2 + twist * u * v + .25 * math.sin(x * .21 + seed) + .15 * v * v
            top.append((xx, y + .3 * math.sin(x * .13 + seed), h + thick))
            low.append((xx, y + .3 * math.sin(x * .13 + seed), h))
    v = np.array(top + low)
    n = 75
    f = []
    for i in range(14):
        for j in range(4):
            a = i * 5 + j
            f += [(a, a + 5, a + 6, a + 1), (n + a, n + a + 1, n + a + 6, n + a + 5)]
        for a, s in ((i * 5, 1), (i * 5 + 4, -1)):
            q = (a, n + a, n + a + 5, a + 5)
            f.append(q if s > 0 else q[::-1])
    for j in range(4):
        f.append((j, j + 1, n + j + 1, n + j))
        f.append((70 + j, n + 70 + j, n + 71 + j, 71 + j))
    put(v, f, material, 40)


levels = (12.2, 25.6, 39.0, 52.4)                                             # undersides of the boards
z = 0.
for k, top in enumerate((12.2, 25.4, 38.8, 52.2, 64.6)):
    for s in (-1, 1):
        x, y, a = s * 31 + pick.uniform(-1.6, 1.6), pick.uniform(-.8, .8), pick.uniform(-5, 5)
        with At((x, y, (z + top) / 2), turned(z=a, x=pick.uniform(-.5, .5))):
            h = (top - z) / 2 + .15
            q = rounded(19, 23, .8, 2)
            holes = [rounded(6.4, 15.5, 1.2, 3, (c, 0)) for c in (-4.3, 4.3)]
            slab([q] + holes, -h, h, 'brick', .45, bottom=True)               # a hollow block
            for c in (-1, 1):                                                 # its ends are recessed
                block((c * 9.55, 0, 0), (.25, 8.2, h - 1.8), 'brick', .2, 1)
            if k in (1, 3) and s > 0 or k == 0 and s < 0:                     # a broken corner lies as crumbs
                for _ in range(4):
                    block((pick.uniform(-8, 8), -12 + pick.uniform(-2, 0), -h + .5), pick.uniform(.35, .9, 3), 'brick', .2, 1, turned(*pick.uniform(0, 90, 3)))
    z = top + 1.3
for k, zz in enumerate(levels):
    plank(-44.5 + pick.uniform(-1, 1), 44.5 + pick.uniform(-1, 1), -14.6, .2, zz - .1, 1.3, 'plank', .9 + .4 * k, .35, 10 + k)
    plank(-43 + pick.uniform(-2, 2), 43.5 + pick.uniform(-2, 1), .7, 14.4, zz - .05, 1.3, 'plank', 1.3, -.4, 20 + k)
for k, (a, b) in enumerate(((-15, -9.2), (-8.6, -2.2), (-1.5, 4.4), (5.3, 9.6), (10.3, 15))):
    plank(-45 + pick.uniform(-1.5, 2), 45 + pick.uniform(-2, .5), a, b, 64.4 + pick.uniform(-.1, .5), 1.7, 'pale', .5 + .5 * pick.random(), pick.uniform(-.5, .5), 30 + k)
for k in range(5):
    for x in (-32, 31):
        for y in ((-12, -5.5, 1.5, 7.5, 12.6)[k],):
            with At((x + pick.uniform(-2, 2), y, 66.2)):
                lathe([(.02, .3), (.5, .28), (.55, .05), (.4, -.3)], 'iron', 8, 35, False, False)
TIN = [(3.0, 0), (3.2, .25), (3.0, .6), (3.0, 2.4), (3.12, 2.7), (3.0, 3.0), (3.0, 5.6), (3.12, 5.9), (3.0, 6.2), (3.0, 8.0), (3.2, 8.4), (2.95, 8.5), (2.8, 7.6), (.02, 7.6)]
for x, y, zz, k in ((14, -4, 53.0, 1.1), (18.6, 2.6, 53.1, .85), (-8, 4, 39.2, 1.0), (4, -6, 26.0, .9)):
    with At((x, y, zz + .3), turned(z=pick.uniform(0, 90))):
        lathe([(r * k, h * k) for r, h in TIN], 'iron', 20, 35, True, False)
with At((-3.2, -4.5, 13.6 + 2.6), upon((1, .3, .02))):                        # one lies on its side
    lathe([(r * .85, h * .85) for r, h in TIN], 'iron', 20, 35, True, False)
for (cx, cy, cz, r) in ((15.5, -8.5, 13.4, 6.5), (-11, -9.6, 53.1, 5.4)):       # a rag thrown over the edge
    n = 17
    g = np.linspace(-1, 1, n)
    v = []
    for a in g:
        for b in g:
            x, y = a * r * (1 + .12 * math.sin(5 * b)), b * r * 1.25
            over = max(0., -(cy + y) - 14.8)
            wave = .8 + .9 * math.sin(a * 5.2 + b * 2) * math.cos(b * 4.1 - a) + .35 * math.sin(a * 11 + b * 7)
            v.append((cx + x, max(cy + y, -15.3 - .5 * wave), cz + (wave if not over else wave * .3 - over)))
    v = np.array(v)
    f = [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1) for i in range(n - 1) for j in range(n - 1)]
    put(v, f, 'rag', 70)
    put(v - (0, 0, .16), [q[::-1] for q in f], 'rag', 70)


def brick(d):
    d.c[:], d.r[:] = rgb('7d8074'), .92
    a, b = d.fuzz(6., 1, 5), d.fuzz(1.2, 3, 5)
    pits = ramp(d.fuzz(.55, 5, 3), .42, .62)
    d.tone(a * .22 + b * .16)
    d.lay(rgb('5d6152'), ramp(a + b * .5, .1, .9) * .5)
    d.lay(rgb('a3a394'), ramp(d.edge + b * .35, .45, .95) * .7)
    d.lay(rgb('4a4a3e'), pits * .7)
    d.h += b * .06 - pits * .1 + d.noise(.12, 7) * .012
    dirt(d, .9, seed=9)


STUFF = dict(brick=brick, plank=wood(rgb('6b4632'), 11, (1, 9, 9), .78, 1., rgb('332018')), pale=wood(rgb('b98b62'), 13, (1, 9, 9), .75, .8, rgb('6e4a30')), iron=rusted(rgb('8a8378'), .85, 15, .7, .5, big=2.5, metal_=.5), rag=cloth(rgb('8a4524'), 17) if 'cloth' in globals() else plastic(rgb('8a4524'), .95, 17))
finish('brick_shelf', STUFF, 2048, sight=(7., .9, .4), centre=False)
V = SIZE
photograph('brick_shelf', {'a': ((-90, -150, 110), (0, 0, 32), 36, V), 'n': ((-24, -70, 62), (6, 0, 44), 40, V)})
