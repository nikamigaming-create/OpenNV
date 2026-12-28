"""Builds what the eyes in Vault 13 look at when it falls: a plain passage, and a room that has been shot to pieces.

    blender -b --python film_watched_vault.py -- (passage|room) [deliver] [renders [view,view]]

Both are plain on purpose. They are seen small, grey and through grain, and whoever moves in them must be read at once.
The passage begins at the origin and runs away from the viewer. The room has its origin in the middle of its floor.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vault_kit import *                                                       # noqa: E402,F403

WALL, SEAM, SLAB, EDGE, DARK = 'ad_grey', 'ad_black', 'stone', 'steel_dark', 'steel_dark'
HALF, TOP, FIRST, LONG, PLATE = 1.2, 2.55, -2.4, 15.6, 1.2                    # half the width, the height, where it starts, how long, one plate
WIDE, DEEP, HIGH = 5.0, 4.0, 3.9                                              # half the room each way, and its height


def plates(length, high, each, below=.14):
    """Smooth plates side by side with a dark gap between them, over a low skirting."""
    box((0, high / 2, -.05), (length / 2, high / 2, .03), SEAM, chamfer=.002)
    count = round(length / each)
    for i in range(count):
        x = (i + .5 - count / 2) * each
        pressed((x, (high + below) / 2 + .01), each - .022, high - below - .03, ((0, -.02), (0, .0), (.012, .008)), WALL, .012, 2)
        for y in (below + .09, high - .10):
            for side in (-1, 1):
                bolt((x + side * (each / 2 - .055), y), .010, .006, 'steel', base=.008)
    box((0, below / 2, .012), (length / 2, below / 2, .022), EDGE, chamfer=.008)


def paving(x0, x1, y0, y1, each):
    """Large slabs with open joints."""
    box(((x0 + x1) / 2, (y0 + y1) / 2, -.09), ((x1 - x0) / 2, (y1 - y0) / 2, .04), SEAM, chamfer=.002)
    nx, ny = max(1, round((x1 - x0) / each)), round((y1 - y0) / each)
    dx, dy = (x1 - x0) / nx, (y1 - y0) / ny
    for i in range(nx):
        for j in range(ny):
            box((x0 + (i + .5) * dx, y0 + (j + .5) * dy, -.03), (dx / 2 - .009, dy / 2 - .009, .03), SLAB, turned(*CHANCE.normal(0, .04, 2), 0), .006)


def lamp_on_bracket():
    """A bulkhead lamp: a tin dish, a cage of three bars and a thick glass."""
    turned_shaft((0, 0), [(.115, 0), (.115, .035), (.10, .05)], 20, EDGE)
    turned_shaft((0, 0), [(.082, .05), (.080, .09), (.060, .125), (.02, .14), (.001, .142)], 18, 'lamp_glow', crease=80)
    for a in (0, 60, 120):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        tube([(c * r, s * r, z) for r, z in ((-.10, .04), (-.09, .11), (-.05, .155), (.05, .155), (.09, .11), (.10, .04))], .006, 'steel', 6)


def passage():
    end = FIRST + LONG
    middle = (FIRST + end) / 2
    for side in (-1, 1):
        with On((side * HALF, middle, 0), (0, -side, 0), (0, 0, 1)):
            plates(LONG, TOP, PLATE)
    paving(-HALF, HALF, FIRST, end, PLATE)
    box((0, middle, TOP + .05), (HALF + .05, LONG / 2, .04), DARK, chamfer=.002)
    for y in np.arange(FIRST + PLATE, end, PLATE):
        box((0, y, TOP - .02), (HALF, .045, .045), EDGE, chamfer=.008)
    for x in (-.55, .55):
        box((x, middle, TOP - .005), (.03, LONG / 2, .025), EDGE, chamfer=.006)
    with On((-HALF, 3.0, 0), (0, 1, 0), (0, 0, 1)):
        cabin_door()
    with On((0, end, 0), (1, 0, 0), (0, 0, 1)):
        plates(2 * HALF, TOP, PLATE)
        sheet([rounded(1.30, 2.15, .12, 4, (0, 1.10)), rounded(1.06, 1.93, .08, 4, (0, 1.08))], .01, .07, EDGE)
        pressed((0, 1.08), 1.05, 1.92, ((0, .0), (.02, .02), (.06, .02), (.075, .032)), WALL, .08)
    with On((HALF, 5.4, 0), (0, -1, 0), (0, 0, 1)):
        lettering('LEVEL 3', (0, 1.72), .17, .0095, 'ad_black', middle=True)
        lettering('MESS   CLINIC', (0, 1.50), .10, .0095, 'ad_black', middle=True)
    keep('passage')
    with On((HALF - .015, 2.6, 2.28), (0, -1, 0), (0, 0, 1)):
        lamp_on_bracket()
    keep('lamp', (HALF - .2, 2.6, 2.26), tint=lambda p: np.ones(p.shape))
    finish('film_watched_passage', 1.1, [(.9, -1.2, 2.3), (-.9, 4, 1.4), (0, 9, 1.5)], ((-1.1, 1.1), (0, 12), (.05, 2.4)), .012, stained, stray=.15)
    deliver('film_watched_passage')
    GLOWS['lamp_glow'] = ((.92, .96, 1.), 14.)
    photograph('film_watched_passage', {'eye': ((.75, 2.35, 1.9), (-.22, .75, -4.5), 58, (960, 720)), 'low': ((0, 1.5, 1.5), (0, 1.2, -6), 55, HD)},
               [((HALF - .28, 2.15, -2.6), 60, (.92, .96, 1.), .06), ((0, 2.3, -10), 14, (.92, .96, 1.), .2)], power=.12)


def cabin_door():
    """The one door: dark, deep in its frame, with a round pane."""
    sheet([rounded(1.24, 2.22, .14, 5, (0, 1.12)), rounded(.98, 1.96, .10, 5, (0, 1.10))], .0, .085, EDGE)
    pressed((0, 1.10), .97, 1.95, ((0, .0), (.02, .02), (.08, .02), (.095, .034)), WALL, .10, 4)
    ring_on((0, 1.55, .035), (0, 0, 1), .15, .20, .05, EDGE, 24, 8)
    turned_shaft((0, 1.55), [(.15, .034), (.15, .042), (.001, .046)], 24, 'glass_dark')
    pressed((.36, 1.02), .10, .24, ((0, .03), (.006, .05), (.012, .05)), EDGE, .02)
    pipe([(.36, 1.09, .05), (.36, 1.09, .10), (.22, 1.09, .10)], .012, 'steel', 8, .03)


def stained(corners, n, kind, shade, worn, light):
    """Damp has run down the plates, and the floor is walked grey along its middle."""
    x, y, z = corners[..., 0], corners[..., 1], corners[..., 2]
    noise = lambda size, k: ruinkit.noise3(corners + k, size)
    upright = np.abs(n[..., 2]) < .5
    run = np.clip(ruinkit.noise3(corners * (1, 1, .10) + 30, .16) * 1.5 - .3, 0, 1) * upright
    foot = np.clip(1 - z / .5, 0, 1) * upright
    return shade * (1 - .28 * run) * (1 - .20 * np.clip(noise(.8, 7) * 1.5, 0, 1)) * (1 - .35 * foot), worn + .3 * foot


def room():
    paving(-WIDE, WIDE, -DEEP, DEEP, 1.25)
    for at, along, length in (((0, DEEP, 0), (1, 0, 0), 2 * WIDE), ((0, -DEEP, 0), (-1, 0, 0), 2 * WIDE), ((WIDE, 0, 0), (0, -1, 0), 2 * DEEP), ((-WIDE, 0, 0), (0, 1, 0), 2 * DEEP)):
        with On(at, along, (0, 0, 1)):
            plates(length, HIGH, 2.0, .20)
            box((0, 2.62, .03), (length / 2, .035, .035), EDGE, chamfer=.010)
    box((0, 0, HIGH + .05), (WIDE, DEEP, .04), DARK, chamfer=.002)
    for x in np.arange(-WIDE + 1.25, WIDE, 1.25):
        box((x, 0, HIGH - .06), (.05, DEEP, .08), EDGE, chamfer=.01)
    grating(-WIDE + .1, WIDE - .1, DEEP - .72, DEEP - .12, .05, .16, .03, .004)
    with On((0, DEEP, 0), (1, 0, 0), (0, 0, 1)):
        shot_screen((-1.7, 1.62))
        for x in (-4.0, 3.9):
            turned_shaft((x, 3.1), [(.30, .0), (.30, .06), (.25, .09), (.22, .05), (.001, .05)], 24, EDGE)
            for y in np.linspace(-.16, .16, 5):
                box((x, 3.1 + y, .06), (math.sqrt(.23 ** 2 - y * y), .012, .02), 'steel', chamfer=.003)
        burn((1.2, 1.1), 1.0, 5)
        holes(26, (-.6, .5), (3.0, 2.4), 3)
    desk((1.35, DEEP - .62), 168, wrecked=True)
    desk((3.4, DEEP - .75), 180)
    desk((WIDE - .75, 2.1), 90)
    desk((WIDE - .75, -3.0), 90)
    for y in (.0, -1.75):
        with On((WIDE, y, 0), (0, -1, 0), (0, 0, 1)):
            instrument_column()
    rubble((1.0, 2.6), 90, 1.5, 7)
    rubble((-1.6, 2.7), 34, .7, 8)
    dropped_gun((-.45, 1.0), 25)
    keep('room')
    machine((.9, -1.2))
    keep('machine', (.9, -1.2, 0))
    with On((.9, -1.2, 0), **FLOOR):
        a = np.linspace(0, 2 * math.pi, 40, endpoint=False)
        tube(np.c_[.50 * np.cos(a), .50 * np.sin(a), np.full(40, 2.20)], .035, 'lamp_glow', 8, closed=True)
    keep('halo', (.9, -1.2, 2.2), tint=lambda p: np.ones(p.shape))
    finish('film_watched_room', 1.6, [(-4.2, -3.2, 3.3), (-3.0, -3.3, 3.2), (-3.2, 2.6, 3.2), (4, 0, 2.5)], ((-4, 4.5), (-3, 3.5), (.05, 2.5)), .012, stained, stray=.25)
    deliver('film_watched_room')
    GLOWS['lamp_glow'] = ((.92, .96, 1.), 9.)
    small = (960, 720)
    photograph('film_watched_room', {'wreck': ((-1.6, 3.4, 2.6), (.4, .4, -3.0), 52, small), 'cone': ((-.8, 3.3, 3.0), (4.6, .7, .5), 48, small), 'machine': ((-2.9, 3.2, -2.4), (1.1, 1.2, 1.2), 44, small)},
               [((4.1, 3.3, .0), 120, (.92, .96, 1.), .08), ((.9, 3.3, 1.2), 150, (.92, .96, 1.), .1), ((-1, 3.4, -1), 110, (.92, .96, 1.), .3)], power=.12)


def shot_screen(at):
    """A screen as wide as a man is tall. A burst went through it and left a black hole with a ragged edge."""
    x, y = at
    pressed(at, 1.9, 1.15, ((0, .0), (.0, .14), (.03, .17), (.09, .17), (.11, .13)), EDGE, .12, 4)
    pressed(at, 1.66, .92, ((0, .13), (.02, .142), (.05, .146)), 'tin', .10, 4)
    a = np.linspace(0, 2 * math.pi, 26, endpoint=False)
    r = CHANCE.uniform(.13, .36, 26)
    sheet([np.c_[x + .28 + r * 1.25 * np.cos(a), y + .12 + r * np.sin(a)]], .146, .149, 'ad_black')
    for k in range(9):
        b = CHANCE.uniform(0, 2 * math.pi)
        far = CHANCE.uniform(.45, .8)
        line = np.array([(x + .28 + t * far * 1.2 * math.cos(b + .25 * t), y + .12 + t * far * math.sin(b + .25 * t)) for t in np.linspace(.3, 1, 6)])
        inside = (np.abs(line[:, 0] - x) < .78) & (np.abs(line[:, 1] - y) < .41)
        if inside.sum() > 2:
            sheet([ribbon(line[inside], .008)], .146, .1485, 'ad_black')


def burn(at, size, seed):
    """Soot on a wall, in ragged tongues that grow thinner upward."""
    chance = np.random.default_rng(seed)
    for _ in range(9):
        x, wide, tall = at[0] + chance.normal(0, size * .45), chance.uniform(.10, .25), chance.uniform(.4, 1.2) * size
        rows = np.linspace(0, 1, 7)
        left = [(x - wide * (1 - t) * chance.uniform(.7, 1.2), at[1] - .3 + t * tall) for t in rows]
        right = [(x + wide * (1 - t) * chance.uniform(.7, 1.2), at[1] - .3 + t * tall) for t in rows[::-1]]
        sheet([np.array(left + right)[::-1]], .0085, .0095 + chance.uniform(0, .001), 'ad_black')


def holes(count, low, high, seed):
    """What a long burst leaves in a steel wall."""
    chance = np.random.default_rng(seed)
    for _ in range(count):
        p = chance.uniform(low, high)
        r = chance.uniform(.018, .034)
        turned_shaft(p, [(r * 1.7, .008), (r * 1.3, .018), (r, .010)], 9, 'steel')
        turned_shaft(p, [(r, .0105), (.001, .011)], 9, 'ad_black')


def desk(at, turn, wrecked=False):
    """A steel desk with a sloping board of switches and two small panes. The wrecked one has lost its lid and leans."""
    t = math.radians(turn)
    lean = .16 if wrecked else 0
    with On((*at, -.02 if wrecked else 0), (-math.cos(t), -math.sin(t), lean), (0, 0, 1)):
        w = .62
        side = [(-.32, 0), (-.32, .70), (-.05, .78), (.20, 1.02), (.32, 1.02), (.32, 0)]
        loft([[(x, y, -z) for z, y in side] for x in (-w, w)], WALL, crease=25)
        for x in (-w, w):
            plate_at = [(x, y, -z) for z, y in side]
            put(plate_at, [tuple(range(6))], WALL, toward=(x * 9, .5, 0), crease=20)
        with On((0, .90, -.075), (1, 0, 0), (0, .72, -.69)):
            for i in range(-1, 2, 2):
                pressed((i * .36, .02), .34, .24, ((0, .0), (.0, .02), (.02, .02), (.03, .008)), EDGE, .03)
                pressed((i * .36, .02), .27, .17, ((0, .008), (.004, .012)), 'ad_black' if wrecked else 'tin', .02)
            for i in range(5):
                for j in range(3):
                    box((-.12 + i * .06, -.07 + j * .07, .012), (.018, .022, .012), 'steel' if (i + j) % 3 else 'ad_black', chamfer=.004)
        if wrecked:
            for k in range(16):
                a = CHANCE.uniform(0, math.pi)
                r = CHANCE.uniform(.15, .45)
                start = np.array([CHANCE.uniform(-.4, .4), .85, CHANCE.uniform(-.1, .1)])
                tube([start, start + (math.cos(a) * r * .5, .18, r * .5), start + (math.cos(a) * r, CHANCE.uniform(-.2, .15), r)], .009, 'ad_black', 5)
            for k in range(9):
                c = np.array([CHANCE.uniform(-.5, .5), CHANCE.uniform(.75, 1.15), CHANCE.uniform(-.2, .25)])
                box(c, CHANCE.uniform(.05, .20, 3) * (1, .7, .12), EDGE, turned(*CHANCE.uniform(-60, 60, 3)), .004)


def instrument_column():
    """A flat steel tongue that comes down the wall and runs out over the floor, with meters let into it."""
    w = .30
    line = [(3.3, .10), (2.4, .12), (1.3, .15), (.65, .22), (.30, .36), (.10, .58), (.02, .90)]
    path = curve(line, .10)
    ring = [*path, *(np.array(path[::-1]) - (.0, .03))]
    loft([[(x, y, z) for y, z in ring] for x in (-w, w)], 'tin', True, True, crease=60)
    for x in (-w - .02, w + .02):
        tube([(x, y, z - .01) for y, z in path], .028, EDGE, 8)
    for y, high in ((2.35, .14), (2.12, .14), (1.89, .14)):
        pressed((0, y), .34, high, ((0, .12), (.0, .165), (.015, .165), (.025, .150)), EDGE, .02)
        pressed((0, y), .27, high - .06, ((0, .15), (.003, .154)), 'ad_black', .01)
    pressed((0, 1.52), .36, .36, ((0, .12), (.0, .175), (.02, .175), (.03, .160)), EDGE, .03)
    for i in range(5):
        for j in range(5):
            box((-.10 + i * .05, 1.42 + j * .05, .165), (.017, .017, .010), 'ad_black' if CHANCE.random() < .4 else 'steel', chamfer=.003)


def rubble(at, count, spread, seed):
    """Torn sheet, panes and lumps that came down round a place."""
    chance = np.random.default_rng(seed)
    for _ in range(count):
        x, y = at + chance.normal(0, spread * .5, 2) * (1.3, .8)
        size = chance.uniform(.02, .11) * (1.6 if chance.random() < .12 else 1)
        if abs(x) > WIDE - .3 or y > DEEP - .3:
            continue
        half = chance.uniform(.4, 1, 3) * size * (1, 1, .3)
        box((x, y, half[2] * .8), half, ('steel', EDGE, 'ad_black', WALL)[chance.integers(4)], turned(*chance.uniform(-14, 14, 2), chance.uniform(0, 360)), .004)


def dropped_gun(at, turn):
    """A hunting rifle that somebody let fall."""
    t = math.radians(turn)
    with On((*at, .035), (math.cos(t), math.sin(t), 0), (-math.sin(t), math.cos(t), 0)):
        tube([(.10, .02, 0), (.72, .02, 0)], .013, 'gun_plate', 10)
        box((.0, .01, 0), (.15, .030, .020), 'gun_plate', chamfer=.006)
        loft([[(x, y + s * h, z) for s, z in ((-1, -.018), (1, -.018), (1, .018), (-1, .018))] for x, y, h in ((.42, -.01, .016), (.12, -.02, .024), (-.14, -.02, .026), (-.24, -.05, .024), (-.55, -.09, .058))], 'wood', True, True, crease=50)


def machine(at):
    """The heart of the room: a drum on a neck of pipes that carries a ring of light, on a round grated platform."""
    x, y = at
    with On((x, y, 0), **FLOOR):
        turned_shaft((0, 0), [(1.25, 0), (1.25, .05), (1.19, .08), (.80, .08)], 40, EDGE)
        turned_shaft((0, 0), [(.80, .08), (.55, .085)], 40, 'steel')
        for k in range(20):
            a = 2 * math.pi * k / 20
            turned_shaft((1.05 * math.cos(a), 1.05 * math.sin(a)), [(.028, .08), (.028, .105), (.018, .11)], 6, 'steel')
        turned_shaft((0, 0), [(.52, .08), (.52, .26), (.42, .34), (.30, .36)], 28, WALL)
        for k in range(12):
            a = 2 * math.pi * k / 12
            r = .25 + .07 * (k % 2)
            c, s = math.cos(a), math.sin(a)
            tube([(.42 * c, .42 * s, .30), (r * c, r * s, .52), (r * c, r * s, 1.40), (.40 * c, .40 * s, 1.66)], .040 if k % 2 else .028, 'steel_dark' if k % 3 else 'copper', 9)
        turned_shaft((0, 0), [(.16, .3), (.16, 1.7)], 16, 'ad_black')
        for z in (.75, 1.15):
            turned_shaft((0, 0), [(.30, z), (.36, z), (.36, z + .05), (.30, z + .05)], 24, 'steel')
        turned_shaft((0, 0), [(.36, 1.60), (.62, 1.72), (.66, 1.80), (.66, 2.02), (.58, 2.10), (.52, 2.10)], 32, WALL)
        turned_shaft((0, 0), [(.46, 2.10), (.44, 2.24), (.30, 2.34), (.001, 2.38)], 28, EDGE)
        for k in range(8):
            a = 2 * math.pi * k / 8
            with On((.665 * math.cos(a), .665 * math.sin(a), 1.91), (-math.sin(a), math.cos(a), 0), (0, 0, 1)):
                pressed((0, 0), .30, .14, ((0, -.02), (.0, .012), (.01, .018)), 'ad_black' if k % 2 else 'steel', .02)
        for k in range(7):
            a = 2 * math.pi * k / 7 + .2
            c, s = math.cos(a), math.sin(a)
            tube([(.3 * c, .3 * s, 2.30), (.42 * c, .42 * s, 2.52), (.62 * c, .62 * s, 2.40), (.64 * c, .64 * s, 2.05)], .018, 'ad_black', 7)


begin()
{'passage': passage, 'room': room}[ARGUMENTS[0]]()
