"""What the places of the open land are built with. Metres, Z up, the front looks along -Y, the origin lies on the ground in the middle.

Every face names what it is made of; the running game gives those names their surfaces. Colour of a corner: red says how open it lies
(dirt, drips and shade take it away), green where an edge is rubbed bare.
"""
import sys,json,math,pathlib
HERE=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(HERE.parent/'people-models'));sys.dont_write_bytecode=True
from kit import np,bpy,F,V3,nrm,turn,ell,box,cone,tube,su,ss,si,bez,mesh_of,Skin,smooth01,noise,fbm,ridged,cells,log,fresh,alone,apply,aim
import bmesh
from mathutils import Matrix,Vector
OUT=HERE/'out';OUT.mkdir(exist_ok=True);PLACES=pathlib.Path('D:/code/OpenNV/runtime/config/classic-prop-models-v1.json');FINISH=json.loads(PLACES.read_text(encoding='utf-8-sig'))['Finishes'];SURF=HERE.parent/'people-models'/'ref'/'surfaces'
turned=lambda x=0,y=0,z=0:turn(x,y,z)
def ring(n,r,start=0.):a=np.linspace(0,2*np.pi,n,endpoint=False)+start;return np.stack([np.cos(a)*r,np.sin(a)*r],1)
class Works:
    """The parts of one thing, until they are one mesh."""
    def __init__(s,name,seed=1):s.name,s.parts,s.r=name,[],np.random.default_rng(seed)
    def put(s,p,f,mat,tone=1.,smooth=35,at=(0,0,0),rot=None,rub=1.):
        p=np.asarray(p,float).reshape(-1,3);p=(p@rot.T if rot is not None else p)+np.asarray(at,float);s.parts.append((p,outward(p,[tuple(int(i) for i in q) for q in f]),mat,tone,smooth,rub));return s.parts[-1]
    # ---- plain parts
    def box(s,c,h,mat,rot=None,edge=.012,**k):
        """A block by its middle and half sizes, its edges broken."""
        return s.prism([(-h[0],-h[1]),(h[0],-h[1]),(h[0],h[1]),(-h[0],h[1])],-h[2],h[2],mat,at=c,rot=rot,edge=edge,**k)
    def prism(s,outline,low,high,mat,edge=.012,at=(0,0,0),rot=None,steps=1,**k):
        """An outline raised from low to high, with its edges broken."""
        b=bmesh.new();v=[b.verts.new((x,y,low)) for x,y in outline];f=b.faces.new(v);b.normal_update()
        if f.normal.z>0:f.normal_flip()
        g=bmesh.ops.extrude_face_region(b,geom=[f]);bmesh.ops.translate(b,verts=[x for x in g['geom'] if isinstance(x,bmesh.types.BMVert)],vec=(0,0,high-low));bmesh.ops.recalc_face_normals(b,faces=b.faces)
        if edge:bmesh.ops.bevel(b,geom=[e for e in b.edges if e.calc_face_angle(0)>.5],offset=edge,segments=steps,affect='EDGES',profile=.6)
        return s.bm(b,mat,at,rot,**k)
    def bm(s,b,mat,at=(0,0,0),rot=None,**k):
        b.verts.index_update();p=[v.co[:] for v in b.verts];f=[[v.index for v in x.verts] for x in b.faces];b.free();return s.put(p,f,mat,at=at,rot=rot,**k)
    def lathe(s,line,mat,n=24,at=(0,0,0),rot=None,wob=0.,**k):
        """A line of (radius, height) turned round, from the lower end to the upper; where the radius is nought it closes."""
        a=np.linspace(0,2*np.pi,n,endpoint=False);p=[];rows=[]
        for r,z in line:
            if r<1e-5:rows.append([len(p)]);p.append((0,0,z))
            else:rows.append(list(range(len(p),len(p)+n)));p+=[(r*math.cos(t),r*math.sin(t),z) for t in a]
        f=[]
        for u,v in zip(rows,rows[1:]):
            for i in range(n):
                j=(i+1)%n
                if len(u)==1 and len(v)==1:continue
                f.append((u[0],v[j],v[i]) if len(u)==1 else (u[i],u[j],v[0]) if len(v)==1 else (u[i],u[j],v[j],v[i]))
        p=np.array(p)
        if wob:p+=wob*np.stack([fbm(p.astype(F),.5,3+i,2) for i in range(3)],1)
        return s.put(p,f,mat,at=at,rot=rot,**k)
    def rod(s,pts,r,mat,n=6,lids=True,**k):
        """A bar, pipe or wire along points."""
        p=np.asarray(pts,float);m=len(p);r=np.broadcast_to(np.asarray(r,float),(m,));t=np.gradient(p,axis=0);t/=np.linalg.norm(t,axis=1)[:,None]+1e-9;up=min(np.eye(3),key=lambda e:np.abs(t@e).max());u=np.cross(t,up);u/=np.linalg.norm(u,axis=1)[:,None];w=np.cross(u,t);c=ring(n,1.);q=p[:,None]+r[:,None,None]*(c[None,:,:1]*u[:,None]+c[None,:,1:]*w[:,None]);f=[(i*n+j,(i+1)*n+j,(i+1)*n+(j+1)%n,i*n+(j+1)%n) for i in range(m-1) for j in range(n)]
        if lids:f+=[tuple(range(n)),tuple(range((m-1)*n,m*n))[::-1]]
        return s.put(q.reshape(-1,3),f,mat,**k)
    def ell_bar(s,a,b,w,mat,t=.008,up=(0,0,1),**k):
        """An angle iron from a to b: two flanges."""
        a,b=np.asarray(a,float),np.asarray(b,float);d=b-a;L=np.linalg.norm(d);d/=L;u=np.cross(d,up);u=u/np.linalg.norm(u) if np.linalg.norm(u)>1e-3 else np.array([1.,0,0]);v=np.cross(u,d);R=np.stack([u,v,d],1);return s.prism([(0,0),(w,0),(w,t),(t,t),(t,w),(0,w)],0,L,mat,edge=0,at=a,rot=R,**k)
    def beam(s,a,b,w,h,mat,up=(0,0,1),edge=.006,**k):
        """A plank or square bar from a to b."""
        a,b=np.asarray(a,float),np.asarray(b,float);d=b-a;L=np.linalg.norm(d);d/=L;u=np.cross(d,up);u=u/np.linalg.norm(u) if np.linalg.norm(u)>1e-3 else np.array([1.,0,0]);v=np.cross(u,d);R=np.stack([u,v,d],1);return s.prism([(-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)],0,L,mat,edge=edge,at=a,rot=R,**k)
    def bolt(s,at,out,r=.022,mat='steel_dark',**k):
        """A six-sided head on its washer."""
        R=facing(out);s.lathe([(r*1.45,0),(r*1.45,r*.25),(0,r*.25)],mat,10,at=at,rot=R,**k);return s.prism([(r*math.cos(i*math.pi/3+.3),r*math.sin(i*math.pi/3+.3)) for i in range(6)],r*.2,r*.95,mat,edge=r*.14,at=at,rot=R,**k)
    def rivets(s,a,b,n,out,r=.012,mat='steel_dark'):
        R=facing(out)
        for t in np.linspace(0,1,n):s.lathe([(r,0),(r*.8,r*.55),(0,r*.75)],mat,7,at=np.asarray(a)+(np.asarray(b)-np.asarray(a))*t,rot=R)
    def solid(s,f,lo,hi,step,mat,tris,tone=1.,smooth=60,rough=0.,size=.3,seed=5,rub=1.,times=2,at=(0,0,0),rot=None,also=()):
        """Something cast, worn or heaped, given as how far a place is from it."""
        p,q=mesh_of(f,np.asarray(lo,float),np.asarray(hi,float),step);k=Skin(p,q);k.smooth(times,.5)
        if rough:k.push(rough*fbm(k.p,size,seed,4)+.35*rough*fbm(k.p,size*.2,seed+1,3))
        me=bpy.data.meshes.new('x');me.from_pydata(k.p.tolist(),[],k.q.tolist());me.update();o=bpy.data.objects.new('x',me);bpy.context.scene.collection.objects.link(o);n=sum(len(x.vertices)-2 for x in me.polygons)
        if tris<n:m=o.modifiers.new('d','DECIMATE');m.ratio=tris/n;m.use_collapse_triangulate=True;apply(o)
        a=np.empty(len(o.data.vertices)*3,F);o.data.vertices.foreach_get('co',a);a=a.reshape(-1,3);faces=[list(x.vertices) for x in o.data.polygons];bpy.data.objects.remove(o);log(s.name,mat,'solid',n,'->',len(faces));kinds=np.zeros(len(faces),int);mid=np.array([a[q].mean(0) for q in faces],F)
        for i,(name,where) in enumerate(also):kinds[where(mid)]=i+1                                 # the same casting, laid open to what lies under it
        s.parts.append((a@rot.T+at if rot is not None else a+np.asarray(at),faces,mat,tone,smooth,rub) if not kinds.any() else (a@rot.T+at if rot is not None else a+np.asarray(at),faces,[[mat,*[x for x,_ in also]][k] for k in kinds],tone,smooth,rub))
    # ---- one mesh
    def build(s,longest=.6,dirt=.35,reach=.6,drips=.35,weather=None):
        """Joins everything, lays shade, drips, dust and rubbed edges into the corners' colours."""
        names=sorted({n for p in s.parts for n in ([p[2]] if isinstance(p[2],str) else p[2])});b=bmesh.new();tone=b.verts.layers.float.new('tone');rub=b.verts.layers.float.new('rub')
        for p,f,mat,t,angle,rb in s.parts:
            v=[b.verts.new(x) for x in p]
            for x in v:x[tone]=t;x[rub]=rb
            for z,q in enumerate(f):
                if len(set(q))<3:continue
                try:x=b.faces.new([v[i] for i in q])
                except ValueError:continue
                x.material_index=names.index(mat if isinstance(mat,str) else mat[z]);x.smooth=True
            lim=math.radians(angle);b.edges.index_update()
            for x in v:
                for e in x.link_edges:
                    if len(e.link_faces)==2 and e.link_faces[0].normal.length==0:e.link_faces[0].normal_update();e.link_faces[1].normal_update()
                    if len(e.link_faces)==2:
                        for g in e.link_faces:g.normal_update()
                        e.smooth=e.calc_face_angle(0)<lim
        for _ in range(5):                                                                       # long faces are cut, so that shade has corners to lie in
            long_=[e for e in b.edges if e.calc_length()>longest]
            if not long_:break
            bmesh.ops.subdivide_edges(b,edges=long_,cuts=1,use_grid_fill=True)
        bmesh.ops.triangulate(b,faces=[f for f in b.faces if len(f.verts)>4]);me=bpy.data.meshes.new(s.name);b.normal_update();b.to_mesh(me)
        edge=np.zeros(len(b.verts),F)
        for v in b.verts:
            c=[e.calc_face_angle_signed(0) for e in v.link_edges if len(e.link_faces)==2];edge[v.index]=max([0.]+c)*v[rub] if c else 0
        b.free();o=bpy.data.objects.new(s.name,me);bpy.context.scene.collection.objects.link(o)
        for n in names:me.materials.append(plain(n))
        me.shade_auto_smooth if False else None
        n=len(me.vertices);p=np.empty(n*3,F);me.vertices.foreach_get('co',p);p=p.reshape(-1,3);nn=np.empty(n*3,F);me.vertices.foreach_get('normal',nn);nn=nn.reshape(-1,3);t=np.empty(n,F);me.attributes['tone'].data.foreach_get('value',t)
        ao=me.color_attributes.new('ao','FLOAT_COLOR','POINT');me.color_attributes.active_color=ao;floor=ground(None);w=bpy.context.scene.world or bpy.data.worlds.new('w');bpy.context.scene.world=w;w.light_settings.distance=reach;bpy.context.scene.cycles.samples=48;alone(o);bpy.ops.object.bake(type='AO',target='VERTEX_COLORS');c=np.empty(n*4,F);ao.data.foreach_get('color',c);open_=c.reshape(-1,4)[:,0];bpy.data.objects.remove(floor);me.color_attributes.remove(ao)
        run=fbm(p*np.array([1,1,.10],F),.16,71,3);side=1-np.abs(nn[:,2]);open_=smooth01(open_,.12,.92)*t*(1-drips*side*smooth01(run,.02,.55))*(1-dirt*smooth01(p[:,2],.55,0.)*smooth01(fbm(p,.5,72,3),-.6,.35))*(1-.16*smooth01(fbm(p,1.4,73,3),.0,.6))
        if weather:open_=weather(p,nn,open_)
        col=me.color_attributes.new('Color','FLOAT_COLOR','POINT');col.data.foreach_set('color',np.c_[np.clip(open_,0,1),np.clip(edge*1.1,0,1)*smooth01(fbm(p,.35,74,3),-.5,.2),np.ones(n),np.ones(n)].astype(F).ravel());me.color_attributes.active_color=col;me.color_attributes.render_color_index=0
        for a in('tone','rub'):me.attributes.remove(me.attributes[a])
        box_uv(me);tri=sum(len(x.vertices)-2 for x in me.polygons);log(s.name,'corners',n,'triangles',tri,'size',np.round(p.max(0)-p.min(0),2),'low',round(float(p[:,2].min()),2),names);return o
