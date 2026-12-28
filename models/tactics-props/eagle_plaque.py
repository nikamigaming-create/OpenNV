"""A round shield for a wall: dark blue enamel in a copper rim, a cast white eagle standing out of it, words round it."""
from prop_kit import *
UNIT[0] = 2.5                                                                 # 1.75 m is 70
R0 = 35.
WORDS, BIRD = np.load(os.path.join(WORK, 'eagle.npy')), np.load(os.path.join(WORK, 'eagle_only.npy'))


def soft(a, times):
    a = a.astype(float)
    for _ in range(times):
        a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5
    return a


def at_(picture, x, y, wide=63.):
    n = len(picture)
    i, j = np.clip(((.5 - y / wide) * n), 0, n - 1.001), np.clip(((x / wide + .5) * n), 0, n - 1.001)
    a, b = i.astype(int), j.astype(int)
    u, v = i - a, j - b
    return picture[a, b] * (1 - u) * (1 - v) + picture[a + 1, b] * u * (1 - v) + picture[a, b + 1] * (1 - u) * v + picture[a + 1, b + 1] * u * v


small = BIRD[::4, ::4].astype(float)
body = np.clip(soft(small, 60) * 1.25 - .15, 0, 1) * soft(small, 4)
with At((0, -3.2, R0), FRONT):
    n = 92
    g = np.linspace(-32, 32, n)
    X, Y = np.meshgrid(g, g)
    q = np.hypot(X, Y)
    keep = q < 32.2
    k = np.minimum(1, 31.8 / np.maximum(q, 1e-6))
    edge_ = q > 31.
    X, Y = np.where(edge_, X * k, X), np.where(edge_, Y * k, Y)
    Z = .2 + 1.9 * at_(body, X, Y) + .5 * (1 - (np.hypot(X, Y) / 32) ** 2)
    idx = np.arange(n * n).reshape(n, n)
    f = [(idx[i, j], idx[i, j + 1], idx[i + 1, j + 1], idx[i + 1, j]) for i in range(n - 1) for j in range(n - 1) if keep[i:i + 2, j:j + 2].all()]
    used = np.unique(f)
    back = -np.ones(n * n, int)
    back[used] = np.arange(len(used))
    put(np.stack([X, Y, Z], -1).reshape(-1, 3)[used], [tuple(back[list(t)]) for t in f], 'face', 70)
    lathe([(30.6, .1), (31.2, 1.3), (32.0, 1.5), (32.4, 1.0), (33.0, 1.1), (33.6, 1.9), (34.4, 1.9), (35, 1.2), (35, -2.2), (34.2, -3.0), (.02, -3.0)], 'copper', 72, 30, False, False)
    for a in np.arange(8) * 45 + 22.5:
        screw((math.cos(math.radians(a)) * 34.0, math.sin(math.radians(a)) * 34.0, 1.8), r=.55, high=.35, material='rivet')
    for s in (-1, 1):                                                         # brackets behind
        block((s * 14, 10, -4.4), (3, 1.4, 1.6), 'iron', .3, 1)
        block((s * 14, 10, -5.8), (4.6, 4.2, .4), 'iron', .2, 1)
        rivets([(s * 14 + t * 3, 10 + w * 2.8, -5.4) for t in (-1, 1) for w in (-1, 1)], (0, 0, 1), .5)


def face(d):
    x, y = d.p[:, 0], d.p[:, 2] - R0
    w, b = at_(WORDS.astype(float), x, y), at_(BIRD.astype(float), x, y)
    letter = np.clip(w - b, 0, 1)
    d.c[:], d.r[:], d.k[:] = rgb('10163f'), .28, 0
    d.tone(d.fuzz(6., 1, 5) * .25)
    chips = ramp(d.fuzz(3., 3, 5) + .4 * d.fuzz(.7, 5, 3) + .3 * ramp(np.hypot(x, y), 27, 31), .62, .68)
    white = rgb('cfcab0') * (1 + .12 * d.fuzz(2., 7, 4)[:, None])
    d.lay(white, b, .45)
    d.lay(rgb('b9b293'), letter, .5)
    d.h += letter * .12
    # feathers cut into the cast
    u = np.abs(((np.abs(x) * .75 - y * .55) / 2.1) % 1 - .5) * 2
    cut = ramp(u, .18, .02) * b * ramp(np.abs(x), 5, 9)
    d.h -= cut * .12
    d.lay(rgb('5b5846'), cut * .6)
    d.lay(rgb('5b5846'), b * ramp(d.deep + .2 * d.fuzz(1., 9, 4), .15, .8) * .7)
    d.lay(rgb('5a3a26'), chips * (1 - b * .7), .8, .3)
    d.h -= chips * .06 * (1 - b)
    s = d.scratches(7., 11, many=.5)
    d.lay(rgb('8c8f9a'), s * .4, .6)
    dirt(d, .8, seed=13)


STUFF = dict(face=face, copper=steel_of(rgb('8d5d3c'), 15, .38, .9, rgb('3d5a48'), .14, 7), iron=rusted(rgb('4b4640'), .5, 17), rivet=metal(rgb('a57a55'), .4, .7, 19))
finish('eagle_plaque', STUFF, 2048, sight=(6., .9, .4), centre=False)
V = SIZE
photograph('eagle_plaque', {'a': ((-70, -120, 60), (0, 0, 34), 34, V), 'n': ((-14, -46, 46), (0, 0, 42), 44, V)})
