"""Builds the inside of the tanker's bridge: the control panel with its caged screen, the radio and the tools, the red desk with
its striped hatch, the ship's wheel and the speed lever before windows with blinds, and the doll on its beam.

    blender -b --python film_ship_bridge.py -- [final] [renders [names]]

The floor lies at height 0, the middle of the room over the origin; the windows look to +Z, over the bow.
"""
import contextlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sea_kit import *                                                         # noqa: E402,F403

TITLE = 'film_ship_bridge'
PAINTED.update({q: q for q in ('bridge_wall', 'bridge_floor', 'knit_skin', 'knit_red', 'knit_blue')})
COLOURS.update({'lamp_glow': (1., 1., 1.), 'lamp_glow.red': (.8, .03, .02), 'screen': (.01, .05, .025), 'glass_dark': (.016, .022, .024)})
WIDE, FRONT, BACK, HIGH = 5., -3., 2.6, 2.5                                   # half her breadth; the walls' places; the ceiling
SILL, HEAD = 1.14, 2.12
WINDOWS = [-4.2 + 1.4 * i for i in range(7)]
PALE, DARK, OLD, GREEN = 'gun_white', 'steel_dark', 'gun_rust', 'paint_green'

class On(On):                                                                 # noqa: F811
    """In here a frame that says nothing else keeps the directions of the one it lies in."""

    def __init__(self, origin, along=(1, 0, 0), up=(0, 1, 0)):
        super().__init__(origin, along, up)


LEFT = On((-WIDE, 0, 0), (0, 1, 0), (0, 0, 1))                                # the walls as one stands before them
RIGHT = On((WIDE, 0, 0), (0, -1, 0), (0, 0, 1))
AHEAD = On((0, FRONT, 0), (-1, 0, 0), (0, 0, 1))
BEHIND = On((0, BACK, 0), (1, 0, 0), (0, 0, 1))


@contextlib.contextmanager
def inside(*frames):
    """Draws in the last frame, which lies in the one before it, and so on out to the room."""
    if not frames:
        yield
        return
    with frames[0], inside(*frames[1:]):
        yield


def place(frames, p):
    for f in reversed(frames):
        p = f.turn @ np.asarray(p, float) + f.origin
    return p


def slope(u, v, w, back):
    """A frame on a face that leans back by so many degrees."""
    a = math.radians(back)
    return On((u, v, w), (1, 0, 0), (0, math.cos(a), -math.sin(a)))


# ---------------------------------------------------------------------------------------------------------------------
# Small things that desks are full of. Each sits on the surface at (x, y).
# ---------------------------------------------------------------------------------------------------------------------

def gauge(at, r, turn, rim='gun_black', red=None, marks=11):
    x, y = at
    turned_shaft((x, y), [(r * 1.20, 0), (r * 1.20, .010), (r * 1.13, .018), (r * 1.02, .020), (r * .98, .012), (r * .98, .006)], 32, rim, end=False, crease=35)
    a = np.linspace(0, 2 * np.pi, 32, endpoint=False)
    put([*np.c_[x + r * np.cos(a), y + r * np.sin(a), np.full(32, .0065)]], [tuple(range(32))], 'ad_cream', toward=(x, y, 9))
    if red:
        b = np.radians(np.linspace(225 - 270 * red[0], 225 - 270 * red[1], 9))
        skin([np.c_[x + q * r * np.cos(b), y + q * r * np.sin(b), np.full(9, .0072)] for q in (.80, .92)], 'ad_red', toward=(x, y, 9), around=False)
    fine = (marks - 1) * 5
    for i in range(fine + 1):
        t = math.radians(225 - 270 * i / fine)
        way, big = np.array([math.cos(t), math.sin(t)]), i % 5 == 0
        side_ = np.array([-way[1], way[0]]) * r * (.018 if big else .008)
        p, q = way * r * (.74 if big else .82), way * r * .92
        put([(x + c[0], y + c[1], .0078) for c in (p - side_, p + side_, q + side_, q - side_)], [(0, 1, 2, 3)], 'ad_black', toward=(x, y, 9))
    t = math.radians(225 - 270 * turn)
    way = np.array([math.cos(t), math.sin(t)])
    side_ = np.array([-way[1], way[0]])
    put([(x + c[0], y + c[1], .0125) for c in (-way * r * .22 - side_ * r * .045, way * r * .84 - side_ * r * .008, way * r * .84 + side_ * r * .008, -way * r * .22 + side_ * r * .045)], [(0, 1, 2, 3)], 'paint_red', toward=(x, y, 9))
    turned_shaft((x, y), [(r * .10, .006), (r * .10, .014), (r * .06, .0155)], 12, 'gun_black')


def knob(at, r, turn=0., high=None, material='gun_black'):
    x, y = at
    high = high or r * 1.1
    a = np.linspace(0, 2 * np.pi, 36, endpoint=False)
    star = lambda q, z: np.c_[x + q * (1 - .035 * (np.arange(36) % 2)) * np.cos(a), y + q * (1 - .035 * (np.arange(36) % 2)) * np.sin(a), np.full(36, z)]
    turned_shaft((x, y), [(r * 1.3, 0), (r * 1.3, r * .12), (r * 1.2, r * .16)], 24, 'steel')
    loft([star(r, r * .16), star(r * .97, high * .9), star(r * .88, high)], material, False, True, crease=40)
    way = np.array([math.sin(turn), math.cos(turn)])
    side_ = np.array([way[1], -way[0]]) * r * .07
    put([(x + c[0], y + c[1], high + .0006) for c in (way * r * .15 - side_, way * r * .15 + side_, way * r * .82 + side_, way * r * .82 - side_)], [(0, 1, 2, 3)], 'ad_white', toward=(x, y, 9))


def toggle(at, up=True, size=1.):
    x, y = at
    s = 1 if up else -1
    turned_shaft((x, y), [(.0105 * size, 0), (.0105 * size, .003), (.0075 * size, .004), (.0075 * size, .010 * size), (.005 * size, .011 * size)], 10, 'steel')
    tube([(x, y, .008 * size), (x, y + s * .007 * size, .020 * size), (x, y + s * .014 * size, .032 * size)], [.0028 * size, .0034 * size, .0046 * size], 'gun_chrome', 8)


def button(at, r, material, high=.012):
    x, y = at
    turned_shaft((x, y), [(r * 1.35, 0), (r * 1.35, .005), (r * 1.22, .008), (r * 1.08, .008)], 18, 'steel', end=False)
    turned_shaft((x, y), [(r, .002), (r, high * .8), (r * .86, high), (r * .5, high * 1.05)], 18, material, crease=50)


def label(at, words, high=.012, ground='gun_dark', ink='ad_cream', wide=None):
    x, y = at
    w = wide or len(words) * high * .74 + high * 1.3
    pressed((x, y), w, high * 2.0, ((0, 0), (.0, .0012), (.0008, .002)), ground, high * .3, 1)
    if words:
        written(words, (x, y - high * .36), high, .0024, ink)
    for s in (-1, 1):
        bolt((x + s * (w / 2 - high * .32), y), high * .16, .001, 'steel', 5, .002)


def screws(x, y, wide, high, r=.006, base=0.):
    for a in (-1, 1):
        for b in (-1, 1):
            bolt((x + a * wide / 2, y + b * high / 2), r, .003, 'steel', 8, base)


def prism(profile, u0, u1, material, without=(), bevel=.008):
    """A long body whose section lies in height and depth; faces may be left out, by the number of their first corner."""
    p = np.asarray(profile, float)
    a, b = np.roll(p, 1, 0) - p, np.roll(p, -1, 0) - p
    a, b = (q / np.linalg.norm(q, axis=1, keepdims=True) for q in (a, b))
    n = len(p)
    corner = np.stack([p + a * bevel, p + b * bevel], 1)                      # each corner is broken into two
    middle = p.mean(0)
    soft = [np.array([(u, *q) for q in corner.reshape(-1, 2) + ((middle - corner.reshape(-1, 2)) / np.linalg.norm(middle - corner.reshape(-1, 2), axis=1)[:, None]) * d]) for u, d in ((u0, bevel), (u0 + bevel, 0), (u1 - bevel, 0), (u1, bevel))]
    pts = np.concatenate(soft)
    m = 2 * n
    faces = []
    for k in range(3):
        for j in range(m):
            if k == 1 and j % 2 == 1 and j // 2 in without:
                continue
            faces.append((k * m + j, k * m + (j + 1) % m, (k + 1) * m + (j + 1) % m, (k + 1) * m + j))
    faces += [tuple(range(m))[::-1], tuple(range(3 * m, 4 * m))]
    if polygon_area(p) < 0:                                                   # sections may be hollow, so their turn says which side is out
        faces = [q[::-1] for q in faces]
    put(pts, faces, material, crease=30)


def dome(at, r, material, base=0., flat=.75, sides=24):
    turned_shaft(at, [(r * math.cos(t), base + r * flat * math.sin(t)) for t in np.linspace(0, 1.5, 8)], sides, material, crease=80)


def lamp_seat(at, r):
    """The ring and the wires round a warning lamp; its glass is a node of its own."""
    x, y = at
    turned_shaft((x, y), [(r * 1.55, 0), (r * 1.55, .010), (r * 1.42, .016), (r * 1.12, .017), (r * 1.06, .011)], 28, 'gunmetal', end=False)
    for k in range(4):
        t = math.pi * (k / 2 + .25)
        bolt((x + r * 1.33 * math.cos(t), y + r * 1.33 * math.sin(t)), .004, .003, 'steel', 6, .016)
    for k in range(2):
        t = math.pi * (k / 2)
        q = np.array([math.cos(t), math.sin(t)])
        tube([(x + q[0] * r * a, y + q[1] * r * a, .012 + r * b) for a, b in ((-1.22, 0), (-1.16, .45), (-.72, .93), (0, 1.10), (.72, .93), (1.16, .45), (1.22, 0))], .0024, 'steel', 6)


