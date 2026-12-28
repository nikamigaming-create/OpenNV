"""Gizmo: a face like a sack of coins, no neck, a tweed waistcoat torn at the arms, white shirt, red tie. He is made to sit."""
import sys;sys.path.insert(0,__file__.replace('\\','/').rsplit('/',1)[0])
from man import *
HO=V3(0,4.5,170);place=lambda P,back=False:(P-HO)/1.0 if back else P+HO
line=lambda x:-6.6-.045*x*x
EYE=(3.35,7.25,.1);ER=1.22
def solid(P):
    x,y,z=P.T;B=lambda f,k=None:both(P,f,k)
    d=ell(P,(0,-1.5,3.6),(8.3,10.,8.6));d=su(d,ell(P,(0,.6,6.2),(7.5,8.4,6.4)),2.5)              # an egg of a skull
    d=su(d,ell(P,(0,2.6,-3.6),(8.3,7.,6.4)),2.5)
    d=su(d,B(lambda q:ell(q,(6.6,1.8,-8.6),(4.6,6.6,6.2),turn(0,8,0))),2.6)                    # jowls
    d=su(d,B(lambda q:ell(q,(6.2,4.6,-11.2),(3.7,4.,3.9))),1.6)
    d=su(d,ell(P,(0,6.3,-9.8),(4.6,4.2,3.3)),1.3);d=su(d,ell(P,(0,7.,-7.),(4.4,3.5,3.)),1.2) # chin like a fist, muzzle
    d=su(d,ell(P,(0,2.8,-14.6),(9.,7.8,3.9)),1.3)                                                # the second chin
    d=su(d,cone(P,(0,-2.5,-10),(0,-4.5,-26),10.6,12.6),3.);d=su(d,ell(P,(0,-9.5,-9.5),(8.,4.,4.4)),2.5)   # neck, and the roll behind it
    d=su(d,B(lambda q:ell(q,(5.,6.4,-2.7),(2.9,2.4,1.75),turn(0,-10,0))),.9)                     # rolls under the eyes
    d=ss(d,B(lambda q:ell(q,(3.3,9.8,.3),(2.3,2.7,1.35))),1.0)
    d=su(d,B(lambda q:tube(q,[(.5,9.25,1.6),(3.2,9.0,2.2),(6.4,6.1,3.4)],[1.05,1.25,.95],.7)),1.1) # a scowl in the bone
    d=su(d,ell(P,(0,8.2,.2),(1.35,1.6,2.6)),.8);d=su(d,ell(P,(0,9.5,-2.6),(1.75,1.75,1.45)),.7);d=su(d,B(lambda q:ell(q,(1.55,8.75,-3.),(1.15,1.4,1.05))),.5)   # short upturned nose
    d=ss(d,B(lambda q:ell(q,(.88,10.7,-3.45),(.55,1.1,.5),turn(24,0,-12))),.22)
    # thin lips, turned down
    u=bez([(-3.7,7.2,line(3.7)),(-1.8,9.55,line(1.8)+.42),(0,10.05,line(0)+.36),(1.8,9.55,line(1.8)+.42),(3.7,7.2,line(3.7))],28);l=bez([(-3.7,7.2,line(3.7)),(-1.8,9.45,line(1.8)-.55),(0,10.,line(0)-.62),(1.8,9.45,line(1.8)-.55),(3.7,7.2,line(3.7))],28)
    d=su(d,tube(P,u,.46,.1),.55);d=su(d,tube(P,l,.62,.1),.6)
    slot=np.maximum(np.maximum(np.abs(z-line(x))-np.clip(.15*(1-(np.abs(x)/3.3)**4),-1,1),np.abs(x)-3.35),-(y-2));d=ss(d,slot*.8,.1);d=ss(d,ell(P,(0,5.2,-6.8),(3.3,4.,1.75)),.2)
    d=B(lambda q:q[:,0]*0+99,None) if False else d
    for k in (1,-1):d=np.where(x*k>=0,lids(d,P,V3(*EYE)*V3(k,1,1),ER,.29,1.42,-.06,drop=-.05),d)
    for k in (1,-1):d=su(d,ear(P,(8.25*k,-1.6,-.5),k,1.08),.4)
    d=su(d,B(lambda q:ell(q,(7.9,-.3,-.7),(1.25,1.5,2.7))),.6)                                  # the ear grows out of the cheek, not beside it
    return d