def outward(p,f):
    """A closed part must look outward: if its faces enclose less than nothing they are turned."""
    sides={}
    for q in f:
        for a,b in zip(q,q[1:]+q[:1]):sides[(a,b)]=sides.get((a,b),0)+1
    if any((b,a) not in sides for a,b in sides):return f
    m=p.mean(0);v=sum(np.dot(p[q[0]]-m,np.cross(p[q[i]]-m,p[q[i+1]]-m)) for q in f[:4000] for i in range(1,len(q)-1)) if len(f)<4000 else 1.;return [q[::-1] for q in f] if v<0 else f
def facing(out):
    """Turns +z to a direction."""
    z=np.asarray(out,float);z/=np.linalg.norm(z);x=np.cross((0,0,1.) if abs(z[2])<.9 else (1.,0,0),z);x/=np.linalg.norm(x);return np.stack([x,np.cross(z,x),z],1)
def box_uv(me):
    n=len(me.loops);v=np.empty(n,np.int32);me.loops.foreach_get('vertex_index',v);p=np.empty(len(me.vertices)*3,F);me.vertices.foreach_get('co',p);p=p.reshape(-1,3)[v];k=np.empty(len(me.polygons)*3,F);me.polygons.foreach_get('normal',k);k=np.abs(k.reshape(-1,3));t=np.empty(len(me.polygons),np.int32);me.polygons.foreach_get('loop_total',t);m=np.repeat(k.argmax(1),t);uv=np.where((m==0)[:,None],p[:,1:],np.where((m==1)[:,None],p[:,::2],p[:,:2]));me.uv_layers.new(name='UVMap').data.foreach_set('uv',uv.astype(F).ravel())
