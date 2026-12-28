"""Builds the entrance of the vault for the opening film of Fallout: a round tunnel of concrete and steel, the great gear
door in its frame with the rack it rolls on, the pocket it rolls into, and the cave behind.

    blender -b --python film_vault_entrance.py -- [final] [renders [film,middle,door,open,screen,pocket,cave]]

The floor lies at height 0; the walk goes from z +10 to z -14 along the middle. The door is a node of its own whose origin
is its centre. It is drawn 0.9 m toward the viewer and then rolls 4.4 m to +X, turning by -distance / 1.98.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from steel_kit import *                                                       # noqa: E402,F403

TITLE = 'film_vault_entrance'
bpy.ops.wm.read_factory_settings(use_empty=True)
COLOURS.update({'lamp_glow.red': (.80, .03, .02), 'screen': (.05, .50, .14)})
RADIUS, CENTRE = 2.40, 1.75                                                   # of the tunnel, and the height of its axis
BAY, FIRST, BAYS = 2.0, -11.7, 10
MOUTH = FIRST + BAY * BAYS                                                    # 8.3: where the tunnel opens into the door's chamber
DOOR, HUB = 10.0, 1.85                                                        # where the door stands and the height of its centre
TIP, ROOT, PITCH, TEETH = 2.10, 1.86, 1.98, 12
WALL = 9.52                                                                   # the front of the bulkhead that holds the door
LEFT, RIGHT, ROOF = -2.95, 6.95, 4.55                                         # the chamber
GRATE = .62
LAMPS, WARNINGS = [], []
AXIS = lambda y: (0, y, CENTRE)


def on_wall(a, y, r=RADIUS):
    """The frame of a place on the tunnel's wall, given by its angle: x along the tunnel, y up the wall, z inward."""
    a = math.radians(a)
    out = -np.array([math.cos(a), 0, math.sin(a)])
    up = np.array([-math.sin(a), 0, math.cos(a)]) * (1 if math.cos(a) >= 0 else -1)
    return On((r * math.cos(a), y, CENTRE + r * math.sin(a)), np.cross(up, out), up)


def arc(r, a0, a1, n, y):
    a = np.radians(np.linspace(a0, a1, n + 1))
    return np.c_[r * np.cos(a), np.full(n + 1, y), CENTRE + r * np.sin(a)]


FOOT = math.degrees(math.asin((-.12 - CENTRE) / RADIUS))                      # the angle at which the wall meets the floor


def lining(bay):
    """Precast stones of concrete between two steel ribs, a little apart from one another, with lifting pockets."""
    y0, y1 = FIRST + BAY * bay + .055, FIRST + BAY * (bay + 1) - .055
    m = (y0 + y1) / 2
    angles = np.linspace(FOOT, 180 - FOOT, 6)
    for i, (a0, a1) in enumerate(zip(angles[:-1], angles[1:])):
        gap = .22
        us = np.r_[a0 + gap, a0 + gap + .5, np.linspace(a0 + gap + .5, a1 - gap - .5, 11)[1:-1], a1 - gap - .5, a1 - gap]
        vs = np.r_[y0, y0 + .02, np.linspace(y0 + .02, y1 - .02, 9)[1:-1], y1 - .02, y1]
        U, V = np.meshgrid(np.radians(us), vs)
        edge = np.zeros_like(U)
        edge[0] = edge[-1] = 1
        edge[:, 0] = edge[:, -1] = 1
        p = np.stack([np.cos(U) * RADIUS, V, CENTRE + np.sin(U) * RADIUS], -1)
        proud = CHANCE.normal(0, .004)
        r = RADIUS + edge * .030 + ragged(p, .7, .008, bay * 3 + i) + proud
        p = np.stack([np.cos(U) * r, V, CENTRE + np.sin(U) * r], -1)
        skin(p, 'stone' if (bay * 7 + i * 3) % 11 else 'gun_stone', toward=AXIS(m), around=False, crease=34)
        middle = (a0 + a1) / 2
        if i in (1, 3) and bay in (0, 2, 3, 5, 8):
            mark = len(PARTS)
            with on_wall(a0 + 4.2 if i == 1 else a1 - 4.2, m - .55, RADIUS - .014):
                lettering(f'{chr(65 + i)}-{bay + 1:02d}', (-.1, 0), .085, .0, 'ad_black', .15)
            for j in range(mark, len(PARTS)):                                 # the paint follows the rough stone
                q, *rest = PARTS[j]
                wall = np.c_[q[:, 0], q[:, 1], q[:, 2] - CENTRE]
                far = np.hypot(wall[:, 0], wall[:, 2])
                on = np.c_[q[:, 0] / far * RADIUS, q[:, 1], CENTRE + wall[:, 2] / far * RADIUS]
                now = (RADIUS + ragged(on, .7, .008, bay * 3 + i) + proud - .007) / far
                PARTS[j] = (np.c_[q[:, 0] * now, q[:, 1], CENTRE + wall[:, 2] * now], *rest)
        if i not in (0, 2, 4):
            continue
        for s in (-1, 1):                                                     # pockets with a steel eye in each
            with on_wall(middle + s * (a1 - a0) * .33, m + .62, RADIUS - .004):
                sheet([rounded(.17, .12, .03, 2)], -.02, .019, 'steel_dark')
                pipe([(-.045, 0, .0), (-.045, 0, .044), (.045, 0, .044), (.045, 0, .0)], .011, 'rust_dark', 6, .02, 2)
    skin([arc(RADIUS + .055, FOOT - 4, 184 - FOOT, 20, y) for y in (FIRST + BAY * bay, FIRST + BAY * (bay + 1))], 'stone_dark', toward=AXIS(m), around=False)


def rib(y, heavy=False):
    """A ring of rolled steel that stands inside the lining, in three pieces bolted together."""
    n, w = 60 if heavy else 36, .17 if heavy else .085
    d = .16 if heavy else .115                                                # how far it stands out of the wall
    section = [(-w, .0), (-w, .022), (-.02, .030), (-.02, d - .030), (-w, d - .024), (-w - .0, d - .003), (-w + .004, d), (w - .004, d), (w, d - .003), (w, d - .024), (.02, d - .030), (.02, .030), (w, .022), (w, .0)]
    a = np.linspace(FOOT - 2, 182 - FOOT, n + 1)
    rings = []
    for q in np.radians(a):
        rings.append([((RADIUS + .02 - h) * math.cos(q), y + x, CENTRE + (RADIUS + .02 - h) * math.sin(q)) for x, h in section])
    loft(rings, 'lorry_grey', False, False, False, crease=26)
    for q in np.arange(FOOT + 6, 180 - FOOT, 16. if not heavy else 9.):
        with on_wall(q, y, RADIUS + .02 - d):
            for s in (-1, 1):
                bolt((s * w * .70, 0), .0155, .012, 'steel')
    for q in (24, 156):                                                       # the plates that join the pieces
        for s in (-1, 1):
            with on_wall(q, y + s * .021, RADIUS + .02 - d / 2):
                box((0, 0, 0), (.007, .17, d / 2 - .034), 'lorry_grey', chamfer=.003)
                for v in (-.12, -.04, .04, .12):
                    with On((s * .007, v, 0), (0, 1, 0) if s > 0 else (0, -1, 0), (0, 0, 1)):
                        bolt((0, 0), .013, .010, 'steel')
        with on_wall(q, y, RADIUS + .02 - d):
            box((0, 0, .006), (w * .96, .15, .006), 'gunmetal', chamfer=.003)
            for v in (-.10, .10):
                for s in (-1, 1):
                    bolt((s * w * .6, v), .015, .012, 'steel', base=.012)
            chips(8, (-w * .9, -.14), (w * .9, .14), .012, 'steel', .02, seed=int(y * 7 + q))
    with_foot(y, w)


