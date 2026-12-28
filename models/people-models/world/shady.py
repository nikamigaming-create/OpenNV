"""Shady Sands: mud walls that a village plasters again every spring, the gate it shuts at dusk, its well, its field and its cattle."""
import sys;sys.path.insert(0,__file__.replace("\\","/").rsplit("/",1)[0])
from works import *
HIGH=2.25
def fallen(P,seed,share=.42):return fbm(P*V3(1,1,1.2),.9,seed,4)-share-.35*smooth01(P[:,2],.0,.5)*0+.18*smooth01(P[:,2],.55,.0)        # above nought the plaster has gone
def bricks(x,z):
    """How deep the joints of mud bricks lie."""
    row=np.floor(z/.125);u=(x/.40+.5*(row%2))%1;v=(z/.125)%1;return np.minimum(np.minimum(u,1-u)*.40,np.minimum(v,1-v)*.125)
def mud(P,d,face,seed,share=.42):
    """Plaster laid by hand on mud brick: ripples of the palm, drips, and holes down to the brick."""
    bare=smooth01(fallen(P,seed,share),.0,.05);hand=.014*np.sin(P[:,0]*17+3*fbm(P,.8,seed+2,2)+P[:,1]*17)*(1-bare)+.012*fbm(P*V3(1,1,.35),.22,seed+1,3);return d+bare*(.030+.018*smooth01(bricks(face(P),P[:,2]),.016,.004)+.006*fbm(P,.07,seed+3,2))-hand*.8
def cut_wall(P,a,b,seed,broken=None):
    """A stretch along x from a to b: a foot, a leaning face, a round coping with a shadow under it."""
    x,y,z=P.T;top=HIGH+.03*fbm(P*V3(1,0,0),1.7,seed+5,2)
    if broken is not None:top=np.minimum(top,broken(x))
    half=np.interp(z,[0,.34,.42,2.02],[.300,.285,.225,.175]).astype(F);d=np.maximum(np.abs(y)-half,np.maximum(z-top,-.3-z));cope=np.maximum(np.hypot(np.abs(y)*.92,z-HIGH+.06)-.235,np.abs(z-HIGH)-.155)
    if broken is not None:cope=np.maximum(cope,z-top+.06)
    d=su(d,cope,.035);d=mud(P,d,lambda P:P[:,0],seed);return np.maximum(d,np.maximum(a-x,x-b))
gone=lambda seed,share=.30:('mudbrick',lambda P:(fallen(P,seed,share)>.022)&(P[:,2]>-.2))
def wall(name='shady_wall',seed=3,L=5.9):
    w=Works(name,seed);w.solid(lambda P:cut_wall(P,-L/2,L/2,seed),(-L/2-.05,-.42,-.3),(L/2+.05,.42,2.5),.028,'adobe',11000,smooth=55,also=[gone(seed)],times=1);foot(w,L,seed);return w.build(longest=.7,dirt=.55,reach=.5,drips=.45)
def foot(w,L,seed,n=26):
    r=w.r
    for i in range(n):x=r.uniform(-L/2,L/2);y=r.choice([-1,1])*(.30+abs(r.normal(0,.16)));clod(w,(x,y,.02),r.uniform(.03,.10),r)
def clod(w,at,k,r,mat=None):
    b=bmesh.new();bmesh.ops.create_icosphere(b,subdivisions=1,radius=1)
    for v in b.verts:v.co=Vector((v.co.x*k*r.uniform(.8,1.2)*1.25,v.co.y*k*r.uniform(.8,1.2),v.co.z*k*.62*r.uniform(.8,1.2)))
    w.bm(b,mat or('adobe' if r.random()<.6 else 'mudbrick'),at=at,rot=turned(z=r.uniform(0,360)),smooth=25)
