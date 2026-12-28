import bpy,glob,os,sys
bpy.ops.wm.read_factory_settings(use_empty=True)
fs=sorted(glob.glob('D:/code/OpenNV/local/weapon-models/out/*/*.glb'))
for i,f in enumerate(fs):
    before=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f); new=[o for o in bpy.data.objects if o not in before]
    c=bpy.data.collections.new(os.path.basename(f)[:-4]); bpy.context.scene.collection.children.link(c)
    for o in new:
        for k in list(o.users_collection): k.objects.unlink(o)
        c.objects.link(o)
        if o.parent is None: o.location.x+=(i%10)*1.6; o.location.y+=(i//10)*.8
seen={}
for o in bpy.data.objects:
    for s in o.material_slots:
        if s.material: s.material=seen.setdefault(s.material.name.split('.')[0],s.material)
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath='D:/code/OpenNV/art/classic/weapons/weapons.blend',compress=True)
print('BLEND',len(fs),len(bpy.data.materials))
