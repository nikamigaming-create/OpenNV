"""Sculpting kit for the people of our own: soft solids, brush strokes, painted masks, baking and looking.
Everything is in centimetres while sculpting (x to their right, y forward, z up) and in metres once it is a mesh."""
import bpy, bmesh, math, time, ctypes, sys
import numpy as np
import openvdb
from pathlib import Path
HERE=Path(__file__).resolve().parent; OUT=HERE/'out'; OUT.mkdir(exist_ok=True)
import subprocess
try: ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
except Exception: pass
THREADS=4; F=np.float32; _t=time.time()
def log(*a): print(f'[{time.time()-_t:6.1f}]',*a,flush=True)
def V3(*a): return np.array(a,F)

# ---- soft solids: every function takes points (n,3) and gives a distance -------------------------------------------------
def nrm(q): return np.sqrt(np.einsum('ij,ij->i',q,q))
def turn(rx=0,ry=0,rz=0):
    a,b,c=np.radians([rx,ry,rz]); X=np.array([[1,0,0],[0,np.cos(a),-np.sin(a)],[0,np.sin(a),np.cos(a)]]);Y=np.array([[np.cos(b),0,np.sin(b)],[0,1,0],[-np.sin(b),0,np.cos(b)]]);Z=np.array([[np.cos(c),-np.sin(c),0],[np.sin(c),np.cos(c),0],[0,0,1]])
    return (Z@Y@X).astype(F)
def ell(P,c,r,rot=None):
    q=P-np.asarray(c,F)
    if rot is not None:q=q@rot
    r=np.asarray(r,F)*np.ones(3,F);k0=nrm(q/r);k1=nrm(q/(r*r));return k0*(k0-1)/np.maximum(k1,1e-6)
def box(P,c,h,r=0,rot=None):
    q=P-np.asarray(c,F)
    if rot is not None:q=q@rot
    q=np.abs(q)-np.asarray(h,F)+r;return nrm(np.maximum(q,0))+np.minimum(q.max(1),0)-r
def cone(P,a,b,ra,rb):
    a=np.asarray(a,F);d=np.asarray(b,F)-a;t=np.clip((P-a)@d/max(d@d,1e-9),0,1);return nrm(P-a-t[:,None]*d)-(ra+(rb-ra)*t)
def tube(P,pts,rad,k=0):
    pts=np.asarray(pts,F);rad=np.broadcast_to(np.asarray(rad,F),(len(pts),));out=None
    for i in range(len(pts)-1):
        d=cone(P,pts[i],pts[i+1],rad[i],rad[i+1]);out=d if out is None else su(out,d,k) if k else np.minimum(out,d)
    return out
def su(a,b,k=1.):
    h=np.clip(.5+.5*(b-a)/k,0,1);return b+(a-b)*h-k*h*(1-h)
def ss(a,b,k=1.): return -su(-a,b,k)
def si(a,b,k=1.): return -su(-a,-b,k)
def both(P,f,k=None):
    M=P*np.array([-1,1,1],F);a,b=f(P),f(M);return np.minimum(a,b) if k is None else su(a,b,k)
