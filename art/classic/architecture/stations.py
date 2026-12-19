"""Original sealed freight, valve controls and electro-mechanical instruments."""
from math import atan2, cos, sin, pi, tau, hypot
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from architecture import Assembly, finish, material

tin = material("Tumbled nickel", "9f9c8f", .68, .39)
coat = material("Baked enamel", "636974", .41, .52)
dark = material("Bakelite", "221e1c", .04, .67)
iron = material("Mill scale", "35383f", .58, .57)
ox = material("Oxide", "8f5a42", .29, .74)
gold = material("Stencil ochre", "d8a335", .11, .67)
blue = material("Prussian blue", "345265", .36, .54)
cu = material("Spun copper", "bd7842", .82, .33)
cathode = material("Cathode phosphor", "87edb4", .09, .31)
dial = material("Milk glass", "ffefc5", .06, .36)
red = material("Alarm lens", "fa3122", .14, .2)
amber = material("Amber glass", "ffb935", .07, .3)
glass = material("CRT coating", "183e3d", .28, .21)
side = (0,pi/2,0)
up = (-pi/2,0,0)


def circle(radius, i, n, shift=0):
    a = i*tau/n+shift
    return radius*cos(a), radius*sin(a)


def export(m, name, column, row):
    m.export("cell_"+name, (2.4*column,0,2.6*row))


def freight(m, layer, open_top=False):
    y = .79*layer
    if open_top:
        m.box(dark,(0,y+.06,0),(.741,.11,.734),.014)
        for sign in (-1,1):
            m.box(iron,(sign*.344,y+.38,0),(.055,.653,.718))
            m.box(iron,(0,y+.38,sign*.334),(.692,.65,.047))
    else:
        m.box(iron,(0,y+.379,0),(.738,.72,.716),.019)
    for sign in (-1,1):
        for z in (-1,1):
            m.box(coat,(sign*.362,y+.395,z*.349),(.084,.756,.098),.014)
            for dy in (.136,.64):
                m.disk(tin,(sign*.363,y+dy,z*.402),.017,.013,n=6)
        for dx in (-.243,-.081,.081,.243):
            m.box(tin,(sign*.38,y+.384,dx),(.03,.54,.104),.006)
        for dy in (.171,.346,.521):
            m.box(dark,(sign*.4,y+dy,0),(.022,.074,.556),.006)
            m.box(gold,(sign*.412,y+dy+.015,0),(.008,.022,.526))
        m.box(coat,(0,y+.37,sign*.362),(.672,.622,.04),.018)
        m.box(iron,(0,y+.392,sign*.387),(.535,.45,.02),.014)
        m.lathe(gold,(0,y+.402,sign*.403),[(.126,-.006),(.15,-.006),(.15,.006),(.126,.006)],n=24)
        for i in range(3):
            px,py = circle(.136,i,3,pi/2)
            m.box(gold,(px,y+.402+py,sign*.404),(.073,.081,.014),rotation=(0,0,tau*i/3))
        m.disk(gold,(0,y+.402,sign*.403),.075,.015,n=6)
        for i in range(6):
            m.box(tin,(.074+i*.031,y+.219,sign*.403),(.014 if i%3 else .03,.024,.014))
        for dy in (.062,.725):
            m.box(tin,(0,y+dy,sign*.36),(.826,.095,.104),.011)
            m.box(tin,(sign*.357,y+dy,0),(.114,.095,.69),.012)
    if not open_top:
        m.box(coat,(0,y+.726,0),(.696,.074,.675),.012)
        for i in range(-2,3):
            m.box(iron,(i*.122,y+.769,0),(.086,.018,.571),.007)
            m.box(ox,(i*.122,y+.777,0),(.047,.016,.519),.005)
    for dx in (-.235,.235):
        for dz in (-.242,.242):
            m.box(dark,(dx,y+.019,dz),(.126,.038,.117),.005)


for number in range(1,4):
    c = Assembly()
    for idx in range(number):
        freight(c,idx)
    export(c,"freight_"+str(number),number-1,0)


