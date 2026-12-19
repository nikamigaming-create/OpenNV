"""Meter-scale two-sided street masonry, with open reveals and structural returns."""
from math import cos, sin, pi, tau, sqrt, atan2, hypot
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from architecture import Assembly, finish, material

lime = material("Pitted lime", "999388", .03, .91)
ash = material("Smoked plaster", "6d6862", .04, .89)
flint = material("Aggregate", "514d47", .03, .93)
mud = material("Fired clinker", "8b4e37", .02, .96)
brick = material("Salvage brick", "a16148", .02, .94)
red = material("Umber brick", "693825", .03, .91)
light = material("Salt efflorescence", "b3a589", .02, .89)
tile = material("Blue glaze", "565758", .16, .61)
patina = material("Aged bronze", "554632", .62, .55)
iron = material("Oxidized iron", "353232", .57, .55)
edge = material("Rusted edge", "8c5636", .45, .71)
glass = material("Wire glass", "72948f", .06, .27)
wood = material("Weathered wood", "735641", .03, .83)
gold = material("Worn brass", "aa763f", .56, .51)
window = material("Amber glass", "dc9551", .04, .5)
side = (0,pi/2,0)
up = (-pi/2,0,0)
place = 0


def emit(m,name):
    global place
    m.export("town_"+name,(place%9*2.15,0,place//9*2.68))
    place += 1


def rails(m, style, left=-.5, right=.5, sill=True):
    x=(left+right)*.5
    span=right-left
    # Tie plate, shadow course and projecting coping. Outer pieces sit
    # below the roof surface so daylight cannot leak through the seat.
    if style=="brick":
        rows=((.073,.195,.383,flint),(.329,.339,.344,ash),(.526,.078,.398,flint),
              (2.266,.087,.384,red),(2.396,.197,.402,ash))
    elif style=="deco":
        rows=((.11,.265,.387,iron),(.339,.193,.366,tile),(.465,.066,.398,patina),
              (2.119,.033,.349,edge),(2.178,.078,.378,iron),(2.332,.272,.402,ash))
    else:
        rows=((.069,.196,.358,flint),(2.127,.087,.367,flint),(2.306,.305,.404,ash))
    for y,h,d,mat in rows:
        if y>1 or sill:
            m.box(mat,(x,y,0),(span,h,d),min(.008,h*.1))
    m.box(flint,(x,2.456,0),(span,.094,.432),.009)


def panel(style, detail):
    m=Assembly()
    face={"common":lime,"soot":ash,"tiles":tile,"brown":flint}.get(detail,lime)
    if style=="brick":
        m.box(flint,(0,1.23,0),(1,2.512,.278))
        for k in range(9):
            y=.643+k*.187
            splits=[-.499,-.249,.248,.499] if k%2 else [-.499,0,.499]
            for i,(lo,hi) in enumerate(zip(splits,splits[1:])):
                col=(mud,brick,mud,red,mud,brick)[(i+7*k+k//3)%6]
                m.box(col,((lo+hi)*.5,y,0),(hi-lo-.011,.174,.34+.006*((i+k)%3)),.005)
    elif style=="deco":
        m.box(flint,(0,1.25,0),(1,2.54,.296))
        m.box(face,(0,1.322,0),(.974,1.69,.341),.014)
        if detail=="inset":
            for x in (-.376,.376):
                m.box(tile,(x,1.319,0),(.058,1.579,.37),.008)
            for y in (.555,2.02):
                m.box(tile,(0,y,0),(.812,.061,.367))
            m.box(ash,(0,1.301,0),(.663,1.339,.356),.02)
    else:
        m.box(face,(0,1.255,0),(1,2.545,.333))
        if detail in ("rising","decay"):
            for z in (-1,1):
                for i in range(3):
                    x=.24*(i-1)
                    h=(.232,.506,.288)[i]
                    if detail=="decay":
                        h+=(.451,.668,.287)[i]
                    m.prism(flint,(x,.158,z*.17),[(-.13,0),(.114,0),(.12,h*.73),(.037,h*.64),(-.08,h),(-.11,h*.37)],.019)
                    m.box(edge,(x+.005,.193+h*.354,z*.18),(.026,h*.77,.031),.004)
        if detail=="stress":
            for z in (-1,1):
                for i,a in enumerate((-.04,.62,-.21,.31,-.59)):
                    y=1.961-i*.185
                    x=(.128,.074,.041,.034,.057)[i]
                    m.box(flint,(x,y,z*.166),(.017,.245,.016),rotation=(0,0,a))
    rails(m,style)
    return m


for style,details in (("lime",("common","soot","stress","rising","decay")),
                      ("brick",("common",)),("deco",("tiles","brown","inset"))):
    for detail in details:
        emit(panel(style,detail),style+"_"+detail)


def junction(style, directions):
    m=Assembly()
    core={"lime":lime,"brick":mud,"deco":tile}[style]
    def run(mat,x,y,z,sx,sy,sz):
        m.box(mat,(x,y,z),(sx,sy,sz))
    # Full cores through the crossing prevent hollow edges in cutaways.
    def course(mat,y,height,thick):
        lo=-1 if "n" in directions else -thick*.5
        hi=1 if "s" in directions else thick*.5
        run(mat,0,y,(lo+hi)/2,thick,height,hi-lo)
        reach=1/sqrt(3)-thick*.5
        for name,sign in (("w",-1),("e",1)):
            if name in directions:
                run(mat,sign*(thick+reach)/2,y,0,reach,height,thick)
    course(core,1.233,2.537,.339)
    course(flint,.075,.201,.367)
    course(flint,2.14,.104,.376)
    course(ash,2.304,.289,.406)
    course(flint,2.456,.094,.435)
    if style=="deco":
        course(iron,.231,.461,.381)
        course(patina,.462,.072,.401)
        course(iron,2.212,.071,.42)
        if directions in ("es","wn"):
            sign=-1 if directions=="es" else 1
            for r,h,y,mat in ((.067,1.582,1.306,iron),(.105,.113,.617,patina),(.105,.107,2.016,patina)):
                m.disk(mat,(sign*.15,y,sign*.151),r,h,.006,12,up)
    if style=="brick":
        course(ash,.268,.526,.361)
        course(flint,.522,.085,.399)
        for row in range(9):
            course(flint,.643+.187*row+.081,.017,.345)
    return m


for name in ("es","ws","en","wn","ews","ewn","wns","ens","ewns"):
    for style in ("lime","brick","deco"):
        emit(junction(style,name),style+"_joint_"+name)


def casement(style, kind):
    m=Assembly()
    low=.87
    if style=="brick":
        low=.69
    elif style=="deco":
        low=.57
    high=2.084
    span=high-low
    cy=low+span/2
    mat={"lime":lime,"deco":tile,"brick":mud}[style]
    m.box(mat,(0,low*.5,0),(1,low+.02,.333))
    m.box(mat,(0,(high+2.486)*.5,0),(1,2.49-high,.333))
    broken_left=kind=="opening_right"
    broken_right=kind=="opening_left"
    for x in (-1,1):
        if (x<0 and broken_left) or (x>0 and broken_right):
            continue
        m.box(mat,(x*.441,cy,0),(.118,span+.012,.333))
        m.box(iron,(x*.387,cy,0),(.077,span+.006,.221),.011)
        m.box(patina,(x*.391,cy,0),(.042,span,.256))
    rails(m,style)
    m.box(flint,(0,low,0),(1,.071,.479),.006)
    m.box(iron,(0,high-.013,0),(.801,.079,.291),.007)
    m.box(wood,(0,low+.061,0),(.827,.066,.33),.004)
    if kind=="blind":
        m.box(iron,(0,cy,0),(.789,span,.12))
        for y in range(9):
            m.box(tile,(0,low+.117+span*y/9,0),(.743,span/11,.207),.004,(.27,0,0))
        return m
    if kind.startswith("opening"):
        return m
    bars = 1 if kind in ("slot","cage") else 2
    count = 5 if kind=="cage" else 6
    for i in range(1,bars):
        m.box(iron,(0,cy,0),(.049,span,.184),.006)
    for i in range(1,count):
        m.box(iron,(0,low+span*i/count,0),(.806,.034,.136),.005)
    for x in range(bars):
        for y in range(count):
            a = -.38 + .76/bars*x
            b = low+span*y/count
            w,h=.76/bars,span/count
            if kind in ("cage","cracked","slot") and (x+y*3)%5 in (1,3):
                m.prism(glass,(a,b,0),[(0,.008),(w*.95,.008),(w*.88,h*.18),(w*.61,h*.44),
                    (w*.53,h*.23),(w*.31,h*.29),(w*.17,h*.76)],.022)
            elif kind=="lit":
                m.box(window,(a+w*.5,b+h*.5,0),(w,h,.06),.009)
            else:
                m.box(glass,(a+w*.5,b+h*.5,0),(w,h,.027))
    return m


for style,types in (("deco",("lit","intact","cracked","slot","blind")),
                    ("brick",("intact","cracked")),("lime",("intact","slot","cracked","cage","opening","opening_left","opening_right"))):
    for kind in types:
        emit(casement(style,kind),style+"_window_"+kind)


def torn_edge(style,sign):
    m=Assembly()
    color = {"lime":lime,"brick":brick,"deco":tile}[style]
    m.prism(color,(0,0,0),[(sign*x,y) for x,y in ((-.5,-.033),(.26,-.033),(.13,.18),(-.066,.32),
            (.133,.59),(-.061,.79),(.07,1.04),(-.029,1.26),(-.22,1.53),(-.054,1.794),(.093,1.973),
            (.042,2.19),(.187,2.362),(.087,2.459),(-.5,2.459))],.325,.013)
    m.box(flint,(sign*-.219,2.373,0),(.564,.246,.392),.019)
    for i,angle in enumerate((.54,.21,-.46,.11,-.071,.31,-.55,.374)):
        y=.209+i*.264
        m.disk(edge,(sign*.051,y,.041*((i%3)-1)),.018,.717,n=7,rotation=(0,pi/2,angle*sign))
        x = sign*(.14 if i%3 else -.085)
        m.box(flint,(x,y,0),(.24 if style!="brick" else .29,.168,.305),.023,(.04*i,.139*i,angle*.32))
    for i in range(8):
        m.box(color if i%3 else flint,(sign*(.31+.088*i),.14-.013*i,(i%3-1)*.22),
              (.293-.021*i,.25-.02*i,.185),.012,(.43*i,.39*i,.09*i))
    return m


for style in ("lime","brick","deco"):
    for sign in (-1,1):
        emit(torn_edge(style,sign),style+"_ruin_"+("right" if sign>0 else "left"))


def jamb(style,sign,reach):
    # Reference the jamb, lintel and door to the same aperture center.
    # The shallow return butts into an existing wall on the adjoining hex.
    m=Assembly()
    paint={"lime":lime,"brick":mud,"deco":tile}[style]
    framed=patina if style=="deco" else wood
    if reach>.555:
        a,b=.484,reach
        x=sign*(a+b)/2
        m.box(paint,(x,1.238,0),(b-a,2.522,.333))
        rails(m,style,x-(b-a)*.5,x+(b-a)*.5)
    m.box(paint,(sign*.242,2.271,0),(.484,.491,.333))
    m.box(ash,(sign*.242,2.335,0),(.484,.241,.391),.006)
    m.box(flint,(sign*.242,2.456,0),(.484,.098,.427),.009)
    m.box(framed,(sign*.503,1.002,0),(.099,2.073,.367),.011)
    m.box(iron,(sign*.278,2.019,0),(.556,.116,.398),.008)
    m.box(framed,(sign*.279,2.115,0),(.558,.091,.45),.009)
    m.box(flint,(sign*.286,.008,0),(.571,.03,.472),.004)
    for z in (-1,1):
        m.box(iron,(sign*.518,1.037,z*.179),(.129,1.94,.076),.008)
        m.box(framed,(sign*.512,1.027,z*.223),(.067,1.902,.03),.004)
        m.box(edge,(sign*.527,.137,z*.206),(.155,.27,.035),.006)
        if style=="deco":
            for y in (.275,.462,1.76,1.87):
                m.box(gold,(sign*.512,y,z*.211),(.137,.054,.076),.007)
            m.box(patina,(sign*.222,2.163,z*.221),(.444,.068,.036))
        for y in (.257,1.691,1.933):
            m.disk(iron,(sign*.504,y,z*.245),.022,.014,n=6)
    return m


for style in ("lime","brick","deco"):
    for sign,suffix in ((1,"pos"),(-1,"neg")):
        for reach,axis in ((1,"x"),(1.5,"z")):
            emit(jamb(style,sign,reach),style+"_jamb_"+axis+"_"+suffix)
emit(jamb("lime",1,.531),"lime_slim")


def entry(kind,sign):
    m=Assembly()
    single = sign == 0
    width = .896 if single else .448
    x = sign*.224
    m.box(iron,(x,.991,0),(width,1.923,.046))
    for z in (-1,1):
        if kind=="wood":
            for i in range(7):
                color=wood if i not in (1,4) else patina
                m.box(color,((i-3)*.127,.991,z*.028),(.123,1.907,.041),.009)
            for y in (.143,1.812):
                m.box(iron,(0,y,z*.054),(.879,.106,.048),.009)
                for x0 in (-.368,-.211,.217,.371):
                    m.disk(edge,(x0,y,z*.082),.016,.016,n=6)
            m.box(iron,(.347,.925,z*.054),(.135,.288,.037),.009)
            m.disk(gold,(.358,1.008,z*.115),.045,.106,n=12)
        else:
            m.box(tile,(x,.991,z*.028),(width-.019,1.894,.017),.007)
            for i in range(5):
                m.box(patina,(x,.243+.357*i,z*.046),(width-.06,.286,.033),.01)
                for s in (-1,1):
                    m.disk(edge,(x+s*(width/2-.071),.352+.357*i,z*.068),.018,.022,n=6)
            for dx in (-1,1):
                m.box(iron,(x+dx*(width/2-.022),.991,z*.062),(.038,1.919,.042),.004)
            for y in (.106,1.87):
                m.box(edge,(x,y,z*.058),(width-.036,.124,.045),.009)
    return m


emit(entry("wood",0),"plank_leaf")
emit(entry("iron",1),"shutter_pos")
emit(entry("iron",-1),"shutter_neg")

finish("street")
