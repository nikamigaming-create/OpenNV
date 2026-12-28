"""An electric motor lying on its foot: cast bells with openings, a black band with its plate, four long bolts and the shaft."""
from item_kit import *
from stuffs import *

L, R = 7.0, 7.6                                                               # half the length of the band, its radius
AXIS = At((0, 0, 9.4), along=(1, 0, 0), up=(0, 0, 1))                         # local x along the shaft


def barrel(profile, material, sides=48, start=False, end=False, weight=None):
    with At((0, 0, 0), np.array([[0, 0, 1.], [1., 0, 0], [0, 1., 0]])):       # local z along the shaft
        lathe(profile, material, sides, 32, start, end, weight)


def bell(way):
    """One end: a drum that narrows to the bearing, held by four arms with openings between."""
    with At((way * L, 0, 0), turned(z=0 if way > 0 else 180)):
        barrel([(R - .05, -.4), (R + .25, -.3), (R + .32, 0), (R + .32, 1.2), (R + .22, 1.45)], 'cast')
        steps = 48
        a = np.linspace(0, 2 * np.pi, steps, endpoint=False)
        # The dome is a skin with four windows.
        rows = np.linspace(0, 1, 9)
        radius = lambda t: R + .22 - (R - 2.6) * t
        height = lambda t: 1.45 + 2.6 * np.sin(t * np.pi / 2) ** .9
        for skin, depth in (('cast', 0.), ('cast_in', .45)):
            pts, faces = [], []
            for t in rows:
                for q in a:
                    pts.append((height(t) - depth, (radius(t) - depth * .7) * np.cos(q), (radius(t) - depth * .7) * np.sin(q)))
            for i in range(len(rows) - 1):
                for k in range(steps):
                    open_ = 2 <= i < 6 and k % 12 not in (0, 1, 2, 11)
                    if open_:
                        continue
                    n = (k + 1) % steps
                    f = (i * steps + k, i * steps + n, (i + 1) * steps + n, (i + 1) * steps + k)
                    faces.append(f if depth == 0 else f[::-1])
            put(pts, faces, skin, 40)
        for w in range(4):                                                    # the thickness of the windows' rims
            ks = [w * 12 + 3 + j for j in range(9)]
            loop = [(2, k) for k in ks] + [(i, ks[-1]) for i in range(3, 7)] + [(6, k) for k in ks[-2::-1]] + [(i, ks[0]) for i in range(5, 2, -1)]
            get = lambda i, k, e: ((height(rows[i]) - e), (radius(rows[i]) - e * .7) * np.cos(a[k % steps]), (radius(rows[i]) - e * .7) * np.sin(a[k % steps]))
            pts = [get(i, k, 0) for i, k in loop] + [get(i, k, .45) for i, k in loop]
            m = len(loop)
            mid = np.mean(pts, 0)
            f = [(j, (j + 1) % m, (j + 1) % m + m, j + m) for j in range(m)]
            f = [tuple(q)[::-1] for q in outward(np.array(pts), f, mid)]
            put(pts, f, 'cast', 25)
        barrel([(2.86, 3.7), (2.86, 4.35), (2.6, 4.6), (1.9, 4.66), (1.85, 4.45), (1.1, 4.45)], 'cast', 24)
        barrel([(1.0, 4.40), (1.62, 4.52), (1.0, 4.52)], 'steel', 20)
        # an oil cup on the bearing
        with At((3.95, 0, 2.7)):
            lathe([(.34, 0), (.34, .5), (.5, .55), (.5, 1.1), (.42, 1.25), (.001, 1.3)], 'brass', 12, 35, False, False)


