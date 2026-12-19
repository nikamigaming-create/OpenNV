"""Training equipment and motor pool machinery. Local +Z points out of the wall."""
from math import pi, sin, cos, tau, atan2, hypot
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from architecture import Assembly, finish, material

steel=material("Gunmetal","4d5761",.68,.49)
buff=material("Rubbed aluminum","9d998b",.7,.34)
oil=material("Oiled iron","292627",.51,.59)
dark=material("Black enamel","242428",.26,.59)
ivory=material("Porcelain","afa895",.03,.35)
wire=material("Soldered wire","a96941",.64,.47)
rust=material("Oil stain","673727",.44,.73)
brass=material("Aged fittings","ae7c41",.57,.54)
olive=material("Field enamel","425250",.46,.58)
blue=material("Chipped blue","36495d",.39,.62)
black=material("Rubber","212024",.014,.93)
red=material("Red oxide","8e3d25",.19,.81)
milk=material("Milk glass","dfdabc",.04,.43)
green=material("Cathode phosphor","62c5ac",.02,.45)
leather=material("Old leather","653d29",.06,.77)
wood=material("Weathered wood","6f4833",.04,.72)
plank=material("Varnished oak","926442",.1,.59)
up=(-pi/2,0,0)
side=(0,pi/2,0)
index=0


