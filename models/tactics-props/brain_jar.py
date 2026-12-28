"""A brain in a jar: a glass bell between two riveted arches on a square bronze foot with four bent pipes; a brain with its spine hangs in it and bubbles rise."""
from prop_kit import *
sys.path.insert(1, os.path.join(os.path.dirname(HERE), 'sea-models'))
from nave_kit import blend, carve, overlap, limb, ellipsoid, vec, length      # noqa: E402
from ruinkit import noise3                                                    # noqa: E402
UNIT[0] = 5.                                                                  # 1.5 x 3 x 1.5 m is 30 x 60 x 30
RAT = globals().get('RAT', False)
NAME = 'rat_jar' if RAT else 'brain_jar'
pick = np.random.default_rng(5)
at = lambda q, z: np.c_[q, np.full(len(q), z)]
sq = lambda w, r=1.: rounded(w, w, r, 3)
loft([at(sq(23.4, 1.6), 0), at(sq(24, 1.6), .5), at(sq(24, 1.6), 1.4), at(sq(22.8, 1.4), 1.9)], 'bronze', True, True, 35)
loft([at(sq(19.6), 1.8), at(sq(18.4), 3.4), at(sq(17), 9.4), at(sq(18.6), 10.0), at(sq(18.6), 11.2), at(sq(17.4), 11.8)], 'bronze', False, True, 30)
for sx in (-1, 1):
    for sy in (-1, 1):
        with At((sx * 10.4, sy * 10.4, 1.7)):                                 # copper feet with a pale knob
            lathe([(1.7, 0), (1.7, .8), (1.3, 1.2), (.9, 1.2), (.8, 1.9), (.02, 2.1)], 'copper', 16, 35, False, False)
        block((sx * 8.7, sy * 8.7, 6.6), (1.0, 1.0, 5.2), 'dark', .3, 2)
        a = np.array([sx * 7.6, sy * 3.6 if sx * sy > 0 else sy * 7.6, 0])
        if sx * sy > 0:
            line = [(sx * 8, sy * 4.4, 7.4), (sx * 12.6, sy * 4.4, 7.4), (sx * 13.4, sy * 4.4, 6.4), (sx * 13.4, sy * 4.4, .3)]
        else:
            line = [(sx * 4.4, sy * 8, 7.4), (sx * 4.4, sy * 12.6, 7.4), (sx * 4.4, sy * 13.4, 6.4), (sx * 4.4, sy * 13.4, .3)]
        pipe(line, 1.25, 'pipe', 14, 3.2, 6)
        with At(line[0], upon(np.array(line[1]) - line[0])):
            lathe([(2.1, -.2), (2.1, .8), (1.6, 1.1), (1.6, 1.8), (1.3, 2.0)], 'copper', 16, 35, False, False)
        with At((*line[-1][:2], 0)):
            lathe([(2.3, 0), (2.3, .7), (1.6, 1.0), (1.5, 1.8), (1.25, 2.0)], 'pipe', 18, 35, False, False)
with At((0, -8.8, 0), FRONT):                                                 # a gauge, a speaker, a bent wire, a plate
    with At((3.0, 6.9, -.2)):
        lathe([(2.3, 0), (2.4, 1.0), (2.0, 1.5), (1.8, 1.2)], 'pipe', 24, 35, False, False)
        lathe([(1.85, 1.1), (.02, 1.12)], 'dial', 24, 35, False, False)
        PARTS[-1]['own'] = (PARTS[-1]['v'] - FRAME[-1][0]) @ FRAME[-1][1]
        block((.35, .35, 1.25), (.95, .10, .05), 'red', .03, 1, turned(z=45))
    with At((-3.6, 6.9, -.2)):
        lathe([(2.6, 0), (2.6, .9), (2.2, 1.2), (2.0, .6), (.6, .3), (.02, .3)], 'dark', 22, 35, False, False)
        for k in range(-2, 3):
            block((0, k * .75, .9), (1.9 * math.cos(k * .42), .16, .2), 'copper', .08, 1)
    pipe([(3.2, 4.6, .4), (3.2, 3.2, 1.6), (-1.6, 3.0, 1.8), (-3.4, 3.0, .4)], .3, 'pipe', 8, 1.0, 4)
