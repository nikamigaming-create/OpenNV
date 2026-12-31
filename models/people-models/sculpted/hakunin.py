"""Hakunin: an old bald shaman with a face painted as a skull, a net of dried root for a cap, cow horns on it, antlers on his shoulders,
chalk on his hands as on his face,
and a mossy hide that toggles hold together over his bare chest."""
import sys;sys.path.insert(0,__file__.replace('\\','/').rsplit('/',1)[0])
from man import *
from looks import flesh as wet_flesh
from lt_body import touch
HO=V3(0,3,170);place=lambda P,back=False:P-HO if back else P+HO
line=lambda x:-7.0-.080*x*x
EYE=(3.25,6.95,.1);ER=1.24
gum_high=lambda x:1.62*(1-.30*np.clip(np.abs(x)/4.1,0,1)**2)*np.sqrt(1-np.clip(np.abs(x)/4.15,0,1)**5)
def solid(P):
    x,y,z=P.T;B=lambda f,k=None:both(P,f,k)
    d=ell(P,(0,-1.4,3.8),(7.8,9.4,7.5));d=su(d,ell(P,(0,1.2,4.8),(7.2,7.7,5.7)),2.);d=su(d,ell(P,(0,1.4,-2.4),(7.0,6.8,7.2)),2.2)
    d=su(d,ell(P,(0,3.6,-7.8),(5.5,5.2,3.8)),2.2);d=su(d,ell(P,(0,6.3,-10.1),(3.7,2.8,2.3)),2.2);d=su(d,B(lambda q:ell(q,(5.2,.6,-6.6),(1.5,3.2,3.2),turn(0,-10,0))),1.8);d=su(d,B(lambda q:ell(q,(4.0,4.4,-8.9),(1.4,1.9,1.5),turn(0,24,0))),2.4)      # square old jaw, and the cheeks that have sunk to it
    d=su(d,B(lambda q:tube(q,[(2.,8.1,-2.2),(5.2,6.7,-1.9),(7.0,2.4,-1.3),(7.2,-.6,-.6)],[1.1,1.45,1.1,.8],.6)),1.4);d=ss(d,B(lambda q:ell(q,(6.6,4.7,-5.2),(1.95,3.0,2.6))),1.4)
    d=su(d,ell(P,(0,6.7,-6.6),(4.2,2.9,3.0)),1.2);d=ss(d,B(lambda q:ell(q,(3.45,9.9,-.25),(2.6,3.5,2.05),turn(0,-14,0))),.75)
    d=su(d,B(lambda q:tube(q,[(.75,9.25,1.05),(3.2,8.8,2.35),(6.0,5.5,3.0),(7.0,2.2,2.8)],[1.15,1.2,.95,.6],.6)),1.25);d=su(d,tube(P,[(0,7.3,2.),(0,7.9,-.4),(0,8.5,-2.9)],[1.2,1.35,1.75],.6),.9);d=su(d,tube(P,[(0,8.6,2.),(0,9.5,-.4),(0,10.8,-2.9)],[1.,1.05,1.3],.6),.8);d=su(d,B(lambda q:ell(q,(1.35,9.2,-3.4),(1.05,1.35,.95))),.55);d=ss(d,B(lambda q:ell(q,(.82,10.3,-4.3),(.58,1.1,.60),turn(14,0,-14))),.2)
    u=bez([(-3.3,7.2,line(3.3)),(-1.8,8.8,line(1.8)+.4),(0,9.3,line(0)+.34),(1.8,8.8,line(1.8)+.4),(3.3,7.2,line(3.3))],28);l=bez([(-3.3,7.2,line(3.3)),(-1.8,8.7,line(1.8)-.5),(0,9.2,line(0)-.55),(1.8,8.7,line(1.8)-.5),(3.3,7.2,line(3.3))],28)
    d=su(d,tube(P,u,.36,.1),.7);d=su(d,tube(P,l,.44,.1),.7);bare=np.maximum(np.maximum(np.abs(z-line(x))-gum_high(x),np.abs(x)-4.15),-(y-1));d=ss(d,np.maximum(bare,-(d+.30)),.28)      # the lips are drawn back from the gums
    slot=np.maximum(np.maximum(np.abs(z-line(x))-np.clip(.20*(1-(np.abs(x)/2.9)**4),-1,1),np.abs(x)-2.9),-(y-2));d=ss(d,slot*.8,.1);d=ss(d,ell(P,(0,4.6,-7.1),(2.9,3.8,1.7)),.2)
    for k in (1,-1):d=np.where(x*k>=0,lids(d,P,V3(*EYE)*V3(k,1,1),ER,.25,1.42,-.20,drop=-.06),d);d=su(d,ear(P,(7.6*k,-1.1,-.9),k,1.),.35)
    d=su(d,cone(P,(0,-3.2,-6),(0,-6,-20),5.7,6.1),2.4);d=su(d,B(lambda q:tube(q,[(5.6,-2.4,-6.),(3.9,-.3,-12.5),(1.5,-.4,-19)],[1.2,1.05,.95],.3)),.45);return su(d,ell(P,(0,1.7,-14.8),(1.1,1.5,1.5)),1.5)      # cords, and the knot of the throat
