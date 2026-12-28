"""The robots' cold store: a narrow tower in a frame of cast arms and struts, drawers on one side, pipes down the other, grating on top.
Wall units stand by themselves; floor units have a block of cooling ribs before their back."""
from prop_kit import *
FORM, WALL = globals().get('FORM', 1), globals().get('WALL', True)
NAME = ('cold_store_wall_' if WALL else 'cold_store_') + str(FORM)
UNIT[0] = 5.
at = lambda q, z: np.c_[q, np.full(len(q), z)]
H = 53. if WALL else 58.
brown = WALL and FORM == 1 or not WALL and FORM != 2                          # which metal is the brown one


def core():
    arm = 'cast' if FORM == 1 or not WALL else 'rust'
    bar = 'rust' if WALL and FORM == 1 else 'cast'
    loft([at(rounded(33, 15.4, 1, 2), 2), at(rounded(33, 15.4, 1, 2), 5), at(rounded(28.4, 13.6, 1, 2), H - 5), at(rounded(29.4, 14.4, 1, 2), H - 4), at(rounded(29.4, 14.4, 1, 2), H - 2.4), at(rounded(25, 11.4, .8, 2), H - .4)], 'body', True, True, 30)
    with At((0, 0, H - .5)):                                                  # grating on top
        slab([rounded(24.4, 10.8, .8, 2), rounded(22, 8.6, .5, 2)], 0, .9, 'rust' if brown else 'pale', .2)
        slab([rounded(22.2, 8.8, .5, 2)], -.1, .1, 'dark', .05)
        for x in np.linspace(-10.4, 10.4, 17):
            block((x, 0, .4), (.22, 4.4, .3), 'mesh', .04, 0)
        for y in np.linspace(-3.4, 3.4, 5):
            block((0, y, .4), (11, .16, .22), 'mesh', .04, 0)
    lean = lambda z: 1 - .13 * (z - 5) / (H - 10)
    for sx in (-1, 1):
        for sy in (-1, 1):
            a, b = np.array([sx * 17.6, sy * 7.8, 7.5]), np.array([sx * 15.4, sy * 7.0, H - 6])
            for z, p, hh in ((0, a, 3.4), (1, b, 3.0)):                       # cast corners with a big pin
                block(p + (0, 0, -1.2 if z == 0 else .8), (2.5, 2.1, hh), arm, .7, 2)
                block(p + (sx * -2.6, 0, -2.6 if z == 0 else 2.4), (2.6, 1.8, 1.5), arm, .5, 1)
                with At(p + (sx * 2.4, 0, 0), upon((sx, 0, 0))):
                    lathe([(1.35, -.2), (1.35, .6), (1.0, .9), (.8, .6), (.02, .6)], 'pin', 16, 35, False, False)
                rivets([p + (0, sy * 2.1, v) for v in (-2.6, .4)], (0, sy, 0), .4)
            t = lambda f: a + (b - a) * f
            tube([t(.06), t(.94)], .85, 'pale', 10)
            for f0, f1 in ((.10, .30), (.68, .92)):                           # sleeves on the strut
                with At(t(f0), upon(b - a)):
                    n = np.linalg.norm(b - a) * (f1 - f0)
                    lathe([(1.0, 0), (1.5, .3), (1.5, n - .3), (1.0, n)], bar, 14, 35, False, False)
    for sy in (-1, 1) if not WALL else (-1,):                                 # bars across, a bright clamp in the middle
        for z, w in ((5.6, 15.4), (H - 7.0, 13.2)):
            y = sy * (8.6 if z < 20 else 7.7)
            tube([(-w, y, z), (w, y, z)], 1.35, bar, 12)
            for x in (-w * .55, w * .55):
                with At((x, y, z), upon((1, 0, .01))):
                    lathe([(1.3, -.9), (1.75, -.6), (1.75, .6), (1.3, .9)], bar, 14, 35, False, False)
            block((0, y - .1 * 1, z), (2.4, 1.7, 1.5), 'pale', .4, 2)
            block((0, y + sy * 1.7, z), (1.4, .3, .5), 'bright', .1, 1)


