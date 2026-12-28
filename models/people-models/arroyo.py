"""The dress of Arroyo."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tailor import *
import stage
TAN = dict(tone=srgb('6e4d35'), dark=srgb('3a271b'), pale=srgb('a58a69'))
DARK = dict(tone=srgb('43291c'), dark=srgb('21140e'), pale=srgb('8a6242'))

def hip_weights(p):
    """Seat and thighs share the hide along the crease of the groin, which rises outwards."""
    x, y, z = p.T; a = np.abs(x); crease = .800 + .140 * smooth(.0, .10, a) + .015 * smooth(-.02, .08, y) * smooth(.02, .09, a); leg = smooth(.085, -.075, z - crease); near = .004 + .024 * smooth(.78, .86, z); right = smooth(-near, near, x); knee = smooth(.565, .455, z - .02 * smooth(-.05, .08, y)); waist = smooth(.98, 1.09, z)
    return {'Bip01 Pelvis': (1 - leg) * (1 - waist * .75), 'Bip01 Spine': (1 - leg) * waist * .75, 'Bip01 R Thigh': leg * right * (1 - knee), 'Bip01 L Thigh': leg * (1 - right) * (1 - knee), 'Bip01 R Calf': leg * right * knee, 'Bip01 L Calf': leg * (1 - right) * knee}

class Cut:
    """The measure of a pair of trousers: half the hips down to the crotch, then one leg."""
    top, crotch, end = 1.062, .86, .16
    hips = [(1.062, .1515, -.079, .1555), (1.045, .154, -.085, .157), (1.0, .171, -.108, .164), (.95, .181, -.112, .157), (.90, .189, -.109, .156), (.86, .193, -.100, .146), (.80, .197, -.095, .135)]
    leg = [(.86, -.004, .193, -.098, .146), (.80, .001, .198, -.092, .137), (.70, .004, .193, -.086, .133), (.60, .010, .180, -.076, .124), (.52, .017, .170, -.069, .110), (.45, .018, .174, -.087, .094), (.38, .019, .182, -.101, .081), (.30, .022, .176, -.098, .071), (.22, .030, .160, -.085, .057), (.16, .036, .149, -.079, .047)]

def leg_points(cut, z, phi, side):
    """Points for heights and angles; angle 0 is outwards, 90 in front."""
    w, back, front = np.moveaxis(curve(cut.hips, z), -1, 0); hx, hy = oval(np.clip(np.where(phi > np.pi, phi - 2 * np.pi, phi), -np.pi / 2, np.pi / 2), 2.3); H = np.stack([w * hx, (front + back) / 2 + (front - back) / 2 * hy, z], -1)
    a, b, back, front = np.moveaxis(curve(cut.leg, z), -1, 0); ox, oy = oval(phi, 2.15); L = np.stack([(a + b) / 2 + (b - a) / 2 * ox, (front + back) / 2 + (front - back) / 2 * oy, z], -1)
    t = smooth(cut.crotch + .012, cut.crotch - .13, z)[..., None]; P = H * (1 - t) + L * t; P[..., 0] = np.maximum(P[..., 0], .0012 * (t[..., 0] > 0)); P[..., 0] *= side; P[z > cut.crotch - .0005, 0] *= np.abs(P[z > cut.crotch - .0005, 0]) > .002; return P

OPEN = math.radians(42)
def outer(cut, side, rows, cols):
    z = np.linspace(0, 1, rows) ** .95; z = cut.top + (cut.end - cut.top) * z; s = np.linspace(0, 1, cols); Z, S = np.meshgrid(z, s, indexing='ij'); k = smooth(cut.crotch + .012, cut.crotch - .13, Z)
    phi = (np.pi / 2 + OPEN * k) * (1 - 2 * S); return leg_points(cut, Z, phi, side), Z, S
def inner(cut, side, rows, cols):
    t = np.linspace(0, 1, rows) ** 1.25; s = np.linspace(0, 1, cols); T, S = np.meshgrid(t, s, indexing='ij'); Z = cut.crotch + (cut.end - cut.crotch) * T; k = smooth(cut.crotch + .012, cut.crotch - .13, Z); first = np.pi / 2 + OPEN * k; phi = first + (2 * np.pi - 2 * first) * S; P = leg_points(cut, Z, phi, side)
    # Both halves meet in one line under the body; its two ends are the front and back of the crotch.
    middle = 1 - np.abs(2 * S - 1) ** 5; straight = np.stack([np.zeros_like(S), P[:, :1, 1] * (1 - S) + P[:, -1:, 1] * S, Z], -1); near = (smooth(.12, 0, T) * middle)[..., None]; P = P * (1 - near) + straight * near; P[0, :, 0] = 0; P[..., 2] -= .034 * np.sin(np.pi * S) ** .7 * smooth(.16, 0, T); return P, Z, S

def trouser_folds(c, Z, seed, half):
    """How hide hangs on a leg: long drags from hip to knee, breaks behind the knee, a heap over the shin."""
    sh = c.shape; px = c.px; s = c.x / c.wide; back = np.exp(-((s - .82) / .22) ** 2) if half == 'outer' else np.exp(-((s - .75) / .4) ** 2); front = np.exp(-((s - .15) / .2) ** 2) if half == 'outer' else np.exp(-((s - .2) / .4) ** 2)
    knee = np.exp(-((Z - .50) / .065) ** 2); ankle = smooth(.36, .24, Z); thigh = smooth(.95, .80, Z) * smooth(.52, .66, Z); groin = np.exp(-((Z - .86) / .06) ** 2)
    f = .0055 * thigh * folds(sh, .085 / px, seed, 66 if half == 'outer' else 100) + .0060 * knee * (.2 + back) * folds(sh, .036 / px, seed + 9, 14, 1.2) + .0060 * ankle * folds(sh, .040 / px, seed + 18, -16, 1.3) + .0045 * groin * front * folds(sh, .040 / px, seed + 27, 35)
    f += .0045 * smooth(.1, 1.4, noise(sh, .13 / px, seed + 40, 70, 1.8)) + .0022 * noise(sh, .05 / px, seed + 44, 60, 1.6); return blur(f, .002 / px)

def stitches(c, line, step=.011, long=.0072, wide=.0013, tone=srgb('b39a6e'), seam=True, along='v', seed=5):
    """Sinew stitched beside a line x(y) of the chart (in metres), with the pucker it makes."""
    a, b = (c.x, c.y) if along == 'v' else (c.y, c.x); d = a - line; p = b / step; i = np.floor(p); r = rng(seed).random(int(p.max()) + 3); t = (p - i - .5) * step; q = d - (r[i.astype(int)] - .5) * .0012 + t * (.12 + .25 * (r[i.astype(int)] - .5)); m = smooth(wide, wide * .45, np.hypot(q, np.maximum(np.abs(t) - long / 2, 0))); hole = smooth(.0016, .0006, np.hypot(q, np.abs(t) - long / 2))
    c.height += .0009 * m - .0012 * hole * (1 - m) - .0009 * np.exp(-(d / .0045) ** 2) * (1 - m); return m, hole

def sinew(c, m, hole, tone=srgb('b39a6e')): c.colour[:] = mix(mix(c.colour, np.broadcast_to(srgb('1c120c'), c.colour.shape), hole * .8), np.broadcast_to(tone, c.colour.shape) * (.75 + .3 * noise(c.shape, .003 / c.px, 77)[..., None] * .3), m)

def patch(c, x, y, w, h, turn, seed, look):
    """A piece sewn over a hole: raised, of another hide, whipped round its edge."""
    q = math.radians(turn); u, v = (c.x - x) * math.cos(q) + (c.y - y) * math.sin(q), -(c.x - x) * math.sin(q) + (c.y - y) * math.cos(q); wob = .003 * noise(c.shape, .03 / c.px, seed); d = np.maximum(np.abs(u) / (w / 2), np.abs(v) / (h / 2)); e = (np.hypot(np.maximum(np.abs(u) - w / 2 + .012, 0), np.maximum(np.abs(v) - h / 2 + .012, 0)) - .012 + wob); inside = smooth(.0008, -.0008, e); c.height += .0016 * inside - .0008 * np.exp(-((e - .001) / .0022) ** 2)
    ang = np.arctan2(v / h, u / w) * (w + h) / 2 * 1.02; p = ang / .0085; t = (p - np.floor(p) - .5) * .0085; m = smooth(.0009, .0004, np.hypot(t, np.maximum(np.abs(e) - .0042, 0))); c.height += .0008 * m; return inside, m

def trouser_charts(cut, seed, look, dirt=1., more=None):
    """The hides of a pair of trousers, drawn; each chart keeps its slow folds so that the cut can take them on."""
    atlas = Atlas(2048); charts = {}
    for side in (1, -1):
        for half in ('outer', 'inner'):
            wide, high = (.40, .90) if half == 'outer' else (.17, .72); sd = seed + (0 if side == 1 else 500) + (0 if half == 'outer' else 250); c = Chart(high, wide, PX, sd); top = cut.top if half == 'outer' else cut.crotch; Z = top + (cut.end - top) * c.y / c.high; f = trouser_folds(c, Z, sd, half); c.height += f; marks = []
            if half == 'outer':
                # The hide is closed down the outside: one edge laps over the other and is laced.
                lap = c.wide * .5; c.height += .0028 * smooth(.004, -.001, c.x - lap - .003 * noise(c.shape, .06 / c.px, sd + 3)) * smooth(.0, .02, c.y) - .001 * np.exp(-((c.x - lap - .004) / .004) ** 2)
                marks.append(stitches(c, .010, seed=sd)); marks.append(stitches(c, c.wide - .010, seed=sd + 1))
                pt = patch(c, c.wide * .22, .47, .085, .105, 8, sd + 60, None) if side == 1 else patch(c, c.wide * .70, .22, .10, .075, -12, sd + 61, None)
            else: marks.append(stitches(c, .009, seed=sd)); marks.append(stitches(c, c.wide - .009, seed=sd + 1))
            muddy = smooth(.55, .16, Z) * .75 * dirt + .5 * np.exp(-((Z - .50) / .05) ** 2) * np.exp(-((c.x / c.wide - .15) / .15) ** 2) * (half == 'outer') + (.35 * smooth(1.0, 1.05, Z)); hide(c, **look, seed=sd, dirt=muddy)
            for m in marks: sinew(c, *m)
            if half == 'outer':
                inside, m = pt; other = mix(c.colour, np.broadcast_to(look['dark'] * 1.5, c.colour.shape) * (1 + .15 * noise(c.shape, .02 / c.px, sd + 5)[..., None]), inside * .65); c.colour[:] = mix(other, np.broadcast_to(srgb('a88f63'), other.shape), m)
            atlas.put(c); c.slow = blur(f, .004 / c.px).astype(np.float32); charts[side, half] = c
    if more: more(atlas, charts)
    return atlas, charts

def trousers(atlas, charts, cut, name='trousers', lacing=None, fine=1.):
    p = Piece(name, 'hide')
    for side in (1, -1):
        for half in ('outer', 'inner'):
            c = charts[side, half]; top = cut.top if half == 'outer' else cut.crotch; rows, cols = (int(84 * fine), int(32 * fine)) if half == "outer" else (int(60 * fine), 11); P, z, s = (outer if half == 'outer' else inner)(cut, side, rows, cols); N = grid_normals(P, side < 0); lift = sample(c.slow, (z - top) / (cut.end - top) * (c.shape[0] - 1), s * (c.shape[1] - 1)); hem = smooth(cut.end, cut.end + .02, z)
            edge = np.minimum(smooth(0, .06, s), smooth(1, .94, s))[..., None] if half == 'outer' else np.minimum(smooth(0, .1, s), smooth(1, .9, s))[..., None]; P = P + N * (lift * hem)[..., None] * edge; p.sheet(P, atlas, c, hip_weights, flip=side < 0, rolled=('top', 'bottom') if half == 'outer' else ('bottom',))
            if half == 'outer' and lacing: laced(p, atlas, lacing, P, N, side)
    return p

def laced(p, atlas, chart, P, N, side):
    """A thong crossed over the outer seam, all the way down."""
    mid = P.shape[1] // 2; rows = range(8, P.shape[0] - 34, 5)
    for k, r in enumerate(rows):
        for a, b, high in ((-2, 2, .0045), (2, -2, .0060)):
            t = np.linspace(0, 1, 9); y = r + 5 * t; x = mid + a + (b - a) * t; path = sample(P, y, x) + sample(N, y, x) * (high * np.sin(np.pi * np.clip(t, .02, .98)) ** .35 - .0012)[:, None]; p.tube(path, .0021, atlas, chart, hip_weights, 5, caps=False)

PX = 1.20 / 2048
