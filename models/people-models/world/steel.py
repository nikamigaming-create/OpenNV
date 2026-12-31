"""The place of the Brotherhood of Steel: the bunker over their stairs, the mast they listen with, and what lets the levels below breathe."""
import sys;sys.path.insert(0,__file__.replace("\\","/").rsplit("/",1)[0])
from works import *
X,Y,TOP,DOOR=4.25,3.1,2.78,-.22                                                                          # the pillars stand on these corners; the walls end at this height
CORNERS=[(a*X,b*Y) for a in(-1,1) for b in(-1,1)]
def again(w,made,flip):
    for p,f,mat,t_,a,rub in made:q=p*np.array([*flip,1.]);w.put(q,f if flip[0]*flip[1]>0 else [k[::-1] for k in f],mat,t_,a,rub=rub)
def pillar(w,x,y):
    """Poured in one piece: a shaft, two pairs of fins that splay to the ground, a ledge between them, a foot."""
    sx,sy=np.sign(x),np.sign(y);T=np.diag([sx,sy,1.])
    def f(P):
        z=P[:,2];rad=.355+.15*smooth01(z,1.5,.15);d=np.maximum(np.hypot(P[:,0],P[:,1])-rad,np.maximum(z-3.46,-z-.3))
        for turn_ in(0,1):
            a,b=(P[:,0],P[:,1]) if turn_==0 else (P[:,1],P[:,0]);out_=.47+.50*smooth01(z,2.0,-.25)**1.15
            fin=np.maximum(np.maximum(np.abs(np.abs(b)-.355)-.068,np.maximum(a-out_,-a)),np.maximum(z-3.28,-z-.3));ledge=box(np.stack([a-.24,b,z-1.92],1),(0,0,0),(.27,.32,.055),.02);foot=box(np.stack([a-.45,b,z+.02],1),(0,0,0),(.54,.44,.20),.04);belly=np.maximum(np.maximum(np.maximum(a-(.30+.36*smooth01(z,1.86,.1)),-a),np.abs(b)-.32),np.maximum(z-1.86,-z-.3));d=su(su(d,fin,.03),su(ledge,su(foot,belly,.03),.03),.03)
        d=ss(d,np.abs(z-.92-.004*np.sin(P[:,0]*9))-.009,.012);chips=fbm(P,.16,int(7*x+3*y)+50,3);return d+.030*smooth01(chips,.36,.62)+.004*fbm(P,.05,9,2)
    w.solid(lambda P:f((P-V3(x,y,0))*V3(sx,sy,1)),(x-1.35,y-1.35,-.25),(x+1.35,y+1.35,3.6),.032,'stone',5600,tone=1.,smooth=48)
    w.lathe([(.32,3.42),(.445,3.42),(.47,3.47),(.445,3.525),(.36,3.53)],'rust',26,at=(x,y,0),wob=.008);w.lathe([(.375,3.49),(.365,3.61),(.315,3.73),(.215,3.82),(.09,3.86),(0,3.865)],'stone',22,at=(x,y,0),wob=.02,smooth=60)
    for i in range(7):a=i*.9+x;w.bolt((x+.41*math.cos(a),y+.41*math.sin(a),3.515),(0,0,1),.020,'rust_dark')
def strut(w,x,y):
    """A beam of concrete from the pillar's head over a knee down to the dome; it carries the roof."""
    a=np.array([x,y,0.]);d=-a/np.linalg.norm(a);side=np.array([-d[1],d[0],0.]);seed=int(11*x+5*y)+90
    def f(P):
        """Flat on top, its long edges cut back; it climbs to a knee and falls steeply to the dome."""
        q=P-a.astype(F);s=q@d.astype(F);t=q@side.astype(F);z=q[:,2];top=np.minimum(3.40+.215*s,3.95-1.5*(s-2.55));wide=.29+.062*np.clip(s,0,2.6);e=np.maximum(np.minimum((z-top)*.92,9),np.maximum(np.abs(t)-wide,np.maximum(2.62-z,np.maximum(-.02-s,s-3.12))));e=np.maximum(e,(np.abs(t)-wide+z-top+.17)*.70);cr=smooth01(ridged(P,.55,seed,3),.955,.99)*smooth01(noise(P,.8,seed+3),.0,.4);return e+.05*smooth01(fbm(P,.16,seed+1,3),.36,.62)*smooth01(np.abs(t),wide*.45,wide*.95)+.016*cr+.003*fbm(P,.05,9,2)
    lo=np.minimum(a,a+d*3.2)-.62;hi=np.maximum(a,a+d*3.2)+.62;lo[2]=2.45;hi[2]=4.2;w.solid(f,lo,hi,.030,'stone_pale',3400,tone=.80,smooth=28,times=1)
    r=np.random.default_rng(seed+5)
    for i in range(3):                                                                           # where a corner broke off the bars show
        s0=r.uniform(.5,2.0);t0=(1 if i%2 else -1)*r.uniform(.30,.37);z0=3.40+.215*s0-.10;p=a+d*s0+side*t0+[0,0,z0];n=int(r.integers(5,8));L=r.uniform(.3,.6);w.rod([p+d*(L*(k/(n-1)-.5))+side*np.sign(t0)*(.035*math.sin(math.pi*k/(n-1)))+[0,0,.028*math.sin(2.4*k)] for k in range(n)],.0085,'rust',6)
