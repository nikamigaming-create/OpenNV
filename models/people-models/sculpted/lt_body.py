"""The Lieutenant below the neck. Centimetres from the floor; he stands with his arms held away, as the skeletons rest."""
from kit import *; from gear import *
J={'Bip01 Pelvis':(0,-18,126),'Bip01 Spine':(0,-17,140),'Bip01 Spine1':(0,-14,165),'Bip01 Spine2':(0,-12,181),'Bip01 Neck':(0,-1,211),'Bip01 Neck1':(0,2,215),'Bip01 Head':(0,13,221)}
for s,k in (('L',-1),('R',1)):
    J.update({f'Bip01 {s} Thigh':(17*k,-18,126),f'Bip01 {s} Calf':(18*k,-12,62),f'Bip01 {s} Foot':(19*k,-18,17),f'Bip01 {s} Toe0':(19*k,11,1),f'Bip01 {s} Clavicle':(10*k,-1,211),f'Bip01 {s} UpperArm':(39*k,-5,204),f'Bip01 {s} Forearm':(64*k,-13,184),f'Bip01 {s} Hand':(92*k,-7,162)})
    for f,row in {0:[(93,0,153),(97,2,146),(100,3,140)],1:[(108,3,150),(115,4,144),(117,4,140)],2:[(109,-2,151),(117,-2,144.5),(121,-2,140)],3:[(110,-7,151),(117,-7,146.5),(120,-7.5,141.5)],4:[(111,-12,151),(116,-12,147),(118,-13,142)]}.items():
        for i,(x,y,z) in enumerate(row):J[f'Bip01 {s} Finger{f}{i or ""}']=(x*k,y,z)
PARENT={'Bip01 Spine':'Bip01 Pelvis','Bip01 Spine1':'Bip01 Spine','Bip01 Spine2':'Bip01 Spine1','Bip01 Neck':'Bip01 Spine2','Bip01 Neck1':'Bip01 Neck','Bip01 Head':'Bip01 Neck1'}
for s in 'LR':
    PARENT.update({f'Bip01 {s} Thigh':'Bip01 Pelvis',f'Bip01 {s} Calf':f'Bip01 {s} Thigh',f'Bip01 {s} Foot':f'Bip01 {s} Calf',f'Bip01 {s} Toe0':f'Bip01 {s} Foot',f'Bip01 {s} Clavicle':'Bip01 Neck',f'Bip01 {s} UpperArm':f'Bip01 {s} Clavicle',f'Bip01 {s} Forearm':f'Bip01 {s} UpperArm',f'Bip01 {s} Hand':f'Bip01 {s} Forearm'})
    for f in range(5):PARENT[f'Bip01 {s} Finger{f}']=f'Bip01 {s} Hand';PARENT[f'Bip01 {s} Finger{f}1']=f'Bip01 {s} Finger{f}';PARENT[f'Bip01 {s} Finger{f}2']=f'Bip01 {s} Finger{f}1'
