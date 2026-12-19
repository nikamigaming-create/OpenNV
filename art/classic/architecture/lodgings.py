"""Original joinery, split assemblies and seating for the classic MAP furniture."""
from math import pi, sin, cos, tau, atan2, hypot
from pathlib import Path
from random import Random
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from architecture import Assembly, finish, material

walnut = material("Weathered wood","79533b",.03,.74)
stain = material("Varnished oak","604534",.16,.58)
board = material("Pine end grain","9b7950",.04,.83)
split = material("Dry edge","bb9667",.02,.91)
shadow = material("Oiled timber","3c2a24",.03,.88)
cloth = material("Frayed tweed","79624e",.03,.9)
teal = material("Worn teal wool","355453",.04,.9)
ox = material("Chipped paint","864633",.22,.72)
iron = material("Dull iron","474442",.62,.52)
chrome = material("Tarnished chrome","a09b90",.78,.42)
brass = material("Aged fittings","b58842",.65,.46)
pulp = material("Yellowed paper","b8a67f",.02,.89)
covers = [ox,teal,shadow,stain,cloth]
up = (-pi/2,0,0)
side = (0,pi/2,0)
position = 0


def publish(mesh,name):
    global position
    mesh.export("wood_"+name,(4.6*(position%5),0,(position//5)*2.72))
    position+=1


def case(width, height, rows, variant):
    m=Assembly()
    rng=Random(41+variant)
    wide=width>2
    m.box(shadow,(0,height/2,-.213),(width-.034,height-.014,.047),.008)
    for x in (-1,1):
        m.box(walnut,(x*(width/2-.033),height/2,0),(.066,height,.494),.011)
        m.box(board,(x*(width/2-.046),height/2,.237),(.075,height-.029,.033),.006)
    m.box(stain,(0,.083,.016),(width,.142,.447),.012)
    m.box(board,(0,height-.036,0),(width+.034,.078,.536),.014)
    m.box(stain,(0,height-.096,.226),(width+.04,.052,.083),.008)
    gap=(height-.213)/rows
    for i in range(rows):
        y=.14+i*gap
        angle=0
        if i==2 and variant==1:
            angle=.091
        m.box(walnut,(0,y,0),(width-.061,.046,.438),.006,(0,0,angle))
        m.box(board,(0,y,.211),(width-.081,.053,.042),.005,(0,0,angle))
        if angle:
            m.box(split,(.114,y+.064,.217),(.91,.032,.023),.004,(0,0,-.144))
            continue
        if (i+variant)%3==0:
            for k in range(3):
                m.box(covers[(k+variant)%5],(-width*.18,y+.058+.067*k,.034),(.313,.061,.26),.004,(0,k*.053,0))
                m.box(pulp,(-width*.18,y+.058+.067*k,.168),(.271,.046,.015))
        elif (i+variant)%3==1 or not wide:
            a=-width*.5+.093
            while a<width*.5-.163:
                w=rng.uniform(.052,.104)
                h=rng.uniform(.67,.883)*gap
                block=rng.choice(covers)
                center=a+w*.5
                z=rng.uniform(-.022,.037)
                run=rng.uniform(.218,.302)
                m.box(block,(center,y+.026+h/2,z),(w,h,run))
                m.box(pulp,(center,y+.024+h,z-.006),(w*.74,.012,run*.81))
                m.box(brass if rng.random()<.31 else pulp,(center,y+.029+h*.68,z+run*.5),(w*.7,.012,.008))
                a+=w+.009
                if abs(a)<.065 and wide:
                    a+=.521
        if i%2==1:
            m.box(shadow,(.34*width,y+gap*.5,.007),(.036,gap,.385))
    if wide:
        for x in (-.568,.568):
            m.box(stain,(x,height*.509,.0),(.035,height-.137,.38),.006)
    return m


for i in (0,1):
    publish(case(3.412,1.824,4,i),"archive_"+str(i))
    publish(case(1.763,1.824,4,i),"archive_end_"+str(i))
    publish(case(1.76,1.413,4,i),"bookcase_"+str(i))


def writing_desk():
    m=Assembly()
    m.box(walnut,(0,.79,0),(2.329,.092,1.09),.021)
    m.box(shadow,(0,.728,0),(2.264,.075,1.047),.013)
    m.box(teal,(0,.839,0),(1.42,.014,.753),.006)
    m.box(stain,(0,.582,-.382),(2.08,.39,.134))
    for x in (-1,1):
        cx=.854*x
        m.box(shadow,(cx,.347,0),(.522,.668,.939),.012)
        m.box(stain,(cx,.041,.021),(.565,.082,.963),.01)
        for k in range(3):
            y=.193+.204*k
            z=.504+(.243 if k==0 and x==1 else 0)
            m.box(walnut,(cx,y,z-.179),(.51,.187,.357),.009)
            m.box(board,(cx,y,z),(.431,.128,.031),.007)
            m.box(stain,(cx,y,z+.016),(.387,.088,.023))
            m.box(brass,(cx,y,z+.044),(.17,.045,.039),.007)
        for z in (-.41,.414):
            m.box(stain,(cx*1.28,.356,z),(.085,.693,.117),.008)
        m.box(brass,(x*.769,.836,0),(.029,.018,.764))
    return m


def chair(kind):
    m=Assembly()
    shell={"wood":walnut,"metal":iron,"steel":chrome,"cloth":stain}[kind]
    back={"wood":board,"metal":teal,"steel":iron,"cloth":cloth}[kind]
    for x in (-1,1):
        for z in (-1,1):
            m.box(shell,(x*.254,.23,z*.228),(.052,.468,.054),.005,(.078*z,0,-.065*x))
            m.box(iron,(x*.269,.029,z*.245),(.063,.059,.068),.004)
        m.box(shell,(x*.248,.215,0),(.031,.04,.471))
        m.box(shell,(x*.239,.752,-.226),(.051,.616,.05),.006,(-.107,0,0))
        if kind in ("metal","steel"):
            m.box(shell,(x*.239,.614,.179),(.038,.313,.039),.006)
            m.box(walnut,(x*.239,.767,0),(.069,.058,.491),.011)
    m.box(shell,(0,.446,0),(.597,.08,.588),.011)
    if kind!="wood":
        m.box(back,(0,.5,.033),(.496,.101,.502),.033)
        m.prism(back,(0,.886,-.254),[(-.21,-.145),(.21,-.145),(.21,.096),(.154,.157),(.06,.183),
            (-.071,.183),(-.171,.159),(-.21,.111)],.068,.012,(-.107,0,0))
    else:
        for y in (.639,.782,.99):
            m.box(board,(0,y,-.214-.126*(y-.611)),(.488,.106,.052),.006,(-.107,0,0))
    return m


def booth(w):
    m=Assembly()
    n=2 if w>1.0 else 1
    for j in range(n):
        x=(j+.5)*w/n-w*.5
        m.box(iron,(x,.162,0),(w/n*.61,.289,.497),.021)
        m.box(shadow,(x,.064,0),(w/n*.76,.118,.615),.018)
        m.box(cloth,(x,.414,.039),(w/n-.022,.181,.672),.056)
        m.box(teal,(x,.861,-.27),(w/n-.021,.615,.184),.061,(-.159,0,0))
        for i in range(4):
            m.box(stain,(x+(i-1.5)*.126,.818,-.177),(.015,.42,.019),rotation=(-.159,0,0))
    m.box(iron,(0,.303,0),(w,.112,.734),.034)
    m.box(iron,(0,.665,-.37),(w,.895,.076),.02,(-.159,0,0))
    m.box(chrome,(0,.352,.378),(w,.028,.016),.006)
    return m


publish(writing_desk(),"desk")
for style in ("wood","metal","steel","cloth"):
    publish(chair(style),"chair_"+style)
for w,name in ((.767,"seat"),(1.534,"bench")):
    publish(booth(w),name)


def table(w,d,style,split=0):
    m=Assembly()
    steel=style in ("steel","flange","pedestal")
    mat=iron if steel else stain
    surface=chrome if steel else walnut
    m.box(mat,(0,.712,0),(w-.042,.09,d-.03),.012)
    m.box(surface,(0,.788,0),(w,.068,d),.014)
    m.box(stain if style=="wood" else iron,(0,.824,0),(w-.109,.009,d-.11),.004)
    for z in (-1,1):
        m.box(chrome if steel else board,(0,.768,z*d*.498),(w-.066,.03,.025),.004)
    if style in ("pedestal","flange"):
        m.box(iron,(0,.065,0),(w*.74,.091,d*.636),.025)
        m.box(chrome,(0,.103,0),(w*.7,.087,d*.59),.017)
        m.box(iron,(0,.391,0),(w*.32,.581,d*.272),.036)
        if style=="flange":
            for x in (-1,1):
                m.box(iron,(x*w*.34,.362,0),(.158,.62,d*.485),.013)
        return m
    for x in (-1,1):
        if split==-x:
            continue
        for z in (-1,1):
            dx,dz=x*(w/2-.116),z*(d/2-.101)
            if style in ("wood","steel"):
                m.box(mat,(dx,.344,dz),(.097,.695,.097),.008)
                m.box(brass if not steel else chrome,(dx,.064,dz),(.109,.128,.106),.006)
            else:
                m.disk(iron,(dx,.367,dz),.029,.724,n=8,rotation=up)
                m.disk(chrome,(dx,.051,dz),.047,.102,n=10,rotation=up)
                m.box(iron,(dx,.529,dz-z*.154),(.04,.041,.469),rotation=(z*.776,0,0))
        m.box(mat,(x*(w/2-.119),.612,0),(.062,.12,d-.12),.006)
    return m


for style in ("wood","steel"):
    publish(table(1.716,1.373,style),"small_"+style)
for style in ("wood","steel","flange","pedestal"):
    publish(table(2.871,1.715,style),"dining_"+style)
for style in ("wood","tube"):
    publish(table(4.0,1.226,style),"long_"+style)
    for pos,name in ((-1,"a"),(1,"b")):
        publish(table(2.0,1.226,style,pos),"long_"+style+"_"+name)


def reel(large):
    m=Assembly()
    radius=.724 if large else .525
    m.disk(board,(0,.773,0),radius,.094,.017,32,up)
    m.disk(iron,(0,.714,0),radius*.91,.037,n=24,rotation=up)
    for n in (-2,-1,0,1,2):
        x=n*radius*.326
        m.box(shadow,(x,.821,0),(.01,.004,2*(radius**2-x*x)**.5-.048))
    if large:
        m.disk(iron,(0,.362,0),.108,.702,n=12,rotation=up)
        for i in range(3):
            a=i*tau/3
            m.box(stain,(.266*cos(a),.106,.266*sin(a)),(.639,.111,.115),.013,(0,-a,-.14))
            m.disk(brass,(.513*cos(a),.036,.513*sin(a)),.041,.072,n=8,rotation=up)
    else:
        m.disk(stain,(0,.364,0),.272,.644,n=16,rotation=up)
        m.disk(board,(0,.043,0),radius,.086,.013,24,up)
        for j in range(5):
            m.disk(shadow,(0,.236+j*.056,0),.284,.047,n=16,rotation=up)
    return m


publish(reel(True),"round")
publish(reel(False),"spool")


def merchandise(kind):
    m=Assembly()
    if kind=="salvage":
        for x,z,h,r,mat in ((-1.43,.19,.236,.106,ox),(-1.13,-.11,.433,.177,iron),
                             (-.683,-.177,.258,.121,chrome),(.616,.24,.29,.093,iron)):
            m.disk(mat,(x,h/2,z),r,h,.01,16,up)
            for y in (.018,h-.022):
                m.disk(chrome,(x,y,z),r+.015,.035,n=16,rotation=up)
        for i in range(3):
            x=.653+.218*i
            m.disk(iron,(x,.073,-.09),.067,.551,n=12,rotation=(0,-.61,0))
            m.disk(ox,(x+.131,.073,-.268),.077,.067,n=12,rotation=(0,-.61,0))
        m.box(stain,(0,.214,0),(.742,.428,.547),.018)
        m.box(brass,(0,.263,.28),(.083,.116,.027),.006)
        m.disk(iron,(1.476,.215,.045),.211,.756,.011,20,side)
        for x in (1.163,1.795):
            m.disk(chrome,(x,.215,.045),.221,.052,n=16,rotation=side)
        return m
    for p in (-1,1):
        x=p*.55
        m.box(board,(x,.191,0),(.706,.382,.637),.009)
        for a in (-1,1):
            m.box(stain,(x+a*.251,.205,0),(.068,.409,.655),.004)
            m.box(shadow,(x,.184,a*.326),(.679,.041,.02))
        x=p*1.39
        if kind=="books":
            for i in range(9):
                h=.237+(i+1)%4*.048
                m.box(covers[i%5],(x-.312+i*.078,h*.5,-.062),(.073,h,.31),.006)
                m.box(pulp,(x-.312+i*.078,h*.5,.099),(.051,h-.017,.016))
            for i in range(3):
                m.box(covers[i],(x,.04+i*.076,.242),(.412,.077,.236),.004,(0,.07*i,0))
        else:
            for i in range(3):
                m.box(cloth,(x,.052+i*.094,.017),(.729,.102,.428),.043,(0,.058*i,0))
                m.box(shadow,(x,.052+i*.094,.03),(.091,.104,.435),.014,(0,.058*i,0))
    return m


for style in ("books","salvage","bundles"):
    publish(merchandise(style),style)


ticking = material("Mattress ticking","cab89c",.01,.91)


def bedding(m,y,width,part,index):
    # A quilt drapes over the edge rails, with a turned-down hem at
    # the pillow. The split ends agree at the cut plane of a paired bed.
    start=-width*.5 + (.64 if part<=0 else 0.)
    end=width*.5
    phase=index*1.97
    def top(x,z):
        lip=max(0.,(abs(z)-.434)*8.)
        fold=x*17+sin(z*3.8)+phase
        roll=sin(fold)*.009 + sin(x*9.2-z*4.+phase)*.012 + sin(fold*2+z*5.)*.004
        hem=(.039*max(0,1.-abs((x-start-.048)*16))) if part<=0 else 0
        # The top of the mattress is at .064.
        return y+.117+roll+hem-lip*lip*.15

    def ribbon(mat,a,b,n,thickness,clearance):
        pts=[]
        faces=[]
        row=15
        xx=n+1
        for side_y in (-thickness,0):
            for i in range(xx):
                x=a+(b-a)*i/n
                t=(x-start)/(end-start)
                fringe=sin(pi*t)**2*(.5+.5*sin(x*5.1+phase))
                for j in range(row):
                    side_z=(2.*j/(row-1))-1
                    z=side_z*(.491+.065*fringe)+sin(phase)*.008
                    pts.append((x,top(x,z)+side_y+clearance,z))
        offset=row*xx
        for i in range(n):
            for j in range(row-1):
                v=i*row+j
                for q in (v,v+offset):
                    faces.append((q,q+1,q+row+1,q+row))
            for j in (0,row-1):
                v=i*row+j
                faces.append((v,v+row,v+row+offset,v+offset))
        for i in (0,n):
            for j in range(row-1):
                v=i*row+j
                faces.append((v,v+1,v+1+offset,v+offset))
        m.parts(mat,pts,faces,(0,0,0),(0,0,0),0,True)
    n=int((end-start)*26)+4
    ribbon(teal,start,end,n,.042,0)
    if part>=0:
        for i in range(3):
            left=end-.176-.058*i
            ribbon(cloth,left,left+.021,2,.012,.005)
    else:
        ribbon(cloth,start+.115,start+.135,2,.012,.005)
    if part<=0:
        x=-width*.5+.332
        for s,h,w in [(0,.103,.71),(.016,.132,.644)]:
            m.box(ticking,(x+s,y+.092+s,-.027),(.468-s*3,h,w),h*.47,(.057*sin(phase),.081*sin(phase+2.),-.079))
        m.box(cloth,(x-.225,y+.098,-.023),(.015,.018,.616),.006,(0,-.12,0))


def rack(levels,part):
    m=Assembly()
    width=2.721 if not part else 1.336
    height=2.113 if levels==3 else .62
    for i in range(levels):
        y=.358+i*.77
        m.box(iron,(0,y-.091,0),(width,.13,1.014),.01)
        m.box(shadow,(0,y,0),(width-.022,.128,.933),.037)
        for z in (-1,1):
            m.box(teal,(0,y-.039,z*.489),(width,.112,.062),.008)
            m.box(chrome,(0,y-.107,z*.517),(width,.017,.023))
        bedding(m,y,width,part,i)
    for x in (-1,1):
        if part and part!=x:
            continue
        dx=x*(width/2-.044)
        for z in (-1,1):
            m.box(iron,(dx,height/2,.498*z),(.076,height,.071),.009)
            m.box(chrome,(dx,.026,.498*z),(.099,.052,.09),.005)
        for i in range(levels):
            y=.357+i*.77
            m.box(iron,(dx,y+.168,0),(.061,.084,1.034),.008)
            for sign in (-1,1):
                m.box(teal,(dx,y-.099,0),(.056,.047,1.053),.005,(sign*.424,0,0))
    return m


for count in (1,3):
    for end,part in ((-1,"head"),(1,"tail"),(0,"full")):
        publish(rack(count,end),"berth_"+str(count)+"_"+part)

finish("lodgings")
