# Packs the pictures of a .blend as JPEG, which is enough for a source whose finished pictures are in the .glb.
import bpy,sys,os,tempfile
path=sys.argv[sys.argv.index('--')+1]; tmp=tempfile.mkdtemp()
scene=bpy.context.scene; s=scene.render.image_settings
total=0
for im in list(bpy.data.images):
    if im.source not in('FILE','GENERATED') or im.size[0]<256 or im.name in('Render Result','Viewer Node'): continue
    if im.users==0: bpy.data.images.remove(im); continue
    f=os.path.join(tmp,'%03d.jpg'%total); total+=1
    try:
        cs=im.colorspace_settings.name
        im.filepath_raw=f; im.file_format='JPEG'; im.save(quality=82)
        if im.packed_file: im.unpack(method='REMOVE')
        im.source='FILE'; im.filepath=f; im.reload(); im.colorspace_settings.name=cs; im.pack()
        im.filepath='//'+im.name.split('.')[0]+'.jpg'
    except Exception as e: print('KEPT',im.name,e)
bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index('--')+2],compress=True)
print('PACKED',total)