# ---------------------------------------------------------------------------------------------------------------------
# The room.
# ---------------------------------------------------------------------------------------------------------------------

def papered(u0, u1, v0, v1, start, w=0., us=None):
    """A piece of painted wall; start is where the wall begins on the picture, in metres."""
    us, vs = np.linspace(u0, u1, max(2, int((u1 - u0) / .28) + 2)) if us is None else us, np.linspace(v0, v1, max(2, int((v1 - v0) / .28) + 2))
    p = np.array([[(u, v, w) for u in us] for v in vs])
    uv = np.array([[((u + start) / 5, v / HIGH) for u in us] for v in vs])
    net(p, uv, 'bridge_wall', toward=((u0 + u1) / 2, (v0 + v1) / 2, w + 50))


def room():
    with AHEAD:
        edges = [-WIDE] + [e for x in WINDOWS for e in (x - .5, x + .5)] + [WIDE]
        lines_ = np.unique(np.concatenate([np.linspace(a, b, 5 if i % 2 else 3) for i, (a, b) in enumerate(zip(edges[:-1], edges[1:]))]).round(6))
        papered(-WIDE, WIDE, 0, SILL, WIDE, us=lines_)                        # all pieces share their upright lines, so the shade runs through
        papered(-WIDE, WIDE, HEAD, HIGH, WIDE, us=lines_)
        for a, b in zip(edges[::2], edges[1::2]):
            papered(a, b, SILL, HEAD, WIDE, us=np.linspace(a, b, 3))
        for x in WINDOWS:
            m = (SILL + HEAD) / 2
            hole = lambda i, z, r=.09: np.c_[rounded(1.0 - 2 * i, HEAD - SILL - 2 * i, r, 5, (x, m)), np.full(24, z)]
            skin([hole(.0, .012), hole(.004, .0), hole(.004, -.14)], PALE, toward=(x, m, 0), crease=30)
            sheet([rounded(1.16, HEAD - SILL + .16, .13, 6, (x, m)), rounded(1.0, HEAD - SILL, .09, 6, (x, m))], .0, .012, PALE)
            skin([hole(.004, -.10, .09), hole(.034, -.10, .07)], 'rubber', toward=(x, m, 9))
            skin([hole(.034, -.10, .07), hole(.034, -.14, .07)], 'rubber', toward=(x, m, -.12))
            for a in np.linspace(-.46, .46, 7):
                for v in (SILL - .04, HEAD + .04):
                    bolt((x + a, v), .009, .006, 'steel', 6, .012)
            for v in np.linspace(SILL + .08, HEAD - .08, 6):
                for a in (-.54, .54):
                    bolt((x + a, v), .009, .006, 'steel', 6, .012)
        # what runs along the wall over the windows
        for i, (v, r, m) in enumerate(((2.30, .022, 'copper_worn'), (2.355, .013, GREEN), (2.40, .030, PALE))):
            tube([(-WIDE, v, .05), (WIDE, v, .05)], r, m, 12)
            for x in np.arange(-4.6, 5, 1.32):
                box((x + .1 * i, v, .03), (.012, r + .02, .032), 'steel', chamfer=.003)
        chips(60, (-5, .1), (5, 1.1), 0, 'steel', .02, False)
    for wall_, doors in ((LEFT, ()), (RIGHT, ())):
        with wall_:
            s = -1 if wall_ is RIGHT else 1
            papered(-3. if s > 0 else -2.6, 2.6 if s > 0 else 3., 0, HIGH, 3.1 if s > 0 else 7.2)
    with BEHIND:
        papered(-WIDE, WIDE, 0, HIGH, WIDE)
        back_wall()
    # the floor, with a grating for the helmsman's feet
    xs, ys = np.linspace(-WIDE, WIDE, 36), np.linspace(FRONT, BACK, 21)
    p = np.array([[(x, y, 0) for x in xs] for y in ys])
    net(p, np.array([[((x + WIDE) / 10, (BACK - y) / 5.6) for x in xs] for y in ys]), 'bridge_floor', toward=(0, 0, 90))
    for i in range(13):
        box((-.72 + i * .12, -.50, .034), (.036, .42, .014), 'wood', turned(z=CHANCE.normal(0, .25)), .004)
    for y in (-.82, -.50, -.18):
        box((0, y, .010), (.77, .030, .010), 'wood_dark', chamfer=.003)
    # skirting that hides where the floor ends
    for a, b, c, d in ((0, FRONT + .012, WIDE, .012), (0, BACK - .012, WIDE, .012), (-WIDE + .012, -.2, .012, 2.8), (WIDE - .012, -.2, .012, 2.8)):
        box((a, b, .05), (c, d, .05), DARK, chamfer=.006)
    # the ceiling: plates between ribs, cables in trays, pipes and two lamps
    xs, ys = np.linspace(-WIDE, WIDE, 30), np.linspace(FRONT, BACK, 18)
    skin([[(x, y, HIGH) for x in xs] for y in ys], PALE, toward=(0, 0, -90), around=False)
    for y in np.arange(FRONT + .55, BACK, .82):
        beam((-WIDE, y, HIGH - .055), (WIDE, y, HIGH - .055), .09, .11, PALE)
    for x in (-3.1, 0.35, 3.4):
        beam((x, FRONT, HIGH - .07), (x, BACK, HIGH - .07), .11, .14, PALE)
    for x, count in ((-1.62, 6), (2.1, 4)):
        for s in (-1, 1):
            box((x + s * .11, -.2, HIGH - .16), (.004, 2.8, .022), 'tin', chamfer=.002)
        for y in np.arange(-2.7, 2.6, .31):
            box((x, y, HIGH - .180), (.11, .014, .003), 'tin', chamfer=.001)
        pick = np.random.default_rng(count)
        for i in range(count):
            u = x - .085 + .17 * i / (count - 1)
            tube(curve([(u + pick.normal(0, .006), y, HIGH - .165 + abs(pick.normal(0, .004))) for y in np.linspace(FRONT, BACK, 9)], .2), pick.uniform(.008, .014), ('rubber', 'rubber', 'gun_plastic', 'gun_red')[pick.integers(4)], 8)
    for x, r, m in ((-2.35, .035, 'copper_worn'), (-2.46, .022, GREEN), (1.35, .045, PALE)):
        tube([(x, FRONT, HIGH - .17), (x, BACK, HIGH - .17)], r, m, 14)
        for y in np.arange(-2.4, 2.6, 1.22):
            ring_on((x, y, HIGH - .17), (0, 1, 0), r, r + .012, .05, 'steel_rusty', 14)


def caged(x, y):
    """A lamp under the ceiling in its basket."""
    return On((x, y, HIGH - .125), (1, 0, 0), (0, -1, 0))


CEILING = {'lamp_1': (-1.0, .35), 'lamp_2': (2.75, .35)}


def ceiling_lamp(x, y):
    with caged(x, y):
        pressed((0, 0), .40, .20, ((0, -.09), (.0, .025), (.010, .040), (.020, .044)), 'gunmetal', .09, 5)
        for u in (-.10, 0, .10):
            tube([(u, -.09, .044), (u, -.085, .09), (u, -.05, .128), (u, 0, .138), (u, .05, .128), (u, .085, .09), (u, .09, .044)], .004, 'steel', 6)
        tube([(-.17, 0, .044), (-.165, 0, .09), (-.11, 0, .13), (.11, 0, .13), (.165, 0, .09), (.17, 0, .044)], .004, 'steel', 6)


def ceiling_glass(x, y):
    with caged(x, y):
        loft([np.c_[rounded(.31 - 2 * i, .145 - 2 * i, .07 - i * .7, 5), np.full(24, z)] for i, z in ((0, .040), (.002, .075), (.012, .100), (.030, .115), (.05, .121))], 'lamp_glow', False, True, crease=80)