with AXIS:
    barrel([(R - .1, -L), (R, -L + .1), (R, L - .1), (R - .1, L)], 'band', 48)
    for x in (-L + .75, L - .75):
        barrel([(R, x - .22), (R + .10, x - .12), (R + .10, x + .12), (R, x + .22)], 'band', 48)
    for s in (-1, 1):                                                         # the core and the rotor behind the openings
        barrel([(R - .2, s * (L - .3)), (3.6, s * (L - .1)), (3.4, s * (L + .9)), (1.0, s * (L + 1.0))][::s], 'core', 28)
        for k in range(10):
            q = k * 2 * np.pi / 10
            block((s * (L + 1.3), 2.6 * np.cos(q), 2.6 * np.sin(q)), (.45, .5, .12), 'core', .04, 1, np.array([[1, 0, 0], [0, np.cos(q), -np.sin(q)], [0, np.sin(q), np.cos(q)]]))
    for s in (-1, 1):                                                         # the bundle of windings seen through the openings
        for k in range(22):
            q = k * 2 * np.pi / 22
            tube(curve([(s * (L - .2), 6.0 * np.cos(q), 6.0 * np.sin(q)), (s * (L + 1.3), 5.8 * np.cos(q + .1), 5.8 * np.sin(q + .1)), (s * (L + 1.75), 5.2 * np.cos(q + .25), 5.2 * np.sin(q + .25)),
                        (s * (L + 1.2), 4.4 * np.cos(q + .4), 4.4 * np.sin(q + .4))], .9), .56, 'winding', 6)
    bell(1), bell(-1)
    # the shaft, one end with a key and a flat
    barrel([(1.0, -L - 5.0), (1.0, L + 9.2), (.88, L + 9.35)], 'shaft', 20, True, True)
    barrel([(.72, -L - 8.0), (.8, -L - 7.9), (.8, -L - 4.6)], 'shaft', 18, True, True)
    block((L + 7.2, 0, .95), (1.3, .22, .22), 'steel', .05)
    for q in (45, 135, 225, 315):                                             # long bolts through both bells
        y, z = 7.35 * math.cos(math.radians(q)), 7.35 * math.sin(math.radians(q))
        for s in (-1, 1):
            with At((s * (L + .2), y, z), upon((s, 0, 0))):
                lathe([(1.02, -.3), (1.02, 1.55), (.86, 1.75)], 'cast', 14, 35, False, True)
            nut((s * (L + 1.9), y, z), (s, 0, 0), .62, .42, 'steel')
    # the plate, bent round the band
    wide, tall = 4.7, 3.4
    n = 9
    for lift, mat in ((.10, 'plate'),):
        rows = []
        for u in np.linspace(-1, 1, n):
            row = []
            for v in np.linspace(-1, 1, 13):
                q = v * tall / R + math.radians(-52)
                row.append((u * wide, (R + lift) * math.sin(q), (R + lift) * math.cos(q)))
            rows.append(row)
        g = np.array(rows)
        own = np.stack([*np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, 13), indexing='ij'), np.zeros((n, 13))], -1)
        f = [(i * 13 + k, (i + 1) * 13 + k, (i + 1) * 13 + k + 1, i * 13 + k + 1) for i in range(n - 1) for k in range(12)]
        ch = [[(own.reshape(-1, 3)[j, 0] * wide * 2, own.reshape(-1, 3)[j, 1] * tall * 2) for j in q] for q in f]
        nrm = np.cross(g[1, 0] - g[0, 0], g[0, 1] - g[0, 0])
        if nrm @ np.array([0, g[0, 0, 1], g[0, 0, 2]]) < 0:
            f, ch = [q[::-1] for q in f], [q[::-1] for q in ch]
        put(g.reshape(-1, 3), f, mat, 30, own.reshape(-1, 3), ch, 1.7)
        rim = np.concatenate([g[:, 0], g[-1, 1:], g[-2::-1, -1], g[0, -2:0:-1]])
        tube(rim, .10, 'steel', 6, True)
        for u, v in ((-.92, -.9), (.92, -.9), (-.92, .9), (.92, .9)):
            q = v * tall / R + math.radians(-52)
            way = (0, math.sin(q), math.cos(q))
            screw((u * wide, (R + lift) * way[1], (R + lift) * way[2]), way, .30, .16)

# the box where the leads come in
with At((-1.0, 6.0, 13.6), turned(x=-38)):
    block((0, 0, 0), (2.6, 2.0, 1.5), 'band', .35)
    block((0, 0, 1.62), (2.75, 2.15, .16), 'cast', .1)
    for x, y in ((-2.2, -1.6), (2.2, -1.6), (-2.2, 1.6), (2.2, 1.6)):
        screw((x, y, 1.78), r=.3)
    with At((2.6, 0, -.2), upon((1, 0, 0))):
        lathe([(.95, 0), (.95, .5), (.8, .6), (.8, 1.3), (.6, 1.4)], 'brass', 12, 30, False, False)
