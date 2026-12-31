"""The bunkers' steel crate: rounded edges held by ribs, two handles on the lid, the brotherhood's sign in front, a tag and two lamps on its right side."""
from prop_kit import *
RIBBED = globals().get('RIBBED', False)
NAME = 'bunker_crate_ribbed' if RIBBED else 'bunker_crate'
UNIT[0] = 2.5                                                                 # a metre is 40
box = lambda s, r: rounded(s, s, r, 5)
at = lambda loop, z: np.c_[loop, np.full(len(loop), z)]
if not RIBBED:
    loft([at(box(34, 5), 1.0), at(box(35.6, 6), 2.2), at(box(36.2, 6), 4.6), at(box(36.2, 6), 27.4), at(box(35.4, 5.6), 28.0)], 'body', True, True, 30)
    loft([at(box(35.0, 5.6), 28.2), at(box(38.2, 6.6), 28.8), at(box(38.6, 6.8), 31.0), at(box(37.6, 6.6), 33.2), at(box(34.6, 5.8), 35.0), at(box(30.6, 4.6), 35.9), at(box(29.6, 4.2), 35.9), at(box(29.0, 4.0), 35.5)], 'lid', True, True, 40)
else:
    loft([at(box(35, 3.6), 1.0), at(box(36.6, 4), 2.0), at(box(36.6, 4), 29.5), at(box(37.6, 4.4), 31), at(box(37.2, 4.6), 33.4), at(box(34.0, 4.0), 36.4), at(box(29, 3), 37.4), at(box(27.4, 2.4), 37.4), at(box(26.4, 2.2), 35.0)], 'body', True, True, 40)
for sx in (-1, 1):                                                            # skids
    slab([rounded(5, 30, 1, 2, (sx * 11, 0))], 0, 1.4, 'dark', .3)
for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):           # ribs round the corners
    half, r = (18.1, 6.) if not RIBBED else (18.3, 4.)
    c = np.array([sx * (half - r), sy * (half - r)])
    a0 = math.degrees(math.atan2(sy, sx)) - 45
    t = np.radians(np.linspace(a0, a0 + 90, 9))
    u = np.c_[np.cos(t), np.sin(t)]
    for z in ((6.6, 13.6, 20.6) if not RIBBED else (6, 10.6, 15.2, 19.8, 24.4)):
        e = (5.6, 1.9, 2.0) if not RIBBED else (2.6, 1.5, 1.6)
        line = np.r_[[c + u[0] * (r + .5) + np.array([u[0][1], -u[0][0]]) * e[0]], c + u * (r + .5), [c + u[-1] * (r + .5) + np.array([-u[-1][1], u[-1][0]]) * e[0]]]
        n = np.r_[[u[0]], u, [u[-1]]]
        strap(np.c_[line, np.full(len(line), z)], e[1] + 1.0, e[2], 'rib', np.c_[n, np.zeros(len(n))])
        for q, inward, w in ((line[0], line[1] - line[0], u[0]), (line[-1], line[-2] - line[-1], u[-1])):
            way = np.array([*w, 0])
            rivets([np.array([*(q + inward / np.linalg.norm(inward) * 1.1), z]) + way * e[2] * .5], way, .55)
if not RIBBED:
    for y in (-6.2, 6.2):                                                     # handles on the lid
        pipe([(-6.6, y, 35.4), (-6.6, y, 38.2), (6.6, y, 38.2), (6.6, y, 35.4)], .72, 'rib', 10, 2.0, 5)
        for x in (-6.6, 6.6):
            with At((x, y, 35.4)):
                slab([rounded(3.6, 3.0, .7, 3)], 0, .45, 'rib', .12)
                lathe([(1.15, .4), (1.05, .95), (.75, 1.1)], 'rib', 12, 35, False, False)
                for s in (-1, 1):
                    rivets([(s * 1.3, 0, .45)], (0, 0, 1), .32)
    pipe([(-14.6, -14.6, 33.6), (14.6, -14.6, 33.6)], .3, 'dark', 6)
    for f, places in ((FRONT, (0,)), (BACK, (-9, 9)), (LEFT, (-7,)), (RIGHT, ())):
        for x in places:                                                      # latches; two hinges behind
            with At((0, 0, 0), f):
                slab([rounded(3.4, 5.4, .6, 3, (x, 25.6))], 17.8, 18.8, 'dark', .15)
                slab([rounded(2.6, 5.0, .6, 3, (x, 29.6))], 18.6, 19.9, 'rib', .2)
                pipe([(x - 1.3, 27.2, 19.3), (x + 1.3, 27.2, 19.3)], .7, 'rib', 10, .1, 1)
                rivets([(x - 1, 24.0, 18.8), (x + 1, 24.0, 18.8), (x, 30.6, 19.9)], (0, 0, 1), .34)
    with At((0, 0, 0), FRONT):                                                # the plate with the sign
        slab([rounded(17.6, 18.4, 1.0, 3, (0, 13.2))], 17.6, 18.75, 'plate', .3)
        PARTS[-3]['m'] = 'signed' if len(PARTS[-3]['f']) else PARTS[-3]['m']
        for x in (-7.8, 7.8):
            for y in (5, 21.4):
                rivets([(x, y, 18.75)], (0, 0, 1), .42)
    with At((0, 0, 0), RIGHT):                                                # a tag, two lamps
        slab([rounded(6.4, 19, .5, 3, (-2.6, 14))], 17.7, 18.7, 'tag', .25)
        rivets([(-2.6 + s * 2.4, y, 18.7) for s in (-1, 1) for y in (5.6, 22.4)], (0, 0, 1), .36)
        slab([rounded(4.4, 11, .6, 3, (6.0, 13.4))], 17.7, 18.5, 'dark', .2)
        for y in (10.6, 16.2):
            slab([rounded(2.6, 2.8, .4, 3, (6.0, y))], 18.4, 18.95, 'lamp', .2)
    with At((0, 0, 0), LEFT):
        slab([rounded(17, 12, 1, 3, (0, 11))], 17.7, 18.5, 'body', .3)
        slab([rounded(12, 7.6, .8, 3, (0, 11))], 18.4, 18.8, 'plate', .2)
    with At((0, 0, 0), BACK):
        for x in (-6, 0, 6):
            slab([rounded(2.0, 15, .9, 3, (x, 12.6))], 17.8, 18.8, 'body', .3)