def with_foot(y, w):
    for s in (-1, 1):
        x = s * (RADIUS * math.cos(math.radians(FOOT)) - .10)
        box((x, y, .012), (.13, w + .05, .014), 'steel_dark', chamfer=.004)
        for k in (-1, 1):
            with On((x - s * .07, y + k * (w + .02), .026), **FLOOR):
                bolt((0, 0), .014, .012, 'steel')


def ground(bay):
    y0, y1 = FIRST + BAY * bay, FIRST + BAY * (bay + 1)
    m = (y0 + y1) / 2
    edge = RADIUS * math.cos(math.asin(CENTRE / RADIUS)) + .03
    for k in range(2):
        grating(-GRATE, GRATE, y0 + k * BAY / 2, y0 + (k + 1) * BAY / 2)
    for s in (-1, 1):
        us = np.r_[GRATE + .05, GRATE + .062, np.linspace(GRATE + .062, edge, 7)[1:]]
        vs = np.r_[y0 + .004, y0 + .016, np.linspace(y0 + .016, y1 - .016, 11)[1:-1], y1 - .016, y1 - .004]
        U, V = np.meshgrid(us, vs)
        drop = np.zeros_like(U)
        drop[0] = drop[-1] = .014
        drop[:, 0] = .014
        p = np.stack([s * U, V, 0 * U], -1)
        p[..., 2] = -drop + np.minimum(ragged(p, .5, .006, 31.), 0)
        skin(p, 'stone', toward=(s, m, 50), around=False, crease=34)
        box((s * (GRATE + .025), m, -.020), (.024, BAY / 2 - .003, .022), 'steel', chamfer=.005)
        box((s * (GRATE + .08), m, -.30), (.03, BAY / 2, .27), 'stone_dark', chamfer=.002)
    box((0, m, -.58), (GRATE + .1, BAY / 2, .02), 'stone_dark', chamfer=.002)
    for y in (y0 + .5, y0 + 1.5):
        box((0, y, -.075), (GRATE + .06, .030, .045), 'rust_dark', chamfer=.006)


def services():
    """Cables and pipes that run along the tunnel, drawn from rib to rib, and go into the wall before its last ring."""
    last = MOUTH - .72
    ys = np.append(np.linspace(FIRST, MOUTH, 6 * BAYS + 1)[:-3], last - .22)
    sag = np.abs(np.sin((ys - FIRST) / BAY * math.pi))
    sag[-1] = 0
    place = lambda a, r, drop=0.: np.c_[r * math.cos(math.radians(a)) + 0 * ys, ys, CENTRE + r * math.sin(math.radians(a)) - drop * sag]
    spot = lambda a, r, y: np.array([r * math.cos(math.radians(a)), y, CENTRE + r * math.sin(math.radians(a))])
    for a, r, m, drop in ((136, .024, 'rubber', .07), (138.2, .018, 'ad_black', .11), (139.8, .021, 'rubber', .05), (141.6, .016, 'glove_red', .13), (143.0, .020, 'ad_black', .08)):
        run = place(a, RADIUS - .165, drop)
        bend = [spot(a, RADIUS - .165 + .165 * (1 - math.cos(t)), last - .16 + .16 * math.sin(t)) for t in np.linspace(.3, 1.45, 5)] + [spot(a, RADIUS + .05, last)]
        tube(np.r_[run, bend], r, m, 7)
    with on_wall(139.6, last, RADIUS - .012):                                 # the gland they go through
        pressed((0, 0), .20, .50, ((0, -.02), (.0, .035), (.012, .048)), 'gunmetal', .04)
        for a in (-.07, .07):
            for b in (-.21, .21):
                bolt((a, b), .012, .009, 'steel', base=.047)
    for a, r, m, off in ((38, .060, 'hull', .175), (32.6, .034, 'paint_red', .175), (29.6, .024, 'copper', .175), (-24, .085, 'tin', .215), (204, .070, 'steel_dark', .215)):
        end = last - (.0 if off < .2 else .25)
        q = place(a, RADIUS - off)
        pipe([q[0], q[30], spot(a, RADIUS - off, end), spot(a, RADIUS + .06, end)], r, m, 14 if r > .05 else 10, max(.12, 2.1 * r), 5)
        ring_on(spot(a, RADIUS - .028, end), spot(a, 1., 0) - spot(a, 0., 0), r - .002, r + .055, .028, 'steel', 14, 6)
    for i in range(BAYS):
        y = FIRST + BAY * i + (.16 if i == 0 else 0)
        r = RADIUS + .02 - .115
        for a0, a1 in ((134.5, 144.5), (27.5, 40.5)):                         # brackets on the ribs
            with on_wall((a0 + a1) / 2, y, r):
                box((0, 0, .008), (.026, math.radians(a1 - a0) / 2 * r, .009), 'steel', chamfer=.003)
        with on_wall(139, y, r - .100):
            box((0, 0, 0), (.020, .20, .006), 'steel', chamfer=.003)
        for a in (134.6, 143.6):
            with on_wall(a, y, r):
                box((0, 0, .05), (.018, .008, .052), 'steel', chamfer=.002)
        for a, q, m in ((38, .060, 'steel_dark'), (32.6, .034, 'steel_dark'), (29.6, .024, 'steel_dark'), (-24, .085, 'steel_dark'), (204, .070, 'steel')):
            c = place(a, RADIUS - (.175 if 0 < a < 90 else .215))[0]
            ring_on((c[0], y, c[2]), (0, 1, 0), q - .002, q + .012, .045, m, 12)
        for a, q in ((-24, .085), (204, .070)):
            for d in (.55, .585):
                c = place(a, RADIUS - .215)[0]
                if i % 2 == (a > 0):
                    ring_on((c[0], y + d, c[2]), (0, 1, 0), q - .002, q + .040, .024, 'steel', 14, 8 if d > .56 else 0)
    # gutter
    for x, z, r, m in ((-.33, -.36, .10, 'tin'), (.02, -.44, .06, 'rust'), (.30, -.34, .075, 'steel_dark')):
        tube([(x, a, z) for a in (FIRST, -1.7, MOUTH)], r, m, 10)


