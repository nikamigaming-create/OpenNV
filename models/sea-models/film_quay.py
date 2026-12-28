"""Builds the quay the tanker lies at: an old pier with cranes on rails, barrels, bollards, wreckage, a scaffold, a stretch that
has fallen into the sea, and the four ropes that hold the ship, whole and torn.

    blender -b --python film_quay.py -- [final] [renders [names]]

It is drawn with the pier's length along X, inland along Y and the sea at negative Y; in the end everything is turned, so that in
the game the edge runs along Z at x = 0, the water lies on -X, and the ship's bow looks to -Z. The waterline lies at height 0.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sea_kit import *                                                         # noqa: E402,F403

TITLE = 'film_quay'
PAINTED.update({'quay_top': 'quay_top', 'quay_face': 'quay_face'})
COLOURS.update({'lamp_glow': (1., 1., 1.), 'glass_dark': (.016, .022, .024)})
HALF, DEEP, HIGH = 62., 44., 4.5                                              # half the pier's length, its depth, its height over the water
RAILS = (5.0, 15.0)
BOLLARD = 2.15                                                                # how far from the edge ships are made fast
DARK, OLD, GREY, YELLOW = 'steel_dark', 'gun_rust', 'lorry_grey', 'yellow_faded'
PICK = np.random.default_rng(17)
GAME = np.array([[0., 1., 0.], [-1., 0., 0.], [0., 0., 1.]])                  # from the drawing to the kit's own directions


def handed(name, origin, frame=None, parent=None):
    """Turns all that has been drawn since the last node into the game's directions and makes a node of it."""
    for i, (p, *rest) in enumerate(PARTS):
        PARTS[i] = (p @ GAME.T, *rest)
    at = GAME @ np.asarray(origin, float)
    if frame is not None:
        FRAMES[name] = On(at)
        FRAMES[name].turn = GAME @ frame
    if parent:
        PARENTS[name] = parent
    keep(name, at)


# ---------------------------------------------------------------------------------------------------------------------
# The pier.
# ---------------------------------------------------------------------------------------------------------------------

def bite():
    """The ragged line along which the pier has broken off, from the edge inland and back to the edge."""
    base = [(23.2, 0), (24.0, 2.2), (26.4, 3.4), (27.5, 6.2), (30.6, 7.6), (33.2, 6.7), (35.4, 7.2), (36.4, 4.4), (38.8, 3.0), (39.6, 0)]
    p = curve(base, .45)
    way = np.gradient(p, axis=0)
    side_ = np.stack([-way[:, 1], way[:, 0]], 1) / np.linalg.norm(way, axis=1, keepdims=True)
    p = p + side_ * PICK.normal(0, .16, len(p))[:, None]
    p[0], p[-1] = base[0], base[-1]
    return p


BITE = bite()
uv_top = lambda x, y: np.stack([(x + HALF) / 40., 1 - np.abs(1 - y / 34.)], -1)           # the picture is 34 m deep and goes back from there
uv_face = lambda u, z: (u / 20., float(np.clip((z + 2) / 6.5, .003, .997)))


def pier():
    before, after = np.arange(-HALF + 2, 23, 2.), np.arange(41., HALF, 2.)
    outline = np.concatenate([[(-HALF, 0)], np.c_[before, 0 * before], BITE, np.c_[after, 0 * after], [(HALF, 0), (HALF, DEEP), (-HALF, DEEP)]])
    xs, ys = np.meshgrid(np.arange(-HALF + 1.5, HALF, 2.), np.arange(1.4, DEEP, 2.))
    inner = np.c_[xs.ravel(), ys.ravel()]
    inner = inner[even_odd(inner, [outline])]
    inner = inner[np.linalg.norm(inner[:, None] - BITE[None], axis=2).min(1) > .6]
    points, n = np.concatenate([outline, inner]), len(outline)
    v, _, f, _, _, _ = delaunay_2d_cdt([Vector(q) for q in points], [(i, (i + 1) % n) for i in range(n)], [], 0, 1e-6)
    v, f = np.array([tuple(q) for q in v]), np.array([q for q in f if len(q) == 3])
    f = f[even_odd(v[f].mean(1), [outline])]
    near = np.linalg.norm(v[:, None] - BITE[None], axis=2).min(1)
    flat = np.c_[v, 0 * near]
    drop = .16 * np.exp(-near / 1.1) * (np.abs(noise3(flat, 1.3)) + .3) + .03 * noise3(flat, 7.)          # it sags toward the break
    textured(np.c_[v, HIGH - drop], [tuple(q) for q in f.tolist()], 'quay_top', uv_top(v[:, 0], v[:, 1]), 60, toward=(0, 10, 900))
    # the kerb along the water, shod with iron; the face below it
    section = [(.56, .0), (.54, .20), (.50, .235), (.05, .235), (.0, .20), (.0, -.35)]
    for a, b in ((-HALF, 23.2), (39.6, HALF)):
        us, zs = np.linspace(a, b, int((b - a) / 1.6) + 2), np.linspace(-6, HIGH, 10)
        net(np.array([[(u, y, HIGH + z) for y, z in section] for u in us]), np.array([[(u / 20. + .3, .52 + .06 * k) for k in range(len(section))] for u in us]), 'quay_face', away=((a + b) / 2, .3, HIGH - .2))
        net(np.array([[(u, .06, z) for u in us] for z in zs]), np.array([[uv_face(u, z) for u in us] for z in zs]), 'quay_face', toward=(0, -900, 0))
        skin([[(u, y, HIGH + z) for u in us] for y, z in ((.075, .242), (-.012, .242), (-.012, .05), (.02, .05))], 'rust', away=((a + b) / 2, .1, HIGH), around=False, crease=30)
        for end, s in ((a, -1), (b, 1)):
            put([(end, y, HIGH + z) for y, z in section] + [(end, .56, HIGH - .35)], [tuple(range(len(section) + 1))], 'stone', toward=(end + s, .3, HIGH))
    for x in (-HALF, HALF):                                                   # its ends
        ys, zs = np.linspace(0, DEEP, 20), np.linspace(-6, HIGH, 10)
        net(np.array([[(x, y, z) for y in ys] for z in zs]), np.array([[uv_face(y, z) for y in ys] for z in zs]), 'quay_face', toward=(x * 90, 10, 0))
    for a, b, y in ((-HALF, 24.4, RAILS[0]), (39.0, HALF, RAILS[0]), (-HALF, HALF, RAILS[1])):           # rails let into the concrete
        box(((a + b) / 2, y, HIGH + .012), ((b - a) / 2, .15, .012), DARK, chamfer=.004)
        box(((a + b) / 2, y - .015, HIGH + .045), ((b - a) / 2, .037, .035), 'steel_rusty', chamfer=.008)
    for x0, long, lift in ((24.4, 3.3, -.25), (39.0, 2.6, -.18)):             # and hanging, bent, over the break
        s = 1 if x0 < 30 else -1
        bent([(x0 + s * long * t, RAILS[0] - .015 - .3 * t * t, HIGH + .04 - 1.5 * t ** 2.2 + lift * t) for t in np.linspace(0, 1, 8)], .075, .10, 'rust')


