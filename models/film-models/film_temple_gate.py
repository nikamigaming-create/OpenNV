"""The front of the temple as one sees it from the path: worn steps, a red double door, two old towers and stone faces, all against the cliff.

    blender -b -P film_temple_gate.py [-- look [front,close]]

The door stands at the origin on the landing, 1.6 m up; whoever comes walks along +Y here, which is -Z in the game.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
from surfaces import *
from tiles import *
from bones import horned_skull, horns, long_bone
from small_things import *
from places import *

NAME = 'film_temple_gate'
BASE, STEPS, TREAD = 1.6, 10, .42                     # the landing's height, and the way up to it
FRONT = -2.62                                         # where the landing ends
WIDE, HIGH = 2.92, 4.0                                # the opening of the door
TOWER = np.array([4.25, -.55]); ROUND = 1.78          # the left one mirrors it
BOWL = np.array([2.38, -2.02, BASE + 2.27])           # the rim of a fire bowl
CROWD = 5.
r = np.random.default_rng(33)


# ------------------------------------------------------------------------------------------------ the cliff
def lip(x, z):
    """Where the cliff stands: behind the door, coming forward at both sides and leaning out above."""
    a = np.abs(x); return 1.05 - .7 * step(2., 4.5, a) - 6.6 * step(6.2, 15.5, a) - 1.9 * step(7.6, 12.5, z) * step(17., 4., a) + 1.1 * step(.0, 7., z) * step(5., 9., a) + .5 * np.sin(x * .55 + .8) * step(4., 8., a)


def broken(p):
    warp = fbm(p * .16, 3, 5); bed = p[:, 2] * .62 + warp * 1.0 + .05 * p[:, 0]; f = bed - np.floor(bed); shelf = step(0, .8, f) - step(.84, 1., f); a, b, who = cells(p * vec(.42, .42, .50) + .3 * warp[:, None], 3); c, e, whose = cells(p * vec(1.25, 1.25, 1.6), 4); calm = 1 - .72 * step(3.4, 2., np.abs(p[:, 0])) * step(7.2, 6., p[:, 2])
    return (.55 * fbm(p * .17, 3, 1) + .34 * (shelf - .5) + .62 * (who - .5) + .20 * (whose - .5) - .14 * step(.10, 0, b - a) - .06 * step(.12, 0, e - c) + .06 * fbm(p * 1.6, 4, 9)) * calm


def solid(p): return (lip(p[:, 0], p[:, 2]) + broken(p) - p[:, 1]) * .78


def cliff(size=.115, triangles=24500):
    low, high = np.array([-17.6, -9.6, -.9]), np.array([17.6, 3.2, 16.2]); v, q = field_quads(solid, low, high, size, (lambda p: (lip(p[:, 0], p[:, 2]) - p[:, 1]) * .78, 1.5)); mid = v[q].mean(1); q = q[~((mid < low + size * 1.3) | (mid > high - size * 1.6)).any(1)]; q = q[main_piece(len(v), q)]; mid = v[q].mean(1); n = np.cross(v[q[:, 1]] - v[q[:, 0]], v[q[:, 2]] - v[q[:, 0]])
    if (n[::400] * gradient(solid, mid[::400], .05)).sum() < 0: q = q[:, ::-1]
    lv, lf = fewer(v, q, triangles); p = Part(lv, lf, STUFF['cliff']); p.n = gradient(solid, lv, .06); xs = np.linspace(-18, 18, 900); run = np.r_[0, np.cumsum(np.hypot(np.diff(xs), np.diff(lip(xs, xs * 0 + 4.))))]; t = lv[lf]; fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); fn /= np.maximum(length(fn), 1e-9)[:, None]; uv = np.stack([np.interp(t[..., 0], xs, run), t[..., 2]], -1); flat = np.abs(fn[:, 2]) > .78; uv[flat] = t[flat][..., :2]; p.uv = (uv / CROWD).reshape(-1, 2); return p


# ------------------------------------------------------------------------------------------------ dressed stone
def eye_sun(p, x0=0., z0=0., k=1.):
    x, z = (p[:, 0] - x0) / k, (p[:, 2] - z0) / k; rad, ang = np.hypot(x, z), np.arctan2(z, x); line = np.minimum(np.abs(rad - .20), np.abs(rad - .075)); return k * np.minimum(line, np.where((rad > .26) & (rad < .42), np.abs(((ang / (2 * math.pi) * 14) % 1) - .5) / 14 * 2 * math.pi * rad, 9))


def frame():
    """Jambs of four blocks, and a lintel that carries the sign of the sun between two spirals."""
    out = []
    def sign(p): line = np.minimum(eye_sun(p), np.minimum(spiral(p[:, 0] - 1.35, p[:, 2], 3.4, .10), spiral(p[:, 0] + 1.35, p[:, 2], 3.4, .10, -1))); line = np.minimum(line, np.abs(np.maximum(np.abs(p[:, 0]) / 1.0 - 2.05, np.abs(p[:, 2]) - .395))); return grooves(line, .030, .060) * step(-.36, -.42, p[:, 1])
    out.append(placed(cut((4.55, 1.05, 1.0), 400, 2300, .012, 9, .012, sign, edge=.035), (0, .02, BASE + HIGH + .52))); out.append(placed(cut((3.9, 1.0, .46), 401, 420, .018, 18, .08, edge=.035), (.05, .10, BASE + HIGH + 1.26)))
    def ladder(p): return grooves(np.minimum(np.abs(np.abs(p[:, 0]) - .24), np.where(np.abs(p[:, 0]) < .24, np.abs(((p[:, 2] / .25) % 1 - .5) * .25 - .06 * np.abs(p[:, 0] / .24)), 9)), .017, .030) * step(-.38, -.43, p[:, 1])
    for s in (-1, 1):
        for i in range(4): h = HIGH / 4; w = .74 + .10 * (i % 2); out.append(placed(cut((w, .98 + r.uniform(-.03, .06), h - .014), 410 + i + 9 * (s > 0), 380, .013, 16, .055, ladder, edge=.025), (s * (WIDE / 2 + w / 2 + .01), .04, BASE + h * (i + .5))))
    out.append(placed(cut((WIDE + .2, .9, .16), 430, 200, .008, 14, .04), (0, .02, BASE + .0))); return out


def stairs():
    out = []; hollow = lambda c: (lambda p: .030 * np.exp(-((p[:, 0] + c) / 1.05) ** 2) * step(.04, .10, p[:, 2]))
    def row(y, deep, half, top, high, seed, tris):
        x = -half
        while x < half - .05:
            w = min(r.uniform(1.15, 2.1), half - x); w = w if half - x - w > .6 else half - x; c = x + w / 2; out.append(placed(cut((w - .014, deep, high), seed + len(out), tris, .011, 14, .045, hollow(c), edge=.022), (c, y, top - high / 2 + r.uniform(-.009, .007)), turned(z=r.normal(0, .35)))); x += w
    for i in range(STEPS - 1): row(FRONT - TREAD * (i + .5) + .06, TREAD + .14, 3.5 + .05 * i, BASE - .16 * (i + 1), .30, 500, 112)
    row(-2.20, .92, 3.35, BASE, .30, 560, 210); row(-1.35, .84, 2.75, BASE - .004, .26, 580, 170); row(-.62, .70, 2.70, BASE - .002, .26, 590, 150)
    # Cheeks beside the steps, going down with them.
    for s in (-1, 1):
        for i in range(5): top = BASE + .34 - i * .335; y = FRONT + .1 - i * .86; out.append(placed(cut((.72, .87, top + .5), 620 + i + 9 * (s > 0), 190, .016, 14, .07, edge=.03), (s * (3.98 + .05 * i), y, top / 2 - .25), turned(z=r.normal(0, 1.4))))
    one = pillar(.55); lean = [(turned(z=20), 1), (turned(z=-70), -1)]
    for turn, s in lean: out.extend(placed(again(p), (s * BOWL[0], BOWL[1], BASE), turn) for p in one)
    return out


def towers():
    """Courses of curved blocks round a dark core, drawn in towards the top, which has fallen."""
    out = []; count, high, courses = 9, .66, 14; step_ = 2 * math.pi / count; mid = ROUND - .26
    def curved(size, seed, tris, shape=None):
        def warp(v): g = v[:, 0] / mid; rad = mid - v[:, 1]; return np.stack([rad * np.sin(g), -rad * np.cos(g), v[:, 2]], 1)
        return cut((mid * step_ * size - .016, .54, high - .016), seed, tris, .016, 16, .07, shape, edge=.03, warp=warp)
    band = lambda p: grooves(np.minimum(spiral(p[:, 0], p[:, 2], 3.2, .062), np.minimum(np.abs(p[:, 2] - .25), np.abs(p[:, 2] + .25))), .019, .034) * step(-.19, -.23, p[:, 1]); zig = lambda p: grooves(np.minimum(np.abs(p[:, 2] - .15 * (np.abs(((p[:, 0] / .30) % 1) - .5) * 4 - 1)) * .55, np.abs(np.abs(p[:, 2]) - .255)), .018, .030) * step(-.19, -.23, p[:, 1])
    plain_ = [curved(1, 700 + i, 86) for i in range(6)]; signed = [curved(1, 710, 420, band), curved(1, 711, 420, zig)]
    for s in (-1, 1):
        for c in range(courses):
            draw = 1.05 - .16 * (c / courses) + (.05 if c in (0, 8) else 0); shown = np.arange(count) * step_ + (c % 2) * step_ / 2 + s * .3
            for g in shown:
                a = (g + math.pi) % (2 * math.pi) - math.pi          # 0 looks down the path
                if abs(a) > 2.15 or (c >= courses - 3 and r.random() < (.18, .5, .78)[c - courses + 3]): continue
                front = abs(a) < 1.4; b = again(signed[(c == 8) * 1] if c in (4, 8) and front else plain_[int(r.integers(6))]); push = r.uniform(-.02, .035); b.v = b.v * vec(draw, draw, 1); b.v[:, 1] -= push; out.append(placed(b, (s * TOWER[0], TOWER[1], high * (c + .5) - .1 + r.uniform(-.006, .006)), turned(r.normal(0, .5), r.normal(0, .5), math.degrees(a))))
        core = lathe([(1.42, -.2), (1.38, 4), (1.30, high * (courses - 2.4)), (.9, high * (courses - 1.9)), (.01, high * (courses - 1.7))], 18, STUFF['hewn'], .05, seed=3 + s); core.v += vec(s * TOWER[0], TOWER[1], 0); core.extra[:] = 1; box_uv_any(core); out.append(core)
        for i in range(9): g, d = r.uniform(0, 6.28), .95 * math.sqrt(r.random()); k = r.uniform(.6, 1.2); b = again(BOULDERS[i % 5]); b.v *= k; b.uv = b.uv * k; out.append(placed(b, (s * TOWER[0] + d * math.cos(g), TOWER[1] + d * math.sin(g), high * (courses - 2.0) + .15 * k), turned(*r.uniform(-30, 30, 2), r.uniform(0, 360))))
    return out


def box_uv_any(p): p.f = [t for q in p.f for t in ([q[:3], [q[0], q[2], q[3]]] if len(q) == 4 else [q])]; box_uv(p, HEWN)


BOULDERS = []


def ground(x, y):
    x, y = np.atleast_1d(np.asarray(x, np.float32)), np.atleast_1d(np.asarray(y, np.float32)); p = np.stack([x, y, x * 0], 1); side = np.abs(x + .5 * np.sin(y * .22)); return .02 + .10 * fbm(p * .35, 4, 3) * step(1., 3.5, side) + .022 * fbm(p * 1.5, 4, 7) + .55 * step(3.6, 9.5, side) + .6 * step(9., 15., side) - .06 * step(2.4, .6, side) - .035 * step(-7.6, -6.6, y) * step(4, 3, side)
def ground1(x, y): return float(ground(x, y)[0])


def path():
    s = .16; xs, ys = np.arange(-17.6, 17.61, s), np.arange(-22.4, 1., s); x, y = np.meshgrid(xs, ys); x, y = x.ravel(), y.ravel(); v, f = fewer(np.stack([x, y, ground(x, y)], 1).astype(np.float32), grid_faces(len(ys), len(xs)), 6300); f = np.asarray(f); f = f[~((np.abs(v[f].mean(1)[:, 0]) < 3.2) & (v[f].mean(1)[:, 1] > -5.6))]
    if np.cross(v[f[0, 1]] - v[f[0, 0]], v[f[0, 2]] - v[f[0, 0]])[2] < 0: f = f[:, ::-1]
    e = .08; zx, zy = (ground(v[:, 0] + e, v[:, 1]) - ground(v[:, 0] - e, v[:, 1])) / (2 * e), (ground(v[:, 0], v[:, 1] + e) - ground(v[:, 0], v[:, 1] - e)) / (2 * e); n = np.stack([-zx, -zy, np.ones(len(v))], 1); p = Part(v, f, STUFF['earth']); p.n = (n / length(n)[:, None]).astype(np.float32); p.uv = (v[f][..., :2] / 2.1).reshape(-1, 2); return p


def slabs():
    """What is left of the paving before the steps."""
    out = []; kinds = [cut((.95, .75, .16), 800 + i, 72, .010, 16, .12, edge=.03) for i in range(5)]
    for i in range(46): x, y = r.normal(0, .85), r.uniform(-18, -6.9); b = again(kinds[i % 5]); b.v *= vec(r.uniform(.7, 1.1), r.uniform(.7, 1.1), 1); out.append(placed(b, (x + .25 * math.sin(y * .5), y, ground1(x, y) - .035 - .05 * r.random()), turned(r.normal(0, 2.4), r.normal(0, 2.4), r.uniform(0, 360))))
    return out


def fallen():
    out = []
    for i in range(78):
        s = r.choice([-1, 1]); u = r.random()
        if u < .5: x = s * r.uniform(4.6, 13.5); y = float(lip(np.array([x]), np.array([.5]))[0]) - r.exponential(.7) - .25; k = r.uniform(.6, 2.6)
        elif u < .75: x = s * (4.25 + r.normal(0, 1.1)); y = r.uniform(-4.4, -2.4); k = r.uniform(.4, 1.2)
        else: x = s * r.uniform(1.6, 9.); y = r.uniform(-18, -7); k = r.uniform(.25, .9)
        if abs(x) < 4.45 and y > -6.7: continue
        b = again(BOULDERS[int(r.integers(5))]); b.v *= vec(k * r.uniform(.8, 1.3), k, k * r.uniform(.7, 1.1)); b.uv = b.uv * k; out.append(placed(b, (x, y, ground1(x, y) + .10 * k), turned(*r.uniform(-30, 30, 2), r.uniform(0, 360))))
    return out


# ------------------------------------------------------------------------------------------------ the great heads
def stone_head():
    """A face older than the temple: heavy brow, hollow eyes, a broken nose, a band of signs over the forehead."""
    def f(p):
        q = p.copy(); q[:, 0] = np.abs(q[:, 0]); x, y, z = q.T; d = ellipsoid(q, (0, .10, 1.22), (.78, .80, 1.12)); d = blend(d, block(q, (0, .02, .62), (.56, .58, .52), .28), .22); d = np.maximum(d, -z - .02)
        d = blend(d, limb(q, (.10, -.66, 1.40), (.52, -.50, 1.43), .125, .11), .09); d = blend(d, ellipsoid(q, (.42, -.42, 1.02), (.24, .24, .22)), .14)          # brow, cheek
        d = carve(d, ellipsoid(q, (.30, -.70, 1.20), (.185, .17, .115)), .05); d = blend(d, ellipsoid(q, (.30, -.545, 1.195), (.125, .10, .078)), .02); d = carve(d, ellipsoid(q, (.30, -.66, 1.195), (.040, .05, .040)), .02)          # eye
        d = blend(d, limb(q, (0, -.68, 1.38), (0, -.88, .94), .085, .13), .06); d = blend(d, ellipsoid(q, (.115, -.78, .91), (.095, .12, .078)), .05); d = carve(d, ellipsoid(q, (.085, -.86, .855), (.045, .07, .035)), .02)          # nose
        lips = np.minimum(limb(q, (0, -.76, .665), (.25, -.62, .640), .070, .040), limb(q, (0, -.75, .530), (.22, -.62, .575), .074, .040)); d = blend(d, lips, .035); d = carve(d, limb(q, (0, -.84, .602), (.27, -.68, .608), .020, .012), .015); d = blend(d, ellipsoid(q, (0, -.60, .33), (.22, .18, .15)), .10)
        d = carve(d, limb(q, (.20, -.78, .90), (.36, -.62, .62), .018, .014), .03); ear = blend(ellipsoid(q, (.77, .05, 1.10), (.09, .17, .30)), ellipsoid(q, (.76, -.02, .74), (.10, .11, .13)), .06); ear = carve(ear, ellipsoid(q, (.88, .02, 1.12), (.07, .09, .19)), .03); d = blend(d, ear, .04)
        band = np.maximum(np.abs(z - 1.74) - .16, ellipsoid(q, (0, .10, 1.22), (.88, .90, 1.24))); d = blend(d, band, .03); ang = np.arctan2(p[:, 0], -(p[:, 1] - .1)); u = ang * .78; line = np.minimum(spiral((u / .34 - np.floor(u / .34 + .5)) * .34, z - 1.74, 2.7, .042), np.abs(np.abs(z - 1.74) - .135)); d = d + grooves(line, .015, .030) * step(.30, .1, y); cap = np.maximum(ellipsoid(q, (0, .12, 1.95), (.60, .62, .52)), 1.86 - z); d = blend(d, cap, .05); d = d + .020 * step(.35, .5, np.abs(((ang * 5 / math.pi) % 1) - .5)) * (z > 1.95)
        a, b, who = cells(p * 2.1 + 3, 3); c, e, whose = cells(p * 6.5, 8); worn = .028 * fbm(p * 2.3, 4, 2) + .050 * (who - .5) * step(0, .08, b - a) - .010 * step(.05, 0, b - a) * 0 + .012 * (whose - .5) + .007 * noise(p * 16, 7) + .003 * noise(p * 40, 6); crack = np.abs(noise(p * vec(1.5, 1.5, .8) + 4, 12)); worn = worn + .045 * step(.030, .0, crack) * step(-.1, .3, noise(p * .9, 13)); chip = np.maximum(0, noise(p * 1.7 + 9, 21) - .42) * .40
        nose_gone = np.maximum(0, .16 - length(p - vec(.03, -1.0, .88))) * .9; return np.maximum(d + worn + chip + nose_gone, -z)
    return sculpt(f, (-1.05, -1.12, -.05), (1.05, 1.08, 2.58), .0145, 4900, rock('head_stone', srgb('8d8069'), srgb('423a2f'), srgb('75593c'), .8), keep=True)


HEADS = [((-6.15, -4.15, .62), 17, .98), ((6.25, -4.35, .60), -20, 1.02)]


def plinths(): return [placed(cut((1.95, 1.75, .62), 850 + i, 420, .018, 20, .10, edge=.04), (x, y + .05, z - .18), turned(z=a)) for i, ((x, y, z), a, _) in enumerate(HEADS)]


# ------------------------------------------------------------------------------------------------ the door
def red_door():
    """Boards once painted dark red; the paint has flaked, most by the ground and where hands push. A wheel of teeth over both leaves."""
    def build(t):
        x, y, z = t.xyz(t.rest); long = t.stretch(t.rest, (1, 1, .05)); hair = t.noise(120, 4, .65, long); ring = t.noise(13, 3, .5, long, 1.2); big = t.noise(1.4, 5); mid = t.noise(16, 6, .7, t.stretch(t.rest, (1, 1, .35))); low = t.step(z, 2.7, 1.7); hands = t.step(((x.abs() - .28) ** 2. + (z - 3.2) ** 2.) ** .5, .75, .15); gone = t.step(mid * .75 + big * .25 + low * .16 + hands * .09 + (t.edges() - .5) * 1.4, .565, .60); band = (((ring * 8).fract() - .5).abs() * 2)
        bare = t.mix(srgb('74604a'), srgb('30241a'), (t.step(hair, .4, .7) * .6 + t.step(band, .3, .9) * .35).clamp()); red = t.mix(srgb('51170f'), srgb('2d0d09'), t.step(big, .35, .65)); red = t.mix(red, srgb('6a291b'), t.step(t.noise(5, 5, .7, long), .5, .7) * .5); rad = (x * x + (z - 3.95) ** 2.) ** .5; g = S(t, x._m('ARCTAN2', z - 3.95, x).out) / (2 * math.pi); sign = t.step((rad - .82).abs(), .058, .050) + t.step((rad - .48).abs(), .030, .024) + t.step(((g * 14).fract() - .5).abs(), .27, .24) * t.step(rad, .85, .86) * t.step(rad, 1.01, 1.0) + t.step((((g * 9).fract() - .5).abs() * rad * .7 + (rad - .65).abs() * .9), .058, .050)
        red = t.mix(red, srgb('a07c45'), sign.clamp() * t.step(mid, .62, .50) * .8); c = t.mix(red, bare, gone); c = t.mix(c, srgb('0f0906'), t.step(t.edges(), .47, .36) * .85); c = t.mix(c, srgb('3a2e22'), t.step(z + (mid - .5) * .6, 2.05, 1.62) * .7); t.done(t.times(c, .75 + hair * .5), .62 + gone * .25 + mid * .08, 0., hair * .0014 - gone * .0010 + band * .0004)
    return surface('red_door', build)


def door():
    """Two leaves: every piece with its fine self beside it. Backs are left out."""
    low, high = [], []; red = red_door(); iron = metal('black_iron', srgb('4b4744'), srgb('3a2115'), .5, 3., 1.)
    def add(l, h=None): low.append(l); high.append(h or l)
    for s in (-1, 1):
        edges_ = np.cumsum([0, .27, .31, .28, .30, .28]) / 1.44 * (WIDE / 2 - .012); tops = r.uniform(-.018, .012, 5); q = np.random.default_rng(5 + s)
        for i in range(5):
            a, b = edges_[i] + .004, edges_[i + 1] - .004; mid, half = (a + b) / 2, (b - a) / 2; out_ = q.uniform(-.010, .012); foot = q.uniform(.0, .06); seed = i + 5 * (s > 0)
            def board(p): z = p[:, 2]; n = noise(p * vec(28, 28, 1.3) + seed * 4.1, seed); d = block(p, (s * mid, -.02 + out_, BASE + HIGH / 2), (half, .045, HIGH / 2 - .005), .010); split = np.abs(p[:, 0] - s * mid - .05 * (seed % 3 - 1) - .025 * noise(p * vec(0, 0, 1.1) + seed, 5)); return d + .0045 * n + .003 * noise(p * vec(9, 9, .8) + seed, 7) + .020 * step(.006, 0, split) * step(1.1, .2, z - BASE - (seed * .37 % 1) * 2.8) + np.maximum(0, .16 * np.abs(noise(p * vec(17, 0, 0) + seed, 9)) + foot - (z - BASE)) * .7
            l, h = sculpt(board, (s * mid - half - .02, -.09, BASE - .02), (s * mid + half + .02, .05, BASE + HIGH + .02), .0085, 330, red, keep=True); f = np.array(l.f); t = l.v[f]; n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); n /= np.maximum(length(n), 1e-12)[:, None]; l.f = f[n[:, 1] < .6]; add(l, h)
        for z in (BASE + .55, BASE + 2.05, BASE + 3.45):
            strip = lambda p: np.maximum(block(p, (s * .72, -.082, z), (.69, .010, .058 - 0.), .004) + .0025 * noise(p * 14, 3), -9) + .012 * step(.55, .75, np.abs(((p[:, 0] * 4) % 1) - .5) * 2) * 0; l, h = sculpt(strip, (s * .72 - .72, -.105, z - .075), (s * .72 + .72, -.055, z + .075), .0055, 90, iron, keep=True); add(l, h)
            for x in np.linspace(.10, 1.34, 8): add(lathe([(.030, 0), (.026, .014), (.001, .026)], 7, iron).move((s * x, -.090, z + r.uniform(-.004, .004)), turned(x=90)))
            for up in (-1, 1): g = np.linspace(0, 2.4 * math.pi, 13); rad = np.linspace(.085, .018, 13); c = np.array([s * .16, -.086, z + up * .125]); add(tube(np.stack([c[0] - s * rad * np.sin(g) * 1.0, np.full(13, c[1]), c[2] - up * rad * np.cos(g)], 1), np.linspace(.015, .008, 13), 4, iron))
        # A ring in the jaw of a small bronze gecko's head.
        bronze = metal('old_bronze', srgb('80603a'), srgb('2f3a2c'), .42, 2., .8)
        def beast(p): q = mirrored_x(p - vec(s * .28, -.10, BASE + 1.50)); d = ellipsoid(q, (0, 0, .02), (.105, .075, .115)); d = blend(d, ellipsoid(q, (0, -.075, -.035), (.070, .070, .050)), .04); d = blend(d, ellipsoid(q, (.062, -.045, .055), (.034, .036, .032)), .012); d = carve(d, limb(q, (0, -.155, -.050), (.075, -.055, -.055), .010), .008); d = blend(d, ellipsoid(q, (0, .02, .0), (.150, .022, .160)), .012); return d + .004 * step(.5, .3, np.abs(((np.arctan2(q[:, 0], q[:, 2]) * 5) % 1) - .5)) * (q[:, 1] > -.02) + .0015 * noise(p * 60, 4)
        l, h = sculpt(beast, (s * .28 - .17, -.27, BASE + 1.32), (s * .28 + .17, -.05, BASE + 1.68), .0045, 460, bronze, keep=True); add(l, h); g = np.linspace(.0, 2 * math.pi, 23); add(tube(np.stack([s * .28 + .135 * np.sin(g), -.205 + .02 * np.cos(g), BASE + 1.33 + .135 * np.cos(g)], 1), .0135, 8, bronze, caps=False))
    return low, high


def mirrored_x(p): q = p.copy(); q[:, 0] = np.abs(q[:, 0]); return q


# ------------------------------------------------------------------------------------------------ bowls, standards, dry grass
def standard(x, y, seed):
    """A pole with a skull, its hide and feathers: here someone keeps watch over the dead."""
    q = np.random.default_rng(seed); z = ground1(x, y); out = []; pole = wood('pole_wood', srgb('7d6040'), srgb('33210f')); at = np.array([x, y, z]); s = np.sign(x); lean = np.array([-s * .10, -.06, 3.45]); on = lambda u: at + lean * u + np.array([.03 * math.sin(u * 5 + seed), .02 * math.sin(u * 7), 0]); out.append(tube(smooth_path([on(u) for u in (-.05, .3, .65, 1.)], 14), np.linspace(.050, .034, 14) * (1 + .06 * np.sin(np.arange(14) * 2.1)), 9, pole))
    bar = [on(.86) + (-.62, -.05, .02), on(.86) + (0, -.055, .05), on(.86) + (.60, -.05, -.03)]; out.append(tube(smooth_path(bar, 10), np.linspace(.026, .021, 10), 7, pole)); out.append(bound(on(.86) + (0, -.02, .02), (0, 0, 1), .070, .10, .009, steps=8, sides=4)); size = .60; out += [k.move(on(.985) + (0, -.12, .02), turned(z=-s * 14) @ turned(x=16)) for k in [horned_skull(size, 1300, bone('old_bone', srgb('c2ae88'), srgb('57422a')))] + horns(size)]
    hide = leather('flag_hide', srgb('6d4629'), srgb('2f1b0e'), srgb('9c7549'))          # a strip of hide, painted by rain
    for side in (-1, 1):
        n, m = 7, 11; u, w = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, m)); u, w = u.ravel(), w.ravel(); a = np.array(bar[1]) + side * np.array([.14, 0, -.02]); wide, long = .40, 1.05 + .25 * (side == s); xs = u * wide * (1 - .35 * w + .10 * np.sin(w * 9 + seed)); v = np.stack([a[0] + side * xs, a[1] - .035 + .035 * np.sin(u * 9 + w * 2 + seed) * (.3 + w), a[2] + .01 - w * long * (1 - .16 * np.sin(u * 7 + seed) * w)], 1); f = grid_faces(m, n); f = f if np.cross(v[f[0, 1]] - v[f[0, 0]], v[f[0, 2]] - v[f[0, 0]])[1] < 0 else f[:, ::-1]; out.append(Part(v, f, hide, np.stack([u * wide, 0 * u, -w * long], 1)))
        for k in range(3): e = np.array(bar[0 if side < 0 else 2]) + (-side * .07 * k, 0, -.02); l = q.uniform(.15, .38); out.append(tube(np.array([e + (0, 0, .03), e + (0, -.02, -l)]), .004, 4, HIDE())); out += [p.move(e + (0, -.02, -l), turned(z=q.uniform(-30, 30))) for p in feather(feather_surface(), .30, .055, .03)]
    for u in (.52, .60): out.append(bound(on(u), lean, .042, .10, .008, steps=8, sides=4))
    b = bone('long_bones', srgb('c6b28b'), srgb('5e472c'))
    for k in range(3): out.append(aim(long_bone(.42, 170, b, seed=seed + k), on(.56) + (-.17 + .10 * k, -.06, -.17), on(.56) + (.15 - .09 * k, -.075, .20), .42))
    return out


def tufts():
    """Dry grass in the cracks and along the foot of the rock."""
    straw_ = plain('dry_grass', (srgb('a08a55'), srgb('594824')), .9, grain=60); V, F, R = [], [], []
    for i in range(44):
        s = r.choice([-1, 1]); x = s * (r.uniform(3.9, 5.) if i < 14 else r.uniform(1.5, 12)); y = r.uniform(-8.2, -5.) if i < 14 else r.uniform(-17, -5.5)
        if abs(x) < 4.4 and y > -6.8: x = s * 4.6
        if y > float(lip(np.array([x]), np.array([.5]))[0]) - .3: continue
        z = ground1(x, y); big = r.uniform(.6, 1.3)
        for k in range(16): g = r.uniform(0, 6.28); l = r.uniform(.16, .42) * big; d = np.array([math.cos(g), math.sin(g), 0]); w = np.array([-d[1], d[0], 0]) * .0055; a = np.array([x, y, z - .02]) + d * r.uniform(0, .06); lean = r.uniform(.15, .8); m = a + d * l * lean * .4 + np.array([0, 0, l * .62]); e = a + d * l * lean + np.array([0, 0, l * (1 - .45 * lean)]); j = len(V); V += [a - w, a + w, m - w * .7, m + w * .7, e]; F += [[j, j + 1, j + 3, j + 2], [j + 2, j + 3, j + 4]]; R += [(0, 0, 0), (.01, 0, 0), (0, 0, l * .6), (.01, 0, l * .6), (0, 0, l)]
    return [Part(np.array(V), F, straw_, np.array(R) + .1)]


# ------------------------------------------------------------------------------------------------ all of it
def look_of(t, x, y, z, pos):
    big = t.noise(.30, 5, .6, pos); mid = t.noise(1.9, 6, .65, pos); wide, near = t.open(2.2, samples=24), t.open(.30, samples=16); shade = (wide * .60 + .40) * (near * .5 + .5) * 1.12; B = 1 / BRIGHT; kind = t.noise(.17, 4, .55, t.point(x + 20., y, z * 1.4)); beds = t.noise(.45, 4, .6, t.point(x * .25, y * .25, z * 2.4 + 5.))
    c = t.mix((B, B * .95, B * .88), (B * .54, B * .49, B * .46), t.step(big * .6 + mid * .4, .40, .60)); c = t.mix(c, (B * 1.05, B * .70, B * .42), t.step(kind, .49, .62) * .7); c = t.mix(c, (B * .66, B * .70, B * .72), t.step(kind, .45, .35) * .5); c = t.mix(c, (B * .46, B * .34, B * .26), t.step(beds, .53, .62) * .5)
    run = t.noise(.6, 5, .65, t.point(x * 2.6, y * 2.6, z * .22)); up = t.upward(); lime = t.step(run, .57, .67) * t.step(z, 3.0, 6.0); c = t.mix(c, (1., .95, .84), lime * .65); c = t.mix(c, (B * .26, B * .23, B * .20), t.step(run, .43, .34) * t.step(z, 2.5, 5.) * .7); foot = t.step(z + (mid - .5) * 1.4 + (run - .5) * 1.6, 1.3, .2); c = t.mix(c, (B * .34, B * .30, B * .25), foot * .6 * t.step(up, .8, .4))
    c = t.mix(c, (B * .58, B * .60, B * .34), t.step(up, .15, .65) * t.step(mid * .6 + big * .4, .50, .58) * t.step(z, .7, 1.8) * .55); c = t.mix(c, (B * .95, B * .86, B * .70), t.step(up, .5, .9) * t.step(z, .3, 1.0) * t.step(mid, .55, .42) * .5)
    away = (((x.abs() - float(BOWL[0])) ** 2. + (y - float(BOWL[1])) ** 2.) ** .5) + (mid - .5) * 1.2; soot = t.step(away - (z - 3.9) * .30, 1.35, .15) * t.step(z, 3.7, 4.7) * t.step(z, 9.5, 6.); c = t.mix(c, (.06, .052, .047), soot * .8); c = t.mix(c, (.03, .027, .025), t.extra); return t.times(c, shade)


VIEWS = {'front': ((0, 0, 6.2), (0, -18, 1.75), 0, (1600, 900)), 'three': ((.6, 0, 3.6), (-6.2, -14.2, 1.7), 27, (1600, 900)), 'close': ((.1, 0, 3.7), (1.1, -6.2, 2.9), 27, (1500, 1000)), 'head': ((6.1, -4.4, 1.9), (3.9, -8.8, 1.7), 32, (1200, 1200)), 'standard': ((-3.9, -6.5, 2.7), (-2.0, -10.2, 1.8), 32, (1000, 1300)), 'tower': ((-4.6, -.6, 6.4), (-1.2, -9.5, 1.8), 26, (1100, 1400))}
VIEWS['front'] = ((0, 0, 6.2), (0, -18, 1.75), 36 / (2 * math.tan(math.radians(22.5)) * 16 / 9), (1600, 900))
LIGHTS = [('SUN', (-7, -9, 9.5), (0, 0, 2), 4.6, (1, .87, .70), 1), ('POINT', (BOWL[0], BOWL[1], BOWL[2] + .3), (0, 0, 0), 260, (1, .55, .25), .14), ('POINT', (-BOWL[0], BOWL[1], BOWL[2] + .3), (0, 0, 0), 260, (1, .55, .25), .14)]
if not ARGS or ARGS[0] != 'look':
    bpy.ops.wm.read_factory_settings(use_empty=True); count = lambda ps: sum(sum(len(f) - 2 for f in p.f) for p in ps); STUFF.update(cliff=rock_tile(metres=CROWD), hewn=hewn_tile(), earth=soil_tile(few=(.95, .92), strewn=1)); print('tiles drawn', flush=True)
    BOULDERS[:] = [cut((.62, .52, .42), 880 + i, 84, .03, 10, .13, edge=.04) for i in range(5)]; wall = cliff(); print('cliff', len(wall.f), wall.v.min(0), wall.v.max(0), flush=True); groups = dict(frame=frame(), stairs=stairs(), towers=towers(), slabs=slabs(), fallen=fallen(), plinths=plinths()); land = path(); print({k: count(v) for k, v in groups.items()}, 'ground', count([land]), flush=True)
    small = [k for s in (-1, 1) for k in fire_bowl((s * BOWL[0], BOWL[1], BOWL[2]), 5 + s)] + standard(-3.75, -7.15, 3) + standard(3.85, -7.0, 4) + tufts(); (lo, hi), (head, fine) = door(), stone_head(); print('small', count(small), 'door', count(lo), 'head', count([head]), 'x 2', flush=True)
    gate = assemble('gate', [wall] + [p for g in groups.values() for p in g]); earth = assemble('ground', [land]); things = together('things', small); hi = spread(lo, hi); leaves = together('door', lo); full = together('high', hi)
    unwrap(leaves, 62, .002); bake(leaves, 'temple_door', 2048, [full], .012, small={'orm': 1024}, apart=True); face = together('head_left', [head]); full = together('high', [fine]); unwrap(face, 66, .003); bake(face, 'stone_head', 2048, [full], .05, small={'orm': 1024}); unwrap(things, 62, .0015); bake(things, 'gate_things', 2048, small={'orm': 1024}, two_sided=True)
    other = bpy.data.objects.new('head_right', face.data); bpy.context.collection.objects.link(other)
    for o, (at, a, k) in zip((face, other), HEADS): o.location = at; o.rotation_euler = (0, 0, math.radians(a)); o.scale = (k,) * 3
    bpy.context.view_layer.update(); tint([gate, earth], look_of); export(NAME, [gate, earth, leaves, things, face, other], quality=80, colours=True); print('BOWL RIMS (game)', (BOWL[0], BOWL[2], -BOWL[1]))
look(NAME, VIEWS, LIGHTS, world=(.45, .60, .85), power=.6, ground=None, samples=64, only=ARGS[1].split(',') if len(ARGS) > 1 else None)