def lamp(name, angle, y, red=False):
    """A cast bulkhead lamp: base, glass, and a cage of bars. The glass is a node of its own."""
    with on_wall(angle, y, RADIUS + (.0 if not red else -.02)):
        pressed((0, 0), .40, .25, ((0, -.01), (.0, .045), (.012, .062), (.022, .066)), 'gunmetal', .11, 5)
        tube(np.c_[rounded(.335, .185, .09, 5), np.full(24, .070)], .010, 'rubber', 5, closed=True)
        for x in (-.10, 0, .10):
            h = .092 if x else .100
            tube([(x, -h, .066), (x, -h * .94, .115), (x, -h * .60, .150), (x, 0, .162), (x, h * .60, .150), (x, h * .94, .115), (x, h, .066)], .0055, 'steel', 5)
        tube([(-.175, 0, .066), (-.165, 0, .115), (-.115, 0, .152), (0, 0, .1665), (.115, 0, .152), (.165, 0, .115), (.175, 0, .066)], .0055, 'steel', 5)
        for x in (-.165, .165):
            for v in (-.09, .09):
                bolt((x, v), .010, .008, 'steel', base=.064)
        ring_on((.235, 0, .035), (1, 0, 0), .010, .024, .07, 'steel', 8)
        pipe([(.20, 0, .035), (.34, 0, .035), (.34, .40, .035)], .013, 'steel_dark', 7, .05)
        for v in (.15, .33):
            box((.34, v, .022), (.030, .010, .022), 'steel', chamfer=.003)
    mark = len(PARTS)
    material = 'lamp_glow.red' if red else 'lamp_glow'
    with on_wall(angle, y, RADIUS + (.0 if not red else -.02)):
        loft([np.c_[rounded(.31 - 2 * i, .165 - 2 * i, .08 - i * .8, 4), np.full(20, z)] for i, z in ((0, .060), (.002, .095), (.012, .122), (.030, .139), (.055, .147))], material, False, True, crease=80)
    glass = PARTS[mark:]
    del PARTS[mark:]
    a = math.radians(angle)
    r = RADIUS - .10
    (WARNINGS if red else LAMPS).append((name, np.array([r * math.cos(a), y, CENTRE + r * math.sin(a)]), glass))


def warning(name, x, z):
    """A red lamp on the bulkhead above the door, beside its crown."""
    with On((x, WALL, z), (1, 0, 0), (0, 0, 1)):
        turned_shaft((0, 0), [(.13, -.01), (.13, .020), (.115, .032), (.098, .032)], 20, 'gunmetal')
        for k in range(4):
            a = math.pi * k / 2 + .78
            bolt((.114 * math.cos(a), .114 * math.sin(a)), .010, .006, 'steel', base=.030)
        for k in range(3):
            a = math.pi * k / 3
            q = np.array([math.cos(a), math.sin(a)])
            tube([(*(-q * .098), .03), (*(-q * .094), .050), (*(-q * .055), .066), (0, 0, .070), (*(q * .055), .066), (*(q * .094), .050), (*(q * .098), .03)], .004, 'steel', 5)
    mark = len(PARTS)
    with On((x, WALL, z), (1, 0, 0), (0, 0, 1)):
        turned_shaft((0, 0), [(.086, .028), (.084, .044), (.066, .057), (.035, .063), (.008, .064)], 18, 'lamp_glow.red', crease=80)
    glass = PARTS[mark:]
    del PARTS[mark:]
    WARNINGS.append((name, np.array([x, WALL - .045, z]), glass))


# ---------------------------------------------------------------------------------------------------------------------
# The door and what holds it.
# ---------------------------------------------------------------------------------------------------------------------

def gear(root, tip, foot, head, corner=.035, steps=4):
    """The outline of the wheel, counter-clockwise, one tooth pointing straight down."""
    out = []
    for k in range(TEETH):
        c = -math.pi / 2 + 2 * math.pi * k / TEETH
        af, ah = foot / 2 / root, head / 2 / tip
        prev = -af - (2 * math.pi / TEETH - 2 * af)
        for t in np.linspace(prev, -af, steps + 1)[1:-1]:
            out.append((root, c + t))
        out += [(root, c - af), (root + .02, c - af + .010), (tip - corner, c - ah - .004), (tip, c - ah + corner / tip)]
        out.append((tip + .004, c))
        out += [(tip, c + ah - corner / tip), (tip - corner, c + ah + .004), (root + .02, c + af - .010), (root, c + af)]
    return np.array([(r * math.cos(a), r * math.sin(a)) for r, a in out])


def ring_points(r, n, z=None, turn=0.):
    a = 2 * np.pi * np.arange(n) / n + turn
    p = np.stack([r * np.cos(a), r * np.sin(a)], 1)
    return p if z is None else np.c_[p, np.full(n, z)]


