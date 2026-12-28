"""A pole that throws lightning: a steel ball on a leaning stack of copper rings, on a stepped machine of dark plates with two coils in front."""
from prop_kit import *
UNIT[0] = 5.                                                                  # 1.5 x 3 x 1.5 m is 30 x 60 x 30
at = lambda q, z: np.c_[q, np.full(len(q), z)]
slab([rounded(30, 30, .6, 2), rounded(27.6, 27.6, .4, 2)], 0, 1.2, 'steel', .25)
slab([rounded(28, 28, .4, 2)], 0, .6, 'floor', .1)
for s in (-1, 1):
    for k in range(6):
        block((s * 12.2, -11 + k * 4.4, .75), (1.0, .35, .2), 'steel', .08, 0)
# the foot: eight sides, plates and louvres
def oct_(w, c):
    h = w / 2
    return np.array([(-h + c, -h), (h - c, -h), (h, -h + c), (h, h - c), (h - c, h), (-h + c, h), (-h, h - c), (-h, -h + c)])


loft([at(oct_(19.4, 3), .6), at(oct_(19.4, 3), 2.2), at(oct_(18.2, 3), 3.0), at(oct_(17.4, 3), 14.0), at(oct_(19.6, 3.2), 15.0), at(oct_(19.6, 3.2), 17.6), at(oct_(18.4, 3), 18.4)], 'brown', True, True, 30)
for f in (FRONT, BACK, LEFT, RIGHT):
    with At((0, 0, 0), f):
        with At((0, 8.4, 8.95), turned(x=-3)):
            for x in (-3.6, 0, 3.6):
                slab([rounded(3.0, 9.4, .5, 2, (x, 0))], -.3, .35, 'dark', .15)
                for y in (-2.6, 1.6):
                    slab([rounded(2.4, 1.1, .3, 2, (x, y))], .25, .75, 'steel', .15)
        for x in (-5.8, 5.8):
            pipe([(x, 2.4, 9.4), (x * .97, 14.2, 8.7)], .5, 'steel', 8)
        rivets([(x, 16.3, 9.8) for x in np.linspace(-5.4, 5.4, 5)], (0, 0, 1), .4)
rail = [(math.copysign(1, x) * a, math.copysign(1, y) * b, 14.8) for x, y, a, b in ((-1, -1, 7.4, 11.2), (1, -1, 7.4, 11.2), (1, -1, 11.2, 7.4), (1, 1, 11.2, 7.4), (1, 1, 7.4, 11.2), (-1, 1, 7.4, 11.2), (-1, 1, 11.2, 7.4), (-1, -1, 11.2, 7.4))]
tube(bent(rail + rail[:1], 1.0, 3), .55, 'copper', 8)
for x, y, z in rail:
    pipe([(x * .84, y * .84, 15.6), (x, y, 14.8)], .35, 'steel', 6)
# the head block: a slope toward the front, stepped plates at its sides
prof = np.array([(-3.4, 18), (-3.4, 23), (-5.6, 28.4), (1.0, 35.6), (5.4, 34.6), (8.4, 30.4), (8.4, 18)])  # y, z seen from the right
with At((0, 0, 0), RIGHT):
    slab([prof], -6.6, 6.6, 'brown', .5, crease=30)
    for s in (-1, 1):
        a, b = (6.4, 7.5) if s > 0 else (-7.5, -6.4)
        for y0, z0, w, h in ((5.8, 21, 4.0, 3.2), (5.6, 25.2, 4.2, 3.2), (5.0, 29.2, 4.2, 3.0), (.6, 20.6, 4.4, 3.2), (.2, 25.0, 4.4, 4.0), (0, 30, 3.6, 3.4)):
            slab([rounded(w, h, .5, 2, (y0, z0))], a, b, 'dark', .3)
            rivets([(y0 + t * (w / 2 - .7), z0, b if s > 0 else a) for t in (-1, 1)], (0, 0, s), .28)
nose = np.array([0, 6.6, 7.2]) / math.hypot(6.6, 7.2)                         # up the slope
slope = np.stack([(1., 0, 0), nose, np.array([0, -7.2, 6.6]) / math.hypot(6.6, 7.2)], 1)
with At((0, -2.3, 32.0), slope):
    slab([rounded(12.4, 9.0, .6, 2)], -.3, .5, 'pink', .25)
    rivets([(s * 5.4, t * 3.7, .5) for s in (-1, 1) for t in (-1, 0, 1)], (0, 0, 1), .35)