def shaft(w,at,rad,high,cap,ball,seed,tris=4200):
    """A round pillar with a slab and a ball on it, as the village sets one wherever its wall turns."""
    def f(P):
        x,y,z=P.T;r=np.hypot(x,y);d=np.maximum(r-np.interp(z,[0,.35,.45,high],[rad*1.20,rad*1.14,rad*1.02,rad*.94]).astype(F),np.maximum(z-high,-.3-z));d=mud(P,d,lambda P:np.arctan2(P[:,1],P[:,0])*rad,seed,.46);q=np.maximum(np.abs(x),np.abs(y));slab=np.maximum(np.maximum(q-cap,(np.abs(x)+np.abs(y)-cap*1.90)*.707),np.abs(z-high-.02)-.070);slab+=.035*smooth01(fbm(P,.16,seed+4,3),.42,.62)+.005*fbm(P,.08,seed+6,2);dome=np.sqrt(x*x+y*y+(np.maximum(z-high-.10,-.05)*1.0)**2)-ball+.012*fbm(P,.3,seed+7,3);dome=np.maximum(dome,high+.02-z);return su(su(d,slab,.02),dome,.025)
    R=cap*1.3;w.solid(f,(-R,-R,-.3),(R,R,high+ball+.2),.030 if rad<.45 else .036,'adobe',tris,smooth=50,at=at,times=1,also=[gone(seed,.46)])
def pier():
    w=Works('shady_pier',5);shaft(w,(0,0,0),.34,2.86,.44,.285,41);foot(w,1.2,5,10);return w.build(longest=.6,dirt=.55,reach=.5,drips=.5)
def wall_end():
    """Where nobody mended it any more: the rain has taken it down to its bricks."""
    w=Works('shady_wall_end',9);L=5.9;drop=lambda x:np.interp(x,[-3,-.6,.1,.7,1.3,1.9,2.3,2.8],[3,3,2.05,1.75,1.15,.80,.38,-.1]).astype(F);bite=lambda x:drop(x)+.10*np.sign(np.sin(x*15.7))
    w.solid(lambda P:cut_wall(P,-L/2,L/2,13,bite),(-L/2-.05,-.42,-.3),(L/2+.05,.42,2.5),.030,'adobe',8200,smooth=50,times=1,also=[('mudbrick',lambda P:(fallen(P,13)>.022)|(P[:,2]>drop(P[:,0])-.16))])
    r=w.r
    def heap(P):x,y,z=P.T;h=.52*np.exp(-((x-1.9)/1.0)**2-(y/.72)**2)+.07*fbm(P,.35,15,3);return np.maximum((z-h+.05)*.8,-.2-z)
    w.solid(heap,(-.6,-2,-.2),(4.6,2,.9),.05,'soil',2600,smooth=70)
    for i in range(54):
        x,y=1.9+r.normal(0,.85),r.normal(0,.6);z=.52*math.exp(-((x-1.9)/1.0)**2-(y/.72)**2);w.box((x,y,z+.02),(.19*r.uniform(.4,1),.095,.055),'mudbrick',rot=turned(r.normal(0,20),r.normal(0,20),r.uniform(0,360)),edge=.018,tone=r.uniform(.8,1))
    for i in range(24):clod(w,(1.9+r.normal(0,1.3),r.normal(0,.8),.03),r.uniform(.03,.09),r)
    for y in(-.08,.09):w.rod([(.0,y,1.72),(.6,y*1.1,1.70),(1.2,y*1.4,1.58)],[.035,.034,.028],'wood',8)      # a pole that was laid in to hold it
    return w.build(longest=.7,dirt=.5,reach=.5,drips=.45)
# ---- wood
def pole(w,a,b,ra,rb,mat='wood',n=8,seed=0,bow=.03):
    """A pole as it grew: not straight, not round, with stumps of its twigs."""
    a,b=np.asarray(a,float),np.asarray(b,float);L=np.linalg.norm(b-a);r=np.random.default_rng(int(1e3*abs(a[0]+b[1]+2*a[2])+seed));m=max(3,int(L/.28)+1);u=np.linspace(0,1,m);side=r.normal(0,1,3);side-=side@(b-a)*(b-a)/L**2;side/=np.linalg.norm(side);p=a+(b-a)*u[:,None]+side*(np.sin(np.pi*u)*bow*L*.5)[:,None]+r.normal(0,.006,(m,3));w.rod(p,(ra+(rb-ra)*u)*(1+r.normal(0,.05,m)),mat,n,smooth=50)
    for i in range(int(L/.9)):t=r.uniform(.1,.9);d=r.normal(0,1,3);d-=d@(b-a)*(b-a)/L**2;d/=np.linalg.norm(d);q=a+(b-a)*t;w.rod([q+d*ra*.7,q+d*(ra+.035)+(b-a)/L*.02],[ra*.4,ra*.28],mat,5)
