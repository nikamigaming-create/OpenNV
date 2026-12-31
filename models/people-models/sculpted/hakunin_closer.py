"""Hakunin: a heavy old man, his face smeared with chalk and faint teeth brushed over his mouth, in a half mask of openwork bone with bull's horns; knobbed
antlers behind his shoulders, and a mossy hide that toggles hold together over his bare chest."""
import sys;sys.path.insert(0,__file__.replace('\\','/').rsplit('/',1)[0])
from man import *
from looks import flesh as wet_flesh
from lt_body import touch
HO=V3(0,3,170);place=lambda P,back=False:P-HO if back else P+HO
line=lambda x:-6.95-.030*x*x+.12*x                                                             # his mouth falls from his right to his left
EYE=(3.35,7.15,.1);ER=1.42
def crooked(P):
    """No face is its own mirror: the chin goes to one side, one brow sits higher."""
    x,y,z=P.T;q=P.copy();q[:,0]-=.42*smooth01(-z,3.,11.)+.22*np.exp(-((z+3.4)/2.)**2)*smooth01(y,5,9);q[:,2]+=.28*smooth01(-x,1.5,5.5)*smooth01(-z,1.,5.);q[:,2]-=.34*np.exp(-((x+3.3)/2.2)**2-((z-2.3)/1.5)**2)*smooth01(y,3,6);return q
def gaunt(P):
    """An old man's narrow head: the sides drawn in, least at the temples and most at the corners of the jaw, and the face a little longer below the nose."""
    q=P.copy();q[:,0]/=np.interp(P[:,2],[-21,-14,-10.5,-7.5,-4.5,-1.5,2.5,7],[.90,.88,.87,.87,.90,.93,.965,.98]).astype(F);q[:,2]=np.where(P[:,2]<-4,-4+(P[:,2]+4)/1.045,P[:,2]);return q
def solid(P):
    P=crooked(P);P=P+.16*np.stack([fbm(P,4.2,51,2),fbm(P,4.2,52,2),fbm(P,4.2,53,2)],1).astype(F);x,y,z=P.T;own=P;P=gaunt(P);B=lambda f,k=None:both(P,f,k)
    d=ell(P,(0,-1.4,4.),(7.8,9.4,8.));d=su(d,ell(P,(0,1.2,5.2),(7.2,7.8,6.2)),2.);d=su(d,ell(P,(0,1.4,-2.4),(7.1,6.9,7.)),2.2)
    d=su(d,ell(P,(0,3.3,-7.4),(5.8,5.4,4.0)),2.);d=su(d,ell(P,(0,7.1,-10.0),(2.75,2.6,2.2)),1.4);d=su(d,B(lambda q:ell(q,(5.25,.9,-5.8),(2.2,3.9,3.6),turn(0,6,0))),2.)    # broad and full, a round chin
    d=su(d,B(lambda q:ell(q,(5.0,4.6,-2.9),(2.1,2.2,1.7))),1.5);d=su(d,ell(P,(0,.4,-10.7),(4.5,4.3,1.5)),1.3)                                                       # cheeks, and the soft of the throat
    d=su(d,B(lambda q:tube(q,[(2.1,8.1,-2.3),(5.3,6.6,-1.9),(7.5,1.9,-1.1)],[1.05,1.3,1.],.6)),1.3)
    d=ss(d,B(lambda q:ell(q,(6.35,5.9,-5.9),(1.75,3.1,2.5),turn(0,-14,0))),1.1);d=ss(d,B(lambda q:ell(q,(8.9,4.6,3.1),(1.7,2.9,2.3))),1.1);d=su(d,ell(P,(0,6.9,-6.5),(3.35,2.75,2.75)),1.1);d=ss(d,B(lambda q:ell(q,(3.4,10.,.1),(2.5,3.0,1.8))),.85)
    d=su(d,B(lambda q:tube(q,[(.6,8.75,1.95),(3.2,8.75,2.65),(6.3,5.8,2.)],[.75,.82,.35],.6)),1.5);d=su(d,tube(P,[(0,8.6,2.),(0,9.5,-.4),(.1,10.1,-2.45)],[.80,.95,1.40],.6),.85);d=su(d,B(lambda q:ell(q,(1.85,8.8,-2.95),(1.15,1.4,1.0))),.6);d=ss(d,B(lambda q:ell(q,(1.12,9.75,-3.95),(.62,.95,.46),turn(14,0,-20))),.2)
    P=own;u=bez([(-3.5,6.6,line(-3.5)),(-1.6,8.85,line(-1.6)+.42),(0,9.35,line(0)+.38),(1.6,8.85,line(1.6)+.42),(3.5,6.6,line(3.5))],28);l=bez([(-3.5,6.6,line(-3.5)),(-1.6,8.75,line(-1.6)-.52),(0,9.25,line(0)-.58),(1.6,8.75,line(1.6)-.52),(3.5,6.6,line(3.5))],28)
    slit=.10+.17*smooth01(x,-1.6,1.8);d=su(d,tube(P,u,.38,.1),.5);d=su(d,tube(P,l,.64,.1),.6);slot=np.maximum(np.maximum(np.abs(z-line(x))-np.clip(slit*(1-(np.abs(x)/3.25)**4),-1,1),np.abs(x)-3.25),-(y-2));d=ss(d,slot*.8,.1);d=ss(d,ell(P,(0,4.8,-7.05),(3.2,3.8,1.7)),.2)
    for k,open_,low in ((1,.30,-.18),(-1,.21,-.28)):d=np.where(x*k>=0,lids(d,P,V3(*EYE)*V3(k,1,1),ER,open_,1.62,low,bulge=.40,drop=-.05),d);d=su(d,ear(gaunt(P),(7.65*k,-1.1,-.9),k,1.),.35)
    P=gaunt(P);d=su(d,cone(P,(0,-2.8,-6),(0,-5.4,-21),6.1,8.3),1.6)
    for k,e in ((1,.86),(-1,.72)):d=su(d,tube(P,[(6.3*k,-1.2,-7.5),(4.5*k,2.0,-13.5),(1.7*k,2.7,-20)],[.75*e,.95*e,.85*e],.4),.55)                                    # the cords of the neck
    return su(d,ell(P,(-.15,2.9,-14.6),(1.05,1.25,1.5)),.7)                                    # a neck as wide as the jaw
