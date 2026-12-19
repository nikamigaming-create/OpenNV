"""First-party worn masonry, entrance fittings, sconces and stone furniture."""

from math import cos, sin, pi, tau
from pathlib import Path
import random
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from architecture import Assembly, finish, material

stone = material("Riven stone", "94725e")
cap = material("Coping", "9b7861")
basalt = material("Basalt", "373236")
silt = material("Mortar", "44362e")
tile = material("Worn paving", "84685a")
brass = material("Cast bronze", "ab783d", .56,.56)
metal = material("Hammered iron", "575864", .48,.44)
steel = material("Steel trim", "969696", .58,.52)
oxide = material("Oxidized copper", "886449", .38,.68)
black = material("Patina", "302b27", .32, .61)
amber = material("Amber glass", "ff922d", .08, .36)
up = (-pi/2,0,0)
height = 2.92


def hewn(model,finish,rng,origin,size,chipped=False):
    # Two chisel cuts per corner, an uneven outer lip and a slightly recessed
    # bevel. Keep the bed joints closed against the interior mortar course.
    x,y,z=(v*.5 for v in size)
    edge=min(.028,x*.19,y*.15)
    points=[]
    rings=[]
    for dx,dy in ((-1,-1),(1,-1),(1,1),(-1,1)):
        cut=rng.uniform(.015,.062)
        if chipped and rng.random()<.48:cut+=rng.uniform(.025,.115)
        a=min(x*.44,cut)
        b=min(y*.55,cut*rng.uniform(.42,1.4))
        corner=[(dx*(x-a),dy*y),(dx*x,dy*(y-b))]
        if dx*dy>0:corner.reverse()
        rings.extend(corner)
    for level in range(4):
        face=level in (0,3)
        for u,v in rings:
            inset=edge*rng.uniform(.57,1.45) if face else 0.
            tip=(z+rng.uniform(-.009,.009)) if face else z-edge*1.3
            points.append((u*(1-inset/x),v*(1-inset/y),tip if level>1 else -tip))
    faces=[list(range(7,-1,-1)),list(range(24,32))]
    for j in range(3):
        for i in range(8):
            a,b=j*8+i,j*8+(i+1)%8
            faces.append((a,b,b+8,a+8))
    model.parts(finish,points,faces,origin,(0,0,0),0.)


def block(label, depth, col, carved, offset, seed, pattern='0', damaged=False):
    wall=Assembly()
    rng=random.Random(seed)
    wall.box(silt,(0,height*.5,0),(.986,height-.028,depth-.123))
    # Unequal courses, interrupted vertical joints and mixed limestone.
    # Each bond retains the overall width, height and hex pivot.
    courses=[int(n) for n in pattern] if pattern!='0' else [1]*5
    weights=[1.+rng.uniform(-.046,.046) for _ in courses]
    if len(weights)==7:weights[1]=weights[5]=.54
    y=0.
    for i,pieces in enumerate(courses):
        h=height*weights[i]/sum(weights)
        x=-.5
        widths=[1.+rng.uniform(-.24,.24) for j in range(pieces)]
        for j in range(pieces):
            w=widths[j]/sum(widths)
            d=depth+rng.uniform(-.043,.045)
            if col and i in (0,len(courses)-1):
                d+=.052
            mat=cap if rng.random()<.33 else stone
            hewn(wall,mat,rng,(x+w*.5,y+h*.5,0),(w-.006,h-.011,d),damaged)
            x+=w
        y+=h
    if col:
        wall.box(silt,(0,.05,0),(1.054,.095,depth+.083),.014)
        wall.box(cap,(0,height-.055,0),(1.092,.112,depth+.112),.023)
    if carved:
        for sign in (1,-1):
            for y in (1.46,2.41):
                z = sign * (depth*.5+.026)
                wall.box(basalt,(0,y,z),(.865,.178,.088),.019)
                for i in (-1,0,1):
                    wall.box(cap,(i*.25,y,z+sign*.036),(.102,.102,.05),.009,(0,0,pi/4))
    wall.export(label,offset)


block("masonry_course",.46,False,False,(0,0,0),31,'121211')
block("masonry_pier",1.,True,False,(2,0,0),11)
block("masonry_carved",.46,False,True,(4,0,0),46,'121211')
block("masonry_coursed",.46,False,False,(6,0,0),230,'1121112')
block("masonry_bond",.46,False,False,(8,0,0),76,'211212')
block("masonry_head",.46,False,False,(10,0,0),264,'111111')
block("masonry_long",.46,False,False,(12,0,0),144,'11111')
block("masonry_corner",1.,True,False,(14,0,0),167,'111211')
block("masonry_chip",.46,False,False,(16,0,0),204,'121211',True)
block("masonry_spall",.46,False,False,(18,0,0),89,'2121121',True)
block("masonry_worn",.46,False,False,(20,0,0),113,'11111',True)
block("masonry_flake",1.,True,False,(22,0,0),53,'11111',True)
block("masonry_eroded",1.,True,False,(24,0,0),50,'111111',True)