def dome(w):
    def f(P):
        x,y,z=P.T;r=np.hypot(x/1.15,y);h=np.arctan2(y,x/1.15);d=(np.sqrt((r/2.16)**2+(np.maximum(z-2.85,0)/1.34)**2)-1)*1.25;seg=np.pi/4;k=np.abs((h+seg/2)%seg-seg/2)*r;d=d+.05*smooth01(k,.02,.35)*smooth01(r,.4,.9)
        d=np.minimum(d,np.maximum(np.abs(k)-.055,d-.035));cap=box(P,(0,0,4.16),(.52,.46,.17),.05);u=np.abs(x);hood=np.maximum(np.maximum(u-(.26+.52*smooth01(np.abs(y),.4,1.75)),d-.075),.35-np.abs(y));d=su(np.minimum(d,hood),cap,.05)
        for a,b,s in((x,y,.62),(-x,y,.62),(y,x,.54),(-y,x,.54)):d=ss(d,box(np.stack([a-s-.05,b,z-4.08],1),(0,0,0),(.13,.30,.075),.01),.01)
        d=ss(d,np.abs(r-1.35-.01*np.sin(h*5))-.008,.012);return np.maximum(d,2.7-z)+.024*smooth01(fbm(P,.2,31,3),.40,.62)+.0035*fbm(P,.05,9,2)
    w.solid(f,(-2.6,-2.3,2.7),(2.6,2.3,4.5),.032,'stone',8600,tone=.84,smooth=42)
    for a,s in((0,.62),(90,.54),(180,.62),(270,.54)):                                             # the slots it breathes through, with their bars
        R=turned(z=a)
        for i in range(7):w.box(R@np.array([s-.03,-.26+i*.0867,4.08]),(.06,.011,.07),'steel_dark',rot=R,edge=0)
    w.box((0,0,4.345),(.34,.29,.018),'steel_dark',edge=.01)
    for a in(-1,1):
        for b in(-1,1):w.bolt((a*.29,b*.24,4.363),(0,0,1),.022,'rust')
    w.rod([(-.1,-.33,4.34),(-.1,-.33,4.39),(.1,-.33,4.39),(.1,-.33,4.34)],.011,'rust',6)
def walls(w):
    """Ribbed armour plate, bolted to the frame and gone brown."""
    def face(a,b,out,gaps=()):
        a,b=np.asarray(a,float),np.asarray(b,float);L=np.linalg.norm(b-a);t=(b-a)/L;n=np.asarray(out,float);cuts=sorted([0,L]+[x for g in gaps for x in g]);pitch=.142
        for u0,u1 in zip(cuts[::2],cuts[1::2]):
            nu=max(2,int((u1-u0)/.30));us=np.linspace(u0,u1,nu+1);zs=[];ds=[]
            for k in range(int(round((TOP-.22)/pitch))):
                z=.22+k*pitch
                for q,dd in((0,.0),(.16,.0),(.30,.055),(.62,.064),(.78,.052),(.93,.004)):zs.append(z+q*pitch);ds.append(dd)
            zs,ds=np.array(zs),np.array(ds);U,Z=np.meshgrid(us,zs,indexing='ij');Dp=np.tile(ds,(len(us),1));base=a+t*U[...,None]+np.array([0,0,1.])*Z[...,None];wave=fbm(base.reshape(-1,3).astype(F),.9,61,3).reshape(U.shape);dent=smooth01(noise(base.reshape(-1,3).astype(F),.7,64),.45,.8).reshape(U.shape);lap=.007*((np.floor(U/1.42)%2));p=base+n*(Dp*(1-.35*dent)+.018*wave-.05*dent+lap)[...,None];m=len(zs);f=[(i*m+j,(i+1)*m+j,(i+1)*m+j+1,i*m+j+1) for i in range(len(us)-1) for j in range(m-1)]
            if np.cross(t,[0,0,1.])@n<0:f=[q[::-1] for q in f]
            w.put(p.reshape(-1,3),f,'rust_dark',tone=.80,smooth=50)
            for s in np.arange(math.ceil(u0/1.42)*1.42,u1-.1,1.42):
                if s-u0<.25:continue
                for k in range(1,int(round((TOP-.22)/pitch)),3):w.lathe([(.017,0),(.013,.010),(0,.014)],'rust',7,at=a+t*(s+.03)+[0,0,.22+k*pitch+.46*pitch]+n*.064,rot=facing(n))
        for q0,q1 in zip(cuts[::2],cuts[1::2]):w.beam(a+t*q0+[0,0,TOP-.01],a+t*q1+[0,0,TOP-.01],.17,.11,'stone',edge=.02,tone=.5)
    i=.07;face((-X,-Y+i,0),(X,-Y+i,0),(0,-1,0),gaps=[(X+DOOR-1.12,X+DOOR+1.12)]);face((-X,Y-i,0),(X,Y-i,0),(0,1,0));face((-X+i,-Y,0),(-X+i,Y,0),(-1,0,0));face((X-i,-Y,0),(X-i,Y,0),(1,0,0))
    def foot(P):
        q=np.maximum(np.abs(P[:,0])-X,np.abs(P[:,1])-Y);hole=box(P,(DOOR,-Y,.3),(1.16,.6,1),0);d=np.maximum(np.maximum(q-.12,-q-.35),np.maximum(P[:,2]-.235+.03*smooth01(q,.04,.12),-.25-P[:,2]));return np.maximum(d,-hole)+.030*smooth01(fbm(P,.22,41,3),.28,.55)
    w.solid(foot,(-X-.2,-Y-.2,-.2),(X+.2,Y+.2,.3),.034,'stone',3600,tone=.62,smooth=45)
