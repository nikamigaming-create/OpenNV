"""A car of our own for the advertisement: turned on a plate and written out as flat colours and directions, from which
reels.py draws the cartoon.   bash run.sh car_passes.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from setkit import *                                                          # noqa: E402,F403

FRAMES = 24
bpy.ops.wm.read_factory_settings(use_empty=True)
BITS = {}


def add(v, f, colour, smooth_=40):
    BITS.setdefault(colour, []).append((np.asarray(v, float), [tuple(int(i) for i in q) for q in f]))


def skin_(rings, colour, closed=True, caps=True):
    r = np.asarray(rings, float)
    n, m = r.shape[:2]
    f = [(i * m + k, i * m + (k + 1) % m, (i + 1) * m + (k + 1) % m, (i + 1) * m + k) for i in range(n - 1) for k in range(m if closed else m - 1)]
    if caps:
        f += [tuple(range(m))[::-1], tuple((n - 1) * m + k for k in range(m))]
    add(r.reshape(-1, 3), f, colour)


def smooth_table(xs, table, at):
    """A smooth curve through a table, for the outline of the body."""
    t = np.asarray(table, float)
    slope = np.gradient(t[:, 1], t[:, 0])
    i = np.clip(np.searchsorted(t[:, 0], at) - 1, 0, len(t) - 2)
    h = t[i + 1, 0] - t[i, 0]
    u = (at - t[i, 0]) / h
    return (2 * u ** 3 - 3 * u ** 2 + 1) * t[i, 1] + (u ** 3 - 2 * u ** 2 + u) * h * slope[i] + (-2 * u ** 3 + 3 * u ** 2) * t[i + 1, 1] + (u ** 3 - u ** 2) * h * slope[i + 1]


X = np.linspace(-2.75, 2.7, 90)                                               # nose at +x
top = smooth_table(None, [(-2.75, .70), (-2.6, .86), (-1.8, .93), (-1.1, .96), (.6, .95), (1.4, .94), (2.2, .86), (2.55, .74), (2.7, .60)], X)
half = smooth_table(None, [(-2.75, .78), (-2.55, .90), (-1.5, .95), (0, .93), (1.4, .95), (2.3, .90), (2.7, .74)], X)
low = np.full(len(X), .32)
wings = [(-1.62, .44), (1.55, .44)]
for wx, r in wings:
    low = np.maximum(low, .02 + np.sqrt(np.maximum(r * r - (X - wx) ** 2, 0)) + .30 * (np.abs(X - wx) < r))
fin = .34 * np.clip((-X - .7) / 2.0, 0, 1) ** 1.6
eyebrow = .05 * np.clip((X - 1.2) / 1.0, 0, 1)
body = []
for x, t, h, l, fi, e in zip(X, top, half, low, fin, eyebrow):
    side = [(-h * .86, l), (-h * .98, l + .05), (-h, .62), (-h * .99, t - .10), (-h * .97, t + fi + e - .01), (-h * .91, t + fi * 1.0 + e), (-h * .84, t + fi * .12), (-h * .5, t + .035)]
    body.append([(x, y, max(z, l)) for y, z in side] + [(x, -y, max(z, l)) for y, z in side[::-1]])
skin_(body, 'body')
sash_ = lambda x0, x1, z0, z1, out: [[(x, s * (np.interp(x, X, half) + out), z) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))] for s in (-1, 1)]
for s in (-1, 1):                                                             # a flash of cream along the flank, a chrome line above it
    xs = np.linspace(-2.6, 1.05, 40)
    h = np.interp(xs, X, half) + .008
    lo, hi = .53 + .10 * (xs + 2.6) / 3.65, .80 - .12 * ((xs + 2.6) / 3.65) ** 2
    q = np.r_[np.c_[xs, s * h, lo], np.c_[xs, s * h, hi]]
    n = len(xs)
    add(q, [((i, i + 1, n + i + 1, n + i) if s < 0 else (i + 1, i, n + i, n + i + 1)) for i in range(n - 1)], 'cream')
    for z in (lo, hi):
        skin_([[(x, s * (a + .012 + .012 * math.cos(k)), zz + .014 * math.sin(k)) for k in np.linspace(0, 2 * math.pi, 7)[:-1]] for x, a, zz in zip(xs, h, z)], 'chrome')
glass = [(-1.45, .74, .94), (-1.05, .66, 1.30), (-.75, .62, 1.38), (-.1, .61, 1.42), (.45, .62, 1.37), (.72, .65, 1.28), (1.22, .76, .95)]


def cabin(k, colour, grow=0., z_=0.):
    out = []
    for x, h, z in glass:
        out.append([(x, -h * k - .10 * (1.42 - z), .90), (x, -h - grow, z - .07), (x, -h * .80, z + z_), (x, h * .80, z + z_), (x, h + grow, z - .07), (x, h * k + .10 * (1.42 - z), .90)])
    return out


skin_(cabin(1.10, 'glass'), 'glass')
roof = []
for x, h, z in [(-1.02, .665, 1.315), (-.75, .635, 1.40), (-.1, .625, 1.44), (.45, .635, 1.39), (.66, .655, 1.315)]:
    roof.append([(x, -h, z - .10), (x, -h * .93, z - .015), (x, -h * .6, z + .025), (x, 0, z + .035), (x, h * .6, z + .025), (x, h * .93, z - .015), (x, h, z - .10)])
skin_(roof, 'cream')
for s in (-1, 1):
    for a, b in (((-.12, .63, 1.36), (-.12, .84, .93)), ((-1.0, .66, 1.28), (-1.42, .80, .93)), ((.68, .655, 1.28), (1.18, .80, .93))):
        a, b = np.array(a) * (1, s, 1), np.array(b) * (1, s, 1)
        t = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) * .024
        skin_([[p + (u, v, 0) for u, v in t] for p in (a, b)], 'chrome')


def disc(x, y, z, axis, rings, colour, n=40):
    """Rings of (radius, along the axis)."""
    out = []
    for r, d in rings:
        t = np.linspace(0, 2 * math.pi, n, endpoint=False)
        if axis == 'y':
            out.append(np.c_[x + r * np.cos(t), np.full(n, y + d), z + r * np.sin(t)])
        else:
            out.append(np.c_[np.full(n, x + d), y + r * np.cos(t), z + r * np.sin(t)])
    skin_(out, colour)


for wx, _ in wings:
    for s in (-1, 1):
        disc(wx, s * .80, .36, 'y', [(.30, -.11 * s), (.36, -.09 * s), (.36, .09 * s), (.30, .11 * s)], 'tyre')
        disc(wx, s * .80, .36, 'y', [(.27, .105 * s), (.27, .118 * s)], 'white')
        disc(wx, s * .80, .36, 'y', [(.18, .11 * s), (.17, .130 * s), (.06, .150 * s), (.01, .152 * s)], 'chrome')
for s in (-1, 1):                                                             # lamps in front, rockets behind
    for y in (.50, .72):
        disc(2.62 - (y - .5) * .5, s * y, .71, 'x', [(.105, -.2), (.105, .05), (.085, .07)], 'chrome')
        disc(2.62 - (y - .5) * .5, s * y, .71, 'x', [(.078, .068), (.05, .10), (.01, .11)], 'lamp')
    disc(-2.62, s * .83, 1.10, 'x', [(.10, .35), (.11, .0), (.09, -.08)], 'chrome')
    disc(-2.62, s * .83, 1.10, 'x', [(.075, -.06), (.05, -.17), (.005, -.28)], 'lamp_red')
grille = []
for i in range(5):
    z = .46 + i * .042
    skin_([[(2.70 - abs(y) ** 2 * .34 + .03 * math.cos(k), y, z + .012 * math.sin(k)) for k in np.linspace(0, 2 * math.pi, 7)[:-1]] for y in np.linspace(-.40, .40, 15)], 'chrome')
for x0, s in ((2.72, 1), (-2.76, -1)):                                        # bumpers
    skin_([[(x0 + s * (.10 - abs(y) ** 2.4 * .28) + .05 * math.cos(k), y, .36 + .06 * math.sin(k)) for k in np.linspace(0, 2 * math.pi, 11)[:-1]] for y in np.linspace(-.97, .97, 25)], 'chrome')
skin_([[(1.0 + 1.5 * t, y, .985 + .03 * math.sin(math.pi * t) - .09 * t * t) for y in (-.05, -.025, .025, .05)] + [(1.0 + 1.5 * t, 0, .95 - .09 * t * t)] for t in np.linspace(0, 1, 9)], 'chrome')

COLOURS_ = dict(body=(200, 70, 48), cream=(240, 228, 198), glass=(150, 200, 200), chrome=(196, 208, 204), tyre=(42, 38, 36), white=(248, 243, 230), lamp=(250, 232, 160), lamp_red=(226, 90, 40), plate=(224, 166, 58), rim=(120, 80, 30))
disc_n = 96
t = np.linspace(0, 2 * math.pi, disc_n, endpoint=False)
pivot = bpy.data.objects.new('pivot', None)
bpy.context.scene.collection.objects.link(pivot)
mats = {}


def object_(name, v, f, parent=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(np.asarray(v).tolist(), [], f)
    bm = bmesh.new() if 'bmesh' in globals() else __import__('bmesh').new()
    bm.from_mesh(mesh)
    __import__('bmesh').ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.shade_smooth()
    mesh.set_sharp_from_angle(angle=math.radians(38))
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(thing)
    thing.parent = parent
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    tree = m.node_tree
    out = next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL')
    glow, geo = tree.nodes.new('ShaderNodeEmission'), tree.nodes.new('ShaderNodeNewGeometry')
    half_ = tree.nodes.new('ShaderNodeVectorMath')
    half_.operation = 'MULTIPLY_ADD'
    half_.inputs[1].default_value, half_.inputs[2].default_value = (.5, .5, .5), (.5, .5, .5)
    tree.links.new(geo.outputs['Normal'], half_.inputs[0])
    tree.links.new(glow.outputs[0], out.inputs[0])
    mesh.materials.append(m)
    mats[name] = tree, glow, half_


for colour, bits in BITS.items():
    v, f, start = [], [], 0
    for a, b in bits:
        v.append(a)
        f += [tuple(i + start for i in q) for q in b]
        start += len(a)
    object_(colour, np.concatenate(v), f, pivot)
ring = lambda r, z: np.c_[r * np.cos(t), r * np.sin(t), np.full(disc_n, z)]
object_('plate', np.r_[ring(3.45, 0)], [tuple(range(disc_n))])
object_('rim', np.r_[ring(3.45, -.26), ring(3.45, -.0)], [(i, (i + 1) % disc_n, disc_n + (i + 1) % disc_n, disc_n + i) for i in range(disc_n)])
scene = bpy.context.scene
scene.world = bpy.data.worlds.new('w')
scene.render.film_transparent = True
eye = bpy.data.objects.new('eye', bpy.data.cameras.new('eye'))
scene.collection.objects.link(eye)
scene.camera = eye
eye.location = (0, -13.2, 3.35)
eye.rotation_euler = (Vector((0, 0, .66)) - Vector(eye.location)).to_track_quat('-Z', 'Y').to_euler()
eye.data.angle = math.radians(31)
scene.render.resolution_x, scene.render.resolution_y = 1024 * 3, 530 * 3
scene.render.engine, scene.cycles.device, scene.cycles.samples = 'CYCLES', graphics_card(), 1
scene.cycles.use_denoising, scene.cycles.pixel_filter_type, scene.cycles.max_bounces = False, 'BOX', 0
scene.cycles.filter_width, scene.render.dither_intensity = .01, 0.
scene.view_settings.view_transform = 'Raw'
scene.render.image_settings.file_format, scene.render.image_settings.color_mode, scene.render.image_settings.compression = 'PNG', 'RGBA', 20
os.makedirs(os.path.join(WORK, 'car'), exist_ok=True)
for k in range(FRAMES):
    pivot.rotation_euler = (0, 0, 2 * math.pi * k / FRAMES + math.radians(22))
    for kind in ('flat', 'way'):
        for name, (tree, glow, half_) in mats.items():
            if kind == 'way':
                tree.links.new(half_.outputs[0], glow.inputs[0])
            else:
                for q in list(glow.inputs[0].links):
                    tree.links.remove(q)
                glow.inputs[0].default_value = (*[c / 255 for c in COLOURS_[name]], 1)
        scene.render.filepath = os.path.join(WORK, 'car', f'{kind}-{k + 1}.png')
        bpy.ops.render.render(write_still=True)
print('CAR', flush=True)
