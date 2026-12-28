import sys;sys.path.insert(0,__file__.replace('\\','/').rsplit('/',1)[0])
from kit import *;import lt_head as H,lt_gear as LG,lt_body as B,lt_mats as M,talk;from gear import objects,Parts;from looks import *;from make import *
A=sys.argv[sys.argv.index('--')+1:];Q=float(A[0]);SIZE=int(A[1])      # sculpting step (1 is final) and picture size
sc=fresh();HX=V3(1.06,1,1);HO=V3(0,18,227);place=lambda P:P*HX+HO
J=dict(B.J);PA=B.PARENT;names=list(J)
face=talk.Face(H.lipline,8.6,13.5,(-1.5,-2.5),13.,.95,[((-5.2,9.6,1.7),1.98,13,11),(None,0,0,0)],6.5,2.4);face.under=13.
skin=M.skin();tooth=bone('lt_tooth');gum=flesh('lt_gum');mats=M.gear();mats.update(M.more());eye=M.eye();lens=LG.lens_mat()
# ---- the head
s=H.sculpt(.13*Q);H.paint(s);hi=put('head_hi',place(s.p),s.q,skin.m,s.m);x,y,z=s.p.T
keep=np.clip(np.exp(-(np.abs(z-H.lipline(x))/3.)**2)*(y>5)*(np.abs(x)<10)+np.exp(-(nrm(s.p-V3(-5.2,11.5,1.7))/3.4)**2)+.35*(y>3)*(z>-20),0,1)
lo=thin(hi,13500,'lieutenant_head',keep);cut=sheet(lambda P:(nrm((P-V3(0,4.6,-8.9))/V3(8.,7.6,3.4))<1.02).astype(int),[((-12.6,-2.6,1.),1.55)],3.2,-22.,8.6);unwrap(lo,lambda c,n:cut((c-HO)/HX,n),worth=WORTH,slits=[lambda a,b:(a[0]*b[0]<=0) and a[1]<HO[1]-2])
bake(lo,[hi],'lt_head',SIZE,.5,7.);bpy.data.objects.remove(hi)
P=(points(lo)-HO)/HX;keys(lo,face.shapes(P),place)
def nod(P):
    d=V3(0,.81,.58);a=smooth01((P-V3(*J['Bip01 Head']))@d,-10,1.5);W=np.zeros((len(P),len(names)),F);W[:,names.index('Bip01 Head')]=a;b=smooth01((P-V3(*J['Bip01 Neck']))@d,-9,3);W[:,names.index('Bip01 Neck1')]=(1-a)*b;W[:,names.index('Bip01 Spine2')]=(1-a)*(1-b);return cap(W)
arm=bones('lieutenant_bones',J,PA);wear(lo,names,nod(points(lo)),arm);out=[lo]
only=lambda o:wear(o,names,np.repeat(np.eye(len(names),dtype=F)[names.index('Bip01 Head')][None],len(o.data.vertices),0),arm)
# ---- what is in the mouth, and the eye: one small picture for all
hs,ls=[],[];who=[]
for l in (0,1):
    for f,m,n in ((H.teeth_skin,tooth,2600),(H.gums,gum,900)):k=f(l);o=put('m%d'%len(hs),k.p,k.q,m,k.m);hs.append(o);t=thin(o,n if n>1000 else 700,'ml%d'%len(ls));ls.append(t);who.append(l)
p,q,m=H.eyeball();o=put('eyeh',p,q,eye.m,m);hs.append(o);t=thin(o,600,'eyel');ls.append(t);who.append(-1)
forms={};
for t,l in zip(ls,who):
    P=points(t);F_=face.shapes(P,fixed=max(l,0))
    for k,v in F_.items():forms.setdefault(k,[]).append(v)
