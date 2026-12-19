"""Building services, lockers, ducts and hydraulic equipment for industrial rooms."""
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

porcelain = material("Ceramic", "cdc6ad", .07, .36)
rubber = material("Pipe gasket", "231d17", .24, .7)
leather = material("Seat leather", "634331", .04, .81)

# Suspended fluorescent housing. The mounting plane is y = 0.
m = Assembly()
m.box(iron,(0,-.038,0),(1.38,.094,.483),.034)
m.box(green,(0,-.086,0),(1.31,.086,.428),.02)
m.box(black,(0,-.124,0),(1.237,.033,.377),.011)
for d in (-1,1):
    m.disk(white,(0,-.151,.082*d),.048,1.113,.01,n=12,rotation=side)
    m.box(alloy,(.581*d,-.148,0),(.082,.102,.383),.01)
    m.box(iron,(0,-.164,.188*d),(1.28,.081,.033),.01)
for i in range(7):
    m.box(iron,((i-3)*.161,-.205,0),(.017,.018,.365),.006)
m.export("cell_strip")

# Hangers, single and paired service runs. The couplings are not floor supports.
for count in (1,2,3):
    pipe = Assembly()
    for i in range(count):
        y = 2.188-i*.264
        pipe.disk(copper if i==2 else rust,(0,y,0),.105,1.032,.009,n=16,rotation=side)
        pipe.disk(iron,(.338,y,0),.135,.103,.012,n=16,rotation=side)
        pipe.disk(alloy,(.302,y,0),.139,.015,.003,n=16,rotation=side)
    pipe.box(iron,(.345,2.338,0),(.049,.331,.05),.006)
    pipe.export("cell_line_"+str(count),(2.1*count,0,0))
column=Assembly()
column.disk(rust,(0,1.101,0),.126,2.212,.009,n=16,rotation=up)
for y in (.103,.634,1.174,1.836,2.187):
    column.disk(iron,(0,y,0),.176,.096,.01,n=16,rotation=up)
    column.disk(copper,(0,y+.061,0),.149,.042,.006,n=16,rotation=up)
column.disk(iron,(0,.054,0),.261,.107,.017,n=16,rotation=up)
column.disk(rust,(.23,2.187,0),.121,.538,.014,n=16,rotation=side)
column.export("cell_riser",(0,0,1.7))

valve=Assembly()
valve.disk(iron,(0,.067,0),.268,.132,.018,n=18,rotation=up)
valve.disk(rust,(0,1.13,0),.144,2.198,.018,n=16,rotation=up)
for y in (.377,.952,1.671,1.932,2.188):
    valve.disk(iron,(0,y,0),.181,.122,.014,n=16,rotation=up)
    valve.disk(rust,(0,y,0),.113,.963,.007,n=16,rotation=side)
    for x in (-.361,.361):
        valve.disk(iron,(x,y,0),.146,.086,.014,n=16,rotation=side)
valve.disk(iron,(0,.952,.237),.071,.507,.005,n=16)
valve.lathe(rust,(0,.952,.502),[(.265,-.018),(.294,-.042),(.337,-.017),(.337,.018),(.299,.041),(.265,.019)],n=24)
for i in range(4):
    valve.box(rust,(0,.952,.494),(.589,.039,.03),.008,(0,0,pi*i/4))
valve.disk(alloy,(0,.952,.506),.076,.102,.011,n=8)
valve.disk(iron,(0,1.521,.196),.163,.18,.021,n=20)
valve.disk(pale,(0,1.521,.292),.129,.023,.004,n=20)
valve.box(black,(.041,1.549,.308),(.124,.011,.009),.002,(0,0,.61))
valve.export("cell_manifold",(1.7,0,1.7))

m=Assembly()
m.disk(iron,(0,0,0),.842,.318,.037,n=32)
m.disk(black,(0,0,.133),.69,.138,.019,n=32)
for i in range(14):
    a=tau*i/14
    m.disk(alloy,(.747*cos(a),.747*sin(a),.176),.048,.061,.008,n=6)
for i in range(-4,5):
    m.box(green,(0,i*.133,.215),(sqrt(.672**2-(i*.133)**2)*2,.089,.127),.011,(.42,0,0))
for i in range(3):
    m.disk(copper,(0,.197*i-.23,-.008),.076,2.612,.011,n=12,rotation=side)