def drawers():
    lean = math.degrees(math.atan2(.9, H - 10))
    with At((0, -7.35, H * .5 - .6), FRONT @ turned(x=-lean)):
        w0, w1 = 13.2, 11.4
        slab([ccw(np.array([(-w0, -17.4), (w0, -17.4), (w1, 17.4), (-w1, 17.4)])), ccw(np.array([(-w0 + 1.6, -15.8), (w0 - 1.6, -15.8), (w1 - 1.6, 15.8), (-w1 + 1.6, 15.8)]))], -.6, .9, 'rust' if brown else 'body', .3)
        forms = {1: ('plain', 'ribs', 'plain'), 2: ('plain', 'pair', 'three'), 3: ('plain', 'panel', None)}[FORM if WALL else 1]
        for y, form in zip((10.6, .2, -10.4), forms):
            w = 10.6 - (y + 16) * .035
            if form is None:
                continue
            slab([rounded(2 * w, 8.8, 1.2, 3, (0, y)), rounded(2 * w - 2, 6.8, .8, 3, (0, y))], -.3, 1.3, 'cast', .3)
            slab([rounded(2 * w - 2, 6.8, .8, 3, (0, y))], -.4, .3, 'drawer', .1)
            if form == 'plain':
                slab([rounded(2 * w - 4.4, 4.4, 1, 3, (0, y))], .2, .9, 'drawer', .3)
                pipe([(-3.4, y - 1, .8), (-3.4, y - 1, 2.0), (3.4, y - 1, 2.0), (3.4, y - 1, .8)], .38, 'bright', 8, .8, 3)
            elif form == 'ribs':
                for x in np.linspace(-w + 2.8, w - 2.8, 7):
                    slab([rounded(1.5, 5.2, .6, 3, (x, y))], .2, 1.2, 'drawer', .3)
            elif form in ('pair', 'three'):
                k = 2 if form == 'pair' else 3
                for i in range(k):
                    c, ww = (i - (k - 1) / 2) * (2 * w - 3) / k, (2 * w - 3) / k - .8
                    slab([rounded(ww, 5.4, .8, 3, (c, y))], .2, 1.1, 'drawer', .3)
                    block((c, y + 1.2, 1.3), (1.2, .4, .3), 'bright', .12, 1)
            else:
                slab([rounded(8, 3.0, .5, 3, (-1, y + .6))], .2, 1.2, 'pale', .2)
                slab([rounded(5.4, 1.7, .4, 3, (-1, y + .6))], 1.1, 1.35, 'blue', .05)
                for i in range(5):
                    block((-4.4 + i * 1.7, y - 2.0, .6), (.6, .45, .35), 'bright', .1, 1)
            rivets([(s * (w - .5), y + t * 3.6, 1.3) for s in (-1, 1) for t in (-1, 1)], (0, 0, 1), .28)
        if WALL and FORM == 3:                                                # pipes instead of the lowest drawer
            for x, y0, x1 in ((-7.4, -5.6, -4.2), (5.6, 5.2, 8.6), (1.6, -5.0, 1.6)):
                pipe([(x, y0, .4), (x, y0, 2.6), ((x + x1) / 2 + 1, y0 - 1.0, 2.8), (x1, y0 - 3.4, 2.8), (x1, -15.6, 2.8)], .85, 'pipe', 10, 2.0, 4)
                with At((x, y0, .3)):
                    lathe([(1.5, 0), (1.5, .8), (1.1, 1.1)], 'bright', 14, 35, False, False)
            for x in (-8.4, -.8, 6.8):
                slab([rounded(3.4, 7, .6, 3, (x, -12))], -.3, .9, 'drawer', .3)