def sculpt(step):
    p,q=mesh_of(lambda P:np.maximum(solid(P),-(P[:,2]+18.5)),(-11,-14,-19.5),(11,14,14),step);s=Skin(p,q);s.fleshy=True;log('head',len(p));s.smooth(1,.5);x,y,z=s.p.T;K=s.stroke;D=np.zeros(len(p),F);r=np.random.default_rng(3);s.push(fbm(s.p,4.,3,2)*.16+fbm(s.p,1.6,5,2)*.06)
    for k in (1,-1):
        D+=K([(k*1.9,-3.5),(k*3.1,-5.2),(k*4.7,-7.4),(k*4.6,-9.6)],.25,.42,.6);D+=K([(k*5.2,-3.6),(k*6.1,-6.2),(k*5.7,-9.2)],.22,.34,.5);D+=K([(k*5.,-14.),(k*2.4,-15.3),(0,-15.6)],.22,.26,.5);D+=K([(k*4.6,-16.4),(k*2.2,-17.),(0,-17.1)],.16,.14,.5);D+=K([(k*1.5,-1.4),(k*3.2,-1.9),(k*5.1,-1.2)],.13,.12,.4);D+=K([(k*1.8,-2.),(k*3.4,-2.7),(k*5.2,-2.1)],.12,.09)
        D+=K([(k*.55,3.9),(k*.75,2.3)],.17,.42);D+=K([(k*1.7,3.4),(k*1.5,2.6)],.13,.24);D+=K([(k*1.6,1.05),(k*3.4,1.7),(k*5.5,2.2)],.12,.20)
        for i in range(5):D+=K([(k*(4.9+.1*i),.6-.35*i),(k*6.,.75-.6*i),(k*6.8,.95-.95*i)],.08,.10)
    for i,h in enumerate((4.2,5.3,6.4,7.4)):D+=K([(-5+.3*i,h-.5),(-2.2,h+.12),(.4,h-.1),(2.6,h+.15),(5-.4*i,h-.6)],.15,.22-.03*i)
    for i in range(11):D+=K([(-2.8+i*.56,-5.25-.05*(i-5)**2*.31),(-3.1+i*.62,-4.45)],.08,.12)+K([(-2.8+i*.56,-8.8-.05*(i-5)**2*.31),(-3.0+i*.60,-9.7)],.08,.11)
    for _ in range(30):cx=r.uniform(-4.6,4.6);cz=r.uniform(-9.8,-3.2);D+=K([(cx-.12,cz-.6),(cx+.12,cz+.6)],.07,.045)
    c1,c2,_=cells(s.p,.32,9);D-=.018*np.exp(-((c2-c1)/.05)**2);D+=fbm(s.p,.5,31,3)*.022;s.push(D*1.55);s.m['cup']=s.cup(7);l=line(x);wob=fbm(s.p,1.3,61,3)*.35
    # the paint, laid on with a finger: sockets, the hollow of the nose, and teeth over the lips, each of its own size
    X=np.abs(x);zs=z+.45-.24*(X-3.3);so=np.sqrt(((X-3.35)/2.95)**2+(zs/np.where(zs>0,2.45,3.15))**2);s.m['socket']=(1-smooth01(so+wob*.55,.50,1.22))*(y>3)
    hollow=np.minimum(np.sqrt(((X-.72)/.92)**2+((z+3.75)/1.45)**2),np.sqrt((x/.85)**2+((z+2.75)/1.35)**2));s.m['nosepaint']=(1-smooth01(hollow+wob*.35,.72,1.12))*(y>6.6)
    low=gum_high(x)-np.abs(z-l);s.m['jawpaint']=smooth01(low+wob*.25,-.22,.16)*(X<4.2)*(y>1.5);rim=np.exp(-((low+.30)/.24)**2)*smooth01(4.6-X,0,.6)*(y>2);s.push(.13*rim*(1+.8*noise(s.p,.6,66))+s.m['jawpaint']*(ridged(s.p*V3(1.6,1.6,.5),.6,67,3)-.6)*.10);s.m['cup']=s.cup(6)
    s.m['red']=np.clip(.35*np.exp(-(((X-4.8)/1.8)**2+((z+3)/2)**2))*(y>2)+.4*(X>7.2)*(z<4),0,1);s.m['beard']=np.zeros(len(p));s.m['chalk']=np.ones(len(p));s.m['lip']=.3*np.exp(-((np.abs(z-l)-.42)/.3)**2)*smooth01(3.3-X,0,.6)*(y>5);s.m['raw']=.7*np.exp(-((nrm(np.stack([X,y,z],1)-V3(*EYE))-ER-.12)/.12)**2)*(np.abs(z)<.6)*(y>6);return s
def crackle(s,size,wide,at):return s.ramp(s.cell(size,'DISTANCE_TO_EDGE',at=at),0.,wide,1.,0.)
def wavy(s,size,far):
    """The place itself, led astray by ``far`` centimetres, so that no crack runs straight."""
    n=s.new('TexNoise');s.lk(s.co,n.inputs['Vector']);n.inputs['Scale'].default_value=100/size;n.inputs['Detail'].default_value=4
    a=s.new('VectorMath',operation='SUBTRACT');s.lk(n.outputs['Color'],a.inputs[0]);a.inputs[1].default_value=(.5,.5,.5);b=s.new('VectorMath',operation='SCALE');s.lk(a.outputs[0],b.inputs[0]);b.inputs['Scale'].default_value=far*.01
    c=s.new('VectorMath',operation='ADD');s.lk(s.co,c.inputs[0]);s.lk(b.outputs[0],c.inputs[1]);return c.outputs[0]
def painted(name):
    """Bone-coloured clay that has dried, cracked and flaked on him, with the dirt of many days in it."""
    def paint(s,c,ro,n):
        at=wavy(s,.9,.9);where=s.ramp(s.noise(2.6,4,.6),.40,.60);clay=s.mul(s.attr('chalk'),s.ramp(s.noise(1.7,9,.74,warp=.5),.425,.465));cr=s.math('MAXIMUM',s.mul(crackle(s,1.15,.024,at),where),s.mul(crackle(s,.40,.040,at),s.mul(where,.55)));cr=s.mul(cr,clay)
        c=s.mix(s.mul(s.attr('chalk'),.40),c,(.31,.225,.135));c=s.mix(s.mul(clay,.90),c,s.mix(s.ramp(s.noise(3.4,5,.6),.36,.64),(.47,.405,.275),(.66,.60,.455)))
        c=s.mix(s.mul(s.attr('chalk'),s.ramp(s.noise(1.,8,.76),.50,.74,0,.62)),c,(.20,.135,.075));c=s.mix(s.mul(s.attr('chalk'),s.ramp(s.noise(.8,5,.65,at=s.scaled((1.9,1.9,.22))),.54,.72,0,.42)),c,(.17,.10,.055))
        fray=s.add(s.mul(s.math('SUBTRACT',s.noise(.28,6,.75),.5),.75),s.mul(s.math('SUBTRACT',s.noise(1.2,5,.7),.5),.55))
        jaw=s.ramp(s.add(s.attr('jawpaint'),s.mul(fray,.55)),.30,.62);c=s.mix(s.mul(jaw,.94),c,s.mix(s.noise(.6,5,.7),(.105,.026,.013),(.022,.010,.007)))
        tooth=s.ramp(s.add(s.attr('toothpaint'),s.mul(fray,.30)),.35,.60);c=s.mix(tooth,c,s.mix(s.ramp(s.add(s.attr('troot'),s.mul(fray,.8)),.30,1.),(.66,.585,.42),(.29,.175,.075)));c=s.mix(s.mul(tooth,s.ramp(s.noise(.30,5,.7,at=s.scaled((2.2,2.2,.3))),.55,.70,0,.60)),c,(.13,.065,.03))
        sock=s.add(s.attr('socket'),s.mul(fray,.42));c=s.mix(s.ramp(sock,.06,.52,0,.96),c,s.mix(s.ramp(sock,.32,.86),s.mix(s.noise(.5,5,.7),(.150,.046,.022),(.085,.024,.013)),(.017,.0085,.0065)))
        hol=s.add(s.attr('nosepaint'),s.mul(fray,.5));c=s.mix(s.mul(s.ramp(hol,.12,.70,0,.94),s.ramp(s.noise(.55,7,.76),.36,.46,.45,1.)),c,s.mix(s.ramp(hol,.35,1.05),(.125,.045,.023),(.020,.011,.008)))
        c=s.mix(s.mul(cr,.80),c,(.060,.034,.020));c=s.mix(s.mul(s.attr('chalk'),s.ramp(s.attr('cup'),.10,.85,0,.72)),c,(.075,.042,.024));c=s.mix(s.mul(s.attr('chalk'),s.ramp(s.ao(1.2),.1,.75,.65,0)),c,(.045,.024,.015))
        n=s.bump(s.cell(.115),.007,n);n=s.bump(s.noise(.24,6,.76),.020,n);n=s.bump(clay,.022,n);n=s.bump(cr,-.040,n);return c,s.mix(s.attr('chalk'),ro,s.mix(clay,.60,.86)),0.,n
    return human_skin(name,pale=(.255,.165,.100),deep=(.155,.092,.054),red=(.32,.09,.05),rough=.58,sheen=.08,spots=.7,paint=paint)
