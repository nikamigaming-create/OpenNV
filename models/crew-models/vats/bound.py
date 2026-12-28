"""Somebody bound from head to foot in strips of cloth, held by leather straps, with slings that meet in an iron ring over the head.

    blender -b -t 3 --python bound.py -- [draft]

Stands upright on 0 and looks to the front (-Y, +Z in the game). No face and no skin is seen anywhere. Bones let the body bend, sag and twist.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from soft import *                                                            # noqa: F403

DRAFT = 'draft' in sys.argv
bpy.ops.wm.read_factory_settings(use_empty=True)
WIDE, HIGH = (1024, 2048) if DRAFT else (2048, 4096)                          # pixels round the body and along it
AROUND, ALONG = (96, 260) if DRAFT else (144, 380)                            # points of the mesh
TOP, SOLE, RING = 1.655, .085, 2.02                                           # middle of the head, middle of the feet, height of the ring
DICE = np.random.default_rng(12)


def body(p):
    d = egg(p, V(0, .008, 1.665), V(.080, .100, .112))
    d = join(d, egg(p, V(0, -.030, 1.590), V(.055, .062, .060)), .03)
    d = join(d, cone(p, V(0, -.096, 1.668), V(0, -.108, 1.638), .010, .014), .02)
    d = join(d, cone(p, V(0, .012, 1.57), V(0, .010, 1.44), .053, .070), .05)
    d = join(d, cone(p, V(-.13, .008, 1.425), V(.13, .008, 1.425), .066, .066), .06)
    d = join(d, egg(p, V(0, .008, 1.27), V(.158, .118, .22)), .05)
    d = join(d, egg(p, V(0, .004, 1.06), V(.138, .102, .17)), .05)
    d = join(d, egg(p, V(0, .012, .92), V(.160, .118, .15)), .05)
    for s in (-1, 1):
        d = join(d, cone(p, V(s * .185, .010, 1.41), V(s * .200, .000, 1.14), .052, .041), .035)
        d = join(d, cone(p, V(s * .200, -.010, 1.135), V(-s * .055, -.150 - .012 * s, 1.265 + .02 * s), .042, .030), .025)
        d = join(d, egg(p, V(-s * .095, -.146 - .012 * s, 1.295 + .02 * s), V(.045, .026, .035)), .02)
        d = join(d, cone(p, V(s * .080, .005, .90), V(s * .062, -.012, .50), .086, .056), .05)
        d = join(d, egg(p, V(s * .060, -.030, .49), V(.045, .042, .055)), .03)
        d = join(d, cone(p, V(s * .058, .012, .47), V(s * .046, .022, .11), .058, .037), .045)
        d = join(d, cone(p, V(s * .044, .030, .052), V(s * .048, -.150, .040), .042, .032), .03)
    return d


def ways(t):
    """Where a row of the skin starts on the middle line and how steeply it looks up: over the skull, down the body, under the feet."""
    long = np.array([.17, TOP - SOLE, .20])
    v = t * long.sum()
    up = np.where(v < long[0], np.pi / 2 * (1 - v / long[0]), np.where(v < long[0] + long[1], 0, -np.pi / 2 * (v - long[0] - long[1]) / long[2]))
    z = np.where(v < long[0], TOP, np.where(v < long[0] + long[1], TOP - (v - long[0]), SOLE))
    return z, np.clip(up, -1.55, 1.55), v


def skin_of(rows, cols):
    """Points, outward directions and the course along the body, for a grid of rows and columns."""
    z, up, v = ways(np.linspace(0, 1, rows))
    a = 2 * np.pi * np.arange(cols) / cols
    way = np.stack([np.cos(up)[:, None] * np.sin(a)[None], -np.cos(up)[:, None] * np.cos(a)[None], np.repeat(np.sin(up)[:, None], cols, 1)], -1)
    start = np.zeros_like(way)
    start[..., 2] = z[:, None]
    start, flat, far = start.reshape(-1, 3), way.reshape(-1, 3), np.full(rows * cols, .42)
    for _ in range(60):
        far -= body(start + flat * far[:, None]) * .8
    return (start + flat * far[:, None]).reshape(rows, cols, 3), way, v


def blurred(h, across, along):
    """A soft copy; round the body it closes on itself."""
    n, m = h.shape
    big = np.concatenate([h[::-1], h, h[::-1]])
    fy, fx = np.fft.fftfreq(3 * n)[:, None], np.fft.rfftfreq(m)[None]
    return np.fft.irfft2(np.fft.rfft2(big) * np.exp(-2 * (np.pi * np.pi) * ((fx * across) ** 2 + (fy * along) ** 2)), s=big.shape)[n:2 * n]


SCALE = WIDE / 2048                                                           # sizes below are given for the large picture


def grain(across, along, seed):
    g = blurred(np.random.default_rng(seed).normal(size=(HIGH, WIDE)), max(across * SCALE, .7), max(along * SCALE, .7))
    return g / g.std()


_, _, V_ALONG = ways(np.linspace(0, 1, HIGH))
LONG = V_ALONG[-1]
turn = np.linspace(0, 2 * np.pi, WIDE, endpoint=False)[None]
line = V_ALONG[:, None]
level = lambda z: .17 + TOP - z                                               # how far from the crown a height of the body lies

# The strips: many that go round, some that cross the chest, the hips and the shins. Each lies on those before it.
strips = [(at, DICE.uniform(.008, .035), DICE.uniform(0, 6.28), DICE.uniform(.030, .052)) for at in np.arange(.02, LONG + .02, .036)]
DICE.shuffle(strips)
strips += [(level(z) + DICE.normal(0, .02), tilt, way + DICE.normal(0, .3), DICE.uniform(.030, .044)) for z, tilt, way in
           ((1.27, .20, 1.3), (1.22, .19, -1.5), (1.33, .12, 1.8), (.92, .14, 1.4), (.86, .15, -1.7), (1.02, .11, 1.1), (.52, .10, -1.2), (.36, .09, 1.5), (.24, .08, -1.4), (1.62, .06, .9), (1.60, .07, -2.2), (1.10, .10, -1.1))]
strips += [(at, DICE.uniform(.015, .055), DICE.uniform(0, 6.28), DICE.uniform(.026, .040)) for at in DICE.uniform(.10, LONG - .06, 16)]
height, tone, edge, slant = (np.zeros((HIGH, WIDE)) for _ in range(4))
fold_a, fold_b, fray = grain(70, 3.2, 1), grain(130, 6, 2), grain(9, 60, 3)
for n, (at, tilt, way, half) in enumerate(strips):
    middle = at + tilt * np.cos(turn - way) + .006 * np.sin(2 * turn + n)
    off = line - middle
    rim = half + .0012 * np.roll(fray, 97 * n, 1) + .004 * np.sin(3 * turn + 2 * n)
    inside = smooth(rim, rim - .0022, np.abs(off))
    if inside.max() == 0:
        continue
    shift = (31 * n) % HIGH
    creases = .0008 * np.roll(np.abs(fold_a), (shift, 211 * n), (0, 1)) + .0016 * np.roll(fold_b, (shift // 2, 97 * n), (0, 1))
    lies = blurred(height, 5 * SCALE, 5 * SCALE) + .0034 + creases * (.5 + .5 * smooth(half, half * .3, np.abs(off))) + .0010 * np.exp(-((rim - np.abs(off) - .003) / .002) ** 2)
    height = mix(height, lies, inside)
    tone = mix(tone, DICE.normal(0, 1.5) + .6 * off / half, inside)
    edge = np.maximum(edge * (1 - inside), np.exp(-((rim - np.abs(off)) / .0022) ** 2))
    slant = mix(slant, -tilt * np.sin(turn - way), inside)
height -= blurred(height, 260 * SCALE, 130 * SCALE)
print('STRIPS', len(strips), height.std())

# Straps press the cloth together, and it gathers above and below them.
STRAPS = [(1.335, .020, 1.2, .024), (1.155, .012, -2., .024), (.93, .016, .6, .026), (.60, .010, 2.2, .022), (.36, .010, -.8, .021), (.125, .006, .3, .019), (1.690, .012, 3.0, .021)]
for z, tilt, way, half in STRAPS:
    off = line - level(z) - tilt * np.cos(turn - way)
    under = np.exp(-(off / (half * 1.25)) ** 4)
    beside = np.exp(-((np.abs(off) - half * 2.0) / (half * 1.1)) ** 2)
    gathers = np.sin(turn * 46 + 2.2 * np.sin(turn * 7 + z * 9) + 3 * np.sin(turn * 3))
    height += -.0065 * under + beside * (.0022 + .0019 * gathers)

weave = np.sin((np.arange(WIDE)[None] + slant * 300) * 2 * np.pi / 5) * np.sin(np.arange(HIGH)[:, None] * 2 * np.pi / 5) * .00012
fine = height + weave + .00016 * grain(1.2, 1.2, 5)
hollow = np.clip((blurred(height, 16 * SCALE, 10 * SCALE) - height) / .0035, 0, 1)
dirt, spots, streak = grain(120, 90, 7), grain(28, 22, 8), grain(14, 260, 9)
c = mix(srgb('8f8a74'), srgb('b5ad93'), smooth(-1.6, 1.6, tone)[..., None])
c = mix(c, srgb('6d6a55'), (.75 * smooth(-.1, 1.8, dirt + .5 * spots))[..., None])
low_down = smooth(1.05, .0, LONG - .1 - line)
c = mix(c, srgb('4b4a30'), np.clip(.75 * low_down * smooth(-1.2, 1.2, streak + dirt), 0, 1)[..., None])
c = mix(c, srgb('3c3322'), (.75 * smooth(1.2, 2.3, spots + .7 * dirt))[..., None])
c = c * (1 - .68 * hollow)[..., None] * (1 - .16 * edge + .10 * smooth(.001, .006, height))[..., None] * (1 + .05 * grain(1, 1, 11))[..., None]
rough = np.clip(.93 - .30 * low_down * smooth(0, 1.5, streak), .3, 1)
orm = np.stack([1 - .75 * hollow, rough, np.zeros_like(rough)], -1)

# The mesh carries the large folds, the picture all the small ones.
points, out, _ = skin_of(ALONG, AROUND)
rows, cols = np.linspace(0, HIGH - 1, ALONG).round().astype(int), (np.arange(AROUND) * WIDE / AROUND).round().astype(int)
steep = np.linalg.norm(np.gradient(points, axis=0), axis=-1)
even = smooth(3.2, 1.5, steep / np.median(steep))                             # on the shoulders the strips lie flat
ease = blurred(even[np.ix_(np.arange(HIGH) * ALONG // HIGH, np.arange(WIDE) * AROUND // WIDE)], 12 * SCALE, 12 * SCALE)
height, fine = height * ease, (fine - height) + height * ease
coarse = blurred(height, WIDE / AROUND * .55, HIGH / ALONG * .55)
points = points + out * (.004 + coarse[np.ix_(rows, cols)])[..., None]
around_size = np.linalg.norm(np.roll(points, -1, 1) - points, axis=-1) * AROUND / WIDE
along_size = np.linalg.norm(np.gradient(points, axis=0), axis=-1) * ALONG / HIGH
pixel_rows, pixel_cols = (np.arange(HIGH) * ALONG // HIGH), (np.arange(WIDE) * AROUND // WIDE)
stretch = lambda a: np.maximum(a[np.ix_(pixel_rows, pixel_cols)], 1e-4)
rest = fine - coarse
slope_u, slope_v = np.gradient(rest, axis=1) / stretch(around_size), np.gradient(rest, axis=0) / stretch(along_size)
normal = np.stack([-slope_u, slope_v, np.ones_like(rest)], -1)
normal /= np.linalg.norm(normal, axis=-1, keepdims=True)


def picture(name, data, colour=False):
    im = bpy.data.images.new(name, data.shape[1], data.shape[0])
    if not colour:
        im.colorspace_settings.name = 'Non-Color'
    data = np.clip(data, 0, 1)
    if colour:
        data = np.where(data <= .0031308, data * 12.92, 1.055 * data ** (1 / 2.4) - .055)
    im.pixels.foreach_set(np.concatenate([data[::-1], np.ones((*data.shape[:2], 1))], -1).astype(np.float32).ravel())
    im.pack()
    return im


def painted(name, colour, orm_, normal_):
    look = bpy.data.materials.new(name)
    look.use_nodes = True
    pictures = {}
    for kind, data in (('colour', colour), ('orm', orm_), ('normal', normal_ * .5 + .5)):
        node = look.node_tree.nodes.new('ShaderNodeTexImage')
        node.image = picture(f'{name}_{kind}', data, kind == 'colour')
        pictures[kind] = node
    dress(look, pictures)
    return look


def sheet(name, grid, u, v, look, closed=True):
    """A woven surface of rows and columns with its picture; closed ones run round, and u then says where each column begins and the last one ends."""
    if closed:
        grid = np.concatenate([grid, grid[:, :1]], 1)
    n, m = grid.shape[:2]
    i = np.arange((n - 1) * m).reshape(n - 1, m)[:, :-1].ravel()
    faces = np.stack([i, i + m, i + m + 1, i + 1], 1)
    o = make(name, grid.reshape(-1, 3), faces)
    uv = np.stack(np.meshgrid(u, 1 - v), -1).reshape(-1, 2)
    o.data.uv_layers.new(name='UVMap').data.foreach_set('uv', uv[faces.ravel()].astype(np.float32).ravel())
    o.data.materials.append(look)
    return o


cloth = painted('bound_cloth', c, orm, normal)
wrap = sheet('wrapping', points, np.arange(AROUND + 1) / AROUND, np.linspace(0, 1, ALONG), cloth)

# Leather, with a seam along both edges.
lh, lw = 128, 1024
rng = np.random.default_rng(4)
lu, lv = np.meshgrid(np.arange(lw) / lw, np.arange(lh) / lh)


def speck(a, b):
    g = np.fft.irfft2(np.fft.rfft2(rng.normal(size=(lh, lw))) * np.exp(-20 * ((np.fft.rfftfreq(lw)[None] * a) ** 2 + (np.fft.fftfreq(lh)[:, None] * b) ** 2)), s=(lh, lw))
    return g / g.std()


border = np.minimum(lv, 1 - lv)
seam = np.exp(-((border - .13) / .022) ** 2)
stitch = seam * smooth(-.2, .3, np.sin(lu * 2 * np.pi * 60))
worn = np.clip(smooth(.09, .0, border + .02 * speck(3, 1)) + .5 * smooth(1., 2.4, speck(8, 2)), 0, 1)
leather = mix(srgb('3a2114'), srgb('55301b'), smooth(-1.5, 1.5, speck(14, 5))[..., None])
leather = mix(leather, srgb('8a6544'), (.6 * worn)[..., None])
leather = mix(leather, srgb('9a8a68'), (.75 * stitch)[..., None]) * (1 - .4 * (seam - stitch))[..., None]
relief = .0010 * smooth(0, .08, border) - .0009 * seam + .0011 * stitch + .00022 * speck(2, 2)
ln = np.stack([-np.gradient(relief, axis=1) / .001, np.gradient(relief, axis=0) / .00038, np.ones_like(relief)], -1)
ln /= np.linalg.norm(ln, axis=-1, keepdims=True)
strap_look = painted('bound_leather', leather, np.stack([1 - .3 * seam, np.clip(.55 + .2 * worn, 0, 1), 0 * worn], -1), ln)
steel_look = bpy.data.materials.new('bound_steel')
steel_look.use_nodes = True
q = steel_look.node_tree.nodes['Principled BSDF'].inputs
q['Base Color'].default_value, q['Metallic'].default_value, q['Roughness'].default_value = (.22, .21, .19, 1), 1, .42

things = [wrap]


def on_body(a, course):
    """The place on the cloth at a turn and a course, and the way out of it."""
    r, k = np.clip(course / LONG * (ALONG - 1), 0, ALONG - 1.001), (a / (2 * np.pi) % 1) * AROUND
    i, j = np.floor(r).astype(int), np.floor(k).astype(int)
    f, g = (r - i)[..., None], (k - j)[..., None]
    at = lambda grid: mix(mix(grid[i, j % AROUND], grid[i, (j + 1) % AROUND], g), mix(grid[i + 1, j % AROUND], grid[i + 1, (j + 1) % AROUND], g), f)
    return at(points), at(out)


PROFILE = [(-1, -.6), (-1, .55), (-.93, .95), (-.5, 1.05), (0, 1.1), (.5, 1.05), (.93, .95), (1, .55), (1, -.6)]
ACROSS = np.array([0, .01, .06, .28, .5, .72, .94, .99, 1])


def band(path, side, away, half, thick, repeat, closed):
    """A strap along a path: a flat strip with rounded edges and some thickness."""
    grid = np.stack([path + side * half * a + away * thick * b for a, b in PROFILE])
    things.append(sheet('strap', grid[::-1], np.linspace(0, repeat, len(path) + closed), ACROSS, strap_look, closed))


def tube(path, r, closed, sides=8):
    p = np.asarray(path, float)
    for _ in range(2):                                                        # rounder than it was drawn
        q = np.concatenate([p, p[:1]]) if closed else p
        p = np.stack([mix(q[:-1], q[1:], .25), mix(q[:-1], q[1:], .75)], 1).reshape(-1, 3)
    way = (np.roll(p, -1, 0) - np.roll(p, 1, 0)) if closed else np.gradient(p, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    u = np.cross(way, V(.31, .52, .79))
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    w = np.cross(way, u)
    a = 2 * np.pi * np.arange(sides) / sides
    grid = p[:, None] + r * (np.cos(a)[None, :, None] * u[:, None] - np.sin(a)[None, :, None] * w[:, None])
    if closed:
        grid = np.concatenate([grid, grid[:1]])
    things.append(sheet('iron', grid, np.arange(sides + 1) / sides, np.linspace(0, 1, len(grid)), steel_look))


def buckle(at, along, away, half):
    """A square iron frame with its pin, lying on a strap."""
    up = np.cross(away, along)
    frame = lambda x, y, z: at + along * x + up * y + away * z
    corners = [(half * .95 * sx, half * 1.35 * sy) for sx, sy in ((1, .8), (.8, 1), (-.8, 1), (-1, .8), (-1, -.8), (-.8, -1), (.8, -1), (1, -.8))]
    tube([frame(x, y, .0085) for x, y in corners], .0036, True)
    tube([frame(-half * .95, 0, .0095), frame(0, 0, .0125), frame(half * 1.1, 0, .0105)], .0026, False)


for n, (z, tilt, way, half) in enumerate(STRAPS):
    a = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    course = level(z) + tilt * np.cos(a - way)
    (above, _), (below, _), (path, away) = (on_body(a, course + shift) for shift in (-half * .8, half * .8, 0))
    far = lambda q: (q * away).sum(1, keepdims=True)
    path = path + away * (np.maximum(np.maximum(far(above), far(below)), far(path)) - far(path))
    wide = np.linalg.norm(path[:, :2], axis=1)
    for _ in range(400):                                                      # leather spans the hollows
        wide = np.maximum(wide, (np.roll(wide, 1) + np.roll(wide, -1)) / 2 * math.cos(2 * np.pi / 120) ** .9)
    path[:, :2] *= (wide / np.linalg.norm(path[:, :2], axis=1))[:, None]
    away = np.c_[path[:, :2], np.zeros(120)]
    side = np.tile(V(0, 0, 1), (120, 1))
    along = np.roll(path, -1, 0) - np.roll(path, 1, 0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    face = np.cross(along, side)
    face /= np.linalg.norm(face, axis=1, keepdims=True)
    face *= np.sign((face * away).sum(1, keepdims=True))
    path = path + face * .0035
    band(path, side, face, half, .0042, 2, True)
    if n != len(STRAPS) - 1:
        spot = (2 if n % 2 else -3) % 120
        buckle(path[spot], along[spot], face[spot], half)

# Slings from the strap round the arms, over the shoulders, to the ring.
for s in (-1, 1):
    for front in (-1, 1):
        lower, o0 = on_body(np.array([s * (.95 if front < 0 else np.pi - .95)]), np.array([level(1.34)]))
        shoulder, o1 = on_body(np.array([s * (1.30 if front < 0 else np.pi - 1.30)]), np.array([level(1.455)]))
        knots = np.array([lower[0] + o0[0] * .010, mix(lower[0], shoulder[0], .55) + (o0[0] + o1[0]) * .011, shoulder[0] + V(0, 0, .016) + o1[0] * .006, V(s * .110, front * .045, 1.70), V(s * .024, front * .010, RING - .035)])
        t = np.linspace(0, len(knots) - 1, 40)
        path = np.stack([np.interp(t, np.arange(len(knots)), knots[:, k]) for k in range(3)], 1)
        for _ in range(14):
            path[1:-1] = path[1:-1] * .5 + (path[:-2] + path[2:]) * .25
        along = np.gradient(path, axis=0)
        along /= np.linalg.norm(along, axis=1, keepdims=True)
        away = np.stack([s * np.ones(40), np.full(40, front * .55), .8 * smooth(1.6, 1.4, path[:, 2])], 1)
        away -= along * (away * along).sum(1, keepdims=True)
        away /= np.linalg.norm(away, axis=1, keepdims=True)
        half = mix(.017, .013, np.linspace(0, 1, 40))[:, None]
        side = np.cross(along, away)
        band(path, side, away, half, .0030, 1, False)
        band(path, -side, -away, half, .0028, 1, False)
b = np.linspace(0, 2 * np.pi, 20, endpoint=False)
tube(np.stack([.048 * np.cos(b), 0 * b, RING + .012 + .048 * np.sin(b)], 1), .0085, True, 10)


# Bones. The chest hangs in the slings; everything else hangs from the chest.
frame = bpy.data.objects.new('film_vat_bound_bones', bpy.data.armatures.new('film_vat_bound_bones'))
bpy.context.scene.collection.objects.link(frame)
JOINTS = (('chest', None, 1.20, 1.46), ('head', 'chest', 1.52, 1.78), ('belly', 'chest', 1.20, .97), ('hips', 'belly', .97, .86), ('thighs', 'hips', .86, .50), ('shins', 'thighs', .50, .11), ('feet', 'shins', .11, .0))
pick(frame)
bpy.ops.object.mode_set(mode='EDIT')
for name, parent, z0, z1 in JOINTS:
    bone = frame.data.edit_bones.new(name)
    bone.head, bone.tail = (0, .01, z0), (0, .01, z1)
    bone.parent = frame.data.edit_bones[parent] if parent else None
bpy.ops.object.mode_set(mode='OBJECT')
SOFT = {'head': (1.49, 1.59), 'belly': (1.29, 1.10), 'hips': (1.03, .90), 'thighs': (.93, .78), 'shins': (.56, .44), 'feet': (.15, .06)}


def shares(z):
    """How much each bone moves what lies at a height."""
    moved = {name: smooth(a, b, z) if a < b else smooth(-a, -b, -z) for name, (a, b) in SOFT.items()}
    w = {'head': moved['head'], 'chest': (1 - moved['head']) * (1 - moved['belly'])}
    chain = ['belly', 'hips', 'thighs', 'shins', 'feet']
    for name, after in zip(chain, chain[1:] + [None]):
        w[name] = moved[name] * (1 - moved[after] if after else 1)
    return w


for o in things:
    z = np.array([v.co.z for v in o.data.vertices])
    on_head = o is wrap or (z.min() > 1.60 and z.max() < 1.78)
    for name, w in shares(z if on_head else np.minimum(z, 1.48)).items():
        g = o.vertex_groups.new(name=name)
        for v in np.nonzero(w > .003)[0]:
            g.add([int(v)], float(w[v]), 'REPLACE')
pick(*things[1:], wrap)
bpy.ops.object.join()
figure = bpy.context.object
figure.name = figure.data.name = 'bound'
figure.parent = frame
figure.modifiers.new('bones', 'ARMATURE').object = frame
print('TRIANGLES', sum(len(f.vertices) - 2 for f in figure.data.polygons))
if not DRAFT:
    keep('film_vat_bound', [figure, frame])


def pose(**turns):
    """Degrees about the axes of the figure itself: forward, about the upright, to the side."""
    def set_():
        for bone in frame.pose.bones:
            from mathutils import Euler
            g = bone.bone.matrix_local.to_3x3()
            turned = Euler([math.radians(a) for a in turns.get(bone.name, (0, 0, 0))]).to_matrix()
            bone.rotation_mode = 'QUATERNION'
            bone.rotation_quaternion = (g.inverted() @ turned @ g).to_quaternion()
        bpy.context.view_layer.update()
    return set_


still = pose()
sagging = pose(head=(24, 6, 8), chest=(6, 0, 0), belly=(-4, 0, 3), thighs=(-14, 0, 0), shins=(26, 0, 0), feet=(20, 0, 0))
twisting = pose(head=(-14, 26, -10), belly=(-10, -14, 12), hips=(-8, -16, 8), thighs=(-26, -6, 4), shins=(48, 0, 0), feet=(24, 0, 0))
photograph('bound', [((.9, -3.4, 1.5), (0, 0, 1.0), 50, still), ((.25, -1.15, 1.6), (0, 0, 1.45), 50, still), ((2.4, 2.2, 1.6), (0, 0, 1.0), 50, still), ((1.8, -2.9, 1.5), (0, 0, 1.0), 50, sagging), ((1.8, -2.9, 1.5), (0, 0, 1.0), 50, twisting), ((0, -.62, 1.68), (0, 0, 1.62), 50, still)],
           [((-1.6, -1.6, 3.2), 90, (1, .93, .82), .4), ((1.6, 1.2, .3), 60, (.5, 1, .35), .8), ((1.2, -1.6, .2), 14, (.4, 1, .3), .8)], sky=.03)