def sculpt(step):
    p,q=mesh_of(lambda P:np.maximum(solid(P),-(P[:,2]+18.5)),(-12,-16,-19.5),(12,14,14),step);s=Skin(p,q);s.fleshy=True;log('head',len(p));s.smooth(2,.5);x,y,z=s.p.T;K=s.stroke;D=np.zeros(len(p),F);any_=np.random.default_rng(77);K=lambda l,w,d,*o:s.stroke([(u+any_.normal(0,.16),v+any_.normal(0,.16)) for u,v in l],w*any_.uniform(.7,1.35),d*any_.uniform(.45,1.45),*o)
    for k,j in ((1,1.),(-1,1.25)):                                                               # one cheek hangs more than the other
        D+=K([(k*2.1,-3.5),(k*3.3,-5.1),(k*4.1,-7.2),(k*3.8,-9.2)],.26,.46*j,.4);D+=K([(k*1.5,-1.75),(k*3.3,-2.35),(k*5.2,-1.55)],.17,.36*j,.5);D+=K([(k*1.8,-2.5),(k*3.6,-3.25),(k*5.4,-2.5)],.15,.20*j,.4);D+=K([(k*2.95,-8.),(k*2.8,-9.6)],.20,.34*j,.4);D+=K([(k*5.2,-4.2),(k*5.6,-6.4),(k*5.1,-8.6)],.24,.24*j,.4)
        D+=K([(k*.55,3.4),(k*.75,2.2)],.16,.30);D+=K([(k*1.8,1.9),(k*3.5,2.1),(k*5.3,1.3)],.14,.26)
        for i in range(4):D+=K([(k*(5.2+.1*i),.5-.45*i),(k*6.2,.6-.7*i),(k*7.,.75-1.05*i)],.09,.13)
        for i in range(4):D+=K([(k*(1.0+.55*i),line(k*(1.+.55*i))+1.25),(k*(1.05+.6*i),line(k*(1.+.55*i))+.55)],.07,.07)
    for l in ([(-5.2,3.4),(-3.4,4.5),(-1.2,4.1)],[(-.6,4.6),(1.5,4.2),(3.1,4.9),(5.3,3.9)],[(-4.2,5.9),(-2.1,5.5),(.8,6.1)],[(1.9,6.2),(3.6,5.8),(4.9,6.3)],[(-2.9,7.3),(-.4,7.),(1.7,7.5)]):D+=K(l,.26,.16,.5)
    for h in (-13.2,-15.4):D+=K([(-6,h+.7),(-1.5,h-.1),(2,h+.1),(6,h+.8)],.22,.26,.4)
    D+=K([(0,-4.9),(0,-6.)],.24,.14,.5)+K([(-2.1,-8.7),(-.2,-9.05),(1.9,-8.9)],.55,.30,.7);c1,c2,_=cells(s.p,.30,9);D-=.013*np.exp(-((c2-c1)/.05)**2);D+=fbm(s.p,.6,31,3)*.016
    s.push(D);return paint_on(s)
# ---- what is painted on him
round_=lambda P:np.arctan2(P[:,0],P[:,1]-.4)*8.9                                               # how far round the face a place is, in centimetres; his right is above 0
def meet(u):
    """Where the two painted rows meet: along his lips, and on over the cheeks at the same slant."""
    c=np.clip(u,-3.1,3.1);return line(c)+.10*(u-c)+.03*np.abs(u-c)**1.5
def teeth():
    """(row, middle, half breadth, height, lean, strength, taper, smeared) of every dab: large and clear on his right, small and faint on his left, no two alike."""
    r=np.random.default_rng(58);out=[]
    for row,broad,tall in ((1,.37,2.45),(-1,.31,2.05)):
        u=-3.7
        while u<6.5:
            f=np.interp(u,[-3.7,0,3.,6.5],[.42,.78,1.14,1.08]);w=broad*f*r.uniform(.62,1.30)
            if r.random()>.05:out.append((row,u+w,w,tall*f*r.uniform(.62,1.22)*(1-.18*(abs(u)/6.5)**3),r.uniform(-.22,.22),np.interp(u,[-3.6,-1.2,2.,5.4],[.08,.55,1.,1.])*r.uniform(.62,1.),r.uniform(.22,.55),r.random()<.20))
            u+=2*w+f*r.uniform(.10,.46)
    return out
def in_mouth(P):return smooth01(nrm((P-V3(0,4.8,-7.05))/V3(3.2,3.8,1.7)),1.10,1.02)
def paint_on(s):
    """Masks of the paint, laid on with a finger, and the hair's breadth by which thick paint stands off the skin."""
    P=s.p;x,y,z=P.T;a=np.abs(x);front=smooth01(y,0.,2.5);w1,w2,w3=fbm(P,2.2,40,4),fbm(P,.55,41,3),fbm(P,.16,42,2);out=1-in_mouth(P);near_eye=np.stack([a,y,z],1)-V3(*EYE)
    smear=fbm(np.stack([x*.55+z*.5,y*.5,z*.42],1),.62,44,3);big=np.where(x>0,1.,1.20);z0=np.where(x>0,.85,.45);far=nrm(np.stack([(a-np.where(x>0,3.75,3.5)-np.where(x>0,-.22,.16)*(z+.5))/2.6,(z+z0)/np.where(z>-z0,2.45,np.where(x>0,3.1,2.7))],1))/big+.22*w1+.32*smear;lid=nrm(near_eye[:,[0,2]]*V3(.80,1.,0)[:2]);s.m['socket']=(np.maximum(smooth01(far,1.40,.48),smooth01(lid+.25*w1,2.35,1.35))*front*np.where(x>0,.90,1.)).astype(F)     # rubbed in with the ball of the thumb, one side heavier
    hollow=np.where(x>0,.55*np.exp(-((a-5.5)/1.0)**2-((z+5.6)/2.6)**2),.75*np.exp(-((a-5.1)/1.1)**2-((z+4.9)/2.2)**2));s.m['dried']=np.clip(hollow*(.8+.9*w1)+.5*np.exp(-((far-1.05)/.16)**2)*smooth01(3.9-a+.9*w1-.5*z,0,2.2)*(.6+.8*w2)*front,0,1)
    n=nrm((P-V3(0,9.7,-3.45))/V3(2.75,2.4,1.15))+.14*w2+.08*w1;s.m['nosepaint']=smooth01(n,1.18,.70)*(z<-2.2+.5*w1)
    u=round_(P);tooth=np.zeros(len(P),F);lined=np.zeros(len(P),F);near=np.where((np.abs(u)<7.9)&(z>-11.4)&(z<-3.9)&(y>1)&(out>.02))[0];v=z[near]-meet(u[near]);uu=u[near]+.12*w2[near];hair=fbm(P[near]*V3(1,1,.16),.17,45,2);pen=.035+.13*smooth01(fbm(P[near],.9,46,2),-.10,.45);ink=smooth01(fbm(P[near],.7,47,3),-.16,.16);power=np.interp(uu,[-3.8,-1.2,1.6,3.],[.0,.45,1.,1.])
    for i,(row,mid,w,h,lean,strong,thin,smeared) in enumerate(teeth()):
        q=(v*row-.09)/h;half=w*(1.-thin*np.clip(q,0,1)**1.2);du=np.abs(uu-mid-lean*v*row-.09*np.sin(v*(1.4+i%3)+i*2.1))-half;dv=np.maximum(-q,q-1)*h;c=.6*w;sd=np.minimum(np.maximum(du,dv)+c,0)+np.hypot(np.maximum(du+c,0),np.maximum(dv+c,0))-c+.07*w2[near]+.05*hair
        on=smooth01(-sd,-.05-.20*smeared,.13+.10*smeared)*strong*(1-.35*smeared)*(1-.45*np.clip(q,0,1)**2);tooth[near]=np.maximum(tooth[near],on);lined[near]=np.maximum(lined[near],strong*np.exp(-((sd-.03)/pen)**2)*(1-on)*ink)
    crease=1-.45*np.exp(-(v/.20)**2);tooth[near]*=crease*(.55+.45*smooth01(hair,-.45,.15));band=np.zeros(len(P),F);band[near]=power*smooth01(np.where(uu>0,7.2,5.3)-np.abs(uu),0,1.2)*np.maximum(np.exp(-(np.maximum(np.abs(v)-.10,0)/(.26+.18*w1[near]))**2),.85*smooth01(np.interp(uu,[-3,2,5],[1.1,1.9,2.4])+.8*w1[near]+.25*hair-np.abs(v),0,1.1))*(1-tooth[near]);s.m.update(toothpaint=tooth*out,lined=np.clip(lined*out,0,1),jawpaint=np.clip(band*out,0,1))
    v=z-meet(u);s.m['dirt']=np.clip(out*(np.exp(-((u-4.7)/1.35)**2-((v+.1)/(.50+.35*w1))**2)*(.75+.9*w2)+np.where(x>0,1.,.55)*np.exp(-((a-1.95-.18*(z+.3))/.55)**2-((z+.45)/.95)**2)*(.8+.7*w2))*(y>2),0,1).astype(F);s.m['chalk']=np.clip((1-.80*smooth01(-z+.9*w1-.10*y,9.6,12.2))*(1-.55*smooth01(4.-y+1.5*w1,0,5.))*(.92+.35*w1)*out,0,1).astype(F);s.m['inside']=in_mouth(P).astype(F);s.push(.008*w3*s.m['chalk'])
    s.m['cup']=s.cup(7);s.m.update(red=.25*(a>7.4)*(z<4)+0*x,beard=0*x,lip=(.5*np.exp(-((np.abs(z-line(x))-.42)/.3)**2)*smooth01(3.2-a,0,.6)*(y>5)).astype(F),raw=(.6*np.exp(-((nrm(near_eye)-ER-.12)/.12)**2)*(np.abs(z)<.7)*(y>6)).astype(F));return s
