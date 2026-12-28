"""A hard case with everything to start a garden where nothing grows: seed, vials, instruments and a small screen.

    blender -b -P film_garden_kit.py [-- look [front,close]]

The screen is a face of its own with a surface called "Screen", so that it can be made to glow.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from props_base import *
from kit import *
from surfaces import *

NAME = 'film_garden_kit'
W, D, H, LID = .225, .160, .105, .058       # half as wide, half as deep, the height of the lower half and of the lid
OPEN = 108                                  # how far the lid stands open
r = CHANCE


# ------------------------------------------------------------------------------------------------ shapes with rounded corners
def rounded(hw, hd, radius, seg=7):
    pts = []
    for cx, cy, a0 in ((hw - radius, hd - radius, 0), (-hw + radius, hd - radius, 90), (-hw + radius, -hd + radius, 180), (hw - radius, -hd + radius, 270)):
        for k in range(seg + 1): a = math.radians(a0 + 90 * k / seg); pts.append((cx + radius * math.cos(a), cy + radius * math.sin(a)))
    return np.array(pts)


def tray(profile, hw, hd, radius, mat, seg=7, ends=(True, True)):
    """Walls that follow a rounded rectangle; profile gives (how far in, how high) from the bottom outside round to the bottom inside."""
    rows = [np.c_[rounded(hw - i, hd - i, float(np.clip(radius - i, .0002, (min(hw, hd) - i) * .98)), seg), np.full(4 * (seg + 1), z)] for i, z in profile]; m = 4 * (seg + 1); v = np.concatenate(rows); f = grid_faces(len(rows), m, True).tolist()
    if ends[0]: f.append(list(range(m))[::-1])
    if ends[1]: f.append([(len(rows) - 1) * m + k for k in range(m)])
    return Part(v, f, mat)


def rbox(size, radius, mat, seg=2, taper=1.):
    """A box with rounded edges, standing on its middle."""
    x, y, z = np.array(size) / 2; e = min(radius, x * .99, y * .99, z * .99); prof = [(e * (1 - math.sin(a)), -z + e * (1 - math.cos(a))) for a in np.linspace(0, math.pi / 2, seg + 1)]; prof += [(i, -h) for i, h in prof[::-1]]
    return tray(prof, x, y, e, mat, seg + 1)


def lathed(pr, n, mat, at=(0, 0, 0), turn=None): return lathe(pr, n, mat).move(at, turn)


def knob(rad, high, mat, n=24):
    p = lathe([(rad * 1.12, 0), (rad * 1.12, high * .12), (rad, high * .18), (rad * .94, high * .9), (rad * .86, high), (.001, high)], n * 2, mat); k = np.arange(len(p.v)) % (n * 2); z = p.v[:, 2]; g = (z > high * .15) & (z < high * .95) & (k % 2 == 0); p.v[g, :2] *= .93; return p


# ------------------------------------------------------------------------------------------------ what it is made of
def shell_metal():
    def build(t):
        x, y, z = t.xyz(t.rest); big = t.noise(7, 6); mid = t.noise(60, 5, .65); hair = t.noise(700, 2, .5, t.stretch(t.rest, (.03, 1, 1))); cut = t.step(t.noise(38, 2, .4, None, 3., True), .988, 1.) * t.step(big, .42, .6); dent = t.noise(16, 3)
        bright = t.step(t.edges() + (mid - .5) * .05, .525, .585); hollow = t.step(t.edges(), .495, .44); dirt = (hollow * .70 + t.step(big * .6 + mid * .4, .55, .70) * .30).clamp()
        c = t.mix(srgb('3b3a35'), srgb('272725'), t.step(big, .35, .65)); c = t.mix(c, srgb('4a4034'), dirt * .8); c = t.mix(c, srgb('9d978a'), (bright * .8 + cut * .8).clamp()); t.done(t.times(c, .9 + hair * .15), (.40 + mid * .12 + dirt * .28 - bright * .10).clamp(), (.86 - dirt * .5).clamp(), hair * .00004 + dent * .0012 - cut * .00015 - mid * .0001)
    return surface('case_metal', build)


def foam():
    def build(t):
        cell = t.cells(700); big = t.noise(14, 5); lint = t.step(t.noise(210, 3, .6, None, 1.5, True), .97, 1.) * t.step(big, .5, .62); c = t.mix(srgb('24262a'), srgb('17181b'), big); c = t.mix(c, srgb('5a5348'), t.step(t.upward(), .3, .9) * t.step(big, .46, .70) * .55); c = t.mix(c, srgb('8b8372'), lint * .5); t.done(t.times(c, .75 + cell * .6), .96, 0., cell * .0005)
    return surface('foam', build)


def paint(name, tone, rough=.42, chips=.6, under=srgb('8d8f8d')):
    def build(t):
        big = t.noise(13, 5); mid = t.noise(90, 4); worn = t.step(t.edges() * 1. + (mid - .5) * .07, .535, .555) * chips + t.step(t.noise(42, 5, .7), .73 - chips * .03, .75 - chips * .03) * chips * .8; c = t.mix(tone, tuple(v * .6 for v in tone), t.step(big, .4, .7)); c = t.mix(c, srgb('2c241a'), t.step(t.edges(), .492, .43) * .7 + t.step(big, .55, .75) * .2); c = t.mix(c, under, worn.clamp()); t.done(t.times(c, .85 + mid * .3), (rough + mid * .15 - worn * .05).clamp(), worn.clamp() * .9, mid * .0002 - worn * .00025)
    return surface(name, build)


def dial():
    def build(t):
        x, y, z = t.xyz(t.rest); rad = (x * x + y * y) ** .5; ang = S(t, x._m('ARCTAN2', x, y).out) / (2 * math.pi) + .5; tick = t.step(((ang * 40).fract() - .5).abs(), .36, .42) * t.step(rad, .0168, .0172) * t.step(rad, .0202, .0198); long = t.step(((ang * 8).fract() - .5).abs(), .465, .475) * t.step(rad, .0148, .0152) * t.step(rad, .0202, .0198); zone = t.step(ang, .60, .605) * t.step(ang, .79, .785) * t.step(rad, .0128, .0131) * t.step(rad, .0148, .0145)
        c = t.mix(srgb('d9d0b4'), srgb('a8997a'), t.noise(70, 4)); c = t.mix(c, srgb('3f7a3a'), zone); c = t.mix(c, srgb('16130f'), tick.max(long)); t.done(c, .5, 0.)
    return surface('dial', build)


def label(name, lines):
    """A paper label, yellowed, with rows of small print that nobody will read again."""
    def build(t):
        x, y, z = t.xyz(t.rest); fine = t.noise(160, 4); c = t.mix(srgb('d2c5a0'), srgb('a68f63'), t.step(t.noise(60, 4), .35, .7)); row = (y * lines).fract(); word = t.step(t.noise(1., 1, .5, t.point(x * 900., (y * lines)._m('FLOOR', y * lines) * 7.3, 0.)), .44, .47); ink = t.step(row, .28, .34) * t.step(row, .72, .66) * word; c = t.mix(c, srgb('2a2620'), ink * .85); t.done(c, .85, 0., fine * .0002)
    return surface(name, build)


def seeds(name, a, b, rough=.5): return plain(name, (srgb(a), srgb(b)), rough, grain=240, relief=.0003, wear=.3)


# ------------------------------------------------------------------------------------------------ the case
def halves():
    metal_, rub = shell_metal(), plain('gasket', (srgb('1c1c1e'), srgb('0e0e10')), .8); t = .0032
    def shell(h, ribs):
        prof = [(.012, 0), (.005, .0015), (.0015, .005), (0, .012)]
        for z in ribs: prof += [(0, z - .0055), (-.0022, z - .0035), (-.0022, z + .0035), (0, z + .0055)]
        prof += [(0, h - .013), (-.0035, h - .0115), (-.0035, h - .0012), (-.0025, h), (.0022, h), (t, h - .0008), (t, .012), (t + .006, t + .0005)]; return tray(prof, W, D, .026, metal_, 9)
    base = [shell(H, (.030, .050, .070)), tray([(.0008, H - .0006), (.0006, H + .0012), (.0026, H + .0012), (.0028, H - .0006)], W, D, .026, rub, 9, (False, False))]; lid = [shell(LID, (.026,))]
    # Raised fields pressed into the lid and the front, corner shoes, feet.
    for x in (-.108, .108): lid.append(rbox((.185, .255, .004), .0018, metal_).move((x, 0, .0004)))
    steel = metal('steel', srgb('a3a5a6'), srgb('3a342c'), .3, 1., .5)
    for part, h in ((base, H), (lid, LID)):
        for sx in (-1, 1):
            for sy in (-1, 1):
                g = np.linspace(0, math.pi / 2, 9); c = np.array([sx * (W - .026), sy * (D - .026)]); pts = [np.r_[c + .0285 * np.array([sx * math.cos(a), sy * math.sin(a)]), 0] for a in g]; pts = [pts[0] + np.array([0, -sy * .012, 0])] + pts + [pts[-1] + np.array([-sx * .012, 0, 0])]; pts = np.array(pts); m = len(pts); v = np.concatenate([pts + np.array([0, 0, z]) + np.outer(np.ones(m), [0, 0, 0]) - np.c_[(pts[:, :2] - c) * k, np.zeros(m)] for z, k in ((-.0012, .55), (-.0014, .12), (.0004, .0), (.030, .0), (.0312, .03), (.0312, .10))]); f = grid_faces(6, m).tolist(); f = f if sx * sy > 0 else [q[::-1] for q in f]; part.append(Part(v, f, steel))
                a = math.pi / 4; q = c + .0288 * np.array([sx * math.cos(a), sy * math.sin(a)]); [part.append(lathed([(.0032, 0), (.0030, .0010), (.0016, .0017), (.001, .0018)], 10, steel, (*q, z), turned(z=math.degrees(math.atan2(sy, sx))) @ turned(y=90))) for z in (.010, .022)]
    for sx in (-1, 1):
        for sy in (-1, 1): base.append(lathed([(.0085, -.004), (.0095, -.003), (.0095, .002)], 16, rub, (sx * .18, sy * .115, 0)))
    # Latches, a handle, hinges.
    for x in (-.135, .135):
        base.append(rbox((.036, .0035, .040), .0012, steel).move((x, -D - .0035, H - .026))); base.append(rbox((.026, .006, .024), .002, steel).move((x, -D - .0070, H - .030), turned(x=-7))); [base.append(tube([np.array([x + s * .0145, -D - .0075, H - .020]), np.array([x + s * .0145, -D - .0085, H - .002]), np.array([x + s * .012, -D - .0090, H + .010])], .0013, 6, steel)) for s in (-1, 1)]; base.append(tube([np.array([x - .0125, -D - .0090, H + .010]), np.array([x + .0125, -D - .0090, H + .010])], .0013, 6, steel)); lid.append(rbox((.030, .0055, .010), .0016, steel).move((x, -D - .0045, LID - .016))); [base.append(lathed([(.0022, 0), (.0020, .0008), (.001, .0012)], 8, steel, (x + sx * .0135, -D - .0052, H - .041), turned(x=90))) for sx in (-1, 1)]
    for s in (-1, 1): base.append(rbox((.015, .010, .022), .002, steel).move((s * .062, -D - .0045, .055)))
    grip = smooth_path([(-.062, -D - .010, .055), (-.061, -D - .014, .040), (-.050, -D - .017, .027), (-.030, -D - .018, .024), (.030, -D - .018, .024), (.050, -D - .017, .027), (.061, -D - .014, .040), (.062, -D - .010, .055)], 42); base.append(tube(grip, .0036, 9, steel)); g = grip[(np.abs(grip[:, 0]) < .040)]; base.append(tube(g, .0072 + .0007 * np.cos(np.linspace(0, 1, len(g)) * 60), 12, plain('grip', (srgb('2a2523'), srgb('131112')), .75)))
    for x in (-.14, .14):
        for k in range(3): (base if k % 2 == 0 else lid).append(tube([np.array([x - .024 + k * .0165, D + .0048, H + .0004 if k % 2 == 0 else LID + .0004]), np.array([x - .024 + k * .0165 + .0155, D + .0048, H + .0004 if k % 2 == 0 else LID + .0004])], .0044, 10, steel))
        base.append(rbox((.050, .0022, .022), .0009, steel).move((x, D + .0024, H - .016))); lid.append(rbox((.050, .0022, .020), .0009, steel).move((x, D + .0024, LID - .015)))
    return base, lid


POCKETS = [  # places cut into the foam: middle, half as wide and deep, corner, bottom
    ((-.140, .000), (.070, .1335), .006, .030), ((.022, .066), (.056, .056), .050, .040), ((.022, -.042), (.070, .017), .0165, .062), ((.022, -.098), (.076, .024), .010, .068), ((.158, .006), (.044, .126), .008, .028)]


def lining():
    def f(p):
        d = block(p, (0, 0, .046), (W - .0045, D - .0045, .043), .004); k = np.maximum(np.abs(p[:, 0]) - (W - .0245), 0), np.maximum(np.abs(p[:, 1]) - (D - .0245), 0); d = np.maximum(d, np.where((k[0] > 0) & (k[1] > 0), np.hypot(*k) - .020, -9.))
        for i, ((x, y), (hx, hy), c, z) in enumerate(POCKETS):
            if i == 4: continue
            q = np.abs(p[:, :2] - vec(x, y)) - (vec(hx, hy) - c); e = np.maximum(np.hypot(np.maximum(q[:, 0], 0), np.maximum(q[:, 1], 0)) + np.minimum(q.max(1), 0) - c, z - p[:, 2]); d = carve(d, e, .004)
        for ix in range(3):
            for iy in range(7): d = carve(d, np.maximum(np.hypot(p[:, 0] - (.131 + ix * .027), p[:, 1] - (-.105 + iy * .0355)) - .0102, .038 - p[:, 2]), .003)
        for x, y in ((-.052, -.042), (.096, -.042)): d = carve(d, limb(p, (x, y - .012, .094), (x, y + .012, .094), .013), .004)
        return d + .0004 * noise(p * 160, 3)
    return sculpt(f, (-W, -D, -.002), (W, D, .094), .0019, 9000, foam(), keep=True)


def tool(kind, steel, brass, black, tin):
    """One of the instruments that stand in the holes of the foam."""
    if kind == 0:       # a canister with a milled cap
        return [lathed([(.0088, 0), (.0092, .001), (.0092, .046), (.0080, .049)], 20, black),
                lathed([(.0080, .048), (.0097, .049), (.0097, .060), (.0088, .062), (.001, .0622)], 20, tin)]
    if kind == 1:       # a probe with rings round its grip
        rings = [lathed([(.0060, z), (.0068, z + .0014), (.0060, z + .0028)], 16, steel) for z in (.044, .050, .056)]
        return rings + [lathed([(.0060, 0), (.0060, .062), (.0036, .066), (.0014, .070), (.0012, .098), (.001, .099)], 14, steel)]
    if kind == 2:       # a valve with a cross handle
        cross = [tube([np.array([-.0115 * c, -.0115 * s, .066]), np.array([.0115 * c, .0115 * s, .066])], .0017, 8, brass) for c, s in ((1, 0), (0, 1))]
        return cross + [lathed([(.0085, 0), (.0085, .040), (.0060, .044), (.0060, .050), (.0076, .051), (.0076, .056), (.0030, .058), (.0030, .068), (.001, .069)], 18, brass)]
    # a pin with a spring round it
    g = np.linspace(0, 8 * 2 * math.pi, 120)
    spring = tube(np.stack([.0068 * np.cos(g), .0068 * np.sin(g), np.linspace(.036, .066, 120)], 1), .0011, 6, steel)
    return [spring, lathed([(.0085, 0), (.0085, .034), (.0034, .036), (.0034, .070), (.0060, .071), (.0060, .076), (.001, .077)], 18, tin)]


def contents():
    """What lies in the lower half. Returns solid things and things of glass."""
    out, glass = [], []; steel = metal('steel', srgb('a3a5a6'), srgb('3a342c'), .3, 1., .5); brass = metal('brass', srgb('a58550'), srgb('4a3a22'), .3, .7, .5); black = plain('bakelite', (srgb('26221f'), srgb('121010')), .35, grain=140, relief=.0002); green = paint('green_paint', srgb('4d6a4b')); cream = paint('cream_paint', srgb('3c372e'), .45, .7); red = paint('red_paint', srgb('8c2c1c'))
    # Seed boxes: a tray of twelve places, each with its own kind.
    x0, y0, hx, hy = -.140, .0, .068, .131; out.append(tray([(.002, .031), (0, .033), (0, .0865), (.0004, .088), (.0016, .088), (.002, .0865), (.002, .036)], hx, hy, .005, cream, 4).move((x0, y0, 0)))
    for i in range(1, 3): out.append(rbox((.0018, hy * 2 - .003, .046), .0006, cream, 1).move((x0 - hx + 2 * hx * i / 3, y0, .060)))
    for i in range(1, 4): out.append(rbox((hx * 2 - .003, .0018, .046), .0006, cream, 1).move((x0, y0 - hy + 2 * hy * i / 4, .060)))
    kinds = [seeds('corn', '7a6238', '4a3820'), seeds('bean', '4a2a1e', '28150e', .3), seeds('pea', '5d6242', '3a3e2a', .45), seeds('pumpkin', '9b907a', '6b604a'), seeds('sunflower', '35302b', '8b8374'), seeds('wheat', 'c2a066', '86663a'), seeds('mustard', '8a6a2c', '4e3716', .4), seeds('melon', '2b1b12', '110b08', .3), seeds('squash', 'c9b483', '94794a'), seeds('lentil', '9c6a3c', '64401f'), seeds('cotton', '5d4b38', '382b1f', .8), seeds('barley', 'b59662', '7b5f35')]; sizes = [(.0052, .0044, .0032), (.0066, .0040, .0036), (.0040, .0040, .0038), (.0085, .0050, .0017), (.0075, .0036, .0024), (.0042, .0019, .0018), (.0019, .0019, .0019), (.0062, .0040, .0016), (.0078, .0044, .0017), (.0032, .0032, .0014), (.0042, .0032, .0030), (.0052, .0020, .0018)]
    for k in range(12):
        i, j = k % 3, k // 3; cx, cy = x0 - hx + 2 * hx * (i + .5) / 3, y0 - hy + 2 * hy * (j + .5) / 4; top = r.uniform(.058, .074); a, b, c = sizes[k]; u, w = np.meshgrid(np.linspace(-1, 1, 9), np.linspace(-1, 1, 11)); g = np.stack([u.ravel() * .0208, w.ravel() * .0310, np.zeros(99)], 1); lean = r.normal(0, .12, 2); hill = lambda x, y: top + .006 * (1 - (x / .022) ** 2) * (1 - (y / .032) ** 2) + x * lean[0] + y * lean[1]; g[:, 2] = hill(g[:, 0], g[:, 1]) - max(b, .003) * .9; g[:, :2] += (cx, cy); out.append(Part(g, grid_faces(11, 9), kinds[k]))
        for _ in range(int(np.clip(.0022 / (a * b) * .75, 28, 120))): x, y = r.uniform(-.0190, .0190), r.uniform(-.029, .029); s = lathe([(.001, -1), (.72, -.62), (1, 0), (.72, .62), (.001, 1)], 6, kinds[k]); s.v = s.v[:, [2, 1, 0]] * vec(a, b, c); s.f = [q[::-1] for q in s.f]; s.rest = s.v.copy() + r.random(3).astype(np.float32); out.append(s.move((cx + x, cy + y, hill(x, y) + r.uniform(-.2, .5) * c), turned(r.uniform(-35, 35), r.uniform(-35, 35), r.uniform(0, 360))))
    # The soil gauge: a round brass instrument with a dial under glass, its probe on a coiled cord.
    c = np.array([.022, .066, .040]); out.append(lathed([(.046, 0), (.047, .003), (.047, .034), (.050, .037), (.050, .045), (.047, .048), (.040, .049), (.0385, .046), (.0385, .044)], 64, black, c)); out.append(lathed([(.0392, .0435), (.0392, .0465), (.030, .0472), (.0275, .0460), (.0265, .0425)], 56, brass, c)); face = lathed([(.0275, .0420), (.001, .0421)], 48, dial()); face.rest = face.v * vec(.75, .75, 1); face.f = face.f[:-1] + [q for q in face.f[-1:] ]; out.append(face.move(c)); n = c + np.array([0, 0, .0432]); a = 2.2; w = np.array([math.cos(a), math.sin(a), 0]); s = np.array([-w[1], w[0], 0]); out.append(Part([n - w * .005 - s * .0011, n - w * .005 + s * .0011, n + w * .0215], [[2, 1, 0]], red)); out.append(lathed([(.0024, .042), (.0024, .0445), (.001, .0447)], 12, brass, c)); glass.append(lathed([(.0272, .0462), (.020, .0476), (.010, .0484), (.0001, .0486)], 40, None, c))
    for i in range(4): g = i * math.pi / 2 + .78; out.append(lathed([(.0024, .0486), (.0022, .0494), (.001, .0497)], 8, brass, c + np.array([math.cos(g), math.sin(g), 0]) * .0437))
    out.append(knob(.0062, .009, black, 14).move(c + np.array([.050, 0, .020]), turned(y=90)))
    # In the long bed: the probe. In the front one: a hand trowel and a syringe.
    out += [p.move((-.043, -.042, .0745), turned(y=90)) for p in (lathe([(.001, 0), (.0040, .002), (.0085, .004), (.0095, .008), (.0095, .046), (.0080, .050), (.0065, .052), (.0065, .058), (.0045, .060), (.0030, .062)], 24, black), lathe([(.0026, .060), (.0026, .112), (.0018, .120), (.001, .128)], 12, steel))]
    out += [p.move((-.043, -.042, .0745), turned(y=90)) for p in [lathe([(.0099, z), (.0104, z + .0012), (.0099, z + .0024)], 24, brass) for z in (.012, .018, .024, .030, .036)]]
    g = np.linspace(0, 13 * 2 * math.pi, 150); u = np.linspace(0, 1, 150); mid = smooth_path([(-.045, -.040, .076), (-.054, -.028, .090), (-.050, .002, .0955), (-.034, .030, .0955), (-.026, .046, .088)], 150); t, a, b = frames(mid); out.append(tube(mid + .0036 * (np.cos(g)[:, None] * a + np.sin(g)[:, None] * b), .00125, 5, plain('cord_black', (srgb('2b2523'), srgb('151212')), .6)))
    k, w = np.linspace(-.034, .040, 26), np.linspace(-1, 1, 11); wide = np.interp(k, [-.034, -.026, -.014, .012, .024, .034, .0385, .040], [.0055, .0110, .0138, .0146, .0118, .0062, .0022, .0003]); top_ = np.stack([np.repeat(k, 11), (wide[:, None] * w).ravel(), (.0052 * (wide[:, None] * w / .0145) ** 2 - .0012 * np.cos(np.clip(k + .034, 0, .03) / .03 * math.pi / 2)[:, None] * np.exp(-(w * 3) ** 2)).ravel()], 1); under = top_ - vec(0, 0, .0013); n = len(top_); f = grid_faces(26, 11); f = f if np.cross(top_[f[0, 1]] - top_[f[0, 0]], top_[f[0, 2]] - top_[f[0, 0]])[2] > 0 else f[:, ::-1]
    rim = np.r_[np.arange(0, 11), np.arange(21, n, 11), np.arange(n - 2, n - 12, -1), np.arange(n - 22, 0, -11)]; turn_ = np.roll(rim, -1); side = np.stack([rim, turn_, turn_ + n, rim + n], 1); m_ = (top_[rim] + top_[turn_]) / 2 - top_.mean(0); out_ = np.cross(top_[turn_] - top_[rim], (0, 0, -1.)); side = side[:, ::-1] if (out_ * m_).sum() < 0 else side; b = Part(np.concatenate([top_, under]), f.tolist() + (f[:, ::-1] + n).tolist() + side.tolist(), steel)
    out.append(b.move((.058, -.104, .0745))); out.append(tube(smooth_path([(.026, -.104, .0750), (.016, -.104, .0765), (.008, -.104, .0835), (-.004, -.104, .0835)], 12), .0026, 8, steel)); out.append(lathe([(.001, 0), (.0062, .001), (.0072, .006), (.0066, .020), (.0082, .036), (.0088, .044), (.0070, .050), (.001, .051)], 20, wood('trowel_handle', srgb('4a3726'), srgb('22170d'), .8)).move((-.0005, -.104, .0835), turned(y=-90)))
    y = -.0855; glass.append(lathed([(.0052, 0), (.0052, .044), (.0030, .047)], 18, None, (-.022, y, .0755), turned(y=90))); out.append(lathed([(.001, .006), (.0046, .006), (.0046, .031), (.001, .031)], 14, plain('green_brew', (srgb('3a432c'), srgb('20271a')), .25), (-.022, y, .0755), turned(y=90))); out += [p.move((-.022, y, .0755), turned(y=90)) for p in (lathe([(.0030, .046), (.0030, .052), (.0008, .053), (.0007, .078), (.001, .079)], 12, steel), lathe([(.0088, -.003), (.0088, 0), (.0054, .001), (.0054, .003)], 20, steel), lathe([(.001, -.022), (.0066, -.022), (.0066, -.020), (.0018, -.019), (.0018, .001)], 16, steel))]
    # Instruments stand in rows, each in its own hole.
    tin = metal('tin', srgb('7d7f7d'), srgb('2c2925'), .38, 1., .6)
    for ix in range(3):
        for iy in range(7):
            if (ix, iy) in ((1, 2),): continue
            at = np.array([.131 + ix * .027, -.105 + iy * .0355, .0385 + r.uniform(0, .004)])
            turn = turned(r.uniform(-2.5, 2.5), r.uniform(-2.5, 2.5), r.uniform(0, 360))
            out += [p.move(at, turn) for p in tool(int(r.integers(4)), steel, brass, black, tin)]
    # A paper packet of seed tucked in at the front, folded and tied.
    p = rbox((.050, .036, .010), .004, label('packet', 330.), 2); p.v += .0011 * noise(p.v * 90, 4)[:, None]; p.rest = p.v.copy(); out.append(p.move((-.030, -.110, .0745), turned(x=8, z=6))); return out, glass


def upstairs():
    """The inside of the lid, before it is raised: a panel with the screen between a gauge, a coil and vials held by loops. Lies face up at height LID."""
    out, glass = [], []; z = .034; steel = metal('steel', srgb('a3a5a6'), srgb('3a342c'), .3, 1., .5); brass = metal('brass', srgb('a58550'), srgb('4a3a22'), .3, .7, .5); black = plain('bakelite', (srgb('26221f'), srgb('121010')), .35, grain=140, relief=.0002); web = plain('webbing', (srgb('3f3b30'), srgb('25221b')), .9, grain=600, relief=.0006, wear=.3); red = paint('red_paint', srgb('8c2c1c')); grey = paint('panel_paint', srgb('4a5250'), .5, .8)
    def pad(p): d = block(p, (0, 0, z - .015), (W - .0045, D - .0045, .015), .005); k = np.maximum(np.abs(p[:, 0]) - (W - .0245), 0), np.maximum(np.abs(p[:, 1]) - (D - .0245), 0); d = np.maximum(d, np.where((k[0] > 0) & (k[1] > 0), np.hypot(*k) - .020, -9.)); quilt = np.abs(((p[:, 0] + p[:, 1]) / .036) % 1 - .5) * np.abs(((p[:, 0] - p[:, 1]) / .036) % 1 - .5); return d + .0030 * np.exp(-quilt * 60) * (p[:, 2] > .02) + .0004 * noise(p * 140, 5)
    soft, high = sculpt(pad, (-W, -D, -.004), (W, D, z + .004), .0021, 5200, foam(), keep=True)
    # The panel.
    cx = -.004; top = z + .012; out.append(rbox((.176, .220, .016), .0035, grey, 3).move((cx, .0, z + .004))); sx, sy, sw, sh = cx, .040, .058, .044          # middle of the screen, half as wide and high
    out.append(tray([(-.012, top - .002), (-.012, top + .0035), (-.0105, top + .0050), (-.002, top + .0050), (0, top + .0038), (.0022, top + .0008), (.0024, top - .001)], sw, sh, .008, black, 6, (False, False)).move((sx, sy, 0)))
    n, m = 25, 19; u, w = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, m)); screen = Part(np.stack([sx + u.ravel() * (sw - .0008), sy + w.ravel() * (sh - .0008), top + .0004 + .0026 * (1 - u.ravel() ** 2 * .5 - w.ravel() ** 2 * .5)], 1), grid_faces(m, n), None, uv=np.stack([(u.ravel() + 1) / 2, (w.ravel() + 1) / 2], 1))
    [out.append(lathed([(.0024, 0), (.0022, .0009), (.001, .0013)], 8, steel, (cx + a * .080, b * .102, top))) for a in (-1, 1) for b in (-1, 1)]
    for i, x in enumerate((-.060, -.030)): out.append(knob(.0098, .012, black, 16).move((cx + x, -.042, top))); q = lathed([(.0128, 0), (.0128, .0009), (.001, .0010)], 28, steel, (cx + x, -.042, top)); out.append(q); out.append(rbox((.0012, .0080, .0008), .0003, plain('mark', (srgb('d8d2be'), srgb('b5ad95'))), 1).move((cx + x + .002 * i, -.0385, top + .0122), turned(z=-30 + 75 * i)))
    for i in range(4): x = cx + .004 + i * .019; out.append(lathed([(.0052, 0), (.0052, .0022), (.0040, .0030), (.0030, .0032)], 12, steel, (x, -.040, top))); out.append(lathed([(.0016, .002), (.0019, .008), (.0026, .014), (.0020, .0165), (.001, .0168)], 10, steel, (x, -.040, top), turned(x=24 if i % 3 else -24)))
    for i in range(3): out.append(lathed([(.0050, 0), (.0050, .0016), (.0040, .0022)], 14, brass, (cx - .064 + i * .017, -.070, top))); out.append(lathed([(.0038, .0010), (.0036, .0036), (.0020, .0050), (.001, .0053)], 12, plain(f'lamp_{i}', ((srgb('7e2a18'), srgb('4d150b')), (srgb('9a7a24'), srgb('5b4310')), (srgb('3c6b34'), srgb('1f3e1b')))[i], .15), (cx - .064 + i * .017, -.070, top)))
    for i in range(9): out.append(rbox((.0024, .024, .0016), .0007, plain('slot', (srgb('0b0b0c'), srgb('050506')), .9), 1).move((cx + .006 + i * .0070, -.076, top)))
    out.append(rbox((.066, .012, .0008), .0003, label('plate', 260.), 1).move((cx - .046, -.094, top + .0002)))
    # At the right a great gauge, and under it a glass coil that something is cooked in; pipes run from both round the panel.
    cx2, cy2 = .158, -.084
    at = np.array([cx2, cy2, z])
    out.append(lathed([(.041, 0), (.042, .003), (.042, .020), (.045, .023), (.045, .030), (.042, .033), (.036, .034), (.0345, .031), (.0345, .029)], 64, black, at))
    out.append(lathed([(.0352, .0285), (.0352, .0315), (.0275, .0322), (.0252, .0310), (.0242, .0275)], 56, brass, at))
    face = lathed([(.0345, .0280), (.001, .0281)], 48, dial()); face.rest = face.v * vec(.60, .60, 1); out.append(face.move(at))
    needle = at + np.array([0, 0, .0292]); a = 2.5; w = np.array([math.cos(a), math.sin(a), 0]); side = np.array([-w[1], w[0], 0])
    out.append(Part([needle - w * .006 - side * .0013, needle - w * .006 + side * .0013, needle + w * .028], [[2, 1, 0]], red)); out.append(lathed([(.0030, .028), (.0030, .0305), (.001, .0307)], 12, brass, at))
    glass.append(lathed([(.0343, .0318), (.025, .0334), (.012, .0343), (.0001, .0346)], 40, None, at))
    rows = [np.array([.134 + (.052 if (k // 2) % 2 == (k % 2) else 0), -.022 + (k // 2) * .0165, z + .010]) for k in range(18)]
    out.append(tube(smooth_path(rows, 260), .0044, 9, steel)); [out.append(rbox((.004, .150, .006), .001, black, 1).move((.160 + s_ * .018, .046, z + .003))) for s_ in (-1, 1)]
    def pipe_(points, r, mat): return tube(smooth_path([np.array(p) for p in points], 90), r, 10, mat)
    copper = metal('copper', srgb('a5613a'), srgb('3d2417'), .34, .8, .6)
    out.append(pipe_([(.124, -.100, z + .010), (.108, -.106, z + .010), (.100, -.118, z + .010), (.080, -.126, z + .011), (-.080, -.126, z + .011), (-.100, -.120, z + .011), (-.106, -.104, z + .010), (-.112, -.094, z + .008)], .0046, copper))
    out.append(pipe_([(.130, .118, z + .010), (.116, .122, z + .010), (.106, .112, z + .010), (.101, .080, z + .010), (.101, -.060, z + .010), (.106, -.072, z + .010), (.122, -.076, z + .010)], .0036, brass))
    out.append(pipe_([(.186, .118, z + .010), (.176, .127, z + .010), (.150, .129, z + .010), (-.090, .127, z + .010), (-.104, .120, z + .010), (-.110, .104, z + .010)], .0046, steel))
    for x_, y_ in ((.040, -.126), (-.040, -.126), (.040, .1275), (-.040, .1275), (.101, .020), (.101, -.030)):
        flat_ = abs(y_) > .1
        out.append(lathed([(.0062, -.004), (.0070, -.003), (.0070, .003), (.0062, .004)], 6, brass, (x_, y_, z + .0108), turned(y=90) if flat_ else turned(x=90)))
    # Brass contacts stand in rows on both sides of the screen, each with its wire, and a pipe with two valves runs up beside the panel.
    for side_ in (-1, 1):
        for k in range(6):
            at_ = np.array([cx + side_ * .073, .004 + k * .0145, top])
            out.append(lathed([(.0050, 0), (.0050, .0030), (.0034, .0040), (.0034, .0085), (.0046, .0090), (.0040, .0110), (.001, .0115)], 12, brass, at_))
            if k: out.append(pipe_([at_ + (0, 0, .006), at_ + (side_ * .008, -.004, .009), at_ + (side_ * .008, -.011, .009), at_ + (0, -.0145, .006)], .0011, copper if k % 2 else black))
    out.append(pipe_([(-.0985, -.100, z + .010), (-.0985, .0, z + .011), (-.0985, .100, z + .010)], .0040, brass))
    for y_ in (-.070, .048):
        wheel = np.linspace(0, 2 * math.pi, 28); hub = np.array([-.0985, y_, z + .026])
        out.append(tube(hub + np.stack([.0125 * np.cos(wheel), .0125 * np.sin(wheel), 0 * wheel], 1), .0021, 7, copper, caps=False))
        out += [tube([hub - np.array(w_) * .012, hub + np.array(w_) * .012], .0014, 6, copper) for w_ in ((1, 0, 0), (0, 1, 0))]
        out.append(lathed([(.0060, -.018), (.0060, -.010), (.0028, -.008), (.0028, .002), (.001, .003)], 12, brass, hub))
    # Under the vials at the left a finned box, which gets warm, with its wires.
    for k in range(9): out.append(rbox((.0030, .046, .020), .0008, black, 1).move((-.186 + k * .0078, .096, z + .012)))
    out.append(rbox((.072, .040, .012), .002, grey, 2).move((-.155, .096, z + .006)))
    cord = plain('cord_red', (srgb('7c2a1c'), srgb('401009')), .6)
    for k in range(3): out.append(pipe_([(-.120, .082 + k * .008, z + .010), (-.108, .080 + k * .010, z + .016), (-.100, .060 + k * .012, z + .012), (-.094, .050 + k * .012, z + .013)], .0014, cord if k % 2 else black))
    x = -.156
    for i in range(4):
        a = x - .036 + i * .0235; at, turn = np.array([a, -.080, z + .0095]), turned(x=-90); glass.append(lathed([(.001, 0), (.0060, .0015), (.0086, .006), (.0088, .010), (.0088, .118), (.0072, .121), (.0098, .1225), (.0098, .125), (.0070, .126)], 18, None, at, turn)); lev = r.uniform(.070, .108); out.append(lathed([(.001, .001), (.0054, .0022), (.0079, .0065), (.0081, .010), (.0081, lev), (.001, lev + .001)], 14, (plain('green_brew', (srgb('3a432c'), srgb('20271a')), .25), seeds('fill_soil', '3a2a1b', '1d140c', .95), plain('amber_brew', (srgb('5a3d20'), srgb('2f1d0d')), .2), seeds('fill_wheat', 'c2a066', '86663a'))[i], at, turn)); out.append(lathed([(.0068, .118), (.0070, .127), (.0082, .138), (.0076, .1395), (.001, .1395)], 16, plain('cork', (srgb('5e4a34'), srgb('33261a')), .9, grain=500, relief=.0008), at, turn))
    def strap(x0, x1, y, bumps, high):
        m = 90; u = np.linspace(x0, x1, m); h = np.full(m, z + .0012)
        for c, w in bumps: h = np.maximum(h, z + .0012 + high(c) * np.sqrt(np.clip(1 - ((u - c) / w) ** 2, 0, 1)))
        h = np.convolve(np.pad(h, 2, 'edge'), np.ones(5) / 5, 'valid'); v = np.concatenate([np.stack([u, np.full(m, y + s), h + k], 1) for s, k in ((-.0085, -.001), (-.0082, .0006), (.0082, .0006), (.0085, -.001))]); q = grid_faces(4, m); out.append(Part(v, q, web, np.stack([v[:, 0], v[:, 1], v[:, 2] * 0], 1))); [out.append(lathed([(.0028, 0), (.0026, .0008), (.001, .0012)], 10, brass, (e, y, z + .0014))) for e in (x0 + .003, x1 - .003)]
    for y in (-.052, .018): strap(-.208, -.100, y, [(x - .036 + i * .0235, .0125) for i in range(4)], lambda c: .0185)
    return out, glass, screen, soft, high


VIEWS = {'front': ((0, .05, .15), (0, -1.25, .72), 60, (1300, 1100)), 'three': ((0, .03, .13), (.78, -.92, .66), 60, (1300, 1100)), 'close': ((.03, .0, .10), (-.16, -.40, .42), 40, (1400, 1000)), 'lid': ((-.01, .18, .24), (.10, -.36, .40), 45, (1400, 1000)), 'back': ((0, .05, .13), (-.8, 1.0, .5), 60, (1200, 1000))}
LIGHTS = [('AREA', (-.9, -.9, 1.3), (0, 0, .1), 26, (1, .93, .84), .5), ('AREA', (1.2, -.4, .8), (0, 0, .1), 12, (.70, .82, 1), .7), ('AREA', (.3, 1.2, 1.2), (0, 0, .15), 14, (.9, .95, 1), .4)]
if not ARGS or ARGS[0] != 'look':
    bpy.ops.wm.read_factory_settings(use_empty=True); base, lid = halves(); things, clear = contents(); up, clear2, screen, soft, soft_hi = upstairs(); bed, bed_hi = lining()
    # The lid is modelled open side up; it is turned so that its open side looks at whoever sits before the case.
    def lift(ps):
        for p in ps: p.v = ((p.v - vec(0, D + .0048, LID + .0004)) * vec(1, -1, -1) * vec(1, -1, 1)); p.f = [list(q)[::-1] for q in p.f]; p.v = (p.v @ turned(x=-OPEN).T + vec(0, D + .0048, H + .0004)).astype(np.float32)
        return ps
    lift(lid + up + clear2 + [screen, soft, soft_hi]); solid = base + lid + things + up + [bed, soft]; count = lambda ps: sum(sum(len(f) - 2 for f in p.f) for p in ps); print('case', count(base + lid), 'things', count(things), 'lid', count(up), 'foam', count([bed, soft]), 'glass', count(clear + clear2), flush=True)
    o = together('garden_kit', solid)
    m = o.modifiers.new('w', 'WEIGHTED_NORMAL'); m.keep_sharp = False; m.weight = 60; bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='w'); unwrap(o, 60, .0015); bake(o, 'garden_kit', 2048, small={'orm': 1024}, two_sided=True)
    g = bpy.data.materials.new('Glass'); g.use_nodes = True; b = g.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (.30, .38, .34, 1); b.inputs['Alpha'].default_value = .13; b.inputs['Roughness'].default_value = .06; g.surface_render_method = 'BLENDED'
    for p in clear + clear2: p.mat = g
    s = bpy.data.materials.new('Screen'); s.use_nodes = True; b = s.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (.010, .016, .014, 1); b.inputs['Roughness'].default_value = .10; screen.mat = s
    export(NAME, [o, together('glass', clear + clear2), mesh_object('screen', screen)], 92)
look(NAME, VIEWS, LIGHTS, samples=40, only=ARGS[1].split(',') if len(ARGS) > 1 else None)
