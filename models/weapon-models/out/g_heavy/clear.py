# clear.py -- <glb>...: which loose pieces cut through the body on their way
import bpy, sys, json, math
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
way = lambda q: Vector((q[0], -q[2], q[1])); game = lambda v: tuple(round(c, 3) for c in (v.x, v.z, -v.y))
for glb in sys.argv[sys.argv.index('--') + 1:]:
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=glb); h = json.load(open(glb[:-3] + 'json'))['worked']; obs = {o.name: o for o in bpy.data.objects}; top = [o for o in obs.values() if not o.parent][0]; name = top.name
    tris = lambda o: [p.vertices[:] for p in o.data.polygons]; body = BVHTree.FromPolygons([v.co for v in top.data.vertices], tris(top)); bf = tris(top); bm = [m.name for m in top.data.materials]
    about = lambda p, d, ax: Matrix.Translation(way(p)) @ Matrix.Rotation(math.radians(d), 4, way(ax)) @ Matrix.Translation(-way(p))
    def test(piece, label, m, dark=False):
        o = obs[piece]; f = tris(o); hits = body.overlap(BVHTree.FromPolygons([m @ v.co for v in o.data.vertices], f)); q = {a for a, b in hits}
        if q: cs = [top.data.polygons[i].center for i in q]; lo = Vector([min(c[k] for c in cs) for k in range(3)]); hi = Vector([max(c[k] for c in cs) for k in range(3)]); print('PIECES', name, piece, label, len(q), 'body faces', sorted({bm[top.data.polygons[i].material_index] for i in q}), game(lo), game(hi))
        else: print('PIECES', name, piece, label, 'clear')
    for t in (0, .1, .3, .6, 1): test(h['feed']['piece'], f'feed {t}', Matrix.Translation(way(h['feed']['way']) * t))
    if 'round' in obs: [test('round', f'feed {t}', Matrix.Translation(way(h['feed']['way']) * t)) for t in (0, .3)]
    if w := h.get('work'):
        for t in (0, .3, .6, 1): test(w['piece'], f'work {t}', about(w['pivot'], w['degrees'] * t, w['axis']) if w.get('degrees') else Matrix.Translation(way(w['way']) * t))
    if 'barrels' in obs:
        b = [v.co for v in obs['barrels'].data.vertices]; z = (min(v.z for v in b) + max(v.z for v in b)) / 2
        for d in (0, 10, 20, 30, 40, 50): test('barrels', f'spin {d}', Matrix.Translation((0, 0, z)) @ Matrix.Rotation(math.radians(d), 4, 'X') @ Matrix.Translation((0, 0, -z)))
