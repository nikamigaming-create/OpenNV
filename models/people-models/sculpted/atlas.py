"""atlas.py <person>: the head's picture, to see what its pieces are given."""
import sys;sys.path.insert(0,__file__.replace('\\','/').rsplit('/',1)[0])
from kit import *
n=sys.argv[-1];bpy.ops.wm.open_mainfile(filepath=str(OUT/f'{n}.blend'));i=bpy.data.images[{'lieutenant':'lt'}.get(n,n)+'_head_base'];i.scale(1000,1000);i.file_format='PNG';i.save(filepath=str(OUT/'zoom.png'))