def linear(c):c=np.asarray(c,float)/255;return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
THIN={'leaf','stalk','straw','cloth','hide','felt','rag'}                                          # seen from behind as well
def plain(name):
    """What is written into the file: a name and its middle colour."""
    m=bpy.data.materials.get(name)
    if m:return m
    m=bpy.data.materials.new(name);m.use_nodes=True;b=m.node_tree.nodes['Principled BSDF'];f=FINISH[name];b.inputs['Base Color'].default_value=(*linear(f['Colour']),1);b.inputs['Roughness'].default_value=f['Roughness'];b.inputs['Metallic'].default_value=f.get('Metallic',0);m.use_backface_culling=name.split('_')[0] not in THIN;return m
def write(o,models,sources):
    """The model for the game and its source for us. Nothing of anybody else's pictures is in either."""
    alone(o);bpy.ops.export_scene.gltf(filepath=str(models/f'{o.name}.glb'),use_selection=True,export_yup=True,export_vertex_color='ACTIVE',export_all_vertex_colors=True,export_animations=False,export_apply=True);bpy.data.libraries.write(str(sources/f'{o.name}.blend'),{o},compress=True,fake_user=True);log('wrote',o.name)
# ---- looking at it
_seen={}
def dress(o):
    """For pictures only: the surfaces the running game would give these names, folded, laid from three sides and shaded as its shader does it."""
    size=np.array(o.dimensions);large=2.2 if np.linalg.norm(size)>7 else 1.
    for i,m in enumerate(list(o.data.materials)):
        name=m.name.split('.')[0].split('~')[0];key=(name,large)
        if key not in _seen:_seen[key]=shown(name,large)
        o.data.materials[i]=_seen[key]