else:
    for x in (-8, -4, 0, 4, 8):                                               # bars over the sunken lid
        pipe([(x, -10.2, 35.0), (x, -10.2, 37.1), (x, 10.2, 37.1), (x, 10.2, 35.0)], .66, 'rib', 10, 1.4, 4)
    for y in (-10.6, 10.6):
        block((0, y, 35.5), (10.6, 1.0, .8), 'dark', .2, 1)
    for f in (RIGHT, LEFT, BACK):
        with At((0, 0, 0), f):
            for x in (-11, -5.5, 0, 5.5, 11):                                 # upright bars on the sides
                pipe([(x, 3.6, 17.9), (x, 4.6, 19.1), (x, 26.4, 19.1), (x, 27.6, 17.9)], .62, 'rib', 10, 1.2, 4)
            for y in (7.5, 23):
                slab([rounded(26, 1.6, .6, 3, (0, y))], 17.9, 18.6, 'dark', .2)
    with At((0, 0, 0), FRONT):                                                # a red plate behind a frame
        slab([rounded(17, 21, 1, 3, (0, 15.6)), rounded(12.6, 16.6, .8, 3, (0, 15.6))], 17.9, 19.4, 'rib', .3)
        slab([rounded(13, 17, .8, 3, (0, 15.6))], 17.9, 18.5, 'signed', .1)
        rivets([(s * 7.4, y, 19.4) for s in (-1, 1) for y in (6.4, 15.6, 24.8)], (0, 0, 1), .4)
SIGN = Label('sign') if False else np.load(os.path.join(WORK, 'sign.npy'))
WORDS = np.load(os.path.join(WORK, 'crate_words.npy'))


def stencil(d, image, x, y, wide, high):
    """How much of a drawing of our own lies on each dot: x to the right, y up."""
    h, w = image.shape
    u, v = ((x / wide + .5) * w).astype(int), ((.5 - y / high) * h).astype(int)
    on = (u >= 0) & (u < w) & (v >= 0) & (v < h)
    return np.where(on, image[np.clip(v, 0, h - 1), np.clip(u, 0, w - 1)], 0)


paint_ = rgb('6d6a5c') if not RIBBED else rgb('6d7d79')
body = rusted(paint_ * .85, .34 if not RIBBED else .46, 1, .85, big=12., run=.8)
plate = rusted(paint_ * .62, .30, 5, .9, big=9.)


def signed(d):
    if RIBBED:
        rusted(rgb('7c2620'), .26, 7, .8, big=7.)(d)
        s = stencil(d, WORDS, d.p[:, 0], d.p[:, 2] - 15.6, 11.4, 6.4)
        d.lay(rgb('c9bfa8'), s * ramp(d.fuzz(2., 9, 4), 1.1, .6) * .8, .7)
        return
    plate(d)
    s = stencil(d, SIGN, d.p[:, 0], d.p[:, 2] - 13.4, 15.4, 15.4) * (d.n[:, 1] < -.6)
    worn = ramp(d.fuzz(2.2, 9, 5), .85, .45)
    d.lay(rgb('d08a1e'), s * worn * .95, .55, 0)
    d.h += s * worn * .02


STUFF = dict(body=body, lid=rusted(rgb('8a7a66'), .40, 3, .7, big=10.), plate=plate, signed=signed, dark=steel_of(rgb('38342e'), 11, .5, .85, worn=2.), rib=steel_of(rgb('8f9488'), 13, .40, .85, rgb('7a4a2c'), .16),
             rivet=metal(rgb('8d857a'), .4, .7, 15), tag=rusted(rgb('a59d8c'), .22, 17, .8, big=8.), lamp=glows(rgb('d8a810'), 19, 0, .6))
finish(NAME, STUFF, 2048, sight=(6., .9, .4), centre=False)
V = SIZE
photograph(NAME, {'a': ((-62, -76, 62), (0, 0, 18), 32, V), 'b': ((62, -76, 50), (0, 0, 18), 32, V), 'c': ((60, 76, 70), (0, 0, 18), 32, V), 'n': ((8, -46, 34), (0, -10, 20), 42, V)})
