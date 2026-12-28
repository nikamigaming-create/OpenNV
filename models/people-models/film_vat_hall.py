"""Builds the hall of the vats for two films of Fallout: six round vats on both sides of a catwalk, a round platform over
one of them, machines, pipes and residue, and a claw that hangs from a travelling crane.

    blender -b --python film_vat_hall.py -- [final] [renders [walk,floor,vat,platform,claw,middle,corner]]

40 m long along z, 22 m wide, 14 m high; the floor lies at height 0 and the catwalk's deck at 4. The nine metres of the
catwalk in the middle are pieces of their own, walk_00 and on, each with its origin in its own centre.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from steel_kit import *                                                       # noqa: E402,F403

TITLE = 'film_vat_hall'
bpy.ops.wm.read_factory_settings(use_empty=True)
COLOURS.update({'vat_fluid': (.16, .42, .04), 'vat_slime': (.09, .16, .025), 'lamp_glow.red': (.80, .03, .02)})
LONG, WIDE, HIGH = 20., 11., 14.                                              # half the length, half the width, the height
DECK, REACH = 4., .90                                                         # height of the catwalk and half its width
PIECE, LOOSE = 1.5, 4.5                                                       # length of one piece; how far the loose part goes
VATS = [(s * 6.2, y) for y in (-12., 0., 12.) for s in (-1, 1)]               # fluid_1.. in this order
FLUID = 2.25
RAIL = 12.05                                                                  # height of the crane's bridge
PLATFORM = (2.55, -12.)                                                       # over the edge of the vat on the right at z +12
LAMPS = []


class Level:
    """How finely the parts inside are made: 0 near, 1 plain bolts and few rows, 2 without chamfers."""
    def __init__(self, level): self.level = level

    def __enter__(self): self.before, LEVEL[0] = LEVEL[0], self.level

    def __exit__(self, *_): LEVEL[0] = self.before


def frame(x, y, z=0., side=1):
    """Lying on the floor; x points to the wall of the given side."""
    return On((x, y, z), (side, 0, 0), (0, side, 0))


def stripes(x0, x1, y0, y1, z, material='paint_yellow', each=.16):
    """Slanting bars of paint along a strip."""
    high = y1 - y0
    for x in np.arange(x0, x1 - each * .5 - high * .6, each):
        put([(x, y0, z), (x + each * .5, y0, z), (x + each * .5 + high * .6, y1, z), (x + high * .6, y1, z)], [(0, 1, 2, 3)], material, toward=(x, y0, z + 50))


coarse = lambda sides: max(min(sides, 6), round(sides * (1, .75, .65, .6)[LEVEL[0]]))
fine_pipe = pipe


def pipe(points, r, material, sides=10, bend=.12, steps=5):
    return fine_pipe(points, r, material, max(8, coarse(sides)), bend, max(2, steps - LEVEL[0]), up=(.50, .60, .62))


def lathe(origin, way, profile, sides, material, start=False, end=True, crease=40):
    way = np.asarray(way, float) / np.linalg.norm(way)
    u = np.cross((0, 0, 1.) if abs(way[2]) < .9 else (1., 0, 0), way)
    with On(origin, u, np.cross(way, u)):
        turned_shaft((0, 0), profile, coarse(sides), material, None, crease, start, end)


def flange(at, way, r, bolts=8, material='steel', sides=16):
    """Two discs bolted face to face, with the joint between them."""
    at, way = np.asarray(at, float), np.asarray(way, float) / np.linalg.norm(way)
    wide = r * 1.22 + .045
    lathe(at, way, [(r - .003, -.040), (wide - .003, -.040), (wide, -.036), (wide, -.004), (wide - .012, -.002), (wide - .012, .002), (wide, .004), (wide, .036), (wide - .003, .040), (r - .003, .040)] if LEVEL[0] == 0 else
          [(r - .003, -.040), (wide, -.038), (wide, .038), (r - .003, .040)], sides, material, end=False, crease=30)
    if LEVEL[0] == 0:
        u = np.cross((0, 0, 1.) if abs(way[2]) < .9 else (1., 0, 0), way)
        v = np.cross(way, u / np.linalg.norm(u))
        for k in range(bolts):
            t = 2 * math.pi * (k + .5) / bolts
            lathe(at + (r + wide) / 2 * (math.cos(t) * u / np.linalg.norm(u) + math.sin(t) * v), way, [((wide - r) * .24, -.054), ((wide - r) * .24, .054)], 6, 'steel_dark', start=True, crease=20)


def hoop(at, way, r, thick, long, material, sides=16):
    """A plain band round a pipe."""
    way = np.asarray(way, float) / np.linalg.norm(way)
    lathe(np.asarray(at, float) - way * long / 2, way, [(r - .004, 0), (r + thick, .004), (r + thick, long - .004), (r - .004, long)], sides, material, end=False, crease=30)


def sheeting(x0, x1, y0, y1, ribs, strips):
    """Ribbed sheet of a wall; its ends lie behind the beams above and below."""
    pitch = (x1 - x0) / ribs
    line = [(x0, 0)] + [(x0 + (i + a) * pitch, b) for i in range(ribs) for a, b in ((.17, 0), (.30, .055), (.70, .055), (.83, 0))] + [(x1, 0)]
    skin([[(x, y, z) for x, z in line] for y in np.linspace(y0, y1, strips + 1)], 'steel_rusty', toward=((x0 + x1) / 2, (y0 + y1) / 2, 50), around=False, crease=50)


def finned(origin, way, r_in, r_out, high, count, material):
    """The body of a motor: cooling fins that run along it, their ends chamfered."""
    way = np.asarray(way, float) / np.linalg.norm(way)
    u = np.cross((0, 0, 1.) if abs(way[2]) < .9 else (1., 0, 0), way)
    a = 2 * np.pi * (np.arange(count)[:, None] + (.0, .10, .34, .44)).ravel() / count
    with On(origin, u, np.cross(way, u)):
        loft([np.stack([np.where(np.arange(4 * count) % 4 % 3 == 0, r_in, top) * np.cos(a), np.where(np.arange(4 * count) % 4 % 3 == 0, r_in, top) * np.sin(a), np.full(4 * count, z)], 1)
              for z, top in ((0, r_in + .004), (.015, r_out), (high - .015, r_out), (high, r_in + .004))], material, True, True, crease=25)


def handle(at, r, material, spokes, high):
    """A plain hand wheel of a valve."""
    x, y = at
    a = 2 * np.pi * np.arange(16) / 16
    tube(np.c_[x + r * np.cos(a), y + r * np.sin(a), np.full(16, high)], r * .085, material, 5, closed=True)
    turned_shaft(at, [(r * .13, 0), (r * .10, high - .02), (r * .20, high - .015), (r * .20, high + .015)], 7, 'steel')
    for k in range(spokes):
        t = 2 * math.pi * (k + .3) / spokes
        tube([(x, y, high), (x + r * math.cos(t), y + r * math.sin(t), high)], r * .055, material, 4)


def run_down(way, path, wide):
    """Residue that lies on a round wall: path is (radius, height, shift along the wall), wide its half width at each point."""
    rows = []
    for (r_, z, shift), w, ahead in zip(path, wide, np.gradient(np.asarray(path)[:, :2], axis=0)):
        out = np.array([-ahead[1], ahead[0]]) / max(np.linalg.norm(ahead), 1e-6)          # square to the wall, away from it
        row = []
        for side_, lift in ((-1, -.012), (-.62, .22), (0, .34), (.62, .22), (1, -.012)):
            t = way + (shift + side_ * w) / 2.5
            q = np.array([r_, z]) + out * (lift * w if lift > 0 else lift)
            row.append((q[0] * math.cos(t), q[0] * math.sin(t), q[1]))
        rows.append(row)
    middle = rows[len(rows) // 2][2]
    skin(rows, 'vat_slime', toward=(middle[0] * 9, middle[1] * 9, middle[2] + 3), around=False, crease=180)


def dial(at, r, base, needle=0.):
    x, y = at
    turned_shaft(at, [(r, base), (r, base + .05), (r * .93, base + .062), (r * .86, base + .062), (r * .85, base + .050)], 16, 'gunmetal', end=False)
    turned_shaft(at, [(r * .86, base + .049), (r * .02, base + .050)], 16, 'ad_cream')
    along = lambda a, b, w, z, m: put([(x + u * math.cos(t) - v * math.sin(t), y + u * math.sin(t) + v * math.cos(t), z) for u, v in ((a, -w), (b, -w), (b, w), (a, w))], [(0, 1, 2, 3)], m, toward=(x, y, 50))
    for k in range(7):
        t = math.radians(220 - 43 * k)
        along(r * .58, r * .78, r * .024, base + .0515, 'ad_black' if k < 5 else 'paint_red')
    t = math.radians(140 - needle)
    along(-r * .1, r * .64, r * .022, base + .0535, 'ad_black')


def drip(path, radii, sides=5):
    tube(np.asarray(path, float), np.asarray(radii, float), 'vat_slime', sides)


def puddle(x, y, size, pick, z=.004):
    n = 22
    a = 2 * np.pi * np.arange(n) / n
    r = size * (1 + .30 * np.sin(2 * a + pick.uniform(0, 6)) + .16 * np.sin(3 * a + pick.uniform(0, 6)) + .07 * np.sin(6 * a + pick.uniform(0, 6)))
    p = np.stack([x + r * np.cos(a), y + r * np.sin(a) * .8], 1)
    loft([np.c_[p, np.full(n, z - .003)], np.c_[(p - (x, y)) * .95 + (x, y), np.full(n, z + .008)], np.c_[(p - (x, y)) * .80 + (x, y), np.full(n, z + .012)]], 'vat_slime', False, True, crease=70)


def ladder(z0, z1, wide=.42):
    """Drawn on a wall: two flat uprights and rungs, standing off on brackets."""
    for x in (-wide / 2, wide / 2):
        box((x, (z0 + z1) / 2, .16), (.008, (z1 - z0) / 2, .030), 'steel_dark', chamfer=.003)
        for z in np.arange(z0 + .3, z1, 1.1):
            with Level(2): box((x, z, .075), (.006, .025, .075), 'steel_dark', chamfer=.002)
    for z in np.arange(z0 + .18, z1, .28):
        tube([(-wide / 2, z, .16), (wide / 2, z, .16)], .012, 'steel', 6)


# ---------------------------------------------------------------------------------------------------------------------
# The vats.
# ---------------------------------------------------------------------------------------------------------------------

def vat(number, x, y):
    side = 1 if x > 0 else -1
    pick = np.random.default_rng(number * 11)
    n = 60 if LEVEL[0] == 0 else 44
    with frame(x, y, 0, side):
        turned_shaft((0, 0), [(2.86, 0), (2.86, .16), (2.80, .22), (2.40, .22)], n, 'stone_dark', end=False, crease=30)
        turned_shaft((0, 0), [(2.42, .20), (2.42, .80), (2.42, 1.35), (2.42, 1.90), (2.42, 2.44)], n, 'steel', end=False)
        for z in (.42, 1.20, 1.98):
            turned_shaft((0, 0), [(2.42, z - .085), (2.515, z - .065), (2.515, z + .065), (2.42, z + .085)], n, 'gunmetal', end=False, crease=30)
            for k in range(20 if LEVEL[0] == 0 else 0):
                a = 2 * math.pi * k / 20
                lathe((2.512 * math.cos(a), 2.512 * math.sin(a), z), (math.cos(a), math.sin(a), 0), [(.026, 0), (.020, .016)], 6, 'steel', crease=20)
        for z in (.81, 1.59):                                                 # upright stays between the hoops
            for k in range(20):
                a = 2 * math.pi * (k + .5) / 20
                with Level(2):
                    box((2.452 * math.cos(a), 2.452 * math.sin(a), z), (.036, .022, .31), 'gunmetal', turned(z=math.degrees(a)), .006)
        turned_shaft((0, 0), [(2.42, 2.40), (2.54, 2.44), (2.60, 2.50), (2.60, 2.60), (2.565, 2.645), (2.36, 2.650), (2.315, 2.62)], n, 'gunmetal', end=False, crease=35)
        skin([ring(r, z, n) for r, z in ((2.317, 2.622), (2.300, 2.56), (2.300, 2.40), (2.300, FLUID - .25))], 'steel_rusty', toward=(0, 0, 1.5), crease=40)
        skin([ring(r, z, n) for r, z in ((2.299, FLUID + .11), (2.285, FLUID + .07), (2.27, FLUID - .02))], 'vat_slime', toward=(0, 0, 2.2), crease=70)
        for k in range(24 if LEVEL[0] == 0 else 0):
            a = 2 * math.pi * (k + .5) / 24
            turned_shaft((2.47 * math.cos(a), 2.47 * math.sin(a)), [(.028, 2.64), (.022, 2.664)], 6, 'steel', crease=20)
        for _ in range(11 - 3 * LEVEL[0]):                                    # residue that ran over the rim and down the side
            a, long, w = pick.uniform(0, 6.28), pick.uniform(.12, 1.7), pick.uniform(.045, .13)
            down = np.linspace(2.56, 2.56 - long, 9)
            wall_at = [(2.601 if z > 2.50 else 2.525 if min(abs(z - h) for h in (.42, 1.20, 1.98)) < .12 else 2.47, z) for z in down]
            path = np.array([(2.325, 2.655), (2.40, 2.655), (2.48, 2.654), (2.56, 2.652), (2.596, 2.622)] + wall_at)
            path = np.c_[path, np.r_[np.zeros(5), np.cumsum(pick.normal(0, .011, 9))]]
            width = np.r_[.10, .75, 1.25, 1.5, 1.35, 1.15, np.linspace(1., .42, 5), .50, .62, .12] * w
            run_down(a, path, width)
        for _ in range(3):
            a = pick.uniform(0, 6.28)
            puddle(3.15 * math.cos(a), 3.15 * math.sin(a), pick.uniform(.18, .42), pick)
        # the filling pipe from the main above, with its valve, and what hangs from its mouth
        pipe([(2.2, 0, 7.30), (2.2, 0, 4.55), (1.15, 0, 4.55), (1.15, 0, 3.32)], .16, 'copper_worn', 16 - 4 * LEVEL[0], .34, 6 - 2 * LEVEL[0])
        for at, way in (((2.2, 0, 6.6), (0, 0, 1)), ((2.2, 0, 5.05), (0, 0, 1)), ((1.15, 0, 3.75), (0, 0, 1))):
            flange(at, way, .16)
        ring_on((2.2, 0, 5.85), (0, 0, 1), .15, .235, .34, 'gunmetal', 16)
        with On((2.2, -.2, 5.85), (1, 0, 0), (0, 0, 1)):
            handle((0, 0), .24, 'paint_red', 5, .22)
        ring_on((1.15, 0, 3.32), (0, 0, -1), .10, .185, .06, 'gunmetal', 16)
        for k in range(5):
            a, long = pick.uniform(0, 6.28), pick.uniform(.12, .55)
            q = np.array([1.15 + .13 * math.cos(a), .13 * math.sin(a)])
            drip([(*q, 3.30), (*q, 3.24), (*q, 3.24 - long * .5), (*q, 3.24 - long * .85), (*q, 3.24 - long)], [.045, .032, .012, .020, .006])
        # the drain, low on the wall's side
        pipe([(2.40, .9, .62), (3.35, .9, .62), (3.35, .9, .10), (3.35, .9, -.05)], .11, 'tin', 14, .22, 5)
        flange((2.85, .9, .62), (1, 0, 0), .11)
        with On((3.05, .9, .73), (1, 0, 0), (0, 1, 0)):
            handle((0, 0), .13, 'paint_yellow', 4, .12)
        # what one reads and climbs, on the side of the catwalk
        with On((-2.52, 0, 0), (0, -1, 0), (0, 0, 1)):
            for dx in (-.42, .42):
                box((dx, 1.60, .01), (.02, .22, .03), 'steel_dark', chamfer=.004)
            pressed((0, 1.60), 1.10, .44, ((0, .03), (0, .040), (.005, .046), (.04, .046), (.045, .042)), 'sign_yellow', .05, 4)
            lettering(f'VAT {number}', (0, 1.49), .23, .0425, 'ad_black', .16, True)
        a = math.radians(212)
        q = np.array([math.cos(a), math.sin(a), 0])
        with On(q * 2.52, np.cross((0, 0, 1.), q), (0, 0, 1)):
            box((0, 1.6, .012), (.10, .26, .014), 'gunmetal', chamfer=.006)
            dial((0, 1.68), .12, .02, 60 + 30 * number)
            pipe([(0, 1.52, .05), (0, 1.20, .05)], .014, 'copper', 7, .02, 2)
        a = math.radians(140)
        q = np.array([math.cos(a), math.sin(a), 0])
        with On(q * 2.50, np.cross((0, 0, 1.), q), (0, 0, 1)):
            ladder(.24, 3.15)


def ring(r, z, n):
    a = 2 * np.pi * np.arange(n) / n
    return np.c_[r * np.cos(a), r * np.sin(a), np.full(n, z)]


def fluid(number, x, y):
    n = 40
    rows = [ring(r, 0., n) for r in (2.29, 1.9, 1.3, .6)]
    loft([q + (x, y, FLUID) for q in rows], 'vat_fluid', False, False, crease=80)
    p, f, *rest = PARTS.pop()
    f = f + [tuple(range(len(p) - n, len(p)))]
    put(p, f, 'vat_fluid', toward=(x, y, 50), crease=80)
    keep(f'fluid_{number}', (x, y, FLUID))


# ---------------------------------------------------------------------------------------------------------------------
# The catwalk.
# ---------------------------------------------------------------------------------------------------------------------

def deck(y, long=PIECE):
    """One length of the deck, its middle at y: two channel beams, cross bars, a grating, and striped boards at its edges."""
    y0, y1 = y - long / 2 + .006, y + long / 2 - .006
    for s in (-1, 1):
        section = [(0, -.02), (.075, -.02), (.080, -.026), (.080, -.034), (.014, -.044), (.014, -.206), (.080, -.216), (.080, -.224), (.075, -.230), (0, -.230)]
        loft([[(s * (REACH - .085 + a), v, DECK + b) for a, b in section] for v in (y0, y1)], 'gunmetal', crease=20)
        box((s * (REACH + .004), y, DECK + .055), (.007, (y1 - y0) / 2, .085), 'steel_dark', chamfer=.003)
        for face_ in (-1, 1):
            with On((s * (REACH + .004) + face_ * .0075, y, DECK + .055), (0, face_, 0), (0, 0, 1)):
                stripes(-(y1 - y0) / 2 + .01, (y1 - y0) / 2 - .01, -.075, .075, .0006)
        for v in np.arange(y0 + .12, y1, .42) if LEVEL[0] == 0 else ():
            lathe((s * (REACH + .009), v, DECK - .012), (s, 0, 0), [(.018, 0), (.014, .012)], 6, 'steel', crease=20)
    for v in (y0 + .05, y, y1 - .05):
        with Level(2 * LEVEL[0]): box((0, v, DECK - .10), (REACH - .085, .030, .050), 'gunmetal', chamfer=.005)
    each, cross = (.042, .12) if LEVEL[0] == 0 else (.054, .16)
    with Level(2): grating(-REACH + .010, REACH - .010, y0, y1, each, cross, .034, DECK)


def rail_piece(y, s, long=PIECE):
    """One length of railing on one side: posts at its ends, a hand rail, a knee rail."""
    y0, y1 = y - long / 2 + .012, y + long / 2 - .012
    x = s * (REACH - .030)
    sides = 10 - 3 * min(LEVEL[0], 1)
    tube([(x, y0, DECK + 1.08), (x, y, DECK + 1.08), (x, y1, DECK + 1.08)], .024, 'paint_yellow', sides)
    tube([(x, y0, DECK + .60), (x, y1, DECK + .60)], .018, 'paint_yellow', sides)
    for v in (y0 + .03, y1 - .03):
        tube([(x, v, DECK - .015), (x, v, DECK + 1.08)], .021, 'paint_yellow', sides)
        for z, r in ((1.08, .024), (.60, .018)) if LEVEL[0] == 0 else ():
            hoop((x, v, DECK + z), (0, 1, 0), r, .010, .07, 'gunmetal', sides)
        with Level(2 * LEVEL[0]):
            box((x, v, DECK + .012), (.045, .042, .008), 'gunmetal', chamfer=.003)
        for a in (-1, 1) if LEVEL[0] == 0 else ():
            lathe((x + a * .031, v, DECK + .019), (0, 0, 1), [(.009, 0), (.007, .008)], 6, 'steel', crease=20)


def trestle(y):
    """The steel frame that carries the catwalk."""
    for s in (-1, 1):
        x = s * (REACH - .04)
        for dx, w, d in ((0, .008, .085), (-.085, .085, .008), (.085, .085, .008)):
            box((x, y + dx, (DECK - .24) / 2), ((w if dx == 0 else .07), (.085 if dx == 0 else .008), (DECK - .24) / 2), 'gunmetal', chamfer=.003)
        box((x, y, .012), (.17, .17, .014), 'steel_dark', chamfer=.004)
        for a in (-1, 1):
            for b in (-1, 1):
                with On((x + a * .125, y + b * .125, .026), **FLOOR):
                    bolt((0, 0), .018, .024, 'steel')
        way = np.array([-s * 1.0, 0, 1.0]) / 2 ** .5
        box((s * (REACH - .40), y, DECK - .62), (.028, .040, .50), 'gunmetal', turned(y=-s * 45), .006)
    box((0, y, DECK - .30), (REACH + .10, .09, .065), 'gunmetal', chamfer=.010)
    for s in (-1, 1):
        tube([(-s * (REACH - .05), y + s * .012, .35), (s * (REACH - .05), y + s * .012, 2.9)], .020, 'steel_dark', 7)


def platform():
    """A round stage beside the catwalk, over the edge of a vat, with a red lamp under it."""
    x, y = PLATFORM
    r, z = 1.52, DECK
    n = 48
    with On((x, y, 0), **FLOOR):
        turned_shaft((0, 0), [(r - .06, z - .24), (r, z - .23), (r + .01, z - .22), (r + .01, z + .035), (r, z + .045), (r - .05, z + .045), (r - .06, z + .035), (r - .06, z + .004)], n, 'steel_dark', end=False, crease=30)
        turned_shaft((0, 0), [(r - .055, z - .008), (r - .055, z + .004), (r - .30, z + .006), (r - .31, z - .001)], n, 'steel', end=False, crease=30)
        for k in range(24):                                                   # stripes on its rim
            a = 2 * math.pi * np.array([k, k + .25, k + .5]) / 24
            slant = .035
            skin([[((r + .0115) * math.cos(t + d), (r + .0115) * math.sin(t + d), h) for t in a] for h, d in ((z - .21, 0), (z + .03, slant))], 'paint_yellow', toward=(40 * math.cos(a[1]), 40 * math.sin(a[1]), z), around=False)
            skin([[(q * math.cos(t), q * math.sin(t), z + .0068 - .0012 * (q - r + .30) / .25) for t in a] for q in (r - .295, r - .06)], 'paint_yellow', toward=(0, 0, 50), around=False)
        # chequered plate in the middle, in six sectors
        for k in range(6):
            a = np.radians(np.linspace(60 * k + .4, 60 * k + 59.6, 7))
            plate_ = np.array([(.16 * math.cos(a[0]), .16 * math.sin(a[0]))] + [((r - .32) * math.cos(t), (r - .32) * math.sin(t)) for t in a] + [(.16 * math.cos(a[-1]), .16 * math.sin(a[-1]))])
            sheet([plate_], z - .012, z, 'steel')
            m = math.radians(60 * k + 30)
            box((.62 * math.cos(m), .62 * math.sin(m), z - .13), (.62, .035, .09), 'gunmetal', turned(z=60 * k + 30), .008)
        turned_shaft((0, 0), [(.165, z - .22), (.165, z + .002), (.15, z + .012), (.06, z + .012), (.055, z + .03), (.01, z + .034)], 20, 'gunmetal')
        for i in range(17):
            for j in range(17):
                p = np.array([(i - 8) * .135, (j - 8) * .135])
                if not .22 < np.hypot(*p) < r - .38:
                    continue
                way = np.array([1, 1 if (i + j) % 2 else -1]) / 2 ** .5
                a, b = way * .036, np.array([-way[1], way[0]]) * .010
                put([(*(p + a), z), (*(p + b), z), (*(p - a), z), (*(p - b), z), (*(p + a * .4), z + .004), (*(p - a * .4), z + .004)], [(0, 1, 4), (1, 2, 5, 4), (2, 3, 5), (3, 0, 4, 5)], 'steel', toward=(*p, 50), crease=10)
        # the railing, open toward the vat and toward the catwalk
        for a0, a1 in ((35, 143), (217, 325)):
            a = np.radians(np.linspace(a0, a1, 15))
            for h, w in ((1.08, .024), (.60, .018)):
                tube(np.c_[(r - .06) * np.cos(a), (r - .06) * np.sin(a), np.full(15, z + h)], w, 'paint_yellow', 10)
            for t in a[::7]:
                tube([((r - .06) * math.cos(t), (r - .06) * math.sin(t), z + h) for h in (.0, 1.08)], .022, 'paint_yellow', 10)
                ring_on(((r - .06) * math.cos(t), (r - .06) * math.sin(t), z + 1.06), (0, 0, 1), .015, .035, .05, 'gunmetal', 10)
        # one thick leg and three stays
        turned_shaft((-.55, 0), [(.30, 0), (.30, .03), (.17, .05), (.15, .09), (.15, z - .52), (.24, z - .28), (.34, z - .23)], 20, 'gunmetal')
        for k in range(8):
            a = math.pi * k / 4
            bolt((-.55 + .245 * math.cos(a), .245 * math.sin(a)), .020, .022, 'steel', base=.03)
        for a in (-50, 50, 180):
            t = math.radians(a)
            tube([(-.55 + .12 * math.cos(t), .12 * math.sin(t), z - 1.15), (-.0 + 1.1 * math.cos(t), 1.1 * math.sin(t), z - .22)] if a != 180 else [(-.67, 0, z - 1.15), (-1.25, 0, z - .22)], .035, 'gunmetal', 8)
        # the red lamp's housing
        ring_on((.45, 0, z - .24), (0, 0, -1), .13, .185, .07, 'gunmetal', 20)
        for k in range(3):
            t = math.pi * k / 3
            q = np.array([math.cos(t), math.sin(t)])
            c = np.array([.45, 0])
            tube([(*(c - q * .165), z - .30), (*(c - q * .15), z - .37), (*(c - q * .08), z - .415), (*c, z - .425), (*(c + q * .08), z - .415), (*(c + q * .15), z - .37), (*(c + q * .165), z - .30)], .006, 'steel', 5)
        pipe([(.45, .15, z - .27), (.45, .5, z - .27), (-.55, .5, z - .27), (-.55, .17, z - .6), (-.55, .17, .1)], .016, 'rubber', 7, .08, 4)
        # residue
        pick = np.random.default_rng(5)
        for _ in range(9):
            t, long = pick.uniform(-1.2, 1.2), pick.uniform(.15, .7)
            q = np.array([math.cos(t), math.sin(t)]) * (r - .01)
            drip([(*q, z - .20), (*q, z - .25), (*q, z - .25 - long * .5), (*q, z - .25 - long * .84), (*q, z - .25 - long)], [.030, .022, .008, .016, .004])
    glass = len(PARTS)
    with On((x + .45, y, z - .25), (1, 0, 0), (0, -1, 0)):
        turned_shaft((0, 0), [(.128, .0), (.128, .07), (.105, .125), (.06, .152), (.01, .160)], 18, 'lamp_glow.red', crease=80)
    piece = PARTS[glass:]
    del PARTS[glass:]
    LAMPS.append(('red_1', np.array([x + .45, y, z - .34]), piece))


# ---------------------------------------------------------------------------------------------------------------------
# The claw and its crane.
# ---------------------------------------------------------------------------------------------------------------------

HEAD = 7.55                                                                   # height of the head at which the cable ends


def crane():
    for s in (-1, 1):                                                         # the bridge: two girders with ribs, a walk rail for the trolley
        box((0, s * .34, RAIL), (9.35, .012, .26), 'paint_yellow', chamfer=.004)
        for z in (-.27, .27):
            box((0, s * .34, RAIL + z), (9.35, .10, .014), 'paint_yellow', chamfer=.005)
        for x in np.arange(-9., 9.1, .9):
            for t in (-1, 1):
                with Level(2): box((x, s * .34 + t * .052, RAIL), (.008, .040, .255), 'paint_yellow')
        with On((0, s * .444, RAIL), (-s, 0, 0), (0, 0, 1)):
            stripes(-9.3, -7.4, -.284, -.258, 0, 'ad_black')
        box((s * 9.32, 0, RAIL + .02), (.16, .62, .20), 'gunmetal', chamfer=.02)
        for t in (-1, 1):                                                     # wheels on the runway
            lathe((s * 9.60 - .05, t * .62, RAIL + .10), (1, 0, 0), [(.05, -.02), (.17, -.01), (.19, .0), (.19, .02), (.155, .03), (.155, .10), (.05, .11)], 20, 'steel', start=True)
    for x in (-4.6, 4.6):
        box((x, 0, RAIL + .20), (.05, .33, .04), 'paint_yellow', chamfer=.006)
    with On((3.0, -.454, RAIL - .02), (1, 0, 0), (0, 0, 1)):
        lettering('CLAW 3 TONS', (0, -.09), .22, .0, 'ad_black', .16, True)
    keep('claw_rail', (0, 0, RAIL))
    # the trolley hangs on the lower flanges
    z = RAIL - .42
    for s in (-1, 1):
        box((0, s * .22, z), (.52, .012, .17), 'gunmetal', chamfer=.005)
        for x in (-.36, .36):
            lathe((x, s * .235, z + .145), (0, s, 0), [(.03, -.005), (.085, .0), (.095, .008), (.08, .018), (.08, .075), (.03, .08), (.028, .10), (.01, .102)], 18, 'steel')
        for x in (-.44, -.2, .2, .44):
            with On((x, s * .232, z - .09), (-s, 0, 0), (0, 0, 1)):
                bolt((0, 0), .018, .014, 'steel')
    for x in (-.5, .5):
        box((x, 0, z), (.014, .22, .15), 'gunmetal', chamfer=.005)
    lathe((0, -.19, z - .02), (0, 1, 0), [(.17, 0), (.17, .02), (.12, .03)] + [(.12 + .010 * (k % 2), .04 + k * .0125) for k in range(24)] + [(.12, .35), (.17, .36), (.17, .38)], 22, 'steel', start=True, crease=30)
    lathe((.34, -.17, z - .05), (0, 1, 0), [(.10, 0), (.115, .02)] + [(.125 if k % 2 else .108, .04 + k * .016) for k in range(16)] + [(.11, .31), (.06, .33)], 16, 'paint_green', start=True, crease=25)
    box((-.33, 0, z - .02), (.12, .16, .12), 'lorry_grey', chamfer=.015)
    keep('claw_trolley', (0, 0, z))
    top = z - .14
    for x, y in ((-.075, -.03), (.075, .03)):
        tube([(x, y, top), (x, y, (top + HEAD) / 2), (x, y, HEAD + .30)], .014, 'steel', 7)
    t = np.linspace(0, 1, 130)
    tube(np.c_[.16 + .055 * np.cos(t * 2 * np.pi * 16), .055 * np.sin(t * 2 * np.pi * 16), top + (HEAD + .20 - top) * t], .010, 'rubber', 5)
    keep('claw_cable', (0, 0, top))
    # the head
    with On((0, 0, HEAD), **FLOOR):
        turned_shaft((0, 0), [(.05, .34), (.12, .33), (.13, .30), (.13, .20), (.20, .17), (.30, .12), (.32, .08), (.32, -.08), (.29, -.12), (.17, -.16), (.15, -.26), (.12, -.30), (.02, -.31)][::-1], 28, 'paint_yellow', start=True, crease=30)
        turned_shaft((0, 0), [(.322, -.045), (.330, -.040), (.330, .040), (.322, .045)], 28, 'gunmetal', end=False, crease=30)
        for k in range(12):
            a = 2 * math.pi * (k + .5) / 12
            lathe((.328 * math.cos(a), .328 * math.sin(a), 0), (math.cos(a), math.sin(a), 0), [(.017, 0), (.014, .012)], 6, 'steel')
        for k in range(3):                                                    # ears that hold the hinges
            a = 2 * math.pi * k / 3 + math.pi / 2
            q = turned(z=math.degrees(a))
            for s in (-1, 1):
                c = np.asarray(q) @ np.array([.36, s * .075, -.02])
                box(c, (.10, .016, .085), 'gunmetal', q, .010)
        for s in (-1, 1):
            box((s * .075, 0, .36), (.012, .05, .075), 'gunmetal', chamfer=.006)
        lathe((-.10, 0, .38), (1, 0, 0), [(.022, 0), (.022, .20)], 10, 'steel', start=True)
    keep('claw_head', (0, 0, HEAD))
    for k in range(3):
        talon(k)


def talon(k):
    """One finger: a forged arm of two cheeks, a ram, and a worn tip. It hangs half open."""
    a = 2 * math.pi * k / 3 + math.pi / 2
    out, across = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
    hinge = np.array([0, 0, HEAD - .02]) + out * .40
    spine = curve([(0, 0), (.26, -.10), (.44, -.38), (.46, -.74), (.30, -1.06), (.02, -1.24)], .10)
    n = len(spine)
    way = np.gradient(spine, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    nor = np.stack([way[:, 1], -way[:, 0]], 1)
    t = np.linspace(0, 1, n)
    thick = np.interp(t, (0, .12, .35, .7, 1), (.062, .085, .092, .062, .010))
    wide = np.interp(t, (0, .2, .6, .9, 1), (.052, .058, .070, .060, .022))
    at = lambda u, v, w: hinge + out * u + np.array([0, 0, 1.]) * w + across * v
    for lo, hi, m in ((0, int(n * .74), 'paint_yellow'), (int(n * .74), n - 1, 'steel')):
        rings = []
        grow = 1. if m == 'paint_yellow' else 1.12
        for i in range(lo, hi + 1):
            c, q, h, w = spine[i], nor[i], thick[i] * grow, wide[i] * grow
            section = [(-w * .75, -h), (w * .75, -h), (w, -h * .7), (w, -h * .25), (w * .72, -h * .1), (w * .72, h * .1), (w, h * .25), (w, h * .7), (w * .75, h), (-w * .75, h), (-w, h * .7), (-w, h * .25), (-w * .72, h * .1), (-w * .72, -h * .1), (-w, -h * .25), (-w, -h * .7)]
            rings.append([at(c[0] + q[0] * e, v, c[1] + q[1] * e) for v, e in section])
        loft(rings, m, True, True, crease=35)
    lathe(at(0, -.115, 0), across, [(.030, 0), (.045, .006), (.045, .022), (.030, .026), (.030, .204), (.045, .208), (.045, .224), (.030, .23)], 14, 'steel', start=True)
    for i in (int(n * .22), int(n * .52), int(n * .80)):
        c = spine[i]
        for s in (-1, 1):
            lathe(at(c[0], s * wide[i] * .72, c[1]), across * s, [(.026, 0), (.026, .02), (.018, .032)], 8, 'steel')
    a0, a1 = at(.10, 0, .22), at(.40, 0, -.22)                                 # the ram above the arm
    mid = a0 + (a1 - a0) * .62
    lathe(a0, mid - a0, [(.030, -.01), (.042, 0), (.042, float(np.linalg.norm(mid - a0)) - .02), (.034, float(np.linalg.norm(mid - a0)))], 14, 'gunmetal', start=True)
    lathe(mid, a1 - mid, [(.020, -.02), (.020, float(np.linalg.norm(a1 - mid)))], 10, 'steel')
    lathe(a1 - across * .05, across, [(.032, 0), (.032, .10)], 12, 'gunmetal', start=True)
    lathe(a0 - across * .05, across, [(.032, 0), (.032, .10)], 12, 'gunmetal', start=True)
    box((a0 + at(.02, 0, .04)) / 2, (.016, .022, .12), 'gunmetal', turned(z=math.degrees(a)) @ turned(y=26), .005)
    pipe([a0 + across * .045, a0 + across * .09 + (0, 0, .05), a0 - out * .22 + across * .08 + (0, 0, .10), a0 - out * .34 + (0, 0, .02)], .010, 'rubber', 6, .06, 4)
    keep(f'claw_{k + 1}', hinge, extras=dict(axis=[float(across[0]), 0., float(-across[1])]))


# ---------------------------------------------------------------------------------------------------------------------
# Machines.
# ---------------------------------------------------------------------------------------------------------------------

def pump(x, y, side, m='paint_green'):
    with frame(x, y, 0, side):
        with Level(1): box((0, 0, .10), (.52, 1.05, .10), 'stone_dark', chamfer=.02)
        for a in (-1, 1):
            box((a * .30, 0, .25), (.05, .95, .05), 'gunmetal', chamfer=.008)
        lathe((0, -.92, .68), (0, 1, 0), [(.10, 0), (.26, .01), (.30, .05), (.30, .10), (.27, .101), (.27, .879), (.30, .88), (.31, .90), (.28, .95), (.08, .97), (.05, .98), (.05, 1.18), (.12, 1.19), (.12, 1.28), (.05, 1.29), (.05, 1.40)], 16, m, start=True, crease=30)
        finned((0, -.80, .68), (0, 1, 0), .285, .345, .75, 22, m)
        for v in (-.72, -.18):
            box((0, v, .38), (.24, .05, .10), 'gunmetal', chamfer=.010)
        box((.0, -.45, 1.06), (.13, .15, .075), 'gunmetal', chamfer=.015)
        lathe((0, .46, .68), (0, 1, 0), [(.12, 0), (.40, .02), (.46, .07), (.46, .25), (.40, .30), (.20, .32), (.17, .36), (.17, .46)], 24, 'iron', start=True, crease=30)
        for k in range(10):
            t = 2 * math.pi * k / 10
            lathe((.41 * math.cos(t), .755, .68 + .41 * math.sin(t)), (0, 1, 0), [(.022, 0), (.018, .018)], 6, 'steel')
        pipe([(.30, .62, .68), (.30, .62, 1.30), (.30, .62, 2.55), (1.1, .62, 2.55)], .11, 'tin', 14, .22, 5)
        flange((.30, .62, 1.35), (0, 0, 1), .11)
        flange((0, .95, .68), (0, 1, 0), .13)
        pipe([(0, .92, .68), (0, 1.30, .68), (0, 1.30, .0)], .13, 'tin', 14, .22, 5)
        pipe([(.12, -.45, 1.08), (.45, -.45, 1.08), (.45, -.45, .05)], .018, 'rubber', 7, .08, 4)


def boiler(x, y, side, r=.72, h=3.7, m='iron_brown'):
    with frame(x, y, 0, side):
        for a in (-1, 1):
            for b in (-1, 1):
                box((a * r * .62, b * r * .62, .26), (.055, .055, .26), 'gunmetal', chamfer=.008)
        turned_shaft((0, 0), [(.10, .34), (r * .55, .38), (r * .88, .50), (r, .68), (r, 1.4), (r, 2.2), (r, h - .5), (r * .88, h - .30), (r * .55, h - .17), (.12, h - .13)], 28, m, start=True, crease=30)
        for z in (.80, 1.75, 2.70):
            turned_shaft((0, 0), [(r, z - .05), (r + .025, z - .04), (r + .025, z + .04), (r, z + .05)], 26, 'gunmetal', end=False, crease=30)
        with On((-r + .01, 0, 1.28), (0, -1, 0), (0, 0, 1)):                    # a manhole
            turned_shaft((0, 0), [(.29, 0), (.29, .05), (.27, .06), (.25, .06), (.25, .085), (.235, .10), (.02, .11)], 24, 'gunmetal')
            for k in range(10):
                t = 2 * math.pi * k / 10
                bolt((.27 * math.cos(t), .27 * math.sin(t)), .018, .02, 'steel', base=.058)
            tube([(-.09, 0, .10), (-.08, 0, .17), (.08, 0, .17), (.09, 0, .10)], .014, 'steel', 7)
        with On((-r - .02, 0, 2.2), (0, -1, 0), (0, 0, 1)):
            for d in (-.2, .2):
                dial((d, 0), .12, .0, 90 * d + 60)
        pipe([(0, 0, h - .16), (0, 0, h + .55), (r + .8, 0, h + .55)], .10, 'copper_worn', 14, .22, 5)
        flange((0, 0, h + .05), (0, 0, 1), .10)
        pipe([(.2, r * .8, .75), (.2, r + .3, .75), (.2, r + .3, .02)], .06, 'tin', 12, .12, 4)


def cabinets(x, y, side, count=3):
    """A row of switch cupboards that looks toward the hall."""
    with frame(x, y, 0, side):
        wide = .86
        box((0, 0, .06), (.36, count * wide / 2 + .02, .06), 'gunmetal', chamfer=.008)
        for i in range(count):
            v = (i - (count - 1) / 2) * wide
            with Level(1): box((0, v, 1.12), (.33, wide / 2 - .006, 1.0), 'lorry_grey', chamfer=.012)
            with On((-.33, v, 0), (0, -1, 0), (0, 0, 1)):
                pressed((0, .72), wide - .10, 1.05, ((0, 0), (0, .012), (.008, .020), (.05, .020), (.06, .014)), 'lorry_grey', .03)
                for k in range(6):
                    with Level(2): box((0, .36 + k * .055, .018), (.22, .008, .008), 'gunmetal', turned(x=-30), .002)
                box((.30, .92, .04), (.014, .08, .022), 'steel', chamfer=.005)
                pressed((0, 1.68), wide - .10, .76, ((0, 0), (0, .010), (.006, .014)), 'gunmetal', .02)
                if i % 3 == 0:
                    for c in range(2):
                        dial((-.18 + c * .36, 1.86), .13, .012, 40 + 50 * c + 20 * i)
                    for c in range(5):
                        turned_shaft((-.26 + c * .13, 1.52), [(.028, .013), (.028, .035), (.018, .045), (.004, .048)], 10, ('paint_red', 'eye_green', 'paint_yellow', 'eye_green', 'paint_red')[c])
                elif i % 3 == 1:
                    for c in range(3):
                        for d in range(3):
                            box((-.22 + c * .22, 1.48 + d * .19, .022), (.050, .062, .012), 'ad_black', chamfer=.004)
                            box((-.22 + c * .22, 1.48 + d * .19 + (.02 if (c + d) % 3 else -.02), .045), (.012, .030, .018), 'paint_red' if (c * d) == 2 else 'ad_cream', chamfer=.004)
                else:
                    dial((0, 1.80), .20, .012, 110)
                    lettering('PRESSURE', (0, 1.46), .07, .014, 'ad_cream', .15, True)
            for a in (-.14, .14):
                pipe([(.10, v + a, 2.10), (.10, v + a, 2.45), (.42, v + a, 2.45), (.42, v + a, 6.3)], .034, 'steel_dark', 9, .12, 4)


def mixer(x, y, side, number):
    """The block between two vats: a tank lying on its cradle, a gearbox with its motor, and a bundle of pipes."""
    with frame(x, y, 0, side):
        box((0, 0, .15), (1.55, 1.75, .15), 'stone_dark', chamfer=.03)
        for v in (-1.05, .25):
            box((.35, v, .62), (.72, .10, .36), 'gunmetal', chamfer=.02)
        lathe((.35, -1.62, 1.55), (0, 1, 0), [(.10, 0), (.50, .04), (.74, .14), (.84, .30), (.85, .9), (.85, 1.5), (.84, 2.10), (.74, 2.26), (.50, 2.36), (.10, 2.40)], 36, 'iron_brown', start=True, crease=30)
        for v in (-1.22, -.42, .38):
            lathe((.35, v - .05, 1.55), (0, 1, 0), [(.85, 0), (.885, .01), (.885, .09), (.85, .10)], 36, 'gunmetal', end=False, crease=30)
        with On((.35 - .80, -.42, 1.75), (0, -1, 0), (0, 0, 1)):
            dial((0, 0), .16, .05, 70 + 25 * number)
        pipe([(.35, -.80, 2.38), (.35, -.80, 3.2), (.35, -2.2, 3.2), (4.05, -2.2, 3.2), (4.05, -2.2, 5.46)], .11, 'paint_red', 14, .24, 5)
        flange((.35, -.80, 2.62), (0, 0, 1), .12)
        pipe([(.35, .0, 2.38), (.35, .0, 3.65), (4.10, .0, 3.65), (4.10, .0, 5.80)], .07, 'copper', 12, .18, 5)
        for x_, v, z in ((1.9, -2.2, 3.05), (1.9, 0, 3.55)):                  # hung from the wall
            box((x_ + 1.35, v, z), (1.36, .03, .03), 'gunmetal', chamfer=.006)
        hoop((4.05, -2.2, 5.0), (0, 0, 1), .11, .03, .08, 'gunmetal', 14)
        hoop((4.10, 0, 5.3), (0, 0, 1), .07, .025, .07, 'gunmetal', 12)
        flange((.35, .0, 2.60), (0, 0, 1), .08)
        # the gearbox: a cast case in two halves, ribbed, bolted together at its middle, with the motor standing on it
        box((-.35, 1.25, .56), (.46, .35, .25), 'paint_green', chamfer=.045)
        box((-.35, 1.25, 1.03), (.46, .35, .20), 'paint_green', chamfer=.075)
        box((-.35, 1.25, .815), (.53, .42, .026), 'gunmetal', chamfer=.008)
        box((-.35, 1.25, .325), (.55, .42, .030), 'gunmetal', chamfer=.010)
        for a in np.linspace(-.44, .44, 5):
            for b in (-.385, .385):
                lathe((-.35 + a * 1.06, 1.25 + b, .775), (0, 0, 1), [(.020, 0), (.020, .085)], 6, 'steel', start=True)
        for a in (-.30, 0, .30):
            for b in (-1, 1):
                box((-.35 + a, 1.25 + b * .365, .58), (.018, .030, .22), 'paint_green', chamfer=.008)
        lathe((-.35, 1.25, 1.22), (0, 0, 1), [(.27, 0), (.27, .04), (.17, .055), (.17, .15), (.25, .16), (.27, .18), (.27, .22), (.24, .221), (.24, .82), (.27, .821), (.27, .86), (.25, .92), (.18, .95), (.04, .955)], 24, 'paint_green', crease=30)
        finned((-.35, 1.25, 1.46), (0, 0, 1), .235, .285, .56, 20, 'paint_green')
        box((-.62, 1.25, 1.72), (.075, .11, .10), 'gunmetal', chamfer=.012)
        lathe((-.35, .88, .78), (0, -1, 0), [(.07, 0), (.07, .30), (.15, .31), (.15, .42), (.06, .43)], 16, 'steel')
        pipe([(-.85, 1.25, .9), (-1.25, 1.25, .9), (-1.25, 1.25, .12), (-1.25, -1.4, .12), (-1.75, -1.4, .04), (-4.40, -1.4, .04), (-4.40, -1.4, -.05)], .035, 'rubber', 8, .12, 4)
        pipe([(-1.1, -1.55, .30), (-1.1, -1.55, 1.15)], .03, 'steel_dark', 8)
        with On((-1.1, -1.55, 1.15), (0, -1, 0), (-.5, 0, .866)):
            box((0, 0, .03), (.26, .19, .03), 'lorry_grey', chamfer=.010)
            for k in range(3):
                turned_shaft((-.14 + k * .14, .05), [(.032, .06), (.032, .078), (.022, .088)], 12, ('paint_red', 'eye_green', 'ad_black')[k])
            lettering(f'MIX {number}', (0, -.12), .075, .06, 'ad_cream', .15, True)


# ---------------------------------------------------------------------------------------------------------------------
# The hall.
# ---------------------------------------------------------------------------------------------------------------------

def slabs():
    for i in range(8):
        for j in range(4):
            x0, x1 = -WIDE + j * 5.5, -WIDE + (j + 1) * 5.5
            y0, y1 = -LONG + i * 5, -LONG + (i + 1) * 5
            us = np.r_[x0 + .006, x0 + .03, np.linspace(x0 + .03, x1 - .03, 7)[1:-1], x1 - .03, x1 - .006]
            vs = np.r_[y0 + .006, y0 + .03, np.linspace(y0 + .03, y1 - .03, 7)[1:-1], y1 - .03, y1 - .006]
            U, V = np.meshgrid(us, vs)
            p = np.stack([U, V, 0 * U], -1)
            p[..., 2] = np.minimum(ragged(p, 1.6, .010, 5.), 0)
            p[0, :, 2] = p[-1, :, 2] = p[:, 0, 2] = p[:, -1, 2] = -.02
            skin(p, 'stone', toward=(x0, y0, 50), around=False, crease=34)
    box((0, 0, -.06), (WIDE, LONG, .03), 'stone_dark', chamfer=.002)


def wall(side):
    """A long wall: columns, concrete below, ribbed sheets above, a gallery of ducts and cable trays."""
    with On((side * WIDE, 0, 0), (0, -side, 0), (0, 0, 1)):
        for i in range(8):
            c = -LONG + 2.5 + 5 * i
            us, vs = np.linspace(c - 2.48, c + 2.48, 8), np.r_[0, .12, .6, 1.2, 1.9, 2.6, 3.2, 3.28]
            U, V = np.meshgrid(us, vs)
            p = np.stack([U, V, .02 + 0 * U], -1)
            p[..., 2] += ragged(p, 1.3, .012, 9. + side)
            p[-1, :, 2] = -.05
            skin(p, 'stone', toward=(c, 1.5, 50), around=False, crease=34)
            skin([np.c_[p[3, :, 0], np.full(8, h), np.full(8, .040)] for h in (1.22, 1.34)], 'yellow_faded', toward=(c, 1.3, 50), around=False)
            box((c, 3.36, .06), (2.25, .07, .09), 'gunmetal', chamfer=.015)
            LEVEL[0] = 1
            sheeting(c - 2.5, c + 2.5, 3.40, 8.45, 13, 3)
            box((c, 8.5, .05), (2.25, .09, .08), 'gunmetal', chamfer=.015)
            LEVEL[0] = 2
            sheeting(c - 2.5, c + 2.5, 8.55, HIGH + .05, 11, 2)
            LEVEL[0] = 2
        for i in range(9):
            c = -LONG + 5 * i
            c = np.clip(c, -LONG + .2, LONG - .2)
            for dx, z, w, d in ((0, .20, .012, .20), (0, .02, .20, .016), (0, .40, .20, .016)):
                box((c + dx, 6.9, z), (w, 6.9, d), 'rust_dark', chamfer=.004)
            for h in (.35, 3.4, 6.2, 8.5):
                pressed((c, h), .36, .42, ((0, .414), (.004, .430)), 'gunmetal', .02, 1)
                for a in (-.13, .13) if h < 7 else ():
                    for b in (-.15, .15):
                        turned_shaft((c + a, h + b), [(.022, .43), (.018, .446)], 5, 'steel', crease=20)
            box((c, .06, .22), (.30, .06, .26), 'stone_dark', chamfer=.02)
            if 0 < i < 8:                                                     # brackets for the runway
                box((c, RAIL - .52, .80), (.05, .16, .60), 'gunmetal', chamfer=.012)
                box((c, RAIL - .84, .56), (.035, .035, .40), 'gunmetal', turned(x=-32), .008)
    x = side * (WIDE - 1.42)                                                  # the runway of the crane
    for z, w, h in ((RAIL - .34, .11, .014), (RAIL - .18, .012, .16), (RAIL - .02, .11, .014)):
        box((x, 0, z - .06), (w, LONG - .3, h), 'gunmetal', chamfer=.004)
    box((x, 0, RAIL - .05), (.032, LONG - .3, .025), 'steel', chamfer=.006)
    ys = np.array([-LONG, 0, LONG])
    line = lambda x_, z, r, m, sides: tube(np.c_[np.full(3, side * x_), ys, np.full(3, z)], r, m, sides)
    line(8.4, 7.40, .24, 'copper_worn', 20)                                   # the main that feeds the vats
    line(10.35, 5.0, .15, 'tin', 14)
    line(10.45, 5.48, .09, 'paint_red', 12)
    line(10.50, 5.80, .06, 'copper', 10)
    line(10.0, 10.1, .52, 'tin', 24)                                          # the air duct
    for y in np.arange(-LONG + 2.5, LONG, 5.):
        with Level(1): flange((side * 8.4, y + .9, 7.40), (0, 1, 0), .24, sides=20)
        hoop((side * 10.0, y, 10.1), (0, 1, 0), .52, .04, .06, 'gunmetal', 24)
        for x_, z, r in ((10.35, 5.0, .15), (10.45, 5.48, .09), (10.50, 5.80, .06)):
            box((side * (x_ + WIDE) / 2, y, z - r - .02), ((WIDE - x_) / 2 + r * .8, .03, .02), 'gunmetal', chamfer=.005)
    for y in np.arange(-LONG + 5, LONG, 5.):                                  # hangers of the main
        box((side * (8.4 + WIDE) / 2, y, 7.74), ((WIDE - 8.4) / 2, .05, .05), 'gunmetal', chamfer=.010)
        hoop((side * 8.4, y, 7.40), (0, 1, 0), .24, .035, .08, 'gunmetal', 20)
        box((side * 8.4, y, 7.68), (.02, .03, .04), 'gunmetal', chamfer=.005)
    pick = np.random.default_rng(21 + side)
    LEVEL[0] = 0
    for k in range(5):                                                        # cables slung from column to column
        y = np.linspace(-LONG + .3, LONG - .3, 41)
        s = np.abs(np.sin((y + LONG) / 5 * math.pi))
        tube(np.c_[np.full(41, side * (WIDE - .50 - .035 * k)), y, 6.55 - .06 * k - s * pick.uniform(.18, .55)], pick.uniform(.016, .030), ('rubber', 'ad_black', 'rubber', 'glove_red', 'rubber')[k], 5)


def end_wall(s):
    """A short wall with the door through which the catwalk leaves, and a ventilator above."""
    with On((0, s * LONG, 0), (s, 0, 0), (0, 0, 1)):
        us, vs = np.linspace(-WIDE, WIDE, 24), np.r_[0, .12, .6, 1.2, 1.9, 2.6, 3.2]
        U, V = np.meshgrid(us, vs)
        p = np.stack([U, V, .02 + 0 * U], -1)
        p[..., 2] += ragged(p, 1.3, .012, 19. + s)
        skin(p, 'stone', toward=(0, 1.5, 50), around=False, crease=34)
        LEVEL[0] = 1
        for a, b in ((-WIDE, -5.6), (-5.6, -1.5), (1.5, 5.6), (5.6, WIDE)):
            sheeting(a, b, 3.18, 8.45, max(7, round((b - a) * 2.6)), 3)
        sheeting(-1.5, 1.5, 6.88, 8.45, 8, 1)
        LEVEL[0] = 2
        for a, b in ((-WIDE, -5.6), (-5.6, 5.6), (5.6, WIDE)):
            sheeting(a, b, 8.55, HIGH + .05, round((b - a) * 2.2), 2)
        LEVEL[0] = 0
        box((0, 8.5, .07), (WIDE, .10, .10), 'gunmetal', chamfer=.015)
        for x in (-5.6, -1.5, 1.5, 5.6):
            top = HIGH if abs(x) > 2 else 8.5
            box((x, top / 2, .13), (.14, top / 2, .12), 'rust_dark', chamfer=.012)
        box((0, 3.32, .10), (1.5, .12, .10), 'gunmetal', chamfer=.012)
        box((0, 5.25, -.02), (1.4, 1.75, .02), 'steel_dark', chamfer=.004)
        outer, inner = rounded(2.4, 2.75, .30, 5, (0, 5.26)), rounded(1.72, 2.24, .20, 5, (0, 5.12))
        sheet([outer, inner], .0, .16, 'gunmetal')
        for q in rounded(2.06, 2.50, .25, 4, (0, 5.20))[::2]:
            bolt(q, .026, .018, 'steel', base=.16)
        pressed((0, 5.12), 1.72, 2.24, ((0, .0), (.0, .03), (.08, .035), (.10, .06), (.13, .066)), 'paint_green', .20, 5)
        for z in (4.55, 5.70):
            pressed((0, z), 1.2, .09, ((0, .064), (.010, .085), (.028, .090)), 'paint_green', .044)
        wheel((0, 5.12), .19, 'steel', .016, 5, .066, .09)
        for k, x in enumerate((-1.06, 1.06)):
            with On((x, 4.0, .161), (1, 0, 0), (0, 1, 0)):
                [put([(-.09, h, 0), (.09, h + .10, 0), (.09, h + .20, 0), (-.09, h + .10, 0)], [(0, 1, 2, 3)], 'paint_yellow', toward=(0, h, 50)) for h in np.arange(.12, 1.0, .20)]
        lettering('SECTION 4' if s > 0 else 'SECTION 5', (0, 6.36), .20, .161, 'ad_cream', .15, True)
        LEVEL[0] = 1                                                          # the ventilator
        with On((0, 10.9, 0), (1, 0, 0), (0, 1, 0)):
            turned_shaft((0, 0), [(1.62, .05), (1.62, .34), (1.56, .40), (1.46, .40), (1.40, .34), (1.40, .10)], 40, 'gunmetal', end=False, crease=30)
            turned_shaft((0, 0), [(1.41, .10), (.02, .101)], 40, 'char')
            turned_shaft((0, 0), [(.22, .12), (.22, .27), (.16, .33), (.03, .35)], 20, 'steel_dark')
            for k in range(6):
                t = math.pi * k / 3
                q = np.asarray(turned(z=60 * k))
                blade = [(.20, -.10, .14), (.70, -.24, .13), (1.33, -.30, .13), (1.33, .12, .27), (.70, .16, .27), (.20, .10, .24)]
                put([q @ np.array(b) for b in blade] + [q @ (np.array(b) - (0, 0, .012)) for b in blade], [tuple(range(6)), tuple(range(6, 12))[::-1]], 'steel_dark', crease=60)
            for k in range(4):
                t = math.pi / 4 * k
                c = np.array([math.cos(t), math.sin(t)]) * 1.46
                tube([(-c[0], -c[1], .42), (c[0], c[1], .42)], .016, 'steel_dark', 6)
            for r in (.5, .95, 1.4):
                tube(ring(r, .42, 28), .012, 'steel_dark', 5, closed=True)
        LEVEL[0] = 0


def roof():
    box((0, 0, HIGH + .06), (WIDE, LONG, .05), 'steel_dark', chamfer=.004)
    LEVEL[0] = 2
    for i in range(1, 8):
        y = -LONG + 5 * i
        for z, h in ((HIGH - .12, .09), (HIGH - 1.25, .08)):
            for t in (-1, 1):
                box((0, y + t * .07, z), (WIDE - .1, .045, h), 'rust_dark')
        n = 14
        xs = np.linspace(-WIDE + .4, WIDE - .4, n + 1)
        for k in range(n):
            a, b = np.array([xs[k], y, HIGH - (.14 if k % 2 else 1.23)]), np.array([xs[k + 1], y, HIGH - (1.23 if k % 2 else .14)])
            d = b - a
            box((a + b) / 2, (np.linalg.norm(d) / 2, .025, .045), 'rust_dark', turned(y=-math.degrees(math.atan2(d[2], d[0]))))
    for x in np.linspace(-WIDE + 1.6, WIDE - 1.6, 7):
        box((x, 0, HIGH - .06), (.05, LONG, .07), 'rust_dark')
    LEVEL[0] = 0


def lamp(name, side, y):
    """An enamelled shade on an arm at a column, tilted into the hall."""
    x, z = side * (WIDE - 1.05), 8.7
    pipe([(side * (WIDE - .4), y, z + .55), (side * (WIDE - .95), y, z + .75), (x + side * -.12, y, z + .30)], .030, 'steel_dark', 9, .18, 5)
    way = np.array([-side * .42, 0, -.91])
    origin = np.array([x - side * .10, y, z + .24])
    lathe(origin, way, [(.05, -.10), (.10, -.06), (.11, .06), (.17, .10), (.36, .30), (.40, .33), (.41, .35), (.40, .355)], 26, 'paint_green', start=True, end=False)
    u = np.cross((0, 0, 1.), way)
    u /= np.linalg.norm(u)
    v = np.cross(way, u)
    base = lambda r, h: [origin + way * h + r * (math.cos(t) * u + math.sin(t) * v) for t in 2 * np.pi * np.arange(coarse(26)) / coarse(26)]
    skin([base(.398, .354), base(.35, .305), base(.16, .115), base(.05, .10)], 'porcelain', toward=origin + way * 5, crease=50)
    mark = len(PARTS)
    lathe(origin, way, [(.05, .10), (.10, .16), (.125, .23), (.11, .30), (.06, .345), (.01, .355)], 16, 'lamp_glow', crease=80)
    glass = PARTS[mark:]
    del PARTS[mark:]
    LAMPS.append((name, origin + way * .24, glass))


def gutters():
    LEVEL[0] = 0
    for s in (-1, 1):
        for i in range(10):
            with Level(2): grating(*sorted((s * 1.75, s * 2.25)), -LONG + 4 * i, -LONG + 4 * i + 4, .080, .50, .035, .012)
    pick = np.random.default_rng(77)
    for _ in range(20):
        s = pick.choice((-1, 1))
        puddle(s * pick.uniform(1.0, 3.2), pick.uniform(-17, 17), pick.uniform(.10, .34), pick)


def smears():
    """Residue that hangs from the catwalk's beams, the main and the machines."""
    pick = np.random.default_rng(31)
    for _ in range(46):
        s, y = pick.choice((-1, 1)), pick.uniform(LOOSE + .4, LONG - 1) * pick.choice((-1, 1))
        where = pick.random()
        x, z = (s * (REACH - .03), DECK - .232) if where < .55 else (s * 8.4, 7.17)
        long = pick.uniform(.10, .60)
        drip([(x, y, z + .02), (x, y, z - .02), (x, y, z - long * .5), (x, y, z - long * .84), (x, y, z - long)], [.040, .024, .008, .016, .004])


