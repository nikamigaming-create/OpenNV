"""Mechanical rooms, maintenance areas and washrooms. Local +Z points out of the wall."""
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


def shower(m):
    m.box(steel,(0,.975,.023),(1.381,1.952,.084),.016)
    for i in range(6):
        for j in range(7):
            m.box(olive if (i,j)==(4,4) else ivory,((i-2.5)*.222,.267+j*.251,.071),(.218,.246,.029),.006)
    for s in (-1,1):
        m.box(buff,(s*.683,1.04,.084),(.036,1.947,.081),.007)
        m.box(steel,(s*.7,.104,.753),(.079,.197,1.43),.015)
        m.box(buff,(s*.699,.207,.753),(.084,.029,1.435),.005)
    m.box(steel,(0,.076,1.467),(1.438,.147,.085),.01)
    m.box(ivory,(0,.055,.761),(1.401,.112,1.396),.018)
    for i in range(14):
        m.box(buff,((i-6.5)*.093,.113,.762),(.021,.012,1.17),.004)
    m.disk(oil,(0,.119,.821),.152,.013,.002,n=20,rotation=up)
    m.lathe(buff,(0,.121,.821),[(.111,0),(.154,0),(.154,.013),(.111,.013)],n=24,rotation=up)
    for i in range(-2,3):
        m.box(steel,(0,.132,.821+i*.038),(.24-.011*i*i,.011,.013))
    m.disk(buff,(0,1.87,.133),.082,.137,.008,n=16)
    between(m,buff,(0,1.87,.173),(0,2.016,.323),.029)
    between(m,buff,(0,2.016,.323),(0,2.02,.465),.029)
    between(m,buff,(0,2.017,.465),(0,1.936,.553),.029)
    m.lathe(steel,(0,1.943,.563),[(.03,.055),(.15,-.042),(.151,-.07),(.008,-.071),(.008,.055)],n=22,rotation=(-2.21,0,0))
    for i in (-1,1):
        x=i*.19
        m.disk(buff,(x,1.041,.143),.047,.182,.008,n=12)
        valve(m,(x,1.041,.245),.085)
    m.box(buff,(-.506,1.175,.173),(.278,.044,.226),.019)
    m.box(ivory,(-.528,1.22,.181),(.117,.047,.092),.019)


m=Assembly()
shower(m)
publish(m,"shower")

m=Assembly()
m.box(ivory,(0,.854,.085),(.412,.883,.167),.069)
m.lathe(ivory,(0,0,.249),[(.105,.425),(.205,.522),(.236,.631),(.234,.655),(.196,.652),(.146,.557),(.04,.52),(.039,.429)],n=20,rotation=up)
m.disk(oil,(0,.529,.248),.049,.022,.004,n=12,rotation=up)
m.disk(buff,(0,1.367,.134),.028,.392,.005,n=12,rotation=up)
m.disk(steel,(0,1.506,.127),.069,.147,.01,n=12,rotation=up)
m.disk(buff,(.101,1.536,.131),.019,.251,.006,n=10,rotation=side)
m.disk(steel,(0,.335,.149),.043,.312,.006,n=12,rotation=up)
m.disk(steel,(0,.213,.074),.045,.208,.005,n=12)
publish(m,"urinal")

# The diagnostic table has open legs, foot pads, raised rails and
# adjustable tool arms on the head-end pivot.
m=Assembly()
for x in (-1,1):
    for z in (-1,1):
        m.disk(buff,(x*1.061,.382,z*.41),.044,.759,.008,n=10,rotation=up)
        m.disk(oil,(x*1.061,.043,z*.41),.078,.078,.009,n=12,rotation=up)
    m.box(steel,(x*1.061,.179,0),(.081,.092,.848),.013)
for s in (-1,1):
    m.box(oil,(0,.726,s*.422),(2.38,.18,.12),.016)
    m.box(buff,(0,.828,s*.478),(2.397,.047,.027),.006)
    m.box(steel,(0,.218,s*.411),(2.211,.064,.068),.006)