def door():
    """The wheel: a rim with twelve teeth, a dished web with a spoke for each tooth, six bolts that lock it, and the number on its boss."""
    outline = gear(ROOT, TIP, .60, .46)
    t = .32
    with On((0, DOOR, HUB), (1, 0, 0), (0, 0, 1)):
        n = len(outline)
        rings = [np.c_[inset(outline, i), np.full(n, z)] for i, z in ((.050, -t), (.012, -t + .020), (0, -t + .050), (0, 0), (0, t - .050), (.012, t - .020), (.050, t))]
        skin(rings, 'steel', away=(0, 0, 0), crease=35)
        sheet([inset(outline, .050), ring_points(1.60, 72)], t - 1e-4, t, 'gunmetal')
        with On((0, 0, 0), (-1, 0, 0), (0, 1, 0)):
            sheet([(outline_in * (-1, 1))[::-1] for outline_in in (inset(outline, .050), ring_points(1.60, 72))], t - 1e-4, t, 'gunmetal')
        # the web, front and back
        for side, frame in ((1, dict(along=(1, 0, 0), up=(0, 1, 0))), (-1, dict(along=(-1, 0, 0), up=(0, 1, 0)))):
            with On((0, 0, 0), **frame):
                skin([ring_points(r, 72, z) for r, z in ((1.60, t), (1.585, t - .012), (1.565, t - .11), (1.545, t - .125))], 'steel', toward=(0, 0, 50), crease=35)
                skin([ring_points(r, 72, z) for r, z in ((1.545, t - .125), (1.36, t - .128), (1.34, t - .118), (1.30, t - .112), (1.10, t - .112), (.99, t - .112))], 'ad_blue', toward=(0, 0, 50), crease=35)
                skin([ring_points(r, 72, z) for r, z in ((.99, t - .112), (.985, t - .02), (.965, t + .002), (.80, t + .004), (.785, t - .010), (.775, t - .040), (.76, t - .046))], 'gunmetal', toward=(0, 0, 50), crease=35)
                turned_shaft((0, 0), [(.762, t - .046), (.70, t - .045), (.68, t - .030), (.60, t - .028), (.30, t - .0275), (.29, t - .0274)], 60, 'ad_blue', crease=35)
                for k in range(TEETH):
                    a = 2 * math.pi * k / TEETH
                    q = turned(z=math.degrees(a))
                    c, s = math.cos(a), math.sin(a)
                    # a spoke: a pressed box, tapering outward
                    outer = [(.985, -.085), (1.555, -.062), (1.555, .062), (.985, .085)]
                    inner = [(.985, -.060), (1.53, -.040), (1.53, .040), (.985, .060)]
                    turn_ = lambda p, z: [(*(np.array(q)[:2, :2] @ np.array(v)), z) for v in p]
                    skin([turn_(outer, t - .128), turn_(outer, t - .055), turn_(inner, t - .036)], 'gunmetal', away=(1.27 * c, 1.27 * s, t - .3), crease=20)
                    put(turn_(inner, t - .036), [(0, 1, 2, 3)], 'gunmetal', toward=(c, s, 50))
                    for r in (1.08, 1.24, 1.40):
                        bolt((r * c, r * s), .021, .015, 'steel', base=t - .036)
                    # plates that armour the teeth
                    p = [(1.69, -.19), (1.80, -.235), (2.02, -.185), (2.02, .185), (1.80, .235), (1.69, .19)]
                    skin([turn_(p, t - .001), turn_(p, t + .010), turn_([(1.70, -.182), (1.80, -.224), (2.008, -.176), (2.008, .176), (1.80, .224), (1.70, .182)], t + .016)], 'steel', away=(1.86 * c, 1.86 * s, t - .3), crease=20)
                    put(turn_([(1.70, -.182), (1.80, -.224), (2.008, -.176), (2.008, .176), (1.80, .224), (1.70, .182)], t + .016), [(0, 1, 2, 3, 4, 5)], 'steel', toward=(c, s, 50))
                    for r, w in ((1.76, -.15), (1.76, .15), (1.955, -.13), (1.955, .13)):
                        bolt((r * c - w * s, r * s + w * c), .020, .014, 'steel_dark', base=t + .016)
                    a2 = a + math.pi / TEETH
                    c2, s2 = math.cos(a2), math.sin(a2)
                    for r in (1.655, 1.80):
                        bolt((r * c2, r * s2), .024, .016, 'steel', base=t)
                for k in range(24):
                    a = 2 * math.pi * (k + .5) / 24
                    bolt((.882 * math.cos(a), .882 * math.sin(a)), .024, .017, 'steel', base=t + .003)
                tube(ring_points(1.452, 48, t - .118), .018, 'copper', 6, closed=True)
                if side > 0:
                    # six bolts drawn by a ring, each in two guides
                    for k in range(6):
                        a = 2 * math.pi * (k + .5) / 6 + math.pi / TEETH
                        c, s = math.cos(a), math.sin(a)
                        tube([(1.0 * c, 1.0 * s, t - .055), (1.30 * c, 1.30 * s, t - .055), (1.57 * c, 1.57 * s, t - .055)], .034, 'steel', 12)
                        for r in (1.13, 1.33):
                            q = turned(z=math.degrees(a))
                            box((r * c, r * s, t - .075), (.045, .072, .045), 'paint_yellow' if r > 1.2 else 'gunmetal', q, .008)
                    for d, x in (('1', -.235), ('3', .205)):
                        for j, stroke in enumerate(numeral(d, .86)):
                            sheet([stroke + (x, 0)], t - .029, t - .0245 + j * .0002, 'paint_yellow')
                    chips(20, (-.45, -.43), (.45, .43), t - .0243, 'steel', .026, False, 4)
                else:
                    wheel((0, 0), .30, 'steel', .018, 6, t - .028, .034)
                pick = np.random.default_rng(12 + side)                       # paint gone from the web
                for _ in range(70):
                    a, r = pick.uniform(0, 6.28), pick.choice((1.53, 1.12, 1.30)) + pick.normal(0, .02)
                    r = min(max(r, 1.0), 1.54)
                    if abs((a * TEETH / 6.2832 + .5) % 1 - .5) * 6.2832 / TEETH * r < .13:
                        continue
                    m, size = 6, pick.uniform(.006, .022)
                    b = 2 * np.pi * np.arange(m) / m
                    q = np.array([r * math.cos(a), r * math.sin(a)]) + np.stack([np.cos(b), np.sin(b)], 1) * size * pick.uniform(.5, 1.2, (m, 1))
                    put(np.c_[q, np.full(m, t - .1085)], [tuple(range(m))], 'steel', toward=(*q[0], 50))
    keep('vault_door', (0, DOOR, HUB))


def bulkhead():
    """The wall that holds the door: concrete, a steel ring bolted on it, a socket cut to the wheel's shape, and a seat behind."""
    hole = gear(ROOT + .035, TIP + .035, .68, .54)
    with On((0, WALL, HUB), (1, 0, 0), (0, 0, 1)):
        low, high = -.55 - HUB, ROOF + .15 - HUB
        sheet([np.array([(LEFT - .1, low), (RIGHT + .1, low), (RIGHT + .1, high), (LEFT - .1, high)]), ring_points(2.50, 60)], -.05, -.045, 'stone')
        sheet([ring_points(2.56, 72), hole], -.05, .0, 'lorry_grey')
        n = len(hole)
        deep = -.87
        skin([np.c_[hole, np.full(n, z)] for z in (.0, -.36, deep)], 'steel_dark', toward=(0, 0, -.3), crease=35)
        sheet([gear(ROOT + .06, TIP + .06, .70, .56), ring_points(1.80, 72)], deep - .001, deep, 'steel_dark')
        tube(ring_points(1.835, 72, deep + .008), .022, 'rubber', 8, closed=True)
        skin([ring_points(1.80, 72, deep), ring_points(1.785, 72, deep - .02), ring_points(1.785, 72, deep - .36)], 'steel', toward=(0, 0, deep - .2), crease=35)
        for k in range(36):
            a = 2 * math.pi * (k + .5) / 36
            if HUB + 2.33 * math.sin(a) > .06:
                bolt((2.33 * math.cos(a), 2.33 * math.sin(a)), .030, .020, 'steel')
        for k in range(TEETH):                                                # arrows of paint between the sockets
            a = -math.pi / 2 + 2 * math.pi * (k + .5) / TEETH
            if HUB + 2.05 * math.sin(a) < .1:
                continue
            q = turned(z=math.degrees(a))[:2, :2]
            for w in (-.12, 0, .12):
                sheet([np.array([(1.97, w - .05), (2.18, w - .01), (2.18, w + .05), (1.97, w + .01)]) @ np.asarray(q).T], .0003, .0016, 'paint_yellow')
    # the back of it, toward the cave
    y = WALL - deep + .36
    with On((0, y, HUB), (-1, 0, 0), (0, 0, 1)):
        sheet([ring_points(2.20, 60), ring_points(1.80, 72)], -.05, .0, 'steel_dark')
        skin([ring_points(1.785, 72, -.002), ring_points(1.785, 72, .008), ring_points(1.795, 72, .014), ring_points(1.83, 72, .014), ring_points(1.84, 72, -.001)], 'steel', toward=(0, 0, 50), crease=35)
        sheet([ring_points(3.6, 40), ring_points(2.18, 60)], -.08, -.04, 'stone_dark')
        for k in range(24):
            a = 2 * math.pi * (k + .5) / 24
            bolt((2.0 * math.cos(a), 2.0 * math.sin(a)), .030, .020, 'rust')


