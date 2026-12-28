"""The target dummy of the training room: a stuffed sack of a man tied to a leaning stake, straw coming out of his seams."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from steel import *
from arroyo import stitches, sinew, patch
PX = .00122; ALONG = lambda p: {'all': 1.}; R = np.random.default_rng(4); S_, C_ = np.sin, np.cos

def sacking(c, seed, tone='a57e5b', dark='5b3d28', pale='cba67f', dirt=None):
    """Coarse sacking: threads that vary, sweat and earth soaked in, pale where it is stretched."""
    sh, px = c.shape, c.px; w = lambda q, s: ridge(q / (px * 3.6) + .5 * noise(sh, .03 / px, s) * .25, 2); a = w(c.x, seed + 1) * (.7 + .3 * noise(sh, .004 / px, seed + 2, 90, 12)); b = w(c.y, seed + 3) * (.7 + .3 * noise(sh, .004 / px, seed + 4, 0, 12)); weave = np.maximum(a, b); c.height += .00045 * weave
    big, mid = fbm(sh, .14 / px, seed + 5, 4), fbm(sh, .025 / px, seed + 6, 5); deep = np.clip(c.hollow(.010), -2, 2); stain = smooth(.55, .75, big + .35 * mid) * .5 + .35 * smooth(.50, .62, big + .35 * mid) * smooth(.80, .62, big + .35 * mid)
    col = np.broadcast_to(srgb(tone), (*sh, 3)) * (.72 + .36 * np.clip(weave, 0, 1.3) + .08 * mid)[..., None]; col = mix(col, np.broadcast_to(srgb(pale), col.shape), np.clip(-deep * .30, 0, .5)); col = mix(col, np.broadcast_to(srgb(dark), col.shape), np.clip(np.clip(deep, 0, 1) * .55 + stain * .75, 0, .85)); 
    if dirt is not None: col = mix(col, np.broadcast_to(srgb('4a3423'), col.shape), np.clip(dirt * (.8 + .3 * mid), 0, .9))
    c.colour[:] = np.clip(col, .004, .9); c.rough[:] = .93; c.metal[:] = 0
def wood(c, seed, tone='6d5b46', dark='2c2118', pale='9a866b'):
    sh, px = c.shape, c.px; g = noise(sh, .0035 / px, seed, 90, 26); f = noise(sh, .0014 / px, seed + 1, 90, 40); big = fbm(sh, .10 / px, seed + 2, 4); crack = np.clip(1 - np.abs(noise(sh, .013 / px, seed + 3, 90, 16)) * 9, 0, 1) * smooth(-.2, .9, noise(sh, .08 / px, seed + 4, 90, 3)); c.height += .0007 * g + .0003 * f - .0030 * crack + .0010 * big; rub = np.minimum(np.abs(((c.x / c.wide * 4) % 1) - 0), 1 - (c.x / c.wide * 4) % 1)
    col = mix(np.broadcast_to(srgb(tone), (*sh, 3)).copy(), np.broadcast_to(srgb(dark), (*sh, 3)), np.clip(.35 - .22 * g + .16 * big, 0, .9)); col = mix(col, np.broadcast_to(srgb(pale), col.shape), np.clip(.25 * f + .5 * smooth(.08, .0, rub), 0, .6)); col = mix(col, np.broadcast_to(srgb('0f0b08'), col.shape), crack * .85); c.colour[:] = np.clip(col, .004, .9); c.rough[:] = .88
def rope(c): p = c.x / c.wide * 3 + c.y / .016; c.height += .0016 * ridge(p, 2); c.colour[:] = np.broadcast_to(srgb('8d7750'), (*c.shape, 3)) * (.35 + .75 * ridge(p, 2) + .14 * noise(c.shape, .001 / c.px, 5, 60, 6))[..., None]; c.rough[:] = .9
def strawed(c): n = noise(c.shape, .0012 / c.px, 9, 90, 12); c.colour[:] = mix(np.broadcast_to(srgb('c2a765'), (*c.shape, 3)).copy(), np.broadcast_to(srgb('86703f'), (*c.shape, 3)), np.clip(.8 * c.y / c.high * 0 + .3 + .25 * n + .35 * (c.x / c.wide), 0, .9)); c.rough[:] = .75

def tube(path, rows):
    """A stuffed limb: a line through places, and rows of (how far along, half width, half depth)."""
    line, _ = spline(path, 160); at = np.linspace(0, 1, 160)
    def shape(t, s):
        p = np.stack([np.interp(t, at, line[:, i]) for i in range(3)], -1); a, b = np.moveaxis(curve(rows, t), -1, 0); d = line[-1] - line[0]; d = d / np.linalg.norm(d); x = np.array([1., 0, 0]); x = x - d * d[0]; x /= np.linalg.norm(x); y = np.cross(d, x); y *= np.sign(y[1]); phi = np.pi * (1.5 - 2 * s); ox, oy = oval(phi, 2.15); return p + x * (np.maximum(a, 1e-4) * ox)[..., None] + y * (np.maximum(b, 1e-4) * oy)[..., None]
    return shape
BODY_ = tube([(0, .020, 1.455), (0, .030, 1.25), (0, .055, 1.0), (0, .070, .80), (0, .055, .59)], [(0, .080, .075), (.05, .098, .085), (.16, .135, .112), (.35, .182, .165), (.55, .222, .215), (.70, .238, .238), (.82, .228, .228), (.92, .172, .17), (.975, .095, .09), (1, .0, .0)])
HEAD = tube([(.0, .035, 1.735), (0, .045, 1.62), (0, .040, 1.50), (0, .026, 1.415)], [(0, .012, .012), (.04, .036, .034), (.16, .082, .086), (.38, .113, .118), (.60, .118, .120), (.80, .100, .098), (.93, .076, .072), (1, .070, .066)])
def arm(k): return tube([(k * .085, .012, 1.345), (k * .175, .015, 1.235), (k * .252, .030, 1.04), (k * .288, .055, .86), (k * .290, .075, .735)], [(0, .050, .050), (.10, .062, .062), (.35, .062, .062), (.60, .072, .066), (.80, .086, .062), (.86, .066, .050), (.93, .074, .046), (.985, .050, .030), (1, .0, .0)])
def leg(k): return tube([(k * .085, .045, .76), (k * .100, .040, .50), (k * .112, .045, .22), (k * .120, .075, .035)], [(0, .100, .105), (.3, .092, .096), (.55, .080, .084), (.78, .092, .104), (.90, .108, .150), (.97, .104, .150), (1, .0, .0)])

def strokes(c, P, lines, wide, high=.0018, front=.02):
    """Thick thread sewn through the sack from place to place."""
    X, Y, Z = np.moveaxis(P, -1, 0); d = np.full(c.shape, 9.)
    for (x0, z0), (x1, z1) in lines: ux, uz = x1 - x0, z1 - z0; k = np.clip(((X - x0) * ux + (Z - z0) * uz) / (ux * ux + uz * uz + 1e-12), 0, 1); d = np.minimum(d, np.hypot(X - x0 - ux * k, Z - z0 - uz * k))
    d = np.where(Y > front, d, 9); m = smooth(wide, wide * .55, d); c.height += high * np.sqrt(np.clip(1 - (d / wide) ** 2, 0, 1)) - .0016 * np.exp(-((d - wide * 1.4) / (wide * .9)) ** 2); return m
def ink(c, m, tone, seed): c.colour[:] = mix(c.colour, np.broadcast_to(srgb(tone), c.colour.shape) * (1 + .22 * noise(c.shape, .0016 / c.px, seed))[..., None], np.clip(m, 0, 1) * .95)
def draw_body(c, P):
    X, Y, Z = np.moveaxis(P, -1, 0); sh, px = c.shape, c.px; pull = smooth(1.22, 1.42, Z); c.height += .010 * pull * folds(sh, .038 / px, 3, 88, .7) + .007 * smooth(.80, .62, Z) * folds(sh, .050 / px, 5, 84, .8) + .006 * noise(sh, .09 / px, 7) + .004 * folds(sh, .06 / px, 8, 24); s1 = [stitches(c, .012, .020, .013, .0022, seed=2), stitches(c, c.wide - .012, .020, .013, .0022, seed=3)]; cut = strokes(c, P, [((-.115, .735), (-.02, .722))], .0028, -.004); sew = strokes(c, P, [((x, .722 - .02 * abs(x) + .018), (x + .006, .722 - .004)) for x in np.arange(-.11, -.02, .016)], .0024); inside, whip = patch(c, c.wide * .30, .60, .13, .11, 9, 61, None)
    sacking(c, 11, dirt=.55 * smooth(.80, .60, Z) + .15); c.colour[:] = mix(c.colour, c.colour * srgb('b7a68c') * 1.3, inside * .7); ink(c, whip, '3a2c1f', 5); [sinew(c, *q, tone=srgb('6d5737')) for q in s1]; ink(c, cut, '1a110b', 6); ink(c, sew, '2b2018', 7)
    u, v = X - .012, Z - 1.085; u, v = u + .0018 * noise(sh, .02 / px, 31), v + .0018 * noise(sh, .02 / px, 32); r, g = np.hypot(u, v), np.arctan2(v, u); front = Y > .05; turns = r / .046 - g / (2 * np.pi); red = np.maximum(smooth(.47, .53, (turns % 1)) * smooth(1.0, .94, turns % 1), smooth(.130, .133, r)); on = smooth(.1585, .1560, r) * front; run = smooth(1.2, 2.2, noise(sh, .008 / px, 35, 90, 9)); thin = smooth(-1.7, -.3, fbm(sh, .018 / px, 34, 5) + .6 * (c.height - blur(c.height, 2)) / .0003); on = on * (.30 + .70 * thin); c.colour[:] = mix(c.colour, mix(np.broadcast_to(srgb('cfc6b4'), (*sh, 3)).copy(), np.broadcast_to(srgb('a3201a'), (*sh, 3)), red), on * .95)
    for x, z in ((.05, 1.13), (-.045, 1.02), (.09, 1.05), (-.10, 1.16), (.015, 1.095), (.12, .93), (-.07, .90)): d = np.where(front, np.hypot(X - x, Z - z) + .0012 * noise(sh, .004 / px, 41), 9); c.height -= .004 * smooth(.006, .004, d); c.colour[:] = mix(c.colour, np.broadcast_to(srgb('120c08'), c.colour.shape), smooth(.0065, .0045, d) * .92 + .45 * smooth(.013, .006, d) * .8); c.occ *= 1 - .8 * smooth(.006, .004, d)
def draw_head(c, P):
    X, Y, Z = np.moveaxis(P, -1, 0); sh, px = c.shape, c.px; c.height += .009 * smooth(1.63, 1.72, Z) * folds(sh, .022 / px, 3, 90, .4) + .008 * smooth(1.50, 1.43, Z) * folds(sh, .026 / px, 4, 90, .5) + .004 * noise(sh, .05 / px, 6); s1 = [stitches(c, .010, .018, .012, .0020, seed=5), stitches(c, c.wide - .010, .018, .012, .0020, seed=6)]
    eyes = []
    for k in (-1, 1): e = k * .050; eyes += [((e - .021, 1.612), (e + .021, 1.578)), ((e - .021, 1.578), (e + .021, 1.612)), ((k * .020, 1.622), (k * .088, 1.650)), ((k * .022, 1.628), (k * .086, 1.657))]
    face = strokes(c, P, eyes, .0042, .0030); mouth = strokes(c, P, [((-.066, 1.497), (-.03, 1.509)), ((-.03, 1.509), (.03, 1.509)), ((.03, 1.509), (.066, 1.497))], .0032, -.003); grey = []
    for _ in range(95): x = R.uniform(-.080, .080); z = 1.528 - abs(x) * .42 + R.normal(0, .0085); a = R.normal(math.copysign(.6, x), .5); l = R.uniform(.010, .020); grey.append(((x, z), (x + l * math.sin(a), z - l * math.cos(a))))
    beard = strokes(c, P, grey, .0021, .0022); sew = strokes(c, P, [((x, 1.520 - .15 * abs(x)), (x + R.uniform(-.004, .004), 1.494 - .15 * abs(x))) for x in np.linspace(-.062, .062, 9)], .0028, .0026); sacking(c, 21, dirt=.25 + .3 * np.exp(-((Z - 1.50) / .04) ** 2) * (Y > 0)); [sinew(c, *q, tone=srgb('6d5737')) for q in s1]; ink(c, mouth, '120c08', 3); ink(c, beard, '8f8b82', 4); ink(c, np.maximum(face, sew), '17120f', 5)
def draw_limb(seed, foot):
    def draw(c, P): Z = P[..., 2]; sh, px = c.shape, c.px; v = c.y / c.high; c.height += .008 * folds(sh, .045 / px, seed, 70, 1.) * (.4 + .6 * smooth(.3, .0, v)) + .006 * folds(sh, .035 / px, seed + 2, 12, 1.1) * np.exp(-((v - .45) / .15) ** 2) + .005 * noise(sh, .07 / px, seed + 4); s1 = [stitches(c, .010, .019, .012, .0020, seed=seed), stitches(c, c.wide - .010, .019, .012, .0020, seed=seed + 1)]; inside, whip = patch(c, c.wide * (.62 if foot else .38), c.high * (.45 if foot else .55), .085, .075, -11, seed + 6, None); sacking(c, seed, dirt=(1.0 * smooth(.20, .02, Z) if foot else .75 * smooth(.88, .74, Z)) + .1); c.colour[:] = mix(c.colour, c.colour * srgb('b3a48c') * 1.25, inside * .6); ink(c, whip, '33261b', seed); [sinew(c, *q, tone=srgb('6d5737')) for q in s1]
    return draw
def P_(name, shape, high, wide, draw, rows, cols): return Plate(name, shape, high, wide, draw, rows, cols, ALONG, (0, 0, 0), ())
SACK = [P_('body', BODY_, .92, 1.12, draw_body, 72, 72), P_('head', HEAD, .36, .66, draw_head, 48, 56)] + [P_(f'arm{k}', arm(k), .72, .42, draw_limb(50 + 9 * k, False), 44, 30) for k in (-1, 1)] + [P_(f'leg{k}', leg(k), .76, .58, draw_limb(80 + 9 * k, True), 44, 34) for k in (-1, 1)]

def charts():
    k = {p.name: p.chart(PX, 300 + 37 * i) for i, p in enumerate(SACK)}
    for n, h, w, d in (('wood', 1.0, .24, lambda c: wood(c, 7)), ('wood2', 1.0, .24, lambda c: wood(c, 77, '75624a')), ('rope', .30, .03, rope), ('straw', .24, .012, strawed)): c = Chart(h, w, PX, 900 + len(k)); d(c); k[n] = c
    return packed(2048, k), k
def beam(q, a, c, p0, p1, w, d, up, seed=0):
    """A sawn post, its edges broken, its ends rough, a little crooked."""
    p0, p1, up = (np.array(v, float) for v in (p0, p1, up)); L = np.linalg.norm(p1 - p0); t = (p1 - p0) / L; up = up - t * up.dot(t); up /= np.linalg.norm(up); x = np.cross(t, up); n = max(int(L / .06), 6); r = np.random.default_rng(seed); e = .007; o = [(-w + e, -d), (w - e, -d), (w, -d + e), (w, d - e), (w - e, d), (-w + e, d), (-w, d - e), (-w, -d + e), (-w + e, -d)]; U = np.r_[0, np.cumsum([math.dist(o[i], o[i + 1]) for i in range(8)])]; U /= U[-1]; T = np.linspace(0, 1, n + 1); bend = np.c_[T, .006 * S_(T * 5 + seed), .005 * C_(T * 4 + seed)]; G = np.stack([[p0 + t * L * T[i] + x * (u * (1 + r.normal(0, .015)) + bend[i, 1]) + up * (v * (1 + r.normal(0, .015)) + bend[i, 2]) for u, v in o] for i in range(n + 1)]); G[:, -1] = G[:, 0]
    f = ((G - G.mean(1, keepdims=True)) * grid_normals(G)).sum() < 0; V = np.abs((T * L / c.high + seed * .37 + 1) % 2 - 1); i = np.arange((n + 1) * 9).reshape(n + 1, 9); A, B, C, D = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel(); q.add(G.reshape(-1, 3), np.c_[A, D, C, B] if f else np.c_[A, B, C, D], np.dstack(a.uv(c, np.tile(U, (n + 1, 1)), np.tile(V[:, None], (1, 9)))), {'all': 1.})
    for j, out in ((0, -t), (n, t)): ringp = G[j, :-1]; v = np.vstack([ringp, ringp.mean(0) + out * .002]); fl = [(m, (m + 1) % 8, 8) for m in range(8)]; nn = np.cross(v[1] - v[0], v[8] - v[0]); fl = fl if nn.dot(out) > 0 else [g[::-1] for g in fl]; q.add(v, fl, np.dstack(a.uv(c, np.r_[np.linspace(.3, .5, 8), .4], np.full(9, .02))), {'all': 1.})
def tuft(q, a, c, at, way, n, long, spread, seed):
    r = np.random.default_rng(seed); way = np.array(way, float) / np.linalg.norm(way)
    for _ in range(n):
        d = way + r.normal(0, spread, 3); d /= np.linalg.norm(d); l = long * r.uniform(.45, 1.1); p = np.array(at) + r.normal(0, .016, 3); s = r.normal(0, .12, 3); path = [p - d * .03, p + d * l * .33 + s * l * .10, p + d * l * .7 + s * l * .30 + [0, 0, -l * .05], p + d * l + s * l * .6 + [0, 0, -l * r.uniform(.05, .30)]]; q.tube(spline(path, 7)[0], np.linspace(1, .45, 7) * r.uniform(.0011, .0021), a, c, ALONG, 4, caps=False, flat=.55)
def wound(q, a, c, at, axis, r0, r1, turns, long, thick=.0065):
    """Rope wound round something."""
    axis = np.array(axis, float) / np.linalg.norm(axis); x = np.cross(axis, (.1, .3, 1)); x /= np.linalg.norm(x); y = np.cross(axis, x); g = np.linspace(0, turns * 2 * np.pi, int(turns * 26)); q.tube(np.array(at) + np.outer(np.linspace(-long / 2, long / 2, len(g)), axis) + (r0 * C_(g))[:, None] * x + (r1 * S_(g))[:, None] * y, thick, a, c, ALONG, 7)
def made():
    a, k = kept('dummy', charts, open(HERE + '/steel.py').read(), open(__file__).read().split('def beam')[0]); q = Piece('dummy', 'dummy')
    for p in SACK: p.centre = p.shape(np.array(.5), np.linspace(0, 1, 9)[:-1]).mean(0); p.cut(q, a, k[p.name])
    beam(q, a, k['wood'], (.0, -.215, -.02), (.0, -.075, 2.02), .036, .034, (0, 1, 0), 1); beam(q, a, k['wood2'], (-.37, -.075, 1.375), (.37, -.085, 1.335), .032, .026, (0, 1, 0), 2)
    for i, (p, e) in enumerate((((-.52, -.16, .036), (.10, -.235, .036)), ((-.05, -.24, .036), (.55, -.16, .036)), ((.0, -.14, .036), (.03, .62, .034)))): beam(q, a, k['wood2' if i % 2 else 'wood'], p, e, .034, .032, (0, 0, 1), 3 + i)
    wound(q, a, k['rope'], (0, -.095, 1.355), (.45, .1, 1), .062, .058, 4, .055); wound(q, a, k['rope'], (0, -.005, 1.428), (0, .1, 1), .088, .125, 2.6, .030, .0075); wound(q, a, k['rope'], (0, .036, 1.712), (0, 0, 1), .034, .032, 3, .022, .005)
    for k_ in (-1, 1): wound(q, a, k['rope'], (k_ * .215, -.035, 1.315), (1, 0, 0), .060, .070, 2.4, .03, .006)
    s = k['straw']; tuft(q, a, s, (0, .035, 1.735), (0, .05, 1), 150, .20, .42, 1); tuft(q, a, s, (.205, .150, .80), (.75, .55, -.10), 170, .30, .30, 2); tuft(q, a, s, (-.15, .02, 1.27), (-.6, -.1, .5), 45, .10, .40, 3); tuft(q, a, s, (.292, .085, .745), (.1, .2, -1), 40, .10, .30, 4); tuft(q, a, s, (-.12, .10, .035), (-.1, 1, .1), 40, .12, .40, 5); return q, a
if __name__ == '__main__':
    from stage import *
    clear(); q, a = made(); q.done(); print('triangles', sum(len(f) - 2 for f in q.f)); m = {'dummy': surface('dummy', a)}; o = put(q, q.v, m)
    if 'save' in sys.argv:
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); T = os.path.dirname(os.path.dirname(HERE)); g = f'{T}/runtime/assets/tactics/target_dummy.glb'; b = f'{T}/art/tactics/target_dummy.blend'; os.makedirs(os.path.dirname(g), exist_ok=True); os.makedirs(os.path.dirname(b), exist_ok=True); bpy.ops.export_scene.gltf(filepath=g, export_format='GLB', use_selection=True, export_yup=True, export_tangents=True, export_image_format='JPEG', export_image_quality=92); bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_as_mainfile(filepath=b, compress=True); print(os.path.getsize(g) // 1024, 'KB'); sys.exit()
    studio(samples=24); out = f'{HERE}/out/d_'
    for n, v in {'front': ((0, 0, 1.0), (0, 4.2, 1.6), 58, (650, 1050)), 'three': ((0, 0, 1.0), (2.6, 3.2, 1.8), 58, (650, 1050)), 'side': ((0, 0, 1.0), (4.2, .1, 1.5), 58, (650, 1050)), 'back': ((0, 0, 1.0), (-2.4, -3.3, 1.8), 58, (650, 1050)), 'face': ((0, .05, 1.45), (.75, 1.9, 1.6), 55, (1000, 1000))}.items(): shoot(out + n + '.jpg', *v)
    sheet(out, ['front', 'three', 'side', 'back'])
