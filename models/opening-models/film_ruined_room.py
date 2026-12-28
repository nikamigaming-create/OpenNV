"""The torn-open living room of the first opening, and the dead city beyond it.

    bash run.sh film_ruined_room.py [final] [renders [views]]

The origin lies on the floor of the room, right under the middle of the television's glass, which looks along -Y (+Z in
the game). The room is on the third floor: the streets lie 11 metres lower.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from room_pictures import *                                                   # noqa: E402,F403
from furniture import *                                                       # noqa: E402,F403
from television import television                                             # noqa: E402
import furniture                                                              # noqa: E402

TITLE = 'film_ruined_room'
bpy.ops.wm.read_factory_settings(use_empty=True)
LARGE[0] = 2.2
LEFT, BACK, HIGH = -3.3, 1.25, 2.85                                          # inner faces of the walls that still stand, and the ceiling
FRONT, RIGHT = -6.4, 3.15                                                     # about where the floor gives out
R = dice(41)
DOTS = 400                                                                    # to a metre, on the walls


# ---------------------------------------------------------------------------------------------------------------------
# Where the room is gone.
# ---------------------------------------------------------------------------------------------------------------------

def floor_left(x, y):
    p = np.stack([np.asarray(x, float), np.asarray(y, float)], -1)
    d = np.minimum(np.minimum(RIGHT - p[..., 0], p[..., 1] - FRONT), np.hypot(p[..., 0] - 3.7, p[..., 1] + 6.0) - 2.25)
    return d + .30 * rough(p, 1.6, 3, 2.) + .10 * rough(p, .35, 2, 5.) + .30 * np.clip(1 - (p[..., 1] - FRONT) / 1.6, 0, 1) * (rough(p * (1, .3), .8, 2, 6.) - .2)


BACK_TOP = np.array([(-3.4, 4.35), (-3.0, 4.15), (-2.55, 3.35), (-1.9, 3.0), (-1.45, 2.65), (-1.15, 2.05), (-.8, 1.50), (-.2, 1.12), (.6, .74), (1.4, .46), (2.2, .30), (2.8, .42), (3.15, .95), (3.4, 1.35), (3.6, 1.2)])
LEFT_TOP = np.array([(-6.9, .10), (-6.45, .32), (-6.0, .75), (-5.5, 1.0), (-5.1, 1.75), (-4.7, 2.1), (-4.3, 2.75), (-3.7, 3.05), (-2.9, 3.3), (-1.8, 3.55), (-.6, 4.0), (.4, 4.3), (1.5, 4.45)])


def wall_left_(table, shift):
    """How far a place on a wall lies under the line where it broke."""
    slope = np.gradient(table[:, 1], table[:, 0])

    def field_(p):
        u = p[..., 0] + shift
        top, k = np.interp(u, table[:, 0], table[:, 1]), np.interp(u, table[:, 0], slope)
        return (top - p[..., 1]) / np.sqrt(1 + np.minimum(np.abs(k), 2.5) ** 2) + .16 * rough(p + shift, .8, 3, 3. + shift) + .05 * rough(p, .17, 2, 9.)
    return field_


def ceiling_left(x, y):
    p = np.stack([np.asarray(x, float), np.asarray(y, float)], -1)
    return 2.35 - np.hypot(p[..., 0] - LEFT, (p[..., 1] - BACK) * .60) + .34 * rough(p, 1.1, 3, 14.) + .09 * rough(p, .25, 2, 15.)


# ---------------------------------------------------------------------------------------------------------------------
# Walls.
# ---------------------------------------------------------------------------------------------------------------------

BRICKS = [brick_shape(100 + i) for i in range(8)]
HALVES = [brick_shape(200 + i, True) for i in range(8)]


def lay(shape, at, turn=None, material='brick', soil=1.):
    p, f = shape
    STONES['GRIME'] = soil
    put_uv((p if turn is None else p @ np.asarray(turn).T) + np.asarray(at, float), f, material, None, 22)
    STONES['GRIME'] = 1.


def rect_out(hole):
    """Distance from a rectangle x0, x1, y0, y1, negative inside it."""
    x0, x1, y0, y1 = hole
    return lambda p: np.maximum(np.maximum(x0 - p[..., 0], p[..., 0] - x1), np.maximum(y0 - p[..., 1], p[..., 1] - y1))


def wall(name, long, table, shift, seed, hole=None, frames=(), burnt=None):
    """One wall, drawn flat: u along it, v up, w out of it into the room. Bricks, mortar, plaster with paper on it."""
    stands = wall_left_(table, shift)
    away = rect_out(hole) if hole else (lambda p: np.full(p.shape[:-1], 9.))
    top, past = 4.6, .25 if name == 'paper_left' else 0.
    wall_field = lambda p: np.minimum(stands(p), away(p))
    fallen = lambda p: .62 - cloud(p[..., 0], p[..., 1], .95, 4, seed + 60) - .10 * np.clip(1.2 - stands(p), 0, 1.2)
    plastered = lambda p: np.minimum(np.minimum(stands(p) - .06 - .16 * np.clip(rough(p, .45, 3, seed + 1.), 0, 1), fallen(p) * 1.9 + .07 * rough(p, .12, 3, seed + 2., .75)), away(p) + .01)
    # what holds the bricks together
    cutout([fewer(q, .02) for q in contours(lambda p: wall_field(p) - .035, 0, long + past, -.3, top, .07, .02)], -.245, -.0300, 'stone_dark', .5, seed=seed)
    for j in range(int((top + .3) / .0745)):
        v = -.3 + (j + .5) * .0745
        for i in range(int((long + past) / .235) + 2):
            u = (i + (.5 if j % 2 else 0)) * .235
            c = np.array([u, v])
            d = float(wall_field(c))
            if d < -.030 or not -.05 < u < long + past - .05:
                continue
            open_ = float(plastered(c)) < .17
            for w, front in ((-.076, True), (-.188, False)):
                near = d < .30
                if not near and not (front and open_):
                    continue
                if d < .035 and R.random() < .28:
                    continue
                shape = HALVES[R.integers(8)] if d < .05 and R.random() < .5 else BRICKS[R.integers(8)]
                loose = np.clip(1 - d / .10, 0, 1)
                lay(shape, (u + R.normal(0, .0018), v + R.normal(0, .0012), w + R.normal(0, .0022) + loose * R.uniform(-.012, .012)), turned(*(R.normal(0, .5 + 3. * loose, 2)), R.normal(0, .4 + 3 * loose)) @ np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]), soil=R.uniform(.72, 1.))
    # plaster, and the paper on it
    paper_top = HIGH + .02
    here = lambda q: q / (long, paper_top)
    loops = [fewer(q, .004) for q in contours(plastered, 0, long, 0, paper_top, .030, .004)]
    cutout(loops, -.030, 0, name, .22, 'stone_pale', here, seed=seed + 1, crease=25)
    loops = [fewer(q, .008) for q in contours(plastered, 0, long, 3.12, top, .05, .01)]
    if loops:
        cutout(loops, -.030, 0, 'ad_sky', .3, 'stone_pale', seed=seed + 2)
    bare = lambda x, y: plastered(np.stack([x, y], -1)) - .07 - .10 * cloud(x, y, .4, 3, seed + 21) + .02
    patches = lambda x, y: np.minimum(bare(x, y), (.66 - cloud(x, y, .7, 4, seed + 30)) * .9)
    near_wound = burnt or (lambda x, y: np.clip(.62 - stands(np.stack([x, y], -1)) * .45, 0, 1))
    if 'plain' in ARGUMENTS:
        PAINTED[name] = dict(colour=picture(name, np.ones((8, 8, 3)) * rgb('b0a588')))
        return stands, plastered
    old = remembered(name, name + '_relief')
    if not old:
        colour, height = aged_wall(long, paper_top, DOTS, seed, patches, near_wound, frames)
        old = picture(name, colour, quality=86), picture(name + '_relief', relief(height, 1 / DOTS)[::2, ::2], False, 80)
    PAINTED[name] = dict(colour=old[0], normal=old[1], rough=.95)
    # strips that have let go and hang forward
    edge = [q for q in contours(lambda p: patches(p[..., 0], p[..., 1]), .1, long - .1, .3, paper_top - .1, .05, .03)]
    spots = np.concatenate(edge) if edge else np.zeros((0, 2))
    spots = spots[(spots[:, 0] > .15) & (spots[:, 0] < long - .15) & (spots[:, 1] > .55) & (spots[:, 1] < 2.6)]
    placed = []
    for q in spots[R.permutation(len(spots))]:
        if len(placed) == 9:
            break
        below = q - (0, .10)
        if patches(np.array([below[0]]), np.array([below[1]]))[0] < .035 or any(abs(q[0] - o[0]) < .30 and abs(q[1] - o[1]) < .5 for o in placed) or (hole and float(away(q)) < .15):
            continue
        placed.append(q)
        curl(q - (0, .03), R.uniform(.07, .17), R.uniform(.16, .42), math.radians(R.uniform(150, 265)), here, name)
    return stands, plastered


def curl(at, wide, long, bend_, here, name):
    """Paper that came off from above and bends over: held at its foot, its white back to the room."""
    n, m = 18, 7
    s = np.linspace(0, 1, n)
    angle = bend_ * s ** 1.25
    up, out = np.r_[0, np.cumsum(np.cos((angle[1:] + angle[:-1]) / 2))] * long / (n - 1), np.r_[0, np.cumsum(np.sin((angle[1:] + angle[:-1]) / 2))] * long / (n - 1)
    half = wide / 2 * (1 - .35 * s ** 2) * (1 + .10 * np.sin(s * 17 + at[0] * 9))
    skew = .10 * R.normal() * s * long
    p, uv = [], []
    for i in range(n):
        for k in range(m):
            t = k / (m - 1) * 2 - 1
            x = at[0] + half[i] * t * (1 + (.10 * R.normal() if i == n - 1 else 0)) + skew[i]
            p.append((x, at[1] + up[i], .0016 + out[i] + .012 * s[i] * t * t))
            uv.append((x, at[1] + long * s[i]))
    p = np.array(p)
    f = [(i * m + k, i * m + k + 1, (i + 1) * m + k + 1, (i + 1) * m + k) for i in range(n - 1) for k in range(m - 1)]
    put_uv(p, f, name, here(np.array(uv)), 80)
    put_uv(p + (0, 0, -.0006), [q[::-1] for q in f], 'ad_cream', None, 80)


def on_back():
    return On((LEFT, BACK, 0), (1, 0, 0), (0, 0, 1))


def on_left():
    return On((LEFT, -7.0, 0), (0, 1, 0), (0, 0, 1))


WINDOW = (.72, 1.68, .84, 2.20)


def walls():
    with on_back():
        held, _ = wall('paper_back', 6.9, BACK_TOP, LEFT, 3, WINDOW, ((2.05, 1.55, .13, .17),))
        trim(held, 6.8, rect_out(WINDOW))
        window()
    with on_left():
        held, _ = wall('paper_left', 8.25, LEFT_TOP, -7.0, 11, None, ((4.55, 1.72, .33, .25), (5.75, 1.62, .22, .28)))
        trim(held, 8.25, None)


def trim(held, long, away):
    """Skirting along the floor and a moulding under what is left of the ceiling."""
    skirting = ((0, 0), (0, .016), (.105, .016), (.112, .0225), (.120, .0225), (.128, .016), (.140, .012), (.146, .004), (.146, 0))
    u = 0.
    while u < long:
        size = min(R.uniform(1.1, 2.4), long - u)
        if min(float(held(np.array([a, .1]))) for a in (u, u + size)) > .18 and size > .2:
            off = R.random() < .22
            with Moved((u, 0, .012 if off else 0), turned(y=R.uniform(-1.6, 1.6)) if off else None):
                loft([[(a, v, w + .001) for v, w in skirting] for a in np.linspace(.002, size - .002, 4)], 'ad_cream', crease=25)
        u += size
    cove = ((-.115, 0), (-.110, .010), (-.095, .014), (-.060, .026), (-.030, .052), (-.014, .080), (-.008, .096), (0, .100), (0, 0))
    u = 0.
    while u < long:
        size = min(R.uniform(1.2, 2.2), long - u)
        x = (u, u + size)
        sound = [float(ceiling_left(*(np.array([LEFT + a, BACK - .1]) if away is not None else np.array([LEFT + .1, -7. + a])))) for a in x]
        if min(sound) > .12:
            loft([[(a, HIGH + v, w + .001) for v, w in cove] for a in np.linspace(u + .002, u + size - .002, 4)], 'ad_cream', crease=25)
        u += size


def window():
    """A sash window whose panes are gone but for some teeth of glass, with a blind cord, a rod and two curtains."""
    x0, x1, y0, y1 = WINDOW
    cx, w = (x0 + x1) / 2, x1 - x0
    for x in (x0, x1):                                                        # the lining of the opening
        box((x + (.010 if x == x0 else -.010), (y0 + y1) / 2, -.125), (.012, (y1 - y0) / 2, .130), 'ad_white', chamfer=.003)
    box((cx, y1 - .010, -.125), (w / 2, .012, .130), 'ad_white', chamfer=.003)
    box((cx, y0 + .006, -.110), (w / 2 + .02, .016, .165), 'ad_white', chamfer=.006)
    case_ = ((0, 0), (0, .014), (.006, .021), (.060, .025), (.072, .032), (.086, .032), (.092, .024), (.092, 0))
    for s, x in ((-1, x0), (1, x1)):
        loft([[(x + s * a, y, b) for a, b in case_] for y in (y0 - .02, y1 + .02)], 'ad_white', crease=25)
    loft([[(x, y1 + .012 + a * 1.1, b * 1.15) for a, b in case_] for x in (x0 - .11, x1 + .11)], 'ad_white', crease=25)
    box((cx, y0 - .075, .010), (w / 2 + .09, .040, .010), 'ad_white', chamfer=.004)
    middle = (y0 + y1) / 2
    def sash(low, high, z, tilt=0.):
        with Moved((cx, (low + high) / 2, z), turned(z=tilt)):
            h, ww = (high - low) / 2, w / 2 - .024
            for s in (-1, 1):
                box((s * (ww - .021), 0, 0), (.021, h, .018), 'ad_white', chamfer=.005)
                box((0, s * (h - .023), 0), (ww - .04, .023, .0178), 'ad_white', chamfer=.005)
            box((0, 0, 0), (.0095, h - .04, .012), 'ad_white', chamfer=.004)
            for sx in (-1, 1):                                                # teeth of glass
                a0, a1 = sorted((sx * .0095, sx * (ww - .042)))
                for _ in range(6):
                    side_ = R.integers(4)
                    t, size, big = R.uniform(.05, .95), R.uniform(.03, .10), R.uniform(.05, .17)
                    if side_ < 2:
                        y, s = ((-h + .044), 1) if side_ == 0 else ((h - .044), -1)
                        x = a0 + (a1 - a0) * t
                        q = np.array([(np.clip(x - size, a0, a1), y), (np.clip(x + size, a0, a1), y), (x + R.uniform(-.03, .03), y + s * big)])
                    else:
                        x, s = (a0, 1) if side_ == 2 else (a1, -1)
                        y = -h + .06 + (2 * h - .12) * t
                        q = np.array([(x, y - size), (x + s * big * .8, y + R.uniform(-.04, .04)), (x, y + size)])
                    q[:, 0], q[:, 1] = np.clip(q[:, 0], a0, a1), np.clip(q[:, 1], -h + .044, h - .044)
                    put_uv(np.r_[np.c_[q, np.full(3, .0015)], np.c_[q, np.full(3, -.0015)]], [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], 'glass_pane', None, 15)
    sash(middle - .02, y1 - .02, -.150)
    sash(y0 + .02, middle + .025, -.105, 1.2)
    # the rod has lost one of its holders
    a, b = np.array([x0 - .22, y1 + .17, .085]), np.array([x1 + .20, y1 + .03, .10])
    tube([a, (a + b) / 2, b], .0085, 'brass', 14)
    for q in (a, b):
        with Moved(q):
            turned_ball_((0, 0, 0), .014)
    box((a[0] + .05, a[1], .042), (.008, .014, .044), 'brass', chamfer=.003)
    curtain(a[0] + .06, a[0] + .46, lambda x: np.interp(x, (a[0], b[0]), (a[1], b[1])) - .008, .42, 1.95, 'cloth_yellow', 21)
    curtain(b[0] - .33, b[0] - .05, lambda x: np.interp(x, (a[0], b[0]), (a[1], b[1])) - .008, 1.05, 1.2, 'cloth_yellow', 33)


def curtain(x0, x1, top, low, full, material, seed):
    """Gathered cloth: deep folds that open downward, a hem torn off and holes burnt into it."""
    nx, ny = 72, 32
    folds = 7 * (x1 - x0) / .4
    t, s = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, ny), indexing='ij')
    x = x0 + (x1 - x0) * t + .035 * (s ** 1.3) * np.sin(t * 5 + seed) - .06 * s * (t - .5)
    y = top(x0 + (x1 - x0) * t) * (1 - s) + low * s
    q = np.stack([t * 3, s * .7, t * 0 + seed], -1)
    z = .088 + (.020 + .016 * s) * np.sin(2 * np.pi * (folds * t + .16 * ruinkit.noise3(q * 1.3, .5) * (1 + 2 * s))) + .010 * ruinkit.noise3(q * 3, .5) + .03 * s
    p = np.stack([x, y, z], -1).reshape(-1, 3)
    gone = s - .90 + .10 * ruinkit.noise3(np.stack([t * 4, s * .5, t * 0 + seed], -1), .5) + .05 * ruinkit.noise3(np.stack([t * 17, s * 2, t * 0 + seed], -1), .5)
    gone = np.maximum(gone, .055 - np.hypot((t - .62) * .55, s - .56) + .05 * ruinkit.noise3(np.stack([t * 4, s * 4, t * 0 + seed], -1), .5))
    f = [(i * ny + j, (i + 1) * ny + j, (i + 1) * ny + j + 1, i * ny + j + 1) for i in range(nx - 1) for j in range(ny - 1) if gone[i:i + 2, j:j + 2].max() < 0]
    put_uv(p, [q_[::-1] for q_ in f], material, None, 80)
    put_uv(p - (0, 0, .0008), f, material, None, 80)


# ---------------------------------------------------------------------------------------------------------------------
# The floor and what carries it, the ceiling.
# ---------------------------------------------------------------------------------------------------------------------

BOARDS = []                                                                   # x0, x1, y, tone


def snapped(x, side, deep, wide, count=6):
    """Where the splinters of a broken end stand out."""
    return x + side * (R.uniform(-1, .25, count) * deep * R.uniform(.5, 1.2) + np.linspace(0, R.normal(0, deep * .4), count))


def board(x0, x1, y, wide, thick, ends, material, top=0., uv=None, droop=0.):
    n = 6
    v = np.linspace(-wide / 2, wide / 2, n)
    left = snapped(x0, -1, .10, wide, n) if ends[0] else np.full(n, x0)
    right = snapped(x1, 1, .10, wide, n) if ends[1] else np.full(n, x1)
    cut = .0016
    low = np.array([0, .3, .3, .3, .3, 0]) * 0
    up = np.array([-cut, 0, 0, 0, 0, -cut])
    vv = v.copy()
    vv[1], vv[-2] = v[0] + cut, v[-1] - cut
    if ends[0] or ends[1]:
        vv[2], vv[3] = v[0] + wide * R.uniform(.25, .42), v[0] + wide * R.uniform(.55, .8)
    mid = np.linspace(0, 1, 4 if droop else 2)
    points = []
    for t in mid:
        x = left + (right - left) * t
        dip = droop * t ** 2 if ends[1] else 0.
        points += list(np.c_[x, y + vv, top + up - dip])
        points += list(np.c_[x - (ends[0] and t == 0) * R.uniform(-.02, .03, n) + (ends[1] and t == 1) * R.uniform(-.03, .02, n), y + vv, np.full(n, top - thick - dip)])
    points = np.array(points)
    faces, m = [], 2 * n
    for i in range(len(mid) - 1):
        a, b = i * m, (i + 1) * m
        for k in range(n - 1):
            faces.append((a + k, b + k, b + k + 1, a + k + 1))
            faces.append((a + n + k + 1, b + n + k + 1, b + n + k, a + n + k))
        faces += [(a + n, b + n, b, a), (a + n - 1, b + n - 1, b + 2 * n - 1, a + 2 * n - 1)]
    z = (len(mid) - 1) * m
    for k in range(n - 1):
        faces += [(k, k + 1, n + k + 1, n + k), (z + k + 1, z + k, z + n + k, z + n + k + 1)]
    put_uv(points, faces, material, None if uv is None else uv(points), 30)


SPAN = (LEFT, RIGHT + .8, FRONT - .8, BACK + .02)                              # what the picture of the floor covers


def floor():
    wide = .088
    where = lambda p: (p[:, :2] - (SPAN[0], SPAN[2])) / (SPAN[1] - SPAN[0], SPAN[3] - SPAN[2])
    rows = int((BACK - (FRONT - .7)) / wide)
    for r in range(rows):
        y = BACK - (r + .5) * wide
        x = np.arange(LEFT, RIGHT + .8, .02)
        sound = floor_left(x, np.full(len(x), y)) + R.normal(0, .07) > 0
        runs = np.flatnonzero(np.diff(np.r_[False, sound, False].astype(int))).reshape(-1, 2)
        for a, b in runs:
            xa, xb = x[a], x[b - 1]
            if xb - xa < .15:
                continue
            open_a, open_b = a > 0, True
            if open_b and R.random() < .16:
                xb += R.uniform(.08, .30)
            cuts = [xa]
            while xb - cuts[-1] > 2.6:
                cuts.append(cuts[-1] + R.uniform(.9, 2.3))
            cuts.append(xb)
            for i, (c0, c1) in enumerate(zip(cuts[:-1], cuts[1:])):
                last = i == len(cuts) - 2
                tone = R.uniform(0, 1)
                BOARDS.append((c0, c1, y, tone))
                board(c0 + .0006, c1 - .0006, y, wide - .0012, .021, (open_a and i == 0, last and open_b), 'floor', R.normal(0, .0005), where, droop=R.uniform(.0, .05) if last and R.random() < .3 else 0.)
    # what carries them runs from the street to the back
    for i, x in enumerate(np.arange(LEFT + .14, RIGHT + .3, .42)):
        ys = np.arange(FRONT - 1.4, BACK, .03)
        sound = floor_left(np.full(len(ys), x), ys) + R.uniform(.15, .75)
        on = np.flatnonzero(sound > 0)
        if not len(on):
            continue
        y0 = ys[on[0]]
        with Moved((x, 0, -.021 - .115), turned(z=90)):
            timber(y0, BACK + .1, .024, .115, i)
    # laths and plaster of the ceiling below
    under = lambda p: floor_left(p[..., 0], p[..., 1]) - .20 + .12 * rough(p, .3, 2, 31.)
    cutout([fewer(q, .012) for q in contours(under, LEFT, RIGHT + .5, FRONT - .5, BACK, .07, .05)], -.275, -.257, 'stone_pale', .7, seed=9)
    for y in np.arange(FRONT - .4, BACK - 4.2, .052):
        x = np.arange(LEFT, RIGHT + .4, .03)
        d = floor_left(x, np.full(len(x), y))
        on = x[(d > .05 + R.uniform(-.22, .15)) & (d < .5)]
        if len(on) > 6:
            for part in np.split(on, np.flatnonzero(np.diff(on) > .04) + 1):
                if len(part) > 6:
                    board(part[0], part[-1], y, .034, .006, (True, True), 'wood', -.250)


def timber(x0, x1, half, deep, seed):
    """A joist along x, broken off at its first end: long splinters."""
    n = 9
    v = np.linspace(-deep, deep, n)
    push = np.abs(rough(np.c_[v * 7, np.full(n, seed * 3.)], .5, 2, seed)) * .28 + R.uniform(0, .10, n)
    points = []
    for s in (-1, 1):
        points += [(x0 + push[k] + s * .012, s * half, v[k]) for k in range(n)]
    points += [(x1, s * half, v[k]) for s in (-1, 1) for k in (0, n - 1)]
    f = [(k, k + 1, n + k + 1, n + k) for k in range(n - 1)]
    e = 2 * n
    f += [tuple([*range(n)][::-1]) + (e, e + 1), tuple(range(n, 2 * n)) + (e + 3, e + 2), (0, n, e + 2, e), (n - 1, e + 1, e + 3, 2 * n - 1), (e, e + 2, e + 3, e + 1)]
    put(np.array(points), f, 'wood', away=((x0 + x1) / 2, 0, 0), crease=25)


def floor_picture():
    old = remembered('floor', 'floor_relief')
    if old:
        PAINTED['floor'] = dict(colour=old[0], normal=old[1], rough=.82)
        return
    w, h, dots = SPAN[1] - SPAN[0], SPAN[3] - SPAN[2], 440
    x, y = field(w, h, dots)
    X, Y = x + SPAN[0], y + SPAN[2]
    colour = np.ones((*x.shape, 3)) * rgb('3a2c20')
    offset = np.zeros(x.shape, np.float32)
    tone_ = np.zeros(x.shape, np.float32)
    for x0, x1, yy, tone in BOARDS:
        top, low = int((SPAN[3] - yy - .044) * dots), int((SPAN[3] - yy + .044) * dots)
        a, b = int((x0 - .15 - SPAN[0]) * dots) if x0 > LEFT + .3 else int((x0 - SPAN[0]) * dots), int((x1 + .15 - SPAN[0]) * dots)
        rows, cols = slice(max(0, top), max(0, low)), slice(max(0, a), max(0, b))
        here_ = (X[rows, cols] > x0) | (offset[rows, cols] == 0)
        offset[rows, cols] = np.where(here_, 1 + tone * 90, offset[rows, cols])
        tone_[rows, cols] = np.where(here_, tone, tone_[rows, cols])
    grain = cloud(x * .55 + offset * 3.1, y + offset * 1.7, .030, 4, 71)
    rings = .5 + .5 * np.sin((cloud(x * .22 + offset, y + offset * 1.3, .055, 3, 72) * 9 + y * 60) * 2 * np.pi * .5)
    pores = cloud(x * .06 + offset, y, .0035, 2, 73)
    wood = np.asarray(rgb('7d5a38')) * (1 - tone_[..., None]) + rgb('5d4128') * tone_[..., None]
    wood = wood * (.70 + .34 * grain + .16 * rings + .22 * (pores - .5))[..., None]
    colour = np.where(offset[..., None] > 0, wood, colour)
    worn = np.clip((cloud(X, Y, .9, 4, 74) - .46) * 4, 0, 1)
    colour = over(colour, rgb('8d7a61') * (.7 + .5 * pores[..., None]), .42 * worn)
    d = floor_left(X[::4, ::4], Y[::4, ::4])
    d = np.repeat(np.repeat(d, 4, 0), 4, 1)[:x.shape[0], :x.shape[1]]
    rugged = np.maximum(np.abs(X) - 1.5, np.abs(Y + 2.05) - 1.05)
    dust = np.clip((cloud(X, Y, 1.0, 6, 75, .62) - .40) * 2.4 + .55 * np.exp(-np.maximum(d, 0) / .7) + .45 * np.exp(-(Y - BACK) ** 2 / .3) + .35 * np.exp(-(X - LEFT) ** 2 / .2), 0, 1)
    for (hx, hy, rx, ry, h, _) in HEAPS:
        dust = np.maximum(dust, np.clip(1.75 - np.hypot((X - hx) / rx, (Y - hy) / ry), 0, 1) * (.55 + .6 * cloud(X, Y, .10, 4, 81)))
    dust = np.clip(dust, 0, 1.15)
    colour = over(colour, rgb('9b8d75'), dust * .80 * (.75 + .5 * cloud(X, Y, .05, 3, 76)))
    fine = np.clip((cloud(X, Y, .0055, 2, 77) - .70) * 9, 0, 1) * np.clip(dust * 1.4, .1, 1)
    colour = over(colour, rgb('c0b59d'), .7 * fine)
    dark = np.clip((cloud(X, Y, .0055, 2, 78) - .74) * 9, 0, 1) * np.clip(dust * 1.4, .1, 1)
    colour = over(colour, rgb('2b241d'), .6 * dark)
    wet = np.clip((cloud(X, Y, .8, 4, 79) - .60) * 8, 0, 1)
    colour = colour * (1 - .40 * wet)[..., None]
    char = np.clip((.42 - d + (cloud(X, Y, .25, 5, 80) - .5) * .9) * 1.6, 0, 1)
    colour = over(colour, rgb('14100d'), .82 * char)
    gap = np.abs(((BACK - Y) / .088) % 1 - .5)
    colour = colour * (1 - .75 * np.clip((gap - .470) / .02, 0, 1))[..., None]
    colour *= (1 - .45 * np.exp(-np.maximum(X - LEFT, 0) / .06) - .45 * np.exp(-np.maximum(BACK - Y, 0) / .06))[..., None]
    height = .0007 * (pores - .5) + .0005 * grain - .0010 * np.clip((gap - .470) / .02, 0, 1) + .0008 * fine
    PAINTED['floor'] = dict(colour=picture('floor', colour, quality=60), normal=picture('floor_relief', relief(height, 1 / dots)[::2, ::2], False, 78), rough=.82)


def dust_picture():
    """Plaster dust with grit in it, that can be laid side by side."""
    old = remembered('dust')
    if old:
        PAINTED['dust'] = dict(colour=old[0], rough=.98)
        return
    n = 900
    i, j = np.meshgrid(np.arange(n), np.arange(n))
    out, total = np.zeros((n, n, 3)), np.zeros((n, n, 1))
    for a in (0, 1):                                                          # two halves run into each other, so that no border shows
        for b in (0, 1):
            x, y = (i + a * n) / 750., (j + b * n) / 750.
            c = np.ones((n, n, 3)) * rgb('9b8d75')
            c *= (.70 + .6 * cloud(x, y, .10, 6, 82, .65))[..., None]
            c = over(c, rgb('c0b59d'), .8 * np.clip((cloud(x, y, .010, 3, 83) - .60) * 9, 0, 1))
            c = over(c, rgb('4a3c2e'), .7 * np.clip((cloud(x, y, .013, 3, 84) - .62) * 9, 0, 1))
            c = over(c, rgb('7c4a35'), .7 * np.clip((cloud(x, y, .016, 2, 85) - .74) * 9, 0, 1))
            w = ((1 - i / n) if a else i / n) * ((1 - j / n) if b else j / n)
            out, total = out + c * w[..., None], total + w[..., None]
    PAINTED['dust'] = dict(colour=picture('dust', out / total, quality=82), rough=.98)


def ceiling():
    """What is left of it: a plaster sheet on laths, the timbers over it, the boards of the flat above."""
    sheet_ = lambda p: ceiling_left(p[..., 0], p[..., 1]) - .20 + .10 * rough(p, .3, 2, 41.)
    loops = [fewer(q, .008) for q in contours(sheet_, LEFT, 1.2, -4.4, BACK, .05, .03)]
    v, f = spread_over(loops, .25, 4)
    mark = len(PARTS)
    cutout(loops, HIGH, HIGH + .022, 'ad_cream', .25, 'stone_pale', seed=4, crease=25)
    for i in range(mark, len(PARTS)):
        pass
    for x in np.arange(LEFT + .03, 1.0, .047):                                # laths run away from the viewer
        y = np.arange(-4.6, BACK, .03)
        d = sheet_(np.stack([np.full(len(y), x), y], -1))
        reach = R.uniform(-.28, -.04)
        on = y[(d > reach) & (d < .16)]
        for part in np.split(on, np.flatnonzero(np.diff(on) > .04) + 1) if len(on) else ():
            if len(part) > 5:
                with Moved((x, 0, 0), turned(z=90)):
                    board(part[0], part[-1], 0., .034, .006, (True, part[-1] < BACK - .1), 'wood', HIGH + .029)
                    if R.random() < .16 and part[0] > -4.2:
                        long = R.uniform(.25, .6)
                        with Moved((part[0] + .05, .002, HIGH + .022), turned(y=R.uniform(48, 82), z=R.uniform(-9, 9))):
                            board(-.03, long, 0., .034, .006, (True, True), 'wood', 0.)
    for i, y in enumerate(np.arange(BACK - .16, -4.4, -.42)):
        x = np.arange(LEFT, 1.6, .03)
        sound = ceiling_left(x, np.full(len(x), y)) + R.uniform(.0, .55)
        on = np.flatnonzero(sound > 0)
        if len(on) > 4:
            with Moved((0, y, HIGH + .036 + .10), turned(z=180)):
                timber(-x[on[-1]], -LEFT + .1, .024, .10, 60 + i)
    upper = lambda p: ceiling_left(p[..., 0], p[..., 1]) - .32 + .10 * rough(p, .2, 2, 45.)
    for r in range(48):
        y = BACK - (r + .5) * .115
        x = np.arange(LEFT, 1.4, .02)
        on = x[upper(np.stack([x, np.full(len(x), y)], -1)) + R.normal(0, .06) > 0]
        if len(on) > 12:
            board(on[0], on[-1], y, .1135, .021, (False, True), 'wood_dark', HIGH + .262 + R.normal(0, .001))
    ceiling_lamp((-1.95, -.75, HIGH), .52, 16)


# ---------------------------------------------------------------------------------------------------------------------
# Rug, furniture, rubble.
# ---------------------------------------------------------------------------------------------------------------------

RUG = (0.02, -2.05, 3.0, 2.1, -3.)                                            # middle, size, turn


def rug_height(u, v):
    """Folds in the rug, over places on it in metres from its middle."""
    q = np.stack([u, v], -1)
    fold = .030 * np.exp(-((u * .5 + v - .52) / .07) ** 2) * np.clip(u * 1.1 + .5, 0, 1) * (1 + .3 * rough(q, .4, 2, 3.))
    fold += .018 * np.exp(-((u * .35 + v - .30) / .05) ** 2) * np.clip(u * 1.2 - .2, 0, 1)
    return np.maximum(fold + .004 * (rough(q, .5, 3, 7.) + .6), 0.0005)


def the_rug():
    cx, cy, w, d, turn = RUG
    m = turned(z=turn)
    nx, ny = 150, 106
    u, v = np.meshgrid(np.linspace(-w / 2, w / 2, nx), np.linspace(-d / 2, d / 2, ny), indexing='ij')
    p = np.stack([u, v, rug_height(u, v) + .009], -1)
    # one corner is thrown back over the rest
    a = (u + w / 2) * .75 + (v + d / 2) * 1.0                                 # how far from the corner that lifts
    lift_ = np.clip(.62 - a, 0, None)
    way = np.array([.6, .8, 0])
    r = .055
    t = lift_ / r
    roll_x, roll_z = np.where(t < math.pi, r * np.sin(np.minimum(t, math.pi)) - lift_, -math.pi * r + (t - math.pi) * r - lift_), np.where(t < math.pi, r * (1 - np.cos(np.minimum(t, math.pi))), 2 * r)
    p = p + np.where(lift_[..., None] > 0, -way * (roll_x[..., None]) * -1 * -1 * -1, 0) * 0
    p = p + np.where((lift_ > 0)[..., None], way * (np.where(t < math.pi, lift_ - r * np.sin(np.minimum(t, math.pi)), lift_ + (t - math.pi) * r)[..., None]) + np.array([0, 0, 1.]) * roll_z[..., None], 0)
    burnt = np.hypot(u - .78, v + .52) + (cloud(u + w / 2, v + d / 2, .10, 4, 13) - .5) * .22 < .17
    f, back = [], []
    for i in range(nx - 1):
        for j in range(ny - 1):
            if not burnt[i:i + 2, j:j + 2].all():
                f.append((i * ny + j, (i + 1) * ny + j, (i + 1) * ny + j + 1, i * ny + j + 1))
    q = p.reshape(-1, 3) @ m.T + (cx, cy, 0)
    chart = np.stack([u / w + .5, v / d + .5], -1).reshape(-1, 2)
    put_uv(q, f, 'rug', chart, 80)
    e1, e2 = np.gradient(p, axis=0), np.gradient(p, axis=1)
    n = np.cross(e1, e2)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    under = (p - n * .0085).reshape(-1, 3) @ m.T + (cx, cy, 0)
    seen = (lift_ > 0) | ((np.hypot(u - .78, v + .52) < .36))
    put_uv(under, [k[::-1] for k in f if seen[k[0] // ny, k[0] % ny]], 'cloth_brown', None, 80)
    rim = [(i, 0) for i in range(nx)] + [(nx - 1, j) for j in range(1, ny)] + [(i, ny - 1) for i in range(nx - 2, -1, -1)] + [(0, j) for j in range(ny - 2, 0, -1)]
    k = [i * ny + j for i, j in rim]
    both, c = np.concatenate([q[k], under[k]]), len(k)
    put_uv(both, [(i, i + c, (i + 1) % c + c, (i + 1) % c) for i in range(c)], 'cloth_brown', None, 60)
    for side, i in ((-1, 0), (1, nx - 1)):                                     # fringe at both ends
        for j in np.linspace(0, ny - 1.01, 230):
            j0 = int(j)
            a_ = p[i, j0] * (1 - j % 1) + p[i, j0 + 1] * (j % 1)
            out = (p[i, j0] - p[i - side, j0])
            out = out / np.linalg.norm(out)
            tip = a_ + out * R.uniform(.045, .065) + (0, R.normal(0, .012), 0)
            tip[2] = max(.0015, tip[2] - .012) if a_[2] < .05 else tip[2] - .006
            mid = (a_ + tip) / 2 + (0, R.normal(0, .003), .003)
            pts = np.array([a_ - (0, 0, .004), mid, tip]) @ m.T + (cx, cy, 0)
            tube(pts, [.0021, .0019, .0008], 'cloth', 4)
    if 'plain' in ARGUMENTS:
        PAINTED['rug'] = dict(colour=picture('rug', np.ones((8, 8, 3)) * rgb('5a4a3c')))
    else:
        old = remembered('rug', 'rug_relief')
        if not old:
            colour, height = rug(w, d, 680)
            old = picture('rug', colour, quality=86), picture('rug_relief', relief(height, 1 / 680)[::2, ::2], False, 76)
        PAINTED['rug'] = dict(colour=old[0], normal=old[1], rough=.97)


HEAPS = [(2.55, .62, .95, .62, .22, 1), (3.0, -1.5, .45, 1.2, .13, 2), (-2.85, .80, .60, .42, .15, 3), (-3.0, -5.2, .42, 1.3, .20, 4), (.3, -6.1, 1.2, .28, .06, 5), (.9, 1.06, 1.0, .20, .12, 6), (-1.0, 1.08, .9, .17, .08, 7), (-3.12, -3.9, .22, .55, .06, 8)]


def mound(cx, cy, rx, ry, high, seed, material='dirt', turn=0., base=0.):
    """Dust and small stuff that has gathered: it runs out to nothing at its rim. Gives points and faces for what falls on it."""
    m = turned(z=turn)

    def height(p):
        r = np.hypot(p[..., 0] / rx, p[..., 1] / ry)
        w = p @ m[:2, :2].T + (cx, cy)
        room = np.minimum(floor_left(w[..., 0], w[..., 1]) - .06, np.minimum(w[..., 0] - LEFT, BACK - w[..., 1]) + .02)
        return np.minimum(high * (np.clip(1 - r, -1.5, 1) * 1.05 + .40 * rough(p, max(rx, ry) * .5, 5, seed, .62) + .10 * rough(p, .05, 2, seed + 4)), room * .8)
    loops = [fewer(q, .005) for q in contours(height, -rx * 1.5, rx * 1.5, -ry * 1.5, ry * 1.5, .022, .0015)]
    if not loops:
        return None
    v, f = spread_over(loops, max(.03, min(rx, ry) / 12), int(seed))
    z = np.maximum(height(v), 0) + .010 * np.maximum(rough(v, .07, 3, seed), 0) * np.clip(height(v) / .03, 0, 1)
    p = np.c_[v, z] @ m.T + (cx, cy, base + .0015)
    put_uv(p, [tuple(q) for q in f.tolist()], material, p[:, :2] / 1.2, 80)
    return p, f.tolist()


SOLIDS, THINGS = [], []


def slab_solid(low, high):
    low, high = np.asarray(low, float), np.asarray(high, float)
    p = np.array([(x, y, z) for z in (low[2], high[2]) for x, y in ((low[0], low[1]), (high[0], low[1]), (high[0], high[1]), (low[0], high[1]))])
    SOLIDS.append((p, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]))


def rubble():
    """Bricks, plaster, laths and splinters: they come down where the walls and the ceiling broke, and lie as they fell."""
    x, y = np.arange(LEFT, RIGHT + .6, .1), np.arange(FRONT - .4, BACK + .01, .1)
    gx, gy = np.meshgrid(x, y, indexing='ij')
    ok = floor_left(gx, gy) > -.02
    n = len(y)
    SOLIDS.append((np.stack([gx, gy, gx * 0], -1).reshape(-1, 3), [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1) for i in range(len(x) - 1) for j in range(n - 1) if ok[i:i + 2, j:j + 2].all()]))
    slab_solid((LEFT - .3, FRONT, 0), (LEFT, BACK + .3, 3))
    slab_solid((LEFT, BACK, 0), (.0, BACK + .3, 1.2))
    slab_solid((0, BACK, 0), (3.5, BACK + .3, .35))
    slab_solid((-.42, .0, .52), (.63, .47, 1.185))                            # the television
    slab_solid((1.12, .68, .2), (2.5, 1.1, .74))                              # the sideboard
    slab_solid((-3.2, -3.35, .1), (-2.35, -1.25, .47))                        # the sofa
    slab_solid((.85, -3.45, .1), (1.75, -2.35, .44))                          # the chair
    slab_solid((.95, -3.55, .1), (1.95, -3.05, .85))
    slab_solid((-1.55, -.05, 0), (-1.05, .35, .57))
    for (cx, cy, rx, ry, h, seed) in HEAPS:
        made = mound(cx, cy, rx, ry, h, seed + 50., 'dust')
        if made:
            SOLIDS.append(made)
    plaster = [shard((R.uniform(.04, .13), R.uniform(.03, .09), .011), 300 + i, 10, .03) for i in range(14)]
    lumps = [shard((R.uniform(.03, .10), R.uniform(.03, .07), R.uniform(.02, .05)), 400 + i, 9) for i in range(14)]
    crumbs = [shard((.02, .015, .011), 500 + i, 5, 0) for i in range(8)]
    pieces = []

    def drop(kind, at, spread_, count, low=.3):
        for _ in range(count):
            c = np.array(at) + R.normal(0, 1, 2) * spread_
            if float(floor_left(*c)) < .10 or c[0] < LEFT + .12 or c[1] > BACK - .12:
                continue
            if abs(c[0]) < .42 and c[1] < -.4 and kind != 'crumb':              # the camera's way stays clear
                continue
            shape = {'brick': BRICKS, 'half': HALVES, 'plaster': plaster, 'lump': lumps, 'crumb': crumbs}[kind]
            v, f = shape[R.integers(len(shape))]
            size = R.uniform(.8, 1.15) if kind in ('plaster', 'lump') else 1.
            material = {'brick': 'brick', 'half': 'brick', 'plaster': 'stone_pale', 'lump': ('stone', 'brick', 'stone_pale')[R.integers(3)], 'crumb': ('stone', 'brick', 'stone_pale')[R.integers(3)]}[kind]
            axis = R.normal(0, 1, 3)
            turn = np.array(Matrix.Rotation(R.uniform(0, 6.28), 3, Vector(axis)))
            pieces.append((v * size, f, material))
            THINGS.append((v * size, f, (*c, low + R.uniform(0, 1.1)), turn, np.prod(np.ptp(v, axis=0)) * 1800))
    for at, s, c in (((2.5, .5), (.42, .35), 46), ((1.0, .95), (.5, .12), 16), ((-2.6, .7), (.35, .25), 16), ((-2.85, -5.1), (.25, .7), 34), ((3.0, -1.5), (.2, .7), 12), ((.6, -5.7), (.9, .25), 10)):
        drop('brick', at, s, c // 2)
        drop('half', at, s, c // 2)
        drop('lump', at, np.array(s) * 1.3, c)
        drop('plaster', at, np.array(s) * 1.4, c // 2)
        drop('crumb', at, np.array(s) * 1.5, c * 2)
    for at, s, c in (((-1.9, -1.0), (.7, 1.0), 26), ((1.6, -1.2), (.7, .6), 8), ((-1.6, -3.9), (.6, .6), 12), ((.12, .22), (.2, .1), 5)):
        drop('plaster', at, s, c, 1.5)
        drop('crumb', at, np.array(s) * 1.2, c * 3, 1.5)
        drop('lump', at, s, c // 3, 1.5)
    if 'plain' in ARGUMENTS:
        places = [(np.array(t[2]) * (1, 1, 0) + (0, 0, .02), t[3]) for t in THINGS]
    else:
        places = tumble([(v, f, at, turn, w) for v, f, at, turn, w in THINGS], SOLIDS, 3.0)
    for (v, f, material), (at, turn) in zip(pieces, places):
        if at[2] < -.05 or not np.isfinite(at).all():
            continue
        lay((v, f), at, turn, material, R.uniform(.7, 1.))
    print('FELL', len(pieces), 'lost', sum(a[2] < -.05 for a, _ in places), flush=True)
    for _ in range(46):                                                       # laths and splinters
        c = np.array([(2.3, .4), (-1.6, -.9), (-2.6, -4.6), (.8, -5.4), (-2.3, .5)][R.integers(5)]) + R.normal(0, .55, 2)
        long = R.uniform(.12, .5)
        if float(floor_left(*c)) < long * .6 or c[0] < LEFT + .3 or c[1] > BACK - .3 or abs(c[0]) < .45 or (abs(c[0] - 1.8) < .75 and c[1] > .55) or (c[0] < -2.2 and -3.5 < c[1] < -1.1):
            continue
        with Moved((*c, .012 + R.uniform(0, .02)), turned(x=R.uniform(-8, 8), y=R.uniform(-4, 4), z=R.uniform(0, 180))):
            board(-long / 2, long / 2, 0, R.uniform(.02, .05), .007, (True, True), ('wood', 'wood_dark')[R.integers(2)], .004)


def beam_down():
    """Two timbers of the ceiling that came down across the right-hand side."""
    for a, b in (((1.55, 1.05, .82), (3.0, -2.2, .06)), ((2.95, .9, .5), (2.05, -1.35, .06))):
        a, b = np.array(a), np.array(b)
        long = np.linalg.norm(b - a)
        way = (b - a) / long
        side = np.cross((0, 0, 1.), way)
        side /= np.linalg.norm(side)
        with Moved(a, np.stack([way, side, np.cross(way, side)], 1) @ turned(x=R.uniform(-20, 20))):
            timber(0, long, .026, .075, int(long * 10))
        with Moved(b, np.stack([-way, -side, np.cross(way, side)], 1)):
            pass


def furnish():
    soft = seat((-2.78, -2.30, 0), 86, 1.95, 'cloth_blue', torn=1, seed=1, detail=.62)
    soft += seat((1.42, -2.95, 0), 180 - 24, .94, 'cloth_red', rows=1, seed=7, detail=.68)
    side_table((-1.30, .16, 0), 7)
    table_lamp((-1.36, .20, .571))
    cup((-1.16, .08, .571), turned(z=70), 'ad_cream')
    low_table((-1.62, -4.55, .235), 28, 78)
    sideboard((1.82, .90, 0), 2)
    # on the sideboard, on the television, on the floor
    book((1.42, .84, .762), (.085, .115, .016), 'leather', turned(z=20))
    book((1.44, .86, .790), (.075, .105, .012), 'ad_blue', turned(z=-12))
    with Moved((1.98, .92, .741)):
        turned_shaft((0, 0), [(.05, 0), (.062, .003), (.09, .05), (.10, .10), (.085, .16), (.05, .20), (.042, .23), (.052, .245), (.048, .245), (.038, .23), (.044, .20)], 40, 'ad_orange', end=True, crease=50)
    rocket((-.82, -3.35, .032), turned(z=40) @ turned(x=93, y=0))
    book((-.62, -1.35, .034), (.105, .145, .004), 'ad_yellow', turned(z=24))
    book((.72, -1.02, .035), (.085, .12, .014), 'ad_green', turned(z=-35))
    cup((-1.02, -3.62, .041), turned(z=110) @ turned(y=88), 'ad_cream')
    # pictures: one still hangs, one fell
    with on_left():
        frame_((4.55, 1.70, .004), .66, .50, 'view_desert', np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float) @ turned(y=7), 'wood_dark')
    frame_((-3.13, .02, .315), .44, .56, 'view_boat', turned(z=78) @ turned(x=-17), 'brass')
    PAINTED['view_desert'], PAINTED['view_boat'] = dict(colour=picture('view_desert', desert_view())), dict(colour=picture('view_boat', boat_view()))
    # a cable from the television to the wall
    tube(curve([(.05, .60, .62), (-.05, .85, .30), (-.10, .98, .03), (.25, 1.05, .010), (.55, 1.12, .012), (.62, 1.235, .28)], .05), .0042, 'rubber', 8)
    box((.62, BACK - .008, .30), (.036, .008, .055), 'ad_cream', chamfer=.004)
    return soft


def cloth_paint(tone, light_, dusty=.75):
    """Woven cloth after years without a roof: faded on top, dust in every fold, rain marks."""
    from bakekit import srgb

    def build(t, shade):
        big, mid, weave = t.noise(3.1, 5), t.noise(17, 5, .6), t.noise(420, 2)
        up = t.upward()
        c = t.mix(srgb(tone), srgb(light_), t.step(big * .6 + up * .3 + mid * .2, .35, .85))
        thread = (t.rest and t.xyz(t.rest))
        cross_ = ((thread[0] * 1500.).sin() * (thread[1] * 1500.).sin() * (thread[2] * 1500.).sin()).abs()
        c = t.times(c, .74 + weave * .34 + cross_ * .18)
        c = t.mix(c, srgb('3b3026'), t.step(mid * .55 + t.noise(6, 4) * .5, .56, .72) * .42)
        tide = t.step((t.noise(4.3, 4) - .56).abs(), .010, .002) * .45
        c = t.mix(c, srgb('43362a'), tide)
        fall = t.step(up + (mid - .5) * .9, .15, .95) * dusty
        c = t.mix(c, srgb('a3957c'), fall * t.step(big, .25, .7) * .85)
        c = t.mix(c, srgb('c2b69d'), t.step(t.noise(190, 3, .6), .70, .78) * t.step(up, .1, .7) * .7)
        burnt = t.step(t.noise(2.2, 5, .65), .665, .74)
        c = t.mix(c, srgb('15110e'), burnt * .8)
        return t.times(c, .30 + shade[0] * .70)
    return build


def cotton(t, shade):
    from bakekit import srgb
    c = t.mix(srgb('cdbf9f'), srgb('8b7857'), t.step(t.noise(12, 5), .35, .7))
    return t.times(c, (.35 + shade[0] * .65) * (.8 + t.noise(300, 2) * .4))


def weather(corners, n, kind, shade, worn, light, node):
    """Brighter where the open sky has bleached it, darker toward the floor's corner; soot near the wound."""
    x, y, z = corners[..., 0], corners[..., 1], corners[..., 2]
    mottled = ruinkit.noise3(corners + 40, .8) * .6 + ruinkit.noise3(corners + 90, .23) * .4
    near = np.isin(node, ('room', 'things', 'rubble', 'television'))[:, None]
    shade = np.where(near, shade * (1 - .30 * np.clip(mottled * 1.6, 0, 1)), shade)
    curtain_ = (kind == 'cloth_yellow')[:, None]
    shade = np.where(curtain_, shade * np.clip(.35 + (z - .4) * .5 + .3 * mottled, .15, 1), shade)
    brick_ = (kind == 'brick')[:, None]
    shade = np.where(brick_ & near, np.clip(shade * (1.02 + .22 * ruinkit.noise3(corners, .12)), 0, 1), shade)
    return shade, worn