hi=join(hs,'mouth_hi');lo=join(ls,'lieutenant_mouth');smart(lo);bake(lo,[hi],'lt_mouth',SIZE//2,.15,2.);bpy.data.objects.remove(hi)
for o in (lo,):v=points(o);o.data.vertices.foreach_set('co',(place(v)*.01).ravel());o.data.update()
keys(lo,{k:np.concatenate(v) for k,v in forms.items()},place);only(lo);out.append(lo)
# ---- the machine on it
G=LG.make();G.rows=[(place(p),q,m,l,d) for p,q,m,l,d in G.rows];hi=objects(G,mats,'gear_hi')
share=lambda n,p:.3 if n<200 else .22 if n<2500 else .10 if n<12000 else .035
ls,_=light_parts(G,share,'g',least=10);lo=join(ls,'lieutenant_machine');lo.data.validate();smart(lo);log('machine',len(lo.data.polygons));bake(lo,[hi],'lt_machine',SIZE,.2,5.);bpy.data.objects.remove(hi);only(lo);out.append(lo)
p,q,uv=G.lens;lo=put('lieutenant_lens',place(p),q,lens.m);ul=lo.data.uv_layers.new(name='UVMap');vi=np.empty(len(lo.data.loops),np.int32);lo.data.loops.foreach_get('vertex_index',vi);ul.data.foreach_set('uv',(uv[vi]*.5+.5).astype(F).ravel())
im=bpy.data.images.new('lt_lens',256,256);n=lens.m.node_tree.nodes.new('ShaderNodeTexImage');n.image=im;lens.m.node_tree.nodes.active=n;e=lens.new('Emission');lens.lk(lens.parts['base'],e.inputs[0]);lens.t.links.new(e.outputs[0],lens.out.inputs[0])
bpy.context.scene.cycles.samples=16;bpy.context.scene.render.bake.use_selected_to_active=False;alone(lo);bpy.ops.object.bake(type='EMIT');im.pack()
lm=bpy.data.materials.new('lt_lens_glow');lm.use_nodes=True;t=lm.node_tree;b=t.nodes['Principled BSDF'];n=t.nodes.new('ShaderNodeTexImage');n.image=im;t.links.new(n.outputs[0],b.inputs['Base Color']);t.links.new(n.outputs[0],b.inputs['Emission Color']);b.inputs['Emission Strength'].default_value=1.;b.inputs['Roughness'].default_value=.07;lo.data.materials.clear();lo.data.materials.append(lm);only(lo);out.append(lo)
# ---- body
def thick(n):
    if 'Finger' in n:return 3.4
    for k,r in (('Hand',7.5),('Forearm',11),('UpperArm',14),('Clavicle',15),('Pelvis',24),('Spine2',30),('Spine1',26),('Spine',22),('Neck1',14),('Neck',16),('Thigh',20),('Calf',14),('Foot',13),('Toe0',12)):
        if n.endswith(k):return r
    return None
tips={f'Bip01 {s} Finger{f}2':np.array(t)*[k,1,1] for s,k in (('R',1),('L',-1)) for f,t in B.TIP.items()};tips.update({f'Bip01 {s} Toe0':(19.5*k,24,2) for s,k in (('R',1),('L',-1))})
def allow(n,P):
    x=P[:,0]
    if ' L ' in n and 'Clavicle' not in n:return smooth01(-x,-2,3)
    if ' R ' in n and 'Clavicle' not in n:return smooth01(x,-2,3)
    if ' L ' in n:return smooth01(-x,6,20)
    if ' R ' in n:return smooth01(x,6,20)
    return smooth01(46-np.abs(x),0,14)
s=B.flesh_skin(.36*Q);hi=put('body_hi',s.p,s.q,skin.m,s.m);x,y,z=s.p.T;lo=thin(hi,19000,'lieutenant_body',np.clip(.55*(np.abs(x)>93)+.25*(y>0),0,1))
def pieces(c,n):
    x,y,z=np.abs(c[:,0]),c[:,1],c[:,2];along=(x-39)*.785-(z-204)*.62;sd=np.sign(c[:,0])*10;arm_=along>7;hand=along>66;palm=(n@V3(0,0,-1)-.55*n[:,0]*np.sign(c[:,0]))>0
    return np.where(hand,np.where(palm,3,4)+sd,np.where(arm_,5+sd,np.where(y>-14,1,2)))
unwrap(lo,pieces,slits=[lambda a,b:abs(a[0])>42 and (a[2]-(204-(abs(a[0])-39)*.79))<0 and (a[1]+8+0*a[0])*(b[1]+8)<=0]);bake(lo,[hi],'lt_body',SIZE,1.,14.);bpy.data.objects.remove(hi)
_,W=limbs(points(lo),J,PA,tips,thick,allow);W=even(lo,W,4);wear(lo,names,W,arm);out.append(lo);BP,BW=points(lo),W
# ---- cloth, boots and every strap
hs,ls,ws=[],[],[]
s=B.cloth_skin(.42*Q);o=put('trousers',s.p,s.q,mats['trouser'],s.m);hs.append(o);t=thin(o,6500,'tl');ls.append(t);_,w=limbs(points(t),J,PA,tips,thick,lambda n,P:allow(n,P)*(0. if 'Clav' in n or 'Arm' in n or 'Hand' in n or 'Finger' in n or 'Toe' in n else 1.));ws.append(even(t,w,6))
for i in (1,-1):
    s=B.boot_skin(.36*Q,i);o=put('boot%d'%i,s.p,s.q,mats['boot'],s.m);hs.append(o);ls.append(thin(o,2600,'bl%d'%i));p,q=mesh_of(B.sole,(4,-34,-1),(36,30,5),.25);o=put('sole%d'%i,p*V3(i,1,1),q[:,::i],mats['solerubber']);hs.append(o);ls.append(thin(o,900,'sl%d'%i))
    for t in ls[-2:]:_,w=limbs(points(t),J,PA,tips,thick,lambda n,P,i=i:1. if n.endswith(('Calf','Foot','Toe0')) and (' R ' if i>0 else ' L ') in n else 0.);ws.append(w)
hi=join(hs,'cloth_hi');lo=join(ls,'lieutenant_clothes');W=np.concatenate(ws);smart(lo,angle=66);bake(lo,[hi],'lt_clothes',SIZE,.9,10.);bpy.data.objects.remove(hi);wear(lo,names,W,arm);out.append(lo);CP,CW=points(lo),W
G=B.harness();G.bind={}
for i,(p,q,m,l,d) in enumerate(G.rows):
    c=p.mean(0);big=np.ptp(p,axis=0).max()
    if c[1]<-37 or (m in('rubber',) and c[1]<-20) or (c[1]<-24 and big<9 and c[2]>205):G.bind[i]={'Bip01 Spine2':1.}
    elif c[2]<90:G.bind[i]={'Bip01 L Calf':.6,'Bip01 L Thigh':.4}
    elif c[2]<141 and np.abs(c[0])<40:G.bind[i]={'Bip01 Pelvis':.75,'Bip01 Spine':.25}
    elif big<14 or m=='steelplate':G.bind[i]='rigid'
for k,sn in ((1,'R'),(-1,'L')):
    g=B.pauldron(k)
    for r in g.rows:G.bind[len(G.rows)]={f'Bip01 {sn} Clavicle':.7,f'Bip01 {sn} UpperArm':.3};G.rows.append(r)
hi=objects(G,mats,'harness_hi');share=lambda n,p:.22 if n<200 else .16 if n<2500 else .05 if n<12000 else .016
ls,W=light_parts(G,share,'h',BP,BW,names,12);lo=join(ls,'lieutenant_harness');lo.data.validate();smart(lo);log('harness',len(lo.data.polygons));bake(lo,[hi],'lt_harness',SIZE,.45,9.);bpy.data.objects.remove(hi);wear(lo,names,W,arm);out.append(lo)
for o in out:log(o.name,len(o.data.vertices),len(o.data.polygons))
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'lieutenant.blend'),compress=True);export(OUT/'lieutenant.glb',arm,out)
