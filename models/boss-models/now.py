"""Pictures of the models as they are in the game's folder: now.py name[,name] """
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boss_kit import *
for name in sys.argv[sys.argv.index('--') + 1].split(','):
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=f'D:/code/OpenNV/runtime/assets/classic/creatures/{name}.glb')
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); arm.animation_data_clear(); [setattr(b, 'matrix_basis', Matrix()) for b in arm.pose.bones]
    P = [o.matrix_world @ Vector(c) for o in bpy.data.objects if o.type == 'MESH' for c in o.bound_box if o.name != 'Icosphere']; mid = sum(P, Vector()) / len(P); size = max((max(p[i] for p in P) - min(p[i] for p in P)) for i in range(3)); daylight()
    for o in bpy.data.objects:
        if o.name.startswith('Icosphere'): o.hide_render = True
    for n, d in (('a', -35), ('b', 90)): shoot(f'now-{name}-{n}', tuple(mid), d, size * 1.9, mid.z + .3, (420, 420), 45, 12)
