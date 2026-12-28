"""Builds the command hall of the vault after the fight, for the film that ends Fallout when the vault falls.

    blender -b --python film_command_hall.py -- [final] [renders [panel,middle,door,lockers,desk,low,plain]]

An octagon, 11.3 m from wall to wall and 3.6 m high, seen from one place high in a corner. The middle stays free for
the round console. The wall's panels are those of the overseer's corridor.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from steel_kit import *                                                       # noqa: E402,F403
from film_overseer_corridor import CLEAR, FRAME, LOWER, UPPER, louvre, side_door, switch_boxes, DOORS  # noqa: E402

TITLE = 'film_command_hall'
APOTHEM, HIGH, WALL = 5.65, 3.6, 2.40                                         # from the middle to a wall; the ceiling; top of the panels
SIDE = APOTHEM * math.tan(math.pi / 8)                                        # half of one side, 2.34
CORNER = APOTHEM / math.cos(math.pi / 8)
W = CLEAR / 2
BAY = SIDE - W - .13                                                          # the middle of a panel from the middle of its side
PANEL, EMBLEM, DOORWAY, LOCKERS, DESK, SIDE_DOOR = 0, 1, 2, 3, 6, 7            # which side carries what; 4 and 5 meet at the camera
CAMERA = np.array([-4.2, -4.2, 3.1])
SOOT = [((3.75, 3.95, 1.75), .95), ((-1.55, 5.2, 2.35), .95), ((5.2, -1.6, 1.3), .80), ((-3.2, 4.5, 1.2), .75), ((2.3, -5.2, 1.7), .8), ((3.9, -3.2, 0.), 1.0), ((-1.1, 4.3, 0.), 1.15), ((3.9, 1.0, 0.), .8)]
STAINS = []                                                                   # nets of corners on the surfaces, for the soot: points and places in the picture
PIECES = {}                                                                   # what becomes a node of its own: name -> (origin, parts)
COLOURS.update({'screen': (.012, .030, .022), 'lamp_dead': (.42, .44, .42)})


def side(k):
    """Frame of a wall: x to the right as one looks at it, y up, z into the hall."""
    a = math.radians(22.5 + 45 * k)
    return On((APOTHEM * math.cos(a), APOTHEM * math.sin(a), 0), (math.sin(a), -math.cos(a), 0), (0, 0, 1))


def piece(name, origin, mark):
    PIECES[name] = (np.array(origin, float), PARTS[mark:])
    del PARTS[mark:]


# ---------------------------------------------------------------------------------------------------------------------
# Walls.
# ---------------------------------------------------------------------------------------------------------------------

def lower(seed, x0=-W, x1=W, rail=True):
    """Skirting, blue pressed plates and the rubbing rail."""
    wide, c = x1 - x0, (x0 + x1) / 2
    box((c, .085, .03), (wide / 2, .085, .03), 'steel', chamfer=.010)
    n = max(1, round(wide / 1.08))
    for i in range(n):
        m = x0 + (i + .5) * wide / n
        half = wide / n / 2
        pressed((m, .61), 2 * half - .025, .80, ((0, 0), (0, .012), (.006, .018), (.040, .018), (.052, .032), (.060, .034)), LOWER, .035)
        for y in (.42, .61, .80):
            pressed((m, y), 2 * half - .22, .055, ((0, .033), (.006, .042), (.016, .046)), LOWER, .027)
        for x in (-1, 1):
            for y in (.245, .61, .975):
                bolt((m + x * (half - .035), y), .0095, .007, 'steel', base=.018)
        chips(26, (m - half + .014, .212), (m + half - .014, 1.005), .018, 'steel', .020, seed=seed + i)
        scratches(14, (m - half + .09, .27), (m + half - .1, .94), .034, 'steel', .4, seed=seed + 9 + i)
    if rail:
        section = np.array([(1.035, .0), (1.035, .030), (1.045, .052), (1.060, .066), (1.080, .071), (1.100, .066), (1.115, .052), (1.125, .030), (1.125, .0)])
        loft([[(x, y, z) for y, z in section] for x in (x0, c, x1)], 'steel', crease=50)
        box((c, 1.150, .012), (wide / 2, .018, .010), 'paint_yellow', chamfer=.004)


def bay(kind, seed):
    """One panel of a wall as in the corridor, 2.16 m wide."""
    box((0, 1.2, -.03), (W + .1, 1.25, .025), 'steel_dark', chamfer=.004)
    if kind == 'door':
        box((0, .085, .03), (W, .085, .03), 'steel', chamfer=.010)
        return side_door(W)
    lower(seed)
    box((0, 1.180, .020), (W, .012, .022), FRAME, chamfer=.004)
    if kind in ('ribs', 'pipes'):
        corrugated(-W, W, 1.185, 2.33, .030, 13, UPPER, 4)
        if kind == 'pipes':
            risers()
    elif kind == 'plates':
        for i in range(3):
            c = (i - 1) * W * 2 / 3
            pressed((c, 1.757), W * 2 / 3 - .02, 1.13, ((0, 0), (0, .010), (.006, .016), (.05, .016), (.066, .034), (.076, .037)), UPPER, .05)
            for x in (-1, 1):
                for y in (1.23, 1.94, 2.285):
                    bolt((c + x * (W / 3 - .034), y), .0085, .006, 'steel', base=.016)
    elif kind == 'boxes':
        corrugated(-W, -.1, 1.185, 2.33, .030, 6, UPPER, 4)
        pressed((W / 2 - .05, 1.757), W - .1, 1.13, ((0, 0), (0, .010), (.006, .016)), UPPER, .05)
        switch_boxes((W / 2 - .05, 1.72))
    elif kind == 'vent':
        corrugated(-W, -.42, 1.185, 2.33, .030, 4, UPPER, 4)
        corrugated(.42, W, 1.185, 2.33, .030, 4, UPPER, 4)
        pressed((0, 1.757), .82, 1.13, ((0, 0), (0, .012), (.008, .020), (.05, .020)), UPPER, .05)
        louvre((0, 1.86), .62, .70)
    chips(12, (-W, 1.19), (W, 2.3), .017 if kind == 'plates' else .003, 'steel_dark', .014, seed=seed + 11)
    box((0, 2.365, .02), (W, .035, .035), FRAME, chamfer=.008)


def risers():
    """Pipes that come out of the floor and join those that run round the hall, one with a valve."""
    for x, r, m, out, top in ((-.50, .050, 'paint_red', .13, 3.10), (-.14, .030, 'copper', .118, 3.24)):
        tube([(x, -.02, out), (x, top / 2, out), (x, top, out)], r, m, 12)
        for y, way in ((top - .07, (0, 1, 0)), (.012, (0, 1, 0))):
            ring_on((x, y, out), way, r - .002, r + .018, .035, 'steel', 12)
        ring_on((x, top, out), (1, 0, 0), r - .002, r + .012, .16, m, 12)
        for y in (.55, 1.55, 2.2):
            box((x, y, out / 2), (r + .02, .014, out / 2 + r * .6), 'steel_dark', chamfer=.004)
    for y in (1.15, 1.42):
        ring_on((-.50, y, .13), (0, 1, 0), .05, .095, .022, 'steel', 14, 6)
    ring_on((-.50, 1.285, .13), (0, 1, 0), .05, .078, .13, 'paint_red', 14)
    wheel((-.50, 1.285), .10, 'steel', .010, 4, .20, .07)


def post(x, wide=.10, high=HIGH, low=0.):
    """An upright channel between two panels."""
    line = ((-wide, 0), (-wide, .100), (-wide + .008, .108), (-wide * .55, .108), (-wide * .45, .080), (wide * .45, .080), (wide * .55, .108), (wide - .008, .108), (wide, .100), (wide, 0))
    loft([[(x + a, y, d) for a, d in line] for y in (low, high)], FRAME, False, False, crease=25)
    for y in np.arange(low + .2, high, .4):
        for s in (-1, 1):
            bolt((x + s * wide * .77, y), .0125, .009, 'steel', base=.108)
    for y in (1.02, 1.12, 1.22) if low == 0 else ():
        for s in (-1, 1):
            pressed((x + s * wide * .77, y + .02), wide * .4, .05, ((0, .1088), (.001, .1096)), 'paint_yellow', .003, 1)


def frieze(k):
    """The band between the panels and the ceiling."""
    box((0, (WALL + HIGH) / 2, -.03), (SIDE, (HIGH - WALL) / 2 + .02, .025), 'steel_dark', chamfer=.004)
    box((0, 2.44, .03), (SIDE - .05, .045, .055), FRAME, chamfer=.010)
    for s in (-1, 1):
        if k in (4, 5):                                                       # smooth where the camera hangs
            pressed((s * SIDE / 2, 2.955), SIDE - .20, .93, ((0, 0), (0, .010), (.006, .016), (.05, .016), (.066, .030), (.076, .032)), UPPER, .05)
        else:
            corrugated(*sorted((s * .11, s * (SIDE - .10))), 2.49, 3.42, .030, 11, UPPER, 3)
    box((0, 3.50, .05), (SIDE - .02, .085, .075), FRAME, chamfer=.014)
    for x in np.linspace(-SIDE + .3, SIDE - .3, 9):
        bolt((x, 3.50), .015, .011, 'steel', base=.125)


def corner(k):
    """A bent cover where two walls meet. The one behind the camera is flat, so that it cannot come into view."""
    a = math.radians(45 * k)
    out, over = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
    flat = k == 5
    line = [(.19, -.10), (.17, -.115), (.05, -.12), (-.05, -.12), (-.17, -.115), (-.19, -.10)] if not flat else [(.05, .0), (.02, -.02), (-.02, -.02), (-.05, .0)]
    ring_ = [CORNER * out + over * u + out * (v - abs(u) * math.tan(math.pi / 8)) for u, v in line]
    ring_ = [ring_[0] + out * .15] + ring_ + [ring_[-1] + out * .15]
    skin([[(*p, z) for p in ring_] for z in (0, 1.2, 2.4, HIGH)], FRAME, toward=(0, 0, 1.8), around=False, crease=25)
    if flat:
        return
    with On((*(CORNER * out - out * .12), 0), np.r_[-over, 0], (0, 0, 1)):
        for y in np.arange(.25, HIGH, .45):
            for x in (-.10, .10):
                bolt((x, y), .013, .010, 'steel', base=-.004)


def cabinet_wall():
    """The great board: two large screens, six small ones, and the switches that go with them."""
    box((0, 1.2, -.03), (SIDE, 1.25, .025), 'steel_dark', chamfer=.004)
    lower(70, -BAY - W, BAY + W)
    outline = lambda i, z, r=.07: np.c_[rounded(4.30 - 2 * i, 1.72 - 2 * i, r, 4, (0, 2.08)), np.full(20, z)]
    loft([outline(0, .0), outline(0, .20), outline(.012, .216), outline(.05, .216), outline(.058, .206)], 'lorry_grey', False, True, crease=30)
    for x in (-.72, .72):                                                     # three fields with a joint between them
        box((x, 2.08, .207), (.010, .79, .004), 'ad_black', chamfer=.001)
    count = 0

    def screen(at, wide, high):
        nonlocal count
        count += 1
        x, y = at
        outer, inner = rounded(wide + .13, high + .13, .06, 4, at), rounded(wide, high, .055, 4, at)
        loft([np.c_[outer, np.full(20, .20)], np.c_[outer, np.full(20, .236)], np.c_[inset(outer, .012), np.full(20, .246)], np.c_[inset(outer, .045), np.full(20, .246)], np.c_[inner, np.full(20, .212)]], 'gunmetal', False, False, crease=30)
        mark = len(PARTS)
        rows = [np.c_[rounded(wide * k, high * k, .055 * k, 4, at), np.full(20, .211 + .030 * (1 - k ** 2.4) * min(1, wide))] for k in (1.02, .8, .5, .2)]
        loft(rows, 'screen', False, True, crease=80)
        piece(f'screen_{count}', (0, 0, 0), mark)
        for s in (-1, 1):
            for t in (-1, 1):
                bolt((x + s * (wide / 2 + .042), y + t * (high / 2 + .042)), .007, .005, 'steel', base=.246)

    for x in (-.35, .35):
        screen((x, 2.42), .56, .44)
    for s in (-1, 1):
        for i in range(2):
            screen((s * (1.10 + i * .62), 2.52), .44, .34)
    screen((0, 1.70), 1.06, .56)
    knob = lambda x, y, r, m: turned_shaft((x, y), [(r, .206), (r, .222), (r * .8, .232), (r * .2, .236)], 12, m)
    pick = np.random.default_rng(4)
    for s in (-1, 1):                                                         # rows of lamps, dials and switches
        for i in range(2):
            c = s * (1.10 + i * .62)
            lettering(('LEVEL 1', 'LEVEL 2', 'WATER', 'AIR')[(s > 0) * 2 + i], (c, 2.255), .040, .2075, 'ad_black', middle=True)
            for j in range(6):
                knob(c - .20 + j * .08, 2.20, .013, ('paint_red', 'eye_green', 'paint_yellow', 'glove_red')[pick.integers(4)])
        for i in range(3):
            c = np.array([s * (.96 + i * .40), 1.98])
            turned_shaft(c, [(.105, .206), (.105, .232), (.095, .240), (.088, .234)], 18, 'gunmetal', end=False)
            turned_shaft(c, [(.089, .233), (.002, .2335)], 18, 'ad_cream')
            a = pick.uniform(.4, 2.7)
            tip = c + .072 * np.array([math.cos(a), math.sin(a)])
            tube([(*c, .236), (*tip, .236)], .003, 'paint_red', 4)
            for b in np.radians(np.linspace(-30, 210, 7)):
                q = c + .074 * np.array([math.cos(b), math.sin(b)])
                box((*q, .2345), (.008, .002, .0008), 'ad_black', turned(z=math.degrees(b)), .0002)
        pressed((s * 1.42, 1.555), 1.22, .52, ((0, .206), (.0, .216), (.008, .222)), 'gunmetal', .03)
        for i in range(11):
            for j in range(3):
                x, y = s * 1.42 - .52 + i * .104, 1.40 + j * .155
                if (i + j) % 7 == 3:
                    knob(x, y, .024, 'ad_black')
                    continue
                box((x, y, .224), (.024, .034, .004), 'ad_black', chamfer=.001)
                up = pick.choice((-1, 1))
                box((x, y + up * .012, .235), (.007, .016, .011), 'ad_cream' if (i * 3 + j) % 5 else 'paint_red', turned(x=-up * 20), .002)
    chips(60, (-2.14, 1.23), (2.14, 2.93), .2065, 'steel', .018, seed=3)


def emblem():
    """A smooth wall with the number of the vault on it, as tall as a man."""
    for s in (-1, 1):
        with On((s * BAY, 0, 0), (1, 0, 0), (0, 1, 0)):
            box((0, 1.2, -.03), (W + .1, 1.25, .025), 'steel_dark', chamfer=.004)
            lower(90 + s)
            pressed((0, 1.77), 2 * W, 1.18, ((0, 0), (0, .020), (.008, .028)), UPPER, .03)
            for x in (-1, 1):
                for y in (1.24, 1.77, 2.30):
                    bolt((x * (W - .05), y), .010, .007, 'steel', base=.028)
            box((0, 2.385, .02), (W, .015, .035), FRAME, chamfer=.006)
    for d, x in (('1', -.52), ('3', .52)):
        for i, stroke in enumerate(numeral(d, .92)):
            sheet([stroke + (x + (-.62 if d == '1' else .62), 1.77)], .0285, .0305 + i * .0002, 'paint_yellow')
    chips(60, (-1.5, 1.3), (1.5, 2.25), .0312, UPPER, .03, False, 8)


def leaf(bend, mirrored=False, wide=.93, high=2.24):
    """Half of the steel door, pressed like its neighbours, then bent: bend gives a new place for every (x, y, z)."""
    xs = np.unique(np.r_[np.linspace(0, wide, 17), .06, .075, wide - .075, wide - .06])
    beads = (.40, .72, 1.52, 1.84)
    ys = np.unique(np.r_[np.linspace(0, high, 29), .06, .075, high - .075, high - .06, *[b + d for b in beads for d in (-.05, -.03, .03, .05)]])
    X, Y = np.meshgrid(xs, ys)
    edge = np.minimum.reduce([X, wide - X, Y, high - Y])
    relief = .022 + .016 * np.clip((edge - .06) / .015, 0, 1)
    for b in beads:
        relief = relief + .016 * np.clip((.05 - np.abs(Y - b)) / .02, 0, 1) * np.clip((edge - .10) / .02, 0, 1)
    front, rear = np.stack([X, Y, relief], -1), np.stack([X, Y, -.022 + 0 * X], -1)
    m, n = X.shape
    grid = [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(m - 1) for j in range(n - 1)]
    a, b = bend(front.reshape(-1, 3)), bend(rear.reshape(-1, 3))
    way = -1 if mirrored else 1
    put(a, [f[::way] for f in grid], LOWER, crease=35)
    put(b, [f[::-way] for f in grid], LOWER, crease=35)
    rim = [i for i in range(n)] + [i * n + n - 1 for i in range(1, m)] + [(m - 1) * n + j for j in range(n - 2, -1, -1)] + [i * n for i in range(m - 2, 0, -1)]
    k = len(rim)
    put(np.r_[a[rim], b[rim]], [(i, k + i, k + (i + 1) % k, (i + 1) % k)[::way] for i in range(k)], 'steel', crease=35)


def dent(p, centre, size, deep):
    return deep * np.exp(-((p[:, 0] - centre[0]) ** 2 + (p[:, 1] - centre[1]) ** 2) / size ** 2)


def curl(p, start, turn_):
    """Rolls a plate about upright lines: its angle grows from start at the hinge by turn_ (which may depend on the height) to the free edge."""
    x, y, z = p.T
    t = np.linspace(0, 1, 40)
    angle = start + turn_(y)[:, None] * (t * x[:, None] / .93) ** 1.7
    step = x[:, None] / 39
    go = lambda f: ((f[:, 1:] + f[:, :-1]) / 2 * step).sum(1)
    last = angle[:, -1]
    return np.c_[go(np.cos(angle)) - z * np.sin(last), y, go(np.sin(angle)) + z * np.cos(last)]


def broken_door():
    """The doorway through which they came: both leaves burst inward, darkness behind."""
    outer = [(-SIDE, -.03), (SIDE, -.03), (SIDE, WALL + .02), (-SIDE, WALL + .02)]
    hole = rounded(2.00, 2.30, .20, 5, (0, 1.15))
    hole[:, 1] = np.where(hole[:, 1] < .25, 0, hole[:, 1])
    hole = np.array([(-1.0, .0), (1.0, .0)] + [tuple(q) for q in rounded(2.0, 2.30, .20, 5, (0, 1.15)) if q[1] > 1.5])
    around = np.array([(-1.20, .0), (1.20, .0)] + [tuple(q) for q in rounded(2.4, 2.38, .30, 5, (0, 1.19)) if q[1] > 1.5])
    sheet([np.array(outer), hole], -.05, .02, LOWER)
    sheet([around, hole], .02, .15, FRAME)
    for q in [(s * 1.10, y) for s in (-1, 1) for y in np.arange(.15, 2.0, .3)] + [(x, 2.32) for x in np.linspace(-.8, .8, 6)]:
        bolt(q, .020, .014, 'steel', base=.15)
    for s in (-1, 1):
        for i in range(7):
            y = .20 + i * .145
            q = np.array([(s * 1.02, y), (s * 1.17, y + .06), (s * 1.17, y + .13), (s * 1.02, y + .07)])
            sheet([q[::s]], .1505, .152, 'paint_yellow')
        for y in (.35, 1.90):                                                 # what is left of the hinges
            ring_on((s * .99, y, .13), (0, 1, 0), .012, .032, .20, 'steel', 12)
        with On((s * 1.78, 0, .02), (1, 0, 0), (0, 1, 0)):                    # beside the frame
            pressed((0, 1.20), .98, 2.26, ((0, 0), (0, .010), (.006, .016), (.05, .016), (.066, .034), (.076, .037)), UPPER, .05)
            box((0, .085, .03), (.50, .085, .03), 'steel', chamfer=.010)
    lettering('EXIT', (1.78, 1.86), .15, .058, 'ad_black', middle=True)
    pressed((-1.62, 1.35), .20, .30, ((0, .05), (0, .10), (.01, .11)), 'steel', .03)   # its switch, shot open
    turned_shaft((-1.62, 1.41), [(.032, .11), (.032, .125), (.02, .135), (.003, .137)], 12, 'glove_red')
    turned_shaft((-1.62, 1.29), [(.032, .11), (.032, .118), (.02, .112), (.003, .108)], 12, 'ad_black')
    for i, (dx, dy) in enumerate(((.02, -.30), (-.05, -.22), (.06, -.36))):
        pipe([(-1.62 + dx, 1.21, .10), (-1.62 + dx, 1.13, .16), (-1.62 + dx * 2, 1.21 + dy, .13)], .005, ('paint_red', 'ad_black', 'paint_yellow')[i], 5, .04, 3)

    def left(p):
        p = p + np.c_[0 * p[:, :2], dent(p, (.55, 1.25), .33, .16) + dent(p, (.75, .55), .22, .08)]
        q = curl(p, math.radians(38), lambda y: np.radians(48 + 62 * np.clip((y - .9) / 1.3, 0, 1) ** 1.5))
        return q + (-.97, .015, .15)

    def right(p):
        p = p + np.c_[0 * p[:, :2], dent(p, (.45, 1.45), .30, .15) - dent(p, (.6, .5), .25, .05)]
        q = curl(p, math.radians(62), lambda y: np.radians(20 + 95 * np.clip((.8 - y) / .8, 0, 1) ** 1.6))
        lean = math.radians(7)                                                # its upper hinge has gone
        q = np.c_[q[:, 0], q[:, 1] * math.cos(lean) - q[:, 2] * math.sin(lean) * .3, q[:, 2] + q[:, 1] * math.sin(lean)]
        return q * (-1, 1, 1) + (.97, .02 - q[:, 1].min(), .15)

    leaf(left)
    leaf(right, True)
    box((0, .004, .05), (1.0, .010, .14), 'steel', chamfer=.004)
    # the shaft beyond, going out dark
    far = -3.4
    loop = lambda z, k=1.: [(x * k, y, z) for x, y in ((-1.25, -.02), (1.25, -.02), (1.25, 2.55), (-1.25, 2.55))]
    skin([loop(z) for z in np.linspace(-.05, far, 7)], 'steel_dark', toward=(0, 1.2, -1.5), crease=20)
    sheet([np.array([(-1.3, -.05), (1.3, -.05), (1.3, 2.6), (-1.3, 2.6)])], far - .02, far, 'steel_dark')
    for z in (-1.0, -2.0, -3.0):
        for s in (-1, 1):
            box((s * 1.20, 1.25, z), (.06, 1.28, .08), 'steel_dark', chamfer=.010)
        box((0, 2.48, z), (1.2, .07, .08), 'steel_dark', chamfer=.010)
    for i in range(3):                                                        # cables torn out above the door
        x = -.5 + i * .37
        t = np.linspace(0, 1, 9)
        tube(np.c_[x + .10 * np.sin(5 * t + i), 2.30 - (.35 + .16 * i) * t, .05 + .20 * np.sin(2.6 * t)], .009, ('rubber', 'glove_red', 'rubber')[i], 6)


# ---------------------------------------------------------------------------------------------------------------------
# Floor and ceiling.
# ---------------------------------------------------------------------------------------------------------------------

def sector(r0, r1, a0, a1, gap=.004):
    """The outline of a plate between two radii of the octagon (measured square to its sides) and two angles inside one side."""
    at = lambda r, a: np.array([r, r * math.tan(a)])
    q = np.array([at(r0, a0), at(r1, a0), at(r1, a1), at(r0, a1)])
    c = q.mean(0)
    return c + (q - c) * (1 - gap / np.linalg.norm(q - c, axis=1, keepdims=True) * 1.4)


def floor():
    skin([[(r * math.cos(a), r * math.sin(a), -.30) for a in np.radians(45 * np.arange(8))] for r in (CORNER + .1, .01)], 'stone_dark', toward=(0, 0, 9), crease=20)
    pick = np.random.default_rng(6)
    half = math.pi / 8
    for k in range(8):
        a = 22.5 + 45 * k
        with On((0, 0, 0), (math.cos(math.radians(a)), math.sin(math.radians(a)), 0), (-math.sin(math.radians(a)), math.cos(math.radians(a)), 0)):
            rows = [(.30, 1.55, 1), (1.55, 2.90, 2), (3.32, 4.50, 3), (4.50, APOTHEM + .03, 4)]
            for r0, r1, n in rows:
                for i in range(n):
                    q = sector(r0, r1, -half + 2 * half * i / n, -half + 2 * half * (i + 1) / n)
                    sag = pick.uniform(-.002, .001)
                    sheet([q], -.024, sag, 'steel')
                    for p in inset(q, .055):
                        turned_shaft(p, [(.014, sag - .001), (.010, sag + .003)], 7, 'steel_dark')
            for r in (2.905, 3.315):                                          # edges of the ring of grating
                t = math.tan(half) * r
                box((r, 0, -.02), (.010, t, .022), 'steel_dark', chamfer=.003)
            for y in np.arange(-math.tan(half) * 3.31, math.tan(half) * 3.31, .036):
                x0 = max(2.915, abs(y) / math.tan(half) + .004)
                if x0 < 3.29:
                    put([(x, y + s * .0022, z) for x in (x0, 3.305) for s in (-1, 1) for z in (0, -.030)], [(0, 4, 6, 2), (0, 1, 5, 4), (2, 6, 7, 3)], 'steel_dark', away=(3.1, y, -.02), crease=20)
            for r in (2.98, 3.05, 3.12, 3.19, 3.26):
                t = math.tan(half) * r
                put([(r - .003, -t, -.002), (r + .003, -t, -.002), (r + .003, t, -.002), (r - .003, t, -.002)], [(0, 1, 2, 3)], 'steel_dark', toward=(r, 0, 9))
            for i in range(int(2.2 / .15)):                                  # raised marks on the outer plates, rubbed away here and there
                for j in range(-16, 17):
                    x, y = 3.42 + i * .15, j * .15 + .03
                    if abs(y) > math.tan(half) * x - .07 or x > 5.50 or pick.random() < .16 or abs(x - 4.50) < .03:
                        continue
                    way = np.array([1, 1 if (i + j) % 2 else -1]) / 2 ** .5
                    u, v, c = way * .032, np.array([-way[1], way[0]]) * .008, np.array([x, y])
                    put([(*(c + u), .001), (*(c + v), .001), (*(c - u), .001), (*(c - v), .001), (*(c + u * .4), .0042), (*(c - u * .4), .0042)], [(0, 1, 4), (1, 2, 5, 4), (2, 3, 5), (3, 0, 4, 5)], 'steel', toward=(x, y, 50), crease=10)
    turned_shaft((0, 0), [(.29, -.02), (.29, .002), (.02, .003)], 16, 'steel')


def trough(mark_glow, glow='lamp_glow'):
    """The lamp of the corridor: an enamelled trough with a tube and hoops, drawn downward from a ceiling (z points down)."""
    line = [(-.115, .02), (-.115, .045), (-.085, .078), (-.079, .078), (-.060, .040), (.060, .040), (.079, .078), (.085, .078), (.115, .045), (.115, .02)]
    loft([[(a, v, b) for a, b in line] for v in (-.62, .62)], 'porcelain', crease=20)
    for v in (-.62, .62):
        box((0, v, .05), (.115, .014, .036), 'steel', chamfer=.006)
        box((0, v * .945, .068), (.020, .022, .030), 'ad_cream', chamfer=.005)
    for v in np.linspace(-.46, .46, 4):
        tube([(-.10, v, .06), (-.075, v, .105), (-.03, v, .125), (.03, v, .125), (.075, v, .105), (.10, v, .06)], .0035, 'steel', 5)
    mark = len(PARTS)
    if glow:
        tube([(0, d, .083) for d in (-.57, -.28, 0, .28, .57)], .019, glow, 10)
    mark_glow.append(mark)


DEAD, HANGS = (3, 6), 1                                                       # sectors with a dead lamp, and the one whose lamp has come down


def ceiling():
    pick = np.random.default_rng(9)
    half = math.pi / 8
    skin([[(r * math.cos(a), r * math.sin(a), HIGH + .10) for a in np.radians(45 * np.arange(8))] for r in (CORNER + .1, .01)], 'steel_dark', toward=(0, 0, 0), crease=20)
    live = dead = 0
    for k in range(8):
        a = math.radians(22.5 + 45 * k)
        c, s = math.cos(a), math.sin(a)
        with On((0, 0, HIGH), (c, s, 0), (s, -c, 0)):                          # x outward, z down
            for r0, r1, n in ((1.30, 3.05, 2), (3.05, APOTHEM, 3)):
                for i in range(n):
                    if k == HANGS and r0 > 3 and i == 1:
                        continue                                              # this plate came down together with the lamp
                    q = sector(r0, r1, -half + 2 * half * i / n, -half + 2 * half * (i + 1) / n, .010)
                    sheet([q], -.02, .0, UPPER)
                    for p in inset(q, .05):
                        bolt(p, .010, .007, 'steel')
        b = math.radians(45 * k)
        c, s = math.cos(b), math.sin(b)
        with On((0, 0, HIGH), (c, s, 0), (s, -c, 0)):                          # beams from the hub to the corners
            end = CORNER - .05 if k != 5 else CORNER - .75                     # it ends before the camera
            for z, w, h in ((.012, .075, .010), (.065, .010, .050), (.122, .075, .010)):
                box(((1.15 + end) / 2, 0, z), ((end - 1.15) / 2, w, h), FRAME, chamfer=.003)
            for x in np.arange(1.7, end, .8):
                for t in (-1, 1):
                    box((x, t * .040, .065), (.006, .030, .048), FRAME, chamfer=.002)
        a = math.radians(22.5 + 45 * k)
        c, s = math.cos(a), math.sin(a)
        if k == HANGS:
            continue
        marks = []
        place = np.array([3.55 * c, 3.55 * s, HIGH - .02])
        with On(place, (c, s, 0), (s, -c, 0)):
            with On((0, 0, 0), (0, 1, 0), (-1, 0, 0)):
                trough(marks, 'lamp_dead' if k in DEAD else 'lamp_glow')
            pipe([(-.06, 0, .03), (-.5, 0, .02), (-2.3, 0, .02)], .010, 'steel_dark', 6, .04)
        if k in DEAD:
            dead += 1
        else:
            live += 1
        piece(f'lamp_dead_{dead}' if k in DEAD else f'lamp_{live}', place + (0, 0, -.083), marks[0])
    with On((0, 0, HIGH), (1, 0, 0), (0, -1, 0)):                              # the hub, a round outlet for air
        turned_shaft((0, 0), [(1.36, -.02), (1.36, .11), (1.30, .15), (1.14, .15), (1.10, .11), (1.10, .02)], 40, FRAME, end=False, crease=30)
        turned_shaft((0, 0), [(1.11, .02), (.01, .021)], 40, 'char')
        for r in np.arange(.18, 1.10, .15):
            turned_shaft((0, 0), [(r, .035), (r + .055, .105), (r + .062, .100), (r + .010, .030)], 32, 'steel', end=False, crease=30)
        for k in range(4):
            box((0, 0, .075), (1.10, .016, .035), 'steel_dark', turned(z=45 * k), .004)


def hanging_lamp():
    """The lamp that came down: it hangs on its cable by one end; its pivot is where the cable leaves the ceiling."""
    a = math.radians(22.5 + 45 * HANGS)
    out = np.array([math.cos(a), math.sin(a), 0])
    over = np.array([-out[1], out[0], 0])
    pivot = np.array([*(3.95 * out[:2]), HIGH + .02])
    # in the ceiling: the hole's rim and torn wires
    with On((*(4.35 * out[:2]), HIGH), out, np.cross(out, (0, 0, -1.))):
        for i in range(5):
            x, y = -.35 + .2 * i, .25 * (-1) ** i
            pipe([(x, y, -.09), (x, y, .02), (x + .05, y + .03, .10 + .05 * i)], .007, ('rubber', 'glove_red', 'rubber', 'yellow_faded', 'rubber')[i], 5, .04, 3)
        box((0, 0, -.05), (.9, .03, .02), 'steel_dark', chamfer=.005)
        box((0, .22, -.06), (.9, .05, .03), 'tin', chamfer=.01)
    mark = len(PARTS)
    t = np.linspace(0, 1, 9)
    end = pivot + (0, 0, -.72)
    tube(np.array([pivot + (end - pivot) * s + over * .012 * math.sin(6 * s) for s in t]), .011, 'rubber', 8)
    lean = math.radians(58)                                                   # how far its axis has tipped from level
    down = over * math.cos(lean) - np.array([0, 0, 1.]) * math.sin(lean)
    face_ = np.cross(np.cross(down, (0, 0, -1.)), down)
    face_ /= np.linalg.norm(face_)
    middle = end + down * .55 - face_ * .05
    marks = []
    with On(middle, np.cross(down, face_), down):
        trough(marks, None)
        rounded_back = rounded(.20, 1.22, .02, 2, (0, 0))
        sheet([rounded_back], -.01, .022, 'steel_dark')
        tube([(0, -.57, .083), (0, -.40, .083)], .019, 'lamp_dead', 9)         # the stump of its tube
    ring_on(end + down * .02, (0, 0, 1), .008, .024, .06, 'steel', 10)
    tube([end + down * .02, end + down * .10 - face_ * .02], .012, 'rubber', 7)
    piece('hanging_lamp', pivot, mark)


# ---------------------------------------------------------------------------------------------------------------------
# What lies about.
# ---------------------------------------------------------------------------------------------------------------------

def pose(at, turn_=0., lay=0., roll=0.):
    """A frame for a thing that was built standing: turned about the upright, then laid over, then rolled."""
    r = np.asarray(turned(z=turn_)) @ np.asarray(turned(x=lay)) @ np.asarray(turned(y=roll))
    return On(at, r[:, 0], r[:, 1])


def settle(mark):
    """Lets the things put since the mark sink until they touch the floor."""
    low = min(p[:, 2].min() for p, *_ in PARTS[mark:])
    for i in range(mark, len(PARTS)):
        p, *rest = PARTS[i]
        PARTS[i] = (p - (0, 0, low - .002), *rest)


def chair(at, turn_, lay, roll=0., m='container_blue'):
    """A chair of bent tube with a padded seat and back."""
    mark = len(PARTS)
    with pose((*at, 0), turn_, lay, roll):
        for s in (-1, 1):
            pipe([(s * .21, -.21, .0), (s * .20, -.19, .44), (s * .20, .18, .44), (s * .20, .25, .92)], .0125, 'steel', 9, .06, 5)
            pipe([(s * .20, .10, .44), (s * .21, .24, .0)], .0125, 'steel', 9)
            for y in (-.21, .24):
                ring_on((s * .21, y, .015), (0, 0, 1), .004, .018, .03, 'rubber', 9)
        for y, z in ((-.20, .20), (.19, .20)):
            tube([(-.205, y, z), (.205, y, z)], .009, 'steel', 7)
        for (cx, cy, cz), (w, h), up, high in (((0, -.01, .455), (.44, .43), (0, 1, 0), .05), ((0, .215, .78), (.43, .28), (0, .19, .98), .045)):
            with On((cx, cy, cz), (1, 0, 0) if up[1] == 1 else (1, 0, 0), up):
                flip = 1
                pressed((0, 0), w, h, ((.02, -.012 * flip), (.0, .0), (.0, high * .5), (.012, high * .85), (.05, high)), m, .06, 4, 60, True)
                pressed((0, 0), w * .7, h * .62, ((0, high - .003), (.02, high + .004)), m, .05, 3, 60)
    settle(mark)


def table(at, turn_, lay):
    """A steel table with a linoleum top, thrown on its side as cover."""
    mark = len(PARTS)
    with pose((*at, 0), turn_, lay):
        with On((0, 0, .74), **FLOOR):
            pressed((0, 0), 1.80, .86, ((.004, -.030), (0, -.026), (0, -.004), (.004, .0)), 'steel', .06, 4, 30, True)
            pressed((0, 0), 1.75, .81, ((0, .0), (.002, .002)), 'paint_green', .05, 4)
            chips(50, (-.86, -.39), (.86, .39), .002, 'steel_dark', .022, seed=12)
            scratches(40, (-.86, -.39), (.86, .39), .002, 'ad_cream', .5, .5, 13)
        for s in (-1, 1):
            for t in (-1, 1):
                box((s * .80, t * .35, .35), (.022, .022, .355), 'gunmetal', chamfer=.006)
                box((s * .80, t * .35, .012), (.026, .026, .012), 'rubber', chamfer=.004)
            box((s * .80, 0, .665), (.014, .33, .040), 'gunmetal', chamfer=.005)
            box((s * .80, 0, .22), (.012, .33, .014), 'gunmetal', chamfer=.004)
        for t in (-1, 1):
            box((0, t * .35, .665), (.78, .014, .040), 'gunmetal', chamfer=.005)
        box((.42, .0, .635), (.21, .28, .055), 'lorry_grey', chamfer=.008)      # a drawer, jammed half open
        box((.42, -.38, .635), (.20, .14, .045), 'lorry_grey', chamfer=.008)
        box((.42, -.53, .635), (.06, .012, .010), 'steel', chamfer=.004)
    settle(mark)


def locker(width=.46, high=1.90, deep=.48, swing=0., m='olive', number=1, filled=True):
    """A narrow steel locker, standing, its door toward -y, hinged on its left."""
    w, d, t = width / 2, deep / 2, .012
    for s in (-1, 1):
        box((s * (w - t / 2), 0, high / 2), (t / 2, d, high / 2), m, chamfer=.003)
    box((0, d - t / 2, high / 2), (w - t, t / 2, high / 2), m, chamfer=.002)
    for z in (.05, high - t, 1.52):
        box((0, 0, z), (w - t, d - .006, t / 2), m, chamfer=.002)
    box((0, -d + .02, .025), (w - t, .010, .025), 'gunmetal', chamfer=.004)
    if filled:
        tube([(-w + t, .02, 1.44), (w - t, .02, 1.44)], .010, 'steel', 7)
        for i, x in enumerate((-.09, .05)):                                   # empty hangers
            pipe([(x, .02, 1.455), (x, .02, 1.40), (x, -.13, 1.32), (x, .17, 1.32), (x, .02, 1.40)], .0035, 'steel', 5, .02, 3)
        box((.05, .06, 1.575), (.11, .08, .045), 'ad_cream', turned(z=12), .010)
    a = math.radians(swing)
    with On((-w, -d, 0), (math.cos(a), -math.sin(a), 0), (0, 0, 1)):
        pressed((w, high / 2 + .02), width - .008, high - .06, ((0, -.018), (0, -.002), (.004, .0), (.03, .0), (.04, .008)), m, .012, 2, 30, True)
        for i in range(5):
            for z in (high - .30, .26):
                box((w, z + i * .032, .012), (.10, .008, .005), 'ad_black', turned(x=-28), .002)
        box((width - .06, high * .55, .022), (.012, .055, .014), 'steel', chamfer=.004)
        pressed((w, high * .74), .14, .075, ((0, .007), (.002, .011)), 'ad_cream', .008, 2)
        lettering(str(number), (w, high * .74 - .022), .045, .0112, 'ad_black', middle=True)
        chips(26, (.02, .06), (width - .02, high - .06), .0085, 'steel', .018, seed=number)


def fallen_locker(at, turn_):
    """It lies on its back, the door thrown open, and its things have slid out."""
    mark = len(PARTS)
    with pose((*at, 0), turn_, -90):
        locker(swing=118, number=7)
    settle(mark)


def paper(at, turn_, size=(.21, .297), bend=.02, printed=False, lift=.004, m='ad_white'):
    w, h = size
    x, y = np.meshgrid(np.linspace(-w / 2, w / 2, 4), np.linspace(-h / 2, h / 2, 5))
    z = lift + bend * (x * 2 / w * .7 + y * 2 / h * .7) ** 2 + bend * .25 * np.sin(3 * x / w + 2)
    p = np.stack([x, y, z], -1)
    with On((*at, 0), (math.cos(math.radians(turn_)), math.sin(math.radians(turn_)), 0), (-math.sin(math.radians(turn_)), math.cos(math.radians(turn_)), 0)):
        skin(p, m, toward=(0, 0, 50), around=False, crease=80)
        skin(p[::-1] - (0, 0, .0012), m, away=(0, 0, 50), around=False, crease=80)
        if printed:
            for i in range(7):
                v = h * (.36 - .11 * i)
                u = np.linspace(-w * .38, w * (.38 if i % 3 != 2 else .05), 5)
                on = lambda a, b: lift + bend * (a * 2 / w * .7 + b * 2 / h * .7) ** 2 + bend * .25 * np.sin(3 * a / w + 2) + .0016
                skin([[(a, b, on(a, b)) for a in u] for b in (v - .0045, v + .0045)], 'ad_grey', toward=(0, 0, 50), around=False)


def litter():
    pick = np.random.default_rng(15)
    spots = [((3.6, 2.0), 20, .75), ((1.2, 4.0), 9, .6), ((3.3, -2.6), 16, .8), ((-3.4, 3.2), 12, .7), ((0, 0), 8, 3.6)]
    n = 0
    for (cx, cy), count, wide in spots:
        for _ in range(count):
            x, y = cx + pick.normal(0, wide), cy + pick.normal(0, wide)
            if not 1.7 < math.hypot(x, y) < 5.1:
                continue
            n += 1
            paper((x, y), pick.uniform(0, 360), bend=pick.uniform(.0, .035), printed=n % 2 == 0, lift=.004 + .0016 * (n % 5), m=('ad_white', 'ad_cream', 'ad_white', 'yellow_faded')[n % 4])
    for x, y, a, m in ((3.75, 2.45, 20, 'paint_red'), (3.0, -2.2, 70, 'olive'), (-3.0, 3.6, 140, 'container_blue'), (1.9, 3.7, 200, 'yellow_faded')):   # folders and a book or two
        box((x, y, .014), (.125, .165, .012), m, turned(z=a), .004)
        box((x, y, .014), (.118, .160, .009), 'ad_cream', turned(z=a), .002)
    for _ in range(90):                                                       # spent cases
        x, y = (pick.normal(-.9, .7), pick.normal(3.4, .5)) if pick.random() < .7 else pick.normal(0, 2.6, 2)
        if not 1.6 < math.hypot(x, y) < 5.3:
            continue
        a = pick.uniform(0, 6.28)
        with On((x, y, .0085), (0, 0, 1), (-math.sin(a), math.cos(a), 0)):
            turned_shaft((0, 0), [(.008, .0), (.008, .004), (.0068, .006), (.0078, .008), (.0078, .044), (.0055, .052), (.0055, .062)], 5, 'brass', start=True)
    for _ in range(130):                                                      # splinters of glass and paint, mostly below the board and the fallen lamp
        x, y = (pick.normal(4.3, .45), pick.normal(1.9, .8)) if pick.random() < .5 else (pick.normal(1.5, .5), pick.normal(3.7, .5)) if pick.random() < .7 else pick.normal(0, 3, 2)
        if not 1.7 < math.hypot(x, y) < 5.2:
            continue
        a = pick.uniform(0, 6.28) + np.array([0, 2.2, 4.0])
        r = pick.uniform(.008, .032, 3)
        put(np.c_[x + r * np.cos(a), y + r * np.sin(a), .005 + pick.uniform(0, .006, 3)], [(0, 1, 2)], ('porcelain', 'steel_dark', 'ad_blue')[pick.integers(3)], toward=(x, y, 9))
    with pose((2.75, 2.75, .045), 30, 90):                                    # a mug
        turned_shaft((0, 0), [(.030, -.045), (.040, -.043), (.041, .045), (.037, .046), (.035, -.036), (.004, -.038)], 16, 'porcelain', start=True)
        pipe([(.038, 0, .025), (.072, 0, .025), (.072, 0, -.025), (.038, 0, -.025)], .006, 'porcelain', 6, .02, 3)


def plate_down():
    """The ceiling plate that fell with the lamp, bent over its edge."""
    x, y = np.meshgrid(np.linspace(-.55, .55, 9), np.linspace(-.42, .42, 7))
    z = .02 + .16 * np.clip(x + .1, 0, 1) ** 1.6 + .03 * np.sin(4 * y)
    p = np.stack([x, y, z], -1)
    mark = len(PARTS)
    with pose((2.35, 3.75, 0), 38):
        skin(p, UPPER, toward=(0, 0, 9), around=False, crease=60)
        skin((p - (0, 0, .012))[::-1], 'steel_dark', away=(0, 0, 9), around=False, crease=60)
    settle(mark)


# ---------------------------------------------------------------------------------------------------------------------
# What the shooting left.
# ---------------------------------------------------------------------------------------------------------------------

def struck():
    """Bullet marks and soot, laid on whatever a ray from the shooter meets."""
    points, faces, kinds, start = [], [], [], 0
    for p, f, m, *_ in PARTS:
        points.append(p)
        faces += [tuple(i + start for i in q) for q in f]
        kinds += [m] * len(f)
        start += len(p)
    tree = BVHTree.FromPolygons(np.concatenate(points).tolist(), faces)
    pick = np.random.default_rng(23)
    muzzle = np.array([-1.3, 3.0, 1.35])

    def hit(eye, aim, r):
        way = np.asarray(aim, float) - eye
        at, normal, i, far = tree.ray_cast(Vector(eye), Vector(way / np.linalg.norm(way)))
        if at is None or kinds[i] in ('char', 'screen', 'rubber', 'ad_white', 'ad_cream') or far < .6:
            return
        n = np.array(normal) * (-1 if np.dot(normal, way) > 0 else 1)
        u = np.cross(n, (.3, .2, .93))
        with On(np.array(at), u, np.cross(n, u)):
            k = 7
            a = 2 * np.pi * np.arange(k) / k + pick.uniform(0, 1)
            loop = lambda size, z: np.c_[size * np.cos(a) * pick.uniform(.8, 1.2, k), size * np.sin(a) * pick.uniform(.8, 1.2, k), np.full(k, z)]
            loft([loop(r * 2.0, .0012), loop(r * 1.35, .0040), loop(r * .85, .0030)], 'steel', False, False, crease=50)
            put(loop(r * .95, .0032), [tuple(range(k))], 'ad_black', toward=(0, 0, 9))

    for a0, a1, z0, z1, count in ((62, 20, 1.5, 1.9, 34), (10, 48, 1.1, .55, 26), (-22, -48, 1.6, 1.2, 22), (75, 58, 2.3, 2.9, 12), (30, 27, 1.9, 1.2, 10), (-10, 5, .3, .9, 9)):
        for t in np.linspace(0, 1, count):                                    # bursts that run along the walls
            a = math.radians(a0 + (a1 - a0) * t + pick.normal(0, 1.2))
            hit(muzzle, (6 * math.cos(a), 6 * math.sin(a), z0 + (z1 - z0) * t + pick.normal(0, .09)), pick.uniform(.011, .019))
    for _ in range(26):                                                       # answered from inside, round the doorway
        hit(np.array([2.6, -1.8, 1.2]), (pick.normal(-2.2, .8), 5.4, pick.uniform(.5, 2.7)), pick.uniform(.007, .012))
    walls = BVHTree.FromPolygons(np.concatenate(points).tolist(), [q for q, m in zip(faces, kinds) if m in (UPPER, LOWER, FRAME, 'steel', 'steel_dark', 'gunmetal', 'paint_yellow')])
    for number, ((x, y, z), size) in enumerate(SOOT):                         # soot: a net pressed onto whatever lies there
        centre = np.array([x, y, z])
        if z < .05:
            way, u, v = np.array([0, 0, -1.]), np.array([math.cos(number), math.sin(number), 0]), np.array([-math.sin(number), math.cos(number), 0])
        else:                                                                 # square to the wall it is on
            a = math.radians(22.5 + 45 * round((math.degrees(math.atan2(y, x)) - 22.5) / 45))
            way, u, v = np.array([math.cos(a), math.sin(a), 0]), np.array([math.sin(a), -math.cos(a), 0]), np.array([0, 0, 1.])
            centre = centre + way * (APOTHEM - centre @ way)
        size, n = size * 1.25, 19 if z < .05 else 37
        t = np.linspace(-1, 1, n)
        found = {}
        for i, b in enumerate(t):
            for j, c in enumerate(t):
                eye = centre + (u * c + v * b) * size - way * .30
                if z < .05:                                                   # the floor is flat; the ring of grating stays free
                    if (eye @ np.array([[math.cos(q), math.sin(q), 0] for q in np.radians(22.5 + 45 * np.arange(8))]).T).max() < APOTHEM - .05:
                        found[i, j] = np.array([eye[0], eye[1], .0055]), np.array([0, 0, 1.])
                    continue
                at, normal, _, far = walls.ray_cast(Vector(eye), Vector(way))
                if at is not None and far < .45:
                    out = np.array(normal) * (-1 if np.dot(normal, way) > 0 else 1)
                    found[i, j] = np.array(at) + out * .004, out
        for i in range(n - 1):
            for j in range(n - 1):
                quad = [found.get(k) for k in ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))]
                if None in quad:
                    continue
                p = np.array([q[0] for q in quad])
                middle = max(p.mean(0)[:2] @ np.array([math.cos(q), math.sin(q)]) for q in np.radians(22.5 + 45 * np.arange(8)))
                if np.ptp(p @ way) > .06 or z < .05 and 2.86 < middle < 3.36:
                    continue
                tile = np.array([number % 2, number // 2 % 2]) / 2
                STAINS.append((p, np.array([(j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1)]) / (n - 1) / 2 * .98 + .005 + tile))


def soot():
    """The stains become one node with a picture of their own, black with soft clear edges: four shapes of smoke."""
    side_, tiles = 256, []
    a, b = np.meshgrid(np.linspace(-1, 1, side_), np.linspace(-1, 1, side_))
    for k in range(4):
        place = np.stack([a, b, 0 * a + 9 * k], -1)
        ways = np.arctan2(b, a)
        rays = ruinkit.noise3(np.stack([np.cos(ways) * 2.3, np.sin(ways) * 2.3, 0 * a + 20 + 7 * k], -1), .45)       # it shot outward in tongues
        far = np.hypot(a, np.where(b > 0, b * .92, b * 1.12)) * (1 + .30 * rays)
        thick = 1.02 - 1.25 * far + .26 * ruinkit.noise3(place, .34) + .14 * ruinkit.noise3(place + 40, .11) + .07 * ruinkit.noise3(place + 80, .04)
        thick = np.clip(thick, 0, 1) ** 1.15 * np.clip((1 - np.maximum(np.abs(a), np.abs(b))) / .12, 0, 1)
        tiles.append(np.clip(thick * 1.05, 0, .93))
    alpha = np.block([[tiles[0], tiles[1]], [tiles[2], tiles[3]]])
    grey = ruinkit.noise3(np.stack([np.tile(a, (2, 2)), np.tile(b, (2, 2)), np.tile(a, (2, 2)) * 0], -1), .2) * .02 + .07
    picture = bpy.data.images.new('soot', 2 * side_, 2 * side_, alpha=True)
    picture.pixels.foreach_set(np.stack([grey * 1.05, grey, grey * .92, alpha], -1).astype(np.float32).ravel())
    picture.pack()
    m = bpy.data.materials.new('soot')
    m.use_nodes = True
    m.surface_render_method, m.use_backface_culling = 'BLENDED', True
    tree = m.node_tree
    surface, image = tree.nodes['Principled BSDF'], tree.nodes.new('ShaderNodeTexImage')
    image.image = picture
    surface.inputs['Roughness'].default_value = .95
    tree.links.new(image.outputs['Color'], surface.inputs['Base Color'])
    tree.links.new(image.outputs['Alpha'], surface.inputs['Alpha'])
    points = np.round(np.concatenate([p for p, _ in STAINS]), 5)
    corners, back = np.unique(points, axis=0, return_inverse=True)
    mesh = bpy.data.meshes.new('soot')
    faces = [tuple(int(k) for k in q) for q in back.reshape(-1, 4)]
    mesh.from_pydata(corners.tolist(), [], faces)
    mesh.uv_layers.new(name='UVMap').data.foreach_set('uv', np.concatenate([q for _, q in STAINS]).astype(np.float32).ravel())
    mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
    mesh.materials.append(m)
    bpy.context.collection.objects.link(bpy.data.objects.new('soot', mesh))
    print('SOOT', 2 * len(faces))


def aftermath(corners, n, kind, shade, worn, light):
    """Years of hands and boots, and darkness beyond the broken door."""
    x, y, z = corners[..., 0], corners[..., 1], corners[..., 2]
    noise = lambda size, k: ruinkit.noise3(corners + k, size)
    paint = np.isin(kind, (UPPER, LOWER, FRAME))[:, None]
    foot = np.clip(1 - z / .30, 0, 1) * (np.hypot(x, y) > 4.9)
    worn = worn + .45 * foot * (.6 + noise(.3, 0))
    shade = np.where(paint, shade * (1 - .34 * np.clip(noise(.9, 40) * 1.6, 0, 1)), shade)
    streak = np.clip(ruinkit.noise3(corners * (1, 1, .12) + 90, .10) * 1.4 - .2, 0, 1) * (np.abs(n[..., 2]) < .5)
    shade = np.where(paint, shade * (1 - .30 * streak), shade)
    ground = (np.abs(z) < .02) & (np.abs(n[..., 2]) > .5)
    shade = np.where(ground, shade * (1 - .30 * np.clip(noise(1.3, 12) * 1.7, 0, 1)), shade)
    wall = math.radians(22.5 + 45 * DOORWAY)
    beyond = np.clip(x * math.cos(wall) + y * math.sin(wall) - APOTHEM, 0, 9)
    shade = shade * np.exp(-1.5 * beyond) * np.where(beyond > .1, .7, 1)
    return shade, worn


LAYOUT = {LOCKERS: ('plates', 'ribs'), 4: ('plates', 'plates'), 5: ('plates', 'plates'), DESK: ('pipes', 'boxes'), SIDE_DOOR: ('door', 'vent')}


def main():
    DOORS[:] = [2]
    for k in range(8):
        LEVEL[0] = 1 if k in (4, 5) else 0
        with side(k):
            frieze(k)
            if k == PANEL:
                cabinet_wall()
            elif k == EMBLEM:
                emblem()
            elif k == DOORWAY:
                broken_door()
            else:
                for i, kind in enumerate(LAYOUT[k]):
                    with On(((-1, 1)[i] * BAY, 0, 0), (1, 0, 0), (0, 1, 0)):
                        bay(kind, 10 * k + i)
            if k not in (PANEL, DOORWAY):
                post(0, BAY - W - .004)
            else:
                post(0, BAY - W - .004, 3.42, 2.98 if k == PANEL else 2.49)
    for name, (origin, parts) in list(PIECES.items()):                        # the screens were drawn on their wall
        a = math.radians(22.5 + 45 * PANEL)
        turn_ = np.array([[math.sin(a), 0, -math.cos(a)], [-math.cos(a), 0, -math.sin(a)], [0, 1, 0]])
        parts = [(p @ turn_.T + (APOTHEM * math.cos(a), APOTHEM * math.sin(a), 0), *rest) for p, *rest in parts]
        PIECES[name] = (np.concatenate([q[0] for q in parts]).mean(0), parts)
    LEVEL[0] = 0
    for k in range(8):
        corner(k)
    floor()
    ceiling()
    hanging_lamp()
    for r, z, out, m in ((.050, 3.10, .13, 'paint_red'), (.030, 3.24, .10, 'copper'), (.022, 2.98, .09, 'tin')):   # pipes round the far half
        ring_ = [(APOTHEM - out) / math.cos(math.pi / 8) * np.array([math.cos(t), math.sin(t)]) for t in np.radians([-45, 0, 45, 90, 135])]
        ends = [np.array([math.cos(t), math.sin(t)]) * (APOTHEM - out) + s * np.array([-math.sin(t), math.cos(t)]) * 1.9 for t, s in ((math.radians(-67.5), -1), (math.radians(157.5), 1))]
        walls = [e + np.array([math.cos(t), math.sin(t)]) * (out + .05) for e, t in zip(ends, (math.radians(-67.5), math.radians(157.5)))]
        pipe([(*q, z) for q in (walls[0], ends[0], *ring_, ends[1], walls[1])], r, m, 12, .16, 5)
        for k in (6, 7, 0, 1, 2, 3):
            with side(k):
                for x in (-1.1, 1.1):
                    box((x, z - r - .008, out / 2 + .01), (.020, .006, out / 2 + r * .8), 'steel_dark', chamfer=.002)
                    ring_on((x, z, out), (1, 0, 0), r - .003, r + .008, .03, 'steel_dark', 12)
    chair((3.3, 2.6), 200, 96)
    chair((2.15, -3.75), 65, -92, 0, 'paint_red')
    chair((-2.55, 3.35), 130, 91, 28)
    chair((3.85, -1.15), 330, 180, 0)
    table((3.25, -2.75), 128, 84)
    a = math.radians(22.5 + 45 * LOCKERS)
    for i, t in enumerate((-1.45, -.95)):                                     # those that still stand
        at = np.array([math.cos(a), math.sin(a)]) * (APOTHEM - .40) + np.array([math.sin(a), -math.cos(a)]) * t
        with pose((*at, .004), math.degrees(a) - 90):
            locker(number=5 + i, swing=(0, 34)[i])
    fallen_locker((-3.55, 2.15), 78)
    plate_down()
    litter()
    struck()
    LATE.append(soot)
    keep('hall')
    for name, (origin, parts) in PIECES.items():
        PARTS.extend(parts)
        keep(name, origin, tint=(lambda p: np.broadcast_to(np.array([.93, 1., .90]), p.shape)) if name.startswith('lamp_') and 'dead' not in name else None)
    finish(TITLE, 1.1, [tuple(CAMERA), (0, 0, 1.6), (2, -1, 1.6)], ((-5, 5), (-5, 5), (0, 3.5)), .012, aftermath, stray=.05)
    GLOWS['lamp_glow'] = ((.93, 1., .90), 9.)
    game = lambda p: (p[0], p[2], -p[1])
    lamps = [(tuple(np.array(game(o)) - (0, .08, 0)), 120, (.93, 1., .90), .12) for name, (o, _) in PIECES.items() if name.startswith('lamp_') and 'dead' not in name]
    eye, hd = (-4.2, 3.1, 4.2), (1920, 1080)
    photograph(TITLE, {'middle': (eye, (0, .8, 0), 55, hd), 'panel': (eye, (4.6, 1.0, -1.4), 42, hd), 'door': (eye, (-1.6, 1.1, -4.6), 42, hd), 'desk': (eye, (3.6, .9, 3.0), 45, hd), 'lockers': (eye, (-4.4, 1.0, -2.0), 50, hd),
                       'low': ((-1.8, 1.6, 1.0), (4.8, 1.4, -2.2), 50, hd), 'near': ((-.6, 1.5, -1.6), (-2.2, 1.2, -5.2), 50, hd), 'lamp': ((.4, 1.6, -1.2), (1.6, 2.4, -3.8), 55, hd)}, lamps, power=.07)


main()
