"""The hall of the temple, cut into the cliff by people who had only stone and patience.

    blender -b -P film_temple_hall.py                 builds, exports, takes the pictures
    blender -b -P film_temple_hall.py -- look [walk]  only the pictures

Whoever comes in walks along +Y here, which is -Z in the game: from outside the arch at y -9 to the niche at the end.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
from surfaces import *
from tiles import *
from bones import horned_skull, horns
from places import *

NAME = 'film_temple_hall'
STAGE = .64                                  # the raised floor before the niche and in it
NICHE = np.array([0, 7.75, STAGE])           # where the altar stands
SPRING, ROUND = 3.50, 1.42                   # the niche: where its vault begins, and how wide
BOWL = np.array([2.20, 3.30, 2.27])          # the rim of a fire bowl


# ------------------------------------------------------------------------------------------------ the rock
def vault(p, half, spring, y0, y1):
    """A passage with a round top."""
    side = np.where(p[:, 2] > spring, np.hypot(p[:, 0], p[:, 2] - spring), np.abs(p[:, 0])) - half
    return np.maximum(side, np.maximum(y0 - p[:, 1], p[:, 1] - y1))


def air(p):
    x, y, z = p.T; wide = 4.30 + .22 * np.sin(y * .7 + 1); r = ((np.abs(x) / wide) ** 2.7 + (np.abs(z - 2.0) / 4.85) ** 2.7 + 1e-9) ** (1 / 2.7); hall = np.maximum((r - 1) * 4.3, np.maximum(-6.35 - y, y - 6.95))
    d = blend(hall, vault(p, 1.78, 2.55, -8.4, -5.8), .25); d = np.minimum(d, np.maximum(y + 7.45 + .10 * np.maximum(z - 4.5, 0), np.abs(x) - 4.75 - .22 * np.maximum(-7.5 - y, 0)))
    d = np.minimum(d, np.minimum(vault(p, 2.30, 2.55, -9.5, -8.10), vault(p, 1.98, 2.55, -8.6, -7.55)));          # room for the stones of the arch
    d = np.minimum(d, vault(p, ROUND + .06, SPRING, 6.3, 8.95)); shaft = limb(p, (0, 8.15, 4.2), (.1, 7.25, 9.2), .68, .95); return blend(d, shaft, .3)


SIGNS = [  # middle, along, way to the rock, wide, high, quarter of the picture
    ((-2.95, 5.4, 2.62), (1, 0, 0), (0, 1, 0), 1.9, 1.9, (0, 0)), ((2.95, 5.4, 2.62), (1, 0, 0), (0, 1, 0), 1.9, 1.9, (1, 0)), ((0, -3.0, 3.10), (0, 1, 0), (-1, 0, 0), 2.5, 2.3, (0, 1)), ((0, .5, 3.05), (0, 1, 0), (-1, 0, 0), 2.1, 2.1, (1, 1)), ((0, -1.6, 3.05), (0, -1, 0), (1, 0, 0), 2.4, 2.2, (1, 0)), ((0, 1.4, 3.10), (0, -1, 0), (1, 0, 0), 2.4, 2.2, (0, 1))]


def dressed(p):
    """Where the rock has been smoothed for a painting."""
    out = np.zeros(len(p), np.float32)
    for c, a, w, wide, high, _ in SIGNS:
        q = p - vec(*c); d = np.maximum(np.abs(q @ vec(*a)) - wide * .40, np.abs(q[:, 2]) - high * .40); out = np.maximum(out, step(.38, -.05, d) * (q @ vec(*w) > .5))
    return out


def broken(p):
    """How the rock stands out from the plain shape: beds, broken faces, cracks, lumps."""
    warp = fbm(p * .5, 3, 5); bed = p[:, 2] * 1.55 + warp * .75; f = bed - np.floor(bed); shelf = step(0, .75, f) - step(.80, 1., f)
    a, b, who = cells(p * vec(1.15, 1.15, 1.5) + .25 * warp[:, None], 3); c, e, whose = cells(p * vec(3.3, 3.3, 4.4), 4); near = step(3.2, 1., np.hypot(p[:, 0], (p[:, 1] - 7.2) * .9)) * (p[:, 1] > 6.2)      # calmer about the niche
    d = .24 * fbm(p * .42, 3, 1) + .13 * (shelf - .5) + .20 * (who - .5) + .075 * (whose - .5) - .05 * step(.10, 0, b - a) - .02 * step(.12, 0, e - c) + .022 * fbm(p * 4.6, 4, 9); return d * (1 - .62 * near) * (1 - .80 * dressed(p))


def solid(p): return -(air(p) + broken(p) + .10)


def shell(size=.052, triangles=46000):
    low, high = np.array([-6.3, -10.8, -.45]), np.array([6.3, 9.7, 8.3]); v, q = field_quads(solid, low, high, size, (lambda p: -air(p), .75)); mid = v[q].mean(1)
    edge = ((mid < low + size * 1.3) | (mid > high - size * 1.6)).any(1); q = q[~edge]; mid = mid[~edge]; k = main_piece(len(v), q); q, mid = q[k], mid[k]
    # Only what can be reached by the eye: what hangs together with the hall.
    n = np.cross(v[q[:, 1]] - v[q[:, 0]], v[q[:, 2]] - v[q[:, 0]]); g = gradient(solid, mid[::400], .03)
    if (n[::400] * g).sum() < 0: q = q[:, ::-1]
    lv, lf = fewer(v, q, triangles); n = gradient(solid, lv, .035); p = Part(lv, lf, STUFF['cliff']); p.n = n; t = lv[lf]; fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); fn /= np.maximum(length(fn), 1e-9)[:, None]; m = t.mean(1)
    # Round the hall the picture runs along it and up over the vault; on the end walls it lies flat.
    ang = np.linspace(-math.pi, math.pi, 721); s, c = np.sin(ang), np.cos(ang); rr = 1 / ((np.abs(s) / 4.3) ** 2.7 + (np.abs(c) / 4.85) ** 2.7) ** (1 / 2.7); ring = np.r_[0, np.cumsum(np.hypot(np.diff(rr * s), np.diff(rr * c)))]
    hall = (m[:, 1] > -6.2) & (m[:, 1] < 6.7); thin = ~hall & (np.abs(m[:, 0]) < 2.6) & (m[:, 1] > -7.6); theta = np.arctan2(t[..., 0], t[..., 2] - 2.0); theta = np.where(np.abs(theta - theta[:, :1]) > math.pi, theta - np.sign(theta) * 2 * math.pi, theta); over = np.interp(theta, ang, ring) + np.where(np.abs(theta) > math.pi, (theta - np.clip(theta, -math.pi, math.pi)) * 4.5, 0)
    small = np.arctan2(t[..., 0], t[..., 2] - 2.4); small = np.where(np.abs(small - small[:, :1]) > math.pi, small - np.sign(small) * 2 * math.pi, small) * 1.9; flat = np.abs(fn[:, 1]) > .72; sidewall = ~hall & ~thin
    uv = np.stack([t[..., 1], np.where(hall[:, None], over, small)], -1); uv[flat] = np.stack([t[..., 0], t[..., 2]], -1)[flat]; k = sidewall & ~flat; uv[k] = np.stack([t[..., 1], t[..., 2]], -1)[k]; p.uv = (uv / ROCK).reshape(-1, 2); return p


# ------------------------------------------------------------------------------------------------ cut stone
def stonework():
    out = []; r = np.random.default_rng(2)
    def sign(p):      # the keystone over the way in: a sun that is also an eye
        x, z = p[:, 0], p[:, 2]; rad, ang = np.hypot(x, z), np.arctan2(z, x); line = np.minimum(np.abs(rad - .075), np.abs(rad - .028)); line = np.minimum(line, np.where((rad > .10) & (rad < .165), np.abs(((ang / (2 * math.pi) * 11) % 1) - .5) / 11 * 2 * math.pi * rad, 9)); return grooves(line, .011, .020) * step(-.3, -.36, p[:, 1])
    out += arch(1.62, 2.24, 2.50, -7.88, .95, 11, 100, 0., 300, sign, 4)
    out += arch(ROUND - .02, ROUND + .42, SPRING, 6.62, .50, 11, 160, STAGE, 200, None, 5)
    # Steps: broad slabs, each row a little uneven and hollowed by feet in the middle.
    for i in range(4):
        x = -3.35
        while x < 3.3:
            w = min(r.uniform(.95, 1.6), 3.4 - x); w = w if 3.4 - x - w > .5 else 3.4 - x; c = x + w / 2; tread = lambda p, c=c: .016 * np.exp(-((p[:, 0] + c) / .8) ** 2) * step(.05, .12, p[:, 2]); out.append(placed(cut((w - .012, .56, .30), 200 + len(out), 230, .009, 14, .03, tread), (c, 4.55 + .42 * i + .28, .16 * (i + 1) - .15 + r.uniform(-.006, .006)))); x += w
    for y, d in ((6.19 + .02, .76),):
        x = -3.35
        while x < 3.3: w = min(r.uniform(1., 1.7), 3.4 - x); w = w if 3.4 - x - w > .5 else 3.4 - x; out.append(placed(cut((w - .012, d, .24), 230 + len(out), 180, .008, 12, .025), (x + w / 2, y + d / 2 - .02, STAGE - .12 - .004))); x += w
    big = placed(cut((2.62, 1.98, .24), 260, 420, .004, 14, .03), (0, 7.93, STAGE - .12)); out.append(big)
    for s in (-1, 1): out.append(placed(cut((.40, 1.9, .24), 262 + s, 160, .006, 8), (s * 1.50, 7.92, STAGE - .125)))
    one = pillar(); out += [placed(again(p), (BOWL[0], BOWL[1], 0), turned(z=20)) for p in one] + [placed(again(p), (-BOWL[0], BOWL[1], 0), turned(z=-70)) for p in one]
    # Fallen stone along the walls, by the steps and outside.
    kinds = [cut((.42, .34, .27), 280 + i, 84, .02, 9, .09, edge=.03) for i in range(5)]
    for i in range(74):
        side = r.choice([-1, 1]); k = r.random()
        if k < .55: x, y = side * (4.0 - abs(r.normal(0, .28))), r.uniform(-6, 4.6)
        elif k < .75: x, y = side * r.uniform(3.35, 4.0), r.uniform(4.3, 6.8)
        else: x, y = side * r.uniform(2.45, 4.4), r.uniform(-10.4, -7.9)
        s = r.uniform(.25, .75) * (1.7 if r.random() < .15 else 1); b = again(kinds[int(r.integers(5))]); b.v *= vec(s * r.uniform(.8, 1.2), s, s * r.uniform(.8, 1.2)); b.uv = b.uv * s; out.append(placed(b, (x, y, ground(x, y) + .08 * s), turned(r.uniform(-25, 25), r.uniform(-25, 25), r.uniform(0, 360))))
    return out


# ------------------------------------------------------------------------------------------------ the floor
def flags(x, y):
    p = np.stack([x * 1.32, y * 1.32, np.zeros_like(x) + .5], 1); c = np.floor(p[:, :2]).astype(np.int32); a, b, who, tx, ty = (np.full(len(x), v, np.float32) for v in (9., 9., 0., 0., 0.))
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            h = _hash_(c[:, 0] + i, c[:, 1] + j); ox, oy = (h & np.uint32(1023)) / 1023. * .8 + .1, (h >> np.uint32(10) & np.uint32(1023)) / 1023. * .8 + .1; dx, dy = c[:, 0] + i + ox - p[:, 0], c[:, 1] + j + oy - p[:, 1]; d = np.hypot(dx, dy); near = d < a; b = np.where(near, a, np.minimum(b, d)); who = np.where(near, (h >> np.uint32(20) & np.uint32(1023)) / 1023., who); tx, ty = np.where(near, dx, tx), np.where(near, dy, ty); a = np.minimum(a, d)
    return b - a, who, tx, ty


def _hash_(i, j):
    import kit; return kit._hash(i, j, i * 0 + 3, 77)


def ground(x, y, parts=False):
    x, y = np.atleast_1d(np.asarray(x, np.float32)), np.atleast_1d(np.asarray(y, np.float32)); p = np.stack([x, y, x * 0], 1); gap, who, tx, ty = flags(x, y); lay = 2.0 + .5 * noise(p * .8, 6); path = step(lay + .25, lay - .1, np.abs(x) + (who - .5) * .9)
    soil = .030 * fbm(p * .9, 4, 3) + .010 * fbm(p * 5, 3, 7) + .16 * step(2.9, 4.4, np.abs(x)) * (y > -6.5) + .05 * step(-8.5, -10.5, y); stone = .012 + .030 * (who - .5) + .035 * (tx * np.cos(who * 40) + ty * np.sin(who * 40)) * .6 + .006 * fbm(p * 3, 3, 9) - .09 * step(.10, .0, gap) - .30 * (1 - path) - .05 * (who > .88)
    z = np.maximum(soil, stone); return (z, stone - soil) if parts else (z if len(z) > 1 else float(z[0]))


def floor():
    s = .043; xs, ys = np.arange(-5.7, 5.71, s), np.arange(-10.8, 4.95, s); x, y = np.meshgrid(xs, ys); x, y = x.ravel(), y.ravel(); z, _ = ground(x, y, True); q = grid_faces(len(ys), len(xs)); v, f = fewer(np.stack([x, y, z], 1).astype(np.float32), q, 17000); f = np.asarray(f)
    # Cut the ground along the line where stone meets soil.
    over = ground(v[:, 0], v[:, 1], True)[1]; up = over > 0; kinds = up[f]; many = kinds.sum(1); whole = (many == 0) | (many == 3); odd = f[~whole]; k = np.where(kinds[~whole].sum(1)[:, None] == 1, kinds[~whole], ~kinds[~whole]).argmax(1); r_ = np.arange(len(odd)); a, b, c = odd[r_, k], odd[r_, (k + 1) % 3], odd[r_, (k + 2) % 3]
    ends = np.sort(np.concatenate([np.stack([a, b], 1), np.stack([a, c], 1)]), 1); ends, back = np.unique(ends, axis=0, return_inverse=True); back = back.ravel(); p0, p1 = v[ends[:, 0]].copy(), v[ends[:, 1]].copy(); s0 = up[ends[:, 0]]
    for _ in range(12): half = (p0 + p1) / 2; same = (ground(half[:, 0], half[:, 1], True)[1] > 0) == s0; p0[same], p1[~same] = half[same], half[~same]
    half = (p0 + p1) / 2; half[:, 2] = ground(half[:, 0], half[:, 1], True)[0]; P, Q = len(v) + back[:len(a)], len(v) + back[len(a):]; v = np.concatenate([v, half.astype(np.float32)]); f = np.concatenate([f[whole], np.stack([a, P, Q], 1), np.stack([P, b, c], 1), np.stack([P, c, Q], 1)]); laid = np.concatenate([many[whole] == 3, up[a], up[b], up[b]])
    e = .03; zx = (ground(v[:, 0] + e, v[:, 1]) - ground(v[:, 0] - e, v[:, 1])) / (2 * e); zy = (ground(v[:, 0], v[:, 1] + e) - ground(v[:, 0], v[:, 1] - e)) / (2 * e); n = np.stack([-zx, -zy, np.ones(len(v))], 1); n /= length(n)[:, None]; out = []
    if np.cross(v[f[0, 1]] - v[f[0, 0]], v[f[0, 2]] - v[f[0, 0]])[2] < 0: f = f[:, ::-1]
    for mask, mat, size in ((laid, 'hewn', HEWN), (~laid, 'earth', EARTH)):
        g = f[mask]; used, back = np.unique(g, return_inverse=True); p = Part(v[used], back.reshape(-1, 3), STUFF[mat]); p.n = n[used].astype(np.float32); p.uv = (p.v[np.array(p.f)][..., :2] / size).reshape(-1, 2); out.append(p)
    return out


# ------------------------------------------------------------------------------------------------ wood and roots
def stakes():
    out, ties = [], []; r = np.random.default_rng(9); hemp = fibre('hemp', srgb('9a8055'), srgb('4c3a24'))
    for s in (-1, 1):
        feet = []
        for i, y in enumerate(np.arange(-5.35, 2.5, .40)):
            y += r.uniform(-.07, .07); x = s * (3.02 + r.uniform(-.06, .10)); h = r.uniform(1.75, 2.45); lean = math.radians(r.uniform(9, 19)); side = math.radians(r.normal(0, 4)); w = r.uniform(.048, .068); up = np.array([-s * math.sin(lean), math.sin(side), math.cos(lean)]); foot = np.array([x + s * .10, y, ground(x, y) - .12]); k = foot + up * h * .5 + np.array([s * r.uniform(-.03, .03), r.uniform(-.03, .03), 0]); end = foot + up * h; sharp = r.uniform(.22, .36)
            base = end - up * sharp; p = timber([foot, k, base], np.linspace(w * 1.12, w * .94, 6), 9, seed=i + (30 if s > 0 else 0)); m = 10; last = p.v[-m:].copy(); c0 = last[:-1].mean(0); g = np.arange(m) / 9 * 2 * math.pi; t = up; facet = np.cos((g * 5 / (2 * math.pi) % 1 - .5) * 2 * math.pi / 5); rings = [last]
            for u, k_ in ((.06, .90), (.52, .52), (1., .035)): rings.append(c0 + t * sharp * u + (last - c0) * k_ * (.86 / facet)[:, None])
            tipped = Part(np.concatenate(rings), grid_faces(4, m), p.mat, extra=np.ones(4 * m)); tipped.uv = (np.stack([np.tile(g / (2 * math.pi) * .5, 4), np.repeat([0, .02, .14, .27], m)], 1) + r.random(2))[np.array(tipped.f)].reshape(-1, 2); q = np.concatenate(rings) - np.repeat([c0 + t * sharp * u for u in (0, .06, .52, 1.)], m, 0); q = q - (q @ t)[:, None] * t; tipped.n = q / np.maximum(length(q), 1e-6)[:, None] + t * .18; tipped.n = (tipped.n / length(tipped.n)[:, None]).astype(np.float32); out += [p, tipped]
            feet.append((foot, up, w))
        for level in (.62, 1.38):       # two rails lashed across them
            pts = [f + u * (level + .12 + .05 * math.sin(i * 1.7 + level * 5)) / u[2] + np.array([-s * (w + .034), 0, 0]) for i, (f, u, w) in enumerate(feet)]
            for a in range(0, len(pts) - 2, 6): part = pts[a:a + 8]; way = part[-1] - part[0]; way /= length(way); line = [part[0] - way * .15, part[0], (part[0] + part[-1]) / 2 + np.array([0, 0, .02]), part[-1], part[-1] + way * .12]; out.append(timber(line, np.linspace(.034, .026, 12) * r.uniform(.9, 1.1), 7, seed=a + 60 + level))
            for i, (c, (f, u, w)) in enumerate(zip(pts, feet)):
                if r.random() < .78:
                    mid = c + np.array([s * w, 0, 0]); n = 25; g = np.linspace(0, 3 * 2 * math.pi, n); skew = np.array([0, .6 * (1 if i % 2 else -1), .8]); e = np.cross(skew, (1, 0, 0)); line = mid + np.cos(g)[:, None] * np.array([w + .040, 0, 0]) + np.sin(g)[:, None] * skew * (w + .012) + (np.linspace(-.022, .022, n))[:, None] * e; ties.append(tube(line, .0075, 3, hemp, caps=False))
    return out, ties


def roots(tree):
    """Roots that have come down the cliff at the left of the arch, and thin ones through the roof."""
    out = []; r = np.random.default_rng(31)
    def rock_at(x, z):
        hit = tree.ray_cast(Vector((x, -10.5, z)), Vector((0, 1, 0)))[0]; return hit.y if hit and hit.y < -6.3 else None
    def descend(x, z, w, long, drift, seed, free=0.):
        q = np.random.default_rng(seed); pts, y, vx, gone = [], None, drift, 0.
        while gone < long and z > -.1:
            f = rock_at(x, z); want = (f - w * .55) if f is not None else (y if y is not None else -8.); y = want if y is None else y + np.clip(want - y, -.16, .16); y = min(y, want + .02); pts.append((x, y - free * gone, z)); vx = vx * .75 + drift * .25 + q.normal(0, .22); vx -= 1.3 * step(-1.75, -1.28, np.array([x]))[0] * (z < 4.6); d = q.uniform(.17, .25); x += vx * d; x = min(x, -1.22) if z < 4.2 else x; z -= d * math.sqrt(max(.15, 1 - min(vx * vx, .8))); gone += d
        return np.array(pts)
    def grow(x, z, w, long, drift, seed, depth=0):
        pts = descend(x, z, w, long, drift, seed)
        if len(pts) < 4: return
        n = max(7, int(len(pts) * 1.35)); u = np.linspace(0, 1, n); out.append(timber(pts, w * np.interp(u, [0, .3, .8, 1], [1, .82, .42, .08]), 8 if w > .06 else 5 if w > .02 else 3, seed=seed))
        if depth < 2:
            for k in range(2 if depth == 0 else 1): i = int(r.uniform(.12, .85) * len(pts)); a = pts[i]; grow(a[0], a[2], w * r.uniform(.28, .5), long * r.uniform(.35, .65), r.choice([-1, 1]) * r.uniform(.2, .7), seed * 7 + k + 1, depth + 1)
    for i, (x, z, w, drift) in enumerate(((-3.9, 7.9, .115, .10), (-3.2, 8.0, .15, .16), (-2.6, 7.9, .10, -.12), (-2.1, 7.6, .085, .25), (-4.3, 7.0, .08, .22), (-1.0, 7.9, .07, -.30))): grow(x, z, w, r.uniform(6.5, 8.6), drift, 11 + i)
    # Thin roots that hang free in the way in, and down the shaft over the niche.
    for i in range(20):
        x = -1.58 + min(abs(r.normal(0, .30)), .62); z = 2.5 + math.sqrt(max(.05, 1.6 ** 2 - x * x)); l = r.uniform(.25, 1.25) * (1.5 if x < -.9 else .7); y = r.uniform(-7.8, -7.0); a = np.array([x, y, z + .05]); out.append(timber([a, a + np.array([r.normal(0, .06), r.normal(0, .05), -l * .5]), a + np.array([r.normal(0, .12), r.normal(0, .1), -l])], np.linspace(r.uniform(.006, .014), .0015, 7), 4, seed=80 + i))
    for i in range(18):
        a = r.uniform(0, 2 * math.pi); hit = tree.ray_cast(Vector((0, 7.6, 5.9)), Vector((math.cos(a), math.sin(a) * .8, r.uniform(-.1, .5))).normalized())[0]
        if hit is None: continue
        a = np.array(hit); l = r.uniform(.4, 1.3); inward = (np.array([0, 7.6, a[2]]) - a) * .25; out.append(timber([a - inward * .3, a + inward * .8 + np.array([0, 0, -l * .4]), a + inward + np.array([r.normal(0, .06), 0, -l])], np.linspace(r.uniform(.008, .022), .0015, 8), 5, seed=120 + i))
    return out


# ------------------------------------------------------------------------------------------------ bowls, skull, small things (baked on one picture)
def furnishings():
    out = [k for s in (-1, 1) for k in fire_bowl((s * BOWL[0], BOWL[1], BOWL[2]), 5 + s)]; hemp = fibre('hemp', srgb('9a8055'), srgb('4c3a24'))
    skull = horned_skull(.62, 2600, bone('old_bone', srgb('b7a27c'), srgb('4f3a22'))); out += [k.move((0, 6.52, SPRING + ROUND + .43), turned(x=62)) for k in [skull] + horns(.62)]
    for s in (-1, 1): out.append(tube(smooth_path([(s * .22, 6.50, 5.52), (s * .20, 6.42, 5.36), (s * .05, 6.36, 5.32)], 8), .012, 5, hemp))
    return out


def paintings(tree):
    """Red earth on the rock: patches that follow it closely."""
    out = []; m = signs_picture()
    def patch(origin, along, up, way, wide, high, quarter, n=20):
        u, w = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n)); a = np.array(origin) + (u.ravel() - .5)[:, None] * wide * np.array(along) + (w.ravel() - .5)[:, None] * high * np.array(up); pts, there = [], []
        for p in a: hit = tree.ray_cast(Vector(p), Vector(way), 5.2)[0]; there.append(hit is not None); pts.append(np.array(hit) - np.array(way) * .020 if hit else np.array(p) + np.array(way) * 1.6)
        v = np.array(pts); flat = v @ np.array(way); g = flat.reshape(n, n); lim = g.copy()
        for _ in range(2): b = np.pad(lim, 1, mode='edge'); lim = np.minimum(lim, np.minimum(np.minimum(b[:-2, 1:-1], b[2:, 1:-1]), np.minimum(b[1:-1, :-2], b[1:-1, 2:])) + .10)
        v = v + ((lim.ravel() - flat)[:, None] * np.array(way)); f = grid_faces(n, n); q, t = quarter; e = .012
        if np.cross(v[f[0, 1]] - v[f[0, 0]], v[f[0, 3]] - v[f[0, 0]]) @ np.array(way) > 0: f = f[:, ::-1]
        f = f[np.array(there)[f].all(1)]; p = Part(v, f, m, uv=np.stack([(q + e + u.ravel() * (1 - 2 * e)) / 2, (t + e + w.ravel() * (1 - 2 * e)) / 2], 1)); p.uv = np.asarray(p.uv)[np.array(p.f)].reshape(-1, 2); out.append(p)
    for c, a, w, wide, high, quarter in SIGNS: patch(c, a, (0, 0, 1), w, wide, high, quarter)
    return out


# ------------------------------------------------------------------------------------------------ one mesh, tinted by the light that never reaches it
def look_of(t, x, y, z, pos):
    """Shade in corners, dirt low down, soot over the bowls, damp and green under the opening."""
    big = t.noise(.55, 5, .6, pos); mid = t.noise(2.6, 6, .65, pos)
    wide, near = t.open(1.4, samples=24), t.open(.22, samples=16); shade = (wide ** 1.1 * .62 + .38) * (near * .5 + .5) * 1.12; B = 1 / BRIGHT
    kind = t.noise(.34, 4, .55, t.point(x + 20., y, z * 1.4)); beds = t.noise(.9, 4, .6, t.point(x * .25, y * .25, z * 2.4 + 5.)); c = t.mix((B, B * .96, B * .90), (B * .50, B * .47, B * .46), t.step(big * .6 + mid * .4, .40, .60)); c = t.mix(c, (B * 1.02, B * .66, B * .36), t.step(kind, .50, .62) * .75); c = t.mix(c, (B * .66, B * .72, B * .76), t.step(kind, .46, .36) * .6); c = t.mix(c, (B * .42, B * .33, B * .26), t.step(beds, .54, .64) * .5)
    run = t.noise(1., 5, .65, t.point(x * 2.6, y * 2.6, z * .22)); wall = t.step(z, .5, 1.4) * (1 - t.extra); lime = t.step(run, .565, .66) * t.step(t.noise(.42, 3, .5, t.point(x, y + 30., z * .5)), .44, .58) * wall; c = t.mix(c, (1., .95, .84), lime * .80)          # lime that has run down with the water
    foot = t.step(z + (mid - .5) * 1.1 + (run - .5) * 1.6, 1.25, .25); c = t.mix(c, (B * .24, B * .23, B * .20), foot * .78 * (1 - t.extra) * t.step(t.upward(), .80, .45))          # the damp foot of the walls
    away = (((x.abs() - float(BOWL[0])) ** 2. + (y - float(BOWL[1])) ** 2.) ** .5) + (mid - .5) * 1.3 + (run - .5) * .9; soot = t.step(away - (z - 2.4) * .42, 1.35, .05) * t.step(z, 2.3, 3.3); c = t.mix(c, (.055, .048, .044), soot * .92)          # widening as it rises
    fall = ((x ** 2. + (y - 7.4) ** 2.) ** .5); c = t.mix(c, (B * .60, B * .72, B * .42), t.step(fall + (big - .5) * 2., 2.4, .8) * t.step(z, 3.6, 5.2) * t.step(mid, .42, .58) * .75); c = t.mix(c, (B * .55, B * .66, B * .40), t.step(y, -6.8, -7.6) * t.step(mid * .6 + big * .4, .50, .60) * .6); c = t.mix(c, (B * 1.2, B * 1.1, B * .92), t.extra * .55)
    return t.times(c, shade)


S_ = STAGE; E = 1.6
VIEWS = {'front': ((0, 0, 1.9), (0, -9.9, 1.6), 21, (1600, 900)), 'three': ((1.2, 6, 1.5), (-1.7, -5.2, 2.1), 22, (1600, 900)), 'close': ((-.6, 7.6, 2.6), (1.0, 1.6, 1.6), 30, (1600, 900)), 'walk': ((0, 7, 1.9), (0, -3.5, 1.6), 24, (1600, 900)), 'bowl': ((2.2, 3.3, 1.7), (.6, 1.3, 1.6), 28, (1400, 1000)), 'roots': ((-2.6, -7.5, 3.0), (-.4, -10.7, 1.6), 24, (1200, 1200)), 'stakes': ((3.3, -1.0, 1.2), (.3, -3.4, 1.6), 26, (1500, 1000)), 'plain': ((0, 5, 2.2), (0, -5.6, 1.6), 20, (1600, 900))}
FIRE = [('POINT', (s * BOWL[0], BOWL[1], BOWL[2] + .28), (0, 0, 0), 330, (1, .62, .34), .14) for s in (-1, 1)]
LIGHTS = FIRE + [('SPOT', (.1, 7.15, 9.6), (0, 7.75, .6), 7000, (.95, .95, .88), 22), ('AREA', (2.5, -13, 7.), (-.5, -7, 2.), 1500, (.85, .90, 1), 5.), ('POINT', (0, -2.6, 4.6), (0, 0, 0), 130, (.72, .82, 1), .8), ('POINT', (0, 5.9, 2.9), (0, 0, 0), 60, (.95, .88, .75), .5)]

if not ARGS or ARGS[0] != 'look':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    STUFF.update(cliff=rock_tile(), hewn=hewn_tile(), earth=soil_tile(), timber=timber_tile()); print('tiles drawn', flush=True)
    rock_ = shell(); print('rock', len(rock_.f), rock_.v.min(0), rock_.v.max(0), flush=True); cutstone = stonework(); laid = floor(); wood_, ties = stakes(); count = lambda ps: sum(sum(len(f) - 2 for f in p.f) for p in ps); print('stone', count(cutstone), 'floor', count(laid), 'stakes', count(wood_), 'ties', count(ties), flush=True)
    whole = [rock_] + cutstone; vv, ff, at = [], [], 0
    for p in whole: vv.append(p.v); ff += [[int(i) + at for i in q] for q in p.f]; at += len(p.v)
    tree = BVHTree.FromPolygons(np.concatenate(vv).tolist(), ff); grown = roots(tree); marks = paintings(BVHTree.FromPolygons(rock_.v.tolist(), rock_.f)); small = furnishings() + ties; print('roots', count(grown), 'signs', count(marks), 'small', count(small), flush=True)
    hall = assemble('hall', [rock_] + cutstone + laid + wood_ + grown); art = assemble('signs', marks); gear = together('furnishings', small); unwrap(gear, 60, .002); bake(gear, 'furnishings', 1024, small={'orm': 512}); tint([hall], look_of)
    for o in (hall, art, gear):          # nothing may hang in the way of whoever walks in
        v = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', v); v = v.reshape(-1, 3)
        for q in {m.name: i for i, m in enumerate(o.data.materials)}.items(): ids = np.unique([j for f in o.data.polygons if f.material_index == q[1] for j in f.vertices]); w = v[ids]; k = w[(np.abs(w[:, 0]) < 3) & (w[:, 2] > .3) & (w[:, 2] < 3.5) & (w[:, 1] > -6) & (w[:, 1] < 6.5)]; print('IN THE WAY', o.name, q[0], len(k), (np.abs(k[:, 0]).min().round(2), k.min(0).round(2), k.max(0).round(2)) if len(k) else '')
    export(NAME, [hall, art, gear], quality=86, colours=True)
    print('NICHE FLOOR (game)', (0, STAGE, -NICHE[1]), 'BOWL RIMS (game)', (BOWL[0], BOWL[2], -BOWL[1]))
look(NAME, VIEWS, LIGHTS, world=(.4, .5, .65), power=.012, ground=None, samples=64, only=ARGS[1].split(',') if len(ARGS) > 1 else None)