def roof(w):
    """Gravel and tar over the slab, rising to the dome, with what the wind and the years left on it."""
    r=w.r
    def f(P):
        q=np.maximum(np.abs(P[:,0])/X,np.abs(P[:,1])/Y);h=2.80+.36*smooth01(q,1.0,.50)+.035*fbm(P,.35,51,4)+.02*np.abs(fbm(P,.09,52,2));return np.maximum(np.maximum((P[:,2]-h)*.9,2.68-P[:,2]),np.maximum(np.abs(P[:,0])-X+.02,np.abs(P[:,1])-Y+.02))
    w.solid(f,(-X,-Y,2.6),(X,Y,3.35),.045,'stone',7000,tone=.60,smooth=40,times=1)
    level=lambda x,y:2.80+.36*float(smooth01(np.float64(max(abs(x)/X,abs(y)/Y)),1.0,.50))
    for i in range(420):
        x,y=r.uniform(-X+.15,X-.15),r.uniform(-Y+.15,Y-.15)
        if (x/2.5)**2+(y/2.2)**2<1:continue
        k=r.uniform(.02,.055)*(2.0 if r.random()<.10 else 1);pebble(w,(x,y,level(x,y)+k*.2),k,'stone' if r.random()<.8 else 'rust',r)
    for i in range(34):
        x,y=r.uniform(-X+.5,X-.5),r.choice([-1,1])*r.uniform(1.6,Y-.3);h=r.uniform(0,6.28);L=r.uniform(.2,.6);d=np.array([math.cos(h),math.sin(h),0]);w.rod([np.array([x,y,level(x,y)+.03])+d*L*t+[0,0,.05*math.sin(3*t+i)*r.uniform(.4,1.6)] for t in np.linspace(-.5,.5,6)],.009,'rust',5)
    for x,y,h in((2.9,-2.2,20),(-3.0,1.7,75),(-2.0,-2.55,-30),(1.1,-2.6,64),(3.3,.7,12),(-3.4,-.4,-51),(.6,2.55,33)):w.box((x,y,level(x,y)+.045),(r.uniform(.18,.42),r.uniform(.14,.26),.006),'rust' if x>0 else 'rust_dark',rot=turned(4,-6,h),edge=.003)
def pebble(w,at,k,mat,r):
    q=ring(6,1.,r.uniform(0,1))*r.uniform(.7,1.2,(6,1));p=[(a*k,b*k*r.uniform(.7,1),-.35*k) for a,b in q]+[(a*k*.62,b*k*.62,k*r.uniform(.35,.7)) for a,b in q];w.put(p,[(i,(i+1)%6,6+(i+1)%6,6+i) for i in range(6)]+[tuple(range(6,12))],mat,at=at,rot=turned(r.uniform(-15,15),r.uniform(-15,15),r.uniform(0,360)),smooth=20)
def door(w,x=-.22):
    """The frame stands out of the wall like the breech of a gun; the leaves are the game's own sliding pair (door03), which stand in its throat."""
    y=-Y;out=(0,-1,0);W,H,C=1.06,2.42,.34;R=np.array([[1,0,0],[0,0,-1],[0,1,0.]])                  # an outline in x and z, raised toward the front
    hole=[(-W+C,.16),(W-C,.16),(W,.16+C),(W,H-C),(W-C,H),(-W+C,H),(-W,H-C),(-W,.16+C)];big=[(a*1.235,(b-1.29)*1.20+1.29) for a,b in hole];n=8
    def frame(inner,outer,y0,y1,mat,bev,**k):
        b=bmesh.new();v=[[b.verts.new((a,z,h)) for a,z in line] for line,h in((outer,y0),(outer,y1),(inner,y1),(inner,y0))]
        for i in range(4):
            for j in range(n):b.faces.new((v[i][j],v[i][(j+1)%n],v[(i+1)%4][(j+1)%n],v[(i+1)%4][j]))
        bmesh.ops.recalc_face_normals(b,faces=b.faces);bmesh.ops.bevel(b,geom=[e for e in b.edges if e.calc_face_angle(0)>.6],offset=bev,segments=2,affect='EDGES',profile=.6);w.bm(b,mat,at=(x,y,0),rot=R,**k)
    mid=[((a+c)/2,(b+d)/2) for (a,b),(c,d) in zip(hole,big)];frame(hole,big,-.10,.34,'gunmetal',.022,tone=.86);frame(mid,big,.32,.43,'rust',.02,tone=.8);frame(hole,big,-.52,-.08,'stone',.02,tone=.55)
    for i in(3,4,7,0,2,5,1,6):                                                                    # a boss at every corner
        a,b=np.array(big[i])*.5+np.array(mid[i])*.5
        if i in(3,4,7,0,2,5,1,6) and i%2==(1 if b>1.3 else 0) or True:
            w.lathe([(.075,.0),(.075,.03),(.058,.045),(.030,.045),(.026,.02),(0,.02)],'gun_steel',18,at=(x+a,y-.43,b),rot=facing(out))
    # teeth along the head and one jamb, painted once for warning
    a,b=np.array(big[4]),np.array(big[5])
    top=max(z for _,z in big)
    for i in range(9):
        q=x-.80+i*.20;w.prism([(-.062,0),(.062,0),(.035,.095),(-.035,.095)],-.05,.05,'yellow_faded' if i%3 else 'rust',edge=.008,at=(q,y-.33,top-.012),rot=R,tone=.75)
    for i in range(8):
        z=.62+i*.19;w.prism([(-.055,0),(.055,0),(.030,.07),(-.030,.07)],-.05,.05,'yellow_faded' if i%3!=1 else 'rust',edge=.008,at=(x+min(a_ for a_,_ in big)+.012,y-.33,z),rot=R@turned(z=90),tone=.72)
    for i in range(4):                                                                            # deep slots in the other jamb, where the locks sit
        z=.72+i*.42;q=x+.5*(W+max(a_ for a_,_ in big));w.box((q,y-.40,z),(.088,.045,.135),'gun_dark',edge=.012);w.box((q,y-.452,z),(.055,.012,.095),'ad_black',edge=.004,tone=.45);w.rod([(q-.05,y-.468,z-.05),(q+.05,y-.468,z+.05)],.010,'rust',6)
    # the step: a ramp of tread plate with a drain
    w.prism([(-.98,-.95),(.98,-.95),(.86,0),(-.86,0)],0,.10,'stone',tone=.72,edge=.02,at=(x,y-.40,-.03),rot=np.eye(3)@turned(-5));w.box((x,y-.12,.13),(.80,.30,.018),'gunmetal',edge=.006)
    for i in range(13):
        for j in range(3):w.box((x-.72+i*.12,y-.26+j*.14,.152),(.035,.007,.005),'gun_steel',rot=turned(z=45 if (i+j)%2 else -45),edge=0)
    for i in range(15):w.box((x-.70+i*.10,y-.62,.062),(.013,.10,.012),'steel_dark',edge=0,rot=turned(-5))
    lamp(w,(x,y-.34,top+.20))
