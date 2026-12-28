"""The steel portals round the dock's searchlights: two trussed legs, a trussed beam over the lamp, a ladder; one carries a hoist,
one has lost braces, one bears a drum of cable. Own directions of the game: x along the wall, y up, z out to the sea.
A portal stands with the middle of its feet at the origin of x and y, its back at z 0. The lamp's middle lies 9.75 m up."""
from sea_kit import *                                                         # noqa: F403

HIGH, UNDER, OUT, IN, DEEP = 12.6, 11.1, 5.0, 4.0, 2.5                        # top, underside of the beam, legs from the middle, depth
TILE = 4.
PAINTED['gantry_ochre'] = 'gantry_ochre'
O = 'gantry_ochre'


def ochre(mark, seed=0):
    """Gives all ochre parts drawn since the mark their places on the picture, each at another spot of it."""
    pick = np.random.default_rng(seed + 3)
    for i in range(mark, len(PARTS)):
        p, faces, m, crease, soil, *_ = PARTS[i]
        if m != O:
            continue
        points, uv, kept, shift = [], [], [], pick.uniform(0, 1, 2)
        for f in faces:
            q = p[list(f)]
            n = sum(np.cross(q[k] - q[0], q[k + 1] - q[0]) for k in range(1, len(f) - 1))
            a = int(np.abs(n).argmax())
            kept.append(tuple(range(len(points), len(points) + len(f))))
            points += list(q)
            uv += list(q[:, [k for k in range(3) if k != a]] / TILE + shift)
        PARTS[i] = (np.array(points), kept, m, crease, soil, np.array(uv))


