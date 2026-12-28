"""The Lieutenant's head, in its own centimetres: 0,0,0 is behind the bridge of the nose, his right (the machine eye) is +x."""
from kit import *
MOUTH_Z=-8.6
def lipline(x): return MOUTH_Z-.014*x*x          # corners drag down
def solid(P):
    x,y,z=P.T;B=lambda f,k=None:both(P,f,k)
    d=ell(P,(0,-3.5,5.6),(11.6,13.2,11.))                                   # low broad skull
    d=su(d,ell(P,(0,3.4,8.2),(10.4,9.,6.4)),3)                               # forehead
    d=su(d,ell(P,(0,1.5,-7.5),(12.4,10.8,10.4)),4)                          # the great lower face
    d=su(d,B(lambda q:ell(q,(9.4,.5,-9.),(4.2,7.4,8.4),turn(0,-6,0))),4.5) # chewing muscle
    d=su(d,ell(P,(0,6.6,-14.8),(12.2,9.2,6.4)),3.6)                         # chin like a shovel
    d=su(d,B(lambda q:ell(q,(4.8,11.2,-14.8),(4.6,4.2,4.2))),3)
    d=su(d,ell(P,(0,10.2,-6.),(7.6,4.4,5.2)),2.6)                          # muzzle
    d=su(d,B(lambda q:tube(q,[(4.2,11.6,-1.6),(8.4,9.2,-1.2),(11,4,-.4)],[2.2,2.8,2.4],1)),2.4) # cheekbones
    d=su(d,B(lambda q:ell(q,(9.2,8.,-7.4),(3.4,4.2,5.4),turn(0,14,0))),2.4) # hanging cheeks
    d=ss(d,B(lambda q:ell(q,(5.3,14.2,2.1),(3.7,3.9,2.5))),1.6)            # eye hollows
    d=su(d,tube(P,bez([(1.,12.7,3.9),(4.6,13.1,4.5),(8.4,10.3,4.5),(11.,5,3.4)],16),1.7,1),2.6)            # the brow the plate is bolted to
    d=su(d,tube(P,bez([(-.6,13.6,3.3),(-4.4,14.,4.15),(-8.2,11.4,5.),(-11.2,5.2,3.8)],16),1.95,1),2.2)       # the other glares: low, and lower still at the nose
    d=su(d,ell(P,(0,12.2,5.6),(2.4,2.,2.6)),1.5)                           # knot between the brows
    # broad flat nose
    d=su(d,tube(P,[(0,12.2,3.4),(0,13.4,.6),(0,15.,-2.2)],[2.1,2.4,2.8],1.2),1.6)
    d=su(d,ell(P,(0,15.2,-2.7),(3.3,2.2,2.)),.9);d=su(d,B(lambda q:ell(q,(4.,13.4,-3.),(2.3,2.4,1.8),turn(0,0,-22))),.9)
    d=ss(d,B(lambda q:ell(q,(2.3,15.,-4.3),(1.45,1.7,1.),turn(18,0,-14))),.45)
    # lips round a snarl that never closes over the teeth
    l=lipline(x);wide=9.
    up=bez([(-wide,7.9,lipline(wide)),(-5.6,11.9,lipline(5.6)+1.5),(-2,13.6,lipline(2)+1.6),(2,13.6,lipline(2)+1.6),(5.6,11.9,lipline(5.6)+1.5),(wide,7.9,lipline(wide))],30)
    lo=bez([(-wide,7.9,lipline(wide)),(-5.6,11.5,lipline(5.6)-1.4),(-2,13.,lipline(2)-1.7),(2,13.,lipline(2)-1.7),(5.6,11.5,lipline(5.6)-1.4),(wide,7.9,lipline(wide))],30)
    d=su(d,tube(P,up,1.05,.4),1.);d=su(d,tube(P,lo,1.55,.4),1.9)
    slot=np.abs(z-l)-np.clip(.95*(1-(np.abs(x)/8.4)**4),-2,2);slot=np.maximum(np.maximum(slot,np.abs(x)-8.5),-(y+1))
    cave=ell(P,(0,4.6,MOUTH_Z-.3),(8.,7.6,3.4))
    d=ss(d,slot*.8,.35);d=ss(d,cave,.5)
    # left eye (-x): heavy lids over a ball; the right one is behind glass
    ball=nrm(P-V3(-5.2,9.6,1.7))-2.35
    lids=np.maximum(ball,-(nrm(P-V3(-5.2,9.6,1.7))-1.98))
    slit=np.abs(z-(1.65+.05*(x+5.2)-.035*(x+5.2)**2*np.sign(z-1.65)))-.38*np.clip(1-((x+5.2)/2.2)**2,-1,1)
    lids=ss(lids,np.maximum(slit,-(y-9.6)),.18);inner=nrm(P-V3(-5.2,9.6,1.7))-1.98
    left=x<0
    dl=su(d,lids,.7);dl=ss(dl,np.maximum(inner,-(y-6)),.1);dl=ss(dl,np.maximum(slit,np.maximum(np.abs(x+5.2)-2.3,-(y-9.6))),.18)
    d=np.where(left,dl,d)
    # the one ear, a torn cauliflower
    ear=su(ell(P,(-12.6,-2.6,1.),(1.,2.6,4.),turn(0,8,-24)),tube(P,bez([(-12.2,-.6,-2.4),(-13.4,-1.2,1.2),(-13.8,-2.8,4.4),(-14.4,-5.2,3.2),(-14.,-5.4,-.6),(-12.8,-3.4,-3.)],20),.75,.4),.5)
    ear=ss(ear,ell(P,(-14.3,-2.4,.6),(1.3,1.5,2.3),turn(0,8,-24)),.5);d=su(d,ear,.8)
    # room behind the glass eye
    e=V3(7.4,13.2,.9);k=V3(.30,.95,-.04);k=k/np.linalg.norm(k);h=(P-e)@k;q=nrm(P-e-h[:,None]*k);d=ss(d,np.maximum(q-4.6,-(h+2.6)),.25)
    # neck and the cords that hold such a head
    neck=cone(P,(0,-6,-6),(0,-13,-30),10.6,14.6);d=su(d,neck,4)
    d=su(d,B(lambda q:cone(q,(9.5,-6,-5),(4.5,-1,-28),2.6,2.2)),2.4)
    return d
