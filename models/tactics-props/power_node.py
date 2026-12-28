"""The power node: a stepped square of black iron, a coil on each corner, a cage in the middle where violet lightning stands; it blows up and leaves a burnt crater with torn cables."""
from prop_kit import *
UNIT[0] = 5.                                                                  # 3 x 3 x 3 m is 60 x 60 x 60
pick = np.random.default_rng(17)
square = lambda w, r=2.: rounded(w, w, r, 4)
at = lambda q, z: np.c_[q, np.full(len(q), z)]
STILL = [(0, (0, 0, 0), (0, 0, 0), 1)]
GONE = .001
# the plinth stays when the rest is blown away
loft([at(square(57, 4), 0), at(square(59.4, 4.4), .8), at(square(60, 4.6), 3.2), at(square(60, 4.6), 6.4), at(square(58.6, 4.2), 8.0), at(square(55, 3.6), 8.8)], 'plinth', True, True, 35)
for f in (FRONT, BACK, LEFT, RIGHT):
    with At((0, 0, 0), f):
        for x in (-17, 17):
            slab([rounded(17, 3.6, .8, 3, (x, 3.6))], 29.6, 30.4, 'plate', .2)
            rivets([(x + s * 7.2, 3.6, 30.4) for s in (-1, 1)], (0, 0, 1), .5)
        slab([rounded(12, 4.6, 1, 3, (0, 3.7))], 29.6, 30.9, 'black', .3)
        for x in (-3.5, 0, 3.5):
            slab([rounded(2.0, 3.0, .5, 3, (x, 3.7))], 30.8, 31.2, 'plate', .12)
