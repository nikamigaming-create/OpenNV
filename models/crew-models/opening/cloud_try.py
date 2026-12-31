import numpy as np
from PIL import Image
exec(open('smoke_try.py').read().split('W=520;')[0])
def balls(seed,foot):
    g=np.random.default_rng(seed); out=[]
    for n in range(74):   # the cap: a flattened half-sphere of radius 1 by .8, large balls first
        t=n/73; r=(.36-.20*min(1,t*3)) if t<.33 else .155-.075*(t-.33)/.67
        up=g.random()**.9; turn=g.random()*np.pi if n%4 else -g.random()*np.pi; o=np.sqrt(1-up*up)
        k=1-r*(.75 if t<.33 else .35)
        out.append((np.cos(turn)*o*k,foot+up*.86*k,np.sin(turn)*o*.8*k,r))
    for n in range(22):
        t=n/21; out.append(((g.random()-.5)*.16,t*(foot+.05),(g.random())*.12,.15+.12*abs(t-.5)*2))
    return out
def cloud(W,B,age):
    u,v=np.meshgrid(((np.arange(W)+.5)/W*2-1)*1.25,2.3-(np.arange(W)+.5)/W*2.5)
    e=age*.25
    x=u+(soft(u*2.6+e,v*2.6-age,5)-.47)*.24+(soft(u*11,v*11-age,4)-.47)*.07; y=v+(soft(u*2.6+7,v*2.6-age+3,5)-.47)*.24+(soft(u*11+9,v*11-age+4,4)-.47)*.07
    top=np.full(u.shape,-9.); N=[np.zeros(u.shape) for _ in range(3)]; ins=np.full(u.shape,-9.)
    for px,py,pz,r in B:
        dx,dy=(x-px)/r,(y-py)/r; dd=dx*dx+dy*dy; b=np.sqrt(np.maximum(0,1-dd)); z=np.where(dd<1,pz+r*b,-9); w=z>top
        top=np.where(w,z,top); ins=np.maximum(ins,1-dd); N=[np.where(w,a,o) for a,o in zip((dx,dy,b),N)]
    li=N[0]*-.45+N[1]*.72+N[2]*.53; big=np.clip(.62+.5*(u*-.4+(v-1.1)*.7),0,1)
    sh=(.12+.88*np.clip(li*.5+.5,0,1)**1.3)*(.35+.8*big)*(.62+.38*ss(0,.55,N[2]))+(soft(u*11,v*11-age,4)-.47)*.35
    return np.clip(sh,0,1.3), ss(0,.12,ins)
W=520; sheet=np.zeros((W,3*W))
for i,(sd,foot,age,bg,gain) in enumerate(((3,.42,0,.01,1.5),(5,1.05,.6,.3,1),(8,1.05,1.4,.30,1))):
    c,a=cloud(W,balls(sd,foot),age); sheet[:,i*W:(i+1)*W]=bg*(1-a)+c*gain*a
Image.fromarray((np.clip(sheet,0,1)**(1/1.5)*255).astype('uint8')).save('try.png')