def publish(m,name):
    global index
    m.export("cell_"+name,(6.1*(index%6),0,(index//6)*6))
    index+=1


def between(m,mat,a,b,r,seg=10):
    x,y,z=(b[0]-a[0],b[1]-a[1],b[2]-a[2])
    length=hypot(x,y,z)
    m.disk(mat,tuple((a[i]+b[i])*.5 for i in range(3)),r,length,0,n=seg,
           rotation=(-atan2(y,hypot(x,z)),atan2(x,z),0))


def valve(m,p,rad):
    x,y,z=p
    m.lathe(red,p,[(rad-.012,-.009),(rad+.009,-.009),(rad+.009,.008),(rad-.012,.008)],n=16)
    m.disk(brass,p,.021,.04,.004,n=12)
    for i in range(4):
        a=i*pi*.5+.32
        m.box(wire,(x+cos(a)*rad*.5,y+sin(a)*rad*.5,z),(rad,.013,.014),0,(0,0,a))


# Floor mats have closed edges, inset stitching and alternating fabric seams.
for i in (0,1):
    m=Assembly()
    m.box(black,(0,.029,0),(1.716,.054,.985),.019)
    m.box(olive if i==0 else blue,(0,.057,0),(1.706,.044,.974),.021)
    for s in (-1,1):
        m.box(oil,(0,.078,s*.464),(1.672,.004,.01))
        m.box(oil,(s*.833,.078,0),(.009,.004,.929))
    for j in range(2):
        x=j*.571-.286
        m.box(steel,(x,.079,0),(.009,.004,.902))
        if i:
            m.box(olive,(x+.021,.079,0),(.018,.004,.902))
    for j in range(6):
        for s in (-1,1):
            m.disk(brass,(s*.808,.079,j*.155-.3875),.008,.003,n=6,rotation=up)
    publish(m,"exercise_mat"+str(i))

# Pivoted speed bag. Only the hanging assembly takes a pose.
m=Assembly()
for s in (-1,1):
    m.box(oil,(s*.182,.045,-.16),(.096,.082,.997),.01)
    between(m,steel,(s*.183,.096,.214),(0,.75,-.524),.035)
    for z in (-.548,.261):
        m.disk(buff,(s*.18,.089,z),.039,.022,n=6,rotation=up)
m.box(steel,(0,1.056,-.538),(.132,2.101,.122),.011)
m.box(olive,(0,2.094,-.127),(.743,.077,1.039),.011)
m.box(brass,(0,2.131,-.127),(.681,.033,.957),.013)
for s in (-1,1):
    between(m,steel,(0,1.594,-.538),(s*.27,2.072,-.062),.031)
    m.box(steel,(s*.334,2.076,-.087),(.07,.101,.891),.008)
m.disk(oil,(0,2.002,.12),.094,.121,.011,n=12,rotation=up)
m.disk(brass,(0,1.946,.12),.061,.132,.004,n=10)
publish(m,"punch_stand")

m=Assembly()
for s in (-1,1):
    between(m,steel,(0,1.946,.12),(s*.174,1.688,.12),.013)
    between(m,steel,(0,1.946,.12),(0,1.688,.12+s*.174),.013)
m.lathe(leather,(0,0,.12),[(.007,.403),(.197,.41),(.248,.462),(.259,.503),(.259,1.571),(.243,1.617),(.194,1.685),(.007,1.698)],n=28,rotation=up)
for y in (.503,1.575):
    m.lathe(oil,(0,y,.12),[(.235,-.024),(.263,-.024),(.265,.025),(.235,.025)],n=28,rotation=up)
m.box(rust,(0,1.077,.379),(.05,.878,.014))
for i in range(15):
    m.box(brass,(0,.68+i*.056,.389),(.038,.009,.008),0,(0,0,.295*(-1)**i))
publish(m,"punch_bag")

# Stair trainer and treadmill share an instrument cluster.
for stairs in (True,False):
    m=Assembly()
    if stairs:
        m.prism(olive,(0,0,0),[(-.679,.007),(.727,.007),(.716,.093),(-.297,.601),(-.615,.606),(-.68,.54)],.981,.027,(0,-pi/2,0))
        for j in range(5):
            z=.511-j*.213
            m.box(black,(0,.252+j*.114,z),(.912,.146,.247),.016)
            m.box(buff,(0,.304+j*.114,z+.123),(.912,.039,.018),.004)
            for s in (-1,1):
                m.box(steel,(s*.453,.252+j*.114,z),(.052,.187,.25),.009)
    else:
        m.box(oil,(0,.083,0),(1.111,.129,2.291),.042)
        m.box(black,(0,.157,0),(.829,.112,2.32),.051)
        for j in range(22):
            m.box(dark,(0,.216,.95-j*.097),(.789,.012,.019))
        m.box(olive,(0,.256,-.951),(.968,.297,.385),.041)
        for s in (-1,1):
            m.box(steel,(s*.523,.16,0),(.109,.18,2.358),.027)
    low,high=(-.491,1.567) if stairs else (-.941,1.282)
    for s in (-1,1):
        x=s*.473
        between(m,buff,(x,.153,low),(x,high,low+.187),.039)
        between(m,buff,(x,high,low+.187),(x,high-.196,low+.821),.039)
        between(m,black,(x,high-.113,low+.533),(x,high-.201,low+.831),.055)
    m.disk(steel,(0,high,low+.187),.041,1.018,.003,n=12,rotation=side)
    m.box(olive,(0,high,low+.237),(.46,.233,.138),.039,(-.468,0,0))
    m.box(dark,(0,high+.053,low+.308),(.274,.099,.027),.008,(-.468,0,0))
    for j in range(4):
        m.disk(red if j==0 else brass,(-.148+j*.091,high-.037,low+.346),.022,.037,n=8)
    publish(m,"stepper" if stairs else "runner")

m=Assembly()
for i in (-1,1):
    m.box(oil,(i*.581,.066,-.47),(.234,.136,.671),.016)
    m.box(buff,(i*.581,.683,-.47),(.086,1.363,.118),.009)
    m.box(olive,(i*.581,.542,-.47),(.112,1.039,.136),.007)
    m.box(brass,(i*.581,1.209,-.409),(.081,.033,.18),.004)
    for j in range(5):
        m.disk(dark,(i*.581,.657+j*.065,-.397),.017,.029,n=8)
    m.box(black,(i*.581,1.228,-.402),(.083,.071,.115),.012)
    for j in range(3):
        x=i*(.818+j*.092)
        m.disk(oil if j!=1 else steel,(x,1.297,-.387),.292-.043*j,.084,.007,n=20,rotation=side)
        m.disk(rust,(x,1.297,-.387),.134,.093,.004,n=16,rotation=side)
    m.disk(brass,(i*1.053,1.297,-.387),.066,.061,.008,n=12,rotation=side)
    m.box(steel,(0,.216,i*.733),(.099,.413,.084),.007)
    m.box(steel,(0,.058,i*.733),(.697,.113,.098),.007)
m.disk(buff,(0,1.297,-.387),.033,2.288,.006,n=16,rotation=side)
m.box(steel,(0,.199,-.47),(1.214,.113,.092),.009)
m.box(black,(0,.447,.012),(.548,.12,1.78),.042)
m.box(leather,(0,.497,.012),(.554,.068,1.754),.027)
publish(m,"bench_press")

# Scuffed yard truck: load chain, exposed rams, warning beacon and forks.
m=Assembly()
m.box(olive,(0,.412,.032),(1.241,.587,1.888),.089)
m.box(oil,(0,.229,.029),(1.342,.169,1.956),.021)
m.box(brass,(0,.737,-.59),(1.244,.603,.784),.064)
for j in range(7):
    m.box(dark,(0,.674+j*.041,-.988),(.947,.021,.031))
m.box(black,(0,1.065,-.342),(.688,.173,.521),.037)
m.box(leather,(0,1.288,-.561),(.636,.527,.09),.033,(.097,0,0))
between(m,steel,(0,.617,.437),(0,1.234,.204),.043)
m.lathe(oil,(0,1.234,.204),[(.18,-.02),(.21,-.02),(.21,.02),(.18,.02)],n=18,rotation=(-1.193,0,0))
for s in (-1,1):
    for j,z in enumerate((-.678,.697)):
        r=.317+.071*j
        m.disk(black,(s*.651,r,z),r,.286,.024,n=24,rotation=side)
        m.disk(brass,(s*.651,r,z),r*.619,.322,.006,n=16,rotation=side)
        m.disk(steel,(s*.651,r,z),r*.352,.379,.011,n=12,rotation=side)
        for i in range(16):
            a=i*pi/8
            m.box(oil,(s*.651,r+cos(a)*r,sin(a)*r+z),(.259,.033,.055),.003,(a,0,0))
    m.box(brass,(s*.568,1.317,-.823),(.089,1.498,.117),.015)
    m.box(oil,(s*.568,2.054,-.198),(.088,.08,1.339),.01)
    m.box(steel,(s*.519,1.074,1.131),(.136,2.079,.131),.018)
    m.disk(buff,(s*.371,1.062,1.133),.034,1.933,.004,n=12,rotation=up)
    m.disk(oil,(s*.371,.722,1.133),.063,1.131,.006,n=12,rotation=up)
    m.box(oil,(s*.412,.163,1.754),(.132,.092,1.309),.01)
    m.box(oil,(s*.412,.548,1.244),(.132,.845,.114),.014)
    m.box(brass,(s*.581,.823,.349),(.183,.31,.638),.051)
    m.disk(milk,(s*.581,.873,.68),.067,.038,n=14)
m.box(steel,(0,2.064,1.131),(1.193,.107,.168),.01)
m.box(brass,(0,2.125,-.117),(1.298,.067,1.537),.018)
m.disk(red,(.36,2.256,-.53),.11,.219,.027,n=16,rotation=up)
m.box(olive,(0,.858,1.212),(1.292,.105,.124),.014)
publish(m,"lifter")

finish("gym")