def vein(s,size,wide,seed=1.):n=s.noise(size,4,.6,warp=seed);return s.mul(s.ramp(n,.5-wide,.5),s.ramp(n,.5,.5+wide,1,0))
def painted(name):
    """Living skin under old chalk, cracked where it lies thick and rubbed thin where he sweats."""
    def paint(s,skin,ro,n):
        at=s.attr;big=s.noise(2.4,6,.68,warp=.5);mid=s.noise(.6,6,.7);fine=s.noise(.10,4,.65);rough=s.math('SUBTRACT',mid,.5);there=s.mul(at('chalk'),s.ramp(s.add(big,s.mul(rough,.5)),.18,.44));crack=s.mul(s.math('MAXIMUM',vein(s,.9,.012,1.6),s.mul(vein(s,.42,.016,1.2),.6)),s.ramp(s.noise(1.8,4),.42,.60))
        c=s.mix(s.add(.10,s.mul(there,.58)),skin,s.mix(s.ramp(mid,.36,.66),(.47,.425,.295),(.62,.58,.44)));c=s.mix(s.mul(s.ramp(s.noise(3.2,5,.65),.44,.64),.55),c,(.24,.145,.080));c=s.mix(s.mul(s.mul(there,s.ramp(s.noise(3.6,4),.50,.66)),.30),c,(.33,.35,.22));c=s.mix(s.mul(there,s.mul(crack,.72)),c,(.13,.07,.04));c=s.mix(s.mul(there,s.mul(s.ramp(s.cell(.085),.0,.34,1.,0.),s.mul(s.ramp(big,.42,.62),.35))),c,(.20,.12,.065));c=s.mix(s.ramp(at('cup'),.12,.95,0,.66),c,(.105,.052,.027))
        c=s.mix(s.ramp(s.add(at('dried'),s.mul(rough,.6)),.20,.75,0,.80),c,s.mix(s.ramp(fine,.35,.65),(.17,.035,.018),(.075,.020,.012)));c=s.mix(s.ramp(s.add(at('socket'),s.mul(rough,.45)),.08,.55,0,.98),c,s.mix(s.ramp(mid,.34,.68),(.012,.008,.006),(.050,.026,.017)));c=s.mix(s.ramp(s.add(at('nosepaint'),s.mul(rough,.7)),.16,.80,0,.93),c,s.mix(s.ramp(mid,.35,.65),(.020,.012,.009),(.070,.036,.021)))
        stroke_=s.noise(.20,4,.7,at=s.scaled((1.,1.,.22)));wear=s.mul(s.ramp(s.noise(.42,6,.75),.32,.52,.45,1.),s.ramp(stroke_,.28,.48,.60,1.))                      # the brush ran down, and years of talk have rubbed it off
        c=s.mix(s.mul(s.ramp(at('jawpaint'),.05,.62,0,.88),s.ramp(mid,.30,.58,.72,1.)),c,(.060,.028,.016));c=s.mix(s.mul(at('lined'),s.ramp(mid,.30,.52,.70,1.)),c,(.030,.014,.009))
        c=s.mix(s.mul(s.ramp(s.add(at('dirt'),s.mul(rough,.5)),.16,.70),.80),c,s.mix(s.ramp(fine,.35,.65),(.150,.030,.017),(.070,.018,.011)));c=s.mix(s.mul(s.ramp(at('toothpaint'),.10,.66),s.mul(wear,.92)),c,s.mix(s.ramp(stroke_,.35,.65),(.52,.455,.32),(.69,.64,.50)))
        c=s.mix(at('inside'),c,(.055,.013,.010))
        dry=s.mix(there,ro,.80);dry=s.mix(at('inside'),dry,.28);return c,dry,0.,s.bump(s.mul(there,s.math('SUBTRACT',1,crack)),.014,s.bump(s.mul(there,fine),.007,n))
    return human_skin(name,pale=(.31,.175,.098),deep=(.175,.090,.048),red=(.27,.085,.045),rough=.55,sheen=.08,spots=.4,paint=paint)
def tine(line_,r0,r1,knob=0.):
    ln=bez(line_,30);k=len(ln);t=np.linspace(0,1,k);r=r0+(r1-r0)*t+knob*np.exp(-((t-.93)/.09)**2);return ln,r
def bone_tube(G,ln,r,mat,step,rough=.12,seed=1,**m):
    lo,hi=ln.min(0)-r.max()*1.6-.3,ln.max(0)+r.max()*1.6+.3;p,q=mesh_of(lambda P:tube(P,ln,r,.05),lo,hi,step);s=Skin(p,q);s.push(fbm(s.p,max(.6,r.max()*1.1),seed,4)*rough);i=np.array([np.argmin(((ln-a)**2).sum(1)) for a in s.p[::1]]) if len(s.p)<60000 else np.zeros(len(s.p),int);G.add(s.p,s.q,mat,root=1-i/len(ln),who=.0*s.p[:,0]+(seed*.37)%1)
def on_skull(way):
    """Places on the skull: degrees round from the middle of the face (his right is above 0), degrees up from the eyes (past 90: down behind), and how far off the skin."""
    a,e=np.radians(way[:,0]),np.radians(way[:,1]);u=np.stack([np.sin(a)*np.cos(e),np.cos(a)*np.cos(e),np.sin(e)],1).astype(F);c=V3(0,-1.3,1.5);far=np.full(len(way),26.,F)
    for _ in range(60):far-=solid(c+u*far[:,None])*.8
    return c+u*(far+way[:,2])[:,None],u
