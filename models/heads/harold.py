"""Harold: a ghoul with half a scalp, one eye too big and one gone shut, no nose, a hole where the cheek was, and something growing on him.
Fallout knows him with a twig; eighty years later (argument "grown") it is a branch with leaves, and he has found a waistcoat."""
import sys;sys.path.insert(0,__file__.replace('\\','/').rsplit('/',1)[0])
from man import *
from looks import flesh as wet_flesh
from lt_body import touch
HO=V3(0,3,170);place=lambda P,back=False:P-HO if back else P+HO
line=lambda x:-7.4-.10*(x+.6)-.03*x*x
EYE=(-3.35,7.6,.9);ER=1.72                                              # his left, the great one
def rim(P):
    """How far below the torn edge of the scalp a point lies (positive: skin is still there)."""
    x,y,z=P.T;a=np.arctan2(x,y+2);return (6.6+1.0*np.sin(a*2.+.4)+.55*np.sin(a*5+1)+1.6*smooth01(-y,2,7)-1.1*np.exp(-((x-1.2)/2.2)**2)*(y>0)+fbm(P,1.8,41,3)*1.5+1.5*smooth01(ridged(P*V3(1,1,.25),1.5,47,2),.62,1.)*(y>-3)-.4)-z
def gone(P):
    """How deep inside the tear a point lies: a wide gap over his right brow that closes towards the back; the flap above it still has its hair."""
    x,y,z=P.T;up=-rim(P);wide=3.*smooth01(np.cos(np.arctan2(x,y+2)-.55),-.05,.75)+fbm(P,1.5,43,2)*.6-.25;return np.minimum(up,wide-up),up-wide