def tine(line_,r0,r1,knob=0.):
    ln=bez(line_,30);k=len(ln);t=np.linspace(0,1,k);r=r0+(r1-r0)*t+knob*np.exp(-((t-.93)/.09)**2);return ln,r
def bone_tube(G,ln,r,mat,step,rough=.12,seed=1,**m):
    lo,hi=ln.min(0)-r.max()*1.6-.3,ln.max(0)+r.max()*1.6+.3;p,q=mesh_of(lambda P:tube(P,ln,r,.05),lo,hi,step);s=Skin(p,q);s.push(fbm(s.p,max(.6,r.max()*1.1),seed,4)*rough);i=np.array([np.argmin(((ln-a)**2).sum(1)) for a in s.p[::1]]) if len(s.p)<60000 else np.zeros(len(s.p),int);G.add(s.p,s.q,mat,root=1-i/len(ln),who=.0*s.p[:,0]+(seed*.37)%1)
def crown(Q):
    """In the head's centimetres: the cage of root, and the horns that grow out of it at the temples."""
    G=Parts();r=np.random.default_rng(21);on=lambda a,e,o=.20:(lambda c:c[0]+c[1]*o)(touch(solid,V3(np.sin(np.radians(a))*np.cos(np.radians(e)),np.cos(np.radians(a))*np.cos(np.radians(e)),np.sin(np.radians(e)))*22+V3(0,-1,3),V3(0,-1,3)))
    lines=[([(0,14),(0,30),(-6,48),(0,66)],.52),([(0,30),(24,34),(44,30),(66,24),(88,14)],.40),([(0,30),(-22,36),(-46,30),(-68,24),(-90,14)],.40),([(-6,48),(24,52),(58,50),(92,44)],.38),([(-6,48),(-34,54),(-64,48),(-94,44)],.38),([(24,34),(28,46),(20,60),(8,76)],.33),([(-22,36),(-28,50),(-20,64),(-8,76)],.33),([(44,30),(56,40),(58,50)],.28),([(-46,30),(-54,40),(-64,48)],.28),
      ([(88,14),(84,-4),(74,-24),(66,-46)],.33),([(-90,14),(-84,-4),(-76,-24),(-66,-44)],.33),([(74,-24),(58,-20),(47,-23)],.24),([(-76,-24),(-60,-18),(-48,-22)],.24),([(92,44),(130,46),(180,44),(230,46),(266,44)],.36),([(88,14),(130,20),(180,16),(230,20),(270,14)],.36),([(150,18),(160,34),(150,46)],.28),([(205,18),(200,32),(212,46)],.28),([(12,31),(15,22),(9,15)],.22),([(-10,31),(-16,24),(-12,17)],.2),
      ([(0,14),(16,18),(34,17),(54,20),(72,22)],.30),([(0,14),(-18,20),(-36,15),(-56,21),(-70,24)],.30),([(34,17),(37,25),(44,30)],.25),([(-36,15),(-34,26),(-30,35)],.25),([(54,20),(62,12),(70,4)],.24),([(-56,21),(-60,11),(-66,3)],.24),([(20,60),(60,66),(120,60)],.30),([(-20,64),(-64,66),(-120,62)],.30),([(28,46),(44,53),(60,66)],.26),([(-28,50),(-46,57),(-64,66)],.26)]
    pts=[]
    for l,rad in lines:ln=bez([on(a,e) for a,e in bez([(a,e,0) for a,e in l],10)[:,:2]],26);k=len(ln);pts.append((ln,(np.linspace(1,.42,k) if l[-1] in((47,-23),(-48,-22),(9,15),(-12,17),(70,4),(-66,3)) else 1)*np.maximum(.17*1.,1.16*rad*(.86+.28*np.abs(np.sin(np.arange(k)*.55+rad*30)))*(1+.06*r.normal(0,1,k)))))
    drip=[tine([on(66,-46),on(62,-54),on(54,-61)],.30,.09),tine([on(-66,-44),on(-63,-50),on(-57,-56)],.28,.09)]
    for a,e,l in ((82,-8,(V3(.7,.6,-3.2),V3(.5,1.0,-7.),V3(.1,1.1,-10.6))),(94,10,(V3(.8,.2,-4.),V3(.7,.5,-8.2))),(-82,-6,(V3(-.7,.7,-2.8),V3(-.4,1.1,-6.2),V3(-.5,1.0,-8.4))),(-96,12,(V3(-.8,.1,-5.),V3(-.6,.5,-10.),V3(-.9,.6,-12.2)))):drip.append(tine([on(a,e)]+[on(a,e)+v for v in l],.27,.07))      # strands that hang free beside the cheeks
    shield=[on(0,14,0),on(0,6,.02)]
    horns=[]
    for k in (1,-1):                                                                                 # out at the temples, up, and down again
        b,n=touch(solid,V3(np.sin(np.radians(80*k)),np.cos(np.radians(80)),.80)*22+V3(0,-1,3),V3(0,-1,3));ln=bez([b-n*1.8,b+V3(2.6*k,.2,1.0),b+V3(6.4*k,.7,1.3),b+V3(10.2*k,1.5,-1.2),b+V3(12.2*k,2.3,-5.4),b+V3(12.1*k,3.0,-9.4)],44);t=np.linspace(0,1,len(ln));horns.append((k,ln,2.35*(1-t)**.66+.14+.07*np.sin(t*70)*(1-t)**2))
    def round_(ln,rr,o,far,wild=.12):R=frame(ln[o+1]-ln[o-1]);return [ln[o]+R@V3(np.cos(a)*(rr[o]+far),np.sin(a)*(rr[o]+far),wild*np.sin(3*a)) for a in np.linspace(0,2*np.pi,40)]
    for k,ln,rr in horns:
        for o,far,rad in ((6,.10,.42),(8,.06,.30)):pts.append((np.array(round_(ln,rr,o,far,.5)),rad*(1+.2*np.sin(np.arange(40)*.8))))
    def net(P):
        d=np.full(len(P),9.,F)
        for ln,rr in pts+[(a,b) for a,b in drip]:d=su(d,tube(P,ln,rr,.05),.55)
        return su(d,su(ell(P,shield[0]+V3(0,.1,0),(.95,.46,1.3)),ell(P,shield[1],(.46,.36,1.4)),.5),.45)
    p,q=mesh_of(net,(-12,-13,-17),(12,14,14),.072*Q);s=Skin(p,q);log('net',len(p));s.push(fbm(s.p,.8,3,4)*.06);w=s.p+np.stack([noise(s.p,.9,k)*.35 for k in (1,2,3)],1)
    s.push((ridged(w,.55,33,3)-.6)*.055+(ridged(w,.24,35,2)-.6)*.030);a1,_,who=cells(s.p,.75,37);G.add(s.p,s.q,'vine',cup=s.cup(5),lichen=((who>.80)*smooth01(.34-a1,0,.25)).astype(F))         # dead vines gone hard as bone
    for k,ln,rr in horns:
        n=len(ln)
        lo,hi=ln.min(0)-3.4,ln.max(0)+3.4;p,q=mesh_of(lambda P:tube(P,ln,rr,.05),lo,hi,.13*Q);s=Skin(p,q);i=np.concatenate([np.argmin(((s.p[j:j+4000,None]-ln[None])**2).sum(2),1) for j in range(0,len(s.p),4000)])/n;s.push(fbm(s.p*V3(.5,1,1),1.2,30+k,4)*.17+(ridged(s.p*V3(.35,1,.7),.7,31,3)-.6)*.10+.10*np.sin(i*95+fbm(s.p,2,5,2)*2)*(1-smooth01(i,.15,.5)));G.add(s.p,s.q,'horn',root=i.astype(F),who=0*s.p[:,0])
        for o in (12,14):G.add(*pipe(round_(ln,rr,o,.16),.17,6,caps=False),'thong')                  # sinew
    return G
