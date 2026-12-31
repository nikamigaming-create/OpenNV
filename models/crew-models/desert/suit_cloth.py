"""The worn vault suit, part two: its cloth. Faded blue drill, a number painted on by hand, dust, torn sleeves."""
from suit_cut import *

BLUE = dict(tone=srgb('1d3a6a'), deep=srgb('0f2040'), pale=srgb('54759c')); DENIM = dict(tone=srgb('2b4262'), deep=srgb('172539'), pale=srgb('6f849a'))
PAINT, DUST = srgb('b8b024'), srgb('8f7b5c')

K = 2 if 'quick' in sys.argv else 1   # quick looks draw everything at half its size
class Sheet(Atlas):
    """An atlas on which every chart has its own place."""
    def lay(s, c, x, y, gap=4):
        x, y = x // K, y // K
        s.shelf = [x, y, 0]; h, w = c.shape
        if x + w + 2 * gap > s.size or y + h + 2 * gap > s.size or s.used[y:y + h, x:x + w].any(): raise ValueError(f'no room for {c.shape} at {x}, {y}')
        return s.put(c, gap)

def pleats(p, narrow=.17):
    """Cloth that is pulled: narrow ridges with wide valleys between them."""
    q = p - np.floor(p) - .5; return (1 / (1 + (q / narrow) ** 2) - .1) / .9
def drags(c, x, z, at, count, far, seed, first=.02):
    """Ridges that all come out of one place, such as the pit of an arm, and die away."""
    dx, dz = x - at[0], z - at[1]; r = np.hypot(dx, dz); a = np.arctan2(dz, dx) / (2 * np.pi) * count; wander = .30 * noise(c.shape, .06 / c.px, seed) + .10 * noise(c.shape, .02 / c.px, seed + 1)
    return pleats(a + wander) * np.exp(-(r / far) ** 1.4) * smooth(first * .4, first * 1.6, r) * smooth(-.9, .8, noise(c.shape, .07 / c.px, seed + 2))
def heaps(c, size, seed, slant=4, wander=.7):
    """Where long cloth sits down on a belt, a wrist or a boot, it lies in heaps across."""
    n = noise(c.shape, .07 / c.px, seed, slant, 2.); return pleats(c.y / size + c.x * np.tan(np.radians(slant)) / size + wander * n, .20) * smooth(-1., .6, noise(c.shape, .055 / c.px, seed + 1, 0, 2.4))

def drill(c, seed, dust=0., sweat=0., bleach=0., look=BLUE):
    """Strong cotton: a slanting weave, washed pale where it rubs, dark where it lies deep, and dust in it."""
    px, sh = c.px, c.shape; big, mid, fine = fbm(sh, .14 / px, seed, 4), fbm(sh, .020 / px, seed + 7, 5), noise(sh, max(.0012 / px, 1.4), seed + 9); slub = noise(sh, max(.0010 / px, 1.), seed + 11, 90, 14)
    cord = max(.0013, 2.6 * px); weave = np.sin(2 * np.pi * (c.x + c.y) / cord); c.height += .00010 * weave + .00003 * slub + .00005 * fine
    wide, near = np.clip(c.hollow(.014), -2, 2), np.clip(c.hollow(.005), -2, 2); high, low = np.clip(-wide, 0, 2), np.clip(wide, 0, 2)
    col = mix(np.broadcast_to(look['tone'], (*sh, 3)).copy(), np.broadcast_to(look['deep'], (*sh, 3)), np.clip(.34 + .14 * big + .06 * mid + .36 * low, 0, .95))
    rub = np.clip(.08 + .26 * smooth(.35, 1.9, high + .15 * mid) + .13 * smooth(.5, 1.8, np.clip(-near, 0, 2) + .12 * mid) + bleach * (.60 + .14 * mid) + .16 * smooth(-.3, 2.2, big + .12 * mid) + .025 * slub, 0, .80); col = mix(col, np.broadcast_to(look['pale'], col.shape), rub)
    col = col * (1 + .05 * weave + .035 * slub + .05 * fine)[..., None]
    col = mix(col, np.broadcast_to(look['deep'] * .5, col.shape), np.clip(sweat * (.7 + .3 * mid), 0, .8))
    lies = np.clip(dust * (.80 + .16 * mid + .22 * big) + .20 * dust * np.clip(near, 0, 1.5), 0, .80) * .55; col = mix(col, np.broadcast_to(DUST, col.shape) * (1 + .12 * fine[..., None]), lies)
    c.colour[:] = np.clip(col, .004, .8); c.rough[:] = .95; return rub

