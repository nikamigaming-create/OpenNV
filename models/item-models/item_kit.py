"""Small things to be held in the hand: parts built in centimetres (Z up, front -Y), laid out on one picture, and painted dot by
dot from where each dot lies in space: how open it is, how near an edge, and what the part is made of. Nothing is taken from any picture.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(os.path.dirname(HERE), 'sea-models'))
import bmesh                                                                  # noqa: E402
import bpy                                                                    # noqa: E402
import numpy as np                                                            # noqa: E402
from mathutils import Matrix, Vector                                          # noqa: E402
from mathutils.bvhtree import BVHTree                                         # noqa: E402
from mathutils.geometry import delaunay_2d_cdt                                # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
PROPS = os.path.join(ROOT, 'runtime', 'assets', 'classic', 'props')
BLENDS = os.path.join(ROOT, 'art', 'classic', 'props')
WORK, PICTURES = os.path.join(HERE, 'work'), os.path.join(HERE, 'renders')
ARGUMENTS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
FINAL = 'final' in ARGUMENTS
for _d in (WORK, PICTURES):
    os.makedirs(_d, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
rgb = lambda text: np.array([int(text[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


def ramp(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------------------------------------------------------------
# Parts.
# ---------------------------------------------------------------------------------------------------------------------
PARTS = []
FRAME = [(np.zeros(3), np.eye(3))]
STRIP = [14.]                                                                 # the longest piece of a tube on the picture
BREAK = [1e9]                                                                 # and how far round it goes before it is cut
NODE = [None]                                                                 # parts that move or change get a name of their own
PIVOT = {}                                                                    # and turn about a point of their own
LOOSE = set()                                                                 # parts that move away: judged by themselves, so nothing behind them is lost
REST = {}                                                                     # how large a part stands there before its clip begins
CLIPS = {}                                                                    # clip: node: [(seconds, shift, turn in degrees, scale)]
UNIT = [1.]                                                                   # centimetres in one measure of the drawing: big things are drawn small
WEIGHT = [1.]                                                                 # how finely the next parts are drawn


class At:
    """Everything inside is built about a place of its own, with its own axes."""

    def __init__(self, origin=(0, 0, 0), turn=None, along=None, up=None):
        if along is not None:                                                 # local x along, local z up as far as it can
            x = np.asarray(along, float) / np.linalg.norm(along)
            z = np.asarray(up if up is not None else (0, 0, 1), float)
            z = z - x * (x @ z)
            z /= np.linalg.norm(z)
            turn = np.stack([x, np.cross(z, x), z], 1)
        self.o, self.r = np.asarray(origin, float), np.eye(3) if turn is None else np.asarray(turn, float)

    def __enter__(self):
        o, r = FRAME[-1]
        FRAME.append((o + r @ self.o, r @ self.r))

    def __exit__(self, *_):
        FRAME.pop()


def turned(x=0, y=0, z=0):
    return np.array(Matrix.Rotation(math.radians(z), 3, 'Z') @ Matrix.Rotation(math.radians(y), 3, 'Y') @ Matrix.Rotation(math.radians(x), 3, 'X'))


def upon(normal):
    """Axes whose z is the given way."""
    z = np.asarray(normal, float) / np.linalg.norm(normal)
    x = np.cross((0, 1., 0) if abs(z[1]) < .9 else (0, 0, 1.), z)
    x /= np.linalg.norm(x)
    return np.stack([x, np.cross(z, x), z], 1)


def put(points, faces, material, crease=35, own=None, chart=None, weight=None, seed=None):
    """Keeps a part. Own gives each point the part's own measures for its pattern; chart gives each face corner its place on a flat piece."""
    points = np.asarray(points, float).reshape(-1, 3)
    o, r = FRAME[-1]
    own = points if own is None else np.asarray(own, float).reshape(-1, 3)
    PARTS.append(dict(v=points @ r.T + o, f=[tuple(int(i) for i in q) for q in faces], m=material, crease=crease, own=own.copy(), chart=chart,
                      weight=weight or WEIGHT[0], node=NODE[0], seed=len(PARTS) * 7919 % 1009 / 1009 if seed is None else seed))


def outward(points, faces, middle):
    out = []
    for f in faces:
        c = points[list(f)]
        n = sum(np.cross(c[i] - c[0], c[i + 1] - c[0]) for i in range(1, len(f) - 1))
        out.append(tuple(f) if n @ (c.mean(0) - middle) >= 0 else tuple(f)[::-1])
    return out


def loft(rings, material, start=True, end=True, crease=35, around=True, weight=None, flip=False):
    """Rings of points joined into a skin; the pattern follows it: round in x, along in y."""
    rings = np.asarray(rings, float)
    n, m = rings.shape[:2]
    girth = np.linalg.norm(np.roll(rings, -1, 1) - rings, axis=2)
    wide = girth.mean(0)
    across = np.r_[0, np.cumsum(wide)]
    step = np.linalg.norm(np.diff(rings, axis=0), axis=2).mean(1)
    along = np.r_[0, np.cumsum(step)]
    # A seam runs down the skin, so the points on it stand twice.
    k = m + 1 if around else m
    points = np.concatenate([rings, rings[:, :1]], 1) if around else rings
    own = np.stack(np.broadcast_arrays(across[None, :k], along[:, None], 0.), -1)
    middles = rings.mean(1)
    faces, chart = [], []
    begun, shift = 0., 0.
    size = girth.sum(1) / max(1e-9, girth.sum(1).max())
    for i in range(n - 1):
        if along[i + 1] - begun > STRIP[0] and i:
            begun, shift = along[i], shift + across[-1] * 1.5 + 1
        ring = lambda j, c: ((across[c] - across[-1] / 2) * max(size[j], .15) + shift, along[j] - begun)
        for c in range(k - 1):
            a, b = i * k + c, i * k + c + 1
            faces.append((a, b, b + k, a + k))
            cut = int(across[c] / BREAK[0]) * 997.
            chart.append([(x, y + cut) for x, y in (ring(i, c), ring(i, c + 1), ring(i + 1, c + 1), ring(i + 1, c))])
    points = points.reshape(-1, 3)
    out = 0
    for j, f in enumerate(faces):
        c, i = points[list(f)], j // (k - 1)
        out += np.cross(c[2] - c[0], c[3] - c[1]) @ (c.mean(0) - (middles[i] + middles[i + 1]) / 2)
    turned_ = (out < 0) != flip
    if turned_:
        faces, chart = [f[::-1] for f in faces], [c[::-1] for c in chart]
    put(points, faces, material, crease, own.reshape(-1, 3), chart, weight)
    for wanted, i, inner in ((start, 0, 1), (end, -1, -2)):
        if wanted and girth[i].sum() > 1e-3:
            q = rings[i]
            f = tuple(range(m))                                               # it closes the skin, so it runs against the skin's edge, sunk or not
            put(q, [f if (i == -1) != turned_ else f[::-1]], material, crease, weight=weight)
            PARTS[-1]['seed'] = PARTS[-2 if not (wanted and i == -1 and start) else -3]['seed'] if len(PARTS) > 2 else 0