# ---- body
def body(P):
    B=lambda f,k=None:both(P,f,k);d=ell(P,(0,0,131),(16.5,11,18));d=su(d,ell(P,(0,1.5,110),(15,10.4,14)),6);d=su(d,B(lambda q:cone(q,(3,-2,150),(20,-4.5,147),4.6,4.8)),4);d=su(d,B(lambda q:ell(q,(7.6,6.6,137),(7.2,4.4,5.6),turn(0,0,-10))),2.4);d=su(d,cone(P,(0,-2.8,148),(0,-2.4,160),6.7,4.6),3);d=su(d,B(lambda q:tube(q,[(1.6,5.6,148),(9,5.4,149.8),(18.5,-1.6,150)],[1.,.8,1.1],.5)),1.3)
    def arm(q):e=su(ell(q,(20.4,-4,146),(6,6,6)),cone(q,(20,-4,146),(42,-5,134),4.9,3.8),2.6);e=su(e,cone(q,(42,-5,134),(62,-1,122.6),3.8,2.4),1.8);return su(e,ell(q,(48.5,-4,131),(6,3.4,3.7),turn(0,30,0)),1.6)
    return su(d,B(arm),2.6)
NONE=('raw','lip','red','beard','socket','nosepaint','toothpaint','jawpaint','troot')
def body_skin(step):
    f=lambda P:np.maximum(np.maximum(np.maximum(body(P),np.where(np.abs(P[:,0])<17,P[:,2]-156.5,-9)),np.abs(P[:,0])-61.8),98-P[:,2]);p,q=mesh_of(f,(-63,-18,97),(63,15,158),step);s=Skin(p,q);x,y,z=s.p.T;log('body',len(p));K=s.stroke;D=fbm(s.p,6,4,3)*.2
    for k in (1,-1):
        D+=K([(k*2,133.6),(k*8,131.6),(k*14,135.5)],.8,.6,.4)
        for i in range(5):D+=K([(k*4,130-4.4*i),(k*10,129.4-4.6*i),(k*15,126-4.8*i)],.8,-.36,.4)
        for l in ([(24,2,146),(33,0,141),(42,-1,135),(52,1,128),(61,1,123)],):v=np.array(l,F)*V3(k,1,1);v=np.array([s.p[np.argmin(((s.p-a)**2).sum(1))] for a in v]);D+=K(v,.25,-.2,.2,laid=True)
    for h in (121,116,111.5,107):D+=K([(-9,h+.6),(0,h),(9,h+.6)],.5,.3,.4)
    a1,a2,_=cells(s.p*V3(1,1,.7),.9,9);D-=.05*np.exp(-((a2-a1)/.13)**2);D+=fbm(s.p,1.,31,3)*.05;s.push(D);s.m['cup']=s.cup(6);s.m.update({k:0*x for k in NONE});w=4*fbm(s.p,5,81,3);s.m['chalk']=np.clip(.12+.88*smooth01(z+w,126,146)*(1-smooth01(np.abs(x),18,30))+.88*smooth01(np.abs(x)+w,36,50),0,1)
    ring=np.minimum(np.abs(nrm((s.p-V3(0,11,138))*V3(1,0,1))-3.1),np.abs(nrm((s.p-V3(0,11,138))*V3(1,0,1))-.9));ray=np.min([np.abs((s.p[:,0]*np.cos(a)+(s.p[:,2]-138)*np.sin(a)))+99*(np.abs(-s.p[:,0]*np.sin(a)+(s.p[:,2]-138)*np.cos(a))>6.2)+99*(np.abs(-s.p[:,0]*np.sin(a)+(s.p[:,2]-138)*np.cos(a))<3.7) for a in np.radians((0,45,90,135))],0);s.m['jawpaint']=(smooth01(.45-np.minimum(ring,ray)+fbm(s.p,1.,71,3)*.2,0,.2)*(y>3)).astype(F);return s
