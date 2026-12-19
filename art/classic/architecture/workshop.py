"""Original furniture and equipment built from articulated shop assemblies."""
from math import cos, sin, pi, tau, sqrt
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from architecture import Assembly, finish, material

iron = material("Graphite steel", "33373a", .54, .58)
enamel = material("Factory enamel", "89988f", .27, .51)
pale = material("Faded cream paint", "b5b3a1", .16, .64)
green = material("Deep green enamel", "405557", .35, .6)
alloy = material("Nickel trim", "b3b1a6", .76, .42)
rust = material("Oxidized sheet", "744130", .39, .76)
black = material("Rubber", "201f1c", .03, .85)
line = material("Safety yellow", "d79731", .2, .62)
copper = material("Old copper", "ac6440", .64, .48)
glass = material("Wire glass", "668f97", .07, .22)
amber = material("Amber glass", "ff902d", .08, .36)
red = material("Alarm lens", "ff3012", .05, .31)
aqua = material("Cathode phosphor", "7ac8a3", .03, .42)
white = material("Milk glass", "faf1d4", .07, .33)
up = (-pi/2,0,0)
side = (0,pi/2,0)

leather = material("Oiled leather", "794730", .02, .61)
fabric = material("Cotton roll", "aca48e", 0., .94)
wool = material("Wool", "70533d", 0., .91)
china = material("White ceramic", "bfbda5", .07, .37)
crt = material("Dormant cathode", "253736", .12, .24)

def vents(m, x,y,z, width,count=7):
    for i in range(count):
        m.box(iron,(x,y+.042*i,z),(width,.019,.037),.003)

def crt_panel(m,x,y,z,w,h,lit=True):
    m.box(iron,(x,y,z),(w,h,.35),.036)
    m.box(green,(x,y,z+.15),(w-.045,h-.044,.133),.026)
    m.box(black,(x,y,z+.196),(w-.083,h-.077,.081),.03)
    m.box(aqua if lit else crt,(x,y,z+.22),(w-.128,h-.117,.056),.026)
    m.disk(amber if lit else alloy,(x+w*.323,y-h*.431,z+.229),.013,.022,n=8)

def keybank(m,x,y,z,n):
    m.box(iron,(x,y,z),(.043*n+.041,.039,.225),.01)
    for i in range(n):
        for j in range(4):
            paint=alloy if (i+j)%3 else pale
            if i==n-1:paint=line
            m.box(paint,(x+(i-.5*(n-1))*.043,y+.023,z+j*.041-.066),(.037,.021,.035),.003)

m = Assembly()
m.box(iron,(0,.451,0),(1.585,.915,.981),.059)
m.box(green,(0,.473,0),(1.617,.744,1.02),.038)
m.box(enamel,(0,.923,0),(1.701,.208,1.076),.034)
m.box(green,(0,1.355,-.254),(1.69,.758,.615),.062)
m.box(iron,(0,1.703,-.245),(1.72,.143,.664),.039)
for i in (-1,0,1):
    x = i*.529
    crt_panel(m,x,1.389,-.057,.498,.431,False)
    m.box(black,(x,.912,.557),(.421,.118,.074),.01)
    m.box(green,(x,.496,.506),(.475,.582,.053),.014)
    vents(m,x,.261,.535,.327)
    for j in range(6):
        m.box(amber if (i+j)%3==0 else black,(x+(j-2.5)*.055,1.178,.098),(.043,.024,.034),.004)
        m.box(red if j==2 else alloy,(x+(j-2.5)*.063,.911,.599),(.046,.067,.019),.004)
    for j in range(2):
        m.disk(iron,(x-.16+j*.32,.702,.554),.036,.032,.004,n=10)
keybank(m,0,1.038,.346,13)
for sign in (-1,1):
    for i in range(3):
        m.disk(iron,(.578*sign,1.039,.232+i*.107),.046,.054,.006,n=12,rotation=up)
        m.disk(line if i==0 else enamel,(.578*sign,1.071,.232+i*.107),.032,.026,.008,n=12,rotation=up)
    m.box(copper,(sign*.811,.649,0),(.086,.833,.097),.027)