def rack():
    """The trench in front of the bulkhead with the toothed track in which the wheel rolls away."""
    y0, y1 = 8.62, 9.50
    m, half = (y0 + y1) / 2, (y1 - y0) / 2
    pitch, floor_, top = 2 * math.pi * PITCH / TEETH, HUB - TIP - .022, HUB - ROOT - .012
    profile = [(LEFT, floor_)]
    k = math.ceil((LEFT + .6) / pitch - .5)
    while (k + .5) * pitch < RIGHT - .55:                                     # lands between the sockets
        c = (k + .5) * pitch
        profile += [(c - .225, floor_), (c - .205, floor_ + .02), (c - .165, top - .02), (c - .145, top), (c + .145, top), (c + .165, top - .02), (c + .205, floor_ + .02), (c + .225, floor_)]
        k += 1
    profile.append((RIGHT, floor_))
    skin([[(x, y, z - d) for x, z in profile] for y, d in ((y0 + .02, .012), (y0 + .035, 0), (m, 0), (y1 - .035, 0), (y1 - .02, .012))], 'steel', toward=(2, m, 50), around=False, crease=30)
    skin([[(x, y0 + .02, z - .012) for x, z in profile], [(x, y0 + .02, -.5) for x, z in profile]], 'steel_dark', toward=(2, -50, 0), around=False)
    skin([[(x, y1 - .02, z - .012) for x, z in profile], [(x, y1 - .02, -.5) for x, z in profile]], 'steel_dark', toward=(2, 50, 0), around=False)
    for a, b, y in ((LEFT, RIGHT, y0), (LEFT, -1.42, y1 + .005), (1.42, RIGHT, y1 + .005)):       # open where the lowest teeth come out of the wall
        box(((a + b) / 2, y, -.19), ((b - a) / 2, .018, .185), 'steel', chamfer=.006)
    box((0, y1 + .005, -.335), (1.42, .018, .040), 'steel', chamfer=.006)
    # floor plates in front of the trench, edged in yellow and black
    x = LEFT
    while x < RIGHT - .1:
        w = min(1.1, RIGHT - x)
        box((x + w / 2, (MOUTH + y0 - .018) / 2, -.012), (w / 2 - .003, (y0 - .018 - MOUTH) / 2, .012), 'steel', chamfer=.004)
        x += w
    for i in range(int((RIGHT - LEFT) / .2)):
        x = LEFT + i * .2
        with On((0, 0, 0), **FLOOR):
            sheet([np.array([(x, y0 - .115), (x + .1, y0 - .115), (x + .16, y0 - .025), (x + .06, y0 - .025)])], 0, .0014, 'paint_yellow')


def chamber():
    """The narrow hall across the tunnel's end into which the door rolls."""
    # the wall on the near side, with the tunnel's mouth in it
    with On((0, MOUTH, 0), (-1, 0, 0), (0, 0, 1)):
        sheet([np.array([(-RIGHT - .1, -.55), (-LEFT + .1, -.55), (-LEFT + .1, ROOF + .15), (-RIGHT - .1, ROOF + .15)]), ring_points(RADIUS + .062, 48) + (0, CENTRE)], -.05, 0, 'stone')
    for x, s in ((LEFT, 1), (RIGHT, -1)):
        box((x - s * .05, (MOUTH + WALL) / 2, 2.0), (.05, .8, 2.7), 'stone', chamfer=.004)
        for y in (MOUTH + .05, WALL - .05):
            box((x + s * .03, y, 2.2), (.04, .05, 2.4), 'lorry_grey', chamfer=.008)
    box(((LEFT + RIGHT) / 2, (MOUTH + WALL) / 2, ROOF + .05), ((RIGHT - LEFT) / 2 + .1, .8, .05), 'stone_dark', chamfer=.004)
    box(((LEFT + RIGHT) / 2, (MOUTH + WALL) / 2, -.56), ((RIGHT - LEFT) / 2 + .1, .8, .03), 'stone_dark', chamfer=.004)
    x = LEFT + .7
    while x < RIGHT:                                                          # beams under the ceiling
        for z, w, h in ((ROOF - .012, .07, .012), (ROOF - .10, .010, .08), (ROOF - .19, .07, .012)):
            box((x, (MOUTH + WALL) / 2, z), (w, .62, h), 'lorry_grey', chamfer=.003)
        x += 1.35
    # the rail that keeps the wheel upright, with its rollers
    for y in (8.68, 9.42):
        box(((LEFT + RIGHT) / 2, y, 4.19), ((RIGHT - LEFT) / 2, .035, .125), 'gunmetal', chamfer=.010)
        box(((LEFT + RIGHT) / 2, y, 4.325), ((RIGHT - LEFT) / 2, .075, .012), 'gunmetal', chamfer=.004)
        for x in np.arange(LEFT + .45, RIGHT, .9):
            s = 1 if y < 9 else -1
            lathe_y((x, y + s * .036, 4.13), s, [(.030, 0), (.075, .003), (.082, .010), (.082, .050), (.075, .057), (.030, .058), (.028, .070)], 14, 'steel')
    # buffers at the end of the way
    for z in (.95, 2.75):
        with On((RIGHT, 9.06, z), (0, 1, 0), (0, 0, 1)):
            pressed((0, 0), .44, .44, ((0, 0), (0, .02), (.01, .03)), 'gunmetal', .05)
            for a in (-.17, .17):
                for b in (-.17, .17):
                    bolt((a, b), .020, .014, 'steel', base=.03)
            turned_shaft((0, 0), [(.10, .03), (.10, .14), (.085, .15), (.06, .15), (.06, .24)], 16, 'paint_yellow')
            turned_shaft((0, 0), [(.12, .24), (.155, .25), (.155, .29), (.14, .315)], 18, 'rubber', start=True)
    # what hangs on the wall of the pocket behind the door's way
    with On((0, WALL + .045, 0), (1, 0, 0), (0, 0, 1)):
        for z, r, m in ((1.2, .045, 'tin'), (1.36, .03, 'copper'), (3.3, .05, 'paint_red')):
            tube([(2.75, z, .0), (4.8, z, .0), (RIGHT, z, .0)], r, m, 10)