def seam(c, line, seed, along='v', twice=True):
    """Two edges folded into each other and sewn twice."""
    a = c.x if along == 'v' else c.y; d = a - line; c.height += .0011 * smooth(.0075, .0060, np.abs(d)); m = [stitches(c, line + k, .0042, .0028, .0008, along=along, seed=seed + i) for i, k in enumerate((-.0045, .0045) if twice else (0,))]
    c.height += .0006 * noise(c.shape, .010 / c.px, seed + 5) * np.exp(-(d / .014) ** 2); return m
def thread(c, marks, tone=srgb('8b8a72')): [sinew(c, *m, tone=tone) for m in marks]

# ---- the number ----
def bar(x, z, a, b):
    way = np.array(b, float) - a; t = np.clip(((x - a[0]) * way[0] + (z - a[1]) * way[1]) / way.dot(way), 0, 1); return np.hypot(x - a[0] - way[0] * t, z - a[1] - way[1] * t)
def number(x, z):
    """How far outside the painted strokes a place lies. A fat one and a fat three with a flat top, from between the blades to the small of the back."""
    one = np.maximum(np.abs(x + .068) - .023, np.abs(z - 1.345) - .155); flag = np.maximum(bar(x, z, (-.074, 1.476), (-.110, 1.446)) - .019, x + .050); one = np.minimum(one, flag)
    mx, mz, wide = .054, 1.271, .066; dx, dz = x - mx, z - mz; ang = np.degrees(np.arctan2(dz, dx)); bowl = np.where((ang < 100) & (ang > -152), np.abs(np.hypot(dx * .96, dz) - wide) - .029, 9.)
    ends = np.radians(-152); bowl = np.minimum(bowl, np.maximum(bar(x, z, (mx + wide * np.cos(ends), mz + wide * np.sin(ends)), (mx + wide * np.cos(ends) - .004, mz + wide * np.sin(ends) + .010)) - .029, 0 * x - 9))
    top = np.maximum(np.abs(z - 1.474) - .026, np.abs(x - .054) - .082); slope_ = bar(x, z, (.116, 1.470), (.046, 1.344)) - .026
    return np.minimum(np.minimum(one, top), np.minimum(bowl, np.maximum(slope_, z - 1.5)))
def paint_number(c, x, z, rub, seed):
    """Laid on with a wide brush; it cracks along the folds and wears through to the weave."""
    d = number(x + .0005 * noise(c.shape, .020 / c.px, seed) + .0003 * noise(c.shape, .002 / c.px, seed + 4), z + .0005 * noise(c.shape, .020 / c.px, seed + 1)); on = smooth(.0010, -.0010, d); brush = noise(c.shape, .0016 / c.px, seed + 2, 90, 16); mid = fbm(c.shape, .018 / c.px, seed + 3, 5); crease = np.clip(c.hollow(.0035), -2, 2)
    gone = smooth(.80, 1.35, .22 + .30 * mid + .10 * brush + .60 * np.clip(rub - .28, 0, 1) + .16 * np.clip(crease, 0, 2)); left = on * (1 - .88 * gone); c.height += .00022 * left * (1 + .3 * brush)
    tone = PAINT * np.clip(0.82 + .025 * brush + .09 * mid - .16 * np.clip(crease, 0, 2), .3, 1.2)[..., None]; c.colour[:] = mix(c.colour, tone, left * .94); c.rough[:] = mix(c.rough, np.full(c.shape, .86), left)

# ---- the charts ----
def map_of(c, values):
    """Something known at the points of a sheet, for every pixel of its chart."""
    h, w = values.shape[:2]; return sample(values, c.y / c.high * (h - 1), c.x / c.wide * (w - 1))
def slow_part(c, f, size=.0030): c.slow = blur(f, size / c.px).astype(np.float32)

