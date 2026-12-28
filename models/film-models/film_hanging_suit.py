"""The old jumpsuit of Vault 13, hung empty over an altar by a tribe that has forgotten what it was for.

    blender -b -P suit_cloth.py -- .0115 .1       lets the cloth fall (minutes; kept in suit.npz)
    blender -b -P film_hanging_suit.py            builds, bakes, exports, takes the pictures
    ... -- look [front,close]                     only the pictures

The side that shows is the back with its number, turned to whoever comes in; the front has the zip and the open collar.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
from surfaces import *
from small_things import *

NAME = 'film_hanging_suit'
HUNG = np.array([0, .02, 2.65])          # where the shoulders are
TOP = .86                               # the altar's top
RING, RING_AT = .86, np.array([0, .02, 3.02])
POLE = 3.35


# ------------------------------------------------------------------------------------------------ the suit
def digits():
    """A 13 in broad block figures with cut corners, as a mask over x -1..1 and y 0..1 (twice as wide as high)."""
    one = [(-.60, .06), (-.06, .06), (-.06, .23), (-.22, .23), (-.22, .94), (-.40, .94), (-.62, .76), (-.62, .62), (-.43, .62), (-.43, .23), (-.60, .23)]
    three = [(.06, .19), (.19, .06), (.53, .06), (.66, .19), (.66, .42), (.585, .50), (.66, .58), (.66, .81), (.53, .94), (.19, .94), (.06, .81), (.06, .68), (.26, .68), (.26, .72), (.31, .77), (.41, .77), (.46, .72),
             (.46, .64), (.41, .585), (.27, .585), (.27, .415), (.41, .415), (.46, .36), (.46, .28), (.41, .23), (.31, .23), (.26, .28), (.26, .32), (.06, .32)]
    k = 3; h, w = 512 * k, 1024 * k; y, x = np.mgrid[:h, :w]; y = 1 - (y + .5) / h; x = ((x + .5) / w - .5) * 2.; inside = np.zeros((h, w), bool)
    for shape in (one, three):
        for (ax, ay), (bx, by) in zip(shape, shape[1:] + shape[:1]):
            if ay != by: inside ^= ((ay > y) != (by > y)) & (x < (bx - ax) * (y - ay) / (by - ay) + ax)
    return inside.reshape(512, k, 1024, k).mean((1, 3))


def suit_surface():
    pic = bpy.data.images.new('digits', 1024, 512, is_data=True); m = digits(); rgba = np.dstack([m, m, m, np.ones_like(m)])[::-1]
    pic.pixels.foreach_set(rgba.astype(np.float32).ravel()); pic.pack()

    def build(t):
        x, y, z = t.xyz(t.rest); ax = x.abs(); front = t.step(y, .006, .012)
        crease = t.step(t.noise(17, 3, .5, t.stretch(t.rest, (1., 1., .45)), .7, True), .86, 1.) * t.step(t.noise(5, 3), .42, .62); weave = ((x * 2600).sin() * ((z * 2600).sin())); big = t.noise(4.2, 6, .6); mid = t.noise(26, 6, .65); fuzz = t.noise(420, 3, .7); ragged = (t.noise(60, 4) - .5) * .004
        blue = t.mix(srgb('1c4a86'), srgb('133764'), t.step(big, .38, .66)); blue = t.mix(blue, srgb('5d83a8'), (t.step(t.edges() + (mid - .5) * .06, .51, .565) * .62 + t.step(big * .5 + mid * .5, .48, .64) * .42 + crease * .35).clamp())
        yellow = t.mix(srgb('d3a022'), srgb('a87414'), t.step(mid * .5 + big * .5, .4, .64)); yellow = t.mix(yellow, srgb('e6cd86'), t.step(t.edges(), .52, .58) * .4)
        # Where the yellow goes: collar, cuffs, hems, the strip beside the zip, a waistband and a narrow line over the shoulders and down the legs.
        along = (ax - ARM[0]) * ARM[2] + (z - ARM[1]) * ARM[3]
        def band(v, a, b): return t.step(v + ragged * .3, a - .0008, a + .0008) * t.step(v + ragged * .3, b + .0008, b - .0008)
        collar = t.step(z - y * .25 * -1. + 0., .024, .026) * t.step(ax, .13, .125)
        cuff = t.step(along, ARM[4] - .118, ARM[4] - .1165) * t.step(z, -.35, -.34); hem = t.step(z, -1.441, -1.4425)
        zipper = t.step(ax, .0325, .031) * front * t.step(z, -.795, -.79); waist = band(z, -.502, -.452) * t.step(ax, .32, .31)
        pipe = band(ax, .186, .194) * t.step(z, -.52, -.54)
        trim = collar.max(cuff).max(hem).max(zipper).max(waist).max(pipe)
        uv = t.point(x / .52 + .5, (z + .425) / .26, 0.); worn = t.step(t.noise(75, 6, .7) * .62 + mid * .38 + t.step(t.edges(), .52, .6) * .10, .66, .60)
        crackle = t.step(t.cells(150, 'DISTANCE_TO_EDGE'), .008, .035); number = t.image(bpy.data.images['digits'], uv) * t.step(y, -.006, -.012) * worn; number = number * (.35 + .65 * crackle)
        uvs = t.point((.105 - x * -1. * -1.) / .105 + .5, (z + .235) / .0525, 0.); chest = t.image(bpy.data.images['digits'], uvs) * front * worn        # a small one at the breast in front
        paint = number.max(chest)
        c = t.mix(blue, yellow, trim); c = t.mix(c, t.mix(srgb('dcaa28'), srgb('b9851c'), mid), paint * .96)
        teeth = front * t.step(ax, .0065, .0058) * t.step(z, -.79, -.785); tooth = t.step((z * 210).fract(), .35, .5)
        c = t.mix(c, t.mix(srgb('57503f'), srgb('b09a63'), tooth), teeth)
        # Seams: a groove, and stitches beside it.
        def seam(v, at): return t.step((v - at).abs(), .0016, .0004)
        def stitch(v, at, run): return t.step((v - at).abs(), .0011, .0005) * t.step((run * 190).fract(), .32, .42)
        grooves = seam(ax, .032) * front + seam(along, ARM[4] - .1175) + seam(z, -1.442) + seam(z, -.502) + seam(z, -.452) + seam(y, 0.) * .8 + seam(ax, .186) * t.step(z, -.52, -.54) + seam(ax, .194) * t.step(z, -.52, -.54) + seam(along, .035) * t.step(z, -.30, -.29)
        threads = stitch(ax, .0285, z) * front + stitch(along, ARM[4] - .1135, y * 1.6 + z) + stitch(z, -1.446, x + y) + stitch(z, -.498, x) + stitch(z, -.456, x) + stitch(along, .040, z) * t.step(z, -.30, -.29) + stitch(y.abs(), .006, x + z)
        c = t.mix(c, srgb('0b1524'), (grooves * .75).clamp()); c = t.mix(c, srgb('c9b27a'), (threads * .55).clamp())
        px, pz = (x + .135) / .058 + (t.noise(14, 2) - .5) * .5, (z + .93) / .075 + (t.noise(11, 2) - .5) * .5; far = ((px.abs() ** 4.) + (pz.abs() ** 4.)) ** .25; back = t.step(y, .004, -.004)
        patch = t.step(far, 1.03, 1.0) * back; sew = t.step((far - .88).abs(), .035, .02) * t.step(((px * 7).fract() - .5).abs() + ((pz * 7).fract() - .5).abs(), .42, .5) * back; c = t.mix(c, t.mix(srgb('7a5636'), srgb('3f2917'), mid), patch); c = t.mix(c, srgb('cdb585'), sew * .9)
        # A lifetime on the wall: soot from below, dust on the shoulders, stains and old dirt at the knees and hems, mended places.
        dirt = t.step(z, -1.15, -1.52) * .55 + t.step(mid * .6 + big * .4, .50, .70) * .42 + t.step(t.edges(), .492, .43) * .55; c = t.mix(c, srgb('33281a'), dirt.clamp() * .74)
        stain = t.step(t.noise(5.5, 3, .4, None, .6), .60, .64) * t.step(big, .3, .6); c = t.mix(c, srgb('2a2319'), stain * .48)
        dust = t.step(t.upward(), .15, .85) * t.step(mid, .3, .6); c = t.mix(c, srgb('8b7a5c'), dust * .55)
        c = t.times(c, .78 + fuzz * .42)
        t.done(c, (.86 - paint * .10 - teeth * .35 + (mid - .5) * .12).clamp(), teeth * .8, weave * .00011 + fuzz * .00022 + trim * .0005 + paint * .00025 - grooves * .0013 + threads * .0007 + teeth * tooth * .0016 + mid * .0012 + crease * .0022 + patch * .0011 - t.step((far - 1.03).abs(), .05, .0) * back * .0012 + sew * .0006)
    return surface('vault_cloth', build)


ARM_A, ARM_B = np.array([.17, 0, -.075]), np.array([.84, 0, .035]); AX = ARM_B - ARM_A; ARM = (.17, -.075, AX[0] / length(AX), AX[2] / length(AX), length(AX))


def suit():
    d = np.load(os.path.join(HERE, 'suit.npz')); rest, v, q = d['rest'], d['hung'].astype(np.float64), d['quads']
    nb = [[] for _ in v]
    for a in q:
        for i in range(4): nb[a[i]].append(a[(i + 1) % 4]); nb[a[(i + 1) % 4]].append(a[i])
    w = 1 - np.array([max(d['cuff'][i], 0) for i in range(len(v))])[:, None] * 1.
    for _ in range(3): v = v + .35 * w * (np.array([v[n].mean(0) for n in nb]) - v)
    part = Part(v + HUNG, q, suit_surface(), rest)
    # Charts: the garment is cut where a tailor cut it, along the sides, and laid flat.
    o = mesh_object('suit', part); me = o.data; me.vertices.foreach_set('co', rest.astype(np.float32).ravel()); me.update()
    n = np.array([p.normal[1] for p in me.polygons]); side = np.sign(rest[q][:, :, 1].mean(1)); seen = {}
    for i, a in enumerate(q):
        for k in range(4): seen.setdefault(tuple(sorted((int(a[k]), int(a[(k + 1) % 4])))), []).append(side[i])
    for e in me.edges: s = seen.get(tuple(sorted(e.vertices)), []); e.use_seam = bool(len(s) == 2 and s[0] != s[1])
    bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.unwrap(method='CONFORMAL', margin=.004); bpy.ops.object.mode_set(mode='OBJECT')
    me.vertices.foreach_set('co', part.v.ravel()); me.update()
    less = o.modifiers.new('less', 'DECIMATE'); less.ratio = 26600 / (2 * len(q)); less.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier='less')
    return o, v + HUNG, rest


# ------------------------------------------------------------------------------------------------ antlers
def antler_part(seed, shrink=1.):
    """One antler lying along the ring: its beam follows the circle, its tines stand up and out."""
    r = np.random.default_rng(seed); lines = []
    def on(a, out=0., up=0.): return np.array([(RING + out) * math.sin(a), -(RING + out) * math.cos(a), up])
    span = 1.02
    beam = smooth_path([on(-span / 2 + span * k / 7, .026 * (1 - k / 3.5) + .030 * math.sin(k * 1.1 + seed) * math.sin(math.pi * k / 7), .030 * math.sin(k * .9 + seed * 2) * math.sin(math.pi * k / 7)) for k in range(8)], 26)
    lines.append((beam, np.interp(np.linspace(0, 1, 26), [0, .06, .5, .85, 1], [.031, .027, .0235, .017, .006]) * shrink))
    for at, long, lean, up in ((.10, .27, -.55, .55), (.24, .20, -.1, .9), (.47, .33, .35, .75), (.68, .27, .8, .65), (.80, .20, 1., .15)):
        long = long * r.uniform(.8, 1.15) * shrink; k = int(at * 25); p = beam[k]; way = beam[k + 1] - beam[k - 1]; way /= length(way); out = p * vec(1, 1, 0); out = out / length(out)
        a = way * lean + out * r.uniform(.25, .75) + np.array([0, 0, up]); a /= length(a); b = a * .45 + np.array([0, 0, .95]) - out * .25 + way * .45; b /= length(b)
        path = smooth_path([p, p + a * long * .36, p + a * long * .58 + b * long * .16, p + a * long * .66 + b * long * .48], 9)
        w = np.interp(np.linspace(0, 1, 9), [0, .15, .6, 1], [.020, .0145, .0105, .0024]) * shrink * (.8 + long * 1.2); lines.append((path, w))
    whole = np.concatenate([l for l, _ in lines]); low, high = whole.min(0) - .05, whole.max(0) + .05

    def shape(p):
        d = None
        for path, w in lines:
            one = strand(p, path, w, .004); d = one if d is None else blend(d, one, .022)
        s = beam[0]; way = beam[1] - beam[0]; way /= length(way); q = (p - vec(*s)); along = q @ vec(*way); off = length(q - along[:, None] * vec(*way)); g = np.arctan2(q[:, 2], q @ vec(*np.cross(way, (0, 0, 1))))
        burr = np.sqrt(np.maximum(off - .031, 0) ** 2 + (along - .012) ** 2) - (.0095 + .003 * np.sin(g * 11)); d = blend(d, burr * .8, .008); d = np.maximum(d, -.012 - along)
        return d - .0011 * noise(p * vec(60, 60, 60), seed) - .0010 * np.clip(noise(p * 150, seed + 1), 0, 1)
    part = sculpt(shape, low, high, .0042, 1180, antler())
    # Rest places in the antler's own terms, so that the grooves run along it.
    best = np.full(len(part.v), 9.); rest = np.zeros_like(part.v); tip = np.zeros(len(part.v))
    for j, (path, w) in enumerate(lines):
        t, a, b = frames(path); run = np.r_[0, np.cumsum(length(np.diff(path, axis=0)))]
        for i in range(len(path)):
            q = part.v - path[i]; r_ = length(q) - w[i]; near = r_ < best; best = np.where(near, r_, best)
            rest[near] = np.stack([q @ a[i], q @ b[i], run[i] + q @ t[i] + j * 3.1], 1)[near]; tip[near] = (i / len(path)) * (1 if j else .55)
    part.rest, part.extra = rest.astype(np.float32), tip.astype(np.float32)
    return part


# ------------------------------------------------------------------------------------------------ altar
def altar():
    r = np.random.default_rng(5)
    def chips(p, centre, half, n, seed, deep=.05):
        """Flat breaks along the edges and corners of a hewn stone."""
        q = np.random.default_rng(seed); d = np.full(len(p), -9., np.float32)
        for _ in range(n):
            s = q.choice([-1., 1.], 3); k = q.integers(3); a = s * q.uniform(.5, 1., 3); a[k] *= q.uniform(0, .3); a /= np.linalg.norm(a)
            corner = np.array(centre) + s * np.array(half); corner[k] = centre[k] + q.uniform(-1, 1) * half[k]; d = np.maximum(d, (p - vec(*corner)) @ vec(*a) + q.uniform(.15, 1.) * deep)
        return d

    def stone(centre, half, seed, lumps=.012, n=26, deep=.05, engrave=None):
        def shape(p):
            d = block(p, centre, half, .018); q = p + vec(seed * 3.1, 0, 0)
            d = overlap(d, chips(p, centre, half, n, seed, deep), .006)
            a, b, who = cells(q * vec(7, 7, 9), seed); d = d + (who - .5) * lumps * .9 * step(0, .12, b - a) + lumps * .8 * fbm(q * 5, 4, seed) + .0035 * fbm(q * 34, 3, seed + 9)
            line = np.abs(noise(q * 2.3 + .35 * fbm(q * 7, 3, seed + 4)[:, None], seed + 3)); d = d + .020 * step(.028, 0., line) * step(-.1, .25, noise(q * 1.7, seed + 8))
            return d + engrave(p) if engrave else d
        return shape

    def spiral(x, z, turns, gap):
        rad, ang = np.hypot(x, z), np.arctan2(z, x) / (2 * math.pi); k = np.round(rad / gap - ang); return np.where((rad < turns * gap), np.abs(rad - (k + ang) * gap), 9.)

    def signs(p):
        """Signs pecked into the face: a sun, two spirals, a row of teeth."""
        x, z = p[:, 0], p[:, 2]; w = .0085 + .003 * noise(p * 22, 5); line = np.full(len(p), 9., np.float32); rad = np.hypot(x, z - .40); ang = np.arctan2(z - .40, x)
        line = np.minimum(line, np.abs(rad - .085)); line = np.minimum(line, np.abs(rad - .030)); ray = np.abs(((ang / (2 * math.pi) * 13 + .25) % 1) - .5) / 13 * 2 * math.pi * rad; line = np.minimum(line, np.where((rad > .108) & (rad < .160), ray, 9))
        for s in (-1, 1): line = np.minimum(line, spiral((x - s * .40) * s, z - .40, 3.6, .036))
        zig = np.abs((z - .215) - .028 * (np.abs(((x / .085) % 1) - .5) * 4 - 1)) * .72; line = np.minimum(line, np.where(np.abs(x) < .58, zig, 9))
        return .015 * step(w * 1.25, w * .7, line) * step(-.18, -.22, p[:, 1]) * (.55 + .45 * step(-.4, .1, noise(p * 6, 77)))

    parts, high = [], []
    for c, h, seed, tris, kw in (((-.38, .01, .085), (.385, .37, .085), 1, 700, {}), ((.40, -.005, .08), (.37, .385, .085), 2, 700, {}), ((0, .01, .415), (.68, .315, .255), 3, 3300, dict(lumps=.010, deep=.035, engrave=signs)), ((0, 0, .765), (.80, .40, .098), 4, 2700, dict(n=44, lumps=.007, deep=.040))):
        f = stone(c, h, seed, **kw); low, up = np.array(c) - h - .04, np.array(c) + h + .04; p, hi = sculpt(f, low, up, .0055, tris, rock('altar_stone', srgb('978b75'), srgb('4b4336')), keep=True, calm=7)
        if 'engrave' in kw: hi.extra = np.clip(signs(hi.v) / .011, 0, 1).astype(np.float32)
        parts.append(p); high.append(hi)
    # Small stones wedged under it and at its foot.
    for i in range(9):
        s = r.uniform(.035, .075); x = r.uniform(-.85, .85); y = r.choice([-.44, -.47, .44]) + r.uniform(-.03, .03); f = stone((0, 0, 0), (s * 1.3, s, s * .7), 20 + i, lumps=.006, n=10, deep=.02); p, hi = sculpt(f, (-.13,) * 3, (.13,) * 3, .006, 130, rock('altar_stone'), keep=True, calm=3)
        t = turned(z=r.uniform(0, 360), x=r.uniform(-12, 12)); [k.move((x, y, s * .45), t) for k in (p, hi)]; parts.append(p); high.append(hi)

    tree = BVHTree.FromPolygons(high[3].v.tolist(), high[3].f)
    global GROUND
    def GROUND(x, y):
        hit = tree.ray_cast(Vector((x, y, 1.2)), Vector((0, 0, -1)))[0]; return hit.z if hit else TOP - .02
    def face(x, z):
        hit = tree.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)))[0]; return hit.y if hit else -.36

    # Candles burnt down, and what ran off them.
    def cluster(items, seed):
        q = np.random.default_rng(seed); drips = []; pools = []
        for x, y, tall, rad in items:
            pools.append((x, y, rad * q.uniform(1.9, 2.8), rad * q.uniform(1.7, 2.4)))
            for _ in range(6):
                a = q.uniform(0, 2 * math.pi); c, s = math.cos(a), math.sin(a); TOP = GROUND(x, y); e = rad * 1.02; z0 = tall * q.uniform(.75, 1.); z1 = tall * q.uniform(-.05, .5); drips.append(([(x + c * e * .8, y + s * e * .8, TOP + z0), (x + c * e, y + s * e, TOP + (z0 + z1) / 2), (x + c * (e + .004), y + s * (e + .004), TOP + z1)], [.0045, .0052, .0075]))
            if y < -.24:
                for _ in range(3): a = x + q.uniform(-1.4, 1.4) * rad; down = q.uniform(.05, .15); lip = next(e for e in np.arange(-.42, y, .004) if GROUND(a, e) > TOP - .030); path = [(a, e, GROUND(a, e) + .001) for e in np.linspace(y - .01, lip, 4)] + [(a + .002, face(a, z) - .001, z) for z in np.linspace(GROUND(a, lip) - .018, TOP - down - .02, 5)]; drips.append((path, [.013, .013, .012, .011, .009, .0085, .008, .0085, .0105]))
        def shape(p):
            d = np.full(len(p), 9., np.float32)
            for (x, y, tall, rad), (_, _, a, b) in zip(items, pools):
                base = GROUND(x, y); k = p - vec(x, y, base); wob = 1 + .10 * noise(k * 28 + x * 9, seed); rr = np.hypot(k[:, 0], k[:, 1]) * wob; lip = tall + .007 * noise(k * vec(24, 24, 0) + 3, seed + 2) - .022 * step(rad * .95, rad * .25, rr)
                stick = np.maximum(rr - rad * (1 - .10 * k[:, 2] / max(tall, .05)), k[:, 2] - lip); d = blend(d, np.maximum(stick, -.02 - k[:, 2]), .012)
                g = np.arctan2(k[:, 1], k[:, 0]); d = blend(d, ellipsoid(p, (x, y, base - .001), (a, b, .014)) - .004 * np.sin(g * 5 + x * 40), .016)
            for path, w in drips: d = blend(d, strand(p, path, w), .007)
            return d + .0011 * noise(p * 70, seed + 5)
        a = np.array([(x, y) for x, y, *_ in items]); tall = max(i[2] for i in items); low = (a[:, 0].min() - .11, max(-.46, a[:, 1].min() - .12), TOP - (.20 if a[:, 1].min() < -.24 else .02)); up = (a[:, 0].max() + .11, a[:, 1].max() + .11, TOP + tall + .03)
        p, hi = sculpt(shape, low, up, .0034, 560 * len(items), wax(), keep=True); wicks = [tube(smooth_path([(x, y, GROUND(x, y) + t - .028), (x + .002, y, GROUND(x, y) + t - .014), (x + .006, y + .003, GROUND(x, y) + t - .003)], 5), .0018, 4, plain('wick', (srgb('1c1713'), srgb('0b0908')))) for x, y, t, _ in items]
        return [p] + wicks, [hi] + wicks
    for items, seed in (([(-.66, -.27, .115, .030), (-.585, -.20, .175, .027), (-.68, -.12, .06, .034), (-.54, -.30, .045, .028)], 1), ([(.62, -.26, .15, .029), (.69, -.17, .085, .031), (.545, -.29, .06, .026)], 2), ([(-.30, .24, .14, .028), (.36, .22, .19, .027)], 3)):
        a, b = cluster(items, seed); parts += a; high += b
    return parts, high


def offerings():
    out = []; r = CHANCE; straw = plain('stalk', (srgb('a08a4e'), srgb('5e4a24')), stretch=(1, 1, .08)); straw2 = plain('husk', (srgb('c2a871'), srgb('80663a')), stretch=(1, 1, .06), grain=500)
    # Dried flowers, tied and laid down: straw stems, ochre and rust-red heads.
    def head(at, way, size, mat):
        t = np.array(way) / length(np.array(way)); u = np.cross(t, (0, 0, 1.)); u /= length(u); w = np.cross(t, u); v, f, rest, ex = [], [], [], []
        for ring, (count, open_, long) in enumerate(((9, .95, 1.), (7, .55, .8), (5, .22, .55))):
            for i in range(count):
                g = 2 * math.pi * (i + r.uniform(-.25, .25)) / count + ring; o = u * math.cos(g) + w * math.sin(g); s = np.cross(t, o); l = size * long * r.uniform(.75, 1.15); a = open_ * r.uniform(.8, 1.15); k = len(v)
                d1 = t * math.cos(a) + o * math.sin(a); d2 = t * math.cos(a * 1.6 - .5) + o * math.sin(a * 1.6 - .5); m = d1 * l * .55; e = m + d2 * l * .5; c = size * .20
                v += [at, at + m - s * c, at + m + s * c + t * c * .3, at + e]; rest += [(0, 0, 0), (-c, 0, l * .55), (c, 0, l * .55), (0, 0, l)]; ex += [0, .6, .6, 1]; f += [[k, k + 1, k + 2], [k + 1, k + 3, k + 2]]
        p = Part(v, f, mat, np.array(rest) + r.random(3) * 3, smooth=False, extra=ex); return p
    def petals(name, a, b):
        def build(t): x, y, z = t.xyz(t.rest); vein = t.noise(500, 3, .6, t.stretch(t.rest, (1, 1, .1))); c = t.mix(a, b, (t.extra * .8 + (vein - .5)).clamp()); t.done(t.times(c, .6 + vein * .5 + t.tone * .35), .85, 0., vein * .0004)
        return surface(name, build)
    kinds = [petals('petal_rust', srgb('7a2f17'), srgb('a85a2a')), petals('petal_ochre', srgb('8c5a18'), srgb('cf9d3e')), petals('petal_straw', srgb('8d7440'), srgb('dcc894'))]
    for x, y, turn, count in ((-.36, -.20, 28, 12), (.38, -.12, 158, 11)):
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn)); knot = np.array([x + c * .10, y + s * .10, TOP + .018]); start = len(out)
        for i in range(count):
            g = r.normal(0, .26); l = r.uniform(.16, .25); d = np.array([-math.cos(math.radians(turn) + g), -math.sin(math.radians(turn) + g), 0]); lift = r.uniform(.0, .05); off = np.array([-s, c, 0]) * r.uniform(-.010, .010) + np.array([0, 0, r.uniform(-.006, .012)])
            end = knot + off + d * l + np.array([0, 0, lift - .002]); back = knot + off - d * r.uniform(.06, .11) + np.array([0, 0, -.006]); out.append(tube(smooth_path([back, knot + off, knot + off + d * l * .5 + np.array([0, 0, lift * .75]), end], 6), .0017, 3, straw))
            way = d + np.array([0, 0, r.uniform(.1, .7)]); out.append(head(end, way, r.uniform(.026, .040), kinds[int(r.integers(3))]))
        out.append(windings([knot - np.array([c, s, 0]) * .010, knot + np.array([c, s, 0]) * .010], .012, .0024, 4, fibre('cord', srgb('8f7a52'), srgb('4c3b22')))); settle(out[start:], GROUND, .004)
    # A clay bowl with maize, and a smaller one that has been knocked over.
    bowl = [(.001, .0), (.034, .0), (.038, .006), (.066, .030), (.082, .058), (.084, .066), (.080, .068), (.076, .060), (.058, .030), (.030, .013), (.001, .011)]
    start = len(out); b = lathe(bowl[::1], 26, clay(), .012); out.append(b.move((-.135, -.275, TOP + .001)))
    kernel = plain('maize', (srgb('c98f2c'), srgb('7d3d17')), .5, grain=120)
    for i in range(34):
        a, q = r.uniform(0, 6.28), .058 * math.sqrt(r.random()); k = lathe([(.001, -.0045), (.0052, -.0025), (.0066, .001), (.0040, .0045), (.001, .0055)], 6, kernel); out.append(k.move((-.135 + q * math.cos(a), -.275 + q * math.sin(a), TOP + .036 + .012 * (1 - (q / .058) ** 2) + r.uniform(0, .004)), turned(*r.uniform(0, 360, 3))))
    settle(out[start:], GROUND)
    cup = lathe([(.001, 0), (.020, 0), (.030, .012), (.036, .034), (.031, .052), (.034, .058), (.030, .058), (.027, .050), (.031, .034), (.024, .014), (.001, .008)], 18, clay('clay_dark', srgb('5d4230'), False), .015); out += settle(cup.move((.235, -.27, TOP + .036), turned(x=-82, z=35)), GROUND)
    # Two ears of maize in their husks.
    def ear_surface(t):
        x, y, z = t.xyz(t.rest); d = t.cells(1., 'F1', t.stretch(t.rest, (150, 150, 150)), .35); c = t.mix(srgb('d09a35'), srgb('6e2c14'), t.step(t.noise(60, 2), .5, .58)); c = t.mix(c, srgb('3a2008'), t.step(d, .42, .62)); t.done(t.times(c, .8 + t.noise(200, 2) * .4), .5, 0., t.step(d, .62, .2) * .0022)
    for x, y, turn in ((.09, -.27, 70), (.13, -.235, 95)):
        start = len(out); ear = lathe([(.001, 0), (.012, .003), (.0195, .03), (.0205, .07), (.017, .115), (.009, .15), (.001, .158)], 12, surface('ear', ear_surface), .05, seed=int(turn)); m = turned(z=turn) @ turned(y=90); out.append(ear.move((x, y, TOP + .020), m))
        for i in range(6):
            g = i * 1.05 + r.uniform(-.3, .3); u = np.linspace(0, 1, 6); w = .013 * np.sin(np.pi * np.clip(u * .85 + .12, 0, 1)); rad = .012 + .016 * u + .010 * u * u; base = np.stack([rad * math.cos(g), rad * math.sin(g), -.03 + u * r.uniform(.09, .13)], 1); s = np.array([-math.sin(g), math.cos(g), 0]); v = np.concatenate([[p - s * k, p + s * k] for p, k in zip(base, w)]); rest = np.concatenate([[(-k, 0, q * .12), (k, 0, q * .12)] for q, k in zip(u, w)])
            f = [[2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2] for j in range(5)]; h = Part(v, f, straw2, rest); h.v[:, 2] = np.maximum(h.v[:, 2], -.03); h.move((x, y, TOP + .020), m); h.v[:, 2] = np.maximum(h.v[:, 2], TOP + .002); out.append(h)
        settle(out[start:], GROUND)
    # A string of beads and teeth, a flint knife, two feathers.
    stones = [plain('bead_bone', (srgb('d6c6a0'), srgb('8d774f'))), plain('bead_blue', (srgb('2f6d78'), srgb('1b3f47')), .4), plain('bead_red', (srgb('8c2f1b'), srgb('4d190e')), .5)]
    a = np.linspace(.4, 5.6, 30); x, y = .0 + .085 * np.cos(a) + .01 * np.sin(3 * a), -.13 + .055 * np.sin(a); out += beads(np.stack([x, y, [GROUND(*q) + .0045 for q in zip(x, y)]], 1), .0062, stones)
    def flint(p):
        x, y, z = p.T; w = np.interp(x, [-.075, -.03, .02, .075], [.012, .021, .019, .001]); a, b, who = cells(p * vec(95, 95, 20), 3); return np.maximum(np.maximum(np.abs(y) - w, np.abs(z) - .0068 * (1 - (y / np.maximum(w, .002)) ** 2 * .85)), np.abs(x) - .076) * .7 + .0022 * (who - .5) * step(0, .2, b - a)
    knife = sculpt(flint, (-.085, -.03, -.015), (.085, .03, .015), .0018, 420, plain('flint', (srgb('4c453d'), srgb('1d1a18')), .55)); knife.smooth = False; start = len(out); out.append(knife.move((.40, -.30, TOP + .010), turned(z=-24)))
    out.append(windings([(.40 - .068, -.30 + .030, TOP + .010), (.40 - .035, -.30 + .0155, TOP + .010)], .0125, .0026, None, leather('thong'))); settle(out[start:], GROUND)
    for x, y, turn in ((-.03, -.335, 65), (.05, -.345, 112)):
        out += settle([p.move((x, y + .04, TOP + .008), turned(z=turn) @ turned(y=90) @ turned(z=90)) for p in feather(feather_surface(), .20, .034, .012)], GROUND, .0005)
    return out


# ------------------------------------------------------------------------------------------------ what holds it up
def rigging(v, rest):
    out = []; r = CHANCE; hemp = fibre('hemp', srgb('a08659'), srgb('55422a')); cord = fibre('cord', srgb('8f7a52'), srgb('4c3b22')); hide = leather('rawhide', srgb('7d5a35'), srgb('37230f'), srgb('b99566'))
    tilt = turned(x=-9)          # the ring hangs with its near side a little higher
    ring = lambda a, up=0., wide=0.: RING_AT + tilt @ np.array([(RING + wide) * math.sin(a), -(RING + wide) * math.cos(a), up])
    kinds = [antler_part(3), antler_part(8, .94)]; n = 7
    for i in range(n):
        p = kinds[i % 2].copy(); p.rest = kinds[i % 2].rest + r.random(3) * 5; a = 360 * i / n + 14; p.v[:, 2] *= r.uniform(.85, 1.15); p.move((0, 0, .018 * (1 if i % 2 else -1)), turned(z=a)); p.move(RING_AT, tilt); out.append(p)
        b = 2 * math.pi * (i + .5) / n + math.radians(14); out.append(windings([ring(b - .062), ring(b), ring(b + .062)], .043, .0058, None, hide, wob=.0016))
        out.append(tube(smooth_path([ring(b + .05, -.045, .02), ring(b + .06, -.10, .025), ring(b + .05, -.17 - .06 * r.random(), .02)], 7), [.0045] * 6 + [.001], 4, hide))
    # The pole and the ropes the ring hangs by.
    u = np.linspace(-1.36, 1.36, 76); path = np.stack([u, .02 + .018 * np.sin(u * 2.1), POLE + .012 * np.sin(u * 3.3 + 1)], 1); pole = tube(path, .040 + .005 * np.sin(u * 5) + .003 * CHANCE.standard_normal(76) * 0 + .003 * noise(np.stack([u * 9, u * 0, u * 0], 1), 5), 12, wood('pole_wood', srgb('6d5236'), srgb('2c1d10')), flat=.93); out.append(pole)
    tops = []
    for a in (.72, 2 * math.pi - .72, math.pi - .72, math.pi + .72):
        low = ring(a); x = low[0] * .80; at = np.array([x, .02, POLE]); s = np.sign(low[1]); hang = [low + np.array([0, 0, -.034]), low + np.array([0, -s * .03, .0]), low + np.array([0, -s * .012, .06]), at + np.array([0, s * .052, -.02]), at + np.array([0, s * .038, .036]), at + np.array([0, 0, .051])]
        out += rope(hang, .0085, hemp, sides=4, gap=.019); out.append(windings([at - np.array([.018, 0, 0]), at + np.array([.018, 0, 0])], .046, .0066, 3, hemp)); tops.append(at + np.array([0, 0, .05]))
        out.append(windings([low + np.array([0, -s * .026, .012]), low + np.array([0, -s * .012, .058])], .011, .0055, 4, hemp))
    # The sleeves pulled wide: a hard lashing round each cuff, and the rope from there to the ring.
    ties = []
    for s in (-1, 1):
        tie = HUNG + np.array([s * .735, 0, .115 + (.012 if s > 0 else -.02)]); up = np.array([s * .55, 0, .835]); out.append(windings([tie - up * .022, tie + up * .022], .0225, .0058, 5, hemp, wob=.001))
        aim = ring(math.pi / 2 * (1 if s > 0 else -1)); d = aim - tie; d /= length(d); out += rope([tie + up * .012 + np.array([0, -.026, 0]), tie + up * .05 + np.array([0, -.016, 0]), aim - d * .06, aim + np.array([-s * .034, -.012, 0]), aim + np.array([0, 0, .044]), aim + np.array([s * .036, .012, -.005]), aim + np.array([0, .02, -.04]), aim + np.array([-s * .02, .02, -.13])], .0092, hemp, sides=4, gap=.019)
        out.append(windings([aim + np.array([-.02, 0, 0]), aim + np.array([.02, 0, 0])], .032, .0085, 2.6, hemp)); ties.append(tie)
        i = (np.abs(np.abs(rest[:, 0]) - .15) < .02) & (np.sign(rest[:, 0]) == s) & (np.abs(rest[:, 1]) < .03) & (rest[:, 2] > -.08); at = v[i].mean(0); top = np.array([s * .24, .02, POLE])
        out += rope([at + np.array([0, .012, -.02]), at + np.array([0, .004, .015]), at + np.array([s * .008, 0, .10]), top + np.array([0, -.046, -.05]), top + np.array([0, -.03, .038]), top + np.array([0, .03, .036])], .0052, cord, sides=4, gap=.013, strands=2); out.append(windings([at + np.array([0, .003, .004]), at + np.array([0, .003, .030])], .0085, .004, 4, cord)); out.append(windings([top - np.array([.012, 0, 0]), top + np.array([.012, 0, 0])], .044, .005, 3, cord))
    # What the tribe has hung on it: feathers and beads.
    stones = [plain('bead_bone', (srgb('d6c6a0'), srgb('8d774f'))), plain('bead_blue', (srgb('2f6d78'), srgb('1b3f47')), .4), plain('bead_red', (srgb('8c2f1b'), srgb('4d190e')), .5)]
    for a, long in ((-.62, .15), (-.40, .10), (.45, .12), (.74, .17), (-1.25, .09), (1.2, .11)):
        top = ring(a, -.03); end = top - np.array([0, .004, long]); out.append(tube(np.array([top, (top + end) / 2, end]), .0016, 3, hide)); out += beads(np.array([end + np.array([0, 0, .055]), end]), .0062, stones)
        for k in (-1, 1):
            for p in feather(feather_surface(), r.uniform(.17, .23), .032, .02 * k): out.append(p.move(end, turned(z=r.uniform(-40, 40)) @ turned(y=9 * k)))
    return out, tops, ties


def belt(v, rest):
    """An old belt slung round the hips, held by two loops, with a pouch and a buckle."""
    out = []; hide = leather('belt', srgb('55331a'), srgb('231309'), srgb('94683f')); tilt = math.radians(-7); n = np.array([math.sin(tilt), 0, math.cos(tilt)]); a = np.array([math.cos(tilt), 0, -math.sin(tilt)]); mid = HUNG + np.array([0, 0, -.535])
    q = v - mid; near = (np.abs(q @ n) < .022) & (np.abs(rest[:, 0]) < .4) & (rest[:, 2] < -.3); pts = np.stack([q[near] @ a, q[near][:, 1]], 1)
    from mathutils.geometry import convex_hull_2d
    h = pts[convex_hull_2d([Vector(p) for p in pts])]; mean = h.mean(0); g = np.linspace(0, 2 * math.pi, 97)[:-1]; way = np.stack([np.cos(g), np.sin(g)], 1)
    support = (way @ h.T).max(1); w = np.exp(-np.minimum(np.arange(96), 96 - np.arange(96)) ** 2 / 8.); support = np.real(np.fft.ifft(np.fft.fft(support) * np.fft.fft(w / w.sum()))) + .006
    d = (np.roll(support, -1) - np.roll(support, 1)) / (g[2] - g[0]); loop = support[:, None] * way + d[:, None] * np.stack([-np.sin(g), np.cos(g)], 1)
    line = mid + loop[:, :1] * a + loop[:, 1:] * np.array([0, 1, 0]); line = smooth_path(np.r_[line, line[:1]], 100)[:-1]; m = len(line); sag = .010 * np.sin(np.linspace(0, 4 * math.pi, m)); line = line + sag[:, None] * n
    t = np.roll(line, -1, 0) - np.roll(line, 1, 0); t /= length(t)[:, None]; o = np.cross(n, t); o *= np.sign((o * (line - line.mean(0))).sum(1))[:, None]; o /= length(o)[:, None]; side = np.cross(o, t)
    prof = [(-.5, 0), (-.5, .7), (-.45, 1), (0, 1.12), (.45, 1), (.5, .7), (.5, 0)]; wide, thick = .042, .0044
    P = np.stack([line + side * wide * x + o * thick * y for x, y in prof], 1); along = np.r_[0, np.cumsum(length(np.diff(line, axis=0)))]; k = len(prof); f = [[i * k + j, i * k + (j + 1) % k, ((i + 1) % m) * k + (j + 1) % k, ((i + 1) % m) * k + j] for i in range(m) for j in range(k)]
    if np.sign((np.cross(P[1, 3] - P[0, 3], P[0, 4] - P[0, 3])) @ o[0]) > 0: f = [x[::-1] for x in f]
    rest_ = np.stack([np.tile([wide * x for x, _ in prof], m), np.tile([thick * y for _, y in prof], m), np.repeat(along, k)], 1); out.append(Part(P.reshape(-1, 3), f, hide, rest_))
    def on(x):          # the place on the near side of the belt at this x
        i = np.nonzero(line[:, 1] < mid[1])[0]; j = i[np.argmin(np.abs(line[i, 0] - x))]; return line[j], o[j], side[j] * np.sign(side[j][2]), t[j]
    def put(part, x, lift, down=0.): at, out_, up, _ = on(x); across = np.cross(out_ * -1, up); R = np.stack([across, -out_, up], 1); return part.move(at + out_ * lift + up * down, R)
    brass = metal('old_brass', srgb('a9822f'), srgb('4b3a1a'), .38)
    # The pouch: a soft body under a flap with a strap and a stud.
    def body(p):
        q = p.copy(); w = .062 + .010 * step(.03, -.05, q[:, 2]); s = q.copy(); s[:, 0] *= .066 / w; d = block(s, (0, -.022, -.045), (.066, .024, .062), .017); return d + .0035 * noise(q * 28, 4) + .0012 * noise(q * 75, 5)
    def flap(p):
        q = p; edge = -.062 + .016 * (q[:, 0] / .066) ** 2 * 1.; shell = np.abs(block(q, (0, -.022, -.045), (.069, .0275, .066), .019) - .0018) - .0021; return np.maximum(np.maximum(shell, edge - q[:, 2]), q[:, 1] + .004 - .03 * step(.0, .018, q[:, 2])) + .0012 * noise(q * 45, 8)
    for shape, tris in ((body, 700), (flap, 900)): out.append(put(sculpt(shape, (-.09, -.07, -.13), (.09, .03, .04), .0027, tris, leather('pouch', srgb('64401f'), srgb('28160a'), srgb('a3784a'))), .115, .004))
    tongue = np.array([(0, -.0545, -.020), (0, -.0555, -.050), (0, -.0545, -.072), (0, -.050, -.092)]); out.append(put(tube(smooth_path(tongue, 8), .0085, 6, hide, flat=.28, up=(0, 1, 0)), .115, .004)); out.append(put(lathe([(.007, 0), (.0072, .002), (.0045, .0045), (.001, .005)], 10, brass).move((0, -.0565, -.074), turned(x=90)), .115, .004))
    # The buckle, a bare frame of brass, off to the other side; the end of the belt hangs down from it.
    c = [(-.021, -.028), (.021, -.028), (.024, -.024), (.024, .024), (.021, .028), (-.021, .028), (-.024, .024), (-.024, -.024)]; frame = np.array([(x, -.004, z) for x, z in c + c[:2]]); out.append(put(tube(frame, .0036, 6, brass, caps=False, up=(0, 1, 0)), -.075, .004)); out.append(put(tube(np.array([(-.022, -.006, 0), (.0, -.008, .001), (.024, -.007, 0)]), .0026, 5, brass, up=(0, 1, 0)), -.075, .004))
    tail = [(.024, -.004, 0), (-.03, -.006, -.002), (-.062, -.010, -.018), (-.074, -.012, -.055), (-.078, -.012, -.105), (-.076, -.010, -.150)]; path = smooth_path(tail, 16); out.append(put(ribbon(path, .036, .0038, hide), -.075, .005))
    for x in (-.17, .21): out.append(put(ribbon(smooth_path([(0, .002, .034), (0, -.009, .028), (0, -.011, 0), (0, -.009, -.028), (0, .002, -.034)], 9), .013, .002, plain('loop_cloth', (srgb('1c4a86'), srgb('16365e')), .85), across=(1, 0, 0)), x, .0))
    return out


def ribbon(path, wide, thick, mat, across=None):
    """A strip of leather or cloth along a path in the xz plane, facing -Y."""
    t = np.gradient(path, axis=0); t /= length(t)[:, None]; n = np.cross(t, (0, 1, 0)) if across is None else np.broadcast_to(np.array(across, float), t.shape); n = n / length(n)[:, None]; o = np.cross(t, n); o *= np.where(o[:, 1:2] > 0, -1, 1)
    prof = [(-.5, 0), (-.5, .8), (-.42, 1), (.42, 1), (.5, .8), (.5, 0)]; P = np.stack([path + n * wide * x + o * thick * y for x, y in prof], 1); m, k = len(path), len(prof); along = np.r_[0, np.cumsum(length(np.diff(path, axis=0)))]
    f = [[i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j] for i in range(m - 1) for j in range(k)] + [list(range(k)), [(m - 1) * k + j for j in range(k)][::-1]]
    if (np.cross(P[0, 3] - P[0, 2], P[1, 2] - P[0, 2]) @ o[0]) < 0: f = [x[::-1] for x in f]
    return Part(P.reshape(-1, 3), f, mat, np.stack([np.tile([wide * x for x, _ in prof], m), np.tile([thick * y for _, y in prof], m), np.repeat(along, k)], 1))


VIEWS = {'front': ((0, 0, 1.72), (0, -7.2, 1.6), 60, (1000, 1400)), 'three': ((0, 0, 1.70), (4.3, -5.2, 1.7), 58, (1000, 1400)), 'close': ((.02, 0, 2.28), (-.55, -2.1, 1.85), 52, (1400, 1100)),
         'offerings': ((-.02, -.15, .84), (-.35, -1.35, 1.35), 50, (1500, 1000)), 'altar': ((-.15, 0, .45), (-.9, -2.0, .75), 50, (1500, 1000)), 'back': ((0, 0, 1.72), (-2.2, 6.6, 1.7), 60, (1000, 1400)), 'ring': ((.55, 0, 3.0), (1.1, -1.5, 2.5), 50, (1300, 1000)), 'belt': ((.0, 0, 2.05), (.25, -1.2, 1.9), 55, (1300, 1000))}
LIGHTS = [('SPOT', (.5, -1.4, 7.), (0, 0, 1.6), 1700, (1, .93, .80), 34), ('AREA', (-3.5, -4, 2.6), (0, 0, 1.6), 210, (1, .78, .55), 1.6), ('AREA', (3.5, 2.5, 3.4), (0, 0, 2), 90, (.55, .72, 1), 2.)]

if not ARGS or ARGS[0] != 'look':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cloth, v, rest = suit(); straps = belt(v, rest); rig, tops, ties = rigging(v, rest); stone, high = altar(); gifts = offerings()
    count = lambda ps: sum(sum(len(f) - 2 for f in p.f) for p in ps); print('rig', count(rig), 'belt', count(straps), 'gifts', count(gifts), flush=True)
    print('altar', count(stone), flush=True)
    spread(stone, high); a = together('altar', stone); h = together('altar_high', high); gear = together('rigging', rig + straps + gifts)
    unwrap(cloth, keep=True); bake(cloth, 'suit_cloth', 2048, small={'orm': 1024}, two_sided=True)
    unwrap(a, 50); bake(a, 'altar', 2048, [h], .036, {'orm': 1024}, apart=True)
    unwrap(gear, 60, .0015); bake(gear, 'suit_rigging', 2048, small={'orm': 1024}, two_sided=True)
    export(NAME, [cloth, a, gear]); print('ROPE TOPS', [tuple(np.round(t, 3)) for t in tops], 'TIES', [tuple(np.round(t, 3)) for t in ties])
look(NAME, VIEWS, LIGHTS, only=ARGS[1].split(',') if len(ARGS) > 1 else None)