def lathe_y(origin, s, profile, sides, material):
    with On(origin, (-s, 0, 0), (0, 0, 1)):
        turned_shaft((0, 0), profile, sides, material, start=True)


def mouth():
    """The last ring of the tunnel, painted with warning stripes."""
    rib(MOUTH - .19, True)
    r = RADIUS + .02 - .16
    for k, a in enumerate(np.arange(FOOT + 1, 180 - FOOT - 2, 5.)):
        if k % 2:
            continue
        y0, y1 = MOUTH - .19 - .165, MOUTH - .19 + .165
        q = np.radians(np.linspace(0, 5, 3))
        base = math.radians(a)
        lean = math.radians(3.)
        skin([[((r - .003) * math.cos(base + t + d), y, CENTRE + (r - .003) * math.sin(base + t + d)) for t in q] for y, d in ((y0, 0), (y1, lean))], 'paint_yellow', toward=AXIS(MOUTH), around=False)


def terminal():
    """A small green tube on a stand by the left wall, turned toward whoever comes in."""
    x, y = -1.22, -2.0
    turn_ = turned(z=-28)
    mark = len(PARTS)
    turned_shaft((0, 0), [(.20, .0), (.20, .018), (.185, .030), (.075, .045), (.055, .07), (.05, .10), (.05, .80), (.075, .83), (.075, .86)], 24, 'gunmetal')
    for k in range(4):
        a = math.pi / 4 + math.pi / 2 * k
        bolt((.155 * math.cos(a), .155 * math.sin(a)), .014, .010, 'steel', base=.026)
    pipe([(.0, .06, .84), (0, .13, .70), (0, .13, .14), (0, .16, .02), (-.18, .22, .02)], .016, 'rubber', 7, .06)
    for z in (.3, .62):
        box((0, .075, z), (.060, .070, .012), 'steel', chamfer=.004)
    # the desk: a slanted box with keys
    side = [(-.235, .860), (.16, .860), (.16, 1.04), (.02, 1.04), (-.235, .935)]
    p = np.array(side)
    a, b = np.roll(p, 1, 0) - p, np.roll(p, -1, 0) - p
    a, b = (q / np.linalg.norm(q, axis=1, keepdims=True) for q in (a, b))
    side = [c for q, u, v in zip(p, a, b) for c in (q + u * .014, q + (u + v) * .004, q + v * .014)]
    side_ring = lambda x_, i: [(x_, a + np.sign(-.04 - a) * i, b + np.sign(.95 - b) * i) for a, b in side]
    loft([side_ring(-.27, .012), side_ring(-.266, .004), side_ring(-.258, 0), side_ring(.258, 0), side_ring(.266, .004), side_ring(.27, .012)], 'olive', crease=45)
    up = np.array([0, .255, .105]) / math.hypot(.255, .105)
    with On((0, -.1075, .9875), (1, 0, 0), up):
        pressed((0, -.005), .44, .20, ((0, 0), (.004, .006), (.012, .007)), 'gun_dark', .02)
        for r in range(4):
            for c in range(11):
                if r == 3 and 2 < c < 8:
                    continue
                kx, ky = -.183 + c * .0365 + r * .003, .052 - r * .037
                loft([np.c_[rounded(.029 - 2 * i, .029 - 2 * i, .005, 1, (kx, ky)), np.full(8, z)] for i, z in ((0, .006), (.001, .016), (.0045, .021))], 'ad_cream' if (r * 11 + c) % 13 else 'paint_red', False, True, crease=30)
        loft([np.c_[rounded(.178 - 2 * i, .029 - 2 * i, .005, 1, (.0085, -.059)), np.full(8, z)] for i, z in ((0, .006), (.001, .016), (.0045, .021))], 'ad_cream', False, True, crease=30)
    # the tube's housing, tipped back a little
    tip = turned(x=-9)
    centre = np.array([0, .03, 1.225])
    with On(centre, tip @ np.array([1., 0, 0]), tip @ np.array([0, 0, 1.])):
        o = lambda i, z, r=.05: np.c_[rounded(.46 - 2 * i, .37 - 2 * i, r, 4), np.full(20, z)]
        loft([o(.075, -.225), o(.055, -.20), o(.012, -.04), o(0, .0), o(0, .115), o(.012, .135), o(.030, .137)], 'olive', True, False, crease=40)
        g = lambda i, z, r=.035: np.c_[rounded(.36 - 2 * i, .28 - 2 * i, r, 4, (0, .012)), np.full(20, z)]
        sheet([rounded(.402, .312, .04, 4), rounded(.36, .28, .035, 4, (0, .012))], .1365, .137, 'olive')
        skin([g(0, .137), g(.012, .118), g(.020, .108)], 'gun_dark', toward=(0, 0, 50))
        for i in range(7):                                                    # slots to let the heat out, on top
            with On((-.12 + i * .04, .185, .04), (1, 0, 0), (0, 0, -1)):
                sheet([rounded(.012, .10, .005, 2)], 0, .001, 'gun_dark')
        for i, m in enumerate(('ad_black', 'ad_black', 'glove_red')):
            turned_shaft((.09 + i * .045, -.163), [(.015, .137), (.014, .150), (.010, .153)], 12, m)
        lettering('13', (-.172, -.172), .024, .137, 'ad_cream')
    piece = PARTS[mark:]
    del PARTS[mark:]
    PARTS.extend((p @ turn_.T + (x, y, 0), *rest) for p, *rest in piece)
    # the glass, bulging
    mark = len(PARTS)
    with On(centre, tip @ np.array([1., 0, 0]), tip @ np.array([0, 0, 1.])):
        w, h = .325, .245
        s = np.linspace(-1, 1, 11)
        rows = []
        for b in s:
            for a in s:
                q = max(abs(a), abs(b))
                rr = math.hypot(a, b)
                k = 1 if rr < 1e-6 else 1 - .09 * (min(abs(a), abs(b)) ** 2) * q
                rows.append((a * k * w / 2, b * k * h / 2 + .012, .104 + .018 * (1 - .5 * (a * a + b * b))))
        put(rows, [(j * 11 + i, j * 11 + i + 1, (j + 1) * 11 + i + 1, (j + 1) * 11 + i) for j in range(10) for i in range(10)], 'screen', toward=(0, 0, 50), crease=80)
    glass = PARTS[mark:]
    del PARTS[mark:]
    glass = [(p @ turn_.T + (x, y, 0), *rest) for p, *rest in glass]
    middle = turn_ @ (centre + tip @ np.array([0, -.115, .012])) + (x, y, 0)
    return glass, middle


