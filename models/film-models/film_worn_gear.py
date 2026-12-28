"""What the wanderer wears: a hip holster with a heavy ten-millimetre pistol of our own drawing, and one plate for the left shoulder.

    blender -b -P film_worn_gear.py [-- look [front,close] [film_shoulder_pad]]

Holster: origin where the belt goes through its loop, the body behind it (+Y here, -Z in the game), the wearer's front at +X.
Pad: origin on top of the shoulder, the arm at +X, the wearer looking along -Y here (+Z in the game).
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
from surfaces import *

HOLSTER, PAD = 'film_hip_holster', 'film_shoulder_pad'
BELT = .078          # how high above the pouch's mouth the belt runs


def outline(points, n=90): return smooth_path([(a, 0, b) for a, b in points + points[:1]], n)[:-1][:, [0, 2]]


def inside(x, z, poly):
    """Distance to a closed outline, negative within."""
    d = np.full(len(x), 9., np.float32); odd = np.zeros(len(x), bool)
    for (ax, az), (bx, bz) in zip(poly, np.roll(poly, -1, 0)):
        ex, ez = bx - ax, bz - az; t = np.clip(((x - ax) * ex + (z - az) * ez) / (ex * ex + ez * ez + 1e-12), 0, 1); d = np.minimum(d, np.hypot(x - ax - t * ex, z - az - t * ez)); k = (az > z) != (bz > z); odd ^= k & (x < ax + (z - az) / np.where(np.abs(ez) < 1e-9, 1e-9, ez) * ex)
    return np.where(odd, -d, d)


# ------------------------------------------------------------------------------------------------ the pistol: muzzle down, sights to +X, grip to -X
def pistol():
    steel = metal('gun_steel', srgb('5b5d5e'), srgb('1f1c19'), .36, .6, .55); grips = wood('grip_wood', srgb('6e4426'), srgb('2c170b'), .6); low, high = [], []
    def add(shape, a, b, size, tris, mat): l, h = sculpt(shape, a, b, size, tris, mat, keep=True); low.append(l); high.append(h)
    def slide(p):
        x, y, z = p.T; d = block(p, (.004, 0, -.045), (.0175, .0142, .100), .003); d = np.maximum(d, (x + np.abs(y) * .9 - .0285) * .74); d = carve(d, np.maximum(np.maximum(np.abs(((z - .012) / .0062) % 1 - .5) * .0062 - .0013, .0128 - np.abs(y)), np.maximum(.012 - z, z - .046)), .0005); d = carve(d, block(p, (.004, -.0142, -.040), (.0085, .0022, .020), .002), .001)
        d = np.minimum(d, block(p, (.0215, 0, .045), (.0042, .0085, .0055), .001)); d = carve(d, block(p, (.0262, 0, .045), (.0030, .0016, .009), .0003), .0004); return np.minimum(d, limb(p, (.010, 0, .052), (.022, 0, .068), .0048, .0034) + .001)
    add(slide, (-.020, -.018, -.150), (.032, .018, .076), .00095, 420, steel)
    def frame(p):
        x, y, z = p.T; d = block(p, (-.019, 0, -.030), (.0075, .0115, .075), .002); d = blend(d, limb(p, (-.020, 0, .034), (-.026, 0, .056), .010, .006) + .003, .008)
        c = vec(-.047, 0, -.018); ring = np.abs(np.hypot((x - c[0]) * .95, z - c[2]) - .0150) - .0026; d = np.minimum(d, np.maximum(ring, np.abs(y) - .0032)); return np.minimum(d, np.maximum(np.abs(np.hypot(x + .036, z + .026) - .016) - .0024, np.maximum(np.abs(y) - .0036, np.maximum(.0 - (z + .022), x + .026))))
    add(frame, (-.075, -.015, -.110), (-.005, .015, .066), .00095, 330, steel)
    way = np.array([-.968, 0, .25]); side = np.array([.25, 0, .968])
    def grip(p):
        q = p - vec(-.024, 0, .026); a, b, y = q @ vec(*way), q @ vec(*side), p[:, 1]; swell = .0205 + .0022 * np.cos((a - .055) * 60) + .004 * step(.075, .1, a); d = np.maximum(np.abs(a - .047) - .052, np.sqrt((b / swell) ** 4 + (y / (.0148 + .0012 * np.sin(a * 55))) ** 4 + 1e-9) ** .5 * .0148 - .0148); check = np.maximum(np.abs(((a + b) / .0042) % 1 - .5), np.abs(((a - b) / .0042) % 1 - .5)); return d + .0006 * step(.40, .5, check) * (np.abs(y) > .008) * (np.abs(b) < .013) * (a > .016) * (a < .082)
    add(grip, (-.135, -.020, -.004), (-.010, .020, .078), .00085, 420, grips); [setattr(k, 'rest', k.v[:, [2, 1, 0]].copy()) for k in (low[-1], high[-1])]
    low.append(lathe([(.001, -.0010), (.0040, -.0008), (.0044, .0002), (.0030, .0010), (.001, .0010)], 9, steel).move((-.066, -.0152, .037), turned(x=90))); high.append(low[-1]); m = way * .101 + np.array([-.024, 0, .026]); base = rboxed((.0065, .0290, .0430), steel).move(m, turned(y=14.5)); low.append(base); high.append(base); return low, high


def rboxed(size, mat):
    x, y, z = np.array(size) / 2; e = min(size) * .22; v = [(sx * (x - (k != 0) * e), sy * (y - (k != 1) * e), sz * (z - (k != 2) * e)) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1) for k in range(3)]; import bmesh; b = bmesh.new(); [b.verts.new(p) for p in v]; bmesh.ops.convex_hull(b, input=b.verts); b.verts.ensure_lookup_table(); b.verts.index_update(); p = Part([tuple(w.co) for w in b.verts], [[w.index for w in f.verts] for f in b.faces], mat); b.free(); return p


# ------------------------------------------------------------------------------------------------ the leather
POUCH = outline([(-.071, .004), (-.050, .010), (-.020, .012), (.010, .014), (.031, .018), (.034, .0), (.0335, -.060), (.032, -.120), (.028, -.176), (.012, -.186), (-.014, -.184), (-.027, -.170), (-.034, -.120), (-.044, -.070), (-.066, -.044), (-.076, -.018)])


def leatherwork():
    hide = leather('holster', srgb('5c3a1e'), srgb('24140a'), srgb('87633c')); strap = leather('strap', srgb('4a2e1a'), srgb('1d1009'), srgb('7a5735')); brass = metal('brass', srgb('a8874c'), srgb('4a3a22'), .32, .7, .6); thread = plain('thread', (srgb('b59c6c'), srgb('6d5a3a')), .9); low, high = [], []
    def pouch(p):
        x, y, z = p.T; e = inside(x, z, POUCH); fat = .0035 + .0165 * step(.002, .021, -e) * (1 - .22 * step(-.10, -.18, z)); mould = .0028 * step(.004, -.004, np.maximum(np.abs(x - .004) - .017, z + 0)) + .0020 * step(.004, -.003, np.abs(np.hypot(x + .047, z + .018) - .019) - .003); mould = mould * step(-.0075, -.0130, e); y0 = np.where(y < 0, -y - mould, y * 1.02); d = -blend(-(y0 - fat) * .72, -e, .003)
        hollow = np.maximum(np.maximum(np.where(y < 0, -y, y * 1.02) - fat + .0036, e + .0160 - .030 * step(-.012, .010, z) * step(-.056, -.044, x) * step(.030, .024, x)), -.165 - z); d = np.maximum(d, -hollow * .72); wrinkle = .0007 * noise(p * vec(38, 38, 90), 4) + .0005 * noise(p * 130, 5); groove = .0009 * step(.0016, .0004, np.abs(e + .0052)) * (z < .003); return d + wrinkle + groove
    l, h = sculpt(pouch, (-.085, -.028, -.195), (.042, .022, .026), .0013, 940, hide, keep=True); sewn = [h]; low.append(l); high.append(sewn)
    # Stitches lie in the groove: only in the baked picture.
    e = POUCH; run = np.r_[0, np.cumsum(length(np.diff(np.r_[e, e[:1]], axis=0)))]; c = e.mean(0)
    for s in np.arange(0, run[-1], .0062):
        k = np.searchsorted(run, s, 'right') - 1; a, b = e[k % len(e)], e[(k + 1) % len(e)]; t = (b - a) / max(1e-9, np.linalg.norm(b - a)); n = np.array([-t[1], t[0]]); n = n if n @ (c - a) > 0 else -n; q = a + t * (s - run[k]) + n * .0052
        if q[1] < .0: sewn.append(tube([np.array([q[0] - t[0] * .0021, -.0043, q[1] - t[1] * .0021]), np.array([q[0], -.0054, q[1]]), np.array([q[0] + t[0] * .0021, -.0043, q[1] + t[1] * .0021])], .00075, 5, thread))
    def band(path, wide, thick, mat, n=16):
        """A strap: path is its middle, wide its breadth along X from one end to the other."""
        q = smooth_path(path, n); t = np.gradient(q, axis=0); t /= length(t)[:, None]; w = np.array([1., 0, 0]); r_ = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(wide)), wide); m = np.cross(t, w); m /= length(m)[:, None]; ring = [(-1, -1), (-.9, 1), (.9, 1), (1, -1)]; v = np.stack([q + (a * r_ / 2)[:, None] * w + (b * thick / 2) * m for a, b in ring], 1).reshape(-1, 3); f = grid_faces(n, 4, True).tolist() + [[3, 2, 1, 0], [4 * n - 4, 4 * n - 3, 4 * n - 2, 4 * n - 1]]
        if np.cross(v[f[0][1]] - v[f[0][0]], v[f[0][2]] - v[f[0][0]]) @ (v[[0, 1, 2, 3]].mean(0) - v[f[0]].mean(0)) > 0: f = [x[::-1] for x in f]
        rest = np.stack([np.tile([a * .5 for a, _ in ring], n) * np.repeat(r_, 4), np.tile([b * thick for _, b in ring], n), np.repeat(np.r_[0, np.cumsum(length(np.diff(q, axis=0)))], 4)], 1); p = Part(v, f, mat, rest); low.append(p); high.append(p); return p
    B = BELT; band([(.004, .0215, -.060), (.004, .0205, -.02), (.004, .0195, .02), (.004, .0190, B - .03), (.004, .0190, B), (.004, .0205, B + .029), (.004, .0245, B + .0325), (.004, .0295, B + .028), (.004, .0305, B), (.004, .0295, B - .032), (.004, .0255, B - .056), (.004, .0245, B - .090)], (.052, .050, .046, .046, .046, .050, .054), .0034, hide, 26)
    rivet = lambda at, turn, k=1.: (low.append(lathe([(.0052, -.0004), (.0050, .0008), (.0034, .0021), (.001, .0025)], 9, brass).move(at, turn, k)), high.append(low[-1]))
    for x in (-.010, .018): rivet((x, .0315, B - .070), turned(x=-90))
    # The strap over the hammer, with its stud.
    band([(.020, .0175, .022), (.021, .0150, .052), (.018, .0075, .0735), (.013, -.0035, .0755), (.004, -.0135, .064), (-.004, -.0185, .044), (-.008, -.0195, .020), (-.009, -.0215, .002), (-.010, -.0245, -.014)], (.0135, .0125, .0125, .0135, .017), .0024, strap, 24); rivet((-.009, -.0245, -.006), turned(x=90), 1.1)
    cord = tube(smooth_path([(-.002, -.004, -.183), (-.004, -.012, -.196), (-.001, -.010, -.225), (.006, -.006, -.262)], 9), .0016, 4, strap); low.append(cord); high.append(cord); cord = tube(smooth_path([(.002, .002, -.183), (.006, .004, -.200), (.012, .000, -.222), (.010, -.002, -.248)], 9), .0015, 4, strap); low.append(cord); high.append(cord); return low, high


# ------------------------------------------------------------------------------------------------ the plate for the shoulder
def pad():
    plate = metal('pad_steel', srgb('8d8c86'), srgb('4a3222'), .42, 2.2, .75); strap = leather('strap', srgb('4a2e1a'), srgb('1d1009'), srgb('7a5735')); felt = plain('felt', (srgb('4b3c2a'), srgb('2a2016')), .95, grain=300, relief=.001); brass = metal('brass', srgb('a8874c'), srgb('4a3a22'), .32, .7, .6); low, high = [], []
    A, C, D = .116, .098, .092
    def form(u, w, off=0., fine=False):
        """u runs from the neck (-1) to the arm (1), w from the front (-1) to the back (1)."""
        phi = np.radians(28 + 72 * u - 6 * u * w ** 2); psi = np.radians(74 * w * (1 - .16 * np.maximum(u, 0) ** 3 - .24 * np.maximum(-u, 0) ** 2)); flare = .012 * np.maximum(u - .72, 0) / .28; n = np.stack([np.sin(phi) * np.cos(psi), np.sin(psi), np.cos(phi) * np.cos(psi)], 1); p = n * np.array([A, C, D]) - np.array([0, 0, D]); p[:, 0] += flare
        d = .0036 * np.exp(-((u - .66) / .035) ** 2) + .0030 * np.exp(-((np.abs(w) - .80) / .05) ** 2) * (u < .6) + .0055 * np.exp(-(w / .075) ** 2) * step(-.75, -.6, u) * step(.58, .45, u) - .0036 * np.exp(-(((u - .15) / .16) ** 2 + ((w + .42) / .15) ** 2)) - .0026 * np.exp(-(((u + .3) / .12) ** 2 + ((w - .45) / .2) ** 2))
        if fine: d = d + .0006 * noise(p * 60, 3) - .0011 * np.clip(noise(p * 95, 6) - .45, 0, 1) - .0010 * np.exp(-((w - .55 * u - .2) / .008) ** 2) * (np.abs(u - .1) < .32) - .0008 * np.exp(-((w + .9 * u + .1) / .006) ** 2) * (np.abs(u + .1) < .2)
        return p + n * (d + off)[:, None]
    def skin(nu, nw, off, mat, fine, flip=False):
        u, w = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(-1, 1, nw), indexing='ij'); v = form(u.ravel(), w.ravel(), off, fine); f = grid_faces(nu, nw); out_ = np.cross(v[f[0, 1]] - v[f[0, 0]], v[f[0, 3]] - v[f[0, 0]]) @ (v[f[0, 0]] - np.array([0, 0, -D])); f = f[:, ::-1] if (out_ < 0) != flip else f; return Part(v, f, mat)
    low += [skin(29, 25, 0., plate, False), skin(9, 9, -.0042, felt, False, True)]; high += [skin(290, 250, 0., plate, True), low[1]]
    k = np.linspace(-1, 1, 15)[:-1]; o = np.ones(14); ring = form(np.r_[k, o, -k, -o], np.r_[-o, k, o, -k], -.0012); edge = tube(np.r_[ring, ring[:1]], .0031, 6, plate, caps=False); low.append(edge); high.append(edge)
    def rivet(u, w, k=1.): a = form(np.array([u]), np.array([w]))[0]; b = form(np.array([u]), np.array([w]), .01)[0]; n = b - a; n /= length(n); e = np.cross(n, (.3, .9, .2)); e /= length(e); q = lathe([(.0052, -.0008), (.0048, .0012), (.0030, .0024), (.001, .0028)], 9, brass).move(a, np.stack([e, np.cross(n, e), n], 1), k); low.append(q); high.append(q)
    for u, w in ((-.60, -.89), (-.28, -.88), (-.08, -.88), (-.60, .89), (-.28, .88), (-.08, .88), (.80, -.45), (.80, 0), (.80, .45)): rivet(u, w)
    # The strap goes from the front edge under the arm to the back edge.
    put = lambda w: form(np.array([-.18]), np.array([w]), -.0046)[0]; line = smooth_path([put(-.80), put(-.90), put(-1.0), put(-1.02) + (0, .002, -.014), (.000, -.082, -.118), (-.004, -.052, -.158), (-.006, 0, -.172), (-.004, .052, -.158), (.000, .082, -.118), put(1.02) + (0, -.002, -.014), put(1.0), put(.90), put(.80)], 34); t = np.gradient(line, axis=0); t /= length(t)[:, None]; w = np.array([1., 0, 0]); m = np.cross(t, w); m /= length(m)[:, None]; ring = [(-1, -1), (-.92, 1), (.92, 1), (1, -1)]; v = np.stack([line + x * .0155 * w + y * .0015 * m for x, y in ring], 1).reshape(-1, 3); f = grid_faces(34, 4, True); c = v[:4].mean(0); f = f[:, ::-1] if np.cross(v[f[0, 1]] - v[f[0, 0]], v[f[0, 2]] - v[f[0, 0]]) @ (v[f[0]].mean(0) - line[:2].mean(0)) < 0 else f; run = np.r_[0, np.cumsum(length(np.diff(line, axis=0)))]; band = Part(v, f, strap, np.stack([np.tile([x * .0155 for x, _ in ring], 34), np.tile([y * .0015 for _, y in ring], 34), np.repeat(run, 4)], 1)); low.append(band); high.append(band)
    i = 9; c, tt, mm = line[i], t[i], m[i]; mm = mm if mm[1] < 0 else -mm; q = lambda x, z, y=.0034: c + w * x + tt * z + mm * y; frame = tube([q(-.021, -.013), q(.021, -.013), q(.021, .013), q(-.021, .013), q(-.021, -.013)], .0021, 5, brass, caps=False); pin = tube([q(0, -.013), q(0, .001, .0050), q(0, .0135, .0048)], .0015, 5, brass); low += [frame, pin]; high += [frame, pin]; return low, high


VIEWS = {HOLSTER: {'front': ((-.03, 0, -.09), (-.03, -.95, -.02), 75, (1000, 1200)), 'three': ((-.03, 0, -.09), (-.60, -.70, .14), 75, (1000, 1200)), 'close': ((-.035, 0, -.045), (-.20, -.36, .10), 60, (1300, 1000)), 'back': ((-.02, 0, -.09), (.45, .75, .10), 70, (1000, 1200))},
         PAD: {'front': ((.03, 0, -.08), (.03, -.90, .05), 75, (1200, 1000)), 'three': ((.03, 0, -.08), (.62, -.62, .18), 75, (1200, 1000)), 'close': ((.045, -.02, -.035), (.26, -.32, .13), 60, (1300, 1000)), 'back': ((.02, 0, -.08), (-.45, .72, .05), 75, (1200, 1000))}}
LIGHTS = [('AREA', (-.7, -.9, .7), (0, 0, -.08), 14, (1, .92, .80), .35), ('AREA', (.9, -.4, .3), (0, 0, -.08), 7, (.72, .84, 1), .5), ('AREA', (.2, .9, .8), (0, 0, -.05), 12, (.9, .95, 1), .4)]
if not ARGS or ARGS[0] != 'look':
    count = lambda ps: sum(sum(len(f) - 2 for f in p.f) for p in ps); total = 0
    for name, made in ((HOLSTER, 'both'), (PAD, 'pad')):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if made == 'pad': lo, hi = pad()
        else:
            (lo, hi), (a, b) = leatherwork(), pistol(); print('leather', count(lo), 'pistol', count(a)); lo, hi = lo + a, hi + b
            for p in {id(p): p for p in lo + [k for h in hi for k in (h if isinstance(h, list) else [h])]}.values(): p.move((-.004, -.0245, -BELT))
        total += count(lo); short = name[5:]; hi = spread(lo, hi); o, h = together(short, lo), together('high', hi); unwrap(o, 62, .004); bake(o, short, 1024, [h], .0056, two_sided=True, apart=True); export(name, [o], 92)
    print('TOGETHER', total)
for name in VIEWS:
    if len(ARGS) < 3 or ARGS[2] == name: look(name, VIEWS[name], LIGHTS, samples=128, ground=None, only=ARGS[1].split(',') if len(ARGS) > 1 and ARGS[0] == 'look' and ARGS[1] != 'all' else None)