tube(curve([(2.6, 7.0, 13.1), (4.2, 7.1, 13.0), (6.0, 8.3, 11.0), (6.6, 9.8, 6.0), (5.6, 10.8, 1.6), (2.6, 11.4, .62), (-.6, 10.2, .62), (-2.6, 11.4, .62), (-4.8, 10.6, .62)], .5), .52, 'cable', 8)
for k, (y, z, m) in enumerate(((10.9, .55, 'wire_red'), (10.2, .8, 'wire_dark'))):
    tube(curve([(-4.6, 10.6, .62), (-5.6, y, z), (-6.6 - k * .4, y + (k - .5) * -1.2, .25 + k * .5)], .4), .20, m, 6)
    tube([(-6.5 - k * .4, y + (k - .5) * -1.15, .28 + k * .48), (-7.3 - k * .4, y + (k - .5) * -1.6, .2 + k * .55)], .11, 'copper', 5)

# the foot: two saddles on a pressed plate
for x in (-4.4, 4.4):
    prof = [(-6.2, .5), (6.2, .5), (6.2, 1.2)] + [(8.0 * math.sin(math.radians(q)), 9.4 - 8.0 * math.cos(math.radians(q))) for q in (44, 32, 20, 8, -8, -20, -32, -44)] + [(-6.2, 1.2)]
    with At((x, 0, 0), np.array([[0, 0, 1.], [1., 0, 0], [0, 1., 0]])):
        slab([np.array(prof)], -.35, .35, 'cast', .08, 25)
    barrel_at = 9.4
slots = [rounded(2.2, .9, .44, 3, (sx * 5.6, sy * 5.9)) for sx in (-1, 1) for sy in (-1, 1)]
slab([rounded(14.6, 14.4, 1.2, 4), *slots], 0, .5, 'cast', .09, 30)

plate = Label(os.path.join(WORK, 'motor_plate.npy'))


def data_plate(d):
    metal(rgb('b9b7b0'), .34, .5, 5, .5)(d)
    ink = plate.at(d.q[:, 0], d.q[:, 1])
    ink = ink * ramp(d.fuzz(.9, 91, 4), 1.05, .55)
    d.lay(rgb('1b1a1c'), ink * .92, .6, .1)
    d.h -= ink * .006


def coils(d):
    copper = metal(rgb('8a4a2a'), .42, .5, 9, .9)
    copper(d)
    v = np.sin(np.arctan2(d.p[:, 1], d.p[:, 2] - 9.4) * 150)
    d.h += v * .012
    d.tone(v * .18)


STUFF = dict(core=metal(rgb('3d3835'), .7, .9, 12, .9, 1.4, .004), cast=metal(rgb('8a7f78'), .52, .9, 1, .75, 1.3, .006, rgb('5b3a2a'), .22), cast_in=metal(rgb('5b534d'), .7, .9, 2, .9, 1.1, .005),
             band=painted(rgb('26252a'), rgb('8c8a88'), seed=3, chips=.42, gloss=.38), steel=metal(rgb('a5a19b'), .32, .5, 4), shaft=metal(rgb('b4aea6'), .22, .4, 6, .5, 1.2, .0006, rgb('5b3a2a'), .10),
             brass=metal(rgb('a98645'), .34, .6, 7), plate=data_plate, winding=coils, cable=rubber(), wire_red=braid(rgb('7c2c20')), wire_dark=braid(rgb('3a3833')),
             copper=metal(rgb('b8683c'), .35, .5, 8), screw=screw_head())
finish('electric_motor', STUFF, turn=turned(z=0))
photograph('electric_motor', {'a': ((-46, -52, 40), (0, 0, 7), 28, (900, 720)), 'b': ((34, -20, 26), (3, 0, 9), 34, (900, 720)), 'c': ((30, 60, 34), (0, 1, 7), 28, (900, 720)),
                              'n': ((-22, -24, 24), (-3, -4, 10), 40, (900, 720)), 'u': ((-30, -40, -30), (0, 0, 7), 32, (900, 720))})
