"""dry.py: Hakunin's shapes at coarse size without Blender, to find slips before a turn is spent on them; a wire picture in out/zoom.png."""
import sys,subprocess;from unittest.mock import MagicMock
for m in ('bpy','bmesh','mathutils','mathutils.kdtree','mathutils.bvhtree'):sys.modules[m]=MagicMock()
sys.argv=['dry','--'];import numpy as np,hakunin as K
s=K.sculpt(.22);print('head',s.p.min(0),s.p.max(0));f=K.talk.Face(K.line,2.9,9.3,(-1.,-1.7),13.,.24,[(K.V3(*K.EYE)*K.MIR,K.ER,16,14),(K.EYE,K.ER,16,14)],3.4,.95,.55);f.under=6.;sets=[(s.p,s.q,(205,195,165))]
for up in (1,-1):
    p,q,k,axes=K.fangs(up);m=K.planted(f,axes)(p[::50]);print('teeth',len(axes),{a:round(float(np.abs(v-p[::50]).max()),2) for a,v in m.items() if a in('Aah','Oh','BMP')});sets.append((p,q,(255,235,190)))
G=K.crown(2.6);print('crown',[(r[2],len(r[0])) for r in G.rows]);sets+=[(r[0],r[1],{'vine':(150,190,140),'horn':(210,170,110)}.get(r[2],(120,70,50))) for r in G.rows]

T=K.trim(2.2);K.wrap(T,2.2);print('trim',len(T.rows));sets+=[(r[0]-K.HO,r[1],(140,110,90)) for r in T.rows if r[2] in('wrap','toggle') and r[0][:,2].mean()>149]
S=760;im=np.full((S,S*2,3),40.,np.float32)
for c,(ax,sg) in enumerate(((0,1),(1,1))):                                                           # from the front, and from the side: shaded points, the nearest on top
    zb=np.full((S,S),-99.,np.float32)
    for p,q,col in sets:
        q=np.asarray(q);t=q[:,:3];a,b,d=p[t[:,0]],p[t[:,1]],p[t[:,2]];n=np.cross(b-a,d-a);n/=np.maximum(np.linalg.norm(n,axis=1),1e-9)[:,None]
        for wa,wb in ((.33,.33),(.05,.05),(.9,.05),(.05,.9),(.5,.45),(.45,.1),(.1,.45)) + (((1,1)),) * (q.shape[1]==4):
            P=a+(b-a)*wa+(d-a)*wb if (wa,wb)!=(1,1) else p[q[:,3]]
            u=(P[:,0] if c==0 else -P[:,1]);w=P[:,1] if c==0 else P[:,0];X=((-u if c==0 else u)/34*S+S/2).astype(int);Y=(S*.42-P[:,2]/34*S).astype(int);o=(X>0)&(X<S-2)&(Y>0)&(Y<S-2);L=np.clip(n@np.array([.45,.65,.6]) if c==0 else n@np.array([.75,.45,.5]),0,1)*.85+.15
            i=np.argsort(w[o]);x,y,ww,l=X[o][i],Y[o][i],w[o][i],L[o][i]
            for dx in (0,1,2):
                for dy in (0,1,2):
                    xx,yy=np.minimum(x+dx,S-1),np.minimum(y+dy,S-1);ok=ww>=zb[yy,xx]-.05;zb[yy[ok],xx[ok]]=ww[ok];im[yy[ok],xx[ok]+c*S]=np.outer(l[ok],col)
subprocess.run(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{2*S}x{S}','-i','-','out/zoom.png'],input=im.astype('u1').tobytes())
