"""The power plant's desk: a sloped steel back between two thick ribbed shoulders, a lit panel in its middle, fat pipes that run down it into the floor."""
from prop_kit import *
UNIT[0] = 5.                                                                  # 2 x 1.5 x 2.75 m is 40 x 30 x 55; the slope looks to -x
at = lambda q, z: np.c_[q, np.full(len(q), z)]
plate = np.array([(-20, -23), (-16, -27.5), (16, -27.5), (20, -23), (20, 23), (16, 27.5), (-16, 27.5), (-20, 23)])
slab([plate], 0, 1.8, 'steel', .5)
slab([inset(ccw(plate), 2.6)], 1.6, 2.2, 'worn', .2)
rivets([(x, s * 26.2, 1.8) for s in (-1, 1) for x in np.linspace(-14, 14, 6)] + [(s * 18.7, y, 1.8) for s in (-1, 1) for y in np.linspace(-21, 21, 8)], (0, 0, 1), .5)
CROSS = np.stack([(0, -1., 0), (0, 0, 1.), (-1., 0, 0)], 1)                    # local x to -y ... seen from the slope's side
# the slope: a curve from the floor to the top, extruded between the shoulders
t = np.linspace(0, 1, 13)
sx = -14.5 + 20.0 * t ** .85
sz = 2.0 + 21.6 * (3 * t ** 2 - 2 * t ** 3) ** .8
back = [(12.6, 24.8), (13.4, 24.0), (13.4, 2.0)]
prof = np.array([(-14.5, 1.6)] + list(zip(sx, sz)) + [(6.6, 24.8)] + back)
with At((0, 0, 0), np.stack([(1., 0, 0), (0, 0, 1.), (0, -1., 0)], 1)):
    slab([prof], -17.6, 17.6, 'green', .35, crease=24)
    for z in (-17.2, 17.2, -6.4, 6.4):                                        # raised seams over the slope
        strap([(x, y, z) for x, y in zip(sx, sz)], .9, .5, 'steel', [(-.6, .8, 0)] * len(sx))
with At((10, 0, 25)):                                                         # grating along the top
    slab([rounded(7.4, 35, .6, 2), rounded(5.8, 33.4, .4, 2)], -.4, .7, 'steel', .2)
    slab([rounded(6, 33.6, .4, 2)], -.4, 0, 'dark', .05)
    for y in np.linspace(-15.8, 15.8, 26):
        block((0, y, .3), (3.0, .2, .25), 'worn', .04, 0)
    for x in (-1.5, 0, 1.5):
        block((x, 0, .35), (.14, 16.6, .18), 'worn', .04, 0)
for s in (-1, 1):                                                             # the shoulders
    with At((5.4, s * 21.6, 0)):
        rows = [(15.4, 9.6, 1.6), (15.4, 9.6, 4), (14.4, 8.8, 6), (14.2, 8.6, 13.6), (13.4, 8.2, 14.6), (13.0, 8.0, 21.6), (11.6, 7.2, 24.4), (8.6, 5.0, 26.0)]
        loft([at(rounded(w, d, 2.6, 5), z) for w, d, z in rows], 'steel', True, True, 28)
        for z in (5.2, 14.2, 21.8):
            loft([at(rounded(w, d, 2.8, 5), h) for w, d, h in ((15.0 - z * .06, 9.2 - z * .03, z - .6), (15.9 - z * .06, 10.1 - z * .03, z - .3), (15.9 - z * .06, 10.1 - z * .03, z + .3), (15.0 - z * .06, 9.2 - z * .03, z + .6))], 'worn', False, False, 28)
        for x in (-4.4, -1.5, 1.5, 4.4):
            slab_ = At((x, s * 4.35, 9.9), FRONT if s < 0 else BACK)
            with slab_:
                slab([rounded(1.6, 6.4, .7, 3)], -.6, .6, 'worn', .3)
        pipe([(4.6, s * 4.4, 23), (7.0, s * 5.4, 23.4), (7.4, s * 5.4, 8), (9.6, s * 4.8, 2)], .7, 'pale', 9, 2.4, 5)
        with At((0, 0, 25.8)):                                                # insulators and a yoke on top
            lathe([(3.0, 0), (3.0, .9), (2.2, 1.3)], 'worn', 18, 35, False, True)
            block((0, 0, 2.4), (1.6, 1.4, 1.4), 'steel', .3, 1)
            with At((0, 0, 3.0), upon((-1, -s * .25, .1))):
                p = [(1.0, -2.6)]
                for k in range(4):
                    p += [(1.0, -2.2 + k * 1.2), (1.75, -1.9 + k * 1.2), (1.75, -1.5 + k * 1.2), (1.0, -1.2 + k * 1.2)]
                lathe(p + [(1.0, 3.2), (.7, 3.6), (.02, 3.7)], 'pale', 16, 35, True, False)
            pipe([(1.2, 0, 3.4), (3.2, 0, 4.0), (3.6, 0, 6.2), (.6, 0, 6.8), (-1.0, 0, 5.0)], .45, 'pale', 8, 1.0, 3)
            with At((3.0, 0, 2.0), upon((1, 0, 0))):
                lathe([(1.1, 0), (1.1, 1.2), (.7, 1.5), (.02, 1.5)], 'red', 14, 35, False, False)