# The web of the mask, rib by rib as it grew: (round, up, off the skin, half thickness). Close and tangled over his right brow, one wide hole over his left; nothing is repeated.
WEB=[[(2,15,.2,.50),(-4,24,.25,.60),(5,35,.2,.34),(1,47,.3,.52),(-9,60,.2,.28),(-6,76,.25,.46),(10,92,.2,.30),(4,112,.25,.44),(-12,134,.2,.24),(-4,152,.2,.40)],
     [(-1,18,.2,.55),(-13,13,.25,.50),(-26,17,.2,.24),(-41,16,.25,.42),(-55,24,.25,.20),(-70,21,.6,.17),(-81,28,1.3,.04)],
     [(-4,24,.2,.46),(-15,33,.25,.28),(-21,47,.2,.50),(-36,59,.3,.24),(-56,57,.2,.42),(-74,43,.25,.27),(-82,24,.2,.48),(-88,8,.2,.24)],
     [(1,47,.2,.36),(-13,54,.3,.20),(-26,68,.2,.33),(-58,75,.3,.18),(-86,60,.2,.36),(-104,40,.25,.22),(-112,20,.2,.30)],
     [(-9,60,.2,.24),(-23,57,.75,.30),(-34,49,.7,.18),(-43,45,.5,.20),(-49,37,.8,.04)],
     [(-74,43,.2,.27),(-96,52,.25,.42),(-122,44,.2,.22),(-146,58,.25,.36),(-170,46,.2,.20),(-184,30,.2,.34)],
     [(-122,44,.2,.24),(-128,27,.4,.30),(-141,13,.8,.05)],
     [(-88,8,.2,.24),(-110,20,.25,.42),(-135,16,.2,.24),(-160,25,.25,.44),(-183,18,.2,.28),(-206,26,.25,.40),(-232,15,.2,.22),(-256,23,.25,.38),(-275,9,.2,.28)],
     [(2,17,.2,.48),(11,10.5,.25,.32),(21,13,.3,.22),(27,20,.25,.38),(22,27.5,.3,.18),(12,25,.25,.27),(2,22,.2,.34)],
     [(21,13,.3,.24),(33,8.5,.4,.32),(43,11.5,.6,.15),(53,4,1.1,.04)],
     [(27,20,.2,.32),(40,24,.25,.50),(49,18.5,.2,.22),(63,26,.25,.40),(76,15,.2,.22),(86,8,.2,.36)],
     [(5,35,.2,.38),(17,32,.25,.22),(29,39,.2,.40),(41,34,.3,.18),(49,18.5,.2,.28)],
     [(17,32,.2,.24),(20,44,.3,.36),(31,53,.2,.20),(46,49,.25,.38),(60,39,.2,.18),(63,26,.2,.30)],
     [(29,39,.2,.18),(37,44,.35,.13),(46,49,.2,.20)],
     [(1,47,.2,.40),(12,56,.25,.22),(24,63,.2,.42),(45,67,.25,.20),(68,55,.2,.38),(84,38,.25,.20),(92,20,.2,.33)],
     [(31,53,.2,.20),(26,60,.4,.24),(35,74,.9,.04)],
     [(60,39,.25,.26),(70,46,.85,.32),(73,58,.9,.18),(62,71,.5,.28),(38,82,.3,.18),(3,90,.2,.30)],
     [(84,38,.2,.24),(104,50,.25,.40),(130,42,.2,.20),(156,55,.25,.38),(178,45,.2,.22)],
     [(104,50,.2,.26),(112,68,.35,.16),(150,78,.2,.34),(188,70,.2,.18)],
     [(46,49,.25,.34),(54,56,.6,.36),(57,60,.8,.30)],
     [(12,25,.2,.16),(15,29,.3,.12),(17,32,.2,.17)]]
def grown(l,seed):
    """A rib as it grew: it wanders a little, swells and thins."""
    way=bez(l,9*len(l));at=np.stack([np.arange(len(way))*.31+seed*7.3,way[:,0]*0+seed,way[:,0]*0],1).astype(F);ends=np.minimum(np.arange(len(way)),np.arange(len(way))[::-1]);free=smooth01(ends,0,4);way[:,0]+=2.2*fbm(at,2.3,3,2)*free;way[:,1]+=2.0*fbm(at,2.3,4,2)*free
    pts,up=on_skull(way);return pts.astype(F),up,np.maximum(way[:,3]*(1.16+.45*fbm(at,1.5,5,2)),.03).astype(F)
def ridge(P,pts,up,rad):
    """A rib with a keel: how far a place is from its two sloping sides."""
    best=np.full(len(P),99.,F);d=np.full(len(P),9.,F)
    for a,b,ua,ub,ra,rb in zip(pts,pts[1:],up,up[1:],rad,rad[1:]):
        m=1.9*max(ra,rb)+.55;n=np.where(np.all((P>np.minimum(a,b)-m)&(P<np.maximum(a,b)+m),1))[0]
        if not len(n):continue
        w=P[n]-a;ab=b-a;s=np.clip(w@ab/max(ab@ab,1e-6),0,1);w=w-s[:,None]*ab;far=(w*w).sum(1);own=far<best[n];n=n[own];w,s,far=w[own],s[own],far[own];rr=ra+(rb-ra)*s;hh=w@ua;lat=np.sqrt(np.maximum(far-hh*hh,0));tall=1.15*rr+.10
        best[n]=far;d[n]=np.maximum((lat*tall+hh*rr-rr*tall)/np.hypot(tall,rr),-(hh+.5*rr+.06))
    return d
def coil(line_,rad,turns,seed):
    """Sinew wound round something, never two turns alike."""
    r=np.random.default_rng(seed);n=turns*14;s=np.linspace(0,1,n);w=np.cumsum(r.uniform(.4,1.6,turns+1));w=(w-w[0])/(w[-1]-w[0]);s=np.interp(np.linspace(0,turns,n),np.arange(turns+1),w)*(len(line_)-1);i=np.minimum(s.astype(int),len(line_)-2);c=line_[i]+(line_[i+1]-line_[i])*(s-i)[:,None];e=line_[-1]-line_[0];e=e/np.linalg.norm(e);b1=np.cross(e,[0,.3,1.]);b1/=np.linalg.norm(b1);b2=np.cross(e,b1);a=np.linspace(0,2*np.pi*turns,n)
    return pipe((c+(np.cos(a)[:,None]*b1+np.sin(a)[:,None]*b2)*(rad+.05*np.sin(a*.37+seed))[:,None]).astype(F),.085,6)
STRAPS=[([(6.7,3.0,4.6),(7.3,3.3,1.9),(7.5,3.9,-.9),(7.5,3.3,-3.6),(7.0,3.3,-6.4),(6.6,2.6,-8.3)],[.3,.25,.4,.3,.7,1.1],[.34,.50,.30,.42,.26,.12]),     # his right: broad, down to the jaw, a thorn along the cheekbone
        ([(7.4,3.8,-1.6),(6.7,4.9,-3.2),(5.6,6.2,-3.6),(4.4,7.3,-2.9)],[.3,.2,.3,.05],[.34,.22,.26,.06]),
        ([(-7.0,2.6,4.2),(-7.5,3.5,1.2),(-7.4,3.2,-2.2),(-7.2,3.6,-4.4)],[.3,.35,.25,.5],[.24,.36,.20,.30]),                                                    # his left: thin, forked, one long root hanging free
        ([(-7.4,3.4,-3.),(-7.0,3.9,-4.9),(-6.3,4.7,-5.6)],[.25,.3,.1],[.24,.17,.05])]
