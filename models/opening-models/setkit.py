"""What the sets of the opening films are made with. On top of the colleagues' steel, nave and ruin kits (copied beside
this file) it adds: parts that carry their own place on a picture, wood whose grain follows each piece, outlines cut
along a field, walls of single bricks, boards, broken pieces that are let fall until they lie still, and painted pictures.

Metres, Z up, the front looks along -Y, which the export turns into +Z.
"""
from steel_kit import *                                                       # noqa: F403
import steel_kit
import nave_kit
import ruinkit

NODES = nave_kit.NODES
WORK = os.path.join(HERE, 'work')
os.makedirs(WORK, exist_ok=True)
os.makedirs(PICTURES, exist_ok=True)
GRAINED = {name for name, q in FINISHES.items() if q.get('Grain')}
PAINTED = {}                                                                  # pictures by the name of their surface
PLAIN = {'screen': ((.02, .022, .024), .12, 0., 1.), 'glass_pane': ((.32, .36, .34), .06, 0., .22)}                                                                  # surfaces of one colour: colour, roughness, metal, opacity
LARGE = [1.]                                                                  # the game lays its patterns out 2.2 times larger on big things


import hashlib
import time

START = time.time()


def clock(what):
    print(f'{time.time() - START:6.1f} s  {what}', flush=True)


def dice(seed):
    return np.random.default_rng(seed)


# ---------------------------------------------------------------------------------------------------------------------
# Numbers over a plane or through space.
# ---------------------------------------------------------------------------------------------------------------------

def rough(p, size, octaves=4, seed=0., gain=.55):
    """Natural unevenness between about -1 and 1 for points of two or three coordinates."""
    p = np.asarray(p, float)
    if p.shape[-1] == 2:
        p = np.concatenate([p, np.zeros((*p.shape[:-1], 1))], -1)
    total, weight, out = 0., 1., 0.
    for k in range(octaves):
        out = out + ruinkit.noise3(p + seed * 3.71 + 7.3 * k, size / 2 ** k) * weight
        total += weight
        weight *= gain
    return out / total * 1.7