with At((8.8, 0, 0), RIGHT):
    slab([rounded(7, 4.2, .6, 3, (0, 6.4))], -.5, .2, 'copper', .15)
    for x in (-2, 0, 2):
        with At((x, 6.6, .2)):
            lathe([(.7, 0), (.7, .3), (.5, .5), (.45, .9), (.02, 1.0)], 'red' if x == 0 else 'pipe', 12, 40, False, False)
for f in (BACK, LEFT):
    with At((0, 0, 0), f):
        for y in np.linspace(4, 8.4, 5):
            slab([rounded(8, .55, .22, 2, (0, y))], 8.2, 9.4 - (y - 4) * .1, 'dark', .1)
# the pot and the collar the bell stands in
lathe([(8.6, 11.6), (8.8, 12.4), (8.4, 12.8), (8.2, 13.0), (8.2, 16.6), (8.7, 16.9), (8.7, 17.9), (8.1, 18.1), (7.5, 18.0), (7.4, 12.6), (.02, 12.4)], 'pipe', 44, 35, False, False)
for k in range(12):
    q = k * np.pi / 6
    rivets([(8.25 * math.cos(q), 8.25 * math.sin(q), 14.8)], (math.cos(q), math.sin(q), 0), .32, 'bolt')
# two arches of riveted angle iron, joined above
for s in (-1, 1):
    line = curve([(s * 9.7, 0, 11.4), (s * 9.7, 0, 24), (s * 9.7, 0, 39), (s * 8.6, 0, 44.4), (s * 5.2, 0, 48.0), (s * 2.0, 0, 49.6)], 1.3)
    up = np.array([(-s * 1.0 if z < 40 else -s * .6, 0, 0 if z < 40 else -.8) for _, _, z in line], float)
    strap(line, 2.6, .55, 'bronze', -up)
    for y in (-1.25, 1.25):
        strap(line + (0, y, 0) - up * .55, .42, 1.3, 'bronze', -up)
    for q, u in list(zip(line, up))[2:-2:2]:
        rivets([q - u * .3], -u, .42, 'bolt')
    block((s * 9.6, 0, 11.6), (1.0, 2.4, 1.4), 'copper', .3, 1)
with At((0, 0, 48.0)):                                                        # the head: a cap of glass and copper, two rods
    lathe([(3.2, -1.2), (3.4, .2), (3.0, 1.0), (2.4, 1.4), (2.4, 2.4)], 'copper', 26, 35, False, True)
    lathe([(2.2, 2.3), (2.1, 3.0), (1.4, 3.8), (.02, 4.1)], 'blue', 22, 60, False, False)
    for x, y, h in ((-2.6, .8, 11.9), (2.4, -.6, 9.6)):
        lathe_ = At((x, y, 0))
        with lathe_:
            lathe([(.8, 0), (.8, 1.2), (.42, 1.6), (.42, h - .4), (.3, h), (.02, h + .05)], 'pipe', 10, 35, False, False)
    pipe([(-2.8, -1.6, 0), (-4.8, -2.6, 2.4), (-6.6, -3.0, 3.4)], .7, 'dark', 9)
    lathe([(2.8, -1.0), (2.4, -4.6), (2.9, -4.9), (2.9, -6.0), (2.2, -6.3), (.02, -6.3)][::-1], 'copper', 24, 35, False, False)
with Node('bell', (0, 0, 17)):
    a = np.radians(np.linspace(0, 84, 10))
    lathe([(7.9, 17.4), (7.9, 38.5)] + [(7.9 * math.cos(t), 38.5 + 8.6 * math.sin(t)) for t in a[1:]], 'glass', 40, 180, False, False)
with Node('broken', (0, 0, 17)):                                              # what stands when it is broken: a crown of splinters
    n = 44
    q = np.arange(n) * 2 * np.pi / n
    h = 19.4 + np.interp(q, np.linspace(0, 2 * np.pi, 17), np.r_[pick.uniform(0, 7, 16), 0]) + pick.uniform(-.3, .3, n)
    c = np.c_[np.cos(q), np.sin(q)] * 7.9
    loft([at(c, 17.4), np.c_[c, 17.4 + (h - 17.4) * .5], np.c_[c, h]], 'glass', False, False, 40)
