"""What people have in common: joints, limbs, hands, faces with lids and lips, and the way from sculpture to game model."""
from kit import *; from gear import *; from looks import *; from make import *; import talk
J={'Bip01 Pelvis':(0,0,96),'Bip01 Spine':(0,2,106),'Bip01 Spine1':(0,2,118),'Bip01 Spine2':(0,2,130),'Bip01 Neck':(0,-1,151),'Bip01 Neck1':(0,-1,153),'Bip01 Head':(0,1,161)}
PARENT={'Bip01 Spine':'Bip01 Pelvis','Bip01 Spine1':'Bip01 Spine','Bip01 Spine2':'Bip01 Spine1','Bip01 Neck':'Bip01 Spine2','Bip01 Neck1':'Bip01 Neck','Bip01 Head':'Bip01 Neck1'}
FING={'Thumb1':[(65,2,120),(69,6.5,117),(72,8.5,114.5)],'Finger1':[(72.5,4,118.5),(77,5,116),(79.5,5.5,114)],'Finger2':[(73,1.7,118),(77.5,2.3,115),(80,2.7,113)],'Finger3':[(72.5,-.4,117),(76.7,0,114),(79,.3,112.2)],'Finger4':[(71.7,-2.3,116),(75.2,-2.1,113.4),(77,-2,112)]}
TIPS={'Thumb1':(74,9.7,112),'Finger1':(81.3,5.8,112.2),'Finger2':(82.2,3.,111),'Finger3':(80.8,.5,110.4),'Finger4':(78.6,-1.9,110.6)}
for s,k in (('L',-1),('R',1)):
    J.update({f'Bip01 {s} Thigh':(10*k,0,96),f'Bip01 {s} Calf':(10*k,2.5,51),f'Bip01 {s} Foot':(10*k,-3,10),f'Bip01 {s} Toe0':(11.5*k,13,2),f'Bip01 {s} Clavicle':(4*k,-1,150),f'Bip01 {s} UpperArm':(20*k,-4,146),f'Bip01 {s} Forearm':(42*k,-5,134),f'Bip01 {s} Hand':(63.5*k,-.5,121.5)})
    PARENT.update({f'Bip01 {s} Thigh':'Bip01 Pelvis',f'Bip01 {s} Calf':f'Bip01 {s} Thigh',f'Bip01 {s} Foot':f'Bip01 {s} Calf',f'Bip01 {s} Toe0':f'Bip01 {s} Foot',f'Bip01 {s} Clavicle':'Bip01 Neck',f'Bip01 {s} UpperArm':f'Bip01 {s} Clavicle',f'Bip01 {s} Forearm':f'Bip01 {s} UpperArm',f'Bip01 {s} Hand':f'Bip01 {s} Forearm'})
    for f,row in FING.items():
        for i,a in enumerate(row):J[f'Bip01 {s} {f}{i or ""}']=(a[0]*k,a[1],a[2]);PARENT[f'Bip01 {s} {f}{i or ""}']=f'Bip01 {s} Hand' if i==0 else f'Bip01 {s} {f}{i-1 or ""}'
