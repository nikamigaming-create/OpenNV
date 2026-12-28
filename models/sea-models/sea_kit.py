"""What the ship, the rig and the quay share: the steelwork of the vaults, surfaces with painted pictures of our own, lettering,
shade without a floor under the sea, and pictures in the light of the two films.

Metres, Z up, the front looks along -Y, which the export turns into +Z.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from steel_kit import *                                                       # noqa: E402,F403
import steel_kit                                                              # noqa: E402
from ruinkit import noise3                                                    # noqa: E402,F401

WORK = os.path.join(HERE, 'work')
os.makedirs(WORK, exist_ok=True)
os.makedirs(PICTURES, exist_ok=True)
CHARTED = {'screen'}                                                          # materials without a picture that keep the places given to them, 0 to 1
PAINTED = {}                                                                  # materials with a picture of their own: file stem
FRAMES = {}                                                                   # nodes that lie turned: name, and the frame their own axes follow
PARENTS = {}                                                                  # nodes that hang on another
bpy.ops.wm.read_factory_settings(use_empty=True)


def textured(points, faces, material, uv, crease=40, toward=None, away=None):
    """A part that carries the places of its points on a painted picture."""
    put(points, faces, material, away, toward, crease)
    PARTS[-1] = (*PARTS[-1], np.asarray(uv, float).reshape(-1, 2))


def net(p, uv, material, toward=None, away=None, crease=40, flip=False):
    """A grid of points as a skin with a picture."""
    n, m = p.shape[:2]
    f = [(i * m + k, i * m + k + 1, (i + 1) * m + k + 1, (i + 1) * m + k) for i in range(n - 1) for k in range(m - 1)]
    textured(p.reshape(-1, 3), [q[::-1] for q in f] if flip else f, material, uv.reshape(-1, 2), crease, toward, away)


def beam(a, b, wide, deep, material, up=(0, 0, 1), kind='I', lids=True):
    """A rolled section between two places: I, H (thick), C, L, T or a box."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    way = (b - a) / np.linalg.norm(b - a)
    if abs(way @ np.asarray(up, float)) > .97:
        up = (1., 0, 0) if abs(way[0]) < .9 else (0, 1., 0)
    side = np.cross(way, up)
    side /= np.linalg.norm(side)
    top = np.cross(side, way)
    h, d = wide / 2, deep / 2
    t, f = max(.006, wide * .07), max(.008, deep * .07)
    shapes = {'I': ((-h, -d), (h, -d), (h, -d + f), (t, -d + f), (t, d - f), (h, d - f), (h, d), (-h, d), (-h, d - f), (-t, d - f), (-t, -d + f), (-h, -d + f)),
              'C': ((-h, -d), (h, -d), (h, -d + f), (-h + 2 * t, -d + f), (-h + 2 * t, d - f), (h, d - f), (h, d), (-h, d)),
              'L': ((-h, -d), (h, -d), (h, -d + f), (-h + 2 * t, -d + f), (-h + 2 * t, d), (-h, d)),
              'box': ((-h, -d), (h, -d), (h, d), (-h, d))}
    loft([[p + side * u + top * v for u, v in shapes[kind]] for p in (a, b)], material, lids, lids, crease=20)


def rod(a, b, r, material, sides=6):
    tube([a, b], r, material, sides)


def railing(points, high=1.05, bars=3, each=1.5, material='gun_rust', r=.021, seed=0, broken=.0, sides=4):
    """An open rail along a line on a deck; here and there a bar is bent or gone."""
    pick = np.random.default_rng(seed + 5)
    p = np.asarray(points, float)
    long = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    n = max(1, int(round(long[-1] / each)))
    marks = np.linspace(0, long[-1], n + 1)
    at = np.stack([np.interp(marks, long, p[:, i]) for i in range(3)], 1)
    lean = pick.normal(0, .012, (n + 1, 3)) * (1, 1, 0)
    gone = pick.random(n) < broken
    for i, q in enumerate(at):
        tube([q, q + lean[i] + (0, 0, high)], r, material, 3)
    corner = [i for i in range(1, len(p) - 1)]
    for b in range(bars):
        h = high * (b + 1) / bars
        run = []
        for i in range(n + 1):
            run.append(at[i] + lean[i] * (b + 1) / bars + (0, 0, h))
            if i < n:
                run += [p[c] + (0, 0, h) for c in corner if marks[i] + .02 < long[c] < marks[i + 1] - .02]
            if i < n and gone[i] and b != bars - 1 or i == n:
                if len(run) > 1:
                    tube(run, r * (1.15 if b == bars - 1 else .9), material, sides if b == bars - 1 else 3)
                run = []
    return at