def sculpt(step):
    p,q=mesh_of(lambda P:np.maximum(solid(P),-(P[:,2]+22)),(-15,-19,-23),(15,14,15),step);s=Skin(p,q);s.fleshy=True;log('head',len(p));s.smooth(1,.5);x,y,z=s.p.T;K=s.stroke;D=np.zeros(len(p),F)
    s.push(fbm(s.p,4.6,3,2)*.22+fbm(s.p,1.8,5,2)*.07);r=np.random.default_rng(8)
    for k in (1,-1):
        D+=K([(k*2.35,-2.7),(k*3.9,-4.6),(k*5.6,-7.),(k*7.6,-7.6)],.3,.62,.5);D+=K([(k*3.55,-7.),(k*4.0,-8.4),(k*3.9,-10.4),(k*2.7,-12.)],.26,.55,.5)     # nose fold; the lines that cut the chin free
        D+=K([(k*7.4,-3.6),(k*6.7,-6.),(k*8.2,-9.4)],.3,.25);D+=K([(k*1.7,-1.9),(k*3.4,-2.1),(k*5.7,-1.4),(k*7.,.1)],.17,.24,.5);D+=K([(k*2.2,-1.5),(k*3.6,-1.55),(k*5.2,-.9)],.11,.13)
        for i in range(4):D+=K([(k*(5.1+.1*i),.55-.32*i),(k*6.2,.6-.5*i),(k*7.2,.75-.85*i)],.09,.10)
        D+=K([(k*.55,3.9),(k*.8,2.6),(k*.6,1.3)],.16,.32);D+=K([(k*1.25,3.7),(k*1.5,2.9)],.12,.16)
        # the scowl runs as a V up over the brow
        D+=K([(k*.25,4.6),(k*2.6,5.7),(k*5.9,5.2)],.24,.36,.5);D+=K([(k*.3,5.9),(k*2.7,7.1),(k*5.5,6.6)],.22,.27,.5);D+=K([(k*.5,7.3),(k*2.6,8.3),(k*4.8,7.9)],.19,.17,.5)
        D+=K([(k*2.3,2.55),(k*4.,2.95),(k*5.6,2.6)],.12,.2)
        for i in range(6):a=r.uniform(-9.5,-5.5);D+=K([(k*r.uniform(5,6.4),a),(k*r.uniform(6.6,7.6),a-r.uniform(.4,1.2))],.1,.06)
    D+=K([(-4.2,-12.9),(0,-13.4),(4.2,-12.9)],.36,.6,.4);D+=K([(-7.5,-15.6),(0,-17.6),(7.5,-15.6)],.36,.5,.4);D+=K([(-2.,-8.7),(0,-8.95),(2.,-8.7)],.24,.24);D+=K([(-.05,-10.),(0,-11.2)],.2,.12)
    for h,w in ((-7.6,.42),(-11.4,.42),(-14.8,.4)):D+=s.stroke([(-7,h+.6),(0,h),(7,h+.6)],w,.55,.4,'y',-1)
    for i in range(9):D+=K([(-1.9+i*.47,-5.5),(-2.+i*.5,-6.2)],.07,.05)
    for _ in range(26):cx=r.uniform(-2.6,2.6);cz=r.uniform(-11.6,-8.7);D+=K([(cx-.5,cz),(cx+.5,cz+r.uniform(-.2,.2))],.07,.045)
    c1,c2,_=cells(s.p,.34,9);D-=.016*np.exp(-((c2-c1)/.05)**2);f=smooth01(s.n[:,1],.1,.6)*np.exp(-(np.maximum(np.abs(z+1.5)-3,0)/2)**2);c1,_,_=cells(s.p,.17,4);D-=.022*f*smooth01(.05-c1,0,.03);D+=fbm(s.p,.5,31,3)*.018
    for at in ((-6.4,6.3,-9.4),(4.7,8.6,-3.7),(2.6,7.9,6.1)):i=np.argmin(((s.p-V3(*at))**2).sum(1));D+=.17*np.exp(-(nrm(s.p-s.p[i])/.19)**2)       # warts
    s.push(D);s.m['cup']=s.cup(7)*(1-.7*smooth01(np.abs(x),8.3,9.)*(z>-4));l=line(x)
    s.m['red']=np.clip(.95*np.exp(-(nrm((s.p-V3(0,9.8,-2.8))/V3(2.3,2.6,1.7)))**2)+.6*np.exp(-(((np.abs(x)-5.2)/2.2)**2+((z+4.)/2.6)**2))*(y>2)+.28*smooth01(np.abs(x),8,9.4)*(z<4)+.4*np.exp(-((z+13.4)/.9)**2)+.5*np.exp(-((nrm((np.abs(s.p)*V3(1,1,0)+s.p*V3(0,0,1))-V3(*EYE))-1.7)/.6)**2),0,1)
    s.m['beard']=np.clip(smooth01(-z,3.8,6.)*smooth01(z,-15.5,-13)*smooth01(y,-3,1)*(1-.8*np.exp(-((np.abs(x)-4.8)/1.4)**2-((z+4.4)/1.4)**2)),0,1)*(1-np.exp(-((z-l)/.7)**2)*(np.abs(x)<3.5))
    s.m['lip']=np.exp(-((np.abs(z-l)-.5)/.38)**2)*smooth01(3.9-np.abs(x),0,.7)*(y>5);s.m['raw']=.8*np.exp(-((nrm(s.p*V3(1,1,1)*np.where(x[:,None]<0,MIR,1)-V3(*EYE))-ER-.12)/.12)**2)*(np.abs(z)<.6)*(y>6.5);return s
