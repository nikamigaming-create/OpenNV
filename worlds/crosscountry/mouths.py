"""What a driver sees first on coming out of a tunnel into a district.

Every district has two such scenes and four mouths. A mouth never shows what the other road shows beside it, and
no two districts share a scene. One large thing says where this is before any sign does; the small things round it
say who was here last. All of it is out of the game itself.
"""
from .strewn import hang,lay

RUBBLE,SAND,LOG,PINE,FIR,BARE=0x41384,0x11673d,0x5cba9,0x7df7a,0x7df7b,0x155a9
CAR,CAR2,SMALL,BUS,LORRY,TANKER=0x225e8,0x225fe,0x25fdc,0x6014e79,0x17150c,0x104161
BONES,BONES2,OPEN_SAFE,GNOME,CHAIR,BATH=0x16192c,0x16192d,0x533c9,0x609a1f8,0xf203b,0x18ddb
SILO,SILO_OPEN,PIT_SILO,MILL=0x8f248,0x90a27,0x400461c,0x10515e
WATER_TOWER,DISH,MAST,ARCHES,FREEWAY=0x154b5,0xe5b7e,0x15795,0x40036e0,0x1343ee
STEAMER,BARGE,WRECK,DINGHY,PIER=0xa00ac49,0xf2041,0xf2042,0x453bc,0x45073
TRACKS,DRAGLINE,SHOVEL_TRACKS,SHOVEL,CONVEYOR,LEG=0xe5a5a,0xe5a5b,0xe67be,0xe67c7,0xe78f5,0xe5941
SPIRE,LOOKOUT,CABIN,BOOTH,PYLON=0x200940d,0xad6c9,0x2009844,0x2009843,0x1758ce
TOWER,BLOCK,TENEMENT,CORNER=0x4004627,0x400363b,0x400363a,0x665a8
TUNNEL,FALLEN=0x55c1d,0x3154c

ON_SOMETHING=CONVEYOR,SHOVEL,DRAGLINE           # they stand on their legs and tracks

# Each is (model, into the district, to the right of the traveller, lift, turn, then optionally scale, pitch, roll).
def dry_tower():
    """Everybody drove here for the water. They queued in good order, and the queue is still there."""
    yield WATER_TOWER,5200,2250,1560,20,1.6,0,7
    for n,(model,lift) in enumerate(((TANKER,8),(LORRY,2),(CAR,54),(CAR2,54),(TANKER,8),(CAR,54),(LORRY,2))):
        yield model,2700-430*n,730+45*(n%3),lift,90+(-1)**n*5,1,0,0
    for n in range(4):yield BONES if n%2 else BONES2,2950-90*n,640+30*(n%2),4,60*n
    yield BATH,5000,900,34,100

def drowned_street():
    """The sand came in at the kitchen windows. One chair is still set out for the view."""
    for n,(model,down) in enumerate(((0x911a9,-20),(0x9df9b,60),(0x911a9,-60))):yield model,1500+1150*n,-1080-90*n,down,90+9*n,1,0,(-7,5,9)[n]
    yield CAR,2500,760,34,70,1,0,8
    yield CHAIR,1480,-590,34,95
    yield GNOME,1560,-610,6,110
    yield OPEN_SAFE,1610,-560,-20,40,1,0,15

def arches():
    """The bridge got as far as the road. The river had left by then."""
    yield ARCHES,2700,-552,-6,0,1.3
    yield WRECK,1650,1150,190,28,1,0,13
    yield DINGHY,3550,-900,-8,64,1,0,20
    yield DINGHY,3850,1020,-8,200,1,0,-17
    for n in range(5):yield PIER,1300+256*n,760,150,0
    yield BONES,1560,700,186,200
    yield CHAIR,1660,750,214,90