def ladder(foot, top, out, material='gun_rust', wide=.42, each=.32, r=.018, cage=False):
    """An upright iron ladder; out is the way it stands off."""
    foot, top, out = (np.asarray(q, float) for q in (foot, top, out))
    way = (top - foot) / np.linalg.norm(top - foot)
    across = np.cross(way, out)
    across /= np.linalg.norm(across)
    for s in (-1, 1):
        beam(foot + across * s * wide / 2, top + across * s * wide / 2, .012 * 2, .055, material, up=out, kind='box')
    for t in np.arange(each, np.linalg.norm(top - foot), each):
        tube([foot + way * t - across * wide / 2, foot + way * t + across * wide / 2], r * .8, material, 4)
    if cage:
        for t in np.arange(2.2, np.linalg.norm(top - foot) + .01, .9):
            a = np.radians(np.linspace(0, 180, 9))
            tube([foot + way * t + across * wide * .82 * math.cos(q) + out * .72 * math.sin(q) for q in a], .013, material, 4)
        for q in np.radians((30, 70, 110, 150)):
            c = across * wide * .82 * math.cos(q) + out * .72 * math.sin(q)
            tube([foot + way * 2.2 + c, top + c], .011, material, 4)


def stairs(foot, top, wide, material='gun_rust', tread='steel_dark', rails=True):
    """A steep ship's stair between two places."""
    foot, top = np.asarray(foot, float), np.asarray(top, float)
    flat = (top - foot) * (1, 1, 0)
    across = np.cross(flat / np.linalg.norm(flat), (0, 0, 1.))
    n = max(2, int(round((top - foot)[2] / .24)))
    for s in (-1, 1):
        beam(foot + across * s * wide / 2, top + across * s * wide / 2, .03, .22, material, kind='box')
        if rails:
            up = np.array([0, 0, .95])
            tube([foot + across * s * wide / 2, foot + across * s * wide / 2 + up, top + across * s * wide / 2 + up, top + across * s * wide / 2], .021, material, 5)
            tube([foot + across * s * wide / 2 + up * .5, top + across * s * wide / 2 + up * .5], .016, material, 5)
    turn = math.degrees(math.atan2(flat[1], flat[0]))
    held, LEVEL[0] = LEVEL[0], 2
    for i in range(1, n):
        box(foot + (top - foot) * i / n, (.12, wide / 2 - .01, .018), tread, turned(z=turn))
    LEVEL[0] = held


