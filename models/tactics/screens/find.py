from art import *
import numpy as np
from numpy.fft import rfft2, irfft2
def gray(im): return np.asarray(im.convert('RGB').convert('L'),dtype=float)
def find(big,tpl,box=None,n=1):
    """masked normalised cross-correlation; returns [(score,x,y)]"""
    B=gray(Image.open(big)) if isinstance(big,str) else gray(big)
    ox=oy=0
    if box: B=B[box[1]:box[3],box[0]:box[2]]; ox,oy=box[:2]
    t=art(tpl) if isinstance(tpl,str) else tpl
    m=(np.asarray(t)[:,:,3]>200).astype(float); T=gray(t)*m
    h,w=T.shape; H,W=B.shape
    if h>H or w>W: return []
    s=(H+h,W+w); F=rfft2(B,s); F2=rfft2(B*B,s)
    c=lambda K,A: irfft2(A*np.conj(rfft2(K,s)),s)[:H-h+1,:W-w+1]
    N=m.sum(); sB=c(m,F); sBB=c(m,F2); sTB=c(T,F); sT=T.sum(); sTT=(T*T).sum()
    num=sTB-sB*sT/N; den=np.sqrt(np.maximum(sBB-sB*sB/N,1e-6)*max(sTT-sT*sT/N,1e-6))
    r=num/np.maximum(den,1e-3); out=[]
    for _ in range(n):
        y,x=np.unravel_index(np.argmax(r),r.shape); out.append((round(float(r[y,x]),3),int(x)+ox,int(y)+oy)); r[max(0,y-3):y+4,max(0,x-3):x+4]=-9
    return out
if __name__=='__main__':
    import sys
    big=sys.argv[1]
    for a in sys.argv[2:]: print(a,find(big,a,n=3))
