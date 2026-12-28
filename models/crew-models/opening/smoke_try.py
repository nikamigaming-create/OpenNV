import numpy as np
from PIL import Image
def fr(x): return x-np.floor(x)
def spot(px,py):
    px,py=fr(px*.1031),fr(py*.1030); d=px*(py+33.33)+py*(px+33.33); px,py=px+d,py+d; return fr((px+py)*px)
def grain(x,y):
    cx,cy=np.floor(x),np.floor(y); fx,fy=x-cx,y-cy; fx,fy=fx*fx*(3-2*fx),fy*fy*(3-2*fy)
    a=spot(cx,cy)*(1-fx)+spot(cx+1,cy)*fx; b=spot(cx,cy+1)*(1-fx)+spot(cx+1,cy+1)*fx; return a*(1-fy)+b*fy
def soft(x,y,n=5):
    s,a=0,.5
    for _ in range(n): s=s+grain(x,y)*a; x,y=1.6*x-1.2*y+5.3,1.2*x+1.6*y+5.3; a*=.5
    return s
def puff(x,y):   # round heads: 1 in the middle of each, 0 where they meet
    cx,cy=np.floor(x),np.floor(y); best=np.full(np.broadcast(x,y).shape,9.)
    for i in(-1,0,1):
        for j in(-1,0,1):
            gx,gy=cx+i,cy+j; ox=gx+.15+.7*spot(gx+3.7,gy+9.1); oy=gy+.15+.7*spot(gx+21.3,gy+5.9)
            best=np.minimum(best,(ox-x)**2+(oy-y)**2)
    return 1-np.minimum(best,1)
def heads(x,y):
    s=0
    for f,a in((1,.55),(2.3,.28),(5.1,.17)): s=s+puff(x*f+f*7.1,y*f)*a
    return s
ss=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
def bank(w,h,own,dark,lit,thick,W):
    H=int(W*h/w); u,v=np.meshgrid((np.arange(W)+.5)/W,(np.arange(H)+.5)/H)
    x=u*w/min(w,h)*2.2+own*13.7; y=(1-v)*h/min(w,h)*2.2+own*13.7
    bx,by=soft(x*.9,y*.9)-.5,soft(x*.9+9,y*.9+4)-.5; x,y=x+bx*.9,y+by*.9
    m=heads(x,y); l=heads(x-.07,y+.10); veil=soft(x*.7+3,y*.7)
    r=np.hypot(u*2-1,(v*2-1)*.95); body=1-ss(.2,1,r)
    there=ss(.42,.86,m*.30+veil*.45+body*.62-.12)
    c=dark+(lit-dark)*np.clip(.42+(m-l)*1.5+(veil-.5)*1.1,0,1)
    return c,there*thick*ss(0,.25,body)
def dome(W,age=.0,dayl=False):
    u,v=np.meshgrid((np.arange(W)+.5)/W*2-1,2-(np.arange(W)+.5)/W*2)  # x -1..1, y 0..2
    def height(x,y):
        q=np.sqrt(np.maximum(0,1-(x/.62)**2-((y-1.02)/.52)**2)); 
        a=np.arctan2(x,.35+q*.6)*2.6; b=np.arctan2(y-1.0,.35+q*.6)*2.6-age
        lump=heads(a*1.15+3,b*1.15+1)
        cut=1-(x/.62)**2-((y-1.02)/.52)**2 
        flat=ss(.52,.72,y+.10*(lump-.6))
        cap=np.where(cut>-1,cut,-1)*flat-(1-flat)
        d=cap+(lump-.62)*.75
        neck=(1-np.abs(x)/(.13+.10*ss(.45,.1,y)+.12*ss(.5,.75,y)))+(heads(x*5+8,y*4-age*2)-.6)*.8
        foot=1-((x/.62)**2+(y/.10)**2)+(heads(x*6+2,y*6)-.6)*1.3
        neck=np.where(y<.75,neck,-1)
        return d,np.maximum(neck,foot*1.0),lump
    d,n,l=height(u,v); d2,n2,l2=height(u-.02,v+.028)
    inc=ss(0,.10,d); inn=ss(0,.12,n)*(1-inc)
    sh=np.clip(.80+(l-l2)*2.6+(np.sqrt(np.maximum(d,0))-.55)*.35+(v-1.0)*.25,0,1.1)
    shn=np.clip(.45+(n-n2)*1.4,0,1)*.55
    return sh*inc+shn*inn,np.maximum(inc,inn)
W=520; sheet=np.zeros((2*400,3*W))
def lay(o,c,a,x,y):
    h,w=c.shape; s=o[y:y+h,x:x+w]; s[:]=s*(1-a)[:s.shape[0],:s.shape[1]]+(c*a)[:s.shape[0],:s.shape[1]]
for i,(d,l,t,bg) in enumerate(((.22,.75,.92,.3),(.03,.30,.95,.4),(.3,.6,.55,.15))):
    o=np.full((400,W),bg); c,a=bank(190,130,i+4,d,l,t,W); lay(o,c,a,0,0); sheet[:400,i*W:(i+1)*W]=o
for i in range(2):
    o=np.full((400,W),.02 if i==0 else .35); c,a=dome(400,age=i*.5); lay(o,c,a,60,0); sheet[400:,i*W:(i+1)*W]=o
Image.fromarray((np.clip(sheet,0,1)**(1/1.6)*255).astype('uint8')).save('try.png')