def shown(name,large):
    f=FINISH[name];file=SURF/f['Texture'].split('/')[-1].lower();im=bpy.data.images.load(str(file),check_existing=True);w,h=im.size;px=np.empty(w*h*4,F);im.pixels.foreach_get(px);px=px.reshape(h,w,4);a=f.get('Part',[0,0,1,1]);cut=px[int((1-a[3])*h):int((1-a[1])*h),int(a[0]*w):int(a[2]*w)].copy();cut[...,3]=1;mean=linear(cut[...,:3].reshape(-1,3).mean(0)*255);part=bpy.data.images.new(name+'_part',cut.shape[1],cut.shape[0]);part.pixels.foreach_set(cut.ravel());part.update();part.pack()
    m=bpy.data.materials.new(name+'~');m.use_nodes=True;t=m.node_tree;N=t.nodes.new;L=t.links.new;b=t.nodes['Principled BSDF'];co=N('ShaderNodeTexCoord');mp=N('ShaderNodeMapping');u=f['Meters']*large;v=(f.get('Across') or f['Meters'])*large;mp.inputs['Scale'].default_value=(1/u,1/u,1/v);L(co.outputs['Object'],mp.inputs[0]);tx=N('ShaderNodeTexImage');tx.image=part;tx.projection='BOX';tx.projection_blend=.25;tx.extension='MIRROR';L(mp.outputs[0],tx.inputs[0])
    def math_(op,x,y,z=None):
        n=N('ShaderNodeMath');n.operation=op
        for i,q in enumerate((x,y,z)):
            if q is None:continue
            if isinstance(q,(int,float)):n.inputs[i].default_value=q
            else:L(q,n.inputs[i])
        return n.outputs[0]
    def mix(k,x,y,kind='MIX'):
        n=N('ShaderNodeMix');n.data_type='RGBA';n.blend_type=kind
        for i,q in ((0,k),(6,x),(7,y)):
            if isinstance(q,(int,float)):n.inputs[i].default_value=q
            elif isinstance(q,tuple):n.inputs[i].default_value=(*q,1)
            else:L(q,n.inputs[i])
        return n.outputs[2]
    g=N('ShaderNodeRGBToBW');L(tx.outputs[0],g.inputs[0]);own=float(mean@[.2126,.7152,.0722]);light_=math_('POWER',math_('MAXIMUM',math_('DIVIDE',g.outputs[0],own),.02),f.get('Contrast',1.));light_=math_('MINIMUM',light_,2.6);hued=mix(1.,tx.outputs[0],tuple(1/max(x,.004) for x in mean),'MULTIPLY');gr=N('ShaderNodeCombineColor');[L(light_,gr.inputs[i]) for i in range(3)];detail=mix(f.get('Hue',.35),gr.outputs[0],hued);no=N('ShaderNodeTexNoise');no.inputs['Scale'].default_value=3.1;L(co.outputs['Object'],no.inputs['Vector']);k=f.get('Patches',.35);patch=math_('MULTIPLY_ADD',no.outputs[0],2*k,1-k);pc=N('ShaderNodeCombineColor');[L(patch,pc.inputs[i]) for i in range(3)]
    body=mix(1.,mix(1.,detail,tuple(linear(f['Colour'])),'MULTIPLY'),pc.outputs[0],'MULTIPLY');vc=N('ShaderNodeVertexColor');vc.layer_name='Color';sp=N('ShaderNodeSeparateColor');L(vc.outputs[0],sp.inputs[0]);sm=N('ShaderNodeMapRange');sm.interpolation_type='SMOOTHSTEP';L(math_('ADD',math_('MULTIPLY',no.outputs[0],.6),math_('MULTIPLY',light_,.25)),sm.inputs[0]);sm.inputs[1].default_value=.35;sm.inputs[2].default_value=.7
    e=math_('MULTIPLY',math_('MULTIPLY',sp.outputs[1],f.get('Wear',.5)),sm.outputs[0]);pale=mix(1.,mix(1.,body,(1.7,1.7,1.7),'MULTIPLY'),(.03,.03,.03),'ADD');body=mix(e,body,pale);shade=math_('MULTIPLY_ADD',sp.outputs[0],.58,.42);sc=N('ShaderNodeCombineColor');[L(shade,sc.inputs[i]) for i in range(3)];L(mix(1.,body,sc.outputs[0],'MULTIPLY'),b.inputs['Base Color']);b.inputs['Roughness'].default_value=f['Roughness'];b.inputs['Metallic'].default_value=f.get('Metallic',0);bu=N('ShaderNodeBump');bu.inputs['Distance'].default_value=.02*u;bu.inputs['Strength'].default_value=.35*f.get('Relief',1);L(g.outputs[0],bu.inputs['Height']);L(bu.outputs[0],b.inputs['Normal']);return m
