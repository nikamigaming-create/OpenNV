"""back.py <what> w h samples cpu|gpu views...: the finished models read back from mod/, with their own textures, under a room's light."""
import sys, os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy, numpy as np
a = sys.argv[sys.argv.index('--') + 1:]; what = a[0]; bpy.ops.wm.read_factory_settings(use_empty=True); import scene, map_, rooms_for_looking as room
d = np.load(HERE + '/out/shown.npz'); pics = {}
def pic(name, plain):
    if name not in pics: pics[name] = bpy.data.images.load(f'{HERE}/out/shown/{name}.png'); pics[name].colorspace_settings.name = 'Non-Color' if plain else 'sRGB'
    return pics[name]
for k in sorted({k.split('|')[0] for k in d.files}):
    v, u, c, t, x, n = (d[k + '|' + q] for q in 'vuctxn'); me = bpy.data.meshes.new(k); me.from_pydata((v / 70 + d[k + '|at'] / 70 + (0, 0, {'PlateCrew': .62, 'PlateGarage': 1.24, 'PlateWorkshop': 1.86}.get(k.split()[0], 0))).tolist(), [], t.tolist()); me.validate(); me.normals_split_custom_set_from_vertices(d[k + '|m'].tolist()); q = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', q); me.uv_layers.new(name='UV').data.foreach_set('uv', np.c_[u[q, 0], 1 - u[q, 1]].ravel()); w = me.color_attributes.new('c', 'BYTE_COLOR', 'POINT'); w.data.foreach_set('color_srgb', c.ravel().astype('f4')); o = bpy.data.objects.new(k, me); bpy.context.collection.objects.link(o)
    m = bpy.data.materials.new(k); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b = N['Principled BSDF']; me.materials.append(m); i = N.new('ShaderNodeTexImage'); i.image = pic(str(x), False); f = N.new('ShaderNodeVertexColor'); f.layer_name = 'c'; mul = N.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs[0].default_value = 1; L.new(i.outputs[0], mul.inputs[6]); L.new(f.outputs[0], mul.inputs[7])
    if str(n):
        L.new(mul.outputs[2], b.inputs['Base Color']); j = N.new('ShaderNodeTexImage'); j.image = pic(str(n), True); r = N.new('ShaderNodeNormalMap'); s = N.new('ShaderNodeSeparateColor'); L.new(j.outputs[0], s.inputs[0]); z = N.new('ShaderNodeCombineColor'); inv = N.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1; L.new(s.outputs[1], inv.inputs[1]); L.new(s.outputs[0], z.inputs[0]); L.new(inv.outputs[0], z.inputs[1]); L.new(s.outputs[2], z.inputs[2]); L.new(z.outputs[0], r.inputs['Color']); L.new(r.outputs[0], b.inputs['Normal']); b.inputs['Roughness'].default_value = .5; L.new(j.outputs[1], b.inputs['Specular IOR Level'])
        if str(d[k + '|o']): y = N.new('ShaderNodeTexImage'); y.image = pic(str(d[k + '|o']), False); z2 = N.new('ShaderNodeMix'); z2.data_type = 'RGBA'; z2.blend_type = 'MULTIPLY'; z2.inputs[0].default_value = 1; L.new(y.outputs[0], z2.inputs[6]); z2.inputs[7].default_value = (*(d[k + '|e'] ** 2.2), 1); L.new(z2.outputs[2], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = 1; m.cycles.emission_sampling = 'NONE'
    else: e = N.new('ShaderNodeEmission'); L.new(mul.outputs[2], e.inputs[0]); L.new(e.outputs[0], N['Material Output'].inputs[0]); m.cycles.emission_sampling = 'NONE'
map_.show = lambda: None; room.stage(what); level = float(os.environ.get('LEVEL', 1))
for o in bpy.data.objects:
    if o.type == 'LIGHT': o.data.energy *= level
for name in a[5:]: scene.VIEWS['back_' + name + os.environ.get('MARK', '')] = room.VIEWS[name]; scene.shoot('back_' + name + os.environ.get('MARK', ''), (int(a[1]), int(a[2])), int(a[3]), a[4] == 'gpu')