CUT=61.
def torso(P,o=0.):
    """Under the shirt: a barrel that rests on its own lap."""
    B=lambda f,k=None:both(P,f,k);d=ell(P,(0,7,117),(29,25.5,21.5));d=su(d,ell(P,(0,2,133),(27,18.5,19)),6);d=su(d,ell(P,(0,-1,104),(25,19,14)),6);d=su(d,B(lambda q:ell(q,(11,11.5,134),(11.5,9,9.5),turn(0,0,-10))),4);d=su(d,cone(P,(0,-1,146),(0,1,155),14,12.5),5)
    return su(d,B(lambda q:cone(q,(5,-4,150),(23,-4,147),10.5,9.8)),5)-o
def sleeve(P):return su(cone(P,(23,-4,146),(43,-5,134),9.8,7.8),cone(P,(43,-5,134),(61.5,-1,123),7.4,4.5),4)
def shirt(step):
    def f(P):
        d=su(torso(P),both(P,sleeve),3.5);d=su(d,both(P,lambda q:cone(q,(58.2,-1.7,125.2),(62,-.8,122.6),4.5,4.2)),.7);d=ss(d,np.maximum(nrm((P-V3(0,.5,0))*V3(1,1,0))-14.3,150.4-P[:,2]),.3);under=1.0*smooth01(-P[:,2],-149,-143)*(1-smooth01(np.abs(P[:,0]),20,25));under=np.maximum(under,2.3*smooth01(P[:,2],104.5,108)*(1-smooth01(P[:,2],119,126)));hem=98+6.5*smooth01(P[:,1],4,12);return np.maximum(np.maximum(d+under,np.abs(P[:,0])-62.4),hem-P[:,2])
    p,q=mesh_of(f,(-64,-28,97),(64,38,164),step);s=Skin(p,q);x,y,z=s.p.T;a=np.abs(x);log('shirt',len(p));t=(a-23)*.86-(z-146)*.5;w=noise(s.p,9,3)*2
    r=smooth01(ridged(np.stack([t*1.25+w,y*.35,(a*.5+z*.86)*.3],1),5.5,6,2),.55,1.);on=smooth01(a,24,31);el=np.exp(-((a-43)/7)**2);D=r*on*(.75+1.1*el)+fbm(s.p,6,4,3)*.35
    for h in (58.2,):D+=-.22*np.exp(-((a-h+.6*(z-125))/.18)**2)*(a>52)
    arm=smooth01(a,57.6,58.4);D*=1-arm*.85;D+=arm*.22
    s.push(D);s.m['cup']=s.cup(6);return s