def lash(w,at,axis,r,turns=5,mat='rope',k=.0085):
    """Cord wound round a joint and knotted."""
    R=facing(axis);t=np.linspace(0,turns*2*np.pi,turns*9);w.rod(np.asarray(at)+np.stack([np.cos(t)*r,np.sin(t)*r,(t/t[-1]-.5)*turns*2.1*k],1)@R.T,k,mat,5);w.rod([np.asarray(at)+R@np.array([r,0,0]),np.asarray(at)+R@np.array([r+.03,.02,-.03]),np.asarray(at)+R@np.array([r+.035,.03,-.10])],k*.8,mat,5)
def leaf_gate(w,hinge,ang,flip):
    """One wing of the gate: eight poles behind three crosswise, tied with hide."""
    R=turned(z=ang);f=lambda x,y,z:np.asarray(hinge)+R@np.array([x*flip,y,z]);r=w.r
    for i in range(9):h=2.32+r.normal(0,.07);pole(w,f(.14+i*.225,0,.10),f(.14+i*.225+r.normal(0,.02),0,h),.052,.042,'wood' if i%3 else 'wood_dark',8,i)
    for z in(.46,1.28,2.06):
        pole(w,f(-.02,-.085,z),f(2.06,-.085,z+r.normal(0,.03)),.046,.040,'wood_dark',8,int(z*10))
        for i in range(0,9,2):lash(w,f(.14+i*.225,-.045,z),R@np.array([.25,1.,.25]),.058,3)
    pole(w,f(.06,-.13,.42),f(1.98,-.13,2.0),.038,.034,'wood',8,3)
    for z in(.46,2.06):w.beam(f(-.16,-.10,z),f(.62,-.145,z),.055,.012,'iron',edge=.003);[w.bolt(f(x,-.152,z),R@np.array([0,-1,0]),.013,'rust_dark') for x in(.12,.32,.52)]
def gate():
    w=Works('shady_gate',21);r=w.r;S=2.72
    for s in(-1,1):
        shaft(w,(s*S,0,0),.50,3.55,.66,.40,60+s,6200);L=1.5
        w.solid(lambda P,s=s:cut_wall(P,-L/2,L/2,70+s),(-L/2-.05,-.42,-.3),(L/2+.05,.42,2.5),.032,'adobe',2600,smooth=55,also=[gone(70+s)],times=1,at=(s*(S+.40+L/2),0,0))
        for z in(.46,2.06):w.box((s*(S-.52),-.06,z),(.10,.07,.06),'wood_dark',edge=.012);w.rod([(s*(S-.60),-.10,z-.10),(s*(S-.60),-.10,z+.12)],.018,'rust',7)
    leaf_gate(w,(-S+.60,-.12,0),-74,1);leaf_gate(w,(S-.60,-.12,0),103,-1)
    for y,z in((-.14,3.16),(.13,3.20)):pole(w,(-S-.62,y,z),(S+.66,y,z+.05),.105,.090,'wood_dark',10,int(y*100),bow=.012)
    for x in(-1.55,.1,1.6):lash(w,(x,0,3.19),(1,0,0),.235,6)
    for i in range(15):                                                                           # what was sewn to the beam so that the wind should speak
        x=-1.9+i*.27+r.normal(0,.03);L=r.uniform(.18,.52);w.rod([(x,-.24,3.10),(x+.01,-.25,3.10-L)],.0035,'rope',4);k=i%5
        if k in(0,3):w.lathe([(.034,-.075),(.030,-.02),(.018,.0),(0,.004)],'gun_copper' if k else 'gun_brass',10,at=(x+.01,-.25,3.10-L))
        elif k==1:w.box((x+.01,-.25,3.06-L),(.022,.004,.05),'gun_steel',edge=.002)
        else:strip(w,(x,-.25,3.12-L*.3),r.uniform(.35,.6),.05,'cloth_red' if k==2 else 'cloth_yellow',r)
    w.rod([(S-.72,-.14,3.06),(S-.72,-.16,2.86)],.006,'iron',5);lantern(w,(S-.72,-.16,2.62))
    pole(w,(-S+.30,-.66,.03),(-S+.48,-.56,2.55),.048,.042,'wood',8,9);w.box((S+.95,-.66,.40),(.62,.17,.028),'wood',edge=.01,rot=turned(1.5,0,2))                                    # the bar of the gate, and where its guard sits
    for x in(-.45,.45):w.box((S+.95+x,-.66,.19),(.06,.14,.19),'adobe',edge=.03)
    w.lathe([(0,0),(.12,.0),(.17,.10),(.18,.22),(.13,.34),(.085,.39),(.10,.42),(.085,.425),(.07,.385),(0,.36)],'mudbrick',18,at=(S+1.75,-.62,0),wob=.006)
    foot(w,7.5,3,34);return w.build(longest=.8,dirt=.5,reach=.6,drips=.45)
