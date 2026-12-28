"""From sculpture to a game model: skinning, bones, shapes, export, and a look at it in the owned skeleton's poses (which stays local)."""
from kit import *; import rig
from mathutils.kdtree import KDTree
def bones(name,J,P):
    a=bpy.data.armatures.new(name);o=bpy.data.objects.new(name,a);bpy.context.scene.collection.objects.link(o);alone(o);bpy.ops.object.mode_set(mode='EDIT')
    for n,at in J.items():b=a.edit_bones.new(n);b.head=np.array(at)*.01;b.tail=b.head+__import__('mathutils').Vector((0,0,.04))
    for n,p in P.items():
        if n in J and p in J:a.edit_bones[n].parent=a.edit_bones[p]
    bpy.ops.object.mode_set(mode='OBJECT');return o
def limbs(P,J,PARENT,tips,radius,allow=None):
    """Weights from how near each limb is, measured in its own thickness; at most four."""
    names=list(J);W=np.zeros((len(P),len(names)),F)
    for i,n in enumerate(names):
        kids=[c for c,p in PARENT.items() if p==n and c in J];ends=[J[c] for c in kids if not (n.endswith('Pelvis') and 'Thigh' in c)] or [tips.get(n)];r=radius(n);d=np.full(len(P),1e9,F)
        if r is None:continue
        for e in ends:
            if e is None:e=np.array(J[n])+.1
            d=np.minimum(d,cone(P,J[n],e,0,0))
        W[:,i]=np.exp(-(np.maximum(d,0)/r)**2*2.2)+1e-9*np.exp(-d/r)
        if allow is not None:W[:,i]*=allow(n,P)
    return names,cap(W)
def cap(W,k=4):
    if W.shape[1]>k:t=np.partition(W,-k,1)[:,-k][:,None];W=np.where(W>=t,W,0)
    s=W.sum(1,keepdims=True);W=np.where(s>0,W/np.maximum(s,1e-20),0);W=np.where(W<.02,0,W);return (W/np.maximum(W.sum(1,keepdims=True),1e-20)).astype(F)
def even(o,W,times=3):
    """Lets weights run into each other along the skin."""
    q=np.array([list(f.vertices)[:3] for f in o.data.polygons]);s=Skin(points(o),q)
    for _ in range(times):W=.5*W+.5*s.mean(W)
    return cap(W)
def carry(P,src,W,rigid=False):
    """Weights taken over from the nearest skin."""
    t=KDTree(len(src));[t.insert(c,i) for i,c in enumerate(src)];t.balance()
    if rigid:c=P.mean(0);near=[i for _,i,_ in t.find_n(c,24)];return np.repeat(cap(W[near].mean(0)[None]),len(P),0)
    out=np.zeros((len(P),W.shape[1]),F)
    for i,p in enumerate(P):
        n=t.find_n(p,4);w=np.array([1/(d+.3) for _,_,d in n]);out[i]=(W[[j for _,j,_ in n]]*w[:,None]).sum(0)/w.sum()
    return cap(out)
def wear(o,names,W,arm):
    o.vertex_groups.clear()
    for i,n in enumerate(names):
        at=np.where(W[:,i]>0)[0]
        if not len(at):continue
        g=o.vertex_groups.new(name=n)
        for a in at:g.add([int(a)],float(W[a,i]),'REPLACE')
    m=o.modifiers.new('bones','ARMATURE');m.object=arm;o.parent=arm
def keys(o,forms,move=lambda P:P):
    o.shape_key_add(name='Basis',from_mix=False)
    for n,P in forms.items():k=o.shape_key_add(name=n,from_mix=False);k.data.foreach_set('co',(move(P)*.01).astype(F).ravel());k.value=0
def light_parts(parts,share,name,src=None,W=None,names=None,least=20):
    """The light twin of a set of hard parts, each with its own bones."""
    os=[];ws=[]
    for i,(p,q,mat,low,mk) in enumerate(parts.rows):
        q4=np.c_[q,q[:,2]] if q.shape[1]==3 else q;tri=q4[:,3]==q4[:,2];t=np.concatenate([q4[:,[0,1,2]],q4[~tri][:,[0,2,3]]]);ok=(t[:,0]!=t[:,1])&(t[:,1]!=t[:,2])&(t[:,0]!=t[:,2]);o=put(f'{name}{i}',p,t[ok]);n=int(ok.sum());want=max(least,int(n*(low if low else share(n,p))))
        if want<n:c=thin(o,want,f'{name}l{i}');bpy.data.objects.remove(o);o=c
        P=points(o);b=mk_bind.get(i) if (mk_bind:=getattr(parts,'bind',{})) else None
        if W is not None:
            if isinstance(b,dict):w=np.zeros((len(P),len(names)),F);[w.__setitem__((slice(None),names.index(k)),v) for k,v in b.items()]
            else:w=carry(P,src,W,rigid=b=='rigid')
            ws.append(w)
        os.append(o)
    return os,(np.concatenate(ws) if ws else None)