def round_(sides, turn=0.):
    a = turn + 2 * np.pi * np.arange(sides) / sides
    return np.stack([np.cos(a), np.sin(a)], 1)


def lathe(profile, material, sides=20, crease=35, start=True, end=True, weight=None):
    """Turned about the local z: pairs of radius and height."""
    c = round_(sides)
    loft([np.c_[c * max(r, .001), np.full(sides, z)] for r, z in profile], material, start, end, crease, weight=weight)


def curve(points, each=.5, closed=False):
    """A smooth line through the points."""
    p = np.asarray(points, float)
    n = len(p)
    get = (lambda i: p[i % n]) if closed else (lambda i: p[i] if 0 <= i < n else 2 * p[0] - p[1] if i < 0 else 2 * p[-1] - p[-2])
    out = []
    for i in range(n if closed else n - 1):
        a, b, c, d = (get(i + j) for j in (-1, 0, 1, 2))
        k = max(1, int(round(np.linalg.norm(c - b) / each)))
        t = (np.arange(k) / k)[:, None]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    out = np.concatenate(out)
    return out if closed else np.concatenate([out, p[-1:]])


def frames(points, closed=False, up=None):
    """Axes that travel along a line without twisting."""
    p = np.asarray(points, float)
    way = np.roll(p, -1, 0) - np.roll(p, 1, 0) if closed else np.gradient(p, axis=0)
    way /= np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)
    first = np.asarray(up, float) if up is not None else np.array([0, 0, 1.]) if abs(way[0, 2]) < .8 else np.array([1., 0, 0])
    side = []
    for w in way:
        first = first - w * (w @ first)
        first = first / np.linalg.norm(first)
        side.append(first)
    side = np.array(side)
    return way, side, np.cross(way, side)


def tube(points, radius, material, sides=8, closed=False, start=True, end=True, flat=1., up=None, crease=60, weight=None):
    """A bent rod; its thickness may change; flat squeezes it along its up."""
    p = np.asarray(points, float)
    r = np.broadcast_to(radius, (len(p),))
    way, a, b = frames(p, closed, up)
    c = round_(sides, math.pi / sides)
    rings = [p[i] + r[i] * (c[:, :1] * a[i] * flat + c[:, 1:] * b[i]) for i in range(len(p))]
    if closed:
        rings.append(rings[0])
    loft(rings, material, start and not closed, end and not closed, crease, weight=weight)


def strap(points, wide, thick, material, up, closed=False, weight=None, crease=50):
    """A band along a line, its flat side toward up."""
    p = np.asarray(points, float)
    way = np.roll(p, -1, 0) - np.roll(p, 1, 0) if closed else np.gradient(p, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    up = np.broadcast_to(np.asarray(up, float), p.shape)
    a = up - way * (way * up).sum(1, keepdims=True)
    a /= np.linalg.norm(a, axis=1, keepdims=True)
    b = np.cross(way, a)
    w, t = np.broadcast_to(wide, (len(p),)) / 2, thick / 2
    c = min(t * .8, w.min() * .3)
    shape = ((-1, 0, 0, -1), (-1, 0, 0, 1), (-1, 1, 1, 0), (1, -1, 1, 0), (1, 0, 0, 1), (1, 0, 0, -1), (1, -1, -1, 0), (-1, 1, -1, 0))
    rings = [[p[i] + b[i] * (s * w[i] + k * c) + a[i] * (z * t + e * (t - c) * (z == 0)) for s, k, z, e in shape] for i in range(len(p))]
    if closed:
        rings.append(rings[0])
    loft(rings, material, not closed, not closed, crease, weight=weight)


def block(centre, half, material, r=.15, steps=2, turn=None, crease=50, weight=None):
    """A box with rounded edges."""
    h = np.asarray(half, float)
    r = min(r, h.min() * .98)
    a = np.tan(np.radians(np.linspace(-45, 0, steps + 1)))
    line = np.r_[a, -a[::-1]]
    sign = np.r_[-np.ones(steps + 1), np.ones(steps + 1)]
    k = len(line)
    points, faces = [], []
    for axis in range(3):
        u, v = (axis + 1) % 3, (axis + 2) % 3
        for s in (-1, 1):
            base = len(points)
            for i in range(k):
                for j in range(k):
                    d, core = np.zeros(3), np.zeros(3)
                    d[axis], d[u], d[v] = s, line[i], line[j]
                    core[axis], core[u], core[v] = s, sign[i], sign[j]
                    points.append(core * (h - r) + r * d / np.linalg.norm(d))
            for i in range(k - 1):
                for j in range(k - 1):
                    q = (base + i * k + j, base + (i + 1) * k + j, base + (i + 1) * k + j + 1, base + i * k + j + 1)
                    faces.append(q if s > 0 else q[::-1])
    with At(centre, turn):
        put(points, faces, material, crease, weight=weight)


def inset(loop, d):
    """The outline drawn in by d; the loop runs counter-clockwise."""
    p = np.asarray(loop, float)
    a, b = p - np.roll(p, 1, 0), np.roll(p, -1, 0) - p
    a, b = (q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9) for q in (a, b))
    na, nb = np.stack([-a[:, 1], a[:, 0]], 1), np.stack([-b[:, 1], b[:, 0]], 1)
    m = na + nb
    return p + m * d / np.maximum((m * na).sum(1, keepdims=True), .3)


def ccw(loop):
    p = np.asarray(loop, float)
    q = np.roll(p, -1, 0)
    return p if (p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]).sum() > 0 else p[::-1]