def intake():
    """An intake tower as tall as the water used to be deep."""
    yield 0x13492e,3700,1500,1180,30,1.15
    yield 0x137fb6,3000,-2300,320,75,1,83,0
    for n in range(4):yield DINGHY,1500+640*n,(-880,870)[n%2],-10,40+77*n,1,0,(18,-14)[n%2]
    yield BARGE,2050,1530,40,150,1,5,-19

def listening():
    """Four big ears on the mesa. Whoever they were pointed at has stopped calling."""
    yield DISH,2300,1650,560,15,1.15,-32,0
    yield MAST,2300,1650,150,0,.32
    yield DISH,4900,2500,560,64,1,-20,0
    yield MAST,4900,2500,150,0,.32
    # The third one listened to the ground from then on.
    yield DISH,3600,-1900,215,210,1,-76,0
    yield MAST,3300,-1350,1235,15,1
    yield CHAIR,2600,560,34,80
    yield 0xe5c6b,2660,640,0,250

def spires():
    """The road goes between two stones that were here before anybody had a road."""
    yield SPIRE,3100,-1350,-40,20,.52
    yield SPIRE,3700,1900,120,140,.6,82,0
    yield SPIRE,5000,-2300,-60,250,.42
    yield CAR,2700,-640,54,30,1,0,6
    for n in range(3):yield RUBBLE,2700+330*n,(-820,860,-900)[n],-30,80*n,1.3

def elevators():
    """The harvest of 2077, on time and in full. Nobody came for it."""
    for n,(u,v) in enumerate(((1750,1250),(2700,1420),(4700,1900))):yield SILO,u,v,-8,50*n,(1.9,1.6,2.1)[n]
    yield SILO,3900,1500,430,64,1.7,87,0
    yield SILO,1450,-1350,460,-14,1.7,88,0
    yield SILO_OPEN,2500,-1300,-8,10,1.8
    for n,(u,v,yaw,roll) in enumerate(((2100,650,97,0),(3050,-760,31,0),(4100,720,205,74))):yield LORRY,u,v,2 if not roll else 130,yaw,1,0,roll
    for n in range(12):yield 0x1038ec,3900,-700-150*n,3,0,1.4

def becalmed():
    """Wind pumps, all facing the way the wind was going that afternoon."""
    for n,(u,v,fell) in enumerate(((1700,1150,0),(2300,-1500,1),(3300,1900,1),(3700,-950,1),(4900,1300,0),(5500,-2100,1))):yield MILL,u,v,70 if fell else 8,75+(31*n if fell else 0),1.35,84 if fell else 0,0
    yield PYLON,2200,-1750,1500,20,1.6,0,9
    yield PYLON,4300,-1650,1500,24,1.6,0,-6
    yield BATH,2050,600,34,10

def woods():
    """The lookout saw the smoke in time. The telephone was down in the valley."""
    yield LOOKOUT,2700,1020,20,200,1.35
    yield BOOTH,1500,650,42,270
    for n in range(26):yield (PINE,FIR,PINE)[n%3],1150+170*n,(-1,1)[n%2]*(610+(n*137)%560),-25,(n*83)%360,1.15+.09*(n%6)
    for n in range(5):yield LOG,3250+75*n,-700+40*(n%2),80+(n%2)*60,85+4*n,1
    yield LORRY,3650,-640,0,96

def blowdown():
    """A whole hillside lay down in one night, all the same way."""
    yield CABIN,2500,-1250,100,95
    for n in range(20):
        flat=n%4!=0;yield (PINE,BARE)[n%3==0],1200+230*n,-700-(n*151)%700 if n%2 else 1350+(n*151)%500,40 if flat else -20,8+(n*7)%13,1.3+.1*(n%4),-86 if flat else 0,0
    for n in range(4):yield LOG,2900+420*n,860,80,70+9*n,1.2
    yield CHAIR,2500,-620,40,95