SHREDS=(((5.6,3.4,7.4),(7.5,4.6,6.6),(8.3,4.9,4.6)),((6.3,2.4,5.2),(7.9,3.2,4.6),(8.7,3.4,2.5)),((6.5,1.6,-.6),(7.5,2.2,-1.2),(7.7,2.4,-3.2)),((4.4,5.8,8.),(5.6,7.6,7.7),(6.2,8.1,6.4)))
def nose_hole(P):return su(ell(P,(-.1,9.4,-2.1),(1.05,3.3,1.7)),ell(P,(-.3,8.7,-4.5),(2.25,3.1,1.80)),.9)
SLITS=(((2.6,6.6,-8.7),(1.4,8.2,-11.3),.72),((3.6,5.,-9.6),(2.9,6.6,-12.),.52))
def solid(P):
    x,y,z=P.T;B=lambda f,k=None:both(P,f,k)
    d=ell(P,(0,-1.6,4.4),(7.1,9.,7.8));d=su(d,ell(P,(0,.8,-1.5),(6.7,7.,8.2)),2.2)              # a long skull
    d=su(d,ell(P,(-.3,3.4,-9.2),(4.3,5.2,4.6)),2.2);d=su(d,ell(P,(-.6,5.7,-12.),(2.7,2.9,2.)),1.6)   # the jaw hangs a little to one side
    d=su(d,B(lambda q:tube(q,[(1.8,8.,-1.7),(5.,6.6,-1.4),(6.6,1.8,-.6)],[1.2,1.35,1.],.6)),1.1)
    d=su(d,ell(P,(0,6.2,-5.6),(3.7,3.,3.6)),1.3)
    d=ss(d,B(lambda q:ell(q,(5.6,3.8,-6.2),(1.9,3.4,3.2))),1.6)                                   # hollow cheeks
    d=ss(d,ell(P,(-3.3,10.,.9),(2.1,2.3,1.95)),.8);d=ss(d,ell(P,(3.3,9.9,.4),(2.,2.3,1.4)),.9)
    d=su(d,tube(P,[(-6.2,5.,3.6),(-3.4,8.1,3.9),(-.8,8.6,2.7),(1.6,8.8,2.2),(4.,8.,2.1),(6.3,5.,1.7)],[.85,1.05,1.,1.1,1.05,.8],.6),1.0)
    d=su(d,ell(P,(0,8.2,1.3),(1.05,1.25,1.7)),.8)
    h=nose_hole(P);d=su(d,np.maximum(np.abs(h)-.34,d-.38),.4);d=ss(d,h,.35)                     # the nose is a pear-shaped hole, open down to the upper teeth
    d=su(d,ell(P,(-.2,4.2,-3.8),(3.2,2.1,2.7)),.5);d=su(d,tube(P,[(-.05,6.4,-1.0),(-.12,7.1,-2.6),(-.2,6.9,-4.0)],[.26,.2,.15],.1),.3)
    # lips drawn back
    u=bez([(-3.,6.5,line(-3.)),(-1.9,8.3,line(-1.9)+.75),(-.3,8.8,line(-.3)+1.15),(1.4,8.5,line(1.4)+.75),(2.7,6.7,line(2.7))],28);l=bez([(-3.,6.5,line(-3.)),(-1.8,8.2,line(-1.8)-.75),(-.4,8.7,line(-.4)-.95),(1.4,8.3,line(1.4)-.7),(2.7,6.7,line(2.7))],28)
    d=su(d,tube(P,u,.27,.1),.35);d=su(d,tube(P,l,.5,.1),.55)
    slot=np.maximum(np.maximum(np.abs(z-line(x))-np.clip(.62*(1-(np.abs(x+.15)/2.8)**3),-1,1),np.abs(x+.15)-2.8),-(y-2));d=ss(d,slot*.8,.12);d=ss(d,ell(P,(0,4.4,-8.),(2.9,3.7,1.6)),.2)
    for a,b,r in SLITS:g=cone(P,a,b,r,r*.7);d=su(d,np.maximum(np.abs(g)-.22,d-.25),.3);d=ss(d,g,.18)                  # the flesh of the chin has parted
    d=su(d,ell(P,(-5.1,6.3,.8),(1.5,2.,2.2)),.7);d=lids(d,P,EYE,ER,1.16,1.46,.0,bulge=.46);d=su(d,ell(P,(3.3,7.5,.1),(1.75,1.35,1.2)),.6)
    d=su(d,ear(P,(-6.9,-1.2,-.4),-1,.72),.4);d=su(d,ell(P,(6.8,-1.,-.6),(.7,1.3,1.8)),.5);d=ss(d,ell(P,(7.6,-.6,-.5),(.6,.5,.7)),.2)
    d=su(d,cone(P,(0,-3.6,-6),(0,-6.5,-20),4.5,5.2),2.4);d=su(d,B(lambda q:cone(q,(4.6,-2.5,-5),(1.2,-1.,-19),1.05,.95)),.8);d=su(d,cone(P,(0,-.4,-13),(0,-1.6,-19),1.6,1.5),.9)
    g,above=gone(P);d=d+.42*smooth01(g,-.10,.10)-.32*smooth01(above,-.05,.35)*np.exp(-np.maximum(above,0)/1.3)   # the tear, and the flap that curls up from it
    for l in SHREDS:ln=bez(l,10);d=su(d,tube(P,ln,np.linspace(.62,.10,len(ln)),.1),.35)            # skin that hangs loose
    return d
def pieces(ears=(((-6.9,-1.2,-.4),.8),)):
    """How his head is laid out as a picture: what is torn, hangs loose or is hollow lies beside the face, which could not be spread flat with it."""
    whole=sheet(lambda P:(nrm((P-V3(0,4.4,-8.))/V3(2.9,3.7,1.6))<1.05).astype(int),ears,2.2,-14.2,6.)
    def label(P,n):
        out=whole(P,n);loose=np.min([tube(P,bez(l,10),.62,.1) for l in SHREDS],0);slit=np.min([cone(P,a,b,k,k*.7) for a,b,k in SLITS],0);y=P[:,1]
        out=np.where((gone(P)[0]>-.12)&(out!=1),9,out);out=np.where(loose<.12,10,out);out=np.where((nose_hole(P)<.12)&(y<8.6)&(out!=1),11,out);return np.where((slit<.10)&(out==2),12,out)
    return label