def bent(points, wide, deep, material):
    p = np.asarray(points, float)
    way = np.gradient(p, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    side_ = np.cross(way, (0, 0, 1.))
    side_ /= np.linalg.norm(side_, axis=1, keepdims=True)
    top = np.cross(side_, way)
    loft([[q + s * u * wide / 2 + t * v * deep / 2 for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for q, s, t in zip(p, side_, top)], material, crease=25)


def lump(centre, size, seed, material='stone', many=13):
    """A broken piece of concrete: a hull with its edges knocked off."""
    pick = np.random.default_rng(seed)
    q = pick.normal(0, 1, (many, 3))
    q /= np.abs(q).max(1, keepdims=True) ** .72 * np.linalg.norm(q, axis=1, keepdims=True) ** .28
    q *= np.asarray(size, float) * pick.uniform(.82, 1.08, (many, 1))
    turn = turned(*pick.uniform(-28, 28, 2), pick.uniform(0, 360))
    work = bmesh.new()
    for p in q @ turn.T + centre:
        work.verts.new(p)
    bmesh.ops.convex_hull(work, input=work.verts)
    bmesh.ops.delete(work, geom=[v for v in work.verts if not v.link_faces], context='VERTS')
    if max(size) > .13:
        bmesh.ops.bevel(work, geom=list(work.edges), offset=min(size) * .06, segments=1, affect='EDGES')
    work.verts.index_update()
    put([tuple(v.co) for v in work.verts], [tuple(v.index for v in f.verts) for f in work.faces], material, away=tuple(centre), crease=22)
    work.free()


def slab_piece(centre, half, turn, seed, bars=5):
    """A piece of the pier's top that has slid down, iron sticking out of it."""
    pick = np.random.default_rng(seed)
    t = np.linspace(0, 2 * np.pi, 15, endpoint=False) + pick.uniform(-.14, .14, 15)
    r = 1 / np.maximum(np.abs(np.cos(t)), np.abs(np.sin(t))) * pick.uniform(.86, 1.05, 15)
    loop = np.c_[r * np.cos(t) * half[0], r * np.sin(t) * half[1]]
    q, c = turned(*turn), np.asarray(centre, float)
    upper, lower = np.c_[loop, np.full(15, half[2])], np.c_[loop * pick.uniform(.90, 1.06, (15, 1)), -half[2] + pick.uniform(-.05, .05, 15)]
    middle = np.c_[loop * pick.uniform(.95, 1.05, (15, 1)), pick.uniform(-.1, .1, 15) * half[2]]
    textured(upper @ q.T + c, [tuple(range(15))], 'quay_top', uv_top(loop[:, 0] + seed * 7.3, loop[:, 1] + 9 + seed), 30, away=tuple(c))
    skin([p @ q.T + c for p in (upper, middle, lower)], 'stone', away=tuple(c), crease=20)
    put(lower @ q.T + c, [tuple(range(15))], 'stone_dark', away=tuple(c))
    for _ in range(bars):
        k = pick.integers(15)
        out, p = np.r_[loop[k] / np.linalg.norm(loop[k]), pick.normal(0, .1)], np.r_[loop[k] * .9, pick.uniform(-.5, .5) * half[2]]
        long, sway = pick.uniform(.4, 1.3), pick.normal(0, .35, 3)
        tube([(p + out * long * s + sway * s * s * long) @ q.T + c for s in (0, .35, .7, 1)], .014, 'rust', 5)


def ruin():
    """What the break looks like: a torn edge, iron, and the pieces that lie down to the water."""
    way = np.gradient(BITE, axis=0)
    inland = np.stack([-way[:, 1], way[:, 0]], 1)
    inland /= np.linalg.norm(inland, axis=1, keepdims=True)
    inland *= np.sign(((BITE - (31.4, 0.)) * inland).sum(1))[:, None]
    ends = np.clip(np.minimum(np.arange(len(BITE)), np.arange(len(BITE))[::-1]) / 1.6, 0, 1)
    rows = []
    fine = np.repeat(BITE, 2, 0)[:-1]
    fine[1::2] = (BITE[:-1] + BITE[1:]) / 2
    inner = np.repeat(inland, 2, 0)[:-1]
    ends_ = np.interp(np.arange(len(fine)) / 2, np.arange(len(BITE)), ends)
    for k, z in enumerate((HIGH, *np.linspace(HIGH - .16, -1., 20), -6.)):
        q = np.c_[fine, np.full(len(fine), z)]
        step = np.round(noise3(q * (1, 1, 1.6), 1.1) * 3.2) / 3.2                                         # it breaks in ledges, not in waves
        rough = (step * .34 + noise3(q + 9, .45) * .16 + PICK.normal(0, .045, len(q))) * (k > 0)
        out = -(.06 + .30 * max(0, HIGH - .7 - z) ** .8)
        rows.append(np.c_[fine + inner * ((out + rough) * ends_)[:, None], np.full(len(q), z - .06 * (k == 0)) + PICK.normal(0, .05, len(q)) * (0 < k < 21)])
    skin(rows, 'stone', toward=(31.4, -2, 1), around=False, crease=14)
    for i in range(1, len(BITE) - 1):                                         # bars of its reinforcement
        for z in (HIGH - .12, HIGH - .48):
            if PICK.random() < .55:
                a, out = np.r_[BITE[i] + inland[i] * .15, z], np.r_[-inland[i], 0]
                long, sag, sway = PICK.uniform(.3, 1.5), PICK.uniform(.0, .7), PICK.normal(0, .25)
                side_ = np.array([-out[1], out[0], 0])
                tube([a + out * long * t + side_ * sway * t * t - (0, 0, sag * t * t * long) for t in (0, .35, .7, 1)], .014, 'rust', 5)
    for c, half, turn, seed in (((29.3, 4.2, 2.55), (2.2, 1.7, .26), (32, -16, 18), 1), ((34.4, 4.0, 2.05), (1.9, 2.1, .26), (36, 12, -24), 2), ((31.6, 2.1, .85), (2.3, 1.6, .26), (22, 6, 41), 3),
                                ((27.0, 1.5, .55), (1.5, 1.3, .24), (24, -28, -12), 4), ((36.7, 1.5, .35), (1.6, 1.2, .24), (16, 24, 30), 5), ((33.2, .75, -.05), (1.6, .8, .24), (12, -8, 65), 6)):
        slab_piece(c, half, turn, seed)
    for i in range(125):                                                      # rubble, bigger at the foot; none of it reaches the ship
        x, y = PICK.uniform(24.6, 38.6), PICK.uniform(.2, 6.6)
        if np.hypot((x - 31.5) / 7.6, (y - 1.2) / 5.4) > 1:
            continue
        z = np.interp(y, [-.5, 1, 4, 6.6], [-.45, .1, 1.7, 3.2]) + PICK.uniform(-.35, .15)
        s = PICK.uniform(.16, .75) * (1.15 if y < 2 else .8)
        lump((x, y, z), (s, s * PICK.uniform(.6, 1), s * PICK.uniform(.5, .9)), 100 + i, ('stone', 'stone', 'stone_dark', 'stone_pale')[PICK.integers(4)])
    for i in range(140):                                                      # crumbs along the break and over the pier
        k = PICK.integers(len(BITE))
        q = BITE[k] + inland[k] * (.1 + abs(PICK.normal(0, .9))) if i < 90 else np.array([PICK.uniform(-58, 58), PICK.uniform(1.2, 26)])
        s = PICK.uniform(.04, .17) * (1.5 if i % 9 == 0 else 1)
        if q[1] > .7 and not (-36 < q[0] < -28 and q[1] < 6) and not even_odd(q[None], [BITE])[0]:
            lump((q[0], q[1], HIGH + s * .2), (s, s * .8, s * .55), 400 + i, ('stone', 'stone_pale', 'stone_dark')[PICK.integers(3)], 10)


def plainer(level, draw, *q):
    """Draws a thing with fewer corners: 1 ribs of steel without their small rounding, 2 boards without a bevel."""
    held, LEVEL[0] = LEVEL[0], level
    draw(*q)
    LEVEL[0] = held


def on_deck(x, y, turn=0.):
    a = math.radians(turn)
    return On((x, y, HIGH), (math.cos(a), math.sin(a), 0), (-math.sin(a), math.cos(a), 0))


# ---------------------------------------------------------------------------------------------------------------------
# What stands on it.
# ---------------------------------------------------------------------------------------------------------------------

BOLLARDS = [-50., -36., -22., -8., 6., 18., 44., 56.]


def bollard(x):
    with on_deck(x, BOLLARD):
        pressed((0, 0), 1.0, .92, ((0, 0), (0, .05), (.02, .07)), DARK, .10)
        for a in (-.38, .38):
            for b in (-.34, .34):
                bolt((a, b), .045, .05, 'steel_rusty', 6, .065)
        turned_shaft((0, 0), [(a, b) for a, _, b in curve([(.37, 0, .06), (.30, 0, .13), (.25, 0, .24), (.235, 0, .38), (.238, 0, .52), (.275, 0, .60), (.345, 0, .645), (.375, 0, .70), (.355, 0, .77), (.27, 0, .82), (.13, 0, .845), (.01, 0, .85)], .045)], 40, 'iron', crease=60)


RIM = lambda r, z: [(r, z - .022), (r + .013, z), (r, z + .022)]


def barrel(material, dents=(), sides=18):
    """An oil drum, its foot at the frame's origin; a dent has a direction, a height, a depth and a size."""
    r = .292
    rows = lambda a, b: [(r, z) for z in np.linspace(a, b, 13)[1:-1]] if dents else []
    profile = [(r - .012, .0), (r + .009, .006), (r, .03), *rows(.03, .278), *RIM(r, .30), *rows(.322, .563), *RIM(r, .585), *rows(.607, .855), (r, .857), (r + .009, .872), (r + .004, .885), (r - .010, .885), (r - .014, .868)]
    turned_shaft((0, 0), profile, 72 if dents else sides, material, crease=42, start=True, end=False)
    count = 72 if dents else sides                                            # its lid, a little sunk, and turned upward by hand: a flat disc has no outside of its own
    skin([np.c_[polygon(count, q, math.pi / count), np.full(count, .868 - .012 * (q < .2) * bool(dents))] for q in ((.278, .24, .19, .13, .07, .01) if dents else (.278, .01))], material, toward=(0, 0, 90), crease=60)
    if dents:
        for i in (-2, -1):
            p, *rest = PARTS[i]
            p = p.copy()
            for angle, z, deep, size in dents:
                c = np.array([r * math.cos(angle), r * math.sin(angle), z])
                far = np.linalg.norm((p - c) / (size, size, size * .7), axis=1)
                push = deep * np.exp(-far ** 2 * 1.2) + deep * .22 * np.exp(-(far - 1.25) ** 2 * 14) * -1
                p[:, 0] -= push * math.cos(angle)
                p[:, 1] -= push * math.sin(angle)
            PARTS[i] = (p, *rest)
    turned_shaft((.17, .06), [(.034, .866), (.032, .880)], 10, 'steel')
    turned_shaft((-.19, -.04), [(.018, .866), (.018, .876)], 7, 'steel')


DRUMS = ('gun_rust', 'gun_bluepaint', 'gun_yellow', 'rust', 'gun_red', 'olive', 'rust_brown', 'gun_green')
GROUPS = [(-27.5, 8.2, 9), (-12.0, 3.4, 5), (9.5, 9.0, 11), (-44.5, 8.6, 8), (47.5, 7.6, 8), (1.5, 3.3, 3), (15.4, 3.4, 4), (-19., 17.8, 8), (28., 12., 6), (-55.6, 7.2, 6)]


def barrels():
    for x, y, count in GROUPS:
        spots = []
        for _ in range(count * 60):
            q = np.array([x, y]) + PICK.normal(0, .42 * math.sqrt(count), 2)
            if len(spots) == count:
                break
            if q[1] < 1.6 or any(np.hypot(*(q - o)) < .64 for o in spots) or any(abs(q[1] - w) < .5 for w in RAILS):
                continue
            spots.append(q)
            m = DRUMS[PICK.choice(8, p=(.30, .13, .10, .16, .10, .07, .09, .05))]
            fallen = PICK.random() < .22
            with on_deck(*q, PICK.uniform(0, 360)), On((0, 0, .30 if fallen else 0), *(((0, 0, 1), (0, 1, 0)) if fallen else ((1, 0, 0), (0, 1, 0)))):
                barrel(m)
    for x, y, turn in ((-30.6, 11.2, 12), (12.6, 11.2, -20), (50.2, 9.6, 40)):   # and stacked in rows, lying
        with on_deck(x, y, turn):
            for k in range(3):
                for i in range(4 - k):
                    with On((-.45, (i - (3 - k) / 2) * .615, .36 + k * .533), (0, 0, 1), (0, 1, 0)):
                        barrel(DRUMS[(i * 3 + k * 5 + int(abs(x))) % 8])
            for w in (-.2, .2):
                box((w, 0, .03), (.05, 1.35, .03), 'wood_dark', chamfer=.008)
                for s in (-1, 1):
                    box((w, s * 1.29, .12), (.05, .06, .07), 'wood_dark', chamfer=.01)


def crate(x, y, turn, w, d, h, base=0.):
    with on_deck(x, y, turn):
        box((0, 0, base + h / 2), (w / 2 - .03, d / 2 - .03, h / 2 - .02), 'wood_dark', chamfer=.01)
        n, k = max(3, int(h / .19)), max(3, int(w / .2))
        for s in (-1, 1):
            for i in range(n):
                z = base + h * (i + .5) / n
                box((0, s * (d / 2 - .015), z), (w / 2, .014, h / n / 2 - .008), 'wood', turned(y=PICK.normal(0, .4)), .004)
                box((s * (w / 2 - .015), 0, z), (.014, d / 2, h / n / 2 - .008), 'wood', turned(x=PICK.normal(0, .4)), .004)
            for u in (-w / 2 + .07, w / 2 - .07):
                box((u, s * (d / 2 + .012), base + h / 2), (.055, .014, h / 2), 'gun_wood_dark', chamfer=.004)
        for i in range(k):
            box((-w / 2 + w * (i + .5) / k, 0, base + h), (w / k / 2 - .006, d / 2 + .02, .014), 'wood', chamfer=.004)


def container(x, y, turn, material, base=0.):
    """Six metres of ribbed steel with its corner posts and doors."""
    w, d, h = 6.06, 2.44, 2.59
    with on_deck(x, y, turn):
        for s in (-1, 1):
            with On((0, s * (d / 2 - .06), base), (-s, 0, 0), (0, 0, 1)):
                corrugated(-w / 2 + .12, w / 2 - .12, .16, h - .10, .045, 16, material)
            for u in (-1, 1):
                box((u * (w / 2 - .07), s * (d / 2 - .07), base + h / 2), (.075, .075, h / 2), material, chamfer=.012)
            for z in (.08, h - .06):
                box((0, s * (d / 2 - .05), base + z), (w / 2 - .1, .05, .08 if z < 1 else .06), material, chamfer=.01)
        with On((-w / 2 + .06, 0, base), (0, -1, 0), (0, 0, 1)):
            corrugated(-d / 2 + .12, d / 2 - .12, .16, h - .1, .045, 8, material)
        with On((w / 2 - .06, 0, base), (0, 1, 0), (0, 0, 1)):
            for s in (-1, 1):
                pressed((s * .56, h / 2 + .02), 1.08, h - .26, ((0, 0), (.0, .03), (.01, .04), (.08, .04), (.10, .02)), material, .02)
                for u in (.28, .78):
                    tube([(s * u, .14, .075), (s * u, h - .12, .075)], .017, 'steel', 7)
                    box((s * u + s * .06, 1.05, .085), (.10, .018, .010), 'steel', chamfer=.003)
        for u in (-1, 1):
            box((u * (w / 2 - .05), 0, base + .08), (.05, d / 2 - .1, .08), material, chamfer=.01)
            box((u * (w / 2 - .05), 0, base + h - .06), (.05, d / 2 - .1, .06), material, chamfer=.01)
        with On((0, 0, base + h - .06), (0, 1, 0), (-1, 0, 0)):
            corrugated(-d / 2 + .1, d / 2 - .1, -w / 2 + .1, w / 2 - .1, .025, 9, material)


def tyre(z):
    turned_shaft((0, 0), [(.36, z + .02), (.50, z), (.58, z + .04), (.60, z + .13), (.58, z + .22), (.50, z + .26), (.36, z + .24), (.33, z + .13), (.36, z + .02)], 28, 'rubber', crease=50, end=False)


def pallets():
    for x, y, t, n in ((8.0, 7.0, 14, 4), (-8.2, 11.0, -8, 6), (-41.6, 11.0, 60, 2)):
        for k in range(n):
            with on_deck(x + PICK.normal(0, .03), y + PICK.normal(0, .03), t + PICK.normal(0, 2.5)):
                for u in np.linspace(-.52, .52, 7):
                    box((u, 0, .125 + .144 * k), (.062, .5, .010), 'wood', chamfer=.003)
                for v in (-.45, 0, .45):
                    box((0, v, .065 + .144 * k), (.58, .045, .048), 'wood_dark', chamfer=.006)


def things():
    for q in ((-52.5, 22.0, 3, 'container_blue'), (-52.2, 22.1, 4.5, 'paint_red', 2.6), (-46.0, 19.5, 88, 'rust'), (21.5, 21.0, -6, 'olive'), (43.0, 20.2, 14, 'container_blue'), (50.0, 22.0, 9, 'gun_grey')):
        plainer(1, container, *q)
    for x, y, t, w, d, h in ((-33.8, 8.2, 8, 1.5, 1.1, 1.0), (-35.6, 8.5, -14, 1.1, 1.1, 1.1), (-5.4, 8.2, 21, 1.6, 1.2, .9), (13.2, 7.3, 40, 1.2, 1.2, 1.2), (41.6, 9.9, 5, 1.8, 1.2, 1.1), (-22.6, 10.2, 30, 1.0, 1.0, .8), (-24.0, 10.7, 5, 1.4, 1., 1.), (-57.5, 8.3, 12, 1.6, 1.3, 1.2), (-59.2, 8.0, -9, 1.2, 1.2, 1.)):
        plainer(2, crate, x, y, t, w, d, h)
    plainer(2, crate, -35.4, 8.6, 12, .8, .8, .7, 1.12)
    plainer(2, crate, -57.6, 8.3, 30, .9, .9, .8, 1.22)
    with on_deck(4.2, 12.2, 35), On((0, 0, .95), (0, 0, 1), (0, 1, 0)):       # a drum of cable
        for z in (-.55, .47):
            turned_shaft((0, 0), [(.95, z), (.95, z + .08)], 36, 'wood', start=True)
            turned_shaft((0, 0), [(.14, z - .02), (.14, z + .10)], 16, OLD, start=True)
        turned_shaft((0, 0), [(.66 + .012 * (i % 2), -.47 + .94 * i / 30) for i in range(31)], 36, 'rubber', end=False, crease=20)
    for x, y, r in ((-39.4, 3.3, .48), (-10.6, 2.5, .42), (20.6, 3.3, .5), (46.6, 3.0, .46)):               # coils of rope
        with on_deck(x, y):
            for k in range(5):
                for j in range(2):
                    q, rr = np.linspace(0, 2 * np.pi, 22, endpoint=False), r - .10 * j + .02 * math.sin(k * 2.3)
                    tube(np.c_[rr * np.cos(q) + .02 * math.sin(k), rr * np.sin(q), .05 + .085 * k + .015 * np.sin(q * 2 + k)], .048, 'rope', 6, closed=True)
    for x, y, n in ((-16.6, 8.0, 3), (36.8, 10.4, 2), (54.0, 7.0, 4), (-53.4, 3.4, 2)):
        for k in range(n):
            with on_deck(x + .06 * math.sin(k * 3), y + .07 * math.cos(k * 2)):
                tyre(.27 * k)
    plainer(2, pallets)
    for x, lean in ((-47., .06), (-3., .55), (53., .06)):                     # lamp posts, one of them leaning
        with on_deck(x, 17.6):
            pressed((0, 0), .5, .5, ((0, 0), (0, .04), (.015, .05)), DARK, .05)
            tube([(0, 0, .04), (lean * .3, 0, 4.), (lean, 0, 8.2)], [.10, .085, .065], GREY, 14)
            pipe([(lean, 0, 8.1), (lean, 0, 8.7), (lean, -1.6, 8.9)], .045, GREY, 9, .4)
            with On((lean, -1.75, 8.86), (1, 0, 0), (0, -1, 0)):
                turned_shaft((0, 0), [(.05, -.12), (.10, -.10), (.27, .06), (.28, .10), (.25, .10)], 20, GREY)


def pier_end():
    """The end toward the open sea: a rail, a light on its post, a sign."""
    x = -HALF + .35
    railing([(x + 7.2, .30, HIGH + .23), (x, .30, HIGH + .23), (x, DEEP - .4, HIGH)], 1.1, 3, 1.7, OLD, .030, 4, .10, sides=8)
    with on_deck(x + 1.3, 1.5):
        turned_shaft((0, 0), [(.50, 0), (.50, .10), (.34, .16), (.26, .20), (.20, 1.2), (.17, 3.4), (.30, 3.5), (.30, 3.62), (.22, 3.66)], 24, 'paint_red', crease=35)
        turned_shaft((0, 0), [(.17, 3.66), (.17, 4.02)], 20, 'glass_dark', end=False)
        for k in range(6):
            t = math.pi * k / 3
            tube([(.20 * math.cos(t), .20 * math.sin(t), 3.64), (.20 * math.cos(t), .20 * math.sin(t), 4.04)], .014, DARK, 6)
        turned_shaft((0, 0), [(.27, 4.02), (.27, 4.06), (.14, 4.20), (.03, 4.25)], 24, 'paint_red', crease=35)
    with on_deck(x + .25, 9.5), On((0, 0, 0), (0, -1, 0), (0, 0, 1)):
        for u in (-.9, .9):
            tube([(u, 0, 0), (u, 2.5, 0)], .035, OLD, 8)
        sheet([rounded(2.3, .9, .04, 2, (0, 2.05))], .02, .045, 'tin')
        written('PIER 9', (0, 1.85), .42, .046, 'ad_black')


def scaffold(x0, y0, bays, levels, seed):
    """Tubes and planks somebody has left standing, half of it leaning out of true."""
    pick = np.random.default_rng(seed)
    long, wide, tall = 2.2, 1.35, 2.0
    lean = lambda x, z: np.array([.018 * z * z * (x > bays / 2 - 1), .012 * z * z, 0])
    at = lambda i, j, k: np.array([x0 + i * long, y0 + j * wide, HIGH + k * tall]) + lean(i, k * tall)
    top = [levels - (i == bays or i == 0) * int(pick.integers(0, 2)) for i in range(bays + 1)]
    for i in range(bays + 1):
        for j in (0, 1):
            tube([at(i, j, k) for k in range(top[i] + 1)] + [at(i, j, top[i]) + (0, 0, .9)], .030, 'steel_rusty', 8)
            turned_shaft(tuple(at(i, j, 0)[:2]), [(.12, HIGH), (.12, HIGH + .02), (.04, HIGH + .03)], 10, OLD)
            for k in range(1, top[i] + 1):
                turned_shaft(tuple(at(i, j, k)[:2]), [(.031, at(i, j, k)[2] - .06), (.055, at(i, j, k)[2] - .05), (.055, at(i, j, k)[2] + .05), (.031, at(i, j, k)[2] + .06)], 8, 'steel', end=False)
        for k in range(1, top[i] + 1):
            tube([at(i, -.12, k), at(i, 1.12, k)], .026, 'steel_rusty', 7)
    for i in range(bays):
        for k in range(1, min(top[i], top[i + 1]) + 1):
            for j in (0, 1):
                tube([at(i, j, k) - (.15, 0, 0), at(i + 1, j, k) + (.15, 0, 0)], .026, 'steel_rusty', 7)
                if k == min(top[i], top[i + 1]):
                    tube([at(i, j, k) + (0, 0, .85), at(i + 1, j, k) + (0, 0, .85)], .022, 'steel_rusty', 6)
            for p in range(5):
                if pick.random() < .80:
                    a, b = at(i, .10 + .2 * p, k) + (-.2, 0, .045), at(i + 1, .10 + .2 * p, k) + (.2, 0, .045)
                    if pick.random() < .10:
                        b = b - (.6, 0, 1.55)                                 # one end has dropped
                    beam(a, b, .235, .038, 'wood', kind='box')
        tube([at(i, 0, 0), at(i + 1, 0, 1)] if i % 2 else [at(i + 1, 0, 0), at(i, 0, 1)], .024, 'steel_rusty', 6)
        tube([at(i, 1, 1), at(i + 1, 1, 2)], .024, 'steel_rusty', 6)
    for i in range(16):                                                       # what has come down lies about
        c, a, l = np.array([x0 + pick.uniform(-2.5, bays * long + 2.5), y0 + pick.uniform(-2.4, 3.4), HIGH + .035 + .012 * i]), pick.uniform(0, 3.14), pick.uniform(.8, 2.4)
        d = np.array([math.cos(a), math.sin(a), pick.uniform(-.01, .03)]) * l
        c[1] = max(c[1], .9 + abs(d[1]))
        if i % 2:
            beam(c - d, c + d, .23, .036, 'wood', kind='box')
        else:
            tube([c - d, c + d], .027, 'steel_rusty', 7)


def wreckage():
    """A crane's jib that has come down across the pier, twisted plates, girders, a crushed cab."""
    a, b = np.array([-1.5, 13.2, HIGH + .75]), np.array([16.8, 2.9, HIGH + .7])
    knee = np.array([7.9, 7.0, HIGH + 1.15])
    lattice(a, knee, 1.35, 1.25, 7, .062, .034, 'rust', sides=5)
    lattice(knee + (.35, -.25, -.12), b, 1.3, 1.15, 7, .062, .034, 'rust', end=(.85, .7), sides=5)
    for i in range(9):                                                        # torn chords at the knee
        d = PICK.normal(0, 1, 3) * (.5, .5, .35)
        s = knee + PICK.normal(0, .35, 3)
        tube([s, s + d * .5, s + d + (0, 0, .15)], .035, 'rust', 6)
    pick = np.random.default_rng(5)
    for x, y, w, d, turn, m in ((3.0, 6.8, 1.5, 1.0, 20, 'rust'), (5.8, 10.6, 1.8, 1.1, -35, OLD), (11.8, 6.2, 1.2, 1.4, 70, 'yellow_faded'), (0.4, 9.2, 1.1, 1.0, 10, 'rust_brown'), (-1.2, 6.5, 1.3, .9, 48, 'rust'), (20.4, 10.8, 1.6, 1.2, 15, 'rust')):
        us, vs = np.linspace(-1, 1, 9), np.linspace(-1, 1, 7)
        phase = pick.uniform(0, 6, 3)
        curl = lambda u, v: .05 + .16 * abs(math.sin(u * 1.7 + phase[0])) + .30 * max(0, u * v * math.cos(phase[1])) + .22 * max(0, v - .4) * abs(math.sin(phase[2]))
        with on_deck(x, y, turn):
            p = np.array([[(u * w + .05 * math.sin(5 * v), v * d + .06 * math.sin(4 * u), curl(u, v)) for u in us] for v in vs])
            skin(p, m, toward=(0, 0, 90), around=False, crease=50)
            skin(p - (0, 0, .012), 'rust_dark', toward=(0, 0, -90), around=False, crease=50)
    for i in range(12):                                                       # girders in a heap
        c, t, l = np.array([18.6 + pick.normal(0, .5), 8.6 + pick.normal(0, .4), HIGH + .14 + .075 * i]), pick.normal(.5, .42), pick.uniform(1.4, 3.1)
        d = np.array([math.cos(t), math.sin(t), pick.normal(0, .04)]) * l
        beam(c - d, c + d, .16, .22, ('rust', OLD, 'rust_dark')[i % 3])
    with on_deck(-.6, 16.4, 24):                                        # the cab
        box((0, 0, .55), (1.1, .75, .5), YELLOW, turned(x=7, y=5), .05)
        for u, v in ((-.95, -.6), (.95, -.6), (.95, .6), (-.95, .6)):
            tube([(u, v, 1.0), (u * .92 + .2, v * .8, 1.5), (u * .8 + .45, v * .75, 1.75)], .05, YELLOW, 7)
        beam((-.4, -.45, 1.75), (1.2, .45, 1.72), .9, .07, YELLOW, kind='box')


def hut():
    w, d, h = 4.4, 3.2, 2.7
    with on_deck(-37.5, 22.0):
        for s in (-1, 1):
            with On((0, s * d / 2, 0), (-s, 0, 0), (0, 0, 1)):
                corrugated(-w / 2, w / 2, 0, h, .035, 18, 'tin')
            with On((s * w / 2, 0, 0), (0, s, 0), (0, 0, 1)):
                corrugated(-d / 2, d / 2, 0, h, .035, 13, 'tin')
            put([(s * w / 2, -d / 2, h), (s * w / 2, d / 2, h), (s * w / 2, d / 2, h + .35), (s * w / 2, -d / 2, h + .03)], [(0, 1, 2, 3)], 'tin', toward=(s * 90, 0, h))
        with On((0, -d / 2, 0), (1, 0, 0), (0, 0, 1)):
            box((-.9, 1.02, .06), (.45, 1.0, .03), 'gun_green', chamfer=.008)
            sheet([rounded(1.1, .9, .02, 1, (1.0, 1.55)), rounded(.96, .76, .01, 1, (1.0, 1.55))], .03, .08, 'wood_dark')
            put([(.5, 1.15, .045), (1.5, 1.15, .045), (1.5, 1.95, .045), (.5, 1.95, .045)], [(0, 1, 2, 3)], 'glass_dark', toward=(1, 1.5, 9))
        with On((0, 0, h + .18), (1, 0, 0), (0, .995, .10)):
            corrugated(-w / 2 - .25, w / 2 + .25, -d / 2 - .3, d / 2 + .3, .04, 21, 'rust')
        put([(-w / 2, d / 2, h - .02), (w / 2, d / 2, h - .02), (w / 2, d / 2, h + .35), (-w / 2, d / 2, h + .35)], [(0, 1, 2, 3)], 'tin', toward=(0, 90, h))


def shed(x0, x1, seed):
    """A long storehouse at the back, its roof partly fallen in: rafters show where the sheets have gone."""
    pick = np.random.default_rng(seed)
    y0, y1, h, ridge = 27.0, 42., 6.4, 9.6
    m = (y0 + y1) / 2
    xs = np.linspace(x0, x1, int(round((x1 - x0) / 5.)) + 1)
    held, LEVEL[0] = LEVEL[0], 1
    for y, s in ((y0, -1), (y1, 1)):
        with On((0, y, HIGH), (-s, 0, 0), (0, 0, 1)):
            for a, b in zip(xs[:-1], xs[1:]):
                u0, u1 = (a, b) if s < 0 else (-b, -a)
                c = (u0 + u1) / 2
                if s < 0 and pick.random() < .34:                             # a sliding door, never quite shut
                    put([(u0 + .1, 0, -.6), (u1 - .1, 0, -.6), (u1 - .1, h - 1.5, -.6), (u0 + .1, h - 1.5, -.6)], [(0, 1, 2, 3)], 'char', toward=(u0, 2, 90))
                    slid = pick.uniform(.2, 2.6)
                    corrugated(u0 + .1 + slid, u1 - .1 + slid, .08, h - 1.4, .05, 12, 'gun_green', base=.10)
                    box((c + 1.2, h - 1.3, .16), (4., .07, .05), DARK, chamfer=.01)
                else:
                    corrugated(u0 + .1, u1 - .1, .5, h - 1.5, .06, 14 if s < 0 else 5, ('tin', 'rust', 'tin', OLD)[pick.integers(4)])
                    box((c, .25, .06), (2.5, .25, .10), 'stone', chamfer=.02)
                for k in range(5):                                            # a band of panes, many broken
                    q = u0 + .5 + k
                    if pick.random() < .68:
                        put([(q - .42, h - 1.22, -.02), (q + .42, h - 1.22, -.02), (q + .42, h - .2, -.02), (q - .42, h - .2, -.02)], [(0, 1, 2, 3)], 'glass_dark', toward=(q, h, 9))
                    box((q + .5, h - .72, .0), (.04, .55, .04), OLD, chamfer=.004)
                box((c, h - 1.35, .02), (2.5, .08, .07), OLD, chamfer=.01)
                box((c, h - .08, .02), (2.5, .10, .09), OLD, chamfer=.01)
    for x in xs:                                                              # frames
        for y in (y0, y1):
            beam((x, y, HIGH), (x, y, HIGH + h), .24, .28, OLD, up=(0, 1, 0), kind='I')
            beam((x, y, HIGH + h - .1), (x, m, HIGH + ridge - .1), .14, .30, OLD)
            beam((x, (y + m) / 2, HIGH + h), (x, (y + m) / 2, HIGH + (h + ridge) / 2 - .1), .10, .10, OLD, up=(1, 0, 0), kind='box')
        beam((x, y0, HIGH + h), (x, y1, HIGH + h), .12, .18, OLD, kind='box')
    LEVEL[0] = 2
    long = math.hypot(m - y0, ridge - h) + .5
    for y, s in ((y0, -1), (y1, 1)):
        rise = np.array([0, m - y, ridge - h]) / math.hypot(m - y, ridge - h)
        for t in np.linspace(.1, .95, 6):
            q = np.array([0, y, HIGH + h + .10]) + rise * long * t
            beam((x0, q[1], q[2]), (x1, q[1], q[2]), .07, .12, OLD, kind='box')
        with On((0, y + s * .45, HIGH + h - .02), (-s, 0, 0), rise):
            for a in xs[:-1]:
                for k in range(2):
                    for j in range(2):
                        if pick.random() < .20 + .25 * (abs(a - (x0 + x1) / 2) < 6):
                            continue
                        u0, u1 = a + 2.5 * k, a + 2.5 * (k + 1) + .1
                        if s > 0:
                            u0, u1 = -u1, -u0
                        v0, v1 = .1 + j * (long / 2 - .1), .1 + (j + 1) * (long / 2 - .1) + .12
                        corrugated(u0, u1, v0, v1, .05, 7, ('rust', 'tin', 'rust', 'rust_brown')[pick.integers(4)], base=.12 + .02 * j)
                        put([(u0, v0, .115), (u1, v0, .115), (u1, v1, .115), (u0, v1, .115)], [(0, 1, 2, 3)], 'rust_dark', toward=(u0, v0, -90))
    LEVEL[0] = held
    ys = np.linspace(y0, y1, 13)
    for x, s in ((x0, -1), (x1, 1)):                                          # gable ends
        upper = [HIGH + h + (ridge - h) * (1 - abs(y - m) / (m - y0)) for y in ys]
        skin([[(x, y, HIGH) for y in ys], [(x, y, HIGH + h * .5) for y in ys], [(x, y, z) for y, z in zip(ys, upper)]], 'rust', toward=(x + s * 90, m, HIGH), around=False)
        skin([[(x - s * .06, y, HIGH) for y in ys], [(x - s * .06, y, z) for y, z in zip(ys, upper)]], DARK, toward=(x - s * 90, m, HIGH), around=False)


def edge_things():
    """Tyres and great rolls of rubber on chains, ladders and pipes on the face to the water."""
    with On((0, 0, 0), (1, 0, 0), (0, 0, 1)):
        for x in np.arange(-57, 60, 7.):
            if not 21 < x < 42:
                a = np.linspace(0, 2 * np.pi, 20, endpoint=False)
                tube([(x + .58 * math.cos(q), 2.5 + .58 * math.sin(q), .24) for q in a], .215, 'rubber', 9, closed=True)
                for s in (-.35, .35):
                    links((x + s, 3.05, .24), (x + s * .9, HIGH + .02, .05))
        for x in (-53.5, -25.5, 2.5, 51.5):
            with On((x, 1.5, .47), (0, 1, 0), (0, 0, 1)):
                turned_shaft((0, 0), [(.16, -1.5), (.36, -1.48), (.43, -1.38), (.44, -1.2), (.44, 1.2), (.43, 1.38), (.36, 1.48), (.16, 1.5)], 28, 'rubber', start=True, crease=50)
            for s in (-1, 1):
                links((x + s * 1.45, 1.5, .47), (x + s * 1.3, HIGH + .02, .04))
        for x in (-43., 11., 49.):
            ladder((x, -1.4, .26), (x, HIGH + .1, .26), (0, 0, 1), OLD, .45, .3, .018)
            for y in (.3, 1.7, 3.1, 4.3):
                for s in (-1, 1):
                    box((x + s * .225, y, .12), (.016, .03, .13), OLD, chamfer=.003)
        for x, y, r in ((-29.5, 2.6, .30), (14.5, 2.1, .24)):
            with On((x, y, 0), (1, 0, 0), (0, 1, 0)):
                turned_shaft((0, 0), [(r * 1.4, -.05), (r * 1.4, .05), (r * 1.1, .06), (r * 1.1, .34), (r, .36), (r * .9, .30), (r * .88, -.05)], 22, 'rust', end=False)
                put([*np.c_[polygon(22, r * .89), np.full(22, -.04)]], [tuple(range(22))], 'char', toward=(0, 0, 9))


def links(a, b, r=.022):
    a, b = np.asarray(a, float), np.asarray(b, float)
    long = np.linalg.norm(b - a)
    way = (b - a) / long
    u = np.cross(way, (0, 1., 0) if abs(way[1]) < .9 else (0, 0, 1.))
    u /= np.linalg.norm(u)
    v = np.cross(way, u)
    n = max(2, int(long / (r * 7.4)))
    for i in range(n):
        c, s = a + way * long * (i + .5) / n, (u if i % 2 else v)
        tube([c + way * (math.cos(q) * r * 4.1) + s * (math.sin(q) * r * 2.5) for q in np.linspace(0, 2 * np.pi, 6, endpoint=False)], r, 'steel_rusty', 3, closed=True)


# ---------------------------------------------------------------------------------------------------------------------
# The cranes: a gate on wheels that belongs to the pier, all that turns above it, and the hook.
# ---------------------------------------------------------------------------------------------------------------------

MIDDLE = sum(RAILS) / 2
PIVOT = 13.2
CRANES = {'crane_jib': (-6., 197., 27., 27.), 'crane_2': (-50., 143., 58., 25.), 'crane_3': (46., 336., 62., 25.)}      # place along the pier, way, lift and length of the jib


def gate(x):
    y0, y1 = RAILS
    for s in (-1, 1):
        for y in (y0, y1):
            u = x + s * 3.8
            box((u, y, HIGH + .85), (1.15, .32, .24), YELLOW, chamfer=.04)
            for k in (-.7, .7):
                with On((u + k, y - .16, HIGH + .42), (1, 0, 0), (0, 0, 1)):
                    turned_shaft((0, 0), [(.40, -.32), (.40, -.24), (.34, -.23), (.34, -.09), (.40, -.08), (.40, .0)], 24, 'steel_rusty', start=True)
                    bolt((0, 0), .09, .05, DARK, 12)
            beam((u, y, HIGH + 1.05), (x + s * 2.0, MIDDLE + (y - MIDDLE) * .42, HIGH + PIVOT - 1.6), .62, .62, YELLOW, up=(1, 0, 0), kind='box')
        for y in (y0, y1):                                                    # where the legs have been bolted together
            a, b = np.array((x + s * 3.8, y, HIGH + 1.05)), np.array((x + s * 2.0, MIDDLE + (y - MIDDLE) * .42, HIGH + PIVOT - 1.6))
            up = (b - a) / np.linalg.norm(b - a)
            across = np.cross(up, (1., 0, 0))
            across /= np.linalg.norm(across)
            for t in (.13, .42, .72):
                with On(a + (b - a) * t, np.cross(across, up), across):
                    for w in (-.022, .022):
                        box((0, 0, w), (.41, .41, .018), OLD, chamfer=.004)
                    for u in (-.36, 0, .36):
                        for v in (-.36, .36):
                            for c in {(round(u, 2), v), (v, round(u, 2))}:
                                bolt(c, .026, .022, 'steel_rusty', 6, .040)
            for t0, t1 in ((.16, .39), (.45, .69)):                           # and stiffened between
                for v in (-1, 1):
                    beam(a + (b - a) * t0 + across * v * .325, a + (b - a) * t1 + across * v * .325, .09, .05, YELLOW, up=across, kind='box')
        beam((x + s * 3.62, y0, HIGH + 1.9), (x + s * 3.62, y1, HIGH + 1.9), .32, .42, YELLOW, kind='box')
        beam((x + s * 3.4, y0 + .3, HIGH + 2.4), (x + s * 2.3, y1 - 2.4, HIGH + 9.6), .24, .24, YELLOW, up=(1, 0, 0), kind='box')
        beam((x + s * 2.65, MIDDLE - 3.2, HIGH + 7.8), (x + s * 2.65, MIDDLE + 3.2, HIGH + 7.8), .26, .34, YELLOW, kind='box')
    for y in (MIDDLE - 3.05, MIDDLE + 3.05):
        beam((x - 2.7, y, HIGH + 7.8), (x + 2.7, y, HIGH + 7.8), .26, .34, YELLOW, kind='box')
    box((x, MIDDLE, HIGH + PIVOT - 1.25), (2.75, 2.75, .40), YELLOW, chamfer=.05)
    railing([(x + a * 2.7, MIDDLE + b * 2.7, HIGH + PIVOT - .85) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))], 1.05, 2, 1.8, OLD, .024)
    turned_shaft((x, MIDDLE), [(1.65, HIGH + PIVOT - .9), (1.65, HIGH + PIVOT - .45), (1.45, HIGH + PIVOT - .4), (1.45, HIGH + PIVOT)], 36, DARK, crease=30)
    ladder((x + 3.35, y1 - .4, HIGH + 1.9), (x + 2.35, MIDDLE + 2.6, HIGH + PIVOT - .85), (0, 1, 0), OLD, .5, .32, .018, cage=True)