# One floor square spans sqrt(3) by 2 m in the projected map. The roof is a
# bonded shell with a deep mortar backing. The runtime raises the courses
# according to their distance from structural supports.
def corbel(n):
    size=3**.5
    roof=Assembly()
    rng=random.Random(37+n)
    roof.box(silt,(0,.263,0),(size+.006,.445,2.006))
    start=-1.
    for j in range(3):
        h=(.588,.754,.658)[j]
        count=(2 if j==1 else 1) if n==1 else (1 if j==0 else 2)
        for k in range(count):
            center=(-size*.5+(k+.5)*size/count,.112+rng.uniform(-.022,.017),start+h*.5)
            # The quarried faces point downwards, with hairline joints.
            hewn(roof,stone if j!=1 else cap,rng,center,(size/count-.018,.249,h-.019),True)
        start+=h
    roof.export("masonry_soffit_"+str(n),(2.25*n,3.25,0))

corbel(1)
corbel(2)

# Each open arch is formed by two independent source half spans. Both
# backs are modeled, with a recessed ceiling and clasped ring voussoirs.
arch = Assembly()
for i in range(9):
    a = i*pi/18
    b = (i+1)*pi/18
    x0,y0 = 1.91*cos(a), 2.44*sin(a)
    x1,y1 = 1.91*cos(b), 2.44*sin(b)
    arch.prism(stone,(0,0,0),[(x0,y0),(x0,height),(x1,height),(x1,y1)],.573,.014)
    arch.prism(metal,(0,0,0),[(1.765*cos(a),2.29*sin(a)),(1.964*cos(a),2.5*sin(a)),
                (1.964*cos(b),2.5*sin(b)),(1.765*cos(b),2.29*sin(b))],.672,.009)
    for side in (-1,1):
        z = .348*side
        arch.disk(brass,(1.857*cos((a+b)/2),2.387*sin((a+b)/2),z),.04,.042,.004,n=8)
        arch.prism(steel,(0,0,z),[(1.766*cos(a),2.29*sin(a)),(1.796*cos(a),2.32*sin(a)),
                   (1.796*cos(b),2.32*sin(b)),(1.766*cos(b),2.29*sin(b))],.021,.003)
for i in range(6):
    arch.box(cap if i in (0,5) else stone,(2.31,height*(i+.5)/6,0),(.808,height/6-.005,.61),.028)
arch.box(cap,(1.36,2.804,0),(2.72,.133,.66),.018)
arch.export("masonry_arch_half",(0,0,-3))

# Three separately driven curved leaves. Tops and sides retract into the
# arch so even a partly opened door can be viewed obliquely.
for sign in (-1,0,1):
    leaf = Assembly()
    if sign == 0:
        ring = [(1.765*cos((6+i)*pi/18),2.29*sin((6+i)*pi/18)) for i in range(7)]
        points = [(0,1.092),(1.248,1.615),(1.135,1.778)] + ring + [(-1.135,1.778),(-1.248,1.615)]
        leaf.prism(metal,(0,0,0),points,.149,.014)
        for side in (-1,1):
            leaf.disk(black,(0,1.63,.083*side),.331,.052,.011)
            leaf.disk(steel,(0,1.63,.114*side),.275,.052,.01,n=12)
            leaf.disk(brass,(0,1.63,.163*side),.142,.075,.009,n=8)
        name = "lintel"
    else:
        points = [(0,0),(1.779*sign,0)] + [(1.779*cos(i*pi/18)*sign,2.298*sin(i*pi/18)) for i in range(1,5)]
        points += [(1.247*sign,1.61),(0,1.086)]
        leaf.prism(metal,(0,0,0),points,.155,.01)
        for side in (-1,1):
            z = side*.09
            leaf.box(steel,(.041*sign,.55,z),(.094,1.1,.078),.008)
            leaf.box(steel,(.61*sign,1.337,z),(1.36,.095,.083),.012,(0,0,sign*.398))
            for i in range(6):
                leaf.disk(brass,((.139+.182*i)*sign,1.145+.077*i,z+side*.051),.023,.023,.003,n=6)
        name = "west" if sign < 0 else "east"
    leaf.export("iris_"+name,(0,0,-5))
runner = Assembly()
runner.box(black,(0,.031,0),(3.66,.055,.336),.018)
for sign in (-1,1):
    runner.box(steel,(0,.057,.132*sign),(3.69,.041,.041),.005)
runner.export("iris_guide",(0,0,-5))

