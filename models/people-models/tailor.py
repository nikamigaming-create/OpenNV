"""Cuts garments: grids of points with their charts, bones to follow, and the way into Blender, into poses and into a file for the game."""
import bpy, os, math, numpy as np
from cloth import *
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
# Where our own mannequin bends, in round numbers. Only used to draw bones in our files; the game binds by name.
JOINTS = {'Bip01 Pelvis': (None, (0, .01, .97)), 'Bip01 Spine': ('Bip01 Pelvis', (0, .03, 1.06)), 'Bip01 Spine1': ('Bip01 Spine', (0, .03, 1.16)), 'Bip01 Spine2': ('Bip01 Spine1', (0, .03, 1.29)), 'Bip01 Neck': ('Bip01 Spine2', (0, -.01, 1.52)), 'Bip01 Neck1': ('Bip01 Neck', (0, -.01, 1.54)), 'Bip01 Head': ('Bip01 Neck1', (0, .01, 1.61))}
for S, k in (('L', -1), ('R', 1)):
    JOINTS |= {f'Bip01 {S} Thigh': ('Bip01 Pelvis', (.1 * k, .01, .97)), f'Bip01 {S} Calf': (f'Bip01 {S} Thigh', (.1 * k, .03, .51)), f'Bip01 {S} Foot': (f'Bip01 {S} Calf', (.09 * k, -.03, .1)), f'Bip01 {S} Toe0': (f'Bip01 {S} Foot', (.12 * k, .14, .02)),
        f'Bip01 {S} Clavicle': ('Bip01 Neck', (.04 * k, -.01, 1.5)), f'Bip01 {S} UpperArm': (f'Bip01 {S} Clavicle', (.2 * k, -.04, 1.47)), f'Bip01 {S} Forearm': (f'Bip01 {S} UpperArm', (.415 * k, -.05, 1.35)), f'Bip01 {S} Hand': (f'Bip01 {S} Forearm', (.63 * k, 0, 1.22)), f'Bip01 {S}UpArmTwistBone': (f'Bip01 {S} UpperArm', (.19 * k, -.04, 1.47)), f'Bip01 {S} ForeTwist': (f'Bip01 {S} Forearm', (.415 * k, -.05, 1.35))}

def curve(rows, at):
    """A smooth line through rows of (place, value, value...), read at many places."""
    r = np.array(rows, float); r = r[np.argsort(r[:, 0], kind="stable")]; x, y = r[:, 0], r[:, 1:]; d = np.gradient(y, x, axis=0); at = np.clip(np.asarray(at, float), x[0], x[-1]); i = np.clip(np.searchsorted(x, at) - 1, 0, len(x) - 2); h = (x[i + 1] - x[i])[..., None]; t = ((at - x[i])[..., None]) / h
    return y[i] * (2 * t ** 3 - 3 * t ** 2 + 1) + d[i] * h * (t ** 3 - 2 * t ** 2 + t) + y[i + 1] * (-2 * t ** 3 + 3 * t ** 2) + d[i + 1] * h * (t ** 3 - t ** 2)

def oval(phi, n=2.2): c, s = np.cos(phi), np.sin(phi); return np.sign(c) * np.abs(c) ** (2 / n), np.sign(s) * np.abs(s) ** (2 / n)

def grid_normals(P, flip=False):
    a = np.gradient(P, axis=0); b = np.gradient(P, axis=1); n = np.cross(b, a); n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-12; return -n if flip else n