def crane(x, turn, lift, long):
    """Cab, engine house with ballast, a frame and the latticed jib; gives the place the hook hangs from, and the jib's way."""
    a, b = math.radians(turn), math.radians(lift)
    way, side_ = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
    c, q = np.array([x, MIDDLE, HIGH + PIVOT]), turned(z=turn)
    box(c + (0, 0, .28), (2.9, 1.75, .26), DARK, q, .03)
    with On(c - way * 1.5 + (0, 0, .54), way, side_):                         # the engine house, its doors and slots
        box((0, 0, 1.25), (1.9, 1.6, 1.25), YELLOW, chamfer=.05)
        box((0, 0, 2.56), (2.0, 1.7, .06), 'rust', chamfer=.02)
        for s in (-1, 1):
            with On((0, s * 1.6, 1.2), (-s, 0, 0), (0, 0, 1)):
                pressed((-.9, 0), .86, 1.9, ((0, 0), (0, .02), (.01, .03), (.05, .03), (.06, .015)), YELLOW, .04)
                for v in np.arange(-.5, .6, .13):
                    box((.8, v, .02), (.62, .028, .04), DARK, turned(x=30), .006)
        turned_shaft((-.9, .5), [(.13, 2.6), (.13, 3.5), (.17, 3.52), (.17, 3.6), (.11, 3.6)], 16, 'rust')
        box((-2.25, 0, .95), (.45, 1.7, .85), 'stone_dark', chamfer=.06)
    with On(c + way * 1.55 + side_ * 1.15 + (0, 0, .54), way, side_):          # the cab
        box((0, 0, .5), (.8, .62, .48), YELLOW, chamfer=.05)
        for u in (-.74, .74):
            for v in (-.56, .56):
                box((u, v, 1.5), (.05, .05, .55), YELLOW, chamfer=.01)
        box((0, 0, 1.5), (.72, .54, .52), 'glass_dark', chamfer=.01)
        box((0, 0, 2.08), (.92, .74, .06), YELLOW, chamfer=.03)
    top = c - way * .6 + (0, 0, 7.2)
    for s in (-1, 1):
        beam(c + way * 1.2 + side_ * s * 1.2 + (0, 0, .5), top + side_ * s * .45, .20, .20, YELLOW, up=way, kind='box')
        beam(c - way * 3.2 + side_ * s * 1.2 + (0, 0, 3.0), top + side_ * s * .45, .16, .16, YELLOW, up=way, kind='box')
        with On(top + side_ * s * .28, way, (0, 0, 1)):
            turned_shaft((0, 0), [(.34, -.05), (.38, -.04), (.33, -.015), (.33, .015), (.38, .04), (.34, .05)], 24, 'steel_rusty', start=True)
    tube([top - side_ * .62, top + side_ * .62], .09, DARK, 12)
    out = way * math.cos(b) + np.array([0, 0, 1.]) * math.sin(b)
    n = np.cross(out, side_)
    root = c + way * 2.1 + (0, 0, .95)
    tip = root + out * long
    lattice(root + out * 2.6, tip - out * 2.2, 1.35, 1.25, int(long / 1.55), .060, .032, YELLOW, up=n, end=(.8, .7), sides=5)
    for s in (-1, 1):
        for h in (-1, 1):
            tube([root + side_ * s * .85, root + out * 2.6 + side_ * s * .675 + n * h * .62], .062, YELLOW, 6)
            tube([tip - out * 2.2 + side_ * s * .40 + n * h * .35, tip + side_ * s * .20], .062, YELLOW, 6)
        tube([top + side_ * s * .30, tip + side_ * s * .20 + n * .2], .022, 'steel', 5)
        tube([top + side_ * s * .16, root + out * long * .55 + side_ * s * .3 + n * .55], .018, 'steel', 5)
    with On(tip - side_ * .06, way, (0, 0, 1)):
        turned_shaft((0, 0), [(.34, -.04), (.38, -.03), (.33, 0), (.33, .05), (.38, .08), (.34, .09)], 24, 'steel_rusty', start=True)
    return tip + way * .33, way