def ground(mat='dirt',size=60.,hole=None):
    me=bpy.data.meshes.new('floor');me.from_pydata([(-size,-size,0),(size,-size,0),(size,size,0),(-size,size,0)],[],[(0,1,2,3)]);o=bpy.data.objects.new('floor',me);bpy.context.scene.collection.objects.link(o)
    if mat:
        c=me.color_attributes.new('Color','FLOAT_COLOR','POINT');c.data.foreach_set('color',np.tile([1.,0,1,1],4).astype(F));me.materials.append(shown(mat,3.))
    return o
def day(height=38,round_=-52,strength=1.):
    """A clear afternoon in the desert."""
    sc=bpy.context.scene;w=bpy.data.worlds.new('sky');sc.world=w;w.use_nodes=True;n=w.node_tree;s=n.nodes.new('ShaderNodeTexSky')
    kinds=[x.identifier for x in s.bl_rna.properties['sky_type'].enum_items];s.sky_type=next(k for k in('MULTIPLE_SCATTERING','NISHITA','HOSEK_WILKIE') if k in kinds);s.sun_disc=False;s.sun_elevation=math.radians(height);s.sun_rotation=math.radians(round_);n.links.new(s.outputs[0],n.nodes['Background'].inputs[0]);n.nodes['Background'].inputs[1].default_value=.10*strength
    l=bpy.data.lights.new('sun','SUN');l.energy=3.6*strength;l.angle=.009;l.color=(1,.90,.76);o=bpy.data.objects.new('sun',l);sc.collection.objects.link(o);a,b=math.radians(height),math.radians(round_);o.rotation_euler=(Vector((0,0,0))-Vector((math.sin(b)*math.cos(a),-math.cos(b)*math.cos(a),math.sin(a)))).to_track_quat('-Z','Y').to_euler()