TIP={0:(103,4,133),1:(119,4,133),2:(124,-2.5,132.5),3:(122.5,-8.5,134),4:(119.5,-14,136)};THICK={0:3.5,1:3.1,2:3.2,3:3.1,4:2.8}
def arm(P):
    """The right arm; the left is its mirror."""
    d=cone(P,(38,-6,204),(64,-13,184),12.,9.);d=su(d,ell(P,(41,-6,204.5),(14.5,15,14.5)),5)
    ax=turn(0,39,0)
    d=su(d,ell(P,(53,-3.5,196.5),(13,8,8.2),ax),3.5);d=su(d,ell(P,(51,-13.5,190.5),(14,7.5,8.6),ax),3.5)       # biceps, triceps
    d=su(d,cone(P,(64,-13,184),(92,-7,162),9.2,5.9),4);d=su(d,ell(P,(72,-8.5,179.5),(12.5,7.4,8.2),turn(0,38,8)),3.5);d=su(d,ell(P,(72,-15.5,176),(13,6.6,8.),turn(0,38,8)),3.5)
    d=su(d,ell(P,(64.5,-20,183.5),(4,4,4)),3)                                                                          # elbow
    # hand
    d=su(d,ell(P,(101,-4.5,156.5),(11,9.6,5.2),turn(0,38,0)),3);d=su(d,ell(P,(98,2.4,153),(6.5,5,5.4),turn(0,50,0)),2.5)
    for f in range(5):
        k=[J[f'Bip01 R Finger{f}{i or ""}'] for i in range(3)]+[TIP[f]];t=THICK[f];g=tube(P,k,[t*1.02,t,t*.95,t*.80],1.2)
        for i in (0,1,2):g=su(g,ell(P,np.array(k[i])+np.array([.9,.3,.9]),t*1.02),1.3)
        d=su(d,g,1.1)
        e=np.array(k[3])-np.array(k[2]);e=e/np.linalg.norm(e);up=np.cross(e,[0,1,0]);up*=np.sign(up[0]);n=np.array(k[3])+up*t*.62-e*.2      # nail
        d=su(d,ell(P,n,(1.75,1.55,.55),np.stack([e,np.cross(up,e),up],1).astype(F)),.25)
    return d
def body(P):
    x,y,z=P.T;B=lambda f,k=None:both(P,f,k)
    d=ell(P,(0,-16,130),(28,20,20));d=su(d,ell(P,(0,-11,150),(28.5,22.5,24)),8);d=su(d,ell(P,(0,-10,180),(36,25.5,31)),9)
    d=su(d,B(lambda q:ell(q,(16,7.5,190),(17.5,12,12.5),turn(0,0,-14))),4.5)                                      # chest
    d=su(d,B(lambda q:ell(q,(29,-15,178),(12.5,15,26),turn(0,-9,0))),6)                                             # back wings
    d=su(d,B(lambda q:cone(q,(5,-9,221),(36,-7,208),11.5,10.)),6);d=su(d,B(lambda q:ell(q,(13,-25,196),(12,9,18),turn(0,12,0))),6)
    d=su(d,cone(P,(0,-10,205),(0,12,226),17,13.2),6)                                                                 # neck leans forward
    for i,h in enumerate((166,157,148)):d=su(d,B(lambda q,h=h:ell(q,(6.,11.8-.9*i,h),(6.,4.,4.6))),2.2)
    a,b=arm(P),arm(P*V3(-1,1,1));return su(su(d,a,7),b,7)
def legs(P):
    """The trousers."""
    def one(q):
        d=cone(q,(15,-17,122),(18,-12,62),19.5,11.4);d=su(d,ell(q,(17,-9,102),(14,13,22)),6);d=su(d,cone(q,(18,-12,64),(19,-17,30),11.6,9.6),4);return su(d,ell(q,(18,-1.5,62),(8.5,6,9)),4)
    d=both(P,one,3.);d=su(d,ell(P,(0,-17,128),(29.5,22,17)),6);d=su(d,ell(P,(0,-6,114),(11,8,10)),6);return np.maximum(d,P[:,2]-135.5)
def boot(P):
    d=cone(P,(18.4,-14,49),(19,-17.5,14),13.4,10.4);d=su(d,ell(P,(18.7,-20,39),(10.5,9.5,14)),4);d=su(d,ell(P,(19,-14,9.5),(9.6,14,9.5)),4);d=su(d,ell(P,(19.6,6.5,7.6),(10.6,17,8.)),4);d=su(d,ell(P,(19.8,14,8.),(9.8,9,7.6)),2)
    return np.maximum(np.maximum(d,1.6-P[:,2]),P[:,2]-51)
