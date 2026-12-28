"""A tall, plain water pipe of one piece: a round belly, a straight neck as high as somebody who sits, and a short side pipe with a bowl. Blue and white glaze.

    blender -b -P film_water_pipe.py [-- look [front,close]]
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from props_base import *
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
        c = t.mix(srgb('cfdce6'), srgb('8fb0d2'), t.step(big, .38, .66)); c = t.mix(c, srgb('3f6aa8'), t.step(t.noise(7, 4), .58, .74) * .55); c = t.mix(c, t.mix(srgb('24508f'), srgb('0d2350'), ink), t.step(ink, .06, .75)); c = t.mix(c, srgb('6d5a40'), ((crack * .55 + web * .22) * t.step(big, .3, .6)).clamp()); c = t.mix(c, srgb('6b563a'), t.step(t.noise(5, 6, .65), .58, .75) * .30 + t.step(t.edges(), .488, .42) * .55)
        chip = t.step(t.noise(52, 3) * .5 + t.noise(17, 3) * .5 + t.step(t.edges(), .515, .56) * .20, .665, .685); c = t.mix(c, t.mix(srgb('b09a78'), srgb('7d6547'), fine), chip)
        t.done(c, (.13 + fine * .09 + chip * .6 + t.step(t.noise(5, 6, .65), .55, .75) * .25).clamp(), 0., fine * .0004 + big * .0016 - chip * .0011 - crack * .00012)
    return surface(name, build)


# ------------------------------------------------------------------------------------------------ the thing itself
def ware(points, n, sides, registers, name):
    pr = curve2(points, n); pr = np.array(pr); run = np.r_[0, np.cumsum(length(np.diff(pr, axis=0)))]; girth = 2 * math.pi * pr[:, 0].max(); pic = painting(name + '_ink', run[-1], girth, [(a * run[-1], b * run[-1], c, m) for a, b, c, m in registers]); p = lathe(pr, sides, glaze(name, pic), .004, seed=len(name)); return p


def pipe():
    out = []
    # The belly stands on a low foot and draws in to the neck.
    out.append(ware([(.001, .004), (.088, .004), (.094, .0), (.100, .006), (.097, .016), (.128, .034), (.160, .075), (.170, .120), (.158, .168), (.126, .210), (.092, .240), (.070, .268), (.064, .300)], 64, 72,
                    [(.30, .345, 30, dots), (.36, .60, 9, peonies), (.62, .74, 18, lappets(False)), (.76, .80, 26, waves)], 'belly'))
    # The neck is as thick as an arm, with a few painted bands and a lip that has been drunk from for years.
    out.append(ware([(.064, .298), (.060, .36), (.0585, .60), (.0585, .90), (.060, 1.06), (.066, 1.085), (.069, 1.094), (.066, 1.102), (.058, 1.100), (.054, 1.085), (.053, .98)], 90, 56,
                    [(.02, .055, 9, waves), (.085, .115, 14, dots), (.20, .30, 7, lappets()), (.31, .345, 16, dots), (.46, .60, 5, peonies), (.70, .735, 14, dots), (.745, .82, 7, lappets(False)), (.835, .855, 12, waves)], 'neck'))
    # The side pipe leaves the belly at a slant and carries the bowl.
    side = ware([(.022, .0), (.0205, .03), (.0195, .10), (.0200, .165), (.0235, .180), (.031, .200), (.034, .222), (.0325, .230), (.026, .228), (.020, .206), (.012, .190)], 40, 32, [(.10, .16, 8, dots), (.24, .30, 8, dots), (.38, .44, 8, dots), (.60, .74, 6, lappets())], 'side')
    out.append(side.move((-.108, -.050, .150), turned(z=205) @ turned(y=34)))
    ash = lathe([(.024, .218), (.012, .224), (.001, .226)], 20, plain('ash', (srgb('6b655c'), srgb('2c2825')), .95, grain=160, relief=.002), .05)
    out.append(ash.move((-.108, -.050, .150), turned(z=205) @ turned(y=34)))
    # A cord round the root of the neck with a few beads, so that it can be carried.
    hemp = fibre('hemp', srgb('9b8560'), srgb('54432b'))
    for i in range(5):
        g = np.linspace(0, 2 * math.pi, 40)
        out.append(tube(np.stack([.0665 * np.cos(g), .0665 * np.sin(g), .296 + i * .0058 + .0012 * np.sin(g * 2 + i)], 1), .0033, 6, hemp, caps=False))
    return out


VIEWS = {'front': ((0, 0, .55), (0, -3.1, .85), 85, (800, 1200)), 'close': ((-.03, 0, .22), (-.28, -.95, .55), 55, (1100, 1000))}
LIGHTS = [('AREA', (-1.6, -1.8, 2.), (0, 0, .5), 46, (1, .95, .9), .7), ('AREA', (2., -.9, 1.3), (0, 0, .5), 10, (.7, .82, 1), 1.2)]
if not ARGS or ARGS[0] != 'look':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts = pipe()
    o = together('water_pipe', parts)
    unwrap(o, 66, .002)
    bake(o, 'water_pipe', 2048, small={'orm': 1024}, two_sided=True)
    export(NAME, [o], 92)
look(NAME, VIEWS, LIGHTS, samples=48, only=ARGS[1].split(',') if len(ARGS) > 1 else None)
