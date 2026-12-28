"""What the two inside pieces of the Cathedral share: the sculpting and masonry of cathedral.py, flat work cut out of
drawn lines, and the way into painted meshes with several nodes.

Metres, Z up, the front looks along -Y, which the export turns into +Z.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PROPS = os.path.join(ROOT, 'runtime', 'assets', 'classic', 'props')
FILMS = os.path.join(ROOT, 'art', 'classic', 'films')
PICTURES = os.path.join(HERE, 'renders')
ARGUMENTS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
sys.path.insert(0, HERE)
import ruinkit                                                                # noqa: E402

STONES = {'__file__': os.path.join(HERE, 'cathedral.py'), '__name__': 'cathedral'}
with open(STONES['__file__'], encoding='utf-8') as source:
    exec(compile(source.read().split('# ==== RUN')[0], STONES['__file__'], 'exec'), STONES)
for _name in ('blend', 'carve', 'overlap', 'vec', 'length', 'ellipsoid', 'limb', 'strand', 'block', 'turned', 'mirrored', 'face', 'hand', 'sculpt',
              'loft', 'box', 'polygon', 'turned_shaft', 'tube', 'spike', 'put', 'PARTS'):
    globals()[_name] = STONES[_name]
COLOURS = {**ruinkit.MATERIALS, 'iron': (.076, .070, .065), 'bone': (.45, .38, .26), 'cloth_dark': (.035, .03, .028), 'lamp_glow': (1., 1., 1.)}


def grime(value):
    STONES['GRIME'] = value


# ---------------------------------------------------------------------------------------------------------------------
# Drawn lines and what is cut out along them. A drawing lies upright: x to the right, z up.
# ---------------------------------------------------------------------------------------------------------------------

def curve(points, each=.12, closed=False):
    """A smooth line through the points, with corners about so far apart."""
    p = np.asarray(points, float)
    n = len(p)
    if n == 2:
        k = max(2, int(np.linalg.norm(p[1] - p[0]) / each) + 1)
        return p[0] + (p[1] - p[0]) * np.linspace(0, 1, k)[:, None]
    get = (lambda i: p[i % n]) if closed else (lambda i: p[i] if 0 <= i < n else 2 * p[0] - p[1] if i < 0 else 2 * p[-1] - p[-2])
    out = []
    for i in range(n if closed else n - 1):
        a, b, c, d = (get(i + j) for j in (-1, 0, 1, 2))
        k = max(1, int(round(np.linalg.norm(c - b) / each)))
        t = (np.arange(k) / k)[:, None]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    out = np.concatenate(out)
    return out if closed else np.concatenate([out, p[-1:]])


def ogive(half, sill, spring, apex, steps=9):
    """The outline of a pointed opening, from the lower left over the point to the lower right."""
    rise = apex - spring
    radius = (rise * rise + half * half) / (2 * half)
    end = math.atan2(rise, radius - half)
    side = [(radius * math.cos(a) - radius + half, spring + radius * math.sin(a)) for a in np.linspace(0, end, steps)]
    side[-1] = (0., apex)
    foot = [(half, sill)] if sill < spring - 1e-6 else []
    return np.array([(-x, z) for x, z in foot + side] + side[-2::-1] + foot)


def even_odd(q, loops):
    inside = np.zeros(len(q), bool)
    for loop in loops:
        a, b = loop, np.roll(loop, -1, 0)
        cross = (a[:, 1] > q[:, None, 1]) != (b[:, 1] > q[:, None, 1])
        with np.errstate(divide='ignore', invalid='ignore'):
            x = a[:, 0] + (q[:, None, 1] - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
        inside ^= (cross & (q[:, None, 0] < x)).sum(1) % 2 == 1
    return inside


def plate(loops, front, back, material, crease=30):
    """A slab with the drawn outline and holes, standing between two depths."""
    loops = [np.asarray(q, float) for q in loops]
    points, edges = np.concatenate(loops), []
    start = 0
    for q in loops:
        edges += [(start + i, start + (i + 1) % len(q)) for i in range(len(q))]
        start += len(q)
    v, _, f, _, _, _ = delaunay_2d_cdt([Vector(q) for q in points], edges, [], 0, 1e-6)
    v = np.array([tuple(q) for q in v])
    f = np.array([q for q in f if len(q) == 3])
    f = f[even_odd(v[f].mean(1), loops)]
    slab(v, f, front, back, material, crease)


def slab(v, f, front, back, material, crease=30):
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    turn = (b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]
    f = np.where(turn[:, None] > 0, f, f[:, ::-1])                            # seen from -Y these run counter-clockwise
    n = len(v)
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    pairs = set(map(tuple, e.tolist()))
    rim = [(i, j) for i, j in e.tolist() if (j, i) not in pairs]
    points = np.concatenate([np.c_[v[:, 0], np.broadcast_to(front, n), v[:, 1]], np.c_[v[:, 0], np.broadcast_to(back, n), v[:, 1]]])
    put(points, [tuple(q) for q in f.tolist()] + [(i + n, k + n, j + n) for i, j, k in f.tolist()] + [(j, i, i + n, j + n) for i, j in rim], material, crease=crease)


def along(points, wide, front, back, material, closed=False, crease=30):
    """A moulded bar that follows a drawn line; its ridge looks to the front."""
    p = np.asarray(points, float)
    way = np.roll(p, -1, 0) - np.roll(p, 1, 0) if closed else np.gradient(p, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    side = np.stack([way[:, 1], -way[:, 0]], 1)
    wide = np.broadcast_to(wide, (len(p),))
    third = front + (back - front) * .4
    section = ((-1, back), (-1, third), (-.42, front), (.42, front), (1, third), (1, back))
    rings = [[(*(q + s * w * u)[:1], y, (q + s * w * u)[1]) for u, y in section] for q, s, w in zip(p, side, wide)]
    loft(rings + rings[:1] if closed else rings, material, not closed, not closed, crease=crease)


def regions(lines, outline, spacing=.3, seed=1):
    """The panes between drawn lines: for each one its corners and triangles."""
    chance = np.random.default_rng(seed)
    points, edges, start = [], [], 0
    closed = np.concatenate([outline, outline[:1]])
    longer = lambda q: np.concatenate([[q[0] + (q[0] - q[1]) / np.linalg.norm(q[0] - q[1]) * .05], q, [q[-1] + (q[-1] - q[-2]) / np.linalg.norm(q[-1] - q[-2]) * .05]])
    for q in [closed, *(q if np.allclose(q[0], q[-1]) else longer(q) for q in lines)]:            # a line that ends on another reaches a little past it
        points.append(np.asarray(q, float))
        edges += [(start + i, start + i + 1) for i in range(len(q) - 1)]
        start += len(q)
    drawn = np.concatenate(points)
    low, high = outline.min(0), outline.max(0)
    grid = np.stack(np.meshgrid(*(np.arange(low[i], high[i], spacing) for i in (0, 1)), indexing='ij'), -1).reshape(-1, 2)
    grid = grid + chance.uniform(-.3, .3, grid.shape) * spacing
    grid = grid[np.linalg.norm(grid[:, None] - drawn, axis=2).min(1) > spacing * .45]
    v, e, f, _, origin, _ = delaunay_2d_cdt([Vector(q) for q in np.concatenate([drawn, grid])], edges, [], 0, 1e-4)
    v = np.array([tuple(q) for q in v])
    wall = {tuple(sorted(q)) for q, o in zip(e, origin) if len(o)}
    f = np.array([q for q in f if len(q) == 3])
    f = f[even_odd(v[f].mean(1), [outline])]
    beside = {}
    for i, q in enumerate(f.tolist()):
        for k in range(3):
            key = tuple(sorted((q[k], q[(k + 1) % 3])))
            if key not in wall:
                beside.setdefault(key, []).append(i)
    group = list(range(len(f)))

    def find(a):
        while group[a] != a:
            group[a] = group[group[a]]
            a = group[a]
        return a
    for pair in beside.values():
        if len(pair) == 2:
            group[find(pair[0])] = find(pair[1])
    label = np.array([find(i) for i in range(len(f))])
    out = []
    for g in np.unique(label):
        used, back = np.unique(f[label == g], return_inverse=True)
        t = back.reshape(-1, 3)
        a = v[used][t]
        area = np.abs((a[:, 1] - a[:, 0])[:, 0] * (a[:, 2] - a[:, 0])[:, 1] - (a[:, 1] - a[:, 0])[:, 1] * (a[:, 2] - a[:, 0])[:, 0]) / 2
        out.append((v[used], t, area.sum(), (a.mean(1) * area[:, None]).sum(0) / area.sum()))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Nodes.
# ---------------------------------------------------------------------------------------------------------------------

NODES = []


def keep(name, origin=(0, 0, 0), sculpted=(), tint=None, extras=None):
    """All that was put since the last call becomes one node. A tint gives the painted colour for places, for glass."""
    NODES.append(dict(name=name, origin=np.array(origin, float), parts=list(PARTS), sculpted=list(sculpted), tint=tint, extras=extras or {}))
    PARTS.clear()


def borrow(works, low=(-99, -99), high=(99, 99)):
    """Takes over what was heaped up with the ruins' kit, kept within the walls."""
    points = np.concatenate(works.points)
    points[:, 2] = np.maximum(points[:, 2], -.05)
    points[:, :2] = np.clip(points[:, :2], low, high)
    for i, f in enumerate(works.faces):
        q = points[list(f)]
        PARTS.append((q, [tuple(range(len(f)))], works.names[works.kinds[i]], works.crease[i], works.clean[i]))