def hide(step):
    """A pelt with a mossy nap, worn over the shoulders; open down the front, sleeves to the elbow, eaten by moth."""
    def f(P):
        x,y,z=P.T;d=body(P);d=su(d,ell(P,(0,0,104),(19,14,24)),7);d=su(d,ell(P,(0,.6,133),(15.4,11.6,17)),6);t=fbm(P,4.,5,3)*1.7+ridged(P*V3(1,1,.5),2.,8,2)*.8;o=2.1+.35*fbm(P,6,3,2);k=np.maximum(d-o,-(d-o+.8));front=np.where(y>0,3.+.085*np.maximum(150-z,0)+.0011*np.maximum(150-z,0)**2-np.abs(x)+t*.35,-9.);neck=-(ell(P,(0,1.5,158),(12.5,12.8,10.5))+t*.7);hem=78+t*4.6-6*np.sin(np.abs(x)*.3)-z;sl=np.abs(x)-44-t*3.4
        k=np.maximum.reduce([k,front,neck,np.where(np.abs(x)<26,hem,-9),sl])
        for c,r in (((15.5,8,140),2.3),((-20,6,146),2.1),((-13,12,112),2.9),((9,-13,130),3.),((-30,-8,142),2.2),((17,-6,100),3.4)):k=np.maximum(k,-(ell(P,c,(r,7,r*1.35))+t*.35))
        return k
    p,q=mesh_of(f,(-50,-24,72),(50,23,162),step);s=Skin(p,q);x,y,z=s.p.T;log('hide',len(p));r=smooth01(ridged(np.stack([x*.8,y*.7,z*.28],1)+noise(s.p,8,3)[:,None]*2.5,6.,6,2),.55,1.);nap=ridged(s.p*V3(1.5,1.5,.6)+noise(s.p,3,9)[:,None],1.5,12,3);tuft=ridged(np.stack([x*1.6,y*1.6,z*.42],1)+noise(s.p,2.4,19)[:,None]*1.6,2.1,14,3);s.push(r*.8*(1-smooth01(z,140,155))+fbm(s.p,5,2,3)*.4+(nap-.6)*.34+(tuft-.6)*.95);s.m['cup']=s.cup(6);return s
def kilt(step):
    """Hides hung from a cord, down to the shins, slit where the legs go."""
    def f(P):
        x,y,z=P.T;t=fbm(P,4.,15,3)*1.7+ridged(P*V3(1,1,.4),2.,8,2)*.8;w=1+.0045*(104-z);d=(nrm(np.stack([x/(16.6*w),(y-.5)/(12.4*w)],1))-1)*13;fold=1.1*np.sin(np.arctan2(x,y)*11+2*noise(P,14,4))*smooth01(-z,-100,-62);d=d-fold;k=np.maximum(d,-(d+.9));sl=np.where(z<78,.35+.045*(78-z)-np.abs(np.abs(x)-9.5+.3*t),-9.)*(y>0)-9*(y<=0);return np.maximum.reduce([k,z-104.5,30+t*3-z,sl])
    p,q=mesh_of(f,(-27,-22,22),(27,22,106),step);s=Skin(p,q);log('kilt',len(p));s.push(fbm(s.p,5,2,3)*.4+(ridged(s.p*V3(1.4,1.4,.6),1.6,12,3)-.6)*.24);s.m['cup']=s.cup(6);return s
def leg(step,k):
    def f(P):
        d=su(cone(P,(10,0,90),(10,2,52),6.6,5.2),cone(P,(10,2,52),(10,-2.6,10),4.9,3.),3);d=su(d,ell(P,(10,-1.8,38),(4.6,5.,10)),3);d=su(d,ell(P,(10,3.4,52),(4.4,3.6,4.6)),2);d=su(d,ell(P,(10.2,-4.4,4.4),(3.3,4.6,4.2)),2.4);d=su(d,ell(P,(11,6,3.6),(4.2,9.4,2.9)),2.4)
        for i,(x,y,r) in enumerate(((8.2,16.6,1.55),(10.6,17.2,1.1),(12.6,16.4,1.02),(14.2,15.,.95),(15.5,13.2,.88))):d=su(d,cone(P,(x*.96+.4,11.,2.6),(x,y,1.75),r*1.05,r*.95),.7)
        return np.maximum(np.maximum(d,P[:,2]-78),.9-P[:,2])
    p,q=mesh_of(f,(0,-13,0),(21,21,90),step);s=Skin(p*V3(k,1,1),q[:,::k]);x,y,z=s.p.T;s.push(fbm(s.p,3,4,3)*.12+fbm(s.p,.8,3,3)*.04);s.m['cup']=s.cup(5);s.m.update({n:0*x for n in NONE});s.m['chalk']=.10+0*x;return s