NAMES=list(J);tips={f'Bip01 {s} {f}2':np.array(t)*[k,1,1] for s,k in (('R',1),('L',-1)) for f,t in TIPS.items()};tips.update({f'Bip01 {s} Toe0':(12*k,20,2) for s,k in (('R',1),('L',-1))})
MIR=V3(-1,1,1)
def hand(P,fat=1.,bony=0.):
    """The right hand from the wrist on."""
    t={'Thumb1':1.15,'Finger1':.95,'Finger2':.98,'Finger3':.93,'Finger4':.82};T=turn(0,32,0)
    d=cone(P,(58,-1.5,125),(65,0,121),2.9*fat**.5,2.7*fat);d=su(d,ell(P,(69,.9,119.2),(5.4,4.4,1.75*fat+.2),T),1.6);d=su(d,ell(P,(66.7,3.2,119.),(3.2,2.3,1.8*fat),turn(0,40,30)),1.2)
    for f,row in FING.items():
        k=row+[TIPS[f]];r=t[f]*fat;g=tube(P,k,[r,r*.95,r*.9,r*.72],.5)
        for i in range(3):g=su(g,ell(P,V3(*k[i])+V3(.2,0,.25),(r*(1.04+.12*bony),)*3),.4)
        d=su(d,g,.45);e=V3(*k[3])-V3(*k[2]);e/=np.linalg.norm(e);up=np.cross(e,[0,1,0]) if f!='Thumb1' else np.cross(e,[.6,.8,0]);up=up/np.linalg.norm(up);up*=np.sign(up[2]+up[0]*.5);n=V3(*k[3])+up*r*.62-e*.12
        d=su(d,ell(P,n,(r*.72,r*.6,.16),np.stack([e,np.cross(up,e),up],1).astype(F)),.08)
    if bony:
        for f in list(FING)[1:]:d=su(d,cone(P,(63.5,.2,122.6),V3(*FING[f][0])+V3(-.2,0,.75),.35,.5),.6)
    return d
def hand_marks(s,k,old=1.):
    """Knuckle creases, tendons, veins and the lines of the palm."""
    p=s.p*V3(k,1,1);D=np.zeros(len(p),F)
    for f,row in FING.items():
        c=[V3(*a) for a in row]+[V3(*TIPS[f])]
        for i in (1,2):
            e=c[i+1]-c[i-1];e/=np.linalg.norm(e)
            for o in (-.42,-.2,0,.2,.42):D-=.055*old*np.exp(-(((p-c[i])@e-o)/.055)**2)*(nrm(p-c[i])<1.7)
        e=c[1]-c[0];e/=np.linalg.norm(e)
        for o in (-.35,0,.3):D-=.04*old*np.exp(-(((p-c[0])@e-o)/.08)**2)*(nrm(p-c[0]-V3(0,0,.7))<1.)
    for i,l in enumerate(([(60,-1,126),(65,-.6,123),(70,.8,121.2)],[(61,1,126),(66,1.6,122.6),(71,2.9,120.6)],[(65,-.6,123),(68.6,-1,121),(71.5,-1.6,118.5)])):
        w=bez(l,24);w=np.array([p[np.argmin(((p-a)**2).sum(1))] for a in w[::3]]);d,_=Skin.dist(type('o',(),{'p':p})(),bez(w,30),1.);D+=.13*old*np.exp(-(d/.17)**2)
    q=p*V3(1,1,1);c,c2,_=cells(q,.42,5);D-=.018*np.exp(-((c2-c)/.05)**2);D+=fbm(q,.8,8,3)*.03;return D
def both_hands(step,fat=1.,bony=0.,cut=61.,old=1.,extra=None):
    out=[]
    for k in (1,-1):
        p,q=mesh_of(lambda P:np.maximum(hand(P,fat,bony),cut-P[:,0]),(cut-1.5,-7,106),(85,13,130),step);s=Skin(p*V3(k,1,1),q[:,::k]);s.push(hand_marks(s,k,old)+(extra(s,k) if extra else 0));s.m['cup']=s.cup(5);out.append(s)
    return out
def thick(n,k=1.):
    for w,r in (('Finger',.9),('Thumb',1.2),('Hand',3.6),('Forearm',4.6),('UpperArm',6),('Clavicle',7),('Pelvis',14),('Spine2',15),('Spine1',14),('Spine',13),('Neck1',6),('Neck',7),('Thigh',9),('Calf',6),('Foot',5),('Toe0',4.5)):
        if w in n:return r*(1 if w in('Finger','Thumb','Hand') else k)
def allow(n,P):
    x=P[:,0]
    if ' L ' in n or ' R ' in n:
        k=1 if ' R ' in n else -1;return smooth01(x*k,3,10) if 'Clavicle' in n else smooth01(x*k,-1,1.5)
    return smooth01(26-np.abs(x),0,8)