def hook(at, way, drop):
    side_ = np.array([-way[1], way[0], 0])
    for s in (-.09, .09):
        tube([at + side_ * s, at + side_ * s - (0, 0, drop)], .018, 'steel', 6)
    e = at - (0, 0, drop)
    with On(e, way, side_):
        box((0, 0, -.38), (.34, .17, .42), YELLOW, chamfer=.05)
        for s in (-1, 1):
            with On((0, s * .17, -.32), (-s, 0, 0), (0, 0, 1)):
                turned_shaft((0, 0), [(.24, 0), (.24, .03), (.20, .045), (.07, .045), (.07, .07)], 24, DARK)
        turned_shaft((0, 0), [(.08, -1.08), (.10, -1.06), (.10, -.94), (.06, -.92), (.06, -.76)], 16, 'steel', start=True)
        line = curve([(0, 0, -1.05), (.13, 0, -1.26), (.17, 0, -1.50), (.02, 0, -1.72), (-.18, 0, -1.62), (-.24, 0, -1.42)], .05)
        tube(line, list(np.interp(np.linspace(0, 1, len(line)), [0, .5, .8, 1], [.062, .078, .055, .022])), 'steel_rusty', 12)


# ---------------------------------------------------------------------------------------------------------------------
# The ropes.
# ---------------------------------------------------------------------------------------------------------------------