def angle(a, b, size=.10, up=(0, 0, 1)):
    """A light brace: the two flanges of an angle iron, seen from both sides."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    way = (b - a) / np.linalg.norm(b - a)
    side = np.cross(way, np.asarray(up, float))
    side /= np.linalg.norm(side)
    top, h, t = np.cross(side, way), size / 2, .012
    c = [p + side * u + top * v for p in (a, b) for u, v in ((-h, h), (-h, -h), (h, -h), (-h + t, h), (-h + t, -h + t), (h, -h + t))]
    put(c, [(0, 1, 7, 6), (1, 2, 8, 7), (3, 9, 10, 4), (4, 10, 11, 5)], O, crease=20)
    q = PARTS[-1]                                                             # outside faces look outward, inside ones into the angle
    n = np.cross(q[0][1] - q[0][0], q[0][7] - q[0][0])
    if n @ side > 0:
        PARTS[-1] = (q[0], [f[::-1] for f in q[1]], *q[2:])


def gusset(at, wide, high, face_, thick=.016, rivet=True):
    """A plate where members meet, with the heads of its rivets. Face: 0 for x, 2 for z, and the side it looks to."""
    axis, s = face_
    at = np.asarray(at, float)
    u = np.array([0, 0, 1.]) if axis == 0 else np.array([1., 0, 0])
    n = np.zeros(3)
    n[axis] = s
    c = min(wide, high) * .28
    w, h = wide / 2, high / 2
    loop = [(-w + c, -h), (w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c)]
    ring = np.array([at + u * x + np.array([0, 1., 0]) * y + n * thick for x, y in loop])
    k = len(loop)
    put(ring, [tuple(range(k))], O, away=at - n * .05, crease=20)
    if rivet:
        for x, y in ((-w * .62, -h * .45), (w * .62, -h * .45), (w * .62, h * .45), (-w * .62, h * .45)):
            q = at + u * x + np.array([0, 1., 0]) * y + n * thick
            r = .026
            ring_ = [q + u * a * r + np.array([0, 1., 0]) * b * r for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            put([*ring_, q + n * .022], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], O, away=at - n * .05, crease=90)


def panel(a, b, c, d, bays, size, cross=True, missing=()):
    """Braces between two chords: a to b is one, c to d the other."""
    a, b, c, d = (np.asarray(q, float) for q in (a, b, c, d))
    up = np.cross(b - a, c - a)
    up /= np.linalg.norm(up)
    for i in range(bays):
        p0, p1, q0, q1 = a + (b - a) * i / bays, a + (b - a) * (i + 1) / bays, c + (d - c) * i / bays, c + (d - c) * (i + 1) / bays
        if (i, 0) not in missing:
            angle(*((p0, q1) if cross or i % 2 == 0 else (q0, p1)), size, up)
        if cross and (i, 1) not in missing:
            angle(q0 + up * size * .5, p1 + up * size * .5, size, up)
        if i:
            angle(p0, q0, size, up)


def leg(s, broken=False):
    x0, x1, e = s * IN, s * OUT, .07
    for x in (x0, x1):
        for z in (e, DEEP - e):
            way = np.array([np.sign((x0 + x1) / 2 - x), 0, 0])
            beam((x, .04, z), (x, HIGH, z), .19, .19, O, up=way, kind='L', lids=False)
    lost = {(1, 1), (3, 0)} if broken and s > 0 else set()
    for x, w in ((x0, -s), (x1, s)):                                          # the wide sides
        panel((x, .3, e), (x, UNDER, e), (x, .3, DEEP - e), (x, UNDER, DEEP - e), 5, .11, True, lost if w == s else ())
        for i in range(6):
            y = .3 + (UNDER - .3) * i / 5
            for z in (.24, DEEP - .24):
                gusset((x + w * .02, y, z), .44, .52, (0, w))
        for i in range(5):
            gusset((x + w * .06, .3 + (UNDER - .3) * (i + .5) / 5, DEEP / 2), .34, .34, (0, w), rivet=False)
    for z, w in ((e, -1), (DEEP - e, 1)):                                     # the narrow ones, laced to and fro
        panel((x0, .3, z), (x0, UNDER, z), (x1, .3, z), (x1, UNDER, z), 9, .09, False, {(4, 0)} if broken and s < 0 and w > 0 else ())
        for i in range(0, 10, 3):
            gusset(((x0 + x1) / 2, .3 + (UNDER - .3) * i / 9, z + w * .02), 1.04, .30, (2, w))
    box(((x0 + x1) / 2, .03, DEEP / 2), (.72, .03, DEEP / 2 + .16), 'steel_rusty', chamfer=.012)        # its foot
    held, LEVEL[0] = LEVEL[0], 2
    for x in (x0 - s * .10, x1 + s * .10):
        for z in (-.05, .45, DEEP - .45, DEEP + .05):
            with On((x, .06, z), (1, 0, 0), (0, 1, 0)):
                bolt((0, 0), .05, .07, 'steel_rusty', 6)
    LEVEL[0] = held
    if broken and s > 0:                                                      # one brace hangs from a single rivet, bent where it tore
        p = np.array([OUT + .07, .3 + (UNDER - .3) * 2 / 5, .3])
        beam(p, p + (.18, -1.25, .42), .11, .11, O, up=(1, 0, 0), kind='L', lids=False)
        beam(p + (.18, -1.25, .42), p + (.62, -1.95, .60), .11, .11, O, up=(1, 0, 0), kind='L', lids=False)


def beam_over(broken=False):
    e = .07
    for y in (UNDER, HIGH):
        for z in (e, DEEP - e):
            beam((-OUT, y, z), (OUT, y, z), .19, .19, O, up=(0, 1 if y < HIGH else -1, 0), kind='L', lids=False)
    for z, w in ((e, -1), (DEEP - e, 1)):
        n = 7
        for i in range(n):
            a, b = -IN + 2 * IN * i / n, -IN + 2 * IN * (i + 1) / n
            angle((a, UNDER if i % 2 else HIGH, z), (b, HIGH if i % 2 else UNDER, z), .11, (0, 0, 1))
            if not (broken and w > 0 and i == 4):
                angle((a, HIGH if i % 2 else UNDER, z + .05), (b, UNDER if i % 2 else HIGH, z + .05), .11, (0, 0, 1))
            if i:
                angle((a, UNDER, z), (a, HIGH, z), .10, (0, 0, 1))
        for i in range(n + 1):
            for y in (UNDER + .10, HIGH - .22):
                gusset((-IN + 2 * IN * i / n, y, z + w * .03), .46, .36, (2, w))
        beam((-OUT - .28, HIGH + .16, z + w * .05), (OUT + .28, HIGH + .16, z + w * .05), .14, .36, O, up=(0, 1, 0), kind='C')        # the lintel that catches the light
    for y in (UNDER, HIGH):
        panel((-IN, y, e), (IN, y, e), (-IN, y, DEEP - e), (IN, y, DEEP - e), 5, .10, False)
    for s in (-1, 1):                                                         # knees
        for z, w in ((e, -1), (DEEP - e, 1)):
            if broken and s < 0 and w > 0:
                angle((s * 2.5, UNDER, z), (s * 2.95, UNDER - .75, z + .22), .12, (0, 0, 1))
                continue
            angle((s * IN, UNDER - 1.7, z), (s * 2.5, UNDER, z), .13, (0, 0, 1))
            gusset((s * (IN - .10), UNDER - 1.6, z + w * .02), .44, .5, (2, w))


def climb():
    ladder((OUT + .18, .1, DEEP * .62), (OUT + .18, HIGH + .9, DEEP * .62), (1, 0, 0), O, .44, .36, .017)
    for y in (2.4, 5.6, 8.8, 11.6):
        for z in (-.22, .22):
            angle((OUT, y, DEEP * .62 + z), (OUT + .19, y, DEEP * .62 + z), .05, (0, 1, 0))
    # the lamp's cable up the leg and along the beam, from a switch box
    pipe([(IN - .12, .4, DEEP - .3), (IN - .12, UNDER - .1, DEEP - .3), (.3, UNDER - .1, DEEP - .3), (.1, UNDER - .3, DEEP * .5)], .035, 'rubber', 4, .2, 2)
    box((IN - .16, 1.7, DEEP - .3), (.12, .36, .26), 'lorry_grey', chamfer=.02)
    box((IN - .30, 1.75, DEEP - .3), (.03, .10, .03), 'paint_red', chamfer=.01)
    for y in np.arange(3., UNDER, 1.6):
        box((IN - .10, y, DEEP - .3), (.05, .03, .06), 'steel_rusty', chamfer=0)


def hoist():
    """A rail under the beam with a trolley, its drum and motor, and the hook on two falls."""
    x, z = 2.55, DEEP / 2
    beam((-IN + .2, UNDER - .17, z), (IN - .2, UNDER - .17, z), .16, .28, O, up=(0, 1, 0), kind='I')
    for s in (-1, 1):
        box((x, UNDER - .30, z + s * .14), (.34, .20, .03), 'steel_dark', chamfer=.01)
        for u in (-.2, .2):
            tube([(x + u, UNDER - .24, z + s * .09), (x + u, UNDER - .24, z + s * .20)], .085, 'steel_rusty', 8)
    tube([(x - .55, UNDER - .72, z), (x - .5, UNDER - .72, z), (x + .30, UNDER - .72, z), (x + .34, UNDER - .72, z)], [.16, .24, .24, .20], 'paint_red', 12)
    tube([(x + .34, UNDER - .72, z), (x + .78, UNDER - .72, z), (x + .84, UNDER - .72, z)], [.17, .17, .10], 'steel_dark', 10)
    box((x, UNDER - .46, z), (.10, .10, .12), 'steel_dark', chamfer=.01)
    hook = UNDER - 4.4
    for u in (-.10, .10):
        tube([(x + u, UNDER - .9, z), (x + u, hook + .28, z)], .016, 'steel_rusty', 4)
    box((x, hook + .14, z), (.17, .22, .09), 'gun_yellow', chamfer=.03)
    a = np.radians(np.linspace(100, -190, 9))
    tube([(x, hook - .08, z), *[(x + .12 * math.cos(q) * 1.05, hook - .26 + .13 * math.sin(q), z) for q in a]], [.035, .035, .04, .045, .05, .05, .045, .04, .03, .015], 'steel_rusty', 6)
    pipe([(x - .4, UNDER - .8, z + .2), (x - .5, UNDER - 2.2, z + .2), (x - .46, UNDER - 5.2, z + .2)], .018, 'rubber', 4, .3, 2)
    box((x - .46, UNDER - 5.4, z + .2), (.05, .15, .045), 'gun_yellow', chamfer=.012)


def cable_drum():
    """A drum of cable in its cradle on top of the beam."""
    x, y, z = -1.9, HIGH + 1.12, DEEP / 2
    with On((x, y, z), (1, 0, 0), (0, 0, 1)):
        for s in (-1, 1):
            turned_shaft((0, 0), sorted([(.78, s * .60), (.80, s * .62), (.80, s * .67), (.72, s * .70), (.10, s * .70)], key=lambda q: q[1]) if s > 0 else [(.10, -.70), (.72, -.70), (.80, -.67), (.80, -.62), (.78, -.60)], 16, 'steel_rusty', crease=30, start=s < 0, end=s > 0)
        rows = []
        for k in range(9):                                                   # lay upon lay of cable
            v = -.60 + 1.2 * k / 8
            rows.append((.60 + (.035 if k % 2 else 0), v))
        turned_shaft((0, 0), rows, 16, 'rubber', start=False, end=False, crease=20)
        tube([(0, 0, -1.0), (0, 0, 1.0)], .06, 'steel_dark', 8)
    for s in (-1, 1):
        for u in (-.62, .62):
            beam((x + u, HIGH + .1, z + s * .92), (x + u * .1, y + .06, z + s * .92), .10, .12, O, up=(0, 0, 1), kind='C')
        beam((x - .8, HIGH + .13, z + s * .92), (x + .8, HIGH + .13, z + s * .92), .12, .12, O, up=(0, 1, 0), kind='C')
    pipe([(x + .3, y + .54, z + .2), (x + 1.8, HIGH + .55, z + .35), (x + 2.7, HIGH + .30, z + .5), (x + 2.75, UNDER - .1, z + .5), (x + 2.75, UNDER - 3.6, z + .5)], .032, 'rubber', 4, .35, 3)


def portal(kind, seed=0):
    mark = len(PARTS)
    for s in (-1, 1):
        leg(s, kind == 'broken')
    beam_over(kind == 'broken')
    climb()
    if kind == 'hoist':
        hoist()
    if kind == 'drum':
        cable_drum()
    ochre(mark, seed)


def corbels(front, back=0.):
    """What the feet stand on: brackets riveted to the wall, a foot below the portal's own zero."""
    for s in (-1, 1):
        x = s * (IN + OUT) / 2
        for u in (-.42, .42):
            beam((x + u, -.16, 0), (x + u, -.16, front + .22), .16, .30, 'gun_rust', up=(0, 1, 0), kind='I')
            beam((x + u, -2.3, .05), (x + u, -.30, front - .1), .16, .16, 'gun_rust', up=(1, 0, 0), kind='box')
        beam((x - .7, -.16, front + .16), (x + .7, -.16, front + .16), .10, .30, 'gun_rust', up=(0, 1, 0), kind='C')
        box((x, -2.3, .05), (.72, .34, .05), 'gun_rust', chamfer=.02)
        for u in (-.56, -.2, .2, .56):
            for y in (-2.12, -2.48):
                with On((x + u, y, .10), (1, 0, 0), (0, 0, 1)):
                    bolt((0, 0), .045, .04, 'steel_rusty', 6)


