"""Soft shapes for the vat films: bodies as distances, turned into a mesh, thinned, and painted by baking the fine one onto the coarse one."""
import os, sys, math
import numpy as np
import bpy, openvdb

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
V = lambda *a: np.array(a, float)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * t


def srgb(code):
    c = np.array([int(code[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


# ---- distances ----

def cone(p, a, b, ra, rb, flat=None):
    """A limb: round at both ends and as thick as said at each. flat = (direction, factor) presses it."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    t = np.clip(((p - a) @ d) / (d @ d), 0, 1)
    q = p - a - t[:, None] * d
    r = ra + (rb - ra) * t
    if flat is None:
        return np.sqrt((q * q).sum(1)) - r
    way, k = np.asarray(flat[0], float), flat[1]
    way = way / np.linalg.norm(way)
    q = q + ((q @ way) * (1 / k - 1))[:, None] * way
    return (np.sqrt((q * q).sum(1)) - r) * min(1., (1 + k) / 2)


def egg(p, c, r, turn=None):
    q = p - np.asarray(c, float)
    if turn is not None:
        q = q @ turn
    r = np.asarray(r, float)
    k0 = np.sqrt(((q / r) ** 2).sum(1))
    k1 = np.sqrt(((q / r ** 2) ** 2).sum(1)) + 1e-9
    return k0 * (k0 - 1) / k1


def join(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


# ---- noise in space ----

_rng = np.random.default_rng(5)
_perm = _rng.permutation(256)
_value = _rng.random(256) * 2 - 1


def _hash(i, j, k):
    return _perm[(_perm[(_perm[i & 255] + j) & 255] + k) & 255]


def noise(p, size):
    q = p / size
    c = np.floor(q).astype(int)
    f = q - c
    f = f * f * (3 - 2 * f)
    out = 0
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                w = (f[:, 0] if i else 1 - f[:, 0]) * (f[:, 1] if j else 1 - f[:, 1]) * (f[:, 2] if k else 1 - f[:, 2])
                out = out + w * _value[_hash(c[:, 0] + i, c[:, 1] + j, c[:, 2] + k)]
    return out


def fbm(p, size, steps=4):
    return sum(noise(p + 7.3 * n, size / 2 ** n) / 2 ** n for n in range(steps)) / 1.5


def cells(p, size, seed=0):
    """How far it is to the border between two cells: 0 on the border."""
    q = p / size + .35 * np.stack([noise(p + 3 * a, size * .8) for a in (1, 2, 3)], 1)
    c = np.floor(q).astype(int)
    near, second = np.full(len(p), 9.), np.full(len(p), 9.)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            for k in (-1, 0, 1):
                o = c + (i, j, k)
                h = _hash(o[:, 0] + seed, o[:, 1], o[:, 2])
                at = o + np.stack([_value[h], _value[(h + 91) & 255], _value[(h + 173) & 255]], 1) * .5 + .5
                d = np.sqrt(((q - at) ** 2).sum(1))
                second = np.minimum(second, np.maximum(d, near))
                near = np.minimum(near, d)
    return second - near


# ---- mesh ----

def surface(shape, low, high, voxel):
    """The skin of a shape inside a box as points and triangles."""
    low, high = np.asarray(low, float), np.asarray(high, float)
    n = np.ceil((high - low) / voxel).astype(int) + 1
    x, y, z = (low[a] + voxel * np.arange(n[a]) for a in range(3))
    field = np.empty(n, np.float32)
    for i in range(0, n[0], 24):                                              # slice by slice, so that it fits
        g = np.stack(np.meshgrid(x[i:i + 24], y, z, indexing='ij'), -1)
        field[i:i + 24] = shape(g.reshape(-1, 3)).reshape(g.shape[:3])
    field = np.clip(field, -4 * voxel, 4 * voxel)
    grid = openvdb.FloatGrid(4 * voxel)
    grid.copyFromArray(field, tolerance=0)
    p, quads = grid.convertToQuads(0.)
    p = p.astype(float) * voxel + low
    for _ in range(3):
        d = shape(p)
        p -= d[:, None] * normals_of(shape, p, voxel * .5) * .8
    q = quads.astype(int)
    f = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    a, b, c = (p[f[:, k]] for k in range(3))
    out = np.cross(b - a, c - a)
    if (out * normals_of(shape, (a + b + c) / 3, voxel)).sum() < 0:
        q, f = q[:, ::-1], f[:, ::-1]
    return p, q


def normals_of(shape, p, e):
    g = np.stack([shape(p + np.eye(3)[a] * e) - shape(p - np.eye(3)[a] * e) for a in range(3)], 1)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-12)


def make(name, p, faces, colours=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(p.tolist(), [], faces.tolist() if hasattr(faces, 'tolist') else faces)
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    for layer, c in (colours or {}).items():
        a = mesh.color_attributes.new(layer, 'FLOAT_COLOR', 'POINT')
        c = np.asarray(c, float)
        a.data.foreach_set('color', np.c_[c if c.ndim == 2 else np.repeat(c[:, None], 3, 1), np.ones(len(c))].ravel())
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    return o


def pick(*objects):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[-1]


def thinned(o, name, faces):
    """A copy with so many triangles, unwrapped."""
    pick(o)
    bpy.ops.object.duplicate()
    low = bpy.context.object
    low.name = low.data.name = name
    m = low.modifiers.new('thin', 'DECIMATE')
    m.ratio = faces / (2 * len(o.data.polygons))
    bpy.ops.object.modifier_apply(modifier='thin')
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=.004)
    bpy.ops.object.mode_set(mode='OBJECT')
    for a in list(low.data.color_attributes):
        low.data.color_attributes.remove(a)
    return low


def baked(high, low, size, reach):
    """Bakes the colours 'colour' and 'surface' (occlusion, roughness, metal) and the relief of the fine mesh onto the coarse one."""
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 1
    pictures = {}
    paint = bpy.data.materials.new('paint')
    paint.use_nodes = True
    t = paint.node_tree
    t.nodes.clear()
    glow, out, col = t.nodes.new('ShaderNodeEmission'), t.nodes.new('ShaderNodeOutputMaterial'), t.nodes.new('ShaderNodeVertexColor')
    t.links.new(col.outputs[0], glow.inputs[0])
    t.links.new(glow.outputs[0], out.inputs[0])
    high.data.materials.clear()
    high.data.materials.append(paint)
    look = bpy.data.materials.new(low.name)
    look.use_nodes = True
    low.data.materials.clear()
    low.data.materials.append(look)
    nodes = look.node_tree.nodes
    for kind, layer in (('colour', 'colour'), ('orm', 'surface'), ('normal', None)):
        im = bpy.data.images.new(f'{low.name}_{kind}', size, size, float_buffer=False)
        if kind != 'colour':
            im.colorspace_settings.name = 'Non-Color'
        node = nodes.new('ShaderNodeTexImage')
        node.image = im
        nodes.active = node
        node.select = True
        if layer:
            col.layer_name = layer
        pick(high, low)
        bpy.ops.object.bake(type='EMIT' if layer else 'NORMAL', use_selected_to_active=True, cage_extrusion=reach, max_ray_distance=reach * 2.5, margin=12)
        im.pack()
        pictures[kind] = node
    dress(look, pictures)
    return look


def dress(look, pictures):
    """Puts the three pictures of a surface where they belong."""
    t = look.node_tree
    body = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    t.links.new(pictures['colour'].outputs[0], body.inputs['Base Color'])
    split = t.nodes.new('ShaderNodeSeparateColor')
    t.links.new(pictures['orm'].outputs[0], split.inputs[0])
    t.links.new(split.outputs[1], body.inputs['Roughness'])
    t.links.new(split.outputs[2], body.inputs['Metallic'])
    bump = t.nodes.new('ShaderNodeNormalMap')
    t.links.new(pictures['normal'].outputs[0], bump.inputs['Color'])
    t.links.new(bump.outputs[0], body.inputs['Normal'])
    group = bpy.data.node_groups.get('glTF Material Output') or bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
    if 'Occlusion' not in [s.name for s in group.interface.items_tree]:
        group.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
    shade = t.nodes.new('ShaderNodeGroup')
    shade.node_tree = group
    t.links.new(split.outputs[0], shade.inputs['Occlusion'])


def keep(title, objects):
    """The model for the game and its source."""
    pick(*objects)
    bpy.ops.export_scene.gltf(filepath=os.path.join(ROOT, 'runtime', 'assets', 'classic', 'props', title + '.glb'), export_format='GLB', use_selection=True,
                              export_image_format='JPEG', export_image_quality=92, export_yup=True, export_apply=False, export_animations=False, export_tangents=False)
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, 'art', 'classic', 'films', title + '.blend'), compress=True)


def photograph(name, views, lights, size=(900, 900), sky=.25):
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x, scene.render.resolution_y = size
    world = bpy.data.worlds.new('w')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs[0].default_value = (sky, sky, sky, 1)
    scene.world = world
    from mathutils import Vector
    made = []
    for at, power, colour, wide in lights:
        l = bpy.data.lights.new('l', 'AREA')
        l.energy, l.color, l.size = power, colour, wide
        o = bpy.data.objects.new('l', l)
        o.location = at
        o.rotation_euler = (Vector(views[0][1]) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
        scene.collection.objects.link(o)
        made.append(o)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    cam.data.clip_start = .01
    scene.collection.objects.link(cam)
    scene.camera = cam
    files = []
    for i, (eye, aim, lens, *pose) in enumerate(views):
        if pose:
            pose[0]()
        cam.location, cam.data.lens = eye, lens
        cam.rotation_euler = (Vector(aim) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = os.path.join(HERE, f'{name}_{i}.png')
        bpy.ops.render.render(write_still=True)
        files.append(scene.render.filepath)
    for o in made + [cam]:
        bpy.data.objects.remove(o)
    return files