def sculpt(step):
    f=lambda P:np.maximum(solid(P),-(P[:,2]+27))
    p,q=mesh_of(f,(-17,-28,-28),(17,20,18),step);s=Skin(p,q);log('head',len(p));x,y,z=s.p.T
    s.smooth(2,.5)
    front=smooth01(s.n[:,1],-.1,.4)
    # broad lumps, so that no side is the other's mirror
    s.push(fbm(s.p,6.5,3,2)*.42+fbm(s.p,2.6,5,2)*.16*front)
    K=lambda *a,**k:s.stroke(*a,**k)
    D=np.zeros(len(s.p),F)
    # brow, frown and forehead folds
    for sx in (1,-1):
        D+=K([(sx*.8,7.6),(sx*1.3,5.4),(sx*1.1,3.4)],.34,.55);D+=K([(sx*2.3,8.),(sx*2.9,6.2),(sx*2.6,4.4)],.28,.32)
        D+=K([(sx*2.9,-1.8),(sx*5.4,-4.4),(sx*9.2,-7.4),(sx*10.6,-12.)],.62,1.05,.5)      # from the nose round the mouth
        D+=K([(sx*4.6,-1.6),(sx*7.2,-3.4),(sx*9.6,-7.)],.38,.42)
        D+=K([(sx*8.8,-10.),(sx*9.2,-12.8),(sx*8.,-15.6)],.45,.5,.5)
        D+=K([(sx*2.4,-12.3),(sx*4.6,-13.2),(sx*6.2,-12.4)],.36,.3)
        for i,(a,b) in enumerate(((-.9,.2),(-1.5,.1),(-2.2,-.2))):D+=K([(sx*3.1,a+.1),(sx*5.2,a-.4-.2*i),(sx*7.6-.2*i,a+b+.6)],.2,.24)
        for i in range(4):D+=K([(sx*(7.4+.2*i),1.4-.7*i),(sx*(8.8+.1*i),1.6-1.1*i),(sx*10,1.7-1.6*i)],.17,.2)
        for i in range(5):D+=K([(sx*(1.+i*1.2),-5.6+.1*i),(sx*(1.2+i*1.25),-6.9-.1*i)],.16,.13,ends=True)
    for i,h in enumerate((8.3,9.8,11.2,12.4)):D+=K([(-8.2+.4*i,h-1.4),(-4,h-.1+.2*np.sin(i)),(0,h-.5),(4,h+.15),(8.2-.5*i,h-1.3)],.3,.42-.05*i)
    D+=K([(-3.4,-11.7),(0,-12.2),(3.4,-11.7)],.55,.55)
    # chin and jowls: many short level wrinkles, as on an elephant
    r=np.random.default_rng(4)
    for _ in range(58):
        cx=r.uniform(-7.5,7.5);cz=r.uniform(-18,-11.6);w=r.uniform(.9,2.6);D+=K([(cx-w,cz-r.uniform(-.1,.35)),(cx,cz+r.uniform(-.1,.15)),(cx+w,cz-r.uniform(-.1,.35))],r.uniform(.1,.17),r.uniform(.07,.17))
    for _ in range(30):
        sx=r.choice([-1,1]);cx=sx*r.uniform(6.,10.5);cz=r.uniform(-9,-1);l=r.uniform(.8,2.);D+=K([(cx-sx*l*.5,cz+l),(cx,cz),(cx+sx*l*.3,cz-l)],r.uniform(.1,.16),r.uniform(.06,.15))
    D+=smooth01(-z,16,20)*(ridged(s.p*np.array([1,1,.35],F),2.6,71,2)-.75)*-.5
    # cracked hide: plates on brow, temples and scalp, fading towards mouth and lids
    w=s.p+np.stack([noise(s.p,1.7,a)*.35 for a in (1,2,3)],1);f1,f2,who=cells(w,1.35,7);e=f2-f1
    hide=np.clip(smooth01(z,2.8,6.5)+.75*smooth01(np.abs(x),6.5,9.5)*smooth01(z,-12,-4)+.5*smooth01(-y,-2,4),0,1)*(1-smooth01(z,11.5,14)*0)
    s.m['hide']=hide;D+=hide*(-.13*np.exp(-(e/.11)**2)+.07*(who-.5))
    f1,f2,_=cells(s.p,.62,9);D+=(1-.5*hide)*(-.035*np.exp(-((f2-f1)/.09)**2))
    D+=fbm(s.p,.9,31,3)*.05
    # the crown is gone: a ragged edge of scalp round bare bone
    ang=np.arctan2(x,y-(-3.));rim=10.9+1.1*np.sin(ang*3+.6)+.6*np.sin(ang*7+2)+fbm(s.p,2.2,41,3)*1.5
    bare=smooth01(z-rim,-.12,.22);lip=np.exp(-((z-rim+.55)/.5)**2)
    s.m['bare']=bare;D=D*(1-bare)-.42*bare+.42*lip*(s.n[:,2]>.05)
    bone=ridged(s.p,3.2,55,3);D+=bare*(fbm(s.p,1.6,57,3)*.08-.10*smooth01(bone,.9,1.05))
    sut=K([(-3.2,-9),(-1.2,-4),(-2.4,0),(.2,4.6)],.12,.16,.2,axis='z');D+=sut*bare
    s.push(D);s.m['cup']=s.cup(7);return s
