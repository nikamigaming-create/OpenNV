"""How a face speaks: every shape is a movement of the points round the mouth, worked out from where the lips, the jaw hinge and the eyes are."""
from kit import *
class Face:
    """All in the head's own centimetres. ``line`` gives the height where the lips meet at a distance from the middle."""
    def __init__(s,line,half,front,hinge,swing=14.,gap=.9,eyes=(),reach=6.,lip=2.2,k=1.): s.line,s.half,s.front,s.hinge,s.swing,s.gap,s.eyes,s.reach,s.lip,s.k,s.under=line,half,front,hinge,swing,gap,eyes,reach,lip,k,8.*k
    def jaw(s,P):
        """1 on what the lower jaw carries, 0 on the skull, and soft in between."""
        x,y,z=P.T;hy,hz=s.hinge;l=s.line(np.clip(x,-s.half,s.half));out=np.sqrt(np.maximum(np.abs(x)-s.half,0)**2+np.maximum(s.front-3.5*s.k-y,0)**2*.8)
        a=np.degrees(np.arctan2(z-hz,np.maximum(y-hy,.01)));al=np.degrees(np.arctan2(l-hz,np.maximum(y-hy,.01)));soft=.6+24*smooth01(out,0,s.reach);w=smooth01(al-a,-soft,soft)
        under=smooth01(z,s.line(0)-s.under-5*s.k,s.line(0)-s.under);return w*under*smooth01(y,hy-1.5*s.k,hy+3.5*s.k)
    def swung(s,P,w,deg):
        a=np.radians(-deg)*w;q=P.copy();y,z=P[:,1]-s.hinge[0],P[:,2]-s.hinge[1];q[:,1]=s.hinge[0]+y*np.cos(a)-z*np.sin(a);q[:,2]=s.hinge[1]+y*np.sin(a)+z*np.cos(a);return q
    def lips(s,P):
        """How much a point belongs to the upper and to the lower lip."""
        x,y,z=P.T;d=z-s.line(x);side=smooth01(s.half+1.5*s.k-np.abs(x),0,3.*s.k);f=smooth01(y,s.front-6.5*s.k,s.front-2.5*s.k)
        near=np.exp(-(np.maximum(np.abs(d)-s.lip*.5,0)/s.lip)**2)*side*f;return near*(d>=0),near*(d<0)
    def shapes(s,P,fixed=None):
        """``fixed`` is 0 for what sits on the skull (upper teeth), 1 for what sits on the jaw, None for skin."""
        n=len(P);w=s.jaw(P) if fixed is None else np.full(n,float(fixed));u,l=s.lips(P) if fixed is None else (np.zeros(n),np.zeros(n));x=P[:,0];sgn=np.sign(x);side=smooth01(np.abs(x),s.half*.25,s.half)*(u+l);mid=1-smooth01(np.abs(x),0,s.half)
        def form(jaw=0,up=0,down=0,wide=0,out=0,raise_=0):
            q=s.swung(P,w,s.swing*jaw);d=q-P;d[:,2]+=u*up-l*down+side*raise_*s.k;d[:,0]+=sgn*wide*s.k*side*np.abs(x)/s.half;d[:,1]+=(u+l)*out*s.k*(.35+.65*mid);return P+d
        g=s.gap;K=s.k;S={'Aah':form(1.,.35*K,.1*K),'DST':form(.10,.35*K,.35*K,.3),'Ee':form(.34,.3*K,.2*K,1.1,-.25,.45),'FV':form(.06,.25*K,-g*1.1,0,-.1),'Th':form(.38,.3*K,.15*K),'BMP':form(0,-g,-g*.95,-.25,.15),'Oh':form(.62,.15*K,0,-2.0,.9),'OohQ':form(.24,-.1*K,-.1*K,-2.7,1.35)}
        if fixed is None:
            for i,name in enumerate(('BlinkLeft','BlinkRight')):
                q=P.copy()
                for c,r,rise,fall in s.eyes[i:i+1]:
                    if c is None:continue
                    c=np.asarray(c,F);v=P-c;d=nrm(v);el=np.degrees(np.arctan2(v[:,2],np.maximum(v[:,1],.01)));on=np.exp(-(np.maximum(d-r-.5*K,0)/(.7*K))**2)*(d>r*.7)*(v[:,1]>0)*np.exp(-(np.maximum(np.abs(v[:,0])-r*.95,0)/(.5*K))**2)
                    rot=np.where(el>=0,-rise*np.exp(-(np.maximum(el-rise,0)/22)**2)*smooth01(el,0,rise*.8),fall*np.exp(-(np.maximum(-el-fall,0)/16)**2)*smooth01(-el,0,fall*.8))*on;a=np.radians(rot);q[:,1]=c[1]+v[:,1]*np.cos(a)-v[:,2]*np.sin(a);q[:,2]=c[2]+v[:,1]*np.sin(a)+v[:,2]*np.cos(a)
                S[name]=q
            y,z=P[:,1],P[:,2]
            def brow(dz,dx):
                q=P.copy()
                for c,r,_,_ in s.eyes:
                    if c is None:continue
                    k=np.exp(-((np.abs(x)-abs(c[0])*.8)/(r*1.7))**2-((z-c[2]-r*1.5)/(r*1.1))**2)*(y>c[1]-2)*(np.sign(x)==np.sign(c[0]));q[:,2]+=dz*k*np.where(np.abs(x)<abs(c[0]),1.25,.5);q[:,0]-=sgn*dx*k
                return q
            a=form(0,.45*K,.2*K,.2,0,-.35);S['Anger']=a+brow(-.55*K,.3*K)-P;b=form(.05,.2*K,.1*K,.9,-.15,.9);S['Happy']=b+brow(.25*K,0)-P
        else:
            for k in ('BlinkLeft','BlinkRight','Anger','Happy'):S[k]=P.copy()
        return S
