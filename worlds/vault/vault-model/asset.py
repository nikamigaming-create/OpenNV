"""asset.py <look|make> <what> ... : one of the things that stand in the game's vault (map, sign, road).
look  w h samples cpu|gpu views...   the surfaces as they are drawn, in a plain lit room
make  culls, unfolds and bakes colour, relief, shine and contact shade; writes out/<what>.npz and out/bake/*.png"""
import sys, os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy, math, time, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
a = sys.argv[sys.argv.index('--') + 1:]; job, what = a[0], a[1]
bpy.ops.wm.read_factory_settings(use_empty=True); import scene, skins, boss_kit
from hall import A
ALL = dict(cab=dict(side=dict(cab=4096, wheel=1024, dials=512, glow=256), join=dict(cab='cab', wheel='wheel', dials='dials', glow='glow')), map=dict(side=dict(table=4096, desk=2048, step=1024, glow=512), join=dict(table='table', desk='desk', step='step', glow='glow')), sign=dict(side=dict(sign=2048, glow=512), join=dict(sign='sign', bulbs='glow', neon='glow', glow='glow')), road=dict(side=dict(road=4096, glow=1024, fail=256, fail2=256), join=dict(road='road', bulbs='glow', neon='glow', glow='glow', panel='glow', fail='fail', fail2='fail2')), plates=dict(side=dict(plates=2048), join={f'plate{k}': 'plates' for k in range(4)}))[what]
def build():
    if what == 'map': import table; table.table(); A.at = np.eye(4); table.platform()
    elif what == 'cab': import cab; cab.cab()
    else: import signs; getattr(signs, what)()
    print(what, A.triangles(), {g: A.triangles(g) for g in {p['g'] for p in A.parts}}, flush=True); return A.parts
def eyes():
    if what == 'map': return np.array([(x, y, z) for z in (.7, 1.3, 1.75, 2.3) for x in np.arange(-7, 7.1, 1.75) for y in np.arange(-6, 6.1, 1.5) if abs(x) > 4.3 or abs(y) > 3.0] + [(x, -3.7, 2.1) for x in (-1.4, 0, 1.4)] + [(-4.3, y, 1.7) for y in (-1, 1)] + [(4.3, y, 1.7) for y in (-1, 1)] + [(x, 3.0, 1.7) for x in (-2, 0, 2)] + [(x, -3.0, 1.75) for x in (-1.6, 0, 1.6)])
    if what == 'cab': import cab; return np.array(cab.eyes)
    import signs; return signs.EYES[what]
def cull(parts):
    v = np.vstack([p['v'] for p in parts]); f, owner, n = [], [], 0
    for i, p in enumerate(parts): f += [tuple(k + n for k in q) for q in p['f']]; owner += [i] * len(p['f']); n += len(p['v'])
    tree = BVHTree.FromPolygons([tuple(q) for q in v], f, all_triangles=False); E = eyes(); keep = {}; t0 = time.time()
    for i, q in enumerate(f):
        P = v[list(q)]; mid = P.mean(0); normal = np.zeros(3)
        for k in range(1, len(q) - 1): normal += np.cross(P[k] - P[0], P[k + 1] - P[0])
        L = np.linalg.norm(normal)
        if L < 1e-10: continue
        normal /= L; way = E - mid; side = (way / np.linalg.norm(way, axis=1)[:, None]) @ normal; spots = [mid] + ([mid + (p - mid) * .85 for p in P] if L > .002 else [mid + (P[0] - mid) * .7] if L > .0002 else [])
        for sgn in (1, -1):
            order = np.argsort(-side * sgn); order = order[side[order] * sgn > .02]; hit = False
            for e in order[:: max(1, len(order) // 16)]:
                for s in spots:
                    d = Vector(E[e] - s); D = d.length; d /= D
                    if tree.ray_cast(Vector(s) + Vector(normal * sgn * .0012) + d * .0012, d, D)[0] is None: hit = True; break
                if hit: break
            if hit: keep[i] = sgn; break
    out, i = [], 0
    for p in parts:
        g = []
        for q in p['f']:
            s = keep.get(i, 0); i += 1
            if s: g.append(q if s > 0 else q[::-1])
        if g: used = sorted({k for q in g for k in q}); new = {k: j for j, k in enumerate(used)}; out.append(dict(p, v=p['v'][used], loc=p['loc'][used], f=[tuple(new[k] for k in q) for q in g]))
    print('faces', len(f), 'kept', len(keep), 'triangles', sum(len(q) - 2 for p in out for q in p['f']), '%.0f s' % (time.time() - t0), flush=True); return out
def unfold(o, side):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; me = o.data; me.uv_layers.new(name='UV'); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0, area_weight=.3, correct_aspect=True, scale_to_bounds=False); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode='OBJECT')
    turns = [p.loop_total for p in me.polygons]; mid = np.empty(len(me.polygons) * 3); me.polygons.foreach_get('center', mid); cell = np.floor(mid.reshape(-1, 3) / 1.0 + .37).astype(int); d = np.empty(len(me.polygons)); me.attributes['dense'].data.foreach_get('value', d); per = np.repeat((cell * (7., 113., 1741.)).sum(1), turns); uv = np.empty(len(me.loops) * 2, 'f4'); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2) * np.repeat(d, turns)[:, None]; uv[:, 0] += per % 97 * 3; uv[:, 1] += per // 97 % 89 * 3; me.uv_layers[0].data.foreach_set('uv', uv.ravel())
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=2.2 / side, shape_method='CONVEX'); bpy.ops.object.mode_set(mode='OBJECT'); me.uv_layers[0].data.foreach_get('uv', uv := np.empty(len(me.loops) * 2, 'f4')); uv = uv.reshape(-1, 2); area = world = 0.
    for p in me.polygons: q = uv[p.loop_start:p.loop_start + p.loop_total]; area += abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - q[:, 1] * np.roll(q[:, 0], -1))) / 2; world += p.area
    print(f'{o.name}: {world:.0f} m2, picture used {area:.0%}, {1000 * math.sqrt(world / area) / side:.1f} mm a dot', flush=True)