def lamp(w,at):
    a=np.asarray(at);w.box(a,(.11,.055,.045),'steel_dark',edge=.012);w.lathe([(.05,0),(.062,-.03),(.052,-.10),(0,-.125)],'ad_orange',14,at=a+[0,-.02,-.03],tone=.8)
    for i in range(4):t=i*math.pi/2+.4;w.rod([a+[.066*math.cos(t),-.02+.066*math.sin(t),-.03],a+[.068*math.cos(t),-.02+.068*math.sin(t),-.11],a+[0,-.02,-.17]],.005,'rust',5)
def cables(w):
    """Power for the door, laid by hand long after the bunker was built."""
    y=-Y;w.box((3.18,y-.06,1.42),(.17,.075,.24),'gunmetal',edge=.014);w.box((3.18,y-.142,1.42),(.135,.010,.20),'steel_dark',edge=.006);w.rod([(3.29,y-.15,1.38),(3.29,y-.19,1.38),(3.29,y-.19,1.48),(3.29,y-.15,1.48)],.009,'gun_steel',6)
    for i,(q,low,end) in enumerate(((-.10,.78,1.72),(-.02,.66,1.76),(.07,.52,1.80))):w.rod(bez([(3.18+q,y-.08,1.20),(3.20+q,y-.13,1.02),(3.42+q*.5,y-.22-.03*i,low),(3.80,y-.40-.04*i,low+.30),(X-.12+.06*i,y-.50,end-.25),(X-.12+.06*i,y-.44,end)],26),.019-.002*i,'gun_rubber',8)
    w.box((X-.04,y-.46,1.80),(.16,.05,.035),'steel_dark',edge=.008);w.rod(bez([(3.12,y-.08,1.2),(3.10,y-.14,.7),(3.16,y-.35,.10),(3.6,y-.72,.03),(4.5,y-1.35,.02),(5.6,y-1.25,.015)],34),.019,'gun_rubber',8)
    for z in(1.05,2.2):w.box((3.02,y-.03,z),(.03,.05,.02),'rust',edge=.004)
    w.rod([(3.02,y-.05,1.66),(3.02,y-.05,2.62),(2.9,y-.05,2.76),(2.6,y+.05,2.86)],.022,'rust',8)
def bunker():
    w=Works('steel_bunker',4)
    m=len(w.parts);pillar(w,-X,-Y);strut(w,-X,-Y);one=w.parts[m:];m=len(w.parts);pillar(w,X,-Y);strut(w,X,-Y);two=w.parts[m:];again(w,one,(-1,-1));again(w,two,(-1,-1))
    dome(w);walls(w);roof(w);door(w);cables(w);return w.build(longest=.7,dirt=.42,reach=.9,drips=.42)