def sculpt(step):
    p,q=mesh_of(lambda P:np.maximum(solid(P),-(P[:,2]+18.5)),(-10,-14,-19.5),(10,14,15),step);s=Skin(p,q);s.fleshy=True;log('head',len(p));s.smooth(1,.5);x,y,z=s.p.T;K=s.stroke;D=np.zeros(len(p),F)
    s.push(fbm(s.p,3.4,3,2)*.22+fbm(s.p,1.4,5,2)*.10);r=-gone(s.p)[0];bare=smooth01(-r,-.06,.12)
    # flesh like melted wax: long cords that run down the face
    w=s.p+np.stack([noise(s.p,3.6,a)*1.3 for a in (1,2,3)],1);c=smooth01(ridged(w*V3(1.5,1.,.36),3.1,7,2),.60,1.04)-.35;D+=c*(.08+.24*smooth01(s.n[:,1],-.5,.3))
    for l,a,b in (([(-1.2,-1.3),(-2.5,-3.4),(-3.6,-6.4),(-3.3,-9.6)],.2,-.36),([(-2.2,-1.5),(-4.,-3.8),(-5.,-7.2)],.19,-.3),([(1.,-1.),(2.4,-3.4),(3.3,-6.),(3.4,-8.6)],.2,-.38),([(2.2,-1.),(4.1,-3.),(4.9,-6.6),(4.2,-10.)],.2,-.33),([(3.2,-1.4),(5.2,-2.7),(5.8,-5.)],.17,-.25),
        ([(1.9,.4),(3.3,-.15),(4.9,.35)],.15,.42),([(1.8,1.1),(3.3,.75),(5.,1.2)],.14,.22),([(2.,-.5),(3.4,-1.),(4.9,-.5)],.13,.22),([(-1.4,2.9),(-3.4,3.5),(-5.5,2.8)],.16,.26),([(-1.6,-1.4),(-3.4,-1.9),(-5.3,-1.)],.15,.3),([(-2.,-2.),(-3.6,-2.6),(-5.3,-1.8)],.13,.2)):D+=K(l,a*1.25,b*1.45,.5)
    for h in (3.9,4.9,5.8):D+=K([(-5,h-.5),(-2,h+.1),(1.,h-.3),(4.6,h-.8)],.15,.2)
    # pits where it has rotted
    a1,a2,who=cells(w,1.25,21);D-=.16*(who>.72)*smooth01(.42-a1,0,.3)*(1-bare);a1,a2,_=cells(s.p,.42,9);D-=.035*np.exp(-((a2-a1)/.07)**2);D+=fbm(s.p,.55,31,3)*.05
    lip=np.exp(-((r-.32)/.30)**2);D=D*(1-.75*bare)+.16*lip+bare*(ridged(s.p,1.6,55,3)-.6)*.13
    s.push(D*np.where(np.abs(D)>0,1.15,1));s.m['cup']=s.cup(7);s.m['bare']=bare;h=nose_hole(s.p);g=np.min([cone(s.p,a,b,k,k*.7) for a,b,k in SLITS],0)
    s.m['raw']=np.clip(smooth01(.34-h,0,.4)+smooth01(.24-g,0,.3)+.85*np.exp(-((nrm(s.p-V3(*EYE))-ER-.16)/.2)**2)*(y>7.5)+.9*np.exp(-((r+.05)/.22)**2),0,1);s.m['lip']=np.exp(-((np.abs(z-line(x))-.75)/.4)**2)*smooth01(3.2-np.abs(x),0,.7)*(y>5);s.m['red']=.25*np.exp(-((z+4)/3)**2);s.m['beard']=0*x;return s
def ghoul(name,grown=False):
    def paint(s,c,ro,n):
        bare=s.attr('bare');big=s.noise(1.7,6,.7);wet=s.ramp(s.noise(.9,5,.7,warp=.8),.42,.62);m=s.mix(wet,(.22,.030,.014),(.40,.115,.050));m=s.mix(s.ramp(s.attr('cup'),0,.8,0,.7),m,(.10,.012,.006));m=s.mix(s.ramp(big,.60,.66),m,(.46,.31,.17));c=s.mix(bare,c,m)
        gr=s.mul(s.ramp(s.noise(2.6,6,.7,warp=.9),.47,.62),s.math('SUBTRACT',1,s.math('MAXIMUM',bare,s.attr('raw'))));c=s.mix(s.mul(gr,.92 if grown else .60),c,(.070,.125,.070) if grown else (.085,.115,.052));c=s.mix(s.mul(s.ramp(s.noise(1.1,5,.65),.58,.70),.5),c,(.045,.040,.020))
        return c,s.mix(bare,ro,s.mix(wet,.34,.52)),0.,n
    return human_skin(name,pale=(.21,.235,.135) if grown else (.225,.185,.088),deep=(.075,.100,.060) if grown else (.088,.078,.036),red=(.24,.06,.03),dark=(.035,.022,.011),rough=.60,sheen=.10,spots=.5,paint=paint)