def sole(P):
    x,y,z=P.T;h=np.minimum((nrm(((P-V3(19.6,6.5,0))*V3(1/12.2,1/19,0)))-1)*11,(nrm(((P-V3(19,-17,0))*V3(1/10.6,1/13.,0)))-1)*10);h=su(h,np.maximum(np.abs(x-19.2)-8.2,np.abs(y+7)-9),3);t=np.maximum(-(z+.2),z-3.2);lug=np.maximum(np.abs((y+60)%5.2-2.6)-.55,z-1.1);heel=np.maximum(np.maximum(-(y+13),y+5.5),z-1.6);d=si(h,t,.5);d=ss(d,lug,.2);return ss(d,heel,.4)
def flesh_skin(step):
    p,q=mesh_of(lambda P:np.maximum(np.maximum(body(P),np.where(np.abs(P[:,0])<45,121-P[:,2],-9)),P[:,2]-222),(-130,-48,118),(130,34,226),step);s=Skin(p,q);log('body',len(p));x,y,z=s.p.T
    s.push(fbm(s.p,11,13,2)*.55+fbm(s.p,4,15,2)*.22);D=np.zeros(len(s.p),F);K=s.stroke;N=s.n.copy()
    for k in (1,-1):
        D+=K([(k*3,178),(k*14,177),(k*28,182),(k*34,192)],1.7,1.5,.4);D+=K([(k*17.5,170),(k*16,158),(k*14,146)],1.5,1.,.4)
        for h in (161.5,152.5,143.5):D+=K([(k*1,h),(k*7,h-.6),(k*13.5,h+1)],1.1,.95,.4)
        for i in range(5):D+=K([(k*(22+i*1.2),174-6*i),(k*(29+i*.4),171-6.5*i),(k*33,165-7*i)],1.3,.75,.5)
        for i in range(7):D+=K([(k*(8+3.2*i),199+.4*i),(k*(10+3.6*i),194),(k*(12+3.4*i),188+.6*i)],.55,.24,.4)        # chest fibres
        D+=K([(k*2,206),(k*12,207),(k*28,209)],1.4,1.,.5);D+=K([(k*7,-30),(k*7,-12)],.1,0)
        D+=s.stroke([(k*3,140),(k*3.5,165),(k*3.,190),(k*2,212)],2.4,1.4,.4,'y',-1);D+=s.stroke([(k*8,176),(k*22,170),(k*32,180)],1.6,1.,.4,'y',-1);D+=s.stroke([(k*10,206),(k*22,196),(k*30,186)],1.8,1.1,.4,'y',-1)
        # veins: cords that branch on arm and chest
        for l in ([(44,14,206),(54,7,200),(62,-1,190),(70,-1,184),(80,0,176),(90,0,166)],[(62,-1,190),(68,-6,190),(78,-6,182),(88,-6,172)],[(80,0,176),(84,-6,176),(92,-8,168),(100,-6,163)],[(24,22,200),(34,18,203),(44,14,206)],[(92,-8,168),(100,-2,163),(107,1,158)],[(92,-8,168),(101,-9,162),(108,-8,157)]):
            w=np.array(l,F)*V3(k,1,1)
            for j in range(3):                                                                                              # lay the line on the skin
                for m in range(len(w)):i=np.argmin(((s.p-w[m])**2).sum(1));w[m]=s.p[i]
            b=bez(w,40);b[1:-1]+=np.stack([noise(b[1:-1],5,80+j)*1.2 for j in range(3)],1);D+=K(b,.5,-.42,.2,laid=True)
        # knuckles, finger joints, wrist
        for f in range(5):
            k3=[np.array(J[f'Bip01 R Finger{f}{i or ""}'])*V3(k,1,1) for i in range(3)]
            for i,c in enumerate(k3):
                e=(k3[i]-k3[i-1]) if i else k3[1]-k3[0];e=e/np.linalg.norm(e)
                for o in (-.75,0,.75):D-=.17*np.exp(-(((s.p-c)@e-o)/.2)**2)*(nrm(s.p-c)<4.6)
    # the grain of thick hide, plates on shoulders, elbows and back
    hide=np.clip(.75*smooth01(fbm(s.p,17,21,2),-.1,.45)+.6*smooth01(-N[:,1],0,.8)+.8*np.exp(-(nrm((np.abs(s.p)-V3(64,18,184))*V3(1,1,1))/11)**2),0,1);s.m['hide']=hide
    w=s.p+np.stack([noise(s.p,3,a)*.6 for a in (1,2,3)],1);f1,f2,who=cells(w,2.6,7);D+=np.maximum(hide,.35)*(-.34*np.exp(-((f2-f1)/.24)**2)+.17*(who-.5));f1,f2,_=cells(s.p,1.1,9);D-=.09*np.exp(-((f2-f1)/.17)**2);D+=fbm(s.p,1.6,31,3)*.07
    s.push(D);s.m['cup']=s.cup(6);r=np.random.default_rng(9);raw=np.zeros(len(s.p),F)
    # old wounds, sewn and healed badly
    for l in ([(9,195),(15,186),(19,180)],[(-20,168),(-12,160),(-9,150)],[(-26,196),(-21,189)]):
        b=s.on(bez([(*a,0) for a in l])[:,:2]);d,a=s.dist(b,3);raw=np.maximum(raw,.7*np.exp(-(d/.55)**2));s.push(.32*np.exp(-(d/.6)**2)-.3*np.exp(-(d/.16)**2))
    s.m['raw']=raw;s.m['bare']=np.zeros(len(s.p));s.m['lip']=np.zeros(len(s.p));return s