def dress(o,k=1.,times=4,only=None,ban=(),pit=None):
    """Bones for a soft thing, from the limb each point is on."""
    P=points(o);_,w=limbs(P,J,PARENT,tips,lambda n:thick(n,k),lambda n,P:allow(n,P)*(np.maximum(smooth01(P[:,2],*pit),smooth01(np.abs(P[:,0]),30,34)) if pit and 'Arm' in n else 1.)*(1. if (only is None or any(a in n for a in only)) and not any(a in n for a in ban) else 0.));return even(o,w,times)
def shift(o,z):v=points(o);v[:,2]+=z;o.data.vertices.foreach_set('co',(v*.01).ravel());o.data.update()
def one(P,n):W=np.zeros((len(P),len(NAMES)),F);W[:,NAMES.index(n)]=1;return W
def nod(P,lo=-5,hi=1.5):
    """Head, neck and breast run into each other up the throat."""
    d=V3(0,.35,.94);a=smooth01((P-V3(*J['Bip01 Head']))@d,lo,hi);b=smooth01((P-V3(*J['Bip01 Neck']))@d,-4,3);W=np.zeros((len(P),len(NAMES)),F);W[:,NAMES.index('Bip01 Head')]=a;W[:,NAMES.index('Bip01 Neck1')]=(1-a)*b;W[:,NAMES.index('Bip01 Spine2')]=(1-a)*(1-b);return cap(W)
# ---- faces
def lids(d,P,c,r,slit,wide,seam=0.,bulge=.32,drop=0.):
    """Puts a lidded eye into a face: a ball's worth of flesh, a slit, and room for the eye itself."""
    q=P-V3(*c);b=nrm(q);x,y,z=q.T;f=np.abs(z-seam-drop*x*x*np.sign(z-seam))-slit*np.clip(1-(x/wide)**2,-1,1);d=su(d,b-(r+bulge),.45);d=ss(d,np.maximum(b-(r+.03),-(y+r*.4)),.05);return ss(d,np.maximum(np.maximum(f,np.abs(x)-wide),-y),.1)
def ear(P,at,k,size=1.,lean=12):
    """An ear with its rim, bowl and lobe. ``k`` is the side."""
    T=turn(0,0,k*-18)@turn(lean,0,0);q=(P-V3(*at))@T/size*V3(k,1,1);d=ell(q,(.2,-.4,.2),(.55,1.55,2.7),turn(-8,0,0));d=su(d,ell(q,(.36,-1.15,.45),(.44,1.15,2.45)),.3);d=su(d,tube(q,bez([(.1,1.,-.6),(.45,1.05,1.4),(.75,.1,3.),(1.,-1.6,2.5),(1.05,-2.1,.8),(.8,-1.5,-1.2),(.45,-.3,-2.3)],26),.34,.15),.25);d=su(d,ell(q,(.45,-.1,-2.35),(.4,.72,.85)),.35)
    d=ss(d,ell(q,(1.22,-.5,-.1),(.78,.95,1.2)),.22);d=ss(d,ell(q,(1.22,-1.05,1.4),(.6,.8,1.)),.22);d=su(d,tube(q,[(.55,-.9,-.7),(.75,-1.05,.7),(.65,-.4,1.8)],.24,.1),.2);d=su(d,ell(q,(.35,.75,-.35),(.3,.35,.5)),.2);return d*size
def ball(c,r,gaze=(0,1,0),n=40):
    g=V3(*gaze);g/=np.linalg.norm(g);a=np.linspace(0,np.pi,22);p,q=lathe([(max(r*np.sin(t),.001),r*np.cos(t)+.10*r*np.exp(-(t/.5)**2)) for t in a[::-1]],c,g,n);return p,q,{'front':((p-V3(*c))@g)/nrm(p-V3(*c))}
