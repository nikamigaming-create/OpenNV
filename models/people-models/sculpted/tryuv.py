"""tryuv.py <name>: lays a finished head out again and keeps the picture of the layout in out/layout_<name>.png."""
import sys;sys.path.insert(0,__file__.replace('\\','/').rsplit('/',1)[0])
from man import *
import harold
HO=V3(0,3,170);PIECES={'harold_grown':harold.pieces,'harold':harold.pieces,'hakunin':lambda:sheet(lambda P:(nrm((P-V3(0,4.8,-7.2))/V3(2.8,3.8,1.7))<1.05).astype(int),[((7.1,-1.1,-.9),1.),((-7.1,-1.1,-.9),1.)],-.2,-13.,5.6)};name=sys.argv[-1];bpy.ops.wm.open_mainfile(filepath=newest(name));o=bpy.data.objects[name+'_head'];o.shape_key_clear();lab=PIECES[name]()
unwrap(o,lambda c,n:lab(c-HO,n),slits=[lambda a,b:a[0]*b[0]<=0 and a[1]-3<-3],worth=WORTH)
own,cell,place,area,real=spread(o.data,1000);c=np.empty(len(o.data.polygons)*3,F);o.data.polygons.foreach_get('center',c);n=np.empty(len(c),F);o.data.polygons.foreach_get('normal',n);l=lab(c.reshape(-1,3)*100-HO,n.reshape(-1,3));poly=np.empty(len(o.data.loop_triangles),np.int32);o.data.loop_triangles.foreach_get('polygon_index',poly)
tone=np.random.default_rng(4).random((14,3))*.7+.3;px=np.zeros((1000*1000,4),F);px[:,3]=1;grid=((np.floor(place[:,0])+np.floor(place[:,1])+np.floor(place[:,2]))%2)*.35+.65;px[cell,:3]=tone[l[poly[own]]]*grid[:,None]
i=bpy.data.images.new('layout',1000,1000);i.pixels.foreach_set(px.reshape(1000,1000,4).transpose(1,0,2).ravel());i.file_format='PNG';i.filepath_raw=str(OUT/f'layout_{name}.png');i.save();log({int(k):int((l==k).sum()) for k in np.unique(l)},faults(o.data))