def trim(Q):
    """Toggles on their ladder, the leather yokes, the antlers, cord, sandals."""
    G=Parts();skinof=lambda P:body(P)-2.6
    for k in (1,-1):
        yk=lambda P,k=k:(lambda d:np.maximum(np.maximum(d-3.7,-(d-2.5)),ell(P,V3(16.5*k,-2,152),(8.6,9.6,9.5))+fbm(P,2.,8,3)*.7))(body(P));p,q=mesh_of(yk,(min(5*k,27*k),-14,138),(max(5*k,27*k),12,163),.24*Q);s=Skin(p,q);s.push(fbm(s.p,2.4,4,3)*.35);G.add(s.p,s.q,'yoke')
        c,n=touch(lambda P:body(P)-3.2,(16*k,-3,190),(16*k,-3,148));R=[([(0,0,-1.),(2.6,-.4,2.),(6.2,-1.,3.6),(10.,-1.4,3.4)],1.30,.50,.10),([(3.6,-.6,2.6),(4.6,-1.,6.4),(6.2,-1.2,10.6)],.98,.38,.10),([(6.6,-1.,3.6),(9.,-1.8,6.4),(12.6,-2.2,8.)],.84,.34,.08),([(9.,-1.3,3.5),(13.,-1.4,1.8),(16.4,-1.2,-.6)],.90,.36,.10),([(4.2,-.9,5.2),(2.4,-1.4,7.4),(1.8,-1.4,9.4)],.70,.28,.06)]
        ant=[tine([c+V3(k*a,b,h) for a,b,h in l],r0,r1,kn) for l,r0,r1,kn in R];f=lambda P:__import__('functools').reduce(lambda u,v:su(u,v,.8),[tube(P,ln,rr,.1) for ln,rr in ant]+[ell(P,c+V3(0,0,-.3),(2.3,2.3,1.2))]);A=np.concatenate([a for a,_ in ant]);p,q=mesh_of(f,A.min(0)-3,A.max(0)+3,.15*Q);s=Skin(p,q);s.push(fbm(s.p,1.3,14,4)*.20+(ridged(s.p*V3(.6,1,.6),.8,3,3)-.6)*.17);s.push((ridged(s.p,.36,5,2)-.6)*.07);a1,_,who=cells(s.p,1.1,39);G.add(s.p,s.q,'antler',cup=s.cup(5),lichen=((who>.80)*smooth01(.42-a1,0,.25)).astype(F))
        for o in (-.6,.1,.8):G.add(*pipe([c+V3(np.cos(t)*2.5,np.sin(t)*2.5,o+.25*np.sin(2*t+o)) for t in np.linspace(0,2*np.pi,30)],.24,6,caps=False),'thong')
    g=lambda P:body(P)-2.5
    for i,h in enumerate((146,140.5,135,129.5,124,118.5)):                                          # bone toggles down his right side, each with its loop
        x=6.4+.085*(150-h)+.0011*(150-h)**2;a,n=touch(g,(x,40,h),(x,0,h));b,m=touch(g,(x+4.4,40,h),(x+4.4,0,h));G.add(*pipe(bez([a+n*.5,(a+b)/2+n*1.1,b+m*.5],12),.30,7),'thong');G.add(*pipe(bez([a+n*.5+V3(0,0,-.9),(a+b)/2+n*1.0+V3(0,0,-.9),b+m*.5+V3(0,0,-.9)],12),.26,7),'thong')
        ln=[a+n*.75+V3(0,0,-2.4),a+n*1.0+V3(0,0,-.4),a+n*.75+V3(0,0,1.7)];p,q=pipe(bez(ln,14),np.array([.32]+[.55]*(len(bez(ln,14))-2)+[.32]),9);s=Skin(p,q);G.add(p,q,'toggle',root=.4+0*p[:,0],who=0*p[:,0]+(i*.31)%1)
    t=np.linspace(0,2*np.pi,70)
    for o in (0,1.1):G.add(*pipe([touch(lambda P:(nrm(np.stack([P[:,0]/16.6,(P[:,1]-.5)/12.4],1))-1)*13-.6,(np.sin(a)*40,np.cos(a)*40,103+o),(0,0,103+o))[0] for a in t],.62,8,caps=False),'thong')
    r=np.random.default_rng(8)
    for i in range(3):                                                                               # a string of teeth
        pass
    ln=[]
    for a in np.linspace(-1,1,40):h=133+15.5*abs(a)**1.7;c,n=touch(body,(a*13.5,40,h),(a*10,-2,h));ln.append(c+n*.3)
    G.add(*pipe(ln,.12,6),'thong')
    for i in range(5,35,3):
        c=ln[i];d=V3(r.uniform(-.15,.15),.25,-1);l=r.uniform(1.8,3.);p,q=pipe(bez([c,c+d*l*.5,c+d*l+V3(0,.35,0)],8),np.linspace(.42,.06,len(bez([c,c,c],8))),8);G.add(p,q,'toggle',root=np.clip((c[2]-p[:,2])/l,0,1),who=0*p[:,0]+(i*.13)%1)
    for k in (1,-1):
        f=lambda P:np.maximum(su(nrm((P-V3(11.4,8.4,0))*V3(1/5.6,1/10.6,0))*5.6-5.6,nrm((P-V3(10.2,-5.2,0))*V3(1/4.2,1/5.2,0))*4.2-4.2,2.),np.maximum(-P[:,2],P[:,2]-1.1));p,q=mesh_of(f,(4,-13,-1),(19,21,3),.2*Q);G.add(p*V3(k,1,1),q[:,::k],'yoke')
        for l in ([(6.6,8,1.),(8.6,9.4,6.),(12.,8.6,6.),(16.,6.,1.)],[(6.6,2,1.),(8.,4,8.2),(12.,3.6,8.2),(14.8,0,1.)]):G.add(*pipe(bez([V3(*a)*V3(k,1,1) for a in l],16),.42,7),'thong')
        G.add(*pipe([V3((10+np.cos(a)*3.9)*k,-2.6+np.sin(a)*4.,11.5) for a in np.linspace(0,2*np.pi,30)],.4,7,caps=False),'thong')
    return G
def wrap(G,Q):
    """Strips of hide wound round the foot of the neck, and on them a string of bones."""
    neck=lambda P:np.minimum(body(P),solid(P-HO));r=np.random.default_rng(12);a=np.linspace(0,2*np.pi,64)
    def ring(h,out,dip):
        line_=[]
        for t in a:                                                                                  # round the neck, and up over the muscle beside it rather than out along the shoulder
            z=h-dip*np.cos(t);c,n=touch(neck,(np.sin(t)*24,-3+np.cos(t)*24,z),(0,-3,z));c=c+n*out;far=np.hypot(c[0],c[1]+3);most=8.6+.35*(156-h)
            if far>most:c=np.array([c[0]*most/far,-3+(c[1]+3)*most/far,z+.9*np.sin(t)**2])
            line_.append(c)
        return line_
    for i,(h,rad,out,dip) in enumerate(((152.0,1.10,.45,1.0),(153.9,1.0,.40,.6),(155.7,.90,.30,.5),(157.1,.62,.20,.6))):
        ln=np.array(ring(h,out,dip));lo,hi=ln.min(0)-2,ln.max(0)+2;p,q=mesh_of(lambda P:tube(P,ln,rad*(.86+.2*np.sin(np.arange(64)*.9+i)**2),.1),lo,hi,.16*Q);s=Skin(p,q);t=np.arctan2(s.p[:,0],s.p[:,1]+3);s.push(.10*np.sin(t*46+s.p[:,2]*5+i)+fbm(s.p,1.6,70+i,4)*.32+(ridged(s.p,.8,75,3)-.6)*.18);G.add(s.p,s.q,'wrap')
    ln=ring(152.9,1.55,1.4)
    for i in list(range(0,14))+list(range(50,63)):
        c=ln[i];d=ln[(i+1)%63]-c;d/=np.linalg.norm(d);l=r.uniform(.34,.56);p,q=mesh_of(lambda P:nrm((P-c)@frame(d)/V3(l,l,.46))*.4-.4,c-1.2,c+1.2,.09*Q);s=Skin(p,q);s.push(fbm(s.p,.5,i,3)*.09);G.add(s.p,s.q,'toggle',root=r.uniform(.1,.7)+0*s.p[:,0],who=0*s.p[:,0]+r.random())
    G.add(*pipe(ln,.13,6,caps=False),'thong')