class Piece:
    """One thing that can be worn: points, faces with corners on a chart, and which bones each point follows."""
    def __init__(s, name, skin): s.name, s.skin = name, skin; s.v, s.f, s.uv, s.w = [], [], [], []; s.count = 0; s.face = []
    def add(s, v, f, uv, w):
        """uv is given per point. w is a dictionary of bone to share, per point or for all."""
        v = np.asarray(v, float).reshape(-1, 3); n = len(v); s.v.append(v); s.f += [tuple(int(i) + s.count for i in q) for q in f]; s.uv.append(np.asarray(uv, float).reshape(-1, 2)); s.w.append({b: np.broadcast_to(np.asarray(k, float), (n,)).copy() for b, k in w.items()}); s.count += n
    def sheet(s, P, atlas, chart, weights, flip=False, rolled=(), u=(0, 1), v=(0, 1), thick=.0035, mirror=False, plain=False):
        """A grid of points on a chart. rolled names the edges that turn in on themselves, so that the hide has a thickness."""
        h, w = P.shape[:2]; U, V = np.meshgrid(np.linspace(*u, w), np.linspace(*v, h)); N = grid_normals(P, flip)
        def lay(P, U, V, turned):
            h, w = P.shape[:2]; i = np.arange(h * w).reshape(h, w); a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel(); q = np.c_[a, b, c, d] if not turned else np.c_[a, d, c, b]; s.add(P.reshape(-1, 3), q, np.dstack(atlas.uv(chart, 1 - U if mirror else U, V)), weights(P.reshape(-1, 3)))
        first = len(s.f); lay(P, U, V, flip); s.face += range(first, len(s.f))
        for edge in rolled:
            g = {'bottom': np.s_[-1, :], 'top': np.s_[0, :], 'left': np.s_[:, 0], 'right': np.s_[:, -1]}[edge]; inward = {'bottom': np.s_[-4, :], 'top': np.s_[3, :], 'left': np.s_[:, 3], 'right': np.s_[:, -4]}[edge]
            E, M, B = P[g], N[g], P[inward]; rows = np.stack([E, E + (E - B) * .06 - M * thick * .35, E + (E - B) * .03 - M * thick * .8, B * .25 + E * .75 - M * thick, B - M * thick]); k = np.array([0, .004, .008, .02, .05])[:, None]
            if plain: rows, k = np.stack([E, E + (E - B) * .03 - M * thick * .7, B * .4 + E * .6 - M * thick]), k[[0, 2, 4]]
            u0, v0 = U[g][None] + 0 * k, V[g][None] + 0 * k
            if edge in ('bottom', 'top'): v0 = v0 + (k if edge == 'top' else -k)
            else: u0 = u0 + (k if edge == 'left' else -k)
            lay(rows, u0, v0, flip ^ (edge in ('top', 'right')))
    def tube(s, path, r, atlas, chart, weights, sides=6, along=None, caps=True, flat=1., up=None):
        """A cord. r may differ along it; flat below 1 makes a thong of it."""
        p = np.asarray(path, float); n = len(p); r = np.broadcast_to(np.asarray(r, float), (n,)); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12
        a = np.array(up, float) if up is not None else np.array([0, 0, 1.]) if abs(t[0][2]) < .9 else np.array([1., 0, 0]); frames = []
        for i in range(n): a = (np.array(up[i]) if up is not None and np.ndim(up) == 2 else a); a = a - t[i] * a.dot(t[i]); a = a / (np.linalg.norm(a) + 1e-12); frames.append((a, np.cross(t[i], a)))
        q = np.linspace(0, 2 * np.pi, sides + 1); ring = np.stack([p[i] + r[i] * (np.cos(q)[:, None] * frames[i][0] * flat + np.sin(q)[:, None] * frames[i][1]) for i in range(n)]); length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        V = length / (along or chart.high); V = np.abs((V + 1) % 2 - 1); U = np.tile(np.linspace(0, 1, sides + 1), (n, 1)); i = np.arange(n * (sides + 1)).reshape(n, -1); A, B, C, D = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
        s.add(ring.reshape(-1, 3), np.c_[A, B, C, D], np.dstack(atlas.uv(chart, U, np.tile(V[:, None], (1, sides + 1)))), weights(ring.reshape(-1, 3)))
        if caps:
            for e, turn in ((0, 1), (n - 1, 0)):
                c = p[e] + t[e] * (r[e] * .35 * (1 if e else -1)); v = np.vstack([ring[e][:-1], c]); f = [((j + 1) % sides, j, sides) if turn else (j, (j + 1) % sides, sides) for j in range(sides)]; s.add(v, f, np.dstack(atlas.uv(chart, np.r_[np.linspace(0, .9, sides), .5], np.full(sides + 1, V[e]))), weights(v))
    def turned(s, a, b, rings, atlas, chart, weights, sides=12, bend=None, flat=1., around=(0, 1), up=None):
        """Turned on a lathe from a to b: rings of (how far along, radius in metres). Beads, bones, teeth, studs."""
        a, b = np.array(a, float), np.array(b, float); d = b - a; path = [a + d * k for k, _ in rings]
        if bend is not None: path = [p + np.array(bend) * math.sin(math.pi * k) for p, (k, _) in zip(path, rings)]
        n = len(path); p = np.array(path); axis = d / np.linalg.norm(d); x = np.array(up, float) if up is not None else np.array([0, 0, 1.]) if abs(axis[2]) < .8 else np.array([0, 1., 0]); x = x - axis * x.dot(axis); x /= np.linalg.norm(x); y = np.cross(axis, x); q = np.linspace(0, 2 * np.pi, sides + 1)
        R = np.stack([p[i] + max(rings[i][1], 1e-5) * (np.cos(q)[:, None] * x * flat + np.sin(q)[:, None] * y) for i in range(n)]); U, V = np.meshgrid(around[0] + (around[1] - around[0]) * np.linspace(0, 1, sides + 1), np.linspace(.02, .98, n)); i = np.arange(n * (sides + 1)).reshape(n, -1); A, B, C, D = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
        s.add(R.reshape(-1, 3), np.c_[A, B, C, D], np.dstack(atlas.uv(chart, U, V)), weights(R.reshape(-1, 3)))
    def done(s):
        if isinstance(s.v, np.ndarray): return s
        bones = sorted({b for w in s.w for b in w}); W = np.zeros((s.count, len(bones))); at = 0
        for v, w in zip(s.v, s.w):
            for b, k in w.items(): W[at:at + len(v), bones.index(b)] += k
            at += len(v)
        top = np.sort(W, axis=1)[:, -4] if W.shape[1] > 4 else np.zeros(len(W)); W[W < top[:, None]] = 0; W[W < .004] = 0; W /= W.sum(1, keepdims=True); s.v = np.vstack(s.v); s.uv = np.vstack(s.uv); s.w = W; s.bones = bones; return s
    def normals(s, v):
        """Smooth over seams: points in one place share a direction unless they turn sharply."""
        f = np.array([q if len(q) == 4 else (*q, q[-1]) for q in s.f]); n = np.cross(v[f[:, 2]] - v[f[:, 0]], v[f[:, 3]] - v[f[:, 1]]); tri = f[:, 2] == f[:, 3]; n[tri] = np.cross(v[f[tri, 1]] - v[f[tri, 0]], v[f[tri, 2]] - v[f[tri, 0]]); own = np.zeros_like(v)
        for k in range(4): np.add.at(own, f[:, k], n)
        unit = own / (np.linalg.norm(own, axis=1, keepdims=True) + 1e-20); _, key = np.unique(np.round(s.v / 2e-5).astype(np.int64), axis=0, return_inverse=True); key = key.ravel(); all_ = np.zeros((key.max() + 1, 3)); np.add.at(all_, key, own); mean = all_[key]; mean /= np.linalg.norm(mean, axis=1, keepdims=True) + 1e-20
        return np.where((mean * unit).sum(1, keepdims=True) > .55, mean, unit)