def bez(pts,n=24):
    """A smooth line through the points."""
    p=np.asarray(pts,float);p=np.vstack([2*p[0]-p[1],p,2*p[-1]-p[-2]]);out=[]
    m=max(2,n//(len(p)-3))
    for i in range(1,len(p)-2):
        for t in np.linspace(0,1,m,endpoint=i==len(p)-3):
            a,b,c,d=p[i-1:i+3];out.append(.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return np.array(out,F)

def mesh_of(f,lo,hi,step):
    """The skin of a solid as points and quads."""
    B=8;lo=np.asarray(lo,float);n=(np.ceil((np.asarray(hi)-lo)/step/B).astype(int));bg=3*step
    ax=[lo[i]+(np.arange(n[i])*B+B/2-.5)*step for i in range(3)];g=np.stack(np.meshgrid(*ax,indexing='ij'),-1).reshape(-1,3).astype(F)
    d=np.concatenate([f(c) for c in np.array_split(g,max(1,len(g)//400000))]).reshape(n)
    a=np.where(d<0,-bg,bg).astype(F).repeat(B,0).repeat(B,1).repeat(B,2);near=np.argwhere(np.abs(d)<B*step*1.45)
    o=np.stack(np.meshgrid(*[np.arange(B)]*3,indexing='ij'),-1).reshape(-1,3)
    for part in np.array_split(near,max(1,len(near)//3000)):
        idx=(part[:,None]*B+o[None]).reshape(-1,3);v=f((lo+idx*step).astype(F));a[idx[:,0],idx[:,1],idx[:,2]]=np.clip(v,-bg,bg)
    grid=openvdb.FloatGrid(bg);grid.gridClass=openvdb.GridClass.LEVEL_SET;grid.copyFromArray(a);p,q=grid.convertToQuads(0.)
    p=(p*step+lo).astype(F);q=q.astype(np.int64)[:,::-1];return p,q

# ---- working on the points of a skin -------------------------------------------------------------------------------------
class Skin:
    def __init__(s,p,q): s.p,s.q=p.astype(F),q;s.edges=None;s.m={};s.normals()
    def tris(s): return np.concatenate([s.q[:,[0,1,2]],s.q[:,[0,2,3]]]) if s.q.shape[1]==4 else s.q
    def normals(s):
        t=s.tris();c=np.cross(s.p[t[:,1]]-s.p[t[:,0]],s.p[t[:,2]]-s.p[t[:,0]]);n=np.zeros((len(s.p),3))
        for k in range(3):
            for a in range(3):n[:,a]+=np.bincount(t[:,k],c[:,a],len(s.p))
        s.n=(n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)).astype(F);return s.n
    def link(s):
        if s.edges is None:
            k=s.q.shape[1];e=np.concatenate([s.q[:,[i,(i+1)%k]] for i in range(k)]);e=np.sort(e,1);s.edges=np.unique(e[:,0]*len(s.p)+e[:,1]);s.edges=np.stack([s.edges//len(s.p),s.edges%len(s.p)],1);s.deg=np.maximum(np.bincount(s.edges.ravel(),minlength=len(s.p)),1)
        return s.edges
    def mean(s,x):
        e=s.link();n=len(s.p);one=x.ndim==1;x=x[:,None] if one else x
        r=np.stack([np.bincount(e[:,0],x[e[:,1],k],n)+np.bincount(e[:,1],x[e[:,0],k],n) for k in range(x.shape[1])],1)/s.deg[:,None];return (r[:,0] if one else r).astype(F)
    def smooth(s,times=1,share=.5,mask=None):
        for _ in range(times):
            d=(s.mean(s.p)-s.p)*share;s.p=s.p+(d if mask is None else d*mask[:,None])
        s.normals()
    def soft(s,x,times=4):
        for _ in range(times):x=.5*x+.5*s.mean(x)
        return x
    def push(s,d): s.p=s.p+s.n*d[:,None].astype(F);s.normals()
    def cup(s,times=6):
        """Positive in creases, negative on ridges; about -1 to 1."""
        d=s.p
        for _ in range(times):d=s.mean(d)
        c=np.einsum('ij,ij->i',d-s.p,s.n);return np.clip(c/(np.std(c)*2.5+1e-9),-1,1)
    def on(s,pts,axis='y',sign=1):
        """Lays drawn points onto the skin, seen along an axis."""
        i='xyz'.index(axis);r=[k for k in range(3) if k!=i];side=s.n[:,i]*sign>.05;P=s.p[side];out=[]
        for a in pts:
            d=(P[:,r[0]]-a[0])**2+(P[:,r[1]]-a[1])**2;near=np.argsort(d)[:12];best=near[np.argmax(P[near,i]*sign)];w=np.empty(3);w[r[0]],w[r[1]]=a;w[i]=P[best,i];out.append(w)
        return np.array(out,F)
    def dist(s,line,reach):
        line=np.asarray(line,F);lo,hi=line.min(0)-reach,line.max(0)+reach;at=np.where(((s.p>lo)&(s.p<hi)).all(1))[0];d=np.full(len(s.p),1e9,F);al=np.zeros(len(s.p),F)
        if not len(at):return d,al
        P=s.p[at];best=np.full(len(at),1e9,F);par=np.zeros(len(at),F);m=max(1,len(line)-1)
        for i in range(m):
            a=line[i];v=line[min(i+1,len(line)-1)]-a;t=np.clip((P-a)@v/max(v@v,1e-9),0,1);q=nrm(P-a-t[:,None]*v);b=q<best;best[b]=q[b];par[b]=(i+t[b])/m
        d[at]=best;al[at]=par;return d,al
    fleshy=False
    def stroke(s,pts,w,deep,lip=.35,axis='y',sign=1,laid=False,ends=True):
        """A fold: a groove along a line, with the flesh risen a little beside it. Negative depth gives a cord."""
        line=bez(pts if laid else s.on(bez([(*p,0) for p in pts])[:,:2],axis,sign));d,a=s.dist(line,w*(6 if s.fleshy else 4));f=np.sin(np.clip(a,.03,.97)*np.pi)**.5 if ends else 1
        if s.fleshy:                                                                                # soft skin: a thin crease of uneven depth between two broad rolls
            uneven=.75+.45*noise(s.p,1.6,17);return deep*(-.80*np.exp(-(d/(w*.72))**1.25)+lip*.62*np.exp(-((d-2.3*w)/(1.5*w))**2))*f*uneven
        return (-deep*np.exp(-(d/w)**2)+deep*lip*np.exp(-((d-1.7*w)/w)**2))*f

def smooth01(x,a,b): t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def _h(i,seed):
    i=i.astype(np.int64);h=(i[...,0]*73856093)^(i[...,1]*19349663)^(i[...,2]*83492791)^(seed*2654435761&0x7fffffff);h=(h^(h>>13))*1274126177;return (h^(h>>16))&0x7fffffff
def noise(P,size,seed=0):
    P=P/size;i=np.floor(P);f=(P-i).astype(F);i=i.astype(np.int64);u=f*f*f*(f*(f*6-15)+10);out=0
    for x in (0,1):
        for y in (0,1):
            for z in (0,1):
                o=np.array([x,y,z]);h=_h(i+o,seed);g=np.stack([(h&255)/127.5-1,((h>>8)&255)/127.5-1,((h>>16)&255)/127.5-1],-1).astype(F)
                out=out+np.einsum('ij,ij->i',g,f-o.astype(F))*(u[:,0] if x else 1-u[:,0])*(u[:,1] if y else 1-u[:,1])*(u[:,2] if z else 1-u[:,2])
    return out.astype(F)
def fbm(P,size,seed=0,oct=4,gain=.5):
    a,s,t=1.,0,0
    for o in range(oct):s=s+a*noise(P,size/2**o,seed+o*17);t+=a;a*=gain
    return s/t*1.6
def ridged(P,size,seed=0,oct=3):
    a,s,t=1.,0,0
    for o in range(oct):s=s+a*(1-np.abs(noise(P,size/2**o,seed+o*13))*2.2);t+=a;a*=.5
    return s/t
def cells(P,size,seed=0):
    """Distance to the nearest and the next grain, and which grain it is."""
    P=P/size;i=np.floor(P).astype(np.int64);f1=np.full(len(P),9.,F);f2=f1.copy();who=np.zeros(len(P))
    for x in (-1,0,1):
        for y in (-1,0,1):
            for z in (-1,0,1):
                c=i+np.array([x,y,z]);h=_h(c,seed);q=c+np.stack([(h&1023)/1023,((h>>10)&1023)/1023,((h>>20)&1023)/1023],-1);d=nrm((P-q).astype(F));n=d<f1;f2=np.where(n,f1,np.minimum(f2,d));who=np.where(n,h%997/997,who);f1=np.where(n,d,f1)
    return f1*size,f2*size,who

# ---- meshes --------------------------------------------------------------------------------------------------------------
def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene;sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.render.threads_mode='FIXED';sc.render.threads=THREADS;return sc
def put(name,p,q,mat=None,masks=None,smooth=True,coll=None):
    """A mesh from centimetres."""
    me=bpy.data.meshes.new(name);k=q.shape[1];me.vertices.add(len(p));me.vertices.foreach_set('co',(p*.01).astype(F).ravel());me.loops.add(q.size);me.loops.foreach_set('vertex_index',q.astype(np.int32).ravel());me.polygons.add(len(q));me.polygons.foreach_set('loop_start',np.arange(0,q.size,k,dtype=np.int32));me.update(calc_edges=True)
    if smooth:me.polygons.foreach_set('use_smooth',np.ones(len(q),bool))
    for n,m in (masks or {}).items():
        if m.ndim==1:a=me.attributes.new(n,'FLOAT','POINT');a.data.foreach_set('value',m.astype(F))
        else:a=me.color_attributes.new(n,'FLOAT_COLOR','POINT');a.data.foreach_set('color',np.c_[m,np.ones(len(m))].astype(F).ravel())
    o=bpy.data.objects.new(name,me);(coll or bpy.context.scene.collection).objects.link(o)
    if mat:me.materials.append(mat)
    return o
def points(o):
    a=np.empty(len(o.data.vertices)*3,F);o.data.vertices.foreach_get('co',a);return a.reshape(-1,3)*100
def alone(*os):
    bpy.ops.object.select_all(action='DESELECT')
    for o in os:o.hide_set(False);o.select_set(True)
    bpy.context.view_layer.objects.active=os[0]
def join(os,name=None):
    alone(*os);bpy.ops.object.join();o=bpy.context.view_layer.objects.active
    if name:o.name=name;o.data.name=name
    return o
def apply(o):
    alone(o);dg=bpy.context.evaluated_depsgraph_get();me=bpy.data.meshes.new_from_object(o.evaluated_get(dg));old=o.data;o.modifiers.clear();o.data=me;return o
def thin(o,tris,name,keep=None):
    """A lighter copy for the game. ``keep`` says per point (0 to 1) where it stays finer."""
    c=o.copy();c.data=o.data.copy();c.name=name;bpy.context.scene.collection.objects.link(c)
    if keep is not None:
        g=c.vertex_groups.new(name='keep');lv=np.round(np.clip(keep,0,1)*10).astype(int)
        for l in range(0,11):
            i=np.where(lv==l)[0]
            if len(i):g.add(i.tolist(),1-l/10*.95,'REPLACE')
    have=sum(len(f.vertices)-2 for f in c.data.polygons);m=c.modifiers.new('d','DECIMATE');m.ratio=tris/have
    if keep is not None:m.vertex_group='keep';m.vertex_group_factor=1.
    m.use_collapse_triangulate=True
    apply(c);c.data.name=name
    for a in list(c.data.attributes):
        if a.name in ('col',) or a.name.startswith('m_'):c.data.attributes.remove(a)
    return c
def spread(me,grid=1024):
    """Points strewn over the model: the triangle each is of, the cell of the picture it falls in, where it stands; and each triangle's size in the picture and in truth."""
    uv=np.empty(len(me.loops)*2,F);me.uv_layers.active.data.foreach_get('uv',uv);uv=uv.reshape(-1,2);uv=(uv-uv.min(0))/(uv.max(0)-uv.min(0)).max();me.calc_loop_triangles();n=len(me.loop_triangles);k=np.empty(n*3,np.int32);me.loop_triangles.foreach_get('loops',k);T=uv[k.reshape(-1,3)]
    v=np.empty(n*3,np.int32);me.loop_triangles.foreach_get('vertices',v);at=points_of(me)[v.reshape(-1,3)];e,f=T[:,1]-T[:,0],T[:,2]-T[:,0];area=np.abs(e[:,0]*f[:,1]-e[:,1]*f[:,0])/2;real=nrm(np.cross(at[:,1]-at[:,0],at[:,2]-at[:,0]))/2
    many=np.maximum(1,(area*grid*grid*3).astype(int));own=np.repeat(np.arange(n),many);r=np.random.default_rng(1).random((len(own),2)).astype(F);over=r.sum(1)>1;r[over]=1-r[over];mixed=lambda X:X[own,0]+(X[own,1]-X[own,0])*r[:,:1]+(X[own,2]-X[own,0])*r[:,1:]
    cell=np.minimum((mixed(T)*grid).astype(int),grid-1);return own,cell[:,0]*grid+cell[:,1],mixed(at),area,real
def faults(me,grid=1024):
    """How much of the picture two places of the model, well apart, both claim; and how much of the model is squeezed to less than a third of its due breadth."""
    own,cell,place,area,real=spread(me,grid);last=np.zeros((grid*grid,3),F);last[cell]=place;due=area/np.maximum(real,1e-9);mid=np.median(np.repeat(due,np.maximum(1,(real*20).astype(int))));return float((nrm(place-last[cell])>.6).mean()),float(real[due<mid/9].sum()/real.sum())
def points_of(me):v=np.empty(len(me.vertices)*3,F);me.vertices.foreach_get('co',v);return v.reshape(-1,3)*100
def unwrap(o,label,margin=.004,slits=(),worth=None):
    """Cuts where the label of the faces changes and lays the pieces out flat."""
    me=o.data;bm=bmesh.new();bm.from_mesh(me);bm.edges.ensure_lookup_table()
    c=np.array([f.calc_center_median() for f in bm.faces])*100;n=np.array([f.normal for f in bm.faces]);lab=label(c,n)
    for e in bm.edges:
        f=e.link_faces;s=len(f)!=2 or lab[f[0].index]!=lab[f[1].index]
        if not s:
            a,b=[v.co*100 for v in e.verts]
            for cut in slits:
                ca,cb=c[f[0].index],c[f[1].index]
                if cut(ca,cb):s=True
        e.seam=bool(s)
    bm.to_mesh(me);bm.free()
    if not me.uv_layers:me.uv_layers.new(name='UVMap')
    alone(o);bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');best=None
    for method,how in (('ANGLE_BASED',{}),('MINIMUM_STRETCH',dict(iterations=40,no_flip=True))):         # whichever has fewer faults
        if bpy.context.mode!='EDIT_MESH':bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT');bpy.ops.uv.unwrap(method=method,margin=margin,**how);bpy.ops.uv.average_islands_scale();bpy.ops.object.mode_set(mode='OBJECT');over,thin_=faults(me);wrong=3*over+thin_;log('laid out',o.name,method,f'{over:.2%} overlaid, {thin_:.2%} squeezed')
        if best is None or wrong<best[0]:flat=np.empty(len(me.loops)*2,F);me.uv_layers.active.data.foreach_get('uv',flat);best=(wrong,flat)
    me.uv_layers.active.data.foreach_set('uv',best[1])
    if worth:
        loops=np.empty(len(me.polygons),np.int32);me.polygons.foreach_get('loop_total',loops);size=np.repeat(np.array([worth.get(int(l),1.) for l in lab],F),loops);uv=np.empty(len(me.loops)*2,F);me.uv_layers.active.data.foreach_get('uv',uv);me.uv_layers.active.data.foreach_set('uv',(uv.reshape(-1,2)*size[:,None]).ravel())
    bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.uv.select_all(action='SELECT');bpy.ops.uv.pack_islands(margin=margin,rotate=True);bpy.ops.object.mode_set(mode='OBJECT')
WORTH={0:.7,1:.6,2:2.,3:1.7,4:1.,5:1.7,6:1.,7:.9,8:.9}
def sheet(inside,ears,front,low,high):
    """Cuts a head into the pieces of its picture: 0 the neck, 1 the mouth's inside, 2 the face, 3 to 6 the ears before and behind, 7 the scalp, 8 the back of the skull."""
    def label(P,n):
        x,y,z=P.T;out=np.where(z>high,7,np.where(z>low*.6,8,0));out=np.where((y>front)&(z>low)&(z<=high),2,out)
        for i,(at,size) in enumerate(ears):
            k=np.sign(at[0]);q=(P-V3(*at)-V3(.45*k*size,-.3*size,.1*size))/size;on=(nrm(q/V3(1.15,2.7,3.6))<1)&(q[:,0]*k>-.75);out=np.where(on,3+2*i+(n[:,0]*k<-.05),out)
        return np.where(inside(P)>0,1,out)
    return label
def smart(o,margin=.003,angle=55):
    if not o.data.uv_layers:o.data.uv_layers.new(name='UVMap')
    alone(o);bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.uv.smart_project(angle_limit=math.radians(angle),island_margin=margin);bpy.ops.uv.average_islands_scale();bpy.ops.uv.pack_islands(margin=margin,rotate=True);bpy.ops.object.mode_set(mode='OBJECT')

# ---- surfaces: a small language over shader nodes ------------------------------------------------------------------------
class Mat:
    """Builds a node surface. Values are sockets; numbers and colours are allowed wherever a socket is."""
    def __init__(s,name):
        s.m=bpy.data.materials.new(name);s.m.use_nodes=True;s.t=s.m.node_tree;s.t.nodes.clear();s.out=s.t.nodes.new('ShaderNodeOutputMaterial');s.b=s.t.nodes.new('ShaderNodeBsdfPrincipled');s.co=s.t.nodes.new('ShaderNodeTexCoord').outputs['Object']
    def new(s,k,**p):
        n=s.t.nodes.new('ShaderNode'+k)
        for a,v in p.items():setattr(n,a,v)
        return n
    def lk(s,v,sock):
        if isinstance(v,bpy.types.NodeSocket):s.t.links.new(v,sock)
        elif isinstance(v,(tuple,list)) and len(v)==3 and len(getattr(sock,'default_value',()))==4:sock.default_value=(*v,1)
        elif isinstance(v,(int,float)) and len(getattr(sock,'default_value',0) if hasattr(getattr(sock,'default_value',0),'__len__') else ())==4:sock.default_value=(v,v,v,1)
        else:sock.default_value=v
    def attr(s,n,vec=False): a=s.new('Attribute',attribute_name=n);return a.outputs['Color' if vec else 'Fac']
    def math(s,op,a,b=0.,c=None,clamp=False):
        n=s.new('Math',operation=op,use_clamp=clamp);s.lk(a,n.inputs[0]);s.lk(b,n.inputs[1])
        if c is not None:s.lk(c,n.inputs[2])
        return n.outputs[0]
    def add(s,a,b):return s.math('ADD',a,b)
    def mul(s,a,b):return s.math('MULTIPLY',a,b)
    def ramp(s,x,lo,hi,a=0.,b=1.):
        n=s.new('MapRange',interpolation_type='SMOOTHSTEP');s.lk(x,n.inputs[0]);s.lk(lo,n.inputs[1]);s.lk(hi,n.inputs[2]);s.lk(a,n.inputs[3]);s.lk(b,n.inputs[4]);return n.outputs[0]
    def mix(s,f,a,b,kind='MIX'):
        n=s.new('Mix',data_type='RGBA',blend_type=kind);s.lk(f,n.inputs[0]);s.lk(a,n.inputs[6]);s.lk(b,n.inputs[7]);return n.outputs[2]
    def scaled(s,xyz):
        n=s.new('Mapping');s.lk(s.co,n.inputs[0]);n.inputs['Scale'].default_value=xyz;return n.outputs[0]
    def noise(s,size,detail=4,rough=.55,at=None,warp=0.,w=None):
        n=s.new('TexNoise');s.lk(at or s.co,n.inputs['Vector']);n.inputs['Scale'].default_value=100/size;n.inputs['Detail'].default_value=detail;n.inputs['Roughness'].default_value=rough;n.inputs['Distortion'].default_value=warp;return n.outputs[0]
    def cell(s,size,feature='F1',at=None,random=1.):
        n=s.new('TexVoronoi',feature=feature);s.lk(at or s.co,n.inputs['Vector']);n.inputs['Scale'].default_value=100/size;n.inputs['Randomness'].default_value=random;return n.outputs['Distance']
    def edge(s,r=.3):
        """1 on edges that stick out: where paint wears off."""
        g=s.new('NewGeometry');b=s.new('Bevel',samples=8);b.inputs[0].default_value=r*.01;d=s.new('VectorMath',operation='DOT_PRODUCT');s.t.links.new(g.outputs['Normal'],d.inputs[0]);s.t.links.new(b.outputs[0],d.inputs[1]);return s.math('SUBTRACT',1,d.outputs['Value'])
    def ao(s,dist=4.): n=s.new('AmbientOcclusion',samples=16);n.inputs['Distance'].default_value=dist*.01;return n.outputs['AO']
    def bump(s,h,deep,prev=None):
        """``deep`` in centimetres."""
        n=s.new('Bump');n.inputs['Strength'].default_value=1;n.inputs['Distance'].default_value=deep*.01;s.lk(h,n.inputs['Height'])
        if prev is not None:s.t.links.new(prev,n.inputs['Normal'])
        return n.outputs[0]
    def done(s,base,rough=.6,metal=0.,normal=None,glow=None,sss=0):
        s.lk(base,s.b.inputs['Base Color']);s.lk(rough,s.b.inputs['Roughness']);s.lk(metal,s.b.inputs['Metallic'])
        if normal is not None:s.t.links.new(normal,s.b.inputs['Normal'])
        s.t.links.new(s.b.outputs[0],s.out.inputs[0]);s.parts=dict(base=base,rough=rough,metal=metal);BAKES[s.m.name]=s;return s.m
BAKES={}
def bake(low,highs,name,size,cage=1.2,ao=9.,reach=0):
    """Paints the high shapes onto the low one: colour, then ambient light, roughness and metal together, then relief."""
    sc=bpy.context.scene;sc.cycles.use_denoising=False;imgs={}
    same=highs==[low]
    lowm=bpy.data.materials.new(name);lowm.use_nodes=True;t=lowm.node_tree;bs=next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED');tex=t.nodes.new('ShaderNodeTexImage')
    if not same:low.data.materials.clear();low.data.materials.append(lowm)
    targets=[lowm] if not same else [m for m in low.data.materials]
    nodes=[]
    if same:
        for m in targets:n=m.node_tree.nodes.new('ShaderNodeTexImage');nodes.append((m,n))
    else:nodes=[(lowm,tex)]
    mats={m.name for h in highs for m in h.data.materials if m}
    r=sc.render.bake;r.use_selected_to_active=not same;r.cage_extrusion=cage*.01;r.max_ray_distance=reach*.01;r.margin=16;r.margin_type='EXTEND'
    for h in highs:h.hide_render=False
    low.hide_render=False
    for kind,spp in (('base',6),('orm',24),('normal',6)):
        im=bpy.data.images.new(f'{name}_{kind}',size,size,float_buffer=False,is_data=kind!='base');imgs[kind]=im
        for m,n in nodes:n.image=im;m.node_tree.nodes.active=n;n.select=True
        sc.cycles.samples=spp;undo=[]
        if kind!='normal':
            for mn in mats:
                s=BAKES[mn];e=s.new('Emission');
                if kind=='base':s.lk(s.parts['base'],e.inputs[0])
                else:
                    c=s.new('CombineColor');s.lk(s.ao(ao),c.inputs[0]);s.lk(s.parts['rough'],c.inputs[1]);s.lk(s.parts['metal'],c.inputs[2]);s.t.links.new(c.outputs[0],e.inputs[0])
                s.t.links.new(e.outputs[0],s.out.inputs[0]);undo.append((s,e))
        others=[o for o in bpy.context.scene.objects if o.type=='MESH' and o not in highs and o is not low];hid=[(o,o.hide_render) for o in others]
        for o in others:o.hide_render=True
        alone(low);[h.select_set(True) for h in highs];bpy.context.view_layer.objects.active=low
        bpy.ops.object.bake(type='NORMAL' if kind=='normal' else 'EMIT')
        for o,v in hid:o.hide_render=v
        for s,e in undo:s.t.links.new(s.b.outputs[0],s.out.inputs[0]);s.t.nodes.remove(e)
        mend(im,kind);im.pack();log('baked',name,kind)
    outward(imgs['normal'],imgs['orm'])
    if same:low.data.materials.clear();low.data.materials.append(lowm)
    finish(lowm,imgs)
    return lowm
def outward(normal,orm):
    """Where a ray ran through a thin wall and met its inner side the relief points inwards and shades black: it is laid flat there, out of the
    shade. Nor is any shade so deep that the light of the sky leaves it black: what lies under a strap comes to light when the body bends."""
    def pixels(im):a=np.empty(im.size[0]*im.size[1]*4,F);im.pixels.foreach_get(a);return a.reshape(-1,4)
    a=pixels(normal);inner=a[:,2]<.55;a[inner,:3]=(.5,.5,1);normal.pixels.foreach_set(a.ravel());normal.update();b=pixels(orm);b[:,0]=np.maximum(b[:,0],np.where(inner,.6,.30));orm.pixels.foreach_set(b.ravel());orm.update()
    for im in (normal,orm):im.pack()
    log('turned outward',normal.name,f'{inner.mean():.1%}')
def newest(name):
    """The model as it will ship where that is made already, else as it was built."""
    built,ships=OUT/f'{name}.blend',OUT/'final'/f'{name}.blend';return str(ships if ships.exists() and ships.stat().st_mtime>built.stat().st_mtime else built)
def mend(im,kind):
    """Where no ray met the sculpture the picture takes what is usual on it, not black."""
    a=np.empty(im.size[0]*im.size[1]*4,F);im.pixels.foreach_get(a);a=a.reshape(-1,4);bad=a[:,:3].max(1)<=.0015
    if bad.any() and not bad.all():a[bad,:3]=(.5,.5,1) if kind=='normal' else np.median(a[~bad][::37,:3],0)
    a[:,3]=1;im.pixels.foreach_set(a.ravel());im.update()
def finish(m,imgs):
    m.use_backface_culling=True
    t=m.node_tree;t.nodes.clear();o=t.nodes.new('ShaderNodeOutputMaterial');b=t.nodes.new('ShaderNodeBsdfPrincipled');t.links.new(b.outputs[0],o.inputs[0]);n={}
    for k,im in imgs.items():n[k]=t.nodes.new('ShaderNodeTexImage');n[k].image=im
    t.links.new(n['base'].outputs[0],b.inputs['Base Color']);s=t.nodes.new('ShaderNodeSeparateColor');t.links.new(n['orm'].outputs[0],s.inputs[0]);t.links.new(s.outputs[1],b.inputs['Roughness']);t.links.new(s.outputs[2],b.inputs['Metallic'])
    nm=t.nodes.new('ShaderNodeNormalMap');t.links.new(n['normal'].outputs[0],nm.inputs['Color']);t.links.new(nm.outputs[0],b.inputs['Normal'])
    g=bpy.data.node_groups.get('glTF Material Output') or bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree')
    if not g.interface.items_tree:g.interface.new_socket('Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
    x=t.nodes.new('ShaderNodeGroup');x.node_tree=g;t.links.new(s.outputs[0],x.inputs[0])

# ---- looking -------------------------------------------------------------------------------------------------------------
def light(warm=True):
    sc=bpy.context.scene;w=bpy.data.worlds.new('w');sc.world=w;w.use_nodes=True;bg=w.node_tree.nodes['Background'];bg.inputs[0].default_value=(.32,.36,.42,1);bg.inputs[1].default_value=.55
    for n,at,power,size,col in (('key',(-2.2,3.2,3.4),260,1.2,(1,.9,.76)),('fill',(3,2.2,1.6),55,2.5,(.7,.8,1)),('rim',(1.6,-3,3.2),240,1,(1,.85,.65))):
        l=bpy.data.lights.new(n,'AREA');l.energy=power;l.size=size;l.color=col;o=bpy.data.objects.new(n,l);sc.collection.objects.link(o);o.location=at;o['lamp']=1
def film_light():
    """As the dream films light a face: warm white from the upper left of the picture, pale blue from behind."""
    for n,at,c in (('key',(2.3,3.,3.9),(1.,.87,.68)),('rim',(-1.7,-3.,3.2),(.50,.72,1.)),('fill',(-3.,2.4,1.5),(.20,.28,.45))):o=bpy.data.objects[n];o['at']=at;o.data.color=c
def aim(o,to):
    from mathutils import Vector
    o.rotation_euler=(Vector(to)-o.location).to_track_quat('-Z','Y').to_euler()
def look(name,at,dist,views,size=(560,640),spp=40,lens=70,height=0.):
    """One picture with several views side by side: angles go round them, 0 is from the front, 90 from their left."""
    sc=bpy.context.scene;sc.cycles.samples=spp;sc.cycles.use_denoising=True;sc.render.resolution_x,sc.render.resolution_y=size;sc.view_settings.view_transform='AgX';sc.render.film_transparent=bool(sc.get('clear'))
    cam=bpy.data.objects.get('cam') or bpy.data.objects.new('cam',bpy.data.cameras.new('cam'))
    if cam.name not in sc.collection.objects:sc.collection.objects.link(cam)
    cam.data.lens=lens;sc.camera=cam;parts=[]
    lamps=[o for o in sc.objects if o.get('lamp')]
    for o in lamps:o['at']=o.get('at') or list(o.location)
    for i,a in enumerate(views):
        r=math.radians(a);cam.location=(at[0]-math.sin(r)*dist,at[1]+math.cos(r)*dist,at[2]+height);aim(cam,at)
        for o in lamps:
            x,y,z=o['at'];k=max(.4,dist/3.2);x,y=(x*math.cos(r)-y*math.sin(r)),(x*math.sin(r)+y*math.cos(r));o.location=(at[0]+x*k,at[1]+y*k,at[2]+(z-1.6)*k);o.data.energy=o.data.energy if 'e' in o else o.data.energy;o['e']=o.get('e') or o.data.energy;o.data.energy=o['e']*k*k;aim(o,at)
        f=str(OUT/f'_v{i}.png');sc.render.filepath=f;bpy.ops.render.render(write_still=True);im=bpy.data.images.load(f);px=np.empty(size[0]*size[1]*4,F);im.pixels.foreach_get(px);parts.append(px.reshape(size[1],size[0],4));bpy.data.images.remove(im);Path(f).unlink()
    a=np.concatenate(parts,1);im=bpy.data.images.new('s',a.shape[1],a.shape[0]);im.pixels.foreach_set(a.ravel());im.filepath_raw=str(OUT/f'{name}.png');im.file_format='PNG';im.save();bpy.data.images.remove(im);log('looked',name)