def eye_mat(name,iris=((.05,.10,.12),(.16,.24,.25)),white=(.50,.40,.31),blood=(.42,.10,.07),pupil=.968,edge=.875,blind=0.,rough=.06):
    s=Mat(name);f=s.attr('front');v=s.noise(.16,6,.7,warp=1.5);c=s.mix(s.mul(s.ramp(v,.53,.63),.8),white,blood);i=s.mix(s.ramp(s.noise(.05,3),.3,.7),iris[0],iris[1]);i=s.mix(s.ramp(f,edge,edge+.02,.75,0),i,(.01,.008,.006));c=s.mix(s.ramp(f,edge-.006,edge+.006),c,i);c=s.mix(s.mul(s.ramp(f,pupil,pupil+.005),1-blind),c,(.003,.002,.002));s.done(c,rough);return s.m
class Teeth:
    """A row of teeth in gums, upper or lower, along the curve of the jaw."""
    def __init__(s,line,half,front,size=(.42,.28,.95),n=10,seed=3,crooked=6,gone=(),deep=3.6):s.line,s.half,s.front,s.size,s.n,s.seed,s.crooked,s.gone,s.deep=line,half,front,size,n,seed,crooked,gone,deep
    def at(s,x):return s.front-s.deep*(abs(x)/s.half)**2.2
    def skin(s,lower,step=.045):
        r=np.random.default_rng(s.seed+lower);S=1 if lower else -1;ps,qs,ms,n=[],[],{'root':[],'who':[]},0
        for i in range(s.n):
            a=(i-(s.n-1)/2)/((s.n-1)/2);x=a*s.half*.94;w=s.size[0]*r.uniform(.88,1.1)*(1-.12*abs(a))*(.86 if lower else 1);h=s.size[2]*r.uniform(.85,1.12);lean=r.uniform(-s.crooked,s.crooked)
            if (i,lower) in s.gone:continue
            c=V3(x,s.at(x)-(.18 if lower else 0),s.line(x)-S*(h*.62-.02));yaw=np.degrees(np.arctan2(-s.deep*2.2*abs(a)**1.2*np.sign(a)/s.half,1));T=turn(0,lean,yaw)
            def f(P):q=(P-c)@T;k=np.clip(q[:,2]*S/h+.5,0,1);w_=w*(.78+.24*k);t_=s.size[1]*(1.1-.35*k);b=((np.abs(q[:,0])/w_)**3+(np.abs(q[:,1])/t_)**2.6+(np.abs(q[:,2])/(h*.55))**5)**(1/3.2)-1;return b*s.size[1]
            p,q=mesh_of(f,c-1.2*s.size[2]-.3,c+1.2*s.size[2]+.3,step);k=Skin(p,q);k.push(fbm(p,.3,i+9,2)*.02);z=(k.p-c)@T[:,2]*S/h+.5;ps.append(k.p);qs.append(q+n);n+=len(p);ms['root'].append(1-np.clip(z,0,1));ms['who'].append(np.full(len(p),(i*.37+lower*.5)%1))
        k=Skin(np.concatenate(ps),np.concatenate(qs));k.m={a:np.concatenate(b) for a,b in ms.items()};return k
    def gum(s,lower,step=.09):
        S=1 if lower else -1;ln=[(x,s.at(x)-.12,s.line(x)-S*s.size[2]*1.12) for x in np.linspace(-s.half,s.half,13)];z=s.line(0)-S*s.size[2]*1.1
        def f(P):
            d=tube(P,ln,s.size[2]*.46,.1)
            if lower:d=su(d,ell(P,(0,s.front-3.6,z+.15),(s.half*.6,3.3,.62)),.3)
            return d
        p,q=mesh_of(f,(-s.half-1.5,s.front-8,z-2.6),(s.half+1.5,s.front+1.5,z+2.6),step);k=Skin(p,q);k.push(fbm(p,.4,77,3)*.04);k.m={'wet':smooth01(s.front-1.6-k.p[:,1],0,3.)};return k