def crown(Q):
    """In the head's centimetres: the web of the half mask, the straps that carry it, the sinew that mends it, and the horns."""
    G=Parts();ribs=[grown(l,i) for i,l in enumerate(WEB)]
    for l,off,rad in STRAPS:
        way=bez(l,22);n=np.linspace(0,1,len(way));k=np.sign(l[0][0]);side=np.stack([np.full(len(n),k),np.full(len(n),.45),0*n],1);side/=np.linalg.norm(side,axis=1)[:,None];p=way.copy()
        for _ in range(40):p-=side.astype(F)*(solid(p)*.8)[:,None]
        ribs.append((p+side.astype(F)*np.interp(n,np.linspace(0,1,len(off)),off)[:,None],side.astype(F),np.interp(n,np.linspace(0,1,len(rad)),rad).astype(F)))
    a=ribs[-2][0][-1];hang=bez([a+V3(0,0,.6),a+V3(-.35,.2,-1.7),a+V3(.05,.5,-4.0),a+V3(-.5,.4,-6.1),a+V3(-.2,.7,-8.3)],22);ribs.append((hang,np.tile(V3(-.6,.8,0),(len(hang),1)),np.interp(np.linspace(0,1,len(hang)),[0,.2,.5,.6,.9,1],[.28,.17,.24,.13,.16,.05]).astype(F)))
    def f(P):
        d=np.full(len(P),9.,F)
        for l,u,rad in ribs:d=su(d,ridge(P,l,u,rad),.42)
        n=np.where((np.abs(P[:,0])<2.6)&(P[:,1]>3)&(P[:,2]>.2)&(P[:,2]<6.2))[0]
        if len(n):                                                                                # the blunt tongue, off the middle, one corner gone
            q=P[n];x,z=q[:,0]-.12+.16*fbm(q,1.2,61,2),q[:,2]+.16*fbm(q,1.1,62,2);h=solid(q);edge=np.maximum.reduce([x-(.95+.13*(z-1.4)),-x-(1.12+.08*(z-1.4)),1.45+.16*x-z,z-4.9,(1.9-z)*.7+(x-.35)*.72-.05]);d[n]=su(d[n],si(np.maximum(h-(.58+.08*fbm(q,1.,63,2)+.14*np.exp(-(x/.35)**2)),.04-h),edge,.14),.3)
        chip=np.where((np.abs(P[:,0])>5.8)&(P[:,2]<5.),-9.,fbm(P,1.6,64,2)-.47);return np.maximum(d,chip*.8)
    p,q=mesh_of(f,(-12,-14,-16.5),(11,13.5,14.5),.072*Q);s=Skin(p,q);s.smooth(1,.45);log('mask',len(p));crack=np.exp(-(fbm(s.p,1.5,66,3)/.018)**2)*(fbm(s.p,3.,67,2)>-.05);s.push(fbm(s.p,1.1,3,2)*.05+(ridged(s.p,.5,5,2)-.6)*.014-.05*crack);s.m['crack']=crack.astype(F);G.add(s.p,s.q,'moss',cup=np.clip(s.cup(5)+.8*crack,0,1))
    l,_,rad=ribs[2];i=int(len(l)*.62);G.add(*coil(l[i-4:i+5],rad[i-4:i+5].max()+.13,6,5),'thong');l,_,rad=ribs[10];i=int(len(l)*.30);G.add(*coil(l[i-3:i+3],rad[i-3:i+3].max()+.10,4,8),'thong')
    for way,seed,twist,ends in (([(5.2,-.8,5.4,2.85),(9.4,-.2,7.9,2.75),(13.4,1.0,7.6,2.15),(16.7,3.0,4.3,1.75),(17.7,5.2,.1,1.15),(16.8,7.0,-3.9,.74),(15.6,7.7,-6.2,.40)],31,.0,None),
                                 ([(-5.2,-1.0,4.9,3.3),(-8.8,-.8,7.3,3.35),(-12.3,-.9,7.0,2.8),(-14.7,-.2,4.4,2.45),(-15.0,1.0,1.7,1.95),(-14.3,1.8,-.3,1.75)],57,2.6,(-14.55,1.5,.5))):G.add(*horn_of(way,seed,twist,ends,Q))
    return G
def horn_of(way,seed,twist,broken,Q):
    """One horn with its own life: rings at uneven distances, long cracks, layers flaking off; twisted or straight, whole or broken."""
    ln=bez(way,60);line_,rad=ln[:,:3],ln[:,3];n=len(ln);r=np.random.default_rng(seed);cutat=V3(*broken) if broken else None;along=line_[-1]-line_[-6];along/=np.linalg.norm(along)
    def f(P):
        d=tube(P,line_,rad,.05)
        return d if cutat is None else np.maximum(d,(P-cutat)@along+.55*fbm(P,1.1,seed,3)+.35*ridged(P,.7,seed+1,2))
    p,q=mesh_of(f,line_.min(0)-4.2,line_.max(0)+4.2,.10*Q);s=Skin(p,q);s.smooth(1,.5);i=np.concatenate([np.argmin(((s.p[j:j+4000,None]-line_[None])**2).sum(2),1) for j in range(0,len(s.p),4000)]);e=np.gradient(line_,axis=0);e/=np.linalg.norm(e,axis=1)[:,None];b1=np.cross(e,[0,1.,.2]);b1/=np.linalg.norm(b1,axis=1)[:,None];b2=np.cross(e,b1)
    w=s.p-line_[i];step=np.linalg.norm(np.diff(line_,axis=0),axis=1).mean();t=i+(w*e[i]).sum(1)/step;turn_=np.arctan2((w*b1[i]).sum(1),(w*b2[i]).sum(1))+twist*t/n*2;t=t+1.6*fbm(s.p,2.2,seed+2,3)
    rings=np.zeros(len(s.p),F);at=1.5
    while at<n*.80:
        deep=r.uniform(.05,.22)*(1-.6*at/n);wide=r.uniform(.35,.95);rings+=deep*np.exp(-((t-at)/wide)**2)*smooth01(fbm(s.p,3.,seed+int(at*3),2),-.30,.12);at+=r.uniform(1.2,5.5)
    grain=np.stack([np.cos(turn_)*4.2,np.sin(turn_)*4.2,t*.16],1).astype(F);crack=np.exp(-(fbm(grain,1.1,seed+3,3)/.020)**2)*smooth01(fbm(s.p,3.5,seed+4,2),-.05,.18);flake=smooth01(fbm(grain*V3(.8,.8,2.2),1.3,seed+5,3),.10,.13)*smooth01(fbm(s.p,4.5,seed+6,2),-.10,.10)
    lump=.30*fbm(s.p,3.6,seed+7,2)+(.24*np.cos(2*turn_)+.12*np.cos(5*turn_+1)*smooth01(t,n*.9,n*.3) if twist else .10*np.cos(2*turn_+.8));s.push(lump-rings-.10*crack-.075*flake+.05*fbm(grain,.45,seed+8,2));groove=np.clip(rings*5+crack*.9,0,1)
    return s.p,s.q,'horn',dict(root=(np.clip(t/n,0,1)).astype(F),groove=groove.astype(F),flake=flake.astype(F))
