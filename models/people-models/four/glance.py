"""glance.py lt|harold|grown|hakunin [step]: a head alone in its own skin, before the long bake."""
import sys;sys.path.insert(0,__file__.replace('\\','/').rsplit('/',1)[0])
from kit import *
A=sys.argv[sys.argv.index('--')+1:];step=float(A[1]) if len(A)>1 else .2;fresh();light()
if A[0]=='lt':
    import lt_head as H,lt_mats as M;from looks import bone,flesh
    s=H.sculpt(step);H.paint(s);put('head',s.p,s.q,M.skin().m,s.m);t=bone('t');g=flesh('g')
    for l in (0,1):k=H.teeth_skin(l);put('t%d'%l,k.p,k.q,t,k.m);k=H.gums(l);put('g%d'%l,k.p,k.q,g,k.m)
    p,q,m=H.eyeball();put('eye',p,q,M.eye().m,m);look('glance_lt',(0,.02,-.03),1.1,(0,40),spp=32)
if A[0]=='hakunin':
    import hakunin as K;s=K.sculpt(step);put('head',s.p,s.q,K.painted('skin').m,s.m);m=K.mats()
    for k in (1,-1):p,q,a=K.ball(V3(*K.EYE)*V3(k,1,1),K.ER,(-.03*k,1,.02));put('e%d'%k,p,q,m['eye'],a)
    for up in (1,-1):p,q,k,_=K.fangs(up);put('t%d'%up,p,q,m['tooth'],k)
    from gear import objects;objects(K.crown(1.5),m,'crown');film_light();look('glance_hakunin',(0,.05,-.015),.8,(0,),size=(1920,1080),spp=48,lens=47.6)
if A[0] in('harold','grown'):
    import harold as K;from gear import objects;grown=A[0]=='grown';s=K.sculpt(step);put('head',s.p,s.q,K.ghoul('skin',grown).m,s.m);m=K.mats(grown);p,q,a=K.ball(K.EYE,K.ER,(.12,1,-.05));put('e',p,q,m['eye'],a)
    T=K.Teeth(K.line,2.45,8.0,(.40,.25,.88),9,8,13,((3,0),(6,1),(1,1),(7,0)),3.)
    for l in (0,1):k=T.skin(l);put('t%d'%l,k.p,k.q,m['tooth'],k.m);k=T.gum(l);put('g%d'%l,k.p,k.q,m['gum'],k.m)
    G=K.hair();K.branch(G,grown);objects(G,m,'growth');look('glance_'+A[0],(0,0,.03),1.0,(0,40,-40),spp=32)
