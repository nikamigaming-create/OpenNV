import bpy,sys
a=sys.argv[sys.argv.index('--')+1:]; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=a[0])
from mathutils import Vector
for o in bpy.data.objects:
    if o.type=='ARMATURE':
        for b in o.data.bones:
            if any(k in b.name for k in('Head','Neck')): print('BONE',b.name,[round(x,3) for x in o.matrix_world@b.head_local])
    if o.type=='MESH':
        c=[o.matrix_world@Vector(v) for v in o.bound_box]; print('MESH',o.name,[m.name for m in o.data.materials][:12],[round(min(p[i] for p in c),2) for i in range(3)],[round(max(p[i] for p in c),2) for i in range(3)])
        for i,m in enumerate(o.data.materials):
            if 'lens' in m.name:
                vs=[o.matrix_world@o.data.vertices[v].co for p in o.data.polygons if p.material_index==i for v in p.vertices]
                if vs: print('LENS',m.name,[round(sum(v[k] for v in vs)/len(vs),3) for k in range(3)])
