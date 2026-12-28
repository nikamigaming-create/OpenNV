"""How much skin can be seen from outside through or around the finished robe: from each point of skin, lines go out all round and up."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boss_kit import *
from body import *
from mathutils.bvhtree import BVHTree
import collections
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath='D:/code/OpenNV/runtime/assets/classic/people/mutant_robe.glb'); C = []
for o in [o for o in bpy.data.objects if o.type == 'MESH' and o.vertex_groups]:
    v = np.array([o.matrix_world @ x.co for x in o.data.vertices]); names = [g.name for g in o.vertex_groups]; W = np.zeros((len(v), len(names)))
    for x in o.data.vertices:
        for g in x.groups: W[x.index, g.group] = g.weight
    C.append((v, names, W, [tuple(p.vertices) for p in o.data.polygons]))
B_ = list(shapes('bare', 'base')); away = [Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))) for e in (0, .5, 1.1) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)]
for pose in (None, 'idle', 'walk', 'walk2', 'attack', 'hit'):
    P = world(pose); trees = []
    for v, names, W, f in C: h = np.c_[v / UNIT, np.ones(len(v))]; trees.append(BVHTree.FromPolygons((sum((h @ (P[n] @ np.linalg.inv(REST[n])).T)[:, :3] * W[:, k:k + 1] for k, n in enumerate(names)) * UNIT).tolist(), f))
    skin = [(s['name'], skinned(s, P), main_bone(s), s['f']) for s in B_]; body = [BVHTree.FromPolygons(v.tolist(), f.tolist()) for _, v, _, f in skin]; seen = collections.Counter()
    for name, v, b, _ in skin:
        for p, bone in zip(v, b):
            if any(k in bone for k in ('Hand', 'Finger', 'Head', 'Neck1')) or any(k in name for k in ('teeth', 'Teeth', 'tongue', 'bands')): continue
            p = Vector(p)
            for d in away:
                if all(t.ray_cast(p + d * .004, d)[0] is None for t in trees + body): seen[name.split(':')[0], bone.replace('Bip01 ', ''), 'z %.1f' % p.z] += 1; break
    print(pose, sum(seen.values()), {k: n for k, n in seen.items() if not k[0].startswith(('Boots', 'WristTies')) and 'Ponytail' not in k[1]}, flush=True)
