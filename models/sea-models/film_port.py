"""Builds the docking port of the films: a piece of the ship's side with a round port standing out of it, the disc with its deep
keyhole, and the ram that comes from the rig.

    blender -b --python film_port.py -- [final] [renders [names]]

All of it is drawn in the game's own directions: x across, y up, z out of the ship. The port's middle is the origin.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ship_parts import *                                                      # noqa: E402,F403
from port_plan import *                                                       # noqa: E402,F403

TITLE = 'film_port'
PAINTED.update({'port_hull': 'port_hull', 'port_ring': 'port_ring'})
PICK = np.random.default_rng(5)
bow_ = lambda x, y: -.010 * x * x - .016 * y * y                              # her side is a little hollowed away from the port


def game():
    return On((0, 0, 0), (1, 0, 0), (0, 0, 1))


def made(name, z=0.):
    """Makes a node of what was drawn; its origin lies on the axis of the port."""
    keep(name, (0, -z, 0))


def on_plate(x, y):
    return np.stack(np.broadcast_arrays((np.asarray(x) + WIDE / 2) / WIDE, 1 - (HIGH / 2 - np.asarray(y)) / WIDE), -1)


def field(f, u, v):
    """Places on the second picture: shares of a field from its left and from its top."""
    return np.stack(np.broadcast_arrays((f[0] + np.asarray(u, float) * f[2]) / SHEET, 1 - (f[1] + np.asarray(v, float) * f[3]) / SHEET), -1)


def polar(rows, uv, material, toward=None, away=None, crease=40):
    """Closed rings, the last column lying on the first, with places on a picture."""
    net(np.asarray(rows, float), np.asarray(uv, float), material, toward, away, crease)


def ring_row(r, z, n):
    a = np.linspace(0, 2 * np.pi, n + 1)
    return np.c_[r * np.cos(a), r * np.sin(a), np.full(n + 1, z)]


def iron(mark, seed=0):
    """Gives all that was drawn since the mark places on the bare iron of the second picture."""
    pick = np.random.default_rng(seed + 11)
    for i in range(mark, len(PARTS)):
        p, faces, _, crease, soil, *_ = PARTS[i]
        points, uv, kept, shift = [], [], [], pick.uniform(.15, .55, 2)
        for f in faces:
            q = p[list(f)]
            n = sum(np.cross(q[k] - q[0], q[k + 1] - q[0]) for k in range(1, len(f) - 1))
            a = int(np.abs(n).argmax())
            flat = q[:, [k for k in range(3) if k != a]] - p.mean(0)[[k for k in range(3) if k != a]]
            kept.append(tuple(range(len(points), len(points) + len(f))))
            points += list(q)
            uv += list(field(IRON, np.clip(shift[0] + flat[:, 0] / IRON[2], .01, .99), np.clip(shift[1] + flat[:, 1] / IRON[3], .01, .99)))
        PARTS[i] = (np.array(points), kept, 'port_ring', crease, soil, np.array(uv))


def head_of(x, y, z, r, high, sides=8, square=False):
    """A rivet's dome, or a big bolt: a washer and a six-cornered nut with the end of its bolt."""
    if not square:
        turned_shaft((x, y), [(r, z - .004), (r * .88, z + high * .55), (r * .48, z + high)], sides, 'port_hull', crease=70)
        return
    turned_shaft((x, y), [(r * 1.55, z - .01), (r * 1.55, z + .012), (r * 1.4, z + .018)], 14, 'port_ring', crease=30)
    turn = PICK.uniform(0, 1)
    turned_shaft((x, y), [(r * 1.12, z + .016), (r * 1.12, z + high * .80), (r * .95, z + high)], 6, 'port_ring', turn=turn, crease=25)
    turned_shaft((x, y), [(r * .56, z + high), (r * .56, z + high * 1.45), (r * .44, z + high * 1.55)], 8, 'port_ring', crease=30)