def within(q, loops):
    inside = np.zeros(len(q), bool)
    for loop in loops:
        a, b = loop, np.roll(loop, -1, 0)
        cross = (a[:, 1] > q[:, None, 1]) != (b[:, 1] > q[:, None, 1])
        with np.errstate(divide='ignore', invalid='ignore'):
            x = a[:, 0] + (q[:, None, 1] - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
        inside ^= (cross & (q[:, None, 0] < x)).sum(1) % 2 == 1
    return inside


def lid(loops, z, material, up=1, crease=35, weight=None):
    """A flat piece with holes at a height."""
    pts, edges, k = np.concatenate(loops), [], 0
    for q in loops:
        edges += [(k + i, k + (i + 1) % len(q)) for i in range(len(q))]
        k += len(q)
    v, _, f, *_ = delaunay_2d_cdt([Vector(q) for q in pts], edges, [], 0, 1e-6)
    v = np.array([tuple(q) for q in v])
    f = np.array([q for q in f if len(q) == 3])
    f = f[within(v[f].mean(1), loops)]
    a, b, c = (v[f[:, i]] for i in range(3))
    turn = (b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]
    f = np.where((turn[:, None] > 0) == (up > 0), f, f[:, ::-1])
    put(np.c_[v, np.full(len(v), z)], f.tolist(), material, crease, weight=weight)


def slab(loops, low, high, material, chamfer=.05, crease=35, bottom=True, weight=None):
    """A plate cut to an outline (the first loop) with holes, its edges taken off; it lies in the local xy."""
    loops = [ccw(q) for q in loops]
    inner = [inset(q, chamfer if i == 0 else -chamfer) for i, q in enumerate(loops)]
    lid(inner, high, material, 1, crease, weight)
    first = PARTS[-1]['seed']
    if bottom:
        lid(inner, low, material, -1, crease, weight)
        PARTS[-1]['seed'] = first
    for i, (a, b) in enumerate(zip(loops, inner)):
        rows = [(b, low), (a, low + chamfer), (a, high - chamfer), (b, high)] if bottom else [(a, low), (a, high - chamfer), (b, high)]
        loft([np.c_[q, np.full(len(q), z)] for q, z in rows], material, False, False, crease, weight=weight, flip=i > 0)
        PARTS[-1]['seed'] = first


def rounded(w, h, r, steps=3, centre=(0, 0)):
    """The outline of a rectangle with round corners."""
    out = []
    for sx, sy, a in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for t in np.radians(a + np.linspace(0, 90, steps + 1)):
            out.append((centre[0] + sx * (w / 2 - r) + r * math.cos(t), centre[1] + sy * (h / 2 - r) + r * math.sin(t)))
    return np.array(out)


def ring_(r, sides=16, centre=(0, 0)):
    return round_(sides) * r + centre


def screw(at, way=(0, 0, 1), r=.28, high=.16, material='screw', sides=10, slot=None):
    """A screw head; its slot is painted."""
    turn = upon(way) @ turned(z=slot if slot is not None else (len(PARTS) * 47) % 180)
    with At(at, turn):
        lathe([(r, 0), (r, high * .55), (r * .8, high * .9), (.001, high)], material, sides, 40, False, False)
        PARTS[-1]['own'] = PARTS[-1]['v'] @ FRAME[-1][1] - FRAME[-1][0] @ FRAME[-1][1]


def nut(at, way=(0, 0, 1), r=.42, high=.3, material='steel_'):
    with At(at, upon(way)):
        lathe([(r, 0), (r, high * .8), (r * .86, high)], material, 6, 20, False, True)
        lathe([(r * .55, high), (r * .55, high * 1.5), (r * .4, high * 1.7)], material, 8, 30, False, True)


def solid(shape, low, high, step, triangles, material, weight=None, crease=180):
    """A sculpted part."""
    from nave_kit import sculpt
    held = bpy.context.scene.objects[:]
    v, f, *_ = sculpt(shape, low, high, step, triangles)
    for thing in [q for q in bpy.context.scene.objects if q not in held]:
        bpy.data.objects.remove(thing)
    put(v, f.tolist(), material, crease, weight=weight)


# ---------------------------------------------------------------------------------------------------------------------
# One mesh, one picture.
# ---------------------------------------------------------------------------------------------------------------------

def joined(clear):
    """All parts as one mesh with triangles; what is clear glass or glows keeps materials of its own and needs no picture."""
    pick = [p for p in PARTS if (p['m'] in CLEAR) == clear and p['f']]
    if not pick:
        return None
    nodes = list(dict.fromkeys(p['node'] for p in PARTS))
    mesh = bpy.data.meshes.new('joined')
    v, f, own, chart, start = [], [], [], [], 0
    for p in pick:
        v.append(p['v'])
        f += [tuple(i + start for i in q) for q in p['f']]
        start += len(p['v'])
    count = [len(p['f']) for p in pick]
    mesh.from_pydata(np.concatenate(v).tolist(), [], f)
    of = np.repeat(np.arange(len(pick)), count)
    mesh.attributes.new('part', 'INT', 'FACE').data.foreach_set('value', of.astype(np.int32))
    mesh.attributes.new('node', 'INT', 'FACE').data.foreach_set('value', np.array([nodes.index(p['node']) for p in pick], np.int32)[of])
    mesh.attributes.new('own', 'FLOAT_VECTOR', 'CORNER').data.foreach_set('vector', np.concatenate(
        [p['own'][np.concatenate([np.asarray(q) for q in p['f']])] for p in pick]).astype(np.float32).ravel())
    uv = mesh.uv_layers.new(name='UVMap')
    uv.data.foreach_set('uv', np.concatenate([np.concatenate([np.asarray(c, float).reshape(-1, 2) for c in p['chart']]) if p['chart'] else
                                              np.zeros((sum(map(len, p['f'])), 2)) for p in pick]).astype(np.float32).ravel())
    work = bmesh.new()
    work.from_mesh(mesh)
    part = work.faces.layers.int['part']
    lay = work.loops.layers.uv['UVMap']
    for group in range(len(pick)):                                            # the points of a part meet, those of different parts do not
        pass
    by = {}
    for vert in work.verts:
        if vert.link_faces:
            by.setdefault(vert.link_faces[0][part], []).append(vert)
    for g, verts in by.items():
        bmesh.ops.remove_doubles(work, verts=verts, dist=2e-4)
    loose = [q for q in work.verts if not q.link_faces]
    bmesh.ops.delete(work, geom=loose, context='VERTS')
    bmesh.ops.triangulate(work, faces=work.faces)
    thin = [q for q in work.faces if q.calc_area() < 1e-7]
    bmesh.ops.delete(work, geom=thin, context='FACES_ONLY')
    work.faces.sort(key=lambda q: q[part])                                    # see-through parts are drawn in the order they were made
    bend = np.radians([p['crease'] for p in pick])
    for e in work.edges:
        e.smooth = bool(len(e.link_faces) == 2 and e.calc_face_angle(0) < bend[e.link_faces[0][part]])
    for q in work.faces:
        q.smooth = True
    work.to_mesh(mesh)
    work.free()
    thing = bpy.data.objects.new('joined', mesh)
    bpy.context.collection.objects.link(thing)
    return thing, pick


CLEAR = {}                                                                    # materials without a picture: colour, alpha, roughness, metal, glow


def lay_out(thing, pick, size):
    """Gives every face its place on the picture, all at one scale."""
    mesh = thing.data
    bpy.context.view_layer.objects.active = thing
    thing.select_set(True)
    part = np.empty(len(mesh.polygons), np.int32)
    mesh.attributes['part'].data.foreach_get('value', part)
    todo = np.array([p['chart'] is None for p in pick])[part]
    mesh.polygons.foreach_set('select', todo)
    mesh.update()
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    if todo.any():
        bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=0.0, area_weight=.3, correct_aspect=False, scale_to_bounds=False)
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = np.empty(len(mesh.loops) * 2, np.float32)
    mesh.uv_layers['UVMap'].data.foreach_get('uv', uv)
    weight = np.repeat(np.array([p['weight'] for p in pick])[part], 3)
    mesh.uv_layers['UVMap'].data.foreach_set('uv', (uv.reshape(-1, 2) * weight[:, None]).astype(np.float32).ravel())
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(margin_method='FRACTION', margin=3.0 / size, rotate=True, rotate_method='ANY', shape_method='CONCAVE' if FINAL else 'CONVEX')
    bpy.ops.object.mode_set(mode='OBJECT')
    mesh.uv_layers['UVMap'].data.foreach_get('uv', uv)
    uv = np.clip(uv, 0, 1)
    mesh.uv_layers['UVMap'].data.foreach_set('uv', uv)
    return uv.reshape(-1, 3, 2).astype(float), part


