"""Original double-skin steel construction. One meter wall modules, Y up."""
from math import atan2, cos, sin, pi, tau, sqrt, hypot
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from architecture import Assembly, finish, material

bone = material("Oiled nickel", "847e71", .72, .43)
shell = material("Phosphated plate", "4c535a", .63, .59)
black = material("Joint packing", "292525", .23, .77)
oxide = material("Ferric louver", "704f40", .43, .68)
lead = material("Midnight blue", "364c69", .51, .51)
bronze = material("Brushed copper", "ae744b", .71, .4)
brass = material("Chromate", "d1a447", .39, .64)
signal = material("Cathode phosphor", "9cfa96", .06, .24)
pilot = material("Milk glass", "ffdfad", .1, .27)
side = (0, pi/2, 0)


def jamb(m, kind):
    post = kind in ("cap", "column")
    width = .55 if post else 1.01
    deep = .44 if post else .315
    m.box(black, (0, 1.24, 0), (width, 2.52, deep), .01)
    for y, h, d in ((.095,.22,.14),(.24,.073,.073),(2.38,.25,.12),(2.193,.115,.06)):
        m.box(shell, (0,y,0), (width+.007, h, deep+d), .008)
    if post:
        for x in (-1,1):
            m.box(bone,(x*.212,1.23,0),(.071,2.17,.517),.013)
        for z in (-1,1):
            m.box(lead,(0,1.23,z*.231),(.37,2.01,.067),.018)
            for y in (.39,1.23,2.033):
                m.box(oxide,(0,y,z*.262),(.41,.061,.055),.004)
                for x in (-.13,.13):
                    m.disk(bone,(x,y,z*.301),.023,.029,n=6)
        return
    # The corrugation is a single folded plate on either side. Give the
    # recesses enough depth to catch the lamp-light under each fold.
    for sign in (-1,1):
        if kind in ("pipes","duct"):
            for i in range(4):
                y = .46+.47*i
                for x, r, h, surface in [(0,.146,.986,shell),(-.44,.168,.095,oxide),(.44,.168,.095,oxide)]:
                    m.disk(surface,(x,y,.187*sign),r,h,n=12,rotation=side)
                if kind == "duct":
                    m.disk(lead,(sign*.492,y,.187*sign),.135,.025,n=12,rotation=side)
            continue
        profile = [(-.148*sign,.235)]
        for i in range(14):
            y = .244 + .139*i
            profile.extend([(-.179*sign,y),(-.215*sign,y+.038),(-.22*sign,y+.103),
                            (-.185*sign,y+.122)])
        profile.append((-.148*sign,2.219))
        m.prism(oxide if kind == "patina" else shell,(0,0,0),profile,.998,rotation=side)
        if kind in ("manifold","inverted","intake"):
            for band in range(3):
                y = .505 + .627*band
                delta = .166 if kind == "manifold" else -.166
                if kind == "intake" or band%2==1:
                    delta *= -1
                for edge in (-.062,.062):
                    points = [(-.504,y+edge),(-.19,y+edge),(.02,y+delta+edge),(.504,y+delta+edge)]
                    for (u,v),(x,t) in zip(points,points[1:]):
                        m.box(bronze if edge>0 else oxide,((u+x)*.5,(v+t)*.5,sign*.237),
                              (hypot(x-u,t-v)+.026,.059,.068),.008,(0,0,atan2(t-v,x-u)))
                x = -.313 if band%2 == 0 else .302
                m.box(bone,(x,y if x<0 else y+delta,sign*.259),(.059,.253,.035),.009)
        if kind in ("keys","switch","trim","vent","pilot"):
            m.box(black,(0,1.216,sign*.225),(.468,2.089,.076),.026)
            m.box(lead,(0,1.207,sign*.257),(.367,1.893,.071),.016)
            if kind in ("keys","vent"):
                for i in range(5):
                    m.box(shell,(0,.73+i*.286,sign*.289),(.259,.17,.059),.009)
                    m.box(black,(0,.73+i*.286,sign*.316),(.21,.09,.036),.006)
            if kind in ("switch","pilot"):
                for y in ((.841,1.388,1.935) if kind == "switch" else (1.935,)):
                    m.disk(bone,(0,y,sign*.289),.125,.073,n=10)
                    m.disk(black,(0,y,sign*.326),.102,.042,n=12)
                    m.disk(pilot,(0,y,sign*.354),.058,.021,n=16)
            if kind != "pilot":
                m.disk(bone,(0,.412,sign*.304),.154,.079,n=12)
                m.disk(signal,(0,.412,sign*.353),.081,.034,n=12)
        if kind == "tie":
            m.box(bone,(0,1.236,sign*.227),(.143,1.995,.057),.005)
        for x in (-.45,.45):
            m.disk(bone,(x,.117,sign*.233),.025,.034,n=6)
            m.disk(bone,(x,2.338,sign*.222),.025,.034,n=6)