def lattice(a, b, wide, deep, bays, chord, brace, material, up=(0, 0, 1), end=None, sides=5, taper=None):
    """A latticed boom or mast between two places: four chords and crossing braces. End gives its width and depth at the far end."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    way = (b - a) / np.linalg.norm(b - a)
    if abs(way @ np.asarray(up, float)) > .97:
        up = (0, -1., 0)
    side = np.cross(way, up)
    side /= np.linalg.norm(side)
    top = np.cross(side, way)
    end = end or (wide, deep)
    size = taper or (lambda t: (wide + (end[0] - wide) * t, deep + (end[1] - deep) * t))
    corner = lambda t, i: a + (b - a) * t + side * (size(t)[0] / 2) * (-1, 1, 1, -1)[i] + top * (size(t)[1] / 2) * (-1, -1, 1, 1)[i]
    ts = np.linspace(0, 1, bays + 1)
    for i in range(4):
        tube([corner(t, i) for t in (ts if taper else (0, 1))], chord, material, sides + 1)
    for k, (s, t) in enumerate(zip(ts[:-1], ts[1:])):
        for i in range(4):
            j = (i + 1) % 4
            first, last = (i, j) if (k + i) % 2 else (j, i)
            tube([corner(s, first), corner(t, last)], brace, material, sides - 1)
            tube([corner(t, i), corner(t, j)], brace, material, sides - 1)
    return corner


FONT = [None]


def letters(words, high, bold=.02, gap=1.05, middle=True):
    """Words as flat triangles, drawn with the type that comes with Blender. Gives points and faces."""
    if FONT[0] is None:
        path = os.path.join(bpy.utils.system_resource('DATAFILES'), 'fonts', 'Inter.woff2')
        FONT[0] = bpy.data.fonts.load(path)
    curve_ = bpy.data.curves.new('words', 'FONT')
    curve_.body, curve_.font, curve_.size, curve_.offset, curve_.space_character = words, FONT[0], 1., bold, gap
    curve_.resolution_u, curve_.fill_mode = 3, 'FRONT'
    if middle:
        curve_.align_x = 'CENTER'
    thing = bpy.data.objects.new('words', curve_)
    bpy.context.collection.objects.link(thing)
    mesh = thing.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    v, f = np.array([q.co[:] for q in mesh.vertices]), [tuple(p.vertices) for p in mesh.polygons]
    bpy.data.objects.remove(thing)
    bpy.data.curves.remove(curve_)
    v = v[:, :2] * high / .73
    return v, f


def written(words, at, high, base, material, bold=.02, middle=True, gap=1.05):
    """Painted words on the surface in hand."""
    v, f = letters(words, high, bold, gap, middle)
    put(np.c_[v + at, np.full(len(v), base)], f, material, toward=(at[0], at[1], base + 500), crease=20)


# ---------------------------------------------------------------------------------------------------------------------
# Into meshes.
# ---------------------------------------------------------------------------------------------------------------------

def shaped(parts, names, narrow=.12):
    """Splits a node's parts into triangles with their directions, and keeps the places on their pictures."""
    joined = bpy.data.meshes.new('built')
    points, faces, kinds, crease, clean, own, start = [], [], [], [], [], [], 0
    chance = np.random.default_rng(6)
    for p, f, material, bend, soil, *uv in parts:
        points.append(p)
        faces += [tuple(i + start for i in q) for q in f]
        kinds += [names.index(material)] * len(f)
        crease += [bend] * len(f)
        clean += [soil * chance.uniform(.90, 1.06)] * len(f)
        where = np.concatenate([np.asarray(q, int) for q in f])
        own.append(uv[0][where] if uv else np.zeros((len(where), 2)))
        start += len(p)
    joined.from_pydata(np.concatenate(points).tolist(), [], faces)
    joined.polygons.foreach_set('material_index', kinds)
    joined.uv_layers.new(name='own').data.foreach_set('uv', np.concatenate(own).astype(np.float32).ravel())
    joined.attributes.new('bend', 'FLOAT', 'FACE').data.foreach_set('value', np.radians(crease).astype(np.float32))
    joined.attributes.new('clean', 'FLOAT', 'FACE').data.foreach_set('value', np.float32(clean))
    work = bmesh.new()
    work.from_mesh(joined)
    layer = work.faces.layers.float['bend']
    bmesh.ops.remove_doubles(work, verts=work.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(work, dist=.0004, edges=work.edges)
    for edge_ in work.edges:
        edge_.smooth = len(edge_.link_faces) == 2 and edge_.calc_face_angle(0) < min(f[layer] for f in edge_.link_faces)
    for f in work.faces:
        f.smooth = True
    bmesh.ops.triangulate(work, faces=work.faces)
    work.to_mesh(joined)
    work.free()
    count = len(joined.polygons)
    v, f, n = np.empty(len(joined.vertices) * 3, np.float32), np.empty(count * 3, np.int32), np.empty(count * 9, np.float32)
    kind, clean, own = np.empty(count, np.int32), np.empty(count, np.float32), np.empty(count * 6, np.float32)
    joined.vertices.foreach_get('co', v)
    joined.polygons.foreach_get('vertices', f)
    joined.corner_normals.foreach_get('vector', n)
    joined.polygons.foreach_get('material_index', kind)
    joined.attributes['clean'].data.foreach_get('value', clean)
    joined.uv_layers['own'].data.foreach_get('uv', own)
    bpy.data.meshes.remove(joined)
    v, f, n = v.reshape(-1, 3).astype(float), f.reshape(-1, 3), n.reshape(-1, 3, 3).astype(float)
    e = np.stack([np.linalg.norm(v[f[:, (i + 1) % 3]] - v[f[:, i]], axis=1) for i in range(3)], 1)
    area = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)
    worn = np.repeat(np.clip(1.0 - area / np.maximum(e.max(1), 1e-6) / narrow, .10, .85)[:, None], 3, 1)
    q = np.sort(f, 1)
    _, which, many = np.unique(q, axis=0, return_inverse=True, return_counts=True)
    sound = (q[:, 0] != q[:, 1]) & (q[:, 1] != q[:, 2]) & (many[which.ravel()] == 1) & (area > 1e-9)
    return v, *(a[sound] for a in (f, n, kind, worn, clean, own.reshape(-1, 3, 2)))