def spread(images, mask):
    """Carries colours outwards from what is painted until the picture is full."""
    images = [np.where(mask[..., None], q, 0).astype(np.float32) for q in images]
    stack = np.concatenate(images, 2)
    full = mask.copy()
    for _ in range(4):                                                        # a narrow rim of the very same
        w = np.zeros(mask.shape, np.float32)
        s = np.zeros_like(stack)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            m = np.roll(full, (dy, dx), (0, 1))
            s += np.roll(stack, (dy, dx), (0, 1)) * m[..., None]
            w += m
        new = ~full & (w > 0)
        stack[new] = s[new] / w[new][:, None]
        full |= new
    levels = [(stack * full[..., None], full.astype(np.float32))]             # and the rest from ever coarser means
    while levels[-1][1].shape[0] > 2:
        s, w = levels[-1]
        add = lambda q: q[::2, ::2] + q[1::2, ::2] + q[::2, 1::2] + q[1::2, 1::2]
        s, w = add(s), add(w)
        k = np.maximum(w, 1e-6)
        levels.append((s / k[..., None] * np.minimum(w, 1)[..., None], np.minimum(w, 1)))
    out = levels[-1][0] / np.maximum(levels[-1][1], 1e-6)[..., None]
    for s, w in levels[-2::-1]:
        out = out.repeat(2, 0).repeat(2, 1)
        out = s + out * (1 - w[..., None])
    ends = np.cumsum([q.shape[2] for q in images])[:-1]
    return np.split(np.where(full[..., None], stack, out), ends, 2)


class Dots:
    """What is known of every dot of the picture that belongs to the thing."""

    def pick(self, mask):
        d = Dots()
        for k, q in self.__dict__.items():
            d.__dict__[k] = q[mask] if isinstance(q, np.ndarray) and len(q) == len(mask) else q
        return d

    def noise(self, size, seed=0, stretch=(1, 1, 1), own=False):
        """Soft lumps from -1 to 1."""
        from ruinkit import noise3
        p = (self.q if own else self.p) / np.asarray(stretch, float) + seed * 17.31
        return noise3(p, size).astype(np.float32)

    def fuzz(self, size, seed=0, steps=3, stretch=(1, 1, 1), own=False, rough=.55):
        """Lumps upon lumps, about -1 to 1."""
        out, much, total = 0, 1., 0
        for i in range(steps):
            out = out + self.noise(size / 2 ** i, seed + i * 3.7, stretch, own) * much
            total += much * .75
            much *= rough
        return out / total

    def scratches(self, size=3., seed=0, thin=.03, many=.5):
        """Fine straight cuts here and there, 0 to 1: each lies in a plane of its own."""
        out = np.zeros(len(self.p), np.float32)
        pick = np.random.default_rng(int(seed * 10) + 3)
        wide = max(size * thin * .22, .42 / getattr(self, 'dots', 20.))
        apart = size * .55
        chance = lambda *k: (np.sin(sum(q * w for q, w in zip(k, (12.9898, 78.233, 37.719)))) * 43758.5453) % 1
        for i in range(7):
            r, _ = np.linalg.qr(pick.normal(size=(3, 3)))
            q = self.p @ r + pick.uniform(0, 90, 3)
            row = np.floor(q[:, 1] / apart)
            off = np.abs(q[:, 1] / apart - row - .15 - .7 * chance(row, i)) * apart
            long = size * (.5 + 1.1 * chance(row, i + 7.))
            x = q[:, 0] / long + 9 * chance(row, i + 3.)
            cell = np.floor(x)
            bed = np.floor(q[:, 2] / (size * .8))
            there = chance(row, cell, bed + i) < many * .42
            t = x - cell
            deep = ramp(t, .04, .22) * ramp(t, .96, .55) * (.4 + .6 * chance(cell, row, i))
            out = np.maximum(out, ramp(off, wide * 1.6, wide * .4) * there * deep)
        return out * min(1., .35 + .65 * size * thin * .22 / wide)

    def lay(self, colour, share=1., rough=None, metal=None, high=None):
        s = np.broadcast_to(np.asarray(share, np.float32), (len(self.p),))
        c = np.asarray(colour, np.float32)
        self.c += (c - self.c) * s[:, None]
        if rough is not None:
            self.r += (rough - self.r) * s
        if metal is not None:
            self.k += (metal - self.k) * s
        if high is not None:
            self.h += high * s

    def shine(self, colour, share=1.):
        """Light of its own."""
        s = np.broadcast_to(np.asarray(share, np.float32), (len(self.p),))[:, None]
        self.g += (np.asarray(colour, np.float32) - self.g) * s

    def tone(self, much):
        self.c *= (1 + np.asarray(much, np.float32))[:, None]