if job == 'look':
    w, h, n, gpu = int(a[2]), int(a[3]), int(a[4]), a[5] == 'gpu'; made = scene.meshes(build(), skins.make)
    import rooms_for_looking as room; room.stage(what)
    for name in a[6:]: scene.VIEWS[name] = room.VIEWS[name]; scene.shoot(name, (w, h), n, gpu); print('seen', name, flush=True)
else:
    parts = cull(build())
    for p in parts: p['g'] = ALL['join'][p['g']]
    made = scene.meshes(parts, skins.make); [unfold(o, ALL['side'][g]) for g, o in made.items()]
    SMALL = 'small' in a; sc = scene.device(not SMALL); sc.cycles.use_denoising = False; sc.cycles.use_adaptive_sampling = False; sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'; sc.view_settings.exposure = 0; sc.render.bake.margin = 8; sc.render.bake.margin_type = 'EXTEND'; os.makedirs(HERE + '/out/bake', exist_ok=True); out = {}
    def onto(o, kind, image, node):
        for m in {s.material for s in o.material_slots}:
            t = m.node_tree; q = t.nodes.get('PICTURE') or t.nodes.new('ShaderNodeTexImage'); q.name = 'PICTURE'; q.image = image; [setattr(k, 'select', False) for k in t.nodes]; q.select = True; t.nodes.active = q; e = t.nodes.get(node) or next(k for k in t.nodes if k.type in ('EMISSION', 'BSDF_PRINCIPLED')); u = next(k for k in t.nodes if k.type == 'OUTPUT_MATERIAL'); t.links.new(e.outputs[0], u.inputs[0])
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.bake(type=kind, use_clear=True)
    from skins import MAKE
    for g, o in made.items():
        side = ALL['side'][g] // (8 if SMALL else 1)
        for kind, node, name, n, plain in (('EMIT', 'COLOUR', 'd', 24, False),) if g in ('glow', 'fail', 'fail2') else (('EMIT', 'COLOUR', 'd', 24, False), ('EMIT', 'SHINE', 's', 12, True), ('NORMAL', 'SEEN', 'n', 24, True)):
            t0 = time.time(); sc.cycles.samples = n; i = bpy.data.images.new(g + name, side, side, float_buffer=not plain, alpha=False); i.colorspace_settings.name = 'Non-Color' if plain else 'Linear Rec.709'; onto(o, kind, i, node); px = np.empty(side * side * 4, 'f4'); i.pixels.foreach_get(px); px = px.reshape(side, side, 4)[::-1, :, :3]; bpy.data.images.remove(i)
            if not plain:
                if g in ('glow', 'fail', 'fail2'): px = px / np.maximum(px.max(-1, keepdims=True), 1.)                              # keeps its colour, does not burn out
                px = np.where(px <= .0031308, px * 12.92, 1.055 * np.maximum(px, 1e-6) ** (1 / 2.4) - .055)
            np.save(f'{HERE}/out/bake/{g}_{name}.npy' if what == 'map' or g == what else f'{HERE}/out/bake/{g}_{what}_{name}.npy', (np.clip(px, 0, 1) * 255 + .5).astype('u1')); print('baked', g, name, '%.0f s' % (time.time() - t0), flush=True)
        if 'glow' in made and g not in ('glow', 'fail', 'fail2') and g != 'step':                                  # the light its own lamps throw on it, for the game's glow picture
            t0 = time.time(); half = side // 2 if side > 2048 // (8 if SMALL else 1) else side; [setattr(q, 'hide_render', n.startswith('fail')) for n, q in made.items()]
            for m in {s.material for n, q in made.items() if n == 'glow' for s in q.material_slots}: m.cycles.emission_sampling = 'FRONT_BACK'
            sc.world = bpy.data.worlds.get('black') or bpy.data.worlds.new('black'); sc.world.color = (0, 0, 0); r = sc.render.bake; r.use_pass_direct = r.use_pass_indirect = r.use_pass_color = True; sc.cycles.samples = 24 if SMALL else 256; i = bpy.data.images.new(g + 'g', half, half, float_buffer=True, alpha=False); i.colorspace_settings.name = 'Linear Rec.709'; onto(o, 'DIFFUSE', i, 'SEEN'); px = np.empty(half * half * 4, 'f4'); i.pixels.foreach_get(px); px = px.reshape(half, half, 4)[::-1, :, :3]; bpy.data.images.remove(i); [setattr(q, 'hide_render', False) for q in made.values()]
            lum = px.max(-1); top = np.quantile(lum[lum > .002], .985) if (lum > .002).any() else 1.; print('own light', g, 'top', top.round(3), 'lit', (lum > .02).mean().round(2), '%.0f s' % (time.time() - t0), flush=True); px = px * {'map': .38, 'sign': .60, 'road': .45, 'cab': .55}[what] / top; px = px / np.maximum(1, px.max(-1, keepdims=True)); np.save(f'{HERE}/out/bake/{g}_g.npy', (np.clip(np.where(px <= .0031308, px * 12.92, 1.055 * np.maximum(px, 1e-6) ** (1 / 2.4) - .055), 0, 1) * 255 + .5).astype('u1'))
        me = o.data; me.calc_loop_triangles(); k = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', k); shade = np.ones(len(k))
        if g not in ('glow', 'fail', 'fail2'): c = me.color_attributes.new('shade', 'FLOAT_COLOR', 'CORNER'); me.color_attributes.active_color = c; sc.render.bake.target = 'VERTEX_COLORS'; sc.cycles.samples = 64; w = bpy.data.worlds.get('w') or bpy.data.worlds.new('w'); sc.world = w; w.light_settings.distance = .45; onto(o, 'AO', None, 'SEEN'); q = np.empty(len(k) * 4, 'f4'); me.color_attributes['shade'].data.foreach_get('color', q); shade = q.reshape(-1, 4)[:, 0]; sc.render.bake.target = 'IMAGE_TEXTURES'
        v = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', v); v = v.reshape(-1, 3)[k]; nr = np.empty(len(k) * 3); me.corner_normals.foreach_get('vector', nr); uv = np.empty(len(k) * 2); me.uv_layers[0].data.foreach_get('uv', uv); t = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get('loops', t); names = [m.name for m in me.materials]; which = np.empty(len(me.polygons), int); me.polygons.foreach_get('material_index', which); tri = np.empty(len(me.loop_triangles), int); me.loop_triangles.foreach_get('polygon_index', tri)
        row = np.c_[v * 70, nr.reshape(-1, 3), uv.reshape(-1, 2), shade]; _, first, back = np.unique(np.c_[row[:, :3].round(3), row[:, 3:6].round(2), row[:, 6:8].round(6)], axis=0, return_index=True, return_inverse=True); out[g + '|v'] = row[first].astype('f4'); out[g + '|t'] = back.reshape(-1)[t].reshape(-1, 3); out[g + '|m'] = which[tri]; out[g + '|names'] = np.array(names); print(g, len(first), 'points', len(tri), 'triangles', flush=True)
    if what == 'map': import map_; out.update(map_.pieces())
    np.savez_compressed(f'{HERE}/out/{what}.npz', **out)