m.export("cell_pressure_vent",(3.6,1.2,1.7))

# Washroom modules with a ceramic rim, drain, tap, brackets, valves and pipe run.
m=Assembly()
m.box(green,(0,0,0),(.916,.892,.076),.021)
m.box(alloy,(0,0,.042),(.839,.814,.026),.014)
m.box(iron,(0,-.433,.1),(.94,.035,.169),.007)
# Recessed work light, rolled lip and ceramic holders in the mirror frame.
m.box(iron,(0,.464,.106),(.907,.097,.173),.008)
m.box(green,(0,.517,.131),(.946,.03,.221),.009)
m.disk(white,(0,.451,.205),.032,.779,.003,n=14,rotation=side)
for s in (-1,1):
    m.box(porcelain,(s*.411,.459,.179),(.053,.085,.11),.008)
    m.box(alloy,(s*.433,.03,.055),(.026,.759,.012),.003)
    m.disk(iron,(s*.426,-.411,.093),.014,.041,n=6)
m.export("cell_mirror",(0,1.603,3.2))
m=Assembly()
m.lathe(porcelain,(0,0,.308),[(.068,.562),(.234,.693),(.339,.806),(.335,.879),(.287,.88),(.167,.741),(.061,.687)],n=22,rotation=up)
m.disk(alloy,(0,.673,.315),.064,.048,.006,n=16,rotation=up)
m.disk(iron,(0,.342,.308),.051,.669,.006,n=12,rotation=up)
m.box(porcelain,(0,.791,.061),(.741,.176,.23),.037)
m.disk(alloy,(0,.964,.058),.031,.231,.006,n=12,rotation=up)
m.disk(alloy,(0,1.074,.143),.029,.238,.007,n=12)
for s in (-1,1):
    m.disk(alloy,(s*.205,.902,.075),.036,.081,.006,n=10,rotation=up)
m.export("cell_sink",(0,0,3.2))
m=Assembly()
m.box(porcelain,(0,.09,0),(.433,.18,.629),.043)
m.lathe(porcelain,(0,0,.069),[(.163,.13),(.191,.274),(.303,.421),(.316,.504),(.258,.503),(.159,.344),(.057,.264)],n=24,rotation=up)
m.lathe(iron,(0,0,.069),[(.224,.513),(.318,.507),(.322,.536),(.224,.546)],n=24,rotation=up)
m.disk(black,(0,.273,.069),.166,.044,.007,n=20,rotation=up)
m.box(porcelain,(0,.649,-.269),(.582,.537,.222),.049)
m.box(porcelain,(0,.9,-.269),(.606,.049,.276),.018)
m.box(iron,(.19,.812,-.151),(.103,.023,.045),.007)
# Couple the bowl to the tank and to the water supply. Both are part
# of a single sanitary installation in either wall orientation.
m.box(porcelain,(0,.327,-.197),(.336,.32,.276),.055)
m.box(porcelain,(0,.25,-.142),(.276,.231,.287),.049)
m.disk(alloy,(-.209,.209,-.271),.022,.384,.003,n=10,rotation=up)
m.disk(iron,(-.21,.305,-.273),.04,.09,.007,n=12,rotation=up)
m.disk(copper,(-.234,.31,-.263),.048,.042,.005,n=12,rotation=side)
for s in (-1,1):
    m.disk(iron,(s*.174,.142,-.211),.022,.116,.003,n=8,rotation=up)
    m.box(alloy,(s*.152,.643,-.412),(.065,.212,.133),.009)
m.export("cell_toilet",(1.5,0,3.2))
m=Assembly()
m.box(porcelain,(0,.051,0),(1.683,.117,1.659),.021)
m.disk(iron,(0,.114,0),.124,.018,.004,n=14,rotation=up)
m.box(green,(0,1.136,-.794),(1.69,2.259,.095),.017)
m.box(pale,(-.791,1.126,0),(.089,2.234,1.641),.018)
for i in range(7):
    for j in range(9):
        m.box(porcelain,((i-3)*.219,.233+j*.226,-.738),(.215,.221,.036),.009)
