"""Surfaces painted by hand from noise and wear. Nothing here is a picture of anything."""
from kit import *
def metal(name,bright,dark,rough=.34,rust=(.16,.055,.02),worn=.5,rusty=.25,scratch=1.,metalness=1.,size=1.,paint=None):
    s=Mat(name);big=s.noise(9*size,5,.62,warp=.6);mid=s.noise(1.6*size,6,.68);fine=s.noise(.12,3,.6);e=s.ramp(s.edge(.22),.015,.12);a=s.ao(3.)
    # scratches lie in a few directions, long and thin
    sc=0.
    for i,(x,y,z) in enumerate(((1,14,14),(13,1.2,12),(14,13,1.4))):
        n=s.noise(.55,2,.5,at=s.scaled((x*.35,y*.35,z*.35)),warp=.25);sc=s.math('MAXIMUM',sc,s.ramp(n,.70,.74))
    sc=s.mul(sc,scratch)
    tar=s.add(s.mul(big,.62),s.mul(mid,.38));tar=s.ramp(s.add(tar,s.mul(s.math('SUBTRACT',a,.75),.35)),.52-.16*(worn-.5),.565-.16*(worn-.5))   # 1 where it still shines
    shine=s.math('MAXIMUM',s.math('MAXIMUM',tar,e),s.mul(sc,.8))
    c=s.mix(shine,dark,bright);c=s.mix(s.mul(s.ramp(mid,.35,.7),.35),c,s.mix(.5,dark,bright))
    if paint:
        p=s.ramp(s.add(s.mul(big,.4),s.mul(mid,.6)),.42,.47);p=s.mul(p,s.math('SUBTRACT',1,s.math('MAXIMUM',e,s.mul(sc,.9))));c=s.mix(p,c,s.mix(s.ramp(fine,.3,.7),paint,tuple(v*.7 for v in paint)))
    ru=s.mul(s.ramp(s.add(s.noise(2.2*size,6,.7),s.mul(s.math('SUBTRACT',.8,a),.5)),.60-.2*rusty,.70-.2*rusty),s.math('SUBTRACT',1,s.mul(e,.8)));c=s.mix(ru,c,s.mix(fine,rust,tuple(v*.45 for v in rust)))
    c=s.mix(s.ramp(a,.15,.75,.75,0.),c,tuple(v*.25 for v in dark))
    r=s.add(s.mul(s.math('SUBTRACT',1,shine),.32),s.add(rough,s.mul(s.math('SUBTRACT',mid,.5),.25)));r=s.mix(ru,r,.88);me=s.mul(s.math('SUBTRACT',1,s.mul(ru,.9)),metalness)
    if paint:me=s.mul(me,s.math('SUBTRACT',1,s.mul(p,.85)));r=s.add(r,s.mul(p,.12))
    n=s.bump(s.noise(3.2*size,2,.5),.05);n=s.bump(mid,.02,n);n=s.bump(sc,-.012,n);n=s.bump(s.mul(ru,s.noise(.18,4,.7)),.035,n)
    s.done(c,r,me,n);return s.m
def leather(name,base,dark,rough=.62,size=1.):
    s=Mat(name);big=s.noise(6*size,4);e=s.ramp(s.edge(.3),.01,.10);a=s.ao(3.);cr=s.cell(.35*size,'DISTANCE_TO_EDGE',at=None);cr=s.ramp(cr,.0,.09);g=s.noise(.1,3)
    c=s.mix(s.ramp(big,.3,.7),dark,base);c=s.mix(s.mul(e,.7),c,tuple(min(1,v*2.4) for v in base));c=s.mix(s.ramp(a,.2,.8,.7,0),c,tuple(v*.3 for v in dark));sc=s.ramp(s.noise(.7,2,.5,at=s.scaled((.3,4,4))),.68,.73);c=s.mix(s.mul(sc,.4),c,tuple(min(1,v*2) for v in base))
    n=s.bump(s.noise(1.8*size,3),.06);n=s.bump(cr,.018,n);n=s.bump(g,.008,n);n=s.bump(sc,-.02,n)
    s.done(c,s.add(rough,s.mul(s.math('SUBTRACT',big,.5),.3)),0.,n);return s.m
def cloth(name,base,dark,weave=.16,stain=(.05,.035,.02),rough=.9,dirt=.5,hem=None):
    s=Mat(name);u=s.new('UVMap').outputs[0];big=s.noise(7,5,.6);mid=s.noise(1.3,5,.65);a=s.ao(4.)
    w=0.
    for ax in ('X','Y','Z'):
        t=s.new('TexWave',wave_type='BANDS',bands_direction=ax);s.lk(s.co,t.inputs['Vector']);t.inputs['Scale'].default_value=100/weave/6.28*2;t.inputs['Distortion'].default_value=1.2;t.inputs['Detail'].default_value=1.;t.inputs['Detail Scale'].default_value=.6;w=s.add(w,s.mul(t.outputs['Fac'],.33))
    e=s.ramp(s.edge(.35),.01,.12);c=s.mix(s.ramp(s.add(s.mul(big,.6),s.mul(mid,.4)),.35,.65),dark,base);c=s.mix(s.mul(s.math('SUBTRACT',1,w),.35),c,tuple(v*.45 for v in dark));c=s.mix(s.mul(e,.55),c,tuple(min(1,v*1.9) for v in base))
    st=s.ramp(s.noise(4.5,6,.7,warp=.8),.56-.12*dirt,.68-.1*dirt);c=s.mix(s.mul(st,.75),c,stain);c=s.mix(s.ramp(a,.2,.85,.75,0),c,tuple(v*.25 for v in dark))
    n=s.bump(w,.02);n=s.bump(s.noise(.5,3),.02,n);n=s.bump(s.noise(.09,2),.008,n);s.done(c,s.add(rough,s.mul(st,-.08)),0.,n);return s.m
def rubber(name,base=(.018,.017,.016)):
    s=Mat(name);c=s.mix(s.ramp(s.noise(2,5,.65),.45,.7),base,(.075,.06,.045));c=s.mix(s.ramp(s.edge(.15),.02,.15),c,(.11,.10,.09));s.done(c,s.ramp(s.noise(1,4),.3,.7,.5,.8),0.,s.bump(s.noise(.3,4),.015));return s.m
def bone(name,base=(.50,.40,.25),dark=(.15,.085,.035)):
    s=Mat(name);root=s.attr('root');who=s.attr('who');n1=s.noise(.5,5,.65,at=s.scaled((1,1,.22)));c=s.mix(s.ramp(s.add(s.mul(root,.8),s.mul(n1,.5)),.45,1.05),base,dark);c=s.mix(s.mul(who,.45),c,tuple(v*.45 for v in base));c=s.mix(s.ramp(s.ao(1.),.1,.6,.7,0),c,(.03,.012,.006))
    cr=s.ramp(s.noise(.3,2,at=s.scaled((3,3,.25))),.66,.70);c=s.mix(s.mul(cr,.6),c,(.06,.03,.012));s.done(c,s.ramp(n1,.3,.7,.24,.5),0.,s.bump(cr,-.02,s.bump(n1,.03)));return s.m
def flesh(name,base=(.17,.032,.022)):
    s=Mat(name);c=s.mix(s.noise(.6,5,.6),base,tuple(v*.45 for v in base));c=s.mix(s.ramp(s.attr('wet'),0,.8,.85,0),c,(.012,.003,.002));s.done(c,s.ramp(s.noise(.3,3),.3,.7,.16,.36),0.,s.bump(s.noise(.25,4),.04));return s.m