def back_wall():
    """Behind the helmsman: the way out, a locker, fuses, a chart, what puts out fires."""
    for x in (-3.55, 3.2):                                                    # steel doors with their dogs
        m = 1.04
        sheet([rounded(.98, 1.98, .20, 7, (x, m)), rounded(.80, 1.80, .13, 7, (x, m))], 0, .035, PALE)
        pressed((x, m), .82, 1.82, ((0, .0), (0, .016), (.012, .028), (.055, .028), (.065, .022)), GREEN, .14, 6)
        for s in (-1, 1):
            for v in (.42, 1.04, 1.66):
                turned_shaft((x + s * .455, v), [(.020, .03), (.020, .062), (.012, .066)], 12, 'steel')
                box((x + s * .415, v, .058), (.055, .011, .008), 'steel_rusty', turned(z=s * 14), .003)
        loft([np.c_[polygon(28, q) + (x, 1.52), np.full(28, z)] for q, z in ((.17, .022), (.17, .042), (.155, .050), (.125, .050), (.125, .030))], 'brass_dark', False, False, crease=30)
        put([*np.c_[polygon(28, .126) + (x, 1.52), np.full(28, .031)]], [tuple(range(28))], 'glass_dark', toward=(x, 1.52, 9))
        chips(26, (x - .38, .2), (x + .38, 1.9), .028, 'steel', .025)
    x = -1.9                                                                  # a locker
    prism([(0.02, 0), (.02, .42), (1.86, .42), (1.86, 0)], x - .45, x + .45, 'lorry_grey')
    for s in (-1, 1):
        with On((x + s * .222, .94, .42)):
            pressed((0, 0), .42, 1.76, ((0, 0), (0, .010), (.006, .014), (.03, .014), (.036, .010)), 'lorry_grey', .012)
            for v in np.arange(.60, .78, .035):
                box((0, v, .012), (.12, .004, .006), 'gun_dark', chamfer=.001)
            box((-s * .16, 0, .026), (.010, .055, .014), 'steel', chamfer=.004)
            chips(18, (-.2, -.85), (.2, .85), .012, 'steel', .02)
    with On((-.55, 1.45, 0)):                                                 # fuses
        pressed((0, 0), .52, .66, ((0, 0), (0, .13), (.006, .138), (.03, .138), (.036, .132)), 'lorry_grey', .02)
        label((0, .22), 'FUSES', .026)
        turned_shaft((.18, -.02), [(.016, .132), (.016, .155), (.010, .158)], 12, 'steel')
        for u in (-.16, -.06, .06, .16):
            tube([(u, .32, .07), (u, 1.05, .07)], .013, 'rubber' if u < 0 else 'tin', 9)
    with On((.95, 1.52, 0)):                                                  # a chart in its frame
        sheet([rounded(1.24, .86, .02), rounded(1.16, .78, .01)], 0, .022, 'wood_dark')
        put([(-.58, -.39, .004), (.58, -.39, .004), (.58, .39, .004), (-.58, .39, .004)], [(0, 1, 2, 3)], 'ad_cream', toward=(0, 0, 9))
        coast = curve([(-.58, .12), (-.4, .20), (-.28, .06), (-.12, .13), (.02, .30), (.16, .22), (.24, .39)], .02)
        land = np.r_[coast, [(-.58, .39)]]
        sheet([land[::-1]], .004, .0055, 'straw')
        tube(np.c_[coast, np.full(len(coast), .006)], .0016, 'ad_black', 4)
        for k in range(9):
            for q in (((-.58 + .145 * k, -.39), (-.58 + .145 * k, .39)), ((-.58, -.39 + .0975 * k), (.58, -.39 + .0975 * k))):
                tube([(*q[0], .0052), (*q[1], .0052)], .0006, 'ad_blue', 3)
        way = curve([(-.10, .10), (-.05, -.05), (-.22, -.18), (-.40, -.27)], .03)
        for a, b in zip(way[::2], way[1::2]):
            tube([(*a, .007), (*b, .007)], .0022, 'ad_red', 4)
    with On((2.18, .55, .13), (1, 0, 0), (0, 0, -1)):                         # what puts out fires
        turned_shaft((0, 0), [(.075, -.02), (.085, 0), (.085, .50), (.070, .56), (.035, .60), (.030, .64)], 28, 'gun_red', start=True, crease=50)
        turned_shaft((0, 0), [(.036, .63), (.036, .68), (.02, .70)], 14, 'brass_dark')
        pipe([(0, 0, .67), (.09, 0, .66), (.115, 0, .5), (.115, .02, .2)], .010, 'rubber', 8, .06)
    box((2.18, 1.0, .07), (.11, .016, .07), 'steel', chamfer=.004)


# ---------------------------------------------------------------------------------------------------------------------
# On the left: the control panel, then the radio's bench.
# ---------------------------------------------------------------------------------------------------------------------

DESK = (LEFT, On((-1.35, 0, 0)))                                              # the control panel's middle
FACE = (*DESK, slope(0, 1.08, .40, 6.))                                       # its upright face
KEYS = (*DESK, slope(0, .86, .64, 47.5))                                      # and the slanted one before it
SCREEN = (0., .405, .54, .40)                                                  # on the upright face: middle, breadth, height
REDS = [(-.60, .50), (-.60, .355), (-.60, .21), (.60, .50), (.60, .355), (.60, .21)]


def control_panel():
    with inside(*DESK):
        prism([(.09, .02), (.09, .56), (.84, .62), (.86, .64), (1.08, .40), (1.80, .325), (1.80, .02)], -.98, .98, 'olive', bevel=.010)
        box((0, .045, .30), (.96, .045, .27), 'gun_dark', chamfer=.006)
        for x in (-.49, .49):                                                 # doors below, with slots
            with On((x, .46, .592), (1, 0, 0), (0, 1, .080)):
                pressed((0, 0), .90, .66, ((0, 0), (0, .008), (.005, .012), (.035, .012), (.042, .007)), 'olive', .015)
                for v in np.arange(-.22, -.06, .032):
                    box((0, v, .009), (.26, .005, .007), 'gun_dark', chamfer=.001)
                turned_shaft((.36 if x < 0 else -.36, .05), [(.018, .007), (.018, .022), (.012, .026)], 14, 'steel')
                screws(0, 0, .82, .58, base=.011)
                chips(22, (-.44, -.32), (.44, .32), .012, 'steel', .02)
        for i, x in enumerate((-.7, -.62, -.52, .55, .68)):                   # cables to the ceiling
            pipe([(x, 1.79, .12 + .03 * (i % 2)), (x, 2.12, .12 + .03 * (i % 2)), (x, 2.12 + .02 * i, .04), (x, 2.5, .04)], (.018, .013, .022, .016, .025)[i], 'rubber' if i % 2 else 'tin', 10, .07)
    with inside(*FACE):
        pressed((0, .36), 1.86, .66, ((0, 0), (0, .004), (.003, .006)), 'gun_dark', .012)
        chips(50, (-.92, .04), (.92, .68), .006, 'steel', .012)
        scratches(20, (-.9, .05), (.9, .67), .006, 'steel', .10)
        screws(0, .36, 1.80, .60, base=.006)
        screws(0, .36, .80, .60, base=.006)
        x, y, w, h = SCREEN
        o = lambda i, z, r=.05: np.c_[rounded(w + .13 - 2 * i, h + .13 - 2 * i, r, 5, (x, y)), np.full(24, z)]
        g = lambda i, z, r=.045: np.c_[rounded(w - 2 * i, h - 2 * i, r, 5, (x, y)), np.full(24, z)]
        loft([o(0, .004), o(0, .062), o(.006, .070), o(.012, .072)], 'gunmetal', False, False, crease=40)
        sheet([rounded(w + .106, h + .106, .045, 5, (x, y)), rounded(w, h, .045, 5, (x, y))], .066, .072, 'gunmetal')
        skin([g(0, .072), g(.012, .046), g(.022, .030)], 'gun_black', toward=(x, y, 5))
        # the cage: a hinged frame with welded rods
        z = .098
        q = lambda i: rounded(w + .085 - 2 * i, h + .085 - 2 * i, .03, 4, (x, y))
        tube(np.c_[q(0), np.full(20, z)], .0075, 'steel_rusty', 8, closed=True)
        for i in range(7):
            u = x - w / 2 + w * (i + .5) / 7
            tube([(u, y - h / 2 - .042, z + .004), (u, y + h / 2 + .042, z + .004)], .0036, 'steel_rusty', 7)
        for i in range(5):
            v = y - h / 2 + h * (i + .5) / 5
            tube([(x - w / 2 - .042, v, z - .003), (x + w / 2 + .042, v, z - .003)], .0036, 'steel_rusty', 7)
        for s in (-1, 1):
            for v in (-.15, .15):
                box((x + s * (w / 2 + .046), y + v, .084), (.014, .024, .016), 'steel', chamfer=.003)
                bolt((x + s * (w / 2 + .046), y + v), .006, .004, 'steel', 6, .100)
        for at in REDS:
            lamp_seat(at, .034)
        for (u, v), words in zip(REDS, ('FUEL', 'BILGE', 'STEAM', 'SCREW', 'RUDDER', 'FIRE')):
            label((u, v - .070), words, .010, 'ad_cream', 'ad_black', .085)
        for i, (u, t) in enumerate(((-.80, .32), (.80, .61))):
            gauge((u, .49), .078, t, 'gun_black', (.75, 1.))
            label((u, .375), ('PRESSURE', 'HEAT')[i], .011)
            gauge((u, .245), .062, .5 - .2 * i, 'gun_black')
            label((u, .148), ('VOLT', 'AMPERE')[i], .011)
        for i in range(9):                                                    # a row of switches under the screen
            u = -.36 + .09 * i
            toggle((u, .058), i not in (2, 5, 6), 1.1)
            pressed((u, .100), .048, .013, ((0, .005), (0, .0075)), 'ad_cream' if i % 4 else 'ad_red', .003, 1)
        label((-.74, .078), 'MAIN DRIVE', .013)
        label((.74, .078), 'NAVIGATION', .013)
    with inside(*KEYS):
        pressed((0, .162), 1.86, .27, ((0, 0), (0, .004), (.003, .006)), 'gun_grey', .010)
        chips(40, (-.92, .03), (.92, .29), .006, 'gun_dark', .012)
        with On((0, 0, .006)):
            for k, x in enumerate((-.62, -.45, .62)):
                knob((x, .20), .026 if k else .034, (-.6, .9, .3)[k])
                label((x, .145), ('GAIN', 'BRIGHT', 'COURSE')[k], .009)
            for r in range(4):                                                # keys to talk to the ship's computer
                for c in range(12):
                    kx, ky = -.215 + c * .0385 + r * .005, .245 - r * .038
                    loft([np.c_[rounded(.031 - 2 * i, .031 - 2 * i, .005, 2, (kx, ky)), np.full(12, z)] for i, z in ((0, .0), (.001, .012), (.005, .018))], 'paint_red' if (r, c) in ((0, 0), (3, 11)) else 'ad_cream' if c < 9 else 'lorry_grey', False, True, crease=35)
            loft([np.c_[rounded(.24 - 2 * i, .030 - 2 * i, .005, 2, (0, .090)), np.full(12, z)] for i, z in ((0, .0), (.001, .012), (.005, .018))], 'ad_cream', False, True, crease=35)
            for i in range(5):
                button((.36 + i * .048, .235), .013, ('ad_green', 'ad_yellow', 'paint_red', 'ad_white', 'gun_black')[i])
                button((.36 + i * .048, .185), .013, 'gun_black' if i % 2 else 'ad_white')
            for i in range(6):
                toggle((.77 + .026 * i, .215), i % 3 != 1)
                toggle((.77 + .026 * i, .150), i % 2 == 0)
            label((.835, .262), 'PUMPS 1-6', .010)
            label((-.80, .262), 'TIDEWATER', .013, 'ad_cream', 'ad_black')
            for i in range(3):
                x = -.88 + i * .085
                box((x, .17, .0), (.010, .055, .0035), 'gun_dark', chamfer=.001)
                box((x, .15 + .025 * i, .013), (.022, .011, .012), 'ad_red' if i == 1 else 'gun_black', chamfer=.004)


