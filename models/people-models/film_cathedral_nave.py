"""Builds the far end of the Cathedral's nave for the film of its destruction: the great window with its calm glass mask,
each pane a node of its own, the hooded statue before it, dark pillars, candles, dust and rubble.

    blender -b --python film_cathedral_nave.py -- [final] [renders [front,mask,statue,side,floor,top]]

The origin lies on the floor in the middle below the window; the nave comes from there toward the viewer.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nave_kit import *                                                        # noqa: E402,F403

TITLE = 'film_cathedral_nave'
CHANCE = np.random.default_rng(77)
bpy.ops.wm.read_factory_settings(use_empty=True)
SILL, HALF, SPRING, APEX = 4.4, 2.5, 4.9, 9.                                  # the window: its sill above the floor, the rest from the sill
PILLARS = (-1.0, -5.5, -10.0)
LINE = 5.0                                                                    # how far the pillars stand from the middle
FRONT = -12.


# ---------------------------------------------------------------------------------------------------------------------
# The mask in the window, drawn for its right half in metres from the middle of the sill.
# ---------------------------------------------------------------------------------------------------------------------

HEART = np.array([0, 4.75])
OVAL = [(0, 1.62), (.52, 1.78), (1.0, 2.5), (1.36, 3.6), (1.5, 4.7), (1.38, 5.75), (.95, 6.55), (0, 6.95)]
RIGHT = {
    'oval': (OVAL, 'stone_dark', .085),
    'brow': ([(1.5, 4.95), (1.2, 5.36), (.8, 5.42), (.42, 5.16), (.24, 4.72), (.2, 4.1), (.27, 3.62), (.44, 3.42), (.36, 3.26), (0, 3.2)], 'iron', .042),
    'lid': ([(.42, 4.62), (.62, 4.80), (.9, 4.86), (1.14, 4.74), (1.31, 4.55)], 'iron', .026),
    'lash': ([(.42, 4.62), (.66, 4.41), (.92, 4.33), (1.14, 4.38), (1.31, 4.55)], 'iron', .062),
    'inner': ([(.42, 4.62), (.24, 4.66)], 'iron', .03),
    'outer': ([(1.31, 4.55), (1.5, 4.60)], 'iron', .03),
    'cheek': ([(.44, 3.42), (.74, 3.1), (.9, 2.72), (.86, 2.3), (.72, 2.02)], 'iron', .034),
    'lip above': ([(.62, 2.72), (.3, 2.9), (.12, 2.97), (0, 2.93)], 'iron', .032),
    'lips': ([(.62, 2.72), (.3, 2.72), (0, 2.70)], 'iron', .032),
    'lip below': ([(.62, 2.72), (.36, 2.53), (0, 2.45)], 'iron', .032),
    'corner': ([(.62, 2.72), (.9, 2.72)], 'iron', .03),
    'cheekbone': ([(.3, 3.62), (.8, 3.72), (1.43, 4.12)], 'iron', .03),
    'temple': ([(.8, 5.42), (.98, 5.8), (1.02, 6.12)], 'iron', .03),
    'shoulder': ([(1.72, 3.25), (1.55, 2.3), (1.62, 1.31)], 'iron', .036),
    'band': ([(1.27, 6.02), (.7, 6.2), (0, 6.26)], 'iron', .042),
    'neck': ([(.6, 1.82), (.62, 1.1), (.86, .5), (1.0, 0)], 'stone_dark', .06),
    'collar': ([(.72, .82), (1.5, 1.28), (2.5, 1.5)], 'iron', .04)}
RAYS = [(78, 'iron'), (52, 'stone_dark'), (27, 'iron'), (3, 'stone_dark'), (-21, 'iron'), (-42, 'stone_dark')]



def drawing():
    """All lines of the window: points, material, half width."""
    outline = ogive(HALF, 0, SPRING, APEX, 14)
    loop = np.concatenate([outline, outline[:1]])

    def reaches(way, edge):
        """How far from the heart a ray meets a line."""
        a, b = edge[:-1] - HEART, edge[1:] - edge[:-1]
        cross = lambda p, q: p[..., 0] * q[..., 1] - p[..., 1] * q[..., 0]
        with np.errstate(divide='ignore', invalid='ignore'):
            t, s = cross(a, b) / cross(way, b), cross(a, way) / cross(way, b)
        return t[(s >= 0) & (s <= 1) & (t > 0)].min()
    lines, oval = [], curve(OVAL, .1)
    whole = np.concatenate([oval, oval[-2:0:-1] * (-1, 1)])
    for turn, material in RAYS:
        for s in (-1, 1):
            way = np.array([s * math.cos(math.radians(turn)), math.sin(math.radians(turn))])
            near, far = reaches(way, np.concatenate([whole, whole[:1]])), reaches(way, loop)
            lines.append((curve([HEART + way * near, HEART + way * far]), material, .06 if material != 'iron' else .036))
    arc = []
    for a in np.linspace(27, 90, 26):                                         # the halo's second ring, above, from where it leaves the frame
        way = np.array([math.cos(math.radians(a)), math.sin(math.radians(a))])
        far = reaches(way, loop)
        if far < 3.02:
            arc = [HEART + way * far]
        else:
            arc.append(HEART + way * 3.02)
    arc = np.array(arc)
    lines.append((np.concatenate([arc, arc[-2::-1] * (-1, 1)]), 'stone_dark', .06))
    for name, (points, material, wide) in RIGHT.items():
        q = curve(points, .1)
        if name == 'collar':
            lines += [(q, material, wide), (q * (-1, 1), material, wide)]
        elif abs(q[-1][0]) < 1e-6 and abs(q[0][0]) > 1e-6:                    # ends in the middle: both halves in one
            lines.append((np.concatenate([q, q[-2::-1] * (-1, 1)]), material, wide))
        elif name != 'oval':
            lines += [(q, material, wide), (q * (-1, 1), material, wide)]
    lines.append((curve([(0, 6.95), (0, 6.24)]), 'iron', .034))
    lines.append((np.concatenate([whole, whole[:1]]), 'stone_dark', .085))
    return outline, lines


AMBER, PALE, HONEY = np.array([.92, .44, .035]), np.array([1., .60, .12]), np.array([.68, .25, .016])
RED, BLOOD = np.array([.46, .018, .006]), np.array([.24, .010, .005])
GREEN, MOSS = np.array([.10, .19, .055]), np.array([.045, .10, .038])


def tone(middle, area):
    """Which glass a pane was cut from, by its place in the mask."""
    x, z = abs(middle[0]), middle[1]
    away = np.linalg.norm((middle - HEART) / (1, 1.35))
    inside = (x / 1.45) ** 2 + ((z - 4.4) / 2.6) ** 2 < 1
    if inside:
        if .75 < x < 1.05 and 4.4 < z < 4.75:                                 # the closed lids
            return HONEY * .8
        if x < .1 and 2.5 < z < 2.9:
            return HONEY * (.75 if z > 2.7 else .55)
        if z > 6.2:
            return RED
        if x < .1 and z > 3.4:
            return PALE
        if z > 5.3:
            return HONEY
        return AMBER * .8 if x > .6 and z < 3.7 else AMBER
    if z < 1.7:
        return MOSS if x < .1 else (BLOOD if z < .9 else GREEN)
    if x > 1.6 and z < 3.2:
        return MOSS
    angle = math.degrees(math.atan2(z - HEART[1], x))
    if away > 2.35 and angle > 30:
        return GREEN if angle > 60 else MOSS
    band = int(np.searchsorted([-42, -21, 3, 27, 52, 78], angle))
    return (GREEN, BLOOD, HONEY * .8, RED, HONEY, RED, AMBER)[band]


def window():
    outline, lines = drawing()
    found = [q for q in regions([q for q, _, _ in lines], outline, .26) if q[2] > .03]                       # slivers lie hidden under the frame
    found.sort(key=lambda q: (-round(q[3][1], 1), q[3][0]))
    print('PANES', len(found), 'smallest', [(q[2].round(3), q[3].round(2).tolist()) for q in sorted(found, key=lambda q: q[2])[:3]], 'largest', max(q[2] for q in found).round(2))
    for i, (v, f, area, middle) in enumerate(found):
        glass = tone(middle, area) * CHANCE.uniform(.86, 1.12)
        origin = np.array([middle[0], .16, middle[1] + SILL])
        wave = .012 * np.sin(v[:, 0] * 5 + i) * np.cos(v[:, 1] * 4 + 2 * i)
        slab(np.c_[v[:, 0], v[:, 1] + SILL], f, .145 + wave, .175 + wave, 'lamp_glow', 40)

        def stained(p, glass=glass, middle=middle, i=i):
            """Uneven in the melt, darker with old dirt toward the leads and lower down."""
            q = np.stack([p[..., 0], p[..., 1] * 0 + i * 3., p[..., 2]], -1)
            mottle = 1 + .22 * ruinkit.noise3(q, .7) + .12 * ruinkit.noise3(q + 50, .22)
            low = .80 + .26 * np.clip((p[..., 2] - SILL) / 9, 0, 1)
            return np.clip(glass * (mottle * low)[..., None], 0, 1)
        keep(f'pane_{i:02d}', origin, tint=stained)
    for q, material, wide in lines:
        q = q + (0, SILL)
        if material == 'iron':
            along(q, wide, .10, .215, 'iron')
        else:
            along(q, wide, .0, .27, 'stone_dark')
    return outline + (0, SILL)


# ---------------------------------------------------------------------------------------------------------------------
# The building round it.
# ---------------------------------------------------------------------------------------------------------------------

VAULT = ogive(LINE + .15, 10.3, 10.3, 15.75, 12)


def end_wall(outline):
    grime(.72)
    rest = np.array([(-7, -.05), (7, -.05), (7, 10.6), *(VAULT[::-1] + (0, .12)), (-7, 10.6)])
    plate([rest, ogive(HALF + .42, SILL - .3, SILL + SPRING, SILL + APEX + .5, 14)], .05, .5, 'stone')
    for grow, front, back, wide, material in ((.0, -.02, .40, .13, 'stone_dark'), (.21, -.16, .45, .13, 'stone'), (.44, -.32, .30, .15, 'stone_dark')):
        q = ogive(HALF + grow, SILL - .02, SILL + SPRING, SILL + APEX + grow * 1.45, 16)
        along(q, wide, front, back, material)
    crown = ogive(HALF + .60, SILL + .6, SILL + SPRING, SILL + APEX + .87, 9)
    for a, b in zip(crown[:-1], crown[1:]):                                   # thorns along the outermost order
        way = (b - a) / np.linalg.norm(b - a)
        for t in np.arange(.15, .99, .34 / np.linalg.norm(b - a)):
            p = a + (b - a) * t
            tip = p + np.array([-way[1], way[0]]) * .24 + way * .12 * (1 if p[0] < 0 else -1)
            spike((p[0], -.2, p[1]), (tip[0], -.30, tip[1]), .05, 'rust', 4)
    box((0, -.10, SILL - .12), (3.35, .54, .15), 'stone_dark', chamfer=.06)
    box((0, -.12, SILL - .40), (3.15, .30, .12), 'stone', chamfer=.05)
    for x in np.linspace(-2.9, 2.9, 15):                                      # a blind arcade under the sill
        turned_shaft((x, -.05), [(.10, .55), (.10, .75), (.062, .82), (.062, 3.25), (.10, 3.36), (.12, 3.5)], 8, 'stone')
    for a, b in zip(np.linspace(-2.9, 2.9, 15)[:-1], np.linspace(-2.9, 2.9, 15)[1:]):
        q = ogive((b - a) / 2 - .02, 3.4, 3.4, 3.78, 5) + ((a + b) / 2, 0)
        along(q, .04, -.12, .08, 'stone')
    box((0, -.10, .27), (3.3, .30, .30), 'stone', chamfer=.06)
    for s in (-1, 1):                                                         # tall ribs beside the window
        for x, high in ((3.55, 13.0), (3.95, 12.2), (6.15, 9.9), (6.5, 9.9)):
            turned_shaft((s * x, -.02), [(.17, 0), (.17, .7), (.11, .8), (.11, high - .3), (.15, high - .2), (.01, high + .25)], 8, 'stone', end=False)


def pillar(x, y, half=False):
    grime(.95)
    dark = 'stone_dark'
    for r, low, high in ((1.02, 0, .28), (.92, .28, .52)):
        turned_shaft((x, y), [(r, low - .04), (r, high - .05), (r - .05, high)], 8, dark)
    turned_shaft((x, y), [(.80, .5), (.80, .66), (.55, .82), (.50, 1.), (.47, 9.2), (.62, 9.55), (.80, 9.95), (.86, 10.2), (.86, 10.42)], 8, dark)
    for k in range(8):
        a = math.pi / 4 * k
        thick = .155 if k % 2 == 0 else .105
        c = (x + .56 * math.cos(a), y + .56 * math.sin(a))
        turned_shaft(c, [(thick + .07, .55), (thick + .07, .82), (thick, .95), (thick * .94, 9.0), (thick + .05, 9.12), (thick + .02, 9.25), (thick + .10, 9.6)], 8, dark, end=False)
    for z in (3.0, 6.4):                                                      # iron straps with thorns
        ring = [(x + .79 * math.cos(a), y + .79 * math.sin(a), z) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)]
        tube(ring, .045, 'rust', 4, closed=True)
        tube([(p[0], p[1], p[2] + .16) for p in ring], .03, 'rust', 4, closed=True)
        for i, p in enumerate(ring[::2]):
            a = math.pi / 4 * i
            spike((*p[:2], z + .08), (x + 1.02 * math.cos(a), y + 1.02 * math.sin(a), z + .26), .035, 'rust', 4)


def vault():
    grime(.55)
    thick = VAULT * (1.05, 1) + (0, .32)
    section = np.concatenate([VAULT, thick[::-1]])
    loft([[(p[0], y, p[1]) for p in section] for y in (.5, -4, -8, FRONT)], 'stone', crease=30)
    grime(.9)
    height = lambda x: float(np.interp(-abs(x), VAULT[:len(VAULT) // 2 + 1, 0], VAULT[:len(VAULT) // 2 + 1, 1]))
    path = curve(VAULT, .5)
    for y in PILLARS:
        along3(np.c_[path[:, 0], np.full(len(path), y), path[:, 1] - .05], .20)
    for a, b in zip(PILLARS[:-1], PILLARS[1:]):
        for s in (-1, 1):
            along3(np.array([(x, a + (b - a) * (.5 + s * x / (2 * VAULT[-1, 0])), height(x) - .03) for x in np.linspace(VAULT[0, 0], VAULT[-1, 0], 19)]), .125)
        turned_shaft((0, (a + b) / 2), [(.02, 14.9), (.16, 15.05), (.34, 15.35), (.36, 15.7)], 8, 'stone_dark', end=False)
    along3(np.array([(0, y, 15.7) for y in (.2, -3, -6, -9, FRONT)]), .11)
    for s in (-1, 1):
        box((s * 6.05, FRONT / 2 + .2, 10.52), (1.0, -FRONT / 2 + .2, .16), 'stone')
        box((s * LINE, FRONT / 2 + .2, 10.40), (.34, -FRONT / 2 + .2, .24), 'stone_dark', chamfer=.08)
        for a, b in zip(PILLARS[:-1], PILLARS[1:]):                           # pointed arches from pillar to pillar
            q = ogive((a - b) / 2 - .45, 7.9, 7.9, 10.25, 8)
            along3(np.array([(s * LINE, (a + b) / 2 + u, z) for u, z in curve(q, .5)]), .15)


def along3(points, radius):
    """A vault rib: a tube with a keel."""
    tube(points, radius, 'stone_dark', 6)


def side_walls():
    for s in (-1, 1):
        grime(.60)
        box((s * 6.9, FRONT / 2 + .2, 5.2), (.10, -FRONT / 2 + .2, 5.25), 'stone', chamfer=.02)
        grime(.75)
        for low, high, out in ((-.03, .55, .30), (4.05, 4.25, .16), (9.9, 10.36, .26)):
            box((s * (6.85 - out / 2), FRONT / 2 + .2, (low + high) / 2), (out / 2, -FRONT / 2 + .2, (high - low) / 2), 'stone_dark', chamfer=.05)
        for a, b in zip(PILLARS[:-1], PILLARS[1:]):
            m = (a + b) / 2
            for k in (-1.7, -1.15, 1.15, 1.7):
                turned_shaft((s * 6.78, m + k), [(.13, .5), (.13, .8), (.085, .9), (.085, 9.95)], 6, 'stone', end=False)
            cloth(s, m)


def cloth(s, y):
    """A long torn hanging on an iron rod."""
    grime(.8)
    tube([(s * 6.42, y - 1.0, 8.9), (s * 6.42, y + 1.0, 8.9)], .035, 'rust', 6)
    for k in (-.95, .95):
        spike((s * 6.42, y + k, 8.9), (s * 6.42, y + k * 1.28, 8.95), .06, 'rust', 4)
        tube([(s * 6.42, y + k * .85, 8.9), (s * 6.80, y + k * .85, 9.2)], .025, 'rust', 4)
    across, down = 17, 15
    front = np.empty((down, across, 3))
    ends = 2.0 + 1.5 * ruinkit.noise3(np.c_[np.arange(across) * .31, np.full(across, y), np.full(across, s * 3.)], .8) + CHANCE.uniform(-.25, .25, across)
    for j in range(across):
        t = j / (across - 1)
        z = 8.9 + (max(ends[j], .9) - 8.9) * np.linspace(0, 1, down)
        sway = (.05 + .07 * np.linspace(0, 1, down)) * math.sin(t * 19 + y)
        front[:, j] = np.c_[s * (6.42 + sway * .9), np.full(down, y - .85 + 1.7 * t), z]
    p = np.concatenate([front.reshape(-1, 3), front.reshape(-1, 3) + (s * .02, 0, 0)])
    n, faces = across * down, []
    for i in range(down - 1):
        for j in range(across - 1):
            q = (i * across + j, i * across + j + 1, (i + 1) * across + j + 1, (i + 1) * across + j)
            faces += [q, tuple(k + n for k in q[::-1])] if s > 0 else [q[::-1], tuple(k + n for k in q)]
    put(p, faces, 'cloth_dark', crease=70)


def ground():
    grime(.8)
    box((0, FRONT / 2 + .25, -.05), (7., -FRONT / 2 + .25, .045), 'dirt', chamfer=.01)
    edges = [-6.75, -5.4, -4.05, -2.7, -1.35, 1.35, 2.7, 4.05, 5.4, 6.75]
    for i, (x0, x1) in enumerate(zip(edges[:-1], edges[1:])):
        middle, y = i == 4, .05
        while y > FRONT + .05:
            long = (.92 if middle else CHANCE.choice((1.1, 1.35, 1.6)))
            end = max(y - long, FRONT)
            if end - FRONT < .4:
                end = FRONT
            if CHANCE.random() > .05 or middle:
                drop = CHANCE.uniform(0, .02)
                pieces = [(x0, x1, y, end)]
                if CHANCE.random() < .16:                                     # a cracked slab lies in two
                    t = CHANCE.uniform(.3, .7)
                    pieces = [(x0, x0 + (x1 - x0) * t, y, end), (x0 + (x1 - x0) * t, x1, y, end)]
                for a, b, c, d in pieces:
                    turn = turned(*CHANCE.normal(0, .9 if len(pieces) > 1 else .25, 2), CHANCE.normal(0, .3))
                    box(((a + b) / 2, (c + d) / 2, .0 - drop), ((b - a) / 2 - .012, (c - d) / 2 - .012, .05), 'stone_dark' if middle else 'stone', turn, .015, floor=False)
            y = end


def plinth(y):
    grime(.9)
    for r, low, high, material in ((1.75, -.02, .24, 'stone_dark'), (1.42, .24, .46, 'stone_dark')):
        turned_shaft((0, y), [(r, low), (r, high - .05), (r - .05, high)], 8, material)
    turned_shaft((0, y), [(1.12, .44), (1.12, .58), (1.02, .66), (.98, .72), (.98, 1.04), (1.02, 1.09), (1.10, 1.15), (1.10, 1.27), (1.06, 1.30)], 8, 'stone')
    for k in range(8):                                                        # rays cut round the drum
        a = math.pi / 4 * k
        out, side = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
        foot = np.array([0, y, .76]) + out * .905
        for t in np.linspace(-1, 1, 7):
            tube([foot + side * t * .05, foot + side * t * .30 + (0, 0, .25 - .06 * abs(t))], .016, 'bronze_worn', 4)


def candle(x, y, z, high, thick, lit=True):
    turned_shaft((x, y), [(thick * 1.25, z - .01), (thick, z + .02), (thick * .92, z + high), (thick * .5, z + high - .012)], 7, 'bone', end=True)
    if lit:
        turned_shaft((x, y), [(.004, z + high + .008), (.013, z + high + .03), (.010, z + high + .055), (.0, z + high + .10)], 5, 'lamp_glow', start=False, end=False, crease=80)


def stand(x, y, high, count=9):
    """An iron crown of candles on three claws."""
    grime(1.)
    turned_shaft((x, y), [(.05, .30), (.035, .45), (.028, high * .55), (.06, high * .57), (.028, high * .6), (.028, high - .12), (.07, high - .03), (.03, high + .06), (.012, high + .34)], 7, 'iron')
    for k in range(3):
        a = 2.094 * k + x
        d = np.array([math.cos(a), math.sin(a)])
        tube([(x, y, .5), (*(np.array([x, y]) + d * .16), .34), (*(np.array([x, y]) + d * .30), .10), (*(np.array([x, y]) + d * .40), .05)], [.03, .028, .024, .03], 'iron', 5)
    for r, z, n in ((.42, high, count), (.22, high + .22, max(4, count // 2))):
        ring = [(x + r * math.cos(a), y + r * math.sin(a), z) for a in np.linspace(0, 2 * math.pi, 18, endpoint=False)]
        tube(ring, .018, 'iron', 4, closed=True)
        for a in np.linspace(0, 2 * math.pi, 4, endpoint=False) + .4:
            tube([(x, y, z - .10), (x + r * math.cos(a), y + r * math.sin(a), z)], .013, 'iron', 4)
        for a in np.linspace(0, 2 * math.pi, n, endpoint=False) + CHANCE.uniform(0, 1):
            p = (x + r * math.cos(a), y + r * math.sin(a))
            turned_shaft(p, [(.012, z), (.045, z + .025), (.050, z + .035)], 7, 'iron')
            if CHANCE.random() < .92:
                candle(*p, z + .035, CHANCE.uniform(.05, .26), .024, CHANCE.random() < .85)


def rubbish():
    w = ruinkit.Works(5)
    spots = [((-6.1, -3.1), .8, .34), ((6.0, -7.6), .9, .42), ((-5.9, -8.6), .7, .25), ((6.2, -.9), .6, .3), ((3.7, -9.6), .7, .16), ((-3.6, -.8), .6, .18)]
    whole = ruinkit.block
    ruinkit.block = lambda w, at, half, *rest: whole(w, at, np.asarray(half) * .42, *rest)
    for (x, y), size, high in spots:
        ruinkit.heap(w, (x, y), (size, size * .8), high, 'stone', CHANCE.uniform(0, 3), .8)
    ruinkit.block = lambda *_: None                                           # dust lies in soft drifts, without lumps
    for (x, y), size, high in (((-6.2, -6.0), 1.1, .20), ((6.3, -4.0), 1.0, .18), ((-2.6, -10.2), 1.2, .09), ((4.0, -.7), .9, .14), ((3.2, -7.2), 1.0, .07)):
        ruinkit.heap(w, (x, y), (size, size), high, 'dirt', 0, 1.)
    ruinkit.block = whole
    ruinkit.debris(w, spots, 85, 'stone', lambda x, y: abs(x) < 6.7 and FRONT + .3 < y < -.4, .30)
    borrow(w, (-6.85, FRONT), (6.85, .1))
    for _ in range(150):                                                      # crumbs of the vault all over the floor
        x, y, size = CHANCE.uniform(-6.5, 6.5), CHANCE.uniform(FRONT + .2, -.5), CHANCE.uniform(.02, .07)
        if abs(x) < 1.8 and -4.7 < y < -1.1:
            continue
        ruinkit_block((x, y, .055 + size * .3), size * CHANCE.uniform(.6, 1.4, 3))


def ruinkit_block(at, half):
    w = ruinkit.Works(int(CHANCE.integers(1 << 30)))
    ruinkit.block(w, at, half, 'stone', turned(*CHANCE.uniform(-40, 40, 2), CHANCE.uniform(0, 360)), 1., .45)
    borrow(w)


# ---------------------------------------------------------------------------------------------------------------------
# The statue: four metres, from the hem to the point of the hood.
# ---------------------------------------------------------------------------------------------------------------------

STATUE = np.array([0, -2.9, 1.30])
WRIST, WAY, PALM = np.array([1.0, -.80, 2.14]), np.array([.34, -.78, .40]), np.array([-.10, -.50, .86])
HAND = .0255


def robed(p):
    q = mirrored(p)
    x, y, z = q[:, 0], q[:, 1], q[:, 2]
    angle = np.arctan2(p[:, 0], -(y - .05))
    wide = np.interp(z, (0, .35, 1.2, 2.1, 2.6, 3.0), (.80, .70, .56, .46, .50, .40)).astype(np.float32)
    round_ = np.sqrt((x / 1.0) ** 2 + ((y - .05) / .80) ** 2)
    fold = np.clip((2.35 - z) / 1.6, 0, 1)
    wave = np.sin(angle * 7.5 + .9 * np.sin(z * 1.1 + p[:, 0]) + .4 * np.sin(angle * 2.3))
    d = (round_ - wide - fold * (.075 * np.abs(wave) ** 1.5 * np.sign(wave) + .02 * np.sin(angle * 19 + z * 2))) * .72
    d = overlap(d, np.maximum(-z, z - 3.05), .15)
    d = blend(d, ellipsoid(q, (0, .06, 2.78), (.68, .40, .42)), .25)
    # The arms come forward out of wide sleeves that hang almost to the knee.
    elbow, wrist = (.86, -.10, 2.10), WRIST
    d = blend(d, limb(q, (.50, .06, 2.86), elbow, .235, .20), .16)
    sleeve = limb(q, elbow, wrist * (.97, .93, 1.), .20, .235)
    t = np.clip((-.02 - y) / .72, 0, 1)
    drop = 2.02 - .78 * np.sin(np.clip(t, 0, 1) * 2.1) ** 1.4
    hang = np.maximum(np.abs(x - .92 - .02 * np.sin(z * 14)) - (.04 + .085 * np.clip(z - drop, 0, .7) + .012 * np.sin(y * 24)), np.maximum(drop - z, z - 2.12))
    hang = overlap(hang * .8, np.maximum(y + .05, -.79 - y), .06)
    sleeve = blend(sleeve, hang, .12)
    ripple = .012 * np.sin((y * 9 + z * 16)) * np.clip((2.1 - z) / .4, 0, 1)
    d = blend(d, sleeve - ripple, .10)
    d = carve(d, limb(q, wrist * (1, .72, 1.), wrist * (1.02, 1.3, 1.), .165, .19), .03)
    # A broad stole down the front, notched like rays, and a cord.
    front = np.clip((-.10 - y) / .1, 0, 1)
    strip = np.clip((.185 - x) / .02, 0, 1) * front * np.clip((2.62 - z) / .04, 0, 1) * np.clip((z - .22) / .04, 0, 1)
    rim = np.clip((.024 - np.abs(x - .155)) / .012, 0, 1) * strip
    fan = np.abs(np.sin(np.arctan2(x, np.mod(z + .1, .62) + .06) * 7)) * strip * (x < .135) * np.clip(1 - np.abs(np.mod(z + .1, .62) - .28) / .27, 0, 1)
    d = d - .030 * strip - .018 * rim - .022 * fan
    cord = np.abs(z - 2.18 + .05 * np.cos(angle)) - .035
    d = d - .035 * np.clip(-cord / .015, 0, 1) * (np.abs(x) < .56) * (.75 + .25 * np.sin(angle * 40 + z * 60))
    d = blend(d, strand(p, [(.24, -.42, 2.16), (.27, -.50, 1.8), (.25, -.55, 1.35)], [.03, .026, .03]), .02)
    d = blend(d, ellipsoid(p, (.25, -.555, 1.26), (.05, .05, .11)), .02)
    # The hood, its mouth, the folds that gather round the neck.
    hood = blend(ellipsoid(q, (0, .04, 3.40), (.37, .43, .47)), limb(q, (0, .02, 3.55), (0, .16, 3.94), .30, .06), .22)
    hood = hood - .012 * np.sin(np.arctan2(x, z - 3.2) * 13 + y * 6) * np.clip((y + .3) / .2, 0, 1)
    d = blend(d, hood, .14)
    for low, out, thick in ((3.02, .30, .075), (2.90, .41, .07), (2.77, .50, .055)):
        d = blend(d, strand(q, [(0, -.42 - .04 * (3.02 - low), low - .10), (out * .55, -.36, low), (out, -.12, low + .14), (out * .98, .18, low + .20)], [thick, thick, thick * .95, thick * .8]), .05)
    d = carve(d, overlap(ellipsoid(q, (0, -.42, 3.42), (.235, .46, .34)), -(z - 3.10), .06), .035)
    lip = np.abs(ellipsoid(q, (0, -.42, 3.42), (.255, .46, .36))) - .022
    d = blend(d, overlap(lip, np.maximum(np.abs(y + .30) - .055, 2.98 - z), .02), .03)
    return d


def calm(p):
    """The face under the hood: eyes closed, a little bowed. The closed lids are full, so that no hollow looks out."""
    q = mirrored((p - vec(0, -.12, 3.415)) @ turned(x=12) / np.float32(.0225))
    d = face((p - vec(0, -.12, 3.415)) @ turned(x=12) / np.float32(.0225))
    d = blend(d, ellipsoid(q, (3.15, -6.7, .1), (2.3, 2.35, 1.75)), .9)
    d = carve(d, strand(q, [(1.5, -8.75, -.55), (2.5, -9.05, -1.05), (3.7, -8.95, -1.1), (4.8, -8.0, -.5)], [.12, .2, .2, .12]), .15)
    d = blend(d, ellipsoid(q, (3.9, -5.6, -5.4), (2.7, 2.6, 3.4)), 1.8)
    d = blend(d, ellipsoid(q, (1.9, -5.2, 3.9), (4.2, 4.1, 3.1)), 2.6)
    return d * .0225


def statue():
    parts = [(*sculpt(robed, (-1.35, -1.12, -.03), (1.35, 1.0, 4.03), .0145, 28000), 'stone'), (*sculpt(calm, (-.24, -.46, 3.05), (.24, .12, 3.72), .0065, 7000), 'stone')]
    way = WAY / np.linalg.norm(WAY)
    palm = PALM - way * (PALM @ way)
    palm /= np.linalg.norm(palm)
    for s in (-1, 1):
        w, q = way * (s, 1, 1), palm * (s, 1, 1)
        thumb = np.cross(w, q)
        thumb *= np.sign(thumb[0]) * s                                        # palms up: the thumbs point outward
        axes, at = np.stack([thumb, -q, w], 1).astype(np.float32), WRIST * (s, 1, 1)

        def open_hand(p, axes=axes, at=at):
            return hand((p - at.astype(np.float32)) @ axes / np.float32(HAND), ((6, 14, 12), (4, 12, 12), (7, 16, 14), (10, 18, 16)), 1.) * HAND
        middle = at + w * .22
        parts.append((*sculpt(open_hand, middle - .40, middle + .40, .0055, 3400), 'stone'))
    keep('statue', STATUE, [(v + STATUE, f, n, bulge, m) for v, f, n, bulge, m in parts], extras={'height': 4.0})


def main():
    outline = window()
    end_wall(outline)
    side_walls()
    for s in (-1, 1):
        for y in PILLARS:
            pillar(s * LINE, y)
    vault()
    ground()
    plinth(STATUE[1])
    for x, y, high in ((-2.35, -2.5, 2.05), (2.3, -2.7, 2.1), (-3.0, -4.3, 1.7), (3.05, -4.2, 1.75), (-3.2, -1.2, 1.9), (3.25, -1.3, 1.85)):
        stand(x, y, high)
    for _ in range(46):                                                       # and candles on the steps
        a, tier = CHANCE.uniform(-math.pi, 0), CHANCE.integers(2)
        r = (1.56, 1.23)[tier]
        candle(r * math.cos(a) * .96, STATUE[1] + r * math.sin(a) * .96, (.235, .455)[tier], CHANCE.uniform(.04, .24), CHANCE.uniform(.02, .038), CHANCE.random() < .8)
    rubbish()
    keep('nave')
    statue()
    finish(TITLE, 3., [(0, -11, 1.7), (-3, -10.5, 5), (3, -11, 9), (0, -8, 3)], ((-6.8, 6.8), (-11, .3), (0, 15.5)))
    pictures(TITLE, {'front': ((0, 0, 6.6), (0, -19.5, 3.6), 24, (1100, 1250)), 'mask': ((0, 0, SILL + 4.6), (0, -11.5, 7.0), 34, (900, 1250)),
                     'statue': ((0, -2.9, 3.3), (1.4, -8.6, 2.6), 40, (950, 1250)), 'side': ((5.4, -3.6, 4.6), (-4.6, -11.2, 2.2), 24, (1200, 1100)),
                     'floor': ((0, -3.2, .7), (-1.6, -8.6, 2.2), 30, (1300, 850)), 'top': ((0, -3, 13), (0, -11.6, 3.0), 20, (1100, 1000)),
                     'face': ((0, -3.2, 4.72), (.35, -5.2, 4.3), 50, (900, 900))},
             [((0, -6.5, 8.5), 900, (1, .86, .70), 1.2), ((-3.5, -10.5, 5.5), 420, (.75, .82, 1.), 1.), ((0, -2.6, 2.6), 120, (1, .6, .25), .3), ((0, -13, 8), 700, (.85, .88, 1.), 1.5)], .25)


main()