def hair(seed=5):
    """What is left of it: a stiff tuft on the torn flap, wisps behind."""
    G=Parts();r=np.random.default_rng(seed)
    for i in range(230):
        front=i<165
        if front:t=V3(r.uniform(-1.5,5.2),r.uniform(-1.,4.6),20);to=V3(t[0]*.8,t[1]*.8,2)
        else:a=np.radians(r.uniform(110,250));t=V3(np.sin(a)*20,np.cos(a)*20,r.uniform(-1,8));to=t*V3(.2,.2,.7)
        c,n=touch(solid,t,to);d=n+V3(r.uniform(-.35,.55),r.uniform(-.6,.1),r.uniform(-.1,.5) if front else r.uniform(-1.2,-.3));d/=np.linalg.norm(d);l=r.uniform(1.6,3.6);e=V3(*r.normal(0,.22,3));ln=bez([c-n*.2,c+d*l*.35+e*.2,c+d*l*.7+e*.8,c+d*l+e*1.6],8)
        G.add(*pipe(ln,np.linspace(.045,.012,len(ln)),4,caps=False),'hair')
    return G
def branch(G,grown):
    """What he calls Bob, or Herbert, when he wants to annoy it."""
    r=np.random.default_rng(12)
    def knot(c,rad,seed):p,q=mesh_of(lambda P:ell(P,c,(rad*1.35,)*3),c-rad*2-.1,c+rad*2+.1,max(.05,rad/3));k=Skin(p,q);k.push(fbm(p,rad*1.5,seed,2)*rad*.3);G.add(k.p,k.q,'bark')
    def grow(a,d,l,rad,depth,up):
        a=np.array(a,float);d=np.array(d,float);d/=np.linalg.norm(d);n=max(4,int(l/.9));pts=[a]
        for i in range(n):d=d+r.normal(0,.13,3)+np.array([0,0,up]);d/=np.linalg.norm(d);pts.append(pts[-1]+d*l/n)
        pts=np.array(pts);ln=bez(pts,n*4);k=len(ln);rr=np.linspace(rad,rad*(.55 if depth else .30),k)*(1+.10*np.sin(np.arange(k)*1.1)+.06*r.normal(0,1,k));G.add(*pipe(ln,rr,9),'bark')
        if depth<=0:
            for j in range(r.integers(2,5)):leaf(pts[-1-j%2],d+r.normal(0,.8,3),r.uniform(1.3,2.3))
            return
        for j in range(2 if depth>1 else r.integers(1,3)):
            i=min(k-1,int((r.uniform(.45,.95) if j else 1.)*(k-1)));e=np.cross(d,r.normal(0,1,3));e/=np.linalg.norm(e);grow(ln[i],d*.75+e*r.uniform(.55,.95),l*r.uniform(.55,.8),rr[i]*.82,depth-1,up);knot(ln[i],rr[i],j)
    def leaf(a,d,l):
        a=np.array(a,float);d=np.array(d,float);d[2]-=.35;d/=np.linalg.norm(d);side=np.cross(d,[0,0,1.]);side/=np.linalg.norm(side)+1e-6;up=np.cross(side,d);st=a+d*.5;G.add(*pipe(bez([a,a+d*.25,st],4),.045,5),'bark');P=[];n,m=9,5
        for i in range(n):
            t=i/(n-1);w=l*.36*np.sin(np.pi*min(1,t*.96+.04))**.75*(1-.25*t);c=st+d*l*t+up*(-.35*l*t*t)
            for u in np.linspace(-1,1,m):P.append(c+side*u*w+up*(abs(u)*w*.35+.05*np.sin(t*20+u*2)*w))
        P=np.array(P);q=np.array([(i*m+j,i*m+j+1,(i+1)*m+j+1,(i+1)*m+j) for i in range(n-1) for j in range(m-1)]);v=np.tile(np.abs(np.linspace(-1,1,m)),n);G.add(np.vstack([P+up*.03,P-up*.03]),np.vstack([q,q[:,::-1]+len(P)]),'leaf',vein=np.tile(v,2))
    c,n=touch(solid,(5.,-1.,20),(2.8,-1.4,4))
    if not grown:
        ln=bez([c-n*.7,c+V3(.7,.1,1.3),c+V3(1.2,.2,3.2),c+V3(2.4,.1,5.)],18);G.add(*pipe(ln,np.linspace(.36,.16,len(ln)),8),'bark')
        for a,b in ((.5,(1.6,.9,1.3)),(.72,(-.9,-.3,1.6)),(.28,(1.1,-.9,.7))):o=ln[int(a*(len(ln)-1))];l2=bez([o,o+V3(*b)*.6,o+V3(*b)*1.1+V3(0,0,.3)],10);G.add(*pipe(l2,np.linspace(.17,.08,len(l2)),7),'bark')
        leaf(ln[-1],(.6,.2,.8),1.1);leaf(ln[-1],(-.5,.4,.8),.9);return
    grow(c-n*.8,(1.0,.15,.55),8.5,.62,3,.03);c2,n2=touch(solid,(-4,-2,20),(-3.2,-2.4,4));grow(c2-n2*.6,(-.75,-.1,.75),5.,.42,2,.02);c3,n3=touch(solid,(-20,-3,3),(-3,-3,3));grow(c3-n3*.4,(-.9,.1,-.25),2.4,.28,1,0.)
    for a in range(5):                                                                             # roots that come up through the scalp
        end=V3(-5.+2.6*a,-5+1.2*a,6.5);t=[touch(solid,c*(1-u)+end*u+V3(0,0,9),V3(0,-2,2))[0] for u in np.linspace(0,1,6)];ln=bez(t,20);G.add(*pipe(ln,np.linspace(.36,.12,len(ln)),8),'bark')