REST['broken'] = .001
lathe([(.02, 17.1), (7.3, 17.1)], 'water', 32, 35, False, False)


def fold(p, size, seed):
    """Winding furrows: where a wavy field crosses nought."""
    v = noise3(p + seed, size) + .45 * noise3(p + seed + 40, size * .55)
    return np.exp(-(np.abs(v) / .085) ** 2)


HOLD = 'rat' if RAT else 'brain'
with Node(HOLD, (0, 0, 34)):
    if not RAT:
        def brain(p):
            q = p - vec(0, 0, 38.2)
            m = q.copy()
            m[:, 0] = np.abs(m[:, 0])
            d = ellipsoid(m, (1.55, .1, .4), (2.0, 3.5, 2.35))
            d = blend(d, ellipsoid(m, (1.9, -.6, -1.0), (1.4, 2.0, 1.2)), .6)
            d = d + .34 * fold(m, 1.25, 3) - .05 * noise3(q, .6)
            d = blend(d, limb(q, (0, 1.2, -1.2), (0, 1.0, -3.4), .95, .6) + .05 * noise3(q, .4), .5)
            little = ellipsoid(m, (.8, 2.4, -1.5), (1.3, 1.1, .95)) + .10 * np.sin(q[:, 2] * 9)
            return blend(d, little, .25)
        solid(brain, (-4.4, -4.6, 33.4), (4.4, 4.6, 42), .15, 7000, 'brain')
        line = curve([(0, 1.0, 34.8), (-.5, .8, 32), (-.9, .2, 28.6), (-.2, -.1, 25.2), (.5, .1, 22.2), (.2, .2, 19.6)], .72)
        tube(line, .34, 'nerve', 8)
        way = np.gradient(line, axis=0)
        for k in range(1, len(line) - 1, 1):                                  # vertebrae
            with At(line[k], along=(1, 0, 0), up=way[k]):
                f = 1 - .35 * k / len(line)
                block((0, 0, 0), (.62 * f, .56 * f, .26), 'bone', .2, 2)
                for s in (-1, 1):
                    block((s * .85 * f, .25, .05), (.42 * f, .16, .12), 'bone', .08, 1)
                block((0, .85 * f, -.08), (.13, .46 * f, .14), 'bone', .07, 1)
        for k in range(14):                                                   # nerves that float at its end
            q, r = k * .45, pick.uniform(1.6, 4.4)
            e = np.array([math.cos(q * 2.3) * r, math.sin(q * 2.3) * r, 17.6 + pick.uniform(.2, 2.4)])
            b = line[-1 - k % 5]
            tube(curve([b, b * .5 + e * .5 + pick.normal(0, .5, 3) + (0, 0, .5), e], .7), .10, 'nerve', 5)
        for s in (-1, 1):                                                     # wires that hold it
            tube(curve([(s * 1.6, 0, 42.0), (s * 1.9, -.2, 41.4), (s * 1.7, -.4, 40.4)], .6), .16, 'dark', 6)
for g in range(4):                                                            # bubbles in four swarms
    with Node(f'bubbles_{g + 1}', (0, 0, 18)):
        for k in range(16):
            q, r = pick.uniform(0, 6.28), 6.9 * math.sqrt(pick.uniform(.04, 1))
            s = pick.uniform(.13, .36)
            with At((math.cos(q) * r, math.sin(q) * r, 18.2 + pick.uniform(0, 5.4))):
                lathe([(max(.01, s * math.cos(u)), s * math.sin(u)) for u in np.radians(np.linspace(-90, 90, 6))], 'bubble', 8, 180, False, False)
    REST[f'bubbles_{g + 1}'] = 1
LIFT = 20.
REST_AT = {}
CLIPS['idle'] = {}
for g in range(4):
    keys, start = [], g / 4
    for k in range(17):                                                       # each swarm climbs, vanishes at the top and begins again below
        u = (k / 16 + start) % 1
        if k and (k / 16 + start) % 1 < 1 / 16 - 1e-6 and start:
            keys.append((k / 4 - 1 / 24, (0, 0, LIFT), (0, 0, 0), .001))
        near = min(u, 1 - u)
        keys.append((k / 4, (.35 * math.sin(u * 9 + g), .35 * math.cos(u * 7 + g), LIFT * u), (0, 0, 40 * math.sin(u * 3)), max(.001, min(1, near * 10))))
    CLIPS['idle'][f'bubbles_{g + 1}'] = keys
