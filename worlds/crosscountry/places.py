"""Room plans in local game units. Origin is the southern entrance bay.

Floor props carry their measured Z adjustment and approximate collision half
extents. Station, fixtures and asymmetrical props have explicit footprints.
Only low, secured tabletop items and decals can overlap a support. All solid
props, quest targets, residents and visitors participate in the route audit.
"""
import math
from dataclasses import dataclass
from .records import ref
from .identity import home,neighbor,resident,button,controls,follow
from .episodes import PANELS
from .notices import PRINTS

# Wall kit bounds and row count. The second bay, where present, is narrower
# or offsets the footprint. Gates share the centre line between the two kits.
BAYS=(
 ((-2,1,3),),
 ((-1,1,3),),
 (),
 ((-1,2,3),(-1,1,2)),
 ((-1,1,3),(-1,1,2)),
 ((-2,2,4),),
 ((-2,1,3),(-1,1,2)),
 ((-1,1,3),(-2,1,3)),
)

# Model, floor height correction, half width, half depth, optional local
# origin correction. The models come from the player's active installation.
PROPS={
 'tool':(0x75005,17.2,56,30,-6,11),'parts':(0x4525d,15.5,12,23),
 'tires':(0xb834d,0,34,32),'drum':(0x1e009,0,33,31),
 'bunk':(0x2086c,62.9,49,81,4,0),'cot':(0x15849,6.2,39,75),
 'lectern':(0x943f0,0,22,26,-1,0),'stone':(0x6057b33,1.3,95,102,-18,-18),
 'hulk':(0x25fdc,-1.8,126,68,-15,-1),'bike':(0x1088f5,.1,103,30,1,7),
 'chassis':(0x77b45,37.6,75,28),'fork':(0x77b46,41.5,45,33,3,0),
 'bed':(0x2650a,29.8,95,83),'couch':(0x35c52,33.7,81,36),
 'bench':(0xaf697,0,29,77),'desk':(0x23d60,0,84,36),
 'files':(0x62031,0,85,34,4,-2),'file':(0x14bd3,0,21,27,0,-4),
 'wood':(0x25b46,0,110,26,0,-9),'steel':(0x199b1,0,48,17),
 'rack':(0x1cc27,1.3,16,48),'chair':(0x15845,30.8,18,20),
 'table':(0x15832,24,47,33),'stretcher':(0x7772e,0,86,31),
 'divider':(0x22d6f,-5,83,27,-1,4),'water':(0xabf66,49.5,16,15),
 'locker':(0x19fa2,0,45,21,-11,11),'box':(0x1eff7,.2,23,22),
 'crate':(0x137bd9,59.8,45,88,0,2),'seat':(0xe8ec2,0,23,95),
 'monitor':(0x585f5,55.7,23,21),'keys':(0x3180e,76.2,22,25),
 'operating':(0x77779,1,89,47,-6,-6),'wall':(0x1f0af,71,8,71,0,-43),
 'bath':(0x18ddb,32.5,30,70),'toilet':(0x18479,0,29,30,0,-30),
 'lamp':(0x11c533,0,20,20),'type':(0x3180e,76.2,22,25),
 'case':(0x1679f6,20.4,11,29),'duffel':(0xfe2f6,0,38,25),
 'chalk':(0x194b3,106.3,77,25,0,5),'tape':(0x1f534,0,27,39),
 'ham':(0x2942e,64,32,22,8,0),'coke':(0x50584,0,46,36),
 'cold':(0x6e04f,0,91,59),'stove':(0x7fc0e,0,42,43,0,53),
 'cutter':(0x8b5be,0,63,86),'pump':(0x8b5bd,0,140,121),
 'compressor':(0x8b5c4,0,152,62,6,-2),'board':(0x926ca,1.4,30,176),
 'dial':(0x734fb,0,74,51,0,3),'feed':(0x42647,0,36,16,0,3),
 'engine':(0x36d29,0,41,34),'oxygen':(0x258bd,0,24,24),
 'lungs':(0x1bd7c,53,43,34),'viewer':(0x34176,1.5,42,36,-1,1),
 'column':(0x159d8,0,47,47),'bucket':(0x236d5,0,17,29,0,7),
 'wheelchair':(0xf2040,0,36,26,27,0),'panel':(0x20ac2,-1,24,64,3,0),
 'vault':(0x31c2e,0,24,22),'parcel':(0x1eff7,56,23,22),
 'soda':(0xfeccc,55.7,4,4),'jug':(0x3406c,63.9,4,6),
 'pigeon':(0x96286,0,92,23,0,-6),'mail':(0x3d97f,56.5,20,21),
 'wheel':(0x5b6d0,56,15,4),'folder':(0x21380,56,34,34),
}
AMBIENT=('3b3932','483c35','3d4143','463933','48443d','2e3539','394041','3b3c36')