# ---- body: skin on bone, and rags
def body(P):
    B=lambda f,k=None:both(P,f,k);d=ell(P,(0,-1.,131),(14.5,9.5,18));d=su(d,ell(P,(0,1,108),(12.6,8.,14)),5);d=su(d,B(lambda q:cone(q,(3,-2,150),(19,-4.5,147.5),3.4,3.6)),3.4);d=su(d,ell(P,(0,-6.5,146),(12,6,8)),4);d=su(d,cone(P,(0,-2.7,148),(0,-2.4,160),5.5,3.6),2.6)
    d=su(d,B(lambda q:tube(q,[(1.6,4.6,147.6),(9,4.6,149.6),(18.5,-1.8,149.8)],[1.05,.85,1.2],.5)),1.1)                       # collarbones
    def arm(q):
        e=su(ell(q,(20.4,-4,146.4),(5.,5.2,5.)),cone(q,(20,-4,146),(42,-5,134),3.7,2.9),2.2);e=su(e,ell(q,(20.6,-3.6,149.2),(3.,3.,2.4)),1.2);e=su(e,ell(q,(42,-5.6,134),(3.3,3.4,3.3)),1.3);e=su(e,cone(q,(42,-5,134),(62,-1,122.6),3.1,2.05),1.4);return su(e,ell(q,(48,-4,131),(5.5,2.7,3.1),turn(0,30,0)),1.4)
    return su(d,B(arm),2.4)
NONE=('raw','bare','lip','red','beard')
def body_skin(step):
    def f(P):return np.maximum(np.maximum(np.maximum(body(P),np.where(np.abs(P[:,0])<17,P[:,2]-156.5,-9)),np.abs(P[:,0])-61.8),104-P[:,2])
    p,q=mesh_of(f,(-63,-18,103),(63,13,158),step);s=Skin(p,q);x,y,z=s.p.T;log('body',len(p));K=s.stroke;D=np.zeros(len(p),F);w=s.p+np.stack([noise(s.p,5,a)*1.5 for a in (1,2,3)],1);limb=np.abs(x)>19;cd=ridged(np.stack([x*np.where(limb,.35,1.2),y,z*np.where(limb,1.3,.5)],1)+(w-s.p)*.6,3.4,7,3);D+=(smooth01(cd,.6,1.02)-.35)*.42
    for k in (1,-1):
        for i in range(7):D+=K([(k*2.6,143-4.5*i),(k*8,143.8-4.6*i),(k*13.6,140.5-4.9*i)],.75,-.62,.4)
        for i in range(6):D+=s.stroke([(k*2.8,142-4.6*i),(k*8,142.-4.7*i),(k*13.4,138-4.9*i)],.75,-.5,.4,'y',-1)
        for l in ([(24,2,146),(33,0,141),(42,-1,135),(52,1,128),(61,1,123)],[(42,-1,135),(50,-5,131.5),(60,-3,125)]):
            v=np.array(l,F)*V3(k,1,1);v=np.array([s.p[np.argmin(((s.p-a)**2).sum(1))] for a in v]);D+=K(v,.28,-.24,.2,laid=True)
    for h in np.arange(108,150,3.4):D+=.42*np.exp(-((z-h)/.9)**2-(x/1.1)**2)*(y<-4)
    a1,_,who=cells(w,2.2,21);D-=.30*(who>.7)*smooth01(.8-a1,0,.5);raw=(who>.86)*smooth01(.9-a1,0,.35);a1,a2,_=cells(s.p,.7,9);D-=.05*np.exp(-((a2-a1)/.10)**2);D+=fbm(s.p,1.,31,3)*.06
    s.push(D);s.m['cup']=s.cup(6);s.m.update({k:0*x for k in NONE});s.m['raw']=raw.astype(F);return s