def spoiled(corners, n, kind, shade, worn, light):
    """Damp has crept up the walls, soot lies under the roof, and the floor is dark round the vats."""
    x, y, z = corners[..., 0], corners[..., 1], corners[..., 2]
    noise = lambda size, k: ruinkit.noise3(corners + k, size)
    upright = np.abs(n[..., 2]) < .5
    concrete = np.isin(kind, ('stone', 'stone_dark'))[:, None]
    damp = np.clip(1.3 - z / 1.6 + .7 * noise(1.1, 3.), 0, 1) * upright
    streak = np.clip(ruinkit.noise3(corners * (1, 1, .10) + 55, .35) * 1.6 - .1, 0, 1) * upright
    shade = np.where(concrete, shade * (1 - .45 * damp) * (1 - .35 * streak), shade * (1 - .22 * streak))
    near = np.minimum.reduce([np.hypot(x - a, y - b) for a, b in VATS])
    floor_ = (z < .02) & ~upright
    shade = np.where(floor_, shade * (1 - .45 * np.clip(1.6 - (near - 2.6) / 1.1 + .8 * noise(.9, 7.), 0, 1)) * (1 - .25 * np.clip(noise(2.2, 17.) * 1.5, 0, 1)), shade)
    shade = shade * np.clip(1.25 - z / 32, .7, 1)
    path = np.exp(-(x / .45) ** 2) * (np.abs(z - DECK) < .02)
    return shade, worn + .4 * path


