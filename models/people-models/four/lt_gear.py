"""What is bolted to the Lieutenant's head. Same centimetres as lt_head."""
from kit import *; from gear import *; import lt_head as H
EYE=V3(7.4,13.2,.9); LOOK=V3(.30,.95,-.04); LOOK=LOOK/np.linalg.norm(LOOK)
def surface(P):return H.solid(P)
def shell(region,out,inn,lo,hi,step=.16,k=.18):
    """A plate that follows the flesh, cut out by ``region``."""
    f=lambda P:si(si(surface(P)-out,-(surface(P)-inn),k),region(P),k);return mesh_of(f,lo,hi,step)
def drop(p,towards,far=30.):
    """Where a line from outside meets the skin."""
    p=np.asarray(p,F);t=np.asarray(towards,F)-p;t/=np.linalg.norm(t);x=p[None].copy()
    for _ in range(80):
        d=surface(x);x=x+t*d[:,None]*.6
        if abs(d[0])<.02:break
    e=.1;g=np.array([surface(x+e*np.eye(3,dtype=F)[i])[0]-surface(x-e*np.eye(3,dtype=F)[i])[0] for i in range(3)]);return x[0],g/np.linalg.norm(g)
def make():
    G=Parts();E,L=EYE,LOOK
    # the plate over temple, cheekbone and brow
    def area(P):
        x,y,z=P.T;poly=np.maximum.reduce([-(x-3.9-.10*(z-2)),z-(8.2-.16*(x-4)),-(z+5.6+.22*(x-6)),-(y+3.4+.2*z),(.55*x-.4*z)-9.6]);h=(P-E)@L;ring=nrm(P-E-h[:,None]*L);return np.maximum(poly,4.7-ring)
    p,q=shell(area,.75,-.25,(2,-7,-10),(17,18,11));G.add(p,q,'plate')
    for a in ((5.0,14,7.4),(8.,12,6.9),(11.3,8,6.2),(13.,2,5.6),(13.5,-1.8,4.4),(14,-2.4,.6),(13.8,-1.6,-3.2),(12.6,3.6,-5.2),(10.6,8.6,-5.4),(14,3.4,.4)):
        s,n=drop(np.array(a)*1.6,(a[0]*.4,0,a[2]*.8));G.add(*rivet(s+n*.72,n,.36,.24),'steel')
    # raw flesh swells round the plate
    # eyepiece: a stepped brass barrel, a dark ring, a ring of studs and the red glass
    b=rounded([(5.0,-3.4),(5.0,-.5),(5.5,-.2),(5.5,.5),(5.25,.85),(4.7,1.25),(4.35,1.25),(4.25,.75),(3.75,.75),(3.65,.35),(3.55,-.2)],.16);G.add(*lathe(b,E,L,72),'brass')
    G.add(*lathe(rounded([(5.35,-1.5),(5.75,-1.4),(5.75,-.75),(5.35,-.65)],.1),E,L,72),'iron')
    G.add(*lathe(rounded([(3.95,.70),(3.95,.98),(3.72,1.02),(3.62,.7)],.06),E,L,72),'iron')
    R=frame(L)
    for i in range(8):
        a=np.radians(i*45+22);G.add(*rivet(E+R@np.array([np.cos(a)*5.0,np.sin(a)*5.0,1.0]),R@np.array([np.cos(a)*.35,np.sin(a)*.35,1]),.27,.16,10),'steel')
    a=np.linspace(0,1.02,10);p,q=lathe([(max(3.62*np.sin(t*np.pi/2/1.02),.001),-.25+1.0*np.cos(t*np.pi/2/1.02)) for t in a[::-1]],E,L,64);c=(p-E)@R;G.lens=(p,q,np.stack([c[:,0],c[:,1]],1)/3.62)
    # the graduated arc that sets the focus, above and inside
    p,q=lathe(rounded([(5.4,.1),(7.5,.1),(7.5,.42),(5.4,.42)],.07),E,L,40,arc=(66,158));G.add(p,q,'brassdial')
    cap=[]                                       # its two cut ends are closed by small stops
    for d in (66,158):
        a=np.radians(d);G.add(*block(E+R@np.array([np.cos(a)*6.45,np.sin(a)*6.45,.26]),(1.15,.2,.3),.08,(R@turn(0,0,d)).astype(F)),'iron')
    for i,d in enumerate(np.linspace(72,152,17)):
        a=np.radians(d);l=.75 if i%4==0 else .4;G.add(*block(E+R@np.array([np.cos(a)*(7.35-l/2),np.sin(a)*(7.35-l/2),.44]),(l/2,.05,.035),.015,(R@turn(0,0,d)).astype(F)),'black')
    a=np.radians(104);G.add(*block(E+R@np.array([np.cos(a)*6.3,np.sin(a)*6.3,.62]),(1.3,.12,.10),.05,(R@turn(0,0,104)).astype(F)),'steel')
    # the hinge and its little motor on the temple
    S=V3(15.2,5.2,1.0)
    G.add(*block(S,(1.5,2.0,2.3),.3),'iron');G.add(*block(S+V3(.9,.2,0),(1.2,1.3,1.5),.2),'brass')
    for z in (-2.9,2.9):
        G.add(*lathe(rounded([(0.001,-1.),(1.35,-1.),(1.35,1.),(0.001,1.)],.2),S+V3(.2,.2,z),(0,0,1),28),'steel')
        G.add(*lathe(rounded([(1.36,-.3),(1.6,-.3),(1.6,.3),(1.36,.3)],.1),S+V3(.2,.2,z),(0,0,1),28),'brass')
    G.add(*lathe(rounded([(.001,-5.2),(.42,-5.2),(.42,5.4),(.001,5.4)],.1),S+V3(.2,.2,0),(0,0,1),16),'steel')
    for z in (-1.1,1.1):G.add(*pipe(bez([S+V3(-.2,1.8,z),S+V3(-1.4,4.4,z*.9),E+V3(5.0,-.8,z*1.0)],16),.52,12),'steel')
    G.add(*block((14.,1.9,1.),(1.,2.,1.5),.2),'iron')
    for y,z in ((3.6,1.8),(3.6,-1.8),(6.9,1.8),(6.9,-1.8)):G.add(*rivet((16.62,y,1+z*.6),(1,0,0),.24,.18,8),'steel')
    # cables: a twisted pair looping up into the skull, thin leads hanging to the jaw
    up=bez([S+V3(.2,.2,4.8),(16.6,4.6,9.4),(17.6,3.4,13.6),(15.4,2.,17.2),(11.8,1.4,16.8),(9.2,1.2,14.2),(8.4,1.,11.6)],90)
    t=np.gradient(up,axis=0);t/=np.linalg.norm(t,axis=1,keepdims=True);u=np.cross(t,[0,1.,0]);u/=np.linalg.norm(u,axis=1,keepdims=True);v=np.cross(t,u);a=np.linspace(0,2*np.pi*7,len(up))[:,None]
    for k,m in ((0,'rubber'),(np.pi,'wirered')):G.add(*pipe(up+(u*np.cos(a+k)+v*np.sin(a+k))*.36,.36,10),m)
    for i in range(0,90,22):G.add(*lathe(rounded([(.78,-.3),(.86,-.3),(.86,.3),(.78,.3)],.05),up[min(i+3,89)],t[min(i+3,89)],18),'steel')
    r=np.random.default_rng(3)
    for i,m in enumerate(('rubber','wirered','rubber','wirebrass')):
        x=15.4-.5*i;y=6.4-1.1*i;e=V3(13.2-.5*i,3.6-1.2*i,-9.5-1.5*(i%2));G.add(*pipe(bez([(x,y,-2.6),(x+1.1,y+.3,-5.2),(x+.2+.6*r.random(),y+.5,-7.6),e],26),.2,8),m)
    # port on top of the skull and the bolted bone plates round it
    top=V3(3.4,3.2,16.4);ax=V3(.16,.22,1)
    G.add(*lathe(rounded([(2.5,-1.8),(2.5,-.1),(2.15,.25),(2.0,.3),(1.95,1.9),(1.75,2.05),(1.35,2.05),(1.25,1.8),(1.2,.2),(.001,.1)],.12),top,ax,36),'iron')
    G.add(*lathe(rounded([(2.02,.7),(2.22,.75),(2.22,1.15),(2.02,1.2)],.07),top,ax,36),'brass')
    for i in range(6):
        a=np.radians(60*i);Rm=frame(ax);G.add(*rivet(top+Rm@np.array([np.cos(a)*2.27,np.sin(a)*2.27,.14]),ax,.2,.13,8),'steel')
    for c,h,rz in (((-3.6,2.6,15.),(2.4,1.7),14),((-1.2,-5.4,16.),(2.8,2.0),-8),((6.4,-4.4,14.),(1.7,2.3),22)):
        Rz=turn(0,0,rz);reg=lambda P,c=c,h=h,Rz=Rz:(lambda q:np.maximum(np.abs(q[:,0])-h[0],np.abs(q[:,1])-h[1]))((P-V3(*c))@Rz)
        f=lambda P:si(si(surface(P)+.05,-(surface(P)+.75),.12),np.maximum(reg(P),-(P[:,2]-8)),.15);p,q=mesh_of(f,(c[0]-4,c[1]-4,9),(c[0]+4,c[1]+4,20),.14);G.add(p,q,'steelplate')
        for sx in (-1,1):
            for sy in (-1,1):
                w=V3(*c)+Rz@V3(sx*(h[0]-.4),sy*(h[1]-.4),0);s,n=drop((w[0]*1.2,w[1]*1.2,26),(w[0],w[1],w[2]-3));G.add(*rivet(s-n*.05,n,.2,.13,8),'iron')
    # bristles of broken wire where the plates end
    for (cx,cy,cz),nn,sp in (((7.2,-2.6,14.),26,1.),((-6.4,-2.,14.),22,.9),((-7.6,3.,12.8),9,.6)):
        for i in range(nn):
            b=V3(cx,cy,cz)+r.normal(0,.55,3)*V3(1,1,.3);d=V3(cx*.09,cy*.05-.12,1)+r.normal(0,.30,3);l=r.uniform(1.6,4.2)*sp;G.add(*pipe(bez([b,b+d*l*.5,b+d*l+V3(cx*.05,-.25,-.15)*l*.6],7),np.linspace(.075,.035,7*1 if False else len(bez([b,b+d*l*.5,b+d*l],7))),5),'black' if r.random()<.7 else 'steel')
    # the strap that holds it all: from the plate over the crown side, past the ear to the corner of the mouth
    def band(P):
        x,y,z=P.T;d=np.abs((y-(1.2+(3.4-z)*.60))*.86)-.62;return np.maximum.reduce([d,x+3.,z-3.6,-(z+9.4)])
    p,q=shell(band,.42,-.1,(-16,-6,-11),(-2,15,11),.13,.12);G.add(p,q,'strap')
    def round_(P):
        x,y,z=P.T;return np.maximum.reduce([np.abs(z-(1.6+3.6*np.exp(-((y+3.)/5.4)**2)))-.8,y-2.2,-(x+30)])
    p,q=shell(round_,.46,-.1,(-17,-20,-4),(17,4,7),.16,.12);k=Skin(p,q);G.add(k.p,k.q,'strap')
    for y,z in ((8.3,-8.4),(1.6,2.7)):
        s,n=drop((-24,y+3,z),(-4,y-.6,z));R_=frame(n);G.add(*lathe(rounded([(1.15,-.4),(1.15,.55),(.8,.75),(.001,.75)],.12),s,n,22),'iron');G.add(*rivet(s+n*.72,n,.36,.24),'steel')
    # hearing gear where the ear passage was
    ea=V3(-13.5,-2.2,.7);G.add(*lathe(rounded([(1.55,-1.2),(1.55,.4),(1.2,.7),(.85,.7),(.7,.2),(.001,.15)],.1),ea,(-1,.12,.05),26),'iron')
    for i in range(6):a=np.radians(i*60);G.add(*rivet(ea+V3(-.72,np.cos(a)*1.03,np.sin(a)*1.03),(-1,0,0),.13,.08,7),'brass')
    return G