def signs():
    with on_wall(-6.5, MOUTH - 1.38, RADIUS - .035):
        plate_sign('STAND CLEAR', 'GEAR DOOR', 1.05)
    with on_wall(186.5, MOUTH - 1.38, RADIUS - .035):
        plate_sign('STAND CLEAR', 'GEAR DOOR', 1.05)
    with on_wall(170, FIRST + BAY * 6 + 1., RADIUS - .035):
        plate_sign('VAULT 13', 'ENTRANCE', .95, 'ad_blue', 'ad_cream')


def plate_sign(first, second, wide, ground_='sign_yellow', ink='ad_black'):
    pressed((0, 0), wide, .40, ((0, 0), (.0, .008), (.004, .012), (.03, .012), (.034, .009)), ground_, .05, 4)
    lettering(first, (0, .025), wide * .125, .009, ink, .15, True)
    lettering(second, (0, -.135), wide * .085, .009, ink, .15, True)
    for a in (-1, 1):
        for b in (-1, 1):
            bolt((a * (wide / 2 - .045), b * .155), .011, .008, 'steel', base=.009)
            box((a * (wide / 2 - .045), b * .155, -.02), (.016, .016, .022), 'steel_dark', chamfer=.003)
    chips(16, (-wide / 2 + .01, -.19), (wide / 2 - .01, .19), .0122, 'steel', .02, seed=len(first))


