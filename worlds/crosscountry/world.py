"""Native exterior cells. Surfaces, markers, actors and pathing share one datum."""
import math
from collections import defaultdict
from .records import *
from .atlas import Surface,CELL,M,REGIONS,WHOLE,PATCHED
from .gates import GATES,fixtures

from . import blasts,strewn,tunnels
WHOLE_WAY=0x10000                       # the game draws it as it is from any distance, and its switch still counts
GREAT=600                               # units. What is smaller is not missed beyond the loaded land
MORE=range(0xd000,0xe000)               # further numbers for things, once a stretch has used up its first ones
class Scene:
    def __init__(self,r):
        self.r=r
        self.terrain=Surface(r)
        self.fixed=bytearray()
        self.loose=defaultdict(bytearray)
        self.serial=0x2000
        self.sites=[]
        self.put=[]
        self.signs=[]
        self.standing=[]                # everything that somebody could walk into, also what stands here only on some trips
        self.standing_when=[]           # the same with its condition: most things are always here, some only with one way of a road
        self.haunts=[]                  # where somebody lives: (x, y, how far round it they roam)
        self.quarters=[]                # what stays clear of plants for them: (x, y, radius)
        self.meshes=[]
        self.landmarks=[]
        self.navs=[]
    def stat(self,base,x,y,z=None,yaw=0,*,dz=0,inside=False,far=False,**kw):
        """With ``far`` a great thing can be seen from any distance. For what a trip switches, as the far copies cannot follow."""
        if not inside and tunnels.gone(self.r,x,y):return          # nothing stands where the land is a trench
        if z is None:z=self.terrain.ground(x,y)
        from . import whole
        z,yaw,kw['pitch'],kw['roll']=whole.upright(self.terrain,base,x,y,z+dz,yaw,kw.get('pitch',0),kw.get('roll',0),kw.get('scale',1))
        base,z,size=whole.seat(self.terrain,base,x,y,z,yaw,kw['pitch'],kw['roll'],kw.get('scale',1))
        kw['scale']=size
        placed=base,x,y,z,(yaw,kw['pitch'],kw['roll']),size
        self.standing.append(placed)
        self.standing_when.append((placed,kw.get('extra',b'')))
        self.serial+=1
        if self.serial==0x8000:self.serial=MORE[0]          # the numbers between belong to rooms, letters and waysides
        self.put.append((x,y))
        assert self.serial<0x8000 or self.serial in MORE,(self.r.name,'has no numbers left')
        # Like the towers of the games themselves, it is no permanent thing but belongs to its square: as a permanent one it stayed unseen.
        if far and strewn.span(base)*size>=GREAT:kw['flags']=WHOLE_WAY
        self.loose[(math.floor(x/CELL),math.floor(y/CELL))].extend(
            ref(self.r.world+self.serial,base,(x,y,z),yaw,**kw))
    def pick(self,offset,base,stem,x,y,z,yaw=0,**kw):
        assert 8<=offset<0x1000 or offset>=0x8000
        self.fixed+=ref(self.r.world+offset,base,(x,y,z),yaw,name=self.r.key+stem,persist=True,**kw)
    def id(self,offset,title,xyz,icon=3):
        self.fixed+=marker(self.r.world+offset,title,xyz,icon=icon)
    def path(self,x,y,z,width,depth,mask=None):
        self.navs.append((int(x),int(y),int(z),int(width),int(depth),mask))
    def sign(self,kind,x,y,yaw,**kw):
        """A road sign of the game, at the size the game gives it."""
        idx=0x1200+16*self.r.number+kind if kind<16 else kind
        self.signs.append((x,y))
        self.stat(SELF+idx,x,y,yaw=yaw,dz=-4,**kw)
    def legible(self,x,y,room=300):
        """Whether every road sign can still be read with something standing here."""
        return all(math.hypot(x-u,y-v)>room for u,v in self.signs)
    def pavement(self):
        r=self.r
        from .switches import hardtop
        from .atlas import DECK,DECK_Z,bridge_supports,road_models
        for p,condition in hardtop(self):
            if r.bridge is not None and abs(p.y-r.bridge)<=2*M:
                assert p.x==0 and p.base in (WHOLE,PATCHED)
                for tag in (-256,256):
                    self.stat(DECK,0,p.y+tag,p.z+DECK_Z,90)
                continue
            for base,x,y,z,yaw,scale in road_models(p):
                self.stat(base,x,y,z,yaw,scale=scale,extra=condition)
        if r.bridge is not None:
            for support in bridge_supports(r):
                self.stat(*support)
            for k in (1,-1):
                for j in (-1,1):
                    self.stat(0x23829,k*332,r.bridge+j*2688,r.ridge+42,0 if k>0 else 180)
                    self.stat(0x3d5b0,k*395,r.bridge+j*2816,r.ridge-3)
            self.id(32+16,'River crossing' if r.water>-4096 else 'Viaduct',(0,r.bridge+3010,r.ridge+32),10)
        from .mainstreet import build as streets
        streets(self)
        from .flyovers import place
        place(self)
        for s in (1,-1):
            for n in range(1,12):
                self.stat(WHOLE,r.side*n*M,r.fork*s,0,0)
    def lanes(self):
        r=self.r
        for gate in GATES:
            if gate.area==r.number:self.fixed+=fixtures(gate)
        for d in (1,-1):
            i=0 if d==1 else 1
            yaw=0 if d==1 else 180
            x=d*528
            # One board at a time: the turn before the fork, the name of the land once the driver is through it, and
            # further on the way out for those who leave. Nobody measured where the first signs went, so no two
            # stretches begin alike.
            drift=(700,-260,1240,-640,420,980,-420,160)[(r.number-1+4*(d<0))%8]
            self.sign(i,x,-d*(r.fork+1560-drift//3),yaw)
            self.sign(6,x,-d*(r.fork-3500+drift//2),yaw)
            self.sign(4+i,x,d*(r.fork-6300+drift//3),yaw)
            self.sign(10,r.lane+x,-d*(r.mouths-3420-drift//2),yaw)
            self.sign(12,r.lane+x,-d*(r.fork-1430),yaw)
            self.sign(8,x,-d*(15300+drift),yaw)
            self.sign(i,x,-d*1790,yaw)
            # Direction is west/east along the transverse connector.
            angle=90 if r.side==1 else 270
            self.sign(12,8700*r.side,r.fork*d-496*r.side,angle)
            self.sign(13,2400*r.side,r.fork*d+496*r.side,(angle+180)%360)
        a=90 if r.side>0 else 270
        self.sign(9,r.end_x-3240*r.side,r.town_y-520*r.side,a)
        self.sign(0x1107,r.side*3150,-520*r.side,a)
    def write(self):
        from .navigation import append_patches
        r=self.r
        t=self.terrain
        if getattr(self,'ports',()):
            from .navigation import bake
            from .interiors import outside
            self.paths=bake(self)
            self.fixed+=outside(self)
            if getattr(self,'shops',()):
                from . import waysides
                self.fixed+=waysides.outside(self)
        (lo,hi),(bottom,top)=r.bounds
        from .skies import climate
        world=sub('EDID',r.key)+sub('FULL',r.name)+sub('CNAM',climate(r))
        if r.water>-4096:
            world+=sub('NAM2',0x30009)+sub('NAM3',0x30009)+sub('NAM4',P('<f',r.water))
        from .cartography import paper
        world+=sub('DNAM',P('<2f',0,r.water))+paper(r).header(r)+sub('DATA',b'\0')
        world+=sub('NAM0',P('<2f',lo*CELL,bottom*CELL))+sub('NAM9',P('<2f',hi*CELL,top*CELL))
        p=r.world+1
        root=rec('CELL',p,sub('DATA',b'\0'),0x400)+children(p,8,self.fixed)
        blocks=defaultdict(lambda:defaultdict(bytearray))
        number=0
        ponds=blasts.ponds(t)
        for y in range(bottom,top):
            for x in range(lo,hi):
                i=r.world+0x1000+number*2
                number+=1
                assert i+1<r.world+0x2000
                children_raw=rec('LAND',i+1,t.cell(x,y),compress=True)
                children_raw+=append_patches(self,x,y,i)
                children_raw+=self.loose.pop((x,y),b'')
                pond=ponds.get((x,y))
                wet=pond is not None or r.water>-4096 and t.lowest(x,y)<r.water
                cell=sub('DATA',bytes([2 if wet else 0]))+sub('XCLC',P('<iiI',x,y,0))
                if wet:cell+=sub('XCLW',P('<f',r.water if pond is None else pond))
                blocks[(y//32,x//32)][(y//8,x//8)].extend(rec('CELL',i,cell)+children(i,9,children_raw))
        assert not self.loose, list(self.loose)
        cells=bytearray(root)
        for block,parts in sorted(blocks.items()):
            cells+=group(P('<hh',*block),4,b''.join(group(P('<hh',*s),5,data) for s,data in sorted(parts.items())))
        print(r.number,r.name,number,'cells',self.serial-0x2000,'temporary refs',len(self.meshes),'nav patches',flush=True)
        return rec('WRLD',r.world,world)+group(r.world,1,cells)
