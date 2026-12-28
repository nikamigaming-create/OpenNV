"""Builds the broken water chip for the opening film of Fallout: a control board of radio valves, coils, a ribbon between
two blocks and a round connector, to be turned before the camera at arm's length.

    blender -b --python film_water_chip.py -- [final] [renders [film,close,back,side,low]]

It is drawn ten times as large as it is, high above the ground, and brought down to its 30 centimetres at the end.
The origin lies in the middle of the board; its face looks along +Z in the game.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from steel_kit import *                                                       # noqa: E402,F403

TITLE = 'film_water_chip'
bpy.ops.wm.read_factory_settings(use_empty=True)
COLOURS.update(valve_glass=(.62, .72, .70), valve_glow=(1., .36, .07))
BOARD, TINNED, SOLDER = 'paint_green', 'gun_steel', 'gun_bright'
THICK = .032
PINS = []                                                                     # where leads go through: place, and the net they belong to


def inset(loop, d):
    p = np.asarray(loop, float)
    a, b = p - np.roll(p, 1, 0), np.roll(p, -1, 0) - p
    a, b = (q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9) for q in (a, b))
    na, nb = np.stack([-a[:, 1], a[:, 0]], 1), np.stack([-b[:, 1], b[:, 0]], 1)
    return p + (na + nb) / np.maximum(1 + (na * nb).sum(1), .3)[:, None] * d


def circle(at, r, n):
    a = 2 * np.pi * np.arange(n) / n
    return np.stack([at[0] + r * np.cos(a), at[1] + r * np.sin(a)], 1)


def slab_with_edge(loop, holes, low, high, bevel, material):
    """A plate with its outer edges and the rims of its holes taken off."""
    faces = [inset(loop, bevel)] + [circle(c, r + bevel, 16) for c, r in holes]
    sheet(faces, high - 1e-4, high, material)
    mark = len(PARTS)
    with On((0, 0, 0), (-1, 0, 0), (0, 1, 0)):                                # its underside, drawn as seen from below
        sheet([(np.asarray(q) * (-1, 1))[::-1] for q in faces], -low - 1e-4, -low, material)
    for ring, k in [(loop, bevel)] + [(circle(c, r, 16)[::-1], bevel) for c, r in holes]:
        ring = np.asarray(ring, float)
        rings = [np.c_[inset(ring, i), np.full(len(ring), z)] for i, z in ((k, low), (0, low + k), (0, high - k), (k, high))]
        n = len(ring)
        put(np.concatenate(rings), [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(3) for j in range(n)], material, crease=50)
    return mark


def lathe(origin, way, profile, sides, material, start=False, end=True, crease=40, turn=None):
    """Turned about any axis; the profile gives radius and distance along it."""
    way = np.asarray(way, float) / np.linalg.norm(way)
    u = np.cross((0, 0, 1.) if abs(way[2]) < .9 else (1., 0, 0), way)
    with On(origin, u, np.cross(way, u)):
        turned_shaft((0, 0), profile, sides, material, turn, crease, start, end)


def round_wire(points, radius, material, sides):
    """So thin that it is shaded round however few its sides are."""
    tube(points, radius, material, sides)
    PARTS[-1] = (*PARTS[-1][:3], 125, PARTS[-1][4])


def lead(points, radius, material, sides, bend, steps):
    pipe(points, radius, material, sides, bend, steps)
    PARTS[-1] = (*PARTS[-1][:3], 80, PARTS[-1][4])


def pin(x, y, net, r=.030, front=True):
    PINS.append((x, y, net, r))
    if front:
        turned_shaft((x, y), [(r * 1.15, -.001), (r * .74, .006), (r * .32, .018)], 8, SOLDER, crease=60)


def trace(points, wide, z, material, out=1):
    """A printed line; out is the side of the board it lies on."""
    p = np.asarray(points, float)
    way = np.diff(p, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    side = np.stack([-way[:, 1], way[:, 0]], 1)
    lean = np.array([side[0]] + [(a + b) / (1 + a @ b) for a, b in zip(side[:-1], side[1:])] + [side[-1]]) * wide / 2
    h = .0035
    rows = np.concatenate([np.c_[p + lean, np.full(len(p), z)], np.c_[p + lean * .9, np.full(len(p), z + out * h)], np.c_[p - lean * .9, np.full(len(p), z + out * h)], np.c_[p - lean, np.full(len(p), z)]])
    n = len(p)
    f = [(k * n + i, k * n + i + 1, (k + 1) * n + i + 1, (k + 1) * n + i) for k in range(3) for i in range(n - 1)]
    f = [q[::-1] for q in f] if out > 0 else f
    put(rows, f, material, crease=50)


def corner_route(a, b, first=0):
    """From one pin to another with one bend at 45 degrees, as boards are laid out."""
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    k = min(abs(d[0]), abs(d[1]))
    if k < .02 or abs(abs(d[0]) - abs(d[1])) < .02:
        return [a, b]
    slant = np.sign(d) * k
    return [a, a + slant, b] if first else [a, b - slant, b]


# ---------------------------------------------------------------------------------------------------------------------
# Parts on the board. The board's face is z = 0.
# ---------------------------------------------------------------------------------------------------------------------

def valve(origin, way, long, r, sides=20, turns=13, pins=7, tint=0):
    """A radio valve: base, envelope, silvered dome, and in it plates, grid, mica and a glowing cathode."""
    origin, way = np.asarray(origin, float), np.asarray(way, float)
    u = np.cross((0, 0, 1.) if abs(way[2]) < .9 else (0, 1., 0), way)
    with On(origin, u, np.cross(way, u)):
        # ceramic socket with a sprung collar
        turned_shaft((0, 0), [(r * 1.05, -.16), (r * 1.22, -.145), (r * 1.22, -.055), (r * 1.12, -.040), (r * 1.12, -.028), (r * .96, -.022)], sides, 'glove_white', start=True, crease=35)
        turned_shaft((0, 0), [(r * 1.30, -.125), (r * 1.33, -.120), (r * 1.33, -.082), (r * 1.30, -.077), (r * 1.2, -.077)], sides, 'gun_steel', end=False, crease=35)
        turned_shaft((0, 0), [(r * .97, -.024), (r * 1.03, -.018), (r * 1.03, .040), (r * .98, .048)], sides, 'gun_plastic' if tint else 'gun_brass', end=False, crease=40)
        for k in range(pins):
            a = 2 * math.pi * (k + .5) / (pins + 1)
            tube([(r * .55 * math.cos(a), r * .55 * math.sin(a), z) for z in (.03, .11 * long / .6 + .03)], r * .045, 'gun_bright', 5)
        L = long
        turned_shaft((0, 0), [(r * .97, .030), (r, .055), (r, L * .77), (r * .90, L * .875), (r * .76, L * .928), (r * .56, L * .964), (r * .30, L * .988), (r * .17, L * 1.0), (r * .13, L * 1.02), (r * .09, L * 1.05), (r * .02, L * 1.07)], sides, 'valve_glass', crease=70)
        # the getter: a silver mirror inside the dome, fading out in ragged tongues
        ring = []
        for t, (rr, z) in enumerate(((.93, .785), (.86, .850), (.72, .898), (.50, .935), (.26, .958), (.02, .968))):
            a = np.arange(sides) * 2 * np.pi / sides
            wave = (.022 * np.sin(a * 3 + r * 90) + .018 * np.sin(a * 7)) * (t == 0)
            ring.append(np.c_[r * rr * np.cos(a), r * rr * np.sin(a), L * (z + wave)])
        loft(ring, 'gun_chrome', False, True, crease=80)
        for z in (.20, .70):                                                  # mica
            star = [(r * (.93 if k % 2 else .80) * math.cos(2 * math.pi * k / 16), r * (.93 if k % 2 else .80) * math.sin(2 * math.pi * k / 16)) for k in range(16)]
            sheet([np.array(star)], L * z - .003, L * z + .003, 'ad_cream')
        for s in (-1, 1):                                                     # two halves of the anode, wings folded outward
            a = np.radians(np.linspace(-58, 58, 7)) + (0 if s > 0 else math.pi)
            arc = np.stack([np.cos(a), np.sin(a)], 1) * r * .60
            wing = [arc[0] * 1.38, *arc, arc[-1] * 1.38]
            outer = np.array(wing)
            inner = np.array(wing) * .95
            loft([np.c_[np.concatenate([outer, inner[::-1]]), np.full(2 * len(outer), L * z)] for z in (.215, .685)], 'gun_plate', crease=35)
            for z in (.33, .45, .57):
                c = np.array([math.cos(a[3]), math.sin(a[3])]) * r * .60
                lathe((*c, L * z), (*c, 0), [(r * .12, -.004), (r * .09, .008)], 6, 'gun_plate')
        steps = turns * 5
        a = np.linspace(0, 2 * math.pi * turns, steps + 1)
        round_wire(np.c_[r * .33 * np.cos(a), r * .23 * np.sin(a), L * np.linspace(.225, .675, steps + 1)], r * .018, 'gun_copper', 3)
        for s in (-1, 1):
            tube([(s * r * .34, 0, L * .12), (s * r * .34, 0, L * .73)], r * .032, 'gun_copper', 5)
        turned_shaft((0, 0), [(r * .085, L * .13), (r * .105, L * .21), (r * .105, L * .70), (r * .06, L * .725)], 8, 'valve_glow', crease=60)
        tube([(r * x, 0, L * z) for x, z in ((-.05, .70), (-.05, .755), (.0, .775), (.05, .755), (.05, .70))], r * .022, 'valve_glow', 5)


def clip(x, y, r, z):
    """A sprung bronze clip that holds a lying valve."""
    a = np.radians(np.linspace(-215, 35, 12))
    arc = np.stack([np.cos(a), np.sin(a)], 1) * (r + .010)
    ends = [arc[0] + (-.035, .030), *arc, arc[-1] + (.035, .030)]
    outer = np.array(ends)
    way = np.gradient(outer, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    inner = outer + np.stack([way[:, 1], -way[:, 0]], 1) * .009
    loop = np.concatenate([outer, inner[::-1]])
    loft([np.array([(x + p[0], y + d, z + p[1]) for p in loop]) for d in (-.045, -.040, .040, .045)], 'gun_brass', crease=40)
    box((x, y, (z - r - .014) / 2), (.040, .040, (z - r - .014) / 2), 'gun_brass', chamfer=.006)
    turned_shaft((x, y - .0), [(.02, z - r + .001), (.018, z - r + .006)], 8, 'gun_steel')


def toroid(at, big, small, turns, net, stand=False):
    """A ring core with a winding of enamelled wire, each turn its own."""
    x, y = at
    frame = dict(along=(1, 0, 0), up=(0, 1, 0)) if not stand else dict(along=(1, 0, 0), up=(0, .0, 1))
    lift = small + .035 if not stand else big + small + .02
    with On((x, y, lift), **frame):
        n = 22
        a = 2 * np.pi * np.arange(n) / n
        ring = [np.array([((big + small * .80 * math.cos(b)) * math.cos(t), (big + small * .80 * math.cos(b)) * math.sin(t), small * .80 * math.sin(b)) for b in np.radians(np.arange(8) * 45 + 22)]) for t in a]
        loft(ring + ring[:1], 'gun_dark', False, False, crease=50)
        per = 8
        gap = .30
        t = np.linspace(gap / 2, 2 * math.pi - gap / 2, turns * per + 1) - math.pi / 2
        b = np.linspace(0, 2 * math.pi * turns, turns * per + 1)
        wire = min(small * .20, (2 * math.pi * (big - small) - gap * big) / turns * .46)
        c = small * 1.0
        round_wire(np.c_[(big + c * np.cos(b)) * np.cos(t), (big + c * np.cos(b)) * np.sin(t), c * np.sin(b)], wire * 1.08, 'copper_bright', 3)
    for k, s in enumerate((-1, 1)):
        px = x + s * .06
        py = y - big - small - .05 if not stand else y + s * .03
        pipe([(x + s * .025, y - (big if not stand else 0), lift + (small if not stand else -big)), (px, py + .01, lift * .6), (px, py, -.01)], wire * 1.05, 'copper_bright', 5, .03, 3)
        pin(px, py, net + k)
    if not stand:
        box((x, y, .018), (big * .8, big * .8, .018), 'glove_white', turned(z=45), .006)


def solenoid(at, long, r, turns, net):
    x, y = at
    z = r + .05
    for s in (-1, 1):
        lathe((x + s * long / 2, y, z), (s, 0, 0), [(r * 1.35, -.012), (r * 1.42, -.006), (r * 1.42, .008), (r * 1.35, .014), (r * .42, .014), (r * .40, .0)], 18, 'gun_wood_gold', start=True)
        box((x + s * long / 2, y, .03), (.012, r * .8, .032), 'gun_wood_gold', chamfer=.004)
    lathe((x - long / 2, y, z), (1, 0, 0), [(r * .86, 0), (r * .86, long)], 14, 'gun_wood_gold', end=False)
    steps = turns * 8
    a = np.linspace(0, 2 * math.pi * turns, steps + 1)
    wire = (long - .05) / turns * .47
    round_wire(np.c_[x - long / 2 + .025 + (long - .05) * np.linspace(0, 1, steps + 1), y + (r * .9 + wire) * np.cos(a), z + (r * .9 + wire) * np.sin(a)], wire, 'copper_bright', 4)
    for k, s in enumerate((-1, 1)):
        px = x + s * (long / 2 - .03)
        pipe([(px, y + r * .9, z), (px, y + r + .05, z * .8), (px + s * .02, y + r + .07, -.01)], wire * .8, 'copper_bright', 5, .03, 3)
        pin(px + s * .02, y + r + .07, net + k)


BANDS = ('gun_red', 'gun_yellow', 'glove_red', 'gun_bluepaint', 'gun_wood_dark', 'gun_dark', 'ad_orange', 'ad_white', 'paint_green')


def resistor(a, b, net, body='gun_wood_pale', r=.030, bands=None):
    """Leads bent down through the board, a body with bands."""
    a, b = np.array(a, float), np.array(b, float)
    way = (b - a) / np.linalg.norm(b - a)
    z, long = r + .014, np.linalg.norm(b - a) - .14
    c = (a + b) / 2
    start = c - way * long / 2
    for p, k in ((a, -1), (b, 1)):
        lead([(*(c + k * way * long * .48), z), (*p, z), (*p, -.01)], .0082, SOLDER, 4, .022, 2)
    lathe((*start, z), (*way, 0), [(r * .35, 0), (r * .85, .006), (r, .018), (r, long * .19), (r * .86, long * .25), (r * .86, long * .75), (r, long * .81), (r, long - .018), (r * .85, long - .006), (r * .35, long)], 10, body, start=True, crease=60)
    pick = CHANCE.permutation(len(BANDS))
    for k, (t, rr) in enumerate(((.11, 1.0), (.36, .86), (.50, .86), (.88, 1.0))):
        m = 'gun_gold' if k == 3 else BANDS[pick[k]]
        w = long * .038
        lathe((*(start + way * (long * t - w)), z), (*way, 0), [(r * rr * 1.025, 0), (r * rr * 1.025, 2 * w)], 10, m, end=False)
    pin(*a, net, .024)
    pin(*b, net + 1, .024)


def can(at, r, high, net, sleeve='gun_bluepaint', name=''):
    """An electrolytic can standing on the board, its top scored so that it may burst there."""
    x, y = at
    turned_shaft((x, y), [(r * .96, .0), (r, .010), (r, .035), (r * .94, .045), (r * .94, .058), (r, .068), (r, high - .025), (r * .97, high - .008), (r * .90, high), (r * .86, high - .012)], 22, sleeve, end=False, crease=50)
    turned_shaft((x, y), [(r * .87, high - .012), (r * .82, high - .008), (r * .02, high - .0079)], 20, 'gun_bright', crease=50)
    for k in range(3):
        t = math.pi * k / 3 + .3
        box((x, y, high - .0075), (r * .62, .006, .003), 'gun_grey', turned(z=math.degrees(t)), .001)
    pin(x - .05, y, net, .028, False)
    pin(x + .05, y, net + 1, .028, False)


def bead(at, r, net, colour, turn=0.):
    """A ceramic disc on two legs."""
    x, y = at
    way = np.array([math.cos(turn), math.sin(turn), 0])
    flat = np.array([-way[1], way[0], 0])
    c = np.array([x, y, r + .045])
    lathe(c - flat * .020, flat, [(r * .55, -.001), (r * .90, .008), (r, .020), (r * .90, .032), (r * .55, .041)], 14, colour, start=True, crease=80)
    for k, s in enumerate((-1, 1)):
        p = np.array([x, y, 0]) + way * s * r * .55
        lead([c + way * s * r * .5 + (0, 0, -r * .6), (*p[:2], .03), (*p[:2], -.01)], .0082, SOLDER, 4, .01, 2)
        pin(p[0], p[1], net + k, .024)


def connector(at, r):
    """A round plug of the heavy kind: flange with screws, threaded shell, keyway, insulator with sockets."""
    x, y = at
    slab_with_edge(rounded(2.32 * r, 2.32 * r, .16, 5, at), [], 0, .045, .010, 'gun_grey')
    for sx in (-1, 1):
        for sy in (-1, 1):
            screw((x + sx * r * .95, y + sy * r * .95), .050, .045)
    turned_shaft(at, [(r * 1.0, .040), (r * 1.0, .070), (r * .955, .080)], 36, 'gun_steel', end=False)
    n = 4                                                                     # thread
    profile = []
    for i in range(n):
        z = .085 + i * .036
        profile += [(r * .925, z), (r * .955, z + .010), (r * .955, z + .018)]
    profile += [(r * .925, .085 + n * .036), (r * .925, .255), (r * .905, .268), (r * .855, .268), (r * .845, .258), (r * .845, .125)]
    turned_shaft(at, [(r * .925, .078)] + profile, 36, 'gun_steel', end=False, crease=35)
    turned_shaft(at, [(r * .846, .120), (r * .60, .120), (r * .58, .130), (r * .20, .130), (r * .02, .130)], 36, 'gun_plastic')
    box((x, y + r * .80, .185), (.030, .030, .062), 'gun_steel', chamfer=.007)
    k = 0
    for ring, count in ((.0, 1), (.30, 6), (.62, 12)):
        for i in range(count):
            a = 2 * math.pi * (i + .5) / count
            p = (x + r * ring * math.cos(a), y + r * ring * math.sin(a))
            turned_shaft(p, [(.034, .125), (.033, .146), (.020, .147), (.019, .112)], 8, 'gun_gold', end=True, crease=40)
            if k % 2 == 0:
                pin(p[0], p[1], 60 + k, .026, False)
            k += 1


def screw(at, r, base):
    x, y = at
    turned_shaft(at, [(r * 1.25, base - .001), (r * 1.25, base + .007), (r * 1.0, base + .008), (r, base + .018), (r * .88, base + .028), (r * .5, base + .032)], 12, 'gun_steel', crease=35)
    box((x, y, base + .0305), (r * .82, .0065, .0022), 'gun_dark', turned(z=CHANCE.uniform(0, 180)), .0005)


def ribbon_blocks(x, y0, y1, wide, wires):
    """Two blocks with a flat cable of many wires that arches from one to the other."""
    for y, s in ((y0, 1), (y1, -1)):
        slab_with_edge(rounded(wide + .16, .17, .012, 1, (x, y)), [], 0, .085, .008, 'gun_plastic')
        slab_with_edge(rounded(wide + .10, .125, .010, 1, (x, y)), [], .100, .150, .008, 'gun_grey')
        for e in (-1, 1):
            box((x + e * (wide / 2 + .055), y, .075), (.018, .050, .078), 'gun_bright', chamfer=.006)
        n = wires // 2
        for i in range(n):
            pin(x - wide / 2 + (i + .5) * wide / n, y - .115 * s, 20 + i, .020)
            pipe([(x - wide / 2 + (i + .5) * wide / n, y - .06 * s, .030), (x - wide / 2 + (i + .5) * wide / n, y - .115 * s, .030), (x - wide / 2 + (i + .5) * wide / n, y - .115 * s, -.01)], .0075, 'gun_gold', 4, .015, 1)
    t = np.linspace(0, 1, 14)
    a, b = np.array([y0 + .03, .092]), np.array([y1 - .03, .092])
    high = .30
    mid = np.stack([a[0] + (b[0] - a[0]) * (t + .04 * np.sin(2 * math.pi * t)), .092 + high * np.sin(math.pi * t) ** .75], 1)
    way = np.gradient(mid, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    nor = np.stack([-way[:, 1], way[:, 0]], 1)
    pitch, r = wide / wires, wide / wires * .5
    for i in range(wires):
        cx = x - wide / 2 + (i + .5) * pitch
        sag = 1 + .035 * math.sin(i * .35)
        rings = []
        for m, q in zip(mid, nor):
            c = np.array([m[0], .092 + (m[1] - .092) * sag])
            rings.append([(cx + e * r, c[0] + q[0] * h * r, c[1] + q[1] * h * r) for e, h in ((-1, 0), (0, .95), (1, 0), (0, -.95))])
        loft(rings, 'gun_red' if i == 0 else 'gun_white' if i % 5 else 'gun_grey', False, False, crease=120)


def transformer(at):
    x, y = at
    for i in range(9):
        z = .035 + i * .0275
        sheet([np.array([(x - .25, y - .21), (x + .25, y - .21), (x + .25, y + .21), (x - .25, y + .21)])], z, z + .0235, 'gun_plate' if i % 2 else 'gun_grey')
    slab_with_edge(rounded(.42, .56, .05, 3, at), [], .028, .285, .018, 'gun_wood_gold')
    for s in (-1, 1):
        box((x, y + s * .245, .16), (.225, .046, .138), 'gun_wood_dark', chamfer=.018)
    for s in (-1, 1):
        loft([np.array([(x + s * d, y - .12, z), (x + s * d, y + .12, z), (x + s * (d - .018), y + .12, z), (x + s * (d - .018), y - .12, z)]) for d, z in ((.272, .0), (.272, .300))], 'gun_steel', crease=20)
        box((x + s * .325, y, .008), (.062, .12, .008), 'gun_steel', chamfer=.004)
        screw((x + s * .335, y + .055), .030, .016)
        screw((x + s * .335, y - .055), .030, .016)
    box((x, y, .305), (.272, .12, .008), 'gun_steel', chamfer=.004)
    lettering('T-13', (x, y - .035), .075, .313, 'gun_dark', middle=True)
    for i in range(5):
        px = x - .17 + i * .085
        turned_shaft((px, y - .245), [(.014, .29), (.014, .335), (.006, .345)], 7, 'gun_gold')
        pin(px, y - .33, 40 + i, .024)
        pipe([(px, y - .245, .325), (px, y - .33, .325), (px, y - .33, -.01)], .009, 'glove_red' if i in (0, 4) else 'gun_yellow' if i == 2 else 'gun_dark', 6, .05, 3)


def wire(a, b, high, colour, net, bow=(0, 0)):
    """An insulated jumper, bare and soldered at both ends."""
    a, b, bow = np.array(a, float), np.array(b, float), np.array(bow, float)
    t = np.linspace(0, 1, 15)[:, None]
    p = np.c_[a + (b - a) * t + bow * np.sin(math.pi * t), .045 + high * np.sin(math.pi * t[:, 0]) ** .7]
    tube(p, .017, colour, 6)
    for c, q in ((a, p[0]), (b, p[-1])):
        tube([(*c, -.01), (*c, .02), tuple(q + (0, 0, .004))], .009, SOLDER, 5)
        pin(*c, net, .030)


def nameplate(at):
    x, y = at
    slab_with_edge(rounded(1.02, .235, .04, 3, at), [], .0, .014, .005, 'gun_bright')
    slab_with_edge(rounded(.97, .185, .025, 3, at), [], .010, .0155, .001, 'gun_dark')
    lettering('VAULT 13', (x - .455, y - .040), .080, .0155, 'gun_bright', thick=.003)
    lettering('WATER', (x + .095, y + .008), .050, .0155, 'gun_bright', thick=.003)
    lettering('CONTROL', (x + .095, y - .062), .050, .0155, 'gun_bright', thick=.003)
    for s in (-1, 1):
        turned_shaft((x + s * .495, y), [(.012, .013), (.010, .019), (.005, .021)], 8, 'gun_brass')


def board():
    e = 1.50
    outline = [(-e + .12, -.92), (-.42, -.92), (-.36, -.86), (.36, -.86), (.42, -.92), (.42, -1.03), (1.36, -1.03), (1.36, -.92), (e - .10, -.92), (e, -.82), (e, .82), (e - .12, .94), (.10, .94), (.04, .88), (-.10, .88), (-.16, .94), (-e + .12, .94), (-e, .82), (-e, .12), (-e + .07, .05), (-e + .07, -.10), (-e, -.17), (-e, -.80)]
    holes = [((x, y), .052) for x in (-1.37, 1.37) for y in (-.80, .81)]
    slab_with_edge(outline, holes, -THICK, 0, .007, BOARD)
    for c, r in holes:                                                        # brass eyelets
        for s, z in ((1, 0), (-1, -THICK)):
            tube(np.c_[circle(c, r + .012, 12), np.full(12, z + s * .001)], .018, 'gun_brass', 4, closed=True)
    for i in range(15):                                                       # gilt contacts, on both sides of the tongue
        x = .47 + i * .06
        for z, out in ((0, 1), (-THICK, -1)):
            trace([(x, -1.018), (x, -.885)], .040, z, 'gun_gold', out)
            if i % 2 == (out > 0):
                trace([(x, -.885), (x, -.84), (x - .05, -.79)], .016, z, 'ad_green' if out > 0 else TINNED, out)
                if out > 0:
                    turned_shaft((x - .05, -.79), [(.021, z - .001), (.018, z + .0045)], 8, 'gun_gold')


def printed():
    """The nets: thin green lines on the face, broad tinned ones on the back, solder on every pin."""
    nets = {}
    for x, y, net, r in PINS:
        nets.setdefault(net, []).append((x, y))
        with On((x, y, -THICK), (-1, 0, 0), (0, 1, 0)):
            turned_shaft((0, 0), [(r * 1.45, -.001), (r * .85, .014), (r * .34, .056)], 6, SOLDER, crease=60)
    points = [(x, y) for x, y, *_ in PINS]
    used = set()
    for i, a in enumerate(points):                                            # each pin to a near one that is not yet joined to it
        order = sorted(range(len(points)), key=lambda j: math.dist(a, points[j]))
        for j in order[1:]:
            d = math.dist(a, points[j])
            if d < .13 or (j, i) in used or (i, j) in used:
                continue
            if d > .75:
                break
            route = corner_route(a, points[j], i % 2)
            if any(min(math.dist(q, m) for q in np.linspace(route[k], route[k + 1], 12)) < .045 for k in range(len(route) - 1) for m in points if m not in (a, points[j])):
                continue
            used.add((i, j))
            trace(route, .030 if i % 3 else .052, -THICK, TINNED, -1)
            break
    front = [[(-.52, .82), (-.30, .82), (-.22, .74), (.16, .74)], [(-.46, .30), (-.46, .10), (-.62, -.06), (-1.32, -.06)], [(-.42, .30), (-.42, .08), (-.60, -.10), (-1.36, -.10)], [(-.38, .30), (-.38, .06), (-.58, -.14), (-1.40, -.14)],
             [(.20, -.10), (.20, .0), (.28, .08), (1.42, .08)], [(.24, -.14), (.24, -.04), (.32, .04), (1.42, .04)], [(1.42, .12), (1.42, .60), (1.36, .66)], [(.14, .84), (1.18, .84), (1.26, .76), (1.26, .16)], [(.14, .88), (1.20, .88), (1.30, .78), (1.30, .16)],
             [(-.30, -.20), (-.30, -.70), (-.24, -.76), (.10, -.76)], [(-.26, -.20), (-.26, -.68), (-.22, -.72), (.10, -.72)], [(.46, -.20), (.46, -.60), (.40, -.66), (.40, -.80)], [(.78, .02), (.78, -.10)], [(1.46, -.10), (1.46, -.62), (1.42, -.66)]]
    for q in front:
        trace(q, .022, 0, 'ad_green')
        for p in (q[0], q[-1]):
            turned_shaft(p, [(.020, -.001), (.018, .0045), (.008, .0045), (.007, .001)], 9, 'gun_gold')
    for words, at in (('V1', (.27, .025)), ('V2', (.60, .025)), ('V3', (.93, .025)), ('L1', (-.62, .10)), ('L2', (-.02, .13)), ('C4', (.20, -.485)), ('C5', (.18, -.755)), ('J1', (-1.05, .82)), ('R9', (.52, -.13)), ('P2', (-.50, -.45))):
        lettering(words, at, .050, .0, 'ad_cream', .14)


def reverse_side():
    """The back carries a stamped plate and two stiffening bars besides the solder."""
    with On((0, 0, -THICK), (-1, 0, 0), (0, 1, 0)):
        slab_with_edge(rounded(.66, .30, .03, 3, (.98, .10)), [], .070, .084, .005, 'gun_steel')
        lettering('SERIAL 13-0447', (.98, .135), .055, .084, 'gun_dark', middle=True)
        lettering('HANDLE WITH CARE', (.98, .055), .045, .084, 'glove_red', middle=True)
        for sx in (-1, 1):
            for sy in (-1, 1):
                p = (.98 + sx * .285, .10 + sy * .11)
                turned_shaft(p, [(.020, 0), (.020, .071)], 8, 'gun_brass', end=False)
                screw(p, .022, .084)
        for y in (.90, ):
            loft([np.array([(x, y - .035, 0), (x, y - .035, .045), (x, y - .025, .055), (x, y + .015, .055), (x, y + .025, .045), (x, y + .025, 0)]) for x in (-1.24, 1.24)], 'gun_grey', crease=20)
            for x in np.linspace(-1.1, 1.1, 5):
                turned_shaft((x, y - .005), [(.018, .054), (.015, .062), (.006, .066)], 9, 'gun_steel')
        for a, b, high, m, bow in (((-.95, -.35), (.10, .55), .05, 'glove_red', (.1, -.15)), ((-.60, -.62), (.62, -.40), .045, 'gun_yellow', (0, .12)), ((-.20, .30), (-1.05, .62), .05, 'gun_dark', (-.1, .1))):
            # each end goes to a real joint
            a, b = (min(((-x, y) for x, y, *_ in PINS), key=lambda q: math.dist(q, c)) for c in (a, b))
            t = np.linspace(0, 1, 13)[:, None]
            p = np.c_[np.array(a) + (np.array(b) - a) * t + np.array(bow) * np.sin(math.pi * t), .036 + high * np.sin(math.pi * t[:, 0]) ** .6]
            tube(p, .015, m, 6)
            for c in (a, b):
                turned_shaft(c, [(.046, -.001), (.036, .030), (.012, .056)], 8, SOLDER, crease=60)


def main():
    with On((0, 0, 50.), (1, 0, 0), (0, 0, 1)):
        board()
        connector((-1.00, .32), .345)
        for i, x in enumerate((.36, .69, 1.02)):
            z = .185
            valve((x, .185, z), (0, 1, 0), (.60, .60, .54)[i], .118)
            clip(x, .56, .118, z)
            box((x, .105, .035), (.10, .070, .036), 'glove_white', chamfer=.012)
            for k in range(4):
                px = x - .09 + k * .06
                pin(px, -.005 if k % 2 else -.045, 4 * i + k, .022)
                pipe([(px, .035, .12), (px, -.005 if k % 2 else -.045, .10), (px, -.005 if k % 2 else -.045, -.01)], .0085, 'gun_bright', 5, .03, 2)
        valve((-.36, .62, .165), (0, 0, 1), .34, .088, 15, 6, 4, 1)
        valve((-.08, .62, .165), (0, 0, 1), .34, .088, 15, 6, 4, 1)
        for x in (-.36, -.08):
            for k in range(4):
                pin(x + .13 * math.cos(1.57 * k + .78), .62 + .13 * math.sin(1.57 * k + .78), 70 + k, .022)
        toroid((-.42, .12), .150, .062, 30, 14)
        toroid((-.04, .30), .105, .046, 22, 16, True)
        solenoid((.02, .02), .34, .060, 20, 18)
        ribbon_blocks(-.92, -.30, -.76, .74, 20)
        transformer((1.09, -.42))
        can((.24, -.30), .105, .36, 30)
        can((.22, -.60), .082, .26, 32, 'gun_plastic')
        for i in range(6):
            y = -.20 - i * .098
            resistor((.375, y), (.68, y), 34 + i, ('gun_wood_pale', 'ad_sky', 'gun_wood_pale', 'gun_wood_red', 'gun_wood_pale', 'ad_sky')[i])
        for i in range(4):
            resistor((-.24 + i * .095, -.17), (-.24 + i * .095, -.47), 44 + i, ('gun_wood_red', 'gun_wood_pale', 'gun_wood_pale', 'ad_sky')[i])
        bead((-.34, -.30), .070, 50, 'gun_wood_gold', 1.4)
        bead((-.18, -.62), .060, 52, 'ad_orange', .1)
        bead((.02, -.62), .060, 54, 'gun_wood_gold', .1)
        bead((1.26, .30), .070, 56, 'ad_orange', 1.57)
        bead((1.26, .52), .060, 58, 'gun_wood_gold', 1.57)
        wire((-.62, .56), (-.50, -.20), .19, 'glove_red', 62, (.05, 0))
        wire((-.53, .45), (.20, .16), .16, 'gun_yellow', 64, (.02, .15))
        wire((1.36, .20), (.84, -.13), .10, 'gun_bluepaint', 66, (.05, -.04))
        screw((-1.37, .81), .046, .008)
        screw((1.37, .81), .046, .008)
        printed()
        reverse_side()
    keep('water_chip', (0, 0, 50))
    finish(TITLE, .55, [(0, -4, 50), (2, -3, 51), (-2, 3, 49.5)], ((-1.4, 1.4), (-.1, .1), (49.1, 50.9)), .010, soiled, .1, (0, 0, 50))
    CLEAR_GLASS['valve_glass'] = .13
    GLOWS['valve_glow'] = ((1., .30, .05), 5.)
    hd = (1920, 1080)
    lights = [((-.35, .45, .55), 30, (1, .93, .84), .06), ((.5, .05, .45), 9, (.65, .78, 1.), .1), ((.1, .3, -.5), 18, (.85, .92, 1), .08), ((.3, -.4, .2), 4, (1, .7, .45), .05)]
    photograph(TITLE, {'film': ((0, 0, .42), (0, 0, 0), 28, hd), 'turn': ((.26, .10, .33), (0, 0, 0), 28, hd), 'close': ((.04, .0, .22), (.055, .03, .01), 28, hd), 'left': ((-.16, -.09, .20), (-.07, .0, .01), 28, hd),
                       'back': ((-.12, .05, -.40), (0, 0, 0), 28, hd), 'low': ((.10, -.22, .20), (.05, -.03, .01), 28, hd)}, lights, (.16, .18, .2), .5)


def soiled(corners, n, kind, shade, worn, light):
    """Dust in the corners, tarnish on the tin, a little scorching round the valve that failed."""
    x, y, z = corners[..., 0], corners[..., 1], corners[..., 2] - 50
    burn = np.clip(1.15 - np.sqrt((x - 1.02) ** 2 + ((z - .30) * .8) ** 2) / .42, 0, 1) * (y < .12)
    dust = np.clip(ruinkit.noise3(corners, .35) * 1.3, 0, 1)
    return shade * (1 - .55 * burn * (.6 + .4 * ruinkit.noise3(corners, .08))) * (1 - .18 * dust), worn


main()