m.export("cell_console")
lamp=Assembly()
lamp.box(aqua,(0,0,0),(.377,.317,.035),.016)
lamp.export("cell_display",(0,1.389,.211))

m = Assembly()
m.box(green,(0,1.206,0),(.952,1.365,.207),.036)
crt_panel(m,0,1.52,.229,1.063,.733,False)
m.box(iron,(0,.931,.298),(1.048,.189,.493),.026)
keybank(m,0,1.04,.375,16)
for x in (-.311,0,.311):
    m.box(rust,(x,.611,.026),(.037,.935,.126),.009)
    m.disk(amber if x else red,(x,.935,.551),.037,.035,.004,n=10)
m.export("cell_terminal",(2,0,0))
wide=Assembly()
wide.box(aqua,(0,0,0),(.941,.616,.032),.015)
wide.export("cell_display_wide",(2,1.52,.482))

m = Assembly()
for x in (-1,1):
    m.box(green,(x*.558,.876,-.061),(.134,1.752,.431),.027)
    m.box(iron,(x*.558,.066,0),(.317,.123,.734),.015)
    for j in range(2):crt_panel(m,x*.266,.733+j*.595,.043,.509,.465,(x+j)%3!=0)
m.box(iron,(0,1.698,.019),(1.273,.212,.567),.04)
m.box(enamel,(0,.427,0),(1.214,.128,.551),.026)
for i in range(7):
    m.box(red if i==1 else green,((i-3)*.146,1.705,.302),(.071,.087,.064),.005)
m.export("cell_array",(3.5,0,0))
m = Assembly()
m.box(iron,(0,0,-.083),(1.918,.542,.39),.041)
for j in (-1,0,1):crt_panel(m,j*.624,0,.058,.609,.464,j!=0)
for sign in (-1,1):
    m.box(iron,(sign*.649,.301,-.075),(.067,.134,.077),.009)
    m.box(alloy,(sign*.649,.348,-.075),(.131,.036,.179),.005)
m.export("cell_overhead",(5.35,2,0))

for fixed in (True,False):
    m=Assembly()
    m.disk(iron,(0,.242,0),.067,.478,.011,n=12,rotation=up)
    if fixed:
        m.disk(black,(0,.065,0),.334,.128,.031,n=20,rotation=up)
        m.disk(green,(0,.14,0),.231,.103,.018,n=16,rotation=up)
        for sign in (-1,1):
            m.box(alloy,(sign*.347,.527,-.01),(.061,.414,.361),.025)
            m.box(leather,(sign*.347,.741,.036),(.105,.083,.44),.031)
    else:
        for j in range(5):
            a=tau*j/5
            m.box(iron,(.159*cos(a),.088,-.159*sin(a)),(.389,.062,.066),.018,(0,a,0))
            m.disk(black,(.317*cos(a),.056,-.317*sin(a)),.055,.043,.008,n=10,rotation=(0,a,0))
    w=.654 if fixed else .543
    h=.737 if fixed else .436
    m.box(green,(0,.413,0),(w,.113,.571),.045)
    m.box(leather,(0,.489,.053),(w-.041,.117,.504),.049)
    m.box(iron,(0,.643,-.257),(.126,.551,.066),.011,(-.118,0,0))
    m.box(green,(0,.825,-.292),(w,h,.115),.045,(-.118,0,0))
    m.box(leather,(0,.827,-.233),(w-.059,h-.057,.097),.046,(-.118,0,0))
    if fixed:m.box(black,(0,1.172,-.277),(.444,.192,.161),.069)
    m.export("cell_armchair" if fixed else "cell_swivel",(7 if fixed else 8,0,0))

m=Assembly()
m.box(iron,(0,.743,0),(2.134,.091,1.469),.018)
m.box(enamel,(0,.807,0),(2.177,.066,1.514),.019)
for s in (-1,1):
    m.box(green,(s, .659,0),(.082,.184,1.452),.019)
    for t in (-1,1):
        m.box(iron,(s*.976,.379,t*.663),(.079,.751,.083),.012)
        m.box(alloy,(s*.976,.049,t*.663),(.102,.098,.107),.007)
        m.disk(line,(s*1.031,.844,t*.693),.026,.013,.002,n=8,rotation=up)