CLIPS['idle'][HOLD] = [(k / 4, (.12 * math.sin(k * np.pi / 8), 0, .35 * math.sin(k * np.pi / 8)), (0, 0, 3 * math.sin(k * np.pi / 8 + 1) - 3 * math.sin(1)), 1) for k in range(17)]
gone = lambda t: [(0, (0, 0, 0), (0, 0, 0), 1), (t, (0, 0, 0), (0, 0, 0), 1), (t + .04, (0, 0, 0), (0, 0, 0), .001), (1.2, (0, 0, 0), (0, 0, 0), .001)]
CLIPS['death'] = {'bell': gone(.08), 'broken': [(0, (0, 0, 0), (0, 0, 0), .001), (.08, (0, 0, 0), (0, 0, 0), .001), (.12, (0, 0, 0), (0, 0, 0), 1), (1.2, (0, 0, 0), (0, 0, 0), 1)],
                  HOLD: [(0, (0, 0, 0), (0, 0, 0), 1), (.12, (0, 0, 0), (0, 0, 0), 1), (.3, (3, -5, 1), (60, 0, 20), 1), (.6, (8, -14, -12), (150, 0, 50), 1), (.8, (10, -19, -32), (190, 0, 70), 1), (1.2, (11, -21, -32), (200, 0, 80), 1)]}
for g in range(4):
    CLIPS['death'][f'bubbles_{g + 1}'] = gone(.06)
LOOSE.update((HOLD, 'broken', 'bell'))
CLEAR['glass'] = (rgb('c8d4d2'), .16, .04, 0, 0)
CLEAR['water'] = (rgb('9fb4ae'), .45, .05, 0, .1)
CLEAR['bubble'] = (rgb('eef6f4'), .55, .05, 0, .25)


def flesh(d):
    a, c = d.fuzz(1.6, 1, 5), d.fuzz(.3, 3, 4)
    d.c[:] = rgb('c99a8c')
    d.tone(a * .14 + c * .06)
    d.lay(rgb('7c3a36'), ramp(d.deep, .05, .6) * .8)
    d.lay(rgb('a83c38'), ramp(np.abs(d.fuzz(1.1, 5, 4)), .06, .01) * .55)
    d.lay(rgb('ead0c0'), ramp(d.edge + c * .2, .3, .9) * .6)
    d.r[:] = .28 + .08 * c
    d.h += c * .008


def dial(d):
    d.c[:], d.r[:] = rgb('d6d0bd'), .25
    x, y = d.q[:, 0], d.q[:, 1]
    r, t = np.hypot(x, y), np.degrees(np.arctan2(y, x))
    d.lay(rgb('a02018'), (r > 1.2) * (r < 1.6) * (t > 10) * (t < 75))
    d.lay(rgb('1c1916'), (np.abs(t / 30 - np.round(t / 30)) < .06) * (r > 1.15) * (r < 1.65) * (np.abs(t + 90) > 40))
    dirt(d, .5, seed=3)


bone = lambda c, k: plastic(rgb(c), .5, k, .8)
STUFF = dict(bronze=steel_of(rgb('5a4030'), 1, .46, .85, share=.16), copper=steel_of(rgb('8e5a40'), 3, .36, .8, share=.08), pipe=steel_of(rgb('a5a49c'), 5, .28, .65), dark=steel_of(rgb('37302b'), 7, .5, .8, worn=2.), bolt=metal(rgb('b3aa9a'), .36, .6, 9),
             dial=dial, red=painted(rgb('9c1c14'), seed=11), blue=glows(rgb('9fd8f0'), 13, 0, .8), brain=flesh, bone=bone('cfc3a0', 15), nerve=bone('c9a68e', 17))
finish(NAME, STUFF, 2048, sight=(5., .9, .35), centre=False)
V = SIZE
photograph(NAME, {'a': ((-60, -110, 64), (0, 0, 28), 34, V), 'b': ((70, 80, 60), (0, 0, 28), 34, V), 'n': ((-8, -30, 42), (0, 0, 33), 44, V)})