def section(plan,industrial,left,right,first,depth,back):
    if industrial:
        cr,wall,floor,gate,turn,offset=0x42717,0x42719,0x4271a,0x483ce,180,-90
    else:
        cr,wall,floor,gate,turn,offset=0x159dd,0x159e0,0x159df,0x159e1,270,0
    for n in range(depth):
        for col in range(left,right+1):
            a=col*256,(first+n)*256,0
            end=n==depth-1
            edge=-1 if col==left else 1 if col==right else 0
            if not col and (not n or back and end):
                plan.one(gate,*a,(turn+180*int(end))%360)
            elif edge and (end or not n):
                rot={(-1,True):0,(1,True):90,(1,False):180,(-1,False):270}[edge,end]
                plan.one(cr,*a,(rot+offset)%360)
            elif edge or end or not n:
                plan.one(wall,*a,(90*edge)%360 if edge else 0 if end else 180)
            else:plan.one(floor,*a)
    lo,hi=left*256-90,right*256+90
    y1,y2=first*256-80,(first+depth-1)*256+80
    plan.area.append((lo,hi,y1,y2))
    if back:plan.area.append((-48,48,y2-32,y2+128))

@dataclass(frozen=True)
class Target:
    title:str
    xy:tuple
    size:tuple
    position:tuple
    height:float

