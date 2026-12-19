"""Industrial panels and mechanisms in meter units, including service jambs."""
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

# Nominally a meter of panel, scaled to each FRM's horizontal coverage.
def panel(kind):
    s = Assembly()
    if kind == "window":
        for y,h in ((.416,.848),(2.254,.493)):
            s.box(iron,(0,y,0),(1.006,h,.28),.008)
            for sign in (-1,1):
                s.box(green if y<1 else enamel,(0,y,.16*sign),(.988,h-.018,.06),.016)
        for y in (.85,2.003):
            s.box(alloy,(0,y,0),(1.004,.07,.46),.011)
        for sign in (-1,1):
            s.box(black,(sign*.481,1.43,0),(.037,1.15,.156),.005)
    else:
        s.box(iron,(0,1.242,0),(1.006,2.515,.265),.009)
        for sign in (-1,1):
            s.box(green,(0,.471,.138*sign),(.988,.878,.072),.024)
            s.box(enamel,(0,1.614,.137*sign),(.988,1.353,.07),.024)
            s.box(black,(0,.927,.176*sign),(.999,.068,.032),.006)
            s.box(alloy,(0,.94,.19*sign),(.998,.014,.009))
            if kind == "vent":
                s.box(iron,(0,1.94,.17*sign),(.777,.358,.048),.02)
                for j in range(6):
                    s.box(green,(0,1.805+.053*j,.205*sign),(.693,.033,.064),.005,(-.29*sign,0,0))
            if kind == "brace":
                for dir in (-1,1):
                    s.box(green,(0,1.577,.173*sign),(.064,1.437,.055),.011,(0,0,dir*.613))
                s.disk(iron,(0,1.577,.196*sign),.168,.071,.009,n=12)
                s.disk(alloy,(0,1.577,.237*sign),.112,.03,.008,n=8)
            if kind in ("rib","join"):
                s.box(iron,(0,1.283,.209*sign),(.252,2.424,.12),.016)
                s.box(enamel,(0,1.353,.258*sign),(.19,1.707,.093),.028)
                s.box(green,(0,.331,.237*sign),(.221,.423,.152),.019)
                for y in (.329,2.204):
                    s.disk(alloy,(0,y,.318*sign),.032,.025,.003,n=6)
            for x in (-.411,.411):
                for y in (.8,2.166):
                    s.disk(iron,(x,y,.176*sign),.022,.018,n=6)
    for y,h,d,paint in ((.087,.174,.416,iron),(.205,.052,.387,green),(2.335,.155,.431,green),
                          (2.445,.125,.603,iron),(2.288,.036,.445,alloy)):
        s.box(paint,(0,y,0),(1.003,h,d),.009)
    return s

for i,kind in enumerate(("plain","rib","vent","brace","window","join")):
    panel(kind).export("cell_"+kind,(i*1.55,0,0))

# One upright per source turn, with locally oriented sleeves for the branches.
post = Assembly()
post.box(green,(0,1.244,0),(.471,2.519,.471),.036)
for y,h,w,coat in ((.152,.309,.599,iron),(.329,.045,.54,alloy),(1.05,.064,.489,iron),
                   (2.249,.079,.509,enamel),(2.431,.173,.625,iron)):
    post.box(coat,(0,y,0),(w,h,w),.014)
post.export("cell_post",(9.38,0,0))
window = Assembly()
window.box(glass,(0,1.425,0),(.979,1.116,.041),.009)
window.export("cell_glass",(6.2,0,0))

# A sliding hatch, its two jambs and a separate status lintel.
for sign in (-1,1):
    jamb = Assembly()
    jamb.box(green,(0,1.24,0),(1.009,2.518,.317),.017)
    jamb.box(iron,(sign*.421,1.255,0),(.188,2.51,.513),.023)
    for face in (-1,1):
        jamb.box(enamel,(-sign*.06,1.342,.161*face),(.723,2.012,.088),.018)
        jamb.box(alloy,(sign*.381,1.353,.259*face),(.041,1.682,.021),.007)
        jamb.box(iron,(-sign*.03,.178,.164*face),(1.,.366,.211),.019)
        if sign == -1:
            jamb.box(iron,(0,1.292,.243*face),(.428,.514,.126),.04)
            jamb.box(aqua,(0,1.415,.314*face),(.322,.123,.018),.009)
            for j in range(4):
                for k in range(3):
                    jamb.box(line if j==3 else alloy,((j-1.5)*.088,1.155+k*.068,.314*face),(.057,.039,.021),.008)
    jamb.export("cell_right" if sign<0 else "cell_left",(sign*1.378,0,3))
head = Assembly()
head.box(green,(0,2.235,0),(1.025,.545,.39),.015)
head.box(iron,(0,1.968,0),(1.021,.156,.512),.022)
head.box(iron,(0,.018,0),(1.021,.047,.337),.007)
for face in (-1,1):
    head.box(iron,(0,2.218,.236*face),(.393,.259,.094),.029)
    for i in range(3):
        head.box(red if i==1 else amber,((i-1)*.109,2.216,.281*face),(.083,.112,.053),.018)
    head.box(black,(0,2.429,.193*face),(1.018,.026,.045))
head.export("cell_header",(0,0,3))
door = Assembly()
door.box(iron,(0,.959,0),(1.008,1.938,.11),.018)
for face in (-1,1):
    door.box(enamel,(0,1.02,.062*face),(.94,1.648,.082),.046)
    door.box(green,(0,.42,.09*face),(.944,.524,.05),.025)
    door.box(iron,(0,1.438,.092*face),(.624,.27,.072),.041)
    door.box(glass,(0,1.438,.13*face),(.553,.203,.022),.032)
    for x in (-.39,.39):
        for y in (.233,1.738):
            door.disk(alloy,(x,y,.117*face),.021,.021,n=8)
    for y in (.109,.21):
        door.box(line,(0,y,.12*face),(.937,.032,.024),.005)