def ease(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------------------------------------------------------------
# Outlines cut along a field.
# ---------------------------------------------------------------------------------------------------------------------

def contours(field, x0, x1, y0, y1, each, least=.0):
    """The closed outlines of what is above nought in a field over a rectangle."""
    xs, ys = np.linspace(x0, x1, max(3, int(round((x1 - x0) / each)) + 1)), np.linspace(y0, y1, max(3, int(round((y1 - y0) / each)) + 1))
    grid = np.stack(np.meshgrid(xs, ys, indexing='ij'), -1)
    d = field(grid)
    e = 1e-4
    gx, gy = np.r_[x0 - e, xs, x1 + e], np.r_[y0 - e, ys, y1 + e]
    s = np.full((len(gx), len(gy)), -1e-3)
    s[1:-1, 1:-1] = np.where(np.abs(d) < 1e-5, 1e-5, d)
    big = np.zeros_like(s)                                                    # at the rim the cut follows the rectangle itself
    big[1:-1, 1:-1] = s[1:-1, 1:-1]
    links = {}
    n, m = s.shape

    def cross(i, j, k, l):
        a, b = s[i, j], s[k, l]
        t = a / (a - b)
        if min(i, k) == 0 or min(j, l) == 0 or max(i, k) == n - 1 or max(j, l) == m - 1:
            t = 0. if a > 0 else 1.
        return (gx[i] + (gx[k] - gx[i]) * t, gy[j] + (gy[l] - gy[j]) * t)
    inside = s > 0
    count = inside[:-1, :-1].astype(int) + inside[1:, :-1] + inside[1:, 1:] + inside[:-1, 1:]
    for i, j in zip(*np.nonzero((count > 0) & (count < 4))):
        ring = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
        go, come = [], []
        for k in range(4):
            a, b = ring[k], ring[(k + 1) % 4]
            if inside[a] and not inside[b]:
                go.append((a, b))
            if not inside[a] and inside[b]:
                come.append((a, b))
        if len(go) == 2 and s[i, j] + s[i + 1, j] + s[i + 1, j + 1] + s[i, j + 1] < 0:
            pairs = [(g, min(come, key=lambda c: (ring.index(g[0]) - ring.index(c[1])) % 4)) for g in go]
        elif len(go) == 2:
            pairs = [(g, max(come, key=lambda c: (ring.index(g[0]) - ring.index(c[1])) % 4)) for g in go]
        else:
            pairs = [(go[0], come[0])]
        for g, c in pairs:
            links[tuple(sorted(g))] = (tuple(sorted(c)), g, c)                 # walked with the inside on the left
    out = []
    while links:
        start = next(iter(links))
        key, loop = start, []
        while key in links:
            after, g, c = links.pop(key)
            loop.append(cross(*g[0], *g[1]))
            key = after
        loop = np.array(loop)
        keep_ = np.linalg.norm(loop - np.roll(loop, 1, 0), axis=1) > 1e-5
        loop = loop[keep_]
        if len(loop) > 2:
            area = .5 * np.sum(loop[:, 0] * np.roll(loop[:, 1], -1) - np.roll(loop[:, 0], -1) * loop[:, 1])
            if abs(area) > least:
                out.append(loop if area > 0 else loop)
    return out


def fewer(loop, far):
    """The same outline with only the corners it needs."""
    p = np.asarray(loop, float)
    if len(p) < 5:
        return p
    k = int(np.linalg.norm(p - p[0], axis=1).argmax())
    keep_ = np.zeros(len(p) + 1, bool)
    keep_[[0, k, len(p)]] = True
    q = np.concatenate([p, p[:1]])
    ask = [(0, k), (k, len(p))]
    while ask:
        a, b = ask.pop()
        if b - a < 2:
            continue
        way = q[b] - q[a]
        size = np.linalg.norm(way)
        r = q[a + 1:b] - q[a]
        d = np.abs(way[0] * r[:, 1] - way[1] * r[:, 0]) / size if size > 1e-9 else np.linalg.norm(r, axis=1)
        i = int(d.argmax())
        if d[i] > far:
            keep_[a + 1 + i] = True
            ask += [(a, a + 1 + i), (a + 1 + i, b)]
    return q[:-1][keep_[:-1]]


def spread_over(loops, spacing, seed=1, extra=None):
    """Triangles that fill an outline with holes, with corners inside as well so that shade can lie on it."""
    loops = [np.asarray(q, float) for q in loops]
    drawn, edges, start = np.concatenate(loops), [], 0
    for q in loops:
        edges += [(start + i, start + (i + 1) % len(q)) for i in range(len(q))]
        start += len(q)
    points = [drawn]
    if spacing:
        low, high = drawn.min(0), drawn.max(0)
        grid = np.stack(np.meshgrid(*(np.arange(low[i] + spacing / 2, high[i], spacing) for i in (0, 1)), indexing='ij'), -1).reshape(-1, 2)
        if len(grid):
            grid = grid + dice(seed).uniform(-.22, .22, grid.shape) * spacing
            grid = grid[even_odd(grid, loops)]
            if len(grid):
                near = np.concatenate([np.linalg.norm(g[:, None] - drawn, axis=2).min(1) for g in np.array_split(grid, max(1, len(grid) * len(drawn) // 4_000_000 + 1)) if len(g)])
                points.append(grid[near > spacing * .4])
    if extra is not None and len(extra):
        points.append(extra)
    v, _, f, _, _, _ = delaunay_2d_cdt([Vector(q) for q in np.concatenate(points)], edges, [], 0, 1e-6)
    v = np.array([tuple(q) for q in v])
    f = np.array([q for q in f if len(q) == 3])
    f = f[even_odd(v[f].mean(1), loops)]
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    turn = (b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]
    return v, np.where(turn[:, None] > 0, f, f[:, ::-1])


def cutout(loops, low, high, material, spacing=.3, rim=None, uv=None, back=True, lift=None, crease=30, seed=1):
    """A flat piece with a drawn outline and holes lying on the surface between two heights; lift bends it out of its plane."""
    v, f = spread_over(loops, spacing, seed)
    n = len(v)
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    pairs = set(map(tuple, e.tolist()))
    edge = [(i, j) for i, j in e.tolist() if (j, i) not in pairs]
    up = lift(v) if lift is not None else 0.
    top, low_ = np.c_[v, np.broadcast_to(high + up, n)], np.c_[v, np.broadcast_to(low + up, n)]
    where = uv(v) if uv is not None else None
    put_uv(top, [tuple(q) for q in f.tolist()], material, where, crease)
    if high - low > 1e-6:
        both = np.concatenate([top, low_])
        put_uv(both, [(j, i, i + n, j + n) for i, j in edge], rim or material, None if where is None or rim else np.concatenate([where, where]), crease)
        if back:
            put_uv(low_, [tuple(q[::-1]) for q in f.tolist()], rim or material, None if rim else where, crease)


def put_uv(points, faces, material, uv=None, crease=38):
    if not len(faces):
        return
    if uv is None:
        PARTS.append((np.asarray(points, float).reshape(-1, 3), faces, material, crease, STONES['GRIME']))
    else:
        PARTS.append((np.asarray(points, float).reshape(-1, 3), faces, material, crease, STONES['GRIME'], np.asarray(uv, float).reshape(-1, 2)))


class Moved:
    """Everything put inside this block is turned, then set down somewhere."""

    def __init__(self, at=(0, 0, 0), turn=None, scale=1.):
        self.at, self.turn, self.scale = np.asarray(at, float), np.eye(3) if turn is None else np.asarray(turn, float), scale

    def __enter__(self):
        self.mark = len(PARTS)

    def __exit__(self, *_):
        for i in range(self.mark, len(PARTS)):
            p, *rest = PARTS[i]
            PARTS[i] = (p * self.scale @ self.turn.T + self.at, *rest)


def bent(mark, move):
    for i in range(mark, len(PARTS)):
        p, *rest = PARTS[i]
        PARTS[i] = (move(p), *rest)


# ---------------------------------------------------------------------------------------------------------------------
# Broken things.
# ---------------------------------------------------------------------------------------------------------------------

def shard(half, seed, cuts=9, bevel=.06):
    """A broken piece: a block with its corners struck off along flat faces. Gives points and faces."""
    pick = dice(seed)
    work = bmesh.new()
    corners = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
    p = np.concatenate([corners * (1 - pick.uniform(.0, .35, (8, 3)))] + [corners[pick.integers(8, size=cuts)] * (1 - pick.uniform(0, .75, (cuts, 3)))]) * np.asarray(half, float)
    for q in p:
        work.verts.new(q)
    bmesh.ops.convex_hull(work, input=work.verts)
    bmesh.ops.delete(work, geom=[v for v in work.verts if not v.link_faces], context='VERTS')
    bmesh.ops.dissolve_limit(work, angle_limit=math.radians(14), verts=work.verts, edges=work.edges)
    if bevel:
        bmesh.ops.bevel(work, geom=list(work.edges), offset=float(np.min(half)) * bevel * 2, segments=1, profile=.5, affect='EDGES', clamp_overlap=True)
    work.verts.ensure_lookup_table()
    v = np.array([tuple(q.co) for q in work.verts])
    f = [tuple(q.index for q in face_.verts) for face_ in work.faces]
    work.verts.index_update()
    f = [tuple(q.index for q in face_.verts) for face_ in work.faces]
    middle = v.mean(0)
    f = [q if np.cross(v[q[1]] - v[q[0]], v[q[2]] - v[q[0]]) @ (v[list(q)].mean(0) - middle) >= 0 else q[::-1] for q in f]
    work.free()
    return v, f


BRICK = np.array([.112, .054, .034])                                          # half a brick


def brick_shape(seed, broken=False, half=BRICK):
    pick = dice(seed)
    h = np.array(half) * (1, 1, 1)
    if broken:
        h[0] *= pick.uniform(.35, .75)
    mark = len(PARTS)
    box((0, 0, 0), h, 'brick', chamfer=.005)
    p, f, *_ = PARTS.pop()
    del PARTS[mark:]
    p = p * (1 + rough(p, .05, 2, seed)[:, None] * .03)
    if broken:
        far = p[:, 0] > h[0] * .5
        p[far, 0] += pick.uniform(-.022, .012, far.sum()) + p[far, 2] * pick.uniform(-.6, .6)
    return p, f


def tumble(things, solids, seconds=2.6, bounce=.05, seed=3):
    """Lets things fall until they lie still. A thing is points, faces, a place, a turn and a weight; a solid is points and
    faces of what stands fast. Gives each thing's place and turn. What fell once is remembered."""
    mark = hashlib.md5()
    for v, f, at, turn, weight in things:
        for q in (v, at, turn, weight):
            mark.update(np.round(np.asarray(q, float), 4).tobytes())
    for v, f in solids:
        mark.update(np.round(np.asarray(v, float), 4).tobytes())
    known = os.path.join(WORK, f'fell_{mark.hexdigest()[:12]}.npy')
    if os.path.exists(known):
        q = np.load(known)
        return [(a[:3], a[3:].reshape(3, 3)) for a in q]
    scene = bpy.data.scenes.new('falling')
    window_scene = bpy.context.window.scene if bpy.context.window else None
    if window_scene:
        bpy.context.window.scene = scene
    with bpy.context.temp_override(scene=scene, view_layer=scene.view_layers[0]):
        bpy.ops.rigidbody.world_add()
        scene.rigidbody_world.collection = bpy.data.collections.new('bodies')
        scene.rigidbody_world.substeps_per_frame, scene.rigidbody_world.solver_iterations = 12, 20
        scene.render.fps = 30
        made = []

        def body(name, v, f, kind, shape):
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(np.asarray(v).tolist(), [], [tuple(int(i) for i in q) for q in f])
            thing = bpy.data.objects.new(name, mesh)
            scene.collection.objects.link(thing)
            scene.rigidbody_world.collection.objects.link(thing)
            thing.rigid_body.type, thing.rigid_body.collision_shape = kind, shape
            thing.rigid_body.friction, thing.rigid_body.restitution = .85, bounce
            thing.rigid_body.use_margin, thing.rigid_body.collision_margin = True, .001
            return thing
        for i, (v, f) in enumerate(solids):
            body(f'solid{i}', v, f, 'PASSIVE', 'MESH')
        for i, (v, f, at, turn, weight) in enumerate(things):
            thing = body(f'thing{i}', v, f, 'ACTIVE', 'CONVEX_HULL')
            thing.rigid_body.mass = max(.02, weight)
            thing.rigid_body.linear_damping, thing.rigid_body.angular_damping = .12, .35
            thing.matrix_world = Matrix.Translation(Vector(at)) @ Matrix(np.asarray(turn).tolist()).to_4x4()
            made.append(thing)
        frames = int(seconds * 30)
        scene.rigidbody_world.point_cache.frame_end = frames + 1
        for k in range(1, frames + 1):
            scene.frame_set(k)
        graph = scene.view_layers[0].depsgraph
        out = []
        for thing in made:
            m = np.array(thing.evaluated_get(graph).matrix_world)
            out.append((m[:3, 3].copy(), m[:3, :3].copy()))
    if window_scene:
        bpy.context.window.scene = window_scene
    for thing in list(scene.objects):
        bpy.data.objects.remove(thing)
    bpy.data.scenes.remove(scene)
    np.save(known, np.array([np.r_[at, turn.ravel()] for at, turn in out]))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Sculpted things: a solid by distance, coloured by place, in as many triangles as asked.
# ---------------------------------------------------------------------------------------------------------------------

def solid(shape, low, high, step_, triangles, material, at=(0, 0, 0), turn=None, soil=1.):
    """A sculpted piece for a node, turned and set down."""
    v, f, n, out = sculpt(shape, low, high, step_, triangles)
    turn = np.eye(3) if turn is None else np.asarray(turn, float)
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    flip = (np.cross(b - a, c - a) * n[f].mean(1)).sum(1) < 0
    f = np.where(flip[:, None], f[:, ::-1], f)
    return v @ turn.T + np.asarray(at, float), f, n @ turn.T, out, material


# ---------------------------------------------------------------------------------------------------------------------
# Into painted meshes.
# ---------------------------------------------------------------------------------------------------------------------

def grain_chart(p, faces, pick):
    """Lays wood along a piece: its length is where the grain runs."""
    q = p - p.mean(0)
    size = q.max(0) - q.min(0)
    if len(p) > 3:
        _, _, axes = np.linalg.svd(q[:: max(1, len(q) // 400)], full_matrices=False)
        spans = [np.ptp(q @ a) for a in axes]
        way = axes[int(np.argmax(spans))]
        if size.max() > .94 * max(spans):                                     # straight along a room's direction
            way = np.eye(3)[int(size.argmax())]
    else:
        way = np.eye(3)[int(size.argmax())]
    shift = pick.uniform(0, 9, 2)
    out = []
    for f in faces:
        c = p[list(f)]
        normal = sum(np.cross(c[i] - c[0], c[i + 1] - c[0]) for i in range(1, len(f) - 1))
        across = np.cross(normal, way)
        size_ = np.linalg.norm(across)
        if size_ < 1e-3 * (np.linalg.norm(normal) + 1e-12):
            across = np.cross(way, np.eye(3)[int(np.abs(way).argmin())])
            size_ = np.linalg.norm(across)
            along_ = np.cross(across / size_, way)
        else:
            along_ = way
        out.append(np.c_[c @ along_, c @ (across / max(size_, 1e-12))] + shift)
    return out


def shaped(parts, names, narrow):
    """Splits a node's parts into triangles with their directions and their places on a picture."""
    joined = bpy.data.meshes.new('built')
    points, faces, kinds, crease, clean, charts, start = [], [], [], [], [], [], 0
    chance = np.random.default_rng(6)
    for p, f, material, bend, soil, *uv in parts:
        points.append(p)
        faces += [tuple(int(i) + start for i in q) for q in f]
        kinds += [names.index(material)] * len(f)
        crease += [bend] * len(f)
        clean += [soil * chance.uniform(.90, 1.06)] * len(f)
        if uv:
            charts += [uv[0][list(q)] for q in f]
        elif material in GRAINED:
            charts += [c * LARGE[0] for c in grain_chart(p, f, chance)]
        else:
            charts += [np.zeros((len(q), 2)) for q in f]
        start += len(p)
    joined.from_pydata(np.concatenate(points).tolist(), [], faces)
    joined.uv_layers.new(name='given').data.foreach_set('uv', np.concatenate(charts).astype(np.float32).ravel())
    joined.polygons.foreach_set('material_index', kinds)
    joined.attributes.new('bend', 'FLOAT', 'FACE').data.foreach_set('value', np.radians(crease).astype(np.float32))
    joined.attributes.new('clean', 'FLOAT', 'FACE').data.foreach_set('value', np.float32(clean))
    work = bmesh.new()
    work.from_mesh(joined)
    layer = work.faces.layers.float['bend']
    bmesh.ops.remove_doubles(work, verts=work.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(work, dist=.0003, edges=work.edges)
    for edge in work.edges:
        edge.smooth = len(edge.link_faces) == 2 and edge.calc_face_angle(0) < min(f[layer] for f in edge.link_faces)
    for f in work.faces:
        f.smooth = True
    bmesh.ops.triangulate(work, faces=work.faces)
    work.to_mesh(joined)
    work.free()
    count = len(joined.polygons)
    v, f, n = np.empty(len(joined.vertices) * 3, np.float32), np.empty(count * 3, np.int32), np.empty(count * 9, np.float32)
    kind, clean, uv = np.empty(count, np.int32), np.empty(count, np.float32), np.empty(count * 6, np.float32)
    joined.vertices.foreach_get('co', v)
    joined.polygons.foreach_get('vertices', f)
    joined.corner_normals.foreach_get('vector', n)
    joined.polygons.foreach_get('material_index', kind)
    joined.attributes['clean'].data.foreach_get('value', clean)
    joined.uv_layers['given'].data.foreach_get('uv', uv)
    bpy.data.meshes.remove(joined)
    v, f, n = v.reshape(-1, 3).astype(float), f.reshape(-1, 3), n.reshape(-1, 3, 3).astype(float)
    e = np.stack([np.linalg.norm(v[f[:, (i + 1) % 3]] - v[f[:, i]], axis=1) for i in range(3)], 1)
    area = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)
    worn = np.repeat(np.clip(1.0 - area / np.maximum(e.max(1), 1e-6) / narrow, .10, .85)[:, None], 3, 1)
    return v, f, n, kind, worn, clean, uv.reshape(-1, 3, 2)


def keep(name, origin=(0, 0, 0), sculpted=(), tint=None, extras=None, reach=1.2, narrow=.012, ground=None):
    """All that was put since the last call becomes one node. Reach is how far around it looks for what takes its light."""
    NODES.append(dict(name=name, origin=np.array(origin, float), parts=list(PARTS), sculpted=list(sculpted), tint=tint, extras=extras or {}, reach=reach, narrow=narrow))
    PARTS.clear()


def graphics_card():
    """Lets the drawing card trace rays where there is one."""
    settings = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA'):
        try:
            settings.compute_device_type = kind
            settings.get_devices()
            if any(d.type == kind for d in settings.devices):
                for d in settings.devices:
                    d.use = d.type == kind
                return 'GPU'
        except TypeError:
            continue
    return 'CPU'


def daylight(points, faces, at, normals, reaches, samples=96):
    """How much of the open air each place sees, from 0 to 1, near things counting for more than far ones. Every place becomes
    a grain of a triangle that is lit in a scene of its own."""
    scene = bpy.data.scenes.new('light')
    scene.world = bpy.data.worlds.new('light')
    solid_ = bpy.data.meshes.new('solid')
    solid_.from_pydata(points.tolist(), [], faces.tolist())
    scene.collection.objects.link(bpy.data.objects.new('solid', solid_))
    side = np.cross(normals, np.where(np.abs(normals[:, 2:]) < .9, (0, 0, 1.), (1., 0, 0)))
    side /= np.linalg.norm(side, axis=1, keepdims=True) + 1e-12
    other = np.cross(normals, side)
    grain = 6e-5 + 2e-6 * np.abs(at).max(1)[:, None]
    p = np.stack([at + side * grain, at - side * grain * .5 + other * grain * .87, at - side * grain * .5 - other * grain * .87], 1).reshape(-1, 3)
    mesh = bpy.data.meshes.new('grains')
    mesh.from_pydata(p.tolist(), [], np.arange(len(p)).reshape(-1, 3).tolist())
    kinds, index = np.unique(reaches, return_inverse=True)
    for reach in kinds:
        m = bpy.data.materials.new('reach')
        m.use_nodes = True
        t = m.node_tree
        glow = t.nodes.new('ShaderNodeEmission')
        total = None
        for part, share in ((.16, .34), (.45, .36), (1., .30)):
            n = t.nodes.new('ShaderNodeAmbientOcclusion')
            n.samples, n.inputs['Distance'].default_value = 8, float(reach) * part
            s = t.nodes.new('ShaderNodeMath')
            s.operation = 'MULTIPLY'
            t.links.new(n.outputs['AO'], s.inputs[0])
            s.inputs[1].default_value = share
            if total is None:
                total = s.outputs[0]
            else:
                q = t.nodes.new('ShaderNodeMath')
                t.links.new(total, q.inputs[0])
                t.links.new(s.outputs[0], q.inputs[1])
                total = q.outputs[0]
        t.links.new(total, glow.inputs[0])
        t.links.new(glow.outputs[0], next(n for n in t.nodes if n.type == 'OUTPUT_MATERIAL').inputs[0])
        mesh.materials.append(m)
    mesh.polygons.foreach_set('material_index', index.ravel().astype(np.int32))
    mesh.color_attributes.new('Light', 'FLOAT_COLOR', 'CORNER')
    thing = bpy.data.objects.new('grains', mesh)
    scene.collection.objects.link(thing)
    scene.render.engine = 'CYCLES'
    scene.cycles.device, scene.cycles.samples = graphics_card(), max(1, samples // 8)
    scene.render.threads_mode, scene.render.threads = 'FIXED', 4
    scene.render.bake.target = 'VERTEX_COLORS'
    before = bpy.context.window.scene
    bpy.context.window.scene = scene
    bpy.context.view_layer.update()
    bpy.context.view_layer.objects.active = thing
    thing.select_set(True)
    bpy.ops.object.bake(type='EMIT')
    bpy.context.window.scene = before
    c = np.empty(len(p) * 4, np.float32)
    mesh.color_attributes['Light'].data.foreach_get('color', c)
    out = c.reshape(-1, 3, 4)[..., 0].mean(1).astype(float)
    for q in list(scene.objects):
        data = q.data
        bpy.data.objects.remove(q)
        bpy.data.meshes.remove(data)
    bpy.data.scenes.remove(scene)
    return np.clip(out, 0, 1)


def finish(title, eyes=(), aims=((-1, 1),) * 3, weather=None, stray=.5, rays=26, then=None):
    """Paints all nodes together, so that each darkens the next, makes them, and writes them out when asked for."""
    names = []
    for node in NODES:
        for name in [p[2] for p in node['parts']] + [s[4] for s in node['sculpted']]:
            if name not in names:
                names.append(name)
    clock('put together')
    built = []
    for node in NODES:
        empty = (np.zeros((0, 3)), np.zeros((0, 3), int), np.zeros((0, 3, 3)), np.zeros(0, int), np.zeros((0, 3)), np.zeros(0), np.zeros((0, 3, 2)))
        v, f, n, kind, worn, clean, uv = shaped(node['parts'], names, node['narrow']) if node['parts'] else empty
        for pv, pf, pn, bulge, material in node['sculpted']:
            f = np.concatenate([f, pf + len(v)])
            v, n = np.concatenate([v, pv]), np.concatenate([n, pn[pf]])
            kind = np.concatenate([kind, np.full(len(pf), names.index(material))])
            clean = np.concatenate([clean, np.ones(len(pf))])
            worn = np.concatenate([worn, np.clip(.24 + bulge[pf] * 1.1, 0, 1)])
            uv = np.concatenate([uv, np.zeros((len(pf), 3, 2))])
        q = np.sort(f, 1)
        _, which, count = np.unique(q, axis=0, return_inverse=True, return_counts=True)
        sound = (q[:, 0] != q[:, 1]) & (q[:, 1] != q[:, 2]) & (count[which.ravel()] == 1)
        area = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)
        sound &= area > 1e-10
        f, n, kind, worn, clean, uv = (a[sound] for a in (f, n, kind, worn, clean, uv))
        size = np.linalg.norm(n, axis=2, keepdims=True)                       # a corner without a direction takes that of its face
        flat = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
        flat /= np.linalg.norm(flat, axis=1, keepdims=True) + 1e-20
        n = np.where((size < .5) | ~np.isfinite(size), flat[:, None], n)
        built.append((v, f, n, kind, worn, clean, uv))
    offsets = np.cumsum([0] + [len(b[0]) for b in built])
    everything = np.concatenate([b[0] for b in built])
    faces = np.concatenate([b[1] + o for b, o in zip(built, offsets)])
    n, kind, worn, clean, uv = (np.concatenate([b[i] for b in built]) for i in (2, 3, 4, 5, 6))
    if len(eyes):
        nave_kit.backs(everything, faces, kind, names, eyes, aims, stray)
    corners = everything[faces]
    inward = corners.mean(1, keepdims=True) - corners
    size = np.linalg.norm(inward, axis=2, keepdims=True)
    at = corners + inward * np.minimum(.12, .05 / np.maximum(size, 1e-6)) + n * .004
    reach = np.concatenate([np.full(len(b[1]), node['reach']) for node, b in zip(NODES, built)])
    keys = np.concatenate([np.round(corners * 300), np.round(n * 6), np.broadcast_to(np.round(reach * 100)[:, None, None], (*corners.shape[:2], 1))], 2).reshape(-1, 7).astype(np.int64)
    _, first, back = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    far = np.repeat(reach, 3)[first]
    lifted = at.reshape(-1, 3)[first] + n.reshape(-1, 3)[first] * np.minimum(.01, far * .004)[:, None]
    clock('split')
    light = daylight(everything, faces, lifted, n.reshape(-1, 3)[first], far, rays * 4)[back.ravel()].reshape(-1, 3)
    clock('lit')
    print('LIGHT', len(first), 'places', light.mean().round(3), flush=True)
    noise, x, y, z = STONES['noise'], corners[..., 0], corners[..., 1], corners[..., 2]
    shade = np.clip((light - .10) / .72, 0, 1) ** .9 * clean[:, None]
    worn = np.clip(worn * (.35 + .65 * light) + .20 * np.clip(n[..., 2], 0, 1), 0, 1)
    if weather is not None:
        label = np.concatenate([np.full(len(b[1]), i) for i, b in enumerate(built)])
        shade, worn = (np.clip(q, 0, 1) for q in weather(corners, n, np.array(names, object)[kind], shade, worn, light, np.array([node['name'] for node in NODES], object)[label]))
    colour = np.stack([shade, worn, light, np.ones_like(shade)], -1)
    flat = np.abs(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])).argmax(1)[:, None]
    chart = np.stack([np.where(flat == 0, y, x), np.where(flat == 2, y, z)], -1)
    given = np.isin(np.array(names, object)[kind], list(PAINTED) + list(GRAINED) + ['screen'])
    chart = np.where(given[:, None, None], np.round(uv * 8192) / 8192, np.round(chart * 256) / 256)   # short numbers pack better
    materials, start = {name: coat(name) for name in names}, 0
    for node, b in zip(NODES, built):
        v, f = b[0], b[1]
        rows = slice(start, start + len(f))
        start += len(f)
        used_points, back = np.unique(f, return_inverse=True)                 # nothing that no face uses
        mesh = bpy.data.meshes.new(node['name'])
        grid = 2. ** (15 - np.ceil(np.log2(np.abs(v[used_points]).max() + 1)))
        mesh.from_pydata((np.round((v[used_points] - node['origin']) * grid) / grid).tolist(), [], back.reshape(-1, 3).tolist())
        used = [i for i in range(len(names)) if (kind[rows] == i).any()]
        for i in used:
            mesh.materials.append(materials[names[i]])
        mesh.polygons.foreach_set('material_index', np.array([used.index(k) for k in kind[rows]], np.int32))
        mesh.polygons.foreach_set('use_smooth', [True] * len(f))
        mesh.uv_layers.new(name='UVMap').data.foreach_set('uv', chart[rows].astype(np.float32).ravel())
        paint = colour[rows].copy()
        for glow in ('lamp_glow', 'screen'):
            if glow in names:
                lit = kind[rows] == names.index(glow)
                paint[lit] = np.concatenate([(node['tint'] or (lambda p: np.ones(p.shape)))(corners[rows][lit]), np.ones((lit.sum(), 3, 1))], 2)
        mesh.color_attributes.new('Color', 'BYTE_COLOR', 'CORNER').data.foreach_set('color', paint.astype(np.float32).ravel())
        mesh.normals_split_custom_set(n[rows].reshape(-1, 3).tolist())
        thing = bpy.data.objects.new(node['name'], mesh)
        thing.location = node['origin']
        for key, value in node['extras'].items():
            thing[key] = value
        bpy.context.collection.objects.link(thing)
        q = corners[rows].reshape(-1, 3)
        print('NODE', node['name'], len(f), 'origin', node['origin'].round(3), 'low', q.min(0).round(2), 'high', q.max(0).round(2))
    print('TRIANGLES', len(faces), {name: int((kind == i).sum()) for i, name in enumerate(names)}, flush=True)
    clock('made')
    if then:
        then()
        clock('painted')
    if 'final' in ARGUMENTS:
        write(title)


def baked(name, surfaces, size, rough_=.95, quality=90, angle=66):
    """Paints a whole node into one picture: each of its surfaces is described by a function that builds nodes and gives a colour."""
    from bakekit import Tree
    thing = bpy.data.objects[name]
    mesh = thing.data
    if 'fast' in ARGUMENTS:
        surfaces = {k: (lambda t, shade, was=k: (*COLOURS[was], 1)) for k in surfaces}
    v = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get('co', v)
    mesh.attributes.new('rest', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', v)
    bpy.ops.object.select_all(action='DESELECT')
    thing.select_set(True)
    bpy.context.view_layer.objects.active = thing
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=1.5 / size, area_weight=.3)
    bpy.ops.object.mode_set(mode='OBJECT')
    image = bpy.data.images.new(name + '_bake', size, size, alpha=False)
    old = [m for m in mesh.materials]
    for i, m in enumerate(old):
        new = bpy.data.materials.new('bake_' + m.name)
        tree = Tree(new)
        shade = tree.nodes.new('ShaderNodeVertexColor')
        shade.layer_name = 'Color'
        colour = surfaces[m.name](tree, tree.xyz(type(tree.tone)(tree, shade.outputs[0])))
        glow = tree.nodes.new('ShaderNodeEmission')
        tree.put(glow.inputs[0], colour)
        tree.links.new(glow.outputs[0], next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL').inputs[0])
        target = tree.nodes.new('ShaderNodeTexImage')
        target.image = image
        tree.nodes.active = target
        mesh.materials[i] = new
    scene = bpy.context.scene
    scene.render.engine, scene.cycles.device, scene.cycles.samples = 'CYCLES', 'CPU', 4
    scene.render.bake.margin, scene.render.bake.use_selected_to_active = 10, False
    bpy.ops.object.bake(type='EMIT')
    q = np.empty(size * size * 4, np.float32)
    image.pixels.foreach_get(q)
    bpy.data.images.remove(image)
    PAINTED[name] = dict(colour=picture(name, q.reshape(size, size, 4)[::-1, :, :3], quality=quality), rough=rough_)
    done = coat(name)
    index = np.zeros(len(mesh.polygons), np.int32)
    mesh.polygons.foreach_set('material_index', index)
    mesh.materials.clear()
    mesh.materials.append(done)
    mesh.attributes.remove(mesh.attributes['rest'])
    mesh.update()
    print('BAKED', name, size, flush=True)


def lighter(path):
    """Vertex colours as bytes instead of shorts: the file is a tenth smaller and nothing is lost that could be seen."""
    import json
    import struct
    raw = open(path, 'rb').read()
    n = struct.unpack('<I', raw[12:16])[0]
    head, body = json.loads(raw[20:20 + n]), raw[28 + n:]
    colours = {p['attributes'][k] for m in head['meshes'] for p in m['primitives'] for k in p['attributes'] if k.startswith('COLOR')}
    views = {head['accessors'][a]['bufferView']: head['accessors'][a] for a in colours if head['accessors'][a]['componentType'] == 5123 and head['accessors'][a]['type'] == 'VEC4'}
    out = bytearray()
    for i, view in enumerate(head['bufferViews']):
        part = body[view.get('byteOffset', 0):view.get('byteOffset', 0) + view['byteLength']]
        if i in views:
            part = np.round(np.frombuffer(part, np.uint16) / 257.).astype(np.uint8).tobytes()
            views[i]['componentType'] = 5121
        out += b'\0' * (-len(out) % 4)
        view['byteOffset'], view['byteLength'] = len(out), len(part)
        out += part
    out += b'\0' * (-len(out) % 4)
    head['buffers'][0]['byteLength'] = len(out)
    text = json.dumps(head, separators=(',', ':')).encode()
    text += b' ' * (-len(text) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sIIII', b'glTF', 2, 28 + len(text) + len(out), len(text), 0x4E4F534A) + text + struct.pack('<II', len(out), 0x004E4942) + out)


def write(title):
    for d in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
        for x in list(d):
            if x.users == 0:
                d.remove(x)
    bpy.context.preferences.filepaths.save_version = 0
    os.makedirs(FILMS, exist_ok=True)
    blend, glb = os.path.join(FILMS, title + '.blend'), os.path.join(PROPS, title + '.glb')
    bpy.ops.export_scene.gltf(filepath=glb, export_yup=True, export_extras=True, export_tangents=False, export_animations=False, export_image_format='JPEG', export_image_quality=90,
                              export_vertex_color='ACTIVE', export_all_vertex_colors=True)
    lighter(glb)
    bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
    print('WROTE', title, f'blend {os.path.getsize(blend) / 1e6:.1f} MB, glb {os.path.getsize(glb) / 1e6:.1f} MB', flush=True)


def coat(name):
    """The surface as it goes into the file. Pictures are packed as JPEG."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    surface = m.node_tree.nodes['Principled BSDF']
    m.use_backface_culling = True
    if name in PAINTED:
        q = PAINTED[name]
        node = m.node_tree.nodes.new('ShaderNodeTexImage')
        node.image = q['colour']
        m.node_tree.links.new(node.outputs[0], surface.inputs['Base Color'])
        surface.inputs['Roughness'].default_value = q.get('rough', .9)
        surface.inputs['Specular IOR Level'].default_value = q.get('spec', .3)
        if q.get('normal'):
            relief = m.node_tree.nodes.new('ShaderNodeTexImage')
            relief.image = q['normal']
            turn = m.node_tree.nodes.new('ShaderNodeNormalMap')
            m.node_tree.links.new(relief.outputs[0], turn.inputs['Color'])
            m.node_tree.links.new(turn.outputs[0], surface.inputs['Normal'])
        m.use_backface_culling = not q.get('both', False)
        return m
    if name in PLAIN:
        colour, rough_, metal, opaque = PLAIN[name]
        surface.inputs['Base Color'].default_value = (*colour, 1)
        surface.inputs['Roughness'].default_value, surface.inputs['Metallic'].default_value, surface.inputs['Alpha'].default_value = rough_, metal, opaque
        if opaque < 1:
            m.surface_render_method = 'BLENDED'
            m.use_backface_culling = False
        return m
    surface.inputs['Base Color'].default_value = (*COLOURS[name], 1)
    surface.inputs['Roughness'].default_value = .3 if name in ('lamp_glow', 'screen') else .85
    return m


def picture(name, pixels, colour=True, quality=90):
    """Keeps an array (rows from the top, colours as seen, 0 to 1) as a packed JPEG."""
    path = os.path.join(WORK, name + '.jpg')
    high, wide = pixels.shape[:2]
    image = bpy.data.images.new(name + '_raw', wide, high, alpha=False, float_buffer=False)
    image.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
    rgba = np.ones((high, wide, 4), np.float32)
    rgba[..., :3] = np.clip(pixels[::-1], 0, 1)
    image.pixels.foreach_set(rgba.ravel())
    image.filepath_raw, image.file_format = path, 'JPEG'
    image.save(quality=quality)
    bpy.data.images.remove(image)
    kept = bpy.data.images.load(path)
    kept.name = name
    kept.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
    kept.pack()
    return kept


def remembered(*names):
    """With 'same' on the command line, pictures painted by an earlier run are taken from the disk: gives them, or nothing."""
    paths = [os.path.join(WORK, n + '.jpg') for n in names]
    if 'same' not in ARGUMENTS or not all(os.path.exists(p) for p in paths):
        return None
    out = []
    for n, p in zip(names, paths):
        image = bpy.data.images.load(p)
        image.name = n
        image.colorspace_settings.name = 'Non-Color' if n.endswith('_relief') else 'sRGB'
        image.pack()
        out.append(image)
    return out


def relief(height, metres_per_dot, strength=1.):
    """A picture of directions from a picture of heights in metres, rows from the top."""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * metres_per_dot) * strength
    dy = (np.roll(height, 1, 0) - np.roll(height, -1, 0)) / (2 * metres_per_dot) * strength
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    return n / np.linalg.norm(n, axis=2, keepdims=True) * .5 + .5


# ---------------------------------------------------------------------------------------------------------------------
# Pictures to judge by.
# ---------------------------------------------------------------------------------------------------------------------

def dress(show=None):
    """The game's finishes, hinted at: the same colours, dirt in what the sky cannot reach, rubbed edges, grain along the wood."""
    steel_kit.GLOWS.update({k: v for k, v in GLOWS.items()})
    lit = [m for m in bpy.data.materials if m.name in FINISHES and m.name not in GRAINED or m.name in GLOWS]
    keepers = {}
    steel_kit.dress()
    for m in bpy.data.materials:
        if m.name not in GRAINED or not m.use_nodes:
            continue
        tree = m.node_tree
        surface = tree.nodes['Principled BSDF']
        link = surface.inputs['Base Color'].links
        if not link:
            continue
        old = link[0].from_socket
        chart, stretch, waves, scale = tree.nodes.new('ShaderNodeUVMap'), tree.nodes.new('ShaderNodeVectorMath'), tree.nodes.new('ShaderNodeTexNoise'), tree.nodes.new('ShaderNodeVectorMath')
        stretch.operation, scale.operation = 'MULTIPLY', 'SCALE'
        stretch.inputs[1].default_value = (1.6 / LARGE[0], 46. / LARGE[0], 1)
        waves.inputs['Scale'].default_value, waves.inputs['Detail'].default_value, waves.inputs['Distortion'].default_value = 1., 7, .6
        tree.links.new(chart.outputs[0], stretch.inputs[0])
        tree.links.new(stretch.outputs[0], waves.inputs['Vector'])
        ramp = tree.nodes.new('ShaderNodeMapRange')
        ramp.inputs[1].default_value, ramp.inputs[2].default_value, ramp.inputs[3].default_value, ramp.inputs[4].default_value = .25, .75, .45, 1.4
        tree.links.new(waves.outputs[0], ramp.inputs[0])
        tree.links.new(old, scale.inputs[0])
        tree.links.new(ramp.outputs[0], scale.inputs['Scale'])
        tree.links.new(scale.outputs[0], surface.inputs['Base Color'])
    if show:                                                                  # what the screen shows meanwhile
        m = bpy.data.materials.get('screen')
        surface = m.node_tree.nodes['Principled BSDF']
        node = m.node_tree.nodes.new('ShaderNodeTexImage')
        node.image = bpy.data.images.load(show)
        m.node_tree.links.new(node.outputs[0], surface.inputs['Emission Color'])
        surface.inputs['Emission Strength'].default_value = 1.6
        surface.inputs['Base Color'].default_value = (.02, .02, .02, 1)


def shoot(title, views, lamps=(), sky=(.5, .55, .6), power=.05, exposure=0., samples=32, sun=None, haze=None, show=None, backdrop=None):
    """A view: eye and aim in the game's directions (Y up, Z to the front), upright angle, size. A sun: where it shines from, strength, colour."""
    if 'renders' not in ARGUMENTS:
        return
    dress(show)
    asked = ARGUMENTS[ARGUMENTS.index('renders') + 1:]
    asked = [q for q in asked if q != 'cycles']
    asked = asked[0].split(',') if asked else list(views)
    scene = bpy.context.scene
    scene.render.engine, scene.eevee.taa_render_samples, scene.eevee.use_raytracing = 'BLENDER_EEVEE', samples, True
    scene.eevee.shadow_resolution_scale = 1.
    if 'cycles' in ARGUMENTS:
        scene.render.engine, scene.cycles.samples, scene.cycles.device, scene.cycles.use_denoising = 'CYCLES', 40, 'CPU', True
    scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure = 'AgX', 'AgX - Medium High Contrast', exposure
    scene.render.image_settings.file_format, scene.render.image_settings.quality = 'JPEG', 90
    scene.world = bpy.data.worlds.new('sky')
    scene.world.use_nodes = True
    tree = scene.world.node_tree
    background = tree.nodes['Background']
    background.inputs[1].default_value = power
    if callable(sky):
        sky(tree, background)
    else:
        background.inputs[0].default_value = (*sky, 1)
    game = lambda p: Vector((p[0], -p[2], p[1]))
    if sun:
        lamp = bpy.data.lights.new('sun', 'SUN')
        lamp.energy, lamp.color, lamp.angle = sun[1], sun[2], .012
        thing = bpy.data.objects.new('sun', lamp)
        thing.rotation_euler = game(sun[0]).to_track_quat('Z', 'Y').to_euler()
        bpy.context.collection.objects.link(thing)
    for place, watts, colour, size, *aim in lamps:
        lamp = bpy.data.lights.new('lamp', 'SPOT' if aim else 'POINT')
        lamp.energy, lamp.color, lamp.shadow_soft_size = watts, colour, size
        thing = bpy.data.objects.new('lamp', lamp)
        thing.location = game(place)
        if aim:
            lamp.spot_size, lamp.spot_blend = math.radians(aim[1]), .6
            thing.rotation_euler = (game(aim[0]) - game(place)).to_track_quat('-Z', 'Y').to_euler()
        bpy.context.collection.objects.link(thing)
    camera = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    camera.data.sensor_fit, camera.data.clip_start, camera.data.clip_end = 'VERTICAL', .02, 5000
    for name in asked:
        eye, look, angle, size = views[name]
        camera.data.angle, camera.location = math.radians(angle), game(eye)
        camera.rotation_euler = (game(look) - game(eye)).to_track_quat('-Z', 'Y').to_euler()
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.filepath = os.path.join(PICTURES, f'{title}_{name}.jpg')
        bpy.ops.render.render(write_still=True)
