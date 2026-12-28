"""What the hero carries out into the desert: a worn strap from the left shoulder to the right hip, and pouches on the belt.

    blender -b -P film_walk_gear.py [-- look]

Both are cut to the hero's own body, which fit.py measures. Strap: origin at the joint between the shoulder blades. Pouches: origin at the pelvis.
People look along +Y here, which is -Z in the game.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from desert_kit import *

STRAP, POUCHES = 'film_walk_strap', 'film_walk_pouches'
CHEST, PELVIS = np.array([.005, .030, 1.272]), np.array([0, -.004, .948])
SHOULDER, HIP = np.array([-.125, 0, 1.500]), np.array([.165, 0, 1.020])
BELT = 1.045


def hull(q):
    """The way a tight line takes round flat points."""
    q = q[np.lexsort((q[:, 1], q[:, 0]))]
    def half(points):
        out = []
        for p in points:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0: out.pop()
            out.append(p)
        return out[:-1]
    return np.array(half(q) + half(q[::-1]))


def slice_of(body, point, normal, u, w, keep):
    """Where a plane cuts the body, as a closed tight line in the plane's own directions u and w."""
    v, f = body['v'], body['f']; f = f[(body['arm'][f] < .5).all(1)]; d = (v - point) @ normal; cut = []
    for a, b in ((0, 1), (1, 2), (2, 0)):
        i, j = f[:, a], f[:, b]; k = d[i] * d[j] < 0; t = (d[i[k]] / (d[i[k]] - d[j[k]]))[:, None]; cut.append(v[i[k]] + (v[j[k]] - v[i[k]]) * t)
    q = np.concatenate(cut); q = q[keep(q)]; h = hull(np.stack([(q - point) @ u, (q - point) @ w], 1)); h = np.r_[h, h[:1]]; run = np.r_[0, np.cumsum(length(np.diff(h, axis=0)))]; at = np.linspace(0, run[-1], 181)[:-1]
    h = np.stack([np.interp(at, run, h[:, k]) for k in (0, 1)], 1)
    for _ in range(6): h = (np.roll(h, 1, 0) + h * 2 + np.roll(h, -1, 0)) / 4
    return h


def band(line, out, side, wide, thick, mat):
    """A closed strap: line is its middle, out points away from the body and side along its breadth."""
    ring = [(-1, 0), (-1, .7), (-.86, 1), (.86, 1), (1, .7), (1, 0)]; n = len(line); wide = np.broadcast_to(wide, n)
    v = np.stack([line + side * (a * wide / 2)[:, None] + out * b * thick for a, b in ring], 1).reshape(-1, 3); k = len(ring); f = []
    for i in range(n):
        j = (i + 1) % n; f += [[i * k + a, i * k + (a + 1) % k, j * k + (a + 1) % k, j * k + a] for a in range(k)]
    c = np.cross(v[f[2][1]] - v[f[2][0]], v[f[2][3]] - v[f[2][0]])
    if c @ out[0] < 0: f = [q[::-1] for q in f]
    run = np.r_[0, np.cumsum(length(np.diff(line, axis=0)))]; rest = np.stack([np.tile([a * .5 * wide[0] for a, _ in ring], n), np.tile([b * thick for _, b in ring], n), np.repeat(run, k)], 1); return Part(v, f, mat, rest)


def buckle(at, along, side, out, wide, brass):
    """A frame with its pin, lying on the strap."""
    q = lambda a, b, c=.007: at + along * a + side * b + out * c; h = wide / 2 + .007
    frame = tube(smooth_path([q(-.021, -h), q(.021, -h), q(.021, h), q(-.021, h), q(-.021, -h)], 40), .0032, 7, brass, caps=False); pin = tube(np.array([q(-.021, 0, .009), q(0, 0, .0115), q(.022, 0, .009)]), .0022, 6, brass); return [frame, pin]