m.disk(alloy,(0,1.638,-.66),.034,1.04,.004,n=10,rotation=up)
m.disk(alloy,(0,2.129,-.512),.034,.34,.006,n=10)
m.disk(iron,(0,2.07,-.347),.086,.135,.014,n=14,rotation=(-1.12,0,0))
m.export("cell_stall",(3.5,0,3.6))
m=Assembly()
m.box(green,(0,1.094,0),(.063,2.195,1.617),.011)
for y in (.107,2.071):
    m.box(iron,(0,y,0),(.084,.079,1.647),.016)
m.export("cell_divider",(4.297,0,3.6))

# Mechanical station. The decking, pump and seated actor assembly have
# independent pivots so only the actor-driven chair can turn with its occupant.
m=Assembly()
m.disk(iron,(0,.022,0),1.855,.051,.015,n=40,rotation=up)
m.lathe(green,(0,0,0),[(1.68,.05),(1.802,.038),(1.811,.089),(1.669,.089)],n=40,rotation=up)
for i in range(32):
    a=tau*i/32
    m.box(alloy,(1.416*cos(a),.053,1.416*sin(a)),(.426,.021,.142),.011,(0,-a,0))
m.export("cell_deck",(7.5,0,3.6))
m=Assembly()
m.disk(iron,(0,.058,0),.822,.122,.017,n=20,rotation=up)
for i in range(10):
    a=tau*i/10
    for y,h,r,paint in ((.122,.179,.142,iron),(.216,.188,.125,copper),(.318,.067,.14,iron)):
        m.disk(paint,(.591*cos(a),y,.591*sin(a)),r,h,.013,n=12,rotation=up)
m.export("cell_ram",(7.5,0,3.6))
m=Assembly()
m.box(iron,(0,.38,0),(.665,.181,.628),.043)
m.box(leather,(0,.485,0),(.607,.085,.546),.034)
m.box(green,(0,.972,.281),(.674,1.063,.154),.053)
m.box(leather,(0,1.117,.214),(.621,.717,.125),.042)
for s in (-1,1):
    m.box(iron,(s*.453,.574,-.087),(.174,.39,.811),.021)
    m.box(green,(s*.452,.783,-.067),(.199,.136,.866),.035)
    m.box(iron,(s*.456,.937,-.471),(.273,.314,.196),.042)
    m.box(aqua,(s*.456,.961,-.372),(.226,.191,.028),.012)
    m.box(green,(s*.412,.849,.265),(.224,.973,.237),.016)
    for i in range(6):
        m.box(amber if i%3==0 else black,(s*.423,.853,-.238+i*.075),(.061,.034,.048),.004)
for i in range(13):
    a=(i+1)*tau/14
    m.box(green,(.719*sin(a),.486,-.719*cos(a)),(.344,.373,.179),.023,(0,-a,0))
    m.box(alloy,(.719*sin(a),.682,-.719*cos(a)),(.349,.038,.202),.012,(0,-a,0))
m.export("cell_operator",(7.5,0,3.6))

# Freestanding gate pedestal keyed to the control's own FRM pivot.
control = Assembly()
control.box(iron,(0,.091,0),(.666,.182,.619),.031)
control.box(green,(0,.581,.032),(.451,1.104,.461),.041)
control.box(enamel,(0,1.052,0),(.691,.421,.626),.065)
control.box(iron,(0,1.236,.074),(.572,.137,.496),.024,(.34,0,0))
control.box(aqua,(0,1.304,.013),(.414,.036,.208),.017,(.34,0,0))
for i in range(5):
    control.box(amber if i==3 else black,((i-2)*.095,1.237,.227),(.066,.029,.072),.009,(.34,0,0))
for i in range(5):
    control.box(black,(0,.233+i*.064,.265),(.359,.031,.055),.008)
control.export("cell_pedestal",(0,0,5))

m=Assembly()
m.box(iron,(0,.068,0),(.445,.137,.462),.021)
m.box(green,(0,.657,0),(.137,1.257,.156),.019)
m.box(enamel,(0,1.54,0),(.931,.702,.459),.071)
m.box(iron,(0,1.569,.214),(.811,.581,.138),.031)
m.box(aqua,(0,1.569,.271),(.742,.512,.057),.019)
for i in range(4):
    m.box(iron,((i-1.5)*.193,1.229,.239),(.074,.036,.072),.003)
m.export("cell_stand",(1.1,0,5))
finish("services")