def folds(s,amount=1.):
    """Creases of heavy cloth: level where it bunches at knee and boot, slanting from the crotch."""
    x,y,z=s.p.T;a=np.abs(x);q=np.stack([x*.5,y*.5,z*1.6],1);knee=np.exp(-((z-62)/13)**2);low=smooth01(-z,-46,-32);top=smooth01(z,104,122);r=ridged(q+np.stack([noise(s.p,14,3),noise(s.p,14,4),noise(s.p,14,5)],1)*3,8.5,6,2)
    r=smooth01(r,.55,1.);sl=np.stack([(z+a*1.3)*.75,y*.25,a*.1],1);r2=smooth01(ridged(sl.astype(F)+noise(s.p,12,8)[:,None]*1.5,6.5,9,2),.6,1.);return amount*(r*(1.7*knee+1.8*low+.35)+r2*top*1.3+fbm(s.p,16,2,2)*1.2)
def cloth_skin(step):
    p,q=mesh_of(legs,(-46,-46,24),(46,24,142),step);s=Skin(p,q);log('trousers',len(p));s.push(folds(s));D=np.zeros(len(s.p),F);x,y,z=s.p.T
    for k in (1,-1):                                                                                                     # seams
        d=np.abs(y+15+.05*(120-z))*(np.abs(x)>16)+99*(np.abs(x)<=16);side=(np.sign(x)==k);D+=side*(-.35*np.exp(-(d/.35)**2)+.18*np.exp(-((d-.9)/.5)**2))*smooth01(z,30,40)
    s.push(D);s.smooth(1,.4);s.m['cup']=s.cup(6);return s
def boot_skin(step,k):
    p,q=mesh_of(boot,(2,-36,0),(36,28,52),step);s=Skin(p,q);x,y,z=s.p.T;D=np.zeros(len(s.p),F);c=nrm(s.p*V3(1,1,0)-V3(18.7,-15.5,0))
    q2=np.stack([x*.5,y*.5,z*1.5],1);r=smooth01(ridged(q2+noise(s.p,9,3)[:,None]*2,6.5,16,2),.6,1.);D+=1.25*r*np.exp(-((z-22)/7)**2)+.55*r*np.exp(-((z-36)/9)**2);D+=.9*smooth01(ridged(np.stack([x*.3,y*1.6,z*.4],1),5,19,2),.6,1)*np.exp(-((y-8)/5)**2)*smooth01(z,7,12);D+=fbm(s.p,7,5,3)*.35
    cap=nrm((s.p-V3(19.8,17,3))/V3(13,10.5,15))-1;D+=.45*smooth01(-cap,-.02,.02)-.4*np.exp(-(cap/.03)**2)                 # toe cap
    top=np.abs(z-47.5);D+=.6*smooth01(-top,-3.2,-2.6);D-=.3*np.exp(-((y+16.5+.0*z)/.35)**2)*(z>16)
    s.push(D);s.m['cup']=s.cup(6)
    if k<0:s.p=s.p*V3(-1,1,1);s.q=s.q[:,::-1];s.normals()
    return s