light = Assembly()
light.box(black,(0,-.22,.01),(.178,.537,.066),.01)
light.box(oxide,(0,-.227,.165),(.072,.083,.305),.013)
light.disk(brass,(0,-.105,.298),.091,.336,.016,n=12,rotation=up)
light.lathe(metal,(0,0,.298),[(.057,-.138),(.094,-.145),(.156,-.055),(.184,.073),(.156,.091),(.122,.042)],
            rotation=up,n=12)
light.disk(amber,(0,.092,.298),.126,.049,.011,n=18,rotation=up)
light.export("wall_sconce",(3,2,-3))

bench = Assembly()
bench.box(stone,(0,.547,0),(1.98,.17,.641),.037)
bench.box(basalt,(0,.446,0),(1.746,.077,.503),.016)
for x in (-.772,.772):
    bench.box(cap,(x,.243,0),(.241,.487,.504),.028)
    bench.box(stone,(x,.052,0),(.308,.104,.59),.019)
bench.export("stone_bench",(4,0,-3))
dish = Assembly()
dish.disk(basalt,(0,.045,0),.332,.09,.016,n=12,rotation=up)
dish.disk(oxide,(0,.82,0),.063,1.54,.01,n=12,rotation=up)
dish.lathe(oxide,(0,1.46,0),[(.046,-.11),(.155,-.085),(.286,.039),(.333,.246),(.31,.271),(.228,.098),(.082,.005)],
           rotation=up,n=16)
for y,r in ((.24,.109),(1.41,.127),(1.68,.334)):
    dish.disk(brass,(0,y,0),r,.049,.006,n=16,rotation=up)
dish.export("offering_stand",(5.9,0,-3))
recess = Assembly()
recess.lathe(oxide,(0,0,0),[(.308,-.065),(.412,-.052),(.423,.068),(.339,.079)],n=24)
recess.disk(basalt,(0,0,-.033),.343,.047,.007,n=24)
recess.export("inset",(6.9,1,-3))
basin = Assembly()
basin.lathe(oxide,(0,0,0),[(1.35,-.05),(1.59,-.083),(1.64,.057),(1.5,.133),(1.34,.104)],n=48,rotation=up)
basin.disk(basalt,(0,.019,0),1.363,.036,.006,n=48,rotation=up)
basin.export("basin",(7.9,0,0))

for short in (True,False):
    vessel = Assembly()
    fill = .405 if short else .816
    radius = .286
    body = [(.064,0),(.19,0),(.273,.13),(.304,.38),(.268,.74),(.224,.91),(.226,1.0),
            (.183,1.0),(.192,.89),(.246,.72),(.267,.41),(.235,.2),(.154,.09),(.064,.08)]
    vessel.lathe(metal if short else oxide,(0,0,0),[(r,h*fill) for r,h in body],n=28,rotation=up)
    vessel.disk(black,(0,.037,0),.146,.059,.013,n=28,rotation=up)
    for h,r in ((.40,.308),(.49,.301),(.97,.228)):
        vessel.lathe(brass if h>.45 else black,(0,h*fill,0),
                     [(r-.026,-.012),(r+.006,-.014),(r+.006,.013),(r-.026,.015)],n=28,rotation=up)
    vessel.export("pot" if short else "urn",(8 if short else 9,0,3))

wood = material("Weathered wood","885b38",0,.8)
trunk = Assembly()
lid = Assembly()
trunk.box(black,(0,.248,0),(1.16,.383,.57),.019)
for side in (-1,1):
    for i in range(3):
        trunk.box(wood,(0,.167+i*.104,side*.293),(1.143,.099,.084),.012)
    trunk.box(wood,(.579*side,.282,0),(.072,.33,.664),.014)
    for z in (-.234,.234):
        trunk.box(black,(side*.481,.073,z),(.163,.146,.163),.022)
    trunk.box(brass,(side*.49,.285,0),(.073,.38,.682),.012)
    for i in range(7):
        a,b = i*pi/7,(i+1)*pi/7
        z = .143*(cos(a)+cos(b))
        h = .083*(sin(a)+sin(b))
        if side < 0:
            lid.box(wood,(0,.45+h,z),(1.152,.082,.137),.011,((a+b)/2-pi/2,0,0))
        lid.box(oxide,(side*.492,.482+h,z),(.082,.088,.137),.012,((a+b)/2-pi/2,0,0))
lid.box(brass,(0,.41,.349),(.151,.159,.037),.009)
trunk.export("coffer",(10,0,3))
lid.export("coffer_lid",(10,0,3))
pit=Assembly()
pit.lathe(basalt,(0,0,0),[(.77,.031),(1.35,0),(1.039,.389),(.884,.406),(.743,.26)],n=18,rotation=up)
pit.disk(black,(0,.227,0),.78,.18,.024,n=18,rotation=up)
for i in range(16):
    a = tau*i/16
    pit.box(stone,(1.02*cos(a),.375,1.02*sin(a)),(.311,.158,.393),.027,(0,-a,0))