def screen_glass():
    x, y, w, h = SCREEN
    s = np.linspace(-1, 1, 17)
    p, uv = np.empty((17, 17, 3)), np.empty((17, 17, 2))
    for j, b in enumerate(s):
        for i, a in enumerate(s):
            k = 1 - .05 * (min(abs(a), abs(b)) ** 2) * max(abs(a), abs(b))
            p[j, i] = (x + a * k * (w - .02) / 2, y + b * k * (h - .02) / 2, .034 + .030 * (1 - .5 * (a * a + b * b)))
            uv[j, i] = ((a + 1) / 2, (b + 1) / 2)
    with inside(*FACE):
        net(p, uv, 'screen', toward=(x, y, 5), crease=80)


BENCH = (LEFT, On((.98, 0, 0)))
TOP = .92


def radio_bench():
    with inside(*BENCH):
        prism([(TOP - .045, .01), (TOP - .045, .62), (TOP, .62), (TOP, .01)], -.98, .98, 'wood', bevel=.006)
        with On((0, TOP, .31), (1, 0, 0), (0, 0, -1)):
            scratches(40, (-.95, -.28), (.95, .28), 0, 'gun_wood_dark', .22)
            for x, y, r in ((-.3, -.16, .05), (.62, -.05, .035)):
                sheet([polygon(28, r)[::1] + (x, y), polygon(28, r - .004) + (x, y)], 0, .0012, 'gun_wood_dark')
        for x in (-.93, .93):
            for w in (.08, .56):
                beam((x, .0, w), (x, TOP - .04, w), .05, .05, OLD, up=(1, 0, 0), kind='L')
        beam((-.93, .22, .56), (.93, .22, .56), .04, .04, OLD, up=(0, 0, 1), kind='L')
        beam((-.93, .22, .08), (.93, .22, .08), .04, .04, OLD, up=(0, 0, 1), kind='L')
        box((0, .245, .32), (.93, .008, .25), 'gun_wood_dark', chamfer=.003)
        for x, w, h, m in ((-.55, .26, .20, 'wood'), (.05, .20, .15, 'olive'), (.55, .22, .24, 'card')):
            box((x, .253 + h, .32), (w, h, .19), m, turned(y=x * 6), .008)
        # the radio
    with inside(*BENCH, On((-.42, TOP, .335), (1, 0, 0), (0, 1, 0))):
        w, h, d = .84, .46, .36
        for s in (-1, 1):
            for z in (-.12, .12):
                turned_foot = np.array([s * .34, .010, z])
                box(turned_foot, (.025, .010, .02), 'rubber', chamfer=.004)
        with On((0, .02 + h / 2, 0)):
            loft([np.c_[rounded(w - 2 * i, h - 2 * i, .03, 4), np.full(20, z)] for i, z in ((.012, -d / 2), (0, -d / 2 + .012), (0, d / 2 - .010), (.008, d / 2))], 'gun_grey', True, True, crease=40)
            for v in np.arange(-.10, .16, .032):                              # slots at its sides
                for s in (-1, 1):
                    box((s * w / 2, v, -.04), (.004, .006, .09), 'gun_black', chamfer=.001)
        with On((0, .02 + h / 2, d / 2)):
            pressed((0, 0), .80, .42, ((0, -.002), (0, .005), (.003, .008)), 'olive', .016)
            screws(0, 0, .76, .38, .007, .008)
            chips(34, (-.40, -.21), (.40, .21), .008, 'steel', .014)
            with On((0, 0, .008)):
                # the loudspeaker behind its slots
                a = np.linspace(0, 2 * np.pi, 36, endpoint=False)
                turned_shaft((-.245, .035), [(.128, 0), (.128, .006), (.118, .012), (.106, .012), (.104, .004)], 36, 'gun_black', end=False)
                put([*np.c_[-.245 + .105 * np.cos(a), .035 + .105 * np.sin(a), np.full(36, .0025)]], [tuple(range(36))], 'cloth_brown', toward=(-.245, .035, 9))
                for v in np.arange(-.084, .09, .021):
                    half = math.sqrt(.106 ** 2 - v * v)
                    box((-.245, .035 + v, .008), (half, .0045, .0035), 'gun_black', chamfer=.0015)
                # the dial: a lit half circle of numbers, its pointer and the great knob
                b = np.linspace(0, np.pi, 25)
                rim_ = np.r_[np.c_[.115 + .150 * np.cos(b), .02 + .150 * np.sin(b)], [(-.035, .0), (.265, .0)]]
                hole_ = np.r_[np.c_[.115 + .138 * np.cos(b), .02 + .138 * np.sin(b)], [(-.023, .010), (.253, .010)]]
                sheet([rim_, hole_], 0, .010, 'gun_black')
                put([(*q, .002) for q in hole_], [tuple(range(len(hole_)))], 'ad_cream', toward=(.1, .05, 9))
                for i in range(37):
                    t = math.radians(8 + 164 * i / 36)
                    way = np.array([math.cos(t), math.sin(t)])
                    side_ = np.array([-way[1], way[0]]) * (.0011 if i % 6 else .0020)
                    p, q = way * (.112 if i % 6 else .104), way * .124
                    put([(.115 + c[0], .02 + c[1], .0032) for c in (p - side_, p + side_, q + side_, q - side_)], [(0, 1, 2, 3)], 'ad_black', toward=(.1, .05, 9))
                    if i % 6 == 0:
                        written(str(4 + 2 * (6 - i // 6)), (.115 + way[0] * .090, .02 + way[1] * .090 - .005), .012, .0032, 'ad_black')
                t = math.radians(118)
                tube([(.115, .02, .006), (.115 + .118 * math.cos(t), .02 + .118 * math.sin(t), .006)], .0012, 'ad_red', 5)
                knob((.115, -.030), .042, -.5, .036)
                knob((-.02, -.145), .021, .8)
                knob((.055, -.145), .021, -1.2)
                knob((.13, -.145), .021, .1)
                for i, words in enumerate(('BAND', 'TONE', 'POWER')):
                    label((-.02 + .075 * i, -.182), words, .0085)
                gauge((.325, .135), .040, .42, 'gun_black', (.8, 1), 6)
                for i in range(3):
                    toggle((.29 + i * .034, .035), i != 1)
                button((.325, -.03), .012, 'ad_red')
                for u in (-.335, -.285):                                      # plugs for the handset
                    turned_shaft((u, -.145), [(.014, 0), (.014, .005), (.008, .006), (.008, .020), (.006, .022)], 14, 'gun_chrome')
                label((-.245, -.182), 'SHIP TO SHORE', .011, 'ad_cream', 'ad_black')
        # a handle on top, a wire to the ceiling
        pipe([(-.12, .48, 0), (-.12, .525, 0), (.12, .525, 0), (.12, .48, 0)], .007, 'steel', 8, .03)
        pipe([(.34, .47, -.12), (.34, .62, -.14), (.36, .95, -.29), (.36, 1.55, -.29)], .006, 'rubber', 7, .12)
        # the handset lies before it, on its coiled cord
        with On((.30, .0, .265), (1, 0, .35), (.35, 0, -1)):
            tube(curve([(-.085, 0, .022), (-.05, 0, .044), (.05, 0, .044), (.085, 0, .022)], .02), .013, 'gun_plastic', 12)
            for s in (-1, 1):
                turned_shaft((s * .088, 0), [(.026, .004), (.030, .008), (.030, .018), (.020, .030)], 20, 'gun_plastic', start=True)
        t = np.linspace(0, 1, 260)
        path = curve([(.21, .010, .30), (.08, .010, .285), (-.06, .010, .30), (-.20, .012, .27), (-.33, .05, .235), (-.31, .098, .206)], .01)
        path = np.stack([np.interp(t, np.linspace(0, 1, len(path)), path[:, k]) for k in range(3)], 1)
        turn_ = t * 2 * np.pi * 42
        tube(path + np.c_[np.zeros(260), .009 * np.cos(turn_) + .004, .009 * np.sin(turn_)], .0022, 'rubber', 5)
    tools()


def tools():
    """Before and beside the radio: what somebody mended it with."""
    lie = lambda x, y, turn: On((x, TOP, y), (math.cos(math.radians(turn)), 0, math.sin(math.radians(turn))), (math.sin(math.radians(turn)), 0, -math.cos(math.radians(turn))))
    with inside(*BENCH, lie(.34, .40, 24)):                                   # a spanner
        head = lambda x, s, r: [(x + s * r * math.cos(a), r * math.sin(a)) for a in np.radians(np.linspace(38, 322, 18))] + [(x - s * r * .10, -r * .44), (x - s * r * .10, r * .44)]
        shape = np.array([(q[0], q[1]) for q in head(.125, 1, .026)])
        sheet([shape if polygon_area(shape) > 0 else shape[::-1]], .002, .012, 'gun_chrome')
        shape = np.array(head(-.125, -1, .022))
        sheet([shape if polygon_area(shape) > 0 else shape[::-1]], .002, .012, 'gun_chrome')
        box((0, 0, .007), (.110, .0095, .0045), 'gun_chrome', chamfer=.002)
    for x, y, turn, m, long in ((.52, .50, 8, 'paint_red', .13), (.50, .455, -7, 'gun_wood_gold', .10)):
        with inside(*BENCH, lie(x, y, turn)):                                 # screwdrivers
            along_ = [(.015, -.10), (.0165, -.095), (.0165, -.03), (.011, -.015), (.014, -.004), (.010, .0)]
            tube([(q, 0, .016) for _, q in along_], [r for r, _ in along_], m, 10)
            tube([(0, 0, .016), (long, 0, .010)], .0035, 'gun_chrome', 8)
            box((long + .004, 0, .010), (.008, .0045, .0012), 'gun_chrome', chamfer=.0005)
    with inside(*BENCH, lie(.78, .46, 62)):                                   # a hammer
        tube([(-.15, 0, .016), (-.06, 0, .017), (.12, 0, .017), (.15, 0, .017)], [.013, .0145, .010, .010], 'gun_wood', 12)
        tube([(.145, -.050, .019), (.145, -.040, .019), (.145, -.022, .019), (.145, .02, .019), (.145, .062, .019)], [.015, .0165, .011, .012, .004], 'gun_dark', 14)
    with inside(*BENCH, lie(.70, .22, -20)):                                  # pliers
        for s in (-1, 1):
            tube(curve([(-.095, s * .020, .010), (-.05, s * .021, .010), (0, -s * .002, .010), (.045, -s * .006, .010)], .015), [.0075] * len(curve([(-.095, s * .020, .010), (-.05, s * .021, .010), (0, -s * .002, .010), (.045, -s * .006, .010)], .015)), 'gun_red', 9)
            box((.055, s * .005, .010), (.026, .005, .007), 'gun_dark', turned(z=-s * 5), .002)
        turned_shaft((0, 0), [(.012, .002), (.012, .019), (.008, .021)], 14, 'steel', start=True)
    with inside(*BENCH):
        with On((.26, TOP, .20), (1, 0, 0), (0, 0, -1)):                      # a coil of wire, a tin of screws, two radio valves
            for i in range(5):
                a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
                r = .052 + .004 * math.sin(i * 2.1)
                tube(np.c_[r * np.cos(a) + .003 * math.sin(i), r * np.sin(a) + .003 * math.cos(i * 1.7), .005 + .0075 * i + .003 * np.sin(a * 2 + i)], .0042, 'copper_bright', 7, closed=True)
        with On((.50, TOP, .15), (1, 0, 0), (0, 0, -1)):
            turned_shaft((0, 0), [(.045, 0), (.045, .052), (.047, .054), (.047, .057), (.043, .057), (.043, .030)], 28, 'gun_gold')
            for i in range(16):
                a, r = CHANCE.uniform(0, 6.28), .034 * math.sqrt(CHANCE.uniform(0, 1))
                b = CHANCE.uniform(0, 6.28)
                tube([(r * math.cos(a), r * math.sin(a), .034), (r * math.cos(a) + .012 * math.cos(b), r * math.sin(a) + .012 * math.sin(b), .040)], .003, 'steel', 6)
        for x, z in ((.90, .30), (.86, .36)):
            with On((x, TOP, z), (1, 0, 0), (0, 0, -1)):
                turned_shaft((0, 0), [(.016, 0), (.016, .018), (.0145, .020)], 16, 'gun_black')
                turned_shaft((0, 0), [(.0145, .019), (.0165, .030), (.0165, .058), (.010, .068), (.002, .073)], 18, 'glass_dark', crease=80)


def polygon_area(p):
    x, y = p[:, 0], p[:, 1]
    return float((x * np.roll(y, -1) - np.roll(x, -1) * y).sum() / 2)


# ---------------------------------------------------------------------------------------------------------------------
# On the right: the red desk.
# ---------------------------------------------------------------------------------------------------------------------

RED = (RIGHT, On((.95, 0, 0)))
LEAN = (*RED, slope(0, .80, .74, 68.))                                        # its top, leaning a little; up is away from who sits there
HATCH = (.36, .275, .36, .28)                                                 # on the top: middle, breadth, height
STEEP = .52                                                                   # how deep the top is


def red_desk():
    a = math.radians(68.)
    back = (.80 + STEEP * math.cos(a), .74 - STEEP * math.sin(a))
    x, y, w, h = HATCH
    with inside(*RED):
        prism([(.09, .02), (.09, .60), (.74, .70), (.80, .74), back, (1.30, back[1] - .035), (1.30, .02)], -.86, .86, 'gun_red', without=(3,), bevel=.010)
        box((0, .045, .31), (.84, .045, .27), 'gun_dark', chamfer=.006)
        for s in (-1, 1):
            with On((s * .43, .44, .642), (1, 0, 0), (0, 1, .154)):
                pressed((0, 0), .76, .52, ((0, 0), (0, .010), (.005, .014), (.030, .014), (.037, .009)), 'gun_red', .015)
                screws(0, 0, .69, .45, base=.013)
                pipe([(-.08, .12, .012), (-.08, .12, .045), (.08, .12, .045), (.08, .12, .012)], .006, 'gun_chrome', 8, .02)
                chips(26, (-.37, -.25), (.37, .25), .014, 'steel', .02)
        with On((0, 1.265, back[1] - .02), (1, 0, 0), (0, 1, -.35)):           # the rail behind the top, with its lamps' names
            label((-.52, -.02), 'ENGINE ROOM', .017, 'ad_cream', 'ad_black')
            label((.36, -.02), 'DANGER', .020, 'ad_yellow', 'ad_black')
    with inside(*LEAN):
        m = STEEP / 2
        hole_ = rounded(w - .03, h - .03, .012, 3, (x, y))
        sheet([rounded(1.708, STEEP - .012, .006, 2, (0, m)), hole_], -.012, 0, 'gun_red')
        well = lambda i, z: np.c_[rounded(w - .03 - 2 * i, h - .03 - 2 * i, .012, 3, (x, y)), np.full(16, z)]
        skin([well(0, 0), well(.004, -.095)], 'gun_dark', toward=(x, y, 0), crease=30)
        with On((x, y, -.095)):                                               # under the hatch: what must not be pressed
            pressed((0, 0), w - .03, h - .03, ((0, -.002), (0, .001)), 'paint_yellow', .012)
            turned_shaft((-.055, 0), [(.062, .001), (.062, .010), (.050, .016), (.030, .016), (.030, .030)], 28, 'gun_dark')
            turned_shaft((-.055, 0), [(.030, .020), (.046, .032), (.047, .044), (.036, .052), (.015, .055)], 28, 'gun_red', crease=60)
            knob((.085, .035), .022, .7)
            label((.085, -.040), 'ARMED', .012, 'ad_cream', 'ad_red')
        chips(60, (-.84, .02), (.84, STEEP - .02), 0, 'steel', .016)
        scratches(26, (-.84, .02), (.12, STEEP - .02), 0, 'steel', .14)
        for u, v, r, t, words in ((-.66, .36, .092, .30, 'REVOLUTIONS'), (-.40, .36, .092, .66, 'STEAM'), (-.14, .37, .070, .48, 'OIL'), (-.70, .135, .056, .15, 'FUEL'), (-.53, .135, .056, .80, 'WATER')):
            gauge((u, v), r, t, 'gun_chrome' if r > .08 else 'gun_black', (.78, 1.) if r > .06 else None)
            label((u, v - r * 1.2 - .021), words, .0125)
        for i in range(5):
            toggle((-.36 + i * .045, .155), i not in (1, 4), 1.25)
        for i in range(4):
            button((-.35 + i * .058, .085), .017, ('ad_green', 'ad_white', 'ad_yellow', 'gun_black')[i])
        for s in (-1, 1):                                                     # the hatch's hinge
            tube([(x + s * .12 - .04, y + h / 2 + .006, .012), (x + s * .12 + .04, y + h / 2 + .006, .012)], .009, 'steel', 12)
            box((x + s * .12, y + h / 2 + .024, .003), (.038, .016, .003), 'steel', chamfer=.001)
        for u in (.70, .78):
            knob((u, .40), .024, u * 5)
        label((.74, .345), 'BALLAST', .012)


HINGE = (*LEAN, On((HATCH[0], HATCH[1] + HATCH[3] / 2 + .006, .012)))


def hatch():
    """The striped lid, drawn from its hinge."""
    x, y, w, h = HATCH
    with inside(*HINGE):
        with On((0, -h / 2 - .006, -.011)):
            loft([np.c_[rounded(w - 2 * i, h - 2 * i, .014, 3), np.full(16, z)] for i, z in ((.001, .0), (0, .002), (0, .010), (.003, .013))], 'paint_yellow', True, True, crease=35)
            for k in range(-5, 6):                                            # stripes, cut off at the rim
                s = k * .076
                band = [(s - .019 - h, -h), (s + .019 - h, -h), (s + .019 + h, h), (s - .019 + h, h)]
                piece = clip(band, w / 2 - .005, h / 2 - .005)
                if len(piece) > 2:
                    put([(*q, .0137) for q in piece], [tuple(range(len(piece)))], 'ad_black', toward=(0, 0, 9))
            pipe([(-.05, -h / 2 + .035, .012), (-.05, -h / 2 + .035, .034), (.05, -h / 2 + .035, .034), (.05, -h / 2 + .035, .012)], .0055, 'gun_chrome', 8, .016)
            chips(26, (-w / 2, -h / 2), (w / 2, h / 2), .0135, 'steel', .013)
            for s in (-1, 1):
                box((s * .12, h / 2 - .012, .0145), (.036, .014, .002), 'steel', chamfer=.0008)


def clip(loop, half_wide, half_high):
    """A flat piece cut down to a rectangle about the middle."""
    p = [np.array(q, float) for q in loop]
    for axis, limit, sign in ((0, half_wide, 1), (0, half_wide, -1), (1, half_high, 1), (1, half_high, -1)):
        out = []
        for a, b in zip(p, p[1:] + p[:1]):
            da, db = limit - sign * a[axis], limit - sign * b[axis]
            if da >= 0:
                out.append(a)
            if da * db < 0:
                out.append(a + (b - a) * da / (da - db))
        p = out
        if not p:
            break
    return p


MUG = (*RED, On((-.62, 1.302, .115), (1, 0, .3), (.3, 0, -1)))


def mug():
    with inside(*MUG):
        turned_shaft((0, 0), [(.034, .0), (.038, .003), (.041, .012), (.0415, .088), (.0405, .092), (.0385, .092), (.037, .088), (.0365, .060)], 32, 'porcelain', crease=50, start=True, end=False)
        turned_shaft((0, 0), [(.0372, .068), (.02, .0683), (.001, .0683)], 32, 'gun_wood_dark', crease=60)
        tube(curve([(.039, 0, .074), (.060, 0, .076), (.071, 0, .056), (.064, 0, .032), (.039, 0, .024)], .008), .0052, 'porcelain', 10)
        with On((0, -.0417, .048), (1, 0, 0), (0, 0, 1)):
            put([(.012 * math.cos(a), .012 * math.sin(a), .0009 - (.012 * math.cos(a)) ** 2 * 12) for a in np.linspace(0, 2 * np.pi, 16, endpoint=False)], [tuple(range(16))], 'ad_red', toward=(0, 0, 9))


# ---------------------------------------------------------------------------------------------------------------------
# In the middle: the wheel and the speed lever; before them the windows' bench, the blinds and the beam.
# ---------------------------------------------------------------------------------------------------------------------

HELM = np.array([0., -1.20, 1.10])
SPEED = np.array([.98, -1.24, 1.16])


def helm_stand():
    x, y, z = HELM
    with On((x, y - .26, 0), (-1, 0, 0), (0, 0, 1)):                           # out is towards who steers
        sections = [(.62, .44, .0), (.62, .44, .05), (.50, .34, .10), (.40, .28, .20), (.36, .26, .70), (.44, .32, .84), (.46, .34, .92), (.46, .34, 1.18), (.42, .30, 1.26), (.30, .20, 1.30)]
        rings = [np.array([(u, h, w) for u, w in rounded(a, b, min(a, b) * .28, 4)]) for a, b, h in sections]
        loft(rings, GREEN, False, True, crease=35)
        for a, b in ((-.26, -.17), (.26, -.17), (.26, .17), (-.26, .17)):
            with On((a, .05, b), (1, 0, 0), (0, 0, -1)):
                bolt((0, 0), .016, .014, 'steel', 6)
        chips(30, (-.17, .2), (.17, .8), .134, 'steel', .02)
        with On((0, 1.03, .17)):
            turned_shaft((0, .07), [(.075, -.01), (.075, .03), (.055, .040), (.036, .040), (.036, .20)], 24, 'brass_dark')     # where the axle comes out
        with On((0, 1.30, 0), (1, 0, 0), (0, .35, -1)):                       # the compass on top
            turned_shaft((0, 0), [(.13, -.03), (.13, .035), (.120, .046), (.104, .048), (.100, .036)], 36, 'brass_dark', end=False)
            a = np.linspace(0, 2 * np.pi, 36, endpoint=False)
            put([*np.c_[.101 * np.cos(a), .101 * np.sin(a), np.full(36, .036)]], [tuple(range(36))], 'ad_black', toward=(0, 0, 9))
            for i in range(36):
                t = a[i]
                way, side_ = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)]) * (.0012 if i % 9 else .003)
                p, q = way * (.084 if i % 3 else .076), way * .095
                put([(*c, .0368) for c in (p - side_, p + side_, q + side_, q - side_)], [(0, 1, 2, 3)], 'ad_cream', toward=(0, 0, 9))
            for s, m in ((1, 'ad_red'), (-1, 'ad_white')):
                put([(-.012, 0, .038), (.012, 0, .038), (0, s * .070, .038)], [(0, 1, 2)], m, toward=(0, 0, 9))