def human_skin(name,pale=(.44,.27,.18),deep=(.30,.15,.09),red=(.42,.10,.06),dark=(.12,.05,.03),shadow=(.17,.13,.11),pore=.05,rough=.47,paint=None,spots=.3,sheen=.18):
    """Living skin. Masks: cup, red, beard, lip, raw, spot; ``paint`` lays more on top."""
    s=Mat(name);cup=s.attr('cup');red_=s.attr('red');beard=s.attr('beard');lip=s.attr('lip');raw=s.attr('raw');big=s.noise(3.2,5,.6);mid=s.noise(.7,6,.65);fine=s.noise(.14,4,.6)
    c=s.mix(s.ramp(s.add(s.mul(big,.6),s.mul(mid,.4)),.36,.64),deep,pale);c=s.mix(s.mul(red_,s.ramp(mid,.3,.62,.35,.85)),c,red);v=s.noise(.55,5,.7,warp=1.6);c=s.mix(s.mul(s.mul(s.ramp(v,.545,.575,0,1),s.ramp(v,.60,.63,1,0)),s.add(s.mul(red_,.5),.06)),c,(.33,.03,.03))
    c=s.mix(s.mul(s.ramp(s.noise(.62,3,.5),.66,.70),spots),c,dark);h=s.cell(.085);c=s.mix(s.mul(beard,s.ramp(h,.012,.040,.95,.25)),c,shadow);c=s.mix(s.mul(lip,.75),c,s.mix(mid,tuple(v*.75 for v in red),deep));c=s.mix(s.mul(raw,s.ramp(mid,.32,.6,.5,1.)),c,(.30,.025,.015))
    c=s.mix(s.ramp(cup,.05,.85,0,.68),c,dark);c=s.mix(s.ramp(cup,-.8,-.2,.28,0),c,tuple(min(1,v*1.25) for v in pale));c=s.mix(s.ramp(s.ao(1.6),.1,.75,.7,0),c,tuple(v*.4 for v in dark))
    ro=s.add(rough,s.mul(s.math('SUBTRACT',mid,.5),.35));ro=s.math('SUBTRACT',ro,s.mul(red_,sheen*.5));ro=s.math('SUBTRACT',ro,s.mul(lip,.14));ro=s.math('SUBTRACT',ro,s.mul(raw,.22));ro=s.math('SUBTRACT',ro,s.ramp(s.noise(4,3),.45,.65,0,sheen))
    n=s.bump(s.cell(pore),.0045);n=s.bump(fine,.010,n);n=s.bump(s.cell(.19,'DISTANCE_TO_EDGE'),.006,n);n=s.bump(s.mul(beard,s.ramp(h,.0,.03,1,0)),.012,n);n=s.bump(s.mul(raw,mid),.05,n)
    s.done(*(paint(s,c,ro,n) if paint else (c,ro,0.,n)));return s
