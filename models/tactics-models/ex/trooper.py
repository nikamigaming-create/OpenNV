"""The leather armour of a Brotherhood recruit: cream shirt, orange plates, a steel shell with ribs, two shoulder balls that differ."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mark1 import *
from man import TRUNK, lay, leg_points, edge_wear, stitches, sinew, trouser_folds, Cut
PX = .00092
CREAM, BLACK, BROWN = dict(tone='c9b48e', dark='7d6a4c'), dict(tone='2b2a29', dark='121211'), dict(tone=srgb('4a4036'), dark=srgb('211b15'), pale=srgb('7d6d59'))
ORANGE = dict(tone=srgb('a4641c'), deep=srgb('69390f'), pale=srgb('c08d47'))
PLAIN = dict(tone=srgb('7b7770'), dark=srgb('45423d'), bright=srgb('c2beb4'))
HIPS = Trunk(Cut.hips)

def paint(c, seed, look=ORANGE, wear=1., dirt=.6):
    """Paint over primer over steel: gone where it is knocked, dull and streaked where it is left."""
    sh, px = c.shape, c.px; big = fbm(sh, .12 / px, seed, 4); mid = fbm(sh, .016 / px, seed + 7, 5); fine = noise(sh, max(.0016 / px, 1.6), seed + 9); drip = noise(sh, .006 / px, seed + 11, 90, 9); cuts = scratches(sh, px, seed + 17, int(c.high * c.wide * 1100 * wear), .06, max(.0006, px * .7)); dents = smooth(1.5, 2.8, noise(sh, .022 / px, seed + 13)); c.height -= .0009 * dents
    near, wide = np.clip(c.hollow(max(.0018, px * 1.8)), -2, 2), np.clip(c.hollow(.006), -2, 2); high = np.clip(-near, 0, 2) * .6 + np.clip(-wide, 0, 2) * .6; low = np.clip(near, 0, 2) * .5 + np.clip(wide, 0, 2) * .6
    off = smooth(1.02, 1.22, high * .8 * wear + .38 * mid + .22 * big + .10 * fine); halo = smooth(.80, 1.02, high * .8 * wear + .38 * mid + .22 * big + .10 * fine) * (1 - off); bare = np.clip(np.maximum(off, smooth(.45, .9, cuts) * .9), 0, 1); c.height -= .00022 * bare
    grime = np.clip(smooth(.3, 1.6, low + .25 * mid) * .85 + dirt * smooth(.2, 1.7, big + .75 * drip) * .45, 0, .9); rust = smooth(.6, 1.6, low * .5 + mid * .8) * bare
    col = mix(np.broadcast_to(look['tone'], (*sh, 3)).copy(), np.broadcast_to(look['deep'], (*sh, 3)), np.clip(.30 + .26 * big + .10 * mid, 0, .9)); col = mix(col, np.broadcast_to(look['pale'], col.shape), np.clip(-wide * .22 + .06 * mid, 0, .4)); col = mix(col, np.broadcast_to(srgb('4a2412'), col.shape), halo * .7); metal = mix(np.broadcast_to(srgb('6f6b64'), (*sh, 3)).copy(), np.broadcast_to(srgb('b8b3a8'), (*sh, 3)), np.clip(high * .5, 0, 1)); col = mix(col, mix(metal, np.broadcast_to(srgb('5e3a20'), col.shape), rust * .7), bare); col = mix(col, np.broadcast_to(srgb('1f1810'), col.shape), grime * (1 - bare * .5))
    c.colour[:] = np.clip(col * (1 + .05 * fine)[..., None], .004, .9); c.rough[:] = np.clip(.52 + .07 * mid - .16 * bare + .3 * grime, .26, .95); c.metal[:] = np.clip(.85 * bare * (1 - .6 * rust) * (1 - .6 * grime), 0, 1)
def tint(c, where, tone, strength=.9): c.colour[:] = mix(c.colour, np.broadcast_to(srgb(tone), c.colour.shape) * (1 + .12 * noise(c.shape, .010 / c.px, c.seed + 71))[..., None], where * strength)
def band_of(c, where, finish, seed):
    """Another finish inside a drawn place."""
    q = Chart(c.high, c.wide, c.px, seed); q.height[:] = c.height; finish(q, seed)
    for a in ('colour', 'rough', 'metal'): v = getattr(c, a); v[:] = mix(v, getattr(q, a), where)
def bright(c, seed, **k): steel(c, seed, PLAIN, metal=.85, **k)

# ---- trunk ----
def chest(t, s): phi = np.pi / 2 - np.pi * s; top = 1.355 + .070 * np.abs(S_(phi)) ** 2; z = top + (1.235 - top) * t; P = TRUNK.ring(phi, z, .016 + .010 * S_(np.pi * t)); P[..., 1] += .012 * np.exp(-(((P[..., 0] - .085) / .06) ** 2 + ((z - 1.34) / .06) ** 2)) * (P[..., 1] > 0); return P
def draw_chest(c, P):
    x, y, w, h = c.x, c.y, c.wide, c.high; rim(c, .008, .0032, left=False, right=False); [groove(c, y - h * k, .0022, .0030) for k in (.40, .70)]; [groove(c, x - w * k, .0020, .0026) for k in (.02, .30, .70, .98)]; rivets(c, (.02, h * .18), (w - .02, h * .18), .043, r=.0044, high=.0028); rivets(c, (.03, h * .86), (w - .03, h * .86), .043, r=.0044, high=.0028); slots(c, w * .82, h * .55, .060, .0046, 3); bright(c, c.seed, dirt=.7)
def ribs(t, s): z = 1.262 - .222 * t; phi = np.pi / 2 - np.pi * s; q = t * 5; k = q - np.floor(np.clip(q, 0, 4.999)); P = TRUNK.ring(phi, z, 0.); n = np.stack([C_(phi), S_(phi), 0 * phi], -1); return P + n * (.0125 + .010 * S_(np.pi * np.clip(k, 0, 1)) ** .7)[..., None]
def draw_ribs(c, P):
    q = c.y / c.high * 5; k = q - np.floor(q); x, w = c.x, c.wide; c.height += .0030 * smooth(0, .08, k) * smooth(1, .90, k); c.occ *= 1 - .55 * np.maximum(smooth(.07, 0, k), smooth(.93, 1, k))
    for i in range(5):
        y = c.high * (i + .5) / 5; raised(c, rect(x, c.y, .033, y, .050, .030, .007), .0055); groove(c, rect(x, c.y, .033, y, .036, .017, .004), .0012, .0016); raised(c, rect(x, c.y, .098, y, .050, .028, .007), .0040); rivet(c, .098, y, .0045, .0026); raised(c, rect(x, c.y, w * .52, y, .030, .036, .004), .0035); rivet(c, w * .52, y - .008, .0036, .0022); rivet(c, w * .52, y + .008, .0036, .0022)
    bright(c, c.seed, dirt=.9, wear=1.1)
def sash_line(front):
    pts = [(.108, 1.572), (.122, 1.535), (.105, 1.475), (.045, 1.415), (-.045, 1.355), (-.135, 1.298), (-.215, 1.250), (-.262, 1.222)] if front > 0 else [(.108, 1.572), (.124, 1.530), (.110, 1.470), (.045, 1.400), (-.045, 1.335), (-.135, 1.285), (-.215, 1.248), (-.262, 1.222)]
    line, _ = spline([(x, 0, z) for x, z in pts], 90); return line
def sash(front):
    L = sash_line(front); way = np.gradient(L, axis=0); way /= np.linalg.norm(way, axis=1, keepdims=True)
    def shape(t, s):
        at = np.linspace(0, 1, 90); x, z = (np.interp(s, at, L[:, i]) for i in (0, 2)); dx, dz = (np.interp(s, at, way[:, i]) for i in (0, 2)); wide = .128 * smooth(-.15, .22, s) * (1 - .10 * smooth(.7, 1, s)); o = (t - .5) * wide; X, Z = x + dz * o, z - dx * o; Z = np.minimum(Z, 1.583); P = TRUNK.at(X, Z, front, .030 + .006 * S_(np.pi * t)); top = smooth(1.50, 1.56, Z)[..., None]; return P + np.array([.0, 0, .006]) * top - np.array([.010, 0, .010]) * smooth(1.44, 1.52, Z)[..., None]
    return shape
def draw_sash(c, P):
    x, y, w, h = c.x, c.y, c.wide, c.high; rim(c, .010, .0036, left=False, right=False); raised(c, rect(x, y, w * .36, h * .5, w * .34, h * .60, .014), .0026); raised(c, rect(x, y, w * .76, h * .5, w * .26, h * .60, .014), .0026); groove(c, x - w * .57, .0022, .0032); rivets(c, (.03, .019), (w - .02, .019), .036, r=.0042, high=.0026); rivets(c, (.03, h - .019), (w - .02, h - .019), .036, r=.0042, high=.0026); paint(c, c.seed); edge = np.minimum(y, h - y); band_of(c, smooth(.0125, .0110, edge), lambda q, s: bright(q, s), c.seed + 5)
def waist(t, s): z = 1.052 - .062 * t; phi = np.pi / 2 - np.pi * s; return HIPS.ring(phi, z, .017 + .004 * S_(np.pi * t))
def draw_waist(c, P):
    x, y, w, h = c.x, c.y, c.wide, c.high; leather(c, srgb('2a2623'), srgb('100e0d'), srgb('6b6054'), c.seed, .5); edge_wear(c, srgb('6b6054'), False)
    for u in (.115, .175, .235): d = np.hypot(x - u, y - h / 2); c.height += .0022 * np.exp(-((d - .0060) / .0016) ** 2) - .002 * smooth(.005, .004, d); c.metal[:] = np.maximum(c.metal, smooth(.0085, .0075, d)); c.colour[:] = mix(c.colour, np.broadcast_to(srgb('8b8274'), c.colour.shape), smooth(.0085, .0075, d) * smooth(.0045, .0052, d))
def rump_(t, s): return rump(t * .9, s) + np.array([0, 0, .002])
def shirt(t, s): return TRUNK.ring(np.pi * (1.5 - 2 * s), 1.580 - .56 * t, .0065)
def collar(t, s): phi = np.pi * (1.5 - 2 * s); open_ = np.exp(-((phi - np.pi / 2) / .34) ** 2); r = .080 + .020 * t ** 1.5 + .006 * S_(np.pi * t); return np.stack([r * C_(phi), r * 1.06 * S_(phi) - .012 + .012 * t * S_(phi), 1.598 - .100 * t - .040 * open_ * (1 - t)], -1)

# ---- shoulders: a ball on each, laid out from its middle, its middle looking up from the arm ----
def ball(size, arm=100., neck=84., side=104.):
    d, u, f = frame(ARM0, ELBOW); f = f if f[1] > 0 else -f; pole = u * .95 - d * .10; pole /= np.linalg.norm(pole); e1 = d - pole * d.dot(pole); e1 /= np.linalg.norm(e1); mid = ARM0 + d * .012 + u * .012
    def shape(t, s):
        a, b = 2 * s - 1, 2 * t - 1; x, y = a * np.sqrt(1 - b * b / 2), b * np.sqrt(1 - a * a / 2); r = np.hypot(x, y); k = np.divide(x, r, out=np.zeros_like(r), where=r > 1e-9); far = np.radians(side * (1 - k * k) + np.where(k > 0, neck if False else arm, neck) * k * k); th = far * r; q = np.divide(y, r, out=np.zeros_like(r), where=r > 1e-9); flare = 1 + .05 * smooth(.86, 1, r)
        return mid + size * flare[..., None] * (pole * (C_(th) * 1.02)[..., None] + e1 * (S_(th) * k)[..., None] + f * (S_(th) * q * 1.05)[..., None])
    return shape
def ball_marks(c):
    a, b = 2 * c.x / c.wide - 1, 2 * c.y / c.high - 1; x, y = a * np.sqrt(1 - b * b / 2), b * np.sqrt(1 - a * a / 2); r = np.hypot(x, y); return x, y, r, np.arctan2(y, x)
def ball_bolts(c, at, n, r=.0050, turn=0.):
    x, y, q, _ = ball_marks(c)
    for i in range(n): g = 2 * np.pi * i / n + turn; j, k = np.unravel_index(np.hypot(x - at * math.cos(g), y - at * math.sin(g)).argmin(), c.shape); rivet(c, k * c.px, j * c.px, r, .0032)
def draw_ball_right(c, P):
    x, y, r, g = ball_marks(c); long = c.wide / 2; c.height += .0040 * smooth(.012, 0, np.abs(r - .905) * long - .004) - .0026 * np.exp(-((r - .80) * long / .0022) ** 2); c.height += .0034 * smooth(.0015, -.0015, (r - .46) * long) - .0030 * np.exp(-((r - .46) * long / .0020) ** 2); seam = np.where(r > .46, np.abs(y) * long, 9); c.height -= .0026 * np.exp(-(seam / .0020) ** 2) * (r < .80); ball_bolts(c, .905, 18); ball_bolts(c, .63, 8, .0058, .39)
    c.height += .0016 * smooth(.001, -.001, (r - .34) * long); paint(c, c.seed, wear=1.15); band_of(c, smooth(.835, .85, r), lambda q, s: bright(q, s, wear=1.2), c.seed + 3)
    # A round blue badge: a ring, three cogs and a bar, painted by hand and rubbed.
    rub = smooth(-2.0, -.7, fbm(c.shape, .010 / c.px, c.seed + 41, 5)); aa = 1.2 * c.px / long; inside = lambda d: smooth(aa, -aa, d); teeth = .026 * smooth(-.25, .25, np.cos(g * 10)); wheel_ = np.maximum(r - .195 - teeth, .125 - r); wing = np.maximum(np.abs(y) - .030 - .10 * np.clip(np.abs(x) - .02, 0, 1), np.abs(x) - .285); sword = np.maximum(np.abs(x) - .017, np.abs(y) - .285); light = np.maximum.reduce([inside(wheel_), inside(sword), inside(np.maximum(wing, .205 - np.abs(x))), inside(np.abs(r - .318) - .010)]); field = inside(r - .335) * rub
    tint(c, field, '27406e', .95); tint(c, light * field, 'b9b19c', .92); c.metal *= 1 - field * .8; c.rough[:] = mix(c.rough, np.full(c.shape, .5), field * .6)
def draw_ball_left(c, P):
    x, y, r, g = ball_marks(c); long = c.wide / 2; c.height += .0040 * smooth(.012, 0, np.abs(r - .905) * long - .004) - .0026 * np.exp(-((r - .80) * long / .0022) ** 2); c.height -= .0030 * np.exp(-((np.abs(y) - .30) * long / .0020) ** 2) * (r < .80); c.height += .0030 * smooth(.0015, -.0015, (np.abs(y) - .10) * long) * (r < .74); ball_bolts(c, .905, 18); [rivet(c, long * (1 + k), long, .0052, .003) for k in (-.55, -.28, 0, .28, .55)]; bright(c, c.seed, wear=1.2, dirt=.6); band_of(c, smooth(-.60, -.63, x) * smooth(.84, .82, r), lambda q, s: paint(q, s), c.seed + 3)
def black(c, seed, **k):
    slow = canvas(c, seed, **BLACK, **k); lum = c.colour.mean(2, keepdims=True); c.colour[:] = np.clip(srgb('2b2927') * (.35 + .9 * np.clip(lum / .03, 0, 1.5)), .003, .5); return slow
def draw_sleeve(c):
    l = -.02 + .505 * c.y / c.high; canvas(c, c.seed, **CREAM); q = Chart(c.high, c.wide, c.px, c.seed + 9); black(q, c.seed + 9, bands=(.0035, .016)); k = smooth(.262, .266, l); f = c.height * (1 - k) + (q.height + .001) * k - .003 * np.exp(-((l - .264) / .003) ** 2); f += .0065 * np.exp(-((l - .21) / .05) ** 2) * folds(c.shape, .024 / c.px, c.seed + 4, 6, 1.1) + .0045 * folds(c.shape, .045 / c.px, c.seed + 5, 64) * (1 - k); c.height[:] = f; c.colour[:] = mix(c.colour, q.colour, k); c.slow = blur(f, .0024 / c.px).astype(np.float32); return c
def draw_shirt(c):
    canvas(c, c.seed, **CREAM); c.height += .0050 * folds(c.shape, .055 / c.px, c.seed + 4, 78) + .0035 * folds(c.shape, .040 / c.px, c.seed + 6, 25); m = [stitches(c, c.wide * k, .006, .0040, .0009, seed=c.seed + i) for i, k in enumerate((.32, .68))]; [sinew(c, *q, tone=srgb('8f7c5a')) for q in m]; sweat = smooth(.4, 1.6, fbm(c.shape, .10 / c.px, c.seed + 8, 4)); tint(c, sweat, '8a744f', .45); c.slow = blur(c.height, .0024 / c.px).astype(np.float32); return c
def cup_draw(c, P): draw_cup(c, P); band_of(c, np.ones(c.shape), lambda q, s: bright(q, s, wear=1.3), c.seed + 2)
def fore(c, P): x, y, w, h = c.x, c.y, c.wide, c.high; raised(c, rect(x, y, w * .5, h * .50, w * .32, h * .66, .012), .0042); [groove(c, y - h * k, .0020, .0030) for k in (.36, .64)]; [groove(c, x - w * k, .002, .0026) for k in (.16, .84)]; rim(c, .008, .0034, left=False, right=False); [rivets(c, (w * u, h * .22), (w * u, h * .80), .036, r=.0042, high=.0026) for u in (.37, .63)]; bright(c, c.seed, dirt=.9, wear=1.1)

# ---- legs ----
def lifted(z, phi, lift): a = leg_points(LEG, np.minimum(z, .95), phi, 1); a[..., 2] = z; return a + np.stack([C_(phi), S_(phi), 0 * phi], -1) * np.asarray(lift)[..., None]
def cod_(t, s): z = 1.002 - .195 * t; x = (.082 - .050 * t ** 1.1) * s; w, k, f = np.moveaxis(curve(LEG.hips, z), -1, 0); y = f + .020 + .020 * S_(np.pi * t * .85) - 1.1 * x ** 1.7 - .035 * t ** 3; return np.stack([x, y, z], -1)
def draw_cod_(c, P): x, y, w, h = c.x, c.y, c.wide, c.high; raised(c, rect(x, y, 0, h * .42, w * 1.25, h * .52, .012), .0036); groove(c, y - h * .78, .0024, .003); rim(c, .008, .0034, left=False); rivet(c, w * .80, h * .12, .0048, .003); rivet(c, w * .74, h * .5, .0048, .003); paint(c, c.seed, wear=1.1)
def sling(t, s): phi = np.radians(100 - 118 * s); zc = .842 + .155 * smooth(-.05, .95, s) ** 1.0; wide = .040 + .022 * smooth(0, .8, s); return lifted(zc + wide * (.5 - t), phi, .0165 + .007 * S_(np.pi * t))
def draw_sling(c, P): x, y, w, h = c.x, c.y, c.wide, c.high; rim(c, .007, .0032); groove(c, y - h * .5, .0020, .0026); rivets(c, (.02, h * .26), (w - .02, h * .26), .045, r=.0040, high=.0026); paint(c, c.seed)
def cuisse(t, s): phi = np.radians(160 - 268 * s); z = .800 - .205 * t + .045 * np.exp(-((np.degrees(phi) - 10) / 45) ** 2) * (1 - t); edge = np.minimum(smooth(0, .10, s), smooth(1, .90, s)); return lifted(z, phi, .009 + (.013 + .006 * S_(np.pi * t)) * edge)
def draw_cuisse(c, P):
    x, y, w, h = c.x, c.y, c.wide, c.high; band = np.abs(y - h * .47) - .018; raised(c, rect(x, y, w * .45, h * .20, w * .55, h * .24, .012), .0030); raised(c, rect(x, y, w * .45, h * .76, w * .55, h * .28, .012), .0030); raised(c, band, .0050); rim(c, .008, .0034); rivets(c, (.03, h * .47), (w - .03, h * .47), .040, r=.0046, high=.0030); [rivets(c, (.018, h * a), (w - .018, h * a), .052, r=.0040, high=.0024) for a in (.055, .945)]; slots(c, w * .62, h * .76, .045, .0042, 3); paint(c, c.seed, wear=1.1); band_of(c, smooth(.001, -.001, band), lambda q, s: bright(q, s), c.seed + 3)
def garter(t, s): phi = np.radians(-90 + 360 * s); return lifted(.602 - .030 * t, phi, .0125 + .003 * S_(np.pi * t))
def draw_strap(c, P=None): leather(c, srgb('2f2a25'), srgb('141110'), srgb('75685a'), c.seed, .45); edge_wear(c, srgb('75685a'))
def knee_(t, s): z = .592 - .165 * t; phi = np.radians(166 - 152 * s); x, y = 2 * s - 1, 2 * t - 1; r = np.clip(np.hypot(x * .95, y), 0, 1); return lifted(z, phi, .012 + .036 * np.sqrt(np.clip(1 - r ** 2.4, 0, 1)))
def draw_knee(c, P):
    u, v = (c.x / c.wide * 2 - 1) * .95, c.y / c.high * 2 - 1; r = np.hypot(u, v); d = (r - .74) * c.high / 2; ring_ = np.abs(d) - .0065; raised(c, ring_, .0060); q = ridge(v * 3.5 + .5, 1.6) * (r < .66); c.height += .0030 * q; [rivet(c, c.wide / 2 * (1 + .74 / .95 * math.cos(a)), c.high / 2 * (1 + .74 * math.sin(a)), .0040, .0026) for a in np.arange(8) * math.pi / 4]; rim(c, .006, .0022)
    fine = fbm(c.shape, .02 / c.px, c.seed, 5); worn = smooth(.3, 1.4, -np.clip(c.hollow(.004), -2, 2) + .5 * fine); c.colour[:] = mix(np.broadcast_to(srgb('1d1c1b'), (*c.shape, 3)).copy(), np.broadcast_to(srgb('5a5550'), (*c.shape, 3)), worn * .55); c.rough[:] = .70 - .12 * worn; band_of(c, np.maximum(smooth(.001, -.001, ring_), smooth(.90, .93, np.maximum(np.abs(u) / .95, np.abs(v)))), lambda q, s: bright(q, s, wear=1.3), c.seed + 3)
def shin(t, s): phi = np.radians(172 - 164 * s); z = .432 - .262 * t + .028 * S_(phi) ** 3 * (1 - t); edge = np.minimum(smooth(0, .12, s), smooth(1, .88, s)); keel = .008 * np.exp(-((np.degrees(phi) - 90) / 13) ** 2); return lifted(z, phi, .010 + (.016 - .004 * t) * edge + keel + .006 * smooth(.9, 1, t))
def draw_shin(c, P): x, y, w, h = c.x, c.y, c.wide, c.high; raised(c, rect(x, y, w * .5, h * .50, w * .56, h * .74, .016), .0034); strip = np.abs(x - w / 2) - .011; raised(c, np.maximum(strip, np.abs(y - h * .5) - h * .40), .0040); rim(c, .008, .0034); [rivets(c, (w * u, h * .10), (w * u, h * .92), .044, r=.0040, high=.0026) for u in (.12, .88)]; paint(c, c.seed, wear=1.15, dirt=.9); band_of(c, smooth(.001, -.001, np.maximum(strip, np.abs(y - h * .5) - h * .40)), lambda q, s: bright(q, s), c.seed + 3)
def calf(t, s): phi = np.radians(2 - 184 * s); z = .455 - .270 * t; q = t * 4; k = q - np.floor(np.clip(q, 0, 3.999)); return lifted(z, phi, .0095 + .012 * (1 - k * .55) * smooth(0, .06, np.minimum(s, 1 - s) + .02))
def draw_calf(c, P): q = c.y / c.high * 4; k = q - np.floor(q); c.height += .0032 * smooth(0, .07, k) * smooth(1, .92, k); c.occ *= 1 - .5 * smooth(.93, 1, k); [rivets(c, (.018, c.high * (i + .45) / 4), (c.wide - .018, c.high * (i + .45) / 4), .046, r=.0042, high=.0026) for i in range(4)]; bright(c, c.seed, dirt=1., wear=1.1); band_of(c, smooth(.98, 1.0, q) * smooth(2.0, 1.98, q) * 0 + smooth(1., .98, q), lambda q_, s: paint(q_, s), c.seed + 3)
def ankle(t, s): phi = np.radians(-90 + 360 * s); return lifted(.182 - .070 * t, phi, .015 + .006 * S_(np.pi * t) + .008 * t)
def draw_ankle(c, P): x, y, w, h = c.x, c.y, c.wide, c.high; rim(c, .008, .0034, left=False, right=False); [raised(c, rect(x, y, w * u, h * .5, .040, h * .56, .006), .0034) for u in (.25, .75)]; rivets(c, (.03, h * .5), (w - .03, h * .5), .0425, r=.0046, high=.0028); paint(c, c.seed, dirt=1.)
def lames(Y): q = (Y - .000) / .036; k = q - np.floor(q); return smooth(0, .10, k) * (1 - .62 * k), k
def boot_(t, s):
    P = boot(t, s); Y, Z = P[..., 1].copy(), P[..., 2].copy(); over = smooth(.034, .055, Z); high, _ = lames(Y); P[..., 0] = .102 + (P[..., 0] - .10) * (.97 - .07 * smooth(.12, .19, Y) - .10 * smooth(.02, -.10, Y) + .05 * high * smooth(-.01, .02, Y) * over); P[..., 2] += (.0110 * high - .022 * smooth(.05, .19, Y)) * smooth(-.01, .03, Y) * over; P[..., 1] -= .022 * smooth(.12, .19, Y) * smooth(.050, .10, Z); return P
def draw_boot_(c, P):
    Y, Z = P[..., 1], P[..., 2]; c.height += .0075 * smooth(.033, .030, Z); groove(c, Z - .036, .0020, .003); tread = ridge(Y / .024, 5); c.height -= .005 * smooth(.016, .012, Z) * (1 - tread); toe = smooth(-.012, .0, Y) * smooth(.036, .042, Z); high, k = lames(Y); c.height += .0060 * high * toe; c.occ *= 1 - .6 * toe * np.maximum(smooth(.10, 0, k), smooth(.94, 1, k)); strap_ = np.abs(Z - .108) - .012; raised(c, np.where(Y < .03, strap_, 9), .0032); leather(c, BROWN['tone'], BROWN['dark'], BROWN['pale'], c.seed, .45, 1.2); rubbed = toe * smooth(.06, .14, k) * smooth(.34, .16, k) * smooth(-.6, .6, fbm(c.shape, .010 / c.px, c.seed + 3, 4)); tint(c, rubbed, '978670', .6); tint(c, smooth(.036, .034, Z), '1a1714', .85); mud = smooth(.09, .01, Z + .02 * fbm(c.shape, .03 / c.px, c.seed + 5, 4)); tint(c, mud, '5d4b35', .4); c.metal[:] = 0

THIGH, SHINB = one(R_Thigh=1), one(R_Calf=1)
def sling_weights(p): return {'Bip01 Pelvis': .92 - .45 * smooth(.06, .17, p[:, 0]), 'Bip01 R Thigh': .08 + .45 * smooth(.06, .17, p[:, 0])}
TORSO = lambda p: torso(p)
BOTH = [Plate('chest', chest, .19, .44, draw_chest, 14, 40, TORSO, (0, 0, 1.3), ('top', 'bottom')), Plate('ribs', ribs, .225, .42, draw_ribs, 46, 36, TORSO, (0, .03, 1.15), ('top', 'bottom')), Plate('waist', waist, .064, .53, draw_waist, 6, 40, one(Pelvis=.8, Spine=.2), (0, .02, 1.02), ('top', 'bottom')),
    Plate('lame', lame(.128, .060, .088, .080, 152), .064, .42, draw_lame, 5, 28, UP, ARM0 + [.13, 0, -.08]), Plate('elbow', elbow, .14, .20, cup_draw, 12, 14, one(R_UpperArm=.5, R_Forearm=.5), ELBOW), Plate('vambrace', vambrace, .19, .38, fore, 14, 30, FORE, (ELBOW + WRIST) / 2, ('top', 'bottom')),
    Plate('cod', cod_, .21, .095, draw_cod_, 16, 10, one(Pelvis=1), (0, 0, .9), ('bottom', 'right', 'top')), Plate('sling', sling, .062, .34, draw_sling, 8, 34, sling_weights, (.10, .02, .9)), Plate('rump', rump_, .17, .17, lambda c, P: (rim(c, .008, .003, left=False), leather(c, srgb('2a2623'), srgb('100e0d'), srgb('6b6054'), c.seed, .4)), 9, 10, one(Pelvis=.75, R_Thigh=.25), (0, 0, .9), ('bottom', 'right')),
    Plate('cuisse', cuisse, .23, .47, draw_cuisse, 18, 36, THIGH, (.10, .02, .70)), Plate('garter', garter, .032, .56, draw_strap, 4, 34, THIGH, (.10, .02, .59), ('top', 'bottom')), Plate('knee', knee_, .19, .22, draw_knee, 18, 22, one(R_Thigh=.5, R_Calf=.5), (.10, .0, .51)),
    Plate('shin', shin, .28, .26, draw_shin, 18, 24, SHINB, (.10, -.01, .30)), Plate('calf', calf, .28, .27, draw_calf, 34, 22, SHINB, (.10, 0, .32)), Plate('ankle', ankle, .075, .44, draw_ankle, 7, 34, one(R_Calf=.6, R_Foot=.4), (.10, -.01, .14), ('top', 'bottom')), Plate('boot', boot_, .19, .70, draw_boot_, 34, 96, boot_weights, (.10, .03, .06), ('top',))]
SASHES = [Plate('sash_front', sash(1), .135, .52, draw_sash, 10, 54, TORSO, (0, 0, 1.35), ('top', 'bottom')), Plate('sash_back', sash(-1), .135, .52, draw_sash, 10, 54, TORSO, (0, 0, 1.35), ('top', 'bottom'))]
BALLS = {1: Plate('ball_right', ball(.152), .44, .44, draw_ball_right, 32, 32, pauldron_weights, ARM0 + [.03, 0, -.02]), -1: Plate('ball_left', ball(.148), .44, .44, draw_ball_left, 32, 32, pauldron_weights, ARM0 + [.03, 0, -.02])}
SHIRT = Plate('shirt', shirt, .56, 1.0, None, 32, 48, TORSO, (0, .02, 1.25), ()); SLEEVE = Plate('sleeve', sleeve, .505, .40, None, 54, 20, sleeve_weights, ELBOW, ()); COLLAR = Plate('collar', collar, .10, .56, None, 14, 40, lambda p: {'Bip01 Neck': smooth(1.60, 1.52, p[:, 2]) * .5 + .3, 'Bip01 Spine2': smooth(1.56, 1.50, p[:, 2]) * .2 + .0001, 'Bip01 Head': smooth(1.54, 1.61, p[:, 2]) * .35}, (0, 0, 1.55), ('top',), .006)

def charts():
    k = {}
    for i, p in enumerate(BOTH + SASHES + list(BALLS.values())): k[p.name] = p.chart(PX, 400 + i * 41)
    k['shirt'] = draw_shirt(Chart(.56, 1.0, PX * 1.15, 901)); k['sleeve'] = draw_sleeve(Chart(.505, .40, PX, 957)); c = Chart(.10, .56, PX, 990); canvas(c, 990, **CREAM); c.height += .0060 * folds(c.shape, .026 / PX, 77, 4, 1.3); c.slow = blur(c.height, .002 / PX).astype(np.float32); k['collar'] = c
    for half in ('outer', 'inner'):
        wide, high = (.40, .90) if half == 'outer' else (.17, .72); c = Chart(high, wide, PX * 1.2, 1200 + len(k)); top = LEG.top if half == 'outer' else LEG.crotch; Z = top + (LEG.end - top) * c.y / high; black(c, c.seed); c.height += trouser_folds(c, Z, c.seed, half) * .8; near = np.exp(-((Z - .50) / .07) ** 2); c.height += near * .004 * ridge(c.y / .018, 2.2); c.slow = blur(c.height, .003 / c.px).astype(np.float32); k[half] = c
    for name, high, wide, draw in (('glove', .16, .16, lambda c: leather(c, srgb('3b3733'), srgb('1a1816'), srgb('7d746a'), c.seed, .4)), ('bar', .30, .06, lambda c: bright(c, c.seed, wear=1.5)), ('finger', .06, .04, lambda c: (rim(c, .004, .0012), bright(c, c.seed, wear=1.4, dirt=.9))), ('hand', .11, .10, lambda c: (raised(c, rect(c.x, c.y, .05, .055, .07, .07, .01), .003), rivet(c, .03, .035), rivet(c, .07, .035), rim(c, .006, .002), bright(c, c.seed, dirt=.9))), ('strap', .40, .046, draw_strap), ('pouch', .17, .15, lambda c: (raised(c, rect(c.x, c.y, .075, .05, .13, .085, .01), .004), [sinew(c, *stitches(c, .010, seed=3), tone=srgb('6b6054'))], leather(c, srgb('332c26'), srgb('151210'), srgb('75685a'), c.seed, .4)))): c = Chart(high, wide, PX, 1500 + len(k) * 31); draw(c); k[name] = c
    return packed(2048, k), k

def block(q, a, c, at, half, turn, weights, soft=.35):
    """A stuffed or cast thing with round edges, its chart laid round it."""
    T, S = np.meshgrid(np.linspace(0, 1, 13), np.linspace(0, 1, 25), indexing='ij'); phi = np.pi * (1.5 - 2 * S); el = np.pi * (T - .5); e = lambda v: np.sign(v) * np.abs(v) ** soft; P = np.stack([e(C_(el)) * e(C_(phi)) * half[0], e(C_(el)) * e(S_(phi)) * half[1], -e(S_(el)) * half[2]], -1) @ np.array(turn, float).T + np.array(at, float); f = ((P - np.array(at)) * grid_normals(P)).sum() < 0; q.sheet(P, a, c, weights, flip=f)
def turned_z(deg): g = np.radians(deg); return [[math.cos(g), -math.sin(g), 0], [math.sin(g), math.cos(g), 0], [0, 0, 1]]

def suit():
    a, k = kept('trooper', charts, open(HERE + '/steel.py').read(), open(__file__).read().split('def block')[0]); hard = Piece('armour', 'trooper'); soft = Piece('clothes', 'trooper')
    for p in BOTH: both(hard, lambda q, p=p: p.cut(q, a, k[p.name]))
    for p in SASHES: p.cut(hard, a, k[p.name])
    for side, p in BALLS.items():
        q = Piece('half', 'x'); both(q, lambda r, p=p: p.cut(r, a, k[p.name])); at = 0
        for v, uv, w in zip(q.v, q.uv, q.w):
            faces = [tuple(i - at for i in f) for f in q.f if at <= f[0] < at + len(v)]; at += len(v)
            if v[:, 0].mean() * side > 0: hard.add(v, faces, uv, w)
    SHIRT.cut(soft, a, k['shirt']); both(soft, lambda q: SLEEVE.cut(q, a, k['sleeve'])); COLLAR.cut(soft, a, k['collar']); legs = trousers_of(a, k); soft.v += legs.v; soft.f += [tuple(i + soft.count for i in f) for f in legs.f]; soft.uv += legs.uv; soft.w += legs.w; soft.count += legs.count
    both(hard, lambda q: gauntlet(q, a, k)); bar = k['bar']
    def spikes(q):
        for z, back, r in ((.415, -.115, .012), (.350, -.125, .012), (.283, -.112, .011)): q.turned((.100, back + .022, z), (.108, back - .036, z + .034), [(0, r * 1.5), (.18, r * 1.45), (.22, r), (.5, r * .72), (.8, r * .36), (1, 0)], a, bar, SHINB, 12)
        for z in (.47, .50): pass
    both(hard, spikes)
    # A strap over the left shoulder holds the shell; its buckle lies on the breast. Clasp on the belt, pouches, holster.
    lay(hard, TRUNK, [(-.085, 1.385, 1), (-.092, 1.44, 1), (-.098, 1.50, 1), (-.106, 1.548, 1), (-.108, 1.566, 0), (-.104, 1.545, -1), (-.095, 1.48, -1), (-.085, 1.40, -1)], .046, a, k['strap'], TORSO, near=.013, behind=.013, thick=.005); at = TRUNK.at(np.array(-.093), np.array(1.448), 1, .020); w = as_one(trunk_weights, at); n = [(-.028, .020), (.028, .020), (.028, -.020), (-.028, -.020), (-.028, .020), (.028, .020)]; hard.tube(spline([at + [x, .001 - abs(x) * .12, z] for x, z in n], 40)[0], .0036, a, bar, w, 7, caps=False); hard.tube([at + [0, .004, -.022], at + [0, .006, 0], at + [0, .004, .022]], .0028, a, bar, w, 6)
    pel = one(Pelvis=.85, Spine=.15); f = HIPS.at(np.array(0.), np.array(1.022), 1, .022); block(hard, a, k['hand'], f, (.036, .009, .027), np.eye(3), pel, .30); hard.turned(f + [0, .004, 0], f + [0, .014, 0], [(0, .013), (.6, .013), (.8, .010), (1, 0)], a, bar, pel, 16)
    for deg, sz in ((-22, .034), (-158, .034), (-122, .030), (-58, .030)): r = np.radians(deg); p = HIPS.ring(np.array(r), np.array(1.012), .040); block(hard, a, k['pouch'], p, (sz, .021, .040), turned_z(deg + 90), pel, .40)
    lt = one(L_Thigh=1); p = lifted(np.array(.735), np.array(np.radians(5)), np.array(.045)) * [-1, 1, 1]; block(hard, a, k['pouch'], p, (.052, .024, .085), turned_z(-90 - 5), lt, .32); block(hard, a, k['pouch'], p + [-.004, 0, .058], (.056, .028, .030), turned_z(-95), lt, .32)
    return [hard, soft], a

if __name__ == '__main__':
    from stage import *
    clear(); ps, a = suit()
    if 'save' in sys.argv: save(ps, {'trooper': surface('trooper', a)}, f'{ROOT}/runtime/assets/tactics/trooper.glb', f'{ROOT}/art/tactics/trooper.blend'); sys.exit()
    m = {'trooper': surface('trooper', a)}; print({p.name: sum(len(f) - 2 for f in p.f) for p in ps}, 'picture used', a.used.mean().round(2)); studio(samples=24); man = Person('c0'); poses = ('stand', 'walk1', 'aim', 'sit')
    for i, pose in enumerate(poses):
        man.show(pose, (i * -1.5, 0, 0), hide=('armor', 'hand-left', 'hand-right')); w = man.world(pose)
        for p in ps: wear(p, man, w, m, (i * -1.5, 0, 0))
    out = f'{HERE}/out/s_'; V = {'row': ((-2.25, 0, .95), (.3, 8.5, 1.5), 50, (2000, 1000)), 'front': ((0, 0, .95), (0, 3.7, 1.3), 58, (700, 1100)), 'three': ((0, 0, .95), (-2.5, 2.8, 1.5), 58, (700, 1100)), 'side': ((0, 0, .95), (3.7, .1, 1.2), 58, (700, 1100)), 'back': ((0, 0, .95), (.6, -3.6, 1.4), 58, (700, 1100)), 'chest': ((0, 0, 1.36), (.75, 1.7, 1.55), 52, (1100, 1000))}
    only = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    for n, v in V.items():
        if not only or n in only or 'round' in only and n in ('front', 'three', 'side', 'back'): shoot(out + n + '.jpg', *v)
    if not only or 'round' in only: sheet(out, ['front', 'three', 'side', 'back'])
