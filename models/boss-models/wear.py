"""Dresses the measured body in the finished file, bone by bone as the game does it (rest place of the owned bone undone, then its pose)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boss_kit import *
from body import *
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath='D:/code/OpenNV/runtime/assets/classic/people/mutant_robe.glb'); cloth = [o for o in bpy.data.objects if o.type == 'MESH' and o.vertex_groups]; SKIN = bpy.data.materials.new('skin'); SKIN.use_nodes = True; SKIN.node_tree.nodes['Principled BSDF'].inputs[0].default_value = rgb('7f8a55'); data = []
for o in cloth:
    v = np.array([o.matrix_world @ x.co for x in o.data.vertices]); names = [g.name for g in o.vertex_groups]; W = np.zeros((len(v), len(names)))
    for x in o.data.vertices:
        for g in x.groups: W[x.index, g.group] = g.weight
    print(o.name, len(v), 'bones', names, 'weights sum', W.sum(1).min().round(3), W.sum(1).max().round(3), 'most', (W > 0).sum(1).max(), 'from', v.min(0).round(2), 'to', v.max(0).round(2)); data.append((o, v, names, W))
def stage(pose, x, deg):
    P = world(pose); made = []
    for o, v, names, W in data:
        h = np.c_[v / UNIT, np.ones(len(v))]; out = sum((h @ (P[n] @ np.linalg.inv(REST[n])).T)[:, :3] * W[:, k:k + 1] for k, n in enumerate(names)) * UNIT; me = o.data.copy(); me.vertices.foreach_set('co', out.astype(np.float32).ravel()); me.update(); q = bpy.data.objects.new('cloth', me); bpy.context.collection.objects.link(q); made.append(q)
    for s in shapes('bare', 'base'):
        if any(k in s['name'] for k in ('HeadGear', 'LoinCloth', 'GreaveR03', 'WristTies')) and 'all' not in sys.argv: continue
        me = bpy.data.meshes.new('body'); me.from_pydata(skinned(s, P).tolist(), [], s['f'].tolist()); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); me.materials.append(SKIN); q = bpy.data.objects.new('body', me); bpy.context.collection.objects.link(q); made.append(q)
    for q in made: q.location.x = x; q.rotation_euler.z = math.radians(deg + 180)
for o in cloth: o.hide_render = True
daylight()
for i, (p, d) in enumerate((('walk', -40), ('walk', 100), ('walk2', 40), ('walk2', 180), ('attack', 30))): stage(p, (i - 2) * 2.3, d)
shoot('wear-row', (0, 0, 1.2), 0, 16, 2.0, (1800, 520), 44, 10); [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith(('cloth', 'body'))]
stage('idle', 0, 0); shoot('wear-front', (0, 0, 1.2), -20, 4.4, 1.7, samples=12); shoot('wear-face', (0, -.45, 2.0), -24, 2.0, 1.95, samples=14)