def vest(step):
    """Tweed, too small, torn open where the arms go through."""
    r=np.random.default_rng(3)
    def hole(P):
        q=np.where(P[:,:1]<0,P*MIR,P);return -(ell(q,(30.5,-1,144),(9.,13.5,16.))+fbm(P,2.6,9,3)*.9+ridged(P,1.1,12,2)*.35)
    def f(P):
        x,y,z=P.T;d=torso(P);out=d-1.25;v=np.where(y>0,(np.abs(x)-np.clip((z-119)*.235,0,9.4)),-50.);top=np.where(y>0,-50.,np.minimum(z-153.5,11.-np.abs(x)));hem=102.5+1.6*smooth01(y,4,12)-1.4*np.exp(-((np.abs(x)-4.)/4)**2)*(y>0)-z
        k=np.maximum(out,-(d-.35));k=np.maximum(k,hole(P));k=np.maximum(k,-(v))if False else k;return np.maximum(np.maximum(np.maximum(k,hem),-v*(y>0)-99*(y<=0)),top)
    p,q=mesh_of(f,(-31,-26,97),(31,36,162),step);s=Skin(p,q);x,y,z=s.p.T;log('vest',len(p));D=fbm(s.p,8,14,3)*.35;fr=y>8
    for h in np.arange(106.6,119,3.6):                                                          # pulled tight over every button
        for k in (1,-1):D+=.27*np.exp(-((z-h-.12*np.abs(x)*np.sign(h-111))/.55)**2)*np.exp(-(np.abs(x)/6)**2)*fr
    D-=.45*np.exp(-((x-.9)/.16)**2)*fr*(z<120);D-=.12*np.exp(-((np.abs(x)-np.clip((z-119)*.235,0,9.4)-1.)/.12)**2)*(y>0)
    for k in (1,-1):D+=(.26*np.exp(-(np.maximum(np.abs(x-k*14)-4.3,0)/.12)**2)*np.exp(-(np.maximum(np.abs(z-110-.12*(k*x-14))-.75,0)/.12)**2))*fr
    s.push(D);s.m['cup']=s.cup(6);e=-hole(s.p);s.m['fray']=np.exp(-(np.maximum(e-.2,0)/.8)**2);return s
def trousers(step):
    def f(P):
        d=both(P,lambda q:su(cone(q,(11.5,0,99),(11,2,52),13.2,9.4),cone(q,(11,2,52),(10,-2,9),9.2,7.4),4),2.5);d=su(d,ell(P,(0,0,100),(23,18.5,12)),5);return np.maximum(np.maximum(d,P[:,2]-108),6.2-P[:,2])
    p,q=mesh_of(f,(-28,-23,5),(28,24,110),step);s=Skin(p,q);x,y,z=s.p.T;a=np.abs(x);r=smooth01(ridged(np.stack([x*.4,y*.4,z*1.4+noise(s.p,8,3)*3],1),6,6,2),.55,1.);s.push(r*(.9*np.exp(-((z-50)/9)**2)+1.*np.exp(-((z-13)/7)**2)+.25)+fbm(s.p,8,2,3)*.5-.16*np.exp(-((a-10.8)/.2)**2)*(y>0)*0);s.m['cup']=s.cup(6);return s
def shoe(step,k):
    def f(P):
        d=ell(P,(11,-4,5.6),(4.6,6.6,5.4));d=su(d,ell(P,(11.5,9.5,4.),(5.,11.,3.7)),3);d=su(d,cone(P,(10.3,-4,6),(10.2,-3.6,11.5),4.6,4.9),2);d=np.maximum(np.maximum(d,1.3-P[:,2]),P[:,2]-11);sl=np.maximum(su(nrm((P-V3(11.6,9,0))*V3(1/5.5,1/11.7,0))*5.5-5.5,nrm((P-V3(11,-5.6,0))*V3(1/4.6,1/5.3,0))*4.6-4.6,2.),np.maximum(-P[:,2],P[:,2]-1.5));return np.minimum(d,sl)
    p,q=mesh_of(f,(4,-14,-1),(19,23,13),step);s=Skin(p*V3(k,1,1),q[:,::k]);x,y,z=s.p.T;s.push(fbm(s.p,3,4,3)*.10-.10*np.exp(-((y-12.5+.02*(np.abs(x)-11.5)**2)/.14)**2)*(z>1.7)+.12*np.exp(-((z-1.6)/.12)**2));s.m['cup']=s.cup(5);return s
