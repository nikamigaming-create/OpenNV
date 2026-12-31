"""Hard things: turned, bent and riveted parts, each a skin in centimetres with the name of its surface."""
from kit import *
class Parts:
    def __init__(s): s.rows=[]
    def add(s,p,q,mat,low=None,**m): s.rows.append((np.asarray(p,F),np.asarray(q),mat,low,m));return s.rows[-1]
def frame(axis,up=(0,0,1)):
    a=np.asarray(axis,float);a=a/np.linalg.norm(a);u=np.asarray(up,float);u=u-a*(u@a)
    if np.linalg.norm(u)<1e-3:u=np.array([0,1.,0])-a*a[1]
    u/=np.linalg.norm(u);return np.stack([np.cross(u,a),u,a],1)          # columns: side, up, along
def lathe(profile,at,axis,seg=48,up=(0,0,1),arc=None):
    """Turns a line of (radius, height) about an axis."""
    pr=np.asarray(profile,float);R=frame(axis,up);full=arc is None;a=np.linspace(0,2*np.pi,seg,endpoint=False) if full else np.linspace(*np.radians(arc),seg)
    p=np.stack([pr[:,None,0]*np.cos(a)[None],pr[:,None,0]*np.sin(a)[None],np.repeat(pr[:,1:2],len(a),1)],-1).reshape(-1,3)@R.T+np.asarray(at,float)
    n=len(a);q=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j) for i in range(len(pr)-1) for j in range(n if full else n-1)];return p.astype(F),np.array(q)
def rounded(profile,r=.12,n=3):
    """Breaks the corners of a turned line."""
    p=[np.array(a,float) for a in profile];out=[p[0]]
    for a,b,c in zip(p,p[1:],p[2:]):
        u=(a-b);v=(c-b);lu,lv=np.linalg.norm(u),np.linalg.norm(v);k=min(r,lu*.45,lv*.45);u=u/lu*k;v=v/lv*k
        for t in np.linspace(0,1,n):out.append(b+u*(1-t)**2+v*t**2)
    return out+[p[-1]]
def pipe(line,r,seg=10,twist=0,flute=0,caps=True):
    """A hose or wire along a line, thinner or thicker as told."""
    l=np.asarray(line,float);t=np.gradient(l,axis=0);t/=np.linalg.norm(t,axis=1,keepdims=True);u=np.cross(t[0],[0,0,1.]);u=u if np.linalg.norm(u)>.1 else np.cross(t[0],[0,1.,0]);u/=np.linalg.norm(u);r=np.broadcast_to(np.asarray(r,float),(len(l),));P=[]
    for i in range(len(l)):
        u=u-t[i]*(u@t[i]);u/=np.linalg.norm(u);v=np.cross(t[i],u);a=np.linspace(0,2*np.pi,seg,endpoint=False);rr=r[i]*(1+flute*np.cos(3*(a+twist*i)));P.append(l[i]+np.outer(np.cos(a)*rr,u)+np.outer(np.sin(a)*rr,v))
    n=len(l);q=[(i*seg+j,i*seg+(j+1)%seg,(i+1)*seg+(j+1)%seg,(i+1)*seg+j) for i in range(n-1) for j in range(seg)];P=np.concatenate(P)
    if caps:
        P=np.vstack([P,l[0],l[-1]]);k=len(P)
        q+=[(k-2,(j+1)%seg,j,j) for j in range(seg)]+[(k-1,(n-1)*seg+j,(n-1)*seg+(j+1)%seg,(n-1)*seg+(j+1)%seg) for j in range(seg)]
    return P.astype(F),np.array(q)
def rivet(at,axis,r=.32,h=.2,seg=12):
    a=np.linspace(0,np.pi/2,4);return lathe([(r*1.18,-.1),(r*1.18,.03)]+[(max(r*np.cos(x),.001),.03+h*np.sin(x)) for x in a],at,axis,seg)
def block(at,h,r=.12,rot=None):
    """A box with broken edges."""
    f=lambda P:box(P,at,h,r,rot);s=max(h);p,q=mesh_of(f,np.array(at)-s*1.8-.5,np.array(at)+s*1.8+.5,max(.06,min(h)/7));return p,q
def objects(parts,mats,name):
    """Everything as one object, with its surfaces."""
    ps,qs,ids,n,names=[],[],[],0,[];keys=sorted({k for r in parts.rows for k in r[4]});ms={k:[] for k in keys}
    for p,q,m,_,mk in parts.rows:
        q=np.c_[q,q[:,2]] if q.shape[1]==3 else q
        if m not in names:names.append(m)
        ps.append(p);qs.append(q+n);ids.append(np.full(len(q),names.index(m)));n+=len(p)
        for k in keys:ms[k].append(np.broadcast_to(np.asarray(mk.get(k,0),F),(len(p),)))
    p=np.concatenate(ps);q=np.concatenate(qs);i=np.concatenate(ids);me=bpy.data.meshes.new(name)
    tri=q[:,3]==q[:,2];faces=np.where(tri,3,4);loops=q[np.c_[np.ones((len(q),3),bool),~tri]]
    me.vertices.add(len(p));me.vertices.foreach_set('co',(p*.01).ravel());me.loops.add(len(loops));me.loops.foreach_set('vertex_index',loops.astype(np.int32));me.polygons.add(len(q));me.polygons.foreach_set('loop_start',np.r_[0,np.cumsum(faces)[:-1]].astype(np.int32));me.update(calc_edges=True);me.validate();me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool))
    for m in names:me.materials.append(mats[m])
    if len(me.polygons)==len(i):me.polygons.foreach_set('material_index',i.astype(np.int32))
    else:raise ValueError('faces were lost in '+name)
    for k in keys:me.attributes.new(k,'FLOAT','POINT').data.foreach_set('value',np.concatenate(ms[k]))
    o=bpy.data.objects.new(name,me);bpy.context.scene.collection.objects.link(o);return o