def side_pipes(s):
    """On a narrow side: three bent pipes that swing outward, two short ones at the foot."""
    with At((s * 15.6, 0, 0), RIGHT if s > 0 else LEFT):
        for k, y in enumerate((-3.6, -1.2, 1.2)):
            top = H - 9 - k * .6
            pipe([(y, top, -1), (y, top + .6, 2.4 + k * .3), (y, H * .46, 3.0 + k * .3), (y + 1.6, H * .38, 3.8 + k * .2), (y + 2.2, 7, 3.4), (y + 2.2, 5, 1)], .85, 'pipe', 10, 3.0, 4)
        for y in (-4.4, -2.2):
            pipe([(y, H * .32, .6), (y, H * .32 + .8, 2.8), (y, 9, 3.2), (y, 7.6, .8)], .7, 'bright', 10, 1.8, 4)
        with At((-3.6, H - 9, 1.2)):
            lathe([(1.7, -.4), (1.7, .8), (1.1, 1.1), (.9, .6), (.02, .6)], 'dark', 16, 35, False, False)
        for h in (H * .62, H * .24):
            block((0, h, 2.4), (5.2, .7, .5), 'cast', .2, 1)
            rivets([(x, h, 2.9) for x in (-4.6, 4.6)], (0, 0, 1), .35)


def mesh_side(s):
    with At((s * 15.7, 0, 0), RIGHT if s > 0 else LEFT):
        slab([rounded(8.4, 20, .8, 3, (0, H * .62)), rounded(6.8, 18.4, .5, 3, (0, H * .62))], -.6, 1.2, 'cast', .2)
        slab([rounded(7, 18.6, .5, 3, (0, H * .62))], -.6, .1, 'dark', .05)
        for k in range(12):
            block((0, H * .62 - 8.4 + k * 1.53, .3), (3.4, .2, .3), 'mesh', .05, 0)
        for x in (-2.2, 0, 2.2):
            block((x, H * .62, .45), (.18, 9.2, .2), 'mesh', .05, 0)
        for k in range(6):
            slab([rounded(8.0, 1.5, .5, 3, (0, 9 + k * 2.1))], .2, 1.7, 'pale', .35)


if WALL:
    slab([rounded(38, 19.4, 1, 2)], 0, 1.6, 'tray', .4)
    core()
    drawers()
    side_pipes(-1)
    mesh_side(1)
    with At((0, 7.4, H * .5), BACK):
        slab([rounded(25, 38, 1, 2)], -.4, .8, 'body', .3)
        for y in (-12, -4, 4, 12):
            slab([rounded(21, 1.6, .7, 3, (0, y))], .6, 1.5, 'cast', .3)
