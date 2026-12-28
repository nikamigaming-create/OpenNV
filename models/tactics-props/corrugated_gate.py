"""A sliding gate of rusty corrugated sheets tied to a frame of pipe; torn wire netting above, one car wheel, a hoop of pipe at each end."""
from prop_kit import *
UNIT[0] = 5.                                                                  # 11.75 x 3 x .25 m is 235 x 60 x 5
pick = np.random.default_rng(8)
L = 114.
def bar(x):                                                                   # the frame sags a little
    return 57.4 - 1.5 * np.sin((np.asarray(x) + L) / (2 * L) * np.pi) + .3 * np.sin(np.asarray(x) * .09)


with Node('gate'):
    xs = np.linspace(-L, L, 33)
    tube(np.c_[xs, 0 * xs + .4, bar(xs)], .85, 'pipe', 10)
    tube(np.c_[xs, 0 * xs + .6, 8.4 + .25 * np.sin(xs * .07)], .8, 'pipe', 10)
    tube(np.c_[xs, 0 * xs + .6, 25.5 + .3 * np.sin(xs * .05 + 1)], .7, 'pipe', 8)
    for x in (-L, -58, -2, 55, L):
        z = np.linspace(2.4, bar(x), 7)
        tube(np.c_[x + .25 * np.sin(z * .2), 0 * z + .6, z], .85 if abs(x) == L else .7, 'pipe', 10)
        for h in (8.4, 25.5):                                                 # welds and clamps
            with At((x, .6, h), upon((1, 0, .02))):
                lathe([(1.1, -1.2), (1.25, -.8), (1.25, .8), (1.1, 1.2)], 'clamp', 10, 35, False, False)
    for a, b in ((-L, -58), (-2, -58), (-2, 55), (L, 55)):
        tube([(a, 1.7, 9), (b, 1.7, 25)], .55, 'pipe', 8)
    # sheets, each with a top of its own; ragged where it has rusted through
    edges = np.array([-115, -88, -63, -36, -10, 16, 41, 66, 92, 115.])
    tops = [(33, 36), (39, 30), (27, 25), (34, 38), (38, 41), (43, 40), (37, 39), (43, 44), (46, 43)]
    for k, ((a, b), (h0, h1)) in enumerate(zip(zip(edges, edges[1:]), tops)):
        a, b = a - .9, b + .9
        n = int((b - a) / .80)
        x = np.linspace(a, b, n)
        t = (x - a) / (b - a)
        teeth = pick.uniform(-1, 1, 40)
        top = h0 + (h1 - h0) * t + 1.4 * teeth[(x / 3.9 + 60).astype(int) % 40] * (.35 + (k in (1, 2, 6)) * 1.2) + .7 * np.sin(x * .7 + k)
        if k in (1, 2):
            top -= 5.5 * np.exp(-((t - (1 if k == 1 else 0)) / .28) ** 2)
        low = .9 + .55 * teeth[(x / 4.1 + 73).astype(int) % 40] + .4 * np.sin(x * .11 + k)
        out = -1.05 - .32 * (k % 2)
        rows = 7
        lean = pick.uniform(-.7, .7)
        dents = [(pick.uniform(a, b), pick.uniform(6, 30), pick.uniform(3, 7), pick.uniform(.3, 1.0)) for _ in range(3)]
        z = low + (top - low) * np.linspace(0, 1, rows)[:, None]
        X = np.broadcast_to(x, z.shape) + lean * (z / 40)
        y = out + .62 * np.sin(x * 2 * np.pi / 3.9)[None] + sum(d * np.exp(-((X - u) ** 2 + (z - v) ** 2) / r ** 2) for u, v, r, d in dents)
        y = y - .9 * np.maximum(z / top - .80, 0) * np.sin(x * .33 + k) * 3
        front = np.stack([X, y, z], -1).reshape(-1, 3)
        faces = [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(rows - 1) for j in range(n - 1)]
        across = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y[3])))]
        chart = lambda f: [(across[q % n], z[q // n, q % n]) for q in f]
        put(front, faces, 'sheet', 60, chart=[chart(f) for f in faces])
        back = [f[::-1] for f in faces]
        put(front + (0, .16, 0), back, 'sheet', 60, chart=[[(-u, v) for u, v in chart(f)] for f in back])
        rim = [i for i in range(n)] + [i * n + n - 1 for i in range(1, rows)] + [(rows - 1) * n + j for j in range(n - 2, -1, -1)] + [i * n for i in range(rows - 2, 0, -1)]
        line = front[rim]
        loft([line, line + (0, .16, 0)], 'sheet', False, False, 40)
        for h in (8.4, 25.5):                                                 # bolts with a big washer, and twists of wire
            for u in np.linspace(a + 3, b - 3, 4):
                j = int(np.argmin(np.abs(x - u)))
                i = int(np.argmin(np.abs(z[:, j] - h)))
                q = np.array([X[i, j], y[i, j], z[i, j]])
                with At(q, upon((0, -1, 0))):
                    lathe([(.75, 0), (.7, .16), (.42, .16), (.40, .52)], 'clamp', 6, 35, False, True)
    # what is left of the netting: diagonal wires that hang from the bar, torn off at different lengths
    for k in range(118):
        x0 = -L + 2 + k * 1.93
        gone = .5 + .5 * math.sin(x0 * .055 + 1.3) + .35 * math.sin(x0 * .21)
        n = int(np.clip(1 + gone * 7 + pick.uniform(-2, 2), 1, 9))
        x, z, way, line = x0, float(bar(x0)) - .7, 1 if k % 2 else -1, []
        for j in range(n + 1):
            line.append((x, .4 + .12 * (-1) ** j + (j / 9) ** 2 * pick.uniform(-1.5, 1.5), z))
            x, z, way = x + way * .97, z - 1.65, -way
        if len(line) > 2:
            line[-1] = np.array(line[-1]) + (pick.uniform(-1, 1), pick.uniform(-1, 1), .5)
        tube(line, .085, 'wire', 3, start=False, end=False, crease=130)
    for x in np.linspace(-L + 4, L - 4, 29):                                  # ties round the bar
        with At((x, .4, bar(x)), upon((1, 0, .02))):
            lathe([(.95, -.2), (1.05, 0), (.95, .2)], 'wire', 10, 50, False, False)
        tube([(x, .4, bar(x) - .9), (x + .3, .1, bar(x) - 2.3)], .10, 'wire', 4)
    for x in (-86, -30, 27, 84):                                              # hooks under the bar
        pipe([(x, .4, bar(x) - .6), (x, .4, bar(x) - 2.8), (x + .9, .4, bar(x) - 3.4)], .30, 'pipe', 8)
    # the wheel of a car before its left end
    with At((-L + 1.5, -4.6, 6.2), upon((0, -1, 0))):
        prof = [(3.7, -1.9), (4.6, -2.25), (5.5, -2.1), (6.05, -1.55), (6.2, -.8), (6.2, .8), (6.05, 1.55), (5.5, 2.1), (4.6, 2.25), (3.7, 1.9)]
        lathe(prof, 'tyre', 40, 50, False, False)
        lathe([(.02, -.4), (1.3, -.4), (3.1, -.6), (3.4, -1.9), (3.78, -2.0), (3.78, 2.0), (3.5, 2.1), (3.25, 1.5), (3.0, .5), (2.0, .2), (1.6, .9), (1.2, 1.15), (.02, 1.2)], 'rim', 26, 35, False, False)
        for k in range(24):                                                   # tread blocks
            a = k * 2 * np.pi / 24
            for z in (-.95, .95):
                block((6.12 * math.cos(a + z * .06), 6.12 * math.sin(a + z * .06), z), (.30, .52, .62), 'tyre', .02, 0, turned(z=math.degrees(a)))
        for k in range(5):
            a = k * 2 * np.pi / 5
            nut((2.3 * math.cos(a), 2.3 * math.sin(a), .25), r=.38, high=.4, material='clamp')
    tube([(-L + 1.5, .6, 6.2), (-L + 1.5, -4.2, 6.2)], .8, 'pipe', 10)
    block((-L + 1.5, .6, 6.2), (2.0, 1.1, 2.6), 'pipe', .3, 1)
for x in (-117.2, 117.2):                                                     # the hoops it runs through
    pipe([(x, -3.6, 0), (x, -3.6, 59.2), (x, 3.6, 59.2), (x, 3.6, 0)], .95, 'post', 12, 2.4, 5)
    for y in (-3.6, 3.6):
        with At((x, y, 0)):
            loft([np.c_[ring_(r, 14) * (1 + .1 * np.sin(np.arange(14) * 2.3)[:, None]), np.full(14, z)] for r, z in ((2.7, 0), (2.5, .5), (1.6, .9), (.9, 1.0))], 'concrete', False, False, 40)
        rivets([(x, y - .95 * np.sign(y) * -1, 30)], (0, np.sign(y), 0), .5, 'clamp')
CLIPS['open'] = {'gate': [(0, (0, 0, 0), (0, 0, 0), 1), (2.4, (220, 0, 0), (0, 0, 0), 1)]}
LOOSE.add('gate')
zinc = rgb('7d7a74')


def sheet(d):
    rusted(zinc, .60, 1, .7, .6, big=16., run=.8, light=rgb('87492a'), rust=rgb('5f3520'))(d)
    d.tone((d.seed - .5) * .5)
    d.lay(rgb('2a1710'), ramp(d.fuzz(9., 77, 5) + d.seed - .5, .35, .9) * .55)
    d.lay(rgb('2e1a12'), ramp(d.p[:, 2] + 3 * d.fuzz(6., 79, 4), 7, 0) * .6)


pole = rusted(rgb('8a4a33'), .55, 21, .6, big=8., light=rgb('8f4f33'), rust=rgb('6d3a26'))
STUFF = dict(sheet=sheet, pipe=rusted(rgb('70422c'), .75, 11, .7, big=9., light=rgb('87492a'), rust=rgb('633621')), post=pole, clamp=rusted(rgb('77706a'), .55, 31, .6, big=3.), wire=rusted(rgb('77604f'), .6, 41, .4, big=3.), tyre=rubber(rgb('242220'), 51, .9),
             rim=rusted(rgb('7a3a26'), .5, 61, .8, big=4.), concrete=painted(rgb('8a857a'), seed=71, gloss=.9))
finish('corrugated_gate', STUFF, 2048, sight=(7., .9, .4), centre=False)
V = SIZE
photograph('corrugated_gate', {'a': ((-190, -330, 170), (0, 0, 24), 34, V), 'b': ((190, 330, 120), (0, 0, 24), 34, V), 'c': ((-150, -78, 40), (-92, 0, 24), 40, V), 'n': ((20, -60, 60), (10, 0, 42), 42, V)})