def shaped(parts, names, narrow=.12):
    """Splits a node's parts into triangles with their directions."""
    joined = bpy.data.meshes.new('built')
    points, faces, kinds, crease, clean, start = [], [], [], [], [], 0
    chance = np.random.default_rng(6)
    for p, f, material, bend, soil in parts:
        points.append(p)
        faces += [tuple(i + start for i in q) for q in f]
        kinds += [names.index(material)] * len(f)
        crease += [bend] * len(f)
        clean += [soil * chance.uniform(.90, 1.06)] * len(f)
        start += len(p)
    joined.from_pydata(np.concatenate(points).tolist(), [], faces)
    joined.polygons.foreach_set('material_index', kinds)
    joined.attributes.new('bend', 'FLOAT', 'FACE').data.foreach_set('value', np.radians(crease).astype(np.float32))
    joined.attributes.new('clean', 'FLOAT', 'FACE').data.foreach_set('value', np.float32(clean))
    work = bmesh.new()
    work.from_mesh(joined)
    layer = work.faces.layers.float['bend']
    bmesh.ops.remove_doubles(work, verts=work.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(work, dist=.0005, edges=work.edges)
    for edge in work.edges:
        edge.smooth = len(edge.link_faces) == 2 and edge.calc_face_angle(0) < min(f[layer] for f in edge.link_faces)
    for f in work.faces:
        f.smooth = True
    bmesh.ops.triangulate(work, faces=work.faces)
    work.to_mesh(joined)
    work.free()
    count = len(joined.polygons)
    v, f, n = np.empty(len(joined.vertices) * 3, np.float32), np.empty(count * 3, np.int32), np.empty(count * 9, np.float32)
    kind, clean = np.empty(count, np.int32), np.empty(count, np.float32)
    joined.vertices.foreach_get('co', v)
    joined.polygons.foreach_get('vertices', f)
    joined.corner_normals.foreach_get('vector', n)
    joined.polygons.foreach_get('material_index', kind)
    joined.attributes['clean'].data.foreach_get('value', clean)
    bpy.data.meshes.remove(joined)
    v, f, n = v.reshape(-1, 3).astype(float), f.reshape(-1, 3), n.reshape(-1, 3, 3).astype(float)
    e = np.stack([np.linalg.norm(v[f[:, (i + 1) % 3]] - v[f[:, i]], axis=1) for i in range(3)], 1)
    area = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)
    worn = np.repeat(np.clip(1.0 - area / np.maximum(e.max(1), 1e-6) / narrow, .10, .85)[:, None], 3, 1)
    return v, f, n, kind, worn, clean