def tooth(P,at,w,t,h,lean=0,up=True):
    """A stained peg: broad edge, narrow neck."""
    q=(P-V3(*at))@turn(0,lean,0);s=1 if up else -1;k=np.clip(q[:,2]*s/h,-.2,1.2);r=np.stack([w*(1-.28*k),t*(1-.15*k)],1)
    d=(((np.abs(q[:,0])/r[:,0])**3+(np.abs(q[:,1])/r[:,1])**3)**(1/3)-1)*min(w,t);return su(np.maximum(d,-(q[:,2]*s)-.05),np.maximum(d,q[:,2]*s-h),.12) if False else -su(-d,-(np.abs(q[:,2]*s-h/2)-h/2),.25)
def teeth(lower):
    r=np.random.default_rng(12 if lower else 5);out=[]
    n=8
    for i in range(n):
        a=(i-(n-1)/2)/((n-1)/2);x=a*7.1;y=12.6-4.6*abs(a)**2.3;w=r.uniform(.78,1.02)*(1-.18*abs(a));h=r.uniform(2.,2.8)*(1-.2*abs(a))
        if lower:out.append(((x+.45,y-.5,lipline(x)-.75-h*.45+r.uniform(-.1,.25)),w,.55,h,r.uniform(-9,9),True))   # grows up from the gum
        else:out.append(((x,y,lipline(x)+.9+h*.35),w,.55,h,r.uniform(-7,7),False))
    return out