def wheel_():
    """Eight turned spokes, a rim of joined wood with a brass ring let in, a brass hub: lying before the axle, out towards who steers."""
    x, y, z = HELM
    with On((x, y, z), (-1, 0, 0), (0, 0, 1)):
        r0, r1, half = .345, .425, .024
        sec = [(r0, -half + .008), (r0 + .008, -half), (r1 - .008, -half), (r1, -half + .008), (r1, half - .008), (r1 - .008, half), (r1 - .020, half), (r1 - .022, half - .003), (r0 + .022, half - .003), (r0 + .020, half), (r0 + .008, half), (r0, half - .008)]
        n = 72
        a = np.linspace(0, 2 * np.pi, n, endpoint=False)
        loops = np.array([[(r * math.cos(t), r * math.sin(t), w) for r, w in sec] for t in a])
        m = len(sec)
        put(loops.reshape(-1, 3), [(i * m + j, i * m + (j + 1) % m, ((i + 1) % n) * m + (j + 1) % m, ((i + 1) % n) * m + j) for i in range(n) for j in range(m)], 'gun_wood', crease=28)
        for w in (half - .0025, -half - .0006):                               # brass
            q = [np.c_[r * np.cos(a), r * np.sin(a), np.full(n, w)] for r in (r0 + .0225, r1 - .0225)]
            skin(q, 'brass_dark', toward=(0, 0, 9 * np.sign(w)))
        for k in range(8):
            t = math.pi * k / 4 + .13
            way = np.array([math.cos(t), math.sin(t), 0])
            shape = [(.060, .013), (.075, .013), (.085, .020), (.100, .014), (.135, .015), (.200, .0225), (.255, .015), (.290, .013), (.305, .019), (.318, .013), (.345, .017)]
            tube([way * q for q, _ in shape], [r for _, r in shape], 'gun_wood', 14)
            shape = [(.424, .0165), (.434, .012), (.446, .013), (.470, .0195), (.510, .0205), (.550, .0155), (.572, .0135), (.584, .010), (.590, .004)]
            tube([way * q for q, _ in shape], [r for _, r in shape], 'gun_wood' if k != 2 else 'rope', 14)
            for w in (half - .0025,):
                bolt((way[0] * .385, way[1] * .385), .0065, .003, 'brass_dark', 10, w)
        for i in range(9):                                                    # cord bound round the spoke that stands up when she runs straight
            t = math.pi / 2 + .13
            q = .452 + i * .0125
            ring_on(np.array([math.cos(t), math.sin(t), 0]) * q, (math.cos(t), math.sin(t), 0), .010, .0225, .0118, 'rope', 14)
        turned_shaft((0, 0), [(.078, -.030), (.082, -.026), (.082, .026), (.078, .030), (.060, .032), (.052, .040), (.034, .044), (.030, .056), (.018, .064), (.002, .066)], 32, 'brass_dark', start=True, crease=35)
        for k in range(8):
            t = math.pi * k / 4 + .13 + math.pi / 8
            bolt((.068 * math.cos(t), .068 * math.sin(t)), .006, .004, 'steel', 6, .031)


