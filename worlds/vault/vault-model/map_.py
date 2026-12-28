"""The living map as Blender objects, in the hall's metres. Built from pieces.npz only."""
import bpy, os, numpy as np, math
from boss_kit import rgb
HERE = os.path.dirname(os.path.abspath(__file__)); BOX = (-2.80, -1.88, 2.96, 1.96)                    # what the soil's picture covers
K, DOWN = 28 / 70, -14 / 70
def bring(simple=False):
    d = np.load('D:/code/OpenNV/local/map-world/pieces.npz'); made = {}
    for name in sorted({k.split('|')[0] for k in d.files if k.endswith('|t')}):
        if name.startswith('Sign') or name == 'Frame': continue
        r, t, glow = d[name + '|v'], d[name + '|t'], float(d[name + '|glow']); r = r.copy(); keep = np.ones(len(t), bool)
        if name == 'Brass':                                                    # the maker's name hangs on the wall; one label moves out from under the rim
            mid = r[t][:, :, :2].mean(1); keep = ~(mid[:, 1] < -3.62); low = (r[:, 0] < -5.45) & (r[:, 1] < -.9) & (r[:, 1] > -2.2); r[low, 0] += .62; r[low, 1] -= 1.0
        if name == 'Later': old = r[t][:, :, 1].mean(1) > 2.9; q = r[np.unique(t[old])][:, :3]; keep = ~old                    # this coast gets our own places
        t = t[keep]
        if name == 'Soil': g = r[:, 6:9].mean(1, keepdims=True); r[:, 6:9] = np.clip((g + (r[:, 6:9] - g) * 1.45) * .80, 0, 1)
        if name == 'Later':
            from shapes import letters
            a, g = letters('Our East Coast', 'bahnschrift.ttf', np.hypot(np.ptp(q[:, 1]), np.ptp(q[:, 2])) * .92, .03); lean = math.atan2(np.ptp(q[:, 2]), np.ptp(q[:, 1])); a = np.c_[a[:, 0], a[:, 2] * math.cos(lean) - a[:, 1] * -math.sin(lean) * -1, a[:, 2] * math.sin(lean) - a[:, 1] * math.cos(lean)] + (q[:, 0].mean() - .10, q[:, 1].min(), q[:, 2].min()); g = np.array([(k[0], k[i], k[i + 1]) for k in g for i in range(1, len(k) - 1)]); print('label', a.min(0).round(2), a.max(0).round(2), 'was', q.min(0).round(2), q.max(0).round(2)); t = np.vstack([t, g + len(r)]); r = np.vstack([r, np.c_[a, np.tile((0, -math.sin(lean), math.cos(lean)), (len(a), 1)), np.tile(r[0, 6:9], (len(a), 1))]])
        v = r[:, :3] * K + (0, 0, DOWN); me = bpy.data.meshes.new('map ' + name); me.from_pydata(v.tolist(), [], t.tolist()); me.polygons.foreach_set('use_smooth', [True] * len(t)); me.normals_split_custom_set_from_vertices(r[:, 3:6].tolist()) if name != 'Soil' else None
        c = me.color_attributes.new('tint', 'FLOAT_COLOR', 'POINT'); c.data.foreach_set('color', np.c_[r[:, 6:9], np.ones(len(r))].ravel().astype('f4')); o = bpy.data.objects.new('map ' + name, me); bpy.context.collection.objects.link(o); made[name] = (o, glow)
        m = bpy.data.materials.new('map ' + name); m.use_nodes = True; n = m.node_tree; b = n.nodes['Principled BSDF']; a = n.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'tint'; me.materials.append(m); n.links.new(a.outputs[0], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .8
        if glow: n.links.new(a.outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = min(glow, 4) * .6; m.cycles.emission_sampling = 'NONE'
        elif name == 'Soil':
            q = n.nodes.new('ShaderNodeTexNoise'); q.inputs['Scale'].default_value = 28; q.inputs['Detail'].default_value = 8; q.inputs['Roughness'].default_value = .68; g = n.nodes.new('ShaderNodeNewGeometry'); n.links.new(g.outputs[0], q.inputs['Vector']); u = n.nodes.new('ShaderNodeBump'); u.inputs['Distance'].default_value = .012; u.inputs['Strength'].default_value = .8; n.links.new(q.outputs[0], u.inputs['Height']); n.links.new(u.outputs[0], b.inputs['Normal'])
            x = n.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = 'OVERLAY'; x.inputs[0].default_value = .55; n.links.new(a.outputs[0], x.inputs[6]); n.links.new(q.outputs[0], x.inputs[7]); n.links.new(x.outputs[2], b.inputs['Base Color'])
        elif name == 'Water':
            i = n.nodes.new('ShaderNodeTexImage'); i.image = bpy.data.images.load(HERE + '/art/chart.png'); i.image.colorspace_settings.name = 'Non-Color'; g = n.nodes.new('ShaderNodeNewGeometry'); q = n.nodes.new('ShaderNodeMapping'); q.vector_type = 'TEXTURE'; q.inputs['Location'].default_value = (BOX[0], BOX[1], 0); q.inputs['Scale'].default_value = (BOX[2] - BOX[0], BOX[3] - BOX[1], 1); n.links.new(g.outputs[0], q.inputs[0]); n.links.new(q.outputs[0], i.inputs[0]); z = n.nodes.new('ShaderNodeSeparateColor'); n.links.new(i.outputs[0], z.inputs[0])
            x = n.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.inputs[6].default_value = rgb('2f8f8c'); x.inputs[7].default_value = rgb('0c3a4c'); n.links.new(z.outputs[1], x.inputs[0]); y = n.nodes.new('ShaderNodeMix'); y.data_type = 'RGBA'; k = n.nodes.new('ShaderNodeMath'); k.operation = 'MULTIPLY'; k.inputs[1].default_value = .72; n.links.new(z.outputs[0], k.inputs[0]); n.links.new(k.outputs[0], y.inputs[0]); n.links.new(x.outputs[2], y.inputs[6]); y.inputs[7].default_value = rgb('d8c48c'); n.links.new(y.outputs[2], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .30
    return made
def ready():
    """For baking: a lighter soil, its picture drawn from straight above."""
    made = bring(); o = made['Soil'][0]; m = o.modifiers.new('d', 'DECIMATE'); m.ratio = .38; bpy.context.view_layer.objects.active = o; bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.ops.object.modifier_apply(modifier='d')
    for n in ('Soil', 'Water'):
        me = made[n][0].data; v = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', v); v = v.reshape(-1, 3); k = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', k); x0, y0, x1, y1 = BOX; uv = np.c_[(v[k, 0] - x0) / (x1 - x0), (v[k, 1] - y0) / (y1 - y0)]; me.uv_layers.new(name='UV').data.foreach_set('uv', uv.ravel()); print('map', n, len(me.polygons), v.min(0).round(2), v.max(0).round(2), uv.min(0).round(3), uv.max(0).round(3))

# ---- the raised table's map: half a metre to one unit, its own pictures from land.py
KT, UP = .5, .4375; MIDX, MIDY = -.10, -.05
def spread(xy): return np.c_[xy[:, 0] * KT + MIDX, xy[:, 1] * KT + MIDY]
def pieces():
    """Everything of the map in game units: land with its cliffs, sea, towns, labels, roads."""
    from land import BOX as B
    from shapes import letters
    d = np.load('D:/code/OpenNV/local/map-world/pieces.npz'); out = {}
    r, t = d['Soil|v'], d['Soil|t']; me = bpy.data.meshes.new('l'); me.from_pydata(r[:, :3].tolist(), [], t.tolist()); o = bpy.data.objects.new('l', me); bpy.context.collection.objects.link(o)
    import bmesh; bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=.0004); bm.to_mesh(me); bm.free(); m = o.modifiers.new('d', 'DECIMATE'); m.ratio = .32; me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); me.calc_loop_triangles(); v = np.array([q.co[:] for q in me.vertices]); t = np.array([q.vertices[:] for q in me.loop_triangles]); face = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); face /= np.maximum(np.linalg.norm(face, axis=1, keepdims=True), 1e-12)
    bpy.data.objects.remove(o); print('soil', len(t), 'steep', (np.abs(face[:, 2]) < .35).sum(), 'under', (face[:, 2] < -.35).sum()); ok = face[:, 2] > -.35; t, face = t[ok], face[ok]
    from land import inside, SHORE
    mid = v[t].mean(1); low = v[t][:, :, 2].min(1); cliff = (face[:, 2] < .35) & (low < .02)
    edge = np.unique(t[cliff]); q = v[edge, :2]; ring = np.vstack([SHORE, SHORE[:1]]); best, spot, gone = np.full(len(q), 9.), q.copy(), 0.   # the coast was cut in steps: lay it on the drawn line, broken a little
    for a, b in zip(ring[:-1], ring[1:]):
        dd = b - a; L = np.hypot(*dd); k = np.clip(((q - a) @ dd) / (dd @ dd), 0, 1); near_ = a + k[:, None] * dd; far = np.hypot(*(q - near_).T); w = gone + k * L; wave = .020 * np.sin(w * 9.1) + .016 * np.sin(w * 23.7 + 1) + .008 * np.sin(w * 61 + 2); side = np.array((dd[1], -dd[0])) / L; m = far < best; best[m] = far[m]; spot[m] = (near_ + side * (wave * np.minimum(1, np.minimum(k, 1 - k) * L * 8))[:, None])[m]; gone += L
    print('coast points', len(edge), 'moved at most', best[best < .16].max().round(3), 'left', (best >= .16).sum()); ok = best < .16; v[edge[ok], :2] = spot[ok]; face = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); face /= np.maximum(np.linalg.norm(face, axis=1, keepdims=True), 1e-12); vn = np.zeros_like(v); [np.add.at(vn, t[~cliff][:, i], face[~cliff]) for i in range(3)]; vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
    place = np.c_[spread(v) * 70, (v[:, 2] * KT + UP) * 70]; uv = np.c_[(v[:, 0] - B[0]) / (B[2] - B[0]), (v[:, 1] - B[1]) / (B[3] - B[1])]; a = np.clip(vn @ np.array((-.45, .5, .74)), 0, 1) * .55 + .62
    top = np.c_[place, vn, uv, np.minimum(a, 1.)]; ct = t[cliff]; cv = v[ct]; cn = np.repeat(face[cliff][:, None], 3, 1); run = np.where(np.abs(cn[:, :, :1]) > np.abs(cn[:, :, 1:2]), cv[:, :, 1:2], cv[:, :, :1])[..., 0]; run = (run - np.floor(run.min(1, keepdims=True) / 2.2) * 2.2) / 2.6 * .24 + .004; tall = np.clip((cv[:, :, 2] + .13) / .30, 0, 1) * .066 + .006
    side = np.c_[place[ct].reshape(-1, 3), cn.reshape(-1, 3), run.ravel(), tall.ravel(), np.tile([.92], ct.size)]; used, back = np.unique(t[~cliff], return_inverse=True); out['land|v'] = np.vstack([top[used], side]).astype('f4'); out['land|t'] = np.vstack([back.reshape(-1, 3), np.arange(ct.size).reshape(-1, 3) + len(used)]); print('land', len(out['land|v']), 'points', len(out['land|t']), 'triangles', 'cliffs', cliff.sum())
    n = 24; X, Y = np.meshgrid(np.linspace(-3.56, 3.56, n + 1), np.linspace(-2.36, 2.36, n + 1)); V = np.c_[X.ravel() * 70, Y.ravel() * 70, np.full(X.size, .42 * 70)]; i = np.arange(n)[:, None] * (n + 1) + np.arange(n); T = np.stack([np.stack([i, i + 1, i + n + 2], -1), np.stack([i, i + n + 2, i + n + 1], -1)]).reshape(-1, 3); x0, y0, x1, y1 = [k / .4 for k in BOX]; out['sea|v'] = np.c_[V, np.tile((0, 0, 1.), (len(V), 1)), ((X.ravel() - MIDX) / KT - x0) / (x1 - x0), ((Y.ravel() - MIDY) / KT - y0) / (y1 - y0), 1 - .35 * np.maximum((np.abs(X.ravel()) / 3.5) ** 10, (np.abs(Y.ravel()) / 2.3) ** 10).clip(0, 1)].astype('f4'); out['sea|t'] = T
    for name in sorted({k.split('|')[0] for k in d.files if k.endswith('|t')}):
        if name.startswith('Sign') or name.startswith('Run') or name in ('Frame', 'Soil', 'Water', 'Brass', 'Later', 'Steady road'): continue
        r, t = d[name + '|v'], d[name + '|t']
        used, back = np.unique(t, return_inverse=True); r = r[used]; out['town ' + name + '|v'] = np.c_[spread(r[:, :2]) * 70, (r[:, 2] * KT + UP) * 70, r[:, 3:9]].astype('f4'); out['town ' + name + '|t'] = back.reshape(-1, 3); out['town ' + name + '|glow'] = d[name + '|glow']
    import words; land_ = out['land|v'][:, :3] / 70; (out['label plate|v'], out['label plate|t']), (out['label text|v'], out['label text|t']) = words.labels(land_)
    for name, (edge, core, tops) in words.roads(land_).items():
        out[f'road {name} edge|v'], out[f'road {name} edge|t'] = edge; out[f'road {name} core|v'], out[f'road {name} core|t'] = core
        for i, top in enumerate(tops): out[f'top {name} {i}'] = top
    return out