def tie():
    G=Parts();sf=lambda P:np.minimum(torso(P),99)
    def f(P):
        x,y,z=P.T;d=torso(P);w=np.clip(1.7+(150-z)*.095,1.7,4.6);low=.55*smooth01(-z,-127,-120);return si(si(d-1.05+low,-(d-.15+low),.2),np.maximum(np.maximum(np.abs(x-.25*np.sin(z*.12))-w,z-150.5),116.5-z),.25)
    p,q=mesh_of(f,(-8,4,106),(8,37,153),.2);s=Skin(p,q);s.push(fbm(s.p,3.4,5,3)*.16+.1*np.exp(-((s.p[:,0]+.8*np.sin(s.p[:,2]*.1))/.3)**2));G.add(s.p,s.q,'tie')
    c,n=touch_(torso,(0,50,150.6),(0,0,150.6));f=lambda P:su(ell(P,c+n*.6,(2.1,1.5,2.3)),ell(P,c+n*.8+V3(0,0,-1.6),(1.5,1.2,1.4)),.6);p,q=mesh_of(f,c-5,c+6,.14);s=Skin(p,q);s.push(fbm(s.p,1.2,6,3)*.10-.14*np.exp(-((s.p[:,0]-.35*(s.p[:,2]-151))/.16)**2));G.add(s.p,s.q,'tie')
    # collar: two wings standing in the fat of the neck
    def col(P):
        x,y,z=P.T;c=cone(P,(0,0,149),(0,1.4,157),14.2,12.4);sh=si(c-.55,-c,.1);top=z-(154.6-.18*(y-0)*(y>0)*0-.02*np.maximum(y,0)**1.6);a=np.degrees(np.arctan2(np.abs(x),y));low=np.where(a<62,(150.2-.35*np.maximum(26-a,0)*0+(a-20)*.055*0-4.6*np.exp(-((a-24)/13)**2)),149.2)-z;return np.maximum(np.maximum(np.maximum(sh,top),low),(9.-a)*.2)
    def col2(P):                                                                               # laid over the slope of the breast
        d=np.minimum(torso(P),cone(P,(0,0,149),(0,1.4,157),14.2,12.4));x,y,z=P.T;a=np.abs(x);w=np.maximum.reduce([(1.4+.55*(153-z))-a-.0*z, a-(9.6-.10*(153-z)), (143.4+.75*np.maximum(a-7.2,0)+.55*np.maximum(7.2-a,0))-z, z-154.8, -y+1]);return si(si(d-.75,-(d-.3),.12),w*.7,.15)
    p,q=mesh_of(col2,(-16,-2,139),(16,24,158),.16);s=Skin(p,q);s.push(fbm(s.p,2.4,7,3)*.08);G.add(s.p,s.q,'collar')
    back=lambda P:si(si(cone(P,(0,0,149),(0,1.4,157),14.2,12.4)-.7,-(cone(P,(0,0,149),(0,1.4,157),14.2,12.4)-.1),.1),np.maximum(np.maximum(P[:,2]-155.4,148.5-P[:,2]),P[:,1]-6),.15);p,q=mesh_of(back,(-17,-17,146),(17,8,158),.2);G.add(p,q,'collar')
    return G