def side():
    """The plates: each a little bowed, with a bevelled edge, standing out by its own amount over a dark ground."""
    plates = course_plan()
    lift = {}
    for i, (x, y, w, h, out) in enumerate(plates):
        gap = .006
        nx, ny = max(2, int(w / .32) + 1), max(2, int(h / .32) + 1)
        xs = np.r_[x + gap, np.linspace(x + gap + .014, x + w - gap - .014, nx), x + w - gap]
        ys = np.r_[y + gap, np.linspace(y + gap + .014, y + h - gap - .014, ny), y + h - gap]
        gx, gy = np.meshgrid(xs, ys)
        lean = PICK.normal(0, .008, 2)
        face_ = out + lean[0] * (gx - x - w / 2) / w + lean[1] * (gy - y - h / 2) / h
        lift[i] = (out, lean)
        gz = bow_(gx, gy) + face_
        rim = np.ones_like(gz, bool)
        rim[1:-1, 1:-1] = False
        gz = np.where(rim, gz - .018, gz)
        rows, cols = gz.shape
        # nothing lies where the port goes through her side; its foot covers the ragged edge
        d = np.hypot(gx, gy)
        pull = np.where(d < RING_OUT + .06, (RING_OUT + .06) / np.maximum(d, 1e-6), 1.)
        faces = [(a * cols + b, a * cols + b + 1, (a + 1) * cols + b + 1, (a + 1) * cols + b) for a in range(rows - 1) for b in range(cols - 1)
                 if (d[a:a + 2, b:b + 2] > RING_OUT + .06).any()]
        px, py = gx * pull, gy * pull
        p = np.stack([px, py, gz], -1).reshape(-1, 3)
        if faces:
            textured(p, faces, 'port_hull', on_plate(px, py).reshape(-1, 2), 30, toward=(x + w / 2, y + h / 2, 900))
            walls = [((0, b), (0, b + 1)) for b in range(cols - 1)] + [((rows - 1, b), (rows - 1, b + 1)) for b in range(cols - 1)] + [((a, 0), (a + 1, 0)) for a in range(rows - 1)] + [((a, cols - 1), (a + 1, cols - 1)) for a in range(rows - 1)]
            q, f, uv = [], [], []
            for (a, b), (a1, b1) in walls:
                if d[a, b] > RING_OUT + .06 and d[a1, b1] > RING_OUT + .06:
                    k = len(q)
                    one, two = np.array([gx[a, b], gy[a, b], gz[a, b]]), np.array([gx[a1, b1], gy[a1, b1], gz[a1, b1]])
                    q += [one, two, two - (0, 0, .11), one - (0, 0, .11)]
                    f.append((k, k + 1, k + 2, k + 3))
                    uv += [on_plate(*one[:2]), on_plate(*two[:2]), on_plate(*two[:2]), on_plate(*one[:2])]
            if f:
                textured(q, f, 'port_hull', uv, 20, away=(x + w / 2, y + h / 2, 0))
    for x, y, i in stud_plan(plates):
        px, py, w, h, _ = plates[int(i)]
        out, lean = lift[int(i)]
        mark = len(PARTS)
        head_of(x, y, float(bow_(x, y)) + out + lean[0] * (x - px - w / 2) / w + lean[1] * (y - py - h / 2) / h, .026, .020, 7)
        p, f, m, crease, soil = PARTS[mark]
        PARTS[mark] = (p, f, m, crease, soil, on_plate(p[:, 0], p[:, 1]))
    a = np.linspace(0, 2 * np.pi, 41)                                         # the dark ground, with the hole for the port
    outer = np.array([(np.clip(8 * math.cos(q), -WIDE / 2, WIDE / 2), np.clip(8 * math.sin(q), -HIGH / 2, HIGH / 2)) for q in a])
    inner = np.c_[(RING_OUT) * np.cos(a), RING_OUT * np.sin(a)]
    skin([np.c_[q, bow_(q[:, 0], q[:, 1]) - .055] for q in (inner, (inner + outer) / 2, outer)], 'char', toward=(0, 0, 900), around=False)