pit.export("hearth",(11.8,0,3))

# Oxidized double-faced relief on the sealed portal.
gate = Assembly()
contour = [(1.78*cos(i*pi/32), 2.32*sin(i*pi/32)) for i in range(33)]
gate.prism(oxide,(0,0,0),contour,.204,.014)
for sign in (-1,1):
    for i,(r,d,paint) in enumerate(((1.029,.12,black),(.934,.153,brass),(.852,.169,metal),(.618,.181,oxide),(.526,.205,black))):
        gate.disk(paint,(0,1.023,d*sign),r,.055,.012,n=36)
    for i in range(18):
        t = i*tau/18
        gate.box(brass,(.737*cos(t),1.023+.737*sin(t),.203*sign),(.144,.126,.064),.013,(0,0,t+pi/4))
    for i in range(15):
        t = (i+.5)*pi/15
        gate.disk(brass,(1.588*cos(t),2.17*sin(t),.117*sign),.054,.044,.007,n=8)
    for i in range(6):
        t = i*pi/3
        gate.box(oxide,(.297*cos(t),1.023+.297*sin(t),.243*sign),(.412,.156,.093),.017,(0,0,t))
    gate.disk(brass,(0,1.023,.29*sign),.153,.082,.025,n=8)
    for side in (-1,1):
        gate.disk(black,(1.222*side,.405,.123*sign),.358,.047,.017)
        gate.disk(oxide,(1.222*side,.405,.165*sign),.292,.057,.009,n=16)
        gate.box(brass,(1.222*side,.405,.193*sign),(.246,.246,.061),.021,(0,0,pi/4))
gate.export("sun_seal",(5,0,6))

# Broken paving left under a gate. Each fragment has its own chipped contour.
remnants = Assembly()
rng = random.Random(52)
for i in range(5):
    remnants.box(basalt,((i-2)*.687,.016,0),(.683,.097,2.204),.023)
for i in range(64):
    sign = rng.choice((-1,1))
    r = rng.uniform(.064,.24)
    x = rng.uniform(-1.58,1.58)
    z = sign*(rng.uniform(.78,1.04)+.15*cos(4.*x))
    ring = [(r*rng.uniform(.76,1.1)*cos(tau*k/6),r*rng.uniform(.76,1.1)*sin(tau*k/6)) for k in range(6)]
    remnants.prism(rng.choice([silt,stone,basalt]),(x,.067+r*.153,z),ring,.584*r,.009,
                   (-pi/2+rng.uniform(-.23,.2),rng.uniform(0,6),rng.uniform(-.21,.26)))
remnants.export("gate_scree",(5,0,9))

# Four MAP fragments share the pivot of the chamber below the lip.
# The thirds of each rising ring meet with a recessed, bevelled mortar reveal.
for quadrant in range(4):
    relief = Assembly()
    off = quadrant*pi/2.
    for j,(r,h,paint) in enumerate(((3.15,.35,silt),(2.77,.67,cap),(2.39,.94,stone),(1.94,1.29,basalt),
                                    (1.69,1.39,brass),(1.64,2.43,oxide),(1.59,2.56,brass),(1.39,2.67,silt))):
        for i in range(5):
            a,b = off+pi*i/10+.001,off+pi*(i+1)/10-.001
            # The local XY ring becomes XZ after the -90 degree X turn.
            rib = [(.045*cos(a),.045*sin(a)),(r*cos(a),r*sin(a)),(r*cos(b),r*sin(b)),(.045*cos(b),.045*sin(b))]
            lower = 0. if j==0 else prev
            relief.prism(paint,(0,(h+lower)*.5,0),rib,h-lower,.017,up)
        prev = h
    for i in range(3):
        a = (i+.5)*pi/6 + off
        relief.disk(black,(1.612*cos(a),1.892,-1.612*sin(a)),.295,.143,.021,n=16,rotation=(0,a+pi/2,0))
        relief.disk(brass,(1.702*cos(a),1.892,-1.702*sin(a)),.215,.116,.039,n=12,rotation=(0,a+pi/2,0))
    a = off+pi/4
    blade = [(0,.04),(.66,.04),(.47,1.29),(.23,2.12),(.0,2.49),(.09,1.03)]
    relief.prism(stone,(2.303*cos(a),.72,-2.303*sin(a)),blade,.839,.057,(0,a,0))
    relief.export("undercroft_"+str(quadrant+1),(0,0,11))
spill = Assembly()
spill.prism(basalt,(0,-.19,0),[(-.49,-.144),(-.63,.056),(-.52,.22),(.52,.22),(.63,.056),(.49,-.144)],.77,.028)
for s in (-1,1):
    spill.box(oxide,(s*.525,.076,0),(.112,.185,.751),.018)
spill.export("sluice",(7,0,11))
finish("masonry")