def daylight(points, faces, at, normals, rays, reach, floor=None):
    """How much of the open air each corner sees, from 0 to 1; there is a floor only where one is given."""
    if floor is not None:
        g = len(points)
        points = np.concatenate([points, [(-300, -300, floor), (300, -300, floor), (300, 300, floor), (-300, 300, floor)]])
        faces = np.concatenate([faces, [(g, g + 1, g + 2), (g, g + 2, g + 3)]])
    tree = BVHTree.FromPolygons(points.tolist(), faces.tolist())
    k = np.arange(rays) + .5
    z, a = np.sqrt(1 - k / rays), np.pi * (1 + 5 ** .5) * k
    r = np.sqrt(1 - z * z)
    cone = np.stack([r * np.cos(a), r * np.sin(a), z], 1)
    up = np.where(np.abs(normals[:, 2:]) < .9, [[0, 0, 1.]], [[1., 0, 0]])
    side_ = np.cross(normals, up)
    side_ /= np.linalg.norm(side_, axis=1, keepdims=True)
    other = np.cross(normals, side_)
    dark = np.zeros(len(at))
    cast, places = tree.ray_cast, [Vector(p) for p in at.tolist()]
    for c in cone:
        ways = (side_ * c[0] + other * c[1] + normals * c[2]).tolist()
        for i, w in enumerate(ways):
            hit = cast(places[i], w, reach)[3]
            if hit is not None:
                dark[i] += (1 - hit / reach) ** .6
    return 1 - dark / rays


def picture(name, stem, size=None):
    """Loads one painted picture and packs it."""
    path = os.path.join(WORK, f'{stem}.jpg')
    image = bpy.data.images.load(path)
    image.name = name
    image.pack()
    return image