ORDERS = ('FULL', 'HALF', 'SLOW', 'STOP', 'SLOW', 'HALF', 'FULL')


def telegraph():
    """The column with the orders for the engine; the lever that is laid over them is a node of its own."""
    x, y, z = SPEED
    turned_shaft((x, y), [(.19, 0), (.19, .025), (.175, .040), (.12, .055), (.085, .085), (.070, .14), (.060, .30), (.058, .74), (.072, .80), (.090, .83), (.090, .86), (.066, .885), (.062, z - .16)], 36, 'brass_dark', crease=40)
    for k in range(6):
        t = math.pi * k / 3
        with On((x + .15 * math.cos(t), y + .15 * math.sin(t), .044), **FLOOR):
            bolt((0, 0), .011, .010, 'steel', 6)
    with On((x, y - .075, z), (-1, 0, 0), (0, 0, 1)):
        turned_shaft((0, 0), [(.150, 0), (.172, .006), (.178, .018), (.178, .132), (.172, .144), (.156, .150), (.152, .143)], 48, 'brass_dark', start=True, end=False, crease=35)
        a = np.linspace(0, 2 * np.pi, 48, endpoint=False)
        put([*np.c_[.153 * np.cos(a), .153 * np.sin(a), np.full(48, .1432)]], [tuple(range(48))], 'ad_cream', toward=(0, 0, 9))
        with On((0, 0, .1432)):
            for i, words in enumerate(ORDERS):
                t = math.radians(90 + 120 - 40 * i)
                m = np.radians(np.linspace(90 + 120 - 40 * i - 19.2, 90 + 120 - 40 * i + 19.2, 9))
                skin([np.c_[r * np.cos(m), r * np.sin(m), np.full(9, .0008)] for r in (.082, .148)], ('ad_red' if i == 3 else 'ad_green' if i < 3 else 'ad_black') if i % 2 or i == 3 else 'ad_white', toward=(0, 0, 9), around=False)
                with On((.115 * math.cos(t), .115 * math.sin(t), .0008), (math.sin(t), -math.cos(t), 0), (math.cos(t), math.sin(t), 0)):
                    written(words, (0, -.0065), .0175, .0008, 'ad_cream' if i % 2 or i == 3 else 'ad_black')
            written('ASTERN', (.040, -.060), .013, .0008, 'ad_black')
            written('AHEAD', (-.040, -.060), .013, .0008, 'ad_black')
            turned_shaft((0, 0), [(.030, 0), (.030, .008), (.022, .014), (.022, .022)], 24, 'brass_dark')
    pipe([(x - .02, y - .05, .02), (x - .02, y - .30, .03), (x - .30, y - .50, .03), (x - .30, FRONT + .1, .03)], .016, 'rubber', 9, .1)


def lever():
    """A two-armed handle that rides over the drum, its wooden grip above; it is drawn upright, on STOP, and turns about the drum's middle."""
    x, y, z = SPEED
    with On((x, y, z), (-1, 0, 0), (0, 0, 1)):
        for w in (-.086, .096):
            tube([(0, -.030, w), (0, 0, w), (0, .12, w), (0, .200, w), (0, .232, w)], [.012, .019, .012, .011, .013], 'brass_dark', 12)
            turned_shaft((0, 0), [(.030, w - .010), (.032, w - .006), (.032, w + .006), (.030, w + .010), (.016, w + .013)], 24, 'brass_dark', start=True)
        shape = [(-.105, .012), (-.098, .017), (-.085, .017), (-.080, .013), (-.060, .0175), (-.010, .0205), (.040, .0205), (.078, .0165), (.090, .013), (.095, .017), (.108, .017), (.115, .012)]
        tube([(0, .240, w) for w, _ in shape], [r for _, r in shape], 'gun_wood_red', 18)
        tube([(0, .02, .105), (0, .11, .105), (0, .142, .102)], [.006, .005, .0015], 'paint_red', 8)                             # the pointer