def trunk_chart(front, px, seed):
    P, phi, z, s = trunk_points(Man, front, 60, 60); c = Chart(.60, .48, px, seed); x, z = map_of(c, P[..., 0]), map_of(c, P[..., 2]); a = np.abs(x)
    f = .0052 * (drags(c, x, z, (.195, 1.345), 13, .11, seed + 1) + drags(c, x, z, (-.195, 1.345), 13, .11, seed + 5)) + .0022 * (drags(c, x, z, (.215, 1.42), 9, .34, seed + 71, .10) + drags(c, x, z, (-.215, 1.42), 9, .34, seed + 75, .10)) + .0044 * heaps(c, .026, seed + 9) * smooth(1.15, 1.08, z) * smooth(1.070, 1.100, z)
    f += .0014 * folds(c.shape, .060 / px, seed + 14, 84, .8, 1.2) * smooth(1.10, 1.17, z) * smooth(1.40, 1.28, z) + .0020 * drags(c, x, z, (0, 1.61), 16, .12, seed + 18, .05) + .0011 * noise(c.shape, .055 / px, seed + 22)
    f = blur(f, .0016 / px) * smooth(1.586, 1.55, z) * smooth(.0, .015, np.minimum(s_of(c), 1 - s_of(c))); c.height += f
    marks = []; c.height -= .0009 * np.exp(-((c.x - c.wide / 2 - .0012 * noise(c.shape, .08 / px, seed + 30)) / .0016) ** 2)
    low_neck = c.y; marks += seam(c, .012, seed + 41, 'u', False)
    dust = .34 * smooth(1.47, 1.56, z) + .30 * smooth(1.16, 1.05, z) + .24 * smooth(.125, .185, a) * smooth(1.36, 1.46, z) + .06; sweat = .55 * np.exp(-(x / .055) ** 2) * smooth(1.05, 1.15, z) * smooth(1.52, 1.40, z) * (not front) + .5 * np.exp(-((a - .19) / .035) ** 2 - ((z - 1.33) / .06) ** 2)
    bleach = .30 * np.exp(-((a - .10) / .06) ** 2 - ((z - 1.42) / .07) ** 2) + .20 * smooth(1.44, 1.54, z); rub = drill(c, seed + 50, dust, sweat, bleach); thread(c, marks)
    if front:
        zip_ = np.abs(c.x - c.wide / 2); c.height += .002 * smooth(.015, .013, zip_) - .003 * np.exp(-(zip_ / .0022) ** 2); teeth = (zip_ < .0035) * 1.; c.colour[:] = mix(c.colour, np.broadcast_to(srgb('6c6552'), c.colour.shape) * (.5 + .5 * ridge(c.y / .003, 2))[..., None], teeth * .9)
    else: paint_number(c, x, z, rub, seed + 60)
    slow_part(c, f); return c
def s_of(c): return c.x / c.wide

def sleeve_chart(high, first, last, px, seed, torn):
    """first and last say which part of the arm it covers. Both ends in threads."""
    c = Chart(high, .46, px, seed); along = first + (last - first) * c.y / c.high; s = c.x / c.wide; under = np.exp(-((np.abs(s - .5)) / .16) ** 2); behind = np.exp(-((s - .75) / .2) ** 2)
    f = .0042 * heaps(c, .030, seed + 1, 16) * np.exp(-((along - 1.0) / .22) ** 2) * (.35 + .65 * under) + .0026 * folds(c.shape, .050 / px, seed + 5, 62, .8, 1.2) * smooth(-.1, .15, along) * smooth(1., .7, along) + .0026 * folds(c.shape, .044 / px, seed + 9, 74, .8, 1.2) * smooth(1.1, 1.3, along)
    f += .0034 * heaps(c, .022, seed + 13, -9) * smooth(1.45, 1.7, along) + .0040 * heaps(c, .026, seed + 17, 20) * under * np.exp(-((along - .15) / .18) ** 2) + .0012 * noise(c.shape, .05 / px, seed + 21); f = blur(f, .0015 / px) * smooth(0, .06, s) * smooth(1, .94, s); c.height += f
    marks = seam(c, c.wide * .5, seed + 31); edge = c.high - c.y; dust = .10 + .24 * smooth(.30, -.05, along) + .18 * np.exp(-((s - .02) / .12) ** 2) + .22 * np.exp(-((s - .98) / .12) ** 2) + .35 * smooth(.09, 0, edge); bleach = .40 * np.exp(-((along - 1.0) / .14) ** 2) * behind + .15
    drill(c, seed + 50, dust, .45 * under * np.exp(-((along - .05) / .15) ** 2), bleach); thread(c, marks)
    loose = smooth(.020, .002, edge + .004 * noise(c.shape, .004 / px, seed + 60)); strands = noise(c.shape, .0011 / px, seed + 61, 90, 12); c.height += .0007 * strands * loose; c.colour[:] = mix(c.colour, np.broadcast_to(srgb('76839a'), c.colour.shape) * (.72 + .22 * strands)[..., None], loose * .75)
    slow_part(c, f); return c

def leg_chart(half, side, px, seed):
    cut = Man.legs; wide, high = (.42, .99) if half == 'outer' else (.20, .78); c = Chart(high, wide, px, seed); top = cut.top if half == 'outer' else cut.crotch; z = top + (cut.end - top) * c.y / c.high; s = c.x / c.wide; f = trouser_folds(c, z, seed, half) * .55 * smooth(.37, .47, z)
    seat = np.exp(-((s - .82) / .16) ** 2 - ((z - .93) / .06) ** 2) * (half == 'outer'); knee = np.exp(-((s - .15) / .16) ** 2 - ((z - .50) / .06) ** 2) * (half == 'outer'); c.height += f; marks = []; c.height += (.0016 * smooth(.010, .007, np.abs(c.x - c.wide / 2)) - .0010 * np.exp(-((c.x - c.wide / 2 - .009) / .0028) ** 2)) * (half == 'outer')
    drill(c, seed + 50, .12 + .40 * smooth(.60, .36, z) + .40 * seat + .55 * knee, 0., .16 + .35 * knee + .15 * seat, DENIM); thread(c, marks); slow_part(c, f, .004); return c