def plain(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True
    tree = m.node_tree
    surface = tree.nodes['Principled BSDF']
    if name not in PAINTED:
        surface.inputs['Base Color'].default_value = (*COLOURS[name], 1)
        surface.inputs['Roughness'].default_value = .3 if name.startswith(('lamp_glow', 'screen')) else .85
        return m
    stem_ = PAINTED[name]
    new, link = tree.nodes.new, tree.links.new
    colour = new('ShaderNodeTexImage')
    colour.image = picture(name + '_colour', stem_ + '_colour')
    link(colour.outputs['Color'], surface.inputs['Base Color'])
    bumps = new('ShaderNodeTexImage')
    bumps.image = picture(name + '_normal', stem_ + '_normal')
    bumps.image.colorspace_settings.name = 'Non-Color'
    turn = new('ShaderNodeNormalMap')
    link(bumps.outputs['Color'], turn.inputs['Color'])
    link(turn.outputs[0], surface.inputs['Normal'])
    rough = new('ShaderNodeTexImage')
    rough.image = picture(name + '_orm', stem_ + '_orm')
    rough.image.colorspace_settings.name = 'Non-Color'
    split = new('ShaderNodeSeparateColor')
    link(rough.outputs['Color'], split.inputs[0])
    link(split.outputs['Green'], surface.inputs['Roughness'])
    link(split.outputs['Blue'], surface.inputs['Metallic'])
    return m


def finish(title, reach=3., narrow=.12, weather=None, rays=24, floor=None, eyes=(), aims=((-1, 1),) * 3, stray=.5, only=None, after=None):
    """Paints all nodes together, so that each darkens the next, and makes them. Nodes named in only are shaded by themselves."""
    names = []
    for node in NODES:
        for q in node['parts']:
            if q[2] not in names:
                names.append(q[2])
    built = [shaped(node['parts'], names, narrow) for node in NODES]
    everything = np.concatenate([b[0] for b in built])
    offsets = np.cumsum([0] + [len(b[0]) for b in built])
    faces = np.concatenate([b[1] + o for b, o in zip(built, offsets)])
    n, kind, worn, clean, own = (np.concatenate([b[i] for b in built]) for i in range(2, 7))
    if len(eyes):
        nave_kit.backs(everything, faces, kind, names, eyes, aims, stray)
    corners = everything[faces]
    inward = corners.mean(1, keepdims=True) - corners
    size = np.linalg.norm(inward, axis=2, keepdims=True)
    at = corners + inward * np.minimum(.12, .05 / np.maximum(size, 1e-6)) + n * .012
    keys = np.concatenate([np.round(corners * 200), np.round(n * 5)], 2).reshape(-1, 6).astype(np.int64)
    _, first, back = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    print('SHADING', len(first), flush=True)
    light = daylight(everything, faces, at.reshape(-1, 3)[first], n.reshape(-1, 3)[first], rays if 'final' in ARGUMENTS else 8, reach, floor)[back.ravel()].reshape(-1, 3)
    shade = np.clip((light - .10) / .74, 0, 1) ** .9
    kinds = np.array(names, object)[kind]
    blotch = np.clip(noise3(corners, 3.1) * .7 + noise3(corners + 40, 1.1) * .5, -1, 1)
    shade *= 1 - .22 * np.clip(blotch, 0, 1)
    shade *= clean[:, None]
    worn = np.clip(worn * (.35 + .65 * light) + .25 * np.clip(n[..., 2], 0, 1), 0, 1)
    if weather is not None:
        shade, worn = (np.clip(q, 0, 1) for q in weather(corners, n, kinds, shade, worn, light))
    group = back.ravel()                                                      # corners that meet share one shade, so the file stays small
    many = np.bincount(group)
    shade, worn, light = (np.round((np.bincount(group, q.ravel()) / many)[group].reshape(-1, 3) * 64) / 64 for q in (shade, worn, light))
    colour = np.stack([shade, worn, light, np.ones_like(shade)], -1)
    pictured = np.isin(kinds, list(PAINTED))
    grey = .40 + .60 * shade
    colour[pictured] = np.stack([grey, grey, grey, np.ones_like(grey)], -1)[pictured]
    flat = np.abs(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])).argmax(1)[:, None]
    chart = np.stack([np.where(flat == 0, corners[..., 1], corners[..., 0]), np.where(flat == 2, corners[..., 1], corners[..., 2])], -1)
    chart = np.round(chart * 128) / 128                                       # short numbers pack well
    charted = pictured | np.isin(kinds, list(CHARTED))
    chart[charted] = np.round(own[charted] * 65536) / 65536
    materials, total, start = {name: plain(name) for name in names}, 0, 0
    for node, b in zip(NODES, built):
        v, f = b[0], b[1]
        rows = slice(start, start + len(f))
        start += len(f)
        mesh = bpy.data.meshes.new(node['name'])
        turn = FRAMES[node['name']].turn if node['name'] in FRAMES else np.eye(3)
        mesh.from_pydata((np.round((v - node['origin']) @ turn * 4096) / 4096).tolist(), [], f.tolist())
        used = [i for i in range(len(names)) if (kind[rows] == i).any()]
        for i in used:
            mesh.materials.append(materials[names[i]])
        mesh.polygons.foreach_set('material_index', np.array([used.index(k) for k in kind[rows]], np.int32))
        mesh.polygons.foreach_set('use_smooth', [True] * len(f))
        mesh.uv_layers.new(name='UVMap').data.foreach_set('uv', chart[rows].astype(np.float32).ravel())
        paint = colour[rows]
        lit = np.array([str(k).startswith(('lamp_glow', 'screen')) for k in kinds[rows]], bool)       # what glows carries its own colour
        if lit.any():
            paint[lit] = np.concatenate([(node['tint'] or flame)(corners[rows][lit]), np.ones((lit.sum(), 3, 1))], 2)
        mesh.color_attributes.new('Color', 'FLOAT_COLOR', 'CORNER').data.foreach_set('color', paint.astype(np.float32).ravel())
        mesh.normals_split_custom_set((n[rows].reshape(-1, 3) @ turn).tolist())
        thing = bpy.data.objects.new(node['name'], mesh)
        thing.matrix_world = Matrix.Translation(Vector(node['origin'])) @ Matrix(turn.tolist()).to_4x4()
        if node['name'] in PARENTS:
            holder = bpy.data.objects[PARENTS[node['name']]]
            thing.parent = holder
            thing.matrix_parent_inverse = Matrix.Identity(4)
            thing.matrix_basis = Matrix.Translation(-holder.location) @ thing.matrix_basis
        for key, value in node['extras'].items():
            thing[key] = value
        bpy.context.collection.objects.link(thing)
        total += len(f)
        low, high = v[f].reshape(-1, 3).min(0), v[f].reshape(-1, 3).max(0)
        game = lambda p: [round(float(p[0]), 2), round(float(p[2]), 2), round(float(-p[1]), 2)]
        print('NODE', node['name'], len(f), 'at', game(node['origin']), 'from', game(low), 'to', game(high))
    print('TRIANGLES', total, 'NODES', len(NODES), {name: int((kind == i).sum()) for i, name in enumerate(names)})
    if after:                                                                 # what is done with the finished nodes before they are written
        after()
    if 'final' in ARGUMENTS:
        bpy.context.preferences.filepaths.save_version = 0
        os.makedirs(FILMS, exist_ok=True)
        blend_, glb = os.path.join(FILMS, title + '.blend'), os.path.join(PROPS, title + '.glb')
        bpy.ops.wm.save_as_mainfile(filepath=blend_, compress=True)
        bpy.ops.export_scene.gltf(filepath=glb, export_yup=True, export_extras=True, export_vertex_color='ACTIVE', export_all_vertex_colors=True, export_image_format='AUTO')
        print('FILES', round(os.path.getsize(blend_) / 1e6, 1), 'MB blend', round(os.path.getsize(glb) / 1e6, 1), 'MB glb', flush=True)