# Antlers, branch by branch: (place, half thickness). His right has five ends, his left three and a broken stump.
ANTLERS=[(71,None,[[(8,-9.5,-14.5,1.85),(11.5,-10.4,-10.4,1.45),(15.3,-9.3,-10.2,1.75),(17.9,-10.1,-6.9,1.05),(22.4,-8.8,-6.1,1.25),(24.9,-8.,-2.9,.80),(24.3,-7.6,-.9,.62)],
                  [(11.6,-10.2,-10.2,1.05),(10.7,-11.,-6.6,.72),(12.9,-10.4,-4.2,.92),(12.2,-10.,-1.3,.45)],[(18.1,-9.9,-6.9,.85),(17.3,-9.,-4.3,.48),(19.0,-8.7,-1.9,.66),(18.6,-8.5,-.6,.42)],
                  [(15.6,-9.4,-10.2,1.1),(19.6,-8.6,-12.6,.70),(23.0,-8.9,-11.7,.95),(26.9,-7.9,-14.0,.50)],[(22.4,-8.8,-6.3,.75),(25.7,-9.3,-8.3,.46),(28.1,-8.8,-7.6,.55)]]),
         (93,((-13.7,-9.7,-4.6),(-.25,0,1)),[[(-8.5,-9.5,-14.5,2.2),(-12.0,-9.,-12.7,1.55),(-14.3,-10.,-8.7,1.85),(-18.6,-9.6,-8.2,1.05),(-20.8,-8.5,-4.2,1.35),(-19.2,-8.,.3,.66),(-20.6,-7.6,2.7,.48)],
                  [(-14.3,-10.,-8.6,1.25),(-13.3,-9.8,-5.8,1.15),(-13.9,-9.7,-3.6,1.1)],[(-12.1,-9.,-12.7,1.15),(-16.4,-8.2,-14.3,.90),(-20.4,-9.,-12.7,.58),(-24.6,-7.9,-14.0,.80),(-26.2,-7.6,-13.2,.50)]])]
def antlers(G,Q):
    """In the head's centimetres too: old antlers behind the shoulders, crooked and a little flat, the velvet coming off them in strips."""
    for seed,stump,branches in ANTLERS:
        B=[]
        for i,l in enumerate(branches):w=bez(l,34);at=np.stack([np.arange(len(w))*.27+seed+i*9.1,0*w[:,0],0*w[:,0]],1).astype(F);w[:,3]*=1+.45*fbm(at,.8,seed,2);w[:,0]+=.55*fbm(at,1.,seed+1,2);w[:,2]+=.55*fbm(at,1.,seed+2,2);B.append(w)
        flat=V3(1,1.32,1)
        def f(P):
            d=None
            for w in B:e=tube(P*flat,w[:,:3]*flat,np.maximum(w[:,3],.3),.12)*.87;d=e if d is None else su(d,e,.75)
            d=d+.16*fbm(P,1.9,seed+3,3)
            if stump:c,n=V3(*stump[0]),V3(*stump[1]);d=np.where(nrm(P-c)<3.4,np.maximum(d,((P-c)@n)/nrm(n[None])[0]+.5*ridged(P,.6,seed+4,2)-.2),d)
            return d
        A=np.concatenate([w[:,:3] for w in B]);p,q=mesh_of(f,A.min(0)-3.4,A.max(0)+3.4,.12*Q);s=Skin(p,q);s.smooth(1,.5);strip=smooth01(fbm(s.p*V3(1,1,.45)+.8*fbm(s.p,1.7,seed+5,2)[:,None],1.6,seed+6,3),.02,.07);c1,c2,_=cells(s.p,.30,seed);pit=np.exp(-(c1/.30)**2)*smooth01(fbm(s.p,1.2,seed+7,2),-.1,.2)
        s.push(-.10*strip+(ridged(s.p*V3(1,1,.5),.5,seed+8,3)-.6)*(.13*(1-strip)+.05)-.07*pit+.05*fbm(s.p,.4,seed+9,2));G.add(place(s.p),s.q,'antler',cup=np.clip(s.cup(5)+.5*pit,0,1),lichen=(1-strip).astype(F))
# ---- body
def body(P):
    B=lambda f,k=None:both(P,f,k);d=ell(P,(0,0,131),(16.5,11,18));d=su(d,ell(P,(0,1.5,110),(15,10.4,14)),6);d=su(d,B(lambda q:cone(q,(3,-2,150),(20,-4.5,147),4.6,4.8)),4);d=su(d,B(lambda q:ell(q,(7.6,6.6,137),(7.2,4.4,5.6),turn(0,0,-10))),2.4);d=su(d,cone(P,(0,-2.8,148),(0,-2.4,160),6.7,4.6),3);d=su(d,B(lambda q:tube(q,[(1.6,5.6,148),(9,5.4,149.8),(18.5,-1.6,150)],[1.,.8,1.1],.5)),1.3)
    def arm(q):e=su(ell(q,(20.4,-4,146),(6,6,6)),cone(q,(20,-4,146),(42,-5,134),4.9,3.8),2.6);e=su(e,cone(q,(42,-5,134),(62,-1,122.6),3.8,2.4),1.8);return su(e,ell(q,(48.5,-4,131),(6,3.4,3.7),turn(0,30,0)),1.6)
    return su(d,B(arm),2.6)
NONE=('dirt','raw','lip','red','beard','socket','nosepaint','toothpaint','jawpaint')
def body_skin(step):
    f=lambda P:np.maximum(np.maximum(np.maximum(body(P),np.where(np.abs(P[:,0])<17,P[:,2]-156.5,-9)),np.abs(P[:,0])-61.8),98-P[:,2]);p,q=mesh_of(f,(-63,-18,97),(63,15,158),step);s=Skin(p,q);x,y,z=s.p.T;log('body',len(p));K=s.stroke;D=fbm(s.p,6,4,3)*.2
    for k in (1,-1):
        D+=K([(k*2,133.6),(k*8,131.6),(k*14,135.5)],.8,.6,.4)
        for i in range(5):D+=K([(k*4,130-4.4*i),(k*10,129.4-4.6*i),(k*15,126-4.8*i)],.8,-.36,.4)
        for l in ([(24,2,146),(33,0,141),(42,-1,135),(52,1,128),(61,1,123)],):v=np.array(l,F)*V3(k,1,1);v=np.array([s.p[np.argmin(((s.p-a)**2).sum(1))] for a in v]);D+=K(v,.25,-.2,.2,laid=True)
    for h in (121,116,111.5,107):D+=K([(-9,h+.6),(0,h),(9,h+.6)],.5,.3,.4)
    a1,a2,_=cells(s.p*V3(1,1,.7),.9,9);D-=.05*np.exp(-((a2-a1)/.13)**2);D+=fbm(s.p,1.,31,3)*.05;s.push(D);s.m['cup']=s.cup(6);s.m.update({k:0*x for k in NONE});s.m['chalk']=np.clip(.12+.88*smooth01(z+7*fbm(s.p,5,81,3),98,124)*(1-smooth01(np.abs(x),18,30)),0,1)
    H=s.p+np.stack([.9*fbm(s.p,3.4,82,3),0*x,1.0*fbm(s.p,3.1,83,3)],1).astype(F);ring=np.minimum(np.abs(nrm((H-V3(1.1,11,137.4))*V3(1,0,1))-3.1),np.abs(nrm((H-V3(1.1,11,137.4))*V3(1,0,1))-.9));ray=np.min([np.abs(((H[:,0]-1.1)*np.cos(a)+(H[:,2]-137.4)*np.sin(a)))+99*(np.abs(-(H[:,0]-1.1)*np.sin(a)+(H[:,2]-137.4)*np.cos(a))>6.2)+99*(np.abs(-(H[:,0]-1.1)*np.sin(a)+(H[:,2]-137.4)*np.cos(a))<3.7) for a in np.radians((7,41,96,128))],0);s.m['jawpaint']=(smooth01(.30+.35*fbm(s.p,1.6,84,2)-np.minimum(ring,ray)+fbm(s.p,1.,71,3)*.2,0,.2)*(.35+.65*smooth01(fbm(s.p,1.3,85,3),-.25,.1))*(y>3)).astype(F);return s