def strap(body):
    hide, brass = leather('walk_strap', srgb('3d2c1b'), srgb('20130a'), srgb('6e5638')), metal('walk_brass', srgb('8d7a52'), srgb('3a2c1a'), .36, .9, .7)
    way = HIP - SHOULDER; way /= length(way); u, w = way, np.array([0, 1., 0]); n = np.cross(u, w); h = slice_of(body, SHOULDER, n, u, w, lambda q: np.ones(len(q), bool)); line = SHOULDER + h[:, :1] * u + h[:, 1:] * w; t = np.roll(line, -1, 0) - np.roll(line, 1, 0); t /= length(t)[:, None]; out = np.cross(t, n)
    if (out * (line - line.mean(0))).sum() < 0: out = -out
    out /= length(out)[:, None]; line = line + out * .003; low = [band(line, out, n, .046, .0042, hide)]
    # A second, narrower length goes over the first at the back, held by the buckle.
    behind = np.flatnonzero((line[:, 1] < -.03) & (line[:, 2] < 1.36) & (line[:, 2] > 1.10)); behind = behind[np.argsort(line[behind, 2])]; i = behind[len(behind) // 2]; low += buckle(line[i] + out[i] * .003, t[i], n, out[i], .046, brass)
    for k in np.linspace(.15, .85, 4): j = behind[int(k * (len(behind) - 1))]; low.append(lathe([(.0045, 0), (.0040, .0016), (.001, .0022)], 9, brass).move(line[j] + out[j] * .0040, np.stack([t[j], np.cross(out[j], t[j]), out[j]], 1)))
    [p.move(-CHEST) for p in low]; return low


def pouches(body):
    hide, dark, brass = leather('walk_pouch', srgb('35281a'), srgb('1c120a'), srgb('654f33')), leather('walk_flap', srgb('40301f'), srgb('22150b'), srgb('6e563a')), metal('walk_stud', srgb('8d7a52'), srgb('3a2c1a'), .36, .9, .7)
    h = slice_of(body, np.array([0, 0, BELT]), np.array([0, 0, 1.]), np.array([1., 0, 0]), np.array([0, 1., 0]), lambda q: np.abs(q[:, 0]) < .185); low, high = [], []
    for angle, wide, tall, deep in ((-28, .072, .100, .036), (-60, .058, .078, .030), (-152, .072, .100, .036), (-121, .058, .078, .030), (178, .085, .115, .045)):
        a = math.radians(angle); g = np.arctan2(h[:, 1], h[:, 0]); i = np.argmin(np.abs(np.angle(np.exp(1j * (g - a))))); p = np.array([*h[i], BELT]); o = np.array([math.cos(a) * .8, math.sin(a) * 1.25, 0]); o /= length(o); s = np.cross((0, 0, 1.), o); T = np.stack([s, o, np.array([0, 0, 1.])], 1)
        def bag(q, wide=wide, tall=tall, deep=deep):
            x, y, z = q.T; full = .5 + .5 * step(.35, -.45, z / tall); d = block(q, (0, .010 + deep / 2, -.020), (wide / 2 - .008, deep / 2 * .8, tall / 2 - .008), .006); return d - .006 * full * np.cos(np.clip(x / wide, -.5, .5) * math.pi) + .0012 * noise(q * 60, 3)
        def flap(q, wide=wide, tall=tall, deep=deep):
            x, y, z = q.T; top = tall / 2 - .020; low_ = -.022 + .010 * (x / wide * 2) ** 2; shell = block(q, (0, .010 + deep / 2, top / 2 - .008), (wide / 2 + .001, deep / 2 + .0055, top / 2 + .012), .009); return np.maximum(np.maximum(shell, -(shell + .0038)), np.maximum(low_ - z, -y + .004)) + .0006 * noise(q * 90, 5)
        reach = (wide / 2 + .02, deep + .035, tall / 2 + .035)
        for shape, mat, tris in ((bag, hide, 420), (flap, dark, 520)):
            l, f = sculpt(shape, (-reach[0], -.012, -reach[2]), (reach[0], reach[1], reach[2]), .0016, tris, mat, keep=True)
            for part in (l, f): part.move(p - PELVIS, T)
            low.append(l); high.append(f)
        stud = lathe([(.0060, 0), (.0056, .0018), (.0030, .0034), (.001, .0036)], 10, brass).move(p - PELVIS + T @ np.array([0, .010 + deep + .0062, -.012]), T @ turned(x=-90)); low.append(stud); high.append(stud)
    return low, high


if not ARGS or ARGS[0] != 'look':
    body = np.load(os.path.join(HERE, 'body.npz')); bpy.ops.wm.read_factory_settings(use_empty=True)
    o = together(STRAP, strap(body)); unwrap(o, 62, .004); bake(o, 'walk_strap', 1024, two_sided=True); export(STRAP, [o], 90)
    bpy.ops.wm.read_factory_settings(use_empty=True); low, high = pouches(body); high = spread(low, high); o, fine = together(POUCHES, low), together('high', high); unwrap(o, 62, .004); bake(o, 'walk_pouches', 1024, [fine], .005, two_sided=True, apart=True); gather(o); export(POUCHES, [o], 90)

# ------------------------------------------------------------------------------------------------ all of it on the owned body, to look at only
sys.path.insert(0, os.path.join(ROOT, 'local', 'people-models')); import stage
stage.REF = os.path.join(HERE, 'ref'); stage.clear(); stage.studio((1100, 1300)); p = stage.Person('man', bare=False); p.show('p_mtidle', hide=('PipBoyOn', 'MeatCapBody', 'MeatCapLimbs', 'meatneck', 'meathead'))
import mathutils
def wear(name, at, turn=0, size=1., tip=(0, 0)):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(MODELS, name + '.glb'))
    for o in set(bpy.data.objects) - before: o.matrix_world = mathutils.Matrix.Translation(at) @ mathutils.Euler((math.radians(tip[0]), math.radians(tip[1]), math.radians(turn))).to_matrix().to_4x4() @ mathutils.Matrix.Scale(size, 4) @ o.matrix_world
wear(STRAP, CHEST); wear(POUCHES, PELVIS)
wear('film_shoulder_pad', (-.170, .005, 1.500), 180, 1.42, (0, 14)); wear('film_hip_holster', (.185, -.014, 1.008), 90)
for name, eye in (('back', (0, -3, 1.45)), ('left', (-2.4, -1.9, 1.6)), ('right', (2.4, -1.9, 1.5)), ('front', (0, 3, 1.4))): stage.shoot(os.path.join(PICTURES, f'walk_gear_{name}.jpg'), (0, 0, 1.18), eye, 75, (900, 1100))