def picture(name, a, raw):
    a = a.astype(np.float32)
    h, w = a.shape[:2]; i = bpy.data.images.new(name, w, h, alpha=False, is_data=raw); i.colorspace_settings.name = 'Non-Color' if raw else 'sRGB'
    a = np.clip(a, 0, 1)
    if not raw: a = np.where(a <= .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)
    i.pixels.foreach_set(np.dstack([a[::-1], np.ones((h, w))]).astype(np.float32).ravel()); i.pack(); return i

def surface(name, atlas, glow=None):
    """Our picture set as one material that Blender and the game both understand."""
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; b = t.nodes['Principled BSDF']; b.inputs['Specular IOR Level'].default_value = .5
    for n, a, raw in (('colour', atlas.colour, False), ('orm', atlas.orm, True), ('normal', atlas.normal * .5 + .5, True)):
        x = t.nodes.new('ShaderNodeTexImage'); x.image = picture(f'{name}_{n}', a, raw)
        if n == 'colour': t.links.new(x.outputs[0], b.inputs['Base Color'])
        elif n == 'orm': q = t.nodes.new('ShaderNodeSeparateColor'); t.links.new(x.outputs[0], q.inputs[0]); t.links.new(q.outputs[1], b.inputs['Roughness']); t.links.new(q.outputs[2], b.inputs['Metallic']); occlusion(m, q.outputs[0])
        else: q = t.nodes.new('ShaderNodeNormalMap'); t.links.new(x.outputs[0], q.inputs['Color']); t.links.new(q.outputs[0], b.inputs['Normal'])
    return m

def occlusion(m, socket):
    g = bpy.data.node_groups.get('glTF Material Output') or bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
    if not g.interface.items_tree: g.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
    n = m.node_tree.nodes.new('ShaderNodeGroup'); n.node_tree = g; m.node_tree.links.new(socket, n.inputs['Occlusion'])