def lens_mat():
    s=Mat('lt_lens');uv=s.new('UVMap');sp=s.new('SeparateXYZ');s.t.links.new(uv.outputs[0],sp.inputs[0]);x=s.math('SUBTRACT',s.mul(sp.outputs[0],2.),1.);y=s.math('SUBTRACT',s.mul(sp.outputs[1],2.),1.);r=s.math('SQRT',s.add(s.mul(x,x),s.mul(y,y)));an=s.math('ARCTAN2',y,x)
    ray=s.ramp(s.math('SINE',s.mul(an,38.)),-.6,.9,.72,1.);c=s.mix(s.ramp(r,.18,.62),(1.,.10,.045),(.62,.008,.006));c=s.mix(s.ramp(r,.62,.98),c,(.13,.002,.002));c=s.mix(s.mul(s.math('SUBTRACT',1,ray),s.mul(s.ramp(r,.22,.4),.55)),c,(.12,0,0))
    ring=s.ramp(s.math('ABSOLUTE',s.math('SUBTRACT',r,.44)),.012,.035,1.,0.);c=s.mix(s.mul(ring,.8),c,(.10,0,0));c=s.mix(s.ramp(r,.12,.16,1,0),c,(.03,0,0));c=s.mix(s.ramp(s.math('ABSOLUTE',s.math('SUBTRACT',r,.19)),.01,.035,1,0),c,(1,.35,.2))
    dots=s.mul(s.ramp(s.math('ABSOLUTE',s.math('SUBTRACT',r,.70)),.03,.05,1,0),s.ramp(s.math('COSINE',s.mul(an,6.)),.955,.985));c=s.mix(dots,c,(1.,.62,.5));c=s.mix(s.mul(s.ramp(s.noise(.6,5,.7),.55,.72),.35),c,(.05,.004,.003))
    s.done(c,.07,0.);s.lk(c,s.b.inputs['Emission Color']);s.b.inputs['Emission Strength'].default_value=.9;return s
