"""slim.py <name> ...: the finished model once more, with its pictures as WebP of high quality instead of lossless ones, for the repository."""
import sys;sys.path.insert(0,__file__.replace('\\','/').rsplit('/',1)[0])
from kit import *;from make import export
FINAL=OUT/'final';FINAL.mkdir(exist_ok=True)
for name in sys.argv[sys.argv.index('--')+1:]:
    bpy.ops.wm.open_mainfile(filepath=str(OUT/f'{name}.blend'))
    for relief in [i for i in bpy.data.images if i.name.endswith('_normal')]:outward(relief,bpy.data.images[relief.name[:-6]+'orm'])
    for old in list(bpy.data.images):
        if not old.size[0]:continue
        path=FINAL/f'{old.name}.webp';old.file_format='WEBP';old.save(filepath=str(path),quality=86)
        new=bpy.data.images.load(str(path));new.colorspace_settings.name=old.colorspace_settings.name;new.pack();label=old.name;old.user_remap(new);bpy.data.images.remove(old);new.name=label;new.filepath='//'+label+'.webp';path.unlink()
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    arm=next(o for o in bpy.data.objects if o.type=='ARMATURE');objs=[o for o in bpy.data.objects if o.type=='MESH']
    export(FINAL/f'{name}.glb',arm,objs);bpy.ops.wm.save_as_mainfile(filepath=str(FINAL/f'{name}.blend'),compress=True);log(name,'blend',(FINAL/f'{name}.blend').stat().st_size//1024,'KB')