# ---------------------------------------------------------------------------------------------------------------------
# Pictures in the light of the films.
# ---------------------------------------------------------------------------------------------------------------------

def dress():
    steel_kit.dress()
    for m in bpy.data.materials:                                              # painted pictures take the shade of the mesh too, as the game does
        if m.name in PAINTED:
            tree = m.node_tree
            surface = tree.nodes['Principled BSDF']
            link = surface.inputs['Base Color'].links[0]
            shade, mix = tree.nodes.new('ShaderNodeVertexColor'), tree.nodes.new('ShaderNodeMix')
            mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
            mix.inputs[0].default_value = 1
            source = link.from_socket
            tree.links.new(source, mix.inputs[6])
            tree.links.new(shade.outputs[0], mix.inputs[7])
            tree.links.new(mix.outputs[2], surface.inputs['Base Color'])


SKIES = {  # low, middle and high sky, strength; sun: from where (game directions), colour, strength; exposure
    'day': ((.62, .66, .70), (.42, .52, .66), (.20, .32, .52), .75, (-.5, .62, .55), (1., .95, .86), 3.2, 0.),
    'sunset': ((1.3, .42, .10), (.62, .24, .14), (.10, .11, .22), .62, (.86, .16, .42), (1., .50, .20), 4.4, .1),
    'behind': ((1.6, .50, .10), (.62, .22, .12), (.10, .10, .20), .8, (-.1, .06, -1.), (1., .46, .16), 5.5, 0.),
    'night': ((.05, .07, .11), (.03, .042, .075), (.012, .018, .04), .9, (-.55, .30, .75), (.55, .68, 1.), 1.1, 1.3),
    'dark': ((.012, .016, .026), (.006, .008, .016), (.003, .004, .009), .5, (-.6, .55, .5), (.55, .68, 1.), .06, 0.),
    'deep': ((.006, .035, .04), (.015, .07, .075), (.05, .20, .20), 1.6, (-.5, .35, -.7), (.45, .9, .85), 2.6, .9),
}


