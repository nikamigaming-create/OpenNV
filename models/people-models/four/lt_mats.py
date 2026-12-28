from kit import *; from looks import *
def gear():
    return {'brass':metal('brass',(.62,.40,.16),(.09,.065,.03),.30,worn=.62,rusty=.1),'brassdial':metal('brassdial',(.60,.42,.20),(.12,.09,.045),.36,worn=.85,rusty=.02),'iron':metal('iron',(.20,.165,.13),(.035,.026,.02),.42,worn=.35,rusty=.55),
     'steel':metal('steel',(.42,.38,.32),(.07,.055,.042),.33,worn=.55,rusty=.3),'steelplate':metal('steelplate',(.36,.32,.26),(.075,.056,.038),.42,worn=.5,rusty=.45),'plate':metal('plate',(.30,.235,.165),(.05,.036,.025),.40,worn=.5,rusty=.5),
     'rubber':rubber('rubber'),'black':rubber('black',(.012,.011,.010)),'wirered':rubber('wirered',(.20,.035,.018)),'wirebrass':metal('wirebrass',(.5,.3,.12),(.12,.07,.03),.4),'strap':leather('strap',(.085,.040,.020),(.030,.015,.009))}
def skin():
    s=Mat('lt_skin');cup=s.attr('cup');bare=s.attr('bare');hide=s.attr('hide');lip=s.attr('lip');raw=s.attr('raw')
    big=s.noise(7,5,.6);mid=s.noise(1.6,6,.65);fine=s.noise(.35,4,.6)
    c=s.mix(s.ramp(big,.32,.68),(.066,.054,.022),(.142,.110,.044));c=s.mix(s.mul(s.ramp(s.noise(4.2,5,.65,warp=.7),.5,.66),.55),c,(.140,.066,.032));c=s.mix(s.mul(s.ramp(s.noise(3.1,6,.7),.52,.62),.45),c,(.066,.074,.030))
    c=s.mix(s.mul(s.ramp(mid,.56,.72),.45),c,(.042,.029,.013));c=s.mix(s.mul(s.ramp(fine,.6,.75),.35),c,(.225,.175,.080))
    c=s.mix(s.ramp(cup,.05,.8,0,.82),c,(.016,.010,.005));c=s.mix(s.ramp(cup,-.75,-.15,.42,0),c,(.255,.205,.095));c=s.mix(s.mul(lip,.75),c,s.mix(fine,(.135,.060,.035),(.075,.034,.02)));c=s.mix(s.mul(raw,s.ramp(mid,.3,.6,.4,1.)),c,(.17,.028,.016))
    # bare skull: old bone, dried blood in sheets
    b=s.mix(s.ramp(s.noise(2.4,6,.7),.35,.65),(.42,.33,.20),(.23,.15,.075));b=s.mix(s.ramp(cup,.1,.8,0,.7),b,(.07,.03,.012));bl=s.ramp(s.add(s.noise(4.4,6,.62,warp=1.2),s.mul(raw,.22)),.53,.565);b=s.mix(bl,b,s.mix(s.noise(1.1,4),(.26,.008,.005),(.085,.004,.003)))
    c=s.mix(bare,c,b);a=s.ao(2.5);c=s.mix(s.ramp(a,.1,.7,.75,0),c,(.012,.006,.003))
    ro=s.add(.50,s.mul(s.math('SUBTRACT',fine,.5),.5));ro=s.math('SUBTRACT',ro,s.mul(lip,.16));ro=s.math('SUBTRACT',ro,s.mul(raw,.2));ro=s.mix(bare,ro,s.mix(bl,.55,.18))
    por=s.cell(.16);n=s.bump(por,.012);n=s.bump(s.noise(.42,4,.6),.035,n);n=s.bump(s.cell(.55,'DISTANCE_TO_EDGE'),.018,n);n=s.bump(s.mul(bl,bare),.05,n)
    s.done(c,ro,0.,n);return s
def eye():
    s=Mat('lt_eye');uv=s.attr('front');v=s.noise(.35,6,.7,warp=1.5);c=s.mix(s.ramp(v,.5,.6),(.46,.27,.17),(.42,.05,.03));c=s.mix(s.ramp(uv,.80,.835),c,s.mix(s.ramp(s.noise(.12,3,at=None),.3,.7),(.30,.035,.012),(.55,.16,.03)));c=s.mix(s.ramp(uv,.80,.82,0,1),c,c);c=s.mix(s.ramp(uv,.955,.965),c,(.004,.002,.002));s.done(c,.08);return s
def more():
    return {'pauldron':metal('pauldron',(.60,.40,.165),(.080,.056,.026),.38,worn=.50,rusty=.16,scratch=1.2,size=1.5),'brassold':metal('brassold',(.50,.33,.13),(.08,.055,.025),.34,worn=.5,rusty=.1),'bottle':metal('bottle',(.36,.35,.32),(.085,.075,.060),.40,worn=.58,rusty=.36,scratch=1.2,size=1.6,paint=(.075,.095,.055)),
     'wheel':metal('wheel',(.4,.36,.3),(.06,.045,.03),.4,paint=(.28,.022,.012)),'leather':leather('leather',(.105,.055,.028),(.034,.019,.012),size=1.6),'leatherdark':leather('leatherdark',(.052,.034,.022),(.018,.012,.009),size=1.6),
     'wrap':cloth('wrap',(.21,.155,.09),(.10,.07,.04),dirt=.9),'trouser':cloth('trouser',(.050,.046,.040),(.022,.020,.018),weave=.22,stain=(.055,.038,.022),dirt=.7),'boot':leather('boot',(.110,.082,.056),(.038,.028,.020),size=1.8),'solerubber':rubber('solerubber')}