_teeth={}
def fangs(up):
    """One row of worn teeth, planted in the gum: points, faces, masks, and for each tooth its root and its edge."""
    if up in _teeth:return _teeth[up]
    r=np.random.default_rng(50+up);xs=np.linspace(-4.7,4.7,110);on=[touch(solid,(x*2.2,40,line(x*.86)+up*.75),(x*.62,0,line(x*.86)+up*.75)) for x in xs];at=np.array([c for c,_ in on]);far=np.r_[0,np.cumsum(nrm(np.diff(at,axis=0)))];ps,qs,root,who,axes,n=[],[],[],[],[],0;go=.15;i=0
    while True:
        side=min(1,abs(np.interp(go,far,at[:,0]))/3.95);w=(.45 if up>0 else .38)*r.uniform(.74,1.16)*(1-.20*side);mid=go+w
        if mid+w>far[-1]:break
        go=mid+w+r.uniform(-.17,.02);i+=1
        if (up,i) in((1,11),):continue                                                       # gone
        j=np.argmin(np.abs(far-mid));nn=on[j][1];h=(1.62 if up>0 else 1.36)*r.uniform(.82,1.10)*(1-.42*side**2)*(.60 if (up,i) in((-1,8),(1,3)) else 1);z=V3(0,0,1);z=z-nn*(z@nn);z/=np.linalg.norm(z);x=np.cross(nn,z);T=np.stack([x,nn,z],1)@turn(r.uniform(-7,7),r.uniform(-11,11),r.uniform(-17,17))
        c=V3(*[np.interp(mid,far,at[:,m]) for m in (0,1,2)]);c[2]=line(c[0])+up*(.13+h/2);c=touch(solid,c+nn*8,c-nn*3)[0]+nn*(.12+(.10 if i%2 else -.05)+r.uniform(-.04,.04));worn=r.uniform(-.16,.16)
        def f(P):
            q=(P-c)@T;k=np.clip(q[:,2]*up/h+.5,0,1);wide=w*(1.-.36*k**1.4);thick=.36*(1.05-.22*k);tall=q[:,2]+worn*q[:,0]*(1-k)
            return (((np.abs(q[:,0])/wide)**2.7+(np.abs(q[:,1])/thick)**2.4+(np.abs(tall)/(h*.52))**6)**(1/2.8)-1)*.34
        p,q=mesh_of(f,c-1.6,c+1.6,.045);s=Skin(p,q);v=(p-c)@T;k=np.clip(v[:,2]*up/h+.5,0,1);s.push(fbm(p,.55,i+9,3)*.045+(ridged(v*V3(1,1,.18),.22,i+30,2)-.6)*.030-.05*(cells(p,.5,i)[2]>.8)*(k<.35));ps.append(s.p);qs.append(q+n);n+=len(p);root.append(np.clip(k*1.15+.12*(ridged(v*V3(1,1,.3),.4,i+60,2)-.3),0,1.2));who.append(np.full(len(p),r.random()));axes.append((c+T[:,2]*up*h*.45,c-T[:,2]*up*h*.45))
    s=Skin(np.concatenate(ps),np.concatenate(qs));_teeth[up]=(s.p,s.q,dict(root=np.concatenate(root).astype(F),who=np.concatenate(who).astype(F)),axes);log('teeth',len(axes),len(s.p));return _teeth[up]
def planted(face,axes):
    """Every tooth goes, whole and unbent, where the gum at its root goes."""
    def forms(P):
        i=np.argmin(np.stack([cone(P,a,b,.01,.01) for a,b in axes]),0);R=np.array([a for a,_ in axes],F);return {k:P+(v-R)[i] for k,v in face.shapes(R).items()}
    return forms
def mats():
    def moss(name,a,b,tip):
        s=Mat(name);n=s.noise(.9,6,.72);f=s.noise(.12,3,.7);e=s.ramp(s.edge(.12),.02,.2);c=s.mix(s.ramp(n,.36,.62),a,b);c=s.mix(s.mul(s.ramp(f,.45,.7),.6),c,tip);c=s.mix(s.mul(e,.5),c,tip);c=s.mix(s.ramp(s.attr('cup'),.05,.8,0,.80),c,tuple(v*.22 for v in a));c=s.mix(s.mul(s.attr('lichen'),s.ramp(s.noise(.25,4,.7),.30,.55,.45,.95)),c,(.46,.47,.33));c=s.mix(s.ramp(s.ao(1.2),.1,.8,.8,0),c,tuple(v*.2 for v in a));s.done(c,.93,0.,s.bump(f,.035,s.bump(n,.07)));return s.m
    def pelt(name,a,b,spot):
        s=Mat(name);big=s.noise(6,6,.7,warp=.8);hair=s.noise(.22,4,.7,at=s.scaled((2.4,2.4,.5)));c=s.mix(s.ramp(big,.36,.62),a,b);c=s.mix(s.mul(s.ramp(hair,.38,.66),.65),c,spot);c=s.mix(s.ramp(s.noise(2.6,5,.7),.58,.68),c,tuple(v*.45 for v in a));c=s.mix(s.ramp(s.attr('cup'),.1,.9,0,.65),c,tuple(v*.25 for v in a));c=s.mix(s.ramp(s.ao(4),.15,.8,.7,0),c,tuple(v*.2 for v in a));s.done(c,.94,0.,s.bump(hair,.10,s.bump(big,.1)));return s.m
    def dead(name,a,b,green):
        """Wood that has lain in the sun until it looks like bone."""
        s=Mat(name);big=s.noise(1.4,7,.7);pit=s.ramp(s.cell(.10),.0,.30,1,0);cr=s.mul(s.ramp(s.noise(.34,5,.68,warp=2.2),.56,.60),s.ramp(s.noise(.34,5,.68,warp=2.2),.62,.66,1,0));c=s.mix(s.ramp(big,.36,.62),a,b);c=s.mix(s.ramp(s.noise(2.2,6,.72),.54,.70,0,.55),c,green);c=s.mix(s.mul(s.ramp(s.noise(.5,4),.50,.64),s.mul(pit,.45)),c,tuple(v*.35 for v in a));c=s.mix(s.mul(cr,s.ramp(s.noise(1.8,3),.45,.6,0,.7)),c,tuple(v*.25 for v in a))
        c=s.mix(s.mul(s.attr('lichen'),.5),c,(.40,.42,.27));c=s.mix(s.ramp(s.attr('cup'),.05,.8,0,.80),c,tuple(v*.24 for v in a));c=s.mix(s.ramp(s.ao(.8),.1,.8,.8,0),c,tuple(v*.18 for v in a));s.done(c,s.ramp(big,.3,.7,.62,.86),0.,s.bump(s.noise(.13,5,.72),.022,s.bump(pit,-.012,s.bump(cr,-.03,s.bump(big,.04)))));return s.m
    def horn():
        s=Mat('hk_horn');t=s.attr('root');n=s.noise(.7,5,.65,at=s.scaled((.35,1.4,1.4)));c=s.mix(s.ramp(t,.02,.34),(.19,.125,.065),(.60,.52,.36));c=s.mix(s.ramp(t,.70,.97),c,(.15,.095,.050));c=s.mix(s.mul(s.ramp(n,.45,.68),.55),c,(.17,.10,.045));cr=s.mul(s.ramp(s.noise(.9,3,.6,at=s.scaled((.22,1.6,.55)),warp=.3),.615,.635),s.ramp(s.noise(3,3),.42,.58));c=s.mix(s.mul(cr,.45),c,(.14,.09,.05));c=s.mix(s.ramp(s.noise(.9,7,.75),.54,.72,0,.55),c,(.22,.15,.085));s.done(c,s.ramp(n,.3,.7,.42,.68),0.,s.bump(s.noise(.25,5,.72),.025,s.bump(cr,-.05,s.bump(n,.06))));return s.m
    return {'moss':moss('hk_moss',(.105,.120,.066),(.215,.225,.135),(.36,.36,.24)),'vine':dead('hk_vine',(.345,.300,.205),(.60,.545,.415),(.23,.225,.140)),'antler':dead('hk_antler',(.20,.175,.12),(.43,.385,.275),(.12,.13,.07)),'horn':horn(),'toggle':bone('hk_toggle',(.56,.48,.33),(.20,.13,.06)),'thong':leather('hk_thong',(.085,.040,.024),(.030,.015,.010),.7),'yoke':leather('hk_yoke',(.055,.034,.024),(.016,.011,.009),.62),'hide':pelt('hk_hide',(.036,.040,.020),(.085,.072,.038),(.17,.155,.085)),'kilt':pelt('hk_kilt',(.085,.055,.030),(.15,.105,.062),(.21,.165,.10)),
     'tooth':bone('hk_tooth',(.62,.54,.37),(.17,.080,.032)),'wrap':cloth('hk_wrap',(.17,.115,.070),(.065,.040,.024),weave=.12,stain=(.05,.03,.018),dirt=.9,rough=.93),'gum':wet_flesh('hk_gum',(.20,.05,.04)),'eye':eye_mat('hk_eye',((.060,.052,.041),(.092,.080,.061)),(.082,.060,.041),(.060,.022,.014),pupil=.978,edge=.885,blind=.55,rough=.26)}
