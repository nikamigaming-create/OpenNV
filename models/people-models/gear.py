"""Single things that belong to one person: Sulik's crest, nose bone, skull and paint, Set's crown of wire and his shoulder guard, Cabbot's coif."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from steel import *
from man import bone_chart, cord_chart, tooth, trunk_weights, lay, TRUNK, arm_axis
PX_GEAR = .00038
HEAD = lambda p: {'Bip01 Head': 1.}
RUST = dict(tone=srgb('6a4a34'), dark=srgb('33241a'), bright=srgb('a08c78')); OLIVE = dict(tone=srgb('4a4a3e'), dark=srgb('25251e'), bright=srgb('a39a80')); BRASS = dict(tone=srgb('8a6c34'), dark=srgb('43331a'), bright=srgb('cbb070'))

# Cabbot's coif: height, half its width, back, front.
HOOD = [(1.850, .002, .011, .015), (1.845, .030, -.025, .051), (1.835, .050, -.050, .076), (1.820, .067, -.072, .098), (1.800, .080, -.088, .114), (1.765, .088, -.098, .124), (1.725, .093, -.100, .124), (1.690, .097, -.095, .119), (1.655, .094, -.085, .115), (1.625, .086, -.077, .110), (1.595, .080, -.074, .098), (1.565, .081, -.078, .084), (1.535, .092, -.088, .080)]
def hood(t, s):
    # S goes from the edge at the face to the middle of the back; over the brow and under the chin the edges meet.
    z = 1.850 - .315 * t ** 1.5; w, k, f = np.moveaxis(curve(HOOD, z), -1, 0); gap = np.radians(47) * smooth(1.808, 1.760, z) * smooth(1.574, 1.612, z) ** .8; phi = np.pi / 2 - gap - (np.pi - gap) * s; ox, oy = oval(phi, 2.15); return np.stack([w * ox, (f + k) / 2 + (f - k) / 2 * oy, z], -1)
def draw_hood(c, P):
    # Quilted: rows of stitching with wool pressed between them.
    X, Y, Z = np.moveaxis(P, -1, 0); q = c.x / .0165; c.height += .0034 * ridge(q, 2.4); r = c.y / .038 + .5 * (np.floor(q) % 2); c.height += -.0010 * np.exp(-((r - np.round(r)) / .06) ** 2); c.height += .0012 * folds(c.shape, .03 / c.px, c.seed, 12, .8); edge = smooth(.012, .009, c.x) * smooth(1.80, 1.775, Z) * smooth(1.575, 1.60, Z); c.height += .0030 * edge; weave = np.sin(c.x * 2 * np.pi / .0013) * np.sin(c.y * 2 * np.pi / .0013); c.height += .00006 * weave
    big = fbm(c.shape, .06 / c.px, c.seed + 3, 5); deep = np.clip(c.hollow(.004), -2, 2); fine = noise(c.shape, 1.8, c.seed + 5); col = mix(np.broadcast_to(srgb('35544f'), (*c.shape, 3)).copy(), np.broadcast_to(srgb('16302f'), (*c.shape, 3)), np.clip(.28 + .16 * big + .5 * np.clip(deep, 0, 1), 0, .95)); col = mix(col, np.broadcast_to(srgb('7f9a90'), col.shape), np.clip(-deep - .3, 0, 1) * .30 + .10 * smooth(.8, 2, big)); grease = smooth(.2, 1.8, big + 1.2 * smooth(1.60, 1.55, Z)); col = mix(col, np.broadcast_to(srgb('2a2419'), col.shape), grease * .45); c.colour[:] = np.clip(col * (1 + .07 * fine)[..., None], .003, .9); c.rough[:] = .9

SKULL_ = [(0, .004, .010, -.004), (.05, .030, .034, -.012), (.16, .046, .050, -.018), (.30, .050, .050, -.020), (.40, .056, .044, -.020), (.50, .042, .036, -.018), (.62, .029, .029, -.017), (.80, .024, .023, -.016), (.93, .023, .019, -.013), (.985, .014, .010, -.008), (1, .003, .002, -.002)]
def beast(t, s): w, hi, lo = np.moveaxis(curve(SKULL_, t), -1, 0); phi = np.pi / 2 - np.pi * s; ox, oy = oval(phi, 2.2); up = (hi + lo) / 2 + (hi - lo) / 2 * oy; side = w * ox; eye = np.exp(-(((t - .43) / .052) ** 2 + ((phi - .62) / .36) ** 2) ** 2); cheek = np.exp(-(((t - .60) / .07) ** 2 + ((phi - .1) / .4) ** 2)); d = 1 - .42 * eye - .18 * cheek; return np.stack([side * d, t * .230, up * (1 - .22 * eye)], -1)
def draw_beast(c, P):
    t = c.y / c.high; phi = np.pi / 2 - np.pi * c.x / c.wide; bone_chart(c, c.seed, srgb('cdbb95'), srgb('5e4529')); eye = np.exp(-(((t - .43) / .046) ** 2 + ((phi - .62) / .32) ** 2) ** 2); nose = np.exp(-(((t - .94) / .035) ** 2 + ((phi - 1.35) / .35) ** 2) ** 2); hole = np.maximum(eye, nose); c.colour[:] = mix(c.colour, np.broadcast_to(srgb('120c08'), c.colour.shape), smooth(.35, .8, hole)); c.occ *= 1 - .7 * hole; seam = np.exp(-((c.x - .004 - .0016 * noise(c.shape, .004 / c.px, 9)) / .0008) ** 2) * smooth(.04, .1, t) * smooth(.9, .8, t); c.height -= .0010 * seam; c.colour[:] = mix(c.colour, np.broadcast_to(srgb('3a2716'), c.colour.shape), seam * .7)

def hair_chart(c): g = noise(c.shape, .0012 / c.px, c.seed, 88, 30); lock = noise(c.shape, .007 / c.px, c.seed + 1, 86, 9); c.height += .0006 * g + .0012 * lock; c.colour[:] = np.broadcast_to(srgb('1a130f'), (*c.shape, 3)) * np.clip(.9 + .4 * g + .3 * lock, .2, 2.2)[..., None]; c.rough[:] = .5
def horn_chart(c): bone_chart(c, c.seed, srgb('5c6450'), srgb('2c3226'))
def scales(c, P=None):
    # Scraps of plate riveted over each other like roof slates.
    row = c.y / .030; j = np.floor(row); col = c.x / .045 + .5 * (j % 2); i = np.floor(col); u, v = col - i - .5, row - j; c.height += .0040 * v * smooth(.5, .46, np.abs(u)) + .0012 * smooth(1, .93, v); r = rng(5).random((60, 60)); pick = r[j.astype(int) % 60, i.astype(int) % 60]
    for a in range(int(c.high / .030) + 1):
        for b in range(int(c.wide / .045) + 2): rivet(c, (b + .5 - .5 * (a % 2)) * .045, (a + .30) * .030, .0032, .0018)
    steel(c, c.seed, OLIVE, wear=1.3, dirt=1.); c.colour[:] = mix(c.colour, c.colour * srgb('d08a50') * 1.5, (pick < .35) * .5); c.colour[:] = mix(c.colour, c.colour * srgb('9a9a90') * 1.4, (pick > .8) * .5)

GUARD0, GUARD1 = np.array([.150, -.030, 1.505]), np.array([.385, -.050, 1.372])
def guard(t, s): d = (GUARD1 - GUARD0) / np.linalg.norm(GUARD1 - GUARD0); u = np.array([-d[2], 0, d[0]]); phi = np.radians(100) * (1 - 2 * s); r = curve([(0, .085), (.3, .105), (.7, .104), (1, .096)], t)[..., 0]; step = .010 * (t * 4 - np.floor(np.clip(t * 4, 0, 3.999))); return GUARD0 + d * (.27 * t - .02)[..., None] + u * ((r + step) * np.cos(phi) - .012)[..., None] + np.array([0, 1., 0]) * ((r + step) * np.sin(phi))[..., None]
def guard_weights(p): return {'Bip01 R Clavicle': np.full(len(p), .35), 'Bip01 RUpArmTwistBone': np.full(len(p), .65)}

COIF = Plate('coif', hood, .36, .34, draw_hood, 40, 34, lambda p: {'Bip01 Head': smooth(1.545, 1.60, p[:, 2]), 'Bip01 Neck': 1 - smooth(1.545, 1.60, p[:, 2])}, (0, 0, 1.70), ('left', 'bottom'), .006, .9)
BEAST = Plate('skull', beast, .25, .13, draw_beast, 40, 18, None, (0, .1, 0), (), .003, .6)
GUARD = Plate('guard', guard, .27, .36, scales, 25, 26, guard_weights, (GUARD0 + GUARD1) / 2, ALL, .005, .8)
def gear_charts():
    k = {p.name: p.chart(PX_GEAR, 610 + 7 * i) for i, p in enumerate((COIF, BEAST, GUARD))}
    for name, high, wide, draw in (('hair', .20, .06, hair_chart), ('bone', .20, .05, lambda c: bone_chart(c, c.seed)), ('tip', .06, .05, horn_chart), ('tooth', .06, .03, lambda c: bone_chart(c, c.seed, srgb('d8cba8'), srgb('6a4a2a'))), ('cord', .30, .010, lambda c: cord_chart(c, c.seed)), ('wire', .30, .02, lambda c: steel(c, c.seed, RUST, wear=1.4, dirt=1.)), ('brass', .08, .08, lambda c: steel(c, c.seed, BRASS, wear=1.2)), ('leather', .36, .04, lambda c: (leather(c, srgb('4a3020'), srgb('24170f'), srgb('8a6544'), c.seed), rim(c, .003, .0008, top=False, bottom=False))), ('dish', .07, .07, dish_chart), ('rag', .12, .06, rag_chart)): c = Chart(high, wide, PX_GEAR, 700 + 13 * len(k)); draw(c); k[name] = c
    return packed(2048, k), k
def dish_chart(c): r = np.hypot(c.x / c.wide - .5, c.y / c.high - .5) * 2; a = np.arctan2(c.y / c.high - .5, c.x / c.wide - .5); [groove(c, (r - q) * .035, .0007, .0009) for q in (.35, .6, .82)]; hole = smooth(.5, .7, ridge(a / (2 * np.pi) * 18, 1.) * ridge(r / .235, 1.)) * smooth(.3, .36, r) * smooth(.84, .8, r); c.height -= .0015 * hole; steel(c, c.seed, BRASS, wear=1.); c.colour[:] = mix(c.colour, np.broadcast_to(srgb('120c08'), c.colour.shape), hole * .8)
def rag_chart(c): canvas(c, c.seed, '7a2a1a', '32100b')
def ruby_charts():
    a = Atlas(64); c = Chart(.015, .015, .00026, 6); r = np.hypot(c.x / c.wide - .5, c.y / c.high - .5) * 2; c.colour[:] = mix(np.broadcast_to(srgb('ff3a1c'), (*c.shape, 3)).copy(), np.broadcast_to(srgb('4a0602'), (*c.shape, 3)), smooth(.1, 1., r)); c.rough[:] = .08; return a, {'ruby': a.put(c, 2)}

def spikes(p, a, c, roots, ways, long, r, weights, seed):
    """Tufts of hair: flat points that lean one way."""
    q = rng(seed)
    for root, way in zip(roots, ways): l = long * q.uniform(.7, 1.15); way = way / np.linalg.norm(way); root = np.array(root); p.turned(root - way * .004, root + way * l, [(0, r), (.3, r * .9), (.65, r * .55), (.9, r * .2), (1, 0)], a, c, weights, 5, bend=np.array([0, -.10 * l, -.05 * l]) + q.normal(0, .0015, 3), flat=.55)

def sulik(a, k):
    hair, bone, skull = Piece('sulik_crest', 'gear'), Piece('sulik_nose_bone', 'gear'), Piece('sulik_skull', 'gear')
    # A strip shaved from ear to ear leaves this from the brow to the crown.
    line = spline([(0, .092, 1.790), (0, .070, 1.812), (0, .040, 1.824), (0, .005, 1.828), (0, -.030, 1.820), (0, -.058, 1.798)], 26)[0]; T, S = np.meshgrid(np.linspace(0, 1, 26), np.linspace(-1, 1, 9), indexing='ij'); tangent = np.gradient(line, axis=0); tangent /= np.linalg.norm(tangent, axis=1, keepdims=True); up = np.cross([1., 0, 0], tangent); up *= np.sign(up[:, 2:]); half = (.004 + .017 * np.sin(np.pi * np.clip(T * .9 + .08, 0, 1)) ** .7); P = line[:, None] + np.array([1., 0, 0]) * (half * S)[..., None] + up[:, None] * (.0085 * np.sqrt(np.clip(1 - S ** 2, 0, 1)) * np.sin(np.pi * np.clip(T, .03, .97)) ** .4 - .0055 * np.abs(S) ** 2 - .0010)[..., None]; hair.sheet(P, a, k['hair'], HEAD, flip=(grid_normals(P)[..., 2].mean() < 0)); q = rng(8); roots, ways = [], []
    for t in np.linspace(.03, .97, 24):
        for s in (-.75, -.38, 0, .38, .75): j = min(int(t * 25), 25); roots.append(line[j] + [half[j, 0] * s + q.normal(0, .001), q.normal(0, .0015), 0] + up[j] * (.0065 - .008 * s * s)); ways.append(up[j] + tangent[j] * .55 + np.array([s * .5, 0, 0]) + q.normal(0, .12, 3))
    spikes(hair, a, k['hair'], roots, ways, .013, .0034, HEAD, 3)
    for s in (-1, 1): bone.turned((0, .1245, 1.6725), (.074 * s, .118, 1.668), [(0, .0048), (.25, .0046), (.6, .0052), (.82, .0066), (.92, .0088), (1, .0070)], a, k['bone'], HEAD, 12); bone.turned((.070 * s, .1183, 1.6682), (.104 * s, .112, 1.660), [(0, .0082), (.12, .0098), (.35, .0088), (.7, .0050), (1, 0)], a, k['tip'], HEAD, 12)
    # The skull lies over the right shoulder, teeth forward, tied on with a thong.
    way = np.array([.42, .82, -.34]); way /= np.linalg.norm(way); up_ = np.array([.42, 0, .90]); up_ -= way * way.dot(up_); up_ /= np.linalg.norm(up_); side = np.cross(way, up_); M = np.stack([side, way, up_], 1); at = np.array([.175, -.085, 1.560]); w = lambda p: {'Bip01 R Clavicle': np.full(len(p), .45), 'Bip01 Spine2': np.full(len(p), .55)}; raw = Piece('raw', 'gear'); BEAST.weights = w; both(raw, lambda q: BEAST.cut(q, a, k['skull']))
    def teeth(q):
        for i, l in enumerate((.60, .655, .71, .765, .82)): x, _, z = beast(np.array([l]), np.array([.86]))[0]; tooth(q, a, k['tooth'], (x * 1.0, l * .230, -.012), (.12, .1, -1), .0135 - .001 * i, .0042, w)
        x, _, z = beast(np.array([.90]), np.array([.80]))[0]; tooth(q, a, k['tooth'], (x, .90 * .230, -.008), (.25, .35, -1), .034, .0058, w); tooth(q, a, k['tooth'], (.007, .228, -.004), (0, .3, -1), .012, .0034, w)
        q.tube(spline([(.044, .070, .020), (.060, .105, .006), (.056, .130, -.010), (.034, .142, -.012)], 14)[0], .0052, a, k['bone'], w, 7)
    both(raw, teeth); raw.v = [v @ M.T + at for v in raw.v]; at_ = skull; at_.v, at_.f, at_.uv, at_.w, at_.count = raw.v, raw.f, raw.uv, raw.w, raw.count
    # It hangs on a thong of hide over the breast and under the other arm; a cord lashes it to the thong.
    lay(skull, TRUNK, [(.150, 1.535, .4), (.110, 1.500, 1), (.050, 1.425, 1), (-.030, 1.345, 1), (-.110, 1.275, 1), (-.158, 1.245, .4), (-.158, 1.245, -.4), (-.105, 1.290, -1), (-.020, 1.375, -1), (.060, 1.460, -1), (.115, 1.520, -1), (.150, 1.545, -.4)], .020, a, k['leather'], trunk_weights, 70)
    return [hair, bone, skull]

def ring(z, n, lift=0., tilt=0.): q = np.linspace(0, 2 * np.pi, n); w, b, f = curve([(1.76, .080, -.086, .112), (1.79, .073, -.078, .102), (1.82, .052, -.055, .076)], np.full(n, z)).T; return np.stack([(w + lift) * np.cos(q), (f + b) / 2 + ((f - b) / 2 + lift) * np.sin(q), z + tilt * np.sin(q) + 0 * q], -1)
def set_(a, k):
    crown, eye, guard_ = Piece('set_crown', 'gear'), Piece('set_lens', 'ruby'), Piece('set_guard', 'gear'); wire, brass = k['wire'], k['brass']; q = rng(4)
    low, high = ring(1.768, 60, .006, .006), ring(1.796, 60, .007, .005); strap(crown, ring(1.780, 60, .0045, .006), ring(1.780, 60, 1, 0) - ring(1.780, 60, 0, 0), .026, .0024, a, k['rag'], HEAD, turn=(np.cross(np.gradient(ring(1.780, 60), axis=0)[15], [0, 0, 1.])[1] > 0)); crown.tube(low, .0034, a, wire, HEAD, 7, caps=False); crown.tube(high, .0030, a, wire, HEAD, 7, caps=False); twist = ring(1.768, 220, .006, .006); t = np.linspace(0, 2 * np.pi * 46, 220); crown.tube(twist + np.stack([0 * t, 0 * t, .0046 * np.sin(t)], -1) + (twist - [0, .012, 1.768]) * [1, 1, 0] * (.045 * np.cos(t))[:, None], .0011, a, wire, HEAD, 5, caps=False)
    for i in range(1, 60, 6): crown.tube(np.stack([low[i], (low[i] + high[i]) / 2 + (low[i] - [0, .012, low[i][2]]) * [.05, .05, 0], high[i], high[i] + [0, 0, .008 + .014 * q.random()]]), .0021, a, wire, HEAD, 6)
    for path in ([(-.074, .030, 1.796), (-.066, .025, 1.826), (-.030, .015, 1.846), (.030, .010, 1.847), (.068, .010, 1.824), (.078, .012, 1.796)], [(0, .108, 1.798), (0, .085, 1.832), (0, .030, 1.850), (0, -.030, 1.840), (0, -.072, 1.796)]): crown.tube(spline(path, 30)[0], .0026, a, wire, HEAD, 7)
    # Hooks of wire at his right, the lens before his left eye, the dish at the ear behind it.
    for path in ([(.082, .040, 1.790), (.104, .046, 1.800), (.108, .048, 1.838), (.098, .050, 1.846)], [(.084, .010, 1.772), (.108, .010, 1.770), (.112, .010, 1.720), (.104, .012, 1.700), (.097, .014, 1.712)], [(.080, .060, 1.768), (.094, .072, 1.760), (.096, .076, 1.728)]): crown.tube(spline(path, 20)[0], .0022, a, wire, HEAD, 6)
    at = np.array([-.0335, .1335, 1.7160]); o = np.array([-.10, 1., .02]); o /= np.linalg.norm(o); crown.turned(at - o * .012, at + o * .010, [(0, .0150), (.10, .0178), (.85, .0178), (1, .0166), (.97, .0142), (.55, .0138)], a, brass, HEAD, 22); eye.turned(at + o * .001, at + o * .0075, [(0, .0140), (.4, .0125), (.8, .0075), (1, 0)], None or RUBY[0], RUBY[1]['ruby'], HEAD, 18); crown.tube(spline([(-.052, .096, 1.778), (-.060, .116, 1.764), (-.056, .134, 1.742), (-.048, .134, 1.728)], 16)[0], .0026, a, wire, HEAD, 7)
    d = np.array([-.108, .028, 1.700]); o = np.array([-.86, .50, .0]); o /= np.linalg.norm(o); u = np.array([0, 0, 1.]); s = np.cross(u, o); R, A = np.meshgrid(np.linspace(0, 1, 7), np.linspace(0, 2 * np.pi, 25), indexing='ij')
    for flip, off in ((0, 0), (1, -.0016)): P = d + s * (.0275 * R * np.cos(A))[..., None] + u * (.0275 * R * np.sin(A))[..., None] + o * (.0105 * R ** 2 + off)[..., None]; i = np.arange(7 * 25).reshape(7, 25); f = np.c_[i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel()]; crown.add(P.reshape(-1, 3), f[:, ::-1] if flip else f, np.dstack(a.uv(k['dish'], .5 + .49 * R * np.cos(A), .5 + .49 * R * np.sin(A))), HEAD(None))
    A = np.linspace(0, 2 * np.pi, 26); crown.tube(d + o * .0105 + s * (.0275 * np.cos(A))[:, None] + u * (.0275 * np.sin(A))[:, None], .0018, a, brass, HEAD, 6, caps=False); crown.turned(d - o * .004, d + o * .014, [(0, .0045), (.5, .0038), (.8, .0030), (1, 0)], a, brass, HEAD, 10); crown.tube(spline([(-.082, .040, 1.775), (-.100, .034, 1.768), (-.112, .024, 1.735), d - o * .003], 16)[0], .0025, a, wire, HEAD, 7)
    GUARD.cut(guard_, a, k['guard'])
    # Two belts round the arm hold the guard.
    for kx, r_ in ((.05, .068), (.42, .060)): c, d = arm_axis(1, kx); up = np.array([0, 0, 1.]); up -= d * up.dot(d); up /= np.linalg.norm(up); f = np.cross(d, up); q_ = np.linspace(0, 2 * np.pi, 37); o = up * np.cos(q_)[:, None] + f * np.sin(q_)[:, None]; strap(guard_, c + o * r_, o, .026, .0036, a, k['leather'], lambda p: {'Bip01 RUpArmTwistBone': np.ones(len(p))})
    return [crown, eye, guard_]

RUBY = None
def all_gear():
    global RUBY
    a, k = kept('gear_one', gear_charts, open(HERE + '/steel.py').read(), open(__file__).read()[:open(__file__).read().index('def spikes')], bone_chart, cord_chart); RUBY = ruby_charts(); c = Piece('coif', 'gear'); both(c, lambda q: COIF.cut(q, a, k['coif'])); return sulik(a, k) + set_(a, k) + [c], a

def paint(size=512):
    """Sulik's marks, drawn flat on the picture of a head: the middle of the brow is at half the width, a quarter down."""
    y, x = np.mgrid[:size, :size] / size; u, v = np.abs(x - .5), y; mark = np.zeros((size, size))
    def stroke(points, wide):
        nonlocal mark
        p = spline([(a, b, 0) for a, b in points], 160)[0]; w = np.interp(np.linspace(0, 1, 160), np.linspace(0, 1, len(wide)), wide)
        for (a, b, _), r in zip(p, w): mark = np.maximum(mark, smooth(r + .0022, r - .0022, np.hypot((u - a), (v - b) * 1.05)))
    # From between the brows upwards and outwards into a curl; a second one over the brow; a hook on the cheek; three strokes on the chin.
    stroke([(.018, .330), (.022, .285), (.040, .235), (.078, .195), (.118, .192), (.138, .215), (.126, .240), (.102, .238), (.098, .222)], [.0035, .0100, .0120, .0105, .0085, .0070, .0055, .0040, .0025])
    stroke([(.052, .305), (.090, .278), (.140, .272), (.180, .292), (.196, .325), (.186, .350), (.170, .345)], [.0025, .0070, .0095, .0090, .0070, .0050, .0025])
    stroke([(.012, .205), (.018, .172), (.040, .150), (.062, .152), (.066, .168), (.054, .174)], [.0025, .0070, .0070, .0055, .0040, .0025])
    stroke([(.215, .455), (.190, .500), (.160, .525), (.128, .522), (.122, .505), (.136, .498)], [.0025, .0080, .0085, .0065, .0045, .0025])
    for a in (0, .034): stroke([(a, .690 - a * .3), (a * 1.05, .725 - a * .3), (a * 1.1, .760 - a * .4)], [.0030, .0062, .0020])
    worn = np.clip(.88 + .10 * fbm((size, size), 40, 5, 5) + .05 * noise((size, size), 2.2, 6), .55, 1); i = bpy.data.images.new('paint', size, size, alpha=True); rgb = np.broadcast_to(np.array([.115, .085, .080]), (size, size, 3)); i.pixels.foreach_set(np.dstack([rgb, blur(mark, .5) * worn])[::-1].astype(np.float32).ravel()); i.filepath_raw = f'{ROOT}/runtime/assets/classic/people/sulik_paint.png'; i.file_format = 'PNG'; i.save(); return i

