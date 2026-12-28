"""Seats, tables, lamps and small things of the ruined living room, all of our own drawing. Each function gives sculpted
pieces to add to a node and puts the hard parts where it is told."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from setkit import *                                                          # noqa: E402,F403

cloud3 = lambda p, size, seed=0.: ruinkit.noise3(np.asarray(p, np.float32) + seed * 5.13, size)


def plan(p, hx, hy, r):
    """Distance to a rounded rectangle seen from above."""
    q = np.abs(p[:, :2]) - (np.array([hx, hy]) - r)
    return np.hypot(np.maximum(q[:, 0], 0), np.maximum(q[:, 1], 0)) + np.minimum(q.max(1), 0) - r


def cushion(half, puff=.16, corner=.07, edge=.022, seed=0., pipe=.0062, tufts=(), sag=0., torn=None):
    """A box cushion with a cord along its seams; creases run in from its corners."""
    hx, hy, hz = half

    def shape(p):
        u, v = p[:, 0] / hx, p[:, 1] / hy
        dome = np.clip(1 - u * u, 0, 1) * np.clip(1 - v * v, 0, 1)
        pull = np.zeros(len(p), np.float32)
        for tx, ty in tufts:
            r = np.hypot(p[:, 0] - tx, p[:, 1] - ty)
            pull += .030 * np.exp(-(r / .040) ** 2) + .010 * np.exp(-(r / .11) ** 2)
        crease = cloud3(p * (1, 1, .3), .16, seed) * .0045 + cloud3(p * (1, 1, .3), .055, seed + 3) * .0018 * (1.4 - dome)
        t = hz * (1 + puff * dome) - sag * np.exp(-((u / .55) ** 2 + (v / .6) ** 2)) * (p[:, 2] > 0) - pull * (p[:, 2] > 0) + crease
        flat = plan(p, hx, hy, corner) - .006 * np.clip(1 - np.abs(p[:, 2]) / hz, 0, 1) + crease * .5
        a, b = flat + edge, np.abs(p[:, 2]) - t + edge
        d = np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - edge
        if pipe:
            cord = np.hypot(flat + .004, np.abs(p[:, 2]) - (t - .008)) - pipe
            d = blend(d, cord, .004)
        if torn is not None:
            d = np.maximum(d, torn(p))
        return d.astype(np.float32)
    return shape


def slab_(half, edge, seed=0., cloth_=.003):
    hx, hy, hz = half

    def shape(p):
        q = np.abs(p) - (np.array(half) - edge)
        d = np.sqrt((np.maximum(q, 0) ** 2).sum(1)) + np.minimum(q.max(1), 0) - edge
        return (d + cloud3(p, .14, seed) * cloth_).astype(np.float32)
    return shape


def arm_shape(half, roll, seed=0.):
    """An arm: a padded board with a roll along its top that leans outward."""
    hx, hy, hz = half

    def shape(p):
        d = slab_((hx, hy, hz), .030, seed)(p)
        c = np.hypot(p[:, 0] - .012, p[:, 2] - (hz - roll * .35))
        roll_ = np.maximum(c - roll - .003 * np.cos(p[:, 1] * 40) * 0, np.abs(p[:, 1]) - hy - .006)
        q = np.maximum(c - roll + .016, np.abs(p[:, 1]) - hy - .006 + .016)
        roll_ = np.where((c - roll + .016 > 0) & (np.abs(p[:, 1]) - hy + .010 > 0), np.hypot(np.maximum(c - roll + .016, 0), np.maximum(np.abs(p[:, 1]) - hy + .010, 0)) - .016, np.maximum(c - roll, np.abs(p[:, 1]) - hy - .006))
        d = blend(d, roll_.astype(np.float32), .018)
        for s in (-1, 1):                                                     # a cord round the front and the back of the roll
            d = blend(d, (np.hypot(c - roll - .001, p[:, 1] - s * (hy - .004)) - .0060).astype(np.float32), .003)
        return (d + cloud3(p * (1, .5, 1), .09, seed + 8) * .0022).astype(np.float32)
    return shape


def spring(at, r=.030, high=.10, turns=5, lean=(0, 0), squash=1.):
    t = np.linspace(0, 1, turns * 12)
    a = t * turns * 2 * np.pi
    k = r * (1 - .30 * np.sin(np.pi * t))
    p = np.c_[k * np.cos(a) + lean[0] * t, k * np.sin(a) + lean[1] * t, t * high * squash]
    tube(p + np.asarray(at, float), .0019, 'steel', 6)


def seat(at, turn, long, cloth_, wood='wood_dark', torn=None, rows=2, seed=1, detail=1.):
    """A sofa or an armchair with loose cushions: the front looks along -Y before it is turned. Gives its sculpted pieces."""
    at, m = np.asarray(at, float), turned(z=turn)
    out = []
    n = lambda k: int(k * detail)

    def add(shape, half, where, count, material, lean=None, step_=.0062, grow=.03):
        h = np.asarray(half) + grow
        t = np.eye(3) if lean is None else lean
        out.append(solid(shape, -h, h, step_, n(count), material, at + m @ np.asarray(where, float), m @ t))
    deep, inner = .84, long - .34
    add(slab_((inner / 2 + .02, deep / 2 - .03, .085), .020, seed), (inner / 2 + .02, deep / 2 - .03, .085), (0, 0, .255), 1500 * rows, cloth_, step_=.0085)
    for s in (-1, 1):
        half = (.085, deep / 2, .235)
        tilt = turned(z=0)
        mirror = np.diag([s, 1., 1.])
        v, f, nn, out_, _ = solid(arm_shape(half, .082, seed + s), -np.array(half) - (.05, .04, .04), np.array(half) + (.05, .04, .09), .0062, n(5200), cloth_)
        if s < 0:
            v, nn, f = v @ mirror, nn @ mirror, f[:, ::-1]
        out.append(((v + (s * (inner / 2 + .095), 0, .405)) @ m.T + at, f, nn @ m.T, out_, cloth_))
    back = turned(x=-12)
    add(slab_((inner / 2 + .03, .075, .30), .045, seed + 5), (inner / 2 + .03, .075, .30), (0, deep / 2 - .085, .53), 2600 * rows, cloth_, back, .0085)
    each = inner / rows
    for k in range(rows):
        x = -inner / 2 + each * (k + .5)
        half = (each / 2 - .006, .315, .070)
        hurt = torn == k
        def gash(p, s=seed + k * 3.):
            r = np.hypot((p[:, 0] - .03) / 1.5, p[:, 1] + .06) + cloud3(p, .06, s) * .030 + cloud3(p, .02, s + 2) * .010
            return (np.minimum(.082 - r, p[:, 2] - .012)).astype(np.float32)
        lean = turned(x=CHANCE.uniform(-2, 1), y=CHANCE.uniform(-1.6, 1.6), z=CHANCE.uniform(-2, 2))
        where = (x, -.090 + CHANCE.uniform(-.012, .008), .408)
        add(cushion(half, .24, .055, .024, seed + k, sag=.020 if not hurt else .012, torn=gash if hurt else None), half, where, 7200, cloth_, lean, .0052)
        if hurt:
            fluff = lambda p, s=seed: (slab_((each / 2 - .03, .28, .056), .03, s)(p) + cloud3(p, .035, s) * .012 + cloud3(p, .012, s + 4) * .005 - .10 * np.maximum(0, .10 - np.hypot(p[:, 0] - .03, p[:, 1] + .06)) * -1).astype(np.float32)
            add(fluff, (each / 2 - .03, .28, .056), where, 5200, 'cloth_white', lean, .0055, .02)
            for q in ((.00, -.07), (.075, -.05), (.03, -.015)):
                with Moved(at + m @ np.array([where[0] + q[0], where[1] + q[1], where[2] + .036]), m):
                    spring((0, 0, 0), .026, .075, 5, tuple(CHANCE.uniform(-.03, .03, 2)), CHANCE.uniform(.6, 1.1))
        half = (each / 2 - .010, .235, .066)
        tufts = [(tx, ty) for tx in (np.array([-1, 0, 1]) * half[0] * .55 if rows < 3 else (-.13, .13)) for ty in (-.085, .085)]
        lean = turned(x=78 + CHANCE.uniform(-2, 2))
        lean = turned(y=CHANCE.uniform(-1.5, 1.5)) @ lean
        where = np.array([x, .195 + CHANCE.uniform(-.01, .01), .690])
        add(cushion(half, .22, .06, .024, seed + 20 + k, tufts=tufts), half, where, 7200, cloth_, lean, .0052)
        for tx, ty in tufts:
            q = where + lean @ np.array([tx, ty, half[2] * (1 + .22 * (1 - (tx / half[0]) ** 2) * (1 - (ty / half[1]) ** 2)) - .036])
            with Moved(at + m @ q, m @ lean):
                turned_shaft((0, 0), [(.0125, .0), (.0135, .003), (.0115, .0075), (.006, .010), (.001, .0105)], 16, cloth_, crease=70)
    with Moved(at, m):
        for sx in (-1, 1):
            for sy in (-1, 1):
                a, b = np.array([sx * (inner / 2 + .04), sy * (deep / 2 - .09), .18]), np.array([sx * (inner / 2 + .085), sy * (deep / 2 - .045), 0.])
                tube([a, a + (b - a) * .5, a + (b - a) * .86], [.024, .019, .0155], wood, 18)
                tube([a + (b - a) * .85, a + (b - a) * .88, b], [.0162, .0168, .0130], 'brass', 18)
        box((0, -deep / 2 + .035, .176), (inner / 2 + .03, .014, .022), wood, chamfer=.005)
    return out


def side_table(at, turn=0.):
    """A round-cornered table with a shelf, on thin splayed legs."""
    with Moved(at, turned(z=turn)):
        for z, w, d in ((.56, .50, .40), (.24, .38, .29)):
            loft([np.c_[rounded(w - 2 * i, d - 2 * i, .07 - i * .5, 7), np.full(32, z + h)] for i, h in ((.012, -.012), (.003, -.009), (0, -.004), (0, .004), (.002, .0085), (.006, .010))], 'wood_red' if z > .5 else 'wood', True, True, crease=34)
        tube(np.c_[rounded(.503, .403, .071, 7), np.full(32, .56)], .0032, 'brass', 7, closed=True)
        for sx in (-1, 1):
            for sy in (-1, 1):
                a, b = np.array([sx * .185, sy * .135, .55]), np.array([sx * .235, sy * .18, 0.])
                tube([a, (a + b) / 2, a + (b - a) * .93], [.0155, .0135, .0105], 'wood_dark', 16)
                tube([a + (b - a) * .92, b], [.0115, .0095], 'brass', 16)


def table_lamp(at, tilt=9.):
    """A ceramic foot shaped like a drop, a brass neck, a pleated shade that sits askew and has a hole burnt in it."""
    with Moved(at):
        turned_shaft((0, 0), [(.060, 0), (.066, .004), (.066, .012), (.060, .016), (.056, .020), (.072, .040), (.088, .070), (.094, .100), (.090, .130), (.076, .160), (.054, .188), (.036, .208), (.027, .222), (.024, .236), (.027, .242), (.020, .247)], 40, 'ad_sky', crease=50)
        for z in (.058, .148):
            r = np.interp(z, [.040, .070, .100, .130, .160], [.072, .088, .094, .090, .076])
            tube(np.c_[polygon(40, r + .0006), np.full(40, z)], .0022, 'brass', 6, closed=True)
        turned_shaft((0, 0), [(.012, .245), (.012, .290), (.017, .292), (.017, .325), (.013, .330)], 20, 'brass', crease=30)
    with Moved(np.asarray(at) + (0, 0, .33), turned(y=tilt, x=-5)):
        n, rows_ = 120, 30
        a = 2 * np.pi * np.arange(n) / n
        fold = 1 + .013 * np.where(np.arange(n) % 2, 1, -1)
        p = []
        for i in range(rows_):
            t = i / (rows_ - 1)
            r = (.150 * (1 - t) + .085 * t) * (1 + .03 * math.sin(math.pi * t) * -1)
            p.append(np.c_[np.cos(a) * r * fold, np.sin(a) * r * fold, np.full(n, -.045 + .215 * t)])
        p = np.array(p)
        hole = np.hypot(p[..., 0] + .09, p[..., 2] - .05) * (p[..., 1] < 0) + 9 * (p[..., 1] >= 0) + .018 * ruinkit.noise3(p, .03)
        faces, q = [], p.reshape(-1, 3)
        for i in range(rows_ - 1):
            for k in range(n):
                m = (k + 1) % n
                if min(hole[i, k], hole[i, m], hole[i + 1, k], hole[i + 1, m]) > .034:
                    faces.append((i * n + k, i * n + m, (i + 1) * n + m, (i + 1) * n + k))
        put(q, faces, 'cloth_white', crease=25)
        put(q - np.c_[q[:, :2] * .012, np.zeros(len(q))], [f[::-1] for f in faces], 'cloth_white', crease=25)
        for r, z in ((.1505, -.045), (.0855, .170)):
            tube(np.c_[polygon(60, r), np.full(60, z)], .0040, 'cloth_brown', 7, closed=True)
        for k in range(3):
            c = polygon(3, .084)[k]
            tube([(0, 0, .155), (c[0], c[1], .166)], .0016, 'steel', 6)


def ceiling_lamp(at, cord=.42, tilt=14.):
    """An enamel shade on a cord, with what is left of its bulb."""
    x, y, z = at
    path = np.array([(x, y, z), (x + .008, y, z - cord * .4), (x - .006, y + .006, z - cord * .8), (x, y, z - cord)])
    tube(curve(path, .05), .0042, 'rubber', 9)
    turned_shaft((x, y), [(.05, z + .002), (.05, z - .012), (.034, z - .030), (.008, z - .036)][::-1], 28, 'porcelain', start=True, crease=40)
    with Moved((x, y, z - cord), turned(x=tilt, y=6)):
        turned_shaft((0, 0), [(.016, -.075), (.024, -.073), (.026, -.020), (.020, .0), (.008, .006)], 24, 'ad_black', crease=35)
        prof = [(.030, -.028), (.060, -.036), (.110, -.066), (.150, -.108), (.172, -.150), (.177, -.158), (.177, -.163), (.170, -.160), (.146, -.108), (.106, -.069), (.058, -.040), (.030, -.032)]
        loft([np.c_[polygon(56, r), np.full(56, h)] for r, h in prof], 'paint_green', False, False, crease=50)
        turned_shaft((0, 0), [(.0125, -.100), (.0130, -.074)], 16, 'brass')


def low_table(at, turn, tilt):
    """A long oval table that lies on its side, two legs in the air."""
    with Moved(at, turned(z=turn) @ turned(x=tilt)):
        n = 72
        a = 2 * np.pi * np.arange(n) / n
        e = .62
        o = np.c_[np.sign(np.cos(a)) * np.abs(np.cos(a)) ** e * .52, np.sign(np.sin(a)) * np.abs(np.sin(a)) ** e * .24]
        loft([np.c_[o * (1 - i / .24), np.full(n, h)] for i, h in ((.010, -.014), (.002, -.010), (0, -.004), (0, .003), (.003, .008), (.008, .010))], 'wood_orange', True, True, crease=34)
        for sx in (-1, 1):
            for sy in (-1, 1):
                b, c = np.array([sx * .34, sy * .13, -.010]), np.array([sx * .42, sy * .19, -.40])
                if (sx, sy) == (1, 1):
                    c = b + (c - b) * .30
                tube([b, (b + c) / 2, c], [.0165, .0140, .0108], 'wood_dark', 16)


def sideboard(at, turn=0.):
    """A long low cupboard whose sliding door has jumped out."""
    with Moved(at, turned(z=turn)):
        w, d, z0, z1 = 1.36, .40, .20, .74
        for z in (z0 + .010, z1 - .012):
            box((0, 0, z), (w / 2, d / 2, .012), 'wood_red', chamfer=.004)
        for x in (-w / 2 + .010, w / 2 - .010, .0, .36):
            box((x, .005, (z0 + z1) / 2), (.010, d / 2 - .008, (z1 - z0) / 2 - .018), 'wood_red', chamfer=.003)
        box((0, d / 2 - .008, (z0 + z1) / 2), (w / 2 - .012, .004, (z1 - z0) / 2 - .02), 'wood_dark', chamfer=.001)
        box((-.50, -d / 2 + .030, (z0 + z1) / 2), (.165, .008, (z1 - z0) / 2 - .024), 'ad_cream', chamfer=.003)
        turned_ball_((-.385, -d / 2 + .021, .47))
        for k in range(3):
            z = z0 + .10 + k * .165
            out = (.0, .055, .17)[k]
            box((.52, -d / 2 + .018 - out, z), (.148, .009, .074), 'wood_orange', chamfer=.004)
            box((.52, -out, z - .02), (.140, d / 2 - .03, .045), 'wood', chamfer=.003)
            for s in (-1, 1):
                turned_ball_((.52 + s * .06, -d / 2 + .004 - out, z))
        for x, z, m in ((-.15, .33, 'cloth_red'), (-.12, .36, 'ad_blue'), (-.09, .345, 'paint_green'), (-.055, .355, 'ad_yellow'), (-.02, .33, 'leather')):
            box((x, .02, z), (.013, .085, z - .212), m, chamfer=.003)
        box((.18, .02, z0 + .24), (.17, d / 2 - .03, .006), 'wood', chamfer=.002)
        for sx in (-1, 1):
            for sy in (-1, 1):
                a, b = np.array([sx * (w / 2 - .12), sy * .12, z0]), np.array([sx * (w / 2 - .06), sy * .165, 0.])
                tube([a, (a + b) / 2, a + (b - a) * .85], [.019, .0165, .0135], 'wood_dark', 16)
                tube([a + (b - a) * .84, b], [.0145, .0110], 'brass', 16)
    with Moved(np.asarray(at) + turned(z=turn) @ np.array([-.20, -.34, .245]), turned(z=turn) @ turned(x=-24, y=9)):
        box((0, 0, 0), (.165, .008, .246), 'ad_cream', chamfer=.003)
        turned_ball_((.115, -.012, 0))


def turned_ball_(at, r=.0085):
    with Moved(at, turned(x=90)):
        turned_shaft((0, 0), [(.004, 0), (.004, .006), (r, .010), (r * 1.05, .014), (r * .8, .019), (.001, .021)], 14, 'brass', crease=50)


def frame_(at, wide, high, image, normal_turn, wood='wood_dark', glass=True, broken=False):
    """A picture in a moulded frame, drawn upright in the plane x, z with its face to -Y; the turn sets it on its wall."""
    with Moved(at, normal_turn):
        with On((0, 0, 0)):
            prof = ((0, 0), (0, .012), (.004, .018), (.012, .020), (.020, .015), (.026, .013), (.030, .008))
            corner_ = lambda i: np.array([(-wide / 2 + i, -high / 2 + i), (wide / 2 - i, -high / 2 + i), (wide / 2 - i, high / 2 - i), (-wide / 2 + i, high / 2 - i)])
            skin([np.c_[corner_(i), np.full(4, z)] for i, z in prof], wood, toward=(0, 0, 5), crease=20)
            q = corner_(.028)
            put_uv(np.c_[q, np.full(4, .0085)], [(0, 1, 2, 3)], image, [(0, 0), (1, 0), (1, 1), (0, 1)])
            box((0, 0, -.003), (wide / 2 - .002, high / 2 - .002, .003), 'card', chamfer=.001)


def book(at, half, material, turn=None, lying=True):
    with Moved(at, turn):
        x, y, z = half
        for s in (-1, 1):
            box((0, 0, s * (z - .0016)), (x, y, .0016), material, chamfer=.0006)
        box((-x + .0016, 0, 0), (.0018, y, z), material, chamfer=.0006)
        box((.001, 0, 0), (x - .005, y - .004, z - .0032), 'ad_cream', chamfer=.0004)


def cup(at, turn=None, material='porcelain'):
    with Moved(at, turn):
        loft([np.c_[polygon(32, r), np.full(32, z)] for r, z in ((.020, 0), (.024, .002), (.034, .022), (.038, .050), (.040, .066), (.0385, .067), (.0365, .050), (.032, .022), (.020, .005))], material, True, True, crease=50)
        a = np.linspace(-1.9, 1.9, 14)
        tube(np.c_[.036 + .021 * np.cos(a), np.zeros(14), .036 + .021 * np.sin(a)], .0036, material, 9)


def rocket(at, turn=None):
    """A tin toy rocket."""
    with Moved(at, turn):
        turned_shaft((0, 0), [(.010, .012), (.018, .016), (.027, .050), (.033, .100), (.032, .150), (.024, .200), (.012, .240), (.004, .262), (.001, .268)], 32, 'paint_red', start=True, crease=50)
        for z in (.066, .172):
            r = np.interp(z, [.050, .100, .150, .200], [.027, .033, .032, .024])
            turned_shaft((0, 0), [(r + .0006, z), (r + .0010, z + .004), (r * .985 + .0008, z + .014)], 32, 'ad_cream', end=False)
        for k in range(3):
            with Moved((0, 0, 0), turned(z=120 * k)):
                plate([np.array([(.018, .085), (.050, .030), (.056, .0), (.046, .0), (.022, .026)])], -.0016, .0016, 'ad_yellow')
        with Moved((0, -.030, .128), turned(x=90)):
            turned_shaft((0, 0), [(.012, 0), (.012, .003), (.009, .005), (.001, .005)], 20, 'brass')


if __name__ == '__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    LARGE[0] = 2.2
    a = seat((-1.3, 0, 0), 20, 1.95, 'cloth_blue', torn=1)
    b = seat((.75, -.1, 0), -30, .92, 'cloth_red', rows=1, seed=7, torn=None)
    side_table((2.0, .3, 0))
    table_lamp((2.0, .3, .57))
    low_table((.3, -1.3, .25), 15, 80)
    sideboard((2.3, 1.6, 0))
    ceiling_lamp((1.4, .0, 1.6))
    cup((1.85, .25, .57))
    rocket((1.7, -1.0, 0))
    book((1.4, -1.1, .02), (.07, .10, .015), 'ad_blue')
    keep('things', sculpted=a + b, reach=.4)
    box((0, 0, -.02), (5, 5, .02), 'wood')
    keep('floor', reach=.6)
    finish('furniture')
    hd = (1600, 900)
    shoot('furniture', {'all': ((.6, 1.5, 4.2), (.45, .35, 0), 34, hd), 'sofa': ((-.5, 1.1, 1.9), (-1.2, .42, 0), 36, hd), 'chair': ((1.0, 1.0, 1.9), (.75, .45, .1), 36, hd), 'back': ((1.3, 1.4, -2.2), (.75, .45, .1), 36, hd), 'lamp': ((2.3, .95, .8), (2.0, .6, -.3), 36, hd)},
          [((-1.6, 2.6, 2.2), 220, (1, .86, .7), .15), ((2.6, 2.0, 1.6), 90, (.6, .7, 1.), .3)], power=.5)