def bench_ahead():
    """Under the windows: a low shelf with lockers, and on it what a watch leaves lying."""
    with AHEAD:
        for a, b in ((-4.9, -1.5), (-1.5, 1.5), (1.5, 4.9)):
            prism([(.08, .01), (.08, .32), (.90, .32), (.90, .01)], a + .004, b - .004, GREEN, bevel=.006)
            n = max(2, int(round((b - a) / .85)))
            for i in range(n):
                u = a + (b - a) * (i + .5) / n
                with On((u, .47, .32)):
                    pressed((0, 0), (b - a) / n - .05, .72, ((0, 0), (0, .008), (.005, .012), (.035, .012), (.042, .006)), GREEN, .014)
                    turned_shaft(((b - a) / n / 2 - .09, .1), [(.013, .008), (.010, .020), (.018, .032), (.018, .040), (.012, .046)], 14, 'brass_dark')
                    chips(14, (-.38, -.36), (.38, .36), .012, 'steel', .022)
        box((0, .915, .185), (4.94, .018, .205), 'wood_dark', chamfer=.007)
        box((0, .945, .383), (4.94, .022, .008), 'brass_dark', chamfer=.003)
        with On((2.55, .934, .21), (1, 0, .2), (.2, 0, -1)):                  # field glasses
            for s in (-1, 1):
                tube([(s * .034, -.075, .036), (s * .034, -.060, .036), (s * .036, -.058, .036), (s * .036, .0, .036), (s * .036, .06, .036), (s * .036, .085, .036)], [.018, .018, .013, .020, .027, .028], 'gun_black', 20)
            box((0, 0, .040), (.022, .030, .009), 'gun_dark', chamfer=.004)
        with On((-2.05, .934, .20), (1, 0, -.25), (-.25, 0, -1)):             # the log, and a pencil
            box((0, 0, .013), (.12, .16, .013), 'gun_leather', chamfer=.004)
            box((.003, 0, .029), (.114, .153, .003), 'ad_cream', chamfer=.001)
            for i in range(9):
                tube([(-.095, .12 - i * .028, .0325), (.095 - .05 * (i % 3), .12 - i * .028, .0325)], .0009, 'ad_blue', 3)
            tube([(-.05, -.05, .037), (.055, .02, .037), (.068, .029, .037)], [.0036, .0036, .0006], 'ad_yellow', 6)
        with On((-3.4, .934, .19), (1, 0, 0), (0, 0, -1)):                    # a tin and a bottle
            turned_shaft((0, 0), [(.048, 0), (.05, .004), (.05, .126), (.048, .130), (.040, .130)], 28, 'gun_tan')
            turned_shaft((.17, .03), [(.034, 0), (.037, .004), (.037, .14), (.030, .165), (.014, .19), (.0135, .235), (.016, .237), (.016, .250), (.012, .251)], 24, 'glass_dark', crease=50)


def blind(x, seed, drawn=1., tilt=24.):
    """Old slats on their cords: most of them hang level, a few have slipped."""
    pick = np.random.default_rng(seed)
    with AHEAD:
        box((x, HEAD + .045, .060), (.52, .022, .028), 'ivory_metal', chamfer=.004)
        top, long = HEAD + .015, (HEAD - SILL + .02) * drawn
        n = 24
        lost = set(pick.choice(np.arange(3, n), 2, replace=False)) if seed % 3 == 1 else set()
        slipped = pick.integers(6, n) if seed % 2 else -9
        for i in range(n):
            if i in lost:
                continue
            v = top - long * (i + .7) / (n + .6)
            t = math.radians(tilt + pick.normal(0, 3.5))
            drop = [pick.normal(0, .0012), pick.normal(0, .0012)]
            if i == slipped:
                drop[pick.integers(2)] -= .034
            c, s = math.cos(t), math.sin(t)
            us = np.linspace(-.488, .488, 7)
            sag = lambda u: .0025 * math.sin(3 * u + i) + (drop[0] * (.5 - u) + drop[1] * (.5 + u))
            rows = []
            for q, lift, skin_ in ((-.0225, 0, 1), (-.011, .0032, 1), (0, .0043, 1), (.011, .0032, 1), (.0225, 0, 1), (.011, .0024, 0), (0, .0035, 0), (-.011, .0024, 0)):
                rows.append([(x + u, v + sag(u) - q * s + lift * c, .060 + q * c + lift * s) for u in us])
            rows = np.array(rows)
            loft(rows.transpose(1, 0, 2), 'ivory_metal', True, True, crease=50)
        low = top - long
        box((x, low, .060), (.49, .009, .018), 'ivory_metal', chamfer=.003)
        for u in (-.33, .33):
            for w in (.036, .084):
                tube([(x + u, HEAD + .03, w), (x + u, low, w)], .0011, 'ad_cream', 4)
        tube([(x + .46, HEAD + .03, .092), (x + .462, HEAD - .30, .094), (x + .458, HEAD - .62, .093)], .0016, 'ad_cream', 5)
        turned = [(.004, -.66), (.007, -.655), (.004, -.62)]
        tube([(x + .458, HEAD + q, .093) for _, q in turned], [r for r, _ in turned], 'wood', 8)


BEAM = np.array([-.70, -2.30, 1.86])                                          # where the doll sits: the back edge of the beam, on top


def doll_beam():
    """An iron angle under the ceiling, before the windows, to hold on to in a heavy sea."""
    x, y, z = BEAM
    t = .008
    long = 1.32
    sec = [(y - .0, z), (y + .066, z), (y + .070, z - .004), (y + .070, z - .060), (y + .062, z - .060), (y + .062, z - t), (y - .0, z - t)]
    loft([[(u, a, b) for a, b in sec] for u in (x - long, x - long / 2, x, x + long / 2, x + long)], 'steel_rusty', True, True, crease=20)
    for u in (x - long + .06, x + long - .06):
        beam((u, y + .034, z), (u, y + .034, HIGH - .02), .05, .05, 'steel_rusty', up=(1, 0, 0), kind='L')
        with On((u, y + .072, z - .030), (-1, 0, 0), (0, 0, 1)):
            bolt((0, .0), .010, .008, 'steel')
            bolt((.03, .0), .010, .008, 'steel')
    with On((x, y + .0705, z - .03), (-1, 0, 0), (0, 0, 1)):
        chips(70, (-long, -.029), (long, .029), .0, 'steel', .0045)
    # things that hang from it
    with On((x + .95, y + .085, z - .03), (-1, 0, 0), (0, 0, 1)):
        tube(curve([(.0, .03, .0), (-.02, -.02, .012), (0, -.09, .006), (.02, -.02, .012), (.0, .03, .0)], .01), .0014, 'gun_leather', 5)
        turned_shaft((0, -.10), [(.018, -.002), (.018, .003), (.012, .005)], 16, 'brass_dark', start=True)


def yarn(rings, material, lids=(True, True), stitch=.0062):
    """A stuffed knitted shape through rings of (middle, half breadth, half depth); rows of stitches lie across its length."""
    sides = 20
    path = np.array([q[0] for q in rings], float)
    along_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1) + np.abs(np.diff([q[1] for q in rings])) * .7)]
    widest = max(q[1] + q[2] for q in rings) / 2
    turns = max(1, round(2 * np.pi * widest / stitch)) / 16
    p, uv = np.empty((len(rings), sides + 1, 3)), np.empty((len(rings), sides + 1, 2))
    for i, (c, a, b) in enumerate(rings):
        way = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]
        way /= np.linalg.norm(way)
        u = np.cross((0, 1., 0) if abs(way[1]) < .8 else (0, 0, 1.), way)
        u /= np.linalg.norm(u)
        w = np.cross(way, u)
        for k in range(sides + 1):
            t = 2 * np.pi * k / sides
            p[i, k] = c + u * a * math.cos(t) + w * b * math.sin(t)
            uv[i, k] = (turns * k / sides, along_[i] / (.0052 * 16))
    n, m = p.shape[:2]
    f = [(i * m + k, i * m + k + 1, (i + 1) * m + k + 1, (i + 1) * m + k) for i in range(n - 1) for k in range(m - 1)]
    if signed(p, f) < 0:
        f = [q[::-1] for q in f]
    textured(p.reshape(-1, 3), f, material, uv.reshape(-1, 2), 80)


def signed(p, f):
    q = p.reshape(-1, 3)
    return sum(float(np.dot(q[a], np.cross(q[b], q[c])) + np.dot(q[a], np.cross(q[c], q[d]))) for a, b, c, d in f)


def ball(c, r, material, squash=(1, 1, 1), steps=11):
    ts = np.linspace(.04, np.pi - .04, steps)
    yarn([(np.asarray(c) + (0, 0, -r * squash[2] * math.cos(t)), r * squash[0] * math.sin(t), r * squash[1] * math.sin(t)) for t in ts], material)


SEAT = BEAM + (0, .004, .002)