def recorder():
    m = Assembly()
    m.box(iron,(0,1.17,0),(1.03,2.34,.692),.037)
    m.box(dark,(0,1.153,.33),(.96,2.256,.093),.022)
    for x in (-1,1):
        m.box(coat,(x*.49,1.19,.354),(.086,2.277,.145),.013)
        m.box(tin,(x*.445,1.14,.408),(.024,2.144,.042),.004)
        for y in (.096,.873,1.61,2.257):
            m.box(coat,(x*.499,y,.017),(.101,.103,.842),.012)
            m.disk(tin,(x*.496,y,.445),.022,.021,n=6)
        for i in range(12):
            m.box(ox if i%3==0 else iron,(x*.517,1.39+i*.061,0),(.057,.034,.454))
    for y in (.115,2.233):
        m.box(coat,(0,y,.377),(.911,.119,.118),.016)
    for y in (1.225,1.84):
        m.disk(iron,(0,y,.393),.337,.072,n=32)
        m.disk(dark,(0,y,.426),.308,.04,n=32)
        m.lathe(tin,(0,y,.454),[(.251,-.033),(.289,-.033),(.289,.011),(.28,.021),(.258,.021),(.251,.011)],n=32)
        for i in range(5):
            dx,dy = circle(.167,i,5,y)
            m.box(tin,(dx,y+dy,.454),(.204,.083,.043),.008,(0,0,tau*i/5+y))
        m.disk(tin,(0,y,.455),.125,.043,n=16)
        m.disk(iron,(0,y,.488),.068,.034,n=12)
        m.disk(cu,(0,y,.508),.041,.017,n=6)
    m.box(coat,(0,.48,.391),(.854,.579,.063),.012)
    for i in range(7):
        m.box(iron,(.205,.299+.057*i,.435),(.305,.024,.044))
    for radius,depth,z,surface in ((.212,.082,.434,iron),(.162,.061,.487,tin),(.125,.041,.526,glass)):
        m.disk(surface,(-.185,.466,z),radius,depth,.004,n=24)
    for i in range(4):
        m.box(cathode,(-.191,.436+.023*i,.55),(.133 if i!=2 else .087,.011,.013))
    for i in range(12):
        m.box((amber,red,dark,red,iron,iron)[i%6],((i-5.5)*.061,.829,.423),(.043,.045,.062),.005)
    return m


def alarm():
    m = Assembly()
    m.box(iron,(0,1.165,0),(.454,2.33,.46),.031)
    m.box(dark,(0,1.165,.23),(.413,2.174,.121),.027)
    m.disk(red,(0,1.165,.272),.119,1.983,n=12,rotation=up)
    for i in range(12):
        y = .168+.181*i
        m.box(coat,(0,y,.35),(.435,.032,.142),.006)
        if i==0 or i==11: continue
        m.box(iron,(0,y+.09,.402),(.36,.023,.023),rotation=(0,0,(-1)**i*.52))
    for x in (-1,1):
        m.box(tin,(x*.191,1.163,.362),(.045,2.106,.123),.008)
    for y in (.078,2.245):
        m.box(coat,(0,y,.078),(.512,.151,.688),.014)
    return m


export(recorder(),"recorder",3,0)
export(alarm(),"beacon",4,0)


def cathode_unit():
    m = Assembly()
    m.box(iron,(0,.037,0),(1.31,.074,1.026),.017)
    m.box(coat,(0,.099,0),(1.15,.103,.851),.013)
    for x in (-1,1):
        m.prism(coat,(x*.449,0,0),[(-.43,.125),(.425,.125),(.062,1.082),(-.285,1.082)],.145,.014,side)
        m.prism(iron,(x*.528,0,0),[(-.305,.219),(.313,.219),(-.033,.949),(-.19,.96)],.024,0,side)
        for z in (-.369,.369):
            m.disk(tin,(x*.589,.088,z),.032,.045,n=6,rotation=up)
        for r,offset,d,mat in ((.235,.488,.19,iron),(.181,.584,.062,tin),(.115,.62,.04,iron),(.075,.642,.03,cu)):
            m.disk(mat,(x*offset,1.018,.134),r,d,.007,24,side)
    m.box(dark,(0,.467,.065),(.745,.636,.448),.011)
    m.box(ox,(0,.454,-.148),(.489,.546,.071),.007)
    for i in range(7):
        m.box(iron,(0,.243+.064*i,-.198),(.412,.025,.049))
    angle = -.762

    def panel(mat, x, y, z, size, bevel=0):
        m.box(mat,(x,1.042+cos(angle)*y-sin(angle)*z,.132+sin(angle)*y+cos(angle)*z),size,bevel,(angle,0,0))

    panel(coat,0,0,.052,(.934,.881,.421),.052)
    panel(iron,0,0,.26,(1.089,1.016,.169),.033)
    panel(tin,0,0,.342,(1.013,.949,.048),.016)
    panel(blue,0,0,.363,(.953,.889,.039),.013)
    panel(dark,-.124,.172,.387,(.595,.502,.068),.021)
    panel(glass,-.124,.172,.419,(.514,.405,.042),.017)
    # Trace and graticule are geometry. No decal atlas is needed.
    for i in range(22):
        y = .164+sin(i*.79)*.036+(.114 if i==12 else 0)-(.06 if i==13 else 0)
        panel(cathode,-.344+i*.021,y,.444,(.019,.012 if i<11 or i>14 else .056,.006))
    for i in range(6):
        panel(cathode,-.33+i*.067,.317,.444,(.045 if i!=2 else .021,.015,.007))
    for i in range(4):
        for j in range(12):
            x,y = (j-5.5)*.07,-.348+i*.062
            panel(iron,x,y,.402,(.062,.052,.03))
            panel((tin,dark,tin,ox)[(i*11+j)%4],x,y+.004,.425,(.051,.044,.024))
    for i in range(3):
        for j in range(2):
            panel(dark,.275+j*.109,.061+i*.139,.415,(.097,.11,.064),.007)
            panel((amber,red,iron,dark,ox,cathode)[i*2+j],.275+j*.109,.061+i*.139,.45,(.064,.074,.022),.007)
    return m


