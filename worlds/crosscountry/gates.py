"""Four opt-in dispatches in the TTW worlds and paired lanes in each region."""
from dataclasses import dataclass
from .atlas import REGIONS
from .records import *
from .dialogue import assign
from . import lining
from .stories import JOBS

@dataclass(frozen=True)
class Gate:
    idx:int
    area:int
    title:str
    pos:tuple
    angle:int
    home:tuple
    desk:tuple
    link:int
    @property
    def key(self):return f'FCWGate{self.idx:02}'
    @property
    def base(self):return SELF+0x2000+self.idx*16
    @property
    def border(self):return self.area in (0,9)
    @property
    def flank(self):return 1 if self.idx%2==0 else -1

DARK=5900                                       # behind the mouth, well inside the tunnel: there the land changes, where nobody sees it

def gates():
    # Unlike the regional exits the four main-map sensors are inert unless
    # the driver has explicitly checked in at this exact dispatch.
    yield Gate(0,0,'Goodsprings - West Pass',(-68400,23184,8992),0,(-68400,22400,9120),(-68035,22690,9030),4)
    yield Gate(1,0,'Jean Freight',(-60120,-13544,7000),120,(-60800,-13152,7064),(-60210,-13112,7018),5)
    yield Gate(2,9,'Springvale',(-8974,-13056,12382),270,(-8058,-13056,12340),(-8639,-12791,12350),34)
    yield Gate(3,9,'Fairfax',(-9824,-48960,13516),90,(-10910,-48960,13560),(-10060,-49242,13522),35)
    for r in REGIONS:
        for j in range(4):
            hi=j<2
            side=1 if hi else -1
            x=r.lane if j%2 else 0
            n=r.number*4+j
            link=(j if r.number==1 else n-2) if hi else (j if r.number==8 else n+2)
            title=('West' if hi else 'East') if link>=4 else ('Goodsprings','Jean','Springvale','Fairfax')[link]
            yield Gate(n,r.number,title,(x,(r.mouths+DARK)*side,40),0 if hi else 180,
                       (x,(r.mouths+DARK-1500)*side,56),(x+side*461,(r.mouths-444)*side,0),link)

GATES=tuple(gates())
assert all(g.idx==n and GATES[g.link].link==n for n,g in enumerate(GATES))

# No trip meets the lands in quite the same order. Only neighbours change places, so the colours still go from the Mojave
# to the Capital, and the first and the last land stay where they are.
SWAPS=((2,3),(4,5),(6,7))
ORDERS=range(1<<len(SWAPS))
def order(trip):
    """The eight lands from west to east on a trip with this number."""
    lands=[r.number for r in REGIONS]
    for n,(a,b) in enumerate(SWAPS):
        if trip>>n&1:lands[a-1],lands[b-1]=b,a
    return lands
def beyond(gate,trip):
    """The gate that one comes out of. Whoever turns back comes out of the one that they went in by."""
    if gate.link<4 or gate.border:return GATES[gate.link]
    lands=order(trip)
    west=gate.idx%4<2
    there=lands[lands.index(gate.area)+(-1 if west else 1)]
    return GATES[there*4+gate.idx%4+(2 if west else -2)]
assert all(beyond(beyond(g,trip),trip) is g for g in GATES for trip in ORDERS)

# Number = value left in the action mailbox by a native OnActivate script.
FOOT=1
CAR=2
HIRE=3
MISSION=4
CACHE=5
DEPOT=6
SUPPLY=7
STASH=8
REPORT=9

