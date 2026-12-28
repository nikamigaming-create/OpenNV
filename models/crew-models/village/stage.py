"""Puts owned people on a stage in poses, together with our own pieces, so that these can be looked at. Nothing of what is loaded here is ever saved."""
import bpy, json, os, math, numpy as np
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__)); REF = os.path.join(HERE, 'ref'); UNIT = .0142875
SKIP = ('bodycaps', 'limbcaps', 'meatneck01', 'meathead01')

def matrix(t):
    m = np.eye(4); m[:3, :3] = np.array(t['r'], float).reshape(3, 3) * t['s']; m[:3, 3] = t['t']; return m

class Person:
    def __init__(s, name, bare=True):
        d = json.load(open(f'{REF}/{name}.json')); s.data = d; s.name = name
        s.bones = [(b['name'], b['parent'], matrix(b['local'])) for b in d['bones']]
        s.shapes = []; s.rest = s.world(None); s.headbind = None
        for q in d['shapes']:
            if q['name'] in SKIP or 'eat' in q['name'] and q['role'] != 'teeth': continue
            if bare and q['role'].startswith('armor') and not q['skinned']: continue
            v = np.array(q['v'], float).reshape(-1, 3); f = np.array(q['f'], int).reshape(-1, 3); uv = np.array(q['uv'], float).reshape(-1, 2)
            row = dict(role=q['role'], name=q['name'], v=v, f=f, uv=uv, tex=q['textures'], parent=q['parent'])
            if q['skin']:
                row['bind'] = [(b['name'], matrix(b['bind']), np.array(b['v'], int), np.array(b['w'], float)) for b in q['skin']['bones']]
                if q['role'] == 'head': s.headbind = {b['name']: matrix(b['bind']) for b in q['skin']['bones']}
            else:
                m = np.eye(4)
                for t in q['chain'][:None if q['role'] == 'hair' else 1]: m = matrix(t) @ m
                row['local'] = m
            s.shapes.append(row)
    def world(s, pose, turns=None):
        over = {}
        if pose: over = {r['bone']: r for r in json.load(open(f'{REF}/{pose}.json'))}
        out = {}
        for name, parent, local in s.bones:
            m = local.copy(); r = over.get(name)
            if pose and name == 'Bip01': m = np.eye(4)   # the game carries this one itself
            if r:
                if r['q']: w, x, y, z = r['q']; m[:3, :3] = np.array(Matrix(((1,0,0),(0,1,0),(0,0,1)))) if False else np.array(__import__('mathutils').Quaternion((w, x, y, z)).normalized().to_matrix())
                if r['t']: m[:3, 3] = r['t']
            if turns and name in turns: m[:3, :3] = m[:3, :3] @ np.array(turns[name])
            out[name] = (out[parent] if parent in out else np.eye(4)) @ m
        return out
    def points(s, row, world):
        v = np.c_[row['v'], np.ones(len(row['v']))]
        if 'bind' in row:
            out = np.zeros((len(v), 3)); total = np.zeros(len(v))
            for name, bind, idx, w in row['bind']:
                if name not in world: continue
                out[idx] += ((v[idx] @ (world[name] @ bind).T)[:, :3]) * w[:, None]; total[idx] += w
            return out / np.maximum(total, 1e-6)[:, None] * UNIT
        if row['role'] in ('hair', 'head-addon', 'mouth', 'teeth-lower', 'teeth-upper', 'tongue', 'eye-left', 'eye-right') and s.headbind:
            return (v @ (world['Bip01 Head'] @ s.headbind['Bip01 Head'] @ row['local']).T)[:, :3] * UNIT
        at = world.get(row['parent'], np.eye(4)); return (v @ (at @ row['local']).T)[:, :3] * UNIT
    def show(s, pose=None, offset=(0, 0, 0), hide=(), turns=None, colour=None, scale=None):
        w = s.world(pose, turns); made = []
        for row in s.shapes:
            if row['role'] in hide or row['name'] in hide: continue
            made.append(mesh(s.name + row['name'], s.points(row, w) + np.array(offset), row['f'], row['uv'] * [1, -1] + [0, 1] if len(row['uv']) else None, skin_material(row['tex'], row['role'], s.data.get('hair'), colour)))
        return made, w

def mesh(name, v, f, uv, mat):
    me = bpy.data.meshes.new(name); me.from_pydata(v.tolist(), [], f.tolist())
    if uv is not None and len(uv):
        layer = me.uv_layers.new(); idx = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', idx); layer.data.foreach_set('uv', uv[idx].ravel())
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); me.validate()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    if mat: me.materials.append(mat)
    return o

def image(path, raw=False):
    p = 'textures/' + path.replace('\\', '/') if not path.lower().startswith('textures') else path.replace('\\', '/')
    f = os.path.join(REF, 'tex', p.replace('/', '_').lower())
    if not os.path.exists(f): return None
    i = bpy.data.images.load(f, check_existing=True)
    if raw: i.colorspace_settings.name = 'Non-Color'
    return i