def strip(w,at,long_,wide,mat,r):
    n=7;t=np.linspace(0,1,n);x=wide*(1-.35*t);sway=r.uniform(.05,.22);p=[];tw=r.uniform(-1.2,1.2)
    for i in range(n):a=tw*t[i];c=np.asarray(at)+[sway*t[i]**2,.03*math.sin(4*t[i]),-long_*t[i]];d=np.array([math.cos(a),math.sin(a),0])*x[i];p+=[c-d,c+d]
    w.put(p,[(2*i,2*i+1,2*i+3,2*i+2) for i in range(n-1)],mat,smooth=80,rub=0)
def lantern(w,at):
    at=np.asarray(at,float);w.lathe([(.075,0),(.080,.03),(.06,.04)],'rust_dark',14,at=at);w.lathe([(.048,.04),(.058,.10),(.048,.17)],'glass_dark' if 'glass_dark' in FINISH else 'gun_yellow',14,at=at);w.lathe([(.07,.17),(.075,.185),(.03,.235),(0,.24)],'rust_dark',14,at=at)
    for i in range(4):t=i*math.pi/2;w.rod([at+[.07*math.cos(t),.07*math.sin(t),.03],at+[.068*math.cos(t),.068*math.sin(t),.18]],.004,'rust',4)
# ---- water
def well():
    """The reason the village stands here."""
    w=Works('shady_well',31);r=w.r
    for row in range(4):
        n=17-(row==3);R=.98-.018*row
        for i in range(n):
            t=(i+.5*(row%2)+r.normal(0,.05))*2*math.pi/n;b=bmesh.new();bmesh.ops.create_cube(b,size=1);bmesh.ops.bevel(b,geom=b.edges[:],offset=.16,segments=2,affect='EDGES',profile=.6)
            sx,sy,sz=.345*r.uniform(.86,1.06),.27*r.uniform(.9,1.15),.185*r.uniform(.88,1.05) if row<3 else .13
            for v in b.verts:v.co=Vector((v.co.x*sx,v.co.y*sy,v.co.z*sz))+Vector(r.normal(0,.007,3))
            w.bm(b,'stone_pale' if r.random()<.72 else 'rock',at=(R*math.sin(t),R*math.cos(t),.09+.185*row),rot=turned(r.normal(0,2),r.normal(0,2),-math.degrees(t)),smooth=40,tone=r.uniform(.78,1.))
    w.lathe([(.84,.0),(.84,.66)],'soil',24);w.parts[-1]=(w.parts[-1][0],[q[::-1] for q in w.parts[-1][1]],*w.parts[-1][2:]);w.lathe([(.84,.07),(0,.07)],'ad_black',24,tone=.25)
    for s in(-1,1):
        w.beam((s*1.17,0,-.2),(s*1.10,0,2.02),.17,.15,'wood_dark',up=(0,1,0),edge=.016);w.beam((s*1.17,-.62,-.02),(s*1.13,-.04,1.10),.09,.08,'wood',up=(1,0,0),edge=.010);w.beam((s*1.17,.62,-.02),(s*1.13,.04,1.10),.09,.08,'wood',up=(1,0,0),edge=.010)
        w.box((s*1.105,0,1.60),(.10,.13,.045),'iron',edge=.008);[w.bolt((s*1.205,y,1.60),(s,0,0),.014,'rust') for y in(-.08,.08)]
    w.beam((-1.32,0,2.04),(1.32,0,2.07),.15,.13,'wood_dark',edge=.016);pole(w,(-1.0,0,1.60),(1.0,0,1.60),.085,.085,'wood',12,2,bow=0);w.rod([(-1.42,0,1.60),(1.30,0,1.60)],.022,'iron',8)
    t=np.linspace(0,15*2*np.pi,15*12);w.rod(np.stack([-.40+.56*t/t[-1],np.cos(t)*.098,1.60+np.sin(t)*.098],1),.0155,'rope',6);w.rod([(.16,-.098,1.60),(.165,-.10,1.2),(.16,-.10,.98)],.0145,'rope',6)
    c=np.array([-1.42,0,1.60]);R=facing((-1,0,0));w.lathe([(.50,-.022),(.555,-.022),(.56,.0),(.555,.022),(.50,.022),(.495,0),(.50,-.022)],'iron',34,at=c,rot=R);w.lathe([(.07,-.05),(.075,.05),(.04,.06),(0,.06)],'rust_dark',14,at=c,rot=R)          # a wheel off some lost machine turns the winch
    for i in range(6):a=i*math.pi/3+.2;e=R@np.array([math.cos(a),math.sin(a),0]);w.beam(c+e*.06,c+e*.51,.040,.018,'iron',up=(1,0,0),edge=.004)
    e=R@np.array([math.cos(1.3),math.sin(1.3),0]);w.rod([c+e*.53,c+e*.53+[-.17,0,0]],.019,'wood',8)
    bucket(w,(.16,-.10,.70),0);bucket(w,(1.45,-.95,.0),1)
    for i in range(4):w.box((-.10+.0*i,.20+.18*i,.80+.004*i),(.98,.082,.020),'wood' if i%2 else 'wood_dark',rot=turned(r.normal(0,.6),0,r.normal(0,1.5)),edge=.006)
    trough(w,(1.95,.35,0),84,1.7);foot(w,2.6,4,16);return w.build(longest=.6,dirt=.5,reach=.5,drips=.35)