def doll():
    """Looks into the room. Trunk, arms and head, drawn from the seat upward; it falls over backward about the beam's back edge."""
    with On(SEAT, (1, 0, 0), (0, 1, 0)):
        yarn([((0, 0, .006), .012, .010), ((0, 0, .008), .030, .024), ((0, 0, .020), .038, .031), ((0, 0, .045), .038, .031), ((0, 0, .075), .034, .028), ((0, .001, .098), .029, .023), ((0, .001, .110), .018, .016), ((0, .002, .118), .014, .013)], 'knit_red')
        ball((0, .004, .158), .046, 'knit_skin', (1., .94, 1.))
        ball((0, .050, .152), .0085, 'knit_skin', (1, 1, 1), 7)
        for s in (-1, 1):
            arm_ = [((s * .026, 0, .097), .012, .011), ((s * .040, .004, .088), .0135, .013), ((s * .054, .012, .064), .0125, .012), ((s * .056, .026, .042), .012, .0115), ((s * .050, .040, .030), .0118, .011)]
            yarn(arm_, 'knit_red')
            yarn([((s * .0505, .039, .0305), .011, .0105), ((s * .047, .047, .026), .0125, .011), ((s * .044, .054, .022), .010, .009), ((s * .0425, .058, .020), .003, .003)], 'knit_skin')
            with On((s * .0165, .0455, .164), (1, 0, 0), (0, .16, 1)):         # eyes: two buttons that never matched
                with On((0, 0, 0), (-1, 0, 0), (0, 1, 0)):
                    r = .0082 if s > 0 else .0070
                    turned_shaft((0, 0), [(r, 0), (r, .0022), (r * .84, .0032), (r * .66, .0024)], 18, 'gun_black' if s > 0 else 'gun_wood_dark')
                    for k in range(2):
                        q = r * .3
                        tube([(-q, -q if k else q, .0030), (q, q if k else -q, .0030)], .0007, 'ad_cream', 5)
        smile = curve([(-.017, .0462, .1385), (-.009, .0497, .1330), (0, .0506, .1315), (.010, .0494, .1335), (.018, .0455, .1400)], .004)
        tube(smile, .0013, 'gun_red', 5)
        for q in smile[1:-1:2]:
            tube([q + (0, .0008, -.0035), q + (0, .0012, .0035)], .0009, 'gun_red', 5)
        # hair: strands of brown wool, laid from the crown, two plaits that swing
        pick = np.random.default_rng(4)
        for i in range(104):                                                  # down to the nape behind, for it hangs with its back to us
            a = np.pi - .30 + (np.pi + .60) * (i + pick.uniform(-.3, .3)) / 103
            behind = np.clip(-math.sin(a), 0, 1)
            reach = 1.30 + 1.02 * behind ** .6 + pick.uniform(-.10, .06)
            pts = []
            for t in np.linspace(.04, reach, 8):
                r = .0485 + .0015 * pick.uniform(-1, 1)
                pts.append((r * math.sin(t) * math.cos(a), .004 + r * .95 * math.sin(t) * math.sin(a), .158 + r * math.cos(t)))
            tube(curve(pts, .012), .0026, 'gun_wood_dark', 5)
        for i in range(15):                                                   # a fringe over the brow
            u = (i - 7) / 7
            pts = [(.040 * u * math.sin(t) * 1.05, .004 + .0465 * math.sin(t) * math.sqrt(max(0, 1 - (.86 * u) ** 2)), .158 + .0485 * math.cos(t)) for t in np.linspace(.03, 1.02 + .10 * math.sin(i * 2.3), 6)]
            tube(pts, .0026, 'gun_wood_dark', 5)
        for s in (-1, 1):
            t = np.linspace(0, 1, 34)
            base = np.c_[s * (.044 + .013 * np.sin(np.pi * t * .8)), -.008 + .012 * t, .150 - .066 * t]
            for k in range(3):
                w = 2 * np.pi * (t * 3.2 + k / 3)
                tube(base + np.c_[.0052 * np.cos(w), .0040 * np.sin(2 * w), 0 * t], .0040 * (1 - .25 * t), 'gun_wood_dark', 6)
            end = base[-1]
            ring_on(end, (s * .1, .1, -1), .003, .0072, .005, 'gun_red', 12)
            for k in range(7):
                q = 2 * np.pi * k / 7
                tube([end, end + (.005 * math.cos(q), .005 * math.sin(q), -.010), end + (.007 * math.cos(q), .007 * math.sin(q), -.019)], .0018, 'gun_wood_dark', 4)


def doll_legs():
    """The legs are hooked over the beam and stay; the seat hides where the trunk turns."""
    with On(SEAT, (1, 0, 0), (0, 1, 0)):
        yarn([((-.026, .004, .013), .004, .004), ((-.024, .004, .013), .016, .017), ((0, .004, .014), .022, .023), ((.024, .004, .013), .016, .017), ((.026, .004, .013), .004, .004)], 'knit_blue')
        for s in (-1, 1):
            yarn([((s * .016, .004, .016), .0150, .0145), ((s * .018, .030, .0165), .0150, .0140), ((s * .020, .056, .0165), .0145, .0140), ((s * .0205, .074, .0125), .0142, .0140), ((s * .0205, .0845, -.002), .0140, .0135), ((s * .0205, .0865, -.022), .0135, .0130), ((s * .0205, .0860, -.050), .0130, .0125)], 'knit_blue')
            yarn([((s * .0205, .0860, -.047), .0120, .0115), ((s * .0205, .0860, -.060), .0118, .0112)], 'knit_skin')
            yarn([((s * .0205, .0850, -.058), .0128, .0125), ((s * .0205, .0860, -.068), .0140, .0150), ((s * .0205, .0940, -.077), .0150, .0145), ((s * .0205, .1060, -.080), .0145, .0120), ((s * .0205, .1150, -.0805), .0100, .0080), ((s * .0205, .1180, -.0805), .0020, .0020)], 'knit_red')


def weather(corners, n, kind, shade, worn, light):
    """Dust lies on what faces up, dirt in the corners under the desks."""
    low = np.clip(1 - corners[..., 2] / .5, 0, 1)
    plain_ = ~np.isin(kind, ('steel', 'gun_chrome', 'steel_rusty', 'gun_black'))[:, None]
    grain = np.clip(noise3(corners, .21) + .3, 0, 1)
    return shade * (1 - .25 * low * (corners[..., 2] < .5)), np.where(plain_, np.minimum(worn, .10 + .16 * grain), worn)


def main_():
    room()
    for x, y in CEILING.values():
        ceiling_lamp(x, y)
    control_panel()
    radio_bench()
    red_desk()
    helm_stand()
    telegraph()
    bench_ahead()
    doll_beam()
    keep('bridge')
    middle = place(FACE, (SCREEN[0], SCREEN[1], .05))
    screen_glass()
    keep('screen', middle, tint=lambda p: np.broadcast_to(np.array([.10, 1., .42]), p.shape))
    for i, at in enumerate(REDS):
        with inside(*FACE):
            dome(at, .034, 'lamp_glow.red', .012, .95)
        keep(f'lamp_red_{i + 1}', place(FACE, (*at, .02)), tint=lambda p: np.broadcast_to(np.array([1., .07, .03]), p.shape))
    for name, (x, y) in CEILING.items():
        ceiling_glass(x, y)
        keep(name, (x, y, HIGH - .22), tint=lambda p: np.broadcast_to(np.array([1., .80, .52]), p.shape))
    hatch()
    keep('hatch', place(HINGE, (0, 0, 0)))
    mug()
    keep('mug', place(MUG, (0, 0, 0)))
    wheel_()
    keep('wheel', HELM)
    lever()
    keep('lever', SPEED)
    for i, x in enumerate(WINDOWS):
        blind(x, i, (1., 1., 1., 1., .62, 1., 1.)[i], (24, 30, 22, 26, 24, 34, 22)[i])
        keep(f'blind_{7 - i}', place((AHEAD,), (x, HEAD + .045, .06)))
    doll()
    keep('doll', SEAT)
    doll_legs()
    keep('doll_legs', SEAT)
    finish(TITLE, 1.1, .035, weather, 28)
    if 'posed' in ARGUMENTS:                                                  # a trial of what moves, for the pictures only
        for name, axis, degrees in (('hatch', 1, 112), ('doll', 0, 162), ('lever', 1, -120), ('wheel', 1, 30)):
            bpy.data.objects[name].rotation_euler[axis] = math.radians(degrees)
    GLOWS.update({'lamp_glow': ((1., .8, .5), 2.), 'lamp_glow.red': ((1., .06, .03), 9.), 'screen': ((.05, .55, .22), .9)})
    lamps = [((-1.0, 2.2, -.35), 60, (1., .8, .55), .1), ((2.75, 2.2, -.35), 60, (1., .8, .55), .1), ((-2.9, 2.0, .9), 34, (1., .85, .7), .2), ((2.9, 2.0, .3), 34, (1., .85, .7), .2), ((-3.0, 1.9, -1.2), 26, (.8, .9, 1.), .2)]
    if 'dusk' in ARGUMENTS:
        lamps = [((-1.0, 2.2, -.35), 1.2, (1., .8, .55), .1)]
        SKIES['sunset'] = (*SKIES['sunset'][:4], (.22, .16, 1.), (1., .50, .20), 7., .3)
    photograph(TITLE, {
        'panel': ((-3.35, 1.60, 1.35), (-4.70, 1.38, 1.35), 40, HD, 'dark'), 'panelside': ((-3.75, 1.65, .55), (-4.65, 1.35, 1.45), 42, HD, 'dark'),
        'radio': ((-3.65, 1.42, -.70), (-4.7, 1.08, -.80), 46, HD, 'dark'), 'tools': ((-4.05, 1.62, -1.45), (-4.62, .93, -1.45), 44, HD, 'dark'),
        'red': ((3.55, 1.80, .95), (4.66, 1.05, .92), 42, HD, 'dark'), 'redhatch': ((3.9, 1.75, 1.0), (4.55, .93, 1.25), 36, HD, 'dark'), 'mug': ((4.1, 1.55, .62), (4.88, 1.32, .33), 24, HD, 'dark'),
        'helm': ((.30, 1.45, -.75), (.42, 1.18, 1.3), 48, HD, 'sunset'), 'lever': ((.75, 1.42, .35), (.98, 1.2, 1.24), 42, HD, 'sunset'),
        'doll': ((-.50, 1.93, 1.45), (-.70, 1.90, 2.30), 32, HD, 'sunset'), 'dollside': ((-1.35, 1.95, 1.75), (-.70, 1.90, 2.28), 32, HD, 'sunset'),
        'room': ((3.9, 1.75, -2.2), (-1.6, 1.15, 1.2), 62, HD, 'sunset'), 'behind': ((-3.6, 1.8, 2.2), (1.5, 1.1, -2.2), 64, HD, 'dark'),
    }, lamps, water=False)


main_()
