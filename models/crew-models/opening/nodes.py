import bpy,sys
from mathutils import Vector
a=sys.argv[sys.argv.index('--')+1:]; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=a[0])
for o in sorted(bpy.data.objects,key=lambda o:o.name):
    if any(o.name.startswith(k) for k in a[1:]):
        ms=[c for c in [o]+list(o.children_recursive) if c.type=='MESH']
        for m in ms:
            c=[m.matrix_world@Vector(v) for v in m.bound_box]; f=lambda p:(round(p.x,2),round(p.z,2),round(-p.y,2)); lo=Vector([min(p[i] for p in c) for i in range(3)]); hi=Vector([max(p[i] for p in c) for i in range(3)])
            print('NODE',o.name,'at',f(o.matrix_world.translation),'from',f(lo),'to',f(hi),[x.name for x in m.data.materials][:6])
