"""A terminal on a post: a slanted grey panel with three green windows, a motor behind it, on a foot of ribbed rubber bellows bolted to a plate."""
from prop_kit import *
UNIT[0] = 2.5                                                                 # 1 x 1.5 x 1 m is 40 x 60 x 40
at = lambda q, z: np.c_[q, np.full(len(q), z)]
slab([np.array([(-14, -17), (14, -17), (17, -14), (17, 14), (14, 17), (-14, 17), (-17, 14), (-17, -14)])], .8, 2.4, 'plate', .3)
slab([np.array([(-11, -13.6), (11, -13.6), (13.6, -11), (13.6, 11), (11, 13.6), (-11, 13.6), (-13.6, 11), (-13.6, -11)])], 2.2, 3.4, 'dark', .3)
for sx in (-1, 1):
    for sy in (-1, 1):                                                        # claws at the corners
        with At((sx * 15.3, sy * 15.3, 0), turned(z=math.degrees(math.atan2(sy, sx)))):
            for s in (-1, 1):
                with At((0, 0, 0), turned(z=s * 38)):
                    block((1.6, 0, 1.0), (2.2, .7, .55), 'plate', .3, 1)
                    block((3.6, 0, .5), (.7, .8, .5), 'plate', .25, 1)
        nut((sx * 13.0, sy * 13.0, 2.4), r=1.1, high=.9, material='bolt')
    nut((sx * 15.2, 0, 2.4), r=.8, high=.7, material='bolt')
    nut((0, sx * 15.2, 2.4), r=.8, high=.7, material='bolt')
# the bellows: a skin of upright folds that narrows upward and leans back a little
n = 128
t = np.linspace(0, 2 * np.pi, n + 1)[:-1]
sq = 1 / np.maximum(np.abs(np.cos(t)), np.abs(np.sin(t))) ** .72
rows = []
for z, w, y, deep in ((3.2, 12.6, 0, .4), (4.0, 13.0, 0, 1.0), (8, 12.4, 0, 1.25), (14, 11.0, .3, 1.3), (20, 9.7, .8, 1.3), (26, 8.7, 1.4, 1.2), (31, 8.0, 2.0, 1.1), (34.4, 7.7, 2.4, .8), (35.2, 7.4, 2.5, .3)):
    r = w * sq * .92 + deep * (np.abs(((t * 16 / np.pi + .12 * np.sin(z * .2)) % 1) - .5) * 4 - 1) * .8
    rows.append(np.c_[np.cos(t) * r, np.sin(t) * r + y, np.full(n, z)])
loft(rows, 'bellow', False, False, 28)
loft([at(rounded(17.4, 17.4, 4, 4, (0, 2.5)), z) for z in (34.6, 36.6)] + [at(rounded(14, 14, 3.4, 4, (0, 3)), 37.6)], 'dark', True, True, 35)
strap([(math.cos(u) * 9.7, 2.5 + math.sin(u) * 9.7, 34.0) for u in np.linspace(0, 2 * np.pi, 33)[:-1]], 1.3, .7, 'plate', [(math.cos(u), math.sin(u), 0) for u in np.linspace(0, 2 * np.pi, 33)[:-1]], closed=True)
pipe([(6.4, 11.4, 3), (6.8, 12.6, 12), (5.6, 10.4, 26), (4.6, 9.0, 38)], .75, 'cable', 8)
pipe([(-4.4, 12.4, 3), (-5.0, 12.8, 14), (-4.0, 10.2, 27), (-3.0, 9.0, 38)], .55, 'cable', 8)
# the motor across the back with a holed cap at each end
with At((0, 6.6, 42.4), upon((1., 0, 0))):
    side = [(5.6, 12.6), (6.6, 13.0), (6.9, 14.2), (6.7, 16.8), (6.0, 17.6), (4.9, 17.6), (4.6, 16.9), (.02, 16.9)]
    lathe([(r, -z) for r, z in side[::-1]] + [(5.6, 0)] + side, 'motor', 36, 35, False, False)
    for z in np.linspace(-10.6, 10.6, 9):
        lathe([(5.55, z - .7), (6.4, z - .5), (6.4, z + .5), (5.55, z + .7)], 'motor', 36, 35, False, False)
    for s in (-1, 1):
        with At((0, 0, s * 16.9), upon((0, 0, s))):
            for k in range(8):
                q = k * np.pi / 4
                with At((3.2 * math.cos(q), 3.2 * math.sin(q), 0)):
                    lathe([(.85, 0), (.85, .25), (.6, .25), (.5, .04), (.02, .03)], 'dark', 12, 35, False, False)
            nut((0, 0, 0), r=1.1, high=.8, material='bolt')