def rag(step,grown):
    """An old shirt without sleeves hanging from one shoulder, later a brown waistcoat; both at the end of their days."""
    def f(P):
        x,y,z=P.T;d=su(body(P),ell(P,(0,0,106),(13.2,9.2,12)),4);t=fbm(P,3.,5,3)*1.5+ridged(P*V3(1,1,.4),1.6,8,2)*.7;e=np.minimum(1.5+.05*np.maximum(135-z,0),2.4);k=np.maximum(d-e,-(d-e+.55))
        hole=-(both(P,lambda q:ell(q,(20.5,-3,144.),(8.2 if grown else 7.6,9.5,11.5)))+t*.55);neck=-(ell(P,(0 if grown else -5,5,157),(8.5 if grown else 13,12,19 if grown else 15.5))+t*.4);hem=(97. if grown else 91.5)+t*2.4-z
        k=np.maximum.reduce([k,hole,neck,hem,np.abs(x)-23.])
        if not grown:
            for c,r in (((6,9,122),2.6),((-8,8,113),3.3),((3,-9,128),4.),((-9,-8,117),2.4),((10,4,106),2.6)):k=np.maximum(k,-(ell(P,c,(r,6,r*1.5))+t*.45))
        return k
    p,q=mesh_of(f,(-25,-20,86),(25,18,160),step);s=Skin(p,q);x,y,z=s.p.T;log('rag',len(p));r=smooth01(ridged(np.stack([x*.9,y*.8,z*.35],1)+noise(s.p,7,3)[:,None]*2,4.2,6,2),.55,1.);D=r*.85*(1-smooth01(z,128,150))+fbm(s.p,4,2,3)*.3
    if grown:D-=.5*np.exp(-((x-.5)/.14)**2)*(y>3)*(z<138);D+=.3*np.exp(-(np.maximum(np.abs(np.abs(x)-7.5)-2.6,0)/.12)**2-(np.maximum(np.abs(z-108)-.6,0)/.12)**2)*(y>3)
    s.push(D);s.m['cup']=s.cup(6);return s
def trousers(step):
    def f(P):
        t=fbm(P,2.6,15,3)*1.5+ridged(P*V3(1,1,.4),1.4,8,2)*.6;d=both(P,lambda q:su(cone(q,(9.8,0,96),(10,2,52),8.8,6.7),cone(q,(10,2,52),(10,-2.4,13),6.6,5.9),3),1.6);d=su(d,ell(P,(0,0,99),(15,10,8)),4);k=np.maximum(np.maximum(d,P[:,2]-106),np.where(P[:,0]>0,11.,17.)+t*2.3-P[:,2])
        for c,r in (((10,8,54),(3.6,4,3.2)),((-13,5,71),(2.4,4,3.4))):k=np.maximum(k,-(np.maximum(ell(P,c,r)+t*.4,-(d+1.2))))
        return k
    p,q=mesh_of(f,(-20,-14,7),(20,13,108),step);s=Skin(p,q);x,y,z=s.p.T;r=smooth01(ridged(np.stack([x*.5,y*.5,z*1.3+noise(s.p,7,3)*3],1),4.6,6,2),.55,1.);s.push(r*(.75*np.exp(-((z-50)/8)**2)+.8*np.exp(-((z-20)/8)**2)+.25)+fbm(s.p,5,2,3)*.4);s.m['cup']=s.cup(6);return s