def steamer():
    """The Silver Rush of the river trade, two miles from the river. The band was paid to midnight."""
    yield STEAMER,3300,1500,215,97,1.7,2,7
    for n in range(8):yield PIER,1500+256*n,640,120,0
    for n in range(3):yield DINGHY,1700+650*n,-820,-10,50+60*n,1,0,(16,-18,12)[n]
    for n in range(4):yield BONES if n%2 else BONES2,1700+300*n,640+20*n,154,90*n
    yield BARGE,4500,-1250,150,200,1,0,12

def barges():
    """Two barges met in the fog. Neither gave way, and both captains filed a report."""
    yield BARGE,2100,1500,175,8,1.35,0,9
    yield WRECK,4050,1620,190,186,1.35,4,-11
    for n in range(6):yield PIER,2700,-560-256*n,130,0
    for n in range(5):yield 0x47b33,2900+330*n,(-760,760)[n%2],0,70*n
    yield OPEN_SAFE,2700,-700,162,190

def dragline():
    """It dug for coal until there was no more, then for the men who had been told to stop."""
    yield TRACKS,2900,1700,115,0,1.3
    yield DRAGLINE,2900,1700,165,0,1.3
    yield 0xec01f,2900,-1500,60,20,1.3
    for n in range(5):yield 0x4003739,1900+640*n,(-1,1)[n%2]*(1300+70*n),20,65*n,1.2+.25*(n%3)
    for n in range(4):yield 0x71fed,2100+700*n,(-960,1010)[n%2],20,0,2.2
    yield 0x1758ce,4700,-1500,960,10

def tipple():
    """The belt over the road ran for six days after the last shift. It was on a timer."""
    yield CONVEYOR,2600,-1650,30,90,2,0,24
    for v,tall,down in ((-620,2,60),(640,4,20),(980,5,110)):
        for n in range(tall):
            for u in (-150,150):yield LEG,2600+u,v,256*n-down,90,2
    yield PIT_SILO,2600,1500,-30,20,.42
    yield SHOVEL_TRACKS,4100,-900,70,30
    yield SHOVEL,4100,-900,95,30
    for n in range(4):yield 0x11fc09 if not n else 0x7d323,3700+790*n if not n else 3850+660*n,900,-4 if not n else 118,0
    yield 0x71fed,2600,1300,640,0,2.4

def evacuation():
    """Every bus says Safe Zone. They met here, coming from both of them."""
    yield FREEWAY,3300,-830,40,0,.95
    for u,v,yaw,roll in ((1500,-650,3,0),(3700,-980,196,0),(2350,820,171,0),(4500,900,37,0)):yield BUS,u,v,4,yaw,1,0,roll
    for n in range(5):yield BONES if n%2 else BONES2,1900+260*n,590,4,80*n
    for n,(v,size) in enumerate(((-2100,.55),(-3000,.7),(1900,.5),(2900,.62))):yield TOWER,5200+300*n,v,-60,15*n,size

def tenements():
    """The first street of the city. It has been to let for two hundred years."""
    yield CORNER,3100,2150,-20,180
    yield BLOCK,2300,-1950,1900,0,.9
    yield TENEMENT,4100,-1750,1420,90,.95
    yield TENEMENT,1500,1700,1300,180,.88
    for n in range(8):yield (CAR,CAR2,SMALL,CAR)[n%4],1300+470*n,(-1,1)[n%2]*(590+20*(n%3)),(54,54,-2,54)[n%4],(84,264)[n%2]+3*n
    yield 0x9002d28,4600,1300,160,30,.8,80,0

SCENES=((dry_tower,drowned_street),(arches,intake),(listening,spires),(elevators,becalmed),
        (woods,blowdown),(steamer,barges),(dragline,tipple),(evacuation,tenements))
def tunnel():
    """Where the road comes from: a wall with an arch, and the tube behind it, fallen in. The mountain over it is the land: see passes.py."""
    yield TUNNEL,-1000,0,-20,90,1.3
    yield FALLEN,-2118,0,-20,90,1.3