m.box(olive,(0,.758,0),(2.395,.124,.894),.022)
for i in range(26):
    m.box(buff if i%5 else steel,((i-12.5)*.088,.823,0),(.078,.025,.801),.008)
for i in range(6):
    m.box(oil,(-.255+.096*i,.841,0),(.055,.015,.403))
m.box(steel,(-1.141,.921,0),(.141,.294,.746),.022)
for z in (-1,1):
    m.disk(brass,(-1.144,1.044,z*.294),.089,.131,.009,n=12)
    between(m,wire,(-1.15,1.045,z*.294),(-1.338,1.436,z*.245),.036)
    between(m,buff,(-1.338,1.436,z*.245),(-.854,1.518,z*.33),.027)
    m.disk(oil,(-1.338,1.436,z*.245),.059,.107,n=10)
    valve(m,(-1.337,1.436,z*.245+.065),.082)
    between(m,steel,(-.851,1.521,z*.33),(-.731,1.416,z*.157),.027)
    m.disk(brass,(-.73,1.391,z*.157),.071,.108,.013,n=10,rotation=up)
    m.disk(milk,(-.73,1.336,z*.157),.063,.014,n=12,rotation=up)
publish(m,"surgery")

# Separate car shell and internal platform, both registered to the sill.
m=Assembly()
m.box(oil,(0,1.24,-3.142),(3.837,2.53,.226),.031)
for sign in (-1,1):
    m.box(blue,(1.84*sign,1.238,-1.608),(.19,2.537,3.174),.031)
    m.box(olive,(.734*sign,1.216,-2.987),(1.472,2.41,.153),.026)
    m.box(steel,(.734*sign,1.376,-2.903),(1.234,1.253,.062),.041)
    m.box(buff,(.734*sign,1.302,-2.874),(1.055,1.03,.016))
    m.box(dark,(1.568*sign,1.251,-2.789),(.428,2.523,.309),.049,(0,-sign*.715,0))
    m.box(brass,(1.621*sign,1.248,-2.623),(.047,2.499,.039),.005)
    for i in range(6):
        m.box(steel if i%2 else olive,(1.733*sign,1.217,-.391-i*.415),(.094,2.342,.401),.024)
    for y in (.152,1.093,2.177):
        m.disk(buff,(1.59*sign,y,-1.578),.041,2.199,.007,n=10)
        for k in (-1,1):
            m.disk(steel,(1.645*sign,y,-1.578+k*1.062),.033,.21,.004,n=8,rotation=side)
    m.box(oil,(1.649*sign,1.27,-.573),(.109,.601,.279),.021)
    for i in range(4):
        m.disk(brass if i>0 else red,(1.578*sign,1.451-.116*i,-.573),.043,.044,.006,n=10,rotation=side)
    m.box(black,(.63*sign,2.176,-2.86),(1.2,.185,.115),.021)
    m.box(milk,(.63*sign,2.176,-2.793),(1.131,.102,.067),.021)
    for i in (-1,0,1):
        m.box(oil,(.63*sign+i*.443,2.176,-2.758),(.041,.187,.027))
publish(m,"transit_bay")

m=Assembly()
m.box(oil,(0,.016,-1.564),(3.561,.051,3.166),.02)
for i in range(21):
    x=(i-10)*.16
    m.box(steel,(x,.049,-1.543),(.133,.053,2.932),.008)
    for sign in (-1,1):
        m.disk(buff,(x,.077,-1.543+sign*1.28),.022,.012,n=6,rotation=up)
for s in (-1,1):
    m.box(brass,(1.082*s,.063,-1.587),(.028,.031,2.915))
m.box(steel,(0,.044,-.149),(3.36,.072,.184),.012)
publish(m,"transit_platform")

finish("clinic")