def hide(step):
    """A pelt with a mossy nap, worn over the shoulders; open down the front, sleeves to the elbow, eaten by moth."""
    def f(P):
        x,y,z=P.T;d=body(P);d=su(d,ell(P,(0,0,104),(19,14,24)),7);d=su(d,ell(P,(0,.6,133),(15.4,11.6,17)),6);t=fbm(P,4.,5,3)*1.7+ridged(P*V3(1,1,.5),2.,8,2)*.8;o=2.1+.35*fbm(P,6,3,2);k=np.maximum(d-o,-(d-o+.8));front=np.where(y>0,3.+.085*np.maximum(150-z,0)+.0011*np.maximum(150-z,0)**2-np.abs(x)+t*.35+np.where(x<0,1.7+1.1*np.sin(z*.17)+.6*np.sin(z*.41+1),0),-9.);neck=-(ell(P,(0,1.5,158),(12.5,12.8,10.5))+t*.7);hem=77+t*4.8-5*np.sin(x*.27+.8)-6.5*smooth01(x,-14,12)+5*smooth01(-x,4,16)-z;sl=np.abs(x)-np.where(x>0,45.,35.)-t*3.6
        k=np.maximum.reduce([k,front,neck,np.where(np.abs(x)<26,hem,-9),sl])
        for c,r in (((15.5,8,140),2.3),((-20,6,146),2.1),((-13,12,112),2.9),((9,-13,130),3.),((-30,-8,142),2.2),((17,-6,100),3.4),((11.5,11,118),1.5),((-7,-13,142),1.8),((-17,8,104),2.2),((31,-2,143),1.6),((4,-14,96),2.6),((-12,-12,112),1.4),((14.5,9.5,96),2.4)):k=np.maximum(k,-(ell(P,c,(r,7,r*1.35))+t*.35))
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
def mantle(Q):
    """A roll of dark fur round his neck and over the shoulders, open at the throat, with bald patches where the hide shows."""
    ln=bez([V3(*p) for p in ((-9.5,10.8,139.),(-12.2,7.4,147.),(-14.2,-1.8,154.5),(-11.5,-10.5,159.5),(0,-13.6,161.),(11.5,-10.5,160.5),(14.6,-1.5,156.5),(13.,7.0,149.),(9.5,10.8,139.))],60);rr=np.interp(np.linspace(0,1,len(ln)),[0,.12,.3,.5,.7,.88,1],[1.4,3.6,4.9,3.9,4.9,3.6,1.4])
    f=lambda P:np.maximum(su(tube(P,ln,rr,.1),np.minimum(ell(P,(18.2,-2.,150.5),(8.8,8.6,6.2)),ell(P,(-16.6,-4.,149.),(7.4,7.2,5.))),2.5)+fbm(P,4.,6,3)*.9,-(body(P)-1.));p,q=mesh_of(f,(-30,-21,132),(30,17,168),.22*Q);s=Skin(p,q);x,y,z=s.p.T
    lock=np.stack([x*1.5,y*1.5,z*.5],1)+noise(s.p,2.6,19)[:,None]*1.8;s.push((ridged(lock,2.2,14,3)-.5)*1.15+(ridged(lock*1.7,1.5,12,3)-.6)*.45);bald=smooth01(fbm(s.p,4.2,88,3),.20,.34);return s.p,s.q,'fur',dict(cup=s.cup(6),bald=bald.astype(F))
def collar(Q,G):
    """A stiff leather collar standing up to the jaw, open on his right, where three bone toggles hold it; no edge cut straight."""
    neck=lambda P:cone(gaunt(P-HO),(0,-2.8,-6),(0,-5.4,-21),6.3,8.5)
    def f(P):
        x,y,z=P.T;d=neck(P);lean=.10*(z-150.);top=160.4-.40*np.maximum(y,-3.)+1.0*fbm(P,2.6,91,3)-1.4*smooth01(x,-2,-7)*smooth01(y,0,6);gap=np.where(y>0,1.15+.10*(160-z)-np.abs(x-4.7-.16*(158-z))+.35*fbm(P,1.3,92,3),-9.)
        return np.maximum.reduce([d-1.75-lean-.25*fbm(P,2.2,93,3),1.10+lean+.25*fbm(P,2.2,93,3)-d,.40-solid(P-HO),z-top,147.5+.8*fbm(P,2.,94,2)-z,gap])
    p,q=mesh_of(f,(-15,-16,146),(15,17,165),.16*Q);s=Skin(p,q);s.push((ridged(s.p,1.1,95,3)-.6)*.12+fbm(s.p,.5,96,3)*.05);G.add(s.p,s.q,'yoke',cup=s.cup(5));r=np.random.default_rng(97)
    for i,h in enumerate((156.7,153.6,150.3)):
        x=4.7+.16*(158-h);w=[1.75,2.05,1.6][i];g=lambda P:neck(P)-1.95-.10*(P[:,2]-150.);a,n=touch(g,(x-w,40,h+r.uniform(-.5,.5)),(x-w,3,h));b,m=touch(g,(x+w,40,h+r.uniform(-.5,.5)),(x+w,3,h))
        for o in (0,-.45):G.add(*pipe(bez([a+n*.1+V3(0,0,o),(a+b)/2+(n+m)*.35+V3(0,0,o*r.uniform(.4,1.2)),b+m*.1+V3(0,0,o)],12),.16,7),'thong')
        l=bez([b+m*.45+V3(r.uniform(-.3,.3),0,-r.uniform(.9,1.3)),b+m*.62,b+m*.45+V3(r.uniform(-.3,.3),0,r.uniform(.8,1.2))],14);p,q=pipe(l,np.interp(np.linspace(0,1,len(l)),[0,.15,.5,.8,1],[.16,.42,.30,.46,.20]),9);s=Skin(p,q);s.push(.05*fbm(s.p,.5,98+i,3));G.add(s.p,q,'toggle',root=.4+0*p[:,0],who=0*p[:,0]+(i*.37)%1)