def collector():
    m = Assembly()
    m.box(iron,(0,.051,0),(1.395,.102,1.381),.014)
    m.disk(coat,(0,.167,0),.601,.133,n=12,rotation=up)
    for k in range(4):
        a=pi/4+tau*k/4
        x,z=circle(.451,k,4,pi/4)
        m.prism(coat,(x,0,z),[(-.18,.174),(.216,.105),(.05,.564),(-.172,.612)],.176,.01,(0,-a,0))
        m.disk(tin,(x*1.34,.119,z*1.34),.041,.051,n=6,rotation=up)
    for r,y,h,mat in ((.359,.414,.438,iron),(.293,.927,.699,cu),(.387,.619,.127,dark),
                      (.38,1.261,.172,iron),(.349,1.433,.183,coat)):
        m.disk(mat,(0,y,0),r,h,.007,20,up)
    for i in range(6):
        m.disk(ox if i%2 else iron,(0,.729+.083*i,0),.324,.042,n=24,rotation=up)
    for x in (-1,1):
        m.disk(iron,(x*.367,1.324,0),.052,1.19,n=12,rotation=up)
        m.disk(tin,(x*.367,1.526,0),.074,.082,n=12,rotation=up)
    for r,z,d,mat in ((.426,0,.701,blue),(.442,-.226,.145,coat),(.422,.304,.125,tin),(.362,.375,.079,dark),
                      (.307,.422,.05,glass),(.218,.447,.036,cathode),(.16,.467,.033,blue),(.082,.491,.044,dial)):
        m.disk(mat,(0,1.812,z),r,d,.015,32)
    for i in range(12):
        x,y=circle(.395,i,12)
        m.disk(tin,(x,1.812+y,.386),.017,.041,n=6)
        m.box(iron,(x,1.812+y,-.36),(.074,.115,.125),.007,(0,0,tau*i/12))
    for x in (-1,1):
        m.disk(iron,(x*.424,1.812,0),.135,.136,n=16,rotation=side)
        m.disk(cu,(x*.495,1.812,0),.089,.081,n=12,rotation=side)
    m.box(iron,(0,2.229,0),(.306,.124,.281),.022)
    m.box(amber,(0,2.291,0),(.132,.046,.095),.009)
    return m


export(cathode_unit(),"hinge_console",0,1)
export(collector(),"collector",1,1)


def loom(kind):
    m = Assembly()
    h = .785 if kind < 2 else 1.054
    for x,y in ((-.322,1.936),(.322,1.412)):
        m.disk(iron,(x,y,0),.126,.107,n=16)
        m.disk(cu,(x,y,.063),.079,.069,n=8)
    for j, (r, mat) in enumerate(((.039,dark),(.03,ox),(.022,iron))):
        verts = []
        faces = []
        count,n = 24,8
        for i in range(count+1):
            t = i/count
            x = -.322*cos(pi*t)
            y = 1.936-.524*t-(h-.185*j)*sin(pi*t)
            z = .107+(.078+.04*j)*sin(pi*t)
            tangent = atan2(-.524-pi*(h-.185*j)*cos(pi*t),pi*.322*sin(pi*t))
            for k in range(n):
                sideward, depth = circle(r,k,n)
                verts.append((x-sin(tangent)*sideward, y+cos(tangent)*sideward, z+depth))
                if i:
                    p = i*n+k
                    q = i*n+(k+1)%n
                    faces.append([p-n,q-n,q,p])
        faces += [list(range(n)),list(range(n*count,n*(count+1)))]
        m.parts(mat,verts,faces,(0,0,0),(0,0,0),0,True)
    return m


export(loom(1),"power_loom",2,1)
export(loom(2),"power_drop",3,1)

finish("stations")