def put(piece, v, materials, name=None):
    me = bpy.data.meshes.new(name or piece.name); me.from_pydata(v.tolist(), [], piece.f); idx = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', idx); l = me.uv_layers.new(name='UVMap'); l.data.foreach_set('uv', piece.uv[idx].astype(np.float32).ravel()); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); me.normals_split_custom_set_from_vertices(piece.normals(v).tolist()); me.materials.append(materials[piece.skin]); o = bpy.data.objects.new(me.name, me); bpy.context.collection.objects.link(o); return o

def wear(piece, person, world, materials, offset=(0, 0, 0), grow=1.):
    """Our piece on somebody's bones in a pose, exactly as the game does it: every bone's place in the pose after the inverse of its place at rest."""
    from stage import UNIT
    piece.done(); v = piece.v / UNIT; out = np.zeros_like(v); h = np.c_[v, np.ones(len(v))]
    for k, b in enumerate(piece.bones): m = world[b] @ np.linalg.inv(person.rest[b]); out += (h @ m.T)[:, :3] * piece.w[:, k:k + 1]
    out *= UNIT; return put(piece, out + np.array(offset), materials), out

def through(piece_points, piece, body_points, within=.10):
    """How many of the body's points stand outside the cloth over them, and by how much at worst. Only points that the cloth covers count."""
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    t = BVHTree.FromPolygons(piece_points.tolist(), [piece.f[i] for i in piece.face]); n = 0; worst = 0; where = []
    for p in body_points:
        co, no, i, d = t.find_nearest(Vector(p), within)
        if co is None: continue
        side = (Vector(p) - co).dot(no)
        if side > .0005 and side > .95 * d: n += 1; worst = max(worst, d); where.append((round(float(p[0]), 2), round(float(p[1]), 2), round(float(p[2]), 2), round(d * 1000, 1)))
    return n, worst, sorted(where, key=lambda q: -q[3])[:6]

def save(pieces, materials, glb, blend=None):
    """One file for the game: our bones, and a mesh for each piece."""
    arm = bpy.data.armatures.new(os.path.basename(glb)[:-4] + '_bones'); rig = bpy.data.objects.new(arm.name, arm); bpy.context.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT'); used = set()
    for p in pieces: used |= set(p.done().bones)
    for b in list(used):
        while JOINTS[b][0]: b = JOINTS[b][0]; used.add(b)
    for name, (parent, at) in JOINTS.items():
        if name not in used: continue
        e = arm.edit_bones.new(name); e.head = at; e.tail = (at[0], at[1], at[2] + .05)
        if parent: e.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT'); made = [rig]
    for p in pieces:
        o = put(p, p.v, materials); o.name = o.data.name = p.name
        for k, b in enumerate(p.bones):
            g = o.vertex_groups.new(name=b)
            for w in np.unique(np.round(p.w[:, k], 3)):
                if w > 0: g.add(np.nonzero(np.round(p.w[:, k], 3) == w)[0].tolist(), float(w), 'REPLACE')
        q = o.modifiers.new('bones', 'ARMATURE'); q.object = rig; o.parent = rig; made.append(o)
    bpy.ops.object.select_all(action='DESELECT')
    for o in made: o.select_set(True)
    os.makedirs(os.path.dirname(glb), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', use_selection=True, export_yup=True, export_tangents=True, export_animations=False, export_image_format='JPEG', export_image_quality=92, export_apply=False, export_skins=True, export_influence_nb=4)
    if blend: os.makedirs(os.path.dirname(blend), exist_ok=True); bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
    print(os.path.basename(glb), os.path.getsize(glb) // 1024, 'KB', {p.name: sum(len(f) - 2 for f in p.f) for p in pieces})

class Trunk:
    """The upper body as rings: height, half its width, how far back and how far forward it goes."""
    def __init__(s, rows, n=2.3): s.rows, s.n = rows, n
    def at(s, x, z, front, lift=0.):
        """The point of the front or back at a place across and a height."""
        w, b, f = np.moveaxis(curve(s.rows, z), -1, 0); w, b, f = w + lift, b - lift, f + lift; k = (1 - np.clip(np.abs(x) / w, 0, 1) ** s.n) ** (1 / s.n); return np.stack([np.clip(x, -w, w), (f + b) / 2 + (f - b) / 2 * k * front, np.asarray(z, float) * np.ones_like(w)], -1)
    def ring(s, phi, z, lift=0.): w, b, f = np.moveaxis(curve(s.rows, z), -1, 0); ox, oy = oval(phi, s.n); return np.stack([(w + lift) * ox, (f + b) / 2 + ((f - b) / 2 + lift) * oy, np.asarray(z, float) * np.ones_like(ox)], -1)

def spline(points, n):
    """Evenly spaced along a smooth line through the points."""
    p = np.asarray(points, float); q = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1) ** .5)]; fine = curve(np.c_[q, p], np.linspace(0, q[-1], 400)); l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))]; t = np.linspace(0, l[-1], n); return np.stack([np.interp(t, l, fine[:, k]) for k in range(3)], -1), l[-1]