def frame(r,end,low):
    """From (into the district, to the right, turn) at one mouth to places and headings on the map."""
    heading=180 if end==1 else 0;s,c=(0,-1) if end==1 else (0,1);x0,y0=(r.lane if low else 0),end*r.mouths
    return lambda u,v,turn:(x0+u*s+v*c,y0+u*c-v*s,(heading+turn)%360)

def pieces(r):
    """Everything at the four mouths, as (end, low road, model, place, heading, lift, scale, pitch, roll)."""
    for end in (1,-1):
        for low in (False,True):
            # The back road's ends get what was thrown there from far away: see strewn.back_ways.
            at=frame(r,end,low);scene=SCENES[r.number-1][end==-1] if not low else tuple;outer=-1 if (end==1)==(r.side==1) else 1
            for part in [(p,False) for p in scene()]+[(p,True) for p in tunnel()]:
                (base,u,v,lift,turn,*more),pass_=part;scale,pitch,roll=(*more,*(1,0,0)[len(more):]);x,y,yaw=at(u,v,turn)
                yield end,low,pass_,base,x,y,yaw,lift,scale,pitch,roll

FLAG,WATCH,STACK,STACK_TOP,SIGN_IN=0x13764f,0xad6c9,0x7004061,0x70040b8,0xb9351
def south_road():
    """To Los Angeles. Cars came out of here for three days, and then none did."""
    for n,(u,v,yaw) in enumerate(((-250,520,95),(180,700,70),(330,-560,268),(700,560,84),(1050,-690,250))):yield (CAR,CAR2,SMALL)[n%3],u,v,(54,54,-2)[n%3],yaw          # the small one stands on its wheels, the others round their middle
    for n in range(3):yield BONES if n%2 else BONES2,420+330*n,560,4,80*n
    yield 0x104161,-120,-900,8,75
def north_road():
    """To the Republic. Two towers, two flags, and nobody in either: the guard was moved to a place with a casino."""
    for v in (690,-690):yield WATCH,-150,v,-4,180
    for v in (470,-470):yield FLAG,60,v,0,90
    for n in range(4):yield 0x41384 if n==3 else 0x3ddbb,260+60*n,560,0,40*n
def turnoffs(scene):
    """Black Cable's back street ends in two tunnels, one to each California."""
    r=scene.r
    if r.number!=1:return
    for end,dressing in ((1,south_road),(-1,north_road)):
        way=180 if end==1 else 0;s,c=(0,-1) if end==1 else (0,1);y0=r.town_y+end*3150
        for part,base in [(p,None) for p in dressing()]+[(p,r.town_z) for p in tunnel()]:
            u,v,lift,turn,*more=part[1:];scale,pitch,roll=(*more,*(1,0,0)[len(more):]);x,y=r.end_x+v*c,y0+u*c
            scene.stat(part[0],x,y,(scene.terrain.ground(x,y) if base is None else base)+lift,(way+turn)%360,scale=scale,pitch=pitch,roll=roll)

def build(scene):
    r,t=scene.r,scene.terrain;gone=[];turnoffs(scene)
    for end,low,pass_,base,x,y,yaw,lift,scale,pitch,roll in pieces(r):
        # The tunnels stand at the height of the road, whatever the hill behind them does.
        z=t.route(end*(r.mouths-64),low)[1] if pass_ else t.ground(x,y)
        if not pass_ and abs(x-(r.lane if low else 0))>560 and t.property(x,y,120):gone.append(hex(base));continue
        if not pass_ and max(abs(pitch),abs(roll))>60 and base not in ON_SOMETHING:lay(scene,base,x,y,yaw,pitch,roll,scale=scale,sunk=.75 if base==DISH else .2);continue
        # On a slope a thing stands as deep as its lowest corner needs. What stands on a pier or a mast keeps its height.
        if not pass_ and lift<120:z-=min(hang(t,base,x,y,yaw,pitch,roll,scale),260)
        scene.stat(base,x,y,z+lift,yaw,scale=scale,pitch=pitch,roll=roll)
    if gone:print('Mouths',r.key,'left out where somebody lives',gone,flush=True)