# ---- the mast
def wire(w,a,b,sag,r=.006,mat='steel_dark',n=16):a,b=np.asarray(a,float),np.asarray(b,float);u=np.linspace(0,1,n)[:,None];w.rod(a+(b-a)*u-np.array([0,0,1.])*sag*4*u*(1-u),r,mat,5)
def mast():
    """Three-legged lattice, held by wires; what hangs on it was found in five different places."""
    w=Works('steel_mast',8);r=w.r;high,bay,side=21.,.6,.33;legs=[np.array([side*math.cos(t),side*math.sin(t),0]) for t in(math.pi/2,math.pi*7/6,math.pi*11/6)];z0=.62;n=int((high-z0)/bay)
    def base(P):
        d=box(P,(0,0,.18),(.80,.80,.30),.05);d=su(d,box(P,(0,0,.52),(.46,.46,.10),.03),.03);return d+.035*smooth01(fbm(P,.2,3,3),.30,.6)+.004*fbm(P,.05,4,2)
    w.solid(base,(-1,-1,-.15),(1,1,.8),.03,'stone',3000)
    lean=lambda z:np.array([.045*math.sin(z*.25),.03*(z/high)**2,0])
    for q in legs:
        w.rod([q+lean(z)+[0,0,z] for z in np.linspace(z0,high,16)],.030,'steel_dark',8,tone=.95)
        for z in np.arange(z0,high,3.0):                                                          # sections bolted at their flanges
            for s in(-.02,.02):w.lathe([(.030,-.009),(.068,-.009),(.068,.009),(.030,.009)],'rust',10,at=q+lean(z)+[0,0,z+s])
            for i in range(3):w.bolt(q+lean(z)+[.051*math.cos(i*2.1),.051*math.sin(i*2.1),z+.029],(0,0,1),.010,'rust')
        w.box(q+[0,0,z0],(.10,.10,.014),'rust',edge=.004)
        for a in(-1,1):
            for b in(-1,1):w.bolt(q+[a*.072,b*.072,z0+.014],(0,0,1),.013,'rust')
    for k in range(n):
        z=z0+.08+k*bay;mended=k in(9,10)
        for i in range(3):
            a,b=legs[i],legs[(i+1)%3];u,v=(a,b) if k%2 else (b,a);mat='steel_dark' if r.random()<.75 else 'rust'
            w.rod([a+lean(z)+[0,0,z],b+lean(z)+[0,0,z]],.0125,mat,6,lids=False)
            if not(mended and i==1):m=(u+v)/2+lean(z)+[0,0,z+bay/2]+r.normal(0,.012,3);w.rod([u+lean(z)+[0,0,z],m,v+lean(z+bay)+[0,0,z+bay]],.0110,mat,6,lids=False)
            else:w.rod([u*1.05+lean(z)+[0,0,z-.06],(u+v)*.5+r.normal(0,.03,3)+[0,0,z+bay/2],v*1.05+lean(z+bay)+[0,0,z+bay+.06]],.010,'rust',6);w.rod(np.array([u*1.06+lean(z)+[0,0,z-.02+.012*j]+.022*np.array([math.cos(j*2.2),math.sin(j*2.2),0]) for j in range(12)]),.004,'steel',4)
    for k in range(int((high-1.4)/.32)):                                                          # pegs to climb by
        z=1.1+k*.32;q=legs[1];d=q/np.linalg.norm(q);e=np.array([-d[1],d[0],0])*(1 if k%2 else -1);p=q+lean(z)+[0,0,z]
        if k in(13,30,31):continue
        w.rod([p,p+e*.15,p+e*.155+[0,0,.03]],.0085,'rust',6)
    for i in range(3):                                                                            # the wires, each with its block and its screw
        t=math.pi/2+i*2*math.pi/3;d=np.array([math.cos(t),math.sin(t),0]);A=d*8.4
        def block(P,A=A):Q=P-A.astype(F);return box(Q,(0,0,.02),(.42,.30,.24),.05,turned(z=math.degrees(t)))+.035*smooth01(fbm(P,.2,13+i,3),.28,.6)+.004*fbm(P,.05,4,2)
        w.solid(block,A-[.65,.65,.3],A+[.65,.65,.4],.034,'stone',1100);eye=A+[0,0,.42]-d*.10;w.rod([A+d*.06+[0,0,.05],eye],.020,'rust',8)
        for j,(z,sag) in enumerate(((10.4,.16),(18.8,.30))):
            top=legs[i]+lean(z)+[0,0,z];go=(top-eye)/np.linalg.norm(top-eye);s=eye+go*(.10+.05*j);w.rod([eye,s],.010,'rust',6);w.rod([s,s+go*.26],.015,'steel_dark',8);w.lathe([(.024,-.02),(.024,.02)],'rust',6,at=s+go*.05,rot=facing(go));w.lathe([(.024,-.02),(.024,.02)],'rust',6,at=s+go*.21,rot=facing(go));wire(w,s+go*.26,top,sag)
            for q in(.42,.50,.58):w.box(s+go*q,(.016,.016,.010),'steel',rot=facing(go),edge=.003)
            m=s+(top-s)*.86-[0,0,sag*.48];w.lathe([(0,-.075),(.030,-.055),(.040,0),(.030,.055),(0,.075)],'porcelain',10,at=m,rot=facing(go))
            w.box(top+[0,0,0],(.05,.05,.035),'rust',edge=.006)
    top=lean(high)+[0,0,high];w.prism([(1.25*q[0],1.25*q[1]) for q in legs],0,.022,'gunmetal',edge=.005,at=top)
    w.rod([top,top+[0,0,1.9]],.020,'steel',8);w.rod([top+[0,0,1.9],top+[0,0,3.3]],[.012,.005],'gun_steel',6)
    for i in range(4):t=i*math.pi/2+.4;w.rod([top+[0,0,1.86],top+[.62*math.cos(t),.62*math.sin(t),1.45]],.008,'gun_steel',6)
    a=top+[.16,-.10,0];w.lathe([(.075,0),(.075,.05),(.055,.06),(.055,.075)],'steel_dark',14,at=a);w.lathe([(.055,.075),(.062,.12),(.055,.19),(.028,.225),(0,.232)],'ad_red',16,at=a,tone=.9)
    for i in range(6):t=i*math.pi/3;w.rod([a+[.072*math.cos(t),.072*math.sin(t),.05],a+[.080*math.cos(t),.080*math.sin(t),.15],a+[.05*math.cos(t),.05*math.sin(t),.24],a+[0,0,.262]],.004,'rust',5)
    w.lathe([(.077,.13),(.081,.13),(.081,.137),(.077,.137)],'rust',14,at=a)
    def comb(z,turn_,long_,bars,mat):                                                            # a comb of rods that listens one way
        R=turned(z=turn_);c=lean(z)+[0,0,z];f=lambda x,y,h=0:c+R@np.array([x,y,h]);w.beam(f(0,-.20),f(0,-long_),.032,.032,mat,edge=.004);w.beam(f(0,-.15,-.34),f(0,-long_*.55),.02,.02,'rust',edge=.003)
        for i,y in enumerate(np.linspace(-.38,-long_+.06,bars)):h=.52-.035*i;bend=r.normal(0,.05);w.rod([f(-h,y+bend*.3,bend),f(0,y),f(h,y,0)],.0065,'gun_steel',6)
    comb(16.4,28,1.9,7,'steel');comb(13.2,-152,1.5,5,'rust')
    R=turned(-14,0,96);c=lean(8.6)+[0,0,8.6]+turned(z=96)@np.array([0,-.62,0]);p=[(0,0)]+[(x,.42*x*x) for x in np.linspace(.09,.62,9)];q=[(x+.012,z+.0) for x,z in p[::-1][:-1]]+[(.0,-.014)];D=R@facing((0,-1,0));w.lathe([(x,z) for x,z in p],'hull',30,at=c,rot=D,tone=.86);w.lathe([(x,z-.016) for x,z in p[::-1]],'steel_dark',30,at=c,rot=D);w.lathe([(.615,.150),(.640,.150),(.640,.172),(.615,.172)],'rust',30,at=c,rot=D)
    for i in range(3):t=i*2.094+.5;w.rod([c+D@np.array([.58*math.cos(t),.58*math.sin(t),.15]),c+D@np.array([0,0,.60])],.007,'rust',5)
    w.lathe([(.045,.55),(.045,.66),(0,.67)],'gunmetal',12,at=c,rot=D)
    for z in(8.35,8.85):w.beam(lean(z)+[0,0,z]+turned(z=96)@np.array([0,-.12,0]),c+[0,0,(z-8.6)*.4],.035,.035,'rust',edge=.004)
    q=legs[2]*1.13;                                                                              # what they hear goes down three cables into the box
    for i in range(3):e=np.array([-q[1],q[0],0])/np.linalg.norm(q)*(.022*(i-1));w.rod([q*(1+.05*(math.sin(z*1.3+i)*.5))+e+lean(z)+[0,0,z] for z in np.linspace((16.4,13.2,8.6)[i],1.75,30)]+[(.52,-.40+.03*i,1.5),(.62,-.34+.03*i,1.30)],.011,'gun_rubber',6)
    for z in np.arange(2.2,16,1.35):w.rod([q*k+[0,0,h]+lean(z)+[0,0,z] for k,h in((.86,0),(1.17,.01),(1.19,-.02),(.86,-.01))],.006,'cloth_yellow' if z%2<1 else 'rust',5)
    w.box((.62,-.30,.92),(.21,.16,.38),'olive',edge=.02);w.box((.62,-.468,.92),(.185,.012,.345),'olive',edge=.010,tone=.86);w.box((.62,-.30,1.325),(.245,.20,.018),'steel_dark',edge=.008,rot=turned(5))
    for i in range(6):w.box((.62,-.484,1.10+i*.026),(.10,.008,.004),'ad_black',rot=turned(28),edge=0)
    w.rod([(.76,-.482,.92),(.76,-.515,.92),(.76,-.515,.82)],.010,'gun_steel',8)
    for z in(.68,1.16):w.box((.445,-.478,z),(.018,.014,.04),'rust',edge=.004)
    for a in(-.14,.14):w.rod([(.62+a,-.30,.12),(.62+a,-.30,.56)],.022,'rust',8)
    w.rod(bez([(.55,-.30,.55),(.55,-.34,.30),(.72,-.60,.06),(1.05,-1.0,-.05)],14),.028,'gun_rubber',8)
    return w.build(longest=1.6,dirt=.40,reach=.35,drips=.30)