def port():
    """The housing that stands out of her side: a bolted foot, a wall with gussets, and the red ring."""
    n = 72
    share = np.linspace(0, 1, n + 1)
    profile = [(FOOT, -.09), (FOOT, .075), (FOOT - .03, .095), (RING_OUT + .055, .10), (RING_OUT + .02, .13), (RING_OUT, .20), (RING_OUT, RIM_AT - .035)]
    far = np.r_[0, np.cumsum([np.hypot(a[0] - b[0], a[1] - b[1]) for a, b in zip(profile[1:], profile[:-1])])]
    rows = [ring_row(r, z, n) for r, z in profile]
    uv = [np.stack([share, np.full(n + 1, 1 - (RINGWALL + .02 + f * .95) / WIDE)], -1) for f in far]
    polar(rows, uv, 'port_hull', away=(0, 0, -.4), crease=28)
    front = [(RING_OUT, RIM_AT - .035), (RING_OUT - .03, RIM_AT), (RING_IN + .075, RIM_AT), (RING_IN + .03, RIM_AT - .02), (RING_IN, RIM_AT - .06), (RING_IN, FACE_AT - .12)]
    half_ = 2 * share
    for a, b, v0, v1 in ((*front[0:2], 1, .93), (*front[1:3], .93, .22), (*front[2:4], .22, .10), (*front[3:5], .10, .02)):
        rows = [ring_row(*a, n), ring_row(*b, n)]
        polar(rows, [field(RING, half_, np.full(n + 1, v)) for v in (v0, v1)], 'port_ring', toward=(0, 0, 900), crease=50)
    rows = [ring_row(*front[4], n), ring_row(*front[5], n)]
    polar(rows, [field(WALLS, half_, np.full(n + 1, v)) for v in (.1, .5)], 'port_ring', toward=(0, 0, .3), crease=30)
    for k in range(24):
        a = 2 * np.pi * (k + .5) / 24
        r = RING_IN + (RING_OUT - RING_IN) * .62
        mark = len(PARTS)
        head_of(r * math.cos(a), r * math.sin(a), RIM_AT, .038, .040, square=True)
        iron(mark, k)
    for k in range(16):                                                       # nuts on the foot, and gussets between them
        a = 2 * np.pi * (k + .25) / 16
        mark = len(PARTS)
        head_of((FOOT - .075) * math.cos(a), (FOOT - .075) * math.sin(a), .096, .030, .034, square=True)
        b = a + np.pi / 16
        way, across = np.array([math.cos(b), math.sin(b), 0]), np.array([-math.sin(b), math.cos(b), 0]) * .016
        web = [way * (RING_OUT - .01) + (0, 0, .08), way * (FOOT - .04) + (0, 0, .08), way * (FOOT - .06) + (0, 0, .13), way * (RING_OUT + .045) + (0, 0, RIM_AT - .10), way * (RING_OUT - .01) + (0, 0, RIM_AT - .08)]
        loft([[q + across * s for q in web] for s in (-1, 1)], 'port_ring', crease=20)
        iron(mark, 40 + k)
    for a0 in (200., 318.):                                                   # two lugs to hang a chain on
        a = np.radians(a0)
        mark = len(PARTS)
        c = np.array([math.cos(a) * (FOOT + .16), math.sin(a) * (FOOT + .16), .10])
        box(c, (.10, .10, .035), 'port_ring', chamfer=.02)
        t = np.linspace(0, np.pi, 8)
        tube(np.c_[c[0] + .055 * np.cos(t), np.full(8, c[1]), c[2] + .03 + .085 * np.sin(t)], .018, 'port_ring', 6)
        iron(mark, 80)


def key_angles():
    corner = np.arctan2(*keyhole_loop().T[::-1])
    a = np.unique(np.round(np.r_[corner % (2 * np.pi), np.linspace(0, 2 * np.pi, 97)[:-1]], 5))
    keep_ = np.r_[True, np.diff(a) > .004]
    a = a[keep_]
    return np.r_[a, a[0] + 2 * np.pi]