def bucket(w,at,lying):
    at=np.asarray(at,float);n=13
    for i in range(n):t=i*2*math.pi/n;d=np.array([math.cos(t),math.sin(t),0]);w.beam(at+d*.112+[0,0,.0],at+d*.145+[0,0,.27],.066,.014,'wood' if i%3 else 'wood_dark',up=d,edge=.003)
    for z,r_ in((.05,.128),(.21,.148)):w.lathe([(r_,-.012),(r_+.005,-.012),(r_+.005,.012),(r_,.012)],'rust',18,at=at+[0,0,z])
    w.lathe([(.115,.02),(0,.02)],'wood_dark',13,at=at,tone=.6);w.rod(at+np.array([[.15*math.cos(a),0,.25+(.17 if not lying else .02)*math.sin(a)+(0 if not lying else 0)] for a in np.linspace(0,math.pi,11)]) if not lying else at+np.array([[.15*math.cos(a),-.15*math.sin(a),.25-.05*math.sin(a)] for a in np.linspace(0,math.pi,11)]),.006,'iron',5)
def trough(w,at,h,L):
    """A log hollowed with fire."""
    def f(P):x,y,z=P.T;d=np.maximum(np.hypot(y,z-.26)-.235-.015*fbm(P,.4,5,2),np.abs(x)-L/2);d=np.maximum(d,z-.40);return ss(d,np.maximum(np.hypot(y,z-.31)-.165,np.abs(x)-L/2+.13),.03)+.006*np.abs(fbm(P*V3(.2,1,1),.06,6,2))
    w.solid(f,(-L/2-.1,-.32,-.05),(L/2+.1,.32,.5),.022,'wood_dark',2600,at=at,rot=turned(z=h),smooth=45,times=1);w.box(np.asarray(at)+[0,0,.27],(L/2-.16,.13,.004),'ad_black',rot=turned(z=h),edge=0,tone=.5)
    for x in(-L*.36,L*.36):w.box(np.asarray(at)+turned(z=h)@np.array([x,0,.05]),(.07,.26,.07),'adobe',rot=turned(z=h+4),edge=.03)
# ---- the field
def ridge(w,L,wide,high,seed,mat='soil'):
    def f(P):x,y,z=P.T;h=high*np.exp(-(y/(wide*.42))**4)*smooth01(np.abs(x),L/2+.12,L/2-.25)*(1+.35*fbm(P*V3(1,1,0),.22,seed,3))-.07*np.exp(-(y/.07)**2)*high/.2+.03*fbm(P*V3(1,1,0),.09,seed+1,3)-.05;return np.maximum((z-h)*.8,-.15-z)
    w.solid(f,(-L/2-.3,-wide,-.15),(L/2+.3,wide,high+.2),.032,mat,3600,smooth=70,tone=.72,times=1)
    r=w.r
    for i in range(int(L*9)):clod(w,(r.uniform(-L/2,L/2),r.choice([-1,1])*wide*r.uniform(.3,.62),.04),r.uniform(.018,.05),r,'soil')