door.export("cell_leaf",(0,0,3))

# Gear-guided interlocks and independent leaves for the wider pressure seal.
frame = Assembly()
frame.box(green,(0,2.204,0),(4.663,.631,.491),.031)
frame.box(iron,(0,.012,0),(4.663,.057,.76),.01)
for i in range(-12,13):
    frame.box(line if i%2 else black,(i*.174,.041,0),(.162,.012,.513),.003)
for direction in (-1,1):
    frame.box(green,(1.67*direction,.934,0),(1.353,1.89,.469),.021)
    frame.box(iron,(1.063*direction,1.01,0),(.173,1.946,.684),.037)
    for sign in (-1,1):
        z=sign*.258
        frame.box(enamel,(1.746*direction,1.182,z),(1.136,1.858,.142),.033)
        frame.box(iron,(1.741*direction,.225,z),(1.193,.454,.271),.032)
        for x in (1.325,2.157):
            frame.disk(rust,(x*direction,1.261,z+sign*.106),.071,1.652,.008,n=12,rotation=up)
            for y in (.529,1.839):
                frame.disk(iron,(x*direction,y,z+sign*.106),.092,.093,.009,n=12,rotation=up)
        frame.box(green,(1.741*direction,1.18,z+sign*.08),(.595,1.291,.082),.04)
        for j in range(6):
            frame.box(iron,(1.74*direction,1.402+j*.061,z+sign*.126),(.461,.026,.072),.005)
        frame.box(alloy,(1.74*direction,.836,z+sign*.124),(.483,.151,.012),.006)
    leaf = Assembly()
    leaf.box(iron,(direction*.576,.986,0),(.881,1.948,.209),.01)
    for j in range(4):
        leaf.box(iron,(direction*.024,.143+.472*j+(.234 if direction>0 else 0),0),(.315,.227,.215),.008)
    for sign in (-1,1):
        z=sign*.103
        leaf.box(enamel,(direction*.585,1.063,z),(.853,1.657,.081),.04)
        leaf.box(iron,(direction*.671,1.144,z+sign*.042),(.511,1.162,.038),.031)
        for j in range(8):
            leaf.box(green,(direction*.668,.683+j*.133,z+sign*.071),(.457,.114,.057),.012)
    leaf.export("cell_lock_" + ("a" if direction>0 else "b"),(5,0,3))
    frame.box(iron,(0,2.089,.283*direction),(2.124,.366,.191),.025)
    frame.box(alloy,(0,2.402,.284*direction),(4.571,.057,.078),.009)
    frame.box(black,(0,2.158,.388*direction),(.951,.236,.127),.028)
    for j in range(-2,3):
        frame.box(red if j==0 else amber,(j*.176,2.172,.439*direction),(.136,.118,.066),.015)
    frame.box(iron,(1.625,1.12,.392*direction),(.387,.66,.136),.012)
    frame.box(aqua,(1.625,1.269,.466*direction),(.318,.256,.023),.014)
    for j in range(4):
        for k in range(3):
            frame.box(alloy,(1.512+.078*j,.906+k*.067,.471*direction),(.052,.04,.033),.006)
frame.export("cell_lock_frame",(5,0,3))

# The car floor, car back, lift arch and moving doors have separate MAP rows.
for sign in (-1,1):
    jamb = Assembly()
    jamb.box(green,(1.602*sign,1.238,0),(1.462,2.499,.412),.029)
    jamb.box(iron,(sign*.921,1.1,0),(.193,2.269,.494),.018)
    jamb.box(iron,(.457*sign,2.299,0),(.924,.398,.506),.019)
    for i in range(6):
        jamb.box(enamel,(1.652*sign,.236+i*.392,.207),(1.286,.361,.066),.029)
    jamb.box(black,(1.248*sign,1.188,.247),(.167,.508,.046),.022)
    for i in (-1,0,1):
        jamb.disk(amber,(1.248*sign,1.185+i*.14,.273),.047,.039,.009,n=12)
    jamb.export("cell_lift_" + ("a" if sign==1 else "b"),(0,0,6))
    leaf = Assembly()
    leaf.box(iron,(.425*sign,1.038,0),(.863,2.11,.133),.019)
    leaf.box(alloy,(.429*sign,1.061,.071),(.773,1.991,.039),.016)
    leaf.box(green,(.429*sign,1.108,.086),(.689,1.748,.023),.013)
    leaf.export("cell_slider_" + ("a" if sign==1 else "b"),(0,0,6))
car=Assembly()
car.box(iron,(0,1.239,-2.591),(3.525,2.501,.182),.032)
for sign in (-1,1):
    car.box(green,(1.698*sign,1.239,-1.343),(.168,2.492,2.654),.027)
    for i in range(5):
        car.box(enamel,(sign*1.609,1.191,-.355-i*.483),(.085,2.157,.467),.016)
    car.box(alloy,(1.477*sign,1.043,-1.312),(.076,.079,2.421),.019)
    car.box(enamel,(sign*.788,1.226,-2.49),(1.546,2.217,.086),.028)
    car.box(white,(sign*.79,2.163,-2.415),(.996,.059,.069),.015)
car.export("cell_lift_car",(0,0,6))
grate=Assembly()
grate.box(black,(0,.011,-1.32),(3.362,.034,2.613))
for i in range(24):
    grate.box(iron,(i*.14-1.61,.042,-1.306),(.114,.039,2.586),.008)
grate.export("cell_lift_floor",(0,0,6))

finish("industrial")