with At((0, -3.5, 22.6), FRONT):
    slab([rounded(8.8, 7.6, .6, 2)], -.3, .5, 'pink', .2)
    for y in (-2.2, -.7, .8, 2.3):
        slab([rounded(7, .8, .3, 2, (0, y))], .3, .9, 'dark', .15)
# the insulator leans back
lean = np.array([0, .54, .84]) / math.hypot(.54, .84)
start = np.array([0, .6, 32.6])
with At(start, upon(lean)):
    lathe([(4.6, 0), (4.6, 1.3), (3.9, 1.7)], 'steel', 28, 35, False, True)
    rivets([(math.cos(a) * 4.25, math.sin(a) * 4.25, 1.3) for a in np.arange(8) * .785], (0, 0, 1), .35)
    p = [(2.6, 1.2)]
    for k in range(13):
        z, r = 1.9 + k * 1.28, 3.55 - k * .075
        p += [(r - .75, z), (r, z + .22), (r, z + .66), (r - .75, z + .9)]
    lathe(p + [(2.0, 18.7), (2.2, 19.0), (2.2, 19.8), (1.5, 20.3)], 'copper', 24, 40, False, True)
    lathe([(1.4, 19.8)] + [(math.cos(a) * 3.1, 23.0 + math.sin(a) * 3.1) for a in np.radians(np.linspace(-62, 90, 14))], 'ball', 28, 80, False, False)
    lathe([(3.12, 22.8), (3.25, 22.9), (3.25, 23.1), (3.12, 23.2)], 'steel', 28, 40, False, False)
    pipe([(-1.9, 0, 19.4), (-4.4, 0, 19.6), (-7.0, 0, 20.8), (-7.3, 0, 22.4)], .32, 'steel', 7, 1.0, 3)     # a hooked feeler
    pipe([(1.6, -1.2, 18.9), (3.0, -2.6, 17.4), (3.4, -3.0, 9), (2.8, -4.6, 1.4)], .42, 'cable', 7, 1.6, 4)
for x in (-4.6, 4.6):                                                         # two coils stand in front
    with At((x, -6.4, 18.2)):
        lathe([(1.9, 0), (1.9, .8), (1.2, 1.1), (1.0, 9.2)], 'dark', 16, 35, False, True)
        t = np.arange(8 * 12 + 1) / 12 * 2 * np.pi
        tube(np.c_[np.cos(t) * 1.5, np.sin(t) * 1.5, 1.5 + t / 6.283 * .98], .46, 'copper', 6, start=False, end=False)
        lathe([(1.6, 9.2), (1.6, 10.0), (.9, 10.5)], 'steel', 16, 35, True, True)
    pipe([(x, -6.4, 28.4), (x, -6.4, 31.0), (x * .8, -2.6, 31.4)], .8, 'ball', 10, 1.6, 5)
pipe([(6.4, 8.2, 20), (9.4, 8.8, 19), (9.8, 8.8, 4), (12.8, 9.6, 1.0)], .7, 'cable', 8, 2, 4)
rust = rgb('5c3423')
STUFF = dict(steel=steel_of(rgb('858a82'), 1, .4, .85, rust, .06, 6), floor=steel_of(rgb('3c4238'), 3, .55, 1.), brown=steel_of(rgb('523631'), 5, .45, .9, rust, .12, 8), dark=steel_of(rgb('37393a'), 7, .46, .9), pink=steel_of(rgb('94695d'), 9, .38, .8, rust, .08, 6), copper=steel_of(rgb('a9714d'), 11, .32, .8, rgb('4a2c1c'), .06, 4), ball=metal(rgb('c9c9c2'), .16, .6, 13, .4), rivet=metal(rgb('a1968a'), .4, .7, 15), cable=rubber(seed=17))
finish('arc_pole', STUFF, 2048, sight=(6., .9, .4), centre=False)
V = SIZE
photograph('arc_pole', {'a': ((-70, -120, 84), (0, 0, 28), 34, V), 'b': ((90, 90, 70), (0, 0, 28), 34, V), 'n': ((-26, -50, 48), (0, 0, 32), 42, V)})