def touch_(f,p,to):from lt_body import touch;return touch(f,p,to)
def small():
    """Buttons, watch chain, rings, the hook of thread at his shoulder."""
    G=tie()
    for h in np.arange(106.6,118,3.6):c,n=touch_(lambda P:torso(P)-1.45,(0,60,h),(0,0,h));G.add(*lathe(rounded([(.001,-.1),(.8,-.1),(.8,.18),(.55,.24),(.4,.12),(.001,.12)],.06),c,n,18),'horn')
    ln=[]
    for t in np.linspace(0,1,34):x=1.+13*t;z=108.6-3.4*np.sin(np.pi*t);c,n=touch_(lambda P:torso(P)-1.6,(x,60,z),(x*.5,0,z));ln.append(c)
    d=np.gradient(np.array(ln),axis=0)
    for i,c in enumerate(ln):
        e=d[i]/np.linalg.norm(d[i]);side=np.cross(e,[0,1,0]) if i%2 else np.array([0,1.,0]);a=np.linspace(0,2*np.pi,9)[:-1];ring=[c+e*np.cos(t)*.42+side/np.linalg.norm(side)*np.sin(t)*.24 for t in a];G.add(*pipe(ring+[ring[0]],.075,6,caps=False),'gold')
    for z,r in ((-3.1,.62),(-2.2,.5)):c=HO+V3(-9.10,-1.9,z-.2);a=np.linspace(0,2*np.pi,22);G.add(*pipe([c+V3(0,np.cos(t)*r,np.sin(t)*r-.35) for t in a],.085,8,caps=False),'gold')
    for k,f in ((1,'Finger3'),(-1,'Finger4'),(-1,'Finger2')):a,b=[V3(*v)*V3(k,1,1) for v in FING[f][:2]];c=a+(b-a)*.45;n=(b-a)/np.linalg.norm(b-a);G.add(*lathe(rounded([(1.17,-.28),(1.36,-.28),(1.4,0),(1.36,.28),(1.17,.28)],.05),c,n,24),'gold')
    G.add(*block(V3(*FING['Finger3'][0])+(V3(*FING['Finger3'][1])-V3(*FING['Finger3'][0]))*.45+V3(.75,0,1.25),(.42,.42,.28),.1,turn(0,35,0)),'ruby')
    r=np.random.default_rng(6)
    for i in range(26):                                                                         # loose threads
        k=r.choice([-1,1]);z=r.uniform(128,150);y=r.uniform(-14,14);c,n=touch_(lambda P:torso(P)-1.2,(k*60,y,z),(k*10,y*.5,z));c=c*V3(1,1,1);c[0]=k*min(abs(c[0]),25.5-.10*(z-134));l=r.uniform(1.5,4.);v=V3(k*.5,r.uniform(-.5,.5),r.uniform(-.7,.5));G.add(*pipe(bez([c-n*.3,c+n*.4+v*l*.4,c+n*.5+v*l*.8+V3(0,0,-.3),c+n*.3+v*l+V3(0,0,-.35*l)],9),.05,5),'thread')
    c=V3(-27.5,1,150);G.add(*pipe(bez([c,c+V3(-3,.5,1.2),c+V3(-7,.6,-.8),c+V3(-8.4,.4,1.4)],18),.13,6),'thread');return G
def mats():
    def tweed():
        s=Mat('gz_tweed');fr=s.attr('fray');cup=s.attr('cup');big=s.noise(6,5,.6);herr=None
        w=0.
        for ax,sc in (('X',.34),('Z',.34),('Y',.34)):
            t=s.new('TexWave',wave_type='BANDS',bands_direction=ax);s.lk(s.co,t.inputs['Vector']);t.inputs['Scale'].default_value=100/sc/6.28*2;t.inputs['Distortion'].default_value=.7;t.inputs['Detail'].default_value=2.;t.inputs['Detail Scale'].default_value=1.5;w=s.add(w,s.mul(t.outputs['Fac'],.33))
        fl=s.noise(.16,3,.7);c=s.mix(s.ramp(s.add(s.mul(w,.18),s.add(s.mul(fl,.42),s.mul(s.noise(.55,4,.7),.40))),.36,.62),(.016,.010,.009),(.115,.066,.048));c=s.mix(s.ramp(fl,.62,.66),c,(.20,.15,.09));c=s.mix(s.mul(s.ramp(s.noise(5,6,.7,warp=.9),.55,.68),.65),c,(.075,.082,.028));c=s.mix(s.ramp(cup,.1,.9,0,.6),c,(.008,.006,.006));c=s.mix(s.mul(fr,.55),c,(.17,.125,.09))
        n=s.bump(w,.020);n=s.bump(fl,.03,n);s.done(c,.92,0.,n);return s.m
    return {'tweed':tweed(),'shirt':cloth('gz_shirt',(.50,.49,.42),(.33,.33,.27),weave=.10,stain=(.23,.20,.12),dirt=.45,rough=.86),'collar':cloth('gz_collar',(.58,.56,.50),(.40,.37,.30),weave=.10,stain=(.26,.19,.11),dirt=.35,rough=.84),'tie':cloth('gz_tie',(.40,.022,.018),(.21,.010,.010),weave=.12,stain=(.09,.010,.008),dirt=.35,rough=.55),
     'trouser':cloth('gz_trouser',(.055,.045,.040),(.026,.022,.020),weave=.14,stain=(.07,.05,.03),dirt=.4),'shoe':leather('gz_shoe',(.050,.022,.012),(.014,.007,.005),.34),'gold':metal('gz_gold',(.80,.50,.16),(.22,.11,.03),.22,worn=.95,rusty=0.),'horn':bone('gz_horn',(.13,.075,.04),(.035,.02,.012)),'ruby':metal('gz_ruby',(.35,.008,.012),(.10,.002,.004),.06,worn=1.,rusty=0,scratch=0,metalness=0.),'thread':rubber('gz_thread',(.12,.09,.065)),'tooth':bone('gz_tooth',(.50,.37,.20),(.17,.09,.03)),'gum':flesh('gz_gum',(.21,.05,.04)),'eye':eye_mat('gz_eye',((.030,.014,.007),(.085,.040,.016)),(.44,.33,.24),pupil=.972,edge=.892,rough=.34)}
