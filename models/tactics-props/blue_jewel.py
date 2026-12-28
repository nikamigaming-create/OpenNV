"""A great blue stone in a rim of small bright ones on a chain of the same, laid down in a loop."""
from chain_kit import *
a = np.linspace(0, 2 * np.pi, 33)[:-1]


def drop(f):
    """The outline of the stone, a drop with a soft point."""
    return np.c_[np.cos(a) * 2.6 * f * (1 + .28 * np.cos(a)), np.sin(a) * 1.75 * f * (1 - .22 * np.cos(a))]


C = np.array([-11.5, -3.2, 0])
with At(C, turned(z=18)):
    z = lambda q, h: np.c_[q, np.full(32, h)]
    loft([z(drop(.55), .12), z(drop(1.0), .75), z(drop(1.0), .9), z(drop(.84), 1.28), z(drop(.62), 1.5)], 'stone', True, True, 12)
    loft([z(drop(1.0), .55), z(drop(1.12), .6), z(drop(1.12), .95), z(drop(1.0), 1.0)], 'silver', False, False, 35)
    loft([z(drop(.5), 0), z(drop(1.12), .1), z(drop(1.12), .3), z(drop(1.0), .34)], 'silver', True, False, 35)
    for k in range(30):                                                       # small stones set round it
        t = k * 2 * math.pi / 30
        q = np.array([math.cos(t) * 2.6 * (1 + .28 * math.cos(t)), math.sin(t) * 1.75 * (1 - .22 * math.cos(t))]) * 1.21
        with At((q[0], q[1], .5)):
            lathe([(.12, -.1), (.30, .12), (.30, .18), (.18, .34), (.02, .36)], 'bright', 7, 12, False, False)
            lathe([(.36, -.35), (.36, .05), (.28, .1)], 'silver', 8, 35, True, False)
    with At((4.2, 0, .5), upon((0, 1, 0))):
        lathe([(.55, -.3), (.7, -.2), (.7, .2), (.55, .3), (.4, .2), (.4, -.2), (.55, -.3)], 'silver', 14, 40, False, False)
line = [C + (4.6, 1.5, 0), (-4.6, -1.6, 0), (0, -2.4, 0), (6, -2.8, 0), (12, -1.2, 0), (14.6, 2.2, 0), (12.4, 6.0, 0), (7, 6.8, 0), (1.6, 5.6, 0), (-2.6, 5.4, 0), (-4.8, 3.2, 0), (-5.6, .6, 0), C + (4.4, 1.9, 0)]
q = curve([np.array(p, float) for p in line], .30)
run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
n = int(run[-1] / .74)
for i in range(n):
    p = np.array([np.interp((i + .5) * .74, run, q[:, j]) for j in range(3)])
    d = np.array([np.interp((i + 1.) * .74, run, q[:, j]) for j in range(3)]) - p
    with At(p + (0, 0, .28), turned(z=math.degrees(math.atan2(d[1], d[0])), x=(i * 37) % 23 - 11)):
        lathe([(.10, -.08), (.25, .10), (.25, .15), (.15, .27), (.02, .28)], 'bright', 6, 12, False, False)
        lathe([(.30, -.28), (.30, .02), (.24, .07)], 'silver', 7, 35, True, False)
        block((.37, 0, -.10), (.12, .09, .07), 'silver', .02, 0)


def stone(d):
    d.c[:], d.r[:], d.k[:] = rgb('0c1648'), .05, .15
    d.tone(d.fuzz(1.2, 1, 3) * .3)
    d.shine(rgb('0a1a7a'), .10 + .18 * ramp(d.fuzz(.8, 3, 3), 0, .7))


def bright(d):
    d.c[:], d.r[:], d.k[:] = rgb('d9e2ea'), .05, .55
    d.shine(rgb('dfe9f2'), .10)


STUFF = dict(stone=stone, bright=bright, silver=metal(rgb('c4c6c8'), .18, .5, 5, .4))
finish('blue_jewel', STUFF, 1024, sight=(1.5, .6, .2))
photograph('blue_jewel', {'a': ((-8, -32, 26), (1, 1, 0), 38, SIZE), 'n': ((-14, -14, 9), (-11, -3, .5), 40, SIZE)})