# ---- what lets them breathe
def flange(w,at,r,out=(0,0,1),n=10,mat='rust'):
    R=facing(out);w.lathe([(r-.03,-.016),(r+.065,-.016),(r+.065,.016),(r-.03,.016)],mat,26,at=at,rot=R)
    for i in range(n):t=i*2*math.pi/n;w.bolt(np.asarray(at)+R@np.array([(r+.035)*math.cos(t),(r+.035)*math.sin(t),.016]),out,.015,'steel_dark')
def bars(w,at,rx,rz,out,n=7,mat='rust',r=.011):
    R=facing(out);at=np.asarray(at,float)
    for i in range(n):x=-rx+2*rx*(i+.5)/n;h=rz*math.sqrt(max(.03,1-(x/rx)**2));w.rod([at+R@np.array([x,-h,0]),at+R@np.array([x,h,0])],r,mat,6)
def vent():
    """The great stack: air goes down here, through a hood that turns its back to the wind and to grenades."""
    w=Works('steel_vent_stack',12)
    def collar(P):
        x,y,z=P.T;d=box(P,(0,0,.32),(.98-.10*0,.98,.62),.05);d=np.maximum(d,(np.maximum(np.abs(x),np.abs(y))+z*.42-1.32)*.92);d=su(d,np.maximum(np.hypot(x,y)-.62,np.abs(z-.98)-.07),.03);d=ss(d,np.abs(z-.36-.004*np.sin(x*8))-.008,.012);return d+.040*smooth01(fbm(P,.22,21,3),.28,.58)+.004*fbm(P,.05,22,2)
    w.solid(collar,(-1.15,-1.15,-.3),(1.15,1.15,1.2),.032,'stone',5200)
    w.lathe([(.44,1.0),(.44,2.62)],'steel_dark',30,wob=.006,tone=.9);flange(w,(0,0,1.075),.44);flange(w,(0,0,2.55),.44,mat='steel_dark')
    arc=[];n=9                                                                                    # the bend, in welded segments
    for i in range(n+1):t=math.pi/2*i/n;arc.append((np.array([0,-.62*(1-math.cos(t)),2.62+.62*math.sin(t)]),np.array([0,math.sin(t)*-1,math.cos(t)])))
    a=ring(30,1.);p=[]
    for c,d in arc:R=facing(d);p.append(c+a@(R[:,:2].T)*.44)
    p=np.array(p);f=[(i*30+j,i*30+(j+1)%30,(i+1)*30+(j+1)%30,(i+1)*30+j) for i in range(n) for j in range(30)];w.put(p.reshape(-1,3),f,'steel_dark',tone=.9,smooth=8+40*0+20)
    for c,d in arc[1:-1]:w.lathe([(.438,-.008),(.449,-.005),(.449,.005),(.438,.008)],'rust',30,at=c,rot=facing(d))
    m=arc[-1][0];o=np.array([0,-1.,0]);R=facing(o);w.lathe([(.44,0),(.46,.05),(.56,.34),(.585,.34),(.585,.375),(.54,.375),(.43,.05),(.40,0)],'steel_dark',32,at=m,rot=R);w.lathe([(.42,.02),(0,.02)],'ad_black',24,at=m,rot=R,tone=.35);bars(w,m+o*.30,.53,.53,o,9)
    for h in(-.2,.2):w.rod([m+o*.31+[-.51,0,h],m+o*.31+[.51,0,h]],.010,'rust',6)
    w.put(*_visor(m+o*.36),'gunmetal',smooth=30,tone=.9)
    for i in range(6):z=1.22+i*.27;w.rod([(-.13,.42,z),(-.13,.56,z),(.13,.56,z),(.13,.42,z)],.012,'rust',7)
    w.box((.0,-.455,1.62),(.21,.028,.26),'gunmetal',edge=.012)                                    # a door to clean it by
    for a_ in(-.16,.16):
        for z in(1.42,1.82):w.bolt((a_,-.483,z),(0,-1,0),.016,'rust')
    w.rod([(-.07,-.48,1.62),(-.07,-.53,1.62),(.07,-.53,1.62),(.07,-.48,1.62)],.011,'gun_steel',7)
    w.lathe([(.085,.9),(.085,2.05)],'rust',14,at=(.70,.46,0));w.lathe([(.075,2.05),(.13,2.12),(.17,2.12),(.17,2.135),(.10,2.24),(0,2.27)],'rust_dark',16,at=(.70,.46,0))
    for i in range(3):t=i*2.09;w.rod([(.70+.08*math.cos(t),.46+.08*math.sin(t),2.0),(.70+.13*math.cos(t),.46+.13*math.sin(t),2.14)],.007,'rust',5)
    w.rod(bez([(.70,.46,1.55),(.45,.40,1.58),(.40,.22,1.56)],8),.022,'copper_worn',8);gauge(w,(.445,-.16,1.75),(1,-.35,0));return w.build(longest=.6,dirt=.42,reach=.6,drips=.5)