class Plan:
    def begin(self,r,i,stem,industrial):
        self.i=i
        self.n=r.number
        self.k=stem
        self.r=r
        self.solids=[]
        self.furniture=[]
        self.fixed=bytearray()
        self.loose=bytearray()
        self.counter=0
        self.area=[]
        self.points={}
        self.industrial=industrial
        self.rail_lights=False
    def __init__(self,r,room):
        self.begin(r,home(r),r.key,room.industrial)
        self.rail_lights=self.n==3
        bays=BAYS[self.n-1]
        row=0
        for j,(l,h,d) in enumerate(bays):
            section(self,self.industrial,l,h,row,d,j+1<len(bays))
            row+=d
        self.end=(row-1)*256
        if self.n==3:self.station()
        FURNISH[self.n-1](self)
        from .fittings import stock
        stock(self,FURNISH[self.n-1].__name__)
        assert set(self.points)=={'Safe','Host','Guest','Machine0','Machine1','Machine2'}
    def station(self):
        self.one(0xe8ebc,-229,256,0,270)
        self.one(self.i+9,292,291,71.6)
        self.one(0xe8ebf,-754,258,195,270)
        self.end=384
        self.area.append((-728,268,-80,422))
        for box in [(-169,290,176,200),(-177,-154,175,270),
                    (-177,-154,350,445),(-390,-359,76,169)]:
            self.solids.append(('wall',box))
    def one(self,obj,x,y,z,yaw=0,scale=1):
        self.counter+=1
        self.loose.extend(ref(self.i+0x100+self.counter,obj,(x,y,z),yaw,scale=scale))
    def notice(self,number,x,y,z,size=1):
        """A printed notice on the wall at the far side of the room. The game's plate is 50 units wide, ours are seen across a room."""
        self.one(PRINTS+number,x,y+2.5,z,0,round(2.7*size,2))
    def named(self,idx,obj,name,x,y,z,yaw=0,*,flags=0,kind='REFR'):
        self.fixed.extend(ref(idx,obj,(x,y,z),yaw,persist=True,name=self.k+name,flags=flags,kind=kind))
    def light(self,base,x,y,z=180,fixture=True):
        if fixture:
            if self.rail_lights:self.one(0xe8ebe,x,y,238)
            else:self.one(0xb7b80,x,y,224)
        self.one(base,x,y,z)
    def signal(self,x,y,z=132,base=0x31d9):
        self.named(self.i+0x42,base,'Signal',x,y,z,flags=0x800)
    def cast(self,a,b):
        for label,(x,y,yaw),base,idx in (('Host',a,neighbor(self.r),resident(self.r)),('Guest',b,self.i+0x41,follow(self.r))):
            self.points[label]=Target(label,(x,y),(0,0),(x,y,6,yaw),105)
            self.named(idx,base,label,x,y,6,yaw,flags=0x800 if label=='Guest' else 0,kind='ACHR')
    def prop(self,obj,x,y,yaw=0,*,use=None,top=False):
        model,z=PROPS[obj][:2]
        if use is not None:
            idx=button(self.r,use)
            assert model==PANELS[self.n-1][use][0]
            label='Machine'+str(use)
            self.named(idx,controls(self.r,use),label,x,y,z,yaw)
        elif obj=='vault':
            label='Safe'
            self.named(self.i+6,self.i+5,label,x,y,z,yaw)
        else:
            self.one(model,x,y,z,yaw)
            if not top:self.furniture.append((obj,x,y,yaw))
        a,b,w,h=self.footprint(obj,x,y,yaw,top)
        if use is not None or obj=='vault':
            look={'case':26,'duffel':23,'keys':77,'stove':64,'cold':48,'ham':68,'stretcher':51}.get(obj,83)
            self.points[label]=Target(label,(a,b),(w,h),(x,y,z,yaw),look)
    def footprint(self,obj,x,y,yaw,top=False):
        _,_,w,h,*shift=PROPS[obj]
        dx,dy=shift or (0,0)
        assert not yaw%90
        for _ in range(yaw%360//90):
            w,h=h,w
            dx,dy=dy,-dx
        a,b=x+dx,y+dy
        if not top:self.solids.append((obj,(a-w,a+w,b-h,b+h)))
        return a,b,w,h
    def fill(self,*rows):
        for t in rows:self.prop(*t)
    def desk(self,x,y,yaw,apparatus='monitor',index=None,drink=True):
        self.prop('desk',x,y,yaw)
        def place(tag,u,v,rot=0,idx=None):
            for _ in range(yaw%360//90):u,v=v,-u
            self.prop(tag,x+u,y+v,(yaw+rot)%360,use=idx,top=True)
        if apparatus:place(apparatus,-16,-3,idx=index)
        if drink:place('jug',42,-16)
        place('folder',45,1)
    def rugs(self,x,y,large=False,rot=0):
        self.one(0x3ecc4 if large else 0x44619,x,y,.18,rot)
    def spill(self,*spots):
        for j,(x,y) in enumerate(spots):self.one(0x20137+j%4,x,y,66.7,(j*71)%360)
    def audit(self):
        errors=[]
        for j,(tag,(a,b,c,d)) in enumerate(self.solids):
            if tag=='wall':continue
            if not any(a>=x-13 and b<=u+13 and c>=y-13 and d<=v+13 for x,u,y,v in self.area):
                errors.append(('wall clearance',tag,(a,b,c,d)))
            for other,(l,h,p,q) in self.solids[:j]:
                if min(b,h)>max(a,l)+1 and min(q,d)>max(p,c)+1:
                    errors.append(('overlap',tag,(a,b,c,d),other,(l,h,p,q)))
        if errors:raise ValueError((self.n,errors))

def electrical(p):
    # Strip of rubber at the three switch positions. The line is in the
    # middle, so brute-force left-to-right trips the breaker.
    p.prop('feed',-157,556,use=0)
    p.prop('engine',104,543,use=1)
    p.prop('feed',-29,556,use=2)
    for x in (-155,-27,101):p.rugs(x,455)
    p.cast((-144,221,141),(-418,416,86))
    p.fill(('compressor',-404,521),('board',-563,192),('cutter',-356,177),
           ('tool',291,197,270),('drum',280,36),('drum',212,54),
           ('locker',213,536),('vault',281,541),('tires',-489,-37),
           ('tires',-289,-32),('parts',247,307),('rack',303,403),
           ('steel',-145,-46,180),('bucket',-460,55))
    p.light(0x3bf5,71,115)
    p.light(0x3995,-371,274)
    p.signal(-34,458,166,0x3bf3)
    p.one(0x2399d,-490,218,98)
    p.spill((-279,378),(101,261))
    p.notice(1,-26,612,174,1.37)
    p.one(0x89f7e,357,204,143,90)
    p.one(0x24478,-457,-101,150,180)
    p.light(0x3bf5,-20,421,163)
    p.light(0x3c73,-120,19,127,False)
    p.one(0x24478,356,161,136,90)


def motel(p):
    p.cast((-106,123,131),(173,123,236))
    p.fill(('bed',-235,282),('lamp',-316,117),('table',-210,112),
           ('wall',-157,564),('bath',-299,505),('toilet',-220,577),
           ('couch',291,296,270),('lamp',308,411),('vault',316,504),
           ('chair',109,441,180),('bucket',-118,549),('box',-174,-43))
    p.desk(104,550,0,'keys',0)
    p.prop('case',-298,30,90,use=1)
    p.prop('duffel',259,104,270,use=2)
    p.one(0x3ecc5,-1,252,.2,90)
    p.one(0x3406c,-196,94,62.8)
    p.one(0x34057,-230,99,54.7)
    p.one(0xfeccc,-229,126,54.7)
    p.one(0x3406c,279,46,8.2)
    p.one(0x68a9c,-278,542,11)
    p.light(0x3c73,-278,136,128,False)
    p.light(0x3bf5,268,411,134,False)
    p.light(0x20f73,-264,500)
    p.signal(-10,225,194,0x3bf5)
    p.notice(2,94,618,155)
    p.one(0x211bd,-362,281,160,270)
    p.one(0x63984,-254,619,139)
    p.light(0x3bf5,43,38,145,False)
    p.spill((181,352),(47,21))

def depot(p):
    # Work through the booking hall into the booth behind its real ticket
    # window. The two original door apertures are both filled, one usable.
    p.cast((-236,103,113),(-518,305,70))
    p.desk(148,34,180,'ham',0)
    p.desk(33,367,0,'ham',1)
    p.prop('tape',-299,369,0,use=2)
    p.fill(('seat',-668,77),('seat',-668,293),('seat',-496,77,180),
           ('coke',-375,361),('case',-570,131),('duffel',-566,316),
           ('vault',193,371),('bench',-208,8,90),('tape',-235,378),
           ('water',242,117,270),('file',-105,378))
    p.notice(3,-472,439,128)
    p.light(0x3bf5,-170,74)
    p.light(0x15623,92,269)
    p.light(0x3bf5,-498,196)
    p.one(0x2399d,-301,347,71)
    p.signal(25,323,122)
    p.spill((-576,211),(-68,122),(-85,310))

def pantry(p):
    p.cast((154,240,228),(-205,343,70))
    p.prop('cold',-186,1020,use=0)
    p.prop('stove',337,426,use=1)
    p.one(p.i+9,335,473,77.6)
    p.prop('chalk',-187,529,use=2)
    p.fill(('cutter',284,959),('steel',241,715,180),('rack',-306,770),
           ('drum',-236,723),('drum',-159,734),('vault',177,982),
           ('cold',507,186,270),('rack',553,465),('rack',553,353),
           ('table',437,492),('water',168,535),('table',-183,209),
           ('chair',-188,145),('chair',-190,276,180),('table',293,103),
           ('chair',221,97,90),('chair',368,109,270),('wood',-305,202,90),
           ('bucket',251,451),('steel',179,-57,180),('bench',-171,-24,90))
    for x,y in ((-181,188),(-189,227),(264,107),(320,107)):
        p.one(0x5b63d,x,y,54.7)
        p.one(0x3406c,x+15,y,62.9)
    p.one(0x3406c,433,490,62.9)
    p.one(0x1c6f4,-301,1023,68)
    p.light(0x3bf3,150,314)
    p.light(0x3c73,347,387)
    p.light(0x2f50c,-61,914)
    p.notice(4,306,612,157)
    p.one(0x63984,612,185,153,90)
    p.light(0x3bf5,-200,291)
    p.light(0x15623,15,572,151,False)
    p.signal(21,174,140,0x3c73)
    p.rugs(-173,209)
    p.spill((522,55),(-109,797))

def parish(p):
    p.cast((-108,241,148),(281,807,245))
    p.desk(-190,413,0,'keys',1)
    p.desk(190,413,0,'keys',2)
    p.prop('file',-91,1030,use=0)
    p.fill(('bench',-208,36,90),('bench',-208,161,90),
           ('bench',208,36,90),('bench',208,161,90),
           ('pigeon',-186,560),('vault',302,544),('table',167,538),
           ('rack',-307,834),('files',-223,1030),('files',146,1029),
           ('crate',284,1007,0),('file',-30,1033),
           ('box',-171,812),('box',-218,814),('locker',-182,713,180))
    p.one(0x96287,-186,560,0)
    p.prop('pigeon',117,841)

    p.one(0x96287,117,841,0)
    p.prop('mail',162,546,top=True)
    p.notice(5,0,618,215,.68)
    p.notice(9,-190,619,176,.72)
    p.notice(10,190,619,175,.72)
    p.light(0x3bf5,-173,377,155)
    p.signal(-26,462,184,0x3bf5)
    p.light(0x3c73,0,121,162,False)
    p.light(0x3bf5,130,467)
    p.light(0x3995,-80,891)
    p.spill((-180,302),(219,216),(118,819),(-42,978))
    p.one(0x14e0a,164,1029,185)

def wharf(p):
    # A central metering island with a lamp that turns green when balanced.
    p.cast((-154,172,145),(198,334,232))
    p.prop('dial',0,402,use=0)
    p.prop('feed',-198,490,use=1)
    p.prop('feed',198,490,use=2)
    p.fill(('pump',-443,136),('pump',443,136),('compressor',-413,775),
           ('compressor',413,775),('board',-528,488),('board',528,488,180),
           ('cutter',-359,536),('cutter',359,536),
           ('drum',-375,365),('drum',388,352),('vault',0,791),
           ('tool',-133,780),('tool',130,781),('parts',240,662),
           ('drum',-182,-24),('drum',-259,-28),('drum',160,-28))
    p.one(0x2583e,-457,385,64)
    p.one(0x68abf,421,735,63)
    p.light(0x20f73,0,145)
    p.light(0x538d8,419,423)
    p.light(0x538d8,-420,442)
    p.light(0x2f50c,37,711)
    p.notice(6,0,868,192)
    p.one(0x89f82,-300,-100,125,180)
    p.one(0x89f84,300,-100,125,180)
    p.light(0x3995,-59,403,185)
    p.signal(1,365,151,0x31d9)
    p.spill((80,595),(219,248))

def infirmary(p):
    p.cast((126,205,230),(-157,913,90))
    p.prop('oxygen',-144,131,use=0)
    p.prop('lungs',-254,133,use=1)
    p.prop('stretcher',12,960,use=2)
    p.fill(('bunk',-522,49),('bunk',-522,334),('operating',-372,518),
           ('divider',-355,224,90),('water',272,-15,270),
           ('bench',280,132,180),('wheelchair',172,354),('locker',198,527),
           ('locker',298,527),('stretcher',-215,341),('oxygen',-152,484),
           ('table',-197,997),('steel',-265,1073),('vault',196,994),
           ('bucket',267,744),('cot',-235,769),('divider',136,769,90))
    p.one(0x250a3,-212,992,63.7)
    p.one(0x22111,-176,986,57.1)
    p.one(0x250a7,-191,1000,56)
    p.one(0x14e0a,145,360,177)
    p.light(0x3993,11,206)
    p.light(0x2f50c,-423,305)
    p.light(0x3bf5,73,900)
    p.notice(7,-193,612,168,1.07)
    p.one(0x70160,356,225,143,90)
    p.one(0x63984,-365,-100,159,180)
    p.light(0x3995,-175,441)
    p.light(0x3bf5,165,37,139,False)
    p.signal(17,962,143,0x3995)
    p.spill((-372,92),(197,311),(-71,735))

def records(p):
    p.cast((126,182,242),(-215,327,81))
    p.desk(214,348,0,'keys',2)
    p.desk(-179,442,180)
    p.prop('viewer',-243,748,180,use=1)
    p.prop('file',-465,1290,use=0)
    p.fill(('seat',-305,106),('seat',-171,106),('lamp',-288,261),
           ('water',304,26,270),('case',196,62),('duffel',259,69,90),
           ('files',178,541),('chair',-119,317),('coke',-286,554),
           ('files',-494,823,90),('files',-494,1022,90),
           ('files',-264,1290),('files',-52,1290),('files',195,1290),
           ('files',264,914,270),('files',264,1111,270),
           ('files',-214,968),('files',-214,1046,180),
           ('chalk',-7,1084,270),('vault',143,733,180),
           ('box',-285,812),('file',-516,1290),('file',-567,1290))
    p.light(0x3bf5,35,177)
    p.light(0x20f73,-118,452)
    p.light(0x31d9,-118,813)
    p.light(0x3995,-342,1134)
    p.light(0x3bf5,172,1115)
    p.notice(8,192,618,184)
    p.one(0x1e5ed,-362,102,145,270)
    p.one(0x194b4,-174,609,143)
    p.light(0x3bf5,217,234,153,False)
    p.signal(102,353,155,0x3c73)
    p.one(0x2399d,-247,755,52)
    p.spill((70,90),(-252,512),(-26,821),(-405,1224),(162,1126))

FURNISH=(electrical,motel,depot,pantry,parish,wharf,infirmary,records)

STEP=32
def walkable(plan):
    # A continuous flood from the threshold, including the narrow booth
    # opening and the rear passage. The navigation surface only includes
    # points that fit an upright pedestrian.
    plan.audit()
    step=STEP
    tiles=set()
    for lo,hi,y1,y2 in plan.area:
        for x in range(math.ceil(lo/step)*step,hi-step+1,step):
            for y in range(math.ceil(y1/step)*step,y2-step+1,step):
                if any(x-11<b and x+step+11>a and y-11<d and y+step+11>c
                       for _,(a,b,c,d) in plan.solids):continue
                tiles.add((x,y))
    queue=[(0,0)]
    valid=set()
    while queue:
        v=queue.pop()
        if v in valid or v not in tiles:continue
        valid.add(v)
        x,y=v
        queue.extend(((x,y-step),(x,y+step),(x+step,y),(x-step,y)))
    if (0,-64) not in valid:raise ValueError((plan.n,'entry blocked'))
    for title,obj in plan.points.items():
        a,b=obj.xy
        w,h=obj.size
        reach=32 if title in ('Host','Guest') else 100
        near=min(math.hypot(max(0,abs(x+step/2-a)-w),max(0,abs(y+step/2-b)-h)) for x,y in valid)
        if near>reach:raise ValueError((plan.n,title,'unreachable',near))
    return valid
