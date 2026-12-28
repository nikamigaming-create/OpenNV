import zipfile, struct, io, os, re
from PIL import Image, ImageDraw
C="D:/SteamLibrary/steamapps/common/Fallout Tactics/core/"
Z=zipfile.ZipFile(C+"gui_0.bos")
N={n.lower():n for n in Z.namelist()}
def zar(b):
    e=b.index(0); assert b[:e]==b"<zar>"
    e2=b.index(0,e+1); v=int(b[e+1:e2]); p=e2+1
    w,h=struct.unpack_from("<ii",b,p); p+=8
    assert b[p]==1; p+=1
    n,=struct.unpack_from("<i",b,p); p+=4
    pal=b[p:p+4*n]; p+=4*n
    sh=0
    if v==4: sh=b[p]; p+=1
    l,=struct.unpack_from("<i",b,p); p+=4
    d=b[p:p+l]; out=bytearray(w*h*4); i=0; o=0
    while i<l:
        k=d[i]&3; r=d[i]>>2; i+=1
        for _ in range(r):
            if k==0: pass
            else:
                if k==1: c=d[i];a=255;i+=1
                elif k==2: c=d[i];a=d[i+1];i+=2
                else: c=sh;a=d[i];i+=1
                q=c*4; out[o]=pal[q+2];out[o+1]=pal[q+1];out[o+2]=pal[q];out[o+3]=a
            o+=4
    return Image.frombytes("RGBA",(w,h),bytes(out))
cache={}
def art(n):
    k=n.lower()
    if k not in cache:
        for e in (".zar",".jpg",".png",""):
            f=N.get("gui/"+k+e)
            if f: break
        b=Z.read(f)
        cache[k]=zar(b) if b[:5]==b"<zar>" else Image.open(io.BytesIO(b)).convert("RGBA")
    return cache[k]