def blade(w,root,turn_,rise,reach,wide,mat,droop=1.,n=6,seed=0):
    """One long leaf: out and up, then hanging over by its own weight, folded along its rib."""
    a=math.radians(turn_);d=np.array([math.cos(a),math.sin(a),0]);s=np.array([-d[1],d[0],0]);p=[];root=np.asarray(root,float)
    for i in range(n+1):t=i/n;c=root+d*reach*(t*.95)+[0,0,rise*(1.9*t-(1.1+.9*droop)*t*t)];k=wide*(math.sin(math.pi*min(1,.12+.88*t))**.7)*(1 if i<n else .1);tw=.5*math.sin(3*t+seed);p+=[c-s*k+[0,0,k*(.45+tw*.3)],c,c+s*k+[0,0,k*(.45-tw*.3)]]
    w.put(p,[(3*i+j,3*i+j+1,3*i+j+4,3*i+j+3) for i in range(n) for j in(0,1)],mat,smooth=80,rub=0,tone=.9)
def corn():
    w=Works('shady_corn_row',41);r=w.r;L=5.2;ridge(w,L,.52,.17,51)
    for i in range(15):
        x=-L/2+.2+i*.345+r.normal(0,.05);y=r.normal(0,.05);H=r.uniform(1.35,2.15);dry=r.random()<.35
        if i in(4,11):                                                                            # stumps of what has been cut
            w.rod([(x,y,.05),(x+.03,y,.30)],.014,'straw',6);continue
        lean=r.normal(0,.10,2);f=lambda t:np.array([x+lean[0]*t*t,y+lean[1]*t*t,.08+H*t]);w.rod([f(t) for t in np.linspace(0,1,8)],np.linspace(.016,.006,8),'straw' if dry else 'stalk',6);h=r.uniform(0,360)
        for k in range(9):t=.10+k*.088;blade(w,f(t),h+k*180+r.normal(0,16),.30*r.uniform(.7,1.2),r.uniform(.38,.66)*(1-.35*abs(t-.45)),.034,('straw' if dry or t<.25 else 'leaf_pale' if r.random()<.45 else 'leaf'),r.uniform(.7,1.6),6,k)
        for k in range(6):a=k*1.05+h;w.rod([f(1),f(1)+[.05*math.cos(a),.05*math.sin(a),.12],f(1)+[.11*math.cos(a),.11*math.sin(a),.17*r.uniform(.8,1.2)]],[.0035,.004,.0015],'straw',4)
        for t in(.44,.56)[:1+(r.random()<.5)]:a=r.uniform(0,6.28);q=f(t);d=np.array([.09*math.cos(a),.09*math.sin(a),.13]);w.rod([q,q+d*.3,q+d*.7,q+d*1.15],[.012,.026,.024,.006],'leaf_pale' if not dry else 'straw',7);w.rod([q+d*1.1,q+d*1.4+[0,0,-.02]],[.010,.003],'cloth_brown',5)
    return w.build(longest=.6,dirt=.1,reach=.25,drips=0)
def cabbage():
    w=Works('shady_cabbage_row',43);r=w.r;L=5.2;ridge(w,L,.52,.17,53)
    for i in range(9):
        x=-L/2+.32+i*.57+r.normal(0,.05);y=r.normal(0,.04);k=r.uniform(.8,1.15)
        if i==6:continue
        w.lathe([(0,.10),(.07*k,.12),(.105*k,.19),(.09*k,.27),(.04*k,.31),(0,.315)],'leaf_pale',12,at=(x,y,.03),wob=.012,smooth=70)
        for ring_,n,rise,reach,wide in((0,6,.15,.12,.075),(1,8,.12,.21,.095),(2,8,.05,.27,.10)):
            for j in range(n):cup(w,(x,y,.15-.02*ring_),j*360/n+ring_*22+r.normal(0,7),rise*k,reach*k,wide*k,'leaf_pale' if ring_==0 else 'leaf',r)
    return w.build(longest=.6,dirt=.1,reach=.2,drips=0)
def cup(w,root,turn_,rise,reach,wide,mat,r):
    a=math.radians(turn_);d=np.array([math.cos(a),math.sin(a),0]);s=np.array([-d[1],d[0],0]);p=[];n,m=4,4
    for i in range(n+1):
        t=i/n;k=wide*math.sin(math.pi*min(1,.18+.70*t))
        for j in range(m+1):v=2*j/m-1;p.append(np.asarray(root)+d*reach*t+s*k*v+[0,0,rise*(1.3*t+.35*t*t*(1 if rise>.1 else -1))+.35*k*v*v+.012*math.sin(9*v+5*t)*t+r.normal(0,.003)])
    q=m+1;w.put(p,[(i*q+j,i*q+j+1,(i+1)*q+j+1,(i+1)*q+j) for i in range(n) for j in range(m)],mat,smooth=80,rub=0)