def shank(step,k):
    p,q=mesh_of(lambda P:np.maximum(np.maximum(cone(P,(10,1.6,30),(10,-2.6,8),4.4,2.9),P[:,2]-28),7-P[:,2]),(4,-8,6),(16,8,30),step);s=Skin(p*V3(k,1,1),q[:,::k]);s.push((smooth01(ridged(s.p*V3(1.2,1,.4),2.6,7,3),.6,1.)-.35)*.35);s.m['cup']=s.cup(5);s.m.update({n:0*s.p[:,0] for n in NONE});return s
def boot(step,k):
    def f(P):
        d=ell(P,(10,-3.6,5.6),(4.6,6.,5.6));d=su(d,ell(P,(11,8.6,4.4),(5.,10.4,4.1)),3);d=su(d,cone(P,(10,-3.2,7),(10,-2.4,17),4.9,5.3),2.2);d=np.maximum(np.maximum(d,1.2-P[:,2]),P[:,2]-16.5-fbm(P,3,3,2)*1.2);sl=np.maximum(su(nrm((P-V3(11.1,8.4,0))*V3(1/5.5,1/11.,0))*5.5-5.5,nrm((P-V3(10.2,-4.6,0))*V3(1/4.7,1/5.4,0))*4.7-4.7,2.),np.maximum(-P[:,2],P[:,2]-1.6));return np.minimum(d,sl)
    p,q=mesh_of(f,(3,-12,-1),(18,22,19),step);s=Skin(p*V3(k,1,1),q[:,::k]);x,y,z=s.p.T;s.push(fbm(s.p,2.4,4+k,3)*.24+.5*smooth01(ridged(np.stack([x*.4,y*.5,z*1.4],1),3.2,6,2),.6,1)*np.exp(-((z-11)/4)**2)-.16*np.exp(-((y-10+.02*(np.abs(x)-11)**2)/.16)**2)*(z>1.7));s.m['cup']=s.cup(5);return s
def mats(grown):
    leaf=Mat('hr_leaf');v=leaf.attr('vein');c=leaf.mix(leaf.noise(.8,4),(.045,.115,.022),(.115,.20,.040));c=leaf.mix(leaf.ramp(v,.0,.10,.8,0),c,(.24,.30,.09));c=leaf.mix(leaf.ramp(leaf.noise(.5,4),.62,.70),c,(.20,.13,.035));leaf.done(c,.48,0.,leaf.bump(leaf.noise(.25,4),.02))
    s=Mat('hr_bark');n=s.noise(.5,6,.7,warp=.5);c=s.mix(s.ramp(n,.35,.65),(.075,.045,.022),(.27,.185,.095));c=s.mix(s.mul(s.ramp(s.noise(1.8,5),.56,.66),.7),c,(.13,.16,.065));c=s.mix(s.ramp(s.edge(.08),.02,.2),c,(.36,.26,.15));s.done(c,.85,0.,s.bump(s.cell(.22,'DISTANCE_TO_EDGE'),.05,s.bump(n,.08)))
    h=Mat('hr_hair');h.done(h.mix(h.noise(1.2,3),(.30,.23,.19),(.12,.085,.07)),.55);rags=lambda name,a,b,stain:cloth(name,a,b,weave=.13,stain=stain,dirt=.95,rough=.93)
    return {'leaf':leaf.m,'bark':s.m,'hair':h.m,'rag':rags('hr_rag',(.085,.050,.030),(.030,.019,.013),(.050,.040,.018)) if grown else rags('hr_rag',(.165,.150,.115),(.075,.066,.048),(.10,.060,.030)),'trouser':rags('hr_trouser',(.075,.068,.050),(.030,.027,.020),(.060,.040,.022)),'boot':leather('hr_boot',(.075,.046,.026),(.024,.015,.010),.72),'steel':metal('hr_steel',(.42,.38,.32),(.07,.055,.042),.33,worn=.55,rusty=.3),
     'tooth':bone('hr_tooth',(.36,.36,.20),(.10,.09,.035)),'gum':wet_flesh('hr_gum'),'eye':eye_mat('hr_eye',((.10,.24,.02),(.30,.55,.06)) if grown else ((.50,.36,.02),(.78,.66,.08)),(.30,.36,.16) if grown else (.46,.37,.17),(.30,.10,.05),pupil=.985,edge=.80 if grown else .86,rough=.05)}