def main():
    slabs()
    for s in (-1, 1):
        wall(s)
        end_wall(s)
    roof()
    gutters()
    smears()
    ends = (LONG - LOOSE) / round((LONG - LOOSE) / PIECE)
    for s in (-1, 1):
        for i in range(round((LONG - LOOSE) / PIECE)):
            y = s * (LOOSE + ends * (i + .5))
            LEVEL[0] = 0 if i < 2 else 1
            deck(y, ends)
            for t in (-1, 1):
                if s < 0 and t > 0 and abs(y - PLATFORM[1]) < 1.1:
                    continue                                                  # the way to the platform
                rail_piece(y, t, ends)
        for y in (4.75, 9.4, 14.6, 18.6):
            with Level(0 if y < 5 else 2): trestle(s * y)
        LEVEL[0] = 0
    platform()
    count = 0
    for y in (-15., -5., 5., 15.):
        for s in (-1, 1):
            count += 1
            with Level(1): lamp(f'lamp_{count}', s, y)
    for i, (x, y) in enumerate(((-6.4, -6.), (6.4, -6.), (-6.4, 6.), (6.4, 6.))):
        with Level(1): mixer(x, y, 1 if x > 0 else -1, i + 1)
    for s in (-1, 1):
        LEVEL[0] = 2
        pump(s * 9.95, -8.4, s)
        pump(s * 9.95, 3.6 if s > 0 else 8.6, s, 'lorry_grey')
        boiler(s * 9.95, -17.6, s)
        boiler(s * 9.95, 17.6, s, m='steel_rusty')
        boiler(s * 9.95, 15.6, s, .60, 3.1)
        cabinets(s * 10.35, -2.6 if s > 0 else 2.6, s, 4)
        cabinets(s * 10.35, 12.0 if s < 0 else -13.4, s, 3)
        LEVEL[0] = 0
    keep('hall')
    for i, (x, y) in enumerate(VATS):
        LEVEL[0] = 0 if abs(y) < 1 or (x > 0 and y < 0) else 1
        vat(i + 1, x, y)
    LEVEL[0] = 0
    keep('vats')
    for i, (x, y) in enumerate(VATS):
        fluid(i + 1, x, y)
    number = 0
    pieces = round(2 * LOOSE / PIECE)
    for i in range(pieces):                                                   # from z +4.5 to z -4.5
        y = -LOOSE + PIECE * (i + .5)
        deck(y)
        keep(f'walk_{number:02d}', (0, y, DECK - .09), extras=dict(part='deck'))
        number += 1
    for t in (-1, 1):
        for i in range(pieces):
            y = -LOOSE + PIECE * (i + .5)
            rail_piece(y, t)
            keep(f'walk_{number:02d}', (t * (REACH - .03), y, DECK + .54), extras=dict(part='rail'))
            number += 1
    crane()
    for name, place, glass in LAMPS:
        PARTS.extend(glass)
        keep(name, place, tint=(lambda p: np.broadcast_to(np.array([1., .10, .05]), p.shape)) if name.startswith('red') else (lambda p: np.broadcast_to(np.array([1., .92, .74]), p.shape)))
    finish(TITLE, 2.2, [(0, -17, 5.6), (0, 0, 5.6), (3.2, -17, 1.6), (-3, 9, 1.6), (0, 17, 5.6), (4, -4, 9)], ((-11, 11), (-20, 20), (0, 13.9)), .03, spoiled, stray=.2)
    GLOWS.update({'lamp_glow': ((1., .90, .72), 12.), 'lamp_glow.red': ((1., .06, .03), 14.), 'vat_fluid': ((.20, .75, .06), .55), 'vat_slime': ((.09, .16, .025), .05)})
    game = lambda p: (p[0], p[2], -p[1])
    lamps = [(tuple(np.array(game(p)) + (-np.sign(p[0]) * .25, -.35, 0)), 900, (1., .88, .68), .2) for name, p, _ in LAMPS if name.startswith('lamp')]
    lamps += [((x, FLUID + 1.6, -y), 260, (.35, 1., .12), 1.2) for x, y in VATS]
    lamps += [((PLATFORM[0] + .45, DECK - .62, -PLATFORM[1]), 130, (1., .08, .04), .1)]
    hd = (1920, 1080)
    photograph(TITLE, {'walk': ((0, 5.65, 17), (0, 4.6, -10), 50, hd), 'floor': ((3.0, 1.6, 6.8), (-2.5, 3.6, -9), 55, hd), 'vat': ((.5, 5.6, 2.8), (6.2, 2.2, -.4), 50, hd), 'platform': ((-.4, 5.7, 15.6), (3.6, 3.3, 11.2), 50, hd),
                       'claw': ((2.6, 6.0, 4.6), (0, 7.4, 0), 45, hd), 'middle': ((3.4, 2.0, 5.2), (0, 4.1, -.6), 50, hd), 'corner': ((-9.6, 9.5, 18.6), (2, 2.5, -5), 60, hd), 'side': ((-2.6, 1.7, 9.4), (-10, 2.2, -1), 55, hd)}, lamps, (.4, .5, .5), .07)


main()