def ditch():
    """Five metres of the water's way, with the board that sends it into the rows."""
    w=Works('shady_ditch',47);r=w.r;L=5.2
    def f(P):x,y,z=P.T;b=np.abs(y+.05*np.sin(x*1.7));h=.24*np.exp(-((b-.52)/.20)**2)*(1+.3*fbm(P*V3(1,1,0),.3,57,3))-.02+.03*fbm(P*V3(1,1,0),.1,58,3)-.05*smooth01(b,.8,1.1);return np.maximum(np.maximum((z-h)*.8,-.15-z),np.abs(x)-L/2)
    w.solid(f,(-L/2-.05,-1.15,-.15),(L/2+.05,1.15,.5),.034,'soil',5200,smooth=70,times=1,also=[('char',lambda P:(np.abs(P[:,1])<.26)&(P[:,2]<.10))])
    for i in range(40):x=r.uniform(-L/2,L/2);clod(w,(x,r.choice([-1,1])*r.uniform(.28,.85),.10),r.uniform(.03,.085),r,'adobe' if r.random()<.35 else 'soil')
    for s in(-1,1):w.beam((.7,s*.34,-.05),(.72,s*.34,.78),.08,.07,'wood_dark',up=(1,0,0),edge=.01);w.beam((.76,s*.30,.0),(.77,s*.30,.7),.025,.03,'wood',up=(1,0,0),edge=.004)
    w.box((.735,0,.42),(.014,.30,.19),'wood',edge=.005,rot=turned(1.5));w.beam((.71,-.46,.76),(.71,.46,.78),.07,.06,'wood_dark',edge=.01);w.rod([(.735,0,.60),(.735,0,.98)],.016,'rust',7);w.rod([(.735,-.11,.98),(.735,.11,.98)],.016,'wood',7)
    for i in range(18):x=r.uniform(-L/2+.1,L/2-.1);s=r.choice([-1,1]);[blade(w,(x+r.normal(0,.03),s*.62,.14),r.uniform(0,360),.22,.16,.007,'leaf' if r.random()<.6 else 'straw',.6,3) for _ in range(5)]
    return w.build(longest=.6,dirt=.1,reach=.3,drips=.1)