def cloth_charts():
    a = Sheet(2048 // K); k = {}
    k['back'] = a.lay(trunk_chart(0, .00042 * K, 100), 0, 0); k['front'] = a.lay(trunk_chart(1, .0011 * K, 200), 0, 1448)
    k['sleeve_l'] = a.lay(sleeve_chart(.56, -.40, 1.78, .00062 * K, 300, False), 1160, 0); k['sleeve_r'] = a.lay(sleeve_chart(.33, -.40, .84, .00062 * K, 400, True), 1160, 920)
    x = 500
    for side in (1, -1): k['outer', side] = a.lay(leg_chart('outer', side, .00171 * K, 500 + side * 40), x, 1448); x += 266
    for side in (1, -1): k['inner', side] = a.lay(leg_chart('inner', side, .00171 * K, 700 + side * 40), x, 1470); x += 136
    return a, k

# ---- cut and sewn ----
def torn_edge(seed, deep):
    """A torn end round the arm: long rags and short ones."""
    r = rng(seed); at = np.sort(r.uniform(0, 2 * np.pi, 17)); h = r.uniform(-1, 1, 17) * np.r_[np.tile([1, .4], 8), 1]; at, h = np.r_[at - 2 * np.pi, at, at + 2 * np.pi], np.tile(h, 3); return lambda t: deep * np.interp(np.mod(t, 2 * np.pi), at, h)
def frayed(p, atlas, c, edge, way, weights, count, longest, seed):
    """Single threads hang out of a torn end."""
    r = rng(seed); n = len(edge)
    for _ in range(count):
        i = r.integers(0, n - 1); a = edge[i] + (edge[i + 1] - edge[i]) * r.random(); d = way[i] + r.normal(0, .35, 3); d /= np.linalg.norm(d); l = longest * r.uniform(.25, 1); q = np.linspace(0, 1, 5)[:, None]; path = a - way[i] * .004 + d * l * q + np.array([0, 0, -1]) * l * .4 * q ** 2 + r.normal(0, .12, 3) * l * q * (1 - q)
        w = as_one(weights, a); p.tube(path, .0007 * (1.1 - .6 * q[:, 0]), atlas, c, w, 3, along=.05, caps=False)

def lifted_by(P, c, flip, fade=None):
    h, w = P.shape[:2]; t, s = np.meshgrid(np.linspace(0, 1, h), np.linspace(0, 1, w), indexing='ij'); lift = sample(c.slow, t * (c.shape[0] - 1), s * (c.shape[1] - 1)); lift = lift if fade is None else lift * fade; return P + grid_normals(P, flip) * lift[..., None]

def suit(who, atlas, k):
    p = Piece(who.name + '_suit', 'cloth')
    for front, rows, cols in ((0, 104, 84), (1, 56, 52)):
        c = k['front' if front else 'back']; P, *_ = trunk_points(who, front, rows, cols); P = lifted_by(P, c, False); p.sheet(P, atlas, c, suit_weights, rolled=('top',), thick=.004)
    for side, name, last, deep, rows in ((1, 'sleeve_r', .80, .11, 56), (-1, 'sleeve_l', 1.70, .10, 92)):
        c = k[name]; jag = torn_edge(7 + side, deep); P, along, turn, s = sleeve_points(who, rows, 72, -.40, lambda t: last + jag(t)); out = ((P - P.mean(1, keepdims=True)) * grid_normals(P)).sum() > 0; near = smooth(0, .12, np.linspace(0, 1, rows))[:, None] * np.ones_like(s); P = lifted_by(P, c, not out, near); P = P + grid_normals(P, not out) * (.0020 * near)[..., None]
        P[:, -1] = P[:, 0]; Q = P * [side, 1, 1]; flip = out == (side < 0); p.sheet(Q, atlas, c, suit_weights, flip=flip, rolled=('bottom',), thick=.003)
        way = Q[-1] - Q[-3]; way /= np.linalg.norm(way, axis=1, keepdims=True); frayed(p, atlas, c, Q[-1], way, suit_weights, 34, .030, 11 + side)
        for half, cut in (('outer', outer), ('inner', inner)):
            c = k[half, side]; rows_, cols_ = (92, 34) if half == 'outer' else (64, 13); P, z, s = cut(who.legs, side, rows_, cols_); edge = np.minimum(smooth(0, .08, s), smooth(1, .92, s)); P = lifted_by(P, c, side < 0, edge); p.sheet(P, atlas, c, hip_weights, flip=side < 0, rolled=('bottom',), thick=.004)
    return p