def _visor(c):
    p=[];n=14
    for y,k in((0,1.),(-.34,1.04)):
        for i in range(n+1):t=math.pi*(.06+.88*i/n);p.append(c+np.array([.60*k*math.cos(t),y,.60*k*math.sin(t)-.10*(y<0)]))
    q=[x+np.array([0,0,-.014]) for x in p];m=n+1;return np.array(p+q),[(i,i+1,m+i+1,m+i) for i in range(n)]+[(2*m+i+1,2*m+i,3*m+i,3*m+i+1) for i in range(n)]+[(m+i,m+i+1,3*m+i+1,3*m+i) for i in range(n)]+[(i+1,i,2*m+i,2*m+i+1) for i in range(n)]+[(0,m,3*m,2*m),(n+m,n,2*m+n,3*m+n)]
def gauge(w,at,out):R=facing(out);w.lathe([(.055,0),(.060,.03),(.052,.035),(.048,.028),(0,.028)],'gun_brass',16,at=at,rot=R);w.lathe([(.047,.029),(0,.029)],'gun_white',16,at=at,rot=R,tone=.7);w.rod([np.asarray(at)+R@np.array([0,0,.031]),np.asarray(at)+R@np.array([.03,.02,.031])],.0025,'ad_black',4)
def low_vent():
    """Used air comes out under a cap as heavy as a manhole."""
    w=Works('steel_vent_low',16)
    def drum(P):
        x,y,z=P.T;r=np.hypot(x,y);d=np.maximum(r-.74+.05*z,np.maximum(z-.62,-z-.3));d=ss(d,np.maximum(r-.52,.30-z),.02);return d+.035*smooth01(fbm(P,.2,24,3),.28,.58)+.004*fbm(P,.05,25,2)
    w.solid(drum,(-.9,-.9,-.25),(.9,.9,.75),.028,'stone',3600);w.lathe([(.52,.34),(0,.34)],'ad_black',20,tone=.3)
    for i in range(3):z=.66+.075*i;w.lathe([(.50,z),(.66,z-.045),(.665,z-.037),(.51,z+.010)],'rust' if i==1 else 'steel_dark',30)
    for i in range(8):t=i*math.pi/4+.2;w.rod([(.54*math.cos(t),.54*math.sin(t),.45),(.54*math.cos(t),.54*math.sin(t),.90)],.016,'rust',7)
    w.lathe([(0,.86),(.74,.86),(.78,.875),(.78,.90),(.74,.93),(.42,1.0),(.16,1.03),(0,1.03)],'gunmetal',36,wob=.012)
    for i in range(12):t=i*math.pi/6;w.bolt((.69*math.cos(t),.69*math.sin(t),.932),(0,.0,1),.017,'rust')
    w.rod([(-.12,0,1.02),(-.12,0,1.10),(.12,0,1.10),(.12,0,1.02)],.014,'rust',7);w.rod([(-.3,.1,1.0),(-.28,.12,1.04)],.02,'rust',6);return w.build(longest=.5,dirt=.45,reach=.4,drips=.5)
