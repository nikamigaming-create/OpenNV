import sys,struct,zlib,re
from spr import raw
from PIL import Image,ImageDraw
import numpy as np
class R:
    def __init__(s,b,p=0): s.b=b;s.p=p
    def part(s):
        a=s.b.index(0,s.p); e=s.b.index(0,a+1); v=s.b[a+1:e]; s.p=e+1; return int(v)
    def i(s): v=struct.unpack_from('<i',s.b,s.p)[0]; s.p+=4; return v
    def by(s): v=s.b[s.p]; s.p+=1; return v
    def text(s): l=s.i(); v=s.b[s.p:s.p+l].decode('cp1252'); s.p+=l; return v
def read(n):
    r=R(raw(n)); r.part(); size=(r.by(),r.by(),r.by()); fx,fy=r.i(),r.i(); r.p+=3
    seq=[]
    for _ in range(r.i()):
        k=r.i(); st=struct.unpack_from('<%dh'%k,r.b,r.p); r.p+=6*k; nm=r.text(); a=struct.unpack_from('<h',r.b,r.p)[0]; r.p+=2; seq.append((nm,[x for x in st if x>=0],a))
    an=[]
    for _ in range(r.i()):
        r.part(); at=r.i(); nm=r.text(); f=r.i(); d=r.i(); o=[struct.unpack_from('<4i',r.b,r.p+16*j) for j in range(f*d)]; r.p+=16*f*d; an.append((at,nm,f,d,o))
    return r.b,size,(fx,fy),seq,an
def layer(r,pal):
    r.part(); w,h=r.i(),r.i(); assert r.by()==0; n=r.i(); d=r.b[r.p:r.p+n]; r.p+=n
    out=np.zeros((w*h,4),np.uint8); a=q=0
    while a<n:
        k=d[a]&3; run=d[a]>>2; a+=1
        if k in(1,): 
            for _ in range(run):
                c=d[a]*4; out[q]=(pal[c+2],pal[c+1],pal[c],255); a+=1; q+=1
        elif k==2:
            for _ in range(run):
                c=d[a]*4; out[q]=(pal[c+2],pal[c+1],pal[c],d[a+1]); a+=2; q+=1
        else:
            if k==3: a+=run
            q+=run
    return Image.fromarray(out.reshape(h,w,4),'RGBA') if w*h else None
def pic(n,seqname=None,direction=None,step=0,index=None):
    b,size,foot,seq,an=read(n)
    s=next((x for x in seq if x[0]==seqname),None) or (seq[index] if index is not None and index<len(seq) else None) or next((x for x in seq if x[0]=='StandBreathe'),None) or max(seq[:1] or seq,key=lambda x:len(x[1]))
    at,nm,f,d,o=an[s[2]]; fr=s[1][min(step,len(s[1])-1)] if s[1] else 0
    r=R(b,at); v=r.part()
    if v==2: L=r.i(); r=R(zlib.decompress(r.b[r.p:]))
    pals=[]
    for _ in range(4): k=r.i(); pals.append(r.b[r.p:r.p+4*k]); r.p+=4*k
    if direction is None: direction = {8:3,4:1,2:0,1:0}.get(d,d//3)
    want=fr*d+min(direction,d-1); lay=[None]*4
    order=[(k,l) for k in range(f*d) for l in range(4)] if v==1 else [(ff*d+dd,l) for l in range(4) for dd in range(d) for ff in range(f)]
    for k,l in order:
        if r.by()==0: continue
        x,y=r.i(),r.i()
        if k==want: lay[l]=(x,y,layer(r,pals[l]))
        else:
            r.part(); w,h=r.i(),r.i(); r.by(); m=r.i(); r.p+=m
    L,T,Rr,B=o[want]; im=Image.new('RGBA',(max(1,Rr-L),max(1,B-T)),(0,0,0,0))
    for t in lay:
        if t and t[2]: im.alpha_composite(t[2],(t[0],t[1]))
    return im,size,len(seq),d
def sheet(names,out,cols=9,cell=150,**k):
    rows=(len(names)+cols-1)//cols; S=Image.new('RGB',(cols*cell,rows*(cell+24)),(120,120,130)); D=ImageDraw.Draw(S)
    for j,n in enumerate(names):
        x,y=j%cols*cell,j//cols*(cell+24)
        kk=dict(k)
        if isinstance(n,tuple): n,kk['index']=n
        try:
            im,size,ns,d=pic(n,**kk); m=max(im.size)
            if m>cell: im=im.resize((max(1,im.width*cell//m),max(1,im.height*cell//m)))
            S.paste(im,(x+(cell-im.width)//2,y+cell-im.height),im); t=str(size)
        except Exception as e: t='ERR '+str(e)[:20]
        b=n.split('/')[-1][:-4]; D.text((x+2,y+cell),b[:26],fill='white'); D.text((x+2,y+cell+11),t,fill='yellow')
    S.save(out)