with Node('works'):
    for a, b, w0, w1, m in ((8.6, 14.0, 53, 47, 'plinth'), (13.8, 15.4, 45, 45, 'black'), (15.2, 17.4, 42, 40, 'plate')):
        loft([at(square(w0, 3), a), at(square(w0, 3), a + .6), at(square(w1, 2.6), b - .5), at(square(w1 - 1, 2.4), b)], m, False, True, 35)
    for f in (FRONT, BACK, LEFT, RIGHT):                                      # ribs and hoses down the slope in the middle of each side
        with At((0, 0, 0), f):
            for x in (-5.4, -3.2, 3.2, 5.4):
                pipe([(x, 17.8, 17.5), (x, 17.8, 20.4), (x, 14.4, 23.6), (x, 8.0, 27.4), (x, 5.4, 30.4), (x, 1.0, 30.6)], .62, 'cable' if abs(x) > 4 else 'bright', 8, 2.0, 3)
            slab([rounded(5.4, 5, .6, 3, (0, 11.2))], 24.6, 27.6, 'black', .4)
            slab([rounded(3.6, 3, .5, 3, (0, 11.2))], 27.4, 28.0, 'bright', .2)
            for x in (-1, 0, 1):
                block((x, 11.2, 28.0), (.28, .8, .25), 'green', .04, 0)
    # a stepped tower on each corner with its coil
    for sx in (-1, 1):
        for sy in (-1, 1):
            with At((sx * 17.2, sy * 17.2, 0)):
                for z0, z1, w, m in ((8.6, 12.2, 22, 'plinth'), (12.0, 14.6, 19.8, 'black'), (14.4, 16.4, 20.6, 'black'), (16.2, 19.0, 17.0, 'black'), (18.8, 20.6, 18.0, 'black'), (20.4, 23.0, 14.6, 'black'), (22.8, 24.2, 15.8, 'black')):
                    loft([at(square(w, 1.6), z0), at(square(w, 1.6), z1 - .5), at(square(w - 1.2, 1.3), z1)], m, False, True, 35)
                for u in (-6.4, 6.4):
                    for v in (-6.4, 6.4):
                        nut((u, v, 24.2), r=.75, high=.6, material='rivet')
                lathe([(4.6, 24.0), (4.6, 25.2), (3.9, 25.8), (3.0, 25.9)], 'plate', 28, 35, False, True)
                lathe([(2.55, 25.6), (2.55, 40.6)], 'core', 20, 35, False, False)
                turns, n = 11, 11 * 13
                t = np.arange(n + 1) / 13 * 2 * np.pi
                tube(np.c_[np.cos(t) * 3.15, np.sin(t) * 3.15, 26.4 + t / (2 * np.pi) * 1.24], .56, 'coil', 5, start=False, end=False)
                lathe([(3.6, 40.4), (3.7, 41.2), (3.0, 41.9), (1.4, 42.1), (1.2, 43.2), (.6, 43.7), (.02, 43.8)], 'plate', 24, 40, True, False)
                # the arm that carries the current to the head of the cage
                q = np.array([-sx, -sy, 0]) / math.sqrt(2)
                pipe([q * 3.2 + (0, 0, 41.0), q * 5.2 + (0, 0, 44.6), q * 6.0 + (0, 0, 50.5), q * 20.6 + (0, 0, 57.6)], .72, 'black', 10, 3.0, 4)
                with At(q * 20.6 + (0, 0, 57.6)):
                    block((0, 0, 0), (1.2, 1.2, 1.2), 'plate', .4, 2)
                pipe([q * -4.4 + (0, 0, 24.6), q * -8.8 + (0, 0, 23.6), q * -11.4 + (0, 0, 17.6), q * -12.4 + (0, 0, 9.0)], .6, 'cable', 8, 2.4, 4)
    # the drum in the middle with a crown of hoops
    lathe([(16.2, 17.0), (16.2, 18.4), (15.2, 19.0), (14.6, 19.2), (14.6, 28.4), (15.2, 28.8), (15.2, 30.0), (14.2, 30.5), (12.6, 30.5), (12.0, 29.6), (11.8, 25.0), (3.4, 24.2), (3.0, 25.4), (.02, 25.6)], 'plate', 44, 35, False, False)
    for k in range(20):
        a = k * 2 * np.pi / 20
        w = np.array([math.cos(a), math.sin(a), 0])
        block(w * 14.7 + (0, 0, 23.8), (.55, .62, 4.4), 'bright', .1, 0, turned(z=math.degrees(a)))
        s = np.array([-w[1], w[0], 0])
        pipe([w * 13.8 + (0, 0, 30.2) - s * 1.3, w * 14.6 + (0, 0, 33.2) - s * 1.0, w * 14.6 + (0, 0, 33.2) + s * 1.0, w * 13.8 + (0, 0, 30.2) + s * 1.3], .32, 'bright', 5, 1.2, 2, start=False, end=False)
    for k in range(8):
        a = (k + .5) * 2 * np.pi / 8
        rivets([(math.cos(a) * 15.4, math.sin(a) * 15.4, 19.0)], (0, 0, 1), .6)
    # the mast that hangs into the cage, held by the arms and two hoops
    lathe([(.9, 38.5), (1.3, 39.4), (1.1, 41), (1.1, 55.8), (1.9, 56.2), (1.9, 58.6), (1.1, 59.2), (1.0, 60)], 'bright', 18, 35, True, True)
    for z in (44, 47, 50):
        lathe([(1.1, z - .7), (2.2, z - .4), (2.2, z + .4), (1.1, z + .7)], 'core', 20, 35, False, False)
    for turn in (0, 90):
        with At((0, 0, 0), turned(z=turn)):
            t = np.radians(np.linspace(0, 180, 25))
            tube(np.c_[np.cos(t) * 13.4, 0 * t, 29.8 + np.sin(t) * 12.6], .42, 'bright', 8)
# lightning: forked lines between the mast and the crown; three sets take turns
def bolt(a, b, rough, n):
    a, b = np.array(a, float), np.array(b, float)
    t = np.linspace(0, 1, n)[:, None]
    q = a + (b - a) * t
    q[1:-1] += pick.normal(0, rough, (n - 2, 3))
    return q


for s in range(3):
    with Node(f'arcs_{s + 1}', (0, 0, 34)):
        for k in range(6):
            a = k * np.pi / 3 + s * .7 + pick.uniform(-.3, .3)
            r = 11.8
            q = bolt((0, 0, 38.4), (math.cos(a) * r, math.sin(a) * r, 30.2), .85, 9)
            tube(q, np.linspace(.34, .10, 9), 'arc', 4, start=False, end=False, crease=180)
            j = 3 + k % 3
            e = q[j] + (math.cos(a + .7) * 5, math.sin(a + .7) * 5, -3.4)
            tube(bolt(q[j], e, .5, 5), np.linspace(.15, .04, 5), 'arc', 3, start=False, end=False, crease=180)
        for k in range(2):
            t = np.linspace(0, 2 * np.pi, 22) + s
            q = np.c_[np.cos(t) * 11.2, np.sin(t) * 11.2, 28.6 + k * 3 + pick.normal(0, .5, 22)]
            tube(q, .10, 'arc', 3, start=False, end=False, crease=180)
