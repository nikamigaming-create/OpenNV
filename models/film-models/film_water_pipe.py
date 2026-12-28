"""A tall water pipe of blue and white glazed ware with brass between, and a wound hose.

    blender -b -P film_water_pipe.py [-- look [front,close]]
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
from surfaces import *

NAME = 'film_water_pipe'


def curve2(points, n): p = smooth_path([(a, b, 0) for a, b in points], n); return [(float(a), float(b)) for a, b, _ in p]


# ------------------------------------------------------------------------------------------------ what the painter drew
def painting(name, height, girth, registers, h=1024, w=2048):
    """Bands of ornament over the whole height of a vessel; each gives lines and washes in cobalt."""
    v, u = np.mgrid[:h, :w]; v = (1 - (v + .5) / h) * height; u = (u + .5) / w * girth; line, wash = np.full((h, w), 9.), np.full((h, w), 9.)
    for z0, z1, count, motif in registers:
        m = (v >= z0) & (v < z1); cell = girth / count; x = (u[m] / cell) % 1 * cell - cell / 2; flip = np.where((np.floor(u[m] / cell).astype(int)) % 2, -1, 1); a, b = motif(x, v[m] - z0, cell, z1 - z0, flip); line[m] = np.minimum(line[m], a); wash[m] = np.minimum(wash[m], b)
        for z, t in ((z0, .0011), (z1, .0011)): line = np.minimum(line, np.abs(v - z) - t)
    k_ = min(1, height / .45); r = np.random.default_rng(3); f = np.fft; k = np.exp(-((f.fftfreq(h)[:, None] * 26) ** 2 + (f.rfftfreq(w)[None] * 26) ** 2)); soft = f.irfft2(f.rfft2(r.standard_normal((h, w))) * k, s=(h, w)); soft /= soft.std(); k = np.exp(-((f.fftfreq(h)[:, None] * 7) ** 2 + (f.rfftfreq(w)[None] * 7) ** 2)); fine = f.irfft2(f.rfft2(r.standard_normal((h, w))) * k, s=(h, w)); fine /= fine.std()
    ink = step(.0006 * k_, -.0004 * k_, line + .00022 * k_ * fine) * np.clip(.86 + .14 * soft, .5, 1); edge = np.clip(1 + wash / .006, 0, 1); fill = step(.0004, -.0004, wash + .0002 * k_ * fine) * np.clip(.38 + .30 * edge + .16 * soft, .12, .85); a = np.maximum(ink, fill)
    pic = bpy.data.images.new(name, w, h, is_data=True); pic.pixels.foreach_set(np.dstack([a, a, a, np.ones_like(a)])[::-1].astype(np.float32).ravel()); pic.pack(); return pic


def seg2(x, y, ax, ay, bx, by): dx, dy = bx - ax, by - ay; t = np.clip(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0, 1); return np.hypot(x - ax - t * dx, y - ay - t * dy)


def leaf(x, y, cx, cy, turn, long, wide):
    c, s = math.cos(turn), math.sin(turn); a, b = (x - cx) * c + (y - cy) * s, -(x - cx) * s + (y - cy) * c; t = np.clip(a / long, 0, 1); d = np.abs(b - .12 * long * np.sin(t * math.pi)) - wide * np.sin(math.pi * t ** .75); return np.where((a > 0) & (a < long), d, 9.), np.where((a > 0) & (a < long * .9), np.abs(b - .12 * long * np.sin(t * math.pi)), 9.)


def curl(x, y, cx, cy, size, way, start=0.):
    rad, ang = np.hypot(x - cx, y - cy), np.arctan2((y - cy) * way, x - cx) / (2 * math.pi) - start; gap = size / 1.6; k = np.round(rad / gap - ang); r = (k + ang) * gap; return np.where((rad < size) & (r > 0), np.abs(rad - r), 9.)


def peonies(x, y, w, h, flip):
    """A winding stem with a great flower in each turn, leaves and tendrils."""
    x = x * 1.; y0 = h / 2; line, wash = np.full_like(x, 9.), np.full_like(x, 9.); R = min(w, h) * .335; dx, dy = x, y - y0; rad, ang = np.hypot(dx, dy), np.arctan2(dy, dx)
    for size, petals, turn in ((1., 9, 0.), (.70, 8, .35), (.42, 6, .1)):
        lobe = np.abs(np.cos(petals * (ang + turn) / 2)); rim = R * size * (.76 + .24 * lobe ** .6 + .02 * np.cos(petals * 3 * ang)); line = np.minimum(line, np.abs(rad - rim) - .0007); vein = np.abs(((ang + turn) * petals / (2 * math.pi) * 3) % 1 - .5) / 3 / petals * 2 * math.pi * rad; line = np.minimum(line, np.where((rad < rim * .97) & (rad > rim * .74), vein - .00015, 9)); wash = np.minimum(wash, np.where((rad < rim) & (rad > rim * (.80 - .1 * lobe)), rad - rim, 9))
    line = np.minimum(line, np.abs(rad - R * .15) - .0008); wash = np.minimum(wash, rad - R * .15); clear = rad > R * 1.05
    for s in (-1, 1):
        u = np.clip(np.abs(x) / (w / 2), 0, 1) * math.pi; stem = np.abs(y - (y0 - h * .40 * np.cos(u))) / np.sqrt(1 + (h * .40 * np.sin(u) * 2 * math.pi / w) ** 2); stem = np.where(clear & (s * x >= 0), stem, 9); line = np.minimum(line, stem - .0011)
        for cx, cy, turn, long, wide in ((.30, .33, .9, .17, .030), (.44, -.05, 2.2, .16, .028), (.20, -.40, -.35, .15, .026), (.38, .43, -2.6, .15, .024), (.47, .18, -.9, .14, .025), (.33, -.28, 1.2, .13, .022)):
            a, b = leaf(s * x, y - y0, cx * w, cy * h, turn, long * h, wide * h); a = np.where(clear, a, 9); line = np.minimum(line, np.abs(a) - .0006); wash = np.minimum(wash, a); line = np.minimum(line, np.where(clear, b, 9) - .0002)
        for cx, cy, size, way in ((.40, -.36, .075, 1), (.27, .43, .06, -1), (.47, .33, .055, 1)): line = np.minimum(line, np.where(clear, curl(s * x, y - y0, cx * w, cy * h, size * h, way, .2), 9) - .0008)
    return line, wash


def lappets(up=True):
    def f(x, y, w, h, flip):
        t = np.clip((y if up else h - y) / h, 0, 1); edge = w * .47 * np.clip(1 - t ** 2.4, 0, 1) ** .8; d = (np.abs(x) - edge) * .8; line = np.abs(d) - .0010; inner = d + w * .13; line = np.minimum(line, np.abs(inner) - .0006); wash = np.where((d < 0) & (inner > 0), d, 9); yy = (y if up else h - y); line = np.minimum(line, curl(np.abs(x), yy, w * .13, h * .26, w * .14, 1, .1) - .0007); a, b = leaf(x, yy, 0, h * .38, math.pi / 2, h * .40, w * .07); wash = np.minimum(wash, a); line = np.minimum(line, np.abs(a) - .0005); return line, wash
    return f


def fret(x, y, w, h, flip):
    q = [(-.5, .15), (-.36, .15), (-.36, .85), (.36, .85), (.36, .30), (-.12, .30), (-.12, .60), (.12, .60)]; line = np.full_like(x, 9.)
    for (a, b), (c, d) in zip(q, q[1:]): line = np.minimum(line, seg2(x, y, a * w, b * h, c * w, d * h))
    line = np.minimum(line, seg2(x, y, .36 * w, .15 * h, .5 * w, .15 * h)); return line - h * .055, np.full_like(x, 9.)


def waves(x, y, w, h, flip): line = np.full_like(x, 9.); [line := np.minimum(line, np.where(y > h * .1, np.abs(np.hypot(x - o * w, y - h * .12) - r * h) - .0006, 9)) for o in (-.5, 0, .5) for r in (.35, .55, .75)]; return line, np.full_like(x, 9.)
def dots(x, y, w, h, flip): d = np.hypot(x, y - h / 2) - h * .22; return np.abs(d) - .0005, d


def glaze(name, pic):
    """White ware under a blue-green glass: cobalt that has run a little, fine cracks, chips down to the clay."""
    def build(t):
        x, y, z = t.xyz(t.rest); ang = S(t, x._m('ARCTAN2', y, x).out) / (2 * math.pi) + .5; ink = t.image(pic, t.point(ang, t.extra, 0.)); big = t.noise(9, 4); fine = t.noise(90, 4); crack = t.step(t.cells(46, 'DISTANCE_TO_EDGE', t.stretch(t.rest, (1, 1, .8))), .030, .004); web = t.step(t.cells(120, 'DISTANCE_TO_EDGE'), .022, .004)
        c = t.mix(srgb('d9dcd2'), srgb('c2cbc4'), t.step(big, .35, .7)); c = t.mix(c, t.mix(srgb('24508f'), srgb('0d2350'), ink), t.step(ink, .06, .75)); c = t.mix(c, srgb('6d5a40'), ((crack * .55 + web * .22) * t.step(big, .3, .6)).clamp()); c = t.mix(c, srgb('6b563a'), t.step(t.noise(5, 6, .65), .58, .75) * .30 + t.step(t.edges(), .488, .42) * .55)
        chip = t.step(t.noise(52, 3) * .5 + t.noise(17, 3) * .5 + t.step(t.edges(), .515, .56) * .20, .665, .685); c = t.mix(c, t.mix(srgb('b09a78'), srgb('7d6547'), fine), chip)
        t.done(c, (.13 + fine * .09 + chip * .6 + t.step(t.noise(5, 6, .65), .55, .75) * .25).clamp(), 0., fine * .0004 + big * .0016 - chip * .0011 - crack * .00012)
    return surface(name, build)


# ------------------------------------------------------------------------------------------------ the thing itself
def ware(points, n, sides, registers, name):
    pr = curve2(points, n); pr = np.array(pr); run = np.r_[0, np.cumsum(length(np.diff(pr, axis=0)))]; girth = 2 * math.pi * pr[:, 0].max(); pic = painting(name + '_ink', run[-1], girth, [(a * run[-1], b * run[-1], c, m) for a, b, c, m in registers]); p = lathe(pr, sides, glaze(name, pic), .004, seed=len(name)); return p


def pipe():
    brass = metal('brass', srgb('a8874c'), srgb('4a3a22'), .28, .7, .55); dark = metal('brass_dark', srgb('80673a'), srgb('2f2312'), .40, 1., .8); out = []; r = CHANCE
    L = lambda pts, n=None, sides=48, mat=brass: lathe(curve2(pts, n) if n else pts, sides, mat, .002)
    # Foot, vase, collar.
    out.append(L([(.001, .004), (.088, .004), (.098, 0), (.104, .004), (.104, .010), (.098, .015), (.100, .019), (.095, .025), (.084, .029), (.001, .029)], sides=64))
    for i in range(24): a = i / 24 * 2 * math.pi; b = lathe([(.001, -.004), (.004, -.002), (.0045, .001), (.001, .0045)], 7, brass); out.append(b.move((.1005 * math.cos(a), .1005 * math.sin(a), .0125)))
    out.append(ware([(.080, .026), (.091, .034), (.088, .050), (.100, .080), (.130, .135), (.1445, .195), (.140, .250), (.113, .305), (.074, .345), (.049, .375), (.039, .405), (.0385, .432), (.045, .448)], 60, 72, [(.05, .115, 28, fret), (.13, .29, 18, lappets()), (.305, .70, 6, peonies), (.715, .83, 16, lappets(False)), (.845, .885, 30, dots), (.90, .97, 14, waves)], 'vase'))
    out.append(L([(.040, .440), (.052, .443), (.056, .449), (.052, .455), (.046, .458), (.043, .468), (.050, .474), (.052, .480), (.048, .486), (.034, .489), (.001, .489)]))
    # The heart, where the hose goes in: a brass ball with a valve and two spouts.
    out.append(L([(.024, .486), (.026, .492), (.040, .500), (.047, .517), (.046, .533), (.036, .548), (.025, .554), (.030, .559), (.029, .565), (.020, .568)], 34)); g = np.linspace(0, 2 * math.pi, 41); out.append(tube(np.stack([.0472 * np.cos(g), .0472 * np.sin(g), .524 + 0 * g], 1), .0028, 6, dark, caps=False))
    def spout(turn, tilt, prof): p = lathe(prof, 24, brass); R = turned(z=turn) @ turned(y=90 - tilt); return p.move(R @ np.array([0, 0, .040]) + np.array([0, 0, .524]), R)
    out.append(spout(-32, 14, [(.017, -.006), (.017, .003), (.013, .006), (.0115, .022), (.0145, .025), (.0145, .031), (.0125, .034), (.0125, .046), (.0150, .049), (.0150, .054), (.0095, .056)])); out.append(spout(140, 6, [(.012, -.006), (.012, .002), (.008, .005), (.008, .016), (.011, .018), (.0115, .026), (.007, .030), (.001, .033)]))
    # The stem: beads of the same ware between turned brass.
    out.append(ware([(.021, .566), (.030, .574), (.043, .596), (.049, .622), (.044, .648), (.030, .668), (.022, .676)], 26, 44, [(.04, .20, 12, lappets()), (.24, .76, 5, peonies), (.80, .96, 12, lappets(False))], 'bead_low'))
    out.append(L([(.020, .672), (.030, .675), (.033, .680), (.030, .685), (.020, .688), (.015, .696), (.013, .712), (.015, .728), (.022, .735), (.031, .739), (.033, .744), (.030, .749), (.018, .752)]))
    out.append(ware([(.018, .749), (.026, .756), (.034, .772), (.036, .790), (.031, .808), (.022, .822), (.018, .828)], 22, 40, [(.05, .22, 10, lappets()), (.27, .73, 14, dots), (.78, .95, 10, lappets(False))], 'bead_high'))
    out.append(L([(.017, .825), (.024, .828), (.026, .833), (.022, .838), (.013, .842), (.011, .858), (.013, .872), (.020, .878), (.001, .878)]))
    # Dish for the ash, with a scalloped rim, and tongs that hang from it.
    dish = lathe([(.016, .874), (.022, .876), (.060, .878), (.078, .884), (.088, .893), (.0925, .896), (.0925, .899), (.087, .8975), (.076, .888), (.058, .882), (.020, .880), (.001, .880)], 84, brass); a = np.arctan2(dish.v[:, 1], dish.v[:, 0]); rr = np.hypot(dish.v[:, 0], dish.v[:, 1]); k = step(.070, .092, rr); dish.v[:, :2] *= (1 + .035 * k * np.cos(a * 14))[:, None]; dish.v[:, 2] += .0025 * k * np.cos(a * 14); out.append(dish)
    out.append(L([(.014, .878), (.019, .881), (.017, .888), (.013, .893), (.013, .902), (.020, .907), (.022, .911), (.017, .914)]))
    # The fire bowl of the same ware under a pierced cap.
    out.append(ware([(.016, .910), (.022, .915), (.035, .932), (.043, .955), (.042, .975), (.0385, .986), (.0415, .992)], 24, 44, [(.06, .30, 10, lappets()), (.36, .74, 6, peonies), (.80, .94, 20, dots)], 'bowl'))
    cap = lathe(curve2([(.0445, .988), (.0455, .994), (.042, 1.002), (.040, 1.012), (.036, 1.030), (.025, 1.046), (.012, 1.053), (.008, 1.056)], 16), 48, brass); keep = []          # holes between the ribs of the cap
    for i, q in enumerate(cap.f):
        row, col = i // 48, i % 48
        if not (len(q) == 4 and row in (5, 6, 7, 9, 10) and col % 4 in (1, 2)): keep.append(q)
    cap.f = keep; out.append(cap); inner = cap.copy(); inner.rest, inner.tone = cap.rest, cap.tone; inner.v = cap.v * vec(.965, .965, 1) - vec(0, 0, .0012); inner.f = [q[::-1] for q in keep]; out.append(inner); out.append(lathe([(.001, .984), (.034, .985), (.036, .990), (.030, .998), (.016, 1.003), (.001, 1.004)], 20, plain('ash', (srgb('6b655c'), srgb('2c2825')), .95, grain=160, relief=.002), .06))
    out.append(L([(.008, 1.053), (.0125, 1.056), (.011, 1.060), (.007, 1.063), (.0095, 1.070), (.0125, 1.077), (.011, 1.084), (.006, 1.090), (.004, 1.094), (.0055, 1.098), (.004, 1.103), (.001, 1.106)], 28, 24))
    chain = [np.array([.090 * math.cos(2.3), .090 * math.sin(2.3), .895 - .0072 * i]) for i in range(7)]
    for i, c in enumerate(chain): g = np.linspace(0, 2 * math.pi, 9); e = np.array([math.cos(i * 1.57 + .3), math.sin(i * 1.57 + .3), 0]); out.append(tube(c + np.outer(np.cos(g) * .0028, e) + np.outer(np.sin(g) * .0052, (0, 0, 1)), .0009, 4, dark, caps=False))
    c = chain[-1]; [out.append(tube(smooth_path([c + np.array([0, 0, -.004]), c + np.array([s * .004, 0, -.020]), c + np.array([s * .009, 0, -.055]), c + np.array([s * .004, 0, -.085]), c + np.array([-s * .002, 0, -.098])], 12), .0016, 5, brass, flat=.7)) for s in (-1, 1)]
    # The hose: out of the spout, down, once round the foot, and up to a hook on the stem.
    d = turned(z=-32) @ turned(y=76) @ np.array([0, 0, 1.]); start = d * .092 + np.array([0, 0, .524]); p = [start, start + d * .035]; p += [(.205, -.125, .455), (.262, -.165, .30), (.268, -.175, .14), (.232, -.200, .035), (.140, -.235, .014), (.020, -.236, .013), (-.110, -.205, .013), (-.195, -.105, .013), (-.215, .020, .013), (-.170, .135, .013), (-.060, .195, .013), (.070, .195, .014), (.178, .130, .013), (.228, .020, .013), (.215, -.085, .014), (.150, -.170, .036), (.040, -.215, .060), (-.090, -.215, .085), (-.170, -.160, .165), (-.176, -.110, .32), (-.150, -.080, .50), (-.112, -.066, .65), (-.076, -.060, .745)]
    path = smooth_path(p, 420); cloth = plain('hose', (srgb('5a2417'), srgb('2c110b')), .86, grain=700, relief=.0004, wear=.5); n = len(path); run = np.r_[0, np.cumsum(length(np.diff(path, axis=0)))]; out.append(tube(path, .0088 + .0007 * np.abs(np.sin(run * 260)), 9, cloth)); t, a, b = frames(path); fine = smooth_path(path, 1400); t, a, b = frames(fine); run = np.r_[0, np.cumsum(length(np.diff(fine, axis=0)))]; g = run / .021 * 2 * math.pi; out.append(tube(fine + .0093 * (np.cos(g)[:, None] * a + np.sin(g)[:, None] * b), .0011, 3, brass, caps=False))
    end, way = path[-1], path[-1] - path[-4]; way /= length(way); u = np.cross(way, (1, 0, 0)); u /= length(u); R = np.stack([np.cross(u, way), u, way], 1); mouth = [(.010, -.030), (.0125, -.028), (.0125, -.022), (.0105, -.018), (.0115, .0), (.0135, .006), (.0115, .012), (.008, .016)]; out.append(lathe(mouth, 20, brass).move(end, R)); out.append(lathe(curve2([(.0080, .014), (.0105, .024), (.0125, .045), (.0095, .070), (.0065, .090), (.0075, .098), (.0060, .104), (.0025, .105), (.001, .100)], 24), 20, wood('mouthpiece', srgb('4a2a16'), srgb('1c0e07'), 1.)).move(end, R))
    k = end + way * .004; hook = [np.array([-.012, -.006, .712]), np.array([-.040, -.030, .716]), k + np.array([.016, .012, -.012]), k + np.array([.004, -.012, -.020]), k + np.array([-.014, -.012, -.010]), k + np.array([-.020, -.004, .008])]; out.append(tube(smooth_path(hook, 26), .0022, 7, brass)); e = path[2]; tt = path[4] - path[0]; tt /= length(tt); u = np.cross(tt, (0, 0, 1)); u /= length(u); out.append(lathe([(.0085, -.012), (.0118, -.010), (.0118, .012), (.0128, .015), (.0118, .018), (.0100, .020)], 20, brass).move(e, np.stack([u, np.cross(tt, u), tt], 1)))
    return out


VIEWS = {'front': ((0, 0, .55), (0, -3.1, .85), 85, (900, 1300)), 'three': ((0, 0, .54), (2.0, -2.3, 1.25), 85, (900, 1300)), 'close': ((.01, 0, .30), (-.28, -.80, .50), 55, (1300, 1100)), 'stem': ((0, 0, .80), (-.25, -.75, .98), 60, (1000, 1300))}
LIGHTS = [('AREA', (-1.6, -1.8, 2.), (0, 0, .5), 46, (1, .84, .66), .7), ('AREA', (2., -.9, 1.3), (0, 0, .5), 14, (.7, .82, 1), 1.2), ('AREA', (.5, 2., 1.8), (0, 0, .6), 34, (.85, .9, 1), .6)]
if not ARGS or ARGS[0] != 'look':
    bpy.ops.wm.read_factory_settings(use_empty=True); ps = pipe(); print('pipe', sum(sum(len(f) - 2 for f in p.f) for p in ps), flush=True); o = together('water_pipe', ps); unwrap(o, 66, .002); bake(o, 'water_pipe', 2048, small={'orm': 1024}, two_sided=True); export(NAME, [o], 92)
look(NAME, VIEWS, LIGHTS, samples=128, only=ARGS[1].split(',') if len(ARGS) > 1 else None)
