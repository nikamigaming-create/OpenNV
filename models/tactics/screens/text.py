from find import *
from font import glyphs
from functools import lru_cache
G=lru_cache(None)(glyphs)
def width(s,n,sp=1): return sum(G(n)[1][ord(c)-32][1]+sp for c in s)
def text(s,n,sp=1,back=(0,0,0,255),col=(255,255,255)):
    i,g=G(n); o=Image.new('RGBA',(max(1,width(s,n,sp)),i.height),back); x=0
    for c in s:
        a,k=g[ord(c)-32]; q=i.crop((a,0,a+k,i.height))
        if col!=(255,255,255):
            r,gg,b,al=q.split(); q=Image.merge('RGBA',(r.point(lambda v:v*col[0]//255),gg.point(lambda v:v*col[1]//255),b.point(lambda v:v*col[2]//255),al))
        o.alpha_composite(q,(x,0)); x+=k+sp
    return o