def skin_material(tex, role, hair, colour=None):
    key = 'x' + (tex[0] if tex else '-') + role + str(colour)
    if key in bpy.data.materials: return bpy.data.materials[key]
    m = bpy.data.materials.new(key); m.use_nodes = True; t = m.node_tree; b = t.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = .62; b.inputs['Specular IOR Level'].default_value = .3
    if tex and (i := image(tex[0])):
        n = t.nodes.new('ShaderNodeTexImage'); n.image = i; out = n.outputs['Color']
        if role in ('hair', 'head-addon') and hair:
            x = t.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = 'MULTIPLY'; x.inputs['Factor'].default_value = 1; t.links.new(out, x.inputs['A']); x.inputs['B'].default_value = (*[(c / 255) ** 2.2 * 2 for c in hair[:3]], 1); out = x.outputs['Result']
            t.links.new(n.outputs['Alpha'], b.inputs['Alpha']); m.surface_render_method = 'DITHERED'
        elif colour:
            x = t.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = 'MULTIPLY'; x.inputs['Factor'].default_value = 1; t.links.new(out, x.inputs['A']); x.inputs['B'].default_value = (*colour, 1); out = x.outputs['Result']
        t.links.new(out, b.inputs['Base Color'])
    if len(tex) > 1 and (i := image(tex[1], True)):
        n = t.nodes.new('ShaderNodeTexImage'); n.image = i; sep = t.nodes.new('ShaderNodeSeparateColor'); inv = t.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1; join = t.nodes.new('ShaderNodeCombineColor'); nm = t.nodes.new('ShaderNodeNormalMap')
        t.links.new(n.outputs['Color'], sep.inputs[0]); t.links.new(sep.outputs[0], join.inputs[0]); t.links.new(sep.outputs[1], inv.inputs[1]); t.links.new(inv.outputs[0], join.inputs[1]); t.links.new(sep.outputs[2], join.inputs[2]); t.links.new(join.outputs[0], nm.inputs['Color']); t.links.new(nm.outputs[0], b.inputs['Normal'])
    return m

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def studio(size=(1600, 900), dark=.05, samples=32):
    sc = bpy.context.scene; sc.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE_NEXT'
    sc.eevee.taa_render_samples = samples; sc.render.resolution_x, sc.render.resolution_y = size; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    try: sc.eevee.use_raytracing = True
    except Exception: pass
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.42, .47, .55, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .95
    def sun(rot, power, col, angle=.05):
        l = bpy.data.lights.new('sun', 'SUN'); l.energy = power; l.color = col; l.angle = angle; o = bpy.data.objects.new('sun', l); o.rotation_euler = [math.radians(a) for a in rot]; bpy.context.collection.objects.link(o)
    sun((52, 0, 145), 3.6, (1, .93, .82)); sun((60, 0, -60), 1.0, (.7, .8, 1), .5); sun((60, 0, 20), .5, (1, .9, .8), .5)
    me = bpy.data.meshes.new('floor'); me.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)]); o = bpy.data.objects.new('floor', me); bpy.context.collection.objects.link(o); m = bpy.data.materials.new('floor'); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs[0].default_value = (.16, .13, .10, 1); m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .95; me.materials.append(m)

def shoot(path, at, eye, lens=60, size=None, ortho=None):
    """People face +Y, as the later games' models do."""
    sc = bpy.context.scene; c = bpy.data.cameras.new('c'); c.lens = lens
    if ortho: c.type = 'ORTHO'; c.ortho_scale = ortho
    o = bpy.data.objects.new('c', c); bpy.context.collection.objects.link(o); o.location = eye; o.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler(); sc.camera = o
    if size: sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.filepath = path; sc.render.image_settings.file_format = 'JPEG' if path.endswith('jpg') else 'PNG'; bpy.ops.render.render(write_still=True)

def grid(o_plane, half, height, step=.1, at=0.0):
    """A wall of lines, ten centimetres apart, behind whoever is measured by eye."""
    m = bpy.data.materials.new('line'); m.use_nodes = True; e = m.node_tree.nodes['Principled BSDF']; e.inputs['Emission Color'].default_value = (1, .1, .05, 1); e.inputs['Emission Strength'].default_value = 1.2
    def bar(a, b, wide):
        a, b = Vector(a), Vector(b); me = bpy.data.meshes.new('bar'); d = (b - a).normalized(); n = Vector((0, 1, 0)) if o_plane == 'front' else Vector((1, 0, 0)); s = d.cross(n) * wide; me.from_pydata([a - s, a + s, b + s, b - s], [], [(0, 1, 2, 3)]); me.materials.append(m); q = bpy.data.objects.new('bar', me); bpy.context.collection.objects.link(q)
    n = round(half / step)
    for i in range(-n, n + 1):
        x = i * step; w = .0016 if i % 5 else .004
        bar((x, at, 0) if o_plane == 'front' else (at, x, 0), (x, at, height) if o_plane == 'front' else (at, x, height), w)
    for i in range(round(height / step) + 1):
        z = i * step; w = .0016 if i % 5 else .004
        bar((-half, at, z) if o_plane == 'front' else (at, -half, z), (half, at, z) if o_plane == 'front' else (at, half, z), w)