else:
    if FORM == 1:                                                             # it stands in a thick cast tray, or on a thin plate
        loft([at(rounded(40, 44, 2, 3), 0), at(rounded(40, 44, 2, 3), 4.2), at(rounded(38.6, 42.6, 1.6, 3), 5), at(rounded(35.6, 39.6, 1.2, 3), 5), at(rounded(35, 39, 1.2, 3), 2)], 'tray', True, True, 35)
    else:
        slab([rounded(40, 45, .8, 2), ], 0, .9, 'tray', .25)
        slab([rounded(39.6, 44.6, .8, 2), rounded(37.4, 42.4, .6, 2)], .8, 1.5, 'cast', .2)
    with At((9.4, 0, 1), turned(z=90)):
        core()
        drawers()
        side_pipes(-1)
        side_pipes(1)
    # the block of ribs before the other wide side
    x, w, d = -8.8, 17.0, 25.
    n = 15
    top = 45.
    block((x, 0, 2 + top / 2), (w / 2 - .5, d / 2 - .5, top / 2), 'dark', .3, 1)
    fin = 'fin_green' if FORM == 2 else 'fin_brown'
    for k in range(n):
        z = 3.6 + k * (top - 1.2) / n
        loft([at(rounded(w - 1.4, d - 1.4, .5, 1, (x, 0)), z), at(rounded(w + .6, d + .6, .5, 1, (x, 0)), z + .7), at(rounded(w + .6, d + .6, .5, 1, (x, 0)), z + 1.4), at(rounded(w - 1.4, d - 1.4, .5, 1, (x, 0)), z + 2.3)], fin, True, True, 25)
    t = np.radians(np.linspace(0, 180, 17))                                   # a polished hood on it
    if FORM != 2:
        loft([np.c_[np.full(17, x0), np.cos(t) * 10.6 * k, 2 + top + .4 + np.sin(t) * 7.6 * k] for x0, k in ((x - 8.0, .82), (x - 7.4, .97), (x - 6.2, 1), (x + 7.4, 1), (x + 8.2, .96))], 'bright', True, True, 40, around=True)
        with At((x - 1.5, 0, 0)):
            for y in (-3.4, -1.1, 1.2, 3.5):
                with At((0, y * 1.3, 2 + top + .4 + 7.5 * math.sqrt(1 - (y * 1.3 / 10.6) ** 2)), upon((0, y * .1, 1))):
                    lathe([(.75, -.3), (.75, .4), (.45, .6), (.35, .2), (.02, .2)], 'dark', 12, 35, False, False)
    else:
        with At((x, 0, 2 + top), upon((0, 0, 1))):
            loft([np.c_[np.cos(t) * 6.4, np.full(17, y), np.sin(t) * 6.4] for y in (-7.4, -7.0, 7.0, 7.4)], 'brass', True, True, 40)
        for y in (-7.6, 7.6) if False else (-5.6, 5.6):                       # two thick hoses over it to the floor
            pipe([(x + 7, y, 40), (x + 7, y, 53.5), (x - 9.8, y, 53.5), (x - 9.8, y, 1.6)], 1.5, 'pipe', 14, 7.0, 7)
            with At((x - 9.8, y, 1.4)):
                lathe([(2.3, 0), (2.3, 1.0), (1.6, 1.5)], 'cast', 16, 35, False, False)
    for y in (-9.2, 9.2):                                                     # hoses from the ribs up into the tower
        pipe([(x + 6, y, 44), (x + 6, y, 51.4), (4.6, y, 52.4)] if FORM != 2 else [(x + 9.6, y * 1.2, 4), (x + 9.6, y * 1.2, 50), (4.6, y, 52.4)], 1.35, 'pipe', 12, 3.4, 5)
        with At((x, y * 1.42, 0)):
            pipe([(9.4, 0, 2), (9.4, 0, 48), (12, -np.sign(y) * 3, 51)], 1.2, 'pipe', 12, 3, 5)
rust = rgb('6b3a22')
STUFF = dict(body=steel_of(rgb('55413a'), 1, .46, .85, rust, .18, 9), cast=steel_of(rgb('7d7c72'), 3, .42, .85, rust, .08, 8), rust=steel_of(rgb('74493a'), 5, .44, .85, rust, .16, 7), pale=steel_of(rgb('a09c92'), 7, .32, .7), bright=steel_of(rgb('b9b4ac'), 9, .24, .55),
             dark=steel_of(rgb('24211f'), 11, .55, .9), drawer=steel_of(rgb('5b5d54' if FORM == 1 or not WALL else '55454a'), 13, .44, .9, rust, .08, 6), mesh=steel_of(rgb('8b8178'), 15, .4, .7), pipe=steel_of(rgb('6f726c'), 17, .32, .75), tray=steel_of(rgb('6a6a5d'), 19, .5, .95, rust, .12, 9),
             fin_brown=steel_of(rgb('66483c'), 21, .46, .9, rust, .14, 7, 1.9), fin_green=steel_of(rgb('4d5044'), 23, .46, .9, rust, .08, 7, 1.9), brass=steel_of(rgb('b39257'), 25, .3, .7), pin=steel_of(rgb('3b2a24'), 27, .4, .8, worn=2.6), rivet=metal(rgb('9a9088'), .4, .7, 29), blue=glows(rgb('2f9cff'), 31, .5, .9))
finish(NAME, STUFF, 2048, sight=(7., .9, .4), centre=False)
V = SIZE
if WALL:
    photograph(NAME, {'a': ((-70, -130, 74), (0, 0, 26), 32, V), 'b': ((90, 90, 74), (0, 0, 26), 34, V), 'n': ((-14, -44, 36), (0, 0, 28), 42, V)})
else:
    photograph(NAME, {'a': ((-100, -120, 90), (0, 0, 27), 34, V), 'b': ((110, 70, 80), (0, 0, 27), 34, V), 'n': ((-60, -40, 64), (-4, 0, 40), 36, V)})