def disc_parts():
    """The disc: a thick face, the bevelled mouth of the keyhole, its walls down into the dark, and three shields bolted on."""
    a = key_angles()
    r = keyhole(a)
    way = np.stack([np.cos(a), np.sin(a)], -1)
    place = lambda rr, z: np.c_[way * np.broadcast_to(rr, a.shape)[:, None], np.full(len(a), z)]
    on_face = lambda p: field(FACE, .5 + p[:, 0] / FACE[2], .5 - p[:, 1] / FACE[3])
    rim = RING_IN - .008
    rows = [place(r + .052, FACE_AT)] + [place(r + .052 + (rim - .02 - r - .052) * t, FACE_AT) for t in (.33, .67, 1)] + [place(rim, FACE_AT - .02)]
    polar(rows, [on_face(p) for p in rows], 'port_ring', toward=(0, 0, 900), crease=20)
    rows = [place(r + .052, FACE_AT), place(r, FACE_AT - .055)]
    polar(rows, [on_face(p) for p in rows], 'port_ring', toward=(0, 0, 900), crease=20)
    polar([place(rim, FACE_AT - .02), place(rim, FACE_AT - .16)], [field(WALLS, a / np.pi % 2, np.full(len(a), v)) for v in (.2, .5)], 'port_ring', away=(0, 0, 0), crease=30)
    edge_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way * r[:, None], axis=0), axis=1))]
    u = edge_ / edge_[-1]
    steps = [(0, -.055, 0.), (-.004, -.38, .32), (-.045, -.41, .36), (-.050, -.80, .72), (-.085, -.83, .76), (-.09, -KEYHOLE_DEEP, 1.)]
    rows = [place(np.maximum(r + d, .05), FACE_AT + z) for d, z, _ in steps]
    polar(rows, [field(WALLS, u, np.full(len(a), v * .96 + .02)) for *_, v in steps], 'port_ring', toward=(0, 0, -.2), crease=28)
    back = rows[-1]
    put(np.r_[[(0, 0, FACE_AT - KEYHOLE_DEEP)], back], [(0, k + 1, k + 2) for k in range(len(back) - 1)], 'char', toward=(0, 0, 900))
    for k in range(3):                                                        # the shields
        middle = np.radians(30 + 120 * k)
        spread = np.radians(26 - 2 * k)
        t = np.linspace(-1, 1, 9)
        inner = np.maximum(keyhole(middle + spread * t) + .12, .56)
        outer = np.full(9, .985)
        def grid(d, z):
            q = middle + (spread - d / .8) * t
            lo, hi = inner + d, outer - d
            return [np.c_[(lo + (hi - lo) * s) * np.cos(q), (lo + (hi - lo) * s) * np.sin(q), np.full(9, z)] for s in (0, .5, 1)]
        low, high = grid(0, FACE_AT - .004), grid(.014, FACE_AT + .030)
        p = np.array(high)
        net(p, np.array([on_face(q) for q in high]), 'port_ring', toward=(0, 0, 900), crease=20)
        loop = lambda g: np.r_[g[0], [g[1][-1]], g[2][::-1], [g[1][0]], g[0][:1]]
        p = np.array([loop(low), loop(high)])
        net(p, np.array([on_face(q) for q in p]), 'port_ring', away=(math.cos(middle) * .8, math.sin(middle) * .8, FACE_AT - .1), crease=20)
        for v in (-.8, 0, .8):
            for e in ((.075, 1), (-.075, 0)):
                b = middle + spread * v
                ro = .985 - .075 if e[1] == 0 else float(np.interp(v, t, inner)) + .075
                mark = len(PARTS)
                head_of(ro * math.cos(b), ro * math.sin(b), FACE_AT + .028, .017, .020, square=True)
                iron(mark, 100 + k)