def strap(piece, path, out, wide, thick, atlas, chart, weights, start=0., turn=None):
    """A belt of leather along a path; out says for each point which way is away from the body."""
    n = len(path); t = np.gradient(path, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); out = out - t * (out * t).sum(1, keepdims=True); out /= np.linalg.norm(out, axis=1, keepdims=True); side = np.cross(out, t); wide = np.broadcast_to(np.asarray(wide, float), (n,))
    shape = [(-.5, 0, .02), (-.5, .55, .0), (-.46, .95, .03), (-.30, 1.0, .20), (0, 1.06, .5), (.30, 1.0, .80), (.46, .95, .97), (.5, .55, 1.), (.5, 0, .98)]
    P = np.stack([path + side * (wide * a)[:, None] + out * (thick * h) for a, h, _ in shape], 1); length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; V = np.abs(((start + length / chart.high) + 1) % 2 - 1); U = np.tile([u for *_, u in shape], (n, 1)); m = P.shape[1]; i = np.arange(n * m).reshape(n, m); A, B, C, D = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
    piece.add(P.reshape(-1, 3), np.c_[A, D, C, B] if turn else np.c_[A, B, C, D], np.dstack(atlas.uv(chart, U, np.tile(V[:, None], (1, m)))), weights(P.reshape(-1, 3)))

def show_all(pieces, person, body, materials, tag, poses=('stand', 'walk1', 'sit', 'floor', 'arms'), only=None, high=1.8):
    """The same pictures of every dress: a row of poses, all round, and near."""
    from stage import shoot
    for i, pose in enumerate(poses):
        _, w = person.show(pose, (i * -1.2, 0, 0)); skin = person.points(body, w)
        for p in pieces:
            o, v = wear(p, person, w, materials, (i * -1.2, 0, 0))
            if p.name in ('trousers', 'top', 'dress'): print(pose, p.name, through(v, p, skin, .03))
    out = f'{HERE}/out/{tag}_'; views = {'row': ((-2.4, 0, .9), (.3, 9, 1.5), 52, (2000, 1000)), 'front': ((0, 0, .95), (.0, 3.4, 1.2), 60, (800, 1300)), 'three': ((0, 0, .95), (2.2, 2.6, 1.2), 60, (800, 1300)), 'side': ((0, 0, .95), (3.4, .1, 1.2), 60, (800, 1300)), 'back': ((0, 0, .95), (.4, -3.4, 1.2), 60, (800, 1300)), 'chest': ((0, 0, 1.36), (-.7, 1.4, 1.5), 60, (1200, 1000)), 'belt': ((0, 0, .85), (.45, 1.5, 1.0), 60, (1200, 1000)), 'sit': ((-2.4, .2, .7), (-2.0, 2.4, 1.3), 60, (1000, 1000)), 'sitback': ((-2.4, 0, .7), (-3.4, -2.2, 1.0), 60, (1000, 1000)), 'arms': ((-4.8, 0, 1.4), (-4.0, 2.2, 1.5), 60, (1000, 1000))}
    for name, (at, eye, lens, size) in views.items():
        if only is None or name in only: shoot(out + name + '.jpg', at, eye, lens, size)
    sheet(out, [n for n in ('front', 'three', 'side', 'back') if only is None or n in only])

def sheet(out, names):
    """Several pictures beside each other in one, so that one look is enough."""
    got = []
    for n in names:
        i = bpy.data.images.load(out + n + '.jpg'); w, h = i.size; a = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(a); got.append(a.reshape(h, w, 4)); bpy.data.images.remove(i); os.remove(out + n + '.jpg')
    if not got: return
    a = np.concatenate(got, 1); i = bpy.data.images.new('round', a.shape[1], a.shape[0]); i.pixels.foreach_set(a.ravel()); i.filepath_raw = out + 'round.jpg'; i.file_format = 'JPEG'; i.save()