def export(path,arm,objs):
    for o in bpy.data.objects:o.select_set(False)
    for o in [arm]+objs:o.hide_set(False);o.select_set(True)
    bpy.context.view_layer.objects.active=arm
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',use_selection=True,export_yup=True,export_apply=False,export_skins=True,export_morph=True,export_morph_normal=True,export_morph_tangent=False,export_try_sparse_sk=True,export_animations=False,export_image_format='AUTO',export_image_quality=92,export_tangents=False,export_extras=False,export_def_bones=False,export_all_influences=False)
    log('wrote',path.name,path.stat().st_size//1024,'KB')
def posed(objs,J,who,clip,open_=None,extra=None):
    """Copies of the objects standing as the owned clip has them, bound the way the engine binds them."""
    d=rig.load(who);R=rig.world(d);C=stand(d,rig.world(d,clip),extra);out=[]
    M={n:(C[n]@np.linalg.inv(R[n])@np.block([[np.eye(3),(R[n][:3,3]-np.array(J[n])*.01)[:,None]],[np.zeros((1,3)),np.ones((1,1))]])).astype(F) for n in J if n in R}
    for o in objs:
        P=points(o)*.01
        if o.data.shape_keys:
            B=P.copy()
            for k,v in (open_ or {}).items():
                a=np.empty(len(P)*3,F);kb=o.data.shape_keys.key_blocks.get(k)
                if kb:kb.data.foreach_get('co',a);P=P+(a.reshape(-1,3)-B)*v
        Q=np.zeros_like(P);tot=np.zeros(len(P),F);gn=[g.name for g in o.vertex_groups]
        idx=[[] for _ in gn];wt=[[] for _ in gn]
        for v in o.data.vertices:
            for g in v.groups:idx[g.group].append(v.index);wt[g.group].append(g.weight)
        for g,n in enumerate(gn):
            if not idx[g]:continue
            i=np.array(idx[g]);w=np.array(wt[g],F)[:,None];m=M[n];Q[i]+=w*(P[i]@m[:3,:3].T+m[:3,3]);tot[i]+=w[:,0]
        Q/=np.maximum(tot,1e-9)[:,None];me=o.data.copy();c=bpy.data.objects.new(o.name+'_posed',me)
        if me.shape_keys:c.shape_key_clear()
        me.vertices.foreach_set('co',Q.ravel());me.update();bpy.context.scene.collection.objects.link(c);out.append(c)
    return out

def stand(d,C,pose):
    """The stance of a person laid over a clip, as the engine does it: turns in degrees about the axes of somebody looking along -z."""
    if not pose:return C
    E=np.array([[1,0,0],[0,0,1],[0,-1,0]],float);out={};own={}
    def turn_(v):
        x,y,z=np.radians(v);cx,sx,cy,sy,cz,sz=np.cos(x),np.sin(x),np.cos(y),np.sin(y),np.cos(z),np.sin(z)
        return np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]])@np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]])@np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]])
    seen=[]
    for b in d['bones']:
        n=b['name'];p=np.eye(4) if b['parent']<0 else seen[b['parent']];m=np.eye(4)
        if n in pose:B=E.T@turn_(pose[n])@E;j=C[n][:3,3];m[:3,:3]=B;m[:3,3]=j-B@j
        g=p@m;seen.append(g);out.setdefault(n,g@C[n])
    return out
STANCES={'hands_on_desk':{'Bip01 L UpperArm':[31,9,-26],'Bip01 L Forearm':[8,-12,23],'Bip01 L Hand':[0,18,6],'Bip01 R UpperArm':[20,-12,20],'Bip01 R Forearm':[27,5,-26],'Bip01 R Hand':[4,-2,13]},'hunched':{'Bip01 Spine':[-9,0,0],'Bip01 Spine1':[-11,0,0],'Bip01 Spine2':[-13,0,3],'Bip01 Neck':[-8,0,4],'Bip01 Head':[30,0,-8],'Bip01 L UpperArm':[22,0,0],'Bip01 R UpperArm':[26,0,0]}}