m.export("cell_worktable",(0,0,2.1))

# Bed base, bent rails, pillow and creased bedcover.
# Sewn shells. Each parameterized face has a matching underside and a
# stitched border, so the overhang stays solid from below and in stereo.
def shell(mesh,mat,w,h,profile):
    points=[]
    faces=[]
    n=(w+1)*(h+1)
    for side in (1,-1):
        for j in range(h+1):
            for i in range(w+1):
                points.append(profile(2*i/w-1,j/h,side))
    for j in range(h):
        for i in range(w):
            a=j*(w+1)+i
            quad=[a,a+1,a+w+2,a+w+1]
            faces.append(quad)
            faces.append([k+n for k in reversed(quad)])
    rim=[*range(w),*(w+j*(w+1) for j in range(h)),
         *range(n-1,n-1-w,-1),*(j*(w+1) for j in range(h,0,-1))]
    for i,a in enumerate(rim):
        b=rim[(i+1)%len(rim)]
        faces.append([a,b,b+n,a+n])
    mesh.parts(mat,points,faces,(0,0,0),(0,0,0),0.,smooth=True)


def cushion(u,t,side):
    v=t*2-1
    edge=max(0.,(1-u*u)*(1-v*v))**.55
    loft=.092*edge+.019
    wrinkles=.01*sin(19*u+v*2)*v*v+.009*sin(v*7+3*u)*u*u
    return (.62*u*(.946+.05*v*v)+.028*v, .75+side*loft+wrinkles-.033*v-.015*cos(5*u)*edge,
            -1.027+.273*v*(.923+.069*u*u)-.019*u)


def quilt(u,v,side):
    # The mattress supports the middle and the cloth turns over its edge.
    s=-1 if u<0 else 1
    w=abs(u)
    fall=max(0,(w-.694)/.306)
    over=max(0,(w-.745)/.255)
    fold=.014*cos(22*v+2.1*u)+.011*sin(16*u+7.8*v)+.015*sin(12*u-2*v)
    roll=.019*abs(sin(6.9*v-1.2*u))**6
    wrinkle=.012*sin(57*v+4*u)+.009*cos(36*v+3*u)
    drop=.352*fall**1.43
    angle=min(1.,fall*2.9)*pi*.5
    x=min(w,.692)*1.116+.13*(1.-(1.-fall)**3)+over*wrinkle
    y=.719+fold+roll-drop+side*.018*cos(angle)
    x+=side*.018*sin(angle)
    z=-.615+1.914*v+.043*sin(3*u+.6)+.018*cos(6.8*u+v)
    return (s*x,y,z)


def trim(mesh,color,start,span,height):
    def band(u,t,side):
        v=start+span*t
        x,y,z=quilt(u,v,1)
        a=min(1.,max(0.,(abs(u)-.694)/.306)*2.9)*pi*.5
        dist=.002+(side+1)*.5*height
        return (x+(-1 if u<0 else 1)*dist*sin(a),y+dist*cos(a),z)
    shell(mesh,color,36,max(2,int(span*48)),band)


m=Assembly()
m.box(iron,(0,.225,0),(1.647,.452,2.89),.054)
m.box(enamel,(0,.347,0),(1.693,.257,3.011),.036)
m.box(fabric,(0,.541,0),(1.605,.25,2.788),.089)
shell(m,fabric,26,14,cushion)
shell(m,wool,36,48,quilt)
trim(m,fabric,0.,.105,.022)
trim(m,fabric,.79,.013,.006)
trim(m,fabric,.823,.028,.007)
trim(m,fabric,.87,.013,.006)
for sign in (-1,1):
    m.box(iron,(0,.473,1.411*sign),(1.713,.487,.137),.027)
    m.box(enamel,(0,.491,1.438*sign),(1.611,.357,.167),.023)
    for i in range(14):
        m.box(iron,((i-6.5)*.068,.49,sign*1.523),(.038,.248,.027),.006)
    m.disk(iron,(sign*.749,.856,-1.398),.026,.489,.005,n=10,rotation=up)
    m.disk(copper,(sign*.749,1.124,-1.381),.075,.19,.014,n=12,rotation=up)
    m.disk(white,(sign*.749,1.064,-1.316),.04,.064,.01,n=12)
    m.disk(iron,(sign*.749,1.064,-1.33),.059,.049,.005,n=12)
    m.lathe(green,(sign*.749,1.064,-1.3),[(.056,-.045),(.098,.062),(.092,.064),(.051,-.042)],n=20)
    m.disk(white,(sign*.749,1.064,-1.25),.069,.013,.004,n=16)
    m.disk(alloy,(sign*.749,.697,-1.396),.049,.116,.006,n=12,rotation=up)
    m.disk(iron,(sign*.746,.491,1.529),.034,.022,.004,n=12)
    m.disk(alloy,(sign*.746,.491,1.542),.019,.014,.004,n=6)