def bank():
    """Earth pushed up with a machine and never moved again; a man can lie behind it."""
    w=Works('steel_berm',20);r=w.r;line=lambda x:.55-.035*x*x
    def f(P):
        x,y,z=P.T;u=y-line(x);h=1.55*smooth01(np.abs(x),7.2,3.4)*np.exp(-(u/1.35)**2)*(1+.10*fbm(P*V3(1,1,0),1.6,31,3))+.10*fbm(P*V3(1,1,0),.6,32,3)*smooth01(np.abs(x),7.,4.)-.06;return np.maximum((z-h)*.72,-.25-z)
    w.solid(f,(-7.6,-4.6,-.25),(7.6,3.6,2.),.07,'soil',9000,smooth=80)
    level=lambda x,y:1.55*float(smooth01(np.float64(abs(x)),7.2,3.4))*math.exp(-((y-line(x))/1.35)**2)
    for row in range(3):
        for i in range(7-row):x=-1.95+.62*i+.31*row+r.normal(0,.03);y=line(x)-.42+r.normal(0,.03);bag(w,(x,y,level(x,y)+.06+.165*row),r.normal(0,8),r)
    for i in range(3):x=2.5+.5*i;bag(w,(x,-.95+.4*i*0+r.normal(0,.2),level(x,-.95)+.05),r.uniform(0,90),r)
    for i in range(46):x=r.uniform(-6.5,6.5);y=line(x)+r.normal(0,1.2);k=r.uniform(.03,.12)*(1.8 if r.random()<.12 else 1);pebble(w,(x,y,level(x,y)+k*.15),k,'stone' if r.random()<.4 else 'rock',r)
    for x,l in((-3.4,8),(3.9,-14)):w.rod([(x,line(x)+.3,.5),(x+.02*l,line(x)+.3,level(x,line(x))+1.05)],.028,'rust',8)
    wire(w,(-3.4+.16,line(-3.4)+.3,2.2),(3.9-.28,line(3.9)+.3,2.0),.28,.008,'rust');return w.build(longest=.8,dirt=.1,reach=.5,drips=.05)
def bag(w,at,h,r):
    """A sack of sand, slumped, tied at one end."""
    u,v=np.meshgrid(np.linspace(0,1,13),np.linspace(0,2*np.pi,14,endpoint=False),indexing='ij');L=.31;s=np.power(np.clip(1-np.abs(2*u-1)**3.2,0,1),.5);x=(u*2-1)*L;y=.165*s*np.sign(np.cos(v))*np.abs(np.cos(v))**.8;z=.082*s*np.sign(np.sin(v))*np.abs(np.sin(v))**.75;p=np.stack([x,y,z],-1).reshape(-1,3);p[:,2]-=.018*np.cos(p[:,0]/L*2.6);p+=.010*np.stack([fbm((p+at).astype(F),.11,40+i,3) for i in range(3)],1);n=14;f=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j) for i in range(12) for j in range(n)];w.put(p,[q[::-1] for q in f],'cloth_brown' if r.random()<.3 else 'cloth',at=at,rot=turned(r.normal(0,4),r.normal(0,4),h),tone=r.uniform(.72,.95),smooth=60);w.box(np.asarray(at)+turned(z=h)@np.array([L+.012,0,0]),(.022,.075,.018),'cloth',rot=turned(0,8,h),edge=.006,tone=.8)
SCENES={'steel_bunker':dict(front=((-6.6,-11.5,3.2),(0,0,1.7),32),above=((8.5,-9.5,9.5),(0,0,1.5),35),door=((-1.6,-6.4,1.65),(-.4,-3.1,1.45),40),back=((9.5,9.0,3.6),(0,0,1.8),34),near=((-6.3,-4.9,1.7),(-4.1,-3.0,1.9),38),far=((-38,-92,1.7),(0,0,2),50)),
 'steel_mast':dict(whole=((-15,-24,1.7),(0,0,10.6),32),foot=((-2.4,-3.6,1.7),(.1,0,1.2),35),top=((-5,-9,16.5),(0,0,18.4),40),wire=((-10.8,-6.2,1.5),(-6.9,-3.9,.6),40)),'steel_vent_stack':dict(front=((-2.9,-5.6,1.8),(0,-.2,1.6),40),near=((-1.4,-2.2,1.7),(0,-.4,2.2),35),back=((3.2,4.2,1.8),(0,0,1.5),40)),
 'steel_vent_low':dict(front=((-1.7,-3.2,1.65),(0,0,.5),42)),'steel_berm':dict(front=((-5,-10,2.2),(0,0,.8),32),near=((-2.2,-4.4,1.7),(0,0,1.4),35))}
KINDS={'steel_bunker':bunker,'steel_mast':mast,'steel_vent_stack':vent,'steel_vent_low':low_vent,'steel_berm':bank}
def leaves():
    """The game's own sliding doors in their place, for pictures only."""
    for side,shift in(('right',1.045),('left',-1.045)):
        old=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=f'D:/code/OpenNV/runtime/assets/classic/architecture/cell_steel_car_{side}.glb');new=[o for o in bpy.data.objects if o not in old]
        for o in new:
            if o.parent is None:o.location=(DOOR+shift,-2.56,0)
if __name__=='__main__':show(KINDS,SCENES,{'steel_bunker':leaves})