with Node('glow', (0, 0, 32)):
    k = np.radians(np.linspace(-50, 88, 12))
    lathe([(max(.02, math.cos(u) * 11.6), 31 + math.sin(u) * 11.2) for u in k], 'halo', 32, 180, False, False)
    lathe([(max(.02, math.cos(u) * 3.4), 35 + math.sin(u) * 3.6) for u in np.radians(np.linspace(-89, 89, 9))], 'heart', 20, 180, False, False)
CLIPS['idle'] = {}
show = {0: (0, 1, 5, 6, 10, 11, 16), 1: (2, 3, 7, 8, 12, 17, 18), 2: (4, 9, 13, 14, 15, 19)}
STEP = 1 / 12
for s in range(3):
    keys = []
    for j in range(21):
        on = (j % 20) in show[s]
        size = 1 if on else GONE
        turn = (0, 0, (j % 20) * 47 % 360)
        keys += [(j * STEP, (0, 0, 0), turn, size), (j * STEP + STEP - 1 / 24, (0, 0, 0), turn, size)]
    CLIPS['idle'][f'arcs_{s + 1}'] = keys[:-1]
CLIPS['idle']['glow'] = [(j * STEP, (0, 0, 0), (0, 0, 0), 1 + .07 * math.sin(j * 1.9) * (j % 20 > 0) + .05 * math.sin(j * 4.1) * (j % 20 > 0)) for j in range(21)]
# what it leaves: a crater of burnt iron and stone, torn cables
with Node('wreck', (0, 0, 5)):
    n = 34
    g = np.linspace(-26.6, 26.6, n)
    X, Y = np.meshgrid(g, g)
    R = np.hypot(X, Y)
    rough = sum(pick.uniform(.5, 1.) * np.sin(X * a + b) * np.cos(Y * c + d) for a, b, c, d in ((.31, 1, .27, 2), (.52, 4, .61, 1), (.93, 2, .81, 5), (1.4, 0, 1.6, 3)))
    edge = np.clip((26.6 - np.maximum(np.abs(X), np.abs(Y))) / 4, 0, 1)
    Z = 8.75 + edge * (.8 + 1.1 * np.abs(rough) + 2.4 * np.exp(-((R - 15) / 4.5) ** 2) - 6.5 * np.exp(-(R / 9.5) ** 2) + pick.uniform(-.35, .35, X.shape))
    tower = np.clip((9.6 - np.maximum(np.abs(np.abs(X) - 16.4), np.abs(np.abs(Y) - 16.4))) / 1.6, 0, 1)   # stumps of the towers, broken off ragged
    Z = Z + tower * (1.6 + 2.6 * np.abs(np.sin(X * .9 + 2 * np.sin(Y * .7)) * np.cos(Y * .8 + X * .3)) + pick.uniform(-.5, 1.1, X.shape))
    v = np.stack([X, Y, Z], -1).reshape(-1, 3)
    put(v, [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(n - 1) for j in range(n - 1)], 'burnt', 25)
    for k in range(26):                                                       # shards of plate standing in it
        a, r = pick.uniform(0, 6.28), pick.uniform(7, 24)
        c = (math.cos(a) * r, math.sin(a) * r)
        j, i = (int(np.clip((u + 26.6) / 53.2 * (n - 1), 0, n - 1)) for u in c)
        block((*c, Z[i, j] + .3), (pick.uniform(.8, 3.0), pick.uniform(.6, 2.0), pick.uniform(.25, .9)), 'burnt', .15, 1, turned(*pick.uniform(-50, 50, 2), pick.uniform(0, 180)))
    for k in range(12):
        a = (k + .5) * np.pi / 6 + pick.uniform(-.15, .15)
        w, s = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
        e = 30.5 / max(abs(w[0]), abs(w[1]))
        m = pick.uniform(-1, 1, 4)
        line = [w * (e - 9) + (0, 0, 8.6), w * (e - 2) + (0, 0, 9.6), w * (e + 1.6) + (0, 0, 5.2), w * (e + 4) + s * 2 * m[0] + (0, 0, .7), w * (e + 9) + s * 5 * m[1] + (0, 0, .6), w * (e + 13) + s * (5 * m[1] + 4 * m[2]) + (0, 0, .7), w * (e + 14) + s * (5 * m[1] + 7 * m[2]) + (0, 0, 2.6)]
        tube(curve(line, 2.2), .5, 'cable', 6)