m.export("cell_bunk",(2.4,0,2.3))

m=Assembly()
m.box(green,(0,1.235,0),(.587,2.501,.631),.03)
m.box(iron,(0,.139,.09),(.734,.309,.917),.03)
m.box(enamel,(0,2.389,.041),(.872,.251,.943),.024)
for sign in (-1,1):
    m.box(enamel,(0,.55,sign*.306),(.542,.771,.156),.042)
    m.box(enamel,(0,1.631,sign*.308),(.544,1.268,.155),.026)
    vents(m,0,1.833,sign*.396,.404)
    m.box(iron,(0,1.234,sign*.413),(.332,.264,.088),.015)
    m.box(amber,(0,1.253,sign*.454),(.241,.106,.023),.008)
m.export("cell_column",(4,0,2))
m = Assembly()
m.disk(iron,(0,0,0),.441,.166,.014,n=28)
m.disk(black,(0,0,.099),.385,.052,.011,n=28)
for i in range(-4,5):
    w=sqrt(.375**2-(i*.077)**2)*2
    m.box(green,(0,.077*i,.126),(w,.05,.068),.012,(.43,0,0))
for i in range(8):
    a=tau*i/8
    m.disk(alloy,(.412*cos(a),.412*sin(a),.096),.018,.028,n=6)
m.export("cell_intake",(5,1.7,2))
m=Assembly()
m.box(iron,(0,0,0),(1.109,.49,.493),.055)
m.box(green,(0,.035,.04),(1.207,.348,.54),.029)
for i in range(14):
    m.box(black,((i-6.5)*.071,.013,.305),(.041,.201,.027),.004)
m.export("cell_duct",(6.5,1.9,2))

# Hinged storage has a distinct empty volume and opening component.
for high in (True,False):
    body = Assembly()
    lid = Assembly()
    w,d,h=(.723,.612,1.987) if high else (1.035,.546,.472)
    for s in (-1,1):
        body.box(green,(s*(w-.045)/2,h*.5,0),(.045,h,d),.01)
        if high:
            body.box(iron,(0,h*.5+s*(h-.057)/2,0),(w-.087,.06,d),.008)
        else:
            body.box(green,(0,h*.5,s*(d-.045)/2),(w-.086,h,.044),.009)
    if high:
        body.box(green,(0,h*.5,-d*.49),(w-.084,h,.027))
        body.box(alloy,(0,1.604,0),(w-.068,.037,d-.06))
        lid.box(enamel,(0,h*.5,d*.5),(w-.072,h-.052,.063),.013)
        lid.box(black,(.203,1.031,.336),(.073,.229,.042),.01)
        vents(lid,0,1.588,.335,.47)
        vents(lid,0,.237,.335,.47)
    else:
        body.box(black,(0,.022,0),(w-.071,.041,d-.041))
        lid.box(enamel,(0,h,0),(w+.016,.084,d+.024),.019)
        for i in (-.339,.339):
            body.box(iron,(i,.226,0),(.058,.462,d+.031),.007)
            lid.box(iron,(i,h,0),(.071,.1,d+.042),.008)
        lid.box(alloy,(0,.411,.285),(.148,.147,.026),.007)
    name = "cell_locker" if high else "cell_case"
    spot = (8 if high else 9,0,2)
    body.export(name,spot)
    lid.export(name+"_lid",spot)

finish("workshop")