def on_slope(u, lift, y):
    """A point at share u of the slope, lifted off it."""
    x, z = np.interp(u, t, sx), np.interp(u, t, sz)
    dx, dz = np.interp(u + .02, t, sx) - np.interp(u - .02, t, sx), np.interp(u + .02, t, sz) - np.interp(u - .02, t, sz)
    n = math.hypot(dx, dz) or 1
    return (x - dz / n * lift, y, z + dx / n * lift)


for y, d in ((-12.6, 1), (-9.9, 1), (12.6, -1), (9.9, -1), (15.2, -1)):        # fat pipes with a swing in them
    q = [on_slope(u, 1.25, y + d * 1.5 * math.sin((u - .1) * 6.0) * (u > .1)) for u in np.linspace(.06, .93, 15)]
    q = [(q[0][0] - 1.6, q[0][1], 1.7)] + q + [(q[-1][0] + 2.2, q[-1][1], q[-1][2] - 1.2)]
    tube(q, 1.12, 'pale', 12, start=False, end=False)
    for u in (.12, .5, .88):
        c = on_slope(u, 1.25, y + d * 1.5 * math.sin((u - .1) * 6.0) * (u > .1))
        a, b = np.array(on_slope(u + .02, 0, 0)), np.array(on_slope(u - .02, 0, 0))
        with At(c, upon(a - b)):
            lathe([(1.15, -.8), (1.55, -.6), (1.55, .6), (1.15, .8)], 'worn', 14, 35, False, False)
u0 = .66                                                                      # the lit panel
c, a, b = np.array(on_slope(u0, .3, 0)), np.array(on_slope(u0 + .14, 0, 0)), np.array(on_slope(u0 - .14, 0, 0))
up = (a - b) / np.linalg.norm(a - b)
with At(c, np.stack([(0, -1., 0), up, np.cross((0, -1., 0), up)], 1)):
    slab([rounded(13, 10.4, .8, 3), rounded(10.8, 8.2, .5, 3)], -1.2, 1.1, 'worn', .3)
    slab([rounded(11, 8.4, .5, 3)], -1.2, .25, 'panel', .05)
    PARTS[-1]['own'] = None
    for r in range(4):
        for k in range(5):
            m = ('white', 'white', 'grey', 'white', 'red')[(k * 3 + r * 2) % 5]
            block((-4.2 + k * 2.1, 3.0 - r * 2.0, .5), (.78, .62, .3), m, .12, 1)
    rivets([(s * 5.95, w * 4.65, 1.1) for s in (-1, 1) for w in (-1, 1)], (0, 0, 1), .32)
with At(on_slope(.3, .2, 0), np.stack([(0, -1., 0), np.array([.8, 0, .6]), np.array([-.6, 0, .8])], 1)):
    slab([rounded(9, 4.4, .6, 3)], -.8, .5, 'steel', .2)
    for x in (-3, -1, 1, 3):
        with At((x, 0, .4)):
            lathe([(.75, 0), (.75, .6), (.5, .8), (.02, .85)], 'pale' if x < 3 else 'red', 12, 40, False, False)
with At((13.4, 0, 13), RIGHT):                                                # the back: panels and louvres
    for y in (-11.4, 0, 11.4):
        slab([rounded(10, 19, .8, 3, (y, 0))], -.4, .6, 'steel', .25)
        for z in (-5, -3, -1, 1, 3, 5):
            slab([rounded(7.4, 1.1, .5, 3, (y, z))], .4, 1.1, 'worn', .2)
        rivets([(y + a * 4.3, w * 8.6, .6) for a in (-1, 1) for w in (-1, 1)], (0, 0, 1), .35)
for y in (-20, 20):                                                           # loose lines on the plate
    pipe([(-15.5, y, 2.6), (-11, y * .98, 2.6), (-8, y * .9, 5.4), (-4, y * .86, 5.8)], .55, 'pale', 8, 1.6, 4)
    with At((-15.5, y, 2.4), upon((-1, 0, 0))):
        lathe([(1.2, -.6), (1.2, .8), (.8, 1.2), (.02, 1.2)], 'worn', 14, 35, True, False)
rust = rgb('5c4030')


def panel(d):
    d.c[:], d.r[:] = rgb('8f9684'), .4
    d.shine(rgb('b9c79a'), .35)
    dirt(d, .4, seed=3)


STUFF = dict(steel=steel_of(rgb('6e7067'), 1, .40, .9, rust, .07, 9), green=steel_of(rgb('6b7058'), 3, .42, .9, rust, .07, 9), worn=steel_of(rgb('87887c'), 5, .36, .85, rust, .06, 5), pale=steel_of(rgb('8f8f88'), 7, .30, .8), dark=steel_of(rgb('222420'), 9, .55, .9),
             panel=panel, white=glows(rgb('dfe8c8'), 11, 0, .35), grey=plastic(rgb('4b5048'), .4, 13), red=glows(rgb('ff3a18'), 15, 0, .5), rivet=metal(rgb('a19d90'), .4, .7, 17))
finish('power_plant_console', STUFF, 2048, sight=(6., .9, .4), centre=False)
V = SIZE
photograph('power_plant_console', {'a': ((-110, -110, 90), (0, 0, 13), 32, V), 'b': ((120, -70, 70), (0, 0, 13), 32, V), 'n': ((-50, -26, 38), (-3, 0, 15), 40, V)})