# ---- the cattle
def pen():
    """For the brahmin: sixteen paces by eleven, mended with whatever was at hand."""
    w=Works('shady_pen',61);r=w.r;A,B=6.0,4.2;corners=[(-A,-B),(A,-B),(A,B),(-A,B)]
    for (x0,y0),(x1,y1) in zip(corners,corners[1:]+corners[:1]):
        L=math.hypot(x1-x0,y1-y0);n=int(round(L/1.5));front=y0==y1==-B;f=lambda t:np.array([x0+(x1-x0)*t,y0+(y1-y0)*t,0]);out=np.array([y1-y0,x0-x1,0])/L
        for i in range(n):
            q=f(i/n);h=1.32+r.normal(0,.05);t=r.normal(0,.035,2);w.beam(q-[0,0,.3],q+[t[0],t[1],h],.15,.12,'wood_dark' if r.random()<.6 else 'wood',up=(y1-y0,x1-x0,0),edge=.014)
        i=0
        while i<n:
            step=min(2,n-i);hole=front and i<=3<i+step
            if front and i in(2,3):step=1
            if front and i==3:i+=1;continue
            for z in(.42,.80,1.14):
                if r.random()<.05:continue
                a,b=f(i/n)-out*.085,f((i+step)/n)-out*.085;pole(w,a-(b-a)*.03+[0,0,z+r.normal(0,.03)],b+(b-a)*.03+[0,0,z+r.normal(0,.05)],.050,.040,'wood' if r.random()<.7 else 'wood_dark',8,int(i*7+z*31),bow=.02);lash(w,a+[0,0,z],b-a,.075,3) if r.random()<.4 else None
            i+=step
    g=np.array([-A+3*1.5,-B,0]);R=turned(z=-38);h=lambda x,z,y=0:g+[.10,-.09,0]+R@np.array([x,y,z])                         # the gate, a hand open
    for z in(.22,.68,1.14):w.beam(h(0,z),h(1.32,z),.11,.035,'wood',edge=.008)
    for x in(.05,1.27):w.beam(h(x,.12,.035),h(x,1.24,.035),.10,.035,'wood_dark',up=R@np.array([0,1,0]),edge=.008)
    w.beam(h(.08,.20,.06),h(1.24,1.16,.06),.085,.03,'wood',edge=.008);w.beam(h(.08,1.16,.09),h(1.24,.20,.09),.085,.03,'wood',edge=.008);lash(w,h(1.27,.95,.02),(0,0,1),.075,5)
    for z in(.3,1.05):w.beam(g+[-.02,-.10,z],h(.42,z,-.025),.05,.010,'iron',edge=.002)
    trough(w,(3.9,-2.6,0),4,2.2);c=np.array([-3.4,2.5,0])                                          # a rack of hay
    for s in(-1,1):
        for x in(-.75,.75):w.beam(c+[x,s*.42,-.1],c+[x,-s*.34,1.25],.08,.07,'wood_dark',up=(1,0,0),edge=.01)
        for i in range(8):x=-.72+i*.205;w.rod([c+[x,s*.02,.62],c+[x,s*.36,1.24]],.016,'wood',6)
        pole(w,c+[-.95,s*.36,1.24],c+[.95,s*.36,1.24],.034,.030,'wood',8,4)
    pole(w,c+[-.9,0,.60],c+[.9,0,.60],.04,.036,'wood',8,5)
    for i in range(330):x,y=r.normal(0,.40),r.normal(0,.14);q=c+[np.clip(x,-.85,.85),y,.80+abs(r.normal(0,.20))+.0*x];wisp(w,q,r.uniform(.22,.5),r)
    for i in range(150):q=c+[r.normal(0,.9),r.normal(0,.6),.02];wisp(w,q,r.uniform(.15,.35),r,flat=True)
    for i in range(9):
        q=np.array([r.uniform(-A+1,A-1),r.uniform(-B+1,B-1),0]);k=r.uniform(.10,.17)
        for j in range(3):w.lathe([(k*(1-.27*j),0),(k*(.95-.27*j),.022),(k*(.55-.2*j),.034),(0,.036)],'dung',11,at=q+[r.normal(0,.01),r.normal(0,.01),.024*j],wob=.02,smooth=70)
    w.box((2.2,1.4,.15),(.17,.17,.15),'bone',edge=.05,rot=turned(3,2,20));return w.build(longest=.9,dirt=.45,reach=.35,drips=.3)
def wisp(w,q,L,r,flat=False):
    a=r.uniform(0,6.28);e=r.uniform(-.9,.9) if not flat else r.uniform(0,.12);d=np.array([math.cos(a)*math.cos(e),math.sin(a)*math.cos(e),math.sin(e)]);s=np.cross(d,[0,0,1.]);s=s/np.linalg.norm(s)*.0055;m=q+d*L*.5+[0,0,.03];w.put([q-s,q+s,m+s,m-s,q+d*L],[(0,1,2,3),(3,2,4)],'straw',rub=0)
KINDS={'shady_wall':wall,'shady_pier':pier,'shady_wall_end':wall_end,'shady_gate':gate,'shady_well':well,'shady_corn_row':corn,'shady_cabbage_row':cabbage,'shady_ditch':ditch,'shady_pen':pen}
SCENES={'shady_wall':dict(front=((-2.6,-5.2,1.7),(0,0,1.1),32)),'shady_pier':dict(front=((-2.6,-6.2,1.7),(0,0,1.7),35)),'shady_wall_end':dict(front=((3.2,-5.0,1.8),(.6,0,.9),32)),'shady_gate':dict(front=((-3.4,-8.6,1.7),(0,0,1.8),32),near=((.5,-3.4,1.65),(2.2,0,2.2),30)),'shady_well':dict(front=((-2.6,-3.9,1.8),(.2,0,.85),35)),'shady_corn_row':dict(front=((-2.2,-3.9,1.7),(0,0,.95),32)),'shady_cabbage_row':dict(front=((-1.8,-2.4,1.6),(-.3,0,.15),35)),'shady_ditch':dict(front=((-1.6,-3.0,1.7),(.2,0,.1),32)),'shady_pen':dict(front=((-7.5,-11,3.4),(0,0,.5),32),near=((-6.0,-1.2,1.7),(-3.3,2.6,.7),32))}
if __name__=='__main__':show(KINDS,SCENES)