if __name__=='__main__':
    A=sys.argv[sys.argv.index('--')+1:];Q=float(A[0]);SIZE=int(A[1]);g=Person('hakunin',SIZE);m=mats();skin=painted('hk_skin')
    f=talk.Face(line,2.9,9.3,(-1.,-1.7),13.,.24,[(V3(*EYE)*MIR,ER,16,14),(EYE,ER,16,14)],3.4,.95,.55);f.under=6.
    s=sculpt(.066*Q);x,y,z=s.p.T;keep=np.clip(.8*(np.abs(z-line(x))<2.2)*(np.abs(x)<5.2)*(y>3)+np.exp(-((z-line(x))/1.3)**2)*(np.abs(x)<4.)*(y>3)+np.exp(-(nrm(np.stack([np.abs(x),y,z],1)-V3(3.25,8.4,.1))/1.7)**2)+.75*(np.abs(x)>6.9)*(z>-4.5)*(z<3.5)+.4*(y>4)*(z>-12),0,1)
    g.size=max(SIZE,min(4096,SIZE*2));g.head(s,skin,f,place,46000,keep,[lambda a,b:a[0]*b[0]<=0 and a[1]<-3],label=sheet(lambda P:(nrm((P-V3(0,4.6,-7.1))/V3(2.9,3.8,1.7))<1.05).astype(int),[((7.6,-1.1,-.9),1.),((-7.6,-1.1,-.9),1.)],-.2,-13.,5.6))
    g.size=SIZE;rows=[]
    for up in (1,-1):p,q,k,axes=fangs(up);rows.append((p,q,k,m['tooth'],11000,planted(f,axes)))
    k=Teeth(line,2.1,7.5,(.38,.25,.80),10,6,9,(),3.).gum(1);rows.append((k.p,k.q,k.m,m['gum'],900,1))
    for k in (1,-1):p,q,a=ball(V3(*EYE)*V3(k,1,1),ER,(-.03*k,1,.02));rows.append((p,q,a,m['eye'],1200,0))
    g.mouth(rows,SIZE);hs=both_hands(.12*Q,1.,.7,61.,1.4)
    for h in hs:h.m.update({k:0*h.p[:,0] for k in NONE});h.m['chalk']=1+0*h.p[:,0]
    arms=('Pelvis','Spine','Clavicle','UpperArm','Forearm','Hand','Neck')
    BP,BW=g.soft('body',[(body_skin(.24*Q),skin.m,7000,lambda o:dress(o,.9,4,arms,pit=(128,140))),*((h,skin.m,3000,lambda o:dress(o,1.,2,('Hand','Forearm','Finger','Thumb'))) for h in hs),*((leg(.2*Q,k),skin.m,2600,lambda o:dress(o,1.,3,('Thigh','Calf','Foot','Toe'))) for k in (1,-1))],SIZE,.3,3.)
    g.soft('hides',[(hide(.24*Q),m['hide'],11000,lambda o:dress(o,1.1,7,arms,pit=(124,138))),(kilt(.24*Q),m['kilt'],7500,lambda o:dress(o,1.5,10,('Pelvis','Thigh','Calf')))],SIZE,.45,5.)
    G=trim(Q);wrap(G,Q);H=crown(Q);H.rows=[(place(p),q,a,l,d) for p,q,a,l,d in H.rows]
    def bind(i,p,mat):
        c=p.mean(0)
        sd='R' if c[0]>0 else 'L'
        if mat=='antler' or (mat in('yoke','thong') and c[2]>147 and abs(c[0])>9):return {f'Bip01 {sd} Clavicle':.75,'Bip01 Spine2':.25}
        if c[2]<14:return {f'Bip01 {sd} Foot':1.}
        if 100<c[2]<106:return {'Bip01 Pelvis':1.}
        return 'rigid' if mat=='toggle' else None
    g.hard('trappings',G,m,bind,lambda n,p:.5 if n<200 else .35 if n<1500 else .10 if n<12000 else .075,SIZE,.32,2.,BP,BW,10)
    g.hard('crown',H,m,lambda i,p,mat:{'Bip01 Head':1.},lambda n,p:.5 if n<200 else .35 if n<1500 else .10 if n<30000 else .085,SIZE,.2,1.5,BP,BW,10);g.write()