def cave():
    """A rough passage that bends away and closes in the dark."""
    ys = np.r_[10.70, np.linspace(10.78, 17.4, 50), np.linspace(17.7, 26.4, 32)]
    n = 92
    angles = 2 * np.pi * np.arange(n) / n
    rings, trodden = [], []
    for y in ys:
        t = (y - 10.7) / 15.7
        cx, cz = .35 * math.sin(t * 5.0) - 3.2 * max(t - .62, 0) ** 1.4 * 2, 1.55 + .2 * math.sin(t * 7)
        w, h = 2.45 + .35 * math.sin(t * 9 + 1), 2.15 + .30 * math.sin(t * 6)
        k = min(1, (y - 10.70) / .5)
        w, h = 2.2 * (1 - k) + w * k, 2.2 * (1 - k) + h * k
        if t > .97:
            w, h = w * .35, h * .35
        p = np.stack([cx * k + w * np.cos(angles), np.full(n, y), cz * k + HUB * (1 - k) + h * np.sin(angles)], 1)
        way = np.stack([np.cos(angles), 0 * angles, np.sin(angles)], 1)
        far = ragged(p, 1.5, .34, 60.) + np.abs(ragged(p, .55, .16, 90.)) + ragged(p * (1, 1, .5), .20, .035, 20.)
        p += way * far[:, None] * min(1., .15 + k)
        lowest = -.12 - .10 * min(1, k) + ragged(p, .8, .07, 12.)             # trodden ground
        p[:, 2] = np.where(p[:, 2] < lowest, lowest + (p[:, 2] - lowest) * .06, p[:, 2])
        trodden.append(p[:, 2] <= lowest + .004)
        rings.append(p)
    rings, trodden = np.array(rings), np.concatenate(trodden)
    m = len(ys)
    faces = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(m - 1) for k in range(n)]
    flat = rings.reshape(-1, 3)
    centres = rings.mean(1)
    ground_, stone = [], []
    for f in faces:
        c = flat[list(f)]
        normal = np.cross(c[2] - c[0], c[3] - c[1])
        middle = c.mean(0)
        if normal @ (centres[f[0] // n] + (0, 0, .4) - middle) < 0:
            f, normal = f[::-1], -normal
        (ground_ if trodden[list(f)].all() else stone).append(f)
    PARTS.append((flat, stone, 'rock', 44, 1.))
    PARTS.append((flat, ground_, 'dirt', 50, 1.))
    put(rings[-1], [tuple(range(n))], 'rock', toward=(0, 10, 1.5))
    pick = np.random.default_rng(8)                                           # stones that fell
    for i in range(46):
        y = pick.uniform(11.5, 24)
        s = pick.choice((-1, 1))
        j = int(np.argmin(np.abs(ys - y)))
        ring = rings[j]
        low = ring[ring[:, 2] < .25]
        if not len(low):
            continue
        edge = low[:, 0].max() if s > 0 else low[:, 0].min()
        size = .05 + .22 * pick.random() ** 2.5
        x = edge - s * pick.uniform(.0, .75)
        floor_ = np.interp(x, *low[np.argsort(low[:, 0])][:, [0, 2]].T)
        boulder((x, y, floor_ + size * .30), size, pick)
    # a cable that someone led out of the vault, and a lamp that no longer burns
    a = np.linspace(0, 1, 24)
    line = np.stack([-1.05 + .35 * np.sin(a * 9), 10.75 + a * 6.6, 0 * a], 1)
    for q in line:
        ring = rings[int(np.argmin(np.abs(ys - q[1])))]
        low = ring[ring[:, 2] < .6]
        low = low[np.argsort(low[:, 0])]
        q[2] = np.interp(q[0], low[:, 0], low[:, 2]) + .03
    tube(line, .016, 'rubber', 6)
    keep('cave')


def boulder(at, size, pick):
    n, m = 9, 6
    turn_ = turned(*pick.uniform(0, 360, 3))
    stretch = pick.uniform(.7, 1.25, 3)
    rings = []
    for j in range(m + 1):
        b = math.pi * (j / m - .5)
        rings.append([(math.cos(b) * math.cos(2 * math.pi * k / n + j * .3), math.cos(b) * math.sin(2 * math.pi * k / n + j * .3), math.sin(b)) for k in range(n)])
    p = np.array(rings[1:-1]).reshape(-1, 3)
    p = np.r_[p, [(0, 0, -1), (0, 0, 1)]]
    p = p * (1 + ragged(p + pick.uniform(0, 90, 3), .9, .33))[:, None]
    lim = pick.uniform(.62, .9, 3)                                            # split faces
    p = np.clip(p, -lim, lim) * stretch * size @ np.asarray(turn_).T + at
    f = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(m - 2) for k in range(n)]
    f += [(k, (k + 1) % n, len(p) - 2) for k in range(n)] + [((m - 2) * n + k, (m - 2) * n + (k + 1) % n, len(p) - 1) for k in range(n)]
    put(p, f, 'rock', away=at, crease=24)


def aged(corners, n, kind, shade, worn, light):
    """Water has run down the joints; the walk is clean in its middle; the cave goes dark."""
    x, y, z = corners[..., 0], corners[..., 1], corners[..., 2]
    concrete = np.isin(kind, ('stone', 'gun_stone'))[:, None]
    joint = np.abs((y - FIRST + BAY / 2) % BAY - BAY / 2)
    wet = np.clip(1 - joint / .55, 0, 1) * np.clip(.3 + 1.6 * ruinkit.noise3(np.stack([x, y * 5, z * .4], -1), .5), 0, 1)
    blotch = np.clip(ruinkit.noise3(corners + 30, 1.1) * 1.3, 0, 1)
    low = np.clip(1 - z / .55, 0, 1) * (np.abs(n[..., 2]) < .8)
    shade = np.where(concrete, shade * (1 - .42 * wet) * (1 - .22 * blotch) * (1 - .35 * low), shade)
    behind = y > 10.72
    shade = np.where(behind, shade * np.clip(1.02 - ((y - 12.5) / 12.8), .03, 1) ** 1.2, shade)
    worn = np.where((kind == 'lorry_grey')[:, None], np.minimum(worn, .5), worn)
    path = np.exp(-(np.abs(x) / 1.0) ** 2) * (np.abs(z) < .03) * (y < WALL)
    return shade, worn + .45 * path


def sweep():
    """Moves the door as the film does and tells where it would touch anything."""
    from mathutils import Matrix
    from mathutils.bvhtree import BVHTree
    meshes = {q.name: (np.array([v.co[:] for v in q.data.vertices]) + q.location, [tuple(p.vertices) for p in q.data.polygons]) for q in bpy.data.objects if q.type == 'MESH'}
    leaf, still = meshes.pop('vault_door'), {name: BVHTree.FromPolygons(v.tolist(), f) for name, (v, f) in meshes.items()}
    centre = np.array([0, DOOR, HUB])
    for back, along_ in [(d, 0) for d in np.linspace(0, .9, 10)] + [(.9, d) for d in np.linspace(.1, 4.4, 44)]:
        spin = np.array(Matrix.Rotation(along_ / PITCH, 3, 'Y'))
        tree = BVHTree.FromPolygons(((leaf[0] - centre) @ spin.T + centre + (along_, -back, 0)).tolist(), leaf[1])
        hits = {(name, *np.round(meshes[name][0][list(meshes[name][1][j])].mean(0), 1).tolist()) for name, other in still.items() for _, j in tree.overlap(other)}
        if hits:
            print('TOUCHES', round(back, 2), round(along_, 2), len(hits), sorted(hits)[:5])
    print('SWEPT', flush=True)


def main():
    door()
    bulkhead()
    rack()
    chamber()
    for z in (3.93,):
        warning('warn_1', -2.05, z + .06)
        warning('warn_2', 2.05, z + .06)
    keep('gate')
    count = 0
    for bay in range(BAYS):
        lining(bay)
        ground(bay)
        if bay % 2 == 1:
            for a in (152, 17):
                count += 1
                lamp(f'lamp_{count}', a, FIRST + BAY * (bay + .5))
    for i in range(BAYS):
        rib(FIRST + BAY * i)
    mouth()
    services()
    signs()
    screen, middle = terminal()
    keep('tunnel')
    for name, place, glass in LAMPS + WARNINGS:
        PARTS.extend(glass)
        keep(name, place, tint=(lambda p: np.broadcast_to(np.array([1., .10, .05]), p.shape)) if name.startswith('warn') else (lambda p: np.broadcast_to(np.array([1., .90, .72]), p.shape)))
    PARTS.extend(screen)
    keep('screen', middle, tint=lambda p: np.broadcast_to(np.array([.12, .85, .30]), p.shape))
    cave()
    finish(TITLE, 1.3, [(0, -10, 1.6), (0, -4, 1.6), (0, 4, 1.6), (0, 9, 1.8), (0, 13, 1.4)], ((-3, 3), (-11, 26), (-.05, 4)), .02, aged, stray=.15)
    if 'sweep' in ARGUMENTS:
        sweep()
    if 'renders' not in ARGUMENTS:
        return
    GLOWS.update({'lamp_glow': ((1., .90, .72), 7.), 'lamp_glow.red': ((1., .06, .03), 9.), 'screen': ((.10, .85, .26), .9)})
    game = lambda p, inward=0.: (p[0] * (1 - inward), p[2], -p[1])
    lamps = [(game(p, .10), 150, (1., .88, .70), .10) for _, p, _ in LAMPS] + [((p[0], p[2] - .05, -p[1] + .22), 28, (1., .10, .05), .08) for _, p, _ in WARNINGS]
    lamps += [(tuple(np.array(game(middle)) + (.12, .02, .30)), 2.5, (.2, 1., .4), .1)]
    hd = (1920, 1080)
    views = {'film': ((0, 1.6, 10), (0, 1.7, -10), 50, hd), 'middle': ((0, 1.6, 4.6), (-.2, 1.5, -4), 50, hd), 'door': ((0, 1.6, -5.2), (0, 1.8, -10), 60, hd), 'screen': ((-.2, 1.6, 3.4), (-1.2, 1.15, 2.0), 45, hd),
             'open': ((.0, 1.6, -5.2), (.6, 1.7, -10), 62, hd), 'pocket': ((-.6, 1.6, -8.75), (4.5, 1.5, -9.2), 62, hd), 'cave': ((0, 1.6, -11.0), (0, 1.3, -20), 55, hd), 'plain': ((0, 1.6, 10), (.9, .6, 4), 50, hd), 'back': ((.3, 1.6, -13.6), (0, 1.7, -9), 62, hd)}
    names = ARGUMENTS[ARGUMENTS.index('renders') + 1].split(',') if len(ARGUMENTS) > ARGUMENTS.index('renders') + 1 else list(views)
    shut, rolled = [q for q in names if q not in ('open', 'cave')], [q for q in names if q in ('open', 'cave')]
    if 'cave' in names:
        lamps.append(((.5, 2.3, -11.6), 420, (1., .85, .65), .1))
    if 'back' in names:
        lamps.append(((.9, 2.6, -13.2), 200, (1., .9, .75), .1))
    leaf = bpy.data.objects['vault_door']
    if shut:
        ARGUMENTS[ARGUMENTS.index('renders') + 1:] = [','.join(shut)]
        photograph(TITLE, views, lamps, power=.02)
        lamps = []
    if rolled:
        leaf.location = leaf.location + Vector((4.4, -.9, 0))
        leaf.rotation_euler = (0, 4.4 / PITCH, 0)
        ARGUMENTS[ARGUMENTS.index('renders') + 1:] = [','.join(rolled)]
        photograph(TITLE, views, lamps, power=.02)


main()