LATE = []                                                                     # what else is made before a model is saved


def finish(title, reach=3., eyes=(), aims=((-1, 1),) * 3, narrow=.12, weather=None, scale=1., shift=(0, 0, 0), stray=.5):
    """Paints all nodes together, so that each darkens the next, and makes them. The eyes look for faces that show their backs.
    Small things are built large and high up, and brought to size and place by scale and shift.
    Edges narrower than the given width are rubbed bare; weather may change shade and wear by place, direction and material."""
    names = []
    for node in NODES:
        for name in [p[2] for p in node['parts']] + [s[4] for s in node['sculpted']]:
            if name not in names:
                names.append(name)
    built, start = [], 0
    for node in NODES:
        v, f, n, kind, worn, clean = shaped(node['parts'], names, narrow) if node['parts'] else (np.zeros((0, 3)), np.zeros((0, 3), int), np.zeros((0, 3, 3)), np.zeros(0, int), np.zeros((0, 3)), np.zeros(0))
        for pv, pf, pn, bulge, material in node['sculpted']:
            f = np.concatenate([f, pf + len(v)])
            v, n = np.concatenate([v, pv]), np.concatenate([n, pn[pf]])
            kind = np.concatenate([kind, np.full(len(pf), names.index(material))])
            clean = np.concatenate([clean, np.ones(len(pf))])
            worn = np.concatenate([worn, np.clip(.24 + bulge[pf] * 1.1, 0, 1)])
        q = np.sort(f, 1)                                                     # thinning leaves a few folded or doubled triangles behind
        _, which, count = np.unique(q, axis=0, return_inverse=True, return_counts=True)
        sound = (q[:, 0] != q[:, 1]) & (q[:, 1] != q[:, 2]) & (count[which.ravel()] == 1)
        built.append((v, *(a[sound] for a in (f, n, kind, worn, clean))))
    everything = np.concatenate([b[0] for b in built])
    offsets = np.cumsum([0] + [len(b[0]) for b in built])
    faces = np.concatenate([b[1] + o for b, o in zip(built, offsets)])
    n, kind = np.concatenate([b[2] for b in built]), np.concatenate([b[3] for b in built])
    worn, clean = np.concatenate([b[4] for b in built]), np.concatenate([b[5] for b in built])
    backs(everything, faces, kind, names, eyes, aims, stray)
    corners = everything[faces]
    inward = corners.mean(1, keepdims=True) - corners
    size = np.linalg.norm(inward, axis=2, keepdims=True)
    at = corners + inward * np.minimum(.12, .05 / np.maximum(size, 1e-6)) + n * .012
    keys = np.concatenate([np.round(corners * 300), np.round(n * 6)], 2).reshape(-1, 6).astype(np.int64)
    _, first, back = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    light = STONES['daylight'](everything, faces, at.reshape(-1, 3)[first], n.reshape(-1, 3)[first], 30, reach)[back.ravel()].reshape(-1, 3)
    noise, x, y, z = STONES['noise'], corners[..., 0], corners[..., 1], corners[..., 2]
    upright = np.clip(1 - np.abs(n[..., 2]) * 1.4, 0, 1)
    side = np.where(np.abs(n[..., 0]) > np.abs(n[..., 1]), y, x)
    streak = noise(side * 2.7 + 40, z * .16 + 9) * .6 + noise(side * 7.1 + 80, z * .33 + 30) * .4
    shade = np.clip((light - .10) / .72, 0, 1) ** .9
    shade *= 1 - upright * .40 * np.clip(streak * 1.7 - .45, 0, 1)
    shade *= 1 - .30 * np.clip(noise(x * .35 + y * .35 + 100, z * .22 + 50) * 1.8 - .7, 0, 1)
    shade *= clean[:, None]
    worn = np.clip(worn * (.35 + .65 * light) + .25 * np.clip(n[..., 2], 0, 1), 0, 1)
    if weather is not None:
        shade, worn = (np.clip(q, 0, 1) for q in weather(corners, n, np.array(names, object)[kind], shade, worn, light))
    colour = np.stack([shade, worn, light, np.ones_like(shade)], -1)
    flat = np.abs(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])).argmax(1)[:, None]
    chart = np.stack([np.where(flat == 0, y, x), np.where(flat == 2, y, z)], -1)
    chart = chart * scale
    materials, total, start = {name: plain(name) for name in names}, 0, 0
    for node, (v, f, *_) in zip(NODES, built):
        rows = slice(start, start + len(f))
        start += len(f)
        mesh = bpy.data.meshes.new(node['name'])
        mesh.from_pydata(((v - node['origin']) * scale).tolist(), [], f.tolist())
        used = [i for i in range(len(names)) if (kind[rows] == i).any()]
        for i in used:
            mesh.materials.append(materials[names[i]])
        mesh.polygons.foreach_set('material_index', np.array([used.index(k) for k in kind[rows]], np.int32))
        mesh.polygons.foreach_set('use_smooth', [True] * len(f))
        mesh.uv_layers.new(name='UVMap').data.foreach_set('uv', chart[rows].astype(np.float32).ravel())
        paint = colour[rows]
        if 'lamp_glow' in names:                                              # what glows carries its own colour
            lit = kind[rows] == names.index('lamp_glow')
            paint[lit] = np.concatenate([(node['tint'] or flame)(corners[rows][lit]), np.ones((lit.sum(), 3, 1))], 2)
        mesh.color_attributes.new('Color', 'FLOAT_COLOR', 'CORNER').data.foreach_set('color', paint.astype(np.float32).ravel())
        mesh.normals_split_custom_set(n[rows].reshape(-1, 3).tolist())
        thing = bpy.data.objects.new(node['name'], mesh)
        thing.location = (node['origin'] - np.array(shift)) * scale
        for key, value in node['extras'].items():
            thing[key] = value
        bpy.context.collection.objects.link(thing)
        total += len(f)
        if len(f) > 900:
            print('NODE', node['name'], len(f), 'origin', node['origin'].round(2))
    print('TRIANGLES', total, 'NODES', len(NODES), {name: int((kind == i).sum()) for i, name in enumerate(names)})
    print('BOUNDS', everything.min(0).round(2), everything.max(0).round(2), flush=True)
    for more in LATE:
        more()
    if 'final' in ARGUMENTS:
        bpy.context.preferences.filepaths.save_version = 0
        os.makedirs(FILMS, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(FILMS, title + '.blend'), compress=True)
        bpy.ops.export_scene.gltf(filepath=os.path.join(PROPS, title + '.glb'), export_yup=True, export_extras=True, export_vertex_color='ACTIVE', export_all_vertex_colors=True)