def trim(Q):
    """Toggles on their ladder, the leather yokes, the antlers, cord, sandals."""
    G=Parts();skinof=lambda P:body(P)-2.6
    p,q,mat,own=mantle(Q);G.add(p,q,mat,**own);collar(Q,G)
    antlers(G,Q)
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
def mats():
    def moss(name,a,b,tip,knob=None):
        s=Mat(name);n=s.noise(.9,6,.72);f=s.noise(.12,3,.7);e=s.ramp(s.edge(.12),.02,.2);c=s.mix(s.ramp(n,.36,.62),a,b);c=s.mix(s.mul(s.ramp(s.noise(3.1,6,.7,warp=1.),.46,.60),.55),c,tuple(v*w for v,w in zip(a,(1.05,.92,.75))));c=s.mix(s.mul(s.ramp(f,.45,.7),.6),c,tip);c=s.mix(s.mul(e,.5),c,tip);c=s.mix(s.ramp(s.attr('cup'),.05,.9,0,.6),c,tuple(v*.35 for v in a));c=s.mix(s.mul(s.math('SUBTRACT',1,s.attr('lichen')),s.ramp(n,.30,.55,.55,1.)),c,knob) if knob else c;c=s.mix(s.ramp(s.ao(1.2),.1,.8,.8,0),c,tuple(v*.25 for v in a));s.done(c,.86,0.,s.bump(f,.018,s.bump(n,.035)));return s.m
    def pelt(name,a,b,spot):
        s=Mat(name);big=s.noise(6,6,.7,warp=.8);hair=s.noise(.22,4,.7,at=s.scaled((2.4,2.4,.5)));c=s.mix(s.ramp(big,.36,.62),a,b);c=s.mix(s.mul(s.ramp(hair,.38,.66),.65),c,spot);c=s.mix(s.ramp(s.noise(2.6,5,.7),.58,.68),c,tuple(v*.45 for v in a));c=s.mix(s.ramp(s.attr('cup'),.1,.9,0,.65),c,tuple(v*.25 for v in a));c=s.mix(s.ramp(s.ao(4),.15,.8,.7,0),c,tuple(v*.2 for v in a));s.done(c,.94,0.,s.bump(hair,.10,s.bump(big,.1)));return s.m
    def fur():
        s=Mat('hk_fur');hair=s.noise(.20,4,.7,at=s.scaled((2.6,2.6,.45)));big=s.noise(5,5,.7);c=s.mix(s.ramp(hair,.34,.66),(.018,.015,.012),(.085,.070,.052));c=s.mix(s.mul(s.ramp(big,.5,.7),.4),c,(.13,.105,.075));c=s.mix(s.mul(s.attr('bald'),.85),c,s.mix(s.ramp(big,.35,.65),(.30,.25,.17),(.42,.37,.27)));c=s.mix(s.ramp(s.attr('cup'),.1,.9,0,.7),c,(.008,.007,.006));s.done(c,.95,0.,s.bump(hair,.12));return s.m
    def horn():
        """Grey-white and dirty ochre in patches, the growth rings full of dirt and a little moss."""
        s=Mat('hk_horn');n=s.noise(.55,5,.7);big=s.noise(3.4,6,.68,warp=1.);c=s.mix(s.ramp(big,.40,.60),(.46,.445,.39),(.36,.27,.145));c=s.mix(s.ramp(s.noise(1.7,6,.7,warp=.6),.52,.66),c,(.58,.57,.51));c=s.mix(s.mul(s.ramp(n,.46,.66),.55),c,(.20,.155,.095))
        c=s.mix(s.mul(s.attr('flake'),.75),c,s.mix(s.ramp(n,.35,.65),(.33,.255,.155),(.52,.47,.36)));c=s.mix(s.mul(s.attr('groove'),s.ramp(n,.25,.55,.6,1.)),c,s.mix(s.ramp(big,.42,.60),(.065,.075,.035),(.075,.048,.026)));s.done(c,s.ramp(n,.3,.7,.62,.86),0.,s.bump(n,.05));return s.m
    return {'moss':moss('hk_mask',(.27,.235,.150),(.50,.475,.37),(.63,.61,.50)),'antler':moss('hk_antler',(.105,.082,.052),(.24,.20,.135),(.36,.32,.23),(.52,.475,.36)),'skull':bone('hk_skull',(.42,.33,.19),(.16,.10,.045)),'horn':horn(),'fur':fur(),'toggle':bone('hk_toggle',(.56,.48,.33),(.20,.13,.06)),'thong':leather('hk_thong',(.085,.040,.024),(.030,.015,.010),.7),'yoke':leather('hk_yoke',(.055,.034,.024),(.016,.011,.009),.62),'hide':pelt('hk_hide',(.036,.040,.020),(.085,.072,.038),(.17,.155,.085)),'kilt':pelt('hk_kilt',(.085,.055,.030),(.15,.105,.062),(.21,.165,.10)),
     'tooth':bone('hk_tooth',(.46,.36,.19),(.16,.09,.035)),'gum':wet_flesh('hk_gum',(.20,.05,.04)),'eye':eye_mat('hk_eye',((.165,.165,.145),(.225,.225,.195)),(.27,.24,.185),(.17,.06,.04),pupil=.978,edge=.885,blind=.62,rough=.46)}
if __name__=='__main__':
    A=sys.argv[sys.argv.index('--')+1:];Q=float(A[0]);SIZE=int(A[1]);g=Person('hakunin',SIZE);m=mats();skin=painted('hk_skin')
    f=talk.Face(line,2.8,9.3,(-1.,-1.7),13.,.24,[(V3(*EYE)*MIR,ER,16,14),(EYE,ER,16,14)],3.4,.95,.55);f.under=6.
    s=sculpt(.078*Q);x,y,z=s.p.T;keep=np.clip(np.exp(-((z-line(x))/1.3)**2)*(np.abs(x)<4.)*(y>3)+np.exp(-(nrm(np.stack([np.abs(x),y,z],1)-V3(3.25,8.4,.1))/1.7)**2)+.75*(np.abs(x)>6.9)*(z>-4.5)*(z<3.5)+.4*(y>4)*(z>-12),0,1)
    g.head(s,skin,f,place,12500,keep,[lambda a,b:a[0]*b[0]<=0 and a[1]<-3],label=sheet(lambda P:(nrm((P-V3(0,4.8,-7.2))/V3(3.2,3.8,1.7))<1.05).astype(int),[((7.1,-1.1,-.9),1.),((-7.1,-1.1,-.9),1.)],-.2,-13.,5.6))
    T=Teeth(line,2.8,8.4,(.38,.25,.80),10,6,9,((2,1),(8,0)),3.);rows=[]
    for l in (0,1):k=T.skin(l);rows.append((k.p,k.q,k.m,m['tooth'],1300,l));k=T.gum(l);rows.append((k.p,k.q,k.m,m['gum'],450,l))
    for k in (1,-1):p,q,a=ball(V3(*EYE)*V3(k,1,1),ER,(-.03*k,1,.02));rows.append((p,q,a,m['eye'],420,0))
    g.mouth(rows);hs=both_hands(.12*Q,1.,.7,61.,1.4)
    for h in hs:h.m.update({k:0*h.p[:,0] for k in NONE});h.m['chalk']=.12+0*h.p[:,0]
    arms=('Pelvis','Spine','Clavicle','UpperArm','Forearm','Hand','Neck')
    BP,BW=g.soft('body',[(body_skin(.24*Q),skin.m,7000,lambda o:dress(o,.9,4,arms,pit=(128,140))),*((h,skin.m,3000,lambda o:dress(o,1.,2,('Hand','Forearm','Finger','Thumb'))) for h in hs),*((leg(.2*Q,k),skin.m,2600,lambda o:dress(o,1.,3,('Thigh','Calf','Foot','Toe'))) for k in (1,-1))],SIZE,.3,3.)
    g.soft('hides',[(hide(.24*Q),m['hide'],11000,lambda o:dress(o,1.1,7,arms,pit=(124,138))),(kilt(.24*Q),m['kilt'],7500,lambda o:dress(o,1.5,10,('Pelvis','Thigh','Calf')))],SIZE,.45,5.)
    G=trim(Q);H=crown(Q);N=len(G.rows);G.rows+=[(place(p),q,a,l,d) for p,q,a,l,d in H.rows]
    def bind(i,p,mat):
        c=p.mean(0)
        if i>=N:return {'Bip01 Head':1.}
        sd='R' if c[0]>0 else 'L'
        if mat=='antler' or (mat in('yoke','thong') and c[2]>147 and abs(c[0])>9):return {f'Bip01 {sd} Clavicle':.75,'Bip01 Spine2':.25}
        if c[2]<14:return {f'Bip01 {sd} Foot':1.}
        if 100<c[2]<106:return {'Bip01 Pelvis':1.}
        return 'rigid' if mat=='toggle' else None
    g.hard('trappings',G,m,bind,lambda n,p:.5 if n<200 else .35 if n<1500 else .10 if n<12000 else .045,SIZE,.32,2.,BP,BW,10);g.write()