def painted(person, picture):
    """How it will look on him: the marks over his own skin."""
    for o in [o for o in bpy.data.objects if o.name.startswith('sulik') and o.data.materials]:
        m = o.data.materials[0]
        if m.name.startswith('x') and 'head' in m.name and 'addon' not in m.name:
            m = o.data.materials[0] = m.copy()
            t = m.node_tree; b = t.nodes['Principled BSDF']; now = b.inputs['Base Color'].links[0].from_socket; x = t.nodes.new('ShaderNodeTexImage'); x.image = picture; q = t.nodes.new('ShaderNodeMix'); q.data_type = 'RGBA'; t.links.new(x.outputs['Alpha'], q.inputs['Factor']); t.links.new(now, q.inputs['A']); q.inputs['B'].default_value = (.012, .009, .008, 1); t.links.new(q.outputs['Result'], b.inputs['Base Color'])

if __name__ == '__main__':
    from stage import *
    from mark1 import lamp
    clear(); pieces, a = all_gear(); m = {'gear': surface('people_gear', a), 'ruby': lamp('set_ruby', RUBY[0], .8)}; print({p.name: sum(len(f) - 2 for f in p.f) for p in pieces}); studio(); out = HERE + '/out/g_'
    folk = [(Person('sulik'), 'sulik', ('hair',)), (Person('set', bare=False), 'set', ('hair',)), (Person('cabbot', bare=False), 'coif', ('hair',))]
    for j, pose in enumerate((None, 'walk1', 'arms')):
        for i, (who, tag, hide) in enumerate(folk):
            _, w = who.show(pose, (i * 1.6, j * -3., 0), hide=hide)
            for p in pieces:
                if p.name.startswith(tag): wear(p, who, w, m, (i * 1.6, j * -3., 0))
    painted(folk[0][0], paint())
    for i, (_, tag, _) in enumerate(folk):
        for n, eye in (('front', (0, 1.6, 1.70)), ('three', (1.0, 1.25, 1.75)), ('side', (1.6, .05, 1.72)), ('back', (-.75, -1.45, 1.8))): shoot(out + n + '.jpg', (i * 1.6, .02, 1.64), (i * 1.6 + eye[0] * (-1 if tag == 'set' and n in ('three', 'side') else 1), eye[1], eye[2]), 72, (800, 800))
        sheet(out + tag + '_', []); names = ['front', 'three', 'side', 'back']; [os.replace(out + n + '.jpg', out + tag + '_' + n + '.jpg') for n in names]; sheet(out + tag + '_', names)
    shoot(out + 'row.jpg', (1.6, -3, 1.2), (1.9, 1.2, 1.7), 40, (1800, 900)); shoot(out + 'arms.jpg', (1.6, -6, 1.3), (2.0, -3.1, 1.8), 34, (1800, 900))
    if 'save' in sys.argv: clear(); pieces, a = all_gear(); save(pieces, {'gear': surface('people_gear', a), 'ruby': lamp('set_ruby', RUBY[0], .8)}, f'{ROOT}/runtime/assets/classic/people/gear.glb', f'{ROOT}/art/classic/people/gear.blend')