for i,kind in enumerate(("panel","patina","keys","switch","trim","vent","pilot","cap",
                         "manifold","inverted","intake","tie","pipes","duct")):
    mesh=Assembly()
    jamb(mesh,kind)
    mesh.export("cell_steel_"+kind,((i%7)*1.34,0,i//7*1.55))

axis = (0, 1.096, 0)
radius = 1.052


def turn(r, a):
    return (r*cos(a), r*sin(a))


def arc(r, lo, hi, n):
    return [turn(r, lo+(hi-lo)*i/n) for i in range(n+1)]


def bezel(m, surface, r, w, start, end, depth, z, samples=24):
    outline = arc(r,start,end,samples)+arc(r-w,end,start,samples)
    m.prism(surface,(0,axis[1],z),outline,depth,.003)


def sector(slot):
    # Two side plates and a drop leaf. Shared curved radial edges avoid a
    # central pinhole. Recess every rib within the two sides of the casing.
    start = -pi/6+tau/3*slot
    end = start + tau/3
    mid = (start+end)/2
    def seam(angle):
        return [turn(radius*i/13,angle+.225*sin(i*pi/13)) for i in range(13)]
    board = seam(start)+arc(radius,start,end,24)+seam(end)[:0:-1]
    mesh = Assembly()
    mesh.prism(oxide,axis,board,.174)
    inset = [turn(r,a) for r,a in [(.113,start+.28),(.44,start+.34),(.79,start+.235)]]
    inset += arc(.976,start+.089,end-.042,19)
    inset += [turn(.83,end+.047),turn(.49,end+.104),turn(.12,end-.24)]
    for sign in (-1,1):
        mesh.prism(shell,(0,axis[1],sign*.094),inset,.036,.004)
        for i in range(5):
            r = .369+.123*i
            bezel(mesh,black,r,.058,start+.424,end-.05,.018,sign*.114,12)
        for a in (start+.31,mid,end-.17):
            x,y = turn(.917,a)
            mesh.disk(bone,(x,axis[1]+y,sign*.115),.028,.022,n=8)
    return mesh


for i, name in enumerate(("right","left","bottom")):
    sector(i).export("cell_steel_petal_"+name,(-3,0,3.1))


def casing(sign, span):
    m = Assembly()
    # Each source half reaches the centre of the opening in local space.
    # The retracting blade is sandwiched between two 12 cm thick skins.
    r = 1.032
    profile = [(0,-.012),(span+.008,-.012),(span+.008,2.507),(0,2.507)]
    profile += [(x,y+axis[1]) for x,y in arc(r,pi/2,-pi/2,36)]
    for side_z in (-1,1):
        m.prism(shell,(0,0,side_z*.202),[(x*sign,y) for x,y in profile],.126,.004)
        # Concentric thrust rings, retaining bolts and a recessed light band.
        a = 0 if sign>0 else pi
        for surface,outer,gauge,z,t in ((oxide,1.238,.181,.272,.07),(black,1.14,.093,.31,.04),
                                          (bone,1.088,.055,.342,.05),(bronze,1.184,.021,.317,.03)):
            bezel(m,surface,outer,gauge,a-pi/2,a+pi/2,t,side_z*z,36)
        for i in range(-5,6):
            angle = a+i*pi/14
            x,y = turn(1.128,angle)
            m.disk(pilot if i in (-4,0,4) else bone,(x,axis[1]+y,side_z*.344),.027,.043,n=8)
        for i in range(13):
            y = .195+i*.159
            left = sqrt(max(0.,1.29**2-(y-axis[1])**2))
            m.box(oxide if i%4==0 else shell,(sign*(span+left)*.5,y,side_z*.261),
                  (span-left-.011,.108,.081),.009)
        m.box(bone,(sign*span*.5,2.353,side_z*.264),(span,.038,.056),.004)
    m.box(shell,(sign*span*.5,2.445,0),(span+.015,.115,.611),.01)
    return m


for i, (name,sign,span) in enumerate((("port",1,2.3094),("starboard",-1,2.3094),
                                     ("long_port",1,2.51),("long_starboard",-1,2.51))):
    casing(sign,span).export("cell_steel_"+name,(0,0,3.1+1.22*(i//2)))


def lintel(sign, span):
    m=Assembly()
    edge = .979
    for z in (-1,1):
        m.box(shell,(sign*(span+edge)*.5,1.256,z*.203),(span-edge+.014,2.538,.121),.01)
        for i in range(14):
            m.box(oxide if i in (3,9) else shell,(sign*(span+edge+.04)*.5,.207+.146*i,z*.282),
                  (span-edge-.04,.123,.061),.011)
        m.box(black,(sign*edge,1.045,z*.266),(.241,2.127,.149),.021)
        m.box(bone,(sign*(edge-.062),1.038,z*.34),(.071,2.11,.075),.006)
        for y in (.123,1.983):
            m.box(black,(sign*(edge+.072),y,.383*z),(.29,.168,.219),.019)
            m.disk(pilot,(sign*(edge+.072),y,.489*z),.042,.048,n=10)
        m.box(black,(sign*.501,2.13,.205*z),(1.021,.192,.213),.008)
        for i in range(6):
            m.box(brass,(sign*(.09+.151*i),2.137,.313*z),(.075,.153,.01),0,(0,0,-.431))
    m.box(shell,(sign*span*.5,2.341,0),(span+.015,.333,.479),.013)
    m.box(black,(sign*.495,.009,0),(1.017,.027,.546))
    return m


def panel(sign):
    m=Assembly()
    m.box(lead,(sign*.506,1.033,0),(1.012,2.061,.173),.005)
    for z in (-1,1):
        m.box(black,(sign*.038,1.02,z*.091),(.07,2.02,.038))
        m.box(bone,(sign*.522,.317,z*.095),(.943,.018,.021))
        half = arc(.573,-pi/2,pi/2,18)
        m.prism(shell,(0,1.346,z*.087),[(x*sign,y) for x,y in half],.052)
        for i in range(-3,4):
            x,y = turn(.494,i*pi/8)
            m.disk(bone,(sign*x,1.346+y,z*.115),.023,.025,n=8)
        m.disk(black,(sign*.218,1.335,z*.116),.113,.048,n=12)
        m.disk(lead,(sign*.218,1.335,z*.139),.087,.022,n=12)
    return m


for name,sign in (("right",1),("left",-1)):
    lintel(sign,2.3094).export("cell_steel_entry_"+name,(0,0,5.83))
    panel(sign).export("cell_steel_car_"+name,(0,0,5.83))

    lintel(sign,2).export("cell_steel_end_"+name,(6.3,0,5.83))

riser = Assembly()
vertical=(-pi/2,0,0)
riser.disk(shell,(0,1.248,0),.388,2.541,n=16,rotation=vertical)
for i in range(8):
    angle = i*pi/4
    x,z = turn(.346,angle)
    riser.disk(oxide if i%2==0 else lead,(x,1.213,z),.076,2.508,n=10,rotation=vertical)
for y,h,r,metal in ((.127,.296,.474,black),(.294,.057,.472,bronze),(1.348,.12,.444,black),
                    (2.2,.154,.455,bone),(2.399,.227,.484,shell)):
    riser.disk(metal,(0,y,0),r,h,.007,n=16,rotation=vertical)
riser.export("cell_steel_riser",(6.3,0,2.9))

finish("steel")