def look_at_dots(uv, part, pick, mesh, size, rays, solid_v, solid_f, sight):
    """Finds for each dot where it lies, which way it looks and how open it is."""
    n = len(uv)
    ids = np.empty(n * 3, np.int32)
    mesh.polygons.foreach_get('vertices', ids)
    v = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get('co', v)
    v = v.reshape(-1, 3)[ids.reshape(-1, 3)]
    cn, own = np.empty(n * 9, np.float32), np.empty(n * 9, np.float32)
    mesh.corner_normals.foreach_get('vector', cn)
    mesh.attributes['own'].data.foreach_get('vector', own)
    cn, own = cn.reshape(-1, 3, 3), own.reshape(-1, 3, 3)
    which = np.full((size, size), -1, np.int32)
    bary = np.zeros((size, size, 3), np.float32)
    near = np.full((size, size), -9., np.float32)
    px = uv * size - .5
    for i in range(n):
        a, b, c = px[i]
        x0, x1 = max(0, int(min(a[0], b[0], c[0]) - .8)), min(size - 1, int(max(a[0], b[0], c[0]) + 1.8))
        y0, y1 = max(0, int(min(a[1], b[1], c[1]) - .8)), min(size - 1, int(max(a[1], b[1], c[1]) + 1.8))
        d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(d) < 1e-9:
            continue
        x, y = np.arange(x0, x1 + 1)[None], np.arange(y0, y1 + 1)[:, None]
        w1 = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / d
        w2 = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / d
        w0 = 1 - w1 - w2
        low = np.minimum(np.minimum(w0, w1), w2)
        longest = max(math.hypot(b[0] - a[0], b[1] - a[1]), math.hypot(c[0] - b[0], c[1] - b[1]), math.hypot(a[0] - c[0], a[1] - c[1]))
        slack = -.75 * longest / abs(d)                                       # up to three quarters of a dot outside
        old = near[y0:y1 + 1, x0:x1 + 1]
        take = (low > slack) & (np.minimum(low, 0) > old)
        old[take] = np.minimum(low, 0)[take]
        which[y0:y1 + 1, x0:x1 + 1][take] = i
        w = np.stack(np.broadcast_arrays(w0, w1, w2), -1)
        w = np.clip(w, 0, 1)
        bary[y0:y1 + 1, x0:x1 + 1][take] = (w / w.sum(-1, keepdims=True))[take]
    mask = which >= 0
    i, w = which[mask], bary[mask][..., None]
    d = Dots()
    d.p, d.q = (v[i] * w).sum(1), (own[i] * w).sum(1)
    d.n = (cn[i] * w).sum(1)
    d.n /= np.maximum(np.linalg.norm(d.n, axis=1, keepdims=True), 1e-9)
    d.part = part[i]
    d.seed = np.array([p['seed'] for p in pick], np.float32)[d.part]
    face_n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    face_n /= np.maximum(np.linalg.norm(face_n, axis=1, keepdims=True), 1e-9)
    # Rays, from every second dot each way: outwards for hollows, inwards for edges.
    grid = np.full((size, size), -1, np.int64)
    grid[mask] = np.arange(mask.sum())
    step = 2 if size <= 1024 else 4
    coarse = grid[::step, ::step]
    some = coarse[coarse >= 0]
    at, no, flat = d.p[some], d.n[some], face_n[i[some]]
    tree = BVHTree.FromPolygons(solid_v.tolist(), solid_f.tolist())
    chance = np.random.default_rng(1)
    k = np.arange(rays) + .5
    z, a = np.sqrt(1 - k / rays), np.pi * (1 + 5 ** .5) * k
    r = np.sqrt(1 - z * z)
    spin = chance.uniform(0, 6.283, len(some))
    up = np.where(np.abs(no[:, 2:]) < .9, [[0, 0, 1.]], [[1., 0, 0]])
    s1 = np.cross(no, up)
    s1 /= np.linalg.norm(s1, axis=1, keepdims=True)
    s2 = np.cross(no, s1)
    wide, fine, edge = (np.zeros(len(some), np.float32) for _ in range(3))
    far, close, rim = sight
    out_at = [Vector(q) for q in (at + flat * .02).tolist()]
    in_at = [Vector(q) for q in (at - flat * .02).tolist()]
    cast = tree.ray_cast
    for j in range(rays):
        ca, sa = r[j] * np.cos(a[j] + spin), r[j] * np.sin(a[j] + spin)
        way = s1 * ca[:, None] + s2 * sa[:, None] + no * z[j]
        for q, w_ in enumerate(way.tolist()):
            hit = cast(out_at[q], w_, far)[3]
            if hit is not None:
                wide[q] += (1 - hit / far) ** .5
                if hit < close:
                    fine[q] += 1 - hit / close
        if j % 2 == 0:
            way = way - 2 * no * z[j]
            back = (-no).tolist()
            for q, w_ in enumerate(way.tolist()):
                where, face_, _, hit = cast(in_at[q], w_, rim)
                if hit is not None and face_[0] * back[q][0] + face_[1] * back[q][1] + face_[2] * back[q][2] < .8:
                    edge[q] += 1 - hit / rim
    m = coarse >= 0
    maps = np.zeros((*coarse.shape, 3), np.float32)
    maps[m] = np.stack([1 - wide / rays, fine / rays, edge / ((rays + 1) // 2)], 1)
    side = 1 << int(math.ceil(math.log2(coarse.shape[0])))
    if side == coarse.shape[0]:
        maps, = spread([maps], m)
    total, count = maps.copy(), 1                                             # a light blur takes the grain away
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        ok = np.roll(m, (dy, dx), (0, 1))[..., None]
        total += np.where(ok, np.roll(maps, (dy, dx), (0, 1)), maps)
        count += 1
    maps = (total / count).repeat(step, 0).repeat(step, 1)[:size, :size]
    for _ in range(step - 1):
        maps = sum(np.roll(maps, q, (0, 1)) for q in ((0, 0), (0, 1), (0, -1), (1, 0), (-1, 0))) / 5
    d.open, d.deep, d.edge = (maps[mask][:, j] for j in range(3))
    d.edge = np.clip(d.edge * 2.6, 0, 1)
    d.deep = np.clip(d.deep * 2.2, 0, 1)
    d.scale = None
    count = len(d.p)
    d.g = np.zeros((count, 3), np.float32)
    d.c, d.r, d.k, d.h = np.full((count, 3), .5, np.float32), np.full(count, .6, np.float32), np.zeros(count, np.float32), np.zeros(count, np.float32)
    # How many dots a centimetre takes.
    a3 = np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1).sum()
    e1, e2 = px[:, 1] - px[:, 0], px[:, 2] - px[:, 0]
    a2 = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum()
    d.dots = math.sqrt(a2 / a3)
    print('LAID OUT', n, 'triangles,', round(a3 / 2), 'cm2,', round(d.dots, 1), 'dots a cm,', round(mask.mean() * 100), '% used', flush=True)
    return d, mask


def write(stem, image, quality):
    h, w = image.shape[:2]
    q = np.ones((h, w, 4), np.float32)
    q[..., :3] = np.clip(image, 0, 1)
    i = bpy.data.images.new(stem, w, h)
    i.pixels.foreach_set(q.ravel())
    i.file_format = 'JPEG'
    path = os.path.join(WORK, stem + '.jpg')
    i.save(filepath=path, quality=quality)
    bpy.data.images.remove(i)
    return path


GLOW = [2.]


def material_of(name, paths, glow=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True
    tree = m.node_tree
    surface = next(q for q in tree.nodes if q.type == 'BSDF_PRINCIPLED')
    new, link = tree.nodes.new, tree.links.new

    def image(path, plain):
        node = new('ShaderNodeTexImage')
        node.image = bpy.data.images.load(path)
        node.image.name = os.path.basename(path)[:-4]
        if plain:
            node.image.colorspace_settings.name = 'Non-Color'
        node.image.pack()
        return node
    link(image(paths[0], False).outputs['Color'], surface.inputs['Base Color'])
    turn = new('ShaderNodeNormalMap')
    link(image(paths[1], True).outputs['Color'], turn.inputs['Color'])
    link(turn.outputs[0], surface.inputs['Normal'])
    if glow:
        link(image(glow, False).outputs['Color'], surface.inputs['Emission Color'])
        surface.inputs['Emission Strength'].default_value = GLOW[0]
    split = new('ShaderNodeSeparateColor')
    link(image(paths[2], True).outputs['Color'], split.inputs[0])
    link(split.outputs['Green'], surface.inputs['Roughness'])
    link(split.outputs['Blue'], surface.inputs['Metallic'])
    group = bpy.data.node_groups.get('glTF Material Output')
    if group is None:
        group = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
        group.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
    out = new('ShaderNodeGroup')
    out.node_tree = group
    link(split.outputs['Red'], out.inputs['Occlusion'])
    return m


def clear_of(name):
    colour, alpha, rough, metal, glow = CLEAR[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True
    surface = next(q for q in m.node_tree.nodes if q.type == 'BSDF_PRINCIPLED')
    line = np.asarray(colour, float) ** 2.2
    surface.inputs['Base Color'].default_value = (*line, 1)
    surface.inputs['Alpha'].default_value = alpha
    surface.inputs['Roughness'].default_value, surface.inputs['Metallic'].default_value = rough, metal
    if alpha < 1:
        m.surface_render_method = 'BLENDED'
    if glow:
        surface.inputs['Emission Color'].default_value = (*line, 1)
        surface.inputs['Emission Strength'].default_value = glow
    return m


def bury():
    """Takes away what lies inside something else, and draws coarsely what hardly shows."""
    v, f, of, start = [], [], [], 0
    solid_ = [p for p in PARTS if p['m'] not in CLEAR]
    for i, p in enumerate(solid_):
        v.append(p['v'])
        for q in p['f']:
            f += [(q[0] + start, q[j] + start, q[j + 1] + start) for j in range(1, len(q) - 1)]
        start += len(p['v'])
    v = np.concatenate(v)
    tree = BVHTree.FromPolygons(v.tolist(), f)
    k = np.arange(40) + .5
    z, a = 1 - k / 40, np.pi * (1 + 5 ** .5) * k
    r = np.sqrt(1 - z * z)
    cone = np.stack([r * np.cos(a), r * np.sin(a), z], 1)
    gone = 0
    for p in solid_:
        kept, free, area = [], 0., 0.
        for j, q in enumerate(p['f']):
            c = p['v'][list(q)]
            n = sum(np.cross(c[i] - c[0], c[i + 1] - c[0]) for i in range(1, len(q) - 1))
            size = np.linalg.norm(n)
            if size < 1e-9:
                continue
            n /= size
            away, inside = 0, 0
            some = [(.90, .62, .78, .54)[i % 4] for i in range(len(q))]
            spots = [c.mean(0)] + ([c[i] * some[i] + c[(i + 1) % len(q)] * .04 + c.mean(0) * (.96 - some[i]) for i in range(0, len(q), max(1, len(q) // 6))] if size > .02 else [])
            if size > 2.:                                                     # a large face may be open anywhere on it
                pick, m = np.random.default_rng(j), len(q)
                share = pick.dirichlet(np.full(m, .45), int(min(90, 20 + size * 3)))
                spots += list(share @ c)
            ways = cone @ upon(n).T
            for s in spots:
                for w in ways[::1 if len(spots) == 1 else 3]:
                    hit, m, _, _ = tree.ray_cast(Vector(s + n * .012), Vector(w))
                    away += hit is None
                    inside += hit is not None and m.dot(Vector(w)) > 0
            total = len(spots) * len(ways[::1 if len(spots) == 1 else 3])
            if away == 0 and inside > .8 * total:
                gone += 1
                continue
            kept.append(j)
            free += size * away / total
            area += size
        p['f'] = [p['f'][j] for j in kept]
        if p['chart']:
            p['chart'] = [p['chart'][j] for j in kept]
        p['weight'] *= float(np.clip(.4 + 2.4 * free / max(area, 1e-9), .4, 1))
    print('BURIED', gone, [p['m'] for p in solid_ if not p['f']][:20], flush=True)


def keep_only(mesh, k):
    work = bmesh.new()
    work.from_mesh(mesh)
    kind = work.faces.layers.int['node']
    bmesh.ops.delete(work, geom=[f for f in work.faces if f[kind] != k], context='FACES')
    work.to_mesh(mesh)
    work.free()
    mesh.attributes.remove(mesh.attributes['node'])


def apart(obj, shift, clear, aside):
    """Gives every named part an object of its own, standing at its pivot."""
    names = list(dict.fromkeys(p['node'] for p in PARTS))
    kind = np.empty(len(obj.data.polygons), np.int32)
    obj.data.attributes['node'].data.foreach_get('value', kind)
    for k in sorted(set(kind.tolist())):
        if names[k] is None:
            continue
        piece = obj.copy()
        piece.data = obj.data.copy()
        bpy.context.collection.objects.link(piece)
        keep_only(piece.data, k)
        whole_ = bpy.data.objects.get(names[k])
        piece.name = piece.data.name = names[k] + ('_glass' if clear and whole_ else '')
        at = (np.asarray(PIVOT[names[k]], float) - shift) * .01 * UNIT[0] if names[k] in PIVOT else np.zeros(3)
        piece.data.transform(Matrix.Translation(Vector(-at - aside(names[k]) * .01 * UNIT[0])))
        piece.location = Vector(at)
        if clear and whole_:                                                  # its glass goes where it goes
            piece.parent, piece.location = whole_, (0, 0, 0)
    rest = names.index(None) if None in names else -1
    if (kind == rest).any():
        keep_only(obj.data, rest)
    else:
        bpy.data.objects.remove(obj)


def animate():
    """Every clip is a track of the same name on each thing that moves in it: the exporter makes one clip of them."""
    for clip, moves in CLIPS.items():
        for name, keys in moves.items():
            q = bpy.data.objects[name]
            q.rotation_mode, home = 'QUATERNION', q.location.copy()
            data = q.animation_data_create()
            data.action = bpy.data.actions.new(f'{clip}_{name}')
            for seconds, move, turn, size in keys:
                frame = seconds * 24
                q.location = home + Vector(move) * .01 * UNIT[0]
                q.rotation_quaternion = Matrix(turned(*turn).tolist()).to_quaternion()
                q.scale = (size,) * 3 if np.isscalar(size) else size
                for path in ('location', 'rotation_quaternion', 'scale'):
                    q.keyframe_insert(path, frame=frame)
            track = data.nla_tracks.new()
            track.name = clip
            strip = track.strips.new(clip, 0, data.action)
            strip.name = clip
            data.action = None
            track.mute = True
            size = REST.get(name, 1)
            q.location, q.rotation_quaternion, q.scale = home, (1, 0, 0, 0), (size,) * 3


def finish(title, stuffs, size=1024, sight=(6., .8, .35), strength=1., turn=None, quality=(88, 86, 82), lower=True, centre=True):
    """Joins, lays out, paints and exports. Stuffs: material name to a function that paints its dots."""
    everything = np.concatenate([p['v'] for p in PARTS])
    if turn is not None:                                                      # how it comes to lie
        for p in PARTS:
            p['v'] = p['v'] @ np.asarray(turn).T
        everything = np.concatenate([p['v'] for p in PARTS])
    low, high = everything.min(0), everything.max(0)
    shift = np.array([(low[0] + high[0]) / 2 if centre else 0, (low[1] + high[1]) / 2 if centre else 0, low[2] if lower else 0])
    names_, far = [None] + sorted(LOOSE), 12 * float((high - low).max())      # meanwhile each loose part stands far off
    aside = lambda name: np.array([far * names_.index(name) if name in LOOSE else 0., 0, 0])
    for p in PARTS:
        p['v'] = p['v'] - shift + aside(p['node'])
    bury()
    print('SIZE cm', ((high - low) * UNIT[0]).round(1), 'PARTS', len(PARTS), flush=True)
    thing, pick = joined(False)
    glass = joined(True)
    mesh = thing.data
    uv, part = lay_out(thing, pick, size)
    ids = np.empty(len(mesh.polygons) * 3, np.int32)
    mesh.polygons.foreach_get('vertices', ids)
    v = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get('co', v)
    d, mask = look_at_dots(uv, part, pick, mesh, size, 28 if FINAL else 10, v.reshape(-1, 3), ids.reshape(-1, 3), sight)
    d.p -= np.array([aside(p['node']) for p in pick], np.float32)[d.part]
    names = [p['m'] for p in pick]
    of = np.array([sorted(set(names)).index(q) for q in names])[d.part]
    for j, name in enumerate(sorted(set(names))):
        take = of == j
        if not take.any():
            continue
        some = d.pick(take)
        stuffs[name](some)
        for key in 'crkhg':
            d.__dict__[key][take] = some.__dict__[key]
    d.c *= (.45 + .55 * ramp(d.open, .02, .62))[:, None]                      # what no light reaches stays dark, in any light
    whole = lambda q: (lambda a: (a.__setitem__(mask, q if q.ndim > 1 else q[:, None]), a)[1])(np.zeros((size, size, 1 if q.ndim == 1 else q.shape[1]), np.float32))
    colour, height, orm = spread([whole(d.c), whole(d.h), whole(np.stack([np.clip(.25 + .75 * ramp(d.open, 0, .7), 0, 1), np.clip(d.r, .04, 1), np.clip(d.k, 0, 1)], 1))], mask)
    h = height[..., 0]
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * d.dots / 2 * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * d.dots / 2 * strength
    steep = np.sqrt(dx * dx + dy * dy)
    soft = np.minimum(1, 1.6 / np.maximum(steep, 1e-6))
    n = np.stack([-dx * soft, -dy * soft, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    paths = [write(f'{title}_colour', colour, quality[0]), write(f'{title}_normal', n * .5 + .5, quality[1]), write(f'{title}_orm', orm, quality[2])]
    glow = None
    if d.g.max() > .02:
        light, = spread([whole(d.g)], mask)
        glow = write(f'{title}_glow', light, 86)
        paths.append(glow)
    print('PICTURES', [round(os.path.getsize(q) / 1e6, 2) for q in paths], 'MB', flush=True)
    total = 0
    for obj, parts_ in [q for q in ((thing, pick), glass) if q]:
        m = obj.data
        kinds = [p['m'] for p in parts_]
        if obj is thing:
            m.materials.append(material_of(f'{title}_skin', paths, glow))
        else:
            used = sorted(set(kinds))
            for q in used:
                m.materials.append(clear_of(q))
            of_ = np.empty(len(m.polygons), np.int32)
            m.attributes['part'].data.foreach_get('value', of_)
            m.polygons.foreach_set('material_index', np.array([used.index(q) for q in kinds], np.int32)[of_])
        for q in ('part', 'own'):
            m.attributes.remove(m.attributes[q])
        m.transform(Matrix.Scale(.01 * UNIT[0], 4))
        obj.name = m.name = title if obj is thing else title + '_glass'
        total += len(m.polygons)
        apart(obj, shift, obj is not thing, aside)
    animate()
    count = {}
    for p in PARTS:
        count[p['m']] = count.get(p['m'], 0) + sum(len(q) - 2 for q in p['f'])
    print('TRIANGLES', total, sorted(((n, q) for q, n in count.items()), reverse=True)[:14], flush=True)
    if FINAL:
        bpy.context.preferences.filepaths.save_version = 0
        os.makedirs(BLENDS, exist_ok=True)
        blend_, glb = os.path.join(BLENDS, title + '.blend'), os.path.join(PROPS, title + '.glb')
        bpy.ops.wm.save_as_mainfile(filepath=blend_, compress=True)
        bpy.ops.export_scene.gltf(filepath=glb, export_yup=True, export_image_format='AUTO', export_animation_mode='NLA_TRACKS', export_force_sampling=True, export_frame_step=1)
        print('FILES', round(os.path.getsize(blend_) / 1e6, 2), 'MB blend', round(os.path.getsize(glb) / 1e6, 2), 'MB glb', flush=True)
    for q in paths:
        os.remove(q)


# ---------------------------------------------------------------------------------------------------------------------
# Pictures for judging.
# ---------------------------------------------------------------------------------------------------------------------

def photograph(title, views):
    """A view: eye and aim in centimetres (kit directions), angle, size. Light as in a workshop: a window, a lamp and the room."""
    if 'renders' not in ARGUMENTS:
        return
    rest = ARGUMENTS[ARGUMENTS.index('renders') + 1:]
    asked = [q for q in (rest[0].split(',') if rest else views) if q in views]
    if not asked:
        return
    scene = bpy.context.scene
    scene.render.engine, scene.eevee.taa_render_samples, scene.eevee.use_raytracing = 'BLENDER_EEVEE', 24, True
    scene.view_settings.view_transform, scene.view_settings.look = 'AgX', 'AgX - Medium High Contrast'
    scene.render.image_settings.file_format, scene.render.image_settings.quality = 'JPEG', 90
    scene.world = bpy.data.worlds.new('room')
    scene.world.use_nodes = True
    tree = scene.world.node_tree
    back = next(q for q in tree.nodes if q.type == 'BACKGROUND')
    where, split, ramp_ = tree.nodes.new('ShaderNodeTexCoord'), tree.nodes.new('ShaderNodeSeparateXYZ'), tree.nodes.new('ShaderNodeValToRGB')
    tree.links.new(where.outputs['Generated'], split.inputs[0])
    tree.links.new(split.outputs[2], ramp_.inputs[0])
    tree.links.new(ramp_.outputs[0], back.inputs[0])
    e = ramp_.color_ramp.elements
    e[0].color, e[1].color = (.16, .14, .12, 1), (.75, .82, .95, 1)
    e[0].position, e[1].position = .35, .85
    back.inputs[1].default_value = .55
    reach = max(np.abs(np.array(v[0], float) - np.array(v[1], float)).max() for v in views.values()) * .01 * UNIT[0]
    for at, watts, colour, wide in (((-.8, -.9, 1.3), 26, (1, .95, .87), .5), ((1.2, -.2, .7), 7, (.75, .85, 1), .6), ((.1, 1.3, .9), 16, (1, .92, .8), .4)):
        lamp = bpy.data.lights.new('lamp', 'AREA')
        k = max(reach / .5, .5)
        lamp.energy, lamp.color, lamp.size = watts * k * k, colour, wide * k
        thing = bpy.data.objects.new('lamp', lamp)
        thing.location = Vector(at) * k
        thing.rotation_euler = (-thing.location).to_track_quat('-Z', 'Y').to_euler()
        bpy.context.collection.objects.link(thing)
    mesh = bpy.data.meshes.new('ground')
    mesh.from_pydata([(-60, -60, 0), (60, -60, 0), (60, 60, 0), (-60, 60, 0)], [], [(0, 1, 2, 3)])
    ground = bpy.data.materials.new('ground')
    ground.use_nodes = True
    next(q for q in ground.node_tree.nodes if q.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.17, .165, .16, 1)
    mesh.materials.append(ground)
    floor = bpy.data.objects.new('ground', mesh)
    bpy.context.collection.objects.link(floor)
    bpy.context.view_layer.update()
    floor.location.z = min([0.] + [(o.matrix_world @ Vector(c)).z for o in bpy.data.objects if o.type == 'MESH' and o is not floor for c in o.bound_box])
    camera = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    camera.data.clip_start = .005
    for name in asked:
        eye, aim, angle, size = views[name]
        eye, aim = Vector(eye) * .01 * UNIT[0], Vector(aim) * .01 * UNIT[0]
        floor.hide_render = eye.z < floor.location.z
        camera.data.angle, camera.location = math.radians(angle), eye
        camera.rotation_euler = (aim - eye).to_track_quat('-Z', 'Y').to_euler()
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.filepath = os.path.join(PICTURES, f'{title}_{name}.jpg')
        bpy.ops.render.render(write_still=True)
        print('PICTURE', name, flush=True)