# ---- from sculpture to game
class Person:
    def __init__(s,name,size):
        fresh();s.name,s.size,s.out=name,size,[];s.arm=None
    def head(s,sk,mat,face,place,tris,keep,slits,mouth=None,weights=nod,label=None):
        """The speaking head: ``place`` brings its own centimetres to the body's."""
        s.place,s.face=place,face;s.arm=bones(s.name+'_bones',J,PARENT);hi=put('head_hi',place(sk.p),sk.q,mat.m,sk.m);lo=thin(hi,tris,s.name+'_head',keep);back=lambda P:place(P,True);unwrap(lo,lambda c,n:label(back(c),n),worth=WORTH,slits=[lambda a,b:any(f(back(a[None])[0],back(b[None])[0]) for f in slits)])
        bake(lo,[hi],s.name+'_head',s.size,.25,3.);bpy.data.objects.remove(hi);P=back(points(lo));keys(lo,face.shapes(P),place);wear(lo,NAMES,weights(points(lo)),s.arm);s.out.append(lo)
    def mouth(s,rows,size=None):
        """``rows``: (points, faces, masks, material, triangles, and 1 on the jaw, 0 on the skull, or what moves them)."""
        hs,ls,forms=[],[],{}
        for p,q,m,mat,tris,jaw in rows:
            o=put('m%d'%len(hs),p,q,mat,m);hs.append(o);t=thin(o,tris,'ml%d'%len(ls));ls.append(t)
            for k,v in (jaw(points(t)) if callable(jaw) else s.face.shapes(points(t),fixed=jaw)).items():forms.setdefault(k,[]).append(v)
        hi=join(hs,'mouth_hi');lo=join(ls,s.name+'_mouth');smart(lo);bake(lo,[hi],s.name+'_mouth',size or s.size//2,.05,.8);bpy.data.objects.remove(hi);v=points(lo);lo.data.vertices.foreach_set('co',(s.place(v)*.01).astype(F).ravel());lo.data.update();keys(lo,{k:np.concatenate(v) for k,v in forms.items()},s.place);wear(lo,NAMES,one(points(lo),'Bip01 Head'),s.arm);s.out.append(lo)
    def soft(s,name,rows,size=None,cage=.4,ao=6.,angle=66,label=None,slits=()):
        """``rows``: (skin, material, triangles, bones for the light mesh)."""
        hs,ls,ws=[],[],[]
        for i,(sk,mat,tris,w) in enumerate(rows):                                               # each stands apart while it is painted, so that none is taken for its neighbour
            o=put('s%d'%i,sk.p+V3(0,0,400*i),sk.q,mat,sk.m);hs.append(o);t=thin(o,tris,'sl%d'%i,sk.m.get('keep'));shift(t,-400*i);ws.append(w(t));shift(t,400*i);ls.append(t)
        counts=[len(t.data.vertices) for t in ls]
        hi=join(hs,'soft_hi') if len(hs)>1 else hs[0];lo=join(ls,f'{s.name}_{name}') if len(ls)>1 else ls[0];lo.name=f'{s.name}_{name}';W=np.concatenate(ws)
        if label:unwrap(lo,label,slits=slits)
        else:smart(lo,angle=angle)
        bake(lo,[hi],f'{s.name}_{name}',size or s.size,cage,ao);bpy.data.objects.remove(hi);v=points(lo);v[:,2]-=np.repeat(np.arange(len(counts))*400,counts);lo.data.vertices.foreach_set('co',(v*.01).ravel());lo.data.update();wear(lo,NAMES,W,s.arm);s.out.append(lo);return points(lo),W
    def hard(s,name,G,mats,bind,share,size=None,cage=.1,ao=3.,src=None,W=None,least=10):
        """``bind`` names the bones of each part, or None to take those of the skin beneath."""
        G.bind={i:b for i,r in enumerate(G.rows) if (b:=bind(i,r[0],r[2])) is not None};hi=objects(G,mats,'hard_hi');ls,w=light_parts(G,share,'h',src if src is not None else np.zeros((30,3),F),W if W is not None else np.repeat(one(np.zeros((1,3)),'Bip01 Head'),30,0),NAMES,least)
        lo=join(ls,f'{s.name}_{name}');lo.data.validate();smart(lo);log(name,len(lo.data.polygons));bake(lo,[hi],f'{s.name}_{name}',size or s.size,cage,ao);bpy.data.objects.remove(hi);wear(lo,NAMES,w,s.arm);s.out.append(lo)
    def write(s):
        for o in s.out:o.data.validate();log(o.name,len(o.data.vertices),len(o.data.polygons))
        log('all',sum(len(o.data.polygons) for o in s.out));bpy.ops.wm.save_as_mainfile(filepath=str(OUT/f'{s.name}.blend'),compress=True);export(OUT/f'{s.name}.glb',s.arm,s.out)