def flame(p):
    return np.broadcast_to(np.array([1., .62, .22]), p.shape)


def backs(v, f, kind, names, eyes, aims, stray):
    tree, chance, wrong = BVHTree.FromPolygons(v.tolist(), f.tolist()), np.random.default_rng(3), {}
    for i in range(60000 if len(eyes) else 0):
        eye = Vector(np.array(eyes[i % len(eyes)]) + chance.normal(0, stray, 3))
        way = (Vector([chance.uniform(*a) for a in aims]) - eye).normalized()
        at, normal, q, _ = tree.ray_cast(eye, way)
        if at is not None and normal.dot(way) > .02:
            wrong.setdefault((names[kind[q]], *(int(round(c)) for c in at)), []).append(q)
    print('BEHIND', sum(map(len, wrong.values())), sorted(((len(w), k) for k, w in wrong.items()), reverse=True)[:10], flush=True)


def plain(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    surface = m.node_tree.nodes['Principled BSDF']
    surface.inputs['Base Color'].default_value = (*COLOURS[name], 1)
    surface.inputs['Roughness'].default_value = .3 if name == 'lamp_glow' else .85
    m.use_backface_culling = True
    return m


# ---------------------------------------------------------------------------------------------------------------------
# Pictures.
# ---------------------------------------------------------------------------------------------------------------------

def pictures(title, views, lamps, sky=.12):
    """A view: where to look, from where, lens, size. A lamp: place, watts, colour, size."""
    if 'renders' not in ARGUMENTS:
        return
    asked = ARGUMENTS[ARGUMENTS.index('renders') + 1:]
    asked = asked[0].split(',') if asked else list(views)
    ruinkit.MATERIALS.update(COLOURS)
    holder = bpy.data.objects.new(title, bpy.data.meshes.new(title))
    for m in bpy.data.materials:
        if m.name != 'lamp_glow':
            holder.data.materials.append(m)
            continue
        tree = m.node_tree
        paint, surface = tree.nodes.new('ShaderNodeVertexColor'), tree.nodes['Principled BSDF']
        tree.links.new(paint.outputs[0], surface.inputs['Base Color'])
        tree.links.new(paint.outputs[0], surface.inputs['Emission Color'])
        surface.inputs['Emission Strength'].default_value = 1.5
    bpy.context.collection.objects.link(holder)
    ruinkit.preview(title)
    scene = bpy.context.scene
    scene.render.engine, scene.eevee.taa_render_samples, scene.eevee.use_raytracing = 'BLENDER_EEVEE', 32, True
    scene.view_settings.view_transform, scene.view_settings.look = 'AgX', 'AgX - Medium High Contrast'
    scene.render.image_settings.file_format, scene.render.image_settings.quality = 'JPEG', 88
    scene.world = bpy.data.worlds.new('sky')
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes['Background']
    background.inputs[0].default_value, background.inputs[1].default_value = (.55, .56, .60, 1), sky
    for place, watts, colour, size in lamps:
        lamp = bpy.data.lights.new('lamp', 'POINT')
        lamp.energy, lamp.color, lamp.shadow_soft_size = watts, colour, size
        thing = bpy.data.objects.new('lamp', lamp)
        thing.location = place
        bpy.context.collection.objects.link(thing)
    camera = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    for name in asked:
        look, eye, lens, size = views[name]
        camera.data.lens, camera.location = lens, eye
        camera.rotation_euler = (Vector(look) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.filepath = os.path.join(PICTURES, f'{title}_{name}.jpg')
        bpy.ops.render.render(write_still=True)