def ram():
    """The ram: its head fits the keyhole, a neck, a collar with dogs, and the long striped barrel. It is drawn with its tip at 0."""
    a = key_angles()
    r = keyhole(a) - .075
    way = np.stack([np.cos(a), np.sin(a)], -1)
    place = lambda rr, z: np.c_[way * np.broadcast_to(rr, a.shape)[:, None], np.full(len(a), z)]
    edge_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way * r[:, None], axis=0), axis=1))]
    u = edge_ / edge_[-1]
    steps = [(.70, 0., .02), (.90, .035, .10), (1., .17, .22), (1., HEAD - .05, .80), (.95, HEAD, .86)]
    rows = [place(r * k, z) for k, z, _ in steps]
    polar(rows, [field(CLAW, u, np.full(len(a), v)) for *_, v in steps], 'port_ring', away=(0, 0, HEAD / 2), crease=28)
    front = [place(r * k, z) for k, z in ((.70, 0.), (.45, -.0), (.16, .012))]
    polar(front, [field(IRON, .5 + p[:, 0] / 2.9, .5 - p[:, 1] / 2.2) for p in front], 'port_ring', toward=(0, 0, -900), crease=30)
    put(np.r_[[(0, 0, .05)], front[-1]], [(0, k + 1, k + 2) for k in range(len(a) - 1)], 'char', toward=(0, 0, -900))
    rear = [place(r * k, HEAD) for k in (.95, .55, .3)]
    polar(rear, [field(IRON, .5 + p[:, 0] / 2.9, .5 - p[:, 1] / 2.2) for p in rear], 'port_ring', toward=(0, 0, 900), crease=30)
    for k in range(3):                                                        # a wearing strip let into the end of each arm
        q = np.radians(90 + 120 * k)
        out = float(keyhole(q)[0]) - .075
        mark = len(PARTS)
        with On((out * math.cos(q), out * math.sin(q), .46), (0, 0, 1), (-math.sin(q), math.cos(q), 0)):
            box((0, 0, 0), (.20, .055, .012), 'port_ring', chamfer=.006)
            for v in (-.14, .14):
                turned_shaft((v, 0), [(.022, .01), (.018, .02)], 8, 'port_ring')
        iron(mark, 130 + k)
    n = 48
    share = np.linspace(0, 1, n + 1)
    mark = len(PARTS)                                                         # neck and collar
    turned_shaft((0, 0), [(.34, HEAD - .02), (.34, HEAD + .16), (.40, HEAD + .20), (.40, HEAD + .27)], 32, 'port_ring', end=False, crease=30)
    turned_shaft((0, 0), [(.40, HEAD + .26), (.62, HEAD + .26), (.66, HEAD + .30), (.66, HEAD + .44), (.62, HEAD + .48), (RAM_R - .02, HEAD + .48)], 48, 'port_ring', end=False, crease=30)
    for k in range(12):
        q = 2 * np.pi * k / 12
        with On((.52 * math.cos(q), .52 * math.sin(q), HEAD + .26), (1, 0, 0), (0, -1, 0)):
            turned_shaft((0, 0), [(.042, -.01), (.042, .03), (.034, .038)], 6, 'port_ring', crease=25)
    for k in range(3):                                                        # dogs that grip behind the ring
        q = np.radians(30 + 120 * k)
        with On((0, 0, HEAD + .37), (math.cos(q), math.sin(q), 0), (0, 0, 1)):
            box((.70, 0, 0), (.09, .11, .12), 'port_ring', chamfer=.02)
            box((.76, -.10, 0), (.045, .06, .075), 'port_ring', chamfer=.015)
            turned_shaft((.70, 0), [(.035, -.15), (.035, .15)], 10, 'port_ring', start=True)
    iron(mark, 200)
    z0 = HEAD + .46
    marks = [(RAM_R, z0), (RAM_R, z0 + 1.0), (RAM_R, z0 + STRIPED - .12)]
    fold = lambda s: np.pi * RAM_R * (1 - np.abs(1 - 2 * s))
    def barrel(rows_, start):
        rows = [ring_row(r_, z, n) for r_, z in rows_]
        uv = [np.stack([np.full(n + 1, (start + z - rows_[0][1]) / WIDE), 1 - (RAM + fold(share)) / WIDE], -1) for _, z in rows_]
        polar(rows, uv, 'port_hull', away=(0, 0, rows_[0][1] + .3), crease=30)
    barrel(marks, .06)
    z1 = z0 + STRIPED - .12
    mark = len(PARTS)
    for z, w, d in ((z1, .11, .055), (z1 + 1.9, .13, .07), (z1 + 3.4, .11, .055)):
        turned_shaft((0, 0), [(RAM_R - .01, z - w), (RAM_R + d, z - w + .012), (RAM_R + d, z + w - .012), (RAM_R - .01, z + w)], 48, 'port_ring', end=False, crease=30)
        for k in range(10):
            q = 2 * np.pi * (k + .5) / 10
            with On(((RAM_R + d) * math.cos(q), (RAM_R + d) * math.sin(q), z), (0, 0, 1), (-math.sin(q), math.cos(q), 0)):
                turned_shaft((0, 0), [(.028, -.005), (.028, .022), (.022, .028)], 6, 'port_ring', crease=25)
    for q in np.radians((62, 71, 118)):                                       # oil lines held by clips
        c = np.array([math.cos(q), math.sin(q), 0]) * (RAM_R + .045)
        c2 = np.array([math.cos(q), math.sin(q), 0]) * (RAM_R + .115)
        run_ = [(*c[:2] * .97, z0 + .10), (*c[:2], z0 + .22), (*c[:2], z1 - .3), (*c2[:2], z1 - .16), (*c2[:2], z1 + .16), (*c[:2], z1 + .3), (*c[:2], z1 + 1.6), (*c2[:2] * 1.02, z1 + 1.74), (*c2[:2] * 1.02, z1 + 2.06), (*c[:2], z1 + 2.2), (*c[:2], RAM_LONG)]
        tube(run_, .024, 'port_ring', 8)
        for z in np.arange(z0 + .5, z1 - .3, .62):
            with On((*c[:2], z), (-math.sin(q), math.cos(q), 0), (0, 0, 1)):
                box((0, 0, .012), (.06, .035, .022), 'port_ring', chamfer=.008)
    iron(mark, 210)
    barrel([(RAM_R - .012, z1), (RAM_R - .012, z1 + 1.9), (RAM_R - .012, z1 + 3.4), (RAM_R - .012, RAM_LONG)], STRIPED + .15)
    put(ring_row(RAM_R - .012, RAM_LONG, n)[:-1], [tuple(range(n))], 'char', toward=(0, 0, 900))