def main():
    television()
    keep('television', reach=.40, narrow=.006)
    walls()
    floor()
    floor_picture() if 'plain' not in ARGUMENTS else PAINTED.update(floor=dict(colour=picture('floor', np.ones((8, 8, 3)) * rgb('6b5138'))))
    dust_picture()
    ceiling()
    clock('walls and floor')
    keep('room', reach=1.0, narrow=.02)
    the_rug()
    soft = furnish()
    beam_down()
    keep('things', reach=.5, narrow=.008)
    keep('seats', sculpted=soft, reach=.5)
    rubble()
    keep('rubble', reach=.45, narrow=.02)
    if 'nocity' not in ARGUMENTS:
        import city
        with Moved((-.12, -2.6, city.STREET)):                                 # the storeys under the room, as gutted as the rest
            city.tower((0, 0, 0), (3.42, 4.15), 3, city.bites([(30., 0, .0)], [((3.8, -4.6, 9.8), (2.6, 2.6, 2.2))], .35, 3., 77.), bay=1.75, material='brick', level=0, glazed=.25, steel=False, roof=False)
        keep('house', reach=1.6, narrow=.05)
        city.sunset_city()

    def bake_seats():
        if 'plain' not in ARGUMENTS:
            baked('seats', {'cloth_blue': cloth_paint('3f5560', '71828a'), 'cloth_red': cloth_paint('75281d', '9a5a45'), 'cloth_white': cotton}, 4096, quality=84)
    finish(TITLE, [(0, -.7, .9), (.1, -3, 1.2), (.2, -7, 1.9), (.4, -11.5, 3.2)], ((-3.5, 3.5), (-6, 1.3), (-.1, 2.9)), weather, .1, 24, bake_seats)
    hd = (1920, 1080)

    def evening(tree, background):
        """An evening sky: violet over a burning edge."""
        chart, split, ramp = tree.nodes.new('ShaderNodeTexCoord'), tree.nodes.new('ShaderNodeSeparateXYZ'), tree.nodes.new('ShaderNodeValToRGB')
        tree.links.new(chart.outputs['Generated'], split.inputs[0])
        tree.links.new(split.outputs[2], ramp.inputs[0])
        e = ramp.color_ramp.elements
        e[0].position, e[0].color = 0., (.95, .34, .09, 1)
        e[1].position, e[1].color = 1., (.035, .035, .09, 1)
        for at, c in ((.06, (.85, .27, .12, 1)), (.16, (.42, .14, .17, 1)), (.34, (.13, .075, .16, 1))):
            e.new(at).color = c
        tree.links.new(ramp.outputs[0], background.inputs[0])
    path = {f'p{i}': (eye, aim, 37, hd) for i, (eye, aim) in enumerate(WAY)}
    shoot(TITLE, {**path, 'left': ((.9, 1.5, 3.2), (-3.2, 1.15, .8), 50, hd), 'right': ((-.8, 1.7, 3.6), (2.4, .4, -.6), 48, hd), 'corner': ((-.4, 1.5, 1.6), (-2.6, 1.7, -1.2), 55, hd), 'edge': ((1.5, 2.2, 10.5), (1.2, -.2, 5.6), 42, hd), 'top': ((0, 9, 6), (0, 0, 2.2), 50, hd), 'set': ((.55, 1.2, 1.7), (.15, .8, 0), 38, hd)},
          [((0, .95, .65), 9, (.72, .85, 1.), .22), ((-2.0, 2.4, 6.5), 130, (1., .62, .42), 1.2)], evening, 1.15, .35, 48, ((3.5, 1.35, -5.), 4.4, (1., .50, .25)), show=os.path.join(WORK, 'test_card.jpg') if os.path.exists(os.path.join(WORK, 'test_card.jpg')) else None)


# The camera's way: straight out of the glass, then back and up past the chair until the whole room stands before the city.
WAY = [((0, .86, .34), (0, .86, 0)), ((.03, .90, 1.0), (.03, .86, 0)), ((.06, 1.0, 2.0), (.05, .88, 0)), ((.10, 1.25, 3.8), (.10, .98, 0)), ((.18, 1.70, 6.2), (.18, 1.10, 0)), ((.30, 2.35, 8.8), (.28, 1.45, 0)), ((.45, 3.05, 11.4), (.38, 2.0, 0))]
main()