if __name__=='__main__':
    A=sys.argv[sys.argv.index('--')+1:];Q=float(A[0]);SIZE=int(A[1]);g=Person('gizmo',SIZE);m=mats();skin=human_skin('gz_skin',pale=(.40,.255,.155),deep=(.26,.135,.075),red=(.40,.085,.05),shadow=(.12,.098,.088),rough=.60,sheen=.10,spots=.42)
    f=talk.Face(line,3.35,10.,(-1.,-1.5),13.,.17,[(V3(*EYE)*MIR,ER,14,12),(EYE,ER,14,12)],3.8,1.05,.55);f.under=7.
    s=sculpt(.085*Q);x,y,z=s.p.T;keep=np.clip(np.exp(-((z-line(x))/1.3)**2)*(np.abs(x)<4.5)*(y>3)+np.exp(-(nrm(s.p*np.where(x[:,None]<0,MIR,1)-V3(3.3,8.2,.1))/1.7)**2)+.4*(y>4)*(z>-13)+.75*(np.abs(x)>8.2)*(z>-4)*(z<4),0,1)
    g.head(s,skin,f,place,16000,keep,[lambda a,b:a[0]*b[0]<=0 and a[1]<-4],label=sheet(lambda P:(nrm((P-V3(0,5.2,-6.8))/V3(3.3,4.,1.75))<1.05).astype(int),[((8.25,-1.6,-.5),1.08),((-8.25,-1.6,-.5),1.08)],-.2,-15.,5.6))
    T=Teeth(line,2.9,9.05,(.42,.26,.80),10,4,5,((2,1),),3.4);rows=[]
    for l in (0,1):k=T.skin(l);rows.append((k.p,k.q,k.m,m['tooth'],1500,l));k=T.gum(l);rows.append((k.p,k.q,k.m,m['gum'],500,l))
    for k in (1,-1):p,q,a=ball(V3(*EYE)*V3(k,1,1),ER,(-.04*k,1,-.03));rows.append((p,q,a,m['eye'],420,0))
    g.mouth(rows)
    hs=both_hands(.12*Q,1.38,cut=CUT,old=.8);hm=skin
    for h in hs:h.m.update(red=.35+0*h.p[:,0],beard=0*h.p[:,0],lip=0*h.p[:,0],raw=0*h.p[:,0])
    g.soft('hands',[(h,skin.m,3300,lambda o:dress(o,1.,2,('Hand','Forearm','Finger','Thumb'))) for h in hs],SIZE//2,.2,2.)
    body=('Pelvis','Spine','Clavicle','UpperArm','Forearm','Hand','Neck')
    worn={}
    def worn_shirt(o):worn['P'],worn['W']=points(o),dress(o,1.6,8,body,pit=(131,142));return worn['W']
    def over_shirt(o):return even(o,carry(points(o),worn['P'],worn['W']),3)                                # the waistcoat goes where the shirt under it goes
    BP,BW=g.soft('clothes',[(shirt(.30*Q),m['shirt'],9000,worn_shirt),(vest(.22*Q),m['tweed'],9500,over_shirt),(trousers(.32*Q),m['trouser'],5000,lambda o:dress(o,1.3,14,('Pelvis','Thigh','Calf'))),*((shoe(.2*Q,k),m['shoe'],1300,lambda o:dress(o,1.,2,('Foot','Toe'))) for k in (1,-1))],SIZE,.45,6.)
    def bind(i,p,mat):
        c=p.mean(0)
        if mat=='gold' and c[2]>160:return {'Bip01 Head':1.}
        if np.abs(c[0])>62:
            n=min(NAMES,key=lambda n:np.linalg.norm(V3(*J[n])-c+V3(1.9*np.sign(c[0]),0,-1)));return {n:1.}
        return 'rigid' if mat in('horn','thread','gold') else None
    G=small();g.hard('trimmings',G,m,bind,lambda n,p:.5 if n<200 else .3 if n<2500 else .06,SIZE//2,.12,2.,BP,BW,12);g.write()