VIEWS = {
    'front': ((-2.6, .9, 5.2), (.15, .0, .1), 42, HD, 'hard'),
    'close': ((-2.0, .5, 2.6), (.05, 0, .2), 46, HD, 'hard'),
    'docking': ((-3.6, 1.3, 5.0), (0, 0, 1.4), 44, HD, 'hard'),
    'in': ((3.2, 1.0, 4.2), (0, 0, .9), 46, HD, 'hard'),
    'ram': ((-3.4, 1.5, 1.0), (.1, -.1, 5.2), 52, HD, 'hard'),
    'rear': ((-3.0, 1.6, 6.5), (0, -.1, 1.8), 50, HD, 'hard'),
    'whole': ((0, 0, 11), (0, 0, 0), 40, HD, 'day'),
}


def main_():
    with game():
        side()
        port()
    made('side')
    with game():
        disc_parts()
    made('disc', FACE_AT)
    with game():
        ram()
        away_ = float(ARGUMENTS[ARGUMENTS.index('tip') + 1]) if 'tip' in ARGUMENTS else 3.
        for i, (p, *rest) in enumerate(PARTS):
            PARTS[i] = (p + (0, 0, away_), *rest)
    made('probe', away_)
    finish(TITLE, 1.2, .05, None, 24)
    SKIES.update({'hard': ((.10, .12, .15), (.07, .08, .10), (.03, .04, .06), .8, (.62, .42, .55), (1., .93, .80), 5.5, .1)})
    photograph(TITLE, VIEWS, water=False)


main_()