def on_body(f):return lambda P:f(P)
def belt_shell(solid,region,out,inn,lo,hi,step,k=.25):
    f=lambda P:si(si(solid(P)-out,-(solid(P)-inn),k),region(P),k);return mesh_of(f,lo,hi,step)
def touch(solid,p,to,far=0):
    p=np.asarray(p,F);t=np.asarray(to,F)-p;t/=np.linalg.norm(t);x=p[None].copy()
    for _ in range(120):
        d=solid(x);x=x+t*d[:,None]*.6
        if abs(d[0])<.03:break
    e=.3;g=np.array([solid(x+e*np.eye(3,dtype=F)[i])[0]-solid(x-e*np.eye(3,dtype=F)[i])[0] for i in range(3)]);return x[0],g/np.linalg.norm(g)
def pauldron(k):
    """One great brass shoulder: an egg cut open at the neck, a rolled iron lip, rivets, and a seam on its crest."""
    C=V3(42,-4,207.5);T=turn(0,16,0);G=Parts();r0=V3(30.5,28.5,22)
    def egg(P,o=0):
        q=(P-C)@T;return ell(q*V3(1,1,1),(0,0,0),r0+o)
    def cut(P,o=0):
        q=(P-C)@T;x,y,z=q.T;return np.maximum(-(z+4.6+.006*x*x-.012*y*y+o),-(x+20.5-.012*y*y-.10*z+o))
    f=lambda P:si(si(egg(P),-egg(P,-1.1),.3),cut(P),.3);lo,hi=(8,-36,180),(76,28,232);p,q=mesh_of(f,lo,hi,.5);s=Skin(p,q)
    # beaten by hand and hit in earnest
    D=fbm(s.p,9,61,2)*.45;f1,f2,_=cells(s.p,3.4,63);D-=.12*smooth01(1-f1/2.4,0,1);r=np.random.default_rng(5)
    out=(np.abs(egg(s.p))<.6)
    for _ in range(9):c=s.p[r.integers(len(s.p))];d=nrm(s.p-c);w=r.uniform(1.2,3.2);D-=r.uniform(.25,.7)*np.exp(-(d/w)**2)
    s.push(D*out);G.add(s.p,s.q,'pauldron')
    band=lambda P:si(si(egg(P,.55),-egg(P,-1.6),.35),si(cut(P,.35),-cut(P,-2.6),.3),.3);p,q=mesh_of(band,lo,hi,.42);G.add(p,q,'iron')
    crest=lambda P:si(si(egg(P,.55),-egg(P,-.6),.3),si(np.abs(((P-C)@T)[:,1]+3)-1.35,cut(P,-1.),.3),.25);p,q=mesh_of(crest,lo,hi,.42);G.add(p,q,'iron')
    def at(l,fz):
        d=np.array(l,float);d/=np.linalg.norm(d);x=np.array([d*t for t in np.linspace(10,40,240)])@T.T+C;i=np.argmin(np.abs(egg(x.astype(F),.5)));e=.2;p0=x[i].astype(F);g=np.array([egg((p0+e*np.eye(3,dtype=F)[a])[None])[0]-egg((p0-e*np.eye(3,dtype=F)[a])[None])[0] for a in range(3)]);return p0,g/np.linalg.norm(g)
    for a in np.arange(-150,151,20):
        r_=np.radians(a);x,y=np.cos(r_)*28,np.sin(r_)*26
        if x<-16:continue
        z=-(4.6+.006*x*x-.012*y*y)+1.25;n=np.sqrt(max(0,1-(z/21)**2));p0,g=at((x*n,y*n,z),0);G.add(*rivet(p0-g*.1,g,.95,.62,14),'steel')
    for x in (-13,-4,5,14,22):z=21*np.sqrt(1-(x/29)**2-(3/27)**2);p0,g=at((x,-3,z),0);G.add(*rivet(p0-g*.1,g,.85,.55,14),'steel')
    # leather padding looks out where the neck comes through
    pad=lambda P:si(si(egg(P,-1.5),-egg(P,-3.4),.6),cut(P,1.3),.8);p,q=mesh_of(pad,(6,-36,178),hi,.55);s=Skin(p,q);s.push(fbm(s.p,4,3,3)*.5);G.add(s.p,s.q,'leather')
    if k<0:G.rows=[(p*V3(-1,1,1),q[:,::-1],m,l,d) for p,q,m,l,d in G.rows]
    return G