ROPES = [(-36., -47.55, 7.0), (-22., -46.45, 7.0), (18., 24.45, 6.77), (44., 25.55, 6.77)]      # the bollard's place, that of the ship's roller, and how high the ship's edge is there
SHIP = -14.4                                                                  # its middle
EDGE, ROLLER = SHIP + 13.33, SHIP + 12.82                                     # where a rope comes over its edge, and where the roller takes it


def twisted(path, r=.052, lay=.42, frayed=False):
    """A rope of three strands laid round each other along a line."""
    p = curve(path, .085)
    way = np.gradient(p, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    u = np.empty_like(p)
    u[0] = np.cross(way[0], (0, 0, 1.) if abs(way[0, 2]) < .9 else (1., 0, 0))
    u[0] /= np.linalg.norm(u[0])
    for i in range(1, len(u)):                                                # carried along without a jump
        u[i] = u[i - 1] - way[i] * (u[i - 1] @ way[i])
        u[i] /= np.linalg.norm(u[i])
    v = np.cross(way, u)
    far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    for k in range(3):
        t = (2 * np.pi * (far / lay + k / 3))[:, None]
        tube(p + (u * np.cos(t) + v * np.sin(t)) * r * .56, r * .56, 'rope', 6)
    if frayed:
        for i in range(26):
            a, spread, long = PICK.uniform(0, 6.28), PICK.uniform(.1, .9), PICK.uniform(.10, .42)
            d = u[-1] * math.cos(a) + v[-1] * math.sin(a)
            s = p[-1] - way[-1] * .10 + d * r * .6
            tube([s + way[-1] * long * f + d * spread * long * g - (0, 0, h * long) for f, g, h in ((0, 0, 0), (.4, .2, 0), (.8, .6, .25), (1, 1, .6))], [.012, .010, .007, .002], 'rope', 4)


def leaves(i):
    """The turns that stay on the bollard, and where the rope leaves it for the ship."""
    x, to, _ = ROPES[i]
    way = math.atan2(EDGE - BOLLARD, to - x)
    t = np.linspace(way - math.pi / 2 - 4.5 * math.pi, way - math.pi / 2, 46)          # so that its last turn runs out toward the ship
    return [(x + .30 * math.cos(q), BOLLARD + .30 * math.sin(q), HIGH + .27 + .115 * (q - t[0]) / (2 * math.pi)) for q in t]


def rope(i):
    """Drawn from its bollard to the ship; in the node's own directions it lies along +X, its slack hanging to -Y."""
    x, to, high = ROPES[i]
    s = np.sign(to - x)
    a, b = np.array(leaves(i)[-1]), np.array([to - s * .62, EDGE, high + .09])
    way = (b - a) / np.linalg.norm(b - a)
    side_ = np.cross((0, 0, 1.), way)
    side_ /= np.linalg.norm(side_)
    up = np.cross(way, side_)
    twisted([a + (b - a) * t - up * (.016 * np.linalg.norm(b - a) * 4 * t * (1 - t)) for t in np.linspace(0, 1, 10)] + [(to - s * .32, (EDGE + ROLLER) / 2, high + .13), (to, ROLLER, high + .21), (to + s * .13, ROLLER - .10, high + .22)])
    return a, np.stack([way, side_, up], 1)


def torn(i):
    """What is left when it has snapped: it lies over the kerb and hangs down to the water."""
    a = np.array(leaves(i)[-1])
    s = np.sign(ROPES[i][1] - ROPES[i][0])
    line = [(0, a[1], a[2]), (.40, a[1] - .42, HIGH + .16), (.85, 1.25, HIGH + .06), (1.10, .72, HIGH + .10), (1.24, .40, HIGH + .295), (1.32, .10, HIGH + .30), (1.36, -.08, HIGH + .12), (1.38, -.09, HIGH - .8), (1.36, -.08, 2.4), (1.40, -.09, 1.1 + .25 * i)]
    twisted([(a[0] + s * q[0], *q[1:]) for q in line], frayed=True)
    return a


def weather(corners, n, kind, shade, worn, light):
    x, y, z = corners[..., 0], corners[..., 1], corners[..., 2]
    upright = np.clip(1 - np.abs(n[..., 2]) * 1.4, 0, 1)
    streak = noise3(np.stack([x, y, z * .14], -1), .4) * .6 + noise3(np.stack([x, y, z * .2], -1) + 50, .16) * .5
    drawn = ~np.isin(kind, ['quay_top', 'quay_face'])[:, None]
    wet = np.clip((1.3 - z) / .7, 0, 1)
    shade = np.where(drawn, shade * (1 - .38 * upright * np.clip(streak * 1.6, 0, 1)) * (1 - .5 * wet), shade)
    return shade, np.minimum(worn, .20 + .5 * np.clip(noise3(corners, .3) + .1, 0, 1))


def main_():
    pier()
    ruin()
    edge_things()
    pier_end()
    for x in BOLLARDS:
        bollard(x)
    barrels()
    things()
    plainer(1, hut)
    scaffold(17.2, 16.4, 4, 3, 2)
    scaffold(-19.6, 2.4, 2, 2, 9)
    wreckage()
    shed(-46., 14., 3)
    shed(34., 59., 8)
    for x, *_ in CRANES.values():
        gate(x)
    for i in range(4):
        twisted(leaves(i))
    handed('quay', (0, 0, 0))
    for name, q in CRANES.items():
        at, way = crane(*q)
        drop = at[2] - HIGH - 7.6
        if name != 'crane_jib':
            hook(at, way, drop)
        handed(name, (q[0], MIDDLE, HIGH + PIVOT))
        if name == 'crane_jib':
            hook(at, way, drop)
            handed('crane_hook', at, parent='crane_jib')
    with on_deck(-33.6, 1.75, 200):
        barrel('gun_rust', ((.5, .47, .15, .17), (1.5, .86, .10, .15), (2.6, .30, .11, .16), (3.7, .66, .09, .13), (4.6, .42, .16, .19), (5.5, .15, .08, .12), (5.7, .80, .07, .11)))
    handed('barrel', (-33.6, 1.75, HIGH))
    for i in range(4):
        a, frame = rope(i)
        handed(f'rope_{i + 1}', a, frame)
    for i in range(4):
        handed(f'rope_{i + 1}_torn', torn(i))
    finish(TITLE, 3., .06, weather, 20)
    if 'ship' in ARGUMENTS:                                                   # to see that both fit; never exported
        bpy.ops.import_scene.gltf(filepath=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'runtime', 'assets', 'classic', 'props', 'film_tanker.glb'))
        for thing in bpy.context.selected_objects:
            if thing.parent is None:
                thing.matrix_world = Matrix.Translation((SHIP, 0, 0)) @ Matrix.Rotation(math.pi, 4, 'Z') @ thing.matrix_world
    whole = 'torn' not in ARGUMENTS
    for thing in bpy.data.objects:
        if thing.name.startswith('rope_'):
            thing.hide_render = thing.name.endswith('torn') == whole
    SKIES['low'] = ((1.5, .52, .14), (.70, .32, .20), (.16, .16, .28), .75, (-.42, .14, -.80), (1., .56, .24), 4.6, 0.)
    see = lambda along, high, inland: (inland, high, along)
    photograph(TITLE, {
        'close': (see(-30.5, 6.1, 4.6), see(-42, 6.0, -1.4), 44, HD, 'low'), 'over': (see(-26, 49.5, -6.), see(-26, 0, -6.01), 46, HD, 'day', (0, 0, -1)), 'snap': (see(-33.5, 5.5, 3.6), see(-38, 4.6, 0.), 46, HD, 'low'),
        'roller': (see(-43.5, 9.6, 2.5), see(-47, 7., -1.6), 34, HD, 'day'), 'hook': (see(-35, 13.5, 7.), see(-31.4, 10.8, 2.26), 26, HD, 'day'),
        'drift': (see(-20, 6.3, 6.6), see(-52, 6.9, 4.4), 40, HD, 'low'), 'ropes': (see(-30.2, 5.7, 3.7), see(-37.5, 5.3, 1.0), 42, HD, 'low'), 'drum': (see(-32.0, 5.5, 3.2), see(-34.6, 5.1, 1.4), 40, HD, 'low'),
        'above': (see(-10, 49.5, 1.), see(-10, 0, .99), 46, HD, 'day', (0, 0, -1)), 'aboveruin': (see(26, 49.5, 1.), see(26, 0, .99), 46, HD, 'day', (0, 0, -1)), 'ruin': (see(24, 8.5, -13), see(31, 2.2, 3), 44, HD, 'day'),
        'end': (see(-47, 6.3, 2.6), see(-90, 7.0, 1.), 44, HD, 'low'), 'three': (see(-66, 30, -58), see(-4, 6, 10), 46, HD, 'day'), 'water': (see(-24, 2, -22), see(-8, 9, 6), 50, HD, 'day'),
    })


main_()