for s in (-1, 1):
    block((s * 7, 4.6, 38.6), (1.6, 5.2, 2.6), 'dark', .5, 1)
pipe([(-6.4, 7.4, 48.4), (-6.4, 9.0, 54.2), (6.4, 9.0, 54.2), (6.4, 7.4, 48.4)], .95, 'dark', 10, 2.8, 5)
# the panel
P = FRONT @ turned(x=-33)
with At((0, -2.4, 46.0), P):
    slab([rounded(37, 25.6, 1.4, 3)], -3.6, .4, 'panel', .4)
    slab([rounded(38.6, 27.2, 1.8, 3), rounded(35, 23.6, .8, 3)], -1.6, 1.5, 'rim', .4)
    slab([rounded(30, 19, 1.2, 3)], -6.4, -3.4, 'dark', .6)
    for y in np.linspace(-7, 7, 8):
        slab([rounded(24, .9, .4, 2, (0, y))], -6.9, -6.3, 'motor', .15)
    for x, w, h, k in ((-12.2, 5.4, 9.2, 1), (0, 11.4, 16.2, 0), (12.2, 5.4, 9.2, 2)):
        y = 1.4 if k else .3
        slab([rounded(w + 2.2, h + 2.2, 1.2, 4, (x, y)), rounded(w - .2, h - .2, .8, 4, (x, y))], .3, 1.3, 'rim', .3)
        g = [np.c_[(rounded(w, h, .8, 4)) * f + (x, y), np.full(20, .45 + .35 * (1 - f * f))] for f in (1, .66, .33, .02)]
        loft(g, 'glass_a' if not k else 'glass_b', False, True, 60)
        PARTS[-2]['own'] = (PARTS[-2]['v'] - FRAME[-1][0]) @ FRAME[-1][1] - (x, y, 0)
    for x, y, m in ((-15, -8.4, 'red'), (-12.2, -8.4, 'key'), (-9.4, -8.4, 'key'), (9.4, -8.4, 'key'), (12.2, -8.4, 'key'), (15, -8.4, 'key'), (-14.0, 9.4, 'key'), (14.0, 9.4, 'key')):
        with At((x, y, .3)):
            lathe([(1.15, 0), (1.15, .45), (.95, .6), (.8, .6), (.75, 1.1), (.55, 1.35), (.02, 1.4)], m, 14, 40, False, False)
    slab([rounded(11.4, 1.6, .5, 3, (0, -9.8))], .3, .8, 'dark', .15)
    for s in (-1, 1):
        for y in (-11.4, 0, 11.4):
            screw((s * 17.2, y, 1.5), r=.75, high=.45, material='bolt')
CLEAR['dummy'] = ((0, 0, 0), 1, .5, 0, 0)
g = rgb('28d828')
STUFF = dict(plate=steel_of(rgb('77786c'), 1, .46, .85, share=.12), dark=steel_of(rgb('34332f'), 3, .5, .85, worn=2.), bellow=rubber(rgb('1c1b1a'), 5, 1.), motor=steel_of(rgb('8f8d8c'), 7, .36, .75), panel=rusted(rgb('6d6c68'), .12, 9, .8, .5, big=8.),
             rim=steel_of(rgb('857a74'), 11, .40, .75, share=.08), bolt=metal(rgb('9a948a'), .42, .7, 13), cable=rubber(seed=15), key=plastic(rgb('4a4844'), .45, 17, .7), red=plastic(rgb('8e2318'), .4, 19, .6),
             glass_a=glows(g, 21, 1.45, .8), glass_b=glows(g, 23, .9, .7))
finish('terminal', STUFF, 2048, sight=(6., .9, .4), centre=False)
V = SIZE
photograph('terminal', {'a': ((-80, -120, 90), (0, 0, 29), 32, V), 'b': ((90, 90, 70), (0, 0, 29), 34, V), 'n': ((-14, -42, 66), (0, -2, 46), 46, V)})