def show():
    """The same map for a look in Blender."""
    p = pieces()
    for key in [k[:-2] for k in p if k.endswith('|t')]:
        r, t = p[key + '|v'], p[key + '|t']; me = bpy.data.meshes.new(key); me.from_pydata((r[:, :3] / 70).tolist(), [], t.tolist()); me.normals_split_custom_set_from_vertices(r[:, 3:6].tolist()); o = bpy.data.objects.new(key, me); bpy.context.collection.objects.link(o); m = bpy.data.materials.new(key); m.use_nodes = True; n = m.node_tree; b = n.nodes['Principled BSDF']; me.materials.append(m); k = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', k)
        if key in ('land', 'sea'):
            me.uv_layers.new(name='UV').data.foreach_set('uv', r[k, 6:8].ravel())
            for f, s in (('d', 0), ('n', 1)):
                i = n.nodes.new('ShaderNodeTexImage'); i.image = bpy.data.images.load(f'{HERE}/out/{key}_{f}.png')
                if s: i.image.colorspace_settings.name = 'Non-Color'; g = n.nodes.new('ShaderNodeSeparateColor'); n.links.new(i.outputs[0], g.inputs[0]); inv = n.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1; n.links.new(g.outputs[1], inv.inputs[1]); j = n.nodes.new('ShaderNodeCombineColor'); n.links.new(g.outputs[0], j.inputs[0]); n.links.new(inv.outputs[0], j.inputs[1]); n.links.new(g.outputs[2], j.inputs[2]); q = n.nodes.new('ShaderNodeNormalMap'); n.links.new(j.outputs[0], q.inputs['Color']); n.links.new(q.outputs[0], b.inputs['Normal']); w = n.nodes.new('ShaderNodeMath'); w.operation = 'SUBTRACT'; w.inputs[0].default_value = .9; n.links.new(i.outputs[1], w.inputs[1]); n.links.new(w.outputs[0], b.inputs['Roughness'])
                else: n.links.new(i.outputs[0], b.inputs['Base Color'])
        else:
            c = me.color_attributes.new('tint', 'FLOAT_COLOR', 'POINT'); c.data.foreach_set('color', np.c_[r[:, 6:9], np.ones(len(r))].ravel().astype('f4')); a = n.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'tint'; n.links.new(a.outputs[0], b.inputs['Base Color'])
            if p[key + '|glow']: n.links.new(a.outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = min(float(p[key + '|glow']), 4) * .5; m.cycles.emission_sampling = 'NONE'