def photograph(title, views, lamps=(), water=True, samples=24, spots=()):
    """A view: eye and aim in the game's own directions, upright angle of view, size, and the light it is seen in."""
    if 'renders' not in ARGUMENTS:
        return
    asked = ARGUMENTS[ARGUMENTS.index('renders') + 1:]
    asked = asked[0].split(',') if asked else list(views)
    dress()
    scene = bpy.context.scene
    scene.render.engine, scene.eevee.taa_render_samples, scene.eevee.use_raytracing = 'BLENDER_EEVEE', samples, True
    if 'cycles' in ARGUMENTS:
        scene.render.engine, scene.cycles.samples, scene.cycles.device, scene.cycles.use_denoising = 'CYCLES', 40, 'CPU', True
        scene.render.resolution_percentage = 60
    scene.view_settings.view_transform, scene.view_settings.look = 'AgX', 'AgX - Medium High Contrast'
    scene.render.image_settings.file_format, scene.render.image_settings.quality = 'JPEG', 88
    game = lambda p: Vector((p[0], -p[2], p[1]))
    scene.world = bpy.data.worlds.new('sky')
    scene.world.use_nodes = True
    tree = scene.world.node_tree
    background = tree.nodes['Background']
    ramp, split, spot = tree.nodes.new('ShaderNodeValToRGB'), tree.nodes.new('ShaderNodeSeparateXYZ'), tree.nodes.new('ShaderNodeNewGeometry')
    tree.links.new(spot.outputs['Incoming'], split.inputs[0])
    flip = tree.nodes.new('ShaderNodeMath')
    flip.operation = 'MULTIPLY'
    flip.inputs[1].default_value = -1
    tree.links.new(split.outputs[2], flip.inputs[0])
    tree.links.new(flip.outputs[0], ramp.inputs[0])
    tree.links.new(ramp.outputs[0], background.inputs[0])
    ramp.color_ramp.elements.new(.22)
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.angle = math.radians(.8)
    bpy.context.collection.objects.link(sun)
    for place, watts, colour, size in lamps:
        lamp = bpy.data.lights.new('lamp', 'POINT')
        lamp.energy, lamp.color, lamp.shadow_soft_size = watts, colour, size
        thing = bpy.data.objects.new('lamp', lamp)
        thing.location = game(place)
        bpy.context.collection.objects.link(thing)
    for place, aim, watts, colour, angle in spots:
        lamp = bpy.data.lights.new('spot', 'SPOT')
        lamp.energy, lamp.color, lamp.spot_size, lamp.spot_blend, lamp.shadow_soft_size = watts, colour, math.radians(angle), .4, .2
        thing = bpy.data.objects.new('spot', lamp)
        thing.location = game(place)
        thing.rotation_euler = (game(aim) - game(place)).to_track_quat('-Z', 'Y').to_euler()
        bpy.context.collection.objects.link(thing)
    sea = None
    if water:
        mesh = bpy.data.meshes.new('sea')
        mesh.from_pydata([(-3000, -3000, 0), (3000, -3000, 0), (3000, 3000, 0), (-3000, 3000, 0)], [], [(0, 1, 2, 3)])
        sea = bpy.data.objects.new('sea', mesh)
        bpy.context.collection.objects.link(sea)
        m = bpy.data.materials.new('sea')
        m.use_nodes = True
        t = m.node_tree
        surface = t.nodes['Principled BSDF']
        surface.inputs['Base Color'].default_value, surface.inputs['Roughness'].default_value = (.010, .022, .026, 1), .12
        waves, bump, where = t.nodes.new('ShaderNodeTexNoise'), t.nodes.new('ShaderNodeBump'), t.nodes.new('ShaderNodeNewGeometry')
        waves.inputs['Scale'].default_value, waves.inputs['Detail'].default_value = .45, 5
        bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = .5, .6
        t.links.new(where.outputs['Position'], waves.inputs['Vector'])
        t.links.new(waves.outputs[0], bump.inputs['Height'])
        t.links.new(bump.outputs[0], surface.inputs['Normal'])
        mesh.materials.append(m)
    camera = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    camera.data.sensor_fit, camera.data.clip_start, camera.data.clip_end = 'VERTICAL', .02, 6000
    for name in asked:
        eye, look, angle, size, sky, *roll = views[name]
        low, middle, high, power, way, colour, strength, exposure = SKIES[sky]
        e = ramp.color_ramp.elements
        e[0].position, e[1].position, e[2].position = 0., .22, .9
        for q, c in zip(e, (low, middle, high)):
            q.color = (*c, 1)
        background.inputs[1].default_value = power
        sun.data.color, sun.data.energy = colour, strength
        sun.rotation_euler = game(way).to_track_quat('Z', 'Y').to_euler()
        scene.view_settings.exposure = exposure
        if sea:
            sea.hide_render = sky == 'deep'
        camera.data.angle, camera.location = math.radians(angle), game(eye)
        camera.rotation_euler = (game(look) - game(eye)).to_track_quat('-Z', 'Y').to_euler()
        if roll:                                                              # straight down: which way of the game is up in the picture
            back = (game(eye) - game(look)).normalized()
            right = game(roll[0]).cross(back).normalized()
            camera.rotation_euler = Matrix((right, back.cross(right), back)).transposed().to_euler()
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.filepath = os.path.join(PICTURES, f'{title}_{name}.jpg')
        bpy.ops.render.render(write_still=True)
        print('PICTURE', name, flush=True)


HD, WIDE = (1600, 900), (1600, 800)