def shoot(name,eye,to,lens=35,size=(1280,720),spp=48):
    sc=bpy.context.scene;sc.cycles.samples=spp;sc.cycles.use_denoising=True;sc.render.resolution_x,sc.render.resolution_y=size;sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast';cam=bpy.data.objects.get('cam') or bpy.data.objects.new('cam',bpy.data.cameras.new('cam'))
    if cam.name not in sc.collection.objects:sc.collection.objects.link(cam)
    cam.data.lens=lens;cam.data.clip_end=2000;sc.camera=cam;cam.location=eye;aim(cam,to);sc.render.image_settings.file_format='JPEG';sc.render.image_settings.quality=92;sc.render.filepath=str(OUT/f'{name}.jpg');bpy.ops.render.render(write_still=True);log('shot',name)
def show(kinds,scenes,company={}):
    """<name>[,<name>] [<view>,<view>|all] [large|ship]: makes one after the other and photographs it; "ship" also writes the files."""
    a=sys.argv[sys.argv.index('--')+1:];large='large' in a or 'ship' in a
    for name in a[0].split(','):
        fresh();_seen.clear();o=kinds[name]()
        if 'ship' in a:(OUT/'ship').mkdir(exist_ok=True);write(o,OUT/'ship',OUT/'ship')
        else:bpy.data.libraries.write(str(OUT/f'{name}.blend'),{o},compress=True,fake_user=True)
        dress(o);ground();day();company.get(name,lambda:None)();views=scenes[name];pick=list(views) if len(a)<2 or a[1]=='all' else [v for v in a[1].split(',') if v in views]
        for v in pick:e,t,l=views[v];shoot(f'{name}_{v}',e,t,l,size=(1600,900) if large else (640,360),spp=72 if large else 16)