def harness():
    """Straps, belt, bracer, and the bottles on his back."""
    G=Parts();b=body;x0=lambda P:P[:,0]
    def line(P,a,c):                                      # distance from a line drawn on the front (x,z)
        a,c=np.array(a,F),np.array(c,F);v=c-a;q=P[:,[0,2]]-a;t=np.clip(q@v/(v@v),0,1);return nrm(q-t[:,None]*v)
    S=lambda w,reg:G.add(*belt_shell(b,reg,.85,-.3,(-48,-46,130),(48,34,232),.42),w)
    for k in (1,-1):S('leather',lambda P,k=k:np.maximum(line(P,(k*25,232),(k*5.5,176))-2.6,-(P[:,1]+9.5)));S('leather',lambda P,k=k:np.maximum(line(P,(k*25,232),(k*15,132))-2.6,P[:,1]+6.5))
    for k in (1,-1):S('leather',lambda P,k=k:np.maximum(line(P,(k*4,174),(k*25,134))-2.4,-(P[:,1]+6)))
    S('leather',lambda P:np.maximum(np.abs(P[:,2]-(171+.04*P[:,1]+.10*np.abs(P[:,0])))-2.8,np.abs(P[:,0])-39))
    # buckles and the ring that joins them
    c,n=touch(b,(0,60,176),(0,0,174));R=frame(n);p,q=lathe(rounded([(4.4,.2),(5.9,.2),(5.9,1.6),(4.4,1.6),(4.4,.2)],.35),c-n*.2,n,40);G.add(p,q,'steel');G.add(*lathe(rounded([(4.2,.1),(4.2,.75),(.001,1.1)],.2),c-n*.2,n,36),'iron')
    for a in range(5):t=np.radians(a*72+90);G.add(*rivet(c+R@np.array([np.cos(t)*3.1,np.sin(t)*3.1,.8]),n,.5,.32,10),'steel')
    for k in (1,-1):
        for x,z,rz in ((k*17,200,-k*26),(k*14.5,157,k*30)):
            c,n=touch(b,(x*1.3,60,z),(x*.8,0,z));R=frame(n)@turn(0,0,rz);G.add(*block(c+n*1.1,(3.2,.42,.3),.15,R.astype(F)),'steel');G.add(*block(c+n*1.1+R@V3(0,2.6,0),(3.2,.42,.3),.15,R.astype(F)),'steel')
            for sx in (-1,1):G.add(*block(c+n*1.1+R@V3(sx*2.9,1.3,0),(.42,1.6,.3),.15,R.astype(F)),'steel')
            G.add(*block(c+n*1.35+R@V3(0,1.2,0),(.28,1.7,.2),.1,R.astype(F)),'iron')
            for o in (-6,-9,6.5):s,m=touch(b,np.array(c)+n*20+R@V3(0,o,0),np.array(c)+R@V3(0,o,0));G.add(*rivet(s+m*.8,m,.55,.35,10),'steel')
    # broad belt with pouches
    L=lambda P:np.minimum(legs(P),np.maximum(body(P),150-0*P[:,0]-P[:,2]*0-0) if False else legs(P));w=lambda P:su(ell(P,(0,-16,130),(30,22.6,24)),legs(P),2)
    G.add(*belt_shell(w,lambda P:np.abs(P[:,2]-(134+.05*P[:,1]))-4.1,1.5,-.6,(-38,-46,124),(38,14,146),.42),'leather')
    c,n=touch(w,(0,50,134),(0,0,134));G.add(*block(c+n*1.6,(6.2,1.1,4.6),.5),'brassold');G.add(*block(c+n*2.5,(4.6,.7,3.0),.4),'iron')
    for i,(x,z,h) in enumerate(((-17,131,(4.6,2.6,5.6)),(17.5,131,(4.4,2.4,4.8)),(26,131,(2.2,3.8,5.2)))):
        c,n=touch(w,(x*2.2,46,z),(x*.6,-10,z));R=frame(n);R=np.stack([R[:,0],R[:,2],R[:,1]],1);f=lambda P:box(P,c+n*(h[1]+.6),h,1.1,R.astype(F));p,q=mesh_of(f,c-12,c+12,.36);s=Skin(p,q);s.push(fbm(s.p,4,70+i,3)*.5);G.add(s.p,s.q,'leatherdark');fl=c+n*(h[1]+.9)+R@np.array([0,.3,h[2]*.45]);G.add(*block(fl,(h[0]+.3,h[1]+.35,h[2]*.6),.7,R.astype(F)),'leather');G.add(*rivet(fl+n*(h[1]+.2)-R@np.array([0,0,h[2]*.3]),n,.8,.5,12),'brassold')
    # bracer on the left arm: two plates and their straps
    A,Bb=V3(-68,-12.5,181),V3(-89,-8,164.5);u=(Bb-A)/np.linalg.norm(Bb-A);l=float(np.linalg.norm(Bb-A));al=lambda P:(P-A)@u
    G.add(*belt_shell(b,lambda P:np.maximum.reduce([-(al(P)+1),al(P)-l,(P[:,0]+50)]),1.25,.2,(-104,-32,148),(-54,12,200),.4),'steelplate')
    for o in (0,l*.5,l-1):
        G.add(*belt_shell(b,lambda P:np.maximum(np.abs(al(P)-o)-1.15,P[:,0]+50),1.75,.6,(-104,-32,148),(-54,12,200),.36),'iron')
        for t in range(0,360,45):
            e=np.cross(u,[0,1.,0]);e/=np.linalg.norm(e);f=np.cross(u,e);w0=A+u*o+30*(np.cos(np.radians(t))*e+np.sin(np.radians(t))*f);s,n=touch(b,w0,A+u*o);G.add(*rivet(s+n*1.7,n,.55,.35,10),'steel')
    # a plate over the left knee, buckled behind it
    for lo_,hi_,o,m in ((-9,8,1.5,'steelplate'),):
        G.add(*belt_shell(legs,lambda P:np.maximum(ell(P,(-18,4,62),(10.5,11,11.5)),P[:,0]),o,.3,(-36,-34,44),(-2,18,80),.4),m)
    for z in (55,69):G.add(*belt_shell(legs,lambda P,z=z:np.maximum(np.abs(P[:,2]-z-.12*P[:,1])-1.5,P[:,0]+4),1.1,-.4,(-36,-34,44),(-2,18,82),.4),'leather')
    for x,z in ((-12,69),(-24,69),(-12,56),(-24,56),(-18,72.5)):c,n=touch(lambda P:legs(P)-1.4,(x*1.05,40,z),(x,-12,z));G.add(*rivet(c,n,.8,.5,12),'steel')
    # wrapped right wrist
    A2,B2=V3(70,-12.5,179),V3(90,-7.4,163.5);u2=(B2-A2)/np.linalg.norm(B2-A2);p,q=belt_shell(b,lambda P:np.maximum.reduce([-((P-A2)@u2),(P-A2)@u2-25,50-P[:,0]]),.9,-.2,(54,-32,148),(104,12,200),.36);s=Skin(p,q);t=(s.p-A2)@u2+.8*np.sin(np.arctan2(s.p[:,1]+10,s.p[:,2]-172));s.push(.35*((t/2.6)%1)+fbm(s.p,2,6,3)*.2);G.add(s.p,s.q,'wrap')
    # two bottles in a cradle
    for k in (1,-1):
        c=V3(k*9.4,-47,160);G.add(*lathe(rounded([(.001,-1.5),(4,-1.2),(7.4,1.8),(8.2,6),(8.2,44),(7.2,49),(4.2,52.4),(2.7,53.2),(2.7,56),(.001,56)],.9),c,(k*.03,.10,1),44),'bottle')
        for z in (9,38):G.add(*lathe(rounded([(8.25,-1.7),(8.95,-1.7),(8.95,1.7),(8.25,1.7)],.25),c+V3(k*.03*z,.1*z,z),(k*.03,.10,1),44),'iron')
        t=c+V3(k*1.6,5.6,55);G.add(*lathe(rounded([(.001,0),(2.1,0),(2.1,3.6),(1.3,4.2),(1.3,6),(.001,6)],.2),t,(0,.1,1),20),'brassold');G.add(*lathe(rounded([(.6,0),(3.,.1),(3.,.9),(.6,1.)],.2),t+V3(0,.6,6),(0,.1,1),8),'wheel')
        e=t+V3(k*2.,.2,2.);G.add(*lathe(rounded([(.001,0),(1.25,0),(1.25,2.6),(.001,2.6)],.15),t+V3(k*1.4,.2,2.),(k,0,.1),14),'steel')
        ln=bez([e+V3(k*1.4,0,0),e+V3(k*6,1,2.5),V3(k*22,-32,219),V3(k*20,-14,226),V3(k*14.5,2,222)],44);G.add(*pipe(ln,1.05,12),'rubber')
        w=np.gradient(ln,axis=0)
        for i in range(2,44,3):G.add(*lathe(rounded([(1.0,-.28),(1.32,-.28),(1.32,.28),(1.0,.28)],.08),ln[i],w[i],14),'steel')
    for z in (170,199):G.add(*block((0,-40+.1*(z-170),z),(17,2.2,1.7),.4),'iron')
    G.add(*block((0,-38,184),(4.5,2,20),.5),'steelplate')
    # high collar of hard leather that hides where the neck begins, in overlapping leaves
    import lt_head as H;nk=lambda P:su(body(P),H.solid((P-V3(0,18,227))/V3(1.06,1,1)),4);cz=lambda P:(P-V3(0,-3,211.5))@(V3(0,.45,.893))
    for i,(o,th,h,m) in enumerate(((0,1.5,5.6,'leather'),(1.4,1.4,3.0,'leatherdark'))):
        p,q=belt_shell(nk,lambda P,h=h:np.maximum(np.abs(cz(P)+.5-.16*np.abs(P[:,0])*0)-h,np.abs(P[:,0])-27),1.5+o,.1+o,(-32,-44,186),(32,32,236),.42);s=Skin(p,q);s.push(fbm(s.p,6,40+i,3)*.6);G.add(s.p,s.q,m)
    for a in range(0,360,30):
        d=V3(np.sin(np.radians(a)),np.cos(np.radians(a))*.893,-np.cos(np.radians(a))*.45);s,n=touch(lambda P:nk(P)-2.9,V3(0,-3,211.5)+d*45,V3(0,-3,211.5));G.add(*rivet(s,n,.8,.5,12),'brassold')
    return G