def hanger(c, side_, reach):
    """Holds a lamp from above: a bar under the beam from back to front, a stem and a fork round the lamp. c is the lamp's middle and
    the portal's back, both in the wall's own measures; side_ the lamp's axle; reach where the portal lies."""
    x, y, z = c
    top = y + (UNDER - 9.75)
    ends = min(reach[0] + .05, z - .3), max(reach[1] - .05, z + .3)
    beam((x, top - .15, ends[0]), (x, top - .15, ends[1]), .18, .26, 'gun_rust', up=(0, 1, 0), kind='I')
    with On((x, y, z), (1, 0, 0), (0, 1, 0)):
        turned_shaft((0, 0), [(.26, .86), (.26, .94), (.13, .98), (.13, top - y - .34), (.24, top - y - .30), (.24, top - y - .26)], 14, 'steel_dark', crease=35, start=True)
    head = np.array([x, y + .84, z])
    lamp = np.array([x, y, z])
    pipe([lamp + side_ * .60, head + side_ * .60, head - side_ * .60, lamp - side_ * .60], .055, 'steel_dark', 10, .22)
    for s in (-1, 1):
        tube([lamp + side_ * s * .53, lamp + side_ * s * .68], .10, 'steel', 14)
    pipe([(x + .1, top - .3, z - .25), (x + .16, y + .9, z - .45), (x + .1, y + .35, z - .75), (x, y + .1, z - .6)], .028, 'rubber', 8, .2)