def teeth_skin(lower,step=.12):
    T=teeth(lower);sk=[]
    for i,t in enumerate(T):
        f=lambda P:tooth(P,*t[:4],lean=t[4],up=t[5]);a=np.array(t[0]);p,q=mesh_of(f,a-3.2,a+3.2,step);s=Skin(p,q);s.push(fbm(s.p,.5,i+90,3)*.05+fbm(s.p*np.array([4,4,.8],F),.9,i,2)*.03);z=(s.p[:,2]-a[2])*(1 if t[5] else -1);s.m={'root':1-np.clip(z/t[3],0,1),'who':np.full(len(p),(i*.37)%1)};sk.append(s)
    n=0;ps,qs,ms=[],[],{'root':[],'who':[]}
    for s in sk:
        ps.append(s.p);qs.append(s.q+n);n+=len(s.p)
        for k in ms:ms[k].append(s.m[k])
    s=Skin(np.concatenate(ps),np.concatenate(qs));s.m={k:np.concatenate(v) for k,v in ms.items()};return s
def gums(lower,step=.18):
    s=-1 if lower else 1
    line=[(x,12.0-4.8*abs(x/7.4)**2.3-(.5 if lower else 0),lipline(x)+s*2.05) for x in np.linspace(-7.6,7.6,15)]
    def f(P):
        d=tube(P,line,1.05,.3)
        if lower:d=su(d,ell(P,(0,5.6,MOUTH_Z-1.9),(4.4,6.4,1.25)),.8)       # the tongue lies between
        return d
    p,q=mesh_of(f,(-10,-4,MOUTH_Z-7),(10,16,MOUTH_Z+6),step);k=Skin(p,q);k.push(fbm(k.p,.8,77,3)*.09);k.m={'wet':smooth01(k.p[:,1],2,9)};return k
def paint(s):
    """Where the lips, the raw flesh round the metal and the blood are."""
    x,y,z=s.p.T;l=lipline(x);s.m['lip']=np.exp(-((np.abs(z-l)-1.4)/.95)**2)*smooth01(9.6-np.abs(x),0,1.6)*smooth01(y,6,9)
    e=V3(7.4,13.2,.9);d=nrm(s.p-e);raw=smooth01(8.8-d,0,2.4)*(x>1.5);raw=np.maximum(raw,np.exp(-((x-3.6-.1*(z-2))/.8)**2)*smooth01(y,4,8)*smooth01(z,-7,-4)*(1-smooth01(z,8,9.5)))
    raw=np.maximum(raw,.9*np.exp(-(nrm(s.p-V3(-5.2,11.6,1.6))/2.3)**2));raw=np.maximum(raw,s.m['bare']*0+np.exp(-((s.m['bare']-.4)/.35)**2)*.9*(s.m['bare']>.02));s.m['raw']=np.clip(raw,0,1)
def eyeball(r=1.93):
    c=V3(-5.2,9.6,1.7);n=48;a=np.linspace(0,np.pi,25);from gear import lathe;d=V3(.10,1,-.06);d/=np.linalg.norm(d);p,q=lathe([(max(r*np.sin(t),.001),r*np.cos(t)) for t in a[::-1]],c,d,n);return p,q,{'front':((p-c)@d)/r}