REST['wreck'] = GONE
# pieces thrown out
BITS = 10
for k in range(BITS):
    a = k * 2 * np.pi / BITS + pick.uniform(-.2, .2)
    home = np.array([math.cos(a) * 12, math.sin(a) * 12, 22])
    with Node(f'bit_{k + 1}', home):
        with At(home, turned(*pick.uniform(0, 180, 3))):
            if k % 3 == 0:
                t = np.arange(4 * 12 + 1) / 12 * 2 * np.pi
                tube(np.c_[np.cos(t) * 3.1, np.sin(t) * 3.1, (t / 6.28 - 2) * 1.6], .56, 'burnt', 6)
            else:
                w = pick.uniform(2, 5, 2)
                slab([np.array([(-w[0], -w[1]), (w[0] * .7, -w[1] * .8), (w[0], w[1] * .3), (w[0] * .2, w[1]), (-w[0] * .8, w[1] * .6)])], -.5, .5, 'burnt', .2)
    REST[f'bit_{k + 1}'] = GONE
    far, up, spin = pick.uniform(26, 48), pick.uniform(26, 60), pick.uniform(-360, 360, 3)
    keys = [(0, (0, 0, 0), (0, 0, 0), GONE), (.04, (0, 0, 0), (0, 0, 0), 1)]
    for t in np.linspace(.1, 1, 10):
        keys.append((.04 + 1.15 * t, (math.cos(a) * far * t, math.sin(a) * far * t, up * 4 * t * (1 - t) - 20.6 * t), tuple(spin * t), 1))
    CLIPS.setdefault('death', {})[f'bit_{k + 1}'] = keys
hide = [(0, (0, 0, 0), (0, 0, 0), 1), (.08, (0, 0, 0), (0, 0, 0), 1.06), (.125, (0, 0, 0), (0, 0, 0), GONE), (1.25, (0, 0, 0), (0, 0, 0), GONE)]
for name in ('works', 'arcs_1', 'arcs_2', 'arcs_3', 'glow'):
    CLIPS['death'][name] = hide
CLIPS['death']['wreck'] = [(0, (0, 0, 0), (0, 0, 0), GONE), (.08, (0, 0, 0), (0, 0, 0), GONE), (.125, (0, 0, 0), (0, 0, 0), 1), (1.25, (0, 0, 0), (0, 0, 0), 1)]
PIVOT['works'] = (0, 0, 14)
LOOSE.update(['works', 'wreck'] + [f'bit_{k + 1}' for k in range(BITS)])
CLEAR['arc'] = (rgb('c39cff'), 1., .3, 0, 5.)
REST.update(arcs_2=GONE, arcs_3=GONE)
CLEAR['halo'] = (rgb('8a5cff'), .16, .5, 0, .9)
CLEAR['heart'] = (rgb('c9a8ff'), .45, .5, 0, 5.)


def burnt(d):
    rusted(rgb('3d3b37'), .42, 31, .9, big=9.)(d)
    d.tone(d.fuzz(5., 33, 5) * .45)
    d.lay(rgb('14110f'), ramp(d.fuzz(7., 35, 5) - np.hypot(d.p[:, 0], d.p[:, 1]) * .022 + .75, -.2, .7) * .88, .95, 0)


STUFF = dict(plinth=steel_of(rgb('6c6f66'), 1, .48, .9, share=.12, big=12), black=steel_of(rgb('2a2523'), 3, .5, .85, share=.1, worn=2.4), plate=steel_of(rgb('8f9089'), 5, .38, .8, share=.08), bright=steel_of(rgb('b3b1aa'), 7, .28, .6),
             core=steel_of(rgb('4a3a34'), 9, .5, .8), coil=steel_of(rgb('9a6a56'), 11, .34, .8, worn=1.7), cable=rubber(seed=13), rivet=metal(rgb('8d857a'), .4, .7, 15), green=glows(rgb('38ff48'), 17), burnt=burnt)
finish('power_node', STUFF, 2048, sight=(9., .95, .4), centre=False)
V = SIZE
photograph('power_node', {'a': ((-110, -140, 100), (0, 0, 24), 34, V), 'n': ((-22, -50, 52), (0, 0, 34), 44, V)})
for name in ('works', 'arcs_1', 'arcs_2', 'arcs_3', 'glow'):
    for o in bpy.data.objects:
        if o.name.startswith(name) or o.name.startswith('arc'):
            o.scale = (GONE,) * 3
for o in bpy.data.objects:
    if o.name == 'wreck' or o.name.startswith('wreck'):
        o.scale = (1, 1, 1)
photograph('power_node', {'d': ((-110, -140, 100), (0, 0, 10), 36, V)})