def posts(files):
    script=b''
    acts=b''
    models={0xe7953,0x35ea,0x9874e,0x17f2d,0x19fa2,0x1eff7,0x31c2e}
    forms={}
    for src in files:
        for t in (b'ACTI',b'CONT'):
            for i,f in src.named(t):
                if i in models:forms[i]=dict(f)
    for n in range(1,11):
        name='FCWPush'+str(n)
        script+=rec('SCPT',SELF+0x900+n,sub('EDID',name)+assign('FCWAction',SELF+0x801,n,event=name))
    def shown(model,own):
        # They stand in the open, where one sees the back as well.
        return lining.path(own.rstrip(b'\0').decode('cp1252')) if model in lining.LINED else own
    def switch(i,model,action,title):
        d=forms[model]
        return rec('ACTI',SELF+0xa00+i,sub('EDID','FCWPanel'+str(i))+sub('OBND',d[b'OBND'])+
            sub('FULL',title)+sub('MODL',shown(model,d[b'MODL']))+sub('SCRI',SELF+0x900+action))
    for n,m,title in (
        (CAR,0x35ea,'Dispatch Terminal'),
        (HIRE,0x17f2d,'Rental Lockbox (75 Caps)'),
        (CACHE,0x9874e,'Wrecked Trunk'),
        (DEPOT,0x35ea,'Service Terminal'),
        (SUPPLY,0x1eff7,'Road Kit'),
        (STASH,0x19fa2,'Freight Locker'),
        (REPORT,0xe7953,'Road Radio')):
        acts+=switch(n,m,n,title)
    for r,j in zip(REGIONS,JOBS):
        acts+=switch(r.number+10,0x35ea,MISSION,j.subject+' - '+r.end)
    for gate in GATES:
        acts+=switch(30+gate.idx,0xe7953,FOOT,'On foot - '+gate.title)
    from .lots import lots,panel,meta
    for r in REGIONS:
        for p in lots(r):
            m=(0x19fa2,0x9874e,0x1eff7)[(r.number+p.number)%3]
            acts+=switch(panel(r,p),m,10,meta(r,p)[1]+' - '+p.title)
    return script,acts

# What one remembers of a gate in the Mojave: number, how far ahead, to the right and up, turn, size, tip and roll.
# West Pass: somebody meant to send freight by rail. There has never been a rail here, and the boxcar is still up there,
# both ends stuck in the hillsides, with more than 500 units of room for a truck below.
# Jean: the quarry's shovel, left with its bucket in the air at five o'clock on a Friday.
LANDMARKS={0:((0x7d323,466,40,425,90,1.35,0,2),),
 1:((0xe73ed,1150,1250,-90,250,1.5,0,0),(0xe73b7,250,820,-20,300,1.1,0,0),(0x96bc1,-420,900,20,40,1.1,0,0))}
def fixtures(gate):
    g=gate
    k=g.base
    heading=(g.angle+180)%360
    dx,dy=math.cos(math.radians(g.angle)),-math.sin(math.radians(g.angle))
    def desk(x,y=0,z=0):
        return g.desk[0]+dx*x-dy*y,g.desk[1]+dy*x+dx*y,g.desk[2]+z
    def add(i,base,pos,rot=0,suffix='',**kw):
        return ref(k+i,base,pos,(g.angle+rot)%360,name=g.key+suffix if suffix else '',persist=True,**kw)
    data=add(0,0x34,g.pos,0,'Sensor')+add(1,0x34,g.home,180,'Arrival')
    data+=add(2,SELF+0xa00+30+g.idx,g.desk,0,'Walk')
    if g.idx==0:data+=add(3,0x1dd62,desk(95,2,-3),0,'Fire')
    for n,(base,ahead,right,lift,turn,scale,pitch,roll) in enumerate(LANDMARKS.get(g.idx,())):
        s,c=math.sin(math.radians(g.angle)),math.cos(math.radians(g.angle))
        data+=ref(k+8+n,base,(g.pos[0]+s*ahead+c*right,g.pos[1]+c*ahead-s*right,g.pos[2]+lift),(g.angle+turn)%360,persist=True,scale=scale,pitch=pitch,roll=roll)
    if g.border:
        data+=add(4,SELF+0xa00+CAR,desk(-95,4),0,'Car')
        data+=add(5,SELF+0xa00+HIRE,desk(173,0),0,'Loan')
        data+=add(6,SELF+0x1100+g.idx,desk(47,100,-7),scale=1.1)
        data+=marker(k+7,'The Long Haul - '+g.title,desk(0,-186,45),icon=3)
    else:
        data+=add(6,SELF+0x1108,desk(45,87,-5),scale=.95)
        data+=marker(k+7,g.title+' Tunnel, '+('Low' if g.idx%2 else 'High')+' Road',desk(0,-186,34),icon=3)
    return data