if __name__=='__main__':
    A=sys.argv[sys.argv.index('--')+1:];Q=float(A[0]);SIZE=int(A[1]);grown='grown' in A;g=Person('harold_grown' if grown else 'harold',SIZE);m=mats(grown);skin=ghoul('hr_skin',grown)
    f=talk.Face(line,2.8,8.8,(-1.2,-2.),15.,.62,[(EYE,ER,34,30),(None,0,0,0)],3.2,.95,.55);f.under=6.
    s=sculpt(.075*Q);x,y,z=s.p.T;keep=np.clip(np.exp(-((z-line(x))/1.5)**2)*(np.abs(x)<4.)*(y>3)+np.exp(-((nrm(s.p-V3(*EYE))-ER)/.7)**2)*(y>5)+.8*np.exp(-(gone(s.p)[0]/.6)**2)+.5*(y>4)*(z>-13),0,1)
    g.head(s,skin,f,place,14500,keep,[lambda a,b:a[0]*b[0]<=0 and a[1]<-3],label=pieces())
    T=Teeth(line,2.45,8.0,(.40,.25,.88),9,8,13,((3,0),(6,1),(1,1),(7,0)),3.);rows=[]
    for l in (0,1):k=T.skin(l);rows.append((k.p,k.q,k.m,m['tooth'],1300,l));k=T.gum(l);rows.append((k.p,k.q,k.m,m['gum'],500,l))
    p,q,a=ball(EYE,ER,(.12,1,-.05));rows.append((p,q,a,m['eye'],700,0));g.mouth(rows)
    hs=both_hands(.12*Q,.84,1.,61.,1.6,lambda s,k:(smooth01(ridged(s.p,1.2,7,3),.6,1.)-.35)*.10);arms=('Pelvis','Spine','Clavicle','UpperArm','Forearm','Hand','Neck')
    for h in hs:h.m.update({k:0*h.p[:,0] for k in NONE})
    BP,BW=g.soft('body',[(body_skin(.22*Q),skin.m,9000,lambda o:dress(o,.8,4,arms,pit=(128,140))),*((h,skin.m,3000,lambda o:dress(o,1.,2,('Hand','Forearm','Finger','Thumb'))) for h in hs),*((shank(.2*Q,k),skin.m,350,lambda o:dress(o,1.,2,('Calf','Foot'))) for k in (1,-1))],SIZE,.3,3.)
    g.soft('rags',[(rag(.19*Q,grown),m['rag'],8500,lambda o:even(o,carry(points(o),BP,BW),3)),(trousers(.2*Q),m['trouser'],6500,lambda o:dress(o,1.,5,('Pelvis','Thigh','Calf'))),*((boot(.2*Q,k),m['boot'],1500,lambda o:dress(o,1.,2,('Foot','Toe'))) for k in (1,-1))],SIZE,.35,5.)
    G=hair();branch(G,grown);G.rows=[(place(p),q,a,l,d) for p,q,a,l,d in G.rows];n=[]
    for t in np.linspace(0,2*np.pi,60):h=152.5-3.2*np.cos(t);n.append(touch(lambda P:body(P)-.35,V3(np.sin(t)*30,-2+np.cos(t)*30,h),V3(0,-2,h))[0])   # the ring he wears round his neck
    n=np.array(n[:-1])
    for _ in range(40):n=np.stack([n,(np.roll(n,1,0)+np.roll(n,-1,0))/2]).mean(0)                    # it hangs in one easy curve
    n=n+(n-n.mean(0))/nrm(n-n.mean(0))[:,None]*.8;n=[*n,n[0]];G.add(*pipe(n,.30,10,caps=False),'steel')
    if grown:
        for h in (104,110,116,122,128):c,nn=touch(lambda P:body(P)-2.2,(0,40,h),(0,0,h));G.add(*lathe(rounded([(.001,-.1),(.7,-.1),(.7,.2),(.001,.25)],.06),c,nn,14),'steel')
    def bind(i,p,mat):
        if mat!='steel':return {'Bip01 Head':1.}
        return {'Bip01 Spine2':.5,'Bip01 Neck1':.5} if p[:,2].mean()>145 else 'rigid'
    g.hard('growth',G,m,bind,lambda n,p:.55 if n<200 else .4 if n<1500 else .2,SIZE//2,.05,2.,BP,BW,8);g.write()
