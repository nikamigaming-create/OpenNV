from art import *
import zlib, glob
S={}
for f in glob.glob(C+'spr-*.bos'):
    z=zipfile.ZipFile(f)
    for n in z.namelist(): S[n.lower()]=(z,n)
class R:
    def __init__(s,b): s.b=b;s.p=0
    def i(s): v,=struct.unpack_from('<i',s.b,s.p); s.p+=4; return v
    def h(s): v,=struct.unpack_from('<h',s.b,s.p); s.p+=2; return v
    def f(s): v,=struct.unpack_from('<f',s.b,s.p); s.p+=4; return v
    def y(s): v=s.b[s.p]; s.p+=1; return v
    def t(s,n): v=s.b[s.p:s.p+n]; s.p+=n; return v
    def w(s): e=s.b.index(0,s.p); v=s.b[s.p:e].decode('latin1'); s.p=e+1; return v
    def part(s,l): a=s.w(); assert a==l,(a,l); return int(s.w())
    def text(s):
        n=s.i(); return s.t(n).decode('latin1') if n>=0 else s.t((n&0x7fffffff)*2).decode('utf-16le')
def layer(r,pal):
    v=r.part('<zar>'); w,h=r.i(),r.i(); assert r.y()==0; d=r.t(r.i()); out=bytearray(w*h*4); i=o=0
    while i<len(d):
        k=d[i]&3;n=d[i]>>2;i+=1
        for _ in range(n):
            if k==1: c=d[i];a=255;i+=1
            elif k==2: c=d[i];a=d[i+1];i+=2
            elif k==3: c=None;a=d[i];i+=1
            else: c=None;a=0
            if c is not None: q=c*4; out[o:o+4]=bytes((pal[q+2],pal[q+1],pal[q],a))
            o+=4
    return Image.frombytes('RGBA',(w,h),bytes(out))
def sprite(n):
    z,m=S[n.lower()]; r=R(z.read(m)); assert r.part('<sprite>')==4
    size=tuple(r.t(3)); foot=(r.i(),r.i()); r.t(3); seq=[]
    for _ in range(r.i()):
        c=r.i(); st=[r.h() for _ in range(c)]; [r.f() for _ in range(c)]; nm=r.text(); a=r.h()&0xffff; seq.append((nm,st,a))
    an=[]
    for _ in range(r.i()):
        r.part('<spranim>'); at=r.i(); nm=r.text(); f=r.i(); d=r.i(); an.append((nm,f,d,[(r.i(),r.i(),r.i(),r.i()) for _ in range(f*d)],at))
    return r,size,foot,seq,an
def pictures(r,a):
    nm,f,d,ol,at=a; r.p=at; v=r.part('<spranim_img>')
    if v==2: n=r.i(); r=R(zlib.decompress(r.b[r.p:]))
    pal=[r.t(r.i()*4) for _ in range(4)]; out=[[None]*4 for _ in range(f*d)]
    order=[(k,l) for k in range(f*d) for l in range(4)] if v==1 else [(g*d+e,l) for l in range(4) for e in range(d) for g in range(f)]
    for k,l in order:
        if r.y()==0: continue
        x,y=r.i(),r.i(); out[k][l]=(ol[k][0]+x,ol[k][1]+y,layer(r,pal[l]))
    return out
def picture(p):
    q=[x for x in p if x]; 
    if not q: return None
    l=min(x[0] for x in q);t=min(x[1] for x in q);w=max(x[0]+x[2].width for x in q)-l;h=max(x[1]+x[2].height for x in q)-t
    o=Image.new('RGBA',(w,h)); [o.alpha_composite(x[2],(x[0]-l,x[1]-t)) for x in q]; return o
if __name__=='__main__':
    ims=[]
    for n in ['sprites/weapons/Spears/Spear.spr','sprites/weapons/Pistols/Beretta M9FS.spr','sprites/items/ammo/40 mm Grenades.spr','sprites/items/chems/'+[k for k in S if 'items/chems' in k][1].split('/')[-1]]:
        r,size,foot,seq,an=sprite(n); print(n,size,foot,[(s[0],s[1],s[2]) for s in seq],[(a[0],a[1],a[2],a[3][:1]) for a in an])
        for a in an:
            p=[picture(x) for x in pictures(r,a)]; ims+= [x for x in p[:2] if x]
    o=Image.new('RGB',(1200,300),(90,60,90)); x=y=0
    for i in ims:
        if x+i.width>1200: x=0;y+=100
        o.paste(i,(x,y),i); x+=i.width+10; print(i.size,end=' ')
    o.save('o.png')
